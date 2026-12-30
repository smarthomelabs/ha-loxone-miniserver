"""The automation and script scanner and the ``takeover_review`` issue (WP-C.5).

Three layers, matching :mod:`custom_components.loxone_miniserver.compat.takeover.scanner`:
the pure :func:`scan_config` walk over one loaded ``raw_config`` (a table of
every pattern of ``services-and-events.md`` §1/§2/§5 plus every false-positive
guard), :func:`async_scan` over a booted install (automations and scripts set
up from real YAML in the config dir through core's own include handling, a
blueprint instance, one automation that fails validation, the customised YAML
platform sensor), and the review issue (rendering, the reload trigger, the fix
flow). Several tests assert the scan writes nothing: the YAML files it reads
keep their bytes and mtimes (hard rule: the scan is read-only).
"""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import json
from typing import TYPE_CHECKING, Any, cast

import pytest
from aioloxone.testing import MiniserverHarness
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_COLLISIONS,
    TAKEOVER_KEY_DROPPED_GROUPS,
    TAKEOVER_KEY_DROPPED_OPTIONS,
    TAKEOVER_KEY_NOT_CONTINUED,
    TAKEOVER_KEY_NOT_MOVED,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_KEY_REVIEW_CLOSED,
    TAKEOVER_PHASE_DONE,
    adopt,
)
from custom_components.loxone_miniserver.compat.takeover import scanner as sc
from custom_components.loxone_miniserver.compat.takeover.gate import takeover_review_open
from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN
from custom_components.loxone_miniserver.compat.takeover.scanner import (
    MAX_LISTED_FINDINGS,
    SCRIPT_RESCAN_DEBOUNCE_SECONDS,
    Finding,
    FindingKind,
    FindingSource,
    _render_findings,
    _source_file,
    async_count_findings,
    async_scan,
    async_schedule_review,
    scan_config,
)
from custom_components.loxone_miniserver.const import DOMAIN
from freezegun import freeze_time
from freezegun.api import FrozenDateTimeFactory
from homeassistant import config as conf_util
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import CoreState, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.translation import async_get_translations
from homeassistant.setup import async_setup_component
from pytest_homeassistant.components.repairs import process_repair_fix_flow, start_repair_fix_flow
from tests.takeover.customise import UUID_DIMMER1, YAML_ENTITY_ID
from tests.takeover.review_helpers import review_details
from tests.takeover.test_adopt import (  # noqa: F401 - the fake-config override is a fixture this file needs
    V5_NOT_CONTINUED,
    _confirm_takeover,
    _load,
    _takeover_data,
    loxone_fake_config,
)
from tests.takeover.test_steps import flush_registry_cleanup

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterator

    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry

pytestmark = pytest.mark.parametrize("load_registries", [False])

#: A state uuid of the Loxone kind (the dashed token rule of ``stale.leading_uuid``),
#: and one that merely starts with such a token (a prefix match is not enough).
#: Both are the nil-shaped synthetic id of every test, never a real one.
STATE_UUID = "00000000-0000-4000-8000-00000000c05d"
NOT_A_STATE_UUID = "00000000-0000-4000-8000-00000000c05d_extra"

#: Any ``select.*`` id passes the pure walk; :func:`async_scan` then demands a
#: taken-over select of this integration (the registry check).
SUN_SELECT = "select.living_room_sun_automation"


# --------------------------------------------------------------- the pure walk


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        pytest.param(
            {"actions": [{"service": "loxone.updatetoversion10"}]},
            [("service", "loxone.updatetoversion10")],
            id="service-old-key",
        ),
        pytest.param(
            {"actions": [{"action": "loxone.miniserver_message", "data": {"message": "hi"}}]},
            [("service", "loxone.miniserver_message")],
            id="service-new-key",
        ),
        pytest.param(
            {"actions": [{"service": "loxone.{{ which }}"}]},
            [("service", "loxone.{{ which }}")],
            id="service-templated-name",
        ),
        pytest.param(
            {
                "triggers": [
                    {"trigger": "event", "event_type": "loxone_event"},
                    {"trigger": "event", "event_type": "loxone_nfc_auth"},
                    {"trigger": "event", "event_type": "loxone_send"},
                    {"trigger": "event", "event_type": "loxone_send_secured"},
                    {"trigger": "event", "event_type": "someone_elses_event"},
                ]
            },
            [
                ("event_trigger", "loxone_event"),
                ("event_trigger", "loxone_nfc_auth"),
                ("event_trigger", "loxone_send"),
                ("event_trigger", "loxone_send_secured"),
            ],
            id="all-four-legacy-event-types",
        ),
        pytest.param(
            {"triggers": [{"trigger": "event", "event_type": ["loxone_event", "someone_elses_event"]}]},
            [("event_trigger", "loxone_event")],
            id="event-type-list-form-the-event-trigger-schema-takes-a-list-too",
        ),
        pytest.param(
            {"actions": [{"service": "event.fire", "data": {"event": "loxone_send", "event_data": {}}}]},
            [("event_fire", "loxone_send")],
            id="firing-an-inbound-command-event",
        ),
        pytest.param(
            {
                "actions": [
                    {"service": "myloxone.do_it"},
                    {"service": "notifies.loxone.too"},
                    {"action": "loxone_miniserver.send_command", "data": {"command": "j:rooms"}},
                ]
            },
            [("service", "notifies.loxone.too")],
            id="the-prefix-must-start-a-word-only-loxone-dots",
        ),
        pytest.param(
            {"triggers": [{"trigger": "device", "domain": "loxone", "device_id": "abc"}]},
            [("device_automation", "loxone")],
            id="device-automation-on-the-legacy-domain",
        ),
        pytest.param(
            {
                "actions": [
                    {"action": "logbook.log", "data": {"name": "done", "domain": "loxone", "message": "hi"}},
                    {"conditions": [{"condition": "template", "value": "{{ 'the domain is loxone today' }}"}]},
                ]
            },
            [],
            id="a-domain-key-that-is-not-a-device-node-is-no-device-automation",
        ),
        pytest.param(
            {
                "actions": [
                    {
                        "service": "notify.mobile",
                        "data": {
                            "message": "{{ integration_entities('loxone') | count }} old friends",
                            "other": "{{ state_attr('light.x', 'platform') == 'loxone' }}",
                        },
                    },
                    {"conditions": "{{ is_state_attr('light.x', 'platform', 'loxone') }}"},
                ]
            },
            [
                ("template", "integration_entities('loxone')"),
                # the platform-attribute read names the legacy domain itself; the
                # sentence around it is a catalog string (T.2d)
                ("template", LEGACY_DOMAIN),
                ("template", LEGACY_DOMAIN),
            ],
            id="template-reads-of-the-old-interface",
        ),
        pytest.param(
            {"actions": [{"service": "homeassistant.turn_on", "target": {"entity_id": "group.loxone_home"}}]},
            [("group", "group.loxone_home")],
            id="auto-group-reference-decision-D8",
        ),
        pytest.param(
            {
                "actions": [
                    {
                        "service": "notify.mobile",
                        "data": {"message": "{{ states('group.loxone_alpha') }} + {{ states('group.loxone_beta') }}"},
                    }
                ]
            },
            [("group", "group.loxone_alpha"), ("group", "group.loxone_beta")],
            id="two-groups-in-one-template-are-two-findings",
        ),
        pytest.param(
            {
                "actions": [
                    {
                        "choose": [
                            {
                                "conditions": [{"condition": "template", "value": "{{ states('group.loxone_a') }}"}],
                                "sequence": [
                                    {
                                        "if": {
                                            "conditions": "{{ is_state('binary_sensor.x', 'on') }}",
                                            "then": [{"parallel": [{"service": "loxone.miniserver_message"}]}],
                                        }
                                    },
                                    {"repeat": {"count": 2, "sequence": [{"service": "loxone.updatetoversion10"}]}},
                                ],
                            }
                        ]
                    }
                ]
            },
            [
                ("group", "group.loxone_a"),
                ("service", "loxone.miniserver_message"),
                ("service", "loxone.updatetoversion10"),
            ],
            id="nested-under-choose-if-parallel-repeat",
        ),
        pytest.param(
            {
                "actions": [
                    {"action": "select.select_option", "target": {"entity_id": SUN_SELECT}, "data": {"option": "Off"}}
                ]
            },
            [("select_option", SUN_SELECT)],
            id="select-option-old-value",
        ),
        pytest.param(
            {"triggers": [{"trigger": "state", "entity_id": SUN_SELECT, "to": ["Auto", "Shade"]}]},
            [
                ("select_option", SUN_SELECT),
                ("select_option", SUN_SELECT),
            ],
            id="stored-literals-in-a-state-trigger",
        ),
        pytest.param(
            {
                "actions": [
                    {"action": "loxone_miniserver.send_command", "data": {"command": "j:rooms"}},
                    {
                        "service": "notify.mobile",
                        "data": {"message": "the loxone is fine; sensor.loxone_value and group.loxonehelper too"},
                    },
                ]
            },
            [],
            id="new-domain-services-and-prose-never-match",
        ),
        pytest.param(
            {
                "actions": [
                    {
                        "action": "select.select_option",
                        "target": {"entity_id": SUN_SELECT},
                        "data": {"option": "off"},
                    }
                ]
            },
            [],
            id="the-new-option-value-is-not-a-finding",
        ),
        pytest.param(
            {
                "actions": [
                    {
                        "action": "select.select_option",
                        "target": {"entity_id": "light.sun_light"},
                        "data": {"option": "Off"},
                    }
                ]
            },
            [],
            id="option-literal-on-a-non-select-target",
        ),
    ],
)
def test_scan_config_finds_exactly_the_expected_patterns(
    config: dict[str, Any], expected: list[tuple[str, str]]
) -> None:
    """The walk returns one finding per expected row and nothing else - the table is the contract."""
    findings = scan_config(config)
    got = [(finding.kind.value, finding.detail) for finding in findings]
    assert len(got) == len(expected), f"{got} != {expected}"
    for (kind, needle), found in zip(expected, got, strict=True):
        assert found[0] == kind, f"{found} != {(kind, needle)}"
        assert needle in found[1], f"{found} != {(kind, needle)}"
    # a config finding is install-wide: it belongs to no single entry
    assert all(finding.entry_id == "" for finding in findings)


