"""The ``event`` platform: typed "something happened" signals (WP-B.16, ``docs/spec/entities/event.md``).

Event entities replace the legacy bus firehose and the device-trigger wish
(``services-and-events.md`` §2, R2 §0.3): automations trigger on a named entity
with one event type from a closed, declared list. The rows (``event.md`` §1):

* the intercom **doorbell** — ``ring`` on a rising ``bell`` edge only;
* the **NFC access** event of an ``NfcCodeTouch`` — one ``history`` request per
  ``historyDate`` change, one event per new entry, granted/denied/first-factor
  from the documented entry type, credential states never in reach (§3);
* the **pushbutton press** — ``press`` on ``active`` 0→1, disabled by default;
* the **Tracker** event — one event per new entry line, disabled by default;
* the **alarm-level** event — ``alarm`` when ``level`` leaves 0, ``cleared``
  when it returns, the documented level id as an attribute;
* the **notifications** event on the hub device — one per new
  ``globalStates.notifications`` payload with a uid.

Two rules bind every row (``event.md`` §2): **edges, not levels** — nothing
fires on a level — and the **baseline rule** — a start, a reconnect or a
structure reload establishes the current values as the baseline and fires
nothing. Both live in :class:`LoxoneEventEntity`, so no row can forget them.
State is the timestamp of the last event (Home Assistant's event-entity rule);
there are no commands and no device triggers. ``PARALLEL_UPDATES`` is 0
(``foundation.md`` §3: a read-only platform).

Credentials (``foundation.md`` §10): the entity subscribes to exactly the
streams its description names — ``historyDate`` and the history *reply*, never
``lastcode``/``lasttag``/``lastid``/``events``/``nfcLearnResult``; the parsed
record carries no ``description`` field and none is ever invented.
"""

import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Final, cast

from aioloxone import Command, LoxoneError
from aioloxone.controls.inputs import Pushbutton, PushbuttonKind, digital_value_is_on
from aioloxone.controls.intercom import Intercom, IntercomV2, bell_active
from aioloxone.controls.security import (
    Alarm,
    NfcAccessEvent,
    NfcCodeTouch,
    Tracker,
    nfc_access_events,
    nfc_timestamp,
    tracker_entries,
)
from aioloxone.controls.system import parse_notification
from homeassistant.components.event import (
    DoorbellEventType,
    EventDeviceClass,
    EventEntity,
    EventEntityDescription,
    EventExtraStoredData,
)
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import platform_setup, unique_ids
from .const import DOMAIN
from .entity import LoxoneEntity, LoxoneEntityDescription, RawValue
from .registry import ControlSchema
from .runtime import show_nfc_user_names, signal_connection

if TYPE_CHECKING:
    import asyncio
    from collections.abc import Callable

    from aioloxone import StateValue, StructureChanged
    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity import Entity
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .runtime import LoxoneConfigEntry, LoxoneRuntime

_LOGGER = logging.getLogger(__name__)

#: read-only platform: no per-entity work to serialise (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 0

#: The ``globalStates`` stream the notifications event reads (``event.md`` §1).
NOTIFICATIONS_STATE: Final = "notifications"

#: The intercom state behind the ``device_state`` attribute (``event.md`` §4).
DEVICE_STATE_STATE: Final = "deviceState"

#: The attribute key holding the event's ``user`` (``event.md`` §3) — never a credential.
ATTR_USER: Final = "user"


class LoxoneEventType(StrEnum):
    """Every event type this platform fires; each value is a translation key (``event.md`` §5)."""

    #: The doorbell ring; identical to Home Assistant's standard ``DoorbellEventType.RING``.
    RING = "ring"
    ACCESS_GRANTED = "access_granted"
    ACCESS_DENIED = "access_denied"
    ACCESS_FIRST_FACTOR = "access_first_factor"
    #: Neutral: an entry whose type id is outside the documented list — never reported as granted.
    ACCESS = "access"
    PRESS = "press"
    ENTRY = "entry"
    ALARM = "alarm"
    CLEARED = "cleared"
    NOTIFICATION = "notification"


