"""Fixtures for the WP-B.27 value-link suites.

The fake serves the fixture house plus ``tests/fixtures/controls/B.27.json``:
the virtual-input types the fixture house lacks — ``Slider`` "Hall Slider"
(0-40, step 0.5), ``UpDownAnalog`` "Living Rocker" (-10-10, step 1) and the text
inputs "Hall Text" (``maxLength`` 12) and "Unbounded Text" (no length detail) —
plus a ``restrictions`` 2 slider and a slider with a ``jLocked`` state, so the
target filter has something to refuse. The house itself brings the eligible
"Hall Light" (``Switch``) and "Hallway Button" (``Pushbutton``); the WP-B.5
overlay is deliberately **not** loaded, so the eligible set is exactly the seven
controls :func:`eligible_names` pins.

Everything below is the suite's shared way to make and read a link:
:func:`link_data` builds a subentry's stored ``data``, :func:`load_link` sets an
entry up with one stored link, :func:`create_link` drives the real subentry flow
and :func:`writes` reads what reached the fake. ``freezer`` is the frozen clock
the timing tests need (the plugin's ``patch_time`` makes ``dt_util.utcnow``
follow freezegun; ``tick=True`` keeps ``time.monotonic`` moving, without which
no loop timer would ever fire again — the reasoning is spelled out in
``tests/platforms/test_alarm_control_panel.py``).
"""

from __future__ import annotations

from datetime import timedelta
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from aioloxone.structure import parse_structure
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.value_links import (
    CONF_MIN_INTERVAL,
    CONF_OFFSET,
    CONF_SCALE,
    CONF_SOURCE_ATTRIBUTE,
    CONF_SOURCE_ENTITY,
    CONF_TARGET_UUID,
    DEFAULT_MIN_INTERVAL,
    SUBENTRY_TYPE,
    eligible_targets,
)
from freezegun.api import FrozenDateTimeFactory, freeze_time
from homeassistant.config_entries import ConfigEntry, ConfigSubentry, ConfigSubentryData, SubentryFlowResult
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from tests.helpers import wait_until

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from aioloxone.structure import Structure
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import State
    from homeassistant.helpers.entity_registry import EntityRegistry, RegistryEntry
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-"

#: The fixture house's own eligible inputs.
SWITCH: Final = P + "0000000000001001"
SWITCH_ACTIVE: Final = P + "0000000000001002"
PUSHBUTTON: Final = P + "0000000000005001"
PUSHBUTTON_ACTIVE: Final = P + "0000000000005002"

#: The fixture house's non-input controls: never a link target, asserted as such.
DIMMER: Final = P + "0000000000002001"
INFO_ANALOG: Final = P + "0000000000003001"

#: The WP-B.27 overlay.
SLIDER: Final = P + "0000000000007001"
SLIDER_VALUE: Final = P + "0000000000007002"
ROCKER: Final = P + "0000000000007101"
ROCKER_VALUE: Final = P + "0000000000007102"
TEXT: Final = P + "0000000000007201"
TEXT_STATE: Final = P + "0000000000007202"
READ_ONLY_SLIDER: Final = P + "0000000000007301"
LOCKED_SLIDER: Final = P + "0000000000007401"
LOCKED_SLIDER_VALUE: Final = P + "0000000000007402"
LOCKED_SLIDER_LOCK: Final = P + "0000000000007409"
UNBOUNDED_TEXT: Final = P + "0000000000007501"
UNBOUNDED_TEXT_STATE: Final = P + "0000000000007502"

#: The only control outside the overlay that a link may target (B.20's alarm is
#: not one, and the WP-B.5 overlay is not loaded here).
HALL_LOCK: Final = P + "0000000000001009"

#: The WP-B.6 overlay's LightControllerV2 and one of its circuits: the circuit's
#: wire type is ``Switch``, but it is a sub-control and rides the controller's
#: device (I-D1), so it is never a link target.
LCV2: Final = P + "000000000000c001"
LCV2_CIRCUIT: Final = P + "000000000000c001/AI2"

