"""Diagnostics for one entry and one device, self-redacting through one path (WP-B.29).

**One redaction path, no hand list** (``foundation.md`` §10, CG-F12-9): every
payload that carries library data is serialised through
:func:`aioloxone.redaction.redacted_payload` (``to_jsonable(..., redact=True)``),
whose single rule set (``PERSONAL_FIELDS`` plus the module-private secret
table) is what keeps serial, Miniserver and project names, URLs, location,
user names and room/control names out. ``entry.data`` never reaches the
library, so it ships through an **allow-list** (:data:`_CONFIG_DATA_KEYS`): a
key nobody listed stays home, whatever a later release or a wrapping build
stores there. The options have one too (:data:`_OPTION_KEYS`), with the excluded
rooms, types and controls as counts; of an entity's own options, which any
integration can write to, only their number ships. Device payloads additionally run through
:func:`homeassistant.helpers.redact.async_redact_data` with the credential keys
of ``const.py``. Last, every payload has the hardware addresses inside its
strings replaced: the entry's own serial (``<serial>``), which the frozen hub
ids embed (``storage-layout.md`` §5), and the address of any other Miniserver:
a copied project's uuids carry one, and so do the hub ids a takeover kept from
a box that was replaced before it.

Home Assistant adds the domain's repair issues and the file name to the
download itself; nothing here can redact those.

NFC credential states are not redacted but **structurally absent**: the device
payload reads only states whose uuid the library's credential index does not
name (``StructureIndex.credential_state_uuids``, the five-name list of
``foundation.md`` §10).

Content (card goal 1): integration, library and Home Assistant versions,
firmware and Miniserver type, connection state and the public
``SessionStats`` counters plus the close code and unverified-write count the
health pass tracks, the token's validity as a *relative* time, the options, a
structure summary (type counts, the B.26 unsupported section, the Message
Center blocks), the rights picture the ``user_rights`` gate keeps out of the
issue registry (``LC-I.G10-1``), and the last health reply's counters
including the unknown children (``LC-A.12-6``).
"""

import logging
import re
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final, cast

import aioloxone
from aioloxone.protocol.timebase import loxone_time_to_2009_epoch
from aioloxone.redaction import redacted_payload
from aioloxone.structure import software_version_string
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_SSL, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.const import __version__ as ha_version
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.redact import async_redact_data
from homeassistant.loader import async_get_integration

from . import extension, health, unsupported
from .const import (
    ATTR_DEVICE_TYPE,
    ATTR_STATE_UUID,
    ATTR_UUID,
    CONF_ALARM_CODE_FORMAT,
    CONF_CLIMATE_AUTO_MODE,
    CONF_CREATE_AREAS,
    CONF_FAN_OVERRIDE_DURATION,
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    CONF_GENERATE_SCENES,
    CONF_TOKEN,
    CONF_TOKEN_RIGHTS,
    CONF_TOKEN_UNSECURE_PASSWORD,
    CONF_TOKEN_VALID_UNTIL,
    DOMAIN,
)
from .devices import hub_model
from .entity import static_attributes_of
from .hardware_ids import HARDWARE_ID
from .selective import stored_parts
from .serial import normalise_serial

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from aioloxone.controls.system import SysInfoNode
    from aioloxone.structure import Control, Structure
    from homeassistant.core import HomeAssistant

    from .runtime import LoxoneConfigEntry, LoxoneRuntime

_LOGGER = logging.getLogger(__name__)

#: The integration-owned keys ``async_redact_data`` strips: the credential
#: names of ``const.py`` themselves, not a hand-copied list (``foundation.md``
#: §10). The library hook covers library data; this is the safety net under the
#: device payload. ``valid_until`` is in too: the raw value is an absolute
#: moment that dates the install — the token section ships the relative reading
#: instead.
_INTEGRATION_CREDENTIAL_KEYS: Final = frozenset(
    {CONF_HOST, CONF_PASSWORD, CONF_TOKEN, CONF_TOKEN_VALID_UNTIL, CONF_USERNAME}
)

#: The only ``entry.data`` keys that ship: how the entry connects, never where,
#: as whom or from which install (``client_uuid``). The token's flags are in the
#: token section.
_CONFIG_DATA_KEYS: Final = (CONF_PORT, CONF_SSL, CONF_VERIFY_SSL)

