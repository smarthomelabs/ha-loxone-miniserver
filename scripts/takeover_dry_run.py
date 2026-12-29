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
``data.takeover`` and the review issue the owner would see in the UI. The
findings in that review are real: the automation and script components are
set up over the backup's ``configuration.yaml``/``automations.yaml``/
``scripts.yaml``/``blueprints`` and UI-automation storage, so C.5's scanner
sees what the takeover would strand (a component that fails to load is
printed, never silently skipped). It writes nothing outside the temp
directory — the real ``.storage`` is opened read-only and Home Assistant's
own writes land in the copy.

It contacts nothing but the loopback fake, and that is enforced, not hoped
for: every other ``loxone`` / ``loxone_miniserver`` config entry in the copy
is disabled (and its host rewritten to loopback) before core loads the
storage, a process-wide audit hook refuses every socket connect, DNS lookup,
send and non-loopback bind that would leave ``127.0.0.1`` (``getaddrinfo``,
the ``gethostbyname``/``getnameinfo`` helpers, ``sendto`` and ``sendmsg``
included), aiohttp's c-ares resolver is swapped for the threaded one so its
lookups go through the guarded path too, and core's mDNS resolver is replaced
with a plain threaded one so no 5353 listener appears. ``http`` is set up —
the taken-over entry's ``camera``/``media_player`` platforms
require it — bound to ``127.0.0.1`` on a free port, never ``0.0.0.0``; the
``network`` and ``zeroconf`` integrations are never loaded, so nothing
listens on the LAN.

``--i-made-a-copy`` is the owner's promise, and the script adds its own
checks against the shapes a live install is recognisable by: it refuses a
``/config`` or ``/homeassistant`` path, a ``.ha_run.lock`` another process
holds, a ``.HA_RESTORE`` marker, core documents written in the last ten
minutes (unless ``--allow-recent`` says the copy was made just now) and any
symlink among the inputs, the storage directory itself included — every
check and every read runs on the resolved path, never on a link that could
point at the live install. These checks only ever refuse; a copy is not
always tellable from the live thing. What a live input the checks cannot
recognise still costs is not a write — the rehearsal only ever works on its
own temp copy — but a torn read: a core document read while Home Assistant
is mid-write, or a document read through a link that points at the original.
If anything here surprises you, that result is the answer for the copy, and
the copy is what you fix before upgrading.

Nothing identifying is printed: hosts are masked completely (a tail of an IP
is still an address), serials and ids only ever to their last characters, and
a refused flow step prints type/step_id/reason/errors - never the flow result, whose
placeholders carry the legacy title with its host (AGENTS.md rule 2). Entity
ids are the owner's own, printed for the owner running this on their own
machine.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import errno
import json
import logging
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import urlparse

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant as HomeAssistantish

REPO_INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "loxone_miniserver"
STORAGE_KEYS = ("core.config_entries", "core.entity_registry", "core.device_registry")
LEGACY_DOMAIN = "loxone"
NEW_DOMAIN = "loxone_miniserver"
_MASK_KEEP = 4
_EMPTY_CONFIG: dict[str, Any] = {}

