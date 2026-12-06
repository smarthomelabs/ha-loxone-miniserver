"""The gated quality-scale self-checks (WP-B.2).

Home Assistant's own quality-scale checks do not run for a custom
integration: hassfest returns early for non-core integrations and the core
pylint plugin only knows core's layout (R7 §1 [O]). This module re-implements
them (R7 §7.3) so they run on every push, and gates each check on its rule's
status in ``quality_scale.yaml``: a check for a ``todo`` rule is skipped with
the owning WP named, a check for a ``done`` rule is enforced. The suite lands
now and tightens itself as WPs flip their rules — a rule may be ``done`` only
while something enforces it: a gated check here, or the evidence tests named
in ``ownership.json`` (``test_every_done_rule_is_enforced``; see
docs/quality-scale.md).

The checks themselves live in ``tests/quality_scale/checks.py`` and are
proved on synthetic trees in ``tests/quality_scale/test_selftest.py``; this
module only loads the real inputs and applies the gate. Keep it free of the
``hass`` fixture except for the flow-manager check, so the fast ``prek``
subset stays fast.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import patch
from uuid import uuid4

import pytest
from aioloxone.controls.system import message_center_issue_id
from custom_components.loxone_miniserver import unique_ids
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.health import HEALTH_KEYS
from custom_components.loxone_miniserver.issues import MESSAGE_CENTER_NAMESPACE, _issue_id
from homeassistant import data_entry_flow
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from tests.quality_scale import checks
from tests.quality_scale.ast_helpers import Tree, parse_tree
from tests.quality_scale.rulefile import (
    BRAND_DIR,
    DOCS_FILE,
    EN_JSON,
    ICONS_JSON,
    MANIFEST,
    REPO_ROOT,
    RULES_FILE,
    load_json,
    load_mdi_names,
    load_ownership,
    load_rule_file,
    load_tiers,
    owner_of,
)
from yarl import URL

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry

#: Parsed sources of the integration under test.
PACKAGE: Tree = parse_tree(RULES_FILE.parent)

#: Rule -> entry (status + comment), read once at collection.
STATUS = load_rule_file()

TIERS = load_tiers()
OWNERSHIP = load_ownership()
PLATFORM_NAMES = frozenset(platform.value for platform in Platform)


def require(*rules: str) -> None:
    """Skip the calling test while any of *rules* is not ``done`` (the ownership gate)."""
    for rule in rules:
        status = STATUS[rule].status
        if status != "done":
            pytest.skip(f"rule {rule} is {status}, owned by {owner_of(rule)}")


def _skip_while_todo(*rules: str) -> str | None:
    """Reason for a module-load-time skipif while any rule is not done (hass tests)."""
    for rule in rules:
        status = STATUS[rule].status
        if status != "done":
            return f"rule {rule} is {status}, owned by {owner_of(rule)}"
    return None


def _en() -> dict[str, Any]:
    en: dict[str, Any] = load_json(EN_JSON)
    return en


# ------------------------------------------------------------------ the rule file


def test_rule_file_lists_all_rules() -> None:
    """All 54 ids present, no unknown id, statuses valid, every exempt has a comment."""
    assert not checks.check_rule_file(STATUS, TIERS)


def test_every_rule_has_an_owner() -> None:
    """ownership.json covers exactly the rules of the scale (skip reasons and the docs table)."""
    unowned = sorted(set(STATUS) - set(OWNERSHIP))
    extra = sorted(set(OWNERSHIP) - set(STATUS))
    assert not unowned, f"rules without an owning WP: {unowned}"
    assert not extra, f"ownership rows for unknown rules: {extra}"


#: Rules the coverage script enforces, not a pytest check (see the pointer test).
_COVERAGE_GATED_RULES = frozenset({"test-coverage", "config-flow-test-coverage"})


def _enforced_rule_ids() -> set[str]:
    """Rules something enforces: gated checks here, the coverage gate, the docs check."""
    rules = {rule for rule in STATUS if rule.startswith("docs-")} | set(_COVERAGE_GATED_RULES)
    parsed = ast.parse(Path(__file__).read_text(encoding="utf-8"), filename=Path(__file__).name)
    for node in ast.walk(parsed):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"require", "_skip_while_todo"}
        ):
            rules.update(arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str))
    return rules


def _evidence_node_exists(node_id: str) -> bool:
    """Whether ``tests/<file>.py::<test>`` names a function defined in a present file.

    Module level or one class deep (the way test modules are written), checked
    by AST — an evidence id that does not resolve to a real test is a lie.
    """
    parts = node_id.split("::")
    if len(parts) != 2 or not parts[0].startswith("tests/"):
        return False
    path = REPO_ROOT / parts[0]
    if not path.is_file():
        return False
    parsed = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    defined = [stmt for stmt in parsed.body if isinstance(stmt, ast.FunctionDef | ast.AsyncFunctionDef)]
    defined += [
        sub
        for cls in parsed.body
        if isinstance(cls, ast.ClassDef)
        for sub in cls.body
        if isinstance(sub, ast.FunctionDef | ast.AsyncFunctionDef)
    ]
    return any(fn.name == parts[1] for fn in defined)


def test_every_done_rule_is_enforced() -> None:
    """I-12: a ``done`` rule needs a gated check here or evidence tests that exist.

    A rule with neither is a silent gap: nothing fails when the behaviour
    regresses. ``ownership.json`` rows carry ``"evidence": []`` for exactly the
    rules without a gated check; the flipping WP fills the list with the test
    node ids that prove the rule before it flips.
    """
    enforced = _enforced_rule_ids()
    problems = []
    for rule, entry in sorted(STATUS.items()):
        if entry.status != "done" or rule in enforced:
            continue
        evidence = list(OWNERSHIP.get(rule, {}).get("evidence") or [])
        if not evidence:
            problems.append(f"{rule}: done without a gated check and without evidence in ownership.json")
        elif missing := [node for node in evidence if not _evidence_node_exists(node)]:
            problems.append(f"{rule}: evidence node ids do not exist: {missing}")
    assert not problems, "; ".join(problems)


def test_issue_ids_are_safe() -> None:
    """WP-B.29: issue ids are safe keys — never NFC material, always one plain segment.

    ``services-and-events.md`` §4 and AGENTS.md "Never": NFC ``events``,
    ``lastcode`` and ``lasttag`` values stay out of everything user-visible,
    the issue registry included; a Message Center mirror id is the library's
    frozen ``message_center.<entry>:<uuid>`` shape, never message text.
    """
    entry_id = "01ABCDEFGHIJKLMN0123456789"
    fake_entry = cast("LoxoneConfigEntry", SimpleNamespace(entry_id=entry_id))
    message_uuid = str(uuid4())
    ids = [
        _issue_id(prefix, fake_entry)
        for prefix in (
            "firmware_unsupported",
            "event_slots_exhausted",
            "weak_password",
            "certificate_expired",
            "sys_info_refused",
        )
    ]
    ids += [
        message_center_issue_id(message_uuid, namespace=f"{MESSAGE_CENTER_NAMESPACE}.{entry_id}"),
        str(uuid4()),  # the takeover's scan ids (WP-C.4): a plain uuid4 must fit the registry
    ]
    for issue_id in ids:
        assert re.fullmatch(r"[A-Za-z0-9_.:-]+", issue_id), f"unsafe characters: {issue_id!r}"
        assert not any(word in issue_id.lower() for word in ("events", "lastcode", "lasttag"))
    assert ids[0] == f"firmware_unsupported_{entry_id}", "the entry id must be part of the key"
    assert ids[-2] == f"message_center.{entry_id}:{message_uuid}", "the mirror id shape is the library's"


def test_health_entities_have_translations_and_icons() -> None:
    """Every shipped WP-B.29 entity has a translation key and an icon, none a hard-coded name.

    The frozen ``/jdev/sys/info`` keys are ``entity.sensor.<key>.name`` in
    ``strings.json`` and ``entity.sensor.<key>`` in ``icons.json`` (AGENTS.md
    rule 9); a key missing from either ships an unnamed sensor.
    """
    entity_names = _en()["entity"]["sensor"]
    entity_icons = load_json(ICONS_JSON)["entity"]["sensor"]
    for health_key in HEALTH_KEYS:
        assert health_key.key in entity_names, f"missing name: {health_key.key}"
        icon = entity_icons.get(health_key.key)
        assert icon is not None, f"missing icon: {health_key.key}"
        assert str(icon.get("default", "")).startswith("mdi:"), f"not an mdi icon: {health_key.key}"
    unique_keys = [
        unique_ids.new_id("SERIAL", "-health_{key}", unique_ids.HUB, key=health_key.key) for health_key in HEALTH_KEYS
    ]
    assert len(unique_keys) == len(set(unique_keys)), "unique ids of the frozen keys must be unique"


def test_todo_rules_are_listed() -> None:
    """Informational: the skip reason lists every todo rule and who flips it. Never fails."""
    todo = sorted(rule for rule, entry in STATUS.items() if entry.status == "todo")
    if todo:
        pytest.skip("; ".join(f"{rule} -> {owner_of(rule)}" for rule in todo))


# ---------------------------------------------------------------- manifest rules


def test_integration_owner_manifest() -> None:
    """``integration-owner``: codeowners plus the hub identity of the manifest."""
    require("integration-owner")
    assert not checks.check_integration_owner(load_json(MANIFEST))


def test_brand_art() -> None:
    """``brands``: brand/icon.png 256x256, icon@2x.png 512x512, logos in bounds, no symlinks.

    Proof this is not vacuous (WP-B.2 run): flipping a brand PNG to a wrong
    size fails it; the synthetic case is in test_selftest.py (a 255x255 icon).
    """
    require("brands")
    assert not checks.check_brand_art(BRAND_DIR)


def test_dependency_pinned_exactly() -> None:
    """``dependency-transparency``: every manifest requirement is an exact == pin."""
    require("dependency-transparency")
    assert not checks.check_dependency_pins(load_json(MANIFEST))


# ------------------------------------------------------------------------ flows


def test_manifest_config_flow_and_dhcp() -> None:
    """``config-flow`` + ``discovery`` manifest half: config_flow true and a dhcp matcher."""
    require("config-flow", "discovery")
    assert not checks.check_manifest_flow(load_json(MANIFEST))


def test_config_flow_steps_exist() -> None:
    """``config-flow``/``discovery``/``reconfiguration-flow``/``unique-config-entry``: the
    user, dhcp, reauth and reconfigure steps, unique id always followed by the abort."""
    require("config-flow", "discovery", "reconfiguration-flow", "unique-config-entry")
    assert not checks.check_flow_steps(PACKAGE)


_TODO_CONFIG_FLOW = _skip_while_todo("config-flow")


@pytest.mark.skipif(_TODO_CONFIG_FLOW is not None, reason=_TODO_CONFIG_FLOW or "")
async def test_config_flow_fields_translated(hass: HomeAssistant, loxone_harness: MiniserverHarness) -> None:
    """pylint config-flow-field-not-translated via the real flow manager.

    Every step form the manager shows must give every field a ``data`` label
    and a ``data_description`` in translations/en.json — for the user, dhcp,
    reauth and reconfigure flows alike (I-11: those sources are started with
    the data they demand, not bare). The options flow is covered by the same
    check in WP-B.4's own tests (its manager needs a loaded entry); the CI
    translations job cross-checks the strings side.

    The dhcp source probes the advertised address before it shows a form
    (WP-B.4), so the probe is pointed at the library's fake Miniserver on
    loopback; without it the test would open a blocked socket.
    """
    assert await async_setup_component(hass, DOMAIN, {})
    port = URL(loxone_harness.fake.url).port
    with patch("custom_components.loxone_miniserver._core.config_flow.DHCP_PROBE_PORT", port):
        steps, skipped, start_problems = await _flow_form_fields(hass, DOMAIN)
    listed = ", ".join(skipped) if skipped else "none"
    assert not start_problems, f"sources the handler defines but that cannot be started: {start_problems}"
    assert steps, f"the flow manager showed no forms at all (sources skipped as not defined: {listed})"
    problems = checks.check_flow_fields_translated({"config": steps}, _en())
    assert not problems, f"; sources skipped as not defined: {listed}"


#: Sources the extractor walks; a source the handler does not define is skipped.
_FLOW_SOURCES = ("user", "dhcp", "reauth", "reconfigure", "integration_discovery")


async def _flow_form_fields(hass: HomeAssistant, domain: str) -> tuple[dict[str, list[str]], list[str], list[str]]:
    """step_id -> field names for every first-screen form, per flow source of *domain*.

    Returns ``(fields, skipped sources, start problems)`` (WP-F.4 / I-11):
    ``reauth`` and ``reconfigure`` start from a ``MockConfigEntry`` of the
    domain (the flow manager refuses them without a link to a config entry),
    ``dhcp`` carries a synthetic ``DhcpServiceInfo`` (invented values, no real
    hardware, never a real serial or house address). A source whose step the
    handler defines but that cannot be started is a **problem**; a source the
    handler does not define raises ``UnknownStep`` and is skipped and listed.
    """
    entry = MockConfigEntry(domain=domain, title="Quality-scale probe", data={})
    entry.add_to_hass(hass)
    fields: dict[str, list[str]] = {}
    skipped: list[str] = []
    problems: list[str] = []
    for source in _FLOW_SOURCES:
        try:
            result = await _start_flow_source(hass, entry, source)
        except data_entry_flow.UnknownStep:
            skipped.append(source)
            continue
        except Exception as err:  # noqa: BLE001
            problems.append(f"source {source!r} defines a step but cannot be started: {err!r}")
            continue
        await _collect_forms(hass, result, fields, depth=0)
    return fields, skipped, problems


async def _start_flow_source(hass: HomeAssistant, entry: MockConfigEntry, source: str) -> Any:
    """Start one flow source of *entry*'s domain with the data that source demands."""
    if source == "dhcp":
        return await hass.config_entries.flow.async_init(
            entry.domain,
            context={"source": source},
            data=DhcpServiceInfo(ip="127.0.0.1", hostname="loxone-test", macaddress="504f94000001"),
        )
    if source == "reauth":
        return await entry.start_reauth_flow(hass)
    if source == "reconfigure":
        return await entry.start_reconfigure_flow(hass)
    return await hass.config_entries.flow.async_init(entry.domain, context={"source": source})


