"""The ``alarm_control_panel`` platform: the burglar alarm block (WP-B.20, ``alarm_control_panel.md``).

One panel per ``Alarm`` control, the control's main entity, unique id
``<uuidAction>`` (``alarm_control_panel.md`` §1, frozen takeover id); a smart
alarm is not a panel and gets none (§1). The panel state is derived from the
block's independent reported states in one place — the library's
``alarm_mode_from_states`` decides the armed part, the level check sits in
front of it, and nothing is assumed before a report arrives: ``unknown`` until
the Miniserver speaks, **level ≥ 1 → triggered** whatever the armed flag says
[the ids are [D Structure File v17 p. 28]; the ``0`` resting value and this
precedence are [I] → ``LC-B.20-1``, ``LC-B.16-1``], **arming = not armed +
``armedAt`` in the
future** [I] the exit-delay reading (``LC-R.5a-12``), and **``pending`` is
never used** — ``nextLevelAt`` is an alarm escalation timer, not an entry
delay (§2, final decision).

The four Home Assistant arm modes collapse onto the two live-verified
commands through the library's ``alarm_arm_command``: arm home and night send
``delayedon/0`` (movement **suppressed**), arm away and vacation send
``delayedon/1``, disarm sends ``off`` [O ``F#1``, read back on a real block
2026-09-13 — do not re-guess this from the argument's name]. A command awaits
its reply and never sets the panel state locally (§3, ``foundation.md`` §4):
``arming`` is what the countdown looks like, not an assumed armed state.

The code question follows ``isSecured``, not the ``securedDetails`` flag:
``requires_code(is_secured=…)`` decides whether arm *and* disarm ask for the
visualisation password, whose **format** is the entry option
``alarm_code_format`` (default ``text``, decision D14, because ``F#33`` — a
password with a letter — is still open; §4, ``storage-layout.md`` §1). The
code travels only in ``session.secured_command`` and never lands in a log,
an attribute or an exception (``foundation.md`` §10). A wrong code
(``LoxoneSecuredCodeError``) surfaces as ``invalid_code``, a missing one as
``code_required``.

The panel offers no trigger (no documented "raise the alarm now" command) and
no acknowledge: ``quit`` is the *Acknowledge* **button** of ``WP-B.15``
(``button.md`` §2, E-83) and this platform never sends it (§3).
``PARALLEL_UPDATES`` follows ``foundation.md`` §3 (the platform sends
commands).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from aioloxone import Command
from aioloxone.controls.security import (
    Alarm,
    AlarmArmMode,
    AlarmMode,
    alarm_delay,
    alarm_mode_from_states,
    requires_code,
    unix_timestamp,
)
from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityDescription,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
    CodeFormat,
)
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from . import platform_setup, unique_ids
from .commands import async_send, loxone_command
from .const import (
    ALARM_CODE_FORMAT_NUMBER,
    CONF_ALARM_CODE_FORMAT,
    DEFAULT_ALARM_CODE_FORMAT,
    DOMAIN,
)
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from aioloxone import StateValue
    from aioloxone.structure import Control
    from homeassistant.core import CALLBACK_TYPE, HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

_LOGGER = logging.getLogger(__name__)

# The block's state names, verbatim from the Structure File's Alarm section
# (v17 p. 27-28); the library keeps the same names in ``controls/security.py``.
_ARMED: Final = "armed"
_DISABLED_MOVE: Final = "disabledMove"
_ARMED_AT: Final = "armedAt"
_NEXT_LEVEL_AT: Final = "nextLevelAt"
_LEVEL: Final = "level"
_NEXT_LEVEL: Final = "nextLevel"

#: The first level id that is the alarm going off. ``0`` means "no active
#: alarm"; any level at or above this is, whatever the armed flag says
#: [D Structure File v17 p. 28].
_LEVEL_ACTIVE: Final = 1

#: This platform's own extra attributes on top of the shared eight
#: (``alarm_control_panel.md`` §5; ``foundation.md`` §8 is the shared set).
ATTR_LEVEL: Final = "level"
ATTR_NEXT_LEVEL: Final = "next_level"
ATTR_ARMED_AT: Final = "armed_at"
ATTR_NEXT_LEVEL_AT: Final = "next_level_at"
ATTR_ARMED_DELAY: Final = "armed_delay"

#: The three armed panel states the library's read result maps to; an undecided
#  reading (armed reported, movement not yet) has no entry, and a library member
#  this build does not know is looked up defaulted, never raised: unknown shows.
_PANEL_BY_MODE: Final[Mapping[AlarmMode, AlarmControlPanelState]] = {
    AlarmMode.DISARMED: AlarmControlPanelState.DISARMED,
    AlarmMode.ARMED_HOME: AlarmControlPanelState.ARMED_HOME,
    AlarmMode.ARMED_AWAY: AlarmControlPanelState.ARMED_AWAY,
}


# ----------------------------------------------------------------- state reading


def _number(value: object) -> float | None:
    """Return ``value`` as a finite number, or ``None`` for no information (``foundation.md`` §7).

    A boolean is never a number; text that reads as a number is one, because
    states arrive with mixed JSON types [I] → ``LC-R.5a-16`` (the ``F#27``
    note records a zero delivered as text, on a command *reply*), everything
    else is no information — never a defaulted zero. Non-finite parses
    (``inf``, ``nan``, an overflowing literal) are no information too: junk
    must never reach the loudest panel state.
    """
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return None
    try:
        parsed = float(value)
    except ValueError:
        return None
    return parsed if math.isfinite(parsed) else None


def _exit_delay_running(armed_at: datetime | None, now: datetime) -> bool:
    """Whether the countdown to ``armedAt`` is what the owner is watching [I].

    ``armedAt`` is the arm instant in Unix seconds, ``0`` = never armed
    [D Structure File v17 p. 28]; reading *an armed-in-the-future timestamp on
    a not-armed block* as the exit-delay countdown is the inference that makes
    ``arming`` visible at all — the 2026-09-13 run saw ``delayedon`` start a
    countdown before ``armed`` flipped [O ``F#1``], which is consistent with it
    but does not prove the block writes ``armedAt`` when the countdown starts
    → ``LC-R.5a-12``. ``alarm_control_panel.md`` §2 keeps the row; ``0`` is a
    value, never truthiness, and the comparison runs only on a real timestamp.
    """
    return armed_at is not None and armed_at > now


def alarm_panel_state(values: Mapping[str, RawValue], now: datetime) -> AlarmControlPanelState | None:
    """Derive the panel state from the reported states, first match wins (``alarm_control_panel.md`` §2).

    The order is the §2 table: an active level outranks everything (it is the
    alarm going off *whatever* the armed flag says); without a single ``armed``
    report the panel is ``unknown`` — "disarmed" there would be a safety lie on
    every restart (§2, §7); then the exit-delay row, then the library's armed
    reading. ``AlarmControlPanelState.PENDING`` is unreachable by design:
    ``nextLevelAt`` schedules the next alarm *level*, and calling that an entry
    delay would tell the owner they can still walk in while the siren is
    already scheduled (§2).
    """
    level = _number(values.get(_LEVEL))
    if level is not None and level >= _LEVEL_ACTIVE:
        return AlarmControlPanelState.TRIGGERED
    if _ARMED not in values:
        return None
    mode = alarm_mode_from_states(values[_ARMED], values.get(_DISABLED_MOVE))
    if mode is AlarmMode.DISARMED and _exit_delay_running(unix_timestamp(values.get(_ARMED_AT)), now):
        return AlarmControlPanelState.ARMING
    if mode is None:
        # Armed was reported but the movement flag has not been: home or away
        # is genuinely undecided, and guessing either is what F#1 warns about.
        return None
    # Total lookup: a library AlarmMode this build does not know shows unknown
    # (rendered from None), never a KeyError on a safety entity.
    return _PANEL_BY_MODE.get(mode)


def _whole_if_whole(value: float) -> float | int:
    """Render a documented whole-number reading (a level id) without a trailing ``.0``."""
    return int(value) if value.is_integer() else value


def alarm_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, object]:
    """Return this panel's §5 extra attributes: the level ids, the timestamps, the delay between them.

    ``armed_at`` and ``next_level_at`` are rendered as datetimes for cards,
    absent when the block reported the documented ``0`` = never/none —
    ``unix_timestamp`` is the library's reader and says ``None`` for ``0`` and
    for junk (§2, §5). ``armed_delay`` is the **whole window between those two
    timestamps**: the library's ``alarm_delay`` = ``nextLevelAt - armedAt``,
    whole seconds — *not* a remaining-time countdown (§5's wording reads
    loosely against the pinned helper; this integration runs no timer and
    subtracts nothing from the clock), so it stays constant while a delay
    counts down (§5, owner question filed in the WP-B.20 report). Nothing here
    is a secret: the visualisation password is not a state and reaches no
    attribute (``foundation.md`` §10).
    """
    attributes: dict[str, object] = {}
    if (level := _number(values.get(_LEVEL))) is not None:
        attributes[ATTR_LEVEL] = _whole_if_whole(level)
    if (next_level := _number(values.get(_NEXT_LEVEL))) is not None:
        attributes[ATTR_NEXT_LEVEL] = _whole_if_whole(next_level)
    if (armed_at := unix_timestamp(values.get(_ARMED_AT))) is not None:
        attributes[ATTR_ARMED_AT] = armed_at
    if (next_level_at := unix_timestamp(values.get(_NEXT_LEVEL_AT))) is not None:
        attributes[ATTR_NEXT_LEVEL_AT] = next_level_at
    if (delay := alarm_delay(values.get(_ARMED_AT), values.get(_NEXT_LEVEL_AT))) is not None:
        attributes[ATTR_ARMED_DELAY] = int(delay.total_seconds())
    return attributes


# -------------------------------------------------------------------- code rules


def alarm_code_format(option: str) -> CodeFormat:
    """Map the entry option ``alarm_code_format`` to the code field format (§4) [R].

    ``text`` (the stored default, decision D14) accepts any visualisation
    password; ``number`` shows a numeric keypad. The mapping is total — a
    stored value this build does not know falls back to the default rather
    than locking a secured alarm behind a field that rejects its own
    password — because ``F#33`` (a password with a letter) is still open and
    ``number`` would reject a correct code in the UI before it ever reaches
    the Miniserver.
    """
    return CodeFormat.NUMBER if option == ALARM_CODE_FORMAT_NUMBER else CodeFormat.TEXT


# ----------------------------------------------------------------------- entity


@dataclass(frozen=True, kw_only=True)
class LoxoneAlarmPanelDescription(LoxoneEntityDescription, AlarmControlPanelEntityDescription):
    """A Loxone alarm: the block's reported states, read through the helpers above."""


class LoxoneAlarmPanel(LoxoneEntity, AlarmControlPanelEntity):
    """One alarm panel per ``Alarm`` block (``alarm_control_panel.md`` §1)."""

    entity_description: LoxoneAlarmPanelDescription
    # No TRIGGER feature: no documented "raise the alarm now" command exists, and
    # advertising it would arm or silence by accident (§3). No acknowledge
    # capability exists in this domain either — quit is WP-B.15's button.
    _attr_supported_features = (
        AlarmControlPanelEntityFeature.ARM_HOME
        | AlarmControlPanelEntityFeature.ARM_AWAY
        | AlarmControlPanelEntityFeature.ARM_NIGHT
        | AlarmControlPanelEntityFeature.ARM_VACATION
    )

    # -------------------------------------------------------------- reading

    @property
    def alarm_state(self) -> AlarmControlPanelState | None:
        """The panel state the Miniserver's own reports add up to (§2); never an assumed one."""
        return alarm_panel_state(self.values, dt_util.utcnow())

    @property
    def _asks_for_code(self) -> bool:
        """Whether this block demands the visualisation password: ``isSecured`` alone (§4).

        The ``securedDetails`` flag means something else entirely (secured
        *details* to fetch) — keying the prompt on it would let a real secured
        alarm never ask and reject the command instead (E-82); this platform
        does not read that flag.
        """
        return requires_code(is_secured=self.control.is_secured)

    @property
    def code_arm_required(self) -> bool:
        """A secured alarm asks for the code on arm *and* disarm; an unsecured one never (§4)."""
        return self._asks_for_code

    @property
    def code_format(self) -> CodeFormat | None:
        """The entry option's format for a secured block, ``None`` for an unsecured one (§4, D14)."""
        if not self._asks_for_code:
            return None
        return alarm_code_format(self.entry.options.get(CONF_ALARM_CODE_FORMAT, DEFAULT_ALARM_CODE_FORMAT))

    @callback
    def _on_value(self, name: str, value: StateValue) -> None:
        """Store a report, except an unreadable ``level``, which is dropped with one debug line.

        Integrator ruling 2026-11-18: a level reading that cannot be decoded is
        no information *about the alarm* — never a "quiet". It is ignored, so
        the last decoded level stays in force: junk arriving after a real
        trigger cannot drop the panel out of ``triggered``, and junk before any
        valid level leaves the panel with no level at all (``foundation.md``
        §7: junk is no information, and here no information must not even
        overwrite information). Every applied report re-arms the exit-delay
        timer below, because ``armedAt`` may just have moved.
        """
        if name == _LEVEL and _number(value.value) is None:
            _LOGGER.debug(
                "%s: ignored an unreadable level report; the last decoded level stays in force",
                self.entity_id,
            )
            return
        super()._on_value(name, value)
        self._async_track_armed_at()

    # ------------------------------------------------------- exit-delay timer

    #: One-shot re-evaluation at ``armedAt`` while the countdown runs; ``None`` when none is pending.
    _armed_at_timer: CALLBACK_TYPE | None = None

    async def async_added_to_hass(self) -> None:
        """Seed and subscribe, then arm the one-shot re-evaluation if a countdown is already running."""
        await super().async_added_to_hass()
        self.async_on_remove(self._async_cancel_armed_at_timer)
        self._async_track_armed_at()

    @callback
    def _async_cancel_armed_at_timer(self) -> None:
        """Drop a pending re-evaluation: the countdown it waited for is over or moved."""
        if self._armed_at_timer is not None:
            self._armed_at_timer()
            self._armed_at_timer = None

    @callback
    def _async_armed_at_elapsed(self, _now: datetime) -> None:
        """``armedAt`` passed: re-derive the state — the block may push nothing at the arm instant."""
        self._armed_at_timer = None
        self.async_write_ha_state()

    @callback
    def _async_track_armed_at(self) -> None:
        """Re-schedule the state re-evaluation at ``armedAt`` while the exit delay reads as running [I].

        ``arming`` is otherwise only ever recomputed when a push arrives;
        whether the block pushes anything when the countdown completes — or
        when the owner disarms during it — is exactly what is unknown
        (`LC-R.5a-12`), so the panel must not sit showing ``arming`` forever
        if nothing comes. One timer, replaced whenever ``armedAt`` moves,
        cancelled on removal; it only writes state, the deciders derive the
        value.
        """
        self._async_cancel_armed_at_timer()
        armed_at = unix_timestamp(self.values.get(_ARMED_AT))
        if armed_at is not None and _exit_delay_running(armed_at, dt_util.utcnow()):
            self._armed_at_timer = async_track_point_in_utc_time(self.hass, self._async_armed_at_elapsed, armed_at)

    # -------------------------------------------------------------- writing

    @loxone_command
    async def async_alarm_arm_home(self, code: str | None = None) -> None:
        """Arm with movement suppressed: ``delayedon/0`` [O ``F#1``, confirmed 2026-09-13]."""
        await self._async_alarm_command(AlarmArmMode.HOME, code)

    @loxone_command
    async def async_alarm_arm_night(self, code: str | None = None) -> None:
        """Arm night, which is home — Loxone has no separate night command (§3) [O ``F#1``]."""
        await self._async_alarm_command(AlarmArmMode.HOME, code)

    @loxone_command
    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        """Arm leaving movement armed: ``delayedon/1`` [O ``F#1``, confirmed 2026-09-13]."""
        await self._async_alarm_command(AlarmArmMode.AWAY, code)

    @loxone_command
    async def async_alarm_arm_vacation(self, code: str | None = None) -> None:
        """Arm vacation, which is away (§3) [O ``F#1``]."""
        await self._async_alarm_command(AlarmArmMode.AWAY, code)

    @loxone_command
    async def async_alarm_disarm(self, code: str | None = None) -> None:
        """Disarm with ``off`` [D Structure File v17 p. 29]; the state follows the next report."""
        await self._async_alarm_command(None, code)

    async def _async_alarm_command(self, mode: AlarmArmMode | None, code: str | None) -> None:
        """Send one library-built alarm command and await its reply; the code only rides a secured write (§4).

        A secured block demanded the visualisation password: without one the
        call stops here as the translated ``code_required`` rather than letting
        the Miniserver reject a plain command the owner was never asked to
        authorise. The command itself is the library's (``Alarm.arm`` /
        ``Alarm.disarm``); the shown state is whatever the block pushes next,
        never this command (``foundation.md`` §3). An unsecured block ignores
        any code passed to it — it is not asked for and does not belong on the
        wire.
        """
        alarm = cast("Alarm", self.control)
        action = alarm.arm(mode) if mode is not None else alarm.disarm()
        secured = self._asks_for_code
        if secured and (code is None or code == ""):
            # Explicit None-or-empty (no truthiness, foundation §7): core hands
            # an empty code in as None today, an empty string must mean the same.
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="code_required")
        await async_send(
            self,
            Command(uuid=self.control.uuid_action, action=action),
            secured_code=code if secured else None,
            wrong_code_key="invalid_code",
        )


# -------------------------------------------------------------------------- rows


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Alarm.loxone_type}),
        platform=Platform.ALARM_CONTROL_PANEL,
        description=LoxoneAlarmPanelDescription(
            key="alarm_panel",
            # jLocked is subscribed by the base for every entity (foundation.md §5).
            state_keys=(_ARMED, _DISABLED_MOVE, _ARMED_AT, _NEXT_LEVEL_AT, _LEVEL, _NEXT_LEVEL),
            unique_id_fn=unique_ids.primary,
            primary=True,
            writes=True,
            attrs_fn=alarm_attributes,
        ),
        entity_cls=LoxoneAlarmPanel,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.ALARM_CONTROL_PANEL)
