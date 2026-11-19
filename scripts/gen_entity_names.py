#!/usr/bin/env python3
"""Generate ``tests/snapshots/entity_names.json``: the frozen identity list (WP-B.5).

The parity oracle of the takeover (``storage-layout.md`` §3/§4): every unique id
and entity id the specs freeze, materialised against the parity house
(``tests/parity/house.py``). Each rule below transcribes one inventory row of a
spec section, and the record carries that row as its ``source`` so a reviewer
checks the script against the spec, row by row. The unique-id **templates are
spelled out here as text**, never built with the integration's
``unique_ids.py`` — the snapshot is the independent witness that module is
tested against.

Names: the main entity of a control has no name of its own (``foundation.md``
§2); a sub-entity's name is the spec's (or, where the spec names none, a
placeholder the owning platform package confirms in a reviewed snapshot diff).
**The ``entity_id`` column is a fresh-install oracle, not a spec-frozen value**
(owner ruling, WP-B.5 round 2): a taken-over entity keeps its legacy registry id
(C.7, ``LC-I.F7-2``); a fresh entity's id follows Home Assistant 2026.11's own rule for a new ``has_entity_name``
entity: ``<domain>.<slug of "area device entity">`` — the area is the one the
``foundation.md`` §1.4 pass gave the device (the control's room; none for the hub
and for a window contact's own device) before the entity was registered.

Usage::

    uv run --frozen python scripts/gen_entity_names.py          # write the snapshot
    uv run --frozen python scripts/gen_entity_names.py --check  # exit 1 when it is stale
"""

# ruff: noqa: E501 - the rule table keeps one spec row per line, so a reviewer reads it beside the spec

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from homeassistant.util import slugify

if TYPE_CHECKING:
    from collections.abc import Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from aioloxone.controls.lighting import lightscene_scene_lookup  # noqa: E402
from aioloxone.controls.security import SmokeCause, smoke_causes  # noqa: E402
from aioloxone.controls.shading import AUTO_ACTIVE_STATE, AUTO_STATE_FALLBACK  # noqa: E402
from tests.parity.house import MOOD_LIST, parity_house  # noqa: E402

SNAPSHOT = REPO_ROOT / "tests" / "snapshots" / "entity_names.json"

#: The fixture serial (synthetic, ``storage-layout.md`` §5).
SERIAL = "504F94000001"


@dataclass(frozen=True)
class Rule:
    """One spec inventory row: an entity a control of ``control_type`` must produce.

    ``uid`` is the frozen template: ``{uuidAction}``, ``{state:<name>}`` (a state
    uuid of the control) or ``{contact}`` (each window-monitor contact's uuid).
    ``name`` ``None`` is the main entity (takes the device name).
    """

    control_type: str
    domain: str
    uid: str
    name: str | None
    source: str
    enabled: bool = True
    #: True **only** where a real block of this type may legitimately not
    #: advertise the state the row names (a one-way meter has no ``totalNeg``, an
    #: old meter no period totals). Any other rule that names a state its control
    #: lacks is a misspelling and raises — see :func:`_advertises`.
    optional: bool = False
    #: The rule builds only when the control advertises **one of** these state
    #: names. The names must be constants of the library (the spellings of one
    #: marker as the library resolves it — ``select.md`` §3, ``LC-A.10-1``);
    #: :func:`_require_known_conditions` refuses any other spelling at load, so
    #: a typo can never silently drop the record.
    any_of_states: tuple[str, ...] = ()
    #: The rule builds only when the library's parse of the control's
    #: ``details`` finds a scene list (``select.md`` §1): the same
    #: ``lightscene_scene_lookup`` the integration's predicate runs, so a list
    #: shape that yields no scene yields no record.
    requires_scene_list: bool = False


#: A row group of ``sensor.md`` §2 written once for a type with two spellings: the
#: wallbox block, whose wire type is ``Wallbox2`` and whose older spelling is the
#: alias ``Wallbox`` (§2.5). ``_applicable`` applies the group to both, the way the
#: integration's row table lists both type strings on one group of rows.
ENERGY_FAMILIES: Final = (frozenset({"Wallbox", "Wallbox2"}),)