#: Every socket event the loopback guard looks at. Anything that could put a
#: byte on another interface (connect, DNS of any flavour, a send that names
#: a foreign peer, a bind that is not loopback) is refused; AF_UNIX sockets
#: pass. ``socket.sendmsg`` and the ``gethostbyname*``/``getnameinfo`` helpers
#: are checked too: they bypass ``getaddrinfo`` and would otherwise be holes
#: in this promise (review round 2, M4). ``socket.gethostbyname_ex`` fires the
#: ``socket.gethostbyname`` event in CPython; both names are listed anyway.
_GUARD_EVENTS = frozenset(
    {
        "socket.connect",
        "socket.bind",
        "socket.sendto",
        "socket.sendmsg",
        "socket.getaddrinfo",
        "socket.gethostbyname",
        "socket.gethostbyname_ex",
        "socket.gethostbyaddr",
        "socket.getnameinfo",
    }
)
#: Events whose audited first argument is the host name or address itself.
_HOSTNAME_EVENTS = frozenset(
    {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex", "socket.gethostbyaddr"}
)
_LOOPBACK_NAMES = frozenset({"", "127.0.0.1", "::1", "localhost"})


def _is_loopback_host(host: object) -> bool:
    """True for a loopback or all-local address (``localhost`` and the 127/8 and ::1 forms)."""
    text = str(host)
    if text in _LOOPBACK_NAMES:
        return True
    try:
        import ipaddress  # noqa: PLC0415

        return ipaddress.ip_address(text).is_loopback
    except ValueError:
        return False


def _install_loopback_guard() -> None:
    """Refuse, process-wide, every socket call that would leave the loopback interface.

    ``sys.addaudithook`` cannot be removed once installed, so this is the hard
    promise the header makes: whatever any integration decides to do with the
    copied storage, no DNS lookup of a house name, no connect to a LAN address
    and no mDNS multicast leaves this process. The fake Miniserver, the loopback
    listener in the test and Home Assistant's own sockets on ``127.0.0.1`` pass.
    The refused host is never named in the error (review round 2, L7): the
    message can reach a log, and a house name is owner-private (AGENTS.md rule 2).
    """

    def _guard(event: str, args: tuple[Any, ...]) -> None:
        if event not in _GUARD_EVENTS:
            return
        if event in _HOSTNAME_EVENTS:
            host = args[0]
            if not _is_loopback_host(host):
                msg = f"takeover dry run: DNS lookup of {_mask_host(host)} refused (loopback only)"
                raise OSError(errno.EACCES, msg)  # errno set: aiohttp prints strerror, not [None]
            return
        if event == "socket.getnameinfo":
            address = args[0]
            if isinstance(address, tuple) and not _is_loopback_host(address[0]):
                msg = f"takeover dry run: {event} for {_mask_host(address[0])} refused (loopback only)"
                raise OSError(errno.EACCES, msg)
            return
        address = args[1]  # (sock, address) for connect, bind, sendto and sendmsg
        if not isinstance(address, tuple):  # AF_UNIX, or sendto on a connected socket
            return
        host = address[0]
        if event == "socket.bind" and host in ("127.0.0.1", "::1"):
            return
        if event != "socket.bind" and _is_loopback_host(host):
            return
        msg = f"takeover dry run: {event} to {_mask_host(host)} refused (loopback only)"
        raise OSError(errno.EACCES, msg)

    sys.addaudithook(_guard)


def _force_threaded_resolver() -> None:
    """Make aiohttp resolve names through the guarded path, never through c-ares.

    ``aiohttp.resolver.DefaultResolver`` is ``AsyncResolver`` (pycares/c-ares),
    which sends DNS over C-level sockets no audit hook can see (review round 2,
    M4). The threaded resolver resolves via ``loop.getaddrinfo``, which fires
    the ``socket.getaddrinfo`` event the guard above checks. Both names are
    set because ``aiohttp.connector`` imported the symbol into its own module.
    """
    import aiohttp.connector  # noqa: PLC0415
    import aiohttp.resolver  # noqa: PLC0415

    aiohttp.resolver.DefaultResolver = aiohttp.resolver.ThreadedResolver
    aiohttp.connector.DefaultResolver = aiohttp.resolver.ThreadedResolver  # type: ignore[attr-defined]  # not re-exported, but used from there


def _neutralise_other_entries(config_dir: Path, chosen_entry_id: str) -> list[str]:
    """In the COPY, disable every loxone/loxone_miniserver entry but the one under test.

    Core sets up stored config entries while loading the registries; a second
    Miniserver entry in the storage would otherwise log into its stored host
    while the rehearsal runs. Disabling it (and pointing its host at loopback)
    in the copied document is what keeps the promise for the entries the dry
    run does not exercise; the audit guard is the backstop.
    """
    path = config_dir / ".storage" / "core.config_entries"
    document: dict[str, Any] = json.loads(path.read_text("utf-8"))
    touched: list[str] = []
    for entry in document["data"]["entries"]:
        if entry.get("domain") not in (LEGACY_DOMAIN, NEW_DOMAIN) or entry.get("entry_id") == chosen_entry_id:
            continue
        if not entry.get("disabled_by"):
            entry["disabled_by"] = "user"
        for section in ("data", "options"):
            stored = entry.get(section)
            if isinstance(stored, dict) and "host" in stored:
                stored["host"] = "127.0.0.1"
        touched.append(str(entry.get("entry_id")))
    path.write_text(json.dumps(document), encoding="utf-8")
    return touched


def _mask(value: object) -> str:
    """Show only the tail of a serial or id - never of an address (see :func:`_mask_host`)."""
    text = str(value)
    return f"…{text[-_MASK_KEEP:]}" if len(text) > _MASK_KEEP else "…"


def _mask_host(value: object) -> str:
    """A host is masked completely: the tail of an IP or name still points at the house (review L1)."""
    return "…masked…" if str(value) else "…"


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
    parser.add_argument(
        "--allow-recent",
        action="store_true",
        help="accept storage documents modified in the last 10 minutes (a copy made just now)",
    )
    args = parser.parse_args(argv)
    if not args.i_made_a_copy:
        parser.error("--i-made-a-copy is required: rehearse on a copy, never on a live install")
    return args


#: Where a live Home Assistant Container keeps its config, and the freshness
#: below which the rehearsal calls its input live (review round 1, M4).
LIVE_CONFIG_DIRS = (Path("/config"), Path("/homeassistant"))
RECENT_SECONDS = 600.0


def _refuse_live_input(args: argparse.Namespace) -> Path:
    """Refuse an input that looks like a running install rather than a copy.

    The flag ``--i-made-a-copy`` is the owner's promise; these checks are the
    script's own protection, and they only refuse, they never assure: a copy
    cannot always be told from the live thing, so what they catch is named
    and refused outright. One helper per shape, in order of what each one
    catches - see their docstrings. Returns the RESOLVED storage directory:
    every check below and every later read runs on that path, never on a
    link that could redirect it elsewhere (review round 2, M1).
    """
    storage_dir: Path = args.storage_dir
    if storage_dir.is_symlink():
        msg = f"{storage_dir} is a symlink - a link points at the original, live files; copy the real directory"
        raise SystemExit(msg)
    resolved = storage_dir.resolve()
    _refuse_live_paths(resolved)
    _refuse_held_lock(resolved.parent)
    _refuse_restore_marker(resolved.parent)
    _refuse_recent_documents(resolved, allow_recent=args.allow_recent)
    _refuse_symlinks(args, storage_dir=resolved)
    return resolved


def _refuse_live_paths(storage_dir: Path) -> None:
    """The container's own config paths are never a copy."""
    for path in (storage_dir, storage_dir.resolve()):
        if path.parent in LIVE_CONFIG_DIRS:
            msg = f"{path} is inside {path.parent} - that is a live container path, rehearse on a copy"
            raise SystemExit(msg)


def _refuse_held_lock(config_dir: Path) -> None:
    """A ``.ha_run.lock`` another process holds is a running Home Assistant's own flock.

    The lock and its flags are exactly what ``homeassistant/runner.py`` takes.
    """
    import fcntl  # noqa: PLC0415

    lock = config_dir / ".ha_run.lock"
    if not lock.exists():
        return
    with lock.open("a+") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as err:
            msg = f"{lock} is locked ({err.strerror}) - a Home Assistant is running on this directory"
            raise SystemExit(msg) from err
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _refuse_restore_marker(config_dir: Path) -> None:
    """``.HA_RESTORE`` marks a restore writing this very directory right now."""
    if (config_dir / ".HA_RESTORE").exists():
        msg = f"{config_dir} holds .HA_RESTORE - a restore is in progress here, rehearse on a copy"
        raise SystemExit(msg)


def _refuse_recent_documents(storage_dir: Path, *, allow_recent: bool) -> None:
    """A core document written minutes ago is a running install flushing its registries."""
    import time  # noqa: PLC0415

    if allow_recent:
        return
    now = time.time()
    for document in _input_documents(storage_dir):
        if now - document.stat().st_mtime < RECENT_SECONDS:
            msg = (
                f"{document.name} was written less than {RECENT_SECONDS:.0f} s ago - this may be a live "
                "install; rehearse on a copy, or pass --allow-recent if you made it just now"
            )
            raise SystemExit(msg)


def _refuse_symlinks(args: argparse.Namespace, *, storage_dir: Path) -> None:
    """A symlink copies nothing: it points at the original, live file.

    Covers the named inputs and every link inside the storage directory:
    a core document core would flush live can sit behind a link here too
    (review round 2, M1). Runs on the resolved directory: a link one level
    up must not smuggle a different `.storage` past the checks.
    """
    config_dir = storage_dir.parent
    candidates = [*_input_documents(storage_dir), *(config_dir / name for name in USER_CONFIG_FILES)]
    if storage_dir.is_dir():
        candidates += [p for p in storage_dir.iterdir() if p.is_symlink()]
    if args.structure_file.is_symlink():
        candidates.append(args.structure_file)
    blueprints = config_dir / "blueprints"
    if blueprints.is_dir():
        candidates += [p for p in blueprints.rglob("*") if p.is_symlink()]
    for candidate in candidates:
        if candidate.is_symlink():
            msg = f"{candidate} is a symlink - a link points at the original file; copy real files"
            raise SystemExit(msg)


def _input_documents(storage_dir: Path) -> list[Path]:
    """Every storage document the rehearsal would read, as it names them."""
    found: list[Path] = []
    for key in (*STORAGE_KEYS, *OPTIONAL_STORAGE_KEYS):
        document = _optional_document(storage_dir, key)
        if document is not None:
            found.append(document)
    return found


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


#: YAML sources the C.5 scanner needs: without these loaded, its "findings"
#: line can only ever say none (review round 1, H2).
USER_CONFIG_FILES = ("configuration.yaml", "automations.yaml", "scripts.yaml", "secrets.yaml")
#: The UI-automation/-script storage documents, copied when the install has them.
OPTIONAL_STORAGE_KEYS = ("automation", "script")
#: The area/label/floor/category registries and the core config (unit system):
#: without them area seeding and unit conversion can differ from the real
#: takeover (review L5). Copied when the install has them.
CONTEXT_STORAGE_KEYS = (
    "core.area_registry",
    "core.label_registry",
    "core.floor_registry",
    "core.category_registry",
    "core.config",
)


def _copy_included_yaml(source_dir: Path, config_dir: Path) -> None:
    """Copy every YAML the config can ``!include`` that the fixed list did not copy."""
    # Every other YAML the config can !include (sensors.yaml, a groups/ folder,
    # ...): without them the YAML scan of the copy misses a ``platform: loxone``
    # block that the real takeover finds (WP-C.7 review round 3, R3-M1). Hidden
    # folders, .storage, custom_components and deps are not config.
    skip = {".storage", "custom_components", "deps", "tts", "www", "backups"}
    own = config_dir.resolve()
    for source in list(source_dir.rglob("*")):  # listed first: the copy may sit inside the input
        if source.resolve().is_relative_to(own):
            continue
        relative = source.relative_to(source_dir)
        if relative.parts[0] in skip or any(part.startswith(".") for part in relative.parts):
            continue
        if source.suffix not in {".yaml", ".yml"} or source.is_symlink() or not source.is_file():
            continue
        target = config_dir / relative
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, target)


