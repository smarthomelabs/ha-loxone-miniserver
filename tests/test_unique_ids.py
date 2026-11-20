"""Every frozen unique-id shape, byte for byte, against the spec and the parity snapshot (WP-B.5).

The expected strings are **literals from** ``tests/snapshots/entity_names.json``,
which ``scripts/gen_entity_names.py`` spells from the spec templates by text
substitution — never through ``unique_ids.py`` — so this test compares two
independent spellings (``storage-layout.md`` §3, R8 §3, owner decision D16: no
serial prefix). The two id tables of the module are also compared with the two
tables of ``storage-layout.md`` §3 themselves.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from aioloxone.controls import CONTROL_TYPES
from aioloxone.controls.security import SmokeAlarm, SmokeCause
from aioloxone.structure import Control, parse_structure
from custom_components.loxone_miniserver import unique_ids
from custom_components.loxone_miniserver.unique_ids import (
    ANY_CONTROL,
    FROZEN_SUFFIXES,
    HUB,
    NEW_SUFFIXES,
    HubDiagnostic,
    UnregisteredIdError,
)
from tests.parity.house import parity_house

if TYPE_CHECKING:
    from collections.abc import Callable

REPO: Final = Path(__file__).resolve().parents[1]
SPEC: Final = (REPO / "docs" / "spec" / "entities" / "storage-layout.md").read_text(encoding="utf-8")
SNAPSHOT_IDS: Final = frozenset(
    record["unique_id"]
    for record in json.loads((REPO / "tests" / "snapshots" / "entity_names.json").read_text(encoding="utf-8"))[
        "records"
    ]
)
SERIAL: Final = "504F94000001"
P: Final = "00000000-0000-0000-"

CONTROLS: Final = parse_structure(json.dumps(parity_house()).encode()).all_controls


def _control(uuid: str) -> Control:
    return CONTROLS[uuid]


def _shape(uid: str) -> str:
    """An id with its uuid and circuit number replaced: what is left is the shape."""
    return re.sub(r"/AI\d+", "/AI<n>", re.sub(r"[0-9a-f]{8}-0000-0000-[0-9a-f]{16}", "<u>", uid))


#: (builder, the literal the snapshot holds). One case per shape the snapshot holds:
#: every frozen shape of §3 plus the new ids the parity house carries.
FROZEN_CASES: Final[list[tuple[str, Callable[[], str], str]]] = [
    ("<uuidAction>", lambda: unique_ids.primary(_control(P + "0000000000001001")), P + "0000000000001001"),
    (
        "<sub-control uuidAction>",
        lambda: unique_ids.sub_control(P + "000000000000ac01/AI1"),
        P + "000000000000ac01/AI1",
    ),
    ("<state uuid>", lambda: unique_ids.state(P + "000000000000a402"), P + "000000000000a402"),
    ("/answer", lambda: unique_ids.suffixed(P + "000000000000a001", "/answer"), P + "000000000000a001/answer"),
    ("/bell", lambda: unique_ids.suffixed(P + "000000000000a001", "/bell"), P + "000000000000a001/bell"),
    ("/mute", lambda: unique_ids.suffixed(P + "000000000000a001", "/mute"), P + "000000000000a001/mute"),
    ("/up", lambda: unique_ids.suffixed(P + "000000000000a101", "/up"), P + "000000000000a101/up"),
    ("/down", lambda: unique_ids.suffixed(P + "000000000000a101", "/down"), P + "000000000000a101/down"),
    ("/scene", lambda: unique_ids.suffixed(P + "000000000000a201", "/scene"), P + "000000000000a201/scene"),
    ("/sun-auto", lambda: unique_ids.suffixed(P + "000000000000a301", "/sun-auto"), P + "000000000000a301/sun-auto"),
    ("_override", lambda: unique_ids.suffixed(P + "000000000000a401", "_override"), P + "000000000000a401_override"),
    ("-code_date", lambda: unique_ids.suffixed(P + "000000000000a501", "-code_date"), P + "000000000000a501-code_date"),
    (
        "-history_date",
        lambda: unique_ids.suffixed(P + "000000000000a501", "-history_date"),
        P + "000000000000a501-history_date",
    ),
    (
        "-device_state",
        lambda: unique_ids.suffixed(P + "000000000000a501", "-device_state"),
        P + "000000000000a501-device_state",
    ),
    ("-window", lambda: unique_ids.suffixed(P + "000000000000a611", "-window"), P + "000000000000a611-window"),
    ("-state", lambda: unique_ids.suffixed(P + "000000000000a611", "-state"), P + "000000000000a611-state"),
    ("-lock", lambda: unique_ids.suffixed(P + "000000000000a611", "-lock"), P + "000000000000a611-lock"),
    # the smoke-alarm cause sensors: <name> is the library's SmokeCause value verbatim
    *(
        (
            f"-cause_{cause.value} (new id)",
            lambda cause=cause: unique_ids.new_id(
                P + "000000000000aa01", "-cause_{name}", "SmokeAlarm", name=cause.value
            ),
            P + f"000000000000aa01-cause_{cause.value}",
        )
        for cause in SmokeCause
    ),
    ("<uuidAction>-<moodId>", lambda: unique_ids.mood(P + "000000000000ac01", "0"), P + "000000000000ac01-0"),
    ("<uuidAction>-777", lambda: unique_ids.mood(P + "000000000000ac01", "777"), P + "000000000000ac01-777"),
    (
        "-server_state (new id)",
        lambda: unique_ids.new_id(P + "000000000000ae01", "-server_state", "AudioZoneV2"),
        P + "000000000000ae01-server_state",
    ),
    (
        "-client_state (new id)",
        lambda: unique_ids.new_id(P + "000000000000ae01", "-client_state", "AudioZoneV2"),
        P + "000000000000ae01-client_state",
    ),
    # the unsupported-control diagnostic sensor (WP-B.26): the parity house's future block
    (
        "-unsupported (new id)",
        lambda: unique_ids.new_id(P + "000000000000f201", "-unsupported", "MyFutureType"),
        P + "000000000000f201-unsupported",
    ),
    # the event new ids of WP-B.16 (``event.md`` §1): the keypad, button, tracker and alarm ids
    (
        "/access (new id)",
        lambda: unique_ids.new_id(P + "000000000000a501", "/access", "NfcCodeTouch"),
        P + "000000000000a501/access",
    ),
    (
        "/press (new id)",
        lambda: unique_ids.new_id(P + "0000000000005001", "/press", "Pushbutton"),
        P + "0000000000005001/press",
    ),
    (
        "/entries (new id)",
        lambda: unique_ids.new_id(P + "000000000000ba01", "/entries", "Tracker"),
        P + "000000000000ba01/entries",
    ),
    (
        "/level (new id)",
        lambda: unique_ids.new_id(P + "000000000000ad01", "/level", "Alarm"),
        P + "000000000000ad01/level",
    ),
    (
        "notifications event (new id)",
        lambda: unique_ids.new_id(SERIAL, "-loxone_notifications", HUB),
        f"{SERIAL}-loxone_notifications",
    ),
    (
        "keep-alive",
        lambda: unique_ids.miniserver_diag(SERIAL, HubDiagnostic.KEEP_ALIVE),
        f"{SERIAL}-loxone_keep_alive_sensor_uuid",
    ),
    (
        "software version",
        lambda: unique_ids.miniserver_diag(SERIAL, HubDiagnostic.SOFTWARE_VERSION),
        f"{SERIAL}-loxone_software_version_uuid",
    ),
    (
        "traffic inbound",
        lambda: unique_ids.miniserver_diag(SERIAL, HubDiagnostic.TRAFFIC_INBOUND),
        f"{SERIAL}-loxone_traffic_inbound",
    ),
    (
        "traffic outbound",
        lambda: unique_ids.miniserver_diag(SERIAL, HubDiagnostic.TRAFFIC_OUTBOUND),
        f"{SERIAL}-loxone_traffic_outbound",
    ),
]


#: A frozen literal the parity house carries **no** record for, with the sentence
#: of the spec that removes it. The builder is still frozen — a home whose block
#: does carry a scene list gets this id and no other — but no entity exists here to
#: freeze it into the list: the scene select is built only for a block whose details
#: name a scene list, and the fixture's ``LightsceneRGB`` has none, as the owner's
#: house has none (``select.md`` §1, WP-B.17 goal 2).
FROZEN_WITHOUT_PARITY_RECORD: Final[frozenset[str]] = frozenset({P + "000000000000a201/scene"})

_WITH_RECORD: Final = [
    pytest.param(b, e, id=name) for name, b, e in FROZEN_CASES if e not in FROZEN_WITHOUT_PARITY_RECORD
]

#: The exemptions, and nothing else: an entry that names no case above, or one whose
#: record reappeared in the snapshot, fails rather than quietly narrowing the
#: takeover contract.
_WITHOUT_RECORD: Final = [
    pytest.param(b, e, id=name) for name, b, e in FROZEN_CASES if e in FROZEN_WITHOUT_PARITY_RECORD
]


@pytest.mark.parametrize(("build", "expected"), _WITH_RECORD)
def test_frozen_shape_matches_the_snapshot_literal(build: Callable[[], str], expected: str) -> None:
    """Byte for byte: the builder's string is the literal the frozen identity list holds."""
    assert expected in SNAPSHOT_IDS
    assert build() == expected