RULES: tuple[Rule, ...] = (
    Rule("Switch", "switch", "{uuidAction}", None, "switch.md §1 Switch; storage-layout.md §3 <uuidAction>"),
    Rule("TimedSwitch", "switch", "{uuidAction}", None, "switch.md §1 TimedSwitch"),
    Rule("Dimmer", "light", "{uuidAction}", None, "light.md §1 Dimmer (standalone)"),
    Rule("LightControllerV2", "light", "{uuidAction}", None, "light.md §1 LightControllerV2"),
    Rule("LightsceneRGB", "light", "{uuidAction}", None, "light.md §1 LightsceneRGB"),
    Rule(
        "LightsceneRGB",
        "select",
        "{uuidAction}/scene",
        "Scene",
        "select.md §1; storage-layout.md §3 /scene",
        requires_scene_list=True,
    ),
    Rule("InfoOnlyAnalog", "sensor", "{uuidAction}", None, "sensor.md §1"),
    Rule(
        "TextState",
        "sensor",
        "{state:textAndIcon}",
        None,
        "foundation.md §1.1 <state uuid> (TextState text); sensor.md §3",
    ),
    Rule("InfoOnlyDigital", "binary_sensor", "{uuidAction}", None, "binary_sensor.md §1 InfoOnlyDigital"),
    Rule("PresenceDetector", "binary_sensor", "{uuidAction}", None, "binary_sensor.md §1 PresenceDetector"),
    Rule("SmokeAlarm", "binary_sensor", "{uuidAction}", None, "binary_sensor.md §1 SmokeAlarm"),
    Rule(
        "Ventilation",
        "binary_sensor",
        "{state:presence}",
        "Presence",
        "binary_sensor.md §1 Ventilation; storage-layout.md §3 <state uuid>",
    ),
    Rule("Pushbutton", "button", "{uuidAction}", None, "button.md §1 Pushbutton"),
    Rule(
        "Pushbutton",
        "event",
        "{uuidAction}/press",
        "Press",
        "event.md §1, §5; storage-layout.md §3 /press (new id)",
        enabled=False,
    ),
    Rule("UpDownDigital", "button", "{uuidAction}/up", "Up", "button.md §1 rocker; storage-layout.md §3 /up"),
    Rule("UpDownDigital", "button", "{uuidAction}/down", "Down", "button.md §1 rocker; storage-layout.md §3 /down"),
    Rule(
        "IntercomV2",
        "button",
        "{uuidAction}/answer",
        "Answer",
        "button.md §1 intercom answer; storage-layout.md §3 /answer",
    ),
    Rule("IntercomV2", "event", "{uuidAction}/bell", "Doorbell", "event.md §1, §5; storage-layout.md §3 /bell"),
    Rule(
        "IntercomV2", "switch", "{uuidAction}/mute", "Mute", "switch.md §1 IntercomV2 mute; storage-layout.md §3 /mute"
    ),
    Rule("Jalousie", "cover", "{uuidAction}", None, "cover.md §1 Jalousie"),
    Rule(
        "Jalousie",
        "select",
        "{uuidAction}/sun-auto",
        "Sun automation",
        "select.md §1; storage-layout.md §3 /sun-auto",
        any_of_states=(AUTO_ACTIVE_STATE, AUTO_STATE_FALLBACK),
    ),
    Rule("IRoomControllerV2", "climate", "{uuidAction}", None, "climate.md §1 room controller V2"),
    Rule(
        "IRoomControllerV2",
        "switch",
        "{uuidAction}_override",
        "Comfort override",
        "switch.md §1 comfort override (name: B.5 placeholder); storage-layout.md §3 _override",
    ),
    Rule("IRoomControllerV2", "sensor", "{state:comfortTemperature}", "Comfort temperature", "sensor.md §5"),
    Rule(
        "IRoomControllerV2",
        "sensor",
        "{state:comfortTemperatureCool}",
        "Comfort temperature (cool)",
        "sensor.md §5 (new row, WP-B.11)",
    ),
    Rule("IRoomControllerV2", "sensor", "{state:overrideReason}", "Override reason", "sensor.md §5"),
    Rule("NfcCodeTouch", "sensor", "{uuidAction}", None, "sensor.md §6 Last user"),
    Rule(
        "NfcCodeTouch",
        "sensor",
        "{uuidAction}-code_date",
        "Codes last changed",
        "sensor.md §6 (the name says what it timestamps, WP-B.11); storage-layout.md §3 -code_date",
    ),
    Rule(
        "NfcCodeTouch",
        "sensor",
        "{uuidAction}-history_date",
        "Last access",
        "sensor.md §6; storage-layout.md §3 -history_date",
    ),
    Rule(
        "NfcCodeTouch",
        "sensor",
        "{uuidAction}-device_state",
        "Device state",
        "sensor.md §6 (diagnostic, disabled by default); storage-layout.md §3 -device_state",
        enabled=False,
    ),
    Rule(
        "NfcCodeTouch",
        "event",
        "{uuidAction}/access",
        "Access",
        "event.md §1, §3; storage-layout.md §3 /access (new id)",
    ),
    Rule(
        "WindowMonitor",
        "binary_sensor",
        "{contact}-window",
        None,
        "binary_sensor.md §4 contact; storage-layout.md §3 -window",
    ),
    Rule(
        "WindowMonitor",
        "sensor",
        "{contact}-state",
        "Position",
        "binary_sensor.md §4 position (name: B.5 placeholder); storage-layout.md §3 -state",
    ),
    Rule(
        "WindowMonitor",
        "binary_sensor",
        "{contact}-lock",
        "Lock",
        "binary_sensor.md §4 lock, created once a lock bit was pushed (name: B.5 placeholder); storage-layout.md §3 -lock",
    ),
    Rule("Alarm", "alarm_control_panel", "{uuidAction}", None, "alarm_control_panel.md §1 Alarm"),
    Rule(
        "Alarm",
        "event",
        "{uuidAction}/level",
        "Alarm",
        "event.md §1, §5 (level stream: event.md §6, LC-B.16-1); storage-layout.md §3 /level (new id)",
    ),
    Rule("AudioZoneV2", "media_player", "{uuidAction}", None, "media_player.md §1 AudioZoneV2"),
    Rule(
        "AudioZoneV2",
        "sensor",
        "{uuidAction}-server_state",
        "Server state",
        "media_player.md §1-§2 (new id; name: B.5 placeholder); storage-layout.md §3 New ids",
    ),
    Rule(
        "AudioZoneV2",
        "sensor",
        "{uuidAction}-client_state",
        "Client state",
        "media_player.md §1-§2 (new id; name: B.5 placeholder); storage-layout.md §3 New ids",
    ),
    Rule(
        "AudioZoneV2",
        "switch",
        "{state:presence}",
        "Presence",
        "switch.md §1 audio zone presence simulation; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "LightControllerV2",
        "switch",
        "{state:presence}",
        "Presence",
        "switch.md §1 lighting controller presence (name: B.5 placeholder); storage-layout.md §3 <state uuid>",
    ),
    Rule("Slider", "number", "{uuidAction}", None, "number.md §1 Slider"),
    Rule("ValueSelector", "number", "{uuidAction}", None, "number.md §1 ValueSelector"),
    Rule("UpDownAnalog", "number", "{uuidAction}", None, "number.md §1 UpDownAnalog (type string LC-R.5a-9)"),
    Rule("TextInput", "text", "{uuidAction}", None, "text.md §1 TextInput"),
    Rule("Ventilation", "fan", "{uuidAction}", None, "fan.md §1 one fan per control"),
    Rule("Gate", "cover", "{uuidAction}", None, "cover.md §1 Gate"),
    Rule("Window", "cover", "{uuidAction}", None, "cover.md §1 Window"),
    Rule(
        "Intercom",
        "button",
        "{uuidAction}/answer",
        "Answer",
        "button.md §1 intercom answer (generation 1); storage-layout.md §3 /answer",
    ),
    Rule(
        "Intercom",
        "event",
        "{uuidAction}/bell",
        "Doorbell",
        "event.md §1 Intercom doorbell; storage-layout.md §3 /bell",
    ),
    Rule("ClimateController", "sensor", "{uuidAction}", None, "sensor.md §5 climate controller demand summary"),
    Rule("InfoOnlyText", "sensor", "{uuidAction}", None, "sensor.md §3 InfoOnlyText"),
    Rule("Radio", "select", "{uuidAction}", None, "select.md §1 Radio"),
    Rule(
        "IRoomController",
        "climate",
        "{uuidAction}",
        None,
        "climate.md §2 legacy room controller; storage-layout.md §3a main entities",
    ),
    Rule(
        "Meter",
        "sensor",
        "{state:actual}",
        "Actual",
        "sensor.md §2.1 register actual; storage-layout.md §3 <state uuid>",
        optional=True,
    ),
    Rule(
        "Meter",
        "sensor",
        "{state:total}",
        "Total",
        "sensor.md §2.1 register total; storage-layout.md §3 <state uuid>",
        optional=True,
    ),
    # --- WP-B.12: the rest of the meter family (``sensor.md`` §2.1-§2.2).
    # Every meter row is ``optional``: §2.1 freezes a register per **advertised**
    # state, so a block may carry a subset (the parity house's Store Meter has
    # only ``storage``, the Heat Pump Meter no export and no period totals) and a
    # missing register is no record. A misspelt state is caught all the same,
    # because ``optional`` is stated per row and not assumed.
    Rule(
        "Meter",
        "sensor",
        "{state:totalNeg}",
        "Total Neg",
        "sensor.md §2.1 register totalNeg; storage-layout.md §3 <state uuid>",
        optional=True,
    ),
    Rule(
        "Meter",
        "sensor",
        "{state:storage}",
        "Level",
        "sensor.md §2.2 storage register; storage-layout.md §3 <state uuid>",
        optional=True,
    ),
    *(
        Rule(
            "Meter",
            "sensor",
            f"{{state:{state}}}",
            f"Total {period}",
            "sensor.md §2.1 period total (LC-R.5a-11); storage-layout.md §3 <state uuid>",
            enabled=False,
            optional=True,
        )
        for state, period in (
            ("totalDay", "Day"),
            ("totalWeek", "Week"),
            ("totalMonth", "Month"),
            ("totalYear", "Year"),
            ("totalNegDay", "Neg Day"),
            ("totalNegWeek", "Neg Week"),
            ("totalNegMonth", "Neg Month"),
            ("totalNegYear", "Neg Year"),
        )
    ),
    # --- WP-B.12: ``EnergyManager2`` (§2.3) and ``PowerUnit`` (§2.4) keep their own
    # state-uuid ids; the wallboxes (§2.5) keep the frozen meter-form ids of
    # ``actual`` and ``total`` above. The ``totalNeg`` / ``storage`` ids of a
    # wallbox, and the whole four-register set the legacy loop ran over
    # ``EnergyManager2`` and ``PowerUnit``, are records too: the states exist in a
    # structure, no entity ever came of them (``sensor.md`` §2.6-§2.7), so they are
    # declared exceptions in ``tests/parity/declared_exceptions/sensor_energy.yaml``.
    Rule(
        "EnergyManager2",
        "sensor",
        "{state:Gpwr}",
        "Grid Power",
        "sensor.md §2.3; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "EnergyManager2",
        "sensor",
        "{state:Spwr}",
        "Provided Power",
        "sensor.md §2.3; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "EnergyManager2",
        "sensor",
        "{state:Ppwr}",
        "Consumed Power",
        "sensor.md §2.3; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "EnergyManager2",
        "sensor",
        "{state:Ssoc}",
        "State of Charge",
        "sensor.md §2.3 state of charge; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "EnergyManager2",
        "sensor",
        "{state:MinSoc}",
        "Minimum State of Charge",
        "sensor.md §2.3 configuration value; storage-layout.md §3 <state uuid>",
        enabled=False,
    ),
    Rule(
        "EnergyManager2",
        "sensor",
        "{state:MaxSpwr}",
        "Maximum Power",
        "sensor.md §2.3 configuration value; storage-layout.md §3 <state uuid>",
        enabled=False,
    ),
    *(
        Rule(
            "EnergyManager",
            "sensor",
            f"{{state:{state}}}",
            name,
            "sensor.md §2.6 — no values behind the loop's ids here",
        )
        for state, name in (("actual", "Actual"), ("total", "Total"), ("totalNeg", "Total Neg"), ("storage", "Level"))
    ),
    *(
        Rule(
            "EnergyManager2",
            "sensor",
            f"{{state:{state}}}",
            name,
            "sensor.md §2.6 — no values behind the loop's ids here",
        )
        for state, name in (("actual", "Actual"), ("total", "Total"), ("totalNeg", "Total Neg"), ("storage", "Level"))
    ),
    Rule(
        "PowerUnit",
        "sensor",
        "{state:outputPower}",
        "Output Power",
        "sensor.md §2.4; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "PowerUnit",
        "sensor",
        "{state:CP1}",
        "Charge Power 1",
        "sensor.md §2.4 one card per advertised output; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "PowerUnit",
        "sensor",
        "{state:CP2}",
        "Charge Power 2",
        "sensor.md §2.4 one card per advertised output; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "PowerUnit",
        "sensor",
        "{state:batteryStateOfCharge}",
        "Battery",
        "sensor.md §2.4 state of charge; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "PowerUnit",
        "sensor",
        "{state:supplyTimeRemaining}",
        "Supply Time Remaining",
        "sensor.md §2.4 end of the backup supply; storage-layout.md §3 <state uuid>",
    ),
    *(
        Rule(
            "PowerUnit",
            "sensor",
            f"{{state:{state}}}",
            name,
            "sensor.md §2.6 — no values behind the loop's ids here",
        )
        for state, name in (("actual", "Actual"), ("total", "Total"))
    ),
    Rule(
        "Wallbox",
        "sensor",
        "{state:actual}",
        "Actual",
        "sensor.md §2.5 meter-form power row; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "Wallbox",
        "sensor",
        "{state:total}",
        "Total",
        "sensor.md §2.5 meter-form energy row; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "Wallbox",
        "sensor",
        "{state:limit}",
        "Charge Power Limit",
        "sensor.md §2.5 name row `limit`; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "Wallbox",
        "sensor",
        "{state:pricePerHour}",
        "Price per Hour",
        "sensor.md §2.5 name row `pricePerHour`; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "Wallbox",
        "sensor",
        "{state:pricePerkWh}",
        "Price per kWh",
        "sensor.md §2.5 name row `pricePerkWh`; storage-layout.md §3 <state uuid>",
    ),
    Rule(
        "Wallbox",
        "sensor",
        "{state:totalNeg}",
        "Total Neg",
        "sensor.md §2.5 — only actual and total of the register set exist here",
        optional=True,
    ),
    Rule(
        "Wallbox",
        "sensor",
        "{state:storage}",
        "Level",
        "sensor.md §2.5 — only actual and total of the register set exist here",
        optional=True,
    ),
    Rule("WindowMonitor", "sensor", "{state:numOpen}", "Open", "sensor.md §9 counter (split LC-R.5a-11)", enabled=True),
    Rule(
        "WindowMonitor",
        "sensor",
        "{state:numTilted}",
        "Tilted",
        "sensor.md §9 counter (split LC-R.5a-11)",
        enabled=True,
    ),
    Rule(
        "WindowMonitor",
        "sensor",
        "{state:numClosed}",
        "Closed",
        "sensor.md §9 counter (split LC-R.5a-11)",
        enabled=False,
    ),
    Rule(
        "WindowMonitor",
        "sensor",
        "{state:numLocked}",
        "Locked",
        "sensor.md §9 counter (split LC-R.5a-11)",
        enabled=False,
    ),
    Rule(
        "WindowMonitor",
        "sensor",
        "{state:numUnlocked}",
        "Unlocked",
        "sensor.md §9 counter (split LC-R.5a-11)",
        enabled=False,
    ),
    Rule(
        "WindowMonitor",
        "sensor",
        "{state:numOffline}",
        "Offline",
        "sensor.md §9 counter (split LC-R.5a-11)",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:temperatureIndoor}",
        "Indoor temperature",
        "sensor.md §2.8 ventilation reading",
        enabled=True,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:temperatureOutdoor}",
        "Outdoor temperature",
        "sensor.md §2.8 ventilation reading",
        enabled=True,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:temperatureTarget}",
        "Target temperature",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:humidityIndoor}",
        "Humidity",
        "sensor.md §2.8 ventilation reading",
        enabled=True,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:humidityMax}",
        "Humidity limit",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:airQualityIndoor}",
        "Air quality",
        "sensor.md §2.8 ventilation reading",
        enabled=True,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:airQualityMax}",
        "Air quality limit",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:presenceMin}",
        "Presence minimum",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:presenceMax}",
        "Presence maximum",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:absenceMin}",
        "Absence minimum",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:absenceMax}",
        "Absence maximum",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:frostTemp}",
        "Frost protection",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:overwriteUntil}",
        "Override end",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule(
        "Ventilation",
        "sensor",
        "{state:ventReason}",
        "Ventilation reason",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule("Ventilation", "sensor", "{state:mode}", "Airflow mode", "sensor.md §2.8 ventilation reading", enabled=False),
    Rule(
        "Ventilation",
        "sensor",
        "{state:controlInfo}",
        "Service message",
        "sensor.md §2.8 ventilation reading",
        enabled=False,
    ),
    Rule("Tracker", "sensor", "{uuidAction}", None, "sensor.md §4 Tracker"),
    Rule(
        "Tracker",
        "event",
        "{uuidAction}/entries",
        "Entries",
        "event.md §1, §5; storage-layout.md §3 /entries (new id)",
        enabled=False,
    ),
    Rule(
        # The unsupported-control diagnostic sensor (WP-B.26): one control of a type
        # no row applies to — the parity house's ``MyFutureType`` block. The name is
        # the ``unsupported_control`` translation with its ``{type}`` placeholder
        # filled (the WP-B.26 card names the key and the placeholder, not the words;
        # the naming freedom is the card's Inputs section).
        "MyFutureType",
        "sensor",
        "{uuidAction}-unsupported",
        "Unsupported MyFutureType",
        "sensor.md §8.1 unsupported control; storage-layout.md §3 -unsupported (new id); name: B.26 choice, owner to confirm",
        enabled=False,
    ),
)