def _prepare_config_dir(storage_dir: Path) -> Path:
    """Copy the storage documents, the YAML config files and this checkout's integration into a fresh config dir.

    A failure anywhere in the copy removes the half-built directory again:
    it already holds the backup's secrets, and the caller's cleanup only
    takes ownership of the directory once this function returns (WP-C.7
    review round 3, finding R3-L2: an unreadable file under ``packages/``
    left an unscrubbed temp copy in ``$TMPDIR``).
    """
    resolved = storage_dir.resolve()
    config_dir = Path(tempfile.mkdtemp(prefix="loxone-dry-run-"))
    if resolved == config_dir.resolve():  # defensive: never operate in place
        shutil.rmtree(config_dir, ignore_errors=True)
        msg = "the storage directory is the temp directory - refusing"
        raise SystemExit(msg)
    try:
        (config_dir / ".storage").mkdir()
        for key in (*STORAGE_KEYS, *OPTIONAL_STORAGE_KEYS, *CONTEXT_STORAGE_KEYS):
            source = _optional_document(resolved, key)
            if source is not None:
                shutil.copy(source, config_dir / ".storage" / key)  # core reads the suffix-less name
        for name in USER_CONFIG_FILES:
            source = resolved.parent / name
            if source.is_file():
                shutil.copy(source, config_dir / name)
        for dir_name in ("blueprints", "packages"):
            source = resolved.parent / dir_name
            if source.is_dir():
                shutil.copytree(source, config_dir / dir_name)
        _copy_included_yaml(resolved.parent, config_dir)
        (config_dir / "custom_components").mkdir()
        shutil.copytree(REPO_INTEGRATION, config_dir / "custom_components" / "loxone_miniserver")
    except BaseException:
        shutil.rmtree(config_dir, ignore_errors=True)
        raise
    return config_dir


