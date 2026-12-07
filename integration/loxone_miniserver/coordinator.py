"""The integration's one coordinator (audit M6): the 15-minute health pass.

``appropriate-polling`` permits exactly one poller — decision D20 gives
WP-B.29's ``/jdev/sys/info`` health pass the only interval in the
integration. Home Assistant's shape for a periodic read is the
``DataUpdateCoordinator``, and core's own check reads ``update_interval``
from the module the rule's comment names; this module is that module.
Everything else stays push (``runtime.py`` docstring).

The coordinator owns what ``HealthMonitor`` owned: the timed pass, the
reconnect fetch, the issue checks, the frozen-key health sensors and the
Message Center mirror. Availability is still the entry's one connection
signal: the sensor listens to that directly, and the coordinator only
decides whether the ``/jdev/sys/info`` counters are current.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final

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
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from . import issues
from .commands import signal_unverified
from .const import DOMAIN
from .features import Feature
from .health import (
    HEALTH_KEYS,
    HEALTH_POLL_INTERVAL,
    HealthKey,
    HealthState,
    _counter,
    description_for,
    health_unique_id,
)
from .runtime import signal_connection

if TYPE_CHECKING:
    from typing import Protocol

    from aioloxone import SessionEvent
    from aioloxone.controls.system import SysInfo
    from homeassistant.core import CALLBACK_TYPE

    from .runtime import LoxoneConfigEntry, LoxoneRuntime

    class MessageCenterSensorView(Protocol):
        """The part of B.6's ``LoxoneMessageCenterSensor`` this module reads (no import cycle)."""

        @property
        def entries(self) -> tuple[MessageEntry, ...] | None:
            """The last fetched entries, ``None`` before the first reply."""
            ...


_LOGGER = logging.getLogger(__name__)


class LoxoneHealthSensor(CoordinatorEntity["LoxoneHealthCoordinator"], SensorEntity):
    """One frozen ``/jdev/sys/info`` counter on the hub device, updated by the coordinator."""

    _attr_has_entity_name = True
    # CoordinatorEntity sets _attr_should_poll: the coordinator polls, the entity never does.

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        description: SensorEntityDescription,
        unique_id: str,
        health_key: HealthKey,
        coordinator: LoxoneHealthCoordinator,
    ) -> None:
        """Bind the entity to the entry's hub device (identifier ``(loxone_miniserver, <serial>)``)."""
        super().__init__(coordinator)
        self.entity_description = description
        self._entry = entry
        self._runtime: LoxoneRuntime = entry.runtime_data
        self._health_key = health_key
        self._attr_unique_id = unique_id
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, self._runtime.serial)})

    @property
    def available(self) -> bool:
        """The entry's one connection signal (``foundation.md`` §3) and no standing refusal (WP-H.1)."""
        return super().available and self._runtime.connected and not self.coordinator.state.sys_info_refused

    @property
    def native_value(self) -> int | None:
        """The counter; unknown until a pass reported this child. A counter of 0 is a fact."""
        sys_info = self.coordinator.state.sys_info
        return None if sys_info is None else _counter(sys_info, self._health_key.tag)

    async def async_added_to_hass(self) -> None:
        """Follow the connection signal on top of the coordinator listener; both go through ``async_on_remove``."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, signal_connection(self._entry.entry_id), self._on_connection)
        )

    @callback
    def _on_connection(self, _connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        """Write the new availability: the entry's connection flipped (logged once by ``entry.py``)."""
        self.async_write_ha_state()