#: A lighting-controller circuit (``light.md`` §1: ``Dimmer``, ``EIBDimmer``,
#: ``ColorPickerV2`` and ``Switch`` circuits alike): its own ``uuidAction``, on the
#: controller's device, named after itself with the controller's name stripped.
CIRCUIT_SOURCE = "light.md §1 circuit (I-D1: the controller's device); storage-layout.md §3 <sub-control uuidAction>"
MOOD_SOURCE = "scene.md §2; storage-layout.md §3 <uuidAction>-<moodId>"
#: A smoke-alarm cause sensor (``binary_sensor.md`` §1/§3): one per cause the block's
#: ``details.availableAlarms`` reports, on the alarm's own device, diagnostic and off
#: by default. ``<name>`` is the library's ``SmokeCause`` value verbatim, so the
#: frozen spelling of ``storage-layout.md`` §3 cannot drift from the library's enum.
CAUSE_SOURCE = "binary_sensor.md §1/§3 cause sensor; storage-layout.md §3 -cause_<name>"
CAUSE_LABELS: Final = {
    SmokeCause.SMOKE: "Smoke cause",
    SmokeCause.WATER: "Water cause",
    SmokeCause.TEMPERATURE: "Temperature cause",
    SmokeCause.ARC_FAULT: "Arc fault cause",
}
#: A tracker nested under another control (an alarm's sensor list): its own ``uuidAction``,
#: on the parent's device, named after itself with the parent's name stripped.
NESTED_TRACKER_SOURCE = "sensor.md §4 nested tracker; storage-layout.md §3 <sub-control uuidAction>"
MESSAGE_CENTER_SOURCE = "sensor.md §7 message-centre status (new, WP-B.11); storage-layout.md §3 <uuidAction>"