def test_scan_config_reports_the_path_of_every_finding() -> None:
    """Each finding carries the JSON path of its hit, so the issue can point inside the config."""
    findings = scan_config({"actions": [{"service": "loxone.reload"}]})
    assert [f.path for f in findings] == ["$.actions[0].service"]


@pytest.mark.parametrize(
    ("reads", "expected_keys"),
    [
        pytest.param(["trigger.event.data['button']"], ["button"], id="bracket-read"),
        pytest.param(["trigger.event.data.get('mode')"], ["mode"], id="get-read"),
        pytest.param(["trigger.event.data.button"], ["button"], id="dot-read-the-common-jinja-spelling"),
        pytest.param(
            [f"trigger.event.data['{STATE_UUID}']", "trigger.event.data['entry_id']"],
            [],
            id="documented-keys-are-not-findings",
        ),
        pytest.param(
            [f"trigger.event.data['{NOT_A_STATE_UUID}']"], [NOT_A_STATE_UUID], id="uuid-prefixed-but-not-a-uuid"
        ),
        pytest.param(
            ["trigger.data['button']", "trigger.data.button"],
            [],
            id="trigger-data-is-not-an-event-trigger-variable-core-event-py-251-has-no-data-key",
        ),
        pytest.param(
            ["trigger.event.data.items()", "trigger.event.data.keys()", "trigger.event.data.__str__()"],
            [],
            id="dict-methods-and-dunders-are-not-data-keys-review-r2-l7",
        ),
    ],
)
def test_data_key_rule_only_for_loxone_event_triggers(reads: list[str], expected_keys: list[str]) -> None:
    """An ``loxone_event`` trigger reading a key outside §2 gets a finding; the §2 keys do not (``LC-I.F7-3`` open)."""
    config = {
        "triggers": [{"trigger": "event", "event_type": "loxone_event"}],
        "actions": [{"conditions": "{{ " + " and ".join(reads) + " }}"}],
    }
    keys = sorted(f.detail for f in scan_config(config) if f.kind is FindingKind.DATA_KEY)
    assert keys == sorted(expected_keys)


def test_data_key_rule_needs_a_loxone_event_trigger() -> None:
    """The same read under a foreign event trigger is nobody's business: no legacy trigger, no judgement."""
    config = {
        "triggers": [{"trigger": "event", "event_type": "someone_elses_event"}],
        "actions": [{"conditions": "{{ trigger.event.data['button'] }}"}],
    }
    assert [f for f in scan_config(config) if f.kind is FindingKind.DATA_KEY] == []


def test_documented_nfc_payload_keys_are_no_findings_under_an_nfc_trigger() -> None:
    """``user`` and friends are the documented ``loxone_nfc_auth`` payload (§2): an automation
    with both legacy triggers reading them is not stranded (review L3)."""
    config = {
        "triggers": [
            {"trigger": "event", "event_type": "loxone_event"},
            {"trigger": "event", "event_type": "loxone_nfc_auth"},
        ],
        "actions": [
            {
                "conditions": "{{ trigger.event.data['user'] or trigger.event.data.name or "
                "trigger.event.data['code_date'] or trigger.event.data.get('uuid') }}"
            }
        ],
    }
    assert [f for f in scan_config(config) if f.kind is FindingKind.DATA_KEY] == []
    # the rule itself survives: a key outside both payload tables is still a finding
    config["actions"][0]["conditions"] = "{{ trigger.event.data['reader_mode'] }}"
    assert [f.detail for f in scan_config(config) if f.kind is FindingKind.DATA_KEY] == ["reader_mode"]


def test_refresh_token_call_records_its_field_names() -> None:
    """``loxone.refresh_token`` becomes a no-op alias; §1 says the scanner records what real calls pass.

    Only the field *names* ride into the finding: a value could carry a session
    token and never leaves the config (hard rule 2). The names travel as the
    values of a catalog key, not as an English sentence, so the line reads in
    the owner's language (T.2d).
    """
    (finding,) = scan_config({"actions": [{"service": "loxone.refresh_token", "data": {"session": "never-logged"}}]})
    assert finding.detail == "loxone.refresh_token"
    assert finding.detail_text == ("detail_service_fields", {"service": "loxone.refresh_token", "fields": "session"})
    assert "never-logged" not in repr(finding)  # the value never enters a finding
    (bare,) = scan_config({"actions": [{"service": "loxone.refresh_token"}]})
    assert bare.detail == "loxone.refresh_token"
    assert bare.detail_text == ("detail_service_no_fields", {"service": "loxone.refresh_token"})


def test_every_finding_whose_line_needs_words_carries_its_key_and_values() -> None:
    """The prose producers hand the renderer a catalog key and values, never English (T.2d).

    ``detail`` stays the neutral token the registry checks and the advice key
    read; the wording around it is filled in by ``_detail`` from ``common``.
    A producer that starts writing a sentence again fails here.
    """
    option_call = {"action": "select.select_option", "target": {"entity_id": SUN_SELECT}, "data": {"option": "Off"}}
    state_trigger = {"trigger": "state", "entity_id": SUN_SELECT, "to": "Shade"}
    platform_read = {"condition": "template", "value": "{{ state_attr('light.x', 'platform') }}"}
    option: dict[str, Any] = {"actions": [option_call]}
    state: dict[str, Any] = {"triggers": [state_trigger]}
    platform_attribute: dict[str, Any] = {"conditions": [platform_read]}
    cases = [
        (option, ("detail_select_option", {"entity_id": SUN_SELECT, "old": "Off", "new": "off"})),
        (state, ("detail_select_state", {"entity_id": SUN_SELECT, "old": "Shade", "new": "shade"})),
        (platform_attribute, ("detail_platform_attribute", {"legacy_domain": LEGACY_DOMAIN})),
    ]
    for config, expected in cases:
        (finding,) = scan_config(config)
        assert finding.detail_text == expected, config
        assert finding.detail_text[0] not in finding.detail  # the key is not prose in the token
    # a finding with nothing to say around its token carries no wording at all
    (plain,) = scan_config({"actions": [{"service": "loxone.reload"}]})
    assert plain.detail_text is None


def test_render_groups_names_and_caps_the_issue_body() -> None:
    """The body groups by kind, names every finding on its own line, and caps the list."""
    prefix = f"component.{DOMAIN}.common"
    catalog = {
        f"{prefix}.takeover_review_kind_service": "Old calls",
        f"{prefix}.takeover_review_advice_service": "replace them",
        f"{prefix}.takeover_review_services_loxone_s0": "use the new action",
        f"{prefix}.takeover_review_more": "and {count} more",
    }
    findings = [
        Finding(FindingKind.SERVICE, FindingSource.AUTOMATION, f"a{i}", f"A{i}", "$.x", f"loxone.s{i}", None)
        for i in range(MAX_LISTED_FINDINGS + 10)
    ]
    rendered = _render_findings(findings, catalog)
    assert rendered.count("\n- ") == MAX_LISTED_FINDINGS  # one header line, then exactly the cap of items
    assert "**Old calls (60)**" in rendered  # the group count is the true one, not the listed one
    assert "and 10 more" in rendered
    assert "use the new action" in rendered  # per-service advice renders for the known service


def test_owner_aliases_are_escaped_before_the_markdown_line() -> None:
    """An alias is owner text: brackets, stars and backticks may not break the link (review L6)."""
    prefix = f"component.{DOMAIN}.common"
    catalog = {
        f"{prefix}.takeover_review_kind_service": "Old calls",
        f"{prefix}.takeover_review_advice_service": "fix them",
        f"{prefix}.takeover_review_services_loxone_x": "use the new action",
    }
    linked = Finding(
        FindingKind.SERVICE,
        FindingSource.AUTOMATION,
        "id-1",
        "Alarm ] [ * `hot`",
        "$.a",
        "loxone.x",
        "/config/automation/edit/id-1",
    )
    unlinked = Finding(FindingKind.SERVICE, FindingSource.AUTOMATION, "", "Loud ] * one", "$.a", "loxone.x", None)
    rendered = _render_findings([linked, unlinked], catalog)
    assert r"[Alarm \] \[ \* \`hot\`](/config/automation/edit/id-1)" in rendered
    assert r"**Loud \] \* one**" in rendered


# ----------------------------------------------------------- a booted install

#: The YAML automation used by the reload test: one service, one group, one
#: data-key and one legacy event trigger, with an ``id`` so its lines link.
AUTOMATION_YAML = """\
- id: fixed-id-1
  alias: Old Alarm Watcher
  triggers:
    - trigger: event
      event_type: loxone_event
  conditions:
    - condition: template
      value_template: "{{ trigger.event.data['button'] == 1 }}"
  actions:
    - service: loxone.miniserver_message
      data:
        message: alarm
    - service: homeassistant.turn_on
      target:
        entity_id: group.loxone_home
"""