async def _collect_forms(hass: HomeAssistant, result: Any, fields: dict[str, list[str]], depth: int) -> None:
    """Follow form and menu results of one flow run; record each step's schema fields once."""
    if depth > 3:
        return
    if result["type"] == "form":
        step_id = str(result["step_id"])
        names = fields.setdefault(step_id, [])
        schema: Any = result.get("data_schema")
        for key in list(getattr(schema, "schema", {}) or {}):
            if str(key) not in names:
                names.append(str(key))
        return
    if result["type"] == "menu":
        for option in result.get("menu_options") or []:
            try:
                sub = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": option})
            # an option that needs more data is not lost, just unshown from this walk
            except Exception:  # noqa: BLE001, S112
                continue
            await _collect_forms(hass, sub, fields, depth + 1)


# ------------------------------------------------------------------- entry setup


def test_runtime_data_assigned() -> None:
    """``runtime-data``: async_setup_entry assigns entry.runtime_data."""
    require("runtime-data")
    assert not checks.check_runtime_data_assigned(PACKAGE, PLATFORM_NAMES)


def test_entry_points_annotated() -> None:
    """``runtime-data`` + ``strict-typing``: every entry point annotates LoxoneConfigEntry."""
    require("runtime-data", "strict-typing")
    assert not checks.check_entry_annotations(PACKAGE)