#: The hub's frozen diagnostics (``sensor.md`` §8; ``storage-layout.md`` §3).
HUB_RULES: tuple[tuple[str, str, str, str, bool], ...] = (
    ("sensor", f"{SERIAL}-loxone_keep_alive_sensor_uuid", "Last state message", "sensor.md §8", False),
    ("sensor", f"{SERIAL}-loxone_software_version_uuid", "Firmware version", "sensor.md §8", True),
    ("sensor", f"{SERIAL}-loxone_traffic_inbound", "Messages in", "sensor.md §8", True),
    ("sensor", f"{SERIAL}-loxone_traffic_outbound", "Messages out", "sensor.md §8", True),
)


def _strip(name: str, device_name: str) -> str:
    """``foundation.md`` §2: drop a leading device name followed by whitespace; keep an equal name."""
    if name.startswith(device_name) and name[len(device_name) : len(device_name) + 1].isspace():
        return name[len(device_name) :].strip() or name
    return name


def _record(
    domain: str,
    uid: str,
    device: str,
    name: str | None,
    model: str,
    source: str,
    *,
    area: str | None = None,
    enabled: bool = True,
) -> dict[str, Any]:
    """One snapshot record; the entity id is Home Assistant's ``has_entity_name`` slug."""
    shown = " ".join(part for part in (area, device, name) if part)
    return {
        "domain": domain,
        "unique_id": uid,
        "entity_id": f"{domain}.{slugify(shown)}",
        "has_entity_name": True,
        "original_name": name,
        "disabled_by_default": not enabled,
        "device_model": model,
        "source": source,
    }


