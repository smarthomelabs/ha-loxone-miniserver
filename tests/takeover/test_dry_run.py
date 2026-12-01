r"""The dry-run script's loopback promise (review round 1, H1).

The rehearsal boots a real Home Assistant over a copy of a real install's
storage. Two properties must hold no matter what that storage contains:

* **no login leaves the loopback interface** — a second ``loxone_miniserver``
  entry in the copied storage is set up by core while the registries load; the
  script disables every entry it does not exercise, and the proof here is a
  loopback listener that the rehearsal must never touch (review round 1 saw
  six logins to stored hosts before this guard existed);
* **the audit guard is process-wide** — a connect to a non-loopback address
  and a DNS lookup of a house name raise, while a loopback connect still
  works. The guard is installed inside the script's own process; both run as
  subprocesses so the hook never leaks into the pytest process.
"""

from __future__ import annotations

import argparse
import asyncio
import fcntl
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "takeover_dry_run.py"
FIXTURE_STORAGE = REPO / "tests" / "fixtures" / "takeover" / "legacy_v5"
SMARTMACHEREI = REPO / "tests" / "fixtures" / "takeover" / "smartmacherei"
STRUCTURE = REPO / "tests" / "fixtures" / "LoxAPP3.json"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("takeover_dry_run", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _age(path: Path) -> None:
    """Backdate a fresh input file: the script refuses sub-10-minute documents (M4)."""
    old = time.time() - 3600
    os.utime(path, (old, old))


def _run_script(
    storage_dir: Path,
    *extra: str,
    env: dict[str, str] | None = None,
    structure: Path = STRUCTURE,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--storage-dir", str(storage_dir), "--structure-file", str(structure), *extra],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
        cwd=REPO,
        env=env,
    )


@pytest.fixture
def loopback_listener(socket_enabled: None) -> Any:
    """A TCP listener on loopback that counts every connection made to it."""

    class Listener:
        def __init__(self) -> None:
            self.sock = socket.socket()
            self.sock.bind(("127.0.0.1", 0))
            self.sock.listen(8)
            self.port = self.sock.getsockname()[1]
            self.connections = 0
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._accept, daemon=True)
            self._thread.start()

        def _accept(self) -> None:
            self.sock.settimeout(0.2)
            while not self._stop.is_set():
                try:
                    conn, _ = self.sock.accept()
                except TimeoutError:
                    continue
                except OSError:
                    return
                self.connections += 1
                conn.close()

        def stop(self) -> None:
            self._stop.set()
            self.sock.close()
            self._thread.join(2)

    listener = Listener()
    yield listener
    listener.stop()


def _plain_storage_copy(tmp_path: Path) -> Path:
    """The fixture storage as a real backup holds it: the suffix-less names."""
    storage_dir = tmp_path / ".storage"
    storage_dir.mkdir()
    for name in ("core.config_entries", "core.entity_registry", "core.device_registry"):
        target = storage_dir / name
        target.write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
        _age(target)
    return storage_dir


def _digests(root: Path) -> dict[str, str]:
    import hashlib

    files = [p for p in sorted(root.rglob("*")) if p.is_file()]
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def test_script_refuses_without_the_copy_flag(tmp_path: Path) -> None:
    """No --i-made-a-copy, no rehearsal: argparse must stop it before anything opens."""
    storage_dir = _plain_storage_copy(tmp_path)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--storage-dir", str(storage_dir), "--structure-file", str(STRUCTURE)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        cwd=REPO,
    )
    assert result.returncode != 0
    assert "--i-made-a-copy is required" in result.stderr
    assert "Traceback" not in result.stderr


async def test_script_never_writes_the_input(tmp_path: Path) -> None:
    """Every input byte is identical after a full rehearsal (AGENTS.md: read-only)."""
    storage_dir = _plain_storage_copy(tmp_path)
    (tmp_path / "automations.yaml").write_text("[]\n", "utf-8")
    _age(tmp_path / "automations.yaml")
    before = _digests(tmp_path)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    assert _digests(tmp_path) == before


