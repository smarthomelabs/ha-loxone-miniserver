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

import asyncio
import json
import socket
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "takeover_dry_run.py"
FIXTURE_STORAGE = REPO / "tests" / "fixtures" / "takeover" / "legacy_v5"
STRUCTURE = REPO / "tests" / "fixtures" / "LoxAPP3.json"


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
        (storage_dir / name).write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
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
    before = _digests(tmp_path)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    assert _digests(tmp_path) == before


async def test_script_prints_no_host_and_no_serial(tmp_path: Path) -> None:
    """Console output carries masked tails only, never the stored host or serial."""
    storage_dir = _plain_storage_copy(tmp_path)
    result = await asyncio.to_thread(_run_script, storage_dir, "--i-made-a-copy", "--legacy-entry-id", "legacy-v5")
    assert result.returncode == 0, result.stderr[-2000:]
    assert "miniserver-one.invalid" not in result.stdout + result.stderr
    assert "504F94000001" not in result.stdout


def _storage_copy_with_second_entry(tmp_path: Path, listen_port: int) -> Path:
    """The fixture storage plus an enabled ``loxone_miniserver`` entry dialing the listener."""
    storage_dir = tmp_path / ".storage"
    storage_dir.mkdir()
    for name in ("core.config_entries", "core.entity_registry", "core.device_registry"):
        (storage_dir / name).write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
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
    (storage_dir / "core.config_entries").write_text(json.dumps(document), "utf-8")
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
        (storage_dir / name).write_text((FIXTURE_STORAGE / f"{name}.json").read_text("utf-8"), "utf-8")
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
    (storage_dir / "core.entity_registry").write_text(json.dumps(registry), "utf-8")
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
    (tmp_path / "scripts.yaml").write_text(
        "legacy_dim:\n"
        "  alias: Legacy dim\n"
        "  sequence:\n"
        "    - action: loxone.refresh_token\n"
        "      data:\n"
        "        entry_id: abc\n",
        "utf-8",
    )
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