def _state_name(template: str) -> str | None:
    """The state a uid template names, or ``None`` for a ``{uuidAction}`` / ``{contact}`` template."""
    return None if not template.startswith("{state:") else template[len("{state:") : template.index("}")]


def _fill(template: str, control: dict[str, Any], contact: str = "") -> str:
    """Fill a uid template from one control (text substitution only).

    Only called for a control that advertises the state the template names
    (``_advertises``), so a one-way meter never mints a ``totalNeg`` id.
    """
    uid = template.replace("{uuidAction}", control["uuidAction"]).replace("{contact}", contact)
    if (state := _state_name(template)) is not None:
        uid = control["states"][state] + template[template.index("}") + 1 :]
    return uid


def _advertises(rule: Rule, control: dict[str, Any]) -> bool:
    """Whether ``rule`` applies to ``control``, or is legitimately absent.

    A rule whose state is not in the control's ``states`` map produces no record
    **only when the rule says that can happen** (``optional``): a one-way meter
    has no ``totalNeg``, a Meter without a storage register no ``storage``, and no
    entity is frozen for a state that is not there (``sensor.md`` §2.1). Any other
    miss is a misspelt state in the rule table — skipping it silently mints no
    record and says nothing, which is how a frozen id goes missing, so it raises
    (WP-B.12 review, finding 7).

    A marker with more than one spelling names them all through ``any_of_states``
    (the sun automation: ``autoActive`` is the documented marker, ``autoState`` a
    field-delivery spelling no structure-file version lists — ``LC-A.10-1``); the
    spellings are the library's own constants, and the rule builds when the
    control advertises one of them. A row that needs a scene list (``requires_scene_list``)
    builds nothing when the library's parse of the details finds no scene: the
    same parse the integration's predicate runs.
    """
    if rule.requires_scene_list and not lightscene_scene_lookup(control.get("details", {}))[1]:
        return False
    if rule.any_of_states and not any(control["states"].get(name) for name in rule.any_of_states):
        return False
    state = _state_name(rule.uid)
    if state is None or state in control["states"]:
        return True
    if rule.optional:
        return False
    msg = f"{control['type']} {control['name']!r}: rule {rule.uid} names state {state!r} it does not advertise"
    raise KeyError(msg)


