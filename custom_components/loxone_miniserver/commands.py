"""Send Loxone commands and translate their errors."""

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

    from aioloxone import Command, CommandResult, MiniserverClient

    from .entity import LoxoneEntity

_LOGGER = logging.getLogger(__name__)

type CommandErrorKey = Literal[
    "command_argument_invalid",
    "command_failed",
    "command_timeout",
    "control_locked",
    "control_locked_by_logic",
    "control_locked_by_visualisation",
    "control_read_only",
    "invalid_code",  # feature: wrong_code_key
    "not_connected",
    "secured_code_required",  # feature: SECURED_CONTROL
    "secured_code_wrong",  # feature: wrong_code_key
]

#: The library's refusal reason for a secured control sent a plain command.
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


#: Use a separate translation for each lock holder.
_LOCK_KEYS: Final[dict[LockSource, CommandErrorKey]] = {
    LockSource.VISU: "control_locked_by_visualisation",
    LockSource.LOGIC: "control_locked_by_logic",
}
NO_REASON: Final = "-"


def _locked_error(entity: LoxoneEntity) -> HomeAssistantError:
    """Translate a lock refusal using the latest reported holder and reason."""
    lock = entity.lock_state
    if (key := _LOCK_KEYS.get(lock.locked)) is None:
        return _error("control_locked", validation=True)
    return _error(key, validation=True, reason=lock.reason or NO_REASON)


def translate_error(  # noqa: PLR0911 - one branch per contract error class
    entity: LoxoneEntity, err: LoxoneError, *, wrong_code_key: CommandErrorKey = "secured_code_wrong"
) -> HomeAssistantError:
    """Map a library error to its translated Home Assistant error."""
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


async def _send_plain(session: MiniserverClient, command: Command) -> CommandResult:
    """Send one command over the plain path and await its result."""
    return await session.command(command)


async def _send_secured(session: MiniserverClient, command: Command, secured_code: str) -> CommandResult:
    """Send one command with a visualisation password and await its result."""
    return await session.secured_command(command, secured_code)


async def async_send(
    entity: LoxoneEntity,
    command: Command,
    *,
    secured_code: str | None = None,
    verify: bool = True,
    wrong_code_key: CommandErrorKey = "secured_code_wrong",
) -> CommandResult:
    """Check that the control is writable, then send the command and await its reply."""
    control = entity.control
    if not is_writable(control, entity.lock_state):
        raise _locked_error(entity) if entity.lock_state.is_locked else _error("control_read_only", validation=True)
    if not verify and command.verify is not None:
        command = dataclasses.replace(command, verify=None)
    session = entity.runtime.session
    try:
        if secured_code is not None:  # feature: secured_code
            secured = await _send_secured(session, command, secured_code)
            if secured.verified is False:  # feature: on_unverified
                on_unverified(entity, command, secured)  # feature: on_unverified
            return secured
        result = await _send_plain(session, command)
    except LoxoneError as err:
        raise translate_error(
            entity,
            err,
            wrong_code_key=wrong_code_key,  # feature: wrong_code_key
        ) from err
    if result.verified is False:  # feature: on_unverified
        on_unverified(entity, command, result)  # feature: on_unverified
    return result


def loxone_command[**P, R](
    func: Callable[P, Awaitable[R]],
) -> Callable[P, Coroutine[Any, Any, R]]:
    """Translate library errors raised by a command method."""

    @functools.wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return await func(*args, **kwargs)
        except LoxoneError as err:
            entity: LoxoneEntity = args[0]  # type: ignore[assignment]
            raise translate_error(entity, err) from err

    return wrapper