class LoxoneHealthCoordinator(DataUpdateCoordinator[HealthState]):
    """The entry's health pass: the coordinator's timer, the reconnect fetch, the issue checks.

    ``kick`` keeps the old monitor's contract instead of the coordinator's
    debouncer: one pass at a time, and a request landing while one is in
    flight records exactly one rerun (review round 1, finding 8) — a
    reconnect landing during a slow read must not be swallowed, because the
    standing ``event_slots_exhausted`` clears through that next pass.
    """

    config_entry: LoxoneConfigEntry

    def __init__(self, hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
        """Bind to the entry; nothing is subscribed yet (:meth:`start` does that)."""
        # ``_LOGGER`` is this integration's logger (not ``homeassistant.components.<domain>``):
        # the debug timing lines of every pass land here, so the "logged once per
        # episode" tests of ``entry.py`` see the coordinator's lines too, as they did
        # when the hand-rolled monitor logged its passes here (audit M6, WP-P.2).
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} health {entry.entry_id}",
            update_interval=HEALTH_POLL_INTERVAL,
        )
        self._entry = entry
        self.state = HealthState()
        self._sensors: dict[str, LoxoneHealthSensor] = {}
        self._polling = False
        self._rerun = False
        self._sys_info_retry = False
        self._pending_refusal: UpdateFailed | None = None
        #: The failure of the refusal episode that stands (audit P.2 minor 1): kept
        #: so every later pass of the episode fails with it, not only the first.
        self._standing_refusal: UpdateFailed | None = None

    def start(self) -> list[CALLBACK_TYPE]:
        """Subscribe to the events; return the teardown handles. The timer is the coordinator's own."""
        runtime = self._entry.runtime_data
        return [
            runtime.session.subscribe_events(self.on_event),
            async_dispatcher_connect(self.hass, signal_unverified(self._entry.entry_id), self._on_unverified),
        ]

    def kick(self) -> None:
        """Start one pass; while one is in flight, record exactly one rerun (one owned task)."""
        if self._polling:
            self._rerun = True
            return
        self._polling = True
        self._entry.async_create_task(
            self.hass, self._async_kicked_pass(), name=f"{DOMAIN} health pass {self._entry.entry_id}"
        )

    async def _async_kicked_pass(self) -> None:
        """One kicked refresh, then the rerun bookkeeping."""
        try:
            await self.async_refresh()
        finally:
            self._polling = False
            if self._rerun:
                self._rerun = False  # at most one rerun, so no pass loop
                self.kick()

    @callback
    def _async_refresh_finished(self) -> None:
        """Re-arm the interval after every pass: it belongs to the entry, not to the listeners.

        The base arms the timer only while something listens, and unhooks it
        with the last listener. The pass here also runs the repair-issue
        checks and the Message Center mirror, which must keep running on an
        entry that reports no ``/jdev/sys/info`` child at all; teardown stays
        ``async_shutdown``, registered on the entry's unload by the base.
        """
        if not self._shutdown_requested and not self.hass.is_stopping:
            self._schedule_refresh()
        if (refusal := self._pending_refusal) is not None:
            # The pass succeeded on transport but the read was refused: fail
            # the episode without the base's generic error line (see
            # _signal_refusal); the base compares against the previous
            # success, so the listeners below still see the flip.
            self._pending_refusal = None
            self.last_exception = refusal
            self.last_update_success = False

    @callback
    def _unschedule_refresh(self) -> None:
        """Do nothing: losing the last listener must not stop the entry's pass.

        The one cancel point of this timer is :meth:`async_shutdown`, which
        the base registers on the config entry's unload.
        """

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
            issues.async_raise_event_slots_exhausted(self.hass, self._entry)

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
    def _signal_refusal(self, err: UpdateFailed) -> None:
        """Flip the failure state for a refusal episode without a second log line.

        ``DataUpdateCoordinator`` in this Home Assistant build handles
        ``UpdateFailed`` inline in ``_async_refresh`` and logs a generic
        ``Error fetching <name> data`` line for every episode - it never
        routes through ``async_set_update_error``, and the success path of a
        pass that returned would set ``last_update_success`` back to true.
        The rights refusal owns its exact warning with the LL code in
        :meth:`_refuse_sys_info` (WP-H.1) and the back-off lets no second
        refusal be seen before a reconnect, so the generic line would be the
        episode's second, redundant one: the pass parks the error here and
        :meth:`_async_refresh_finished` applies the flip after the base's
        own bookkeeping, before it notifies the listeners.
        """
        self._pending_refusal = err

    async def _async_update_data(self) -> HealthState:
        """Fetch ``/jdev/sys/info``, take the Message Center entries, then run the issue checks."""
        runtime = self._entry.runtime_data
        self.state.message_entries_checked = False
        refusal: LoxoneCommandRejected | None = None
        if runtime.connected:
            retry = self._sys_info_retry
            self._sys_info_retry = False
            if retry or not self.state.sys_info_refused:  # a standing refusal is re-read only after a reconnect
                try:
                    self._apply_sys_info(parse_sys_info(await runtime.session.sys_info()))
                except LoxoneCommandRejected as err:
                    self._refuse_sys_info(err)
                    refusal = err
                except LoxoneError as err:
                    # LoxoneProtocolError carries the parse refusals (too-large, not_xml).
                    self.state.note_error(type(err).__name__)
                    _LOGGER.debug("The /jdev/sys/info health read failed (%s)", type(err).__name__)
            # A local read of what the B.6 sensors already hold: it never
            # depends on the health reply, so a broken /jdev/sys/info must
            # not freeze the Message Center mirror (review round 1, finding 4).
            self._take_message_entries()
        try:
            await issues.async_run_issue_checks(self.hass, self._entry, self.state)
        except Exception:  # an issue check must not fail the health data itself
            _LOGGER.exception("The issue checks of entry %s failed", self._entry.entry_id)
        if refusal is not None:
            self._standing_refusal = UpdateFailed(str(refusal))
        elif not self.state.sys_info_refused:
            self._standing_refusal = None
        if (standing := self._standing_refusal) is not None:
            if self.last_update_success:
                # Audit M6: the episode's first failing pass is parked for
                # _async_refresh_finished rather than raised - this HA build
                # logs a generic line for an UpdateFailed that escapes a
                # successful state, and its success path would undo a flip
                # applied here.
                self._signal_refusal(standing)
            else:
                # Audit P.2 minor 1: every later pass of a standing refusal
                # fails too. Returning would let the base flip the state back
                # and log "data recovered" at info while nothing recovered;
                # raised on an already failed state, the base logs nothing.
                # A fresh exception per pass: re-raising the stored object
                # would prepend this pass's frames to its traceback forever.
                raise UpdateFailed(str(standing))
        return self.state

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

    def _apply_sys_info(self, sys_info: SysInfo) -> None:
        """Store the reply and push every known child's counter to its frozen-key sensor."""
        self.state.sys_info_refused = False
        self.state.sys_info = sys_info
        self.state.unknown_children = tuple(sys_info.unknown_children)
        for health_key in HEALTH_KEYS:
            if health_key.tag not in sys_info.known_children:
                continue
            if health_key.key not in self._sensors:
                self._async_create_sensor(health_key)

    def _async_create_sensor(self, health_key: HealthKey) -> None:
        """Add the sensor of one reported key through the platform's stored callback.

        Nothing is written here: the add lands asynchronously and renders its
        state from ``native_value`` — which reads ``state.sys_info``, already
        set by the caller — when it does, so a state write would race the
        entity gaining a ``hass``.
        """
        runtime = self._entry.runtime_data
        sensor = LoxoneHealthSensor(
            self._entry,
            description_for(health_key),
            health_unique_id(runtime.serial, health_key),
            health_key,
            self,
        )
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
        mirror (:attr:`LoxoneMessageCenterSensor.entries`) and registers
        itself on ``runtime.message_center_sensors`` while it is added
        (audit M6: no ``entity_component.DATA_INSTANCES`` read). A block whose
        sensor never fetched is **not checked** — its issues are kept by the
        refresh instead of blinking (``services-and-events.md`` §4).
        """
        registry = self._entry.runtime_data.message_center_sensors
        entries: list[MessageEntry] = []
        for block in MessageCenter.all_from_structure(self._entry.runtime_data.structure):
            if block.changed_state_uuid is None or not block.uuid_action:
                continue
            sensor = registry.get(block.uuid_action)
            if sensor is None or sensor.entries is None:
                self.state.message_entries_checked = False
                return
            entries.extend(sensor.entries)
        self.state.message_entries = tuple(entries)
        self.state.message_entries_checked = True


def async_setup_health(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Start one entry's health pass: called from ``__init__.py`` after the platforms (a plain call).

    The first pass runs now (it also runs the first issue checks); the
    coordinator's timer and the reconnect hook cover every later one. The
    subscriptions tear down through ``entry.async_on_unload`` and the
    coordinator registers its own shutdown on the entry
    (``entity-event-setup`` symmetry extended to the pass).
    """
    coordinator = LoxoneHealthCoordinator(hass, entry)
    if entry.runtime_data.connected:
        # The first CONNECTED event can predate this subscription (the session
        # is up before the health pass starts); the fact is known either way.
        coordinator.state.last_connected_at = dt_util.utcnow()
    for unsub in coordinator.start():
        entry.async_on_unload(unsub)
    entry.runtime_data.health = coordinator  # audit M5/M6: no module-global store
    coordinator.kick()


async def _async_start_health(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Start the health pass as an entry step (``async_setup_health`` is a plain callback)."""
    async_setup_health(hass, entry)


#: The health pass starts last of the core steps (``features.py``).
FEATURE: Final = Feature(after_updates=_async_start_health)