# ----------------------------------------------------------------------- decoders
# Each turns one raw state value into the value the edge rule compares; ``None``
# is *no information* (``foundation.md`` §7): the baseline is kept, nothing fires.


def _as_is(raw: RawValue) -> Any:
    """Default ``decode_fn``: the raw value is what the row compares (``historyDate``)."""
    return raw


def alarm_level(raw: RawValue) -> float | None:
    """Return the alarm's ``level`` as a number [D Structure File v17 p. 28]; anything else is *no information*.

    [I] that a real ``Alarm`` block carries this stream on current firmware, and
    that its values are the documented ``0``-``6`` ids → ``LC-B.16-1``.
    """
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    return float(raw)


# --------------------------------------------------------------------- edge rules
# An edge rule answers "what happened between the previous value and this one"
# with zero or more (event type, attributes) pairs. It sees decoded values only
# and is never called for a baseline (``event.md`` §2).

#: One event: the type fired and the attributes it carries.
type FiredEvent = tuple[LoxoneEventType, Mapping[str, Any]]


def _no_edges(_previous: Any, _current: Any) -> Sequence[FiredEvent]:
    """Default ``edge_fn``: a row without an edge rule is a defect, never a silent listener."""
    msg = "an event row without an edge rule"
    raise NotImplementedError(msg)


def ring_edge(previous: bool, current: bool) -> Sequence[FiredEvent]:  # noqa: FBT001 - the edge_fn contract is positional
    """Fire a ``ring`` on the ``0 → 1`` transition of ``bell``; ``1 → 1`` is no new ring (``event.md`` §2) [D p. 82]."""
    if current and not previous:
        return [(LoxoneEventType.RING, {})]
    return []


def press_edge(previous: bool, current: bool) -> Sequence[FiredEvent]:  # noqa: FBT001 - the edge_fn contract is positional
    """Fire ``press`` on ``active`` ``0 → 1`` [D p. 110]; ``release`` stays off without hardware proof (§2)."""
    if current and not previous:
        return [(LoxoneEventType.PRESS, {})]
    return []


def alarm_level_edges(previous: float, current: float) -> Sequence[FiredEvent]:
    """Level ``0 → non-zero`` is ``alarm`` (with the documented level id), back to ``0`` is ``cleared`` [D p. 28]."""
    if previous == 0 and current != 0:
        level = int(current) if float(current).is_integer() else current
        return [(LoxoneEventType.ALARM, {"level": level})]
    if previous != 0 and current == 0:
        return [(LoxoneEventType.CLEARED, {})]
    return []


def tracker_edges(previous: tuple[str, ...], current: tuple[str, ...]) -> Sequence[FiredEvent]:
    """One ``entry`` event per line that was not in the previous list, in payload order (``event.md`` §2) [D p. 134].

    A re-sent list fires nothing; two new lines in one update are two events.
    [I] whether the payload lists oldest or newest first — the emission keeps
    the delivered order → ``F#17`` (the tracker row) and library ``LC-A.10-5``.
    """
    seen = set(previous)
    return [(LoxoneEventType.ENTRY, {"entry": line}) for line in current if line not in seen]


def nfc_access_event_type(entry: NfcAccessEvent) -> LoxoneEventType:
    """Which event type one parsed history entry fires (``event.md`` §3).

    The permission question is the library's (``NfcAccessEvent.allowed``, whose
    allowed set is the documented type list [D p. 91-92]); the firing question is
    this platform's, and its safety half is absolute: an entry with an
    undocumented type id is **never** ``access_granted`` — it fires the neutral
    ``access``. Output ``0`` is the first factor of a two-factor access, output
    ``-1`` the documented "not routed to an output = denied" reading [D p. 91].

    [I] this mapping (which documented reading wins per combination) → ``F#21``
    and library ``LC-A.10-4``: tap a tag on the house reader, exactly one event.
    """
    if entry.output == 0:
        return LoxoneEventType.ACCESS_FIRST_FACTOR
    if entry.output == -1:
        return LoxoneEventType.ACCESS_DENIED
    if entry.type is None:
        return LoxoneEventType.ACCESS
    return LoxoneEventType.ACCESS_GRANTED if entry.allowed else LoxoneEventType.ACCESS_DENIED


