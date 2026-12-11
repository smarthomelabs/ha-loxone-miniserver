"""The one command path every write goes through (WP-B.5, ``foundation.md`` §4-§5).

:func:`async_send` awaits the library's ``command()`` / ``secured_command()`` and
returns its :class:`~aioloxone.CommandResult`; nothing here is fire-and-forget
(R7 ``action-exceptions``): a failure reaches the service caller as a translated
Home Assistant error. Entity methods that build a command and may hit a library
refusal before sending (an argument out of range) wrap themselves in
:func:`loxone_command`, which translates the same way.

Before anything is sent the entity's own decoded lock is checked with the
library's write gate ``is_writable``: a locked control is refused with a
``ServiceValidationError`` naming who holds the lock (``foundation.md`` §5 —
sending anyway would be a silent no-op on the Miniserver), a read-only one with
``control_read_only``. The library checks the same before sending and raises
``LoxoneLockedError``; that maps to the same errors.

Error translation matches **specific classes before their parents**
(``foundation.md`` §5, contract §Errors):

==============================  ==========================  ======================
library error                   Home Assistant error        translation key
==============================  ==========================  ======================
``LoxoneLockedError``           ``ServiceValidationError``  ``control_locked_by_*`` /
                                                            ``control_locked`` /
                                                            ``control_read_only``
``LoxoneArgumentError``         ``ServiceValidationError``  ``command_argument_invalid``
``LoxoneSecuredCodeError``      ``HomeAssistantError``      ``secured_code_wrong``
                                                             (a platform whose own
                                                             error text names the
                                                             code may pass another
                                                             key: the alarm panel
                                                             passes ``invalid_code``)
``LoxoneCommandError`` (rest)   ``HomeAssistantError``      ``command_failed``
``LoxoneTimeoutError``          ``HomeAssistantError``      ``command_timeout``
``LoxoneConnectionError``       ``HomeAssistantError``      ``not_connected``
``LoxoneUnsupportedError``      ``ServiceValidationError``  ``secured_code_required``
  (``secured-control``)
==============================  ==========================  ======================

Read-back (``Code 200`` proves nothing [O] R4 §2.8): with ``verify=True`` the
command's own ``VerifySpec`` (built by the library's command builders) is kept,
and a result whose ``verified`` is ``False`` is logged at debug level and handed
to :func:`on_unverified`, which sends the entry's :func:`signal_unverified` — the
hook B.29 may turn into a repair. It never raises: the write was accepted, only
its effect was not observed.
"""

from __future__ import annotations

import dataclasses
import functools
import logging
from typing import TYPE_CHECKING, Final, Literal

from aioloxone import (
    LoxoneArgumentError,
    LoxoneCommandError,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneLockedError,
    LoxoneSecuredCodeError,
    LoxoneTimeoutError,
    LoxoneUnsupportedError,
)
from aioloxone.structure import LockSource, is_writable
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util.signal_type import SignalType

from .const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine
    from typing import Any

    from aioloxone import Command, CommandResult

    from .entity import LoxoneEntity

_LOGGER = logging.getLogger(__name__)

#: Every translation key a command can fail with (B.5's fragment ``strings/en/entry.json``;
#: ``invalid_code`` is the alarm platform's own key in its fragment ``strings/en/alarm_control_panel.json``,
#: WP-B.20 ``alarm_control_panel.md`` §4).
type CommandErrorKey = Literal[
    "command_argument_invalid",
    "command_failed",
    "command_timeout",
    "control_locked",
    "control_locked_by_logic",
    "control_locked_by_visualisation",
    "control_read_only",
    "invalid_code",
    "not_connected",
    "secured_code_required",
    "secured_code_wrong",
]

#: The library's refusal word for ``command()`` on an ``isSecured`` control
#: (contract §Errors, ``LoxoneUnsupportedError.reason``).
SECURED_CONTROL: Final = "secured-control"


def signal_unverified(entry_id: str) -> SignalType[LoxoneEntity, Command, CommandResult]:
    """Return the per-entry signal :func:`on_unverified` sends (internal, ``services-and-events.md`` §3)."""
    return SignalType(f"{DOMAIN}_unverified_{entry_id}")


def on_unverified(entity: LoxoneEntity, command: Command, result: CommandResult) -> None:
    """Log and announce a write that was accepted but not confirmed by its read-back.

    Debug level only — the Miniserver may simply not echo this state — and a
    signal per entry that WP-B.29 may connect to and turn into a repair. The
    command's action text is not logged (a text input's value is user data).
    """
    _LOGGER.debug("The Miniserver did not confirm the command to %s by a state read-back", entity.entity_id)
    async_dispatcher_send(entity.hass, signal_unverified(entity.entry.entry_id), entity, command, result)