#: Everything the booted-house test scans: the automation above, a blueprint
#: instance (its ``id`` must survive the substitution so its line links too),
#: an automation that fails validation (still scanned through its raw config),
#: an id-less YAML item (named by alias and file instead of a link) and a
#: select call on the taken-over select registered below.
BIG_AUTOMATIONS_YAML = (
    AUTOMATION_YAML
    + """\
- id: bp-instance-1
  alias: Blueprinted
  use_blueprint:
    path: test/legacy_notifier.yaml
    input:
      notify_action:
        service: loxone.miniserver_message
- id: broken-id-1
  alias: Broken But Listed
  triggers:
    - trigger: numeric_state
  actions:
    - service: loxone.reload
- alias: Yaml Without Id
  triggers:
    - trigger: event
      event_type: manual
  actions:
    - service: homeassistant.turn_on
      target:
        entity_id: group.loxone_evening
"""
)

#: A blueprint whose input carries the legacy call.
BLUEPRINT_YAML = """\
blueprint:
  name: Legacy Notifier
  domain: automation
  input:
    notify_action: {}
trigger:
  - platform: event
    event_type: manual
action: !input notify_action
"""

SCRIPT_YAML = """\
legacy_scene:
  alias: Old Scene
  sequence:
    - service: loxone.updatetoversion10
"""

CONFIGURATION_YAML = """\
automation: !include automations.yaml
script: !include scripts.yaml
"""


async def _write_config_dir(tmp_path: Any, automations: str) -> None:
    """Write one fixture config dir: the includes file, the YAML files and the blueprint."""
    (tmp_path / "configuration.yaml").write_text(CONFIGURATION_YAML, encoding="utf-8")
    (tmp_path / "automations.yaml").write_text(automations, encoding="utf-8")
    (tmp_path / "scripts.yaml").write_text(SCRIPT_YAML, encoding="utf-8")
    blueprint_dir = tmp_path / "blueprints" / "automation" / "test"
    blueprint_dir.mkdir(parents=True, exist_ok=True)
    (blueprint_dir / "legacy_notifier.yaml").write_text(BLUEPRINT_YAML, encoding="utf-8")


async def _setup_automations_and_scripts(hass: HomeAssistant) -> None:
    """Load the automations and scripts the way core does: through the config dir's includes."""
    conf = await conf_util.async_hass_config_yaml(hass)
    assert await async_setup_component(hass, "automation", conf)
    assert await async_setup_component(hass, "script", conf)
    await hass.async_block_till_done()


def _snapshot_files(tmp_path: Any) -> dict[str, tuple[int, bytes]]:
    """(mtime_ns, bytes) of every YAML the scan reads - the read-only proof."""
    return {
        name: (path.stat().st_mtime_ns, path.read_bytes())
        for name, path in {
            "configuration.yaml": tmp_path / "configuration.yaml",
            "automations.yaml": tmp_path / "automations.yaml",
            "scripts.yaml": tmp_path / "scripts.yaml",
        }.items()
    }


