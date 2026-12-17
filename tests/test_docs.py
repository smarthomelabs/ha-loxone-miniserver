"""The user documentation must equal the interface (WP-C.9 tests).

Drift checks over ``docs/``:

* every service and every field of ``services.yaml`` is documented in
  ``docs/integration.md`` (``docs-actions``);
* every option key of the options flow is documented — the flow's key set is
  derived from ``OPTION_DEFAULTS``, the step-only keys and the form keys of
  ``strings/en/options.json``, never hand-listed — and the documented set
  equals the key list of ``docs/spec/entities/storage-layout.md`` §1 (its two
  tables: carried-over keys and new keys, parsed from the spec, never
  retyped) as realised on ``main`` — the spec's ``areas`` is the flow's
  ``create_areas``, and ``climate_override_duration`` is not a form key
  (decision O6: the comfort override is sent without an end time), so the
  docs say so instead of offering it;
* ``docs/compat.yaml`` renders, every cited (``verified``/``observed``) cell
  cites live checks that are closed (``CONFIRMED``/``RESOLVED``) — a
  ``verified`` cell also names the firmware it ran against — and the first
  Home Assistant column is the ``hacs.json`` floor, not a typed guess;
* ``docs/migration.md`` names every legacy pattern the C.5 scanner scans for
  (the event types and the ``FindingKind`` members are imported, never
  retyped) with needles specific enough to die when the row dies;
* every flipped ``docs-*`` rule has a content assertion, not just a heading
  (review Q1: an emptied section must fail).

The ``mkdocs build --strict`` run happens whenever mkdocs is importable; the
docs dependencies live outside the frozen lock (owner-only paths, finding
J-3), see ``docs/decisions/C.9-docs-host.md``.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
import yaml
from scripts.build_strings import resolve_common_references

if TYPE_CHECKING:
    from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = REPO_ROOT / "custom_components" / "loxone_miniserver"
DOCS = REPO_ROOT / "docs"
STRINGS_EN = REPO_ROOT / "strings" / "en"
#: The custom build's own English texts (takeover, compat step), split from the
#: core fragments in WP-P.20; the docs describe the custom build, so both count.
CUSTOM_STRINGS_EN = REPO_ROOT / "custom" / "strings" / "en"


def _english_fragment(name: str) -> dict[str, Any]:
    """Render the merged core and custom English fragment."""

    def merge(into: dict[str, Any], extra: dict[str, Any]) -> None:
        for key, value in extra.items():
            if isinstance(value, dict) and isinstance(into.get(key), dict):
                merge(into[key], value)
            else:
                into[key] = value

    tree: dict[str, Any] = {}
    for base in (STRINGS_EN, CUSTOM_STRINGS_EN):
        if (base / name).is_file():
            merge(tree, json.loads((base / name).read_text(encoding="utf-8")))
    return resolve_common_references(tree)


#: §1's ``areas`` is realised as this form key (``const.CONF_CREATE_AREAS``);
#: ``climate_override_duration`` is no form key at all — the comfort override
#: is sent without an end time (decision O6) — and stays documented as fixed
#: behaviour. These are the only two spellings the docs carry for the spec
#: instead of repeating it 1:1.
SPEC_TO_CODE_KEYS = {"areas": "create_areas"}


def _section(markdown: str, heading: str) -> str:
    """The body of one ``##`` section of a markdown file, up to the next ``##`` heading."""
    marker = f"\n## {heading}\n"
    start = markdown.find(marker)
    assert start >= 0, f"docs file has no '## {heading}' section"
    rest = markdown[start + len(marker) :]
    end = rest.find("\n## ")
    return rest if end < 0 else rest[:end]


# --------------------------------------------------------------------- actions


