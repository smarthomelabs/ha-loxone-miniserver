"""The raw-command actions on the real ``hass`` and the fake Miniserver (WP-B.28).

``services-and-events.md`` §1 owns every rule asserted here: the target must
be a control this entry knows (an unknown uuid is an error, never a blind
send), the value is validated before the wire (K-48, owner decision O7 — no
per-control allow-list), the reply is awaited and a failure raises a
translated error at the caller, the actions are admin-only, the visualisation
password appears nowhere but the secured request, and the legacy field
``device`` still works but raises the rename repair. A validated call that
was refused shows **nothing** in ``harness.sent``: that is the difference
between validation and a blind send.

Evidence: awaited reply and the ``Code 200`` caveat [O ``F#27`` — "climate
command casing is case-insensitive on hardware", caveat]; the secured path
and its error mapping [D contract CG-F12-2]; target validation [D
``services-and-events.md`` §1].
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import probatio
import pytest
from aioloxone import (
    LoxoneArgumentError,
    LoxoneCommandRejected,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneLockedError,
    LoxoneSecuredCodeError,
    LoxoneTimeoutError,
    LoxoneUnsupportedError,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_ID, ATTR_ENTITY_ID, Platform
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from tests.conftest import (
    EntryFactory,
    FakeConfigFactory,
    HarnessFactory,
    Loxapp3With,
    SetupIntegration,
)
from tests.services.conftest import (
    BLIND,
    CELLAR,
    IO_PREFIX,
    SHUTTER,
    TEST_CODE,
    VAULT,
    set_up,
    writes,
)
from tests.services.conftest import (
    entity_id as entity_id_of,
)

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry


def _alias_issue_id(entry: MockConfigEntry) -> str:
    """The entry-scoped issue id the rename repair carries (``services-and-events.md`` §4: key + entry id)."""
    return f"legacy_field_device_{entry.entry_id}"


def _blind_device_id(hass: HomeAssistant, mock_entry: MockConfigEntry) -> str:
    """The device id of the "Living Blind" control device (identifier ``(loxone_miniserver, uuidAction)``)."""
    device = dr.async_get(hass).async_get_device_by_identifier(("loxone_miniserver", BLIND), mock_entry.entry_id)
    assert device is not None
    return device.id


async def _call(  # noqa: PLR0913 - the one call helper of the suite
    hass: HomeAssistant,
    service: str,
    data: dict[str, Any],
    *,
    code: str | None = None,
    return_response: bool = False,
    context: Context | None = None,
) -> Any:
    """One real, blocking service call of this suite (``ha-testing`` rule 2)."""
    payload: dict[str, Any] = {"value": "stop", **data}
    if code is not None:
        payload["code"] = code
    return await hass.services.async_call(
        "loxone_miniserver", service, payload, blocking=True, return_response=return_response, context=context
    )


# ------------------------------------------------------------------ happy paths


async def test_a_raw_command_is_sent_awaited_and_answers_with_the_code(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The command rides the control's command uuid, the reply is awaited, and it is returned as the response (§1)."""
    await set_up(hass, mock_config_entry, setup_integration)

    response = await _call(
        hass,
        "send_command",
        {"uuid": BLIND, "config_entry_id": mock_config_entry.entry_id, "value": "manualPosition/50"},
        return_response=True,
    )

    assert response == {"code": 200}  # a receipt, not proof of an effect [O F#27 caveat]
    assert writes(loxone_harness) == [f"{BLIND}/manualPosition/50"]


@pytest.mark.parametrize(
    "field",
    ["device_id", "entity_id", "device"],
)
async def test_a_registry_target_names_its_entry_itself(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    field: str,
) -> None:
    """A device or entity target resolves its own entry; the legacy ``device`` field carried an entity id (§1)."""
    await set_up(hass, mock_config_entry, setup_integration)
    if field == "device_id":
        target = _blind_device_id(hass, mock_config_entry)
    else:
        target = entity_id_of(hass, Platform.COVER, BLIND)

    await _call(hass, "send_command", {field: target})

    assert writes(loxone_harness) == [f"{BLIND}/stop"]


