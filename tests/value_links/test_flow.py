"""The link's UI half: the ``value_link`` subentry flow (WP-B.27).

Every test drives the flow through ``hass.config_entries.subentries`` — the path
the integration page takes — and asserts on what Home Assistant stored
(``ha-testing`` rules 2 and 3: no flow method is called directly, nothing is
asserted that the owner could not see).

``tests/config_flow/test_extension_points.py`` pins the other half of
``async_get_supported_subentry_types``: an entry that is not loaded offers
nothing, because it has no structure to pick an input out of.
"""

from __future__ import annotations

import json
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver.config_flow import LoxoneConfigFlow
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.subentry_flow import ValueLinkSubentryFlow
from custom_components.loxone_miniserver.value_links import (
    CONF_MIN_INTERVAL,
    CONF_OFFSET,
    CONF_SCALE,
    CONF_SOURCE_ATTRIBUTE,
    CONF_SOURCE_ENTITY,
    CONF_TARGET_UUID,
    SUBENTRY_TYPE,
)
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant.common import MockConfigEntry
from tests.quality_scale.rulefile import EN_JSON
from tests.value_links.conftest import (
    DIMMER,
    HALLWAY,
    LCV2_CIRCUIT,
    LOCKED_REPORT,
    LOCKED_SLIDER,
    LOCKED_SLIDER_LOCK,
    PUSHBUTTON,
    READ_ONLY_SLIDER,
    ROCKER,
    SLIDER,
    SOURCE,
    SWITCH,
    TEXT,
    UNBOUNDED_TEXT,
    create_link,
    form_defaults,
    form_fields,
    link_data,
    picker_options,
    start_flow,
    stored_subentry,
    target_form,
    wait_for_lock,
)

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from tests.conftest import (
        EntryFactory,
        FakeConfigFactory,
        HarnessFactory,
        Loxapp3With,
        SetupIntegration,
    )

#: Every virtual input the plain fixture house holds, marked read-only: nothing
#: left to link to. The B.27 overlay is not loaded on this fake, so only the
#: house's own two inputs exist to be marked.
ALL_INPUTS_READ_ONLY: dict[str, Any] = {uuid: {"restrictions": 2} for uuid in (SWITCH, PUSHBUTTON)}

#: The picker's own order: room by room, and the room carried in the label
#: because a ``SelectSelector`` has no option groups at Home Assistant 2026.11.
PICKER: list[tuple[str, str]] = [
    (SWITCH, f"Hall Light ({HALLWAY})"),
    (SLIDER, "Hall Slider (Hallway)"),
    (TEXT, "Hall Text (Hallway)"),
    (PUSHBUTTON, "Hallway Button (Hallway)"),
    (ROCKER, "Living Rocker (Living Room)"),
    (LOCKED_SLIDER, "Locked Slider (Living Room)"),
    (UNBOUNDED_TEXT, "Unbounded Text (Living Room)"),
]


async def submit(hass: HomeAssistant, flow_id: str, **answer: Any) -> Any:
    """Answer the flow's current step."""
    return await hass.config_entries.subentries.async_configure(flow_id, answer)