@pytest.fixture
def config_house(hass: HomeAssistant, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The tmp dir as Home Assistant's config dir, patched before anything boots."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    return tmp_path


@pytest.mark.parametrize("legacy_storage", [("legacy_v5", True)], indirect=True)
async def test_scan_lists_every_dependency_of_the_loaded_config(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
) -> None:
    """One booted house, every pattern at once: exact findings, editor links, nothing written.

    The automations and scripts are real components loaded from real YAML
    through core's own ``!include`` handling; one automation deliberately
    fails validation, the blueprint instance must keep its ``id`` through the
    substitution (the card's link promise), the id-less item is named by alias
    and file, and the YAML platform sensor comes from the customised registry.
    """
    await _write_config_dir(config_house, BIG_AUTOMATIONS_YAML)
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _setup_automations_and_scripts(hass)
    await _load(hass, entry)

    before = _snapshot_files(config_house)
    findings = await async_scan(hass)

    # the automation with the id: one line per pattern, all linking to its editor
    assert any(f.kind is FindingKind.SERVICE and f.detail.startswith("loxone.miniserver_message") for f in findings)
    assert any(f.kind is FindingKind.GROUP and f.detail == "group.loxone_home" for f in findings)
    assert any(f.kind is FindingKind.EVENT_TRIGGER and f.detail == "loxone_event" for f in findings)
    assert any(f.kind is FindingKind.DATA_KEY and f.detail == "button" for f in findings)
    assert all(
        f.link == "/config/automation/edit/fixed-id-1"
        for f in findings
        if f.item_id == "fixed-id-1" and f.kind is not FindingKind.DATA_KEY
    )
    # the blueprint instance carries the call through the substitution ...
    bp = [f for f in findings if f.item_id == "bp-instance-1"]
    assert [f.detail for f in bp] == ["loxone.miniserver_message"]
    assert bp[0].link == "/config/automation/edit/bp-instance-1"  # the id survives: the link works
    # ... the automation that failed validation is scanned from its raw config ...
    broken = [e for e in hass.data["automation"].entities if e.entity_id == "automation.broken_but_listed"]
    assert broken
    assert type(broken[0]).__name__ == "UnavailableAutomationEntity"
    assert any(f.item_id == "broken-id-1" and f.detail == "loxone.reload" for f in findings)
    # ... the id-less YAML item has no link and is named by alias and file ...
    idless = [f for f in findings if f.detail == "group.loxone_evening"]
    assert idless
    assert idless[0].link is None
    assert idless[0].alias == "Yaml Without Id"
    # ... the script rides its edit link ...
    script = [f for f in findings if f.source is FindingSource.SCRIPT]
    assert [f.detail for f in script] == ["loxone.updatetoversion10"]
    assert script[0].link == "/config/script/edit/legacy_scene"
    # ... and the customised ``platform: loxone`` YAML sensor is listed
    yaml_record = next(f for f in findings if f.kind is FindingKind.YAML_SENSOR and f.item_id == YAML_ENTITY_ID)
    assert yaml_record.detail == Platform.SENSOR.value  # the domain alone: the sentence is a report text (T.2c)

    assert _snapshot_files(config_house) == before  # read-only: byte for byte, mtime for mtime


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_select_option_finding_needs_a_taken_over_select(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
) -> None:
    """Only the taken-over *sun-automation* select is a finding; a radio's "Off" is the owner's word.

    The card names the pattern for "the Jalousie sun-automation select", a
    ``select.*`` entity "taken over from ``loxone`` whose option/state literal
    is one of the old capitalised values"; B.17 renamed that entity alone (its
    ``sun_automation`` translation key in ``select.py``), so a taken-over radio
    select with an output called ``Off``, and a foreign select, both stay out.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    registry = er.async_get(hass)
    ours = registry.async_get_or_create(
        "select", DOMAIN, "scanner-test-sun", config_entry=entry, translation_key="sun_automation"
    )
    radio = registry.async_get_or_create("select", DOMAIN, "scanner-test-radio", config_entry=entry)
    theirs = registry.async_get_or_create("select", "demo", "scanner-test-sun-foreign")
    (config_house / "configuration.yaml").write_text("automation: !include automations.yaml\n", encoding="utf-8")
    (config_house / "automations.yaml").write_text(
        f"""\
- id: select-id-1
  alias: Sun Mode Set
  triggers:
    - trigger: event
      event_type: manual
  actions:
    - action: select.select_option
      target:
        entity_id:
          - {ours.entity_id}
          - {radio.entity_id}
          - {theirs.entity_id}
      data:
        option: "Off"  # quoted: bare YAML 1.1 Off is the boolean False, which is not a stored option
""",
        encoding="utf-8",
    )
    conf = await conf_util.async_hass_config_yaml(hass)
    assert await async_setup_component(hass, "automation", conf)
    await hass.async_block_till_done()

    findings = await async_scan(hass)
    select_findings = [f for f in findings if f.kind is FindingKind.SELECT_OPTION]
    assert [f.detail for f in select_findings] == [ours.entity_id]
    assert select_findings[0].detail_text == (
        "detail_select_option",
        {"entity_id": ours.entity_id, "old": "Off", "new": "off"},
    )
    assert select_findings[0].link == "/config/automation/edit/select-id-1"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_groups_no_automation_references_are_listed_too(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
) -> None:
    """``services-and-events.md`` §5 names every affected group, referenced or not (review M6, D8).

    The automatic groups live only as states - service-created groups are in
    no registry and survive no restart - so besides the adoption snapshot a
    live ``group.loxone_*`` state is scanned too. A group nobody references
    is still the owner's data the takeover drops; a referenced one is listed
    once, by its automation; the line names an area only under R2-L8's
    unanimous-member rule (here the bare state has none).
    """
    await _write_config_dir(config_house, AUTOMATION_YAML)  # its target is group.loxone_home
    await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    await _setup_automations_and_scripts(hass)
    hass.states.async_set("group.loxone_attic", "on")  # the legacy integration still serves it
    hass.states.async_set("group.loxonehelper", "on")  # not the loxone_ naming: nobody's group
    await hass.async_block_till_done()

    groups = {f.detail: f for f in await async_scan(hass) if f.kind is FindingKind.GROUP}
    assert "group.loxone_attic" in groups
    leftover = groups["group.loxone_attic"]
    assert leftover.source is FindingSource.REGISTRY
    assert leftover.link is None
    translations = await async_get_translations(hass, "en", "common", {DOMAIN})
    assert _source_file(leftover, translations) == "Home Assistant groups"
    assert groups["group.loxone_home"].source is FindingSource.AUTOMATION  # referenced: its own line
    assert "group.loxonehelper" not in groups
    assert sum(f.detail == "group.loxone_home" for f in await async_scan(hass)) == 1


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_dropped_groups_come_from_the_adoption_snapshot_and_submit_clears_them(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
    config_house: Any,
) -> None:
    """Review R2-L5: the group list is snapshotted at adoption - it neither dies with the states nor outlives Submit.

    Service-built groups survive no restart, so reading live states let the
    list appear and vanish by accident: it held the K-17 gate shut for a
    boot and Submit could clear none of it. The adoption now stores group
    and members in ``data.takeover`` (next to the dropped options, M4), the
    review lists from that snapshot once the states are gone, and one Submit
    accepts the notices and closes for good.
    """
    await _write_config_dir(config_house, QUIET_AUTOMATION_YAML)
    await boot(legacy_storage)
    hass.states.async_set("group.loxone_attic", "on", {"entity_id": ["switch.intercom_mute"]})
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)

    snapshot = entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_DROPPED_GROUPS]
    assert snapshot == {"group.loxone_attic": ["switch.intercom_mute"]}
    assert "group.loxone_attic" in await _dropped(hass, entry)

    # the boot that served the group is over: the state dissolves exactly as
    # the restart would, and the review still names the group it dropped.
    hass.states.async_remove("group.loxone_attic")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert "group.loxone_attic" in await _dropped(hass, entry)

    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    assert result["type"] == "form"
    result = await process_repair_fix_flow(client, result["flow_id"], {})  # a dropped group has nothing to fix
    assert result["type"] == "create_entry"
    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    assert key not in ir.async_get(hass).issues  # Submit clears what no fix can
    hass.bus.async_fire("automation_reloaded")
    await hass.async_block_till_done()
    assert key not in ir.async_get(hass).issues  # the accept covers it: no second Submit ever


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_dropped_group_names_the_area_its_members_all_share_and_only_then(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
) -> None:
    """Review R2-L8 (owner decision): a dropped group names an area only when every member device shares it.

    ``services-and-events.md`` §5's one rule - "the Loxone room becomes the
    device's **area**" - is exact only when the members agree: the unanimous
    kitchen group gets *Kitchen* as its replacing area; the group with a
    member that has no area of its own gets none - a guessed room would send
    the owner to the wrong place, which is what ``LC-C.5-1`` was kept open
    for.
    """
    await _write_config_dir(config_house, QUIET_AUTOMATION_YAML)
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    registry = er.async_get(hass)
    areas = ar.async_get(hass)
    kitchen = areas.async_get_area_by_name("Kitchen") or areas.async_create("Kitchen")
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, "group-dev-1")}
    )
    dr.async_get(hass).async_update_device(device.id, area_id=kitchen.id)
    registry.async_get_or_create("light", DOMAIN, "group-m-1", device_id=device.id, suggested_object_id="group_m_1")
    registry.async_get_or_create("light", DOMAIN, "group-m-2", device_id=device.id, suggested_object_id="group_m_2")
    unplaced = registry.async_get_or_create("light", DOMAIN, "group-m-3", suggested_object_id="group_m_3")
    hass.states.async_set("group.loxone_kitchen", "on", {"entity_id": ["light.group_m_1", "light.group_m_2"]})
    hass.states.async_set("group.loxone_mixed", "on", {"entity_id": ["light.group_m_1", unplaced.entity_id]})
    hass.bus.async_fire("automation_reloaded")
    await hass.async_block_till_done()

    dropped = await _dropped(hass, entry)
    assert "group.loxone_kitchen (area: Kitchen)" in dropped
    assert "group.loxone_mixed" in dropped
    assert "group.loxone_mixed (area" not in dropped


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_review_lists_the_findings_as_markdown_and_rebuilds_on_reload(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
) -> None:
    """The body renders translated headers, links and per-service advice, and follows an ``automation reload``."""
    await _write_config_dir(config_house, AUTOMATION_YAML)
    (config_house / "configuration.yaml").write_text("automation: !include automations.yaml\n", encoding="utf-8")
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    conf = await conf_util.async_hass_config_yaml(hass)
    assert await async_setup_component(hass, "automation", conf)
    await hass.async_block_till_done()

    # the form scans when it opens, so it names an automation that loaded
    # after the last rebuild of the issue
    body = await _body(hass, entry)
    assert "**Automations and scripts still calling the old integration (1)**" in body
    assert "[Old Alarm Watcher](/config/automation/edit/fixed-id-1)" in body
    assert "Replace the call with the new action named on the line." in body
    # loxone.miniserver_message has no named replacement in the catalog: the
    # honest general advice, never a raw translation key
    assert "this old service has no new-domain equivalent" in body
    assert "services.loxone_miniserver_message" not in body
    assert "**Triggers on the old loxone events (1)**" in body
    assert "**The old automatic groups (1)**" in body
    assert "Triggers reading event data keys the takeover does not replay (1)" in body

    # fix the automation in its file and reload: the review closes. Its notices are accepted here, so
    # only the finding holds it open, and the registry shows the rebuild before any form scans again.
    _accept_notices(hass, entry)
    assert _review_is_open(hass, entry)
    (config_house / "automations.yaml").write_text(
        """\
- id: fixed-id-1
  alias: Old Alarm Watcher
  triggers:
    - trigger: event
      event_type: manual
  actions:
    - service: loxone_miniserver.send_command
      data:
        command: j:rooms
""",
        encoding="utf-8",
    )
    await hass.services.async_call("automation", "reload", {}, blocking=True)
    await hass.async_block_till_done()
    assert not _review_is_open(hass, entry)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_accepted_review_stays_closed_through_reloads_and_restarts(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
    config_house: Any,
    freezer: FrozenDateTimeFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Submit holds through every reload and a whole restart: script reload included (review H1, R2-L2).

    The accept marker is read by every rebuild, so a debounced
    ``script.reload`` rebuild, an ``automation_reloaded``, a rescan at
    restart and an entry reload do not undo the owner's decision, and the
    K-17 cleanup gate opened by the accept stays open through all of them.
    Only new scan findings (or a late "not continued" line, which clears the
    marker at the writer) reopen the review.
    """
    await _write_config_dir(config_house, QUIET_AUTOMATION_YAML)
    (config_house / "scripts.yaml").write_text(QUIET_SCRIPT_YAML, encoding="utf-8")
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    await _setup_automations_and_scripts(hass)
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    assert result["type"] == "form"
    result = await process_repair_fix_flow(client, result["flow_id"], {})  # Submit
    assert result["type"] == "create_entry"
    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    assert key not in ir.async_get(hass).issues

    # The debounced script rebuild first: a scan that runs a second after a
    # service call is still just a scan and must read the marker (R2-L2).
    await hass.services.async_call("script", "reload", {}, blocking=True)
    freezer.tick(SCRIPT_RESCAN_DEBOUNCE_SECONDS + 1)
    await asyncio.sleep(0.05)  # the debounce is a loop timer (the test above says how to wake it)
    await hass.async_block_till_done()
    assert key not in ir.async_get(hass).issues  # the marker is read: no reopen

    hass.bus.async_fire("automation_reloaded")
    await hass.async_block_till_done()
    assert key not in ir.async_get(hass).issues  # the marker is read: no reopen

    await hass.config_entries.async_reload(entry.entry_id)  # the entry's restart
    await hass.async_block_till_done()
    assert key not in ir.async_get(hass).issues
    assert takeover_review_open(hass, cast("LoxoneConfigEntry", entry)) is False  # the gate stays open

    # A full Home Assistant restart: the entry set up while starting, the
    # scanner waiting for startup to finish and rebuilding the review there
    # - which must still not undo the accept (R2-L2, "Test each of the three").
    scans: list[str] = []
    real_apply = sc._async_apply_review  # noqa: SLF001 - the spy proves when a rebuild runs

    async def spy(*args: Any, **kwargs: Any) -> Any:
        scans.append("scan")
        return await real_apply(*args, **kwargs)

    monkeypatch.setattr(sc, "_async_apply_review", spy)
    hass.set_state(CoreState.starting)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert scans == []  # the scan waits for Home Assistant to finish starting
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert scans  # and rebuilds exactly when it has started
    assert key not in ir.async_get(hass).issues
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_REVIEW_CLOSED] is True  # the marker survived it all

    # ... and a new scan finding reopens the review regardless of the marker
    er.async_get(hass).async_get_or_create("sensor", "loxone", "h1-accepted-but-a-finding-appears")
    hass.bus.async_fire("automation_reloaded")
    await hass.async_block_till_done()
    assert key in ir.async_get(hass).issues


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_late_not_continued_line_rebuilds_the_real_review(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """B.7's late line goes through the scanner: the review stays fixable, with data and the real list.

    C.5 owns ``takeover_review`` once the takeover is done (review H2): the
    late path appends its line to the record and schedules the scanner's own
    rebuild, so ``findings`` never falls back to "unknown" and the Submit
    button - C.5's ``data`` - survives.
    """
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    before = _review(hass, entry)
    assert before.is_fixable
    assert before.data is not None

    adopt.report_late_not_continued(hass, entry, "scene.probe_mood", "mood_gone")
    await hass.async_block_till_done()

    after = _review(hass, entry)
    assert after.is_fixable  # the Submit button survives the late line
    assert after.data == before.data
    placeholders = await review_details(hass, entry)
    assert placeholders["findings"] == "none"  # the real scan, never "unknown"
    late = "scene.probe_mood: mood_gone"
    assert set(placeholders["not_continued"].split(", ")) == V5_NOT_CONTINUED | {late}
    assert late in entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_NOT_CONTINUED]


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_late_not_continued_line_after_submit_reopens_the_review(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
) -> None:
    """The writer's contract behind the owner decision (review Q4): a new line clears the accept.

    This pins :func:`.adopt.report_late_not_continued`'s own rule - the
    accepted notices alone stay accepted (the review stays closed); a **new**
    line changes what was accepted, so the writer clears the marker and the
    scanner reopens the review with the line on it. The decision's **real
    path** - the scene platform driving a late line after Submit through the
    first mood list - is proven end-to-end by
    ``test_adopt_scenes.test_the_first_mood_list_after_a_submit_reports_its_row_and_reopens_the_review``
    (WP-C.5 review R2-H1: this call alone is not what production does).
    """
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    result = await process_repair_fix_flow(client, result["flow_id"], {})  # Submit
    assert result["type"] == "create_entry"
    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    assert key not in ir.async_get(hass).issues

    adopt.report_late_not_continued(hass, entry, "scene.probe_mood", "mood_gone")
    await hass.async_block_till_done()

    assert key in ir.async_get(hass).issues  # reopened with the new line
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_REVIEW_CLOSED] is not True
    late = "scene.probe_mood: mood_gone"
    placeholders = await review_details(hass, entry)
    assert set(placeholders["not_continued"].split(", ")) == V5_NOT_CONTINUED | {late}


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_fix_flow_lists_accepts_and_closes(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
) -> None:
    """No findings but "not continued" notices: the flow lists them, Submit accepts, the issue closes.

    The notices alone hold the review open (the owner has to read them); the
    accept marker rides in ``data.takeover`` so the next scan keeps it closed,
    and a scan finding would reopen the issue regardless of the marker.
    """
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    review = _review(hass, entry)
    assert review.is_fixable
    placeholders = await review_details(hass, entry)
    assert placeholders["findings"] == "none"
    assert set(placeholders["not_continued"].split(", ")) == set(V5_NOT_CONTINUED)

    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    assert result["type"] == "form"  # the notices are not accepted yet: the flow shows them
    flow_id = result["flow_id"]

    result = await process_repair_fix_flow(client, flow_id, {})  # Submit
    assert result["type"] == "create_entry"
    assert (DOMAIN, f"takeover_review_{entry.entry_id}") not in ir.async_get(hass).issues
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_REVIEW_CLOSED] is True