async def test_script_prints_no_host_and_no_serial(tmp_path: Path) -> None:
    """Console output carries masked tails only, never the stored host or serial (review L1)."""
    storage_dir = _plain_storage_copy(tmp_path)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    assert "miniserver-one.invalid" not in result.stdout + result.stderr
    assert "…alid" not in result.stdout  # not even the last characters of the host
    assert "504F94000001" not in result.stdout


async def test_failure_path_prints_no_legacy_title(tmp_path: Path) -> None:
    """A refused confirm prints type/step_id/errors only - never result!r with the title's host (L1)."""
    storage_dir = _plain_storage_copy(tmp_path)
    structure = json.loads(STRUCTURE.read_text("utf-8"))
    structure["msInfo"]["serialNr"] = "504F94000099"  # the fake now answers another serial
    mismatched = tmp_path / "other-LoxAPP3.json"
    mismatched.write_text(json.dumps(structure), "utf-8")
    result = await asyncio.to_thread(
        subprocess.run,
        [
            sys.executable,
            str(SCRIPT),
            "--storage-dir",
            str(storage_dir),
            "--structure-file",
            str(mismatched),
            "--i-made-a-copy",
            "--legacy-entry-id",
            "legacy-v5",
        ],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
        cwd=REPO,
    )
    assert result.returncode != 0  # the rehearsal ends in its refusal
    combined = result.stdout + result.stderr
    assert "miniserver-one.invalid" not in combined, combined[-2000:]
    assert "PyLoxone (" not in combined, combined[-2000:]
    assert ("stopped before the confirm step" in result.stdout) or ("did not create the entry" in result.stdout)


async def test_moved_counts_are_the_snapshot(tmp_path: Path) -> None:
    """'continued (moved)' counts against the pre-takeover snapshot, identically every run (L4)."""
    storage_dir = _plain_storage_copy(tmp_path)
    seeded = json.loads((storage_dir / "core.entity_registry").read_text("utf-8"))["data"]["entities"]
    legacy_entities = sum(1 for item in seeded if item.get("config_entry_id") == "legacy-v5")
    seen: list[str] = []
    for _ in range(2):
        result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
        assert result.returncode == 0, result.stderr[-2000:]
        line = next(line for line in result.stdout.splitlines() if "entities continued (moved)" in line)
        seen.append(line)
    assert seen[0] == seen[1], seen
    counts = seen[0].split("entities continued (moved): ", 1)[1]
    moved, _, total = counts.partition(" of ")
    assert int(total) == legacy_entities
    assert int(moved) == legacy_entities, "every moved record must be back on the new entry"


def test_refuses_the_container_paths() -> None:
    """/config/.storage and /homeassistant/.storage are refused on sight (M4)."""
    module = _load_script()
    for live in (Path("/config/.storage"), Path("/homeassistant/.storage")):
        args = argparse.Namespace(storage_dir=live, structure_file=STRUCTURE, allow_recent=True)
        with pytest.raises(SystemExit) as caught:
            module._refuse_live_input(args)  # noqa: SLF001 - the refusal itself is under test
        assert str(live.parent) in str(caught.value)


async def test_refuses_a_held_run_lock(tmp_path: Path) -> None:
    """A .ha_run.lock another process holds means a LIVE install: refused (M4)."""
    storage_dir = _plain_storage_copy(tmp_path)
    handle = (tmp_path / ".ha_run.lock").open("a+")
    fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
    try:
        result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy")
    finally:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()
    assert result.returncode != 0
    assert ".ha_run.lock is locked" in result.stderr


async def test_refuses_a_restore_marker(tmp_path: Path) -> None:
    """A .HA_RESTORE in the config dir means a restore runs here right now (M4)."""
    storage_dir = _plain_storage_copy(tmp_path)
    (tmp_path / ".HA_RESTORE").write_text("", "utf-8")
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy")
    assert result.returncode != 0
    assert ".HA_RESTORE" in result.stderr


