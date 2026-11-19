"""The link's pure half: what may be targeted, and what one send carries (WP-B.27).

Nothing here needs Home Assistant beyond a real ``State`` object: the target
filter, the transform, the read-back and the stored-link reader are functions of
the structure and the subentry, so they are tested as such.

The numbers are the fixture's own: "Hall Slider" is 0-40 with step 0.5 and
"Living Rocker" is -10-10 with step 1. That a value outside a block's limits is
rounded to its step and clamped to its bounds is what the Loxone visualisation
does [I] (research R4 §3.7) — the assumption is ``LC-B.27-1``, open, and these
tests pin what the code currently does with it.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Any

import pytest
from aioloxone.structure import parse_lock, parse_structure
from custom_components.loxone_miniserver.value_links import (
    CONF_MIN_INTERVAL,
    CONF_OFFSET,
    CONF_SCALE,
    CONF_SOURCE_ATTRIBUTE,
    CONF_SOURCE_ENTITY,
    CONF_TARGET_UUID,
    DEFAULT_MIN_INTERVAL,
    KIND_BY_TYPE,
    MAX_TEXT_LENGTH,
    SUBENTRY_TYPE,
    ValueLink,
    build_command,
    is_value_link_target,
    link_from_subentry,
    transform_value,
    verify_spec,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import State
from tests.value_links.conftest import (
    DIMMER,
    INFO_ANALOG,
    LCV2_CIRCUIT,
    LOCKED_SLIDER,
    PUSHBUTTON,
    READ_ONLY_SLIDER,
    ROCKER,
    SLIDER,
    SLIDER_VALUE,
    SWITCH,
    SWITCH_ACTIVE,
    TEXT,
    TEXT_STATE,
    UNBOUNDED_TEXT,
    eligible_names,
)

if TYPE_CHECKING:
    from aioloxone.structure import Structure
    from tests.conftest import Loxapp3With

#: A slider that reports no state at all: a link to it has nothing to read back.
STATELESS: dict[str, Any] = {
    "00000000-0000-0000-0000000000007601": {
        "name": "Stateless Slider",
        "type": "Slider",
        "uuidAction": "00000000-0000-0000-0000000000007601",
        "details": {},
        "states": {},
    }
}
STATELESS_UUID: str = next(iter(STATELESS))

#: ``TextInput``s whose length detail is spelled the other way, is zero, or is
#: beyond the platform cap: the limit rule is the text platform's, not the
#: library field's (``text.md`` §2, ``text.max_length_detail``, ``LC-B.19-1``).
TEXT_LIMITS: dict[str, Any] = {
    "00000000-0000-0000-0000000000007701": {
        "name": "Alias Text",
        "type": "TextInput",
        "uuidAction": "00000000-0000-0000-0000000000007701",
        "details": {"max_length": 4},
        "states": {"text": "00000000-0000-0000-0000000000007702"},
    },
    "00000000-0000-0000-0000000000007801": {
        "name": "Zero Text",
        "type": "TextInput",
        "uuidAction": "00000000-0000-0000-0000000000007801",
        "details": {"maxLength": 0},
        "states": {"text": "00000000-0000-0000-0000000000007802"},
    },
    "00000000-0000-0000-0000000000007901": {
        "name": "Huge Text",
        "type": "TextInput",
        "uuidAction": "00000000-0000-0000-0000000000007901",
        "details": {"maxLength": 400},
        "states": {"text": "00000000-0000-0000-0000000000007902"},
    },
}
ALIAS_TEXT: str = "00000000-0000-0000-0000000000007701"
ZERO_TEXT: str = "00000000-0000-0000-0000000000007801"
HUGE_TEXT: str = "00000000-0000-0000-0000000000007901"


def link_for(structure: Structure, uuid: str, **settings: Any) -> ValueLink:
    """One link on the structure's control ``uuid``, with the transform settings given."""
    control = structure.all_controls[uuid]
    return ValueLink(
        subentry_id="sub1",
        source_entity="input_number.link_source",
        control=control,
        kind=KIND_BY_TYPE[control.type],
        **settings,
    )


def source(state: str, attributes: dict[str, Any] | None = None) -> State:
    """The link's source entity, in the given state with the given attributes."""
    return State("input_number.link_source", state, attributes=attributes or {})


