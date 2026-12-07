"""Send Home Assistant values to Loxone virtual inputs (WP-B.27, D17 default).

A **value link** is one config subentry of type ``value_link`` under a Miniserver
entry: it copies one Home Assistant entity's value into one Loxone **virtual
input** control. It is the supported replacement for an automation that calls the
legacy ``loxone.event_websocket_command`` by hand, and it never touches the
customer's Loxone program (rework proposal §5.3: no FTP, no program write — only
the documented websocket command API).

What a link is made of
----------------------

* **Source**: any Home Assistant entity, optionally one of its attributes.
* **Target**: a virtual input of one of the five types a virtual input is
  visualised as — ``Slider``, ``Switch``, ``Pushbutton``, ``TextInput``,
  ``UpDownAnalog`` [D Structure File v17, the "Covered Config Items" of those
  sections]. They are inputs, not outputs, so writing one is what the block is
  for. :func:`is_value_link_target` refuses a control the structure marks
  read-only (``restrictions`` bit 1/5) and one the program has locked
  (``foundation.md`` §5: the Miniserver ignores a command to a locked control, so
  offering one would be a trap).
* **Transform**: numeric (scale, offset, rounding to the control's ``step`` —
  the library's ``command_set_value`` clamps to its ``min``/``max``), boolean
  (``on``/``off``, or the impulse ``pulse`` for a pushbutton) or text (cut to
  the block's own length limit, read exactly as the text platform reads it,
  ``text.md`` §2). The rounding copies what the Loxone visualisation does with a
  between-steps value [I] R4 §3.7 — open ``LC-B.27-1``.
* **Transport**: :func:`.commands.async_send` and nothing else, with a read-back
  (``foundation.md`` §4: a reply of ``Code 200`` proves nothing [O] R4 §2.8).

Sending rules
-------------

* ``unknown``/``unavailable`` is never sent, and neither is anything the
  transform cannot read (text in a numeric link's source, a missing attribute).
* an equal value is not re-sent; a burst is held to ``min_interval`` (default
  5 s) and only the newest value of a burst goes out. A push button's impulse is
  the exception, in both directions: it is an edge, not a level, so a real
  *off → on* transition sends one even though the command word repeats, and no
  *on* that is merely still-on sends one at all;
* nothing is sent while the entry is disconnected — the reconnect covers it;
* the current value goes out once when the link is set up and once again after
  every reconnect, so a dropped socket or a Miniserver reboot cannot leave the
  virtual input on a value Home Assistant no longer holds. Edge targets take
  neither send: their one impulse waits for a real transition.

Confirmation
------------

Each send asks the library to read the target's own stream back within the
command's timeout (:func:`verify_spec`). A pushbutton gets **no** read-back: its
``active`` state is a momentary press echo (``button.md`` §3), so a link to one
would look broken on a working installation. Every send's outcome lands on the
diagnostic sensor (:class:`ValueLinkSensor`, disabled by default): the first
accepted-but-unreported send already reads ``unconfirmed``, ``unconfirmed_sends``
counts the run, a later confirmed send clears it, and the run warns the log once
from :data:`UNCONFIRMED_LIMIT`.
It is deliberately **not** a repair issue: the same result comes from a program
that consumes the value without echoing it, so it is not something the owner can
always fix — which is the test ``AGENTS.md`` sets for repairs. The seam B.5 left
(:func:`.commands.signal_unverified`) stays available to WP-B.29.

Every protocol detail stays with the library: the command word
(``command_set_value``, ``command_on``/``command_off``, ``command_pulse``,
``command_set_text``), the decimal form of a number and the escaping of text
(``foundation.md`` §4). This module hands those builders raw values.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Final, Literal, cast

from aioloxone import Command, LoxoneError, Snapshot, VerifySpec
from aioloxone.controls.inputs import Pushbutton, Slider, Switch, TextInput, UpDownAnalog
from aioloxone.structure import UNLOCKED, LockState, is_writable, parse_lock
from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange, ConfigEntryState
from homeassistant.const import (
    MAX_LENGTH_STATE_STATE,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    EntityCategory,
    Platform,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util
from homeassistant.util.signal_type import SignalType

from . import unique_ids
from .commands import async_send
from .const import DOMAIN, STATE_LOCKED
from .entity import LoxoneEntity, LoxoneEntityDescription
from .features import Feature
from .runtime import LoxoneConfigEntry, signal_connection

if TYPE_CHECKING:
    import asyncio
    from collections.abc import Callable, Mapping
    from typing import Any

    from aioloxone import CommandResult, StateValue
    from aioloxone.structure import Control, Structure
    from homeassistant.config_entries import ConfigEntry, ConfigSubentry
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .registry import ControlSchema

_LOGGER = logging.getLogger(__name__)

#: The ``subentry_type`` of a value link (D17: one config subentry per link).
SUBENTRY_TYPE: Final = "value_link"

# The subentry's own data keys, held with the code that reads them: ``const.py``
# holds a config entry's keys, and these are not those.
CONF_SOURCE_ENTITY: Final = "source_entity"
CONF_SOURCE_ATTRIBUTE: Final = "source_attribute"
CONF_TARGET_UUID: Final = "target_uuid"
CONF_SCALE: Final = "scale"
CONF_OFFSET: Final = "offset"
CONF_MIN_INTERVAL: Final = "min_interval"

#: The three transform kinds: one per source-value shape, not one per control type.
type TransformKind = Literal["numeric", "boolean", "text"]

#: The transform each eligible control type takes. These five are the types a
#: virtual input is visualised as [D Structure File v17]; ``UpDownDigital`` is not
#: one of them and publishes no state at all [D] p. 134-135, so a link to it could
#: never be read back.
KIND_BY_TYPE: Final[Mapping[str, TransformKind]] = {
    Slider.loxone_type: "numeric",
    UpDownAnalog.loxone_type: "numeric",
    Switch.loxone_type: "boolean",
    Pushbutton.loxone_type: "boolean",
    TextInput.loxone_type: "text",
}

#: Defaults of the optional subentry fields.
DEFAULT_SCALE: Final = 1.0
DEFAULT_OFFSET: Final = 0.0
DEFAULT_MIN_INTERVAL: Final = 5.0
#: Consecutive accepted sends without a read-back at which the log warns once
#: ("it might point at a control the program never uses"). The sensor's ``result``
#: reads unconfirmed from the *first* such send; this limit gates the warning only.
UNCONFIRMED_LIMIT: Final = 3
#: The text platform's maximum (``text.md`` §2): what an absent or unusable
#: length detail falls back to, and the cap on a valid one — the numbers
#: :func:`.text.max_length_detail` answers with, asserted against here.
MAX_TEXT_LENGTH: Final = MAX_LENGTH_STATE_STATE

#: The words the link's ``result`` attribute takes; no project text among them.
RESULT_CONFIRMED: Final = "confirmed"
RESULT_UNCONFIRMED: Final = "unconfirmed"
RESULT_NO_READ_BACK: Final = "no_read_back"
RESULT_UNKNOWN: Final = "unknown"
RESULT_FAILED: Final = "failed"

#: The states of a control's own streams a link's read-back can look at, by kind.
_VALUE_STATE: Final = "value"
_ACTIVE_STATE: Final = "active"
_TEXT_STATE: Final = "text"


def signal_value_link(entry_id: str, subentry_id: str) -> SignalType[()]:
    """Return the per-link signal that tells its diagnostic sensor to write its state again.

    Internal to this integration (``services-and-events.md`` §3), and it carries no
    payload: the sensor reads the link's own record, which removes the question of
    what a disabled sensor would have missed.
    """
    return SignalType(f"{DOMAIN}_value_link_{entry_id}_{subentry_id}")


# ------------------------------------------------------------------ eligibility and transform


def is_value_link_target(control: Control, lock: LockState = UNLOCKED) -> bool:
    """Whether ``control`` may be the target of a value link.

    The type must be one a virtual input is visualised as [D], and the library's
    write gate must allow a command: no read-only restriction bit, no lock
    (``foundation.md`` §5).
    """
    return control.type in KIND_BY_TYPE and is_writable(control, lock)


def eligible_targets(structure: Structure, snapshot: Snapshot | None) -> list[Control]:
    """Every control of ``structure`` a link may target, in structure order.

    Only **top-level** controls — ``structure.controls``, the document's own
    controls, not ``all_controls`` with its synthesised sub-controls: a
    LightControllerV2 circuit's wire type is ``Switch`` and an intercom's light's
    too, but a sub-control rides its parent's device (I-D1) and is not a virtual
    input, so offering one would name a device this entry does not have.
    ``.devices.device_control`` reads the same line between owning and riding.

    The lock filter reads the ``jLocked`` value the Miniserver last reported
    (``snapshot``, may be ``None`` before the first ``CONNECTED``, which reads as
    unlocked everywhere), so a control the program has locked by now is not
    offered.
    """
    return [
        control for control in structure.controls.values() if is_value_link_target(control, _lock_of(control, snapshot))
    ]


def _lock_of(control: Control, snapshot: Snapshot | None) -> LockState:
    """Return the control's decoded lock from the reported values; unlocked when nothing was reported."""
    uuid = control.states.get(STATE_LOCKED)
    if uuid is None or snapshot is None or (reported := snapshot.states.get(uuid)) is None:
        return UNLOCKED
    return parse_lock(reported.value)