def test_no_hass_data_domain() -> None:
    """pylint use-runtime-data: no hass.data[DOMAIN] anywhere."""
    require("runtime-data")
    assert not checks.check_no_hass_data_domain(PACKAGE, DOMAIN)


def test_test_before_setup_raises() -> None:
    """``test-before-setup``: setup raises a ConfigEntry* error on library failures."""
    require("test-before-setup")
    assert not checks.check_test_before_setup_raises(PACKAGE, PLATFORM_NAMES)


def test_no_log_and_raise() -> None:
    """pylint log-and-raise: no _LOGGER call immediately before a raise in the same block."""
    require("test-before-setup")
    assert not checks.check_no_log_and_raise(PACKAGE)


def test_config_entry_unloading() -> None:
    """``config-entry-unloading``: the resolved entry unload uses the guarded helper."""
    require("config-entry-unloading")
    assert not checks.check_config_entry_unloading(PACKAGE, PLATFORM_NAMES)


def test_entry_hooks_are_defined_in_init() -> None:
    """B2 (WP-P.2): core's checks read ``__init__.py``, so the hooks are defined there.

    A re-export from ``entry.py`` passes this repository's resolver (it follows
    the import, see the delegation tests in ``tests/quality_scale/test_selftest.py``)
    but would not pass core's own AST check, whose text names ``__init__.py``.
    The gate here is therefore the strict one: every entry hook's ``__module__``
    is the integration package itself. Non-vacuity: re-exporting any hook from
    ``entry.py`` again fails this test.

    In the custom build (WP-P.20) the core-bound ``__init__.py`` is
    ``_core/__init__.py`` and the overlay ``__init__.py`` wraps it: the core
    hooks must be defined in the core copy, and the package must expose a hook
    of each name defined either there or in the overlay ``__init__.py`` itself.
    """
    require("runtime-data", "config-entry-unloading", "test-before-setup")
    import custom_components.loxone_miniserver as integration
    from custom_components.loxone_miniserver import _core as core_init

    for name in ("async_setup_entry", "async_unload_entry", "async_migrate_entry", "async_remove_entry"):
        hook = getattr(core_init, name)
        assert hook.__module__ == core_init.__name__, f"{name} is defined in {hook.__module__}"
        exposed = getattr(integration, name)
        assert exposed.__module__ in {integration.__name__, core_init.__name__}, name