#: The entry options that ship: switches and numbers this integration's own form offers.
_OPTION_KEYS: Final = (
    CONF_ALARM_CODE_FORMAT,
    CONF_CLIMATE_AUTO_MODE,
    CONF_CREATE_AREAS,
    CONF_FAN_OVERRIDE_DURATION,
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    CONF_GENERATE_SCENES,
)

#: Stand-in for a whole serial inside an id: the shape of the id survives, the
#: value does not (``storage-layout.md`` §5).
_SERIAL_PLACEHOLDER: Final = "<serial>"

#: Stand-in for any non-numeric state value: the state exists, its free-form
#: content (a name, a host, a log line) does not travel (``foundation.md`` §10).
_TEXT_STATE_MARKER: Final = "<text>"


def _redact_hardware_ids(value: Any, serial: str) -> Any:
    """Replace **every spelling** of a hardware address in every string key and value.

    ``async_redact_data`` redacts by key; an address also rides *inside*
    values — ``<serial>-health_reboot_reason`` ids, the
    ``(loxone_miniserver, <serial>)`` identifier, ``serial_number`` — so this
    one walk rewrites them all, keeping shapes and every other character.
    It ignores case and rewrites keys too (``storage-layout.md`` §5, F-2
    WP-H.1): a Message Center entry uuid ends ``…-ffff<serial>`` spelled the
    way the **device** writes it inside the uuid, which on the live box
    differs in case from ``probe.serial`` — an exact-match-only replacement
    left the serial in the download.

    A project created on another Miniserver keeps that box's address in its
    uuids, and a hub that was replaced leaves its serial in the ids of its
    registry rows. Each such address gets one numbered stand-in for the whole
    download, so two uuids of one origin still read as such.
    """
    stand_ins = {normalise_serial(serial): _SERIAL_PLACEHOLDER}
    pattern = re.compile(rf"{re.escape(serial)}|{HARDWARE_ID}", re.IGNORECASE)

    def stand_in(match: re.Match[str]) -> str:
        return stand_ins.setdefault(normalise_serial(match[0]), f"<hardware-id-{len(stand_ins)}>")

    return _scrub(value, lambda text: pattern.sub(stand_in, text))


def _scrub(value: Any, redact: Callable[[str], str]) -> Any:
    """One step of the walk: rewrite strings, descend dicts and lists."""
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {(redact(key) if isinstance(key, str) else key): _scrub(item, redact) for key, item in value.items()}
    if isinstance(value, list):
        return [_scrub(item, redact) for item in value]
    return value


def _redacted_control_payload(structure: Structure, control: Control) -> dict[str, Any]:
    """One control's structure entry through the one redaction hook.

    The entry is taken out of the **structure** payload: that is the walk in
    which the hook's owner resolution sees ``control.name`` / ``room.name`` /
    ``category.name`` as the personal fields of SR-7.5 they are. A control
    serialised bare is judged under its own class name (``Switch``, …) and
    keeps its name — a gap reported upstream, worked around *by using the
    structure path*, not by a second redactor here. ``details`` and any raw
    block are left out by the hook itself (CG-G10-6 rule 3).
    """
    payload = cast("dict[str, Any]", redacted_payload(structure))
    entry: dict[str, Any] = payload["all_controls"][control.uuid]
    return entry


def _options_section(entry: LoxoneConfigEntry) -> dict[str, Any]:
    """Return the known options, and how much is excluded instead of what."""
    options = entry.options
    return {
        **{key: options[key] for key in _OPTION_KEYS if key in options},
        "excluded": {part: len(keys) for part, keys in stored_parts(options).items()},
    }


def _token_section(entry: LoxoneConfigEntry) -> dict[str, Any]:
    """Token facts without the token: validity as a *relative* time and the flags.

    ``valid_until`` is Loxone seconds since 2009-01-01 UTC [D — contract
    §TokenData]; the absolute moment would date the install, so what ships is
    how long the token still lasts. ``token_rights`` stays raw and undecoded
    (CG-F12-4, ``LC-I.G10-1`` open): the rights picture is diagnostics
    content, never an issue.
    """
    data = entry.data
    now_2009 = loxone_time_to_2009_epoch(datetime.now(UTC))
    valid_until = data.get(CONF_TOKEN_VALID_UNTIL)
    seconds_left = valid_until - now_2009 if isinstance(valid_until, int) else None
    return {
        "valid_in_seconds": seconds_left,
        "unsecure_password": bool(data.get(CONF_TOKEN_UNSECURE_PASSWORD, False)),
        "token_rights": data.get(CONF_TOKEN_RIGHTS),
    }