def _applicable(control: dict[str, Any]) -> tuple[Rule, ...]:
    """The rules of one control type whose conditions that control satisfies.

    A family's rows are written once — see ``ENERGY_FAMILIES``.
    """
    family = next((group for group in ENERGY_FAMILIES if control["type"] in group), frozenset({control["type"]}))
    return tuple(rule for rule in RULES if rule.control_type in family and _advertises(rule, control))


#: The only state names ``any_of_states`` may carry: the library's own spellings
#: of the sun-automation marker (``aioloxone.controls.shading``). A rule naming
#: anything else is a typo, and silently skipping it is how a frozen id goes
#: missing — the same rule ``_advertises`` enforces for ``{state:…}`` templates.
_KNOWN_ANY_OF_STATES: Final = frozenset({AUTO_ACTIVE_STATE, AUTO_STATE_FALLBACK})


def _require_known_conditions(rules: Iterable[Rule]) -> None:
    """Refuse any ``any_of_states`` spelling the library does not own; runs at import."""
    for rule in rules:
        if unknown := set(rule.any_of_states) - _KNOWN_ANY_OF_STATES:
            msg = f"rule {rule.uid} names {sorted(unknown)}, which is no library marker spelling"
            raise ValueError(msg)


_require_known_conditions(RULES)