def _optional_document(storage_dir: Path, key: str) -> Path | None:
    """One storage document's path, or ``None`` when this install simply has no such document."""
    for candidate in (storage_dir / key, storage_dir / f"{key}.json"):
        if candidate.is_file():
            return candidate
    return None


def _automation_script_config(storage_dir: Path) -> dict[str, Any]:
    """The ``automation`` and ``script`` config of the backup, parsed where core would read it.

    Parsed from the **original** files (read-only) so ``!include`` and
    ``!include_dir_*`` resolve exactly as they do on the owner's machine; the
    copy in the temp dir is for inspection. ``!secret`` deliberately resolves
    to the secret's **name**, never its value: the secrets argument is a
    plain dict, so core's lookup falls back to the requested name (review
    round 2, L6). That is harmless for the scan - C.5 matches service names,
    entity ids and structure, not secret values - and keeps the backup's
    secret values out of every parsed document and every printed finding.
    Without a ``configuration.yaml`` the two YAML files are read directly,
    the way core's own default configuration includes them. A file that does
    not parse is reported and skipped: the rehearsal continues, because on
    the real machine that file stops the restart anyway and its findings
    would come after the takeover.
    """
    from homeassistant.util.yaml import load_yaml  # noqa: PLC0415

    def _load(path: Path) -> Any:
        try:
            return load_yaml(path, secrets=cast("Any", _secrets(storage_dir.parent)))
        except Exception as err:  # noqa: BLE001 - any YAML error is the owner's input, reported not fatal
            print(f"{path.name} did not parse ({type(err).__name__}: {err}); the scanner cannot see it")
            return None

    conf: dict[str, Any] = {}
    main = storage_dir.parent / "configuration.yaml"
    if main.is_file():
        loaded = _load(main)
        if isinstance(loaded, dict):
            conf.update(loaded)
    for key, file_name in (("automation", "automations.yaml"), ("script", "scripts.yaml")):
        if key in conf:
            continue
        direct = storage_dir.parent / file_name
        if direct.is_file():
            conf[key] = _load(direct)
    return conf