def test_appropriate_polling() -> None:
    """``appropriate-polling``: no SCAN_INTERVAL/update_interval outside the comment's modules."""
    require("appropriate-polling")
    assert not checks.check_polling(PACKAGE, STATUS["appropriate-polling"].comment)


# --------------------------------------------------------------------- platforms


def test_parallel_updates_every_platform() -> None:
    """pylint missing-parallel-updates: every platform module defines PARALLEL_UPDATES."""
    require("parallel-updates")
    assert not checks.check_parallel_updates(PACKAGE, PLATFORM_NAMES)


# ---------------------------------------------------------------------- entities


def test_has_entity_name_on_base_entity() -> None:
    """pylint missing-has-entity-name: every entity class reaches True (WP-B.5 base included)."""
    require("has-entity-name")
    assert not checks.check_has_entity_name(PACKAGE)


def test_unique_id_set() -> None:
    """pylint missing-entity-unique-id: every entity class reaches a unique id."""
    require("entity-unique-id")
    assert not checks.check_unique_id_set(PACKAGE)


def test_exceptions_translated() -> None:
    """pylint exception-not-translated / key-missing / placeholder-mismatch (live once flipped)."""
    require("exception-translations")
    assert not checks.check_exceptions_translated(PACKAGE, _en(), DOMAIN)