HALLWAY: Final = "Hallway"
LIVING_ROOM: Final = "Living Room"

#: The ``jLocked`` report that locks a control by logic (F#28's family: a text
#: state carrying ``{"locked": <code>, "reason": …}``).
LOCKED_REPORT: Final = '{"locked":2,"reason":"logic"}'

#: The source entity of every link in this suite, one of the helpers below.
SOURCE: Final = "input_number.link_source"
BOOLEAN_SOURCE: Final = "input_boolean.link_source"
TEXT_SOURCE: Final = "input_text.link_source"

#: One command's route: every send of a link is an ``io`` write to the control
#: address (``foundation.md`` §4).
IO_ROUTE: Final = "jdev/sps/io"


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.27 overlay."""
    return loxone_fake_config_factory(loxapp3_with("B.27"))


@pytest.fixture
def structure(loxapp3_with: Loxapp3With) -> Structure:
    """The parsed fixture house plus overlay, with no session behind it."""
    return parse_structure(loxapp3_with("B.27"))


@pytest.fixture
def freezer() -> Iterator[FrozenDateTimeFactory]:
    """Freeze the wall clock with ``tick=True`` (``ha-testing`` rule 9)."""
    with freeze_time(tick=True) as frozen_clock:
        yield cast("FrozenDateTimeFactory", frozen_clock)


# ------------------------------------------------------------------ building blocks


def link_data(  # noqa: PLR0913 - one link's stored fields, all keyword-only
    *,
    source: str = SOURCE,
    target: str = SLIDER,
    attribute: str | None = None,
    scale: float | None = None,
    offset: float | None = None,
    min_interval: float | None = None,
) -> dict[str, Any]:
    """Return one link's stored subentry ``data``, with the flow's own key rules.

    ``scale`` and ``offset`` belong to a numeric target and ``source_attribute``
    to a link that reads an attribute, so an absent one is absent from the dict —
    the test then asserts on exactly what the flow stored.
    """
    data: dict[str, Any] = {
        CONF_SOURCE_ENTITY: source,
        CONF_TARGET_UUID: target,
        CONF_MIN_INTERVAL: DEFAULT_MIN_INTERVAL if min_interval is None else min_interval,
    }
    if attribute is not None:
        data[CONF_SOURCE_ATTRIBUTE] = attribute
    if scale is not None:
        data[CONF_SCALE] = scale
    if offset is not None:
        data[CONF_OFFSET] = offset
    return data


def subentry(**link: Any) -> ConfigSubentryData:
    """One stored link as a config entry's ``subentries_data`` row."""
    return cast(
        "ConfigSubentryData",
        {"data": link_data(**link), "subentry_type": SUBENTRY_TYPE, "title": "link", "unique_id": None},
    )


async def load_link(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    *,
    platforms: list[Platform] | None = None,
    **link: Any,
) -> ConfigSubentry:
    """Store one link on ``entry`` the way Home Assistant stores it, then load the entry.

    The subentry goes in after the entry is in Home Assistant's store and before
    it is set up, so the link is there for ``async_setup_value_links`` to build
    and no reload is involved: ``async_add_subentry`` on a loaded entry is a
    different path, the one :func:`create_link` takes.
    """
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        entry.add_to_hass(hass)
    stored = ConfigSubentry(
        data=MappingProxyType(link_data(**link)), subentry_type=SUBENTRY_TYPE, title="link", unique_id=None
    )
    hass.config_entries.async_add_subentry(entry, stored)
    await setup_integration(hass, entry, platforms=platforms)
    return stored_subentry(entry)


def stored_subentry(entry: ConfigEntry) -> ConfigSubentry:
    """The entry's one value link; the caller's premise is that there is exactly one."""
    links = list(entry.get_subentries_of_type(SUBENTRY_TYPE))
    assert len(links) == 1, links
    return links[0]