def _oldest_first(entry: NfcAccessEvent) -> float:
    """Sort key for "oldest first" (``event.md`` §3); an entry without a readable ts keeps payload rank."""
    return entry.ts.timestamp() if entry.ts is not None else 0.0


def doorbell_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """``device_state`` on the doorbell (``event.md`` §4): "the intercom is rebooting" explains a silent bell.

    Decoded through the library's table (unknown code → ``unknown``, never a
    guess); only an ``IntercomV2`` carries the stream, so an ``Intercom`` gets no
    attribute. The stamps of ``lastBellEvents`` are deliberately not surfaced
    here: ``image.md`` §2 owns their one interpretation rule (B.22).
    """
    raw = values.get(DEVICE_STATE_STATE)
    if raw is None:
        return {}
    state = IntercomV2.device_state(raw)
    return {} if state is None else {"device_state": str(state)}


# --------------------------------------------------------------------- predicates


def _advertises(*names: str) -> Callable[[Control], bool]:
    """Return whether the control actually carries all the streams the entity reads."""

    def test(control: Control) -> bool:
        return all(name in control.states for name in names)

    return test


def _is_scene(control: Control, _parent: Control | None) -> bool:
    """Exclude a ``Pushbutton`` whose ``details.type`` is 511: a scene, not a button (``button.md`` §2, B.7)."""
    return cast("Pushbutton", control).kind is PushbuttonKind.SCENE


# --------------------------------------------------------------------- descriptions


@dataclass(frozen=True, kw_only=True)
class LoxoneEventDescription(LoxoneEntityDescription, EventEntityDescription):
    """A Loxone event entity: how its tracked stream decodes, and what its edges fire.

    Attributes:
        decode_fn: Turns one raw value of the tracked stream (``state_keys[0]``)
            into the value the edge rule compares; ``None`` means *no
            information* — the value is kept, nothing fires.
        edge_fn: ``(previous, current) -> ((type, attributes), ...)`` on decoded
            values; never sees a baseline.
    """

    decode_fn: Callable[[RawValue], Any] = _as_is
    edge_fn: Callable[[Any, Any], Sequence[FiredEvent]] = _no_edges


# ----------------------------------------------------------------------- entities


