r"""Rehearse the takeover of a real install against its own backup (WP-C.7).

    uv run --frozen python scripts/takeover_dry_run.py \\
        --storage-dir /path/to/backup/homeassistant/.storage \\
        --structure-file /path/to/backup/LoxAPP3.json \\
        --i-made-a-copy

This is the release card's dry run: it boots a throwaway Home Assistant in a
temporary config directory from a **copy** of the owner's ``.storage``
documents, serves the owner's own structure file from the fake Miniserver
(``aioloxone.testing``), runs the real takeover flow end to end, and prints
what the finished takeover reports: the moved counts, the carried and dropped
options, the ``not moved`` / ``collisions`` / ``not continued`` lists from
``data.takeover`` and the review issue the owner would see in the UI. It
writes nothing outside the temp directory — the real ``.storage`` is opened
read-only and Home Assistant's own writes land in the copy — and it contacts
nothing but the loopback fake.

The flag ``--i-made-a-copy`` is a hard requirement, not decoration: the run
disables the legacy entry inside the copied storage exactly as the real
takeover will, and an owner who pointed ``--storage-dir`` at a live install
would rehearse on the real thing. If anything here surprises you, that result
is the answer for the copy, and the copy is what you fix before upgrading.

Nothing identifying is printed: hosts, serials and user names are masked to
their last characters (AGENTS.md rule 2). Entity ids are the owner's own,
printed for the owner running this on their own machine.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import logging
import shutil
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant as HomeAssistantish

REPO_INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "loxone_miniserver"
STORAGE_KEYS = ("core.config_entries", "core.entity_registry", "core.device_registry")
LEGACY_DOMAIN = "loxone"
_MASK_KEEP = 4
_EMPTY_CONFIG: dict[str, Any] = {}


def _mask(value: object) -> str:
    """Show only the tail of a host, serial or user name."""
    text = str(value)
    return f"…{text[-_MASK_KEEP:]}" if len(text) > _MASK_KEEP else "…"


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="rehearse a takeover against a copy of the storage", allow_abbrev=False
    )
    parser.add_argument("--storage-dir", type=Path, required=True, help="directory holding core.*.json")
    parser.add_argument("--structure-file", type=Path, required=True, help="the Miniserver structure export")
    parser.add_argument("--legacy-entry-id", help="which loxone entry to take over (default: the only one)")
    parser.add_argument(
        "--i-made-a-copy",
        action="store_true",
        help="confirm the storage directory is a copy; required",
    )
    parser.add_argument("--keep-temp", action="store_true", help="keep the temp config dir for inspection")
    args = parser.parse_args(argv)
    if not args.i_made_a_copy:
        parser.error("--i-made-a-copy is required: rehearse on a copy, never on a live install")
    return args


def _document(storage_dir: Path, key: str) -> Path:
    """One storage document's path: a backup keeps the live (suffix-less) name, fixture trees add .json."""
    for candidate in (storage_dir / key, storage_dir / f"{key}.json"):
        if candidate.is_file():
            return candidate
    msg = f"{key} is missing from {storage_dir} - point --storage-dir at the .storage directory"
    raise SystemExit(msg)


def _read_legacy_entry(storage_dir: Path, wanted: str | None) -> tuple[str, str, dict[str, Any]]:
    """The legacy entry to take over, straight from the copied storage documents."""
    # a backup carries the live (suffix-less) names; the fixture trees add .json
    document = _document(storage_dir, "core.config_entries")
    entries: list[dict[str, Any]] = json.loads(document.read_text("utf-8"))["data"]["entries"]
    legacy = [entry for entry in entries if entry.get("domain") == LEGACY_DOMAIN]
    if wanted is not None:
        legacy = [entry for entry in legacy if entry.get("entry_id") == wanted]
    if not legacy:
        msg = f"no legacy `loxone` config entry {'with id ' + wanted if wanted else ''} in this storage"
        raise SystemExit(msg)
    if len(legacy) > 1:
        print(
            f"the storage holds {len(legacy)} legacy entries; this dry run takes over the first "
            f"({_mask(legacy[0].get('entry_id'))}) - pass --legacy-entry-id to pick another"
        )
    chosen = legacy[0]
    return str(chosen["entry_id"]), str(chosen.get("unique_id") or ""), dict(chosen.get("data") or {})


def _prepare_config_dir(storage_dir: Path) -> Path:
    """Copy the storage documents and this checkout's integration into a fresh config dir."""
    resolved = storage_dir.resolve()
    config_dir = Path(tempfile.mkdtemp(prefix="loxone-dry-run-"))
    if resolved == config_dir.resolve():  # defensive: never operate in place
        msg = "the storage directory is the temp directory - refusing"
        raise SystemExit(msg)
    (config_dir / ".storage").mkdir()
    for key in STORAGE_KEYS:
        shutil.copy(_document(resolved, key), config_dir / ".storage" / key)  # core reads the suffix-less name
    (config_dir / "custom_components").mkdir()
    shutil.copytree(REPO_INTEGRATION, config_dir / "custom_components" / "loxone_miniserver")
    return config_dir