def build(document: dict[str, Any]) -> list[dict[str, Any]]:
    """Every frozen record the parity house must produce, sorted by (domain, unique id)."""
    records: list[dict[str, Any]] = []
    hub = document["msInfo"]["msName"]
    for control in document["controls"].values():
        room = document["rooms"].get(control.get("room", ""), {}).get("name")
        for rule in _applicable(control):
            contacts = [window["uuid"] for window in control.get("details", {}).get("windows", [])] or [""]
            for contact in contacts if "{contact}" in rule.uid else [""]:
                device, area = control["name"], room
                if contact:  # a contact's own device: named after it, no room of its own
                    device = next(w["name"] for w in control["details"]["windows"] if w["uuid"] == contact)
                    area = None
                uid = _fill(rule.uid, control, contact)
                records.append(
                    _record(
                        rule.domain,
                        uid,
                        device,
                        rule.name,
                        control["type"],
                        rule.source,
                        area=area,
                        enabled=rule.enabled,
                    )
                )
        records += _nested_trackers(control, room)
        records += _smoke_causes(control, room)
        if control["type"] == "LightControllerV2":
            for circuit in control.get("subControls", {}).values():
                name = _strip(circuit["name"], control["name"])
                records.append(
                    _record(
                        "light",
                        circuit["uuidAction"],
                        control["name"],
                        name,
                        control["type"],
                        CIRCUIT_SOURCE,
                        area=room,
                    )
                )
            for mood in json.loads(_mood_list(control)):
                uid = f"{control['uuidAction']}-{mood['id']}"
                records.append(
                    _record("scene", uid, control["name"], mood["name"], control["type"], MOOD_SOURCE, area=room)
                )
    notifications = document["globalStates"].get("notifications")
    if notifications is not None:
        records.append(
            _record(
                "sensor", notifications, hub, "Notification", "Miniserver", "sensor.md §8; storage-layout.md §3 note"
            )
        )
        # the hub event on the same stream: id is serial-bearing, only the state uuid says it exists (§3)
        records.append(
            _record(
                "event",
                f"{SERIAL}-loxone_notifications",
                hub,
                "Notifications",
                "Miniserver",
                "event.md §1, §5; storage-layout.md §3 <serial>-loxone_notifications (new id)",
            )
        )
    records += [
        _record("sensor", block["uuidAction"], hub, "System status", "Miniserver", MESSAGE_CENTER_SOURCE)
        for block in (document.get("messageCenter") or {}).values()
    ]
    for domain, uid, name, source, enabled in HUB_RULES:
        records.append(_record(domain, uid, hub, name, "Miniserver", source, enabled=enabled))
    return sorted(records, key=lambda record: (record["domain"], record["unique_id"]))