async def test_a_plain_uuid_resolves_when_exactly_one_miniserver_knows_it(  # noqa: PLR0913 - the fixtures of a two-Miniserver test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    loxapp3_with: Loxapp3With,
    setup_integration: SetupIntegration,
) -> None:
    """A uuid given alone is fine while exactly one loaded Miniserver owns it (§1, ``config_entry_id`` optional)."""
    await set_up(hass, mock_config_entry, setup_integration)
    # A second, disjoint Miniserver that does not know the uuid at all.
    document = loxapp3_with("B.8", "B.21", "B.20", uuid_shift=1)
    other = await loxone_harness_factory(
        loxone_fake_config_factory(document, serial="504F94000002", device_name="Second")
    )
    await setup_integration(hass, loxone_entry_factory(other), platforms=[])

    await _call(hass, "send_command", {"uuid": BLIND})

    assert writes(loxone_harness) == [f"{BLIND}/stop"]


async def test_a_uuid_on_two_miniservers_is_ambiguous(  # noqa: PLR0913 - the fixtures of a two-Miniserver test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    loxapp3_with: Loxapp3With,
    setup_integration: SetupIntegration,
) -> None:
    """The same uuid on two Miniservers is refused, never sent to both (C.4 duplicate-uuid case)."""
    await set_up(hass, mock_config_entry, setup_integration)
    # Same structure, different Miniserver (the C.4 duplicate-uuid case).
    document = loxapp3_with("B.8", "B.20")
    other = await loxone_harness_factory(
        loxone_fake_config_factory(document, serial="504F94000003", device_name="Twin")
    )
    await setup_integration(hass, loxone_entry_factory(other), platforms=[])

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {"uuid": BLIND})

    assert raised.value.translation_key == "ambiguous_target"
    assert writes(loxone_harness) == []


# ---------------------------------------------------------------- target refusal


async def test_an_unknown_uuid_is_refused_without_a_request(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """An unknown uuid is an error, not a blind send (§1): the socket saw nothing."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {"uuid": "00000000-0000-0000-000000000000dfff"})

    assert raised.value.translation_key == "uuid_not_in_structure"
    assert writes(loxone_harness) == []


async def test_a_read_only_control_is_refused(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The library refuses a read-only control before sending: ``control_read_only`` (§1, ``foundation.md`` §5)."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {"uuid": CELLAR})

    assert raised.value.translation_key == "control_read_only"
    assert writes(loxone_harness) == []


async def test_the_hub_device_names_no_control(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The Miniserver's own device is a real device and still no control (§1)."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {ATTR_DEVICE_ID: mock_config_entry.runtime_data.hub_device_id})

    assert raised.value.translation_key == "uuid_not_in_structure"
    assert writes(loxone_harness) == []


async def test_a_device_of_another_integration_is_refused(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``device_not_loxone``: the id exists, it is just not this integration's device (§1)."""
    await set_up(hass, mock_config_entry, setup_integration)
    stranger = dr.async_get(hass).async_get_or_create(
        config_entry_id=mock_config_entry.entry_id, identifiers={("other_integration", "x")}
    )

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {ATTR_DEVICE_ID: stranger.id})

    assert raised.value.translation_key == "device_not_loxone"
    assert writes(loxone_harness) == []