async def test_a_loaded_entry_offers_the_value_link_type(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """D17: one subentry type hangs under the Miniserver's own entry, and the class behind it is the link's."""
    await setup_integration(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert LoxoneConfigFlow.async_get_supported_subentry_types(mock_config_entry) == {
        SUBENTRY_TYPE: ValueLinkSubentryFlow
    }


@pytest.mark.parametrize(
    ("target", "extra", "title_tail"),
    [
        pytest.param(SLIDER, {"scale": 2.0, "offset": 1.0}, "Hall Slider", id="a-slider-with-a-transform"),
        pytest.param(ROCKER, {"scale": 1.0, "offset": -5.0}, "Living Rocker", id="an-analog-rocker"),
        pytest.param(SWITCH, {}, "Hall Light", id="a-switch"),
        pytest.param(PUSHBUTTON, {}, "Hallway Button", id="a-pushbutton"),
        pytest.param(TEXT, {}, "Hall Text", id="a-text-input"),
    ],
)
async def test_a_link_is_stored_exactly_as_the_three_answers(  # noqa: PLR0913 - fixtures plus three columns
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    target: str,
    extra: dict[str, Any],
    title_tail: str,
) -> None:
    """The subentry's stored data is the whole link — source, target, interval, and the two numeric fields only for a
    numeric target (D17).
    """
    await setup_integration(hass, mock_config_entry)

    result = await create_link(hass, mock_config_entry.entry_id, target=target, **extra)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    link = stored_subentry(stored_entry(hass, mock_config_entry))
    assert link.subentry_type == SUBENTRY_TYPE
    assert link.title == f"{SOURCE} → {title_tail}"
    assert dict(link.data) == {
        CONF_SOURCE_ENTITY: SOURCE,
        CONF_TARGET_UUID: target,
        CONF_MIN_INTERVAL: 5.0,
        **extra,
    }
    # Creating the link reloaded the entry through the watcher; it did not break it.
    assert mock_config_entry.state is ConfigEntryState.LOADED


@pytest.mark.parametrize(
    "attribute",
    [pytest.param("  ", id="blank"), pytest.param("", id="empty")],
)
async def test_a_blank_attribute_is_not_stored(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    attribute: str,
) -> None:
    """An attribute field left blank means "send the state", so the key stays out of the store instead of carrying a
    blank.
    """
    await setup_integration(hass, mock_config_entry)

    await create_link(hass, mock_config_entry.entry_id, attribute=attribute)

    assert CONF_SOURCE_ATTRIBUTE not in stored_subentry(stored_entry(hass, mock_config_entry)).data


async def test_a_named_attribute_is_stored(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The attribute the owner names is the one the link will read."""
    await setup_integration(hass, mock_config_entry)

    await create_link(hass, mock_config_entry.entry_id, attribute="temperature")

    assert stored_subentry(stored_entry(hass, mock_config_entry)).data[CONF_SOURCE_ATTRIBUTE] == "temperature"


async def test_the_picker_offers_the_eligible_inputs_room_by_room(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """A ``SelectSelector`` has no option groups at 2026.11, so the room rides in the label and the list is ordered
    room by room.
    """
    await setup_integration(hass, mock_config_entry)

    form = await target_form(hass, mock_config_entry.entry_id)

    assert form["step_id"] == "target"
    assert picker_options(form) == PICKER


@pytest.mark.parametrize(
    ("uuid", "why"),
    [
        pytest.param(READ_ONLY_SLIDER, "read-only", id="the-project-marked-it-read-only"),
        pytest.param(DIMMER, "not-an-input", id="it-is-not-a-virtual-input"),
    ],
)
async def test_the_picker_hides_every_input_the_owner_cannot_write_to(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    uuid: str,
    why: str,
) -> None:
    """``foundation.md`` §5: the Miniserver refuses a command to a read-only control, and only the documented input
    types take one at all.
    """
    await setup_integration(hass, mock_config_entry)

    form = await target_form(hass, mock_config_entry.entry_id)

    assert uuid not in {value for value, _ in picker_options(form)}


async def test_an_input_the_logic_locked_in_the_meantime_leaves_the_picker(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A control locked by logic takes no command (``foundation.md`` §5), so it drops out of the list as soon as the
    Miniserver reports the lock.
    """
    await setup_integration(hass, mock_config_entry)
    loxone_harness.push(LOCKED_SLIDER_LOCK, LOCKED_REPORT)
    await reports_lock(mock_config_entry)

    form = await target_form(hass, mock_config_entry.entry_id)

    assert LOCKED_SLIDER not in {value for value, _ in picker_options(form)}


@pytest.mark.parametrize(
    ("target", "fields"),
    [
        pytest.param(SLIDER, [CONF_SCALE, CONF_OFFSET, CONF_MIN_INTERVAL], id="a-number-scales"),
        pytest.param(ROCKER, [CONF_SCALE, CONF_OFFSET, CONF_MIN_INTERVAL], id="a-rocker-scales"),
        pytest.param(SWITCH, [CONF_MIN_INTERVAL], id="a-flag-only-waits"),
        pytest.param(PUSHBUTTON, [CONF_MIN_INTERVAL], id="an-impulse-only-waits"),
        pytest.param(TEXT, [CONF_MIN_INTERVAL], id="a-text-only-waits"),
    ],
)
async def test_the_transform_form_offers_only_what_the_target_can_use(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    target: str,
    fields: list[str],
) -> None:
    """The kind comes from the chosen target, so the smaller form is built rather than fields a ``visible`` condition
    would hide.
    """
    await setup_integration(hass, mock_config_entry)

    source_step = await start_flow(hass, mock_config_entry.entry_id)
    target_step = await submit(hass, source_step["flow_id"], **{CONF_SOURCE_ENTITY: SOURCE})
    form = await submit(hass, target_step["flow_id"], **{CONF_TARGET_UUID: target})

    assert form["step_id"] == "transform"
    assert form_fields(form) == fields


async def test_a_miniserver_without_a_linkable_input_says_what_to_add(  # noqa: PLR0913 - fixture-only arguments
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxapp3_with: Loxapp3With,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The abort names the owner's next step in Loxone Config instead of showing an empty picker."""
    config: FakeMiniserverConfig = loxone_fake_config_factory(loxapp3_with(ALL_INPUTS_READ_ONLY))
    harness = await loxone_harness_factory(config)
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry)

    source_step = await start_flow(hass, entry.entry_id)
    result = await submit(hass, source_step["flow_id"], **{CONF_SOURCE_ENTITY: SOURCE})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "value_link_no_targets"


async def test_a_sub_control_of_the_light_controller_is_neither_offered_nor_answerable(  # noqa: PLR0913 - fixture-only arguments
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxapp3_with: Loxapp3With,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A LightControllerV2 circuit's wire type is ``Switch``, and a house with controllers would see every circuit in a
    "virtual inputs" picker: each link to one would then name a device the entry does not own (I-D1).

    The picker stops at the top-level controls, the selector refuses an answer
    it did not list, and the device registry of the whole exercise is unchanged.
    """
    config: FakeMiniserverConfig = loxone_fake_config_factory(loxapp3_with("B.27", "B.6"))
    harness = await loxone_harness_factory(config)
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry)
    devices = dr.async_get(hass)
    before = {device.id for device in dr.async_entries_for_config_entry(devices, entry.entry_id)}

    source_step = await start_flow(hass, entry.entry_id)
    target_step = await submit(hass, source_step["flow_id"], **{CONF_SOURCE_ENTITY: SOURCE})
    offered = {value for value, _ in picker_options(target_step)}
    assert SWITCH in offered  # the premise: the picker works, it just stops at top level
    assert LCV2_CIRCUIT not in offered

    with pytest.raises(InvalidData):  # the owner cannot even answer with a circuit
        await submit(hass, target_step["flow_id"], **{CONF_TARGET_UUID: LCV2_CIRCUIT})

    assert not stored_entry(hass, entry).subentries
    assert {device.id for device in dr.async_entries_for_config_entry(devices, entry.entry_id)} == before


async def test_an_input_the_logic_locked_between_the_picker_and_the_submit_is_refused(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The picker and the submit are two moments, and the second is checked again.

    The owner answered with a uuid that *was* on the rendered list — the only
    answer ``SelectSelector`` lets the UI send — but the logic locked the block
    in between, so the link is refused here rather than stored dead.
    """
    await setup_integration(hass, mock_config_entry)
    form = await target_form(hass, mock_config_entry.entry_id)
    assert LOCKED_SLIDER in {value for value, _ in picker_options(form)}  # the premise: it was offered
    loxone_harness.push(LOCKED_SLIDER_LOCK, LOCKED_REPORT)
    await reports_lock(mock_config_entry)

    result = await submit(hass, form["flow_id"], **{CONF_TARGET_UUID: LOCKED_SLIDER})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "value_link_target_unavailable"


async def test_a_lock_that_arrives_while_the_transform_form_is_open_is_refused(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A form can sit open longer than logic needs: the answer to the last step is checked against the eligibility of
    that moment, which is what the ``_finish`` abort — the flow's last gate — is for.

    The target step passed its re-check (the slider is unlocked then); the lock report
    arrives while the transform form is shown, and the submit finds the control off the
    eligible list for the second time, at the end of the flow rather than the middle.
    """
    await setup_integration(hass, mock_config_entry)
    form = await target_form(hass, mock_config_entry.entry_id)
    step = await submit(hass, form["flow_id"], **{CONF_TARGET_UUID: LOCKED_SLIDER})
    assert step["step_id"] == "transform"  # the premise: the target was accepted while unlocked
    loxone_harness.push(LOCKED_SLIDER_LOCK, LOCKED_REPORT)
    await reports_lock(mock_config_entry)

    result = await submit(hass, step["flow_id"], **{CONF_SCALE: 1.0, CONF_OFFSET: 0.0, CONF_MIN_INTERVAL: 5})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "value_link_target_unavailable"
    assert not stored_entry(hass, mock_config_entry).subentries


async def test_a_reconfigure_edits_the_link_in_place(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The same three steps, filled in with what is stored; the new numbers replace them and the subentry id does not
    move (D17).
    """
    await setup_integration(hass, mock_config_entry)
    await create_link(hass, mock_config_entry.entry_id, scale=1.0, offset=0.0, min_interval=5)
    before = stored_subentry(stored_entry(hass, mock_config_entry))

    step = await mock_config_entry.start_subentry_reconfigure_flow(hass, before.subentry_id)
    assert step["type"] is FlowResultType.FORM
    assert step["step_id"] == "user"
    assert form_defaults(step) == {CONF_SOURCE_ENTITY: SOURCE, CONF_SOURCE_ATTRIBUTE: ""}
    step = await submit(hass, step["flow_id"], **{CONF_SOURCE_ENTITY: SOURCE})
    step = await submit(hass, step["flow_id"], **{CONF_TARGET_UUID: SLIDER})
    assert form_defaults(step) == {CONF_SCALE: 1.0, CONF_OFFSET: 0.0, CONF_MIN_INTERVAL: 5.0}

    result = await submit(hass, step["flow_id"], **{CONF_SCALE: 1.5, CONF_OFFSET: 2.0, CONF_MIN_INTERVAL: 60})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    after = stored_entry(hass, mock_config_entry)
    assert [item.subentry_id for item in after.get_subentries_of_type(SUBENTRY_TYPE)] == [before.subentry_id]
    assert dict(stored_subentry(after).data) == link_data(target=SLIDER, scale=1.5, offset=2.0, min_interval=60)
    assert mock_config_entry.state is ConfigEntryState.LOADED


async def test_a_reconfigure_of_junk_in_the_store_falls_back_to_the_defaults(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A hand-edited store must not stop the owner from *editing* the link: an unusable number fills its field with the
    default.
    """
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    junk = ConfigSubentry(
        data=MappingProxyType(
            {
                CONF_SOURCE_ENTITY: SOURCE,
                CONF_TARGET_UUID: SLIDER,
                CONF_SCALE: "wide",
                CONF_OFFSET: True,
                CONF_MIN_INTERVAL: -3,
            }
        ),
        subentry_type=SUBENTRY_TYPE,
        title="junk",
        unique_id=None,
    )
    hass.config_entries.async_add_subentry(entry, junk)
    await setup_integration(hass, entry)

    step = await entry.start_subentry_reconfigure_flow(hass, junk.subentry_id)
    step = await submit(hass, step["flow_id"], **{CONF_SOURCE_ENTITY: SOURCE})
    form = await submit(hass, step["flow_id"], **{CONF_TARGET_UUID: SLIDER})

    assert form_defaults(form) == {CONF_SCALE: 1.0, CONF_OFFSET: 0.0, CONF_MIN_INTERVAL: 5.0}


async def test_every_field_of_the_three_steps_is_translated(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``config-flow-field-description``: every field of every subentry form has its own ``data`` and
    ``data_description`` text.
    """
    await setup_integration(hass, mock_config_entry)
    source_step = await start_flow(hass, mock_config_entry.entry_id)
    target_step = await submit(hass, source_step["flow_id"], **{CONF_SOURCE_ENTITY: SOURCE})
    transform_step = await submit(hass, target_step["flow_id"], **{CONF_TARGET_UUID: SLIDER})
    section = json.loads(EN_JSON.read_text(encoding="utf-8"))["config_subentries"]["value_link"]["step"]

    for step in (source_step, target_step, transform_step):
        for field in form_fields(step):
            assert section[step["step_id"]]["data"][field], field
            assert section[step["step_id"]]["data_description"][field], field


async def test_the_two_aborts_have_their_own_text(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Both aborts are shown to the owner, so both exist as translated text and not only as a reason string."""
    await setup_integration(hass, mock_config_entry)
    translations = await async_get_translations(hass, "en", "config_subentries", [DOMAIN])

    for reason in ("value_link_no_targets", "value_link_target_unavailable"):
        assert translations[f"component.{DOMAIN}.config_subentries.{SUBENTRY_TYPE}.abort.{reason}"]


async def test_home_assistant_resolves_the_subentry_entry_texts(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """HA reads the subentry texts from the ``config_subentries`` category, not from ``config``.

    ``_build_category_cache`` (``homeassistant/helpers/translation.py``) builds one
    category per top-level key of ``translations/en.json`` and flattens it under
    ``component.<domain>.<category>.``, so ``component.loxone_miniserver.config_subentries``
    only exists when ``config_subentries`` is a top-level key (CI run 46692982163:
    hassfest rejected the nested shape; the frontend looks the texts up under
    ``config_subentries.<type>.entry_type`` / ``.initiate_flow.user``).
    """
    await setup_integration(hass, mock_config_entry)
    translations = await async_get_translations(hass, "en", "config_subentries", [DOMAIN])

    prefix = f"component.{DOMAIN}.config_subentries.{SUBENTRY_TYPE}"
    assert translations[f"{prefix}.entry_type"] == "Value link"
    assert translations[f"{prefix}.initiate_flow.user"] == "Add a value link"
    # The subentry row's second menu entry renders initiate_flow.reconfigure
    # (fallback "Configure"); our flow implements async_step_reconfigure, so
    # core's ``supports_reconfigure`` (``config_entries.py:684``) offers it
    # and the owner must see what it does (WP-CI.3).
    assert translations[f"{prefix}.initiate_flow.reconfigure"] == "Reconfigure value link"


# ------------------------------------------------------------------ helpers


def stored_entry(hass: HomeAssistant, entry: MockConfigEntry) -> ConfigEntry:
    """The entry as it lives in Home Assistant's store now, after any reload the flow caused."""
    stored = hass.config_entries.async_get_entry(entry.entry_id)
    assert stored is not None
    return stored


async def reports_lock(entry: MockConfigEntry) -> None:
    """Wait until the session's snapshot carries the lock report the fake just pushed."""
    await wait_for_lock(entry, LOCKED_SLIDER_LOCK, LOCKED_REPORT)