def _nested_trackers(control: dict[str, Any], room: str | None) -> list[dict[str, Any]]:
    """A tracker sub-control (``sensor.md`` §4): its own id, on the parent's device, its name stripped."""
    return [
        _record(
            "sensor",
            nested["uuidAction"],
            control["name"],
            _strip(nested["name"], control["name"]),
            control["type"],
            NESTED_TRACKER_SOURCE,
            area=room,
        )
        for nested in control.get("subControls", {}).values()
        if nested.get("type") == "Tracker"
    ]


def _smoke_causes(control: dict[str, Any], room: str | None) -> list[dict[str, Any]]:
    """One record per cause the detector's ``details.availableAlarms`` reports (``binary_sensor.md`` §3).

    ``<name>`` is the library's cause name verbatim and the sensor is off by
    default — both are frozen here, not left to the platform file.
    """
    return [
        _record(
            "binary_sensor",
            f"{control['uuidAction']}-cause_{cause.value}",
            control["name"],
            CAUSE_LABELS[cause],
            control["type"],
            CAUSE_SOURCE,
            area=room,
            enabled=False,
        )
        for cause in smoke_causes(control.get("details", {}).get("availableAlarms"))
    ]


def _mood_list(control: dict[str, Any]) -> str:
    """The parity house's mood list for a controller (the fake serves the same text)."""
    return MOOD_LIST if "moodList" in control["states"] else "[]"


def render() -> str:
    """The snapshot file's exact text."""
    document = {
        "version": 1,
        "entity_id_note": (
            "entity_id is a fresh-install oracle (Home Assistant 2026.11 composes area + device + entity name), "
            "not a spec-frozen value; a taken-over entity keeps its legacy registry id (C.7, LC-I.F7-2). "
            "unique_id and domain are the frozen identity (storage-layout.md §3)."
        ),
        "records": build(parity_house()),
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    """Write the snapshot, or with ``--check`` report whether it is stale."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 when the committed snapshot differs")
    args = parser.parse_args()
    text = render()
    if args.check:
        if SNAPSHOT.read_text(encoding="utf-8") != text:
            print(f"{SNAPSHOT.relative_to(REPO_ROOT)} is stale; run scripts/gen_entity_names.py")
            return 1
        print("entity_names.json is up to date")
        return 0
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(text, encoding="utf-8")
    print(f"wrote {SNAPSHOT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