async def test_an_entity_without_a_device_is_refused(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A deviceless entity reaches no control (``foundation.md`` §1: every control entity rides a device)."""
    await set_up(hass, mock_config_entry, setup_integration)
    orphan = er.async_get(hass).async_get_or_create("sensor", "loxone_miniserver", "orphan-without-device")

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {ATTR_ENTITY_ID: orphan.entity_id})

    assert raised.value.translation_key == "device_not_loxone"
    assert writes(loxone_harness) == []


@pytest.mark.parametrize("target", [ATTR_DEVICE_ID, ATTR_ENTITY_ID, "device"])
async def test_two_targets_are_a_schema_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    target: str,
) -> None:
    """Exactly one target field: no silent precedence between ``uuid`` and a registry target (§1)."""
    await set_up(hass, mock_config_entry, setup_integration)
    second: dict[str, str] = {
        ATTR_DEVICE_ID: _blind_device_id(hass, mock_config_entry),
        ATTR_ENTITY_ID: entity_id_of(hass, Platform.COVER, BLIND),
        "device": entity_id_of(hass, Platform.COVER, BLIND),
    }

    with pytest.raises(probatio.Invalid):  # HA 2026.11 re-raises schema errors unchanged (core.py)
        await _call(hass, "send_command", {"uuid": BLIND, target: second[target]})

    assert writes(loxone_harness) == []


async def test_a_missing_target_or_value_is_a_schema_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No target, or no value, never reaches the socket."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(probatio.Invalid):
        await hass.services.async_call("loxone_miniserver", "send_command", {"value": "stop"}, blocking=True)
    with pytest.raises(probatio.Invalid):
        await hass.services.async_call("loxone_miniserver", "send_command", {"uuid": BLIND}, blocking=True)

    assert writes(loxone_harness) == []


async def test_a_one_element_target_list_from_a_yaml_target_block_works(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``target: entity_id: [cover.x]`` is the form YAML produces (review F6); it addresses one control.

    The actions address **one** control (``services-and-events.md`` §1: the
    legacy fields were one ``uuid`` **or** one ``device``), so one element is
    unwrapped and two are refused — never a first-one-wins.
    """
    await set_up(hass, mock_config_entry, setup_integration)
    blind = entity_id_of(hass, Platform.COVER, BLIND)

    await hass.services.async_call(
        "loxone_miniserver", "send_command", {"entity_id": [blind], "value": "stop"}, blocking=True
    )

    assert writes(loxone_harness) == [f"{BLIND}/stop"]

    with pytest.raises(ServiceValidationError) as raised:
        await hass.services.async_call(
            "loxone_miniserver",
            "send_command",
            {"entity_id": [blind, entity_id_of(hass, Platform.COVER, SHUTTER)], "value": "stop"},
            blocking=True,
        )
    assert raised.value.translation_key == "one_target_only"  # translated, never a raw schema error
    assert writes(loxone_harness) == [f"{BLIND}/stop"]


# ------------------------------------------------------------ entry state refusal


@pytest.mark.parametrize("entry_id", ["no-such-entry", None], ids=["unknown-id", "unloaded-entry"])
async def test_an_unreachable_entry_is_refused(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entry_id: str | None,
) -> None:
    """The entry must be **loaded** (Goal 2): a not-set-up entry or an unknown id is ``entry_not_loaded``."""
    await set_up(hass, mock_config_entry, setup_integration)
    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert mock_config_entry.state is not ConfigEntryState.LOADED
    if entry_id is None:
        entry_id = mock_config_entry.entry_id

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {"uuid": BLIND, "config_entry_id": entry_id})

    assert raised.value.translation_key == "entry_not_loaded"
    assert writes(loxone_harness) == []


async def test_the_pinned_entry_and_an_unknown_uuid(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A uuid the **named** Miniserver does not carry: ``uuid_not_in_structure``, nothing sent."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(
            hass,
            "send_command",
            {"uuid": "00000000-0000-0000-000000000000dfff", "config_entry_id": mock_config_entry.entry_id},
        )

    assert raised.value.translation_key == "uuid_not_in_structure"
    assert writes(loxone_harness) == []