def _error(key: CommandErrorKey, *, validation: bool = False, **fields: str) -> HomeAssistantError:
    """Return a translated Home Assistant error for ``key``; ``fields`` fill its placeholders."""
    cls = ServiceValidationError if validation else HomeAssistantError
    if not fields:
        return cls(translation_domain=DOMAIN, translation_key=key)
    return cls(translation_domain=DOMAIN, translation_key=key, translation_placeholders=fields)


#: One translated sentence per lock holder (``foundation.md`` §5): the holder is
#: part of the text, never an English enum value put into a translated sentence.
_LOCK_KEYS: Final[dict[LockSource, CommandErrorKey]] = {
    LockSource.VISU: "control_locked_by_visualisation",
    LockSource.LOGIC: "control_locked_by_logic",
}
#: Shown when the Miniserver gave no reason text.
NO_REASON: Final = "-"


def _locked_error(entity: LoxoneEntity) -> HomeAssistantError:
    """Name the lock holder and the reason; the generic ``control_locked`` when the holder is unknown.

    The holder is unknown when the library refused a locked control before the
    entity's own ``jLocked`` callback ran (the entity still reads unlocked).
    """
    lock = entity.lock_state
    if (key := _LOCK_KEYS.get(lock.locked)) is None:
        return _error("control_locked", validation=True)
    return _error(key, validation=True, reason=lock.reason or NO_REASON)


def translate_error(  # noqa: PLR0911 - one branch per contract error class
    entity: LoxoneEntity, err: LoxoneError, *, wrong_code_key: CommandErrorKey = "secured_code_wrong"
) -> HomeAssistantError:
    """Map one library error to its translated Home Assistant error, most specific class first.

    The keyword argument is the translation a refused visualisation password
    carries; every caller keeps B.5's ``secured_code_wrong`` unless it names
    the code in its own error text (the alarm panel: ``invalid_code``).
    """
    if isinstance(err, LoxoneLockedError):
        if entity.lock_state.is_locked or err.reason == "jLocked":
            return _locked_error(entity)
        return _error("control_read_only", validation=True)
    if isinstance(err, LoxoneArgumentError):
        return _error("command_argument_invalid", validation=True)
    if isinstance(err, LoxoneSecuredCodeError):  # feature: wrong_code_key
        return _error(wrong_code_key)  # feature: wrong_code_key
    if isinstance(err, LoxoneCommandError):
        return _error("command_failed")
    if isinstance(err, LoxoneTimeoutError):
        return _error("command_timeout")
    if isinstance(err, LoxoneConnectionError):
        return _error("not_connected")
    if isinstance(err, LoxoneUnsupportedError) and err.reason == SECURED_CONTROL:  # feature: SECURED_CONTROL
        return _error("secured_code_required", validation=True)  # feature: SECURED_CONTROL
    return _error("command_failed")


async def async_send(
    entity: LoxoneEntity,
    command: Command,
    *,
    secured_code: str | None = None,
    verify: bool = True,
    wrong_code_key: CommandErrorKey = "secured_code_wrong",
) -> CommandResult:
    """Send one command for ``entity``'s control and await its result.

    Args:
        entity: The entity the write is for; its decoded lock is checked first.
        command: The command, built by the library's typed builders.
        verify: Keep the command's read-back (``VerifySpec``); ``False`` sends
            it without one, and the result is honestly ``verified=None``.

    Raises:
        ServiceValidationError: locked or read-only control, argument refused,
            secured control without a code.
        HomeAssistantError: any other command failure (translated).
    """
    control = entity.control
    if not is_writable(control, entity.lock_state):
        raise _locked_error(entity) if entity.lock_state.is_locked else _error("control_read_only", validation=True)
    if not verify and command.verify is not None:
        command = dataclasses.replace(command, verify=None)
    session = entity.runtime.session
    try:
        # PR 1's floor (WP-P.23b M2 #10): no visualisation password exists yet,
        # so every command goes over the plain path; the secured branch arrives
        # with the alarm panel that supplies a code (row 12).
        code: str | None = None
        code = secured_code  # feature: secured_code
        if code is None:
            result = await session.command(command)
        if code is not None:  # feature: secured_code
            result = await session.secured_command(command, code)
    except LoxoneError as err:
        err_out = translate_error(entity, err)
        err_out = translate_error(entity, err, wrong_code_key=wrong_code_key)  # feature: wrong_code_key
        raise err_out from err
    if result.verified is False:  # feature: on_unverified
        on_unverified(entity, command, result)  # feature: on_unverified
    return result


def loxone_command[**P, R](
    func: Callable[P, Awaitable[R]],
) -> Callable[P, Coroutine[Any, Any, R]]:
    """Decorate an entity method so a library error raised in it is translated.

    The method's first argument is the entity. ``async_send`` already
    translates; this catches what the method's own command building raises
    before it gets there (``LoxoneArgumentError`` from a builder).
    """

    @functools.wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return await func(*args, **kwargs)
        except LoxoneError as err:
            entity: LoxoneEntity = args[0]  # type: ignore[assignment]
            raise translate_error(entity, err) from err

    return wrapper