@pytest.mark.parametrize(("build", "expected"), _WITHOUT_RECORD)
def test_a_frozen_shape_without_a_record_stays_frozen(build: Callable[[], str], expected: str) -> None:
    """The id the parity house cannot carry is still spelled the same way, and still absent."""
    assert build() == expected
    assert expected not in SNAPSHOT_IDS


def test_every_frozen_shape_without_a_record_is_a_case_this_suite_builds() -> None:
    """An exemption names a real case: a stale entry would hide a record that went missing."""
    assert {expected for _name, _build, expected in FROZEN_CASES} >= FROZEN_WITHOUT_PARITY_RECORD
    assert _WITHOUT_RECORD


def test_every_snapshot_id_is_covered_by_a_frozen_case() -> None:
    """No snapshot record carries a shape this suite does not build, and none goes missing.

    Equality, with the named exemptions added to the snapshot side: the scaffold
    also spells a frozen shape the fixture produces no entity for
    (``FROZEN_WITHOUT_PARITY_RECORD``), and those are the only shapes allowed to
    be absent from the snapshot — a record that disappears from
    ``entity_names.json`` fails here as well as in the literal test above.
    """
    built = {_shape(build()) for _name, build, _expected in FROZEN_CASES}
    exempt = {_shape(uid) for uid in FROZEN_WITHOUT_PARITY_RECORD}

    assert {_shape(uid) for uid in SNAPSHOT_IDS} | exempt == built