def stored(**data: Any) -> ConfigSubentry:
    """One stored subentry, as Home Assistant hands it to the integration."""
    return ConfigSubentry(data=MappingProxyType(data), subentry_type=SUBENTRY_TYPE, title="link", unique_id=None)


@pytest.fixture
def limits_structure(loxapp3_with: Loxapp3With) -> Structure:
    """The fixture house with the three ``TextInput``s whose length details are spelled oddly."""
    return parse_structure(loxapp3_with("B.27", TEXT_LIMITS))


@pytest.fixture
def stateless_structure(loxapp3_with: Loxapp3With) -> Structure:
    """The fixture house with one extra slider that publishes no state."""
    return parse_structure(loxapp3_with(STATELESS))


# ------------------------------------------------------------------ eligibility


def test_the_eligible_targets_are_the_five_virtual_input_types(structure: Structure) -> None:
    """[D Structure File v17] A virtual input is visualised as Pushbutton, Slider, Switch, TextInput or the analog
    rocker, and only those blocks are offered as a target.
    """
    assert eligible_names(structure) == [
        ("Hall Light", "Switch"),
        ("Hallway Button", "Pushbutton"),
        ("Hall Slider", "Slider"),
        ("Living Rocker", "UpDownAnalog"),
        ("Hall Text", "TextInput"),
        ("Locked Slider", "Slider"),
        ("Unbounded Text", "TextInput"),
    ]


@pytest.mark.parametrize(
    ("uuid", "type_name"),
    [
        pytest.param(DIMMER, "Dimmer", id="dimmer"),
        pytest.param(INFO_ANALOG, "InfoOnlyAnalog", id="info-only-analog"),
        pytest.param("00000000-0000-0000-0000000000004001", "InfoOnlyDigital", id="info-only-digital"),
        pytest.param("00000000-0000-0000-0000000000006001", "TextState", id="text-state"),
    ],
)
def test_a_control_that_is_not_a_virtual_input_is_never_a_target(
    structure: Structure, uuid: str, type_name: str
) -> None:
    """The filter is that documented list and nothing else: writing a dimmer or an info value is a different feature."""
    control = structure.all_controls[uuid]
    assert control.type == type_name
    assert is_value_link_target(control) is False


def test_a_sub_control_sharing_a_virtual_input_type_is_not_a_target(
    structure: Structure, loxapp3_with: Loxapp3With
) -> None:
    """A LightControllerV2 circuit's wire type is ``Switch`` and an intercom's light's is ``Switch`` too [O library],
    so sub-controls look linkable — but they are not virtual inputs: a sub-control rides its parent's device (I-D1),
    and a link to one would name a device this entry does not have.

    With the B.6 overlay merged in, the eligible set is still exactly the
    top-level blocks: the structure's own ``controls``, which is how
    :func:`.devices.device_control` decides device ownership too.
    """
    merged = parse_structure(loxapp3_with("B.27", "B.6"))
    assert LCV2_CIRCUIT in merged.all_controls  # the premise: the circuit is in the structure
    assert eligible_names(merged) == eligible_names(structure)


def test_a_read_only_control_is_not_a_target(structure: Structure) -> None:
    """``foundation.md`` §5: a control the project marks read-only takes no command at all, so offering one would be a
    silent no-op.
    """
    assert is_value_link_target(structure.all_controls[READ_ONLY_SLIDER]) is False


@pytest.mark.parametrize(
    ("reported", "linkable"),
    [
        pytest.param("", True, id="empty-text"),
        pytest.param('{"locked":0}', True, id="not-locked"),
        pytest.param('{"locked":1,"reason":"visu"}', False, id="locked-by-visualisation"),
        pytest.param('{"locked":2,"reason":"logic"}', False, id="locked-by-logic"),
    ],
)
def test_the_reported_lock_decides_the_target(
    structure: Structure,
    reported: str,
    linkable: bool,  # noqa: FBT001 - a parameter column
) -> None:
    """``jLocked`` is a text state the program drives (F#28's family), and a locked control is refused."""
    control = structure.all_controls[LOCKED_SLIDER]
    assert is_value_link_target(control, parse_lock(reported)) is linkable


