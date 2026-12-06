"""Miniserver health diagnostics from ``/jdev/sys/info``: keys, state, descriptions (WP-B.29).

``/jdev/sys/info`` is an undocumented XML tree of counters [O — library
``controls/system.py`` docstring, R live run 2026-10-18 §13, ``R4 §2.12``].
The library parses it (:func:`aioloxone.controls.system.parse_sys_info`) but
**never polls it** — it is caller-initiated [D — aioloxone ``docs/contract.md``
§sys_info, ``sensor.md`` §8.1]. The pass itself is the integration's one
coordinator, :class:`.coordinator.LoxoneHealthCoordinator` (audit M6): one
fetch every :data:`HEALTH_POLL_INTERVAL` and one after each reconnect
(decision D20; the ``appropriate-polling`` comment in ``quality_scale.yaml``
names that module and says why every other path stays push-only).

**The key set is frozen here.** ``sensor.md`` §8.1 freezes one diagnostic
sensor per *frozen* health key: :data:`HEALTH_KEYS` is the set of child names
``SysInfo.known_children`` reported at spec time (the pinned library's
``KNOWN_SYS_INFO_CHILDREN``), copied once. The frozen key is what
:func:`unique_ids.new_id` puts into ``<serial>-health_<key>`` and into the
``translation_key``, so neither a library rename nor a firmware rename can
silently move a shipped id. An entity is built for a key only once a pass has
actually reported that child — a key the device never answers for grows no
permanent ``unknown`` sensor — and :attr:`SysInfo.unknown_children` stay in
diagnostics with **no** entity, because their set is firmware-specific
[O + I, ``LC-A.12-6``].

The same pass runs the repair-issue checks (:func:`.issues.async_run_issue_checks`)
and keeps the facts the entry diagnostics and system health show: the last
websocket close code (the public ``ConnectionChanged.close_code`` — the
library exposes no last-close counter), the standing event-slot exhaustion
(``SlotsExhausted``, close 4008 / LL 901 [D]), the per-entry count of
unverified command write-backs (B.5's :func:`.commands.on_unverified` signal
— diagnostics and the log only, never a repair, ``services-and-events.md``
§4), the last library errors and the open Message Center entries.

``SCHEMAS`` stays the empty table ``sensor.py`` and ``binary_sensor.py``
import: health sensors are hub entities driven by a poll, not rows chosen by
control type, so they arrive through ``runtime.add_entities`` the way the
``unsupported`` (B.26) and ``value_links`` (B.27) modules add theirs.

**A refused read degrades, it does not loop** (WP-H.1, owner decision on
``LC-L.1-1`` [O]). On the owner's Gen 1 (fw 17.3.11.10) the app token is
refused ``/jdev/sys/info`` — HTTP 200 carrying an LL refusal, which the
library turns into ``LoxoneCommandRejected`` — while the same user over
basic auth serves the XML: the refusal rides the token's *rights*, so
re-authenticating changes nothing and the timer re-asking every 15 minutes
only spams a device that cannot answer differently. A refusal therefore
flips :attr:`HealthState.sys_info_refused`: the sys_info sensors become
unavailable, one warning line and one repair issue name the reason, the
read is retried only after the next ``CONNECTED`` (a new session can carry
different rights; a reauth or reconfigure reloads the whole pass anyway),
and every other part of the pass — Message Center mirror, issue checks,
firmware facts — keeps running.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Final

from homeassistant.components.sensor import SensorEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from . import unique_ids

if TYPE_CHECKING:
    from aioloxone.controls.system import MessageEntry, SysInfo

    from .registry import ControlSchema
    from .runtime import LoxoneConfigEntry


#: ``unsupported`` adds no registry row, and neither does this module: the B.5
#: import lines in the two platforms stay empty by design (module docstring).
SCHEMAS: tuple[ControlSchema, ...] = ()

#: The one health poll interval (decision D20, ``sensor.md`` §8.1: B.29 owns
#: the interval). Everything else in the integration is push.
HEALTH_POLL_INTERVAL: Final = timedelta(minutes=15)

#: How many recent library error rows the entry diagnostics carry.
LAST_ERRORS: Final = 10

#: The counter attribute of a ``/jdev/sys/info`` child [O — live run §13].
_COUNT_ATTRIBUTE: Final = "n"


@dataclass(frozen=True, slots=True)
class HealthKey:
    """One frozen ``/jdev/sys/info`` health key: its XML child tag and module name.

    Attributes:
        tag: The child tag as the reply spells it — the lookup, never the id.
        key: The frozen module name: ``<key>`` in ``<serial>-health_<key>``
            (``storage-layout.md`` §3 "New ids") and the ``translation_key``.
        enabled: Whether the sensor defaults to enabled. Only the reboot
            reason is interesting without a problem; every other counter is
            diagnostic noise until it moves (``sensor.md`` §8.1).
    """

    tag: str
    key: str
    enabled: bool = False


#: The frozen key set: ``SysInfo.known_children`` as the pinned library spells
#: them (``KNOWN_SYS_INFO_CHILDREN``), copied once so a library or firmware
#: rename cannot move a shipped id (``sensor.md`` §8.1). Keys the device does
#: not report grow no entity.
HEALTH_KEYS: Final[tuple[HealthKey, ...]] = (
    HealthKey("WatchdogWarnings", "watchdog_warnings"),
    HealthKey("RebootReason", "reboot_reason", enabled=True),
    HealthKey("CrashedPicoC", "crashed_pico_c"),
    HealthKey("CarrierErrors", "carrier_errors"),
    HealthKey("SdUsage", "sd_usage"),
    HealthKey("Suspicious", "suspicious"),
    HealthKey("AuthErrors", "auth_errors"),
    HealthKey("SocketErrors", "socket_errors"),
    HealthKey("ResolvErrors", "resolv_errors"),
    HealthKey("MissingFileErrors", "missing_file_errors"),
    HealthKey("BootAreaErrors", "boot_area_errors"),
    HealthKey("TooLessMemoryErrors", "too_less_memory_errors"),
    HealthKey("WeatherErrors", "weather_errors"),
    HealthKey("FilesystemErrors", "filesystem_errors"),
    HealthKey("ProtocolErrors", "protocol_errors"),
    HealthKey("NTPErrors", "ntp_errors"),
    HealthKey("MailErrors", "mail_errors"),
    HealthKey("SiaErrors", "sia_errors"),
    HealthKey("LastTimeChanged", "last_time_changed"),
    HealthKey("SDerrors", "sd_errors"),
    HealthKey("SDlocks", "sd_locks"),
    HealthKey("MaxHeap", "max_heap"),
    HealthKey("RdPerf", "rd_perf"),
    HealthKey("WrPerf", "wr_perf"),
    HealthKey("Link", "link"),
    HealthKey("LAN", "lan"),
)


def health_unique_id(serial: str, key: HealthKey) -> str:
    """``<serial>-health_<key>`` (``storage-layout.md`` §3 "New ids", ``sensor.md`` §8.1)."""
    return unique_ids.new_id(serial, "-health_{key}", unique_ids.HUB, key=key.key)


def description_for(key: HealthKey) -> SensorEntityDescription:
    """Build the sensor description of one frozen key: integer, no unit, diagnostic (``sensor.md`` §8.1)."""
    return SensorEntityDescription(
        key=key.key,
        translation_key=key.key,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=key.enabled,
    )


def _counter(sys_info: SysInfo, tag: str) -> int | None:
    """Return the integer ``n`` attribute of the first node of ``tag``; ``None`` when it carries none."""
    nodes = sys_info.known_children.get(tag) or ()
    return nodes[0].counter(_COUNT_ATTRIBUTE) if nodes else None


@dataclass(slots=True)
class HealthState:
    """What one entry's health pass has learned; read by diagnostics, repairs and system health.

    Attributes:
        last_close_code: The close code of the last lost connection, from the
            public ``ConnectionChanged.close_code`` — the library exposes no
            last-close counter, so the integration tracks this one itself.
        slots_exhausted: Standing state between a ``SlotsExhausted`` event
            (close 4008 / LL 901 [D]) and the next successful ``CONNECTED``.
        unverified_writes: Commands whose read-back never confirmed them
            (B.5's ``on_unverified``). Diagnostics and a debug line only —
            never a repair (``services-and-events.md`` §4).
        last_errors: The last few ``(moment, kind)`` library error rows; the
            kind is the exception class name, never an error text.
        sys_info: The last successfully parsed reply, ``None`` before the
            first one or after a reply that never parsed.
        unknown_children: The child tags the pinned library does not know —
            diagnostics content only, never an entity (``LC-A.12-6``).
        message_entries: The open Message Center entries of the last fetch.
        message_entries_checked: Whether the last pass fetched the entries
            (``False``: not checked — the issue refresh keeps their issues).
        sys_info_refused: A standing rights refusal of ``/jdev/sys/info``
            (``LoxoneCommandRejected``, ``LC-L.1-1`` [O]): sensors
            unavailable, one repair, the read backed off until a reconnect.
        last_connected_at: When the session last reached ``CONNECTED``.

    """

    last_close_code: int | None = None
    slots_exhausted: bool = False
    unverified_writes: int = 0
    last_errors: deque[tuple[str, str]] = field(default_factory=lambda: deque(maxlen=LAST_ERRORS))
    sys_info: SysInfo | None = None
    unknown_children: tuple[str, ...] = ()
    message_entries: tuple[MessageEntry, ...] = ()
    message_entries_checked: bool = False
    sys_info_refused: bool = False
    last_connected_at: datetime | None = None

    def note_error(self, kind: str) -> None:
        """Append one library error row: the exception class name and the moment."""
        self.last_errors.append((dt_util.utcnow().isoformat(), kind))


def health_state(entry: LoxoneConfigEntry) -> HealthState | None:
    """Return the live health state of one entry, ``None`` while no pass has run for it.

    Audit M5: the monitor lives on ``entry.runtime_data.health``, not in a
    module-global store — the state cannot outlive the entry that owns it.
    """
    monitor = entry.runtime_data.health
    return None if monitor is None else monitor.state