@pytest.mark.parametrize(
    ("suffix", "wrong"),
    [
        pytest.param("_override", "/override", id="underscore-not-slash"),
        pytest.param("-code_date", "/code_date", id="hyphen-not-slash"),
        pytest.param("/bell", "-bell", id="slash-not-hyphen"),
        pytest.param("/sun-auto", "/sun_auto", id="hyphen-inside-the-path"),
    ],
)
def test_the_separator_is_part_of_the_string(suffix: str, wrong: str) -> None:
    """§3 notes: hyphen, underscore and path slash differ; a normalised spelling is refused, never built."""
    assert unique_ids.suffixed("u", suffix) == f"u{suffix}"
    with pytest.raises(UnregisteredIdError):
        unique_ids.suffixed("u", wrong)


def test_no_frozen_id_carries_the_serial() -> None:
    """D16: only the hub diagnostics embed the serial, raw, with no prefix anywhere else."""
    control = _control(P + "0000000000001001")
    assert SERIAL not in unique_ids.primary(control)
    assert unique_ids.miniserver_diag(SERIAL, HubDiagnostic.KEEP_ALIVE).startswith(f"{SERIAL}-")


@pytest.mark.parametrize(
    ("call", "error"),
    [
        pytest.param(lambda: unique_ids.sub_control(""), ValueError, id="empty-sub-control"),
        pytest.param(lambda: unique_ids.state(""), ValueError, id="empty-state"),
        pytest.param(lambda: unique_ids.mood("u", ""), ValueError, id="empty-mood"),
        pytest.param(lambda: unique_ids.miniserver_diag("", HubDiagnostic.KEEP_ALIVE), ValueError, id="empty-serial"),
        pytest.param(lambda: unique_ids.suffixed("", "/bell"), ValueError, id="empty-uuid"),
    ],
)
def test_an_empty_part_is_refused(call: Callable[[], str], error: type[Exception]) -> None:
    """``foundation.md`` §1.2: an empty id would silently detach an entity."""
    with pytest.raises(error):
        call()


def _spec_table(heading: str, end: str) -> list[str]:
    """Every code span in the first column of one ``storage-layout.md`` §3 table."""
    section = SPEC[SPEC.index(heading) : SPEC.index(end, SPEC.index(heading))]
    rows = [line.split("|")[1] for line in section.splitlines() if line.startswith("| `")]
    return [span for row in rows for span in re.findall(r"`([^`]+)`", row)]


def test_frozen_suffixes_are_the_spec_table() -> None:
    """``FROZEN_SUFFIXES`` holds exactly the suffixes of §3's frozen table (moods and hub ids have builders)."""
    spans = _spec_table("## 3. Frozen unique ids", "Notes that matter")
    suffixes = {re.sub(r"^<(uuidAction|contact uuid)>", "", span) for span in spans}
    suffixes = {suffix for suffix in suffixes if suffix and suffix[0] in "/_-" and suffix != "-<moodId>"}

    assert suffixes == {suffix for suffix, _type in FROZEN_SUFFIXES}