def _structure_summary(structure: Structure) -> dict[str, Any]:
    """Type counts, the unsupported section (B.26) and the Message Center block ids."""
    counts: dict[str, int] = {}
    for control in structure.all_controls.values():
        counts[control.type] = counts.get(control.type, 0) + 1
    return {
        "control_count": len(structure.all_controls),
        "room_count": len(structure.rooms),
        "category_count": len(structure.categories),
        "type_counts": counts,
        "unsupported": unsupported.async_update_unsupported_debug(structure),
        "message_center_blocks": sorted(
            block.uuid_action or key for key, block in (structure.message_center or {}).items()
        ),
    }


def _child_counter(nodes: Sequence[SysInfoNode]) -> int | None:
    """Return the numeric ``n`` of a child's first node — the one attribute any source pins (``LC-A.12-6``)."""
    return nodes[0].counter("n") if nodes else None


def _health_section(entry: LoxoneConfigEntry) -> dict[str, Any]:
    """Return the health pass facts: counters, the last reply's children, the last errors."""
    state = health.health_state(entry)
    if state is None:
        return {"ran": False}
    sys_info = state.sys_info
    return {
        "ran": True,
        "poll_interval_seconds": health.HEALTH_POLL_INTERVAL.total_seconds(),
        "last_close_code": state.last_close_code,
        "slots_exhausted": state.slots_exhausted,
        "sys_info_refused": state.sys_info_refused,
        "unverified_writes": state.unverified_writes,
        "last_errors": [{"at": moment, "kind": kind} for moment, kind in state.last_errors],
        "unknown_children": list(state.unknown_children),
        "message_entries": [
            {"entry_uuid": message.entry_uuid, "severity": message.severity, "is_historic": message.is_historic}
            for message in state.message_entries
        ],
        "sys_info": None
        if sys_info is None
        else {
            # The root IP and Name are personal (library model docstring) and
            # stay out; of a child only its numeric ``n`` counter ships — the
            # rest of the attribute map is tag- and firmware-specific and no
            # source pins it number-only (review round 1, finding 2; unknown
            # tags ride ``unknown_children``, attributes never do).
            "version": sys_info.version,
            "known": {tag: _child_counter(nodes) for tag, nodes in sys_info.known_children.items() if nodes},
        },
    }


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: LoxoneConfigEntry) -> Mapping[str, Any]:
    """Return the entry's redacted diagnostics (``diagnostics`` rule, card goal 1)."""
    runtime = entry.runtime_data
    session = runtime.session
    stats = session.stats
    probe = session.probe
    integration = await async_get_integration(hass, DOMAIN)
    payload: dict[str, Any] = {
        "integration": {
            "domain": DOMAIN,
            "version": integration.version,
            "home_assistant": ha_version,
            "aioloxone": aioloxone.__version__,
        },
        "connection": {
            "state": session.state.name,
            "connected": runtime.connected,
            # probe.local is a LAN/URL value (personal like the cloud URL): the
            # facts that travel are the TLS state and the counters, not where
            # the box lives.
            "https_status": session.https_status,
            "token": _token_section(entry),
            "stats": {
                "messages_in": stats.messages_in,
                "messages_out": stats.messages_out,
                "bytes_in": stats.bytes_in,
                "bytes_out": stats.bytes_out,
                "reconnects": stats.reconnects,
                "refresh_failures": stats.refresh_failures,
                "seconds_since_keepalive": stats.seconds_since_keepalive,
            },
        },
        "miniserver": {
            "firmware": None if probe is None else software_version_string(probe.version),
            "type": hub_model(runtime.structure.ms_info.generation),
        },
        "config": {
            "data": {key: entry.data[key] for key in _CONFIG_DATA_KEYS if key in entry.data},
            "options": _options_section(entry),
            # What a wrapping build knows about the entry, as facts and counts.
            **extension.current().diagnostics(entry),
        },
        "structure": _structure_summary(runtime.structure),
        "health": _health_section(entry),
    }
    redacted: Mapping[str, Any] = _redact_hardware_ids(payload, runtime.serial)
    return redacted