@dataclass(frozen=True, slots=True, kw_only=True)
class ValueLink:
    """One link: a subentry's settings with the target control resolved.

    Attributes:
        subentry_id: The config subentry's id, stable across reloads — the
            diagnostic sensor's identity (``storage-layout.md`` §3).
        source_entity: The Home Assistant entity the value is read from.
        source_attribute: The attribute to read instead of the state; ``None`` for the state.
        control: The target control, resolved out of the structure.
        kind: The transform kind the control's type implies.
        scale: Multiplication applied to a numeric source before rounding.
        offset: Addition applied to a numeric source after scaling.
        min_interval: Shortest gap between two sends of this link, in seconds.
    """

    subentry_id: str
    source_entity: str
    control: Control
    kind: TransformKind
    source_attribute: str | None = None
    scale: float = DEFAULT_SCALE
    offset: float = DEFAULT_OFFSET
    min_interval: float = DEFAULT_MIN_INTERVAL

    @property
    def unique_id(self) -> str:
        """The sensor's unique id: ``<uuidAction>-link_<subentry-id>`` (``storage-layout.md`` §3)."""
        return unique_ids.new_id(
            self.control.uuid_action, "-link_{subentry_id}", self.control.type, subentry_id=self.subentry_id
        )


def link_from_subentry(subentry: ConfigSubentry, structure: Structure) -> ValueLink | None:
    """Build the link a subentry describes, or ``None`` when its target is gone or no longer linkable.

    A structure change can delete the target or give it another type; the link
    then sends nothing until the owner reconfigures it. A uuid that names a
    **sub-control** is not linkable either, hand-edited store included: the
    sensor of such a link would name a device the entry does not own
    (:func:`eligible_targets` says why). Junk in a stored number (a hand-edited
    store) reads as that field's default instead of raising inside the entry's
    setup.
    """
    data = subentry.data
    uuid = data.get(CONF_TARGET_UUID)
    source = data.get(CONF_SOURCE_ENTITY)
    if not isinstance(uuid, str) or not isinstance(source, str) or not source:
        return None
    control = structure.all_controls.get(uuid)
    if control is None or (kind := KIND_BY_TYPE.get(control.type)) is None or control.parent is not None:
        return None
    attribute = data.get(CONF_SOURCE_ATTRIBUTE)
    return ValueLink(
        subentry_id=subentry.subentry_id,
        source_entity=source,
        source_attribute=attribute if isinstance(attribute, str) and attribute else None,
        control=control,
        kind=kind,
        scale=_stored_number(data, CONF_SCALE, DEFAULT_SCALE),
        offset=_stored_number(data, CONF_OFFSET, DEFAULT_OFFSET),
        min_interval=max(_stored_number(data, CONF_MIN_INTERVAL, DEFAULT_MIN_INTERVAL), 0.0),
    )