class LoxoneEventEntity(LoxoneEntity, EventEntity):
    """One event entity with the shared baseline and edge machinery (``event.md`` §2).

    The first usable value after a start (snapshot seed) or a reconnect is a
    **baseline**: it fires nothing, and a structure reload re-seeds the baseline
    from the value held at the reload. From then on every change of the tracked
    stream runs through the description's edge rule; a change is decided on the
    *decoded* value, so an unreadable value keeps the baseline and an unchanged
    one fires nothing.
    """

    entity_description: LoxoneEventDescription

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEventDescription,
        *,
        device_control: Control,
    ) -> None:
        """Start unarmed: the first value seen becomes the baseline, not an event."""
        super().__init__(entry, control, description, device_control=device_control)
        self._baseline: Any = None
        self._armed = False

    @property
    def _tracked_state(self) -> str:
        """The stream the edges are detected on: the description's first state key."""
        return self.entity_description.state_keys[0]

    async def async_added_to_hass(self) -> None:
        """Subscribe through the base, then make the seeded value the baseline if there is one."""
        await super().async_added_to_hass()
        seeded = self.values.get(self._tracked_state)
        if seeded is not None and (value := self.entity_description.decode_fn(seeded)) is not None:
            self._baseline = value
            self._armed = True

    @callback
    def _on_value(self, name: str, value: StateValue) -> None:
        """Every push of the tracked stream runs the edge path; any changed value writes state."""
        changed = self._apply(name, value.value)
        if self._tracked_state == name:
            self._on_tracked(value.value)
        if changed:
            self.async_write_ha_state()

    @callback
    def _on_tracked(self, raw: RawValue) -> None:
        """Baseline or edge: fire the edge rule's events, each with its own state write (§2).

        ``_trigger_event`` only records the event, so several events from one
        update (two new tracker lines) are written one by one: every one of them
        is a distinct, strictly increasing state change an automation can see.
        """
        value = self.entity_description.decode_fn(raw)
        if value is None:
            return  # no information: keep the baseline (``foundation.md`` §7)
        if not self._armed:
            self._baseline = value
            self._armed = True
            return
        if value == self._baseline:
            return
        fired = self.entity_description.edge_fn(self._baseline, value)
        self._baseline = value
        for event_type, attributes in fired:
            self._fire(event_type, attributes)

    @callback
    def _on_connection(self, connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        """Unarm on a lost connection: the first value after the reconnect is a baseline, not an event (§2)."""
        if not connected:
            self._armed = False
            self._baseline = None
        super()._on_connection(connected)

    @callback
    def _on_structure_changed(self, event: StructureChanged) -> None:
        """Re-seed the baseline from the current values and fire nothing (§2).

        The library re-checks the structure on the same socket and does *not*
        replay the state tables, so unlike on a reconnect there is no incoming
        value to consume as the baseline: the value the entity already holds
        **is** the current one, and it becomes the new baseline. Unarming here
        would silently swallow the next real edge. Without a usable current
        value the entity unarms and the first value seen becomes the baseline.
        """
        seeded = self.values.get(self._tracked_state)
        if seeded is not None and (value := self.entity_description.decode_fn(seeded)) is not None:
            self._baseline = value
            self._armed = True
        else:
            self._armed = False
            self._baseline = None
        super()._on_structure_changed(event)

    def _fire(self, event_type: LoxoneEventType, attributes: Mapping[str, Any]) -> None:
        """Record one event and write the new timestamp state (used by async paths)."""
        self._trigger_event(str(event_type), dict(attributes) or None)
        self.async_write_ha_state()


def _reply_is_history_list(value: object) -> bool:
    """Answer whether a ``history`` reply is a JSON list — its *shape* only, no row is read.

    ``nfc_access_events`` answers ``()`` both for a valid empty list and for a
    reply that is no list at all, while ``event.md`` §3 reserves the neutral
    degradation for a firmware that answers *anything that is not a history
    list*: a cleared or empty history (``[]``, ``historyDate`` documented ``0``,
    §2 [D p. 90]) is a valid answer and fires nothing. This checks the shape
    only; the one row reader stays the library's ``nfc_access_events``.
    """
    payload: object = value
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return False
    return isinstance(payload, list)


class LoxoneNfcAccessEvent(LoxoneEventEntity):
    """The keypad's access events: one ``history`` request per ``historyDate`` change (``event.md`` §3).

    ``historyDate`` is the trigger, never the event: when it changes, exactly
    one ``history`` request goes out through the session's ``command()`` and the
    entries are read from the reply's ``CommandResult.value``. A newer change
    while a request is in flight supersedes that reply — it is dropped and one
    request for the newest value follows, however many changes arrived. An
    entry is new when its ``(ts, output, type, user)`` record was not seen
    before; new entries fire oldest first. At connect nothing is fetched and
    nothing fires (the value is only a baseline). A real reader answers
    ``history`` with its **whole** list, so the first reply after a start,
    reload or reconnect seeds the seen set: entries at or before the stamp the
    baseline was taken at are already past (the §2 baseline rule — one tap must
    be exactly one event, never a burst of old history), and only entries newer
    than it fire. If the request fails or the firmware answers anything that is
    not a history list, the entity degrades to one neutral ``access`` event
    with no user — a signal that someone authenticated, never a guess about who
    or how.
    """

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEventDescription,
        *,
        device_control: Control,
    ) -> None:
        """Start with an empty seen-set; the (re)start baseline becomes the first seed cut-off."""
        super().__init__(entry, control, description, device_control=device_control)
        self._seen: set[NfcAccessEvent] = set()
        self._wanted: RawValue | None = None
        self._task: asyncio.Task[None] | None = None
        self._seed_ms: RawValue | None = None  # the ``historyDate`` the last baseline was taken at
        self._needs_seed = True

    async def async_get_last_event_data(self) -> EventExtraStoredData | None:
        """Keep the last event type across reloads without restoring a name after opt-out."""
        data = await super().async_get_last_event_data()
        if data is not None and not show_nfc_user_names(self._entry):
            return EventExtraStoredData(data.last_event_type, None)
        return data

    async def async_added_to_hass(self) -> None:
        """Seed through the base, then cut the first reply at the seeded ``historyDate``."""
        await super().async_added_to_hass()
        if self._armed:  # a start or an entry reload: everything up to this stamp is already past
            self._seed_ms = self._baseline

    @callback
    def _on_tracked(self, raw: RawValue) -> None:
        """Schedule one fetch when ``historyDate`` *changes*; the value itself never fires (§3)."""
        if not self._armed:
            self._baseline = raw
            self._armed = True
            # a reconnect re-baselines: a replayed or offline-arrived entry is not announced (§2)
            self._seed_ms = raw
            self._needs_seed = True
            return
        if raw == self._baseline:
            return
        self._baseline = raw
        self._wanted = raw
        if self._task is None or self._task.done():
            self._task = self._entry.async_create_background_task(
                self.hass,
                self._async_fetch_history(),
                name=f"{DOMAIN} nfc history {self.control.uuid_action}",
            )

    @callback
    def _on_structure_changed(self, event: StructureChanged) -> None:
        """Reload, then re-cut the history seed at the held ``historyDate`` (§2)."""
        super()._on_structure_changed(event)
        if self._armed:  # up to the held stamp is already past when the next reply arrives
            self._seed_ms = self._baseline
            self._needs_seed = True

    async def _async_fetch_history(self) -> None:
        """Fetch until the reply answers the newest ``historyDate``; a superseded reply is dropped."""
        while True:
            wanted = self._wanted
            try:
                result = await self._runtime.session.command(
                    Command(
                        uuid=self.control.uuid_action,
                        action=cast("NfcCodeTouch", self.control).history_command(),
                    )
                )
            except LoxoneError as err:
                _LOGGER.debug("NFC history request failed: %s", type(err).__name__)
                if self._wanted != wanted:
                    continue  # a newer change arrived meanwhile: one request for it still goes out
                self._fire(LoxoneEventType.ACCESS, {})  # degraded: someone authenticated, details unknown
                return
            if self._wanted != wanted:
                continue  # superseded: this reply is dropped, the newest value is fetched
            entries = nfc_access_events(result.value)
            if not entries:
                if _reply_is_history_list(result.value):
                    return  # a valid, empty history (§2): there is nothing to announce
                self._fire(LoxoneEventType.ACCESS, {})  # answered, but not with a history list
                return
            if self._needs_seed:
                # the reader answered with its whole history: entries the baseline stamp
                # already covers are seeded as seen, not announced as fresh accesses (§2).
                self._needs_seed = False
                # a row whose stamp cannot be read cannot be proven newer than the
                # baseline: it is seeded too, so an unread stamp format loses at most
                # one event instead of replaying the whole history.
                cutoff = nfc_timestamp(self._seed_ms)
                if cutoff is not None:
                    self._seen.update(entry for entry in entries if entry.ts is None or entry.ts <= cutoff)
            new = [entry for entry in entries if entry not in self._seen]
            self._seen.update(entries)
            for entry in sorted(new, key=_oldest_first):
                user = entry.user if show_nfc_user_names(self._entry) else None
                attributes: dict[str, Any] = {} if user is None else {ATTR_USER: user}
                self._fire(nfc_access_event_type(entry), attributes)
            return

    async def async_will_remove_from_hass(self) -> None:
        """Stop a fetch still in flight."""
        if self._task is not None:
            self._task.cancel()
        await super().async_will_remove_from_hass()


