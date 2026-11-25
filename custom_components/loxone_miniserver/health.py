"""Miniserver health diagnostics from ``/jdev/sys/info``: descriptions, entities, poller (WP-B.29).

``/jdev/sys/info`` is an undocumented XML tree of counters [O — library
``controls/system.py`` docstring, R live run 2026-10-18 §13, ``R4 §2.12``].
The library parses it (:func:`aioloxone.controls.system.parse_sys_info`) but
**never polls it** — it is caller-initiated [D — aioloxone ``docs/contract.md``
§sys_info, ``sensor.md`` §8.1] — so **this module owns the integration's one
poll timer**: one fetch every :data:`HEALTH_POLL_INTERVAL` and one after each
reconnect, one owned task per entry (decision D20; the ``appropriate-polling``
comment in ``quality_scale.yaml`` says why every other path stays push-only).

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

import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Final, cast

from aioloxone import (
    Command,
    CommandResult,
    ConnectionChanged,
    ConnectionState,
    LoxoneCommandRejected,
    LoxoneError,
    SlotsExhausted,
)
from aioloxone.controls.system import MessageCenter, MessageEntry, parse_sys_info
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_component
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from . import issues, unique_ids
from .commands import signal_unverified
from .const import DOMAIN
from .runtime import signal_connection

if TYPE_CHECKING:
    from typing import Protocol

    from aioloxone import SessionEvent
    from aioloxone.controls.system import SysInfo
    from homeassistant.core import CALLBACK_TYPE

    from .registry import ControlSchema
    from .runtime import LoxoneConfigEntry, LoxoneRuntime

    class MessageCenterSensorView(Protocol):
        """The part of B.6's ``LoxoneMessageCenterSensor`` this module reads (no import cycle)."""

        @property
        def entries(self) -> tuple[MessageEntry, ...] | None:
            """The last fetched entries, ``None`` before the first reply."""
            ...


_LOGGER = logging.getLogger(__name__)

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


class LoxoneHealthSensor(SensorEntity):
    """One frozen ``/jdev/sys/info`` counter on the hub device, pushed by the poller."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        description: SensorEntityDescription,
        unique_id: str,
        state: HealthState,
    ) -> None:
        """Bind the entity to the entry's hub device (identifier ``(loxone_miniserver, <serial>)``)."""
        self.entity_description = description
        self._entry = entry
        self._runtime: LoxoneRuntime = entry.runtime_data
        self._state = state
        self._attr_unique_id = unique_id
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, self._runtime.serial)})
        self._value: int | None = None

    @property
    def available(self) -> bool:
        """The entry's one connection signal (``foundation.md`` §3) and no standing refusal (WP-H.1)."""
        return super().available and self._runtime.connected and not self._state.sys_info_refused

    @property
    def native_value(self) -> int | None:
        """The counter; unknown until a pass reported this child. A counter of 0 is a fact."""
        return self._value

    async def async_added_to_hass(self) -> None:
        """Follow the connection signal; the handle goes through ``async_on_remove`` (§3)."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, signal_connection(self._entry.entry_id), self._on_connection)
        )

    @callback
    def _on_connection(self, _connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        """Write the new availability: the entry's connection flipped (logged once by ``entry.py``)."""
        self.async_write_ha_state()

    @callback
    def apply(self, value: int | None) -> None:
        """Store the polled counter and write only when it changed and the entity is attached."""
        if value is None or value == self._value:
            return
        self._value = value
        if self.hass is not None:  # an add still in flight renders its state when it lands
            self.async_write_ha_state()

    @callback
    def refresh(self) -> None:
        """Re-render availability: the refusal flag flipped while this sensor lives."""
        if self.hass is not None:  # an add still in flight renders its state when it lands
            self.async_write_ha_state()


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