def _stored_number(data: Mapping[str, Any], key: str, default: float) -> float:
    """Read one stored number; anything that is not a finite number is ``default``.

    A boolean is refused although ``bool`` is an ``int``: a flag in a scale field
    is a mistake, and scaling by it silently would hide that mistake.
    """
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float):
        return default
    number = float(value)
    return number if math.isfinite(number) else default


def source_value(link: ValueLink, state: State | None) -> str | None:
    """Return the source's text to transform, or ``None`` for "the source carries nothing".

    A state that does not exist yet, ``unavailable``, ``unknown``, an empty state,
    an empty attribute and an absent attribute all mean "nothing to send": this
    package has no fallback value (Goal 4), and an empty text is no command
    either — the action segment of a text input is the text itself. An attribute is read as the text its value spells,
    because the attributes an owner points a link at are numbers and flags, not
    strings — a weather entity's ``temperature`` is a ``float`` — and a boolean
    becomes ``on``/``off``, the shared decoder's meaning (``foundation.md`` §7).
    A structured attribute (a list, a mapping) has no such text and sends nothing
    rather than being stringified into junk.
    """
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
        return None
    if link.source_attribute is None:
        return state.state
    return _attribute_text(state.attributes.get(link.source_attribute))


def _attribute_text(value: object) -> str | None:
    """Return an attribute's value as the text a link can transform; ``None`` for "no text"."""
    if isinstance(value, str):
        return value if value not in ("", STATE_UNKNOWN, STATE_UNAVAILABLE) else None
    if isinstance(value, bool):
        return STATE_ON if value else STATE_OFF
    if isinstance(value, int | float):
        return str(value)
    return None