async def _run_flow(
    hass: HomeAssistantish,
    entry_id: str,
    url_host: str | None,
    url_port: int | None,
    credential: str,
) -> Any:
    """Point the stored legacy credentials at the fake and drive the real takeover flow."""
    from homeassistant.config_entries import SOURCE_USER  # noqa: PLC0415

    legacy = hass.config_entries.async_get_entry(entry_id)
    if legacy is None:
        msg = "core did not load the legacy entry from the copied storage"
        raise SystemExit(msg)
    legacy_v5 = 5
    stored = dict(legacy.data) if legacy.version == legacy_v5 else dict(legacy.options)
    stored.update({"host": url_host, "port": url_port, "password": credential})
    if legacy.version == legacy_v5:
        hass.config_entries.async_update_entry(legacy, data=stored)
    else:
        hass.config_entries.async_update_entry(legacy, options=stored)

    result = await hass.config_entries.flow.async_init("loxone_miniserver", context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "takeover_select"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"legacy_entry": entry_id})
    if result["type"] != "form" or result["step_id"] != "takeover_confirm":
        print(f"the flow stopped at {result!r} before the confirm step")
        return None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    if result["type"] != "create_entry":
        print(f"the confirm step did not create the entry: {result!r}")
        return None
    entry = result["result"]
    await hass.async_block_till_done()
    return entry


def _print_report(hass: HomeAssistantish, entry: Any, fake_serial: str, legacy_host: object) -> None:
    """Print what the finished takeover reports - the same lists the UI shows."""
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415
    from homeassistant.helpers import entity_registry as er  # noqa: PLC0415
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    moved_entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    moved_devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    record: dict[str, Any] = dict(entry.data.get("takeover") or {})

    print(f"entry state: {entry.state}")
    print(f"devices continued: {len(moved_devices)}  entities continued: {len(moved_entities)}")
    print(f"options carried:   {dict(entry.options)}")
    print(f"dropped options:   {record.get('dropped_options', 'n/a')}")
    print(f"phase:             {record.get('phase')}")
    for key in ("not_moved", "collisions", "not_continued"):
        rows = record.get(key) or []
        print(f"{key} ({len(rows)}):")
        for row in sorted(map(str, rows)):
            print(f"  - {row}")
    review = ir.async_get(hass).issues.get(("loxone_miniserver", f"takeover_review_{entry.entry_id}"))
    findings = str((review.translation_placeholders or {}).get("findings")) if review else "(none)"
    print(f"review findings:\n{findings}")
    print(f"legacy host (masked): {_mask(legacy_host)}  serial (masked): {_mask(fake_serial)}")
    print("nothing outside the temp directory was written; the copy above is the rehearsal result")


async def _run(args: argparse.Namespace) -> int:
    from aioloxone.testing import FakeMiniserverConfig, run_fake_miniserver  # noqa: PLC0415
    from homeassistant.core import HomeAssistant  # noqa: PLC0415

    logging.basicConfig(level=logging.CRITICAL)
    structure: dict[str, Any] = json.loads(args.structure_file.read_text("utf-8"))
    entry_id, stored_serial, data = _read_legacy_entry(args.storage_dir, args.legacy_entry_id)
    config_dir = _prepare_config_dir(args.storage_dir)

    ms_info: dict[str, Any] = structure.get("msInfo") or {}
    fake_config = FakeMiniserverConfig(
        structure=structure,
        # the fake answers JN with this; the confirm step refuses another serial,
        # so it must be the stored one when the structure export is older
        serial=str(ms_info.get("serialNr") or stored_serial),
        username=str(data.get("username") or "test"),
        credential=str(data.get("password") or "test"),
    )
    async with run_fake_miniserver(fake_config) as fake:
        url = urlparse(str(fake.url))
        hass = HomeAssistant(str(config_dir))
        hass.config.skip_pip = True
        try:
            await _boot(hass)
            entry = await _run_flow(hass, entry_id, url.hostname, url.port, fake_config.credential)
            if entry is None:
                return 1
            await hass.async_block_till_done()  # CREATE_ENTRY already scheduled the real setup
            _print_report(hass, entry, fake_config.serial, data.get("host"))
        finally:
            with contextlib.suppress(Exception):
                await hass.async_stop()
            if args.keep_temp:
                print(f"temp config dir kept: {config_dir}")
            else:
                await asyncio.to_thread(lambda: shutil.rmtree(config_dir, ignore_errors=True))
    return 0


async def _boot(hass: HomeAssistantish) -> None:
    """Load registries and stored config entries - the part of a boot this rehearsal needs.

    Deliberately not ``bootstrap.async_setup_hass``: that installs every
    default integration (assist, weather, ...) a rehearsal never looks at.
    What remains is exactly what a real boot runs for the storage documents:
    ``loader.async_setup`` plus ``async_load_base_functionality`` (registries,
    stored config entries, restore state; ``core:bootstrap.py``).
    """
    from homeassistant import bootstrap, loader  # noqa: PLC0415
    from homeassistant.config_entries import ConfigEntries  # noqa: PLC0415
    from homeassistant.setup import async_setup_component  # noqa: PLC0415

    loader.async_setup(hass)
    hass.config_entries = ConfigEntries(hass, {})  # what bootstrap.async_setup installs
    if not await bootstrap.async_load_base_functionality(hass):
        msg = "core did not load the copied storage - is it a readable .storage directory?"
        raise SystemExit(msg)
    # the aiohttp client's resolver (2026) reads the network component; without
    # a full bootstrap it is not loaded, and the flow's connection test needs it.
    if not await async_setup_component(hass, "network", {}):
        msg = "core's network component did not come up"
        raise SystemExit(msg)
    await hass.async_block_till_done()


def main(argv: list[str] | None = None) -> int:
    """Parse args and run the rehearsal."""
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