def _secrets(config_dir: Path) -> dict[str, Any]:
    """The backup's ``secrets.yaml`` values, used for parsing only and never printed."""
    from homeassistant.util.yaml import load_yaml  # noqa: PLC0415

    path = config_dir / "secrets.yaml"
    if not path.is_file():
        return {}
    try:
        loaded = load_yaml(path)
    except Exception:  # noqa: BLE001 - an unparsable secrets file fails the includes that need it, reported there
        return {}
    return loaded if isinstance(loaded, dict) else {}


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
        # never result!r: a flow step carries the legacy entry's title, whose
        # default is "PyLoxone (<host>)" - the real host (review L1)
        # reason is a translation key, safe to print; an abort carries it and
        # neither step_id nor errors, so without it the owner reads nothing
        # actionable (review round 2, L5)
        print(
            f"the flow stopped before the confirm step: type={result['type']} "
            f"step_id={result.get('step_id')} reason={result.get('reason')} errors={result.get('errors')}"
        )
        return None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    if result["type"] != "create_entry":
        print(
            f"the confirm step did not create the entry: type={result['type']} "
            f"reason={result.get('reason')} errors={result.get('errors')}"
        )
        return None
    entry = result["result"]
    await hass.async_block_till_done()
    return entry


def _legacy_snapshot(config_dir: Path, legacy_entry_id: str) -> tuple[set[str], set[str]]:
    """The entity ids and device ids the COPIED storage assigns to the legacy entry.

    Taken before core loads anything, so the report can say how many of
    exactly these moved (review L4): counting "what is on the new entry now"
    also counts freshly created entities and wobbles with platform timing.
    """
    entities: set[str] = set()
    devices: set[str] = set()
    entity_doc: dict[str, Any] = json.loads((config_dir / ".storage" / "core.entity_registry").read_text("utf-8"))
    for item in entity_doc["data"]["entities"]:
        if item.get("config_entry_id") == legacy_entry_id and isinstance(item.get("entity_id"), str):
            entities.add(str(item["entity_id"]))
    path = config_dir / ".storage" / "core.device_registry"
    if path.is_file():
        device_doc: dict[str, Any] = json.loads(path.read_text("utf-8"))
        for item in device_doc["data"]["devices"]:
            single = item.get("config_entry_id")  # storage 3.4 names one; current core names a list
            holders = item.get("config_entries") or ([] if single is None else [single])
            if legacy_entry_id in holders:
                devices.add(str(item.get("id")))
    return entities, devices


