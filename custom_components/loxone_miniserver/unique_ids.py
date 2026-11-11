"""Every unique id this integration builds, in one module (WP-B.5; owned here alone).

A takeover keeps the legacy entity registry entries, so every **frozen** shape
below is reproduced byte for byte — the separators (hyphen, underscore, path
slash) are part of the string, and normalising one breaks history
(``storage-layout.md`` §3, notes). Nothing carries a serial prefix except the hub
diagnostics, which have no control uuid to use (owner decision D16, R8 §3: unique
ids belong to the project, the serial to the hardware).

Platform packages **never edit this module** (prompts README §2). An id a
platform needs must already be a row of ``storage-layout.md`` §3; an id that is
not listed there is not built — the row lands in the spec first.

Shape and builder, each from ``storage-layout.md`` §3:

* ``<uuidAction>`` — :func:`primary` (row 1);
* ``<sub-control uuidAction>`` (``…/AI<n>`` circuits) — :func:`sub_control` (row 2);
* ``<state uuid>`` — :func:`state`;
* ``<uuidAction>/answer`` … ``/sun-auto``, ``_override``, ``-code_date`` …,
  ``<contact uuid>-window`` … — :func:`suffixed` over :data:`FROZEN_SUFFIXES`;
* ``<light-controller uuidAction>-<mood id>`` — :func:`mood` (also ``scene.md`` §2);
* ``<serial>-loxone_…`` — :func:`miniserver_diag` (the four hub diagnostic rows);
* the "New ids" table — :func:`new_id` over :data:`NEW_SUFFIXES`.

Two ids that look as if they belonged to the table do not: the legacy
notifications *sensor* is a plain ``<state uuid>`` id (the
``globalStates.notifications`` state uuid, ``sensor`` platform — :func:`state`),
and no legacy variant had a weather entity, so there is no frozen weather id
(the new ``<serial>-loxone_weather`` is in :data:`NEW_SUFFIXES`).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from aioloxone.structure import Control

#: The control-type key of a hub id in :data:`NEW_SUFFIXES` (the hub is no Loxone control).
HUB: Final = "<miniserver>"
#: The control-type key of a new suffix any control type may carry.
ANY_CONTROL: Final = "*"


class HubDiagnostic(StrEnum):
    """The four frozen hub diagnostics; each value is the id's tail after ``<serial>-``.

    ``storage-layout.md`` §3: the traffic ids end in ``inbound``/``outbound``,
    not in the display direction.
    """

    KEEP_ALIVE = "loxone_keep_alive_sensor_uuid"
    SOFTWARE_VERSION = "loxone_software_version_uuid"
    TRAFFIC_INBOUND = "loxone_traffic_inbound"
    TRAFFIC_OUTBOUND = "loxone_traffic_outbound"


#: The frozen suffixes of ``storage-layout.md`` §3, keyed by **(suffix, control
#: type)** like the new-id table, because ``/mute`` is both a frozen intercom switch
#: and a new smoke-alarm button (§3's note). The value names the entity.
FROZEN_SUFFIXES: Final[MappingProxyType[tuple[str, str], str]] = MappingProxyType(
    {
        ("/answer", "Intercom"): "intercom answer button",
        ("/answer", "IntercomV2"): "intercom answer button",
        ("/bell", "Intercom"): "intercom doorbell event",
        ("/bell", "IntercomV2"): "intercom doorbell event",
        ("/mute", "IntercomV2"): "intercom mute switch",
        # The Structure File calls the block "UpDownLeftRight digital"; the library
        # types it ``UpDownDigital``, and the string real files carry is LC-R.5a-9.
        ("/up", "UpDownDigital"): "rocker-side button",
        ("/down", "UpDownDigital"): "rocker-side button",
        ("/scene", "LightsceneRGB"): "RGB scene-light scene select",
        ("/sun-auto", "Jalousie"): "cover sun-automation select",
        ("_override", "IRoomControllerV2"): "room-controller comfort override switch",
        ("-code_date", "NfcCodeTouch"): "NFC code-change timestamp sensor",
        ("-history_date", "NfcCodeTouch"): "NFC history timestamp sensor",
        ("-device_state", "NfcCodeTouch"): "NFC device-state diagnostic sensor",
        ("-window", "WindowMonitor"): "window-contact binary sensor (on the contact uuid)",
        ("-state", "WindowMonitor"): "window-contact position sensor (on the contact uuid)",
        ("-lock", "WindowMonitor"): "window-contact lock sensor (on the contact uuid)",
    }
)


@dataclass(frozen=True, slots=True)
class NewId:
    """One row of ``storage-layout.md`` §3 "New ids": what it names and who builds it."""

    entity: str
    built_by: str


#: ``storage-layout.md`` §3 "New ids" — the **complete, final** list, entered here
#: once and keyed by **(suffix, control type)**. A suffix with a ``{…}`` field is a
#: family (one id per zone, cause, link or health key); :func:`new_id` fills it.
#: ``HUB`` rows take the serial as their owner, ``ANY_CONTROL`` rows any control.
NEW_SUFFIXES: Final[MappingProxyType[tuple[str, str], NewId]] = MappingProxyType(
    {
        ("-loxone_notifications", HUB): NewId("system-notification event, hub device", "B.16"),
        ("-loxone_weather", HUB): NewId("hub weather entity", "B.23"),
        ("-health_{key}", HUB): NewId("Miniserver health diagnostic, one per /jdev/sys/info key", "B.29"),
        ("/access", "NfcCodeTouch"): NewId("NFC access event", "B.16"),
        ("/press", "Pushbutton"): NewId("pushbutton-press event", "B.16"),
        ("/entries", "Tracker"): NewId("tracker event", "B.16"),
        ("/level", "Alarm"): NewId("alarm-level event", "B.16"),
        ("-camera", "Intercom"): NewId("intercom camera", "B.22"),
        ("-camera", "IntercomV2"): NewId("intercom camera", "B.22"),
        ("-last-visitor", "Intercom"): NewId("intercom last-bell image", "B.22"),
        ("-last-visitor", "IntercomV2"): NewId("intercom last-bell image", "B.22"),
        ("/zone{id}", "Irrigation"): NewId("irrigation valve, one per zone", "B.24"),
        ("/quit", "Alarm"): NewId("alarm-acknowledge button", "B.15"),
        ("/mute", "SmokeAlarm"): NewId("smoke-alarm siren-mute button", "B.15"),
        ("/ack-filter-change", "Ventilation"): NewId("ventilation filter-change acknowledge button", "B.15"),
        ("/confirm", "SmokeAlarm"): NewId("smoke-alarm confirm button", "B.15"),
        ("-cause_{name}", "SmokeAlarm"): NewId("smoke-alarm cause sensor, one per reported cause", "B.13"),
        ("-scene", "Pushbutton"): NewId("type-511 pushbutton scene", "B.7"),
        ("-server_state", "AudioZoneV2"): NewId("audio-zone server-connection diagnostic sensor", "B.21"),
        ("-client_state", "AudioZoneV2"): NewId("audio-zone client-connection diagnostic sensor", "B.21"),
        ("-unsupported", ANY_CONTROL): NewId("unsupported-control diagnostic sensor", "B.26"),
        ("-link_{subentry_id}", ANY_CONTROL): NewId("value-link diagnostic sensor, one per link", "B.27"),
    }
)


class UnregisteredIdError(ValueError):
    """An id shape that ``storage-layout.md`` §3 does not register: it is not built."""


def _require(part: str, what: str) -> str:
    """Refuse an empty id part: an empty id silently detaches an entity (``foundation.md`` §1.2)."""
    if not part:
        msg = f"{what} must not be empty"
        raise ValueError(msg)
    return part


def primary(control: Control) -> str:
    """``<uuidAction>``: the main entity of a control (``storage-layout.md`` §3 row 1)."""
    return _require(control.uuid_action, "a control's uuidAction")


def sub_control(uuid: str) -> str:
    """``<sub-control uuidAction>``: a sub-control by **its own** action uuid (§3 row 2).

    Loxone spells a lighting-controller circuit ``<controller uuid>/AI<n>``; pass
    that, never the parent controller's uuid and never a state uuid.
    """
    return _require(uuid, "a sub-control's uuidAction")


def state(uuid: str) -> str:
    """``<state uuid>``: an entity whose value arrives on a named state stream (§3)."""
    return _require(uuid, "a state uuid")


def suffixed(uuid: str, suffix: str) -> str:
    """``<uuid><suffix>`` for one of the frozen suffixes (:data:`FROZEN_SUFFIXES`).

    ``uuid`` is the control's ``uuidAction``, or the **contact's** uuid for the
    window-monitor suffixes (``binary_sensor.md`` §4).
    """
    if suffix not in {frozen for frozen, _ in FROZEN_SUFFIXES}:
        msg = f"{suffix!r} is not a frozen suffix of storage-layout.md §3"
        raise UnregisteredIdError(msg)
    return f"{_require(uuid, 'a uuid')}{suffix}"


def mood(lcv2_uuid: str, mood_id: str) -> str:
    """``<light-controller uuidAction>-<mood id>`` (§3 mood row, ``scene.md`` §2).

    ``mood_id`` is the library's normalised mood token, passed verbatim (its
    legacy spelling is ``LC-R.5a-8``); mood ``0`` is a real mood, not a gap.
    """
    return f"{_require(lcv2_uuid, 'a light-controller uuidAction')}-{_require(mood_id, 'a mood id')}"


def miniserver_diag(serial: str, kind: HubDiagnostic) -> str:
    """``<serial>-<kind>``: one of the four frozen hub diagnostics, raw serial, no hash (§3)."""
    return f"{_require(serial, 'the serial')}-{kind.value}"


def new_id(owner: str, suffix: str, control_type: str, **fields: str) -> str:
    """Build one id of the "New ids" table, refusing any (suffix, control type) it does not list.

    Args:
        owner: The control's ``uuidAction``, or the serial for a :data:`HUB` row.
        suffix: The suffix as the table spells it (``"/zone{id}"`` for a family).
        control_type: The control type the entity is built for (:data:`HUB` for
            the hub); a row keyed :data:`ANY_CONTROL` accepts any type.
        fields: The family field of a ``{…}`` suffix (``id``, ``name``,
            ``subentry_id`` or ``key``), never empty.
    """
    if (suffix, control_type) not in NEW_SUFFIXES and (suffix, ANY_CONTROL) not in NEW_SUFFIXES:
        msg = f"({suffix!r}, {control_type!r}) is not a row of storage-layout.md §3 'New ids'"
        raise UnregisteredIdError(msg)
    for name, value in fields.items():
        _require(value, f"the {name} of {suffix}")
    try:
        tail = suffix.format(**fields)
    except KeyError as err:
        msg = f"{suffix!r} needs the field {err.args[0]!r}"
        raise UnregisteredIdError(msg) from err
    return f"{_require(owner, 'the id owner')}{tail}"