class HealthMonitor:
    """The entry's health pass: the poll timer, the reconnect fetch, the issue checks."""

    def __init__(self, hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
        """Bind to the entry; nothing is subscribed yet (:meth:`start` does that)."""
        self._hass = hass
        self._entry = entry
        self.state = HealthState()
        self._sensors: dict[str, LoxoneHealthSensor] = {}
        self._polling = False
        self._rerun = False
        self._sys_info_retry = False

    def start(self) -> list[CALLBACK_TYPE]:
        """Subscribe to the events, start the timer; return the teardown handles."""
        runtime = self._entry.runtime_data
        return [
            runtime.session.subscribe_events(self.on_event),
            async_dispatcher_connect(self._hass, signal_unverified(self._entry.entry_id), self._on_unverified),
            async_track_time_interval(
                self._hass, self._on_interval, HEALTH_POLL_INTERVAL, name=f"{DOMAIN} health {self._entry.entry_id}"
            ),
        ]

    def kick(self) -> None:
        """Start one pass; while one is in flight, record exactly one rerun (one owned task).

        A reconnect landing during a slow read must not be swallowed — the
        standing ``event_slots_exhausted`` clears through that next pass
        (review round 1, finding 8).
        """
        if self._polling:
            self._rerun = True
            return
        self._polling = True
        self._entry.async_create_background_task(
            self._hass, self._async_pass(), name=f"{DOMAIN} health pass {self._entry.entry_id}"
        )

    @callback
    def on_event(self, event: SessionEvent) -> None:
        """Track the connection facts; fetch once after each reconnect; raise the slot issue."""
        if isinstance(event, ConnectionChanged):
            if event.close_code is not None:
                self.state.last_close_code = event.close_code
            if event.state is ConnectionState.CONNECTED:
                self.state.slots_exhausted = False
                self.state.last_connected_at = dt_util.utcnow()
                self._sys_info_retry = True  # new session, possibly new rights (WP-H.1)
                self.kick()  # one /jdev/sys/info after each reconnect (D20)
        elif isinstance(event, SlotsExhausted):
            # [D] close 4008 / LL 901: no event slot free (31 clients max).
            self.state.slots_exhausted = True
            issues.async_raise_event_slots_exhausted(self._hass, self._entry)

    @callback
    def _on_unverified(self, _entity: object, command: Command, _result: CommandResult) -> None:
        """Count a write-back the Miniserver never confirmed; log it, never raise an issue (§4)."""
        self.state.unverified_writes += 1
        _LOGGER.debug(
            "A command to %s was accepted but not confirmed (entry %s, %d unverified so far)",
            command.uuid,
            self._entry.entry_id,
            self.state.unverified_writes,
        )

    @callback
    def _on_interval(self, _now: datetime) -> None:
        self.kick()

    async def _async_pass(self) -> None:
        """Fetch ``/jdev/sys/info``, take the Message Center entries, then run the issue checks."""
        runtime = self._entry.runtime_data
        self.state.message_entries_checked = False
        try:
            if runtime.connected:
                retry = self._sys_info_retry
                self._sys_info_retry = False
                if retry or not self.state.sys_info_refused:  # a standing refusal is re-read only after a reconnect
                    try:
                        self._apply_sys_info(parse_sys_info(await runtime.session.sys_info()))
                    except LoxoneCommandRejected as err:
                        self._refuse_sys_info(err)
                    except LoxoneError as err:
                        # LoxoneProtocolError carries the parse refusals (too-large, not_xml).
                        self.state.note_error(type(err).__name__)
                        _LOGGER.debug("The /jdev/sys/info health read failed (%s)", type(err).__name__)
                # A local read of what the B.6 sensors already hold: it never
                # depends on the health reply, so a broken /jdev/sys/info must
                # not freeze the Message Center mirror (review round 1, finding 4).
                self._take_message_entries()
            await issues.async_run_issue_checks(self._hass, self._entry, self.state)
        finally:
            self._polling = False
            if self._rerun:
                self._rerun = False  # at most one rerun, so no pass loop
                self.kick()

    def _refuse_sys_info(self, err: LoxoneCommandRejected) -> None:
        """Record a rights refusal once: sensors unavailable, one warning line, back off (WP-H.1).

        ``LoxoneCommandRejected`` is the library's honest signal for the
        LL refusal behind an HTTP 200 (``LC-L.1-1`` [O]) — never the auth
        family, so nothing here starts a reauth. The log line and the error
        row belong to the episode, not to every pass, and a refusal already
        standing stops the read before the next one can log again; only a
        reconnect clears the flag to let a new session answer differently.
        """
        if self.state.sys_info_refused:
            return
        self.state.sys_info_refused = True
        self.state.note_error(type(err).__name__)
        _LOGGER.warning(
            "The Miniserver refuses the /jdev/sys/info health read for this user's app token (LL Code %s,"
            " entry %s): the system information sensors stay unavailable and the read is retried only"
            " after the next reconnect; nothing else is affected",
            err.code,
            self._entry.entry_id,
        )
        for sensor in self._sensors.values():
            sensor.refresh()

    def _apply_sys_info(self, sys_info: SysInfo) -> None:
        """Store the reply and push every known child's counter to its frozen-key sensor."""
        was_refused = self.state.sys_info_refused
        self.state.sys_info_refused = False
        self.state.sys_info = sys_info
        self.state.unknown_children = tuple(sys_info.unknown_children)
        for health_key in HEALTH_KEYS:
            if health_key.tag not in sys_info.known_children:
                continue
            sensor = self._sensors.get(health_key.key)
            if sensor is None:
                self._async_create_sensor(health_key, _counter(sys_info, health_key.tag))
            else:
                sensor.apply(_counter(sys_info, health_key.tag))
        if was_refused:  # availability came back with the read (WP-H.1)
            for sensor in self._sensors.values():
                sensor.refresh()

    def _async_create_sensor(self, health_key: HealthKey, value: int | None) -> None:
        """Add the sensor of one reported key through the platform's stored callback.

        The first counter is stored **before** the add: the add lands
        asynchronously and renders its state from ``native_value`` when it
        does, so a state write here would race the entity gaining a ``hass``.
        """
        runtime = self._entry.runtime_data
        sensor = LoxoneHealthSensor(
            self._entry,
            description_for(health_key),
            health_unique_id(runtime.serial, health_key),
            self.state,
        )
        sensor.apply(value)
        self._sensors[health_key.key] = sensor
        add_entities = runtime.add_entities.get(Platform.SENSOR)
        if add_entities is None:  # pragma: no cover - the entry always forwards the sensor platform
            _LOGGER.debug("This entry has no sensor platform loaded; the health sensor is not added")
        else:
            add_entities([sensor])

    def _take_message_entries(self) -> None:
        """Mirror the Message Center entries the B.6 sensors last fetched — the pass sends no command.

        ``sensor.md`` §7 drives every entries request off the ``changed``
        counter and B.6's test suite proves nothing else requests entries
        ("never polls"); the sensor exposes its last reply exactly for this
        mirror (:attr:`LoxoneMessageCenterSensor.entries`). A block whose
        sensor never fetched is **not checked** — its issues are kept by the
        refresh instead of blinking (``services-and-events.md`` §4).
        """
        entries: list[MessageEntry] = []
        for block in MessageCenter.all_from_structure(self._entry.runtime_data.structure):
            if block.changed_state_uuid is None or not block.uuid_action:
                continue
            sensor = message_center_sensor(self._hass, self._entry, block.uuid_action)
            if sensor is None or sensor.entries is None:
                self.state.message_entries_checked = False
                return
            entries.extend(sensor.entries)
        self.state.message_entries = tuple(entries)
        self.state.message_entries_checked = True


def message_center_sensor(
    hass: HomeAssistant, entry: LoxoneConfigEntry, uuid_action: str
) -> MessageCenterSensorView | None:
    """Return the loaded Message Center sensor of one block on this entry, ``None`` when absent.

    Reached the registry's way — the sensor's unique id is the block's
    ``uuidAction`` verbatim (``sensor.md`` §7) — and checked against this
    entry, so a second Miniserver's block of the same uuid is never read for
    the wrong one.
    """
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(Platform.SENSOR.value, DOMAIN, uuid_action)
    if entity_id is None:
        return None
    row = registry.entities.get(entity_id)
    if row is None or row.config_entry_id != entry.entry_id:
        return None
    component = hass.data.get(entity_component.DATA_INSTANCES, {}).get(Platform.SENSOR.value)
    entity = component.get_entity(entity_id) if component is not None else None
    return cast("MessageCenterSensorView | None", entity) if hasattr(entity, "entries") else None


async def async_setup_health(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Start one entry's health pass: called by ``entry.py`` after the platforms are up.

    The first pass runs now (it also runs the first issue checks); the timer
    and the reconnect hook cover every later one. Teardown rides
    ``entry.async_on_unload``, so a reload cannot leak the timer or the
    subscriptions (``entity-event-setup`` symmetry extended to the pass).
    """
    monitor = HealthMonitor(hass, entry)
    if entry.runtime_data.connected:
        # The first CONNECTED event can predate this subscription (the session
        # is up before the health pass starts); the fact is known either way.
        monitor.state.last_connected_at = dt_util.utcnow()
    for unsub in monitor.start():
        entry.async_on_unload(unsub)

    @callback
    def _drop_monitor() -> None:
        # Must return ``None``: ``_async_process_on_unload`` schedules any
        # truthy return value as a coroutine, so a bare ``lambda: dict.pop``
        # (returning the monitor) fails the whole unload.
        _MONITORS.pop(entry.entry_id, None)

    _MONITORS[entry.entry_id] = monitor
    entry.async_on_unload(_drop_monitor)
    monitor.kick()


def health_state(entry_id: str) -> HealthState | None:
    """Return the live health state of one entry, ``None`` while no pass has run for it."""
    monitor = _MONITORS.get(entry_id)
    return None if monitor is None else monitor.state


#: One monitor per loaded entry, dropped by the unload handle above. Not
#: ``hass.data[DOMAIN]``: the state belongs to the health pass, and the pass
#: owns its lifetime exactly like the entry does.
_MONITORS: dict[str, HealthMonitor] = {}