async def create_link(  # noqa: PLR0913 - one link's form fields, the rest keyword-only
    hass: HomeAssistant,
    entry_id: str,
    *,
    source: str = SOURCE,
    target: str = SLIDER,
    attribute: str | None = None,
    scale: float | None = None,
    offset: float | None = None,
    min_interval: float = DEFAULT_MIN_INTERVAL,
) -> SubentryFlowResult:
    """Drive the real ``value_link`` subentry flow through its three steps.

    Returns the flow's result so the test sees the ``CREATE_ENTRY`` or the abort
    itself. Adding a subentry to a loaded entry reloads the entry — that is
    ``value_links``' watcher making the new link start — so the block at the end
    waits for the entry to be loaded again.
    """
    flows = hass.config_entries.subentries
    source_form: dict[str, Any] = {CONF_SOURCE_ENTITY: source}
    if attribute is not None:
        source_form[CONF_SOURCE_ATTRIBUTE] = attribute
    transform_form: dict[str, Any] = {CONF_MIN_INTERVAL: min_interval}
    if scale is not None:
        transform_form[CONF_SCALE] = scale
    if offset is not None:
        transform_form[CONF_OFFSET] = offset

    result = await flows.async_init((entry_id, SUBENTRY_TYPE), context={"source": "user"})
    result = await flows.async_configure(result["flow_id"], source_form)
    result = await flows.async_configure(result["flow_id"], {CONF_TARGET_UUID: target})
    result = await flows.async_configure(result["flow_id"], transform_form)
    await hass.async_block_till_done()
    return result


async def target_form(hass: HomeAssistant, entry_id: str, *, source: str = SOURCE) -> SubentryFlowResult:
    """Stop the flow at the target step: its schema is the picker."""
    flows = hass.config_entries.subentries
    result = await flows.async_init((entry_id, SUBENTRY_TYPE), context={"source": "user"})
    return await flows.async_configure(result["flow_id"], {CONF_SOURCE_ENTITY: source})


async def start_flow(hass: HomeAssistant, entry_id: str) -> SubentryFlowResult:
    """Open a link flow and return its first (``user``) form."""
    return await hass.config_entries.subentries.async_init((entry_id, SUBENTRY_TYPE), context={"source": "user"})


# ------------------------------------------------------------------ source helpers


async def add_number_helper(hass: HomeAssistant) -> str:
    """Set up the ``input_number`` helper a numeric link reads, and return its entity id."""
    return await add_helper(hass, "input_number", {"min": -100, "max": 100, "step": 0.01})


async def add_boolean_helper(hass: HomeAssistant) -> str:
    """Set up the ``input_boolean`` helper a boolean link reads."""
    return await add_helper(hass, "input_boolean", {})


async def add_text_helper(hass: HomeAssistant) -> str:
    """Set up the ``input_text`` helper a text link reads."""
    return await add_helper(hass, "input_text", {"max": 255})


async def add_helper(hass: HomeAssistant, domain: str, config: dict[str, Any]) -> str:
    """Add the suite's one helper of ``domain`` through the real component setup."""
    assert await async_setup_component(hass, domain, {domain: {"link_source": config}})
    await hass.async_block_till_done()
    return f"{domain}.link_source"


async def set_value(hass: HomeAssistant, entity_id: str, value: Any) -> None:
    """Change the source through its own action (``ha-testing`` rule 2)."""
    domain = entity_id.split(".", 1)[0]
    await hass.services.async_call(domain, "set_value", {"entity_id": entity_id, "value": value}, blocking=True)
    await hass.async_block_till_done()


async def set_boolean(hass: HomeAssistant, entity_id: str, *, on: bool) -> None:
    """Turn the boolean source on or off through its own actions."""
    await hass.services.async_call(
        "input_boolean", "turn_on" if on else "turn_off", {"entity_id": entity_id}, blocking=True
    )
    await hass.async_block_till_done()


# ------------------------------------------------------------------ assertions


def writes(harness: MiniserverHarness, uuid: str | None = None) -> list[str]:
    """The text of every write the fake received; ``uuid``'s writes only when given."""
    commands = [sent.command for sent in harness.sent if sent.command.startswith(IO_ROUTE)]
    return commands if uuid is None else [command for command in commands if uuid in command]