@pytest.fixture
def freezer() -> Iterator[FrozenDateTimeFactory]:
    """Freeze the wall clock with ``tick=True`` (``tests/platforms`` pattern).

    The script-reload debounce is a loop timer, not a datetime listener, so
    ``async_fire_time_changed`` cannot reach it; freezegun owns the clock and
    ``tick=True`` keeps monotonic moving (the event loop captures it when it
    is created after this fixture).
    """
    with freeze_time(tick=True) as frozen_clock:
        yield cast("FrozenDateTimeFactory", frozen_clock)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_script_reload_rebuilds_the_review(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Home Assistant 2026.11 fires no ``script_reloaded``, so the ``script.reload`` call is the signal.

    Owner decision (review M1): listen for the ``call_service`` bus event
    filtered to ``script.reload`` — ``core:homeassistant/core.py`` fires that
    event inside ``async_call`` (line 3010), while the script component's
    ``_reload_service`` (``core:homeassistant/components/script/services.py:24``)
    fires nothing of its own (``automation/services.py:59`` is the only
    ``*_reloaded``). The rebuild is debounced a second after the call, because
    core fires ``call_service`` **before** the handler runs, so the scan reads
    the reloaded scripts; an edit and a reload are all the owner does.
    """
    await _write_config_dir(
        config_house,
        "- id: quiet-id-1\n  alias: Quiet Watcher\n  triggers:\n    - trigger: event\n"
        "      event_type: manual\n  actions: []\n",
    )
    (config_house / "scripts.yaml").write_text(
        "quiet_scene:\n  alias: Quiet Scene\n  sequence:\n    - service: scene.turn_on\n"
        "      target:\n        entity_id: scene.gone\n",
        encoding="utf-8",
    )
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    await _setup_automations_and_scripts(hass)
    _accept_notices(hass, entry)
    await hass.services.async_call("automation", "reload", {}, blocking=True)
    await hass.async_block_till_done()
    assert not _review_is_open(hass, entry)

    (config_house / "scripts.yaml").write_text(SCRIPT_YAML, encoding="utf-8")
    await hass.services.async_call("script", "reload", {}, blocking=True)
    # The debounce is a loop timer (``helpers/event.py:1458``): freezegun moves
    # the loop clock, one selector pass delivers it.
    freezer.tick(SCRIPT_RESCAN_DEBOUNCE_SECONDS + 1)
    await asyncio.sleep(0.05)
    await hass.async_block_till_done()

    assert _review_is_open(hass, entry)  # by the reload: the form below scans by itself
    body = await _body(hass, entry)
    assert "loxone.updatetoversion10" in body  # the edited script is on the list now
    assert "[Old Scene](/config/script/edit/legacy_scene)" in body


#: A quiet automation and script: nothing for the review until a test edits them.
QUIET_AUTOMATION_YAML = (
    "- id: quiet-id-1\n  alias: Quiet Watcher\n  triggers:\n    - trigger: event\n"
    "      event_type: manual\n  actions: []\n"
)
QUIET_SCRIPT_YAML = "quiet_scene:\n  alias: Quiet Scene\n  sequence: []\n"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_only_script_reload_calls_schedule_a_rescan_and_one_debounce_serves_a_burst(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
    freezer: FrozenDateTimeFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What the ``call_service`` listener costs and what it folds: the M1 mechanism pinned (review R2-L1).

    Core runs the event filter on the raw data dict **before** building the
    ``Event`` (``core:homeassistant/core.py:1724``), so the filter's two dict
    lookups are all an unrelated call ever pays: 200 of them and a
    ``script.turn_on`` schedule no rescan at all. Three ``script.reload``
    calls are one rebuild, because the pending timer is restarted rather than
    added to, and an unload cancels the pending timer - no rescan ever
    outlives the entry. Both halves survive every mutation the review round 2
    tried, which is what this test is for.
    """
    await _write_config_dir(config_house, QUIET_AUTOMATION_YAML)
    (config_house / "scripts.yaml").write_text(QUIET_SCRIPT_YAML, encoding="utf-8")
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    await _setup_automations_and_scripts(hass)
    _accept_notices(hass, entry)
    await hass.services.async_call("automation", "reload", {}, blocking=True)
    await hass.async_block_till_done()
    assert not _review_is_open(hass, entry)

    scheduled: list[str] = []
    real_schedule = sc.async_schedule_review

    def spy(hass_: HomeAssistant, entry_: LoxoneConfigEntry) -> None:
        scheduled.append(entry_.entry_id)
        real_schedule(hass_, entry_)

    monkeypatch.setattr(sc, "async_schedule_review", spy)

    async def _tick() -> None:
        freezer.tick(SCRIPT_RESCAN_DEBOUNCE_SECONDS + 1)
        await asyncio.sleep(0.05)  # the debounce is a loop timer (the test above says how to wake it)
        await hass.async_block_till_done()

    hass.services.async_register("probe", "noop", lambda _call: None)
    for _ in range(200):
        await hass.services.async_call("probe", "noop", {}, blocking=True)
    await hass.services.async_call("script", "turn_on", {"entity_id": "script.quiet_scene"}, blocking=True)
    await _tick()
    assert scheduled == []  # neither another domain nor another script service passes the filter

    (config_house / "scripts.yaml").write_text(SCRIPT_YAML, encoding="utf-8")
    for _ in range(3):
        await hass.services.async_call("script", "reload", {}, blocking=True)
    assert scheduled == []  # nothing before the debounce: core fires call_service before the handler
    await _tick()
    assert scheduled == [entry.entry_id]  # and a burst of three reloads is still exactly one rebuild
    assert _review_is_open(hass, entry)  # the rebuild ran, before the form below scans by itself
    assert "loxone.updatetoversion10" in await _body(hass, entry)  # the rebuild saw the reloaded scripts

    await hass.services.async_call("script", "reload", {}, blocking=True)
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await _tick()
    assert scheduled == [entry.entry_id]  # the unload cancelled the pending timer


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_dropped_options_are_read_from_the_record_once_the_legacy_entry_is_gone(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The dropped-options text lives in the takeover record, written at adoption (review M4).

    Core restores a non-persistent issue after a restart without its content
    (``helpers/issue_registry.py``), and ``takeover_finish`` removes the legacy entry, so after both there is
    nothing left to recompute from. Adoption therefore stores the text it
    computed once into ``data.takeover`` and every rebuild reads it back
    (the same pattern WP-B.7 review r5 used for the late lines).
    """
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    hass.config_entries.async_update_entry(legacy, options={"generate_groups": True})
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)

    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    fresh = ir.async_get(hass).issues[key]
    assert (await review_details(hass, entry))["dropped_options"] == "generate_groups"

    # What takeover_finish and a restart together do to this issue.
    await hass.config_entries.async_remove("legacy-v5")
    ir.async_get(hass).issues[key] = dataclasses.replace(fresh, active=False, data=None)
    async_schedule_review(hass, cast("LoxoneConfigEntry", entry))
    await hass.async_block_till_done()

    assert ir.async_get(hass).issues[key].active  # rebuilt, before the form below does the same
    assert (await review_details(hass, entry))["dropped_options"] == "generate_groups"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_empty_review_list_reads_none_in_the_owners_language_also_from_an_old_record(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every empty review list shows ``common.takeover_review_none`` in the owner's language.

    New takeover records store an empty dropped-options text (language-
    independent); a record from an earlier release holds the English literal
    ``"none"``. Both render as the Dutch "geen" here, and the old record is
    read, never rewritten.

    The adoption's own write is observed through the real flow (T.2c item 1):
    the setup runs the adoption, the issue registry fires its own event on the
    create, and the callback keeps the issue as it is at that moment - before
    the scanner rebuilds it. It names nothing (NEW-6): the lists are in the
    form alone.
    """
    monkeypatch.setattr(hass.config, "language", "nl")
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    created: list[ir.IssueEntry] = []

    @callback
    def _capture(event: Event[Any]) -> None:
        """Keep the review as it is the moment it is created."""
        if event.data["action"] != "create" or event.data["issue_id"] != key[1]:
            return
        created.append(ir.async_get(hass).issues[key])

    hass.bus.async_listen(ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, _capture)
    await _load(hass, entry)  # the adoption runs inside this call

    assert len(created) == 1
    assert created[0].is_fixable
    assert created[0].translation_placeholders is None

    record = entry.data[TAKEOVER_DATA_KEY]
    assert record[TAKEOVER_KEY_DROPPED_OPTIONS] == ""  # v5 stores no dropped key: nothing language-bound is stored
    fresh = ir.async_get(hass).issues[key]
    placeholders = await review_details(hass, entry)
    for name in ("findings", "dropped_options", "dropped_groups", "not_moved"):
        assert placeholders[name] == "geen", name
    assert V5_NOT_CONTINUED  # the one list that is not empty
    assert set(placeholders["not_continued"].split(", ")) == V5_NOT_CONTINUED

    # An earlier release stored the English literal; then the legacy entry
    # goes (takeover_finish) and a restart drops the issue's content.
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, TAKEOVER_DATA_KEY: {**record, TAKEOVER_KEY_DROPPED_OPTIONS: "none"}}
    )
    await hass.config_entries.async_remove("legacy-v5")
    ir.async_get(hass).issues[key] = dataclasses.replace(fresh, active=False, data=None)
    async_schedule_review(hass, cast("LoxoneConfigEntry", entry))
    await hass.async_block_till_done()

    rebuilt = await review_details(hass, entry)
    for name in ("findings", "dropped_options", "dropped_groups", "not_moved"):
        assert rebuilt[name] == "geen", name  # read from the old record
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_DROPPED_OPTIONS] == "none"  # user data left as it was


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_confirm_dry_run_counts_only_automation_and_script_references(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The dry run answers what this takeover strands in configs - not other entries' notices (review L5).

    ``async_count_findings`` fed the whole ``async_scan`` into the count, and
    the scan names every taken-over entry's "not continued" records and
    registry leftovers. The confirm card asks how many *automations and
    scripts* still call the old integration; only AUTOMATION- and
    SCRIPT-source findings answer that. (A select can never count here
    either: nothing is taken over yet at confirm time.)
    """
    await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    # the fixture house: one "not continued" record, no YAML leftovers, no automations
    assert V5_NOT_CONTINUED  # the scan names it; the dry-run count must not
    assert await async_count_findings(hass) == 0


def _review(hass: HomeAssistant, entry: ConfigEntry) -> ir.IssueEntry:
    """The live review issue of *entry*."""
    return ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]


def _review_is_open(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Whether the review stands in the registry; opening its form would rebuild it first."""
    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"takeover_review_{entry.entry_id}")
    return issue is not None and issue.active