def test_entity_translations() -> None:
    """``entity-translations``: every translation_key exists in en.json; no _attr_name literals."""
    require("entity-translations")
    assert not checks.check_entity_translations(PACKAGE, _en(), PLATFORM_NAMES)


def test_no_attr_icon_and_mdi_icons_exist() -> None:
    """pylint mdi-icon-not-found: no _attr_icon/icon=, every icons.json mdi: is a real name

    The vendored name list is tests/quality_scale/mdi_icons.txt; this is the
    check that would have caught the fork's mdi:notifications and
    mdi:dashboard (R7 §8.2 [O]).
    """
    require("icon-translations")
    assert not checks.check_icons(PACKAGE, load_json(ICONS_JSON), load_mdi_names())


# ---------------------------------------------------------------------- services


def test_services_registered_in_async_setup() -> None:
    """``action-setup``: registered from async_setup, never in async_setup_entry, never removed."""
    require("action-setup")
    assert not checks.check_action_setup(PACKAGE)


def test_setup_services_is_a_callback() -> None:
    """``action-setup`` (WP-P.2): pylint home-assistant-invalid-setup-services.

    ``async_setup_services`` awaits nothing, so the rule's example shape is a
    sync ``@callback`` called plainly from ``async_setup``. Non-vacuity: making
    it ``async def`` again (or dropping the decorator) fails this test; the
    synthetic pair in ``tests/quality_scale/test_selftest.py`` proves both ends.
    """
    require("action-setup")
    assert not checks.check_setup_services_callback(PACKAGE)


# ------------------------------------------------------------------ common layout


def test_common_modules() -> None:
    """``common-modules``: entity.py holds the base entity; later modules exist when needed."""
    require("common-modules")
    assert not checks.check_common_modules(PACKAGE, STATUS)


# ------------------------------------------------------------------------- docs


def test_docs_sections() -> None:
    """``docs-*``: docs/integration.md has the template sections in order; done sections have no TODO."""
    done_docs = [rule for rule, entry in STATUS.items() if rule.startswith("docs-") and entry.status == "done"]
    if not done_docs:
        pytest.skip("no docs-* rule is done yet (owned by WP-C.9); the heading check runs with the first flip")
    assert not checks.check_docs_sections(DOCS_FILE.read_text(encoding="utf-8"), STATUS)


# ---------------------------------------------------------------- library promises


def test_py_typed_in_aioloxone() -> None:
    """``strict-typing`` hassfest half: the pinned library ships py.typed."""
    require("strict-typing")
    assert not checks.check_py_typed()


def test_session_injected() -> None:
    """``inject-websession`` review substitute: the integration builds no ClientSession itself."""
    require("inject-websession")
    assert not checks.check_local_session(PACKAGE)


# ---------------------------------------------------------------------- coverage


def test_coverage_gates_run_in_the_coverage_job() -> None:
    """``test-coverage`` / ``config-flow-test-coverage`` are scripts/check_coverage.py, not pytest.

    The CI coverage job runs the gate after pytest; locally:
    ``uv run pytest && uv run python scripts/check_coverage.py``. Informational
    skip so the rules are visible here; the script enforces the 100 % files as
    soon as their rule is done and the per-module gate once test-coverage is.
    """
    statuses = ", ".join(f"{rule}={STATUS[rule].status}" for rule in ("test-coverage", "config-flow-test-coverage"))
    pytest.skip(f"implemented in scripts/check_coverage.py (CI coverage job); statuses: {statuses}")
