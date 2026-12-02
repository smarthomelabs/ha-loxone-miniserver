"""The command path: awaited, translated, read back (WP-B.5, ``foundation.md`` §4-§5).

Every write is a real ``hass.services.async_call(..., blocking=True)`` against the
fake. The fake answers a refused write with ``LL_CODE_477`` (the kit has no
``Code 500`` fault for a plain ``io`` write; any non-success code is the same
``LoxoneCommandRejected``), and ``NO_REPLIES`` leaves a write unanswered.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Any, get_args
from unittest.mock import patch

import pytest
from aioloxone import (
    Command,
    CommandResult,
    LoxoneArgumentError,
    LoxoneCommandRejected,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneLockedError,
    LoxoneSecuredCodeError,
    LoxoneTimeoutError,
    LoxoneUnsupportedError,
)
from aioloxone.testing import Fault
from aioloxone.transport import MiniserverClient
from custom_components.loxone_miniserver import platform_setup
from custom_components.loxone_miniserver.commands import CommandErrorKey, signal_unverified, translate_error
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.services import ServiceErrorKey
from homeassistant.const import STATE_ON, Platform
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.translation import async_get_translations
from tests.helpers import wait_until
from tests.registry.conftest import GARAGE, HALL, HALL_ACTIVE, VAULT, state_of
from tests.registry.dummy import DUMMY_PLATFORMS, SWITCH_ROW, DummySwitch, switch_for

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration

pytestmark = pytest.mark.usefixtures("dummy_registry")

SWITCH = "switch.hallway_hall_light"
IO_ROUTE = f"jdev/sps/io/{HALL}"


async def _turn(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call("switch", service, {"entity_id": SWITCH}, blocking=True)


def _writes(harness: MiniserverHarness) -> list[str]:
    return [sent.command for sent in harness.sent if sent.command.startswith(IO_ROUTE)]


async def test_a_refused_command_raises_command_failed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A non-success ``Code`` reaches the caller as the translated ``command_failed`` - awaited, not lost."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    loxone_harness.inject(Fault.LL_CODE_477, route=IO_ROUTE)

    with pytest.raises(HomeAssistantError) as raised:
        await _turn(hass, "turn_on")

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "command_failed"
    assert _writes(loxone_harness) == [f"{IO_ROUTE}/on"]


async def test_a_confirmed_write_is_verified(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The fake moves ``active`` on ``on``: no error, ``verified`` True, the state from the push (rule 3)."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    loxone_harness.echo(HALL, "on", HALL_ACTIVE, 1.0)
    signalled: list[Any] = []
    async_dispatcher_connect(
        hass, signal_unverified(mock_config_entry.entry_id), callback(lambda *args: signalled.append(args))
    )

    await _turn(hass, "turn_on")

    entity = switch_for(HALL)
    assert entity.results == [CommandResult(code=200, value="1", verified=True)]
    await wait_until(lambda: state_of(hass, SWITCH).state == STATE_ON)
    assert signalled == []


async def test_an_unconfirmed_write_is_reported_not_raised(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``Code 200`` proves nothing (R4 §2.8): no read-back → ``verified`` False, a debug line and the B.29 signal."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    signalled: list[tuple[Any, ...]] = []
    async_dispatcher_connect(
        hass, signal_unverified(mock_config_entry.entry_id), callback(lambda *args: signalled.append(args))
    )
    caplog.set_level("DEBUG", logger="custom_components.loxone_miniserver.commands")

    await _turn(hass, "turn_on")

    entity = switch_for(HALL)
    assert entity.results[0].verified is False
    assert len(signalled) == 1
    assert signalled[0][0] is entity
    assert signalled[0][1].action == "on"
    assert "did not confirm the command to switch.hallway_hall_light" in caplog.text
    assert state_of(hass, SWITCH).state != STATE_ON  # a command never sets a state


async def test_an_unanswered_write_raises_command_timeout(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No reply inside the session's command timeout → ``command_timeout``."""
    with patch(
        "custom_components.loxone_miniserver.entry.MiniserverClient",
        functools.partial(MiniserverClient, command_timeout=0.5),
    ):
        await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    loxone_harness.inject(Fault.NO_REPLIES)

    with pytest.raises(HomeAssistantError) as raised:
        await _turn(hass, "turn_on")

    loxone_harness.clear_faults()
    assert raised.value.translation_key == "command_timeout"