async def test_a_pinned_entry_and_its_own_entity_target_agree(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``config_entry_id`` may pin the entry a registry target already names: the same entry back, sent."""
    await set_up(hass, mock_config_entry, setup_integration)

    await _call(
        hass,
        "send_command",
        {"entity_id": entity_id_of(hass, Platform.COVER, BLIND), "config_entry_id": mock_config_entry.entry_id},
    )

    assert writes(loxone_harness) == [f"{BLIND}/stop"]


async def test_a_target_from_another_miniserver_than_the_pinned_one(  # noqa: PLR0913 - the two-Miniserver fixture set
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The pinned entry and the target's entry must be one and the same Miniserver (§1)."""
    await set_up(hass, mock_config_entry, setup_integration)
    other_entry = loxone_entry_factory(
        await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000004", device_name="Pinned"))
    )
    await setup_integration(hass, other_entry, platforms=[])

    with pytest.raises(ServiceValidationError) as raised:
        await _call(
            hass,
            "send_command",
            {"entity_id": entity_id_of(hass, Platform.COVER, BLIND), "config_entry_id": other_entry.entry_id},
        )

    assert raised.value.translation_key == "device_not_loxone"
    assert writes(loxone_harness) == []


async def test_an_unknown_device_id_is_refused(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A string that names no device at all is ``device_not_loxone``, not a search error."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {ATTR_DEVICE_ID: "no-such-device-id"})

    assert raised.value.translation_key == "device_not_loxone"
    assert writes(loxone_harness) == []


# ------------------------------------------------------ refusal order (value first)


async def test_a_call_invalid_on_both_counts_hears_about_the_value(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A call with a bad value **and** an unknown target is refused on the value.

    The order is the shipped one (``_send_raw`` judges the value, then
    ``_resolve_target``), and it is the one the P.8 review's minor 2 asked to
    keep when the library's ``validate_command_path`` replaced the local rules:
    moving the validation inside the send's ``try``, after the target, would
    answer ``uuid_not_in_structure`` here instead. Both refusals happen before
    the wire, so this pins the *message* a caller gets, and that nothing was
    sent either way.
    """
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {"uuid": "no-such-uuid-at-all", "value": "a b"})

    assert raised.value.translation_key == "command_value_invalid"
    assert writes(loxone_harness) == []


# ------------------------------------------------------------- value validation


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("", id="empty"),
        pytest.param("a b", id="space"),
        pytest.param("a?x=1", id="query"),
        pytest.param("a#x", id="fragment"),
        pytest.param("u@h/a", id="userinfo-at"),
        pytest.param("a\\b", id="backslash"),
        pytest.param("a//b", id="empty-segment"),
        pytest.param("a/../b", id="dot-dot-segment"),
        pytest.param("manualPosition/5O", id="junk-numeric-argument"),
        pytest.param("x" * 201, id="over-long"),
        pytest.param("manualPosition/nan", id="nan-argument"),
        pytest.param("manualPosition/-inf", id="inf-argument"),
        pytest.param("manualPosition/1e400", id="overflowing-number"),
        pytest.param("a/%zz", id="malformed-escape"),
        pytest.param("a/%2e%2e/b", id="encoded-dot-dot"),
        pytest.param("a/%3Fx", id="encoded-query-char"),
        pytest.param("setTimer/1/2/0g1a/0", id="junk-id-argument"),
        pytest.param("x/a%2F..%2F..%2Fsys", id="dot-dot-behind-escaped-slashes"),
        pytest.param("x/a%2F.%2Fb", id="dot-behind-escaped-slashes"),
        pytest.param("a/%252E%252E/b", id="double-escaped-dot-dot"),
        pytest.param("getNodeValue/actual/1f2e;5O", id="junk-item-in-a-uuid-list"),
        pytest.param("getNodeValue/actual/1f2e;", id="empty-item-in-a-uuid-list"),
    ],
)
async def test_a_malformed_value_is_refused_before_the_wire(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    value: str,
) -> None:
    """Validation, not a blind send (§1, K-48/O7): the fake saw **no request at all**."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {"uuid": BLIND, "value": value})

    assert raised.value.translation_key == "command_value_invalid"
    assert [sent.command for sent in loxone_harness.sent if IO_PREFIX in sent.command] == []


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("hsv(200,100,100)", id="hsv"),
        pytest.param("temp(100,4483)", id="temp"),
        pytest.param("getNodeValue/1/a;b", id="node-uuid-list"),
        pytest.param("setTimer/1/2/0f1a/0", id="uuid-shaped-argument"),
        pytest.param("getNodeValue/actual/1f2e3d4c-0123-4567-ffff403fb0c34b9e", id="digit-starting-loxone-uuid"),
        pytest.param(
            "getNodeValue/actual/1f2e3d4c-0123-4567-ffff403fb0c34b9e;0a1b2c3d-0123-4567-ffff403fb0c34b9e",
            id="two-loxone-uuids",
        ),
        pytest.param("text/Pause%20%2F%20play%20now", id="library-escaped-text"),
        pytest.param("changeTo/ID12", id="scene-word"),
    ],
)
async def test_a_documented_command_shape_passes_the_validator(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    value: str,
) -> None:
    """The escape hatch stays usable for what the documents spell (review F3).

    ``hsv(...)``/``temp(...)`` are the ``ColorPickerV2`` commands (``light.md``
    §Commands, library ``lighting.py``), ``;`` separates the node uuids of
    ``getNodeValue`` (library ``energy.py``), a ``setTimer`` id argument is a
    project id that may start with a digit (library ``climate.py``), and the
    library's own escape of a text argument spells ``/`` as ``%2F``.
    """
    await set_up(hass, mock_config_entry, setup_integration)

    response = await _call(hass, "send_command", {"uuid": BLIND, "value": value}, return_response=True)

    assert response == {"code": 200}  # the receipt, nothing more [O F#27]
    assert writes(loxone_harness) == [f"{BLIND}/{value}"]


# ---------------------------------------------------------------- admin gating


@pytest.mark.parametrize("service", ["send_command", "send_secured_command"])
async def test_the_raw_command_actions_are_admin_only(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    service: str,
) -> None:
    """The raw-command escape hatch is admin-only (§1); an ordinary user is refused and nothing is sent."""
    await set_up(hass, mock_config_entry, setup_integration)
    # The auth store has no owner yet, so the FIRST user created would be made owner; create that
    # owner here to keep the plain user below it (``User.is_admin`` is ``is_owner or admin group``).
    await hass.auth.async_create_user("fixture owner")
    plain_user = await hass.auth.async_create_user("plain user")
    assert not plain_user.is_admin
    data: dict[str, Any] = {"uuid": BLIND, "value": "stop"}
    if service == "send_secured_command":
        data["code"] = TEST_CODE  # the plain action takes no code: the schema would refuse it first

    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            "loxone_miniserver", service, data, blocking=True, context=Context(user_id=plain_user.id)
        )

    assert writes(loxone_harness) == []