async def test_refuses_recent_storage_unless_allowed(tmp_path: Path) -> None:
    """Fresh core.* files are refused; --allow-recent accepts a copy made just now (M4)."""
    storage_dir = tmp_path / ".storage"
    storage_dir.mkdir()
    for name in ("core.config_entries", "core.entity_registry", "core.device_registry"):
        (storage_dir / name).write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
    refused = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy")
    assert refused.returncode != 0
    assert "less than 600 s ago" in refused.stderr
    accepted = await asyncio.to_thread(
        _run_script, storage_dir, "--i-made-a-copy", "--allow-recent", "--legacy-entry-id", "legacy-v5"
    )
    assert accepted.returncode == 0, accepted.stderr[-2000:]


async def test_refuses_symlinked_inputs(tmp_path: Path) -> None:
    """A symlinked core document points at the original, live file: refused (M4)."""
    storage_dir = tmp_path / ".storage"
    storage_dir.mkdir()
    real = tmp_path.parent / "the-original-live-storage"
    real.mkdir(exist_ok=True)
    target = real / "core.config_entries"
    target.write_text((FIXTURE_STORAGE / "core.config_entries.json").read_text("utf-8"), "utf-8")
    for name in ("core.entity_registry", "core.device_registry"):
        doc = storage_dir / name
        doc.write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
        _age(doc)
    (storage_dir / "core.config_entries").symlink_to(target)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--allow-recent")
    assert result.returncode != 0
    # not just "symlink": the test's own tmp_path carries the word, so the
    # assert must name the refusal, not the path
    assert "is a symlink - a link points at the original file" in result.stderr