# ------------------------------------------------------------------ numeric transform


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        pytest.param("21.37", "21.5", id="rounded-up-to-the-step"),
        pytest.param("21.24", "21", id="rounded-down-to-the-step"),
        pytest.param("21.5", "21.5", id="already-on-a-step"),
        pytest.param("99", "40", id="above-the-maximum"),
        pytest.param("-5", "0", id="below-the-minimum"),
        pytest.param("0", "0", id="the-minimum-spelled-as-the-block-spells-it"),
    ],
)
def test_a_numeric_link_rounds_to_the_step_and_clamps_to_the_bounds(
    structure: Structure, state: str, expected: str
) -> None:
    """Scale, offset, round to ``step`` around ``min``, clamp to ``min``/``max`` — what the visualisation does [I] (R4
    §3.7), ``LC-B.27-1`` open; the answer is the library's own ``command_set_value`` text.
    """
    assert transform_value(link_for(structure, SLIDER), source(state)) == expected


@pytest.mark.parametrize(
    ("state", "scale", "offset", "expected"),
    [
        pytest.param("10.0", 2.0, 1.0, "21", id="scaled-and-shifted"),
        pytest.param("10.0", 1.8, 32.0, "40", id="a-fahrenheit-shift-clamped-to-the-block"),
        pytest.param("10.0", 0.0, 0.0, "0", id="scaled-to-nothing"),
        pytest.param("-3.0", 1.0, 5.0, "2", id="a-shift-across-zero"),
    ],
)
def test_the_scale_and_the_offset_come_before_the_rounding(
    structure: Structure, state: str, scale: float, offset: float, expected: str
) -> None:
    """The transform is ``value * scale + offset``, and only then the block's own rounding — which is what the form's
    two fields promise.
    """
    link = link_for(structure, SLIDER, scale=scale, offset=offset)
    assert transform_value(link, source(state)) == expected


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        pytest.param("10.6", "10", id="rounded-to-one"),
        pytest.param("-12", "-10", id="below-the-minimum"),
        pytest.param("3.4", "3", id="rounding-towards-one"),
        pytest.param("0.5", "0", id="a-half-rounds-to-the-even-step"),
    ],
)
def test_the_analog_rocker_uses_its_own_bounds_and_step(structure: Structure, state: str, expected: str) -> None:
    """``UpDownAnalog`` carries the same detail triple as a slider, so the same rules read it (``number.md`` §2), and
    its bounds may be negative.
    """
    link = link_for(structure, ROCKER)
    assert transform_value(link, source(state)) == expected


@pytest.mark.parametrize(
    "state",
    [
        pytest.param("abc", id="not-a-number"),
        pytest.param("", id="an-empty-state"),
        pytest.param("nan", id="nan"),
        pytest.param("inf", id="infinite"),
        pytest.param("-inf", id="minus-infinite"),
        pytest.param("1,5", id="a-comma-decimal"),
    ],
)
def test_a_source_a_numeric_link_cannot_read_sends_nothing(structure: Structure, state: str) -> None:
    """Nothing is invented: a source that is not a finite number sends nothing instead of a 0 nobody set (Goal 4)."""
    assert transform_value(link_for(structure, SLIDER), source(state)) is None


def test_a_control_without_limits_keeps_the_value_as_it_is(stateless_structure: Structure) -> None:
    """A missing bound or step is left unused rather than invented (``number.md`` §2), so the value goes out as the
    library spells it.
    """
    link = link_for(stateless_structure, STATELESS_UUID)
    assert transform_value(link, source("21.37")) == "21.37"


# ------------------------------------------------------------------ boolean transform


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        pytest.param(STATE_ON, "on", id="on"),
        pytest.param(STATE_OFF, "off", id="off"),
        pytest.param("closed", None, id="a-word-the-block-has-no-command-for"),
        pytest.param("21.5", None, id="a-number-is-not-a-flag"),
    ],
)
def test_a_switch_link_sends_the_switchs_own_words(structure: Structure, state: str, expected: str | None) -> None:
    """[D §Switch] ``on`` and ``off`` are the library's builders' words, and no other source text commands anything."""
    assert transform_value(link_for(structure, SWITCH), source(state)) == expected


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        pytest.param(STATE_ON, "pulse", id="on-is-one-impulse"),
        pytest.param(STATE_OFF, None, id="off-has-no-matching-edge"),
    ],
)
def test_a_pushbutton_link_sends_the_impulse_and_never_an_off(
    structure: Structure, state: str, expected: str | None
) -> None:
    """[D §Pushbutton] The impulse has no "off", so a falling edge of the source sends nothing at all."""
    assert transform_value(link_for(structure, PUSHBUTTON), source(state)) == expected