def transform_value(link: ValueLink, state: State | None) -> str | None:
    """Turn the source state into what is sent to the Miniserver, or ``None`` for "send nothing".

    The answer is the command's own argument text: for a numeric link that is the
    library's decimal wire form of the rounded value, so the link's sensor, the
    equal-value check and the read-back all speak the string the Miniserver got
    (``foundation.md`` §4).
    """
    if (text := source_value(link, state)) is None:
        return None
    if link.kind == "numeric":
        return _transform_numeric(link, text)
    if link.kind == "boolean":
        return _transform_boolean(link, text)
    return _transform_text(link, text)


def _transform_numeric(link: ValueLink, text: str) -> str | None:
    """Scale, offset, round to the control's step; the library's ``command_set_value`` clamps.

    The rounding is what the Loxone visualisation does with a between-steps value
    [I] R4 §3.7 — open live check ``LC-B.27-1``. A missing bound or step stays
    unused rather than invented (``number.md`` §2). Clamping is **not** repeated
    here: ``command_set_value`` bounds the number at every bound the control
    names, so the local clamp the first version carried was dead code — removing
    it changed no test, no wire text and no sensor reading (review round 1,
    finding 8). The clamped text is what the sensor shows, what the equal-value
    rule compares and what the read-back expects, all from that one library call.
    """
    try:
        number = float(text)
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    minimum, _maximum, step = _range_of(link.control)  # the library reads the max itself
    scaled = number * link.scale + link.offset
    if step is not None and step > 0:
        base = minimum if minimum is not None else 0.0
        scaled = base + round((scaled - base) / step) * step
    return _number_control(link.control).command_set_value(scaled)


def _number_control(control: Control) -> Slider | UpDownAnalog:
    """Return the typed number control behind a numeric link (the flow only offers these two)."""
    return cast("Slider | UpDownAnalog", control)


def _range_of(control: Control) -> tuple[float | None, float | None, float | None]:
    """Return the control's ``min``, ``max`` and ``step`` — details for both number types."""
    details = _number_control(control).typed_details
    return (details.min, details.max, details.step)


def _transform_boolean(link: ValueLink, text: str) -> str | None:
    """Map ``on``/``off`` onto the control's own command word [D].

    A switch takes ``on`` and ``off`` [D §Switch]. A pushbutton takes the impulse
    ``pulse`` and nothing else here: the impulse has no matching "off", so a
    falling edge sends nothing [D §Pushbutton].
    """
    control = link.control
    if text == STATE_ON:
        return control.command_pulse() if isinstance(control, Pushbutton) else cast("Switch", control).command_on()
    if text == STATE_OFF and isinstance(control, Switch):
        return control.command_off()
    return None


def _transform_text(link: ValueLink, text: str) -> str:
    """Cut the text to the block's limit; nothing is escaped here (``text.md`` §3, F#31).

    The limit is :func:`.text.max_length_detail`, the text platform's own rule
    (WP-B.19, ``LC-B.19-1``): both spellings of the detail are read, only a
    positive whole number is one, anything else — a 0, a negative, a fraction —
    is *no limit* and leaves the platform maximum, and a valid limit is capped
    at it. The library's ``text_input_command`` is the one escaper, so a second
    escape here would double-encode.

    The import lives here on purpose: ``registry`` imports every platform module
    and ``sensor`` imports this module for its (empty) ``SCHEMAS``, so importing
    ``text`` at the top of this file would close that import ring.
    """
    from .text import max_length_detail  # noqa: PLC0415 - the registry <-> sensor ring, see the docstring

    return text[: max_length_detail(cast("TextInput", link.control).details)]