async def test_refuses_a_symlinked_storage_dir(tmp_path: Path) -> None:
    """`.storage` itself symlinked into a directory with a held lock is a live install:
    refused, not read (review round 2, M1 - the probe this test replaces ran to LOADED)."""
    real = tmp_path / "real"
    (real / ".storage").mkdir(parents=True)
    for name in ("core.config_entries", "core.entity_registry", "core.device_registry"):
        target = real / ".storage" / name
        target.write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
        _age(target)
    handle = (real / ".ha_run.lock").open("a+")
    fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
    try:
        link = tmp_path / ".storage"
        link.symlink_to(real / ".storage")
        result = await asyncio.to_thread(_run_script, link, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    finally:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()
    assert result.returncode != 0
    # not just "symlink": this test's own tmp_path carries the word
    assert "is a symlink - a link points at the original, live files" in result.stderr
    assert "ConfigEntryState" not in result.stdout


async def test_refuses_a_symlinked_document_beyond_the_known_ones(tmp_path: Path) -> None:
    """A link at any file of the storage dir, not just the three core names, is refused."""
    storage_dir = _plain_storage_copy(tmp_path)
    outside = tmp_path.parent / "the-original-live-area-registry"
    outside.write_text('{"data": {}}', "utf-8")
    (storage_dir / "core.area_registry").symlink_to(outside)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--allow-recent")
    assert result.returncode != 0
    assert "is a symlink - a link points at the original file" in result.stderr


def _files_containing(root: Path, marker: str) -> list[str]:
    """Relative paths of the files under *root* whose text contains *marker* (sync: ASYNC240)."""
    return [
        str(path.relative_to(root))
        for path in root.rglob("*")
        if path.is_file() and marker in path.read_text("utf-8", errors="ignore")
    ]


async def test_keep_temp_copy_is_scrubbed_and_current(tmp_path: Path) -> None:
    """A --keep-temp copy survives with no credential anywhere and shows the finished
    takeover: foreign ``api_key`` fields and ``secrets.yaml`` removed, stores flushed,
    the kept dir inside ``tmp_path`` so the test cleans up after itself (review L2/L4/L10)."""
    storage_dir = _plain_storage_copy(tmp_path)
    document = json.loads((storage_dir / "core.config_entries").read_text("utf-8"))
    stamp: str = document["data"]["entries"][0]["created_at"]
    document["data"]["entries"].append(
        {
            "created_at": stamp,
            "data": {
                "api_key": "abc123",
                "host": "bridge.invalid",
                "access_token": "tok.access",
                "refresh_token": "tok.refresh",
                "client_secret": "sec.client",
                "db": {"password": "nested.pw", "username": "u"},
            },
            "disabled_by": None,
            "discovery_keys": {},
            "domain": "dry_run_foreign",
            "entry_id": "foreign-1",
            "minor_version": 1,
            "modified_at": stamp,
            "options": {"password": "op", "pin": "pin.1234"},
            "pref_disable_new_entities": False,
            "pref_disable_polling": False,
            "source": "user",
            "subentries": [],
            "title": "Foreign",
            "unique_id": None,
            "version": 1,
        }
    )
    rewritten = storage_dir / "core.config_entries"
    rewritten.write_text(json.dumps(document), "utf-8")
    _age(rewritten)
    (tmp_path / "secrets.yaml").write_text("dry_run_secret: test\n", "utf-8")
    _age(tmp_path / "secrets.yaml")
    (tmp_path / "packages").mkdir()
    (tmp_path / "packages" / "secrets.yaml").write_text("package_secret: pkg.secret.value\n", "utf-8")
    _age(tmp_path / "packages" / "secrets.yaml")
    env = {**os.environ, "TMPDIR": str(tmp_path)}  # the kept dir lands under tmp_path
    result = await asyncio.to_thread(
        _run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5", "--keep-temp", env=env
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert "credential field(s) removed" in result.stdout
    assert "secrets.yaml removed" in result.stdout
    kept_line = next(line for line in result.stdout.splitlines() if "temp config dir kept: " in line)
    kept = Path(kept_line.split("temp config dir kept: ", 1)[1])
    assert kept.is_relative_to(tmp_path), "the kept copy escaped TMPDIR - the test could not clean it up"
    assert not (kept / "secrets.yaml").exists()
    assert not (kept / "packages" / "secrets.yaml").exists()  # WP-C.11 review C11-L2
    assert _files_containing(kept, "pkg.secret.value") == []
    entries = json.loads((kept / ".storage" / "core.config_entries").read_text("utf-8"))["data"]["entries"]
    assert entries, "the kept copy lost the storage it is there to show"
    for entry in entries:
        for section in ("data", "options"):
            stored = entry.get(section) or {}
            for secret_key in ("password", "token", "api_key", "apikey"):
                assert secret_key not in stored, (entry["entry_id"], section, secret_key)
    # the kept copy must show what the rehearsal DID, not what the backup held (L4)
    assert "loxone_miniserver" in {entry["domain"] for entry in entries}, "the taken-over entry is missing"
    legacy = next(entry for entry in entries if entry["entry_id"] == "legacy-v5")
    assert legacy["disabled_by"], "the legacy entry is still enabled in the kept copy"
    registry = json.loads((kept / ".storage" / "core.entity_registry").read_text("utf-8"))["data"]["entities"]
    new_id = next(entry["entry_id"] for entry in entries if entry["domain"] == "loxone_miniserver")
    assert any(item["config_entry_id"] == new_id for item in registry), "no moved entity landed on the new entry"
    # the round-3 shapes (R3-L3): tokens, secrets, PINs and nested passwords too
    for marker in ("abc123", "tok.access", "tok.refresh", "sec.client", "nested.pw", "pin.1234"):
        leaked = _files_containing(kept, marker)
        assert leaked == [], f"{marker} survived the scrub in {leaked}"
    # structure HA needs to load the copy survives the scrub (WP-C.11 review C11-L1)
    for name in ("core.config_entries", "core.entity_registry"):
        assert "key" in json.loads((kept / ".storage" / name).read_text("utf-8")), name
    assert all("translation_key" in item for item in registry), "translation_key was scrubbed"
    assert all("discovery_keys" in entry for entry in entries), "discovery_keys was scrubbed"
    # the honest limit: the copied YAML is kept as the owner wrote it (R3-L3)
    assert "NOT scrubbed" in result.stdout


async def test_early_failure_leaves_no_temp_copy(tmp_path: Path) -> None:
    """A crash after the copy must not leave the backup's secrets in $TMPDIR (review L3)."""
    storage_dir = tmp_path / ".storage"
    storage_dir.mkdir()
    for name in ("core.config_entries", "core.device_registry"):
        target = storage_dir / name
        target.write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
        _age(target)
    (storage_dir / "core.entity_registry").write_text('{"data": {}}', "utf-8")  # no entities key
    _age(storage_dir / "core.entity_registry")
    env = {**os.environ, "TMPDIR": str(tmp_path)}
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", env=env)
    assert result.returncode != 0
    leaks = [entry.name for entry in os.scandir(tmp_path) if entry.name.startswith("loxone-dry-run-")]
    assert leaks == [], f"temp copy survived the failure: {leaks}"


async def test_failure_inside_the_copy_leaves_no_temp_copy(tmp_path: Path) -> None:
    """An unreadable file under ``packages/`` must not leave the half-built copy behind:
    ``_prepare_config_dir`` runs before the run's cleanup try (review round 3, R3-L2)."""
    if os.geteuid() == 0:
        pytest.skip("chmod 0 does not refuse a read to root")
    storage_dir = _plain_storage_copy(tmp_path)
    (tmp_path / "secrets.yaml").write_text("dry_run_secret: test\n", "utf-8")
    packages = tmp_path / "packages"
    packages.mkdir()
    (packages / "locked.yaml").write_text("sensor:\n  - platform: other\n", "utf-8")
    os.chmod(packages / "locked.yaml", 0)
    env = {**os.environ, "TMPDIR": str(tmp_path)}
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", env=env)
    assert result.returncode != 0
    leaks = [entry.name for entry in os.scandir(tmp_path) if entry.name.startswith("loxone-dry-run-")]
    assert leaks == [], f"unscrubbed temp copy survived the early failure: {leaks}"


def _storage_copy_with_second_entry(tmp_path: Path, listen_port: int) -> Path:
    """The fixture storage plus an enabled ``loxone_miniserver`` entry dialing the listener."""
    storage_dir = tmp_path / ".storage"
    storage_dir.mkdir()
    for name in ("core.config_entries", "core.entity_registry", "core.device_registry"):
        target = storage_dir / name
        target.write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
        _age(target)
    document = json.loads((storage_dir / "core.config_entries").read_text("utf-8"))
    stamp: str = document["data"]["entries"][0]["created_at"]
    document["data"]["entries"].append(
        {
            "created_at": stamp,
            "data": {
                "host": "127.0.0.1",
                "password": "test",
                "port": listen_port,
                "ssl": False,
                "username": "test",
                "verify_ssl": False,
            },
            "disabled_by": None,
            "discovery_keys": {},
            "domain": "loxone_miniserver",
            "entry_id": "extra-miniserver",
            "minor_version": 1,
            "modified_at": stamp,
            "options": {},
            "pref_disable_new_entities": False,
            "pref_disable_polling": False,
            "source": "user",
            "subentries": [],
            "title": "Second Miniserver",
            "unique_id": "504F94000002",
            "version": 1,
        }
    )
    rewritten = storage_dir / "core.config_entries"
    rewritten.write_text(json.dumps(document), "utf-8")
    _age(rewritten)
    return storage_dir


async def test_dry_run_never_dials_a_second_entry(tmp_path: Path, loopback_listener: Any) -> None:
    """The rehearsal takes over its entry without one connection to the other one."""
    storage_dir = _storage_copy_with_second_entry(tmp_path, loopback_listener.port)
    result = await asyncio.to_thread(
        _run_script,
        storage_dir,
        "--i-made-a-copy",
        "--legacy-entry-id",
        "legacy-v5",
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert loopback_listener.connections == 0, (
        f"the dry run contacted the second entry {loopback_listener.connections} time(s)"
    )
    assert "extra-miniserver" not in result.stdout  # only masked ids are printed
    assert "disabled for this run" in result.stdout


def _storage_copy_with_user_config(tmp_path: Path, *, platform_in_include: bool = False) -> Path:
    """The fixture storage plus real legacy YAML: a ``platform: loxone`` sensor, an
    ``!include``-based automation and script. No seeded registry record - the
    findings must come from the YAML itself (review round 2, M2)."""
    storage_dir = tmp_path / ".storage"
    storage_dir.mkdir()
    for name in ("core.config_entries", "core.entity_registry", "core.device_registry"):
        target = storage_dir / name
        target.write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
        _age(target)
    sensor_block = (
        "sensor: !include sensors.yaml\n"
        if platform_in_include
        else ("sensor:\n  - platform: loxone\n    name: rehearsal\n")
    )
    if platform_in_include:
        (tmp_path / "sensors.yaml").write_text("- platform: loxone\n  name: rehearsal\n", "utf-8")
        _age(tmp_path / "sensors.yaml")
    (tmp_path / "configuration.yaml").write_text(
        sensor_block + "automation: !include automations.yaml\n"
        "script: !include scripts.yaml\n"
        "homeassistant:\n"
        "  external_url: !secret rehearsal_url\n",
        "utf-8",
    )
    _age(tmp_path / "configuration.yaml")
    (tmp_path / "secrets.yaml").write_text("rehearsal_url: http://home.invalid\n", "utf-8")
    _age(tmp_path / "secrets.yaml")
    (tmp_path / "automations.yaml").write_text(
        "- id: rehearsal-probe\n"
        "  alias: Legacy lighting\n"
        "  triggers:\n"
        "    - trigger: time\n"
        '      at: "21:00"\n'
        "  actions:\n"
        "    - action: loxone.set_value\n"
        "      target:\n"
        "        entity_id: light.dimmer_1\n",
        "utf-8",
    )
    _age(tmp_path / "automations.yaml")
    (tmp_path / "scripts.yaml").write_text(
        "legacy_dim:\n"
        "  alias: Legacy dim\n"
        "  sequence:\n"
        "    - action: loxone.refresh_token\n"
        "      data:\n"
        "        entry_id: abc\n",
        "utf-8",
    )
    _age(tmp_path / "scripts.yaml")
    return storage_dir


async def test_dry_run_prints_the_real_findings(tmp_path: Path) -> None:
    """A backup whose YAML uses ``!include``/``!secret`` prints the automation, script
    and ``yaml_config_present`` findings - not `none` (review H2, round-2 M2)."""
    storage_dir = _storage_copy_with_user_config(tmp_path)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    findings = result.stdout.split("review findings:", 1)[1].split("\nother issues raised", 1)[0]
    assert "loxone.set_value" in findings, findings
    assert "loxone.refresh_token" in findings, findings
    other = result.stdout.split("other issues raised", 1)[1].split("\nplatform components", 1)[0]
    assert "yaml_config_present" in other, other


async def test_dry_run_scans_packaged_automations(tmp_path: Path) -> None:
    """An automation in ``homeassistant: packages:`` is scanned like any other (round-2 M3)."""
    storage_dir = _storage_copy_with_user_config(tmp_path)
    packages = tmp_path / "packages"
    packages.mkdir()
    (packages / "legacy.yaml").write_text(
        "automation:\n"
        "  - id: packaged-probe\n"
        "    alias: Packaged legacy\n"
        "    triggers:\n"
        "      - trigger: time\n"
        '        at: "22:00"\n'
        "    actions:\n"
        "      - action: loxone.event_websocket_command\n"
        "        target:\n"
        "          device_id: abc\n",
        "utf-8",
    )
    _age(packages / "legacy.yaml")
    config = tmp_path / "configuration.yaml"
    config.write_text(
        config.read_text("utf-8").replace(
            "  external_url: !secret rehearsal_url\n",
            "  external_url: !secret rehearsal_url\n  packages: !include_dir_named packages\n",
        ),
        "utf-8",
    )
    _age(config)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    findings = result.stdout.split("review findings:", 1)[1].split("\nother issues raised", 1)[0]
    assert "loxone.event_websocket_command" in findings, findings
    assert "Packaged legacy" in findings, findings


async def test_dry_run_raises_the_repair_for_a_packaged_platform_block(tmp_path: Path) -> None:
    """A ``platform: loxone`` in ``homeassistant: packages:`` raises ``yaml_config_present``
    in the rehearsal too, as it does in the real takeover (round 3, R3-L1)."""
    storage_dir = _plain_storage_copy(tmp_path)
    (tmp_path / "configuration.yaml").write_text("homeassistant:\n  packages: !include_dir_named packages\n", "utf-8")
    _age(tmp_path / "configuration.yaml")
    packages = tmp_path / "packages"
    packages.mkdir()
    (packages / "legacy.yaml").write_text("sensor:\n  - platform: loxone\n  - platform: other\n", "utf-8")
    _age(packages / "legacy.yaml")
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    other = result.stdout.split("other issues raised", 1)[1].split("\nplatform components", 1)[0]
    assert "yaml_config_present" in other, other


async def test_dry_run_loads_the_http_dependent_platforms(tmp_path: Path) -> None:
    """camera/image/media_player set up in the rehearsal, as in a real takeover (round-2 M5)."""
    storage_dir = _plain_storage_copy(tmp_path)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    line = next(line for line in result.stdout.splitlines() if line.startswith("platform components set up:"))
    for component in ("camera", "image", "media_player"):
        assert component in line, line


async def test_abort_before_confirm_prints_the_reason(tmp_path: Path) -> None:
    """An abort carries only `reason`; the owner must see it, not `step_id=None` (round-2 L5)."""
    storage_dir = tmp_path / ".storage"
    shutil.copytree(SMARTMACHEREI, storage_dir)
    for document in storage_dir.iterdir():
        _age(document)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy")
    assert result.returncode != 0
    assert "reason=smartmacherei_not_supported" in result.stdout, result.stdout[-1500:]


def test_loopback_guard_refuses_everything_off_loopback() -> None:
    """The audit guard raises its own EACCES on every way out of the machine and names no
    address; loopback keeps working on every API, `sendto` and `sendmsg` included
    (round-2 M4/L7)."""
    code = (
        "import importlib.util, json, socket, struct, sys\n"
        "spec = importlib.util.spec_from_file_location('tdr', sys.argv[1])\n"
        "mod = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(mod)\n"
        "mod._install_loopback_guard()\n"
        "mod._force_threaded_resolver()\n"
        "out = {}\n"
        "def probe(name, fn):\n"
        "    try:\n"
        "        fn()\n"
        "        out[name] = 'allowed'\n"
        "    except OSError as err:\n"
        "        out[name] = f'refused: {err}'\n"
        # TEST-NET-2: unroutable by design
        "probe('connect', lambda: socket.create_connection(('198.51.100.7', 80), timeout=2))\n"
        # create_connection resolves first, so the DNS branch refuses it; connect_raw
        # reaches the guard's socket.connect branch itself
        "probe('connect_raw', lambda: socket.socket().connect(('198.51.100.7', 80)))\n"
        "probe('dns', lambda: socket.getaddrinfo('miniserver.home.arpa', 80))\n"
        "probe('bind', lambda: socket.socket().bind(('0.0.0.0', 0)))\n"
        "probe('byname', lambda: socket.gethostbyname('miniserver.home.arpa'))\n"
        "probe('byname_ex', lambda: socket.gethostbyname_ex('miniserver.home.arpa'))\n"
        "probe('byname_lb', lambda: socket.gethostbyname('127.0.0.1'))\n"
        "probe('nameinfo', lambda: socket.getnameinfo(('192.0.2.1', 80), 0))\n"
        # numeric: no reverse lookup of 127.0.0.1 that could leave the machine unseen
        "probe('nameinfo_lb', lambda: socket.getnameinfo(('127.0.0.1', 9), "
        "socket.NI_NUMERICHOST | socket.NI_NUMERICSERV))\n"
        "udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)\n"
        "udp2 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)\n"
        "probe('sendto', lambda: udp.sendto(b'x', ('192.0.2.1', 9)))\n"
        "probe('sendto_lb', lambda: udp.sendto(b'x', ('127.0.0.1', 9)))\n"
        # IP_TTL cmsg carries an int (ip(7)): a 1-byte payload dies in the Linux kernel
        # with EINVAL before the guard is the cause (CI run 46692982163); macOS takes both.
        # udp2 is defensive only: an unconnected socket without IP_RECVERR never sees
        # the ICMP error of the sendto_lb datagram, but a fresh socket rules it out.
        "pkt = [(socket.IPPROTO_IP, socket.IP_TTL, struct.pack('I', 2))]\n"
        "probe('sendmsg', lambda: udp2.sendmsg([b'x'], pkt, 0, ('192.0.2.1', 9)))\n"
        "probe('sendmsg_lb', lambda: udp2.sendmsg([b'x'], pkt, 0, ('127.0.0.1', 9)))\n"
        "srv = socket.socket(); srv.bind(('127.0.0.1', 0)); srv.listen()\n"
        "cli = socket.create_connection(srv.getsockname(), timeout=2)\n"
        "out['loopback'] = 'allowed'\n"
        "import aiohttp, aiohttp.connector, aiohttp.resolver, asyncio\n"
        "cd, rd = aiohttp.connector.DefaultResolver, aiohttp.resolver.DefaultResolver\n"
        "out['resolver'] = f'{cd.__name__}:{rd.__name__}'\n"
        "async def _aio():\n"
        "    try:\n"
        "        async with aiohttp.ClientSession() as s:\n"
        "            await s.get('http://probe.invalid/')\n"
        "        return 'allowed'\n"
        "    except OSError as err:\n"
        "        return f'refused: {err}'\n"
        "out['aiohttp'] = asyncio.run(_aio())\n"
        "print(json.dumps(out))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(SCRIPT)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    out = json.loads(result.stdout)
    # each refusal carries the guard's own EACCES reason from the branch that must refuse
    # it: a kernel error (an EINVAL from a non-portable cmsg) never passes as one.
    expected = {
        "connect": "DNS lookup of",
        "connect_raw": "socket.connect to",
        "dns": "DNS lookup of",
        "bind": "socket.bind to",
        "byname": "DNS lookup of",
        "byname_ex": "DNS lookup of",
        "nameinfo": "socket.getnameinfo for",
        "sendto": "socket.sendto to",
        "sendmsg": "socket.sendmsg to",
    }
    for key, branch in expected.items():
        assert out[key].startswith(f"refused: [Errno 13] takeover dry run: {branch} "), out[key]
        assert out[key].endswith("refused (loopback only)"), out[key]
    assert "[takeover dry run: DNS lookup of " in out["aiohttp"], out["aiohttp"]
    for key in ("byname_lb", "nameinfo_lb", "sendto_lb", "sendmsg_lb", "loopback"):
        assert out[key] == "allowed", out[key]
    # the refusals name nothing: no host, no address (review L7)
    joined = " ".join(out.values())
    for leak in ("miniserver.home.arpa", "192.0.2.1", "198.51.100.7"):
        assert leak not in joined, leak
    # aiohttp surfaces the guard's own reason, not a bare [None] (round-3 L5)
    assert "loopback only" in out["aiohttp"], out["aiohttp"]
    assert out["resolver"] == "ThreadedResolver:ThreadedResolver", out["resolver"]


async def test_dry_run_finds_the_legacy_platform_behind_an_include(tmp_path: Path) -> None:
    """``sensor: !include sensors.yaml`` - the common layout - still raises
    ``yaml_config_present`` in the rehearsal, as it does in the real takeover
    (review round 3, R3-M1)."""
    storage_dir = _storage_copy_with_user_config(tmp_path, platform_in_include=True)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    other = result.stdout.split("other issues raised", 1)[1].split("\nplatform components", 1)[0]
    assert "yaml_config_present" in other, other


def test_yaml_scan_survives_an_include_loop_and_a_non_utf8_file(tmp_path: Path) -> None:
    """An include loop (RecursionError) or a file that is not UTF-8
    (UnicodeDecodeError) reads as "not found", never fails the takeover
    (review round 3, R3-M2)."""
    from custom_components.loxone_miniserver.takeover.adopt import _scan_configuration_yaml

    loop = tmp_path / "loop"
    loop.mkdir()
    (loop / "configuration.yaml").write_text("sensor: !include configuration.yaml\n", "utf-8")
    latin = tmp_path / "latin"
    latin.mkdir()
    (latin / "configuration.yaml").write_bytes(b"sensor:\n  - platform: loxone\n    name: caf\xe9\n")
    _scan_configuration_yaml(latin / "configuration.yaml")  # must not raise
    _scan_configuration_yaml(loop / "configuration.yaml")  # must not raise