# ------------------------------------------------------------------ text transform


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("abcdefghijklmnO", "abcdefghijkl", id="cut-to-the-blocks-own-limit"),
        pytest.param("short", "short", id="a-short-text-passes"),
        pytest.param("", None, id="an-empty-text-sends-nothing"),
    ],
)
def test_a_text_link_cuts_to_the_blocks_length_detail(structure: Structure, text: str, expected: str | None) -> None:
    """``text.md`` §2: the limit is the block's own ``maxLength``, and only a positive whole number counts as one."""
    assert transform_value(link_for(structure, TEXT), source(text)) == expected


@pytest.mark.parametrize(
    ("uuid", "text", "expected"),
    [
        pytest.param(ALIAS_TEXT, "abcdef", "abcd", id="the-other-spelling-of-the-detail"),
        pytest.param(ZERO_TEXT, "x" * 300, "x" * MAX_TEXT_LENGTH, id="a-zero-limit-is-no-limit"),
        pytest.param(HUGE_TEXT, "x" * 300, "x" * MAX_TEXT_LENGTH, id="a-limit-above-the-cap-is-capped"),
    ],
)
def test_the_text_limit_is_read_the_way_the_text_platform_reads_it(
    limits_structure: Structure, uuid: str, text: str, expected: str
) -> None:
    """``text.md`` §2 as WP-B.19 settled it (``LC-B.19-1``): both spellings of the detail are read, only a positive
    whole number is one, and the platform maximum caps a valid one — the same helper, ``text.max_length_detail``,
    and no second rule here.

    A limit of 0 would leave no text Home Assistant itself accepts, so it is
    *no information*, exactly as a missing detail is: the text platform says so
    in its own words and the link must not invent a stricter reading.
    """
    assert transform_value(link_for(limits_structure, uuid), source(text)) == expected


def test_a_limit_that_leaves_nothing_to_send_never_reaches_the_command(limits_structure: Structure) -> None:
    """The empty string is a command the library refuses with a ``ValueError`` the link's send does not catch, so no
    reading of any length detail may produce one.
    """
    link = link_for(limits_structure, ZERO_TEXT)
    value = transform_value(link, source("some text"))
    assert value == "some text"  # 0 is no limit, not a limit of nothing
    assert build_command(link, value).action  # building the command is the assertion


def test_a_text_input_without_a_length_detail_is_cut_to_the_platform_maximum(
    structure: Structure,
) -> None:
    """No ``maxLength`` detail is not "unbounded": the text domain's own maximum applies (``text.md`` §2)."""
    assert transform_value(link_for(structure, UNBOUNDED_TEXT), source("x" * 400)) == "x" * MAX_TEXT_LENGTH


def test_the_library_escapes_once_and_this_package_does_not_escape_at_all(
    structure: Structure,
) -> None:
    """F#31, ``text.md`` §3: the value reaches the link raw and only ``text_input_command`` escapes it, so a second
    escape here would double-encode.
    """
    link = link_for(structure, TEXT)
    assert transform_value(link, source("a/b?c#d%e")) == "a/b?c#d%e"
    assert build_command(link, "a/b?c#d%e").action == "a%2Fb%3Fc%23d%25e"


# ------------------------------------------------------------------ what is never sent


@pytest.mark.parametrize(
    "state",
    [
        pytest.param(STATE_UNKNOWN, id="unknown"),
        pytest.param(STATE_UNAVAILABLE, id="unavailable"),
    ],
)
def test_a_source_that_carries_no_value_is_never_sent(structure: Structure, state: str) -> None:
    """Goal 4: ``unknown``/``unavailable`` sends nothing, and there is no fallback value to send instead of it."""
    assert transform_value(link_for(structure, SLIDER), source(state)) is None


