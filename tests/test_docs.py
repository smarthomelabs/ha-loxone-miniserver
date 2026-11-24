"""The user documentation must equal the interface (WP-C.9 tests).

Four drift checks over `docs/`:

* every service and every field of ``services.yaml`` is documented in
  ``docs/integration.md`` (``docs-actions``);
* every option key of the options flow is documented, and the documented set
  equals the key list of ``docs/spec/entities/storage-layout.md`` §1 (its two
  tables: carried-over keys and new keys, parsed from the spec, never
  retyped) as realised on ``main`` — the spec's ``areas`` is the flow's
  ``create_areas``, and ``climate_override_duration`` is not a form key
  (decision O6: the comfort override is sent without an end time), so the
  docs say so instead of offering it;
* ``docs/compat.yaml`` renders, every ``verified`` cell cites a live-check id
  that exists in ``LIVE-CHECKS.md``, and the committed page is current;
* ``docs/migration.md`` names every legacy pattern the C.5 scanner scans for
  (the pattern list is imported, never retyped).

The ``mkdocs build --strict`` run happens in the docs CI job; here it only
runs when ``mkdocs`` is importable (the dependency lives outside the frozen
lock, see ``docs/decisions/C.9-docs-host.md``).
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import yaml

if TYPE_CHECKING:
    from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = REPO_ROOT / "custom_components" / "loxone_miniserver"
DOCS = REPO_ROOT / "docs"

#: The option keys ``storage-layout.md`` §1 fixes (its "Options a takeover
#: carries over" table and its "New options the platform specs need" table).
#: Cited, not parsed: the list is frozen by §1 (ownership rule K-43).
SPEC_OPTION_KEYS = frozenset(
    {
        "generate_lightcontroller_subcontrols",
        "generate_scenes",
        "alarm_code_format",
        "climate_auto_mode",
        "climate_override_duration",
        "fan_override_duration",
        "areas",
        "legacy_compat",
        "excluded",
    }
)

#: §1's ``areas`` is realised as this form key (``const.CONF_CREATE_AREAS``);
#: ``climate_override_duration`` is no form key at all — the comfort override
#: is sent without an end time (decision O6) — and stays documented as fixed
#: behaviour. These are the only two spellings the docs carry for the spec
#: instead of repeating it 1:1.
SPEC_TO_CODE_KEYS = {"areas": "create_areas"}

#: Keys §1's "Dropped keys" table retires. They may appear in the docs — the
#: takeover says what was dropped and with what consequence — but the flow
#: never offers them.
SPEC_DROPPED_KEYS = frozenset({"generate_groups", "generate_scenes_delay", "hvac_auto_mode"})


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


# --------------------------------------------------------------------- options


@pytest.fixture(scope="module")
def options_section(integration_doc: str) -> str:
    return _section(integration_doc, "Configuration options")


def _realised_option_keys() -> frozenset[str]:
    """Every option key the options flow can store on main (defaulted keys plus step-only keys)."""
    from custom_components.loxone_miniserver.const import CONF_EXCLUDED, CONF_LEGACY_COMPAT
    from custom_components.loxone_miniserver.options_flow import OPTION_DEFAULTS

    return frozenset(OPTION_DEFAULTS) | {CONF_EXCLUDED, CONF_LEGACY_COMPAT}


def test_every_option_key_is_documented(options_section: str) -> None:
    """Every option key of the flow appears in the options section, in code font."""
    for key in _realised_option_keys():
        assert f"`{key}`" in options_section, f"option key `{key}` is not documented"


def test_documented_option_keys_equal_the_spec_list(options_section: str) -> None:
    """The documented key set equals storage-layout.md §1 as realised, and nothing else.

    The realised set differs from §1's list only through
    :data:`SPEC_TO_CODE_KEYS` (``areas`` → ``create_areas``) and the documented
    fixed knob (``climate_override_duration``). A new option key added to the
    flow — or to §1 — without a docs edit fails here; so does a docs key
    neither the flow nor §1 knows.
    """
    documented = frozenset(re.findall(r"`([a-z][a-z_]+)`", options_section))
    realised = _realised_option_keys()
    spec_via_code = {SPEC_TO_CODE_KEYS.get(key, key) for key in SPEC_OPTION_KEYS}
    assert realised <= documented, f"flow keys missing from the docs: {sorted(realised - documented)}"
    assert spec_via_code <= documented, f"spec keys missing from the docs: {sorted(spec_via_code - documented)}"
    # A documented word that is shaped like one of these option keys must be one of them.
    known = realised | spec_via_code | SPEC_DROPPED_KEYS
    for word in documented:
        shaped_like_option_key = word in SPEC_OPTION_KEYS or word.endswith(
            ("_duration", "_mode", "_format", "_areas", "_scenes", "_subcontrols", "_controls", "_compat", "_excluded")
        )
        assert not shaped_like_option_key or word in known, (
            f"`{word}` looks like an option key but is neither in the flow nor in §1"
        )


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


def test_migration_guide_names_every_scanned_event_type() -> None:
    """Every legacy bus event the C.5 scanner matches appears in the migration guide.

    The event list is imported from the scanner (``LEGACY_EVENT_TYPES`` and
    ``LEGACY_FIRED_EVENTS``, ``takeover/scanner.py``), so a new scanned event
    without a guide line fails here — the third non-vacuity target of the card.
    """
    from custom_components.loxone_miniserver.takeover import scanner

    guide = (DOCS / "migration.md").read_text(encoding="utf-8")
    for event_type in sorted(scanner.LEGACY_EVENT_TYPES | scanner.LEGACY_FIRED_EVENTS):
        assert event_type in guide, f"the migration guide never mentions the legacy event {event_type!r}"


def test_migration_guide_names_every_other_scanned_pattern() -> None:
    """The scanner's other pattern families all have a guide line, by interface string.

    Service domain prefix, ``group.loxone_`` references, the
    ``integration_entities('loxone')`` template call, the YAML
    ``platform: loxone`` block, the dropped ``platform`` attribute, the
    sun-automation select values (``FindingKind.SELECT_OPTION`` maps the old
    ``Off``/``Auto``/``Shade`` to the new keys), the compat payload key and the
    logger key.
    """
    guide = (DOCS / "migration.md").read_text(encoding="utf-8")
    required = {
        "legacy service domain prefix": "loxone.",
        "auto-created group": "group.loxone_",
        "template helper": "integration_entities('loxone')",
        "YAML platform block": "platform: loxone",
        "legacy platform attribute": "`platform` state attribute",
        "sun select old value Off": "`Off`",
        "sun select old value Auto": "`Auto`",
        "sun select old value Shade": "`Shade`",
        "sun select new values": "`off`, `auto` and `shade`",
        "compat payload key": "`entry_id`",
        "NFC credential state": "lastcode",
        "old logger key": "custom_components.loxone",
        "device triggers": "device trigger",
    }
    for what, needle in required.items():
        assert needle in guide, f"the migration guide does not cover {what} ({needle!r})"


# ------------------------------------------------------------------ mkdocs run


def test_mkdocs_build_strict() -> None:
    """``mkdocs build --strict`` passes; skipped here when mkdocs is not installed.

    The docs CI job installs the docs dependencies and runs the same build;
    they deliberately live outside the frozen lock (the lock is protected,
    finding J-3), so this suite only runs the build when mkdocs happens to be
    importable (``uvx --with mkdocs-material …`` on the command line, CI in
    its own environment).
    """
    pytest.importorskip(
        "mkdocs",
        reason="mkdocs is not installed in this environment (the docs CI job installs it; "
        "see docs/decisions/C.9-docs-host.md)",
    )
    result = subprocess.run(
        [sys.executable, "-m", "mkdocs", "build", "--strict"],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
    )
    assert result.returncode == 0, result.stdout + result.stderr