class LoxoneNotificationEvent(EventEntity):
    """One ``notification`` event per new Miniserver notification, on the hub device (``event.md`` §1, §2).

    A push with a uid already fired is no event; a payload that is plain text
    instead of the documented object is *no notification* — the sensor
    (``sensor.md`` §7) still shows the text, the event does not fire [D + O].
    The first value after a start or a reconnect is a baseline (``event.md`` §2).
    """

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, entry: LoxoneConfigEntry, description: EventEntityDescription, unique_id: str, state_uuid: str
    ) -> None:
        """Bind the entity to the hub device and the one ``globalStates`` stream."""
        self.entity_description = description
        self._entry = entry
        self._runtime: LoxoneRuntime = entry.runtime_data
        self._state_uuid = state_uuid
        self._armed = False
        self._last_uid: str | None = None
        self._attr_unique_id = unique_id
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, self._runtime.serial)})

    @property
    def available(self) -> bool:
        """The entry's one connection signal (``foundation.md`` §3)."""
        return super().available and self._runtime.connected

    async def async_added_to_hass(self) -> None:
        """Seed from the snapshot as a baseline, then subscribe; handles go to ``async_on_remove``."""
        await super().async_added_to_hass()
        session = self._runtime.session
        snapshot = session.snapshot()
        if snapshot is not None and (seeded := snapshot.states.get(self._state_uuid)) is not None:
            self._on_push(seeded.value)  # a baseline: recorded, never fired
        self.async_on_remove(session.subscribe(self._state_uuid, self._on_value))
        self.async_on_remove(
            async_dispatcher_connect(self.hass, signal_connection(self._entry.entry_id), self._on_connection)
        )

    @callback
    def _on_value(self, value: StateValue) -> None:
        self._on_push(value.value)

    @callback
    def _on_connection(self, connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        """Write the new availability; a lost connection unarms the baseline (§2)."""
        if not connected:
            self._armed = False
            self._last_uid = None
        self.async_write_ha_state()

    def _on_push(self, raw: RawValue) -> None:
        """Treat the first value seen as a baseline; after that, fire only on a *new* uid."""
        notification = parse_notification(raw)
        if not self._armed:
            self._armed = True
            self._last_uid = notification.uid if notification is not None else None
            return
        if notification is None or notification.uid == self._last_uid:
            return
        self._last_uid = notification.uid
        attributes: dict[str, Any] = {}
        if notification.title:
            attributes["title"] = notification.title
        if notification.message:
            attributes["message"] = notification.message
        if notification.level is not None:
            attributes["level"] = int(notification.level)
        if notification.uuid:
            attributes["uuid"] = notification.uuid
        self._trigger_event(str(LoxoneEventType.NOTIFICATION), attributes or None)
        self.async_write_ha_state()


# ------------------------------------------------------------------------- rows


def _suffixed(suffix: str) -> Callable[[Control], str]:
    """Build a frozen ``<uuidAction><suffix>`` id (``storage-layout.md`` §3)."""

    def build(control: Control) -> str:
        return unique_ids.suffixed(control.uuid_action, suffix)

    return build


def _new_id(suffix: str, control_type: str) -> Callable[[Control], str]:
    """Build a registered new id ``<uuidAction><suffix>`` for ``control_type`` (``storage-layout.md`` §3 New ids)."""

    def build(control: Control) -> str:
        return unique_ids.new_id(control.uuid_action, suffix, control_type)

    return build


DOORBELL: Final = LoxoneEventDescription(
    key="doorbell",
    translation_key="doorbell",
    unique_id_fn=_suffixed("/bell"),  # frozen (takeover), ``storage-layout.md`` §3
    state_keys=("bell", DEVICE_STATE_STATE),
    decode_fn=bell_active,
    edge_fn=ring_edge,
    device_class=EventDeviceClass.DOORBELL,
    event_types=[DoorbellEventType.RING],  # ``ring`` is both the spec's word and HA's standard (§1)
    attrs_fn=doorbell_attributes,
)

NFC_ACCESS: Final = LoxoneEventDescription(
    key="access",  # gitleaks:allow - the neutral access event's translation key (``event.md`` §1), not a secret
    translation_key="access",
    unique_id_fn=_new_id("/access", NfcCodeTouch.loxone_type),
    state_keys=("historyDate",),
    event_types=[
        LoxoneEventType.ACCESS_GRANTED,
        LoxoneEventType.ACCESS_DENIED,
        LoxoneEventType.ACCESS_FIRST_FACTOR,
        LoxoneEventType.ACCESS,
    ],
)

PRESS: Final = LoxoneEventDescription(
    key="press",
    translation_key="press",
    unique_id_fn=_new_id("/press", Pushbutton.loxone_type),
    state_keys=("active",),
    decode_fn=digital_value_is_on,
    edge_fn=press_edge,
    device_class=EventDeviceClass.BUTTON,
    event_types=[LoxoneEventType.PRESS],
    entity_registry_enabled_default=False,  # chatty: off until the owner asks (``event.md`` §5)
)

TRACKER_ENTRIES: Final = LoxoneEventDescription(
    key="entries",
    translation_key="entries",
    unique_id_fn=_new_id("/entries", Tracker.loxone_type),
    state_keys=("entries",),
    decode_fn=tracker_entries,
    edge_fn=tracker_edges,
    event_types=[LoxoneEventType.ENTRY],
    entity_registry_enabled_default=False,  # chatty: off by default (``event.md`` §1)
)

ALARM_LEVEL: Final = LoxoneEventDescription(
    key="alarm_level",
    translation_key="alarm",
    unique_id_fn=_new_id("/level", Alarm.loxone_type),
    state_keys=("level",),
    decode_fn=alarm_level,
    edge_fn=alarm_level_edges,
    event_types=[LoxoneEventType.ALARM, LoxoneEventType.CLEARED],
)

NOTIFICATIONS: Final = EventEntityDescription(
    key="notification",
    translation_key="notifications",
    event_types=[LoxoneEventType.NOTIFICATION],
)


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Intercom.loxone_type, IntercomV2.loxone_type}),
        platform=Platform.EVENT,
        entity_cls=LoxoneEventEntity,
        description=DOORBELL,
        predicate=_advertises("bell"),
    ),
    ControlSchema(
        control_types=frozenset({NfcCodeTouch.loxone_type}),
        platform=Platform.EVENT,
        entity_cls=LoxoneNfcAccessEvent,
        description=NFC_ACCESS,
        predicate=_advertises("historyDate"),
    ),
    ControlSchema(
        control_types=frozenset({Pushbutton.loxone_type}),
        platform=Platform.EVENT,
        entity_cls=LoxoneEventEntity,
        description=PRESS,
        predicate=_advertises("active"),
        # a type-511 pushbutton is supported — as a scene (B.7) — so it is excluded, not unmatched.
        exclude=_is_scene,
    ),
    ControlSchema(
        control_types=frozenset({Tracker.loxone_type}),
        platform=Platform.EVENT,
        entity_cls=LoxoneEventEntity,
        description=TRACKER_ENTRIES,
        predicate=_advertises("entries"),
    ),
    ControlSchema(
        control_types=frozenset({Alarm.loxone_type}),
        platform=Platform.EVENT,
        entity_cls=LoxoneEventEntity,
        description=ALARM_LEVEL,
        predicate=_advertises("level"),
    ),
)
# A generic event row must name its edge rule (minor m9), checked at table
# build; a row whose own entity class runs the edge path (NFC) is exempt.
assert all(  # noqa: S101 - a table-build invariant, cheap and loud
    row.entity_cls is not LoxoneEventEntity or d.edge_fn is not _no_edges
    for row in SCHEMAS
    if isinstance(d := row.description, LoxoneEventDescription)
), "a generic event row without an edge rule"


def extra_entities(entry: LoxoneConfigEntry) -> list[Entity]:
    """Build the event that is not one control's: the hub-device notifications event (``event.md`` §1)."""
    runtime = entry.runtime_data
    notifications = runtime.structure.global_states.states.get(NOTIFICATIONS_STATE)
    serial = runtime.serial
    if notifications is None or not serial:  # the id is serial-bearing (§3)
        return []
    unique_id = unique_ids.new_id(serial, "-loxone_notifications", unique_ids.HUB)
    return [LoxoneNotificationEvent(entry, NOTIFICATIONS, unique_id, notifications)]


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry, then the hub notifications event."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.EVENT)
    async_add_entities(extra_entities(entry))