def verify_spec(link: ValueLink, value: str) -> VerifySpec | None:
    """Return the read-back of one send, or ``None`` when this send has nothing to read back.

    A slider or rocker is confirmed by its ``value`` stream, a switch by its
    ``active`` stream — on means *above* 0 there, which is what ``switch.md`` §
    state rule says and what the shared decoder does — and a text input by its
    ``text`` stream, compared as **the raw text the block reports**: the escape set
    belongs to the command path only, so a text with a ``/`` in it is confirmed by
    the ``/`` the block shows and not by the ``%2F`` that went out (``text.md`` §3,
    F#31). A pushbutton's ``active`` is a momentary press echo (``button.md`` §3),
    so a pulse is never checked: an echo that has already fallen would call a
    working link broken. Text the read-back language cannot spell (it carries a
    double quote) stays unread rather than mis-compared.

    ``value`` is the transformed value, the same text :func:`transform_value`
    answered: for a numeric link that already is the library's decimal wire form,
    so the link's sensor, the equal-value check and this read-back all speak one
    spelling.
    """
    states = link.control.states
    if link.kind == "numeric":
        state_uuid, predicate = states.get(_VALUE_STATE), f"== {value}"
    elif isinstance(link.control, Pushbutton):
        return None
    elif link.kind == "boolean":
        state_uuid, predicate = states.get(_ACTIVE_STATE), "> 0" if value == STATE_ON else "== 0"
    else:
        if '"' in value:
            return None
        state_uuid, predicate = states.get(_TEXT_STATE), f'== "{value}"'
    if state_uuid is None:
        return None
    return VerifySpec(state_uuid=state_uuid, predicate=predicate)


def build_command(link: ValueLink, value: str) -> Command:
    """Build the command for one transformed value, through the library's builders.

    A numeric transform's text already *is* the command (``number.md`` §3: the
    bare value), a boolean one already is ``on``/``off``/``pulse``; only the text
    still has to go through its builder, which owns the escaping. The read-back is
    asked for the **unescaped** value, because that is what the block reports back.
    """
    action = cast("TextInput", link.control).command_set_text(value) if link.kind == "text" else value
    return Command(uuid=link.control.uuid_action, action=action, verify=verify_spec(link, value))


# ------------------------------------------------------------------ the link's write handle


_HANDLE_DESCRIPTION: Final = LoxoneEntityDescription(key="value_link", state_keys=())


class _LinkTarget(LoxoneEntity):
    """The target control as :func:`.commands.async_send` wants it: the link's write handle.

    It is not an entity of Home Assistant — a link's only visible entity is its
    diagnostic sensor — but the one command path takes an entity, because that is
    where the lock gate of ``foundation.md`` §5 lives: an entity knows its
    control's lock because it follows ``jLocked``. So this handle follows it too,
    is never added to Home Assistant, never written to the state machine and keeps
    ``entity_id`` at ``None`` (the command path reads it in one debug line only).
    """

    def __init__(self, entry: LoxoneConfigEntry, control: Control) -> None:
        """Bind to the entry's runtime and to the target control."""
        super().__init__(entry, control, _HANDLE_DESCRIPTION, device_control=control)

    def start(self, hass: HomeAssistant) -> list[Callable[[], None]]:
        """Seed and subscribe ``jLocked``; return the unsubscribe handles to release on unload."""
        self.hass = hass
        uuid = self.control.states.get(STATE_LOCKED)
        if uuid is None:
            return []
        session = self.runtime.session
        snapshot = session.snapshot()
        if snapshot is not None and (seeded := snapshot.states.get(uuid)) is not None:
            self._apply(STATE_LOCKED, seeded.value)
        return [session.subscribe(uuid, self._on_lock)]

    @callback
    def _on_lock(self, value: StateValue) -> None:
        """Fold the reported lock in; the write gate reads it on the next send."""
        self._apply(STATE_LOCKED, value.value)


# ------------------------------------------------------------------ one running link