# ------------------------------------------------------------------ secured path


async def test_a_secured_command_with_the_right_code_is_sent_secured(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``send_secured_command`` rides ``secured_command``: the secured route, no plain write (CG-F12-2)."""
    await set_up(hass, mock_config_entry, setup_integration)

    response = await _call(
        hass, "send_secured_command", {"uuid": VAULT, "value": "arm"}, code=TEST_CODE, return_response=True
    )

    assert response == {"code": 200}
    secured = [sent for sent in loxone_harness.sent if f"/{VAULT}/arm" in sent.command]
    assert [sent.secured for sent in secured] == [True]
    assert writes(loxone_harness) == []


async def test_a_wrong_code_is_the_translated_secured_code_error_and_never_appears_in_the_log(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The fake refuses a wrong visualisation password.

    The caller gets ``secured_command_invalid_code`` and the code reached no
    log line (§1).
    """
    await set_up(hass, mock_config_entry, setup_integration)
    caplog.set_level(logging.DEBUG)

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "send_secured_command", {"uuid": VAULT, "value": "arm"}, code="wrong-code-ab13")

    assert raised.value.translation_domain == "loxone_miniserver"
    # Not B.20's invalid_code: that text reads "... for this alarm" and the raw
    # actions drive any secured control, not only alarms (review F9).
    assert raised.value.translation_key == "secured_command_invalid_code"
    assert "wrong-code-ab13" not in caplog.text
    assert writes(loxone_harness) == []


