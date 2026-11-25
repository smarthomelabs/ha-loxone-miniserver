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


def _run_script(storage_dir: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--storage-dir", str(storage_dir), "--structure-file", str(STRUCTURE), *extra],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
        cwd=REPO,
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
    assert "symlink" in result.stderr


async def test_keep_temp_copy_holds_no_credentials(tmp_path: Path) -> None:
    """A --keep-temp copy has password and token fields removed, and says so (review LOW)."""
    storage_dir = _plain_storage_copy(tmp_path)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--keep-temp")
    assert result.returncode == 0, result.stderr[-2000:]
    assert "password/token field(s) removed" in result.stdout
    kept = next(line.split("temp config dir kept: ", 1)[1] for line in result.stdout.splitlines() if "kept: " in line)
    entries = json.loads((Path(kept) / ".storage" / "core.config_entries").read_text("utf-8"))["data"]["entries"]
    assert entries, "the kept copy lost the storage it is there to show"
    for entry in entries:
        for section in ("data", "options"):
            assert "password" not in entry.get(section, {}), entry["entry_id"]
            assert "token" not in entry.get(section, {}), entry["entry_id"]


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


def _storage_copy_with_user_config(tmp_path: Path) -> Path:
    """The fixture storage plus a legacy YAML automation, script and platform sensor."""
    storage_dir = tmp_path / ".storage"
    storage_dir.mkdir()
    for name in ("core.config_entries", "core.entity_registry", "core.device_registry"):
        target = storage_dir / name
        target.write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
        _age(target)
    registry = json.loads((storage_dir / "core.entity_registry").read_text("utf-8"))
    leftover = dict(registry["data"]["entities"][0])
    leftover.update(
        {
            "id": "y0001",
            "config_entry_id": None,
            "device_id": None,
            "entity_id": "sensor.legacy_yaml_temperature",
            "platform": "loxone",
            "unique_id": "yaml-legacy-1",
        }
    )
    registry["data"]["entities"].append(leftover)
    rewritten = storage_dir / "core.entity_registry"
    rewritten.write_text(json.dumps(registry), "utf-8")
    _age(rewritten)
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
    """A backup with legacy YAML configs prints those findings, not `none` (review H2)."""
    storage_dir = _storage_copy_with_user_config(tmp_path)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    findings = result.stdout.split("review findings:", 1)[1].split("\nlegacy host", 1)[0]
    assert "loxone.set_value" in findings, findings
    assert "loxone.refresh_token" in findings, findings
    assert "sensor.legacy_yaml_temperature" in findings, findings


def test_loopback_guard_refuses_everything_off_loopback() -> None:
    """The audit guard raises on a LAN connect and a DNS lookup; loopback still works."""
    code = (
        "import importlib.util, json, socket, sys\n"
        "spec = importlib.util.spec_from_file_location('tdr', sys.argv[1])\n"
        "mod = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(mod)\n"
        "mod._install_loopback_guard()\n"
        "out = {}\n"
        "try:\n"
        "    socket.create_connection(('198.51.100.7', 80), timeout=2)\n"  # TEST-NET-2: unroutable by design
        "    out['connect'] = 'allowed'\n"
        "except OSError as err:\n"
        "    out['connect'] = f'refused: {err}'\n"
        "try:\n"
        "    socket.getaddrinfo('miniserver.home.arpa', 80)\n"
        "    out['dns'] = 'allowed'\n"
        "except OSError as err:\n"
        "    out['dns'] = f'refused: {err}'\n"
        "try:\n"
        "    socket.socket().bind(('0.0.0.0', 0))\n"
        "    out['bind'] = 'allowed'\n"
        "except OSError as err:\n"
        "    out['bind'] = f'refused: {err}'\n"
        "srv = socket.socket(); srv.bind(('127.0.0.1', 0)); srv.listen()\n"
        "cli = socket.create_connection(srv.getsockname(), timeout=2)\n"
        "out['loopback'] = 'allowed'\n"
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
    assert out["connect"].startswith("refused"), out
    assert out["dns"].startswith("refused"), out
    assert out["bind"].startswith("refused"), out
    assert out["loopback"] == "allowed", out