def test_new_suffixes_are_the_complete_spec_table() -> None:
    """``NEW_SUFFIXES`` is §3's "New ids" table, entered once and complete (prompts README §2)."""
    spans = set(_spec_table("### New ids", "The B.15 button"))
    fields = {"{id}": "<id>", "{name}": "<name>", "{subentry_id}": "<subentry-id>", "{key}": "<key>"}

    rendered = set()
    for suffix, control_type in NEW_SUFFIXES:
        owner = "<serial>" if control_type == HUB else "<uuidAction>"
        for field, spelling in fields.items():
            suffix = suffix.replace(field, spelling)  # noqa: PLW2901 - spell the family field as the spec does
        rendered.add(owner + suffix)

    assert rendered == spans


def test_frozen_and_new_never_collide_on_suffix_and_control_type() -> None:
    """``/mute`` is a frozen intercom switch and a new smoke-alarm button: kept apart by control type only."""
    assert set(FROZEN_SUFFIXES).isdisjoint(NEW_SUFFIXES)
    assert ("/mute", "IntercomV2") in FROZEN_SUFFIXES
    assert ("/mute", "SmokeAlarm") in NEW_SUFFIXES
    shared_suffixes = {suffix for suffix, _ in FROZEN_SUFFIXES} & {suffix for suffix, _ in NEW_SUFFIXES}
    assert shared_suffixes == {"/mute"}
    assert ("-scene", "Pushbutton") in NEW_SUFFIXES
    assert ("/scene", "LightsceneRGB") in FROZEN_SUFFIXES


@pytest.mark.parametrize(
    ("owner", "suffix", "control_type", "fields", "expected"),
    [
        pytest.param(SERIAL, "-loxone_notifications", HUB, {}, f"{SERIAL}-loxone_notifications", id="notifications"),
        pytest.param(SERIAL, "-loxone_weather", HUB, {}, f"{SERIAL}-loxone_weather", id="weather"),
        pytest.param(SERIAL, "-health_{key}", HUB, {"key": "watchdog"}, f"{SERIAL}-health_watchdog", id="health"),
        pytest.param("u", "/zone{id}", "Irrigation", {"id": "0"}, "u/zone0", id="zone"),
        pytest.param("u", "-cause_{name}", "SmokeAlarm", {"name": "heat"}, "u-cause_heat", id="cause"),
        pytest.param("u", "-link_{subentry_id}", "Switch", {"subentry_id": "01J"}, "u-link_01J", id="link-any-type"),
        pytest.param("u", "-unsupported", "Unknown", {}, "u-unsupported", id="unsupported-any-type"),
        pytest.param("u", "/mute", "SmokeAlarm", {}, "u/mute", id="smoke-mute"),
        pytest.param("u", "-scene", "Pushbutton", {}, "u-scene", id="pushbutton-scene"),
    ],
)
def test_new_ids_are_built_from_the_table(
    owner: str, suffix: str, control_type: str, fields: dict[str, str], expected: str
) -> None:
    """A registered (suffix, control type) builds; families fill their one field."""
    assert unique_ids.new_id(owner, suffix, control_type, **fields) == expected


@pytest.mark.parametrize(
    ("suffix", "control_type", "fields"),
    [
        pytest.param("/mute", "Switch", {}, id="mute-on-the-wrong-type"),
        pytest.param("/play-answer", "IntercomV2", {}, id="excluded-select"),
        pytest.param("/doorbell-picture", "Intercom", {}, id="retired-e18"),
        pytest.param("/zone{id}", "Irrigation", {}, id="missing-field"),
        pytest.param("-cause_{name}", "SmokeAlarm", {"name": ""}, id="empty-field"),
    ],
)
def test_an_unregistered_new_id_is_not_built(suffix: str, control_type: str, fields: dict[str, str]) -> None:
    """``storage-layout.md`` §3: an id not in the table is not built — the row lands in the spec first."""
    with pytest.raises(ValueError, match=r"."):
        unique_ids.new_id("u", suffix, control_type, **fields)


def test_any_control_rows_exist() -> None:
    """Only the two generic diagnostics are open to any control type."""
    assert {suffix for suffix, control_type in NEW_SUFFIXES if control_type == ANY_CONTROL} == {
        "-unsupported",
        "-link_{subentry_id}",
    }


def test_every_smoke_detector_type_has_its_cause_ids() -> None:
    """``binary_sensor.md`` §1: "SmokeAlarm (and the smoke-detector family)" carry ``-cause_<name>``.

    Every library control type in that family (a ``SmokeAlarm`` class or a
    subclass) must be a key of the new-id row, or B.13 cannot build its causes
    without editing this module - a spec gap the table must close first.
    """
    family = {name for name, cls in CONTROL_TYPES.items() if issubclass(cls, SmokeAlarm)}

    assert family
    assert {control_type for suffix, control_type in NEW_SUFFIXES if suffix == "-cause_{name}"} == family