def test_a_source_entity_that_does_not_exist_yet_sends_nothing(structure: Structure) -> None:
    """A link set up before its helper exists waits for the first state that means something."""
    assert transform_value(link_for(structure, SLIDER), None) is None


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        pytest.param({"temperature": 21.37}, "21.5", id="a-numeric-attribute"),
        pytest.param({"temperature": 21}, "21", id="an-integer-attribute"),
        pytest.param({"temperature": "21.37"}, "21.5", id="a-text-attribute"),
        pytest.param({}, None, id="an-absent-attribute"),
        pytest.param({"temperature": None}, None, id="a-null-attribute"),
        pytest.param({"temperature": [1, 2]}, None, id="a-list-is-not-a-value"),
        pytest.param({"temperature": {"a": 1}}, None, id="a-mapping-is-not-a-value"),
    ],
)
def test_a_numeric_link_reads_an_attribute_as_the_number_it_spells(
    structure: Structure, attribute: dict[str, Any], expected: str | None
) -> None:
    """The attributes an owner links are numbers, not strings — a weather entity's ``temperature`` is a ``float`` — and
    a structured attribute has no text to send.
    """
    link = link_for(structure, SLIDER, source_attribute="temperature")
    assert transform_value(link, source("unused", attribute)) == expected


def test_a_boolean_link_reads_a_flag_attribute_as_on_or_off(structure: Structure) -> None:
    """``foundation.md`` §7's shared on/off meaning, applied to a flag attribute instead of to a state."""
    link = link_for(structure, SWITCH, source_attribute="present")
    assert transform_value(link, source("unused", {"present": True})) == "on"
    assert transform_value(link, source("unused", {"present": False})) == "off"


# ------------------------------------------------------------------ the read-back


@pytest.mark.parametrize(
    ("uuid", "value", "state_uuid", "predicate"),
    [
        pytest.param(SLIDER, "21.5", SLIDER_VALUE, "== 21.5", id="the-value-stream"),
        pytest.param(SWITCH, STATE_ON, SWITCH_ACTIVE, "> 0", id="on-is-above-zero"),
        pytest.param(SWITCH, STATE_OFF, SWITCH_ACTIVE, "== 0", id="off-is-zero"),
        pytest.param(TEXT, "hello", TEXT_STATE, '== "hello"', id="the-text-stream"),
    ],
)
def test_each_kind_reads_back_the_targets_own_stream(
    structure: Structure, uuid: str, value: str, state_uuid: str, predicate: str
) -> None:
    """``foundation.md`` §4: a reply of ``Code 200`` proves nothing [O] (F#27), so every send names the state that has
    to follow it.
    """
    spec = verify_spec(link_for(structure, uuid), value)
    assert spec is not None
    assert (spec.state_uuid, spec.predicate) == (state_uuid, predicate)


def test_a_pulse_is_never_read_back(structure: Structure) -> None:
    """``button.md`` §3: a pushbutton's ``active`` is a momentary press echo, so checking it would call a working link
    broken.
    """
    assert verify_spec(link_for(structure, PUSHBUTTON), "pulse") is None


def test_text_the_read_back_language_cannot_spell_stays_unread(structure: Structure) -> None:
    """The read-back spells text as ``== "<text>"``, so a value carrying a double quote is left unread rather than mis-
    compared.
    """
    assert verify_spec(link_for(structure, TEXT), 'say "hi"') is None


def test_a_text_read_back_asks_for_the_text_the_block_reports_not_the_text_that_went_out(
    structure: Structure,
) -> None:
    """The escape set belongs to the command path only: the block reports ``a/b``, and that is what confirms the send
    (``text.md`` §3, F#31).
    """
    command = build_command(link_for(structure, TEXT), "a/b")
    assert command.action == "a%2Fb"
    assert command.verify is not None
    assert command.verify.predicate == '== "a/b"'


def test_a_target_that_reports_no_state_has_no_read_back(stateless_structure: Structure) -> None:
    """A block that publishes no value stream cannot confirm anything, so the send reads as "no read back" and not as a
    lie.
    """
    assert verify_spec(link_for(stateless_structure, STATELESS_UUID), "21.5") is None


# ------------------------------------------------------------------ the stored link