def write_actions(harness: MiniserverHarness, uuid: str) -> list[str]:
    """The action segment of every write to ``uuid`` — the command text behind its address."""
    prefix = f"{IO_ROUTE}/{uuid}/"
    return [command.removeprefix(prefix) for command in writes(harness, uuid)]


def link_sensor(entity_registry: EntityRegistry, control_uuid: str, subentry_id: str) -> RegistryEntry:
    """The link's diagnostic sensor, found by its unique id (``storage-layout.md`` §3)."""
    unique_id = f"{control_uuid}-link_{subentry_id}"
    entity_id = entity_registry.async_get_entity_id(Platform.SENSOR, DOMAIN, unique_id)
    assert entity_id is not None, unique_id
    return registered(entity_registry, entity_id)


def registered(entity_registry: EntityRegistry, entity_id: str) -> RegistryEntry:
    """The entity's registry entry; it must exist."""
    entry = entity_registry.async_get(entity_id)
    assert entry is not None, entity_id
    return entry


def state_of(hass: HomeAssistant, entity_id: str) -> State:
    """The entity's current state; it must exist."""
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state


def link_attributes(hass: HomeAssistant, entity_id: str) -> Mapping[str, Any]:
    """The link sensor's attributes: ``sent_at``, ``result`` and ``unconfirmed_sends``."""
    return state_of(hass, entity_id).attributes


def link_issues(hass: HomeAssistant) -> list[str]:
    """Every repair-issue id of this integration that names a value link.

    The suite asserts this is empty: the unconfirmed state is a diagnostic
    reading, not something the owner is told to fix
    (``docs/decisions/B.27-value-links.md``).
    """
    return [
        issue_id
        for (domain, issue_id), issue in ir.async_get(hass).issues.items()
        if domain == DOMAIN and issue_id.startswith("value_link")
    ]


async def wait_for_lock(entry: MockConfigEntry, state_uuid: str, value: str) -> None:
    """Wait until the session's snapshot carries the lock report the fake just pushed."""

    def reports() -> bool:
        state = entry.runtime_data.session.snapshot().states.get(state_uuid)
        return state is not None and state.value == value

    await wait_until(reports)


def fire_time(hass: HomeAssistant, seconds: float) -> None:
    """Run every loop timer the frozen clock has passed (``ha-testing`` rule 9).

    The link arms a plain ``hass.loop.call_later`` for its minimum interval, and
    the plugin's helper runs those too: it compares each handle's remaining
    seconds against the mocked one.
    """
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))


def eligible_names(structure: Structure) -> list[tuple[str, str]]:
    """``(name, type)`` of every control this structure lets a link target, in structure order."""
    return [(control.name, control.type) for control in eligible_targets(structure, None)]


def form_defaults(form: SubentryFlowResult) -> dict[str, Any]:
    """What each field of one form starts filled in with."""
    defaults: dict[str, Any] = {}
    for key in form_schema(form):
        default = key.default
        # probatio wraps every default in a factory; the owner sees the value it makes.
        defaults[str(key)] = default() if callable(default) else default
    return defaults


def form_fields(form: SubentryFlowResult) -> list[str]:
    """The field names one form offers, in order."""
    return [str(field) for field in form_schema(form)]


def form_schema(form: SubentryFlowResult) -> dict[Any, Any]:
    """The fields of one form, keyed by the field marker; the premise is that this result is a form."""
    assert form["type"] is FlowResultType.FORM, form
    schema = form["data_schema"]
    assert schema is not None, form
    return dict(schema.schema)


def picker_options(form: SubentryFlowResult) -> list[tuple[str, str]]:
    """The target picker as ``(value, label)`` pairs, in the order the owner sees them."""
    fields = form_schema(form)
    field = next(item for item in fields if str(item) == CONF_TARGET_UUID)
    return [(option["value"], option["label"]) for option in fields[field].config["options"]]