async def _print_report(
    hass: HomeAssistantish,
    entry: Any,
    fake_serial: str,
    legacy_host: object,
    snapshot: tuple[set[str], set[str]],
) -> None:
    """Print what the finished takeover reports - the same lists the UI shows."""
    from custom_components.loxone_miniserver.compat.takeover.scanner import async_review_details  # noqa: PLC0415
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415
    from homeassistant.helpers import entity_registry as er  # noqa: PLC0415
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    moved_entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    moved_devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    record: dict[str, Any] = dict(entry.data.get("takeover") or {})
    snapshot_entities, snapshot_devices = snapshot
    moved_now = {item.entity_id for item in moved_entities} & snapshot_entities
    moved_dev_now = {str(item.id) for item in moved_devices} & snapshot_devices

    print(f"entry state: {entry.state}")
    print(
        f"devices continued (moved): {len(moved_dev_now)} of {len(snapshot_devices)}  "
        f"entities continued (moved): {len(moved_now)} of {len(snapshot_entities)}"
    )
    extra = len(moved_entities) - len(moved_now)
    if extra:
        print(f"fresh entities on the new entry: {extra} (created by the platform, not moved; count may settle)")
    print(f"options carried:   {dict(entry.options)}")
    print(f"dropped options:   {record.get('dropped_options', 'n/a')}")
    print(f"phase:             {record.get('phase')}")
    for key in ("not_moved", "collisions", "not_continued"):
        rows = record.get(key) or []
        print(f"{key} ({len(rows)}):")
        for row in sorted(map(str, rows)):
            print(f"  - {row}")
    # the issue itself names nothing, so this prints what its repair form shows
    review = ("loxone_miniserver", f"takeover_review_{entry.entry_id}") in ir.async_get(hass).issues
    findings = (await async_review_details(hass, entry))["findings"] if review else "(none)"
    print(f"review findings:\n{findings}")
    # every other repair the takeover raised, above all yaml_config_present:
    # it is the answer to "does my configuration.yaml still carry legacy YAML"
    # and printing only the review issue hid it (review round 2, M2)
    own_issues = sorted(
        (
            issue
            for (domain, issue_id), issue in ir.async_get(hass).issues.items()
            if domain == NEW_DOMAIN and issue_id != f"takeover_review_{entry.entry_id}"
        ),
        key=lambda issue: issue.issue_id,
    )
    print(f"other issues raised ({len(own_issues)}):")
    for issue in own_issues:
        safe_id = issue.issue_id.replace(entry.entry_id, _mask(entry.entry_id))
        severity = issue.severity.value if issue.severity else "unknown"
        print(f"  - {issue.domain}:{safe_id} ({severity})")
    platforms = [c for c in ("camera", "media_player") if c in hass.config.components]
    print(f"platform components set up: {', '.join(platforms) if platforms else 'none'}")
    print(f"legacy host: {_mask_host(legacy_host)}  serial (masked): {_mask(fake_serial)}")
    print("nothing outside the temp directory was written; the copy above is the rehearsal result")


#: The words that mark a credential in a storage field name. Four fixed key
#: names missed the shapes real documents hold - ``access_token``,
#: ``refresh_token``, ``client_secret``, a PIN, a nested ``password``
#: (WP-C.7 review round 3, finding R3-L3) - so names are split into words
#: (``_``/``-``/camelCase) and any credential word marks the field. Whole words,
#: not substrings: ``spin`` or ``pinned`` is no PIN (WP-C.11 review, C11-L1).
CREDENTIAL_WORDS = frozenset(
    {"pass", "passwd", "password", "token", "secret", "key", "apikey", "pin", "webhook", "credential", "credentials"}
)
#: Field names that hold a credential word but are structure Home Assistant
#: needs to load the copy: every storage document's ``key``, the entity
#: registry's ``translation_key`` (read without a fallback), ``discovery_keys``
#: (WP-C.11 review, C11-L1).
STRUCTURAL_NAMES = frozenset({"key", "translation_key", "discovery_keys"})