def _accept_notices(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Accept the "not continued" notices as Submit does: from here on a finding alone holds the review open."""
    record = {**entry.data[TAKEOVER_DATA_KEY], TAKEOVER_KEY_REVIEW_CLOSED: True}
    hass.config_entries.async_update_entry(entry, data={**entry.data, TAKEOVER_DATA_KEY: record})


async def _body(hass: HomeAssistant, entry: ConfigEntry) -> str:
    """The rendered findings list of *entry*'s review issue."""
    placeholders = await review_details(hass, entry)
    return str(placeholders["findings"])


async def _dropped(hass: HomeAssistant, entry: ConfigEntry) -> str:
    """The dropped-groups text of *entry*'s review issue (the snapshot the review lists from)."""
    placeholders = await review_details(hass, entry)
    return str(placeholders["dropped_groups"])


async def _takeover_of(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> ConfigEntry:
    """Boot with the fixture storage and run the real takeover to ``done`` (``test_adopt`` helpers)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    return entry


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_refusals_leave_the_review_when_the_owner_removes_the_legacy_entry(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
) -> None:
    """M5: the review closes over refusals that died with the legacy entry (probe P11).

    The review text tells the owner that removing the old entry removes the
    refused records - it does, core deletes what is still linked - yet the
    stored ``not_moved`` list kept naming them: the review stayed open,
    Submit could not close it (it accepts only over an empty refusal list)
    and the K-17 cleanup gate stayed shut for good. The review now rebuilds
    its refusal lines from the registries: after the removal and a reload the
    lines are gone, Submit closes, and the gate opens again.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    dr.async_get(hass).async_get_or_create_child(
        config_entry_id="legacy-v5",
        parent_device_id="dev-dimmer",
        identifiers={(LEGACY_DOMAIN, "dimmer-1-part")},
    )
    await _load(hass, entry)
    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    assert _takeover_data(entry)[TAKEOVER_KEY_NOT_MOVED]  # the refused parent and its entity
    assert key in ir.async_get(hass).issues
    placeholders = await review_details(hass, entry)
    assert "light.dimmer_1" in placeholders["not_moved"]
    assert takeover_review_open(hass, cast("LoxoneConfigEntry", entry))

    await hass.config_entries.async_remove("legacy-v5")  # the owner follows the review's own advice
    await flush_registry_cleanup(hass)
    await hass.config_entries.async_reload(entry.entry_id)  # the rebuild sees the emptied house
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()

    assert (await review_details(hass, entry))["not_moved"] == "none"  # lines die with records
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    assert result["type"] == "form"
    result = await process_repair_fix_flow(client, result["flow_id"], {})  # Submit - impossible before the fix
    assert result["type"] == "create_entry"
    assert key not in ir.async_get(hass).issues
    assert not takeover_review_open(hass, cast("LoxoneConfigEntry", entry))  # the cleanup gate opens


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_collisions_leave_the_review_when_the_owner_removes_the_legacy_entry(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
) -> None:
    """C.9 review: a takeover that hit a collision can still close its review once the old entry is gone.

    The record a collision names is gone since the adoption itself - a fresh
    duplicate the adoption removed - so no registry check can prune it and the
    stored list stood forever: the review never closed and owner decision Q2
    never offered the finish card, not even after the owner removed the legacy
    entry the line refers to. The line stands while that entry does (the
    rollback choice the review points at is still live) and dies with it, so
    the review's own promise - it closes once every list on it runs empty -
    holds for a collision too.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    fresh = er.async_get(hass).async_get_or_create(
        Platform.LIGHT,
        DOMAIN,
        UUID_DIMMER1,
        config_entry=entry,
        suggested_object_id="fresh_dimmer",
        original_name="Fresh Dimmer",
    )
    await _load(hass, entry)
    await flush_registry_cleanup(hass)
    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    assert _takeover_data(entry)[TAKEOVER_KEY_COLLISIONS]  # the adoption settled the fresh duplicate (§4)
    assert fresh.entity_id in (await review_details(hass, entry))["not_moved"]
    assert takeover_review_open(hass, cast("LoxoneConfigEntry", entry))  # while the old entry stands

    await hass.config_entries.async_remove("legacy-v5")  # the owner follows the review's own advice
    await flush_registry_cleanup(hass)
    await hass.config_entries.async_reload(entry.entry_id)  # the rebuild sees the emptied house
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()

    assert (await review_details(hass, entry))["not_moved"] == "none"  # lines die with the entry
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    assert result["type"] == "form"
    result = await process_repair_fix_flow(client, result["flow_id"], {})  # Submit - impossible before the fix
    assert result["type"] == "create_entry"
    assert key not in ir.async_get(hass).issues
    assert not takeover_review_open(hass, cast("LoxoneConfigEntry", entry))  # the cleanup gate opens


#: sha256 of the review surface the repairs frontend actually shows for a
#: fixable issue - the list row ``title`` plus the fix-flow dialog body
#: ``fix_flow.step.takeover_review.description``, both formatted with the
#: issue's placeholders - per language, for the fixed scenario below (the
#: takeover house plus ``AUTOMATION_YAML`` reloaded). Captured before
#: WP-CI.3 moved the report texts out of the issue, re-captured after
#: review-round-1 M2 put the four lists and the two promises into the body,
#: and again after review-round-2 item 1 moved the old opening paragraph
#: back: each re-capture proves nothing *else* about the surface moved.
#: Re-captured for de after T.2b translated the empty-list word: with its
#: three "keine" placeholders mapped back to "none" the render hashes to the
#: previous digest ``999923e8…658b92`` exactly. Re-captured for de again after
#: T.2c moved the line fragments into the catalog (the path prefix, the
#: registry and the YAML sentence): with ``unter`` mapped back to ``at``, the
#: registry and the YAML sentence mapped back to their English words, the
#: render hashes to the previous digest ``e3ed5a92…cf6fbf`` exactly. English
#: is unchanged, which is that same proof from the other side.
REVIEW_RENDER_SHA256 = {
    "en": "0df2eb1e62dcddb019e11d888d2be9fcb7bbe80a8c9b1172d3cc949fb5dc5353",
    "de": "bee9f1b02d3527db91189477c809b324933283291ff6e2f841e898c8fe1ce39c",
}
#: The ``kind`` header, the ``advice`` line and the path fragment the render
#: must contain: three of the report texts, verbatim per language.
RENDER_SPOT_CHECKS = {
    "en": (
        "Automations and scripts still calling the old integration",
        "Replace the call with the new action named on the line.",
        " at `$.actions[0].action`: loxone.miniserver_message",
    ),
    "de": (
        "Automatisierungen und Skripte, die noch die alte Integration aufrufen",
        "Ersetze den Aufruf durch die neue, in der Zeile genannte Aktion.",
        " unter `$.actions[0].action`: loxone.miniserver_message",
    ),
}


@pytest.mark.parametrize(
    ("legacy_storage", "language"),
    [
        pytest.param("legacy_v5", "en", id="en"),
        pytest.param("legacy_v5", "de", id="de"),
    ],
    indirect=["legacy_storage"],
)
async def test_the_review_surface_renders_the_pinned_digest_in_english_and_german(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
    language: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The owner's rendered review (title + fix-flow body, en and de) is pinned by digest (round 2 item 4).

    WP-CI.3 moved the review's report texts (kind, advice, services, more,
    group_area) from the issue into the ``common`` category because the
    hassfest issues schema forbids extra keys there; the scan and the render
    ride on them. This boots the takeover house with one legacy automation,
    rebuilds the review like a reload does, and renders the surface the
    repairs frontend shows for a fixable issue (``ha-config-repairs.ts:136``:
    the list ``title`` and the fix-flow dialog's one step ``description``,
    formatted with the issue's placeholders): the sha256 is the captured
    one, in English and in German.
    """
    monkeypatch.setattr(hass.config, "language", language)
    await _write_config_dir(config_house, AUTOMATION_YAML)
    (config_house / "configuration.yaml").write_text("automation: !include automations.yaml\n", encoding="utf-8")
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    conf = await conf_util.async_hass_config_yaml(hass)
    assert await async_setup_component(hass, "automation", conf)
    await hass.async_block_till_done()
    await hass.services.async_call("automation", "reload", {}, blocking=True)
    await hass.async_block_till_done()

    issue = _review(hass, entry)
    assert issue.is_fixable
    placeholders = await review_details(hass, entry)
    translations = await async_get_translations(hass, language, "issues", {DOMAIN})
    prefix = f"component.{DOMAIN}.issues.takeover_review"
    rendered = "\n".join(
        text.format(**placeholders)
        for text in (
            translations[f"{prefix}.title"],
            translations[f"{prefix}.fix_flow.step.takeover_review.description"],
        )
    )
    digest = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
    assert digest == REVIEW_RENDER_SHA256[language]
    # spot checks in plain text: the moved kind header and advice line are
    # really in the render (the sha256 alone would not name them)
    kind_header, advice_line, path_fragment = RENDER_SPOT_CHECKS[language]
    assert kind_header in rendered
    assert advice_line in rendered
    assert path_fragment in rendered


#: The taken-over sun-automation select the locale house lists (B.17): the one
#: ``select.*`` whose stored ``Off``/``Auto``/``Shade`` became option keys.
LOCALE_SUN_SELECT = "locale-sun-automation"
#: The YAML platform record the legacy integration left behind: no config
#: entry, so no takeover can move it and the review names it (R8 §2.4).
LOCALE_YAML_SENSOR = "locale-yaml-sensor"

#: One automation per producer of a populated review line: a service with a
#: named replacement and one without, the token refresh with and without
#: fields, both select details, the platform-attribute read, a template naming
#: ``integration_entities('loxone')``, a group reference and an event-data key
#: the bridge does not replay. The language test drives these through the real
#: scan of a loaded config, not through hand-built findings (T.2d item 3).
LOCALE_AUTOMATIONS_YAML = """\
- id: locale-id-1
  alias: Old Alarm Watcher
  triggers:
    - trigger: event
      event_type: loxone_event
  conditions:
    - condition: template
      value_template: "{{ trigger.event.data['button'] == 1 }}"
    - condition: template
      value_template: "{{ state_attr('sensor.custom_loxone_value', 'platform') == 'loxone' }}"
    - condition: template
      value_template: "{{ integration_entities('loxone') | count > 0 }}"
  actions:
    - service: loxone.miniserver_message
      data:
        message: alarm
    - service: loxone.reload
    - service: loxone.refresh_token
      data:
        session: never-logged
    - service: select.select_option
      target:
        entity_id: select.sun_automation
      data:
        option: "Off"
    - service: homeassistant.turn_on
      target:
        entity_id: group.loxone_home
- id: locale-id-2
  alias: Shade Watcher
  triggers:
    - trigger: state
      entity_id: select.sun_automation
      to: Shade
  actions:
    - service: loxone.refresh_token
"""


async def _locale_house(  # noqa: PLR0913 - the fixture set of one booted house
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
    language: str,
) -> ConfigEntry:
    """Load the locale house: the owner's language, the takeover, the two records, the automations.

    The takeover runs for real (the fixture storage, the fake Miniserver), so
    the registries the scan reads are the ones Home Assistant sets up, and the
    entry carries a takeover record - the same house the other review-body
    tests boot. On top of it: the taken-over sun-automation select the B.17
    rule needs, the YAML-platform record no takeover can move, and one
    automation per producer of a populated line.
    """
    hass.config.language = language
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "select",
        DOMAIN,
        LOCALE_SUN_SELECT,
        config_entry=entry,
        translation_key="sun_automation",
        suggested_object_id="sun_automation",
    )
    registry.async_get_or_create("sensor", LEGACY_DOMAIN, LOCALE_YAML_SENSOR, suggested_object_id="custom_loxone_value")
    await _write_config_dir(config_house, LOCALE_AUTOMATIONS_YAML)
    await _setup_automations_and_scripts(hass)
    return entry


#: The wording each producer's line has to show, per language: the fragment
#: that used to be English prose built into the scanner (the token refresh's
#: field list, both select details, the platform-attribute sentence) and the
#: YAML-sensor sentence T.2c moved out. A missing or English-fallback entry
#: fails the positive half; an English word that survived in the body fails
#: the negative one (T.2d items 1 and 3).
LOCALE_WORDING = {
    "en": (
        "(call fields: session)",
        "loxone.refresh_token (no fields)",
        "select.sun_automation: option Off -> off",
        "select.sun_automation: state Shade -> shade",
        "reads the `platform` attribute of the legacy `loxone` integration",
        "at `$.actions[0].action`",
        "(entity registry)",
        "loxone YAML sensor entity",
    ),
    "nl": (
        "(velden van de aanroep: session)",
        "loxone.refresh_token (geen velden)",
        "select.sun_automation: optie Off -> off",
        "select.sun_automation: status Shade -> shade",
        "leest het attribuut `platform` van de oude integratie `loxone`",
        "bij `$.actions[0].action`",
        "(entiteitenregister)",
        "Loxone-entiteit van het domein sensor, ingesteld via YAML",
    ),
    "de": (
        "(Felder des Aufrufs: session)",
        "loxone.refresh_token (keine Felder)",
        "select.sun_automation: Option Off -> off",
        "select.sun_automation: Status Shade -> shade",
        "liest das Attribut `platform` der alten Integration `loxone`",
        "unter `$.actions[0].action`",
        "(Entitätsregistrierung)",
        "Loxone-Entität der Domäne sensor, über YAML konfiguriert",
    ),
    "cs": (
        "(pole volání: session)",
        "loxone.refresh_token (bez polí)",
        "select.sun_automation: volba Off -> off",
        "select.sun_automation: stav Shade -> shade",
        "čte atribut `platform` staré integrace `loxone`",
        "na cestě `$.actions[0].action`",
        "(registr entit)",
        "Entita Loxone v doméně sensor, nastavená v YAML",
    ),
}

#: The English the scanner used to write into populated lines, one fragment per
#: producer. None of it may appear in a translated body; the configuration
#: tokens a line legitimately carries (entity ids, ``Off``/``off``, the domain,
#: ``loxone_event``, the ``integration_entities`` call) are not in this list.
ENGLISH_IN_LINES = (
    "call fields",
    "no fields",
    "reads the `platform`",
    " option ",
    " state ",
    " at `$.",
    "entity registry",
)

#: What every line still has to carry, in any language: identifiers, the action
#: path and both option values are configuration tokens and are never
#: translated (T.2d item 2's contract, seen through the real render).
CARRIED_BY_LINES = (
    "$.actions[0].action",  # core's schema renames the old ``service:`` key on load
    "$.triggers[0]",
    "loxone.miniserver_message",
    "loxone.refresh_token",
    "loxone_event",
    "integration_entities('loxone')",
    "button",
    "group.loxone_home",
    "select.sun_automation",
    "Off -> off",
    "Shade -> shade",
    "**sensor.custom_loxone_value**",
)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
@pytest.mark.parametrize("language", ["nl", "de", "cs"])
async def test_every_populated_review_line_speaks_the_owners_language(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
    language: str,
) -> None:
    """A review line with a filled value holds no English prose in nl, de or cs (T.2d items 1 and 3).

    The renderer used to write English into populated lines - the token
    refresh's field list, ``option``/``state`` before the old option value, the
    platform-attribute sentence - so a Dutch, German or Czech owner read a
    translated body with English pieces in it. Each of those is a ``common``
    string now and the producers carry only the values, so the whole body is
    asserted three times: every translated fragment is found, no English
    fragment from the list survives anywhere in it, and every configuration
    token the lines report is still there.
    """
    entry = await _locale_house(boot, hass, legacy_storage, loxone_harness, config_house, language)
    body = (await review_details(hass, entry))["findings"]

    assert body != "none"  # the house really lists something
    for fragment in LOCALE_WORDING[language]:
        assert fragment in body, f"{language}: {fragment!r} missing from {body!r}"
    surviving = [marker for marker in ENGLISH_IN_LINES if marker in body]
    assert surviving == [], f"{language}: English left in the review: {surviving}"
    for token in CARRIED_BY_LINES:
        assert token in body, f"{language}: {token!r} lost from {body!r}"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_english_body_shows_the_very_fragments_the_other_languages_must_not(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
) -> None:
    """English is the control: the markers the other languages are checked against really are in it.

    Without this the absence check above could pass over an empty or unchanged
    body. English is what those lines said before the fragments were moved into
    the catalog (T.2d), so it has to still say it.
    """
    entry = await _locale_house(boot, hass, legacy_storage, loxone_harness, config_house, "en")
    body = (await review_details(hass, entry))["findings"]

    for fragment in LOCALE_WORDING["en"]:
        assert fragment in body, f"en: {fragment!r} missing from {body!r}"
    for marker in ENGLISH_IN_LINES:
        assert marker in body, f"en: {marker!r} missing from {body!r}"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_listing_every_user_reads_names_nothing_the_review_lists(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
) -> None:
    """NEW-6: any signed-in user can list repairs and read an issue's data; the lists are in the admin's form.

    The same names are looked for in both places, so the test cannot pass on a review that lists nothing.
    """
    entry = await _locale_house(boot, hass, legacy_storage, loxone_harness, config_house, "en")
    names = [
        "select.sun_automation",
        "sensor.custom_loxone_value",
        "/config/automation/edit/",
        *(line.split(": ", 1)[0] for line in V5_NOT_CONTINUED),
    ]
    form = "\n".join((await review_details(hass, entry)).values())
    assert [name for name in names if name not in form] == []

    reader = await hass_ws_client(hass, hass_read_only_access_token)
    issue_id = f"takeover_review_{entry.entry_id}"
    await reader.send_json_auto_id({"type": "repairs/list_issues"})
    listing = await reader.receive_json()
    await reader.send_json_auto_id({"type": "repairs/get_issue_data", "domain": DOMAIN, "issue_id": issue_id})
    data = await reader.receive_json()

    assert listing["success"]
    assert [issue["issue_id"] for issue in listing["result"]["issues"] if issue["domain"] == DOMAIN].count(
        issue_id
    ) == 1
    assert data["success"]  # an error would echo the id and name nothing either
    assert data["result"] == {"issue_data": {"entry_id": entry.entry_id}}
    readable = json.dumps([listing, data])
    assert [name for name in names if name in readable] == []


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_catalog_that_failed_to_load_keeps_the_path_the_domain_and_the_values(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing translation costs the sentence, never the value (T.2d item 2).

    Home Assistant always overlays the requested language on English, so the
    renderer only meets an empty catalog when the catalog itself failed to
    load. Then the report pieces fall back to their data-only shape: the
    action path, the entity id, the domain and both option values stay, and no
    bare key appears where a value belongs.
    """
    entry = await _locale_house(boot, hass, legacy_storage, loxone_harness, config_house, "en")

    async def _no_catalog(_hass: HomeAssistant) -> dict[str, str]:
        """Stand in for the loader of a broken install: no report text at all."""
        return {}

    monkeypatch.setattr(sc, "_async_report_texts", _no_catalog)
    body = (await review_details(hass, entry))["findings"]

    assert "$.actions[0].action" in body  # the path of the action survives
    yaml_line = next(line for line in body.splitlines() if "**sensor.custom_loxone_value**" in line)
    assert yaml_line.rstrip().endswith(": sensor"), yaml_line  # the domain after the separator survives
    assert "loxone YAML sensor entity" not in body  # the sentence is what is lost
    assert "select.sun_automation: Off -> off" in body  # a data-only select line
    assert "loxone.refresh_token (session)" in body  # the field name survives
    for key in ("at_path", "yaml_detail", "group_area", "detail_"):
        assert key not in body, f"bare catalog key {key!r} in {body!r}"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_review_body_lists_every_list_and_says_what_is_removed_when(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
) -> None:
    """WP-CI.3 review M2: the fix-flow body shows everything the deleted description carried.

    When the split removed the review's top-level ``description`` (hassfest
    group ``fixable``), it took the only visible carrier of the four lists,
    the "not retried automatically" promise, the legacy-compatibility warning
    period and the promise that nothing else was removed. They were moved
    into the fix-flow step - the body the frontend renders for a fixable
    issue - and this renders that body in English and German exactly as the
    dialog does (translation formatted with the live issue's placeholders)
    and shows: every list's line with the filled value, both promises, and
    no raw placeholder left over (the issue's five placeholders are exactly
    the step's).
    """
    await _write_config_dir(config_house, AUTOMATION_YAML)
    (config_house / "configuration.yaml").write_text("automation: !include automations.yaml\n", encoding="utf-8")
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    conf = await conf_util.async_hass_config_yaml(hass)
    assert await async_setup_component(hass, "automation", conf)
    await hass.async_block_till_done()
    await hass.services.async_call("automation", "reload", {}, blocking=True)
    await hass.async_block_till_done()

    placeholders = await review_details(hass, entry)
    assert set(placeholders) >= {
        "findings",
        "dropped_options",
        "dropped_groups",
        "not_continued",
        "not_moved",
    }
    prefix = f"component.{DOMAIN}.issues.takeover_review.fix_flow.step.takeover_review.description"
    for language, opening, list_lines, promises in (
        (
            "en",
            "This entry took over your previous Loxone configuration; every moved entity kept its entity id,"
            " and its history continues unless it is listed below",
            (
                "- Options the takeover did not carry over (they are replaced or retired): ",
                "- Records the new integration does not continue (they were kept, not deleted;",
                "- Records the takeover could not move - these are not retried automatically:",
                "- The automatic groups the takeover dropped (it creates none: the Loxone room is the device's area;",
            ),
            (
                "While this entry's legacy compatibility option is on, the old service names keep answering",
                "Nothing outside these lists was removed.",
            ),
        ),
        (
            "de",
            "Dieser Eintrag hat deine bisherige Loxone-Konfiguration übernommen;"
            " jede verschobene Entität behielt ihre Entitäts-ID",
            (
                "- Optionen, die die Übernahme nicht übernahm (sie sind ersetzt oder entfallen): ",
                "- Datensätze, die die neue Integration nicht fortführt (sie wurden behalten,",
                "- Datensätze, die die Übernahme nicht verschieben konnte - für diese gibt es",
                "- Die automatischen Gruppen, die die Übernahme auflöste (sie legt keine an:",
            ),
            (
                "Während die Option zur Kompatibilität mit der alten Integration dieses Eintrags an ist",
                "Außerhalb dieser Listen wurde nichts entfernt.",
            ),
        ),
    ):
        translations = await async_get_translations(hass, language, "issues", {DOMAIN})
        body = translations[prefix].format(**placeholders)
        assert opening in body  # the old opening paragraph, back before the lists (round 2 item 1)
        assert body.index(opening) < body.index(list_lines[0])
        for line in list_lines:
            assert line in body
        for value in (
            placeholders["dropped_options"],
            placeholders["dropped_groups"],
            placeholders["not_continued"],
            placeholders["not_moved"],
        ):
            assert value in body  # filled, not a raw {placeholder}
        assert "{" not in body
        for promise in promises:
            assert promise in body


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_finish_card_appears_when_the_scan_closes_the_review_itself(  # noqa: PLR0913
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    config_house: Any,
) -> None:
    """Q2 lifts the moment the scheduled rebuild closes the review, not at the next setup (round 2 item 2).

    The fix flow runs C.4's refresh when its Submit closes the review, so
    the finish card appears there; a close the reload-triggered scan does on
    its own (the last finding fixed, the notices accepted earlier) closed
    the review silently, and the owner had to reload the entry before
    ``takeover_finish`` appeared. The whole real journey: accept the
    notices (card offered), a new stale automation reopens the review and a
    reload stands the card down again (Q2), then fixing the automation in
    its file and reloading offers the finish **without another reload**.
    """
    await _write_config_dir(config_house, QUIET_AUTOMATION_YAML)
    (config_house / "configuration.yaml").write_text("automation: !include automations.yaml\n", encoding="utf-8")
    entry = await _takeover_of(boot, hass, legacy_storage, loxone_harness)
    conf = await conf_util.async_hass_config_yaml(hass)
    assert await async_setup_component(hass, "automation", conf)
    await hass.async_block_till_done()
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    finish = (DOMAIN, f"takeover_finish_{entry.entry_id}")

    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    assert result["type"] == "form"
    assert (await process_repair_fix_flow(client, result["flow_id"], {}))["type"] == "create_entry"
    assert key not in ir.async_get(hass).issues  # notices accepted: the review closed
    assert finish in ir.async_get(hass).issues  # the Submit's own refresh offered the finish

    # a stale automation reopens the review; the entry reload's refresh then
    # stands the card down again - no finish over an unread report (Q2)
    (config_house / "automations.yaml").write_text(AUTOMATION_YAML, encoding="utf-8")
    await hass.services.async_call("automation", "reload", {}, blocking=True)
    await hass.async_block_till_done()
    assert key in ir.async_get(hass).issues
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert key in ir.async_get(hass).issues  # still open: the finding stands
    assert finish not in ir.async_get(hass).issues

    # fix it in its file: the reload-triggered rebuild closes the review by
    # itself (no findings, notices accepted long ago) and must run C.4's
    # refresh right there
    (config_house / "automations.yaml").write_text(QUIET_AUTOMATION_YAML, encoding="utf-8")
    await hass.services.async_call("automation", "reload", {}, blocking=True)
    await hass.async_block_till_done()
    assert key not in ir.async_get(hass).issues
    assert finish in ir.async_get(hass).issues  # without another reload