def test_the_sensor_id_is_the_controls_address_and_the_subentry_id(structure: Structure) -> None:
    """``storage-layout.md`` §3 (the row WP-B.5 pre-registered): ``<uuidAction>-link_<subentry-id>``, so two links to
    one control stay apart.
    """
    assert link_for(structure, SLIDER).unique_id == f"{SLIDER}-link_sub1"


def test_a_stored_link_is_read_back_as_the_link_that_was_created(structure: Structure) -> None:
    """The subentry's stored data is the whole link — no second source of truth to drift away from it."""
    link = link_from_subentry(
        stored(
            **{
                CONF_SOURCE_ENTITY: "input_number.link_source",
                CONF_TARGET_UUID: SLIDER,
                CONF_SOURCE_ATTRIBUTE: "temperature",
                CONF_SCALE: 2.0,
                CONF_OFFSET: 1.0,
                CONF_MIN_INTERVAL: 30.0,
            }
        ),
        structure,
    )
    assert link is not None
    assert (link.source_entity, link.source_attribute, link.kind) == (
        "input_number.link_source",
        "temperature",
        "numeric",
    )
    assert (link.scale, link.offset, link.min_interval) == (2.0, 1.0, 30.0)
    assert link.control.uuid_action == SLIDER


@pytest.mark.parametrize(
    "data",
    [
        pytest.param({CONF_SOURCE_ENTITY: "input_number.x"}, id="no-target"),
        pytest.param({CONF_TARGET_UUID: SLIDER}, id="no-source"),
        pytest.param({CONF_SOURCE_ENTITY: "", CONF_TARGET_UUID: SLIDER}, id="an-empty-source"),
        pytest.param(
            {CONF_SOURCE_ENTITY: "input_number.x", CONF_TARGET_UUID: "00000000-0000-0000-0000000000009999"},
            id="the-target-has-left-the-structure",
        ),
        pytest.param(
            {CONF_SOURCE_ENTITY: "input_number.x", CONF_TARGET_UUID: DIMMER},
            id="the-target-is-no-longer-a-link-target",
        ),
    ],
)
def test_a_link_that_cannot_be_built_sends_nothing(structure: Structure, data: dict[str, Any]) -> None:
    """A structure change or a hand-edited store leaves the subentry visible and the link dead: ``None``, never an
    exception inside the entry's setup.
    """
    assert link_from_subentry(stored(**data), structure) is None


def test_a_stored_link_to_a_sub_control_is_not_built(loxapp3_with: Loxapp3With) -> None:
    """A hand-edited store can still name a circuit uuid after the picker stopped offering one: no link, so no sensor
    can ever name a device the entry does not own.
    """
    merged = parse_structure(loxapp3_with("B.27", "B.6"))
    data = {CONF_SOURCE_ENTITY: "input_number.x", CONF_TARGET_UUID: LCV2_CIRCUIT, CONF_MIN_INTERVAL: 5.0}
    assert link_from_subentry(stored(**data), merged) is None


@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [
        pytest.param(CONF_SCALE, True, 1.0, id="a-boolean-is-not-a-scale"),
        pytest.param(CONF_SCALE, "2", 1.0, id="text-is-not-a-scale"),
        pytest.param(CONF_SCALE, float("nan"), 1.0, id="nan-is-not-a-scale"),
        pytest.param(CONF_SCALE, 3, 3.0, id="an-integer-scale-is-a-scale"),
        pytest.param(CONF_OFFSET, float("inf"), 0.0, id="an-infinite-offset-is-the-default"),
        pytest.param(CONF_MIN_INTERVAL, -5, 0.0, id="a-negative-interval-is-now"),
        pytest.param(CONF_MIN_INTERVAL, None, DEFAULT_MIN_INTERVAL, id="no-interval-is-the-default"),
    ],
)
def test_junk_in_a_stored_number_reads_as_that_fields_default(
    structure: Structure, key: str, value: Any, expected: float
) -> None:
    """A hand-edited store must not raise inside the entry's setup, and a ``True`` in a scale field is a mistake that
    must not silently scale.
    """
    data = {CONF_SOURCE_ENTITY: "input_number.x", CONF_TARGET_UUID: SLIDER, key: value}
    link = link_from_subentry(stored(**data), structure)
    assert link is not None
    assert getattr(link, key) == expected