def _name_words(name: str) -> list[str]:
    """Split a field name into lowercase words on ``_``, ``-``, ``.`` and camelCase."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    return [word for word in re.split(r"[_\-.\s]+", spaced.lower()) if word]


def _is_credential_name(name: str) -> bool:
    """Whether a storage field name marks a credential (never a structural name)."""
    return name not in STRUCTURAL_NAMES and any(word in CREDENTIAL_WORDS for word in _name_words(name))


def _scrub_node(node: Any) -> int:
    """Remove every credential-named field below *node*, in place; return the count."""
    if isinstance(node, dict):
        found = [name for name in node if isinstance(name, str) and _is_credential_name(name)]
        for name in found:
            node.pop(name)
        return len(found) + sum(_scrub_node(value) for value in node.values())
    if isinstance(node, list):
        return sum(_scrub_node(item) for item in node)
    return 0


def _scrub_credentials(config_dir: Path) -> None:
    """Strip credentials from a ``--keep-temp`` copy, and say what it does not cover.

    The kept folder is meant to be shown around (issue reports!), and the
    storage documents carry the Miniserver credential and token of every
    entry the backup held - a foreign ``api_key`` or ``access_token`` too.
    Every JSON document under ``.storage`` is walked recursively and every
    field whose name holds one of :data:`CREDENTIAL_WORDS` as a whole word
    is removed (structural names excepted). Every ``secrets.yaml`` was copied only so
    ``!secret`` resolves while the rehearsal parses the YAML; nothing reads
    it afterwards, so it is removed as well. The rehearsal already ran; the
    values have no further use in the copy. What no scrub touches is the
    YAML the owner wrote: ``configuration.yaml`` and the included files are
    kept verbatim, so an inline password there survives - the printed note
    says so instead of promising more (finding R3-L3).
    """
    # Every secrets.yaml, not only the top one: HA reads them from subfolders
    # too (packages/secrets.yaml) - WP-C.11 review, C11-L2.
    secrets_removed = False
    for secrets in sorted(config_dir.rglob("secrets.yaml")):
        if "custom_components" in secrets.relative_to(config_dir).parts:
            continue
        with contextlib.suppress(OSError):
            secrets.unlink()
            secrets_removed = True
    storage = config_dir / ".storage"
    stripped = 0
    documents = 0
    for document_path in sorted(storage.glob("*")) if storage.is_dir() else []:
        try:
            parsed: Any = json.loads(document_path.read_text("utf-8"))
        except OSError, ValueError:  # not a JSON document: its bytes hold no JSON fields to pop
            continue
        documents += 1
        stripped += _scrub_node(parsed)
        with contextlib.suppress(OSError):
            document_path.write_text(json.dumps(parsed), encoding="utf-8")
    extra = "; secrets.yaml removed" if secrets_removed else ""
    print(f"kept copy: {stripped} credential field(s) removed from its {documents} storage documents{extra}")
    print(
        "kept copy: the copied YAML (configuration.yaml and the files it includes) is"
        " NOT scrubbed - check it for inline credentials before sharing"
    )


async def _run(args: argparse.Namespace) -> int:
    from aioloxone.testing import FakeMiniserverConfig, run_fake_miniserver  # noqa: PLC0415
    from homeassistant.core import HomeAssistant  # noqa: PLC0415

    _install_loopback_guard()  # nothing may leave the loopback interface from here on
    _force_threaded_resolver()  # and aiohttp DNS goes through the guarded path (review round 2, M4)
    # and nothing runs at all against a live-looking input; from here on the
    # RESOLVED path is the only input path any code sees (review round 2, M1)
    storage_dir = _refuse_live_input(args)
    logging.basicConfig(level=logging.CRITICAL)
    structure: dict[str, Any] = json.loads(args.structure_file.read_text("utf-8"))
    entry_id, stored_serial, data = _read_legacy_entry(storage_dir, args.legacy_entry_id)
    config_dir = _prepare_config_dir(storage_dir)
    hass: HomeAssistantish | None = None
    # from the first copied byte on, the temp dir is owned by this finally:
    # an early failure must not leave a temp copy with the backup's secrets (L3)
    try:
        neutralised = _neutralise_other_entries(config_dir, entry_id)
        if neutralised:
            print(f"other loxone entries in the copy were disabled for this run: {[_mask(x) for x in neutralised]}")
        snapshot = _legacy_snapshot(config_dir, entry_id)  # before core loads the copy: the denominator of "moved"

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
                await _boot(hass, storage_dir)
                entry = await _run_flow(hass, entry_id, url.hostname, url.port, fake_config.credential)
                if entry is None:
                    return 1
                await hass.async_block_till_done()  # CREATE_ENTRY already scheduled the real setup
                await _print_report(hass, entry, fake_config.serial, data.get("host"), snapshot)
            finally:
                # force=True flushes the stores first: a kept copy that still shows
                # the pre-takeover storage shows nothing worth keeping (review L4)
                with contextlib.suppress(Exception):
                    await hass.async_stop(force=True)
    finally:
        if args.keep_temp:
            _scrub_credentials(config_dir)
            print(f"temp config dir kept: {config_dir}")
        else:
            await asyncio.to_thread(lambda: shutil.rmtree(config_dir, ignore_errors=True))
    return 0


def _free_loopback_port() -> int:
    """One port nothing listens on right now, on loopback only."""
    import socket  # noqa: PLC0415

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


async def _setup_loopback_http(hass: HomeAssistantish) -> None:
    """Set up core's ``http`` bound to ``127.0.0.1`` on a free port (review round 2, M5).

    The taken-over entry forwards ``camera`` and ``media_player``,
    and those components require ``http``. Left on its defaults ``http`` binds
    ``0.0.0.0:8123``, the loopback guard refuses the bind and the three
    platforms silently fail - with logging at CRITICAL the owner would see a
    rehearsal that quietly differs from the real takeover. Bound to loopback
    they set up exactly as in the real takeover, and nothing listens off the
    machine: no ``network`` config, no mDNS, ``0.0.0.0`` stays refused.
    """
    from homeassistant.setup import async_setup_component  # noqa: PLC0415

    conf = {"http": {"server_host": ["127.0.0.1"], "server_port": _free_loopback_port()}}
    if not await async_setup_component(hass, "http", conf):
        print("scanner: http did not set up - camera/media_player findings are missing from the review")


async def _boot(hass: HomeAssistantish, storage_dir: Path) -> None:
    """Load registries and stored config entries - the part of a boot this rehearsal needs.

    Deliberately not ``bootstrap.async_setup_hass``: that installs every
    default integration (assist, weather, ...) a rehearsal never looks at.
    What remains is exactly what a real boot runs for the storage documents:
    ``loader.async_setup`` plus ``async_load_base_functionality`` (registries,
    stored config entries, restore state; ``core:bootstrap.py``).
    """
    from aiohttp.resolver import ThreadedResolver  # noqa: PLC0415
    from homeassistant import auth as ha_auth  # noqa: PLC0415
    from homeassistant import bootstrap, loader  # noqa: PLC0415
    from homeassistant.config_entries import ConfigEntries  # noqa: PLC0415
    from homeassistant.helpers import aiohttp_client  # noqa: PLC0415

    loader.async_setup(hass)
    hass.config_entries = ConfigEntries(hass, {})  # what bootstrap.async_setup installs
    # Core's own resolver is an mDNS responder that binds *:5353 and would
    # answer queries off the loopback interface. The rehearsal resolves nothing
    # by name (the fake is an IP), so hand core the plain threaded resolver:
    # no mDNS, no DNS, and the flow's connection test still works.
    # the annotation asks for core's mDNS wrapper; the connector only ever uses
    # the aiohttp resolver protocol (loop/lookup/close), which ThreadedResolver is
    hass.data[aiohttp_client.DATA_RESOLVER] = cast("aiohttp_client.HassAsyncDNSResolver", ThreadedResolver())
    if not await bootstrap.async_load_base_functionality(hass):
        msg = "core did not load the copied storage - is it a readable .storage directory?"
        raise SystemExit(msg)
    # auth after the registries (its store reads the device registry;
    # core_config.py:379 builds it in the same phase of a real boot) and
    # http after auth (http:auth.py async_setup_auth creates its system user
    # on it) - both before the flow, so the taken-over entry's platforms find
    # http set up exactly as in the real takeover (review round 2, M5)
    hass.auth = await ha_auth.auth_manager_from_config(hass, [{"type": "homeassistant"}], [])
    await _setup_loopback_http(hass)
    await _setup_scanner_inputs(hass, storage_dir)
    await hass.async_block_till_done()


async def _setup_scanner_inputs(hass: HomeAssistantish, storage_dir: Path) -> None:
    """Load the automation and script components over the copied config (review H2).

    C.5's scanner reads the LOADED configs, never files; without this the
    findings line could only ever say none. These two components use no
    network: the loopback guard stays satisfied. A component that refuses to
    set up is said out loud - findings from it would otherwise be silently
    missing. ``homeassistant: packages:`` is merged first with core's own
    merge, the way ``async_process_ha_config`` does it before any component
    sees the config, so packaged automations are scanned too (review round 2,
    M3).
    """
    from homeassistant import config as conf_util  # noqa: PLC0415
    from homeassistant.setup import async_setup_component  # noqa: PLC0415

    conf = _automation_script_config(storage_dir)
    core = conf.get("homeassistant")
    packages = core.get("packages") if isinstance(core, dict) else None
    if packages:
        conf = await conf_util.merge_packages_config(hass, conf, packages)
    for component in ("automation", "script"):
        if not await async_setup_component(hass, component, conf):
            print(f"scanner: {component} did not set up - its findings are missing from the review")


def main(argv: list[str] | None = None) -> int:
    """Parse args and run the rehearsal."""
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