class _ActiveLink:
    """One running link: its listeners, its rate limit, its confirmation record, its sensor's data."""

    def __init__(self, hass: HomeAssistant, entry: LoxoneConfigEntry, link: ValueLink) -> None:
        """Bind to the entry; nothing is subscribed before :meth:`start`."""
        self.link = link
        self._hass = hass
        self._entry = entry
        self._runtime = entry.runtime_data
        self._handle = _LinkTarget(entry, link.control)
        # A push button is an edge target: its impulse is an event, not a level.
        # Only a real *off → on* transition of the transformed value presses it
        # (:meth:`_on_source`) — the setup send, the reconnect resend and an
        # attribute-only update of an on source are levels, not edges — and the
        # equal-value rule below must not swallow the second press of
        # *off → on → off → on*, because both presses send the same word.
        self._edge_target = isinstance(link.control, Pushbutton)
        self._wanted: str | None = None
        self._sent: str | None = None
        self._sent_at: datetime | None = None
        self._result = RESULT_UNKNOWN
        self._unconfirmed = 0
        self._warned = False
        self._force_next = False
        self._sending = False
        self._timer: asyncio.TimerHandle | None = None
        self._task: asyncio.Task[None] | None = None

    # ---------------------------------------------------------------- what the sensor shows

    @property
    def sensor_state(self) -> str | None:
        """The last value this link sent; ``None`` until it has sent one."""
        return self._sent

    @property
    def attributes(self) -> dict[str, Any]:
        """The link's record: when it last sent, how that ended, how often it went unconfirmed."""
        return {
            "sent_at": self._sent_at,
            "result": self._result,
            "unconfirmed_sends": self._unconfirmed,
        }

    # ---------------------------------------------------------------- lifecycle

    def start(self) -> None:
        """Subscribe to the source, the connection and the lock, then send the current value once.

        An edge target is the exception: a source that is already *on* when the
        link starts is a level, not a press. The entry reloads on every Home
        Assistant restart and on every other link's change, so a setup impulse
        here would press the button unasked — its first impulse waits for a real
        transition through :meth:`_on_source`.
        """
        for unsub in self._handle.start(self._hass):
            self._entry.async_on_unload(unsub)
        self._entry.async_on_unload(
            async_track_state_change_event(self._hass, [self.link.source_entity], self._on_source)
        )
        self._entry.async_on_unload(
            async_dispatcher_connect(self._hass, signal_connection(self._entry.entry_id), self._on_connection)
        )
        self._entry.async_on_unload(self._stop)
        if not self._edge_target:
            self._offer(transform_value(self.link, self._source_state()))

    @callback
    def _stop(self) -> None:
        """Drop the wait and the send still running: the entry is unloaded."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._task is not None and not self._task.done():
            self._task.cancel()

    def _source_state(self) -> State | None:
        """Return the source's current state; ``None`` when that entity does not exist (yet)."""
        return self._hass.states.get(self.link.source_entity)

    @callback
    def _on_source(self, event: Event[EventStateChangedData]) -> None:
        """Send what the transform makes of a source change, if it makes anything at all.

        For an edge target the question is asked of the *pair* of states: the old
        one goes through the same transform, and only a change of the transformed
        value is an edge. ``async_track_state_change_event`` fires on attribute
        changes too, so the on source whose attributes update (RSSI, ``last_seen``,
        a presence detector's distance) keeps the same transformed value on both
        sides and sends no impulse. An old state that carries nothing (the source
        did not exist yet, or was ``unavailable``/``unknown``) is no *off* either:
        a source whose integration loads after this one, or reloads, comes back
        on without anyone pressing anything.
        """
        value = transform_value(self.link, event.data["new_state"])
        if self._edge_target:
            old_state = event.data["old_state"]
            if (
                value is None
                or source_value(self.link, old_state) is None
                or value == transform_value(self.link, old_state)
            ):
                return
        self._offer(value)

    @callback
    def _on_connection(self, connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        """Reconnected: the source's current value goes out again once, whatever was sent before.

        Edge targets are skipped: the resend repeats a level the block may have
        lost across the drop, and an impulse is no level to lose — replaying the
        source's current *on* would press the button on every socket drop and
        every Miniserver reboot.
        """
        if not connected or self._edge_target:
            return
        self._force_next = True
        self._sent_at = None  # the new session is allowed to send at once
        self._offer(transform_value(self.link, self._source_state()))

    # ---------------------------------------------------------------- sending

    @callback
    def _offer(self, value: str | None) -> None:
        """Remember the newest value and send it as soon as the link is idle and allowed to.

        ``None`` sends nothing (nothing to send), and so does a value equal to the
        one already sent — send-on-change only. A forced send (a reconnect) and a
        push button's impulse (an edge, not a level: ``_edge_target``) are the two
        cases that send a value again on purpose.
        """
        if value is None or (value == self._sent and not (self._force_next or self._edge_target)):
            return
        self._wanted = value
        self._pump()

    @callback
    def _pump(self) -> None:
        """Send the wanted value now, arm the rate limit, or wait for the send already running."""
        if self._sending or self._timer is not None or self._wanted is None:
            return  # a send is running: it pumps again when it finishes
        if self._wanted == self._sent and not (self._force_next or self._edge_target):
            return
        if not self._runtime.connected:
            return  # the reconnect resends it: sending now would only come back as not_connected
        if (wait := self._seconds_until_allowed()) > 0:
            self._timer = self._hass.loop.call_later(wait, self._timer_fired)
            return
        self._task = self._entry.async_create_background_task(
            self._hass, self._async_send_current(self._wanted), name=f"{DOMAIN} value link {self.link.subentry_id}"
        )

    @callback
    def _timer_fired(self) -> None:
        """Send the newest wanted value: the minimum interval is spent."""
        self._timer = None
        self._pump()

    def _seconds_until_allowed(self) -> float:
        """Seconds until this link may send again; 0 when the interval is spent or unset."""
        if self._sent_at is None or self.link.min_interval <= 0:
            return 0.0
        return max((self._sent_at + timedelta(seconds=self.link.min_interval) - dt_util.utcnow()).total_seconds(), 0.0)

    async def _async_send_current(self, value: str) -> None:
        """Send ``value``, then look again: a newer one may have arrived while it was out."""
        self._sending = True
        self._wanted = None
        try:
            await self._async_send(value)
        finally:
            self._sending = False
        self._pump()

    async def _async_send(self, value: str) -> None:
        """Send one value through the command path and record how it ended."""
        try:
            result = await async_send(self._handle, build_command(self.link, value))
        except (HomeAssistantError, LoxoneError) as err:
            self._record_failure(err)
            return
        self._force_next = False
        self._sent = value
        self._sent_at = dt_util.utcnow()
        self._record(result)

    def _record(self, result: CommandResult) -> None:
        """Fold one command result into the link's confirmation record."""
        if result.verified is True:
            self._result = RESULT_CONFIRMED
            self._unconfirmed = 0
            self._warned = False
        elif result.verified is False:
            self._result = RESULT_UNCONFIRMED
            self._unconfirmed += 1
            if self._unconfirmed >= UNCONFIRMED_LIMIT and not self._warned:
                self._warned = True
                _LOGGER.warning(
                    "The Miniserver accepted %d value-link sends in a row to %s without ever reporting the value"
                    " back; the program may not use this control, or it overwrites the value",
                    self._unconfirmed,
                    self.link.control.uuid_action,
                )
        else:
            self._result = RESULT_NO_READ_BACK
        self._notify()

    def _record_failure(self, err: HomeAssistantError | LoxoneError) -> None:
        """Record a refused or unanswered command, deliberately not counted as unconfirmed.

        The unconfirmed counter answers "the Miniserver took the value and never
        showed it". A refusal is a different story with its own translated error,
        and the value stays unsent so a later change still reaches the control.
        Only the error class is logged: a command error text can carry the value it
        rejected.
        """
        self._result = RESULT_FAILED
        _LOGGER.debug(
            "A value-link send to %s did not go through (%s); the value stays unsent",
            self.link.control.uuid_action,
            type(err).__name__,
        )
        self._notify()

    @callback
    def _notify(self) -> None:
        """Tell this link's sensor to write its state again; a disabled sensor has no listener."""
        async_dispatcher_send(self._hass, signal_value_link(self._entry.entry_id, self.link.subentry_id))


# ------------------------------------------------------------------ the diagnostic sensor


class ValueLinkSensor(SensorEntity):
    """One link's diagnostic sensor: what it last sent, when, and how that ended.

    It sits on the **target control's** device, so an owner finds the link where
    the control is, and it is disabled by default: it diagnoses a link, it is not
    what the link is for. Unique id ``<uuidAction>-link_<subentry-id>``
    (``storage-layout.md`` §3, pre-registered by B.5). The link's own name is
    project text and stays out of the entity name (``sensor.md``: attribute only,
    never the entity name), so this entity is named by its translation key alone.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_translation_key = "value_link"

    def __init__(self, entry: LoxoneConfigEntry, active: _ActiveLink) -> None:
        """Bind to the running link and to the device of its target control."""
        link = active.link
        self._active = active
        self._entry = entry
        self._runtime = entry.runtime_data
        self._attr_unique_id = link.unique_id
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, link.control.uuid_action)})

    @property
    def native_value(self) -> str | None:
        """The last value the link sent; unknown until it has sent one."""
        return self._active.sensor_state

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The link's record (``sent_at``, ``result``, ``unconfirmed_sends``)."""
        return self._active.attributes

    @property
    def available(self) -> bool:
        """The entry's one connection signal, like every other entity of the entry."""
        return super().available and self._runtime.connected

    async def async_added_to_hass(self) -> None:
        """Follow this link's updates and the entry's connection flips; both go through ``async_on_remove``."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, signal_value_link(self._entry.entry_id, self._active.link.subentry_id), self._write
            )
        )
        self.async_on_remove(async_dispatcher_connect(self.hass, signal_connection(self._entry.entry_id), self._write))

    @callback
    def _write(self, *_: object) -> None:
        """Write the state again: the link recorded something, or the entry's connection flipped."""
        self.async_write_ha_state()


# ------------------------------------------------------------------ setup


async def async_setup_value_links(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Set up every ``value_link`` subentry of ``entry`` and watch for link changes.

    ``entry.py`` calls this once per setup, after ``start_updates()``: every
    eligible subentry gets its listener and its diagnostic sensor, and the entry
    gets a watcher that reloads it **only when a link was added, changed or
    removed**. The watcher is needed for correctness, not comfort: a removed link
    must stop sending, and a new one must start without waiting for the next
    reload.

    It watches Home Assistant's public ``SIGNAL_CONFIG_ENTRY_CHANGED`` dispatcher
    signal rather than :meth:`homeassistant.config_entries.ConfigEntry.add_update_listener`:
    an entry update listener may not exist while a reloading options flow is used
    (``OptionsFlowWithReload``, ``homeassistant/config_entries.py``), and this
    entry uses one (``options_flow.py``). Like the token write in ``entry.data``,
    every entry update reaches the watcher, so it compares the links and reloads
    only when they actually differ.

    A link whose target has left the structure is skipped with one debug line: the
    subentry stays visible to the owner, and its reconfigure fixes the target.

    When the ``sensor`` platform is not loaded for this entry there is nothing to
    add the diagnostic sensors to, so the links run **without** them instead of
    failing the entry's setup: a link's sending never depended on its sensor, and
    an entry that sends the wrong value into the house is worse than an entry
    without a diagnostic reading.
    """
    runtime = entry.runtime_data
    add_entities: AddConfigEntryEntitiesCallback | None = runtime.add_entities.get(Platform.SENSOR)
    links = _link_state(entry)

    async def on_entry_changed(change: ConfigEntryChange, updated: ConfigEntry) -> None:
        """Reload on a link change only: every entry update and every token write arrive here.

        Never while the entry is unloading. Core dispatches this entry's own
        ``UPDATED`` while it is being torn down, and a reload scheduled from
        inside a teardown queues a second teardown-and-setup cycle behind the
        running one: its fresh link start then sends the level a second time
        into the house while the previous generation's socket is still open.
        """
        if updated.state in (ConfigEntryState.UNLOAD_IN_PROGRESS, ConfigEntryState.FAILED_UNLOAD):
            return
        if change is ConfigEntryChange.UPDATED and updated.entry_id == entry.entry_id and _link_state(updated) != links:
            hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, on_entry_changed))

    for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE):
        link = link_from_subentry(subentry, runtime.structure)
        if link is None:
            _LOGGER.debug(
                "Value link %s points at a control this Miniserver no longer offers; it sends nothing",
                subentry.subentry_id,
            )
            continue
        active = _ActiveLink(hass, entry, link)
        active.start()
        if add_entities is None:
            _LOGGER.debug(
                "Value link %s runs without its diagnostic sensor: this entry has no sensor platform loaded",
                subentry.subentry_id,
            )
            continue
        add_entities([ValueLinkSensor(entry, active)], config_subentry_id=subentry.subentry_id)


def _link_state(entry: ConfigEntry) -> dict[str, Any]:
    """Return the entry's value links as plain data — what a reload is decided on."""
    return {subentry.subentry_id: dict(subentry.data) for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE)}


#: Value links add **no** registry row: a registry row is chosen by control type
#: alone, while a link belongs to one config subentry, and its unique id carries
#: that subentry's id. So B.5's import line in ``sensor.py`` stays empty by design
#: and the link sensors arrive through ``runtime.add_entities`` — the same
#: after-setup path WP-B.25 uses for devices a structure change brings in.
SCHEMAS: tuple[ControlSchema, ...] = ()


#: The value links start after the push stream (``features.py``).
FEATURE: Final = Feature(after_updates=async_setup_value_links)