async def test_a_secured_control_refuses_the_plain_action(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The library refuses ``command()`` on an ``isSecured`` control; the caller reads ``secured_code_required``."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "send_command", {"uuid": VAULT, "value": "arm"})

    assert raised.value.translation_key == "secured_code_required"
    assert writes(loxone_harness) == []


# ----------------------------------------------------------- awaited failures


@pytest.mark.parametrize(
    ("error", "key", "expected"),
    [
        pytest.param(
            LoxoneArgumentError("refused", reason="no_such_command"),
            "command_value_invalid",
            ServiceValidationError,
            id="argument",
        ),
        pytest.param(LoxoneCommandRejected(500), "command_failed", HomeAssistantError, id="rejected"),
        pytest.param(LoxoneTimeoutError(), "command_timeout", HomeAssistantError, id="timeout"),
        pytest.param(LoxoneConnectionError(), "not_connected", HomeAssistantError, id="disconnected"),
        pytest.param(LoxoneLockedError("jLocked"), "control_locked", ServiceValidationError, id="locked"),
        pytest.param(LoxoneLockedError("read-only"), "control_read_only", ServiceValidationError, id="read-only"),
        pytest.param(
            LoxoneUnsupportedError("command", reason="secured-control"),
            "secured_code_required",
            ServiceValidationError,
            id="secured",
        ),
    ],
)
async def test_every_library_failure_reaches_the_caller_translated(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    error: LoxoneError,
    key: str,
    expected: type[HomeAssistantError],
) -> None:
    """No fire-and-forget (R7 ``action-exceptions``): each library failure is the caller's translated error.

    These wire states (a rejected arbitrary command, a timeout mid-call, a
    drop exactly at the call) are not faults the fake can inject for an
    ``io`` route, so the session call of **this entry** is patched to raise —
    the one error-the-fake-cannot-produce exemption of skill ``ha-testing``.
    The ``argument`` row is the library's refusal *before* the wire, which
    ``_send_raw`` already raises itself for a malformed value
    (``test_a_malformed_value_is_refused_before_the_wire``); this row pins the
    key such a refusal carries if it reaches translation, and without the
    branch it reads ``command_failed``.
    """

    async def refuse(*_args: object) -> None:
        raise error

    await set_up(hass, mock_config_entry, setup_integration)
    session = mock_config_entry.runtime_data.session
    with patch.object(session, "command", refuse), pytest.raises(expected) as raised:
        await _call(hass, "send_command", {"uuid": BLIND})

    assert raised.value.translation_key == key
    assert writes(loxone_harness) == []


async def test_the_secured_call_uses_secured_command(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A failure inside ``secured_command`` translates the same way (the secured half of the awaited-reply rule)."""

    async def refuse(*_args: object) -> None:
        raise LoxoneSecuredCodeError

    await set_up(hass, mock_config_entry, setup_integration)
    session = mock_config_entry.runtime_data.session
    with patch.object(session, "secured_command", refuse), pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "send_secured_command", {"uuid": VAULT, "value": "arm"}, code=TEST_CODE)

    assert raised.value.translation_key == "secured_command_invalid_code"


# ------------------------------------------------------------- legacy field alias


async def test_the_device_alias_works_and_raises_the_rename_repair(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The legacy ``device`` field still works and raises the repair pointing at ``entity_id`` (Goal 5, §1)."""
    await set_up(hass, mock_config_entry, setup_integration)
    target = entity_id_of(hass, Platform.COVER, BLIND)

    await _call(hass, "send_command", {"device": target})

    assert writes(loxone_harness) == [f"{BLIND}/stop"]
    entry_issue = ir.async_get(hass).async_get_issue("loxone_miniserver", _alias_issue_id(mock_config_entry))
    assert entry_issue is not None
    assert entry_issue.config_entry_id == mock_config_entry.entry_id
    assert entry_issue.translation_key == "legacy_field_device"
    # The legacy field held an ENTITY id (§1: "device (an entity of integration loxone)"),
    # so the rename points at entity_id — telling people to move an entity id into
    # device_id sends them into the wrong selector (review F7).
    assert entry_issue.translation_placeholders == {"new_field": "entity_id"}


async def test_a_modern_call_raises_no_repair(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The repair is for the alias, not for every call."""
    await set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, "send_command", {"uuid": BLIND, "config_entry_id": mock_config_entry.entry_id})

    assert (
        ir.async_get(hass).async_get_issue("loxone_miniserver", f"legacy_field_device_{mock_config_entry.entry_id}")
        is None
    )