async def async_get_device_diagnostics(
    hass: HomeAssistant, entry: LoxoneConfigEntry, device: dr.DeviceEntry
) -> Mapping[str, Any]:
    """Return one device's redacted diagnostics: control entry, states, registry rows.

    The control travels through the one library hook; the states come from the
    session snapshot with every uuid the credential index names dropped
    (``foundation.md`` §10 — the five NFC states are structurally absent, not
    redacted) and every non-numeric value replaced by the text marker (a name,
    a host or a log line never ships, see :func:`_device_states`); the entity
    rows carry registry facts, never ``entity_id`` or ``original_name`` (both
    can carry project text) — the unique id identifies the row, with its serial
    part replaced. ``model`` stays out of the device section for the same reason
    (a legacy meter's model embeds installer text, ``devices.meter_model``); the
    control payload names the type.
    """
    runtime = entry.runtime_data
    uuid_action = next((value for domain, value in device.identifiers if domain == DOMAIN), "")
    control = runtime.structure.all_controls.get(uuid_action)
    payload: dict[str, Any] = {
        "device": {
            "id": device.id,
            # A taken-over device keeps the identifiers other integrations gave
            # it; they are not ours to share.
            "identifiers": sorted(f"{domain}:{value}" for domain, value in device.identifiers if domain == DOMAIN),
            "via_device_id": device.via_device_id,
        },
        "control": _redacted_control_payload(runtime.structure, control) if control is not None else None,
        "states": _device_states(runtime, control),
        "entities": _device_entities(hass, entry, device),
    }
    keyed = async_redact_data(payload, _INTEGRATION_CREDENTIAL_KEYS)
    redacted: Mapping[str, Any] = _redact_hardware_ids(keyed, runtime.serial)
    return redacted


def _device_states(runtime: LoxoneRuntime, control: Control | None) -> dict[str, Any]:
    """Return the control's states from the snapshot: numbers verbatim, text as a marker, credentials dropped.

    Only numeric values travel verbatim. A text state is installer or user
    free-form content — Tracker delivery logs name people, an IntercomV2
    ``address`` holds a host or IP, ``Text*`` and NFC ``lastuser`` carry names
    — so the payload ships the type marker instead, keeping the *fact* of the
    state without its content (review round 1, finding 1; the personal-text rule
    of ``foundation.md`` §10 applied to state *values*, not only to fields).
    """
    if control is None:
        return {}
    snapshot = runtime.session.snapshot()
    credential_uuids = runtime.structure.index.credential_state_uuids
    states: dict[str, Any] = {}
    for name, uuid in control.states.items():
        if uuid in credential_uuids:
            continue
        value = None if snapshot is None else snapshot.states.get(uuid)
        raw = None if value is None else value.value
        if raw is None or isinstance(raw, bool | int | float):
            states[name] = raw
        else:
            states[name] = _TEXT_STATE_MARKER
    return states


def _device_entities(hass: HomeAssistant, entry: LoxoneConfigEntry, device: dr.DeviceEntry) -> list[dict[str, Any]]:
    """Registry rows of the device: ids, the number of options and the technical static attributes; no names.

    Owner decision D-4 (audit M3): the five static §8 attributes left the
    entity state and are looked up here instead — through the entry's plan, so
    no live entity is needed. ``room`` and ``category`` are the two of the five
    that carry project text: their names stay out of the payload exactly as in
    the control section above (SR-7.5 personal fields), so each row ships the
    three technical ones. A row whose twin is not in the plan (a taken-over
    legacy unique id, or a row another build made) carries no attributes.
    """
    registry = er.async_get(hass)
    runtime = entry.runtime_data
    planned = {item.unique_id: item for item in runtime.plan.entities}
    rows = []
    for row in er.async_entries_for_device(registry, device.id, include_disabled_entities=True):
        if row.config_entry_id != entry.entry_id:
            continue
        data: dict[str, Any] = {
            "platform": row.platform,
            "unique_id": row.unique_id,
            "translation_key": row.translation_key,
            "disabled_by": None if row.disabled_by is None else row.disabled_by.value,
            "entity_category": None if row.entity_category is None else row.entity_category.value,
            "option_count": len(row.options),
        }
        # the unique id is the entry-domain key of the registry and of the plan alike
        if (item := planned.get(str(row.unique_id))) is not None:
            attributes = static_attributes_of(item.control, item.schema.description, runtime.structure)
            data["attributes"] = {
                key: value for key, value in attributes.items() if key in {ATTR_UUID, ATTR_DEVICE_TYPE, ATTR_STATE_UUID}
            }
        rows.append(data)
    return sorted(rows, key=lambda row: (row["platform"], str(row["unique_id"])))
