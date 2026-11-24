"""Generate the frozen attribute contract of the delivered entities (WP-B.30).

``tests/parity/entity_contract.json`` claims, per delivered identity record,
the attribute fields the specification promises: unit, device class, state
class, display precision and — since review round 2 (H2) — entity category
and enabled-by-default, the last two for the rows §3a marks diagnostic or
disabled. Like ``tests/snapshots/entity_names.json`` it is
written from the specification, never from a run of the integration;
``tests/parity/test_entity_contract.py`` compares it against what the
integration builds on the parity house. Claims tagged ``D`` (documented) or
``O`` (observed on the owner's 2026-09-10 baseline sweep) must hold; ``I``
(inferred) claims warn only until the live checks that own them
(``LC-I.F7-2``, ``LC-I.F9-6``) record a result.

Sources cite storage-layout.md §3/§3a -- the legacy identity and attribute
tables -- because the contract guards what a takeover must not change; only
where §3a names no legacy row (new ids, new shapes) do the platform specs
govern, and those rows claim nothing. The energy rows are folded verbatim
from WP-B.12's ``tests/parity/energy_contract.json``, which this file
replaces.

Run with ``--check`` to fail when the committed file differs from a fresh
generation.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

ROOT = Path(__file__).resolve().parents[1]
ORACLE = ROOT / "tests" / "snapshots" / "entity_names.json"
CONTRACT = ROOT / "tests" / "parity" / "entity_contract.json"

#: The parity-fixture uuid prefix; every synthetic control uuid is this plus a 4-hex suffix.
_UUID: Final = "00000000-0000-0000-000000000000"

FIELDS: Final = (
    "unit_of_measurement",
    "device_class",
    "state_class",
    "suggested_display_precision",
    # review round 2 (H2): the two new-side columns §3a's "Default on" column names
    "entity_category",
    "enabled_by_default",
)

#: The fields §3a's first table tags [O] (unit and decimals come from the printf format).
_FMT: Final = {"unit_of_measurement": "O", "suggested_display_precision": "O"}
#: The fields §3a tags [O] on the meter-register rows (the 2026-09-10 baseline sweep).
_REG: Final = {"unit_of_measurement": "O", "device_class": "O", "state_class": "O"}
#: The three attribute columns of §3a's sensor tables, tagged as one inferred group.
_I3: Final = {"unit_of_measurement": "I", "device_class": "I", "state_class": "I"}

Row = dict[str, Any]

#: Shared source stems; a row appends the column reading it makes of its §3a row.
_S3A: Final = "storage-layout.md §3a"
_METER: Final = f'{_S3A} "meter register" row: [O] baseline sweep, precision from the register format [O];'
_VENT: Final = f'{_S3A} "ventilation humidity / air-quality / temperature" row:'
#: Why the two new-side columns are safe to enforce though §3a tags its [I] elsewhere:
#: K-22 guards what the installed record may override (the legacy-side columns); a
#: category and a default-on state are what this integration ships, not what it reads.
_DIAG: Final = (
    ' §3a "Default on" says "yes (diagnostic)": entity_category diagnostic and enabled by default are'
    " new-side claims this integration ships, so D (K-22's [I] rule guards the legacy-side columns)"
)


def _u(suffix: str) -> str:
    return f"{_UUID}{suffix}"


def _row(
    uid: str,
    claims: dict[str, Any],
    tags: dict[str, str],
    source: str,
    *,
    domain: str = "sensor",
    reason: str | None = None,
    exception: str | None = None,
) -> Row:
    """One contract row: what the spec claims for this frozen unique id, with the tag per field."""
    row: Row = {"unique_id": uid, "domain": domain, "claims": claims, "tags": tags, "source": source}
    if reason:
        row["reason"] = reason
    if exception:
        row["declared_exception"] = exception
    return row


def _plain(uid: str, shape: str, *, domain: str = "sensor", reason: str | None = None) -> Row:
    """A row whose source line carries no attribute columns, or a new id: the row claims nothing."""
    return _row(
        uid,
        {},
        {},
        reason or f'{_S3A} "{shape}": no attribute columns, so no field is claimed',
        domain=domain,
    )


def _new_id_rows() -> list[Row]:
    """The "New ids" list of storage-layout.md §3, complete and final.

    Each is a frozen record of an id legacy never made, so §3a names no legacy
    shape and the row claims nothing.
    """
    reason = f'{_S3A.removesuffix(" §3a")} §3 "New ids": added by the new integration, never taken over, no legacy row'
    rows = [
        _plain(_u("5001/press"), "new id <uuidAction>/press", domain="event", reason=reason),
        _plain(_u("a501/access"), "new id <uuidAction>/access", domain="event", reason=reason),
        _plain(_u("ad01/level"), "new id <uuidAction>/level", domain="event", reason=reason),
        _plain(_u("ba01/entries"), "new id <uuidAction>/entries", domain="event", reason=reason),
        _plain(
            "504F94000001-loxone_notifications",
            "new id <serial>-loxone_notifications",
            domain="event",
            reason=reason,
        ),
        _plain(_u("ae01-client_state"), "new id <uuidAction>-client_state", reason=reason),
        _plain(_u("ae01-server_state"), "new id <uuidAction>-server_state", reason=reason),
        _plain(_u("f201-unsupported"), "new id <uuidAction>-unsupported", reason=reason),
    ]
    rows += [
        _plain(
            _u(f"aa01-cause_{name}"),
            f"new id <uuidAction>-cause_{name}",
            domain="binary_sensor",
            reason=reason,
        )
        for name in ("arc_fault", "smoke", "temperature", "water")
    ]
    return rows


#: Claim rows, grouped as storage-layout.md §3a tables them. Energy ids are ENERGY_ROWS below.
CLAIM_ROWS: Final[list[Row]] = [
    # --- shapes the source tables carry without attribute columns ---
    _plain(_u("ad01"), "alarm-control-panel main entity", domain="alarm_control_panel"),
    _plain(_u("5001"), "pushbutton", domain="button"),
    _plain(_u("a001/answer"), "intercom answer circuit", domain="button"),
    _plain(_u("a101/up"), "rocker side circuit", domain="button"),
    _plain(_u("a101/down"), "rocker side circuit", domain="button"),
    _plain(_u("b501/answer"), "intercom answer circuit, generation 1", domain="button"),
    _plain(_u("a001/bell"), "doorbell event", domain="event"),
    _plain(_u("b501/bell"), "doorbell event", domain="event"),
    _plain(_u("a401"), "climate main entity", domain="climate"),
    _plain(_u("b901"), "climate main entity, legacy room controller", domain="climate"),
    _plain(_u("a301"), "cover main entity", domain="cover"),
    _plain(_u("b301"), "cover main entity", domain="cover"),
    _plain(_u("b401"), "cover main entity", domain="cover"),
    _plain(_u("ab01"), "fan main entity", domain="fan"),
    _plain(_u("2001"), "light main entity", domain="light"),
    _plain(_u("a201"), "light main entity", domain="light"),
    _plain(_u("ac01"), "light main entity", domain="light"),
    _plain(_u("ac01/AI1"), "sub-control circuit", domain="light"),
    _plain(_u("ac01/AI2"), "sub-control circuit", domain="light"),
    _plain(_u("ac01/AI3"), "sub-control circuit", domain="light"),
    _plain(_u("ac01/AI4"), "sub-control circuit", domain="light"),
    _plain(_u("ae01"), "media_player main entity", domain="media_player"),
    _plain(_u("ac01-0"), "mood scene <uuidAction>-<moodId>", domain="scene"),
    _plain(_u("ac01-777"), "mood scene <uuidAction>-<moodId>", domain="scene"),
    _plain(_u("a301/sun-auto"), "select main entity", domain="select"),
    _plain(_u("b801"), "select main entity", domain="select"),
    _plain(_u("1001"), "switch main entity", domain="switch"),
    _plain(_u("a001/mute"), "switch main entity (intercom mute)", domain="switch"),
    _plain(_u("a401_override"), "<state uuid> switch", domain="switch"),
    _plain(_u("a801"), "switch main entity (timed switch)", domain="switch"),
    _plain(_u("ac04"), "<state uuid> switch (lighting presence)", domain="switch"),
    _plain(_u("ae05"), "<state uuid> switch (audio zone presence)", domain="switch"),
    _plain(_u("b201"), "text input", domain="text"),
    # sliders: §3a's second table row, "unit from the format; no state class"
    _row(
        _u("af01"),
        {"state_class": None},
        {"state_class": "I"},
        f'{_S3A} "<uuidAction> slider": no state class; the %.1f format names no unit, so none is claimed',
        domain="number",
    ),
    _row(
        _u("b001"),
        {"state_class": None},
        {"state_class": "I"},
        f'{_S3A} "<uuidAction> slider": no state class; ValueSelector advertises no printf format',
        domain="number",
    ),
    _row(
        _u("b101"),
        {"unit_of_measurement": "%", "state_class": None},
        {"unit_of_measurement": "O", "state_class": "I"},
        f'{_S3A} "<uuidAction> slider": unit from the format [O] (fixture UpDownAnalog %.0f %%); no state class',
        domain="number",
    ),
    # binary sensors: the inferred-class row rides the named exception
    _row(
        _u("4001"),
        {},
        {},
        f'{_S3A} "<uuidAction> digital status input": class comes from text and category inference [I]'
        " (F#16) and may match differently, so no class is claimed",
        domain="binary_sensor",
        exception="binary_sensor.info_only_inference",
    ),
    _row(
        _u("a611-window"),
        {"device_class": "window"},
        {"device_class": "I"},
        f'{_S3A} "<contact uuid>-window / -lock" row: window',
        domain="binary_sensor",
    ),
    _row(
        _u("a611-lock"),
        {"device_class": "lock"},
        {"device_class": "I"},
        f'{_S3A} "<contact uuid>-window / -lock" row: lock (the row appears once a lock bit is reported)',
        domain="binary_sensor",
    ),
    _row(
        _u("a901"),
        {"device_class": "presence"},
        {"device_class": "I"},
        f'{_S3A} "<uuidAction> presence detector" row: presence',
        domain="binary_sensor",
    ),
    _row(
        _u("aa01"),
        {"device_class": "smoke"},
        {"device_class": "I"},
        f'{_S3A} "<uuidAction> smoke alarm" row: smoke',
        domain="binary_sensor",
    ),
    _row(
        _u("ab02"),
        {"device_class": "presence"},
        {"device_class": "I"},
        f'{_S3A} "<state uuid> ventilation presence" row: presence',
        domain="binary_sensor",
    ),
    # --- sensors with a §3a attribute row ---
    _row(
        _u("0304"),
        {"unit_of_measurement": None, "device_class": None, "state_class": None},
        _I3,
        f'{_S3A} "<state uuid> globalStates.notifications" row: unit none, class none, state class none',
    ),
    _row(
        _u("3001"),
        {
            "unit_of_measurement": "°C",
            "device_class": "temperature",
            "state_class": "measurement",
            "suggested_display_precision": 1,
        },
        {**_FMT, "device_class": "I", "state_class": "I"},
        f'{_S3A} "analog sensor, temperature format" row: format unit [O], its decimals give precision 1 [O]'
        ' (fixture "%.1f°", bare ° read as °C); temperature/measurement untagged [I]',
    ),
    _row(
        _u("6002"),
        {"state_class": None},
        {"state_class": "I"},
        f'{_S3A} "string-typed format" row: text carries no numeric state class; TextState names no format, so no unit',
    ),
    _row(
        _u("a402"),
        {
            "unit_of_measurement": "°C",
            "device_class": "temperature",
            "state_class": "measurement",
            "entity_category": "diagnostic",
            "enabled_by_default": True,
        },
        {**_I3, "entity_category": "D", "enabled_by_default": "D"},
        f'{_S3A} "room-controller comfort temperature" row: °C / temperature / measurement;' + _DIAG,
    ),
    _row(
        _u("a403"),
        {
            "unit_of_measurement": None,
            "device_class": "enum",
            "state_class": None,
            "entity_category": "diagnostic",
            "enabled_by_default": True,
        },
        {**_I3, "entity_category": "D", "enabled_by_default": "D"},
        f'{_S3A} "room-controller override reason" row: none / enum / none;' + _DIAG,
    ),
    _plain(_u("a501"), "NFC reader last-user sensor (as installed a text sensor)"),
    _row(
        _u("a501-code_date"),
        {"unit_of_measurement": None, "device_class": "timestamp", "state_class": None},
        _I3,
        f'{_S3A} "<uuidAction>-code_date, -history_date" row: none / timestamp / none',
    ),
    _row(
        _u("a501-history_date"),
        {"unit_of_measurement": None, "device_class": "timestamp", "state_class": None},
        _I3,
        f'{_S3A} "<uuidAction>-code_date, -history_date" row: none / timestamp / none',
    ),
    _plain(_u("a501-device_state"), "NFC -device_state: every column of its §3a row names nothing"),
    *[
        _row(
            _u(f"a60{suffix}"),
            {"unit_of_measurement": None, "device_class": None, "state_class": "measurement"},
            _I3,
            f'{_S3A} "window-monitor counters (num*)" row: none / none / measurement; that counter column is'
            " untagged [I], so it warns (review round 2, Q3: no exception link —"
            " sensor.reset_counter_state_class is §3a's kWh/l row, a different table row)",
            reason='§3a\'s Default on for this row is "mixed; rarely-read ones diagnostic and off", which'
            " names no per-id value to claim, so the row claims no category or default state",
        )
        for suffix in (3, 4, 5, 6, 7, 8)
    ],
    _row(
        _u("a611-state"),
        {"unit_of_measurement": None, "device_class": "enum", "state_class": None},
        _I3,
        f'{_S3A} "<contact uuid>-state window position" row: none / enum / none',
    ),
    *[
        _row(
            _u(f"ab0{n}"),
            {"unit_of_measurement": "°C", "device_class": "temperature", "state_class": "measurement"},
            _I3,
            f"{_VENT} °C / temperature / measurement",
        )
        for n in (3, 4, 5)
    ],
    _row(
        _u("ab06"),
        {"unit_of_measurement": "%", "device_class": "humidity", "state_class": "measurement"},
        _I3,
        f"{_VENT} % / humidity / measurement",
    ),
    _row(
        _u("ab08"),
        {"unit_of_measurement": "ppm", "device_class": "carbon_dioxide", "state_class": "measurement"},
        _I3,
        f"{_VENT} ppm / carbon_dioxide / measurement",
    ),
    _plain(_u("ad04"), "tracker text sensor (as installed a text sensor)"),
    _row(
        _u("b701"),
        {"state_class": None},
        {"state_class": "I"},
        f'{_S3A} "string-typed format (%s)" row: text never carries a numeric state class',
    ),
    _plain(_u("ba01"), "tracker text sensor (as installed on the tracker's own uuid)"),
    _row(
        "504F94000001-loxone_keep_alive_sensor_uuid",
        {
            "unit_of_measurement": None,
            "device_class": "timestamp",
            "state_class": None,
            "entity_category": "diagnostic",
            "enabled_by_default": False,
        },
        {**_I3, "entity_category": "D", "enabled_by_default": "D"},
        f'{_S3A} "<serial>-loxone_keep_alive_sensor_uuid" row: none / timestamp / none; the row itself says'
        ' "on in the install; the new spec disables it" — diagnostic and disabled are the new side\'s'
        " ship state per sensor.md §8 (timestamp, diagnostic, disabled), so D (review round 2, H2); a"
        " moved entity keeps its own registry switch",
    ),
    _plain(
        "504F94000001-loxone_software_version_uuid",
        "<serial>-loxone_software_version_uuid: every column names nothing",
    ),
    *[
        _row(
            f"504F94000001-loxone_traffic_{direction}",
            {
                "unit_of_measurement": "msg/min",
                "device_class": None,
                "state_class": "measurement",
                "suggested_display_precision": 1,
            },
            dict.fromkeys(
                ("unit_of_measurement", "device_class", "state_class", "suggested_display_precision"), "I"
            ),  # the four columns this row claims
            f'{_S3A} "<serial>-loxone_traffic_inbound / _outbound" row: msg/min / none / measurement / 1,'
            " every column untagged [I]",
        )
        for direction in ("inbound", "outbound")
    ],
    *_new_id_rows(),
]

#: Delivered records whose source table has no legacy row: without one there is no
#: legacy shape to preserve, so the row claims nothing and names why (rule K-22).
NO_ROW: Final[list[Row]] = [
    _plain(
        _u("a404"),
        "comfort-cool reading",
        reason="§3a names no legacy row for it; sensor.md §5's new row governs the shape freely",
    ),
    *[
        _plain(
            _u(suffix),
            "ventilation configuration or operating state",
            reason="§3a names no legacy row for this ventilation state; ventilation.md §5 governs the shape freely",
        )
        for suffix in ("ab07", "ab09", "ab0a", "ab0b", "ab0c", "ab0d", "ab0e", "ab0f", "ab10", "ab11", "ab12")
    ],
    _plain(
        _u("b601"),
        "climate-controller demand summary",
        reason="§3a names no legacy row for it; sensor.md §5 governs the shape freely",
    ),
    _plain(
        _u("bb01"),
        "message-centre status sensor",
        reason="§3a names no legacy row for it; sensor.md §7 (new for WP-B.11) governs the shape freely",
    ),
]

#: Entities the parity house builds that the frozen list does not carry: new shapes
#: with no legacy counterpart, so nothing is claimed and nothing can move.
BUILT_NEW: Final[list[Row]] = [
    _plain(
        _u(kind[0]),
        kind[1],
        domain=kind[2],
        reason="no legacy counterpart: the frozen list carries no record, so §3a names no row",
    )
    for kind in (
        ("aa01/confirm", "smoke-alarm confirm button", "button"),
        ("aa01/mute", "smoke-alarm mute button", "button"),
        ("ad01/quit", "alarm code-wrong feedback", "button"),
        ("ab01/ack-filter-change", "ventilation filter-change acknowledgement", "button"),
        ("b501-camera", "intercom camera", "camera"),
    )
]


def _meter(
    uid: str,
    unit: str,
    dclass: str,
    sclass: str,
    register: str,
    detail: str,
    *,
    precision: int | None = None,
) -> Row:
    """A meter-register row from the [O] baseline sweep; precision only from the format [O]."""
    claims: dict[str, Any] = {"unit_of_measurement": unit, "device_class": dclass, "state_class": sclass}
    tags = dict(_REG)
    if precision is not None:
        claims["suggested_display_precision"] = precision
        tags["suggested_display_precision"] = "O"
    return _row(uid, claims, tags, f"{_METER} register {register}, {detail}")


#: The energy rows, folded from WP-B.12's ``tests/parity/energy_contract.json``
#: (values verbatim; tags per §3a). Owner decision Q1 (review round 2, H1): where B.12
#: enforced a value strictly, this contract rejects on it too — the new contract may
#: never be looser than what it replaced (period totals, storage, bare-currency prices
#: are D). sensor.md §2.3/§2.4 name-rows cite [D] pages; §3a's own [I] tags stand where
#: it carries them (totalNeg, Q4).
ENERGY_ROWS: Final[list[Row]] = [
    _meter(_u("a702"), "kW", "power", "measurement", "actual", "fixture actualFormat %.1f kW", precision=1),
    _meter(_u("a703"), "kWh", "energy", "total_increasing", "total", "fixture totalFormat %.1f kWh", precision=1),
    _meter(_u("f102"), "kW", "power", "measurement", "actual", "sensor.md §2.1 actual format %.1f kW", precision=1),
    _meter(
        _u("f103"), "kWh", "energy", "total_increasing", "total", "sensor.md §2.1 totalFormat %.1f kWh", precision=1
    ),
    _row(
        _u("f104"),
        {"unit_of_measurement": "kWh", "device_class": "energy", "state_class": "total_increasing"},
        _I3,
        f'{_S3A} "meter register" row: `totalNeg` is tagged [I] there — "the first two [O] 2026-09-10,'
        ' the last two [I] LC-I.F7-2" — so it warns, never rejects (K-22; owner decision Q4);'
        " value per sensor.md §2.1 totalFormatNeg %.1f kWh",
    ),
    *[
        _row(
            _u(f"f10{n}"),
            {"unit_of_measurement": "kWh", "device_class": "energy", "state_class": "total_increasing"},
            dict.fromkeys(("unit_of_measurement", "device_class", "state_class"), "D"),
            "sensor.md §2.1 period total (owner Q2), totalFormat %.1f kWh; WP-B.12 enforced this value and"
            " the contract may not be looser than what it replaced (owner decision Q1, H1)",
        )
        for n in (5, 6, 7, 8)
    ],
    *[
        _row(
            _u(f"f10{n:x}"),
            {"unit_of_measurement": "kWh", "device_class": "energy", "state_class": "total_increasing"},
            dict.fromkeys(("unit_of_measurement", "device_class", "state_class"), "D"),
            "sensor.md §2.1 period export total (owner Q2), totalFormatNeg %.1f kWh; WP-B.12 enforced this"
            " value and the contract may not be looser than what it replaced (owner decision Q1, H1)",
        )
        for n in range(9, 13)
    ],
    _row(
        _u("f112"),
        {"unit_of_measurement": "%", "device_class": "battery", "state_class": "measurement"},
        dict.fromkeys(("unit_of_measurement", "device_class", "state_class"), "D"),
        "sensor.md §2.2: storage_percent(raw, storageMax) replaces the legacy Level triple (energy +"
        " measurement, which the platform itself refuses for a percent sensor); enforced (owner decision"
        " Q1), pinned against a real entity by test_the_storage_level_change_is_the_documented_one",
        exception="sensor.storage_level_model",
    ),
    *[
        _row(
            _u(suffix),
            values,
            dict.fromkeys(values, "D"),
            f"sensor.md §2.3 {detail} [D] Structure File v17 p. 61",
        )
        for suffix, values, detail in (
            ("f122", {"unit_of_measurement": "kW", "device_class": "power", "state_class": "measurement"}, "Gpwr"),
            ("f123", {"unit_of_measurement": "kW", "device_class": "power", "state_class": "measurement"}, "Spwr"),
            ("f124", {"unit_of_measurement": "kW", "device_class": "power", "state_class": "measurement"}, "Ppwr"),
            ("f125", {"unit_of_measurement": "%", "device_class": "battery", "state_class": "measurement"}, "Ssoc"),
            (
                "f126",
                {"unit_of_measurement": "%", "device_class": "battery", "state_class": "measurement"},
                "MinSoc diagnostic",
            ),
            (
                "f127",
                {"unit_of_measurement": "kW", "device_class": "power", "state_class": "measurement"},
                "MaxSpwr diagnostic",
            ),
        )
    ],
    *[
        _row(
            _u(suffix),
            values,
            dict.fromkeys(values, "D"),
            f"sensor.md §2.4 {detail} [D] Structure File v17 p. 143",
        )
        for suffix, values, detail in (
            (
                "f132",
                {"unit_of_measurement": "kW", "device_class": "power", "state_class": "measurement"},
                "outputPower",
            ),
            ("f133", {"unit_of_measurement": "kW", "device_class": "power", "state_class": "measurement"}, "CP1"),
            ("f134", {"unit_of_measurement": "kW", "device_class": "power", "state_class": "measurement"}, "CP2"),
            (
                "f135",
                {"unit_of_measurement": "%", "device_class": "battery", "state_class": "measurement"},
                "batteryStateOfCharge",
            ),
            (
                "f136",
                {"unit_of_measurement": None, "device_class": "timestamp", "state_class": None},
                "supplyTimeRemaining, end of backup supply",
            ),
        )
    ],
    _meter(
        _u("f142"),
        "kW",
        "power",
        "measurement",
        "actual",
        "sensor.md §2.5 meter-form power %.1f kW",
        precision=1,
    ),
    _meter(
        _u("f143"),
        "kWh",
        "energy",
        "total_increasing",
        "total",
        "sensor.md §2.5 meter-form energy %.1f kWh",
        precision=1,
    ),
    _row(
        _u("f144"),
        {"unit_of_measurement": "kW", "device_class": "power", "state_class": "measurement"},
        dict.fromkeys(("unit_of_measurement", "device_class", "state_class"), "D"),
        "sensor.md §2.5 limit row [D] Structure File v17 p. 41",
    ),
    *[
        _row(
            _u(suffix),
            {"unit_of_measurement": None, "device_class": None, "state_class": "measurement"},
            dict.fromkeys(("unit_of_measurement", "device_class", "state_class"), "D"),
            "sensor.md §2.5 price with a rate format: no class, no unit [D]",
        )
        for suffix in ("f145", "f146")
    ],
    _meter(
        _u("f162"),
        "kW",
        "power",
        "measurement",
        "actual",
        "sensor.md §2.5 meter-form power %.1f kW",
        precision=1,
    ),
    _meter(
        _u("f163"),
        "kWh",
        "energy",
        "total_increasing",
        "total",
        "sensor.md §2.5 meter-form energy %.1f kWh",
        precision=1,
    ),
    _row(
        _u("f164"),
        {"unit_of_measurement": "kW", "device_class": "power", "state_class": "measurement"},
        dict.fromkeys(("unit_of_measurement", "device_class", "state_class"), "D"),
        "sensor.md §2.5 limit row [D] Structure File v17 p. 41",
    ),
    *[
        _row(
            _u(suffix),
            {"unit_of_measurement": "€", "device_class": "monetary", "state_class": "total"},
            dict.fromkeys(("unit_of_measurement", "device_class", "state_class"), "D"),
            "sensor.md §2.5 bare-currency format gets monetary + total; WP-B.12 enforced this value and the"
            " contract may not be looser than what it replaced (owner decision Q1, H1); LC-I.F9-6 records"
            " whether an install reaches this path",
        )
        for suffix in ("f165", "f166")
    ],
]

#: The legacy triple the storage ``Level`` row carried, which Home Assistant
#: itself refuses for a percent sensor; recorded as why the change is visible.
STORAGE_TAKEOVER_VISIBLE: Final = {
    "unit_of_measurement": "%",
    "device_class": "energy",
    "state_class": "measurement",
    "recorded_as": "storage-layout.md §3a takeover table, storage register row: energy + measurement, a combination"
    " the platform refuses for that device class; what an install really holds is LC-I.F7-2",
    "declared_exceptions_entry": "sensor.storage_level_model",
}

#: Header of the contract file: what wrote it, what it came from, and which live
#: checks were still open when it was generated (the [I] rows hang on these).
HEADER: Final[dict[str, Any]] = {
    "written_by": "scripts/gen_entity_contract.py",
    "sources": [
        "docs/spec/entities/storage-layout.md §3 (frozen ids, new ids) and §3a (the legacy attribute table"
        " with its D/O/I tags)",
        "docs/spec/entities/sensor.md §2.1-§2.5 (energy registers and block states), folded verbatim from"
        " WP-B.12's tests/parity/energy_contract.json",
        "the platform specs of docs/spec/entities/ only where §3a names no legacy row (new ids, new shapes)",
    ],
    "live_checks_at_generation_time": {
        "LC-I.F7-2": "open (the registry dump); [I] meter-register (totalNeg) and counter claims stay"
        " warn-only (owner decision Q4); what an install holds for the excused phantoms comes from here too",
        "LC-I.F9-6": "open (which installs carry bare-currency prices); the monetary + total value itself"
        " is enforced (owner decision Q1)",
    },
}


def _excused_uids(records: dict[str, dict[str, Any]]) -> set[str]:
    """Frozen ids the parity lists excuse from being built (removals and excused records)."""
    import yaml  # noqa: PLC0415 -- keeps --check importable for readers without the test extra

    excused: set[str] = set()
    lists = [
        *sorted((ROOT / "tests" / "parity" / "declared_exceptions").glob("*.yaml")),
        ROOT / "tests" / "parity" / "not_continued.yaml",  # removals, not exceptions (Q2)
    ]
    for path in lists:
        if not path.is_file():
            continue
        content: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        excused.update(uid for uid in content if uid in records)
    return excused


def build() -> dict[str, Any]:
    """The contract document, checked against the frozen identity list it must cover."""
    records = {rec["unique_id"]: rec for rec in json.loads(ORACLE.read_text(encoding="utf-8"))["records"]}
    rows = [*CLAIM_ROWS, *NO_ROW, *BUILT_NEW, *ENERGY_ROWS]
    seen: set[str] = set()
    for row in rows:
        uid = row["unique_id"]
        if uid in seen:
            raise KeyError(f"contract row for {uid} appears twice")
        seen.add(uid)
        rec = records.get(uid)
        if rec is not None and rec["domain"] != row["domain"]:
            raise KeyError(f"contract row {uid} says {row['domain']}, the frozen list says {rec['domain']}")
        if rec is None and row not in BUILT_NEW:
            raise KeyError(f"contract row names {uid}, which is neither a frozen record nor a built new shape")
    # every delivered frozen record carries a row; the excused phantoms ride the
    # parity lists instead (not_continued.yaml and declared_exceptions/, sensor.md §2.6)
    delivered = {rec["unique_id"] for rec in records.values()} - _excused_uids(records)
    if missing := delivered - seen:
        raise KeyError(f"frozen delivered records with no contract row: {sorted(missing)[:8]}")
    for row in rows:  # the storage row must carry its takeover-visible note
        if row.get("declared_exception") == "sensor.storage_level_model":
            row["takeover_visible_change"] = STORAGE_TAKEOVER_VISIBLE
    rows.sort(key=lambda row: (row["domain"], row["unique_id"]))
    return {**HEADER, "rows": rows}


def main() -> int:
    """Render the contract, or with --check fail when the committed file differs."""
    parser = argparse.ArgumentParser(description="write or check tests/parity/entity_contract.json")
    parser.add_argument("--check", action="store_true", help="fail when the committed file differs")
    args = parser.parse_args()
    rendered = json.dumps(build(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.check:
        if CONTRACT.read_text(encoding="utf-8") != rendered:
            print(f"{CONTRACT} is stale; run python scripts/gen_entity_contract.py", file=sys.stderr)
            return 1
        return 0
    CONTRACT.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