async def test_a_closed_pass_raises_not_connected(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The library's "no open pass" → ``not_connected``.

    The fake cannot produce it through a service call: the moment the pass ends
    the entity is unavailable and Home Assistant skips it. So the session's own
    refusal is reproduced on the session object (ha-testing rule 4: patch the
    library boundary only for an error the fake cannot produce).
    """
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)

    async def no_open_pass(cmd: Command) -> CommandResult:
        message = "no open pass"
        raise LoxoneConnectionError(message)

    monkeypatch.setattr(mock_config_entry.runtime_data.session, "command", no_open_pass)

    with pytest.raises(HomeAssistantError) as raised:
        await _turn(hass, "turn_on")

    assert raised.value.translation_key == "not_connected"
    assert _writes(loxone_harness) == []


async def test_a_builder_refusal_is_a_validation_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``@loxone_command`` translates a library refusal raised before sending (``LoxoneArgumentError``)."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)

    with pytest.raises(ServiceValidationError) as raised:
        await _turn(hass, "turn_off")

    assert raised.value.translation_key == "command_argument_invalid"
    assert _writes(loxone_harness) == []


@pytest.mark.parametrize(
    ("error", "key", "validation"),
    [
        pytest.param(LoxoneLockedError("jLocked"), "control_locked", True, id="locked"),
        pytest.param(LoxoneLockedError("read-only"), "control_read_only", True, id="read-only"),
        pytest.param(
            LoxoneArgumentError("x", reason="no_such_command"), "command_argument_invalid", True, id="argument"
        ),
        pytest.param(LoxoneSecuredCodeError(), "secured_code_wrong", False, id="secured-code"),
        pytest.param(LoxoneCommandRejected(477), "command_failed", False, id="rejected"),
        pytest.param(LoxoneTimeoutError("late"), "command_timeout", False, id="timeout"),
        pytest.param(LoxoneConnectionError("gone"), "not_connected", False, id="connection"),
        pytest.param(
            LoxoneUnsupportedError("secured-control", reason="secured-control"),
            "secured_code_required",
            True,
            id="secured-control",
        ),
        pytest.param(LoxoneError("other"), "command_failed", False, id="other"),
    ],
)
async def test_error_translation_matches_the_specific_class_first(  # noqa: PLR0913 - fixtures plus three columns
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    error: LoxoneError,
    key: str,
    validation: bool,  # noqa: FBT001 - a parameter column
) -> None:
    """``foundation.md`` §5: ``LoxoneLockedError`` before its parent ``LoxoneCommandError``, and so on."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    entity = switch_for(HALL)

    translated = translate_error(entity, error)

    assert translated.translation_key == key
    assert isinstance(translated, ServiceValidationError) is validation


async def test_every_command_error_key_has_text(hass: HomeAssistant) -> None:
    """Each translation key the command path can raise exists in English, with its placeholders."""
    translations = await async_get_translations(hass, "en", "exceptions", [DOMAIN])

    for key in get_args(CommandErrorKey.__value__):
        assert f"component.{DOMAIN}.exceptions.{key}.message" in translations
    for key in get_args(ServiceErrorKey.__value__):  # the services._fail helper's whole key set
        assert f"component.{DOMAIN}.exceptions.{key}.message" in translations
    for holder in ("visualisation", "logic"):
        assert "{reason}" in translations[f"component.{DOMAIN}.exceptions.control_locked_by_{holder}.message"]
    assert "{" not in translations[f"component.{DOMAIN}.exceptions.control_locked.message"]


async def test_a_read_only_control_is_refused_before_sending(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Even a write entity added later (B.25) for a read-only control never reaches the wire: ``control_read_only``."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    runtime = mock_config_entry.runtime_data
    garage = runtime.structure.all_controls[GARAGE]
    runtime.add_entities[Platform.SWITCH](
        [DummySwitch(mock_config_entry, garage, SWITCH_ROW.description, device_control=garage)]
    )
    await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError) as raised:
        await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.hallway_garage_light"}, blocking=True)

    assert raised.value.translation_key == "control_read_only"
    assert not [sent for sent in loxone_harness.sent if GARAGE in sent.command]


async def test_a_write_without_read_back_is_unverified_none(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """``verify=False`` drops the command's read-back: the result says ``verified=None``, not False."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    signalled: list[tuple[Any, ...]] = []
    async_dispatcher_connect(
        hass, signal_unverified(mock_config_entry.entry_id), callback(lambda *args: signalled.append(args))
    )

    await _turn(hass, "toggle")

    assert switch_for(HALL).results == [CommandResult(code=200, value="0", verified=None)]
    assert signalled == []  # verified None is "not asked", not "not confirmed" (review M9)


async def test_a_secured_control_is_written_with_the_code(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``isSecured``: no code → ``secured_code_required``, a wrong one → ``secured_code_wrong``, the right one works."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    vault = {"entity_id": "switch.hallway_vault_switch"}

    with pytest.raises(ServiceValidationError) as missing:
        await hass.services.async_call("switch", "turn_on", vault, blocking=True)
    monkeypatch.setattr(DummySwitch, "code", "not-the-code")
    with pytest.raises(HomeAssistantError) as wrong:
        await hass.services.async_call("switch", "turn_on", vault, blocking=True)
    monkeypatch.setattr(DummySwitch, "code", loxone_harness.fake.config.visu_code)
    await hass.services.async_call("switch", "turn_on", vault, blocking=True)

    assert missing.value.translation_key == "secured_code_required"
    assert wrong.value.translation_key == "secured_code_wrong"
    assert [sent.secured for sent in loxone_harness.sent if VAULT in sent.command][-1] is True
    assert switch_for(VAULT).results[-1].code == 200


async def test_the_duplicate_uuid_hook_can_veto_an_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
    entity_registry: er.EntityRegistry,
) -> None:
    """``claim_unique_id`` is consulted for every entity (C.4 fills the guard of R8 §3)."""
    monkeypatch.setattr(platform_setup, "claim_unique_id", lambda hass, platform, uid, entry_id: uid != HALL)

    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)

    assert entity_registry.async_get_entity_id("switch", DOMAIN, HALL) is None
    assert entity_registry.async_get_entity_id("switch", DOMAIN, VAULT) is not None