@pytest.fixture(scope="module")
def integration_doc() -> str:
    return (DOCS / "integration.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def services() -> dict[str, dict[str, object]]:
    raw = yaml.safe_load((INTEGRATION / "services.yaml").read_text(encoding="utf-8"))
    assert isinstance(raw, dict)
    return raw


@pytest.fixture(scope="module")
def actions_section(integration_doc: str) -> str:
    return _section(integration_doc, "Triggers, conditions and actions")


def test_every_service_is_documented(actions_section: str, services: dict[str, dict[str, object]]) -> None:
    """``docs-actions``: every service of services.yaml is named in the Actions section."""
    for name in services:
        assert f"loxone_miniserver.{name}" in actions_section, f"action loxone_miniserver.{name} is not documented"


def _service_subsection(actions_section: str, name: str) -> str:
    """The documented part of one action: its heading until the next ``####`` heading."""
    start = actions_section.find(f"#### `loxone_miniserver.{name}`")
    if start < 0:
        start = actions_section.find(f"`loxone_miniserver.{name}`")
    assert start >= 0, f"action loxone_miniserver.{name} has no documented part"
    rest = actions_section[start + 1 :]
    end = rest.find("\n#### ")
    return rest if end < 0 else rest[:end]


def test_every_service_field_is_documented(actions_section: str, services: dict[str, dict[str, object]]) -> None:
    """Every field of every service appears in that action's documented part.

    A field dropped from the docs (or added to services.yaml without a docs
    edit) fails here — one of the non-vacuity targets named in the WP-C.9 card.
    """
    for name, definition in services.items():
        fields = definition.get("fields") if isinstance(definition, dict) else None
        if not isinstance(fields, dict):
            continue
        part = _service_subsection(actions_section, name)
        for field in fields:
            assert f"`{field}`" in part, f"field `{field}` of loxone_miniserver.{name} is not documented"


def test_actions_section_carries_the_code200_promise(actions_section: str) -> None:
    """``docs-actions`` content: the receipt-not-proof rule is spelled out."""
    assert "Code 200" in actions_section


# --------------------------------------------------------------------- options


@pytest.fixture(scope="module")
def options_section(integration_doc: str) -> str:
    return _section(integration_doc, "Configuration options")


def _form_option_keys() -> frozenset[str]:
    """Every field key any options-flow step renders, from the English strings."""
    raw = _english_fragment("options.json")
    steps = raw["options"]["step"]
    return frozenset(key for step in steps.values() for key in (step.get("data") or {}))


def _realised_option_keys() -> frozenset[str]:
    """Every option key the options flow can store on main (defaults, step-only and form keys)."""
    from custom_components.loxone_miniserver.compat.takeover import CONF_LEGACY_COMPAT
    from custom_components.loxone_miniserver.const import CONF_EXCLUDED
    from custom_components.loxone_miniserver.options_flow import OPTION_DEFAULTS

    return frozenset(OPTION_DEFAULTS) | {CONF_EXCLUDED, CONF_LEGACY_COMPAT} | _form_option_keys()


def _spec_option_tables() -> tuple[frozenset[str], frozenset[str]]:
    """Parse storage-layout.md §1: (offered keys, dropped keys), from its own tables.

    The first back-ticked word of each table row's first cell is a key. The
    carried table runs to "Dropped keys, with the reason:", the dropped table
    to "New options the platform specs need", the new-keys table to ``## 2.``.
    """
    text = (DOCS / "spec" / "entities" / "storage-layout.md").read_text(encoding="utf-8")

    def keys_between(start: str, end: str) -> set[str]:
        anchor = text.find(start)
        assert anchor >= 0, f"storage-layout.md lost its {start!r} table"
        rest = text[anchor:]
        stop = rest.find(end, len(start))
        keys: set[str] = set()
        for line in rest[: stop if stop >= 0 else len(rest)].splitlines():
            if not line.startswith("|"):
                continue
            first_cell = line.strip().strip("|").split("|")[0]
            keys.update(re.findall(r"`([a-z][a-z_0-9]+)`", first_cell))
        return keys

    offered = keys_between("### Options a takeover carries over", "Dropped keys, with the reason:") | keys_between(
        "New options the platform specs need",
        "\n## 2.",
    )
    dropped = keys_between("Dropped keys, with the reason:", "New options the platform specs need")
    return frozenset(offered), frozenset(dropped)


def test_every_option_key_is_documented(options_section: str) -> None:
    """Every option key of the flow appears in the options section, in code font."""
    for key in _realised_option_keys():
        assert f"`{key}`" in options_section, f"option key `{key}` is not documented"


def test_documented_option_keys_equal_the_spec_list(options_section: str) -> None:
    """The documented key set equals the flow's keys and storage-layout.md §1, and nothing else.

    Both sides are derived: the flow's from ``OPTION_DEFAULTS``, its
    step-only keys and the form keys of ``strings/en/options.json``; §1's
    from its own tables. They differ only through
    :data:`SPEC_TO_CODE_KEYS` (``areas`` → ``create_areas``) and the
    documented fixed knob (``climate_override_duration``). A new option key
    added to the flow, to a form step or to §1 without a docs edit fails
    here; so does a docs key neither the flow nor §1 knows.
    """
    documented = frozenset(re.findall(r"`([a-z][a-z_]+)`", options_section))
    realised = _realised_option_keys()
    spec_offered, spec_dropped = _spec_option_tables()
    spec_via_code = {SPEC_TO_CODE_KEYS.get(key, key) for key in spec_offered}
    assert realised <= documented, f"flow keys missing from the docs: {sorted(realised - documented)}"
    assert spec_via_code <= documented, f"spec keys missing from the docs: {sorted(spec_via_code - documented)}"
    # A documented word that is shaped like one of these option keys must be one of them.
    known = realised | spec_via_code | spec_dropped
    for word in documented:
        shaped_like_option_key = word in spec_offered or word.endswith(
            ("_duration", "_mode", "_format", "_areas", "_scenes", "_subcontrols", "_controls", "_compat", "_excluded")
        )
        assert not shaped_like_option_key or word in known, (
            f"`{word}` looks like an option key but is neither in the flow nor in §1"
        )


def test_documented_options_pages_are_the_flow_steps(options_section: str) -> None:
    """``docs-configuration-parameters`` content: each options step's own title names its page."""
    raw = _english_fragment("options.json")
    steps = {step: data for step, data in raw["options"]["step"].items() if step != "init"}  # init is the menu
    titles = [data["title"] for data in steps.values() if data.get("title")]
    assert len(titles) >= 3
    for title in titles:
        assert title in options_section, f"the options flow has a step titled {title!r} the docs never name"


# ------------------------------------------------------------------ compat.yaml


def _load_generator() -> ModuleType:
    path = REPO_ROOT / "scripts" / "gen_compat.py"
    spec = importlib.util.spec_from_file_location("gen_compat", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["gen_compat"] = module
    spec.loader.exec_module(module)
    return module


compat = _load_generator()


def test_cited_cells_cite_closed_live_checks() -> None:
    """compat.yaml is well-formed and every cited cell cites a *closed* live check.

    ``load_data`` itself refuses a cited (``verified``/``observed``) cell whose
    ids are not in LIVE-CHECKS.md, are not closed (no ``CONFIRMED``/
    ``RESOLVED`` heading), or lack a date — and a ``verified`` cell without a
    firmware. This test runs it and re-checks the citations one by one.
    """
    data = compat.load_data()
    live_checks = (REPO_ROOT / "LIVE-CHECKS.md").read_text(encoding="utf-8")
    closed = compat.closed_live_check_ids()
    checked = 0
    for row in data["rows"]:
        for cell in row["cells"].values():
            if cell["status"] not in compat.CITING_STATUSES:
                continue
            checked += 1
            for citation in cell["live_checks"]:
                assert citation in live_checks, f"{row['generation']}: cited check {citation} is not in LIVE-CHECKS.md"
                assert compat.LIVE_CHECK_ID.match(citation), f"{row['generation']}: {citation} is not an id shape"
                assert citation in closed, f"{row['generation']}: cited check {citation} is not CONFIRMED/RESOLVED"
            assert cell["date"], f"{row['generation']}: a cited cell needs the check's date"
            if cell["status"] == "verified":
                assert row.get("firmware"), f"{row['generation']}: a verified cell needs the firmware it ran against"
    assert checked >= 1, "compat.yaml lost its cited rows"


def test_first_matrix_column_is_the_hacs_floor() -> None:
    """The oldest HA column is derived from ``hacs.json``, never hand-typed."""
    assert compat.load_data()["ha_versions"][0] == compat.ha_floor()


def test_committed_compatibility_page_is_current() -> None:
    """No hand edits, no stale page: exactly what ``gen_compat.py --check`` demands."""
    assert compat.PAGE.read_text(encoding="utf-8") == compat.render()


def test_gen_compat_check_is_clean() -> None:
    """``gen_compat.py --check`` exits 0 on the committed tree (the CI invocation)."""
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "gen_compat.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
    )
    assert result.returncode == 0, result.stdout + result.stderr


# ------------------------------------------------------------- migration guide


def _scan_section(guide: str) -> str:
    """The scanner's own table: ``## 4`` up to the self-check table that follows it."""
    start = guide.find("## 4. What you must update")
    assert start >= 0, "the migration guide lost its section 4"
    rest = guide[start:]
    end = rest.find("### Also check yourself")
    return rest if end < 0 else rest[:end]


def test_migration_guide_names_every_scanned_event_type() -> None:
    """Every legacy bus event the C.5 scanner matches appears in the migration guide.

    The event list is imported from the scanner (``LEGACY_EVENT_TYPES`` and
    ``LEGACY_FIRED_EVENTS``, ``takeover/scanner.py``), so a new scanned event
    without a guide line fails here — the third non-vacuity target of the card.
    """
    from custom_components.loxone_miniserver.compat.takeover import scanner

    guide = (DOCS / "migration.md").read_text(encoding="utf-8")
    for event_type in sorted(scanner.LEGACY_EVENT_TYPES | scanner.LEGACY_FIRED_EVENTS):
        assert event_type in guide, f"the migration guide never mentions the legacy event {event_type!r}"


def test_migration_guide_covers_every_finding_kind() -> None:
    """The scanner's own table has a row for every ``FindingKind`` the scanner reports.

    The kinds are imported (``takeover/scanner.py``); a guide row carries its
    kind as an HTML comment (``<!-- kind:service -->``). A new finding kind
    without a guide row fails here (review T1).
    """
    from custom_components.loxone_miniserver.compat.takeover import scanner

    scan = _scan_section((DOCS / "migration.md").read_text(encoding="utf-8"))
    for kind in scanner.FindingKind:
        assert f"<!-- kind:{kind.value} -->" in scan, (
            f"the migration guide's scan table has no row for the scanner's {kind.value!r} finding kind"
        )


def test_migration_guide_names_every_other_scanned_pattern() -> None:
    """The scanner's other pattern families all have a scan-table line, with exact needles.

    The needles are back-tick-delimited and scoped to the scan table, so a
    substring match elsewhere in the guide cannot keep a deleted row alive
    (review T2): the service domain prefix, ``group.loxone_`` references, the
    ``integration_entities('loxone')`` template call, the YAML
    ``platform: loxone`` block, the dropped ``platform`` attribute, the
    sun-automation select values (``FindingKind.SELECT_OPTION`` maps the old
    ``Off``/``Auto``/``Shade`` to the new keys) and the compat payload key.
    The logger key lives in the self-check table below the scan table and is
    checked against the whole guide.
    """
    guide = (DOCS / "migration.md").read_text(encoding="utf-8")
    scan = _scan_section(guide)
    required = {
        "legacy service domain prefix": "`loxone.*`",
        "auto-created group": "`group.loxone_",
        "legacy event loxone_event": "`loxone_event`",
        "legacy event loxone_nfc_auth": "`loxone_nfc_auth`",
        "self-fired event loxone_send": "`loxone_send`",
        "self-fired event loxone_send_secured": "`loxone_send_secured`",
        "device triggers": "device trigger",
        "template helper": "integration_entities('loxone')",
        "YAML platform block": "platform: loxone",
        "legacy platform attribute": "`platform` state attribute",
        "sun select old value Off": "`Off`",
        "sun select old value Auto": "`Auto`",
        "sun select old value Shade": "`Shade`",
        "sun select new values": "`off`, `auto` and `shade`",
        "compat payload key": "`entry_id`",
        "NFC credential state": "lastcode",
    }
    for what, needle in required.items():
        assert needle in scan, f"the migration guide's scan table does not cover {what} ({needle!r})"
    assert "`custom_components.loxone`" in guide, "the guide lost the old logger key"


# ------------------------------------------------------------ docs-* content


@pytest.fixture(scope="module")
def intro(integration_doc: str) -> str:
    """Everything before the first ``##`` section: title, blurb, use cases."""
    end = integration_doc.find("\n## ")
    return integration_doc if end < 0 else integration_doc[:end]


def test_rule_high_level_description(intro: str) -> None:
    """``docs-high-level-description``: the intro names the product, links Loxone and the protocol."""
    assert "loxone.com" in intro
    assert len(intro) >= 400, "the high-level description is empty"


def test_rule_use_cases(intro: str) -> None:
    """``docs-use-cases``: a real list of use cases, not a stub."""
    bullets = [line for line in intro.splitlines() if line.startswith("- **")]
    assert len(bullets) >= 5, "the use-case list has fewer than five entries"


def test_rule_supported_devices(integration_doc: str) -> None:
    """``docs-supported-devices``: the four Miniserver generations and the firmware floor."""
    section = _section(integration_doc, "Supported devices")
    for generation in ("Gen 1", "Gen 2", "Go", "Compact"):
        assert generation in section, f"generation {generation!r} is not covered"
    assert "10.2" in section


def test_rule_unsupported_devices(integration_doc: str) -> None:
    """``docs-supported-devices`` half two: unsupported types are explained, not hidden."""
    section = _section(integration_doc, "Unsupported devices")
    assert "supported-controls.md" in section
    assert "diagnostic sensor" in section


def test_rule_installation_instructions(integration_doc: str) -> None:
    """``docs-installation-instructions``: numbered prerequisites."""
    section = _section(integration_doc, "Prerequisites")
    for step in ("1.", "2.", "3."):
        assert step in section, f"prerequisite step {step} is missing"


def test_rule_installation_parameters(integration_doc: str) -> None:
    """``docs-installation-parameters``: every field of the user step, titled as the flow titles it."""
    section = _section(integration_doc, "Configuration")
    rendered = _english_fragment("config.json")
    user_data = rendered["config"]["step"]["user"]["data"]
    for label in user_data.values():
        assert str(label) in section, f"the config flow field {label!r} is not documented"
    for seam in ("DHCP", "Reauth", "Reconfigure", "Take over"):
        assert seam in section


def test_rule_supported_functions(integration_doc: str) -> None:
    """``docs-supported-functions``: a per-platform table pointing at the generated control list."""
    section = _section(integration_doc, "Supported functionality")
    assert "supported-controls.md" in section
    rows = [line for line in section.splitlines() if line.startswith("| ") and " | " in line[2:]]
    assert len(rows) >= 12, "the platform table shrank"


def test_rule_examples(integration_doc: str, services: dict[str, dict[str, object]]) -> None:
    """``docs-examples``: at least three real YAML automations; our own actions exist."""
    section = _section(integration_doc, "Examples")
    blocks = re.findall(r"```yaml\n(.*?)```", section, re.DOTALL)
    assert len(blocks) >= 3, "the Examples section has fewer than three YAML blocks"
    used_ours: set[str] = set()
    for block in blocks:
        assert "triggers:" in block, "an example YAML has no triggers"
        assert "actions:" in block, "an example YAML has no actions"
        for action in re.findall(r"action: ([a-z_][a-z_0-9.]*)", block):
            domain, _, name = action.partition(".")
            if domain == "loxone_miniserver":
                assert name in services, f"the example calls loxone_miniserver.{name}, services.yaml does not define it"
                used_ours.add(name)
    assert used_ours, "no example uses one of the integration's own actions"


def test_rule_data_update(integration_doc: str) -> None:
    """``docs-data-update``: the numbers are the library's tuning constants, not prose."""
    from aioloxone.transport import tuning

    section = _section(integration_doc, "Data updates")
    assert f"{tuning.KEEPALIVE_INTERVAL:.0f} seconds" in section, "the keepalive interval drifted from the library"
    assert f"{tuning.READ_TIMEOUT:.0f} seconds" in section, "the read timeout drifted from the library"
    assert tuning.BACKOFF_CAP_SECONDS == 300.0
    assert tuning.BACKOFF_BASE_SECONDS == 1.0
    assert "one second" in section, "the backoff base drifted"
    assert "five-minute cap" in section, "the backoff cap drifted"
    assert f"between {tuning.JITTER_MIN:g} and {tuning.JITTER_MAX:g}" in section, "the reconnect jitter drifted"


def test_rule_known_limitations(integration_doc: str) -> None:
    """``docs-known-limitations``: real bullets that say what hardware evidence each waits for.

    Audit M7: the user page names no internal ids, so the rule is the plain
    wording; ``LIVE-CHECKS.md`` carries the ``LC-<n>`` references.
    """
    section = _section(integration_doc, "Known limitations")
    bullets = [line for line in section.splitlines() if line.startswith("- **")]
    assert len(bullets) >= 8, f"the Known limitations list shrank to {len(bullets)} bullets"
    waiting = re.findall(r"live check|hardware check|open live checks|not offered until", section, re.IGNORECASE)
    assert len(waiting) >= 5, "the limitations no longer say which live check each one waits for"
    assert not re.findall(r"`(?:F#\d+|LC-[A-Za-z0-9.]+-\d+|CG-[A-Z0-9-]+|WP-[A-Z0-9.]+)`", integration_doc), (
        "the user page names an internal check or work-package id"
    )
    assert "10.2" in section


def test_rule_troubleshooting(integration_doc: str) -> None:
    """``docs-troubleshooting``: the close codes a user meets and both logger keys are there."""
    section = _section(integration_doc, "Troubleshooting")
    for needle in ("4003", "4006", "4008", "custom_components.loxone_miniserver", "aioloxone", "Download diagnostics"):
        assert needle in section, f"the troubleshooting table lost {needle!r}"


def test_rule_removal_instructions(integration_doc: str) -> None:
    """``docs-removal-instructions``: says what is removed and what stays (user, token)."""
    section = _section(integration_doc, "Removing the integration")
    assert "Loxone user" in section
    assert "token" in section
    assert "rollback" in section, "the removal notes lost the pointer to the rollback"


# ------------------------------------------------------------------ mkdocs run


def test_mkdocs_build_strict() -> None:
    """``mkdocs build --strict`` passes; skipped here when mkdocs is not installed.

    The docs dependencies deliberately live outside the frozen lock (the lock
    and ``pyproject.toml`` are owner-only paths, finding J-3; the group needs
    the owner change in the WP-C.9 report §7.1), so this suite runs the build
    only when mkdocs happens to be importable — install the docs tools
    locally (``uvx --with 'mkdocs<2' --with 'mkdocs-material~=9.2' mkdocs
    build --strict``, or ``--with`` into this venv) to make it run.
    """
    pytest.importorskip(
        "mkdocs",
        reason=(
            "mkdocs is not installed in this environment; run the build with the docs tools "
            "(uvx --with 'mkdocs<2' --with 'mkdocs-material~=9.2' mkdocs build --strict) — "
            "the docs dependency group needs the owner-only pyproject/uv.lock change (WP-C.9 report §7.1)"
        ),
    )
    result = subprocess.run(
        [sys.executable, "-m", "mkdocs", "build", "--strict"],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
    )
    assert result.returncode == 0, result.stdout + result.stderr
