#!/usr/bin/env python3
"""Write one core pull request's file subset into a Home Assistant core checkout (WP-P.21).

Core plan section 1.1: a file not yet merged in core has this repository as its
source, and this script writes it into a core checkout. Which files belong to
which pull request is ``docs/core/export-map.yaml`` (plan section 3); an export
for PR ``n`` is cumulative over the rows ``1..n``.

What it writes under ``<dest>/homeassistant/components/loxone_miniserver/``:

* the row files of ``integration/loxone_miniserver/``, with their scheduled cuts;
* ``manifest.json``, the core variant (plan 2.1): no ``version``, no
  ``issue_tracker``, the core documentation URL, ``loggers: ["aioloxone"]``,
  ``quality_scale`` set to the row's tier, and keys the map schedules for a
  later PR (``dhcp`` from PR 2) left out;
* ``strings.json`` reduced to the keys the exported files use (plan 2.4), and a
  check that every translation key those files use resolves in it: literals,
  module constants, ``Literal`` type aliases on a helper's parameter, the
  literal arguments at every call site of such a helper, local variables, and
  for keys the code computes (an f-string over an enum, an attribute) the key
  set the map declares under ``computed_translation_keys``; a key the exporter
  cannot resolve is an error, not a note;
* ``icons.json`` reduced to the entity keys and actions that survive, when any remain;
* ``quality_scale.yaml`` for that PR (plan 2.7): a rule is ``done`` or
  ``exempt`` only when a row up to ``n`` claims it, every other rule ``todo``,
  and ``brands`` stays ``todo`` until the map says the brands PR merged. A
  ``done`` claim is written ``done`` only when the code and tests it names are
  in the export (a test rule needs exported tests); an action exemption only
  while the export registers no action. Otherwise the rule is written ``todo``
  with a warning, and an export whose tier has unmet rules says it is not ready;
* when ``strict-typing`` is ``done``, the domain's line in core's
  ``.strict-typing`` (removed again for an export without it);
* never ``brand/`` or ``translations/`` (custom build only).

And under ``<dest>/tests/components/loxone_miniserver/`` the row's tests from
the map's ``tests_source``. Both target directories are replaced as a whole, so
the checkout holds exactly the subset.

It fails loudly (exit 1, nothing written) when an exported file imports
custom-only code (``compat``, ``takeover``, ``legacy_compat``, any module only
``custom/overlay/`` has, or this integration by an absolute name), when an
exported test does (tests may import ``homeassistant.components.<domain>``, never
``custom_components`` or the custom test plugin), when a row
file imports a module of a later row (``--with-closure`` adds those instead and
lists them), when a translation key does not resolve, or when a claimed
``done`` rule is not ``done`` in the repository's own ``quality_scale.yaml``.

Usage::

    uv run --frozen python scripts/export_core.py --pr 1                 # list only
    uv run --frozen python scripts/export_core.py --pr 1 --dest ../core  # write
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from scripts.feature_markers import FEATURE_MARKER, fallback_statements  # noqa: E402
from scripts.feature_markers import source_span as _span  # noqa: E402

DEFAULT_MAP = Path("docs") / "core" / "export-map.yaml"
CORE_TREE = Path("integration")
OVERLAY = Path("custom") / "overlay"

MANIFEST = "manifest.json"
STRINGS = "strings.json"
ICONS = "icons.json"
QUALITY_SCALE = "quality_scale.yaml"
SERVICES_YAML = "services.yaml"
#: Generated for every PR, never listed in a row.
GENERATED = (MANIFEST, STRINGS, ICONS, QUALITY_SCALE)
#: Custom build only (plan 1.3): a row naming one of these is an error.
CUSTOM_ONLY_PREFIXES = ("brand/", "translations/")
#: Module roots that are custom-only whether or not a tree has them (plan 1.3, P.20).
CUSTOM_ONLY_ROOTS = frozenset({"compat", "takeover", "legacy_compat"})
#: Imported names that only the custom build defines.
CUSTOM_ONLY_NAMES = re.compile(r"legacy_compat|LEGACY_COMPAT|takeover|TAKEOVER", re.IGNORECASE)
#: Absolute spellings of this integration; core-bound code imports itself relatively.
ABSOLUTE_SELF = ("custom_components", "homeassistant.components.{domain}", "{domain}")
_INTERNAL_REFERENCE = re.compile(
    r"(?-i:\b[A-Z][.-]\d+\b)|"
    r"\b(?:WP-|P\.\d|R\d §|D-\d|takeover|legacy|overlay|custom build|custom_components|PyLoxone)|§\d|\.md\b",
    re.IGNORECASE,
)
_REFERENCE_EXCEPTIONS = {
    "component/climate.py": {
        # Error keys for writes on the older IRoomController generation.
        'translation_key="legacy_room_controller_unverified",',
        'translation_domain=DOMAIN, translation_key="legacy_target_index_unknown"',
        # Schema key for that controller generation.
        'key="legacy_room_controller",',
    },
    "component/strings.json": {
        # Definitions for the IRoomController error keys above.
        '"legacy_room_controller_unverified": {',
        '"legacy_target_index_unknown": {',
    },
}
#: Manifest order hassfest expects: these first, the rest sorted.
MANIFEST_HEAD = ("domain", "name")
#: ``strings.json`` sections that belong to one module: dropped when it is not exported.
SECTION_OWNER = {
    "config": "config_flow.py",
    "options": "options_flow.py",
    "config_subentries": "subentry_flow.py",
    "services": "services.py",
    "system_health": "system_health.py",
}
#: Flow sub-sections whose children are keyed by an identifier the code names.
FLOW_KEYED = frozenset({"step", "error", "abort", "progress", "create_entry"})
#: ``config``/``options`` children that are keyed strings: kept only while the exported code names them.
KEYED_PLAIN = frozenset({"flow_title"})
#: Home Assistant flow helpers that abort with a fixed reason the code never spells out.
IMPLIED_KEYS = {
    "_abort_if_unique_id_configured": frozenset({"already_configured"}),
    "_abort_if_unique_id_mismatch": frozenset({"unique_id_mismatch"}),
}
#: Literals the code spells whose presence justifies a key it never spells: a step that sets
#: ``context["title_placeholders"]`` is what makes ``config.flow_title`` the shown title.
IMPLIED_LITERALS = {"title_placeholders": frozenset({"flow_title"})}
#: Data files a module cannot work without; a closure that adds the module adds them.
COMPANIONS = {"services.py": SERVICES_YAML}
#: Rules that a PR without core tests cannot honestly claim, and the test they need by default.
TEST_RULES: dict[str, str | None] = {"config-flow-test-coverage": "test_config_flow.py", "test-coverage": None}
#: Rules whose ``exempt`` ("adds no actions") holds only while the export registers no action.
ACTION_RULES = frozenset({"action-setup", "action-exceptions", "docs-actions"})
#: Rules no core test proves (documentation, metadata, typing, constants); every other
#: ``done`` claim in the map names its tests (pinned by the map test).
NO_TEST_RULES = frozenset(
    {
        "appropriate-polling",
        "async-dependency",
        "brands",
        "common-modules",
        "dependency-transparency",
        "icon-translations",
        "inject-websession",
        "integration-owner",
        "parallel-updates",
        "strict-typing",
        "test-coverage",
    }
)
STRICT_TYPING_FILE = ".strict-typing"
#: Imports a core test must never make (custom build or the discontinued custom test plugin).
CUSTOM_TEST_MODULES = ("custom_components", "pytest_homeassistant_custom_component")
QUALITY_STATUSES = frozenset({"done", "todo", "exempt"})
TIERS = ("bronze", "silver", "gold", "platinum")
_PLACEHOLDER = re.compile(r"\[%key:component::(?P<domain>[a-z0-9_]+)::(?P<path>[^%]+)%\]")
_TIER_HEADER = re.compile(r"^\s*#\s*(Bronze|Silver|Gold|Platinum)\b")
_RULE_LINE = re.compile(r"^  ([a-z][a-z-]+):")


class ExportError(Exception):
    """The export cannot be written; every problem is listed."""

    def __init__(self, problems: list[str]) -> None:
        """Keep the full problem list for the caller."""
        super().__init__("\n".join(problems))
        self.problems = problems


# --- export map -----------------------------------------------------------------


@dataclass(frozen=True, slots=True, kw_only=True)
class Claim:
    """One quality-scale claim of a row: status, optional comment, and the evidence it rests on."""

    status: str
    comment: str | None = None
    files: tuple[str, ...] = ()
    tests: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class ComputedKeys:
    """Keys a computed ``translation_key`` expression can take (``computed_translation_keys``)."""

    module: str
    expression: str
    section: str
    keys: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class PrRow:
    """One row of plan section 3 as the exporter needs it."""

    number: int
    title: str
    tier: str | None
    files: tuple[str, ...]
    tests: tuple[str, ...]
    quality_scale: dict[str, Claim]
    merged: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class Registrations:
    """A module that holds one line per module, so a partial file set must cut it (``registrations``)."""

    module: str
    tuples: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class StringsOverride:
    """A ``strings.json`` text one range of pull requests rewrites (a promise a later row ships)."""

    key: tuple[str, ...]
    until: int
    value: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ExportMap:
    """``docs/core/export-map.yaml``, validated."""

    domain: str
    tests_source: str
    documentation: str
    brands_merged: bool
    manifest_keys_from: dict[str, int]
    manifest_drop: tuple[str, ...]
    loggers: tuple[str, ...]
    prs: dict[int, PrRow]
    guard_through: int = 0
    computed_keys: tuple[ComputedKeys, ...] = ()
    entity_platforms: dict[str, str] = field(default_factory=dict)
    registrations: Registrations | None = None
    members_from: dict[str, dict[str, int]] = field(default_factory=dict)
    strings_overrides: tuple[StringsOverride, ...] = ()

    def rows(self, pr: int) -> list[PrRow]:
        """The rows an export for ``pr`` covers, in order."""
        if pr not in self.prs:
            raise ExportError([f"PR {pr} is not in the export map (rows: {min(self.prs)}..{max(self.prs)})"])
        return [self.prs[n] for n in sorted(self.prs) if n <= pr]

    def files(self, pr: int) -> list[str]:
        """Row files of PRs ``1..pr``, in map order."""
        return [name for row in self.rows(pr) for name in row.files]

    def tests(self, pr: int) -> list[str]:
        """Row tests of PRs ``1..pr``, in map order."""
        return [name for row in self.rows(pr) for name in row.tests]

    def tier(self, pr: int) -> str | None:
        """The last tier a row up to ``pr`` declares."""
        tiers = [row.tier for row in self.rows(pr) if row.tier]
        return tiers[-1] if tiers else None

    def claims(self, pr: int) -> dict[str, Claim]:
        """Quality-scale claims of rows ``1..pr``; a later row overrides an earlier one."""
        merged: dict[str, Claim] = {}
        for row in self.rows(pr):
            merged.update(row.quality_scale)
        return merged


def _claim(rule: str, value: Any, where: str) -> Claim:
    if isinstance(value, str):
        return _checked(Claim(status=value), rule, where, bare=True)
    if isinstance(value, dict) and set(value) <= {"status", "comment", "files", "tests"} and "status" in value:
        claim = Claim(
            status=value["status"],
            comment=value.get("comment"),
            files=tuple(value.get("files") or ()),
            tests=tuple(value.get("tests") or ()),
        )
        return _checked(claim, rule, where, bare=False)
    raise ExportError([f"{where}: quality_scale.{rule} must be a status or {{status, comment, files, tests}}"])


def _checked(claim: Claim, rule: str, where: str, *, bare: bool) -> Claim:
    if claim.status not in QUALITY_STATUSES:
        raise ExportError([f"{where}: quality_scale.{rule} has unknown status {claim.status!r}"])
    if claim.status == "exempt" and not claim.comment and not bare:
        raise ExportError([f"{where}: quality_scale.{rule} is exempt without a comment"])
    return claim


def _computed_keys(raw: Any, path: Path) -> tuple[ComputedKeys, ...]:
    entries = []
    for item in raw or ():
        if not isinstance(item, dict) or set(item) != {"module", "expression", "section", "keys"}:
            raise ExportError(
                [f"{path.name}: computed_translation_keys entries need module, expression, section, keys"]
            )
        entries.append(
            ComputedKeys(
                module=item["module"],
                expression=item["expression"],
                section=item["section"],
                keys=tuple(item["keys"]),
            )
        )
    return tuple(entries)


def _registrations(raw: Any, prs: dict[int, PrRow], path: Path) -> Registrations | None:
    """The registrations module and its tuples, both required once the key is there."""
    if raw is None:
        return None
    if not isinstance(raw, dict) or set(raw) != {"module", "tuples"}:
        raise ExportError([f"{path.name}: registrations needs module and tuples"])
    module, tuples = raw["module"], raw["tuples"]
    if not isinstance(module, str) or not isinstance(tuples, list) or not tuples:
        raise ExportError(
            [f"{path.name}: registrations.module is a file name and registrations.tuples a non-empty list"]
        )
    if module not in {name for row in prs.values() for name in row.files}:
        raise ExportError([f"{path.name}: registrations.module {module} is not a file of any row"])
    return Registrations(module=module, tuples=tuple(tuples))


def _members_from(raw: Any, prs: dict[int, PrRow], path: Path) -> dict[str, dict[str, int]]:
    """Members a module carries only from a given PR on, validated against the rows."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ExportError([f"{path.name}: members_from is a mapping of file to member to PR"])
    known = {name for row in prs.values() for name in row.files}
    scheduled: dict[str, dict[str, int]] = {}
    for name, members in raw.items():
        if name not in known:
            raise ExportError([f"{path.name}: members_from names {name}, which is not a file of any row"])
        if not isinstance(members, dict) or not members:
            raise ExportError([f"{path.name}: members_from.{name} is a mapping of member to PR"])
        for member, first in members.items():
            if not isinstance(first, int) or first not in prs:
                raise ExportError([f"{path.name}: members_from.{name}.{member} needs a PR number of a row"])
        scheduled[name] = dict(members)
    return scheduled


def _strings_overrides(raw: Any, prs: dict[int, PrRow], path: Path) -> tuple[StringsOverride, ...]:
    """Texts a range of PRs rewrites: key path, last row carrying the rewrite, new text."""
    overrides: list[StringsOverride] = []
    for item in raw or ():
        if not isinstance(item, dict) or not {"key", "until", "text"} <= set(item):
            raise ExportError([f"{path.name}: strings_overrides entries need key, until, text"])
        key = item["key"]
        if not isinstance(key, list) or not key or not all(isinstance(part, str) for part in key):
            raise ExportError([f"{path.name}: strings_overrides key must be a non-empty list of strings"])
        if not isinstance(item["until"], int) or item["until"] not in prs:
            raise ExportError([f"{path.name}: strings_overrides needs an integer until naming a row"])
        if not isinstance(item["text"], str):
            raise ExportError([f"{path.name}: strings_overrides needs a text"])
        overrides.append(StringsOverride(key=tuple(key), until=item["until"], value=item["text"]))
    return tuple(overrides)


def load_map(path: Path) -> ExportMap:  # noqa: C901 - one validation ladder, each branch one map rule
    """Read and validate the export map."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("prs"), dict) or not data["prs"]:
        raise ExportError([f"{path}: needs a mapping with a non-empty 'prs' mapping"])
    problems: list[str] = []
    guard_through = data.get("guard_through", 0)
    if not isinstance(guard_through, int) or isinstance(guard_through, bool) or guard_through < 0:
        problems.append(f"{path.name}: guard_through must be a non-negative row number")
    prs: dict[int, PrRow] = {}
    seen: dict[str, int] = {}
    for number, raw in data["prs"].items():
        where = f"{path.name}: PR {number}"
        if not isinstance(number, int) or not isinstance(raw, dict):
            problems.append(f"{where}: rows are keyed by PR number and hold a mapping")
            continue
        files = tuple(raw.get("files") or ())
        for name in files:
            if name in GENERATED:
                problems.append(f"{where}: {name} is generated for every PR; do not list it")
            if name.startswith(CUSTOM_ONLY_PREFIXES):
                problems.append(f"{where}: {name} is custom-only (brand/, translations/)")
            if name in seen:
                problems.append(f"{where}: {name} is already a file of PR {seen[name]}")
            seen.setdefault(name, number)
        tier = raw.get("tier")
        if tier is not None and tier not in TIERS:
            problems.append(f"{where}: unknown tier {tier!r}")
        qs = raw.get("quality_scale") or {}
        try:
            claims = {rule: _claim(rule, value, where) for rule, value in qs.items()}
        except ExportError as err:
            problems.extend(err.problems)
            claims = {}
        prs[number] = PrRow(
            number=number,
            title=str(raw.get("title", "")),
            tier=tier,
            files=files,
            tests=tuple(raw.get("tests") or ()),
            quality_scale=claims,
            merged=bool(raw.get("merged", False)),
        )
    if problems:
        raise ExportError(problems)
    return ExportMap(
        domain=data["domain"],
        tests_source=data.get("tests_source", f"tests_core/{data['domain']}"),
        documentation=data.get("documentation", f"https://www.home-assistant.io/integrations/{data['domain']}"),
        brands_merged=bool(data.get("brands_merged", False)),
        manifest_keys_from=dict(data.get("manifest_keys_from") or {}),
        manifest_drop=tuple(data.get("manifest_drop") or ("version", "issue_tracker")),
        loggers=tuple(data.get("manifest_loggers") or ("aioloxone",)),
        prs=prs,
        guard_through=guard_through,
        computed_keys=_computed_keys(data.get("computed_translation_keys"), path),
        entity_platforms=dict(data.get("entity_platforms") or {}),
        registrations=_registrations(data.get("registrations"), prs, path),
        members_from=_members_from(data.get("members_from"), prs, path),
        strings_overrides=_strings_overrides(data.get("strings_overrides"), prs, path),
    )


# --- module analysis -------------------------------------------------------------


@dataclass(slots=True)
class ImportRef:
    """One import statement of a module, resolved inside the integration package."""

    lineno: int
    module: str | None
    names: tuple[str, ...]
    level: int
    type_checking: bool = False
    targets: tuple[str, ...] = ()
    #: The statement's ``(name, asname)`` pairs, as written.
    pairs: tuple[tuple[str, str | None], ...] = ()


@dataclass(slots=True)
class ModuleInfo:
    """What the exporter needs to know about one ``.py`` file."""

    name: str
    imports: list[ImportRef] = field(default_factory=list)
    literals: set[str] = field(default_factory=set)
    prefixes: set[str] = field(default_factory=set)
    used_names: set[str] = field(default_factory=set)
    constants: dict[str, str] = field(default_factory=dict)
    top_level_literals: dict[str, set[str]] = field(default_factory=dict)
    tree: ast.Module | None = None


def _docstring_nodes(tree: ast.Module) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                ids.add(id(body[0].value))
    return ids


def _type_checking_imports(tree: ast.Module) -> set[int]:
    """Imports under ``if TYPE_CHECKING:``: no runtime need, but mypy and pylint still resolve them."""
    ids: set[int] = set()
    for node in ast.walk(tree):
        test = node.test if isinstance(node, ast.If) else None
        name = test.id if isinstance(test, ast.Name) else test.attr if isinstance(test, ast.Attribute) else ""
        if isinstance(node, ast.If) and name == "TYPE_CHECKING":
            ids |= {id(n) for stmt in node.body for n in ast.walk(stmt) if isinstance(n, ast.ImportFrom | ast.Import)}
    return ids


def _call_kind(call: ast.Call) -> str:
    """Which ``strings.json`` section a ``translation_key=`` keyword of this call points into."""
    func = call.func
    name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
    if "issue" in name.lower():
        return "issues"
    if "Selector" in name:
        return "selector"
    # Home Assistant's translated exceptions (HomeAssistantError, ConfigEntry*,
    # super().__init__ of a subclass) all carry translation_domain=.
    if name.endswith(("Error", "Exception")) or any(k.arg == "translation_domain" for k in call.keywords):
        return "exceptions"
    return "entity"


def _string_targets(stmt: ast.stmt) -> list[str]:
    if isinstance(stmt, ast.Assign):
        return [t.id for t in stmt.targets if isinstance(t, ast.Name)]
    if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
        return [stmt.target.id]
    return []


def analyse_module(name: str, source: str) -> ModuleInfo:  # noqa: C901, PLR0912 - one AST walk, one branch per node kind
    """Parse one module: imports, string literals, constants and translation keys."""
    tree = ast.parse(source)
    info = ModuleInfo(name=name, tree=tree)
    docstrings = _docstring_nodes(tree)
    type_checking = _type_checking_imports(tree)
    for stmt in tree.body:
        targets = _string_targets(stmt)
        value = getattr(stmt, "value", None)
        if targets and isinstance(value, ast.Constant) and isinstance(value.value, str):
            for target in targets:
                info.constants[target] = value.value
        if targets:
            found = {
                n.value
                for n in ast.walk(stmt)
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings
            }
            for target in targets:
                info.top_level_literals[target] = found
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            names = tuple(alias.name for alias in node.names)
            info.imports.append(
                ImportRef(
                    node.lineno,
                    node.module,
                    names,
                    node.level,
                    type_checking=id(node) in type_checking,
                    pairs=tuple((alias.name, alias.asname) for alias in node.names),
                )
            )
            info.used_names.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                info.imports.append(ImportRef(node.lineno, alias.name, (), 0))
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            info.used_names.add(node.id)
        elif isinstance(node, ast.Attribute):
            info.used_names.add(node.attr)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            info.literals.add(node.value)
        elif isinstance(node, ast.JoinedStr) and node.values:
            first = node.values[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str) and first.value:
                info.prefixes.add(first.value)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("async_step_"):
            info.literals.add(node.name.removeprefix("async_step_"))
    return info


def _resolve_targets(ref: ImportRef, modules: set[str]) -> tuple[str, ...]:
    """Integration modules a relative import names (flat package)."""
    if ref.level != 1:
        return ()
    if ref.module:
        return (ref.module.split(".")[0],)
    return tuple(name for name in ref.names if name in modules)


def custom_only_problems(info: ModuleInfo, domain: str, overlay_only: set[str]) -> list[str]:
    """Every import of ``info`` that only the custom build can satisfy."""
    problems: list[str] = []
    absolute = tuple(p.format(domain=domain) for p in ABSOLUTE_SELF)
    for ref in info.imports:
        where = f"{info.name}.py:{ref.lineno}"
        if ref.level == 0:
            module = ref.module or ""
            hits_self = any(module == p or module.startswith(p + ".") for p in absolute)
            if hits_self or (module == "homeassistant.components" and domain in ref.names):
                problems.append(f"{where}: absolute import of the integration ({module}); core-bound code is relative")
            continue
        if ref.level > 1:
            problems.append(f"{where}: relative import above the integration package (level {ref.level})")
            continue
        parts = (ref.module or "").split(".") if ref.module else []
        roots = set(parts) | (set(ref.names) if not ref.module else set())
        if roots & (CUSTOM_ONLY_ROOTS | overlay_only):
            problems.append(f"{where}: custom-only import from .{ref.module or ''} {ref.names}")
        elif any(CUSTOM_ONLY_NAMES.search(name) for name in ref.names):
            problems.append(f"{where}: custom-only name imported from .{ref.module or ''}: {ref.names}")
    return problems


def test_import_problems(info: ModuleInfo, domain: str, overlay_only: set[str]) -> list[str]:
    """Every import of an exported test that reaches custom-only code.

    A core test imports the integration as ``homeassistant.components.<domain>``
    (that is allowed); it never imports ``custom_components``, the discontinued
    custom test plugin, or a custom-only module or name through either spelling.
    """
    problems: list[str] = []
    package = f"homeassistant.components.{domain}"
    custom = CUSTOM_ONLY_ROOTS | overlay_only
    for ref in info.imports:
        where = f"test {info.name}.py:{ref.lineno}"
        module = ref.module or ""
        if ref.level == 0 and any(module == m or module.startswith(m + ".") for m in CUSTOM_TEST_MODULES):
            problems.append(f"{where}: custom-only import of {module}")
            continue
        if ref.level == 0 and (module == package or module.startswith(package + ".")):
            parts = module.removeprefix(package).strip(".").split(".") if module != package else []
        elif ref.level >= 1:
            parts = module.split(".") if module else []
        else:
            continue
        roots = set(parts) | (set(ref.names) if not parts else set())
        if roots & custom:
            problems.append(f"{where}: custom-only import from {module or '.'} {ref.names}")
        elif any(CUSTOM_ONLY_NAMES.search(name) for name in ref.names):
            problems.append(f"{where}: custom-only name imported from {module or '.'}: {ref.names}")
    return problems


# --- cuts -------------------------------------------------------------------------------

#: Longest line the exporter writes when it rewrites an import statement.
_LINE_LIMIT = 120
#: Core's ruff settings for the two rules the export must pass and this repository
#: cannot check: core sorts ``homeassistant`` into the first-party isort section,
#: this repository keeps it third-party, so a file copied from ``integration/``
#: and a cut that leaves a shape the formatter rewrites both need one last pass.
#: Core sets no ``line-length``, so ruff's default of 88 applies to both runs.
CORE_RUFF_CONFIG: dict[str, Any] = {
    "lint.isort.force-sort-within-sections": True,
    "lint.isort.known-first-party": ["homeassistant"],
    "lint.isort.known-third-party": ["hassfest"],
    "lint.isort.combine-as-imports": True,
    "lint.isort.split-on-trailing-comma": False,
}
#: The two ruff runs that produce that style: the import sections, then the formatter.
_CORE_RUFF_RUNS = (("check", "--select", "I", "--fix"), ("format",))
# Core Ruff leaves these repository lint rules disabled.
_LOCAL_NOQA_CODES = frozenset({"ARG001", "ARG002", "ASYNC110", "FBT001", "PLR0911", "PLR0913", "S101", "S105"})
_NOQA = re.compile(
    r"(?P<prefix>#\s*(?:(?:ruff|flake8):\s*)?noqa:\s*)(?P<codes>[A-Z]+\d+(?:[, \t]+[A-Z]+\d+)*)",
    re.IGNORECASE,
)
_MAX_STAGES = 40


def scheduled_files(repo_root: Path, export_map: ExportMap) -> set[str]:
    """Files the exporter rewrites for a partial file set: scheduled members, markers, the registrations module.

    These have no verbatim core counterpart while core lags behind this
    repository, so ``scripts/sync_from_core.py`` compares them against what the
    exporter writes (like the generated files) instead of byte for byte.
    """
    names = set(export_map.members_from)
    if export_map.registrations is not None:
        names.add(export_map.registrations.module)
    core_dir = repo_root / CORE_TREE / export_map.domain
    for name in sorted({name for row in export_map.prs.values() for name in row.files if name.endswith(".py")}):
        path = core_dir / name
        if path.is_file() and FEATURE_MARKER.search(path.read_text(encoding="utf-8")):
            names.add(name)
    return names


@dataclass(slots=True)
class Cut:
    """One module rewritten for one PR: its text, and what the cuts removed."""

    name: str
    text: str
    removed: list[str] = field(default_factory=list)


def _defines(node: ast.stmt) -> str | None:
    """The name a statement defines: a class, a function, or an assignment's first target."""
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        return node.name
    targets = _string_targets(node)
    return targets[0] if targets else None


def _covers(pattern: str, name: str) -> bool:
    """Whether a ``members_from`` key names ``name``: a prefix when the key ends in ``*``."""
    return name.startswith(pattern[:-1]) if pattern.endswith("*") else name == pattern


def _owner(owner: str, name: str, members: dict[str, int], pr: int, exported: set[str], modules: set[str]) -> bool:
    """Whether the thing a ``# feature:`` marker names is in the export.

    A member of ``name`` the map schedules is there once its row is reached; a
    module is there once its file is exported. Anything else cannot be told.
    """
    for pattern, first in members.items():
        if _covers(pattern, owner):
            return pr >= first
    if owner not in modules:
        raise ExportError(
            [f"{name}.py: `# feature: {owner}` names neither a scheduled member of {name} nor a module of the package"]
        )
    return f"{owner}.py" in exported


def _settle(lines: list[str], boundaries: set[int]) -> list[str]:
    """Keep one blank line at a cut boundary and let the formatter space definitions."""
    kept: list[str] = []
    index = 0
    while index < len(lines):
        if lines[index].strip():
            kept.append(lines[index])
            index += 1
            continue
        end = index
        while end < len(lines) and not lines[end].strip():
            end += 1
        if not any(position in boundaries for position in range(index, end + 1)):
            kept.extend(lines[index:end])
            index = end
            continue
        if kept and end < len(lines):
            kept.append("\n")
        index = end
    return kept


def _bound(alias: ast.alias) -> str:
    """The name an import binds in this module."""
    return alias.asname or alias.name.split(".")[0]


def _alias_text(alias: ast.alias) -> str:
    """One name of an import statement, with its ``as`` clause."""
    return f"{alias.name} as {alias.asname}" if alias.asname else alias.name


def _mentions(text: str, name: str) -> bool:
    """Whether ``text`` uses ``name`` other than as an attribute of something else."""
    return re.search(rf"(?<![\w.]){re.escape(name)}(?![\w])", text) is not None


def _import_line(node: ast.Import | ast.ImportFrom, aliases: list[ast.alias], indent: str) -> list[str]:
    """The import statement rewritten for ``aliases``, one line when it fits, else a parenthesised block."""
    names = ", ".join(_alias_text(alias) for alias in aliases)
    if isinstance(node, ast.Import):
        head, tail = f"{indent}import ", ""
    else:
        dots = "." * node.level
        head, tail = f"{indent}from {dots}{node.module or ''} import ", ""
    one = f"{head}{names}{tail}\n"
    if len(one) <= _LINE_LIMIT or len(aliases) == 1:
        return [one]
    body = [f"{head}(\n"] + [f"{indent}    {_alias_text(alias)},\n" for alias in aliases]
    return [*body, f"{indent}){tail}\n"]


def _prune_exports(text: str, gone: set[str]) -> tuple[str, list[str]]:
    """Drop the ``__all__`` entries naming a cut member; a now-empty ``__all__`` goes whole.

    A module that schedules members for later rows lists them in ``__all__``;
    leaving the names behind would export a module that does not define them.
    Only a plain ``__all__ = [...]`` of string constants is touched — anything
    computed stays as the author wrote it.
    """
    tree = ast.parse(text)
    lines = text.splitlines(keepends=True)
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and _string_targets(node) == ["__all__"]):
            continue
        if not isinstance(node.value, ast.List):
            return text, []
        names = [
            element.value
            for element in node.value.elts
            if isinstance(element, ast.Constant) and isinstance(element.value, str)
        ]
        if len(names) != len(node.value.elts):
            return text, []  # a computed entry: leave the author's __all__ alone
        dropped = [name for name in names if name in gone]
        if not dropped:
            return text, []
        first, last = _span(node)
        kept = [name for name in names if name not in gone]
        if kept:
            body = "\n".join(f'    "{name}",' for name in kept)
            replacement = f"__all__ = [\n{body}\n]\n"
        else:
            replacement = ""
        return "".join([*lines[: first - 1], replacement, *lines[last:]]), [f"__all__ {name}" for name in dropped]
    return text, []


def _prune_imports(text: str) -> tuple[str, list[str]]:  # noqa: C901 - one branch per import shape
    """Drop the import names a cut left unused, and a ``TYPE_CHECKING`` block that lost them all."""
    tree = ast.parse(text)
    lines = text.splitlines(keepends=True)
    imports = [node for node in ast.walk(tree) if isinstance(node, ast.Import | ast.ImportFrom)]
    outside = "".join(
        line
        for number, line in enumerate(lines, 1)
        if not any(first <= number <= last for first, last in (_span(node) for node in imports))
    )
    removed: set[int] = set()
    replacements: dict[int, list[str]] = {}
    labels: list[str] = []
    for node in imports:
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            continue
        kept = [alias for alias in node.names if _mentions(outside, _bound(alias))]
        if len(kept) == len(node.names):
            continue
        labels += [f"import {_bound(alias)}" for alias in node.names if alias not in kept]
        first, last = _span(node)
        if not kept:
            removed.update(range(first, last + 1))
            continue
        replacements[first] = _import_line(node, kept, _indent(lines[first - 1]))
        removed.update(range(first + 1, last + 1))
    for block in [node for node in ast.walk(tree) if isinstance(node, ast.If) and _is_type_checking(node.test)]:
        if block.body and all(_gone(stmt, removed) for stmt in block.body):
            first, last = _span(block)
            removed.update(range(first, last + 1))
            for stmt in block.body:
                replacements.pop(_span(stmt)[0], None)
    if not removed and not replacements:
        return text, []
    out: list[str] = []
    boundaries: set[int] = set()
    for number, line in enumerate(lines, 1):
        if number in removed:
            boundaries.add(len(out))
            continue
        if number in replacements:
            out.extend(replacements[number])
            continue
        out.append(line)
    return "".join(_settle(out, boundaries)), labels


def _indent(line: str) -> str:
    """The leading whitespace of ``line``."""
    return line[: len(line) - len(line.lstrip())]


def _drop_emptied(tree: ast.Module, removed: set[int]) -> None:
    """Remove a ``TYPE_CHECKING`` block whose every statement is already gone: an empty ``if`` is no Python."""
    for block in [node for node in ast.walk(tree) if isinstance(node, ast.If) and _is_type_checking(node.test)]:
        if block.body and all(_gone(stmt, removed) for stmt in block.body):
            first, last = _span(block)
            removed.update(range(first, last + 1))


def _gone(node: ast.stmt, removed: set[int]) -> bool:
    """Whether every source line of ``node`` is already scheduled for removal."""
    first, last = _span(node)
    return all(line in removed for line in range(first, last + 1))


def _is_type_checking(test: ast.expr) -> bool:
    """Whether an ``if`` test is ``TYPE_CHECKING`` (or ``typing.TYPE_CHECKING``)."""
    name = test.id if isinstance(test, ast.Name) else test.attr if isinstance(test, ast.Attribute) else ""
    return name == "TYPE_CHECKING"


def _empty_suite(node: ast.stmt, parents: dict[int, ast.AST], removed: set[int]) -> int | None:
    """The line of the block that loses its last statement when ``node`` goes (an indented block needs one).

    A ``TYPE_CHECKING`` block is no such block: an export that cannot fill it
    drops it whole (:func:`_drop_emptied`), which is what a cut of its last
    type-only import is meant to reach.
    """
    parent = parents.get(id(node))
    if parent is None or isinstance(parent, ast.Module):
        return None
    if isinstance(parent, ast.If) and _is_type_checking(parent.test):
        return None
    # An elif is a nested If at the same indentation. Cutting it removes the whole tail of the chain.
    if (
        isinstance(parent, ast.If)
        and isinstance(node, ast.If)
        and parent.orelse == [node]
        and parent.col_offset == node.col_offset
    ):
        return None
    for field_name in ("body", "orelse", "finalbody"):
        suite = getattr(parent, field_name, None)
        if (
            isinstance(suite, list)
            and any(stmt is node for stmt in suite)
            and all(stmt is node or _gone(stmt, removed) for stmt in suite)
        ):
            return cast("ast.stmt", parent).lineno
    return None


def _remove_cut_keyword_commas(tree: ast.Module, lines: list[str], removed: set[int]) -> None:
    """Drop the formatter's magic comma when a cut removes a call's last keyword."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.keywords or node.end_lineno in removed:
            continue
        arguments: list[ast.expr | ast.keyword] = [*node.args, *node.keywords]
        arguments.sort(key=lambda arg: (arg.lineno, arg.col_offset))
        if not isinstance(arguments[-1], ast.keyword) or arguments[-1].lineno not in removed:
            continue
        last = next((arg for arg in reversed(arguments) if arg.lineno not in removed), None)
        if last is None or last.end_lineno is None or last.end_col_offset is None:
            continue
        line_index = last.end_lineno - 1
        # AST columns use UTF-8 byte offsets.
        line = lines[line_index].encode()
        offset = last.end_col_offset
        if line[offset : offset + 1] == b",":
            lines[line_index] = (line[:offset] + line[offset + 1 :]).decode()


def cut_module(  # noqa: C901, PLR0912, PLR0915 - one branch per cut rule
    name: str, source: str, *, export_map: ExportMap, pr: int, exported: set[str], modules: set[str]
) -> Cut:
    """Apply one PR's cuts to ``name``: members of later rows, lines marked for something not exported, unused imports.

    ``name`` is the module stem. A member the map schedules for a later row goes
    whole (decorators, section divider and the comment block above it included),
    as does a statement whose line carries ``# feature: <owner>`` while ``owner``
    is not in the export. A statement marked ``# feature: !<owner>`` leaves when
    its owner is exported. It must immediately follow a return marked for
    that owner, or be an ``if`` without ``else`` that only sets attributes of
    the name the plain return right after it returns, in the same block. A
    parameter the map schedules for a later row leaves the signature of its
    function. Remove imports those cuts leave unused and strip the feature
    markers from the lines that remain.
    """
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    try:
        fallback_statements(tree, lines)
    except ValueError as err:
        raise ExportError([f"{name}.py:{err}"]) from err
    parents = {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    members = export_map.members_from.get(f"{name}.py", {})
    removed: set[int] = set()
    labels: list[str] = []
    gone: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.stmt):
            continue
        member = _defines(node)
        if member is None:
            continue
        first, last = _span(node)
        if any(line in removed for line in range(first, last + 1)):
            continue
        for pattern, scheduled in members.items():
            if _covers(pattern, member) and pr < scheduled:
                if (block := _empty_suite(node, parents, removed)) is not None:
                    raise ExportError(
                        [
                            f"{name}.py:{first}: cutting {member} would leave the block started on line"
                            f" {block} empty (an indented block needs a statement)"
                        ]
                    )
                removed.update(range(first, last + 1))
                labels.append(member)
                gone.add(member)
    for number, line in enumerate(lines, 1):
        if not (marker := FEATURE_MARKER.search(line)):
            continue
        keep_when_present = marker["inverse"] is None
        if _owner(marker["owner"], name, members, pr, exported, modules) == keep_when_present:
            continue
        marker_text = f"feature: {marker['inverse'] or ''}{marker['owner']}"
        statement = next(
            (node for node in ast.walk(tree) if isinstance(node, ast.stmt) and node.lineno == number), None
        )
        if statement is None:
            # A marker on a decorator, a Literal member or a call keyword drops
            # just that line when the rest still parses.
            rest = "".join(ln for n, ln in enumerate(lines, 1) if n != number and n not in removed)
            try:
                ast.parse(rest)
            except SyntaxError as err:
                raise ExportError(
                    [
                        f"{name}.py:{number}: `# {marker_text}` marks a line that starts no"
                        f" statement and dropping it alone leaves text that is not Python ({err.msg},"
                        f" line {err.lineno}) — put the marker on a line that starts a statement or on"
                        " one element of a multi-line statement"
                    ]
                ) from err
            removed.add(number)
            labels.append(f"line {number} ({marker_text})")
            continue
        first, last = _span(statement)
        if all(line in removed for line in range(first, last + 1)):
            continue  # a scheduled member already carried this line out
        if (block := _empty_suite(statement, parents, removed)) is not None:
            raise ExportError(
                [
                    f"{name}.py:{number}: `# {marker_text}` would leave the block started on line"
                    f" {block} empty (an indented block needs a statement)"
                ]
            )
        removed.update(range(first, last + 1))
        labels.append(f"{_defines(statement) or 'statement'} ({marker_text})")
        gone.update(filter(None, (_defines(statement),)))
    if removed:
        for start in sorted(removed):
            first = start
            while first > 1 and (not lines[first - 2].strip() or lines[first - 2].lstrip().startswith("#")):
                first -= 1
                removed.add(first)
        _drop_emptied(tree, removed)
        _remove_cut_keyword_commas(tree, lines, removed)
        out: list[str] = []
        boundaries: set[int] = set()
        for number, line in enumerate(lines, 1):
            if number in removed:
                boundaries.add(len(out))
                continue
            out.append(FEATURE_MARKER.sub("", line))
        text, dropped = _prune_exports("".join(_settle(out, boundaries)), gone)
        labels += dropped
        text, dropped = _prune_imports(text)
        labels += dropped
    else:
        text = FEATURE_MARKER.sub("", source)
    trimmed, parameters = _cut_parameters(text, name, members, pr)
    if parameters:
        # a cut parameter can strand the type its annotation named (P.23b2
        # Major 2: `structure_store: StructureStore | None` in entry.py)
        trimmed, dropped = _prune_imports(trimmed)
        labels += dropped
    return Cut(name=name, text=trimmed, removed=labels + parameters)


def _parameter_text(text: str, arg: ast.arg, default: ast.expr | None) -> str:
    """One parameter as the source spells it: its name, annotation and default."""
    segment = ast.get_source_segment(text, arg) or arg.arg
    return segment if default is None else f"{segment} = {ast.get_source_segment(text, default)}"


def _parameters_with_defaults(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[tuple[ast.arg, ast.expr | None]]:
    """Every parameter of ``node`` with its default, in signature order."""
    args = node.args
    positional = [*args.posonlyargs, *args.args]
    defaults: list[ast.expr | None] = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
    items = list(zip(positional, defaults, strict=True))
    if args.vararg is not None:
        items.append((args.vararg, None))
    items += list(zip(args.kwonlyargs, args.kw_defaults, strict=True))
    if args.kwarg is not None:
        items.append((args.kwarg, None))
    return items


def _signature_text(text: str, node: ast.FunctionDef | ast.AsyncFunctionDef, kept: set[str]) -> str:
    """The parameter list rebuilt from the parameters in ``kept``: separators follow what is left."""
    args = node.args
    items = [(arg, default) for arg, default in _parameters_with_defaults(node) if arg.arg in kept]
    pieces = [_parameter_text(text, arg, default) for arg, default in items if arg in args.posonlyargs]
    if any(arg in args.posonlyargs for arg, _ in items):
        pieces.append("/")
    pieces += [_parameter_text(text, arg, default) for arg, default in items if arg in args.args]
    if args.vararg is not None and args.vararg.arg in kept:
        pieces.append(f"*{_parameter_text(text, args.vararg, None)}")
    elif any(arg in args.kwonlyargs for arg, _ in items):
        pieces.append("*")
    pieces += [_parameter_text(text, arg, default) for arg, default in items if arg in args.kwonlyargs]
    if args.kwarg is not None and args.kwarg.arg in kept:
        pieces.append(f"**{_parameter_text(text, args.kwarg, None)}")
    return ", ".join(pieces)


def _signature_edits(
    text: str, tree: ast.Module, scheduled: list[str], name: str
) -> tuple[list[tuple[int, int, str]], list[str]]:
    """The signature rewrites one row's cuts need: where the parameter list is, what it becomes, what went."""
    starts = [0]
    for line in text.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))

    def at(lineno: int, column: int) -> int:
        return starts[lineno - 1] + column

    edits: list[tuple[int, int, str]] = []
    labels: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        items = _parameters_with_defaults(node)
        dropped = {arg.arg for arg, _ in items if any(_covers(pattern, arg.arg) for pattern in scheduled)}
        if not dropped:
            continue
        end = items[-1][1] or items[-1][0]
        if end.end_lineno is None or end.end_col_offset is None:
            raise ExportError([f"{name}.py: the tree carries no position for the parameters of {node.name}"])
        kept = {arg.arg for arg, _ in items} - dropped
        opening = text.index("(", at(node.lineno, node.col_offset))
        closing = text.index(")", at(end.end_lineno, end.end_col_offset))
        edits.append((opening, closing, _signature_text(text, node, kept)))
        labels += [f"parameter {parameter}" for parameter in sorted(dropped)]
    return edits, labels


def _cut_parameters(text: str, name: str, members: dict[str, int], pr: int) -> tuple[str, list[str]]:
    """Drop a function parameter the map schedules for a later row, and say which ones went.

    ``members_from`` names what a module carries only from a given row on, and a
    name that is a parameter of one of its functions is one of those: PR 1 keeps
    ``_async_claim_serial`` but no DHCP step is there to pass its
    ``discovered_host``. The signature is rebuilt from the parameters that stay,
    so the keyword-only ``*`` goes with the last of them, and a cut that leaves
    text which is not Python is an export error, not a traceback.
    """
    scheduled = [pattern for pattern, first in members.items() if first > pr]
    if not scheduled:
        return text, []
    edits, labels = _signature_edits(text, ast.parse(text), scheduled, name)
    if not edits:
        return text, []
    cut = text
    for opening, closing, body in sorted(edits, reverse=True):
        cut = f"{cut[:opening]}({body}){cut[closing + 1 :]}"
    for label in labels:
        parameter = label.removeprefix("parameter ")
        if _mentions(cut, parameter):
            raise ExportError(
                [
                    f"{name}.py: {parameter} is scheduled for a later row but the rest of the module still"
                    " names it (a docstring that describes the cut step has to go with it)"
                ]
            )
    try:
        ast.parse(cut)
    except SyntaxError as err:
        raise ExportError(
            [f"{name}.py: cutting {', '.join(labels)} leaves text that is not Python: {err.msg} (line {err.lineno})"]
        ) from err
    return cut, labels


def _module_of(element: ast.expr, where: str) -> str:
    """The module a registration line names: ``Platform.X`` -> ``x``, ``"x"`` -> ``x``."""
    if isinstance(element, ast.Attribute):
        return element.attr.lower()
    if isinstance(element, ast.Constant) and isinstance(element.value, str):
        return element.value
    raise ExportError([f"{where}: cannot tell which module {ast.unparse(element)} registers"])


def cut_registrations(
    source: str, *, export_map: ExportMap, exported: set[str], modules: set[str], already_cut: list[str]
) -> Cut:
    """Keep one line per exported module in each declared tuple of the registrations module (WP-P.21r).

    A line in ``const.PLATFORMS`` or ``const.FEATURES`` is a module's whole
    registration, so an export that does not carry the module does not carry the
    line. A tuple a scheduled member or a marker already carried out (``already_cut``,
    its cut labels) is absent on purpose. A tuple the map declares, the file lacks
    and no cut accounts for, a line the exporter cannot map to a module, and a
    line naming a module the package does not have all fail the export.
    """
    registrations = export_map.registrations
    assert registrations is not None  # noqa: S101 - only called when the map declares one
    name = registrations.module.removesuffix(".py")
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    dropped: list[str] = []
    for tuple_name in sorted(registrations.tuples):
        node = next(
            (
                stmt
                for stmt in tree.body
                if isinstance(stmt, ast.Assign | ast.AnnAssign) and tuple_name in _string_targets(stmt)
            ),
            None,
        )
        if node is None:
            if any(label == tuple_name or label.startswith(f"{tuple_name} ") for label in already_cut):
                continue  # a scheduled member or a marker cut the whole tuple
            raise ExportError(
                [f"{name}.py: the map declares the registration tuple {tuple_name}, which the file has not"]
            )
        if not isinstance(node.value, ast.Tuple | ast.List):
            raise ExportError([f"{name}.py: {tuple_name} is no tuple of registration lines"])
        where = f"{name}.py:{node.lineno}"
        registered = {id(item): _module_of(item, where) for item in node.value.elts}
        unknown = sorted(set(registered.values()) - modules)
        if unknown:
            raise ExportError(
                [f"{where}: {tuple_name} registers {', '.join(unknown)}, which no module of the package is"]
            )
        spans = [_span(item) for item in node.value.elts]
        if any(start == _span(node)[0] for start, _ in spans) or len({start for start, _ in spans}) != len(spans):
            raise ExportError([f"{where}: {tuple_name} needs one registration line per module"])
        kept = [item for item in node.value.elts if f"{registered[id(item)]}.py" in exported]
        dropped += [module for module in registered.values() if f"{module}.py" not in exported]
        first, last = _span(node)
        if not kept:
            head = lines[first - 1].rstrip()
            lines[first - 1 : last] = [f"{head[:-1]}()\n"]
            continue
        body = list(lines[first - 1 : spans[0][0] - 1])
        for item in kept:
            body += lines[_span(item)[0] - 1 : _span(item)[1]]
        lines[first - 1 : last] = body + lines[spans[-1][1] : last]
    return Cut(name=registrations.module, text="".join(lines), removed=dropped)


@dataclass(slots=True)
class Usage:
    """String identifiers the exported code names."""

    literals: set[str]
    prefixes: set[str]
    files: set[str]
    services: set[str]
    #: Entity translation keys the exported code can set, per platform; ``"*"`` is a site whose
    #: platform is only known at runtime. From resolved ``translation_key=`` sites, not literals.
    entity_keys: dict[str, set[str]] = field(default_factory=dict)
    #: Issue ids an exported ``async_create_issue`` call can raise (WP-P.23b2, review M1 #1).
    issue_keys: set[str] = field(default_factory=set)

    def uses(self, key: str) -> bool:
        """Whether ``key`` is named by the code, literally or by an f-string prefix."""
        return key in self.literals or any(key.startswith(p) for p in self.prefixes)


def _implied(referenced: set[str], literals: set[str]) -> set[str]:
    """Keys implied by an exported helper call or an exported literal the code never spells itself."""
    pool: set[str] = set()
    for helper, keys in IMPLIED_KEYS.items():
        if helper in referenced:
            pool |= keys
    for literal, keys in IMPLIED_LITERALS.items():
        if literal in literals:
            pool |= keys
    return pool


def _reload_abort_keys(flow: ModuleInfo | None) -> set[str]:
    """Keep the integration's reconfigure text when the exported flow can reconfigure."""
    if flow is None or flow.tree is None:
        return set()
    nodes = list(ast.walk(flow.tree))
    if not any(
        isinstance(node, ast.Call)
        and _callee(node.func) == "async_update_reload_and_abort"
        and all(keyword.arg != "reason" for keyword in node.keywords)
        for node in nodes
    ):
        return set()
    # Home Assistant supplies the default reauth text. Exporting a copy fails core's
    # translation check. The integration's reconfigure text has different wording.
    if any(
        isinstance(node, ast.AsyncFunctionDef)
        and (node.name == "async_step_reconfigure" or node.name.startswith("async_step_reconfigure_"))
        for node in nodes
    ):
        return {"reconfigure_successful"}
    return set()


def build_usage(infos: dict[str, ModuleInfo], files: set[str], services: set[str], refs: list[KeyRef]) -> Usage:
    """The identifier pool: literals of exported modules; of ``const``-like modules only referenced constants."""
    referenced: set[str] = set()
    for info in infos.values():
        if info.name != "const":
            referenced |= info.used_names
    literals: set[str] = set()
    prefixes: set[str] = set()
    for info in infos.values():
        prefixes |= info.prefixes
        if info.name == "const":
            for target, found in info.top_level_literals.items():
                if target in referenced:
                    literals |= found
            continue
        literals |= info.literals
    literals |= _implied(referenced, literals)
    literals |= _reload_abort_keys(infos.get("config_flow"))
    entity_keys: dict[str, set[str]] = {}
    issue_keys: set[str] = set()
    for ref in refs:
        if ref.section == "entity":
            entity_keys.setdefault(ref.platform or "*", set()).update(ref.keys)
        elif ref.section == "issues":
            issue_keys |= ref.keys
    return Usage(
        literals=literals,
        prefixes=prefixes,
        files=files,
        services=services,
        entity_keys=entity_keys,
        issue_keys=issue_keys,
    )


def _keyed(section: dict[str, Any], usage: Usage) -> dict[str, Any]:
    return {key: value for key, value in section.items() if usage.uses(key)}


def _fix_flow(flow: dict[str, Any], usage: Usage) -> dict[str, Any]:
    """A repair fix flow's children are keyed by abort reasons, error keys and step names the code names."""
    reduced: dict[str, Any] = {}
    for key, child in flow.items():
        if isinstance(child, dict):
            kept = _keyed(child, usage)
            if kept:
                reduced[key] = kept
        else:
            reduced[key] = child
    return reduced


def reduce_strings(strings: dict[str, Any], usage: Usage) -> dict[str, Any]:  # noqa: C901, PLR0912 - one branch per strings.json section
    """``strings.json`` reduced to what the exported files use."""
    result: dict[str, Any] = {}
    for top, value in strings.items():
        owner = SECTION_OWNER.get(top)
        if owner is not None and owner not in usage.files:
            continue
        if not isinstance(value, dict):
            result[top] = value
            continue
        if top in {"config", "options"}:
            section = {}
            for key, child in value.items():
                if key in FLOW_KEYED and isinstance(child, dict):
                    kept = _keyed(child, usage)
                    if kept:
                        section[key] = kept
                elif key in KEYED_PLAIN:
                    if usage.uses(key):
                        section[key] = child
                else:
                    section[key] = child
            reduced: dict[str, Any] = section
        elif top == "entity":
            reduced = {}
            shared = usage.entity_keys.get("*", set())
            for platform, keys in value.items():
                if f"{platform}.py" in usage.files and isinstance(keys, dict):
                    reach = usage.entity_keys.get(platform, set()) | shared
                    kept = {key: child for key, child in keys.items() if key in reach}
                    if kept:
                        reduced[platform] = kept
        elif top == "issues":
            reduced = {}
            for issue, body in ((k, v) for k, v in value.items() if k in usage.issue_keys):
                flow = body.get("fix_flow") if isinstance(body, dict) else None
                if isinstance(flow, dict):
                    reduced[issue] = {**body, "fix_flow": _fix_flow(flow, usage)}
                else:
                    reduced[issue] = body
        else:
            reduced = _keyed(value, usage)
        if reduced:
            result[top] = reduced
    return result


def _lookup(tree: dict[str, Any], path: list[str]) -> Any:
    node: Any = tree
    for part in path:
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def _insert(tree: dict[str, Any], path: list[str], value: Any) -> None:
    node = tree
    for part in path[:-1]:
        node = node.setdefault(part, {})
    node[path[-1]] = value


def apply_strings_overrides(strings: dict[str, Any], overrides: tuple[StringsOverride, ...], pr: int) -> None:
    """Rewrite each overridden text whose range covers this PR: the first listing wins."""
    applied: set[tuple[str, ...]] = set()
    for override in overrides:
        if override.until >= pr and override.key not in applied:
            applied.add(override.key)
            _insert(strings, list(override.key), override.value)


def _leaves(tree: Any) -> list[str]:
    if isinstance(tree, dict):
        return [leaf for child in tree.values() for leaf in _leaves(child)]
    return [tree] if isinstance(tree, str) else []


def resolve_placeholders(subset: dict[str, Any], full: dict[str, Any], domain: str) -> list[str]:
    """Pull every ``[%key:component::<domain>::…%]`` target into ``subset``; report dangling ones."""
    problems: list[str] = []
    pending = True
    while pending:
        pending = False
        for text in _leaves(subset):
            for match in _PLACEHOLDER.finditer(text):
                if match["domain"] != domain:
                    continue
                path = match["path"].split("::")
                if _lookup(subset, path) is not None:
                    continue
                target = _lookup(full, path)
                if target is None:
                    problems.append(f"strings.json: placeholder {match[0]} names no key")
                    continue
                _insert(subset, path, target)
                pending = True
    return sorted(set(problems))


@dataclass(slots=True)
class KeyRef:
    """One place the exported code names a translation key, and the keys it can take."""

    module: str
    lineno: int
    section: str
    platform: str | None
    keys: set[str] = field(default_factory=set)
    problems: list[str] = field(default_factory=list)


_FUNCTION = ast.FunctionDef | ast.AsyncFunctionDef
_MAX_DEPTH = 8


def _literal_members(node: ast.expr | None) -> tuple[str, ...] | None:
    """The strings of ``Literal["a", "b"]``, or ``None`` when ``node`` is no such subscript."""
    if not isinstance(node, ast.Subscript):
        return None
    base = node.value
    name = base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else ""
    if name != "Literal":
        return None
    items = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
    if not all(isinstance(i, ast.Constant) and isinstance(i.value, str) for i in items):
        return None
    return tuple(str(i.value) for i in items if isinstance(i, ast.Constant))


class KeyResolver:
    """Resolve every translation key the exported modules use to the finite set of keys it can take.

    The rules, in order: a key the map declares for this ``(module, expression)``;
    a string literal; both arms of a conditional; for a name, a parameter's
    ``Literal`` annotation (directly or through a type alias), else the arguments
    at every call site of the enclosing function, else the values a local variable
    is assigned, else a module constant. A constant or a type alias binds in the
    module that defines it, and a module sees another module's only through an
    explicit import (``from .issues import ISSUE_KEY_REPLACED`` or ``from . import
    issues`` then ``issues.ISSUE_KEY_REPLACED``): two modules that happen to use
    the same name are unrelated, and a name that resolves to neither is reported.
    Anything else cannot be resolved and is reported, so a key the code uses never
    goes unchecked.
    """

    def __init__(self, infos: dict[str, ModuleInfo], declared: tuple[ComputedKeys, ...]) -> None:
        """Index the exported modules: parents, functions, calls, aliases, constants."""
        self.infos = infos
        self.trees = {name: info.tree for name, info in infos.items() if info.tree is not None}
        self.declared = {(d.module, d.expression): d for d in declared}
        self.used_declarations: set[tuple[str, str]] = set()
        self.parent: dict[int, ast.AST] = {}
        self.module_of: dict[int, str] = {}
        self.calls: dict[str, list[tuple[str, ast.Call]]] = {}
        self.references: dict[str, list[tuple[str, ast.Name | ast.Attribute]]] = {}
        self.aliases: dict[str, dict[str, tuple[str, ...]]] = {}
        self.constants: dict[str, dict[str, str]] = {}
        self.imported: dict[str, dict[str, str]] = {}
        for module, tree in self.trees.items():
            for node in ast.walk(tree):
                for child in ast.iter_child_nodes(node):
                    self.parent[id(child)] = node
                if isinstance(node, ast.Call):
                    callee = _callee(node.func)
                    if callee:
                        self.calls.setdefault(callee, []).append((module, node))
                elif isinstance(node, ast.Name | ast.Attribute):
                    name = node.id if isinstance(node, ast.Name) else node.attr
                    self.references.setdefault(name, []).append((module, node))
            for stmt in tree.body:
                self._index_alias(module, stmt)
            self.constants[module] = dict(infos[module].constants)
            self.imported[module] = _explicit_imports(infos[module])

    def _index_alias(self, module: str, stmt: ast.stmt) -> None:
        if isinstance(stmt, ast.TypeAlias) and isinstance(stmt.name, ast.Name):
            members = _literal_members(stmt.value)
            if members is not None:
                self.aliases.setdefault(module, {})[stmt.name.id] = members
        elif isinstance(stmt, ast.Assign | ast.AnnAssign) and stmt.value is not None:
            members = _literal_members(stmt.value)
            for target in _string_targets(stmt):
                if members is not None:
                    self.aliases.setdefault(module, {})[target] = members

    def _bound(self, table: dict[str, dict[str, Any]], module: str, name: str) -> Any:
        """What ``name`` is bound to in ``module``: its own definition, or the module it imports it from."""
        if name in table.get(module, {}):
            return table[module][name]
        source = self.imported.get(module, {}).get(name)
        return table.get(source, {}).get(name) if source is not None else None

    def _enclosing(self, node: ast.AST) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
        current = self.parent.get(id(node))
        while current is not None and not isinstance(current, _FUNCTION | ast.Lambda | ast.ClassDef):
            current = self.parent.get(id(current))
        return current if isinstance(current, _FUNCTION) else None

    def refs(self, platforms: set[str], entity_platforms: dict[str, str]) -> list[KeyRef]:
        """Every translation-key site of the exported modules, resolved."""
        found: list[KeyRef] = []
        for module, tree in self.trees.items():
            platform = module if module in platforms else entity_platforms.get(f"{module}.py")
            for node in ast.walk(tree):
                for site_section, expr in _key_sites(node):
                    keys, problems = self.resolve(expr, module)
                    section, site_platform = site_section, platform
                    declared = self.declared.get((f"{module}.py", ast.unparse(expr)))
                    if declared is not None:
                        section, _, site_platform = declared.section.partition(".")
                    found.append(KeyRef(module, expr.lineno, section, site_platform or platform, keys, problems))
        return found

    def resolve(  # noqa: C901, PLR0911 - one return per resolution rule of the class docstring
        self, expr: ast.expr, module: str, depth: int = 0
    ) -> tuple[set[str], list[str]]:
        """The keys ``expr`` in ``module`` can take, and why some cannot be known."""
        text = ast.unparse(expr)
        if (module + ".py", text) in self.declared:
            self.used_declarations.add((module + ".py", text))
            return set(self.declared[module + ".py", text].keys), []
        if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
            return {expr.value}, []
        if isinstance(expr, ast.IfExp):
            body, orelse = self.resolve(expr.body, module, depth), self.resolve(expr.orelse, module, depth)
            return body[0] | orelse[0], body[1] + orelse[1]
        if isinstance(expr, ast.Name) and depth <= _MAX_DEPTH:
            loop = self._loop_binding(expr)
            if loop is not None:
                return self._from_loop(loop[0], loop[1], expr.id, module, depth)
            func = self._enclosing(expr)
            if func is not None and expr.id in _parameters(func):
                return self._from_parameter(func, module, expr.id, depth)
            if func is not None and (values := _local_values(func, expr.id)) is not None:
                keys: set[str] = set()
                problems: list[str] = []
                for assigned in values:
                    k, p = self.resolve(assigned, module, depth + 1)
                    keys, problems = keys | k, problems + p
                return keys, problems
            bound: str | None = self._bound(self.constants, module, expr.id)
            if bound is not None:
                return {bound}, []
        if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
            owner = self.imported.get(module, {}).get(expr.value.id)
            attribute: str | None = self.constants.get(owner, {}).get(expr.attr) if owner is not None else None
            if attribute is not None:
                return {attribute}, []
        return set(), [
            f"{module}.py:{expr.lineno}: translation_key {text} cannot be resolved statically"
            " (declare its keys under computed_translation_keys in the export map)"
        ]

    def _loop_binding(self, expr: ast.Name) -> tuple[ast.expr, ast.expr] | None:
        """``(target, iterable)`` of the innermost loop or comprehension inside the function that binds ``expr``."""
        current = self.parent.get(id(expr))
        while current is not None and not isinstance(current, _FUNCTION | ast.Lambda | ast.ClassDef | ast.Module):
            loops: list[tuple[ast.expr, ast.expr]] = []
            if isinstance(current, ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp):
                loops = [(g.target, g.iter) for g in current.generators]
            elif isinstance(current, ast.For):
                loops = [(current.target, current.iter)]
            for target, iterable in loops:
                if expr.id in {n.id for n in ast.walk(target) if isinstance(n, ast.Name)}:
                    return target, iterable
            current = self.parent.get(id(current))
        return None

    def _from_loop(
        self, target: ast.expr, iterable: ast.expr, name: str, module: str, depth: int
    ) -> tuple[set[str], list[str]]:
        """The keys a loop variable takes over a literal (or call-site literal) sequence."""
        elements, problems = self._elements(iterable, module, depth + 1)
        keys: set[str] = set()
        for element, element_module in elements:
            value: ast.expr | None = element
            if isinstance(target, ast.Tuple):
                index = next(i for i, t in enumerate(target.elts) if isinstance(t, ast.Name) and t.id == name)
                value = element.elts[index] if isinstance(element, ast.Tuple) and len(element.elts) > index else None
            if value is None:
                problems.append(
                    f"{element_module}.py:{element.lineno}: {ast.unparse(element)} does not unpack to {name!r}"
                )
                continue
            k, p = self.resolve(value, element_module, depth + 1)
            keys, problems = keys | k, problems + p
        return keys, problems

    def _elements(  # noqa: C901, PLR0911 - one return per sequence shape
        self, expr: ast.expr, module: str, depth: int
    ) -> tuple[list[tuple[ast.expr, str]], list[str]]:
        """The items of a sequence expression: a literal, a comprehension's element, a parameter, a constant."""
        unknown = [f"{module}.py:{expr.lineno}: cannot list the items of {ast.unparse(expr)} for a translation_key"]
        if depth > _MAX_DEPTH:
            return [], unknown
        if isinstance(expr, ast.Tuple | ast.List | ast.Set):
            if any(isinstance(e, ast.Starred) for e in expr.elts):
                return [], unknown
            return [(e, module) for e in expr.elts], []
        if isinstance(expr, ast.ListComp | ast.SetComp | ast.GeneratorExp):
            return [(expr.elt, module)], []
        if isinstance(expr, ast.Call) and _callee(expr.func) in {"tuple", "list", "frozenset", "set"} and expr.args:
            return self._elements(expr.args[0], module, depth + 1)
        if isinstance(expr, ast.Name):
            func = self._enclosing(expr)
            if func is not None and expr.id in _parameters(func):
                items: list[tuple[ast.expr, str]] = []
                problems: list[str] = []
                for caller_module, value in self._arguments(func, module, expr.id):
                    i, p = self._elements(value, caller_module, depth + 1)
                    items, problems = items + i, problems + p
                return items, problems
            tree = self.trees.get(module)
            for stmt in tree.body if tree is not None else ():
                if expr.id in _string_targets(stmt) and getattr(stmt, "value", None) is not None:
                    return self._elements(stmt.value, module, depth + 1)  # type: ignore[attr-defined]
        return [], unknown

    def _visible_calls(self, func: ast.FunctionDef | ast.AsyncFunctionDef, module: str) -> list[tuple[str, ast.Call]]:
        """Calls that can reach ``func``: by name in its module or a module importing it, by attribute anywhere."""
        nested = not isinstance(self.parent.get(id(func)), ast.Module | ast.ClassDef)
        private = func.name.startswith("_") or nested
        importers = {
            name
            for name, info in self.infos.items()
            if any(ref.level == 1 and ref.module == module and func.name in ref.names for ref in info.imports)
        }
        visible = []
        for caller_module, call in self.calls.get(func.name, []):
            if caller_module == module or (
                not private and (isinstance(call.func, ast.Attribute) or caller_module in importers)
            ):
                visible.append((caller_module, call))
        return visible

    def _arguments(
        self, func: ast.FunctionDef | ast.AsyncFunctionDef, module: str, name: str
    ) -> list[tuple[str, ast.expr]]:
        """The argument expression for parameter ``name`` at every visible call site (default when omitted)."""
        positional = [*func.args.posonlyargs, *func.args.args]
        index = next((i for i, a in enumerate(positional) if a.arg == name), None)
        bound = 1 if positional and positional[0].arg in {"self", "cls"} else 0
        values: list[tuple[str, ast.expr]] = []
        for caller_module, call in self._visible_calls(func, module):
            value = next((k.value for k in call.keywords if k.arg == name), None)
            if value is None and index is not None:
                position = index - (bound if isinstance(call.func, ast.Attribute) else 0)
                if 0 <= position < len(call.args) and not isinstance(call.args[position], ast.Starred):
                    value = call.args[position]
            if value is None and (default := _default(func, name)) is not None:
                values.append((module, default))
            elif value is not None:
                values.append((caller_module, value))
        return values

    def _from_parameter(
        self, func: ast.FunctionDef | ast.AsyncFunctionDef, module: str, name: str, depth: int
    ) -> tuple[set[str], list[str]]:
        positional = [*func.args.posonlyargs, *func.args.args]
        arg = next(a for a in [*positional, *func.args.kwonlyargs] if a.arg == name)
        annotation = arg.annotation
        if annotation is not None:
            members = _literal_members(annotation)
            alias = annotation.id if isinstance(annotation, ast.Name) else None
            if members is None and alias is not None:
                members = self._bound(self.aliases, module, alias)
            if members is not None:
                return set(members), []
        keys: set[str] = set()
        problems: list[str] = []
        calls = self._visible_calls(func, module)
        called = {id(c.func) for _, c in calls}
        problems += [
            f"{m}.py:{n.lineno}: {func.name} is passed around, so the translation_key of its {name!r}"
            " cannot be resolved statically (declare it under computed_translation_keys)"
            for m, n in self._loose_references(func, module, called)
        ]
        problems += [
            f"{m}.py:{c.lineno}: {func.name}(*args/**kwargs) hides {name!r}"
            for m, c in calls
            if any(isinstance(a, ast.Starred) for a in c.args) or any(k.arg is None for k in c.keywords)
        ]
        for caller_module, value in self._arguments(func, module, name):
            k, p = self.resolve(value, caller_module, depth + 1)
            keys, problems = keys | k, problems + p
        return keys, problems

    def _loose_references(
        self, func: ast.FunctionDef | ast.AsyncFunctionDef, module: str, called: set[int]
    ) -> list[tuple[str, ast.Name]]:
        """Plain-name uses of ``func`` that are not calls (passed as a value), in its own module."""
        loose = []
        for ref_module, node in self.references.get(func.name, []):
            if ref_module != module or not isinstance(node, ast.Name) or id(node) in called:
                continue
            if not isinstance(node.ctx, ast.Load):
                continue
            scope = self._enclosing(node)
            if scope is not None and (node.id in _parameters(scope) or _local_values(scope, node.id) is not None):
                continue
            loose.append((ref_module, node))
        return loose

    def stale_declarations(self, files: set[str]) -> list[str]:
        """Declarations for an exported module whose expression the code no longer has."""
        return [
            f"{module}: stale computed_translation_keys entry for {expression!r} (the code has no such key site)"
            for (module, expression) in sorted(self.declared)
            if module in files and (module, expression) not in self.used_declarations
        ]


def _explicit_imports(info: ModuleInfo) -> dict[str, str]:
    """The names a module takes from a sibling module: bound name -> defining module.

    ``from .issues import ISSUE_KEY_REPLACED`` binds a name of ``issues``; ``from .
    import issues`` binds the module, which a use spells ``issues.ISSUE_KEY_REPLACED``.
    """
    imports: dict[str, str] = {}
    for ref in info.imports:
        if ref.level != 1:
            continue
        if ref.module is None:
            imports.update({asname or name: name for name, asname in ref.pairs})
            continue
        source = ref.module.split(".")[0]
        imports.update({asname or name: source for name, asname in ref.pairs})
    return imports


def _callee(func: ast.expr) -> str:
    return func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""


def _parameters(func: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    args = func.args
    return {a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs]}


def _default(func: ast.FunctionDef | ast.AsyncFunctionDef, name: str) -> ast.expr | None:
    args = func.args
    positional = [*args.posonlyargs, *args.args]
    defaults = (
        dict(zip([a.arg for a in positional][-len(args.defaults) :], args.defaults, strict=True))
        if args.defaults
        else {}
    )
    defaults |= {a.arg: d for a, d in zip(args.kwonlyargs, args.kw_defaults, strict=True) if d is not None}
    return defaults.get(name)


def _local_values(func: ast.FunctionDef | ast.AsyncFunctionDef, name: str) -> list[ast.expr] | None:
    """What a local variable of ``func`` is assigned; ``None`` when it is not a plain local."""
    values: list[ast.expr] = []
    for node in ast.walk(func):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            values.append(node.value)
        elif isinstance(node, ast.AnnAssign | ast.NamedExpr) and isinstance(node.target, ast.Name):
            if node.target.id == name and node.value is not None:
                values.append(node.value)
        elif isinstance(node, ast.For | ast.comprehension | ast.With | ast.AugAssign):
            targets = [node.target] if not isinstance(node, ast.With) else [i.optional_vars for i in node.items]
            if any(isinstance(t, ast.Name) and t.id == name for t in targets if t is not None):
                return None
    return values or None


def _key_sites(node: ast.AST) -> list[tuple[str, ast.expr]]:
    """``(section, expression)`` for each translation key ``node`` names directly."""
    if isinstance(node, ast.Call):
        return [
            (_call_kind(node), k.value)
            for k in node.keywords
            if k.arg == "translation_key" and not _rereads_key(k.value)
        ]
    if (
        isinstance(node, ast.Assign | ast.AnnAssign)
        and node.value is not None
        and any(t in {"_attr_translation_key", "translation_key"} for t in _string_targets(node))
    ):
        return [] if _rereads_key(node.value) else [("entity", node.value)]
    if isinstance(node, ast.Dict):
        return [
            ("entity", value)
            for key, value in zip(node.keys, node.values, strict=True)
            if isinstance(key, ast.Constant) and key.value == "translation_key" and not _rereads_key(value)
        ]
    return []


def _rereads_key(value: ast.expr) -> bool:
    """``x.translation_key``: a copy of a key that was checked where it was set (diagnostics rows)."""
    return isinstance(value, ast.Attribute) and value.attr == "translation_key"


def check_translation_keys(refs: list[KeyRef], subset: dict[str, Any], files: set[str]) -> list[str]:
    """Every resolved key is in the subset, under the section and platform its site names."""
    entity = subset.get("entity", {})
    exported_platforms = sorted(name for name in entity if f"{name}.py" in files)
    problems: list[str] = []
    for ref in refs:
        problems += ref.problems
        where = f"{ref.module}.py:{ref.lineno}"
        if ref.section == "entity":
            scopes = [ref.platform] if ref.platform else exported_platforms
            keys = {key for scope in scopes for key in entity.get(scope, {})}
            label = f"entity.{ref.platform or '<platform>'}"
        else:
            keys = set(subset.get(ref.section, {}))
            label = ref.section
        problems += [
            f"{where}: translation_key {key!r} is not in strings.json {label}" for key in sorted(ref.keys - keys)
        ]
    return problems


def reduce_icons(icons: dict[str, Any], strings: dict[str, Any], services: set[str]) -> dict[str, Any]:
    """``icons.json`` limited to the entity keys and actions the strings subset keeps."""
    result: dict[str, Any] = {}
    for top, value in icons.items():
        if top == "entity" and isinstance(value, dict):
            kept_entity = {
                platform: {
                    key: icon for key, icon in keys.items() if key in strings.get("entity", {}).get(platform, {})
                }
                for platform, keys in value.items()
            }
            reduced: Any = {platform: keys for platform, keys in kept_entity.items() if keys}
        elif top == "services" and isinstance(value, dict):
            reduced = {key: icon for key, icon in value.items() if key in services}
        else:
            reduced = value
        if reduced:
            result[top] = reduced
    return result


# --- manifest and quality scale ----------------------------------------------------------


def core_manifest(manifest: dict[str, Any], export_map: ExportMap, pr: int) -> dict[str, Any]:
    """The core variant of the core-bound manifest for ``pr`` (plan 2.1)."""
    data = {key: value for key, value in manifest.items() if key not in export_map.manifest_drop}
    for key, first_pr in export_map.manifest_keys_from.items():
        if pr < first_pr:
            data.pop(key, None)
    data["documentation"] = export_map.documentation
    data["loggers"] = list(export_map.loggers)
    tier = export_map.tier(pr)
    if tier is not None:
        data["quality_scale"] = tier
    head = {key: data[key] for key in MANIFEST_HEAD if key in data}
    return head | {key: data[key] for key in sorted(data) if key not in MANIFEST_HEAD}


def _rule_tiers(text: str) -> dict[str, str]:
    tiers: dict[str, str] = {}
    current = "bronze"
    for line in text.splitlines():
        if header := _TIER_HEADER.match(line):
            current = header[1].lower()
        elif rule := _RULE_LINE.match(line):
            tiers[rule[1]] = current
    return tiers


@dataclass(slots=True)
class QualityResult:
    """The generated ``quality_scale.yaml`` and what the exporter learnt writing it."""

    text: str
    statuses: dict[str, str]
    warnings: list[str]
    unmet: list[str]


def _unbacked(rule: str, claim: Claim, *, files: set[str], tests: set[str], actions: set[str]) -> str | None:
    """Why the export cannot back ``claim``, or ``None`` when it can."""
    if claim.status == "exempt" and rule in ACTION_RULES and actions:
        return f"claimed exempt but the export registers actions ({', '.join(sorted(actions))})"
    if claim.status != "done":
        return None
    needed_tests = list(claim.tests)
    if rule in TEST_RULES:
        if not tests:
            return "claimed done but the export carries no core tests"
        default = TEST_RULES[rule]
        if not needed_tests and default is not None:
            needed_tests = [default]
    missing = [f for f in claim.files if f not in files] + [t for t in needed_tests if t not in tests]
    if missing:
        return f"claimed done but {', '.join(missing)} {'is' if len(missing) == 1 else 'are'} not in the export"
    return None


def core_quality_scale(  # noqa: C901, PLR0912 - one rule ladder per quality-scale status
    repo_text: str,
    export_map: ExportMap,
    pr: int,
    *,
    files: set[str],
    tests: set[str],
    actions: set[str],
) -> QualityResult:
    """``quality_scale.yaml`` for ``pr``; raises on a false claim, writes ``todo`` for an unbacked one."""
    repo = yaml.safe_load(repo_text)["rules"]
    tiers = _rule_tiers(repo_text)
    claims = export_map.claims(pr)
    problems: list[str] = []
    warnings: list[str] = []
    problems += [f"quality_scale: PR claim for unknown rule {rule!r}" for rule in claims if rule not in repo]
    lines = ["rules:"]
    current_tier = None
    statuses: dict[str, str] = {}
    for rule, value in repo.items():
        if tiers.get(rule) != current_tier:
            current_tier = tiers.get(rule)
            if len(lines) > 1:
                lines.append("")
            lines.append(f"  # {str(current_tier).capitalize()}")
        repo_status = value["status"] if isinstance(value, dict) else value
        repo_comment = value.get("comment") if isinstance(value, dict) else None
        claim = claims.get(rule, Claim(status="todo"))
        status, comment = claim.status, claim.comment
        if rule == "brands" and not export_map.brands_merged:
            status, comment = "todo", None
        if status == "done" and repo_status != "done":
            problems.append(f"quality_scale: PR claims {rule} done but the repository has it {repo_status}")
        if status == "exempt" and comment is None:
            comment = repo_comment
            if comment is None:
                problems.append(f"quality_scale: {rule} exempt without a comment here or in the repository")
        if status != "todo" and (why := _unbacked(rule, claim, files=files, tests=tests, actions=actions)):
            warnings.append(f"quality_scale: {rule} {why}; written as todo")
            status, comment = "todo", None
        statuses[rule] = status
        if comment:
            lines += [f"  {rule}:", f"    status: {status}", f"    comment: {json.dumps(comment)}"]
        else:
            lines.append(f"  {rule}: {status}")
    if problems:
        raise ExportError(problems)
    tier = export_map.tier(pr)
    unmet: list[str] = []
    if tier is not None:
        required = TIERS[: TIERS.index(tier) + 1]
        unmet = sorted(r for r, t in tiers.items() if t in required and statuses.get(r) not in {"done", "exempt"})
        if unmet:
            warnings.append(
                f"quality_scale: tier {tier} declared but these rules are todo"
                f" (hassfest rejects that): {', '.join(unmet)}"
            )
    return QualityResult("\n".join(lines) + "\n", statuses, warnings, unmet)


# --- export ------------------------------------------------------------------------------


@dataclass(slots=True)
class Export:
    """An export held in memory: component and test files plus what the run found."""

    pr: int
    component: dict[str, bytes]
    tests: dict[str, bytes]
    closure_added: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    unmet: list[str] = field(default_factory=list)
    cuts: dict[str, list[str]] = field(default_factory=dict)
    strict_typing: bool = False

    @property
    def ready(self) -> bool:
        """Whether the declared tier's rules are all met: an export with unmet rules is not a submission."""
        return not self.unmet


def _overlay_only_modules(repo_root: Path, core_dir: Path) -> set[str]:
    overlay = repo_root / OVERLAY
    if not overlay.is_dir():
        return set()
    names = {p.stem if p.is_file() else p.name for p in overlay.iterdir() if p.suffix == ".py" or p.is_dir()}
    core = {p.stem if p.is_file() else p.name for p in core_dir.iterdir()}
    return {name for name in names - core if not name.startswith("__")}


def _services(text: str) -> set[str]:
    data = yaml.safe_load(text) or {}
    return set(data) if isinstance(data, dict) else set()


def _test_cases(tests: dict[str, bytes]) -> set[str]:
    """The exported test files that hold at least one test case.

    A package initializer, a fixture module and a snapshot keep a test suite
    importable, but they prove nothing about the code a rule claims; only a
    ``test_*`` function (module level or on a class) does.
    """
    cases: set[str] = set()
    for name, data in tests.items():
        if not name.endswith(".py"):
            continue
        tree = ast.parse(data.decode("utf-8"))
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)]
        classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
        if any(node.name.startswith("test") for node in functions) or any(
            isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef) and member.name.startswith("test")
            for node in classes
            for member in node.body
        ):
            cases.add(name)
    return cases


def _registered_names(call: ast.Call, parents: dict[int, ast.AST]) -> tuple[list[str] | None, str | None]:
    """The action a registration call registers, and why the exporter cannot tell when it cannot.

    The name is the third positional argument of Home Assistant's
    ``async_register_*_service`` helpers (``hass, domain, service``), the second
    of ``hass.services.async_register`` (``domain, service``), or the ``service``
    keyword. A literal is the action; a variable the enclosing ``for`` unpacks
    from a literal sequence names each action of that sequence.
    """
    keyword = {key.arg: key.value for key in call.keywords if key.arg}
    expr = keyword.get("service")
    if expr is None:
        index = 1 if _callee(call.func) == "async_register" else 2
        expr = call.args[index] if len(call.args) > index else None
    if expr is None:
        return None, f"{call.func.lineno}: a registration call names no action"
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return [expr.value], None
    if isinstance(expr, ast.Name) and (items := _loop_names(expr, parents)) is not None:
        names = [item.value for item in items if isinstance(item, ast.Constant) and isinstance(item.value, str)]
        if len(names) == len(items):
            return names, None
    return None, f"{expr.lineno}: cannot tell which action {ast.unparse(expr)} registers"


def _loop_names(expr: ast.Name, parents: dict[int, ast.AST]) -> list[ast.expr] | None:
    """The expressions a ``for`` loop (or comprehension) in scope binds ``expr`` to, when it unpacks literals."""
    current = parents.get(id(expr))
    while current is not None and not isinstance(
        current, ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
    ):
        if isinstance(current, ast.For) and isinstance(current.target, ast.Tuple):
            index = next(
                (
                    i
                    for i, target in enumerate(current.target.elts)
                    if isinstance(target, ast.Name) and target.id == expr.id
                ),
                None,
            )
            sequence: ast.expr = current.iter
            if index is not None and isinstance(sequence, ast.Tuple | ast.List):
                rows = [row for row in sequence.elts if isinstance(row, ast.Tuple) and len(row.elts) > index]
                if len(rows) == len(sequence.elts) and rows:
                    return [row.elts[index] for row in rows]
        current = parents.get(id(current))
    return None


def _is_registration(callee: str) -> bool:
    """Whether a callee name is one of Home Assistant's action-registration helpers."""
    return callee == "async_register" or (callee.startswith("async_register") and callee.endswith("_service"))


def registered_actions(infos: dict[str, ModuleInfo]) -> tuple[set[str], list[str]]:
    """The actions the exported modules register, and the registrations the exporter cannot read.

    The registrations in the code are the evidence (R7 ``action-setup``,
    ``docs-actions``): a descriptor file alone says what an action looks like,
    never that one exists.
    """
    actions: set[str] = set()
    problems: list[str] = []
    for name, info in sorted(infos.items()):
        if info.tree is None:
            continue
        parents = {id(child): parent for parent in ast.walk(info.tree) for child in ast.iter_child_nodes(parent)}
        for node in ast.walk(info.tree):
            if not isinstance(node, ast.Call) or not _is_registration(_callee(node.func)):
                continue
            found, problem = _registered_names(node, parents)
            if found is not None:
                actions |= set(found)
            elif problem is not None:
                problems.append(f"{name}.py:{problem}")
    return actions, problems


def _action_disagreement(registered: set[str], described: set[str], files: set[str]) -> list[str]:
    """Why the code's registrations and ``services.yaml`` cannot both be right, if they cannot.

    A core pull request ships the registrations and the descriptor file of the
    actions it adds; one without the other is a half registration, and a name in
    only one of them is a rename someone forgot on the other side.
    """
    problems: list[str] = []
    if registered and SERVICES_YAML not in files:
        problems.append(
            f"services.py registers {', '.join(sorted(registered))} but the export carries no {SERVICES_YAML}"
        )
    if described and not registered:
        problems += [
            f"{name}: described in {SERVICES_YAML} but no exported module registers it" for name in sorted(described)
        ]
    problems += [
        f"{name}: registered in the exported code but not described in {SERVICES_YAML}"
        for name in sorted(registered - described)
    ]
    problems += [
        f"{name}: described in {SERVICES_YAML} but not registered by the exported code"
        for name in sorted(described - registered)
    ]
    return problems


def _dump_json(data: dict[str, Any]) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def _strip_local_noqa(source: bytes) -> bytes:
    """Drop repository-only lint codes from Python comments."""
    text = io.StringIO(source.decode("utf-8"))
    lines = text.readlines()
    text.seek(0)
    for token in tokenize.generate_tokens(text.readline):
        if token.type != tokenize.COMMENT or not (directive := _NOQA.match(token.string)):
            continue
        codes = re.split(r"[, \t]+", directive["codes"])
        kept = [code for code in codes if code.upper() not in _LOCAL_NOQA_CODES]
        if kept == codes:
            continue

        suffix = token.string[directive.end() :]
        if kept:
            comment = directive["prefix"] + ", ".join(kept) + suffix
        else:
            # Keep a separate trailing directive, such as a feature marker.
            _, marker, detail = suffix.partition("#")
            comment = marker + detail
        row, start = token.start
        line = lines[row - 1]
        prefix = line[:start] if comment else line[:start].rstrip()
        lines[row - 1] = prefix + comment + line[token.end[1] :]
    return "".join(lines).encode()


def _core_style(files: dict[str, bytes]) -> dict[str, bytes]:
    """Rewrite the export's Python to the style core's ruff enforces: its isort sections, then its formatter.

    A cut leaves text that is right, not pretty: dropping the type-only imports
    of a ``TYPE_CHECKING`` block takes the blank line between the two groups with
    them, and a registration tuple cut down to one item keeps the three-line
    shape. A file copied byte for byte from ``integration/`` has core's isort
    complaint too, because core sorts ``homeassistant`` first-party where this
    repository sorts it third-party. Both are ruff's job, on the written text, so
    nothing here has to re-implement the rules.
    """
    pythons = {name: _strip_local_noqa(content) for name, content in files.items() if name.endswith(".py")}
    if not pythons:
        return dict(files)
    if importlib.util.find_spec("ruff") is None:
        raise ExportError(["the export formats its files with ruff, which this environment does not have (uv sync)"])
    with tempfile.TemporaryDirectory(prefix="export-core-") as tmp:
        root = Path(tmp)
        for name, content in pythons.items():
            file = root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(content)
        flags = [f"--config={key}={json.dumps(value)}" for key, value in CORE_RUFF_CONFIG.items()]
        for run in _CORE_RUFF_RUNS:
            done = subprocess.run(  # noqa: S603 - a fixed argv of ruff's own flags
                [sys.executable, "-m", "ruff", *run, "--isolated", *flags, str(root)],
                capture_output=True,
                text=True,
                check=False,
            )
            if done.returncode != 0:
                raise ExportError([f"ruff {run[0]} on the export failed: {done.stderr.strip() or done.stdout.strip()}"])
        styled = {name: (root / name).read_bytes() for name in pythons}
    return {**files, **styled}


def _internal_reference_problems(component: dict[str, bytes], tests: dict[str, bytes]) -> list[str]:
    """Find internal references in the files as they would be written."""
    problems = []
    for group, files in (("component", component), ("tests", tests)):
        for name, blob in sorted(files.items()):
            if Path(name).suffix not in (".py", ".json", ".yaml"):
                continue
            path = f"{group}/{name}"
            allowed = _REFERENCE_EXCEPTIONS.get(path, set())
            for lineno, line in enumerate(blob.decode("utf-8").splitlines(), 1):
                if (match := _INTERNAL_REFERENCE.search(line)) and line.strip() not in allowed:
                    problems.append(f"{path}:{lineno}: internal export reference {match[0]!r}")
    return problems


@dataclass(slots=True)
class _Staged:
    """One pass over the file set: the cut modules and their analysis, and what the pass added or missed."""

    infos: dict[str, ModuleInfo]
    texts: dict[str, str]
    cuts: dict[str, Cut]
    closure_added: list[str]
    missing: dict[str, list[str]]
    selected: set[str]


def _stage(
    files: list[str],
    core_dir: Path,
    export_map: ExportMap,
    pr: int,
    all_modules: set[str],
    hint: set[str],
    *,
    with_closure: bool,
) -> _Staged:
    """Cut every module of the set for ``pr`` and follow its imports.

    ``hint`` is what the previous pass ended with. The cuts depend on which
    modules the export carries (a ``# feature:`` marker on a line of a later
    module goes with that module), and the imports of a cut module decide what it
    carries, so the caller repeats the pass with its own result until the set
    stops growing.
    """
    infos: dict[str, ModuleInfo] = {}
    texts: dict[str, str] = {}
    cuts: dict[str, Cut] = {}
    closure_added: list[str] = []
    missing: dict[str, list[str]] = {}
    selected = set(files)
    pending = [name for name in files if name.endswith(".py")]
    while pending:
        name = pending.pop(0)
        cut = cut_module(
            name.removesuffix(".py"),
            (core_dir / name).read_text(encoding="utf-8"),
            export_map=export_map,
            pr=pr,
            exported=hint,
            modules=all_modules,
        )
        if cut.removed:
            cuts[name] = cut
        texts[name] = cut.text
        info = analyse_module(name.removesuffix(".py"), cut.text)
        infos[info.name] = info
        for ref in info.imports:
            ref.targets = _resolve_targets(ref, all_modules)
            for target in ref.targets:
                target_file = f"{target}.py"
                if target not in all_modules or target_file in selected:
                    continue
                if with_closure:
                    selected.add(target_file)
                    closure_added.append(target_file)
                    pending.append(target_file)
                else:
                    suffix = " (TYPE_CHECKING)" if ref.type_checking else ""
                    missing.setdefault(target_file, []).append(f"{name}:{ref.lineno}{suffix}")
    return _Staged(infos, texts, cuts, closure_added, missing, selected)


def build_export(  # noqa: C901, PLR0912, PLR0915 - the export pipeline in order; every stage collects problems
    repo_root: Path, pr: int, *, map_path: Path | None = None, with_closure: bool = False
) -> Export:
    """Assemble the export for ``pr`` in memory; raise :class:`ExportError` on any problem."""
    export_map = load_map(repo_root / (map_path or DEFAULT_MAP))
    core_dir = repo_root / CORE_TREE / export_map.domain
    problems: list[str] = []
    files = export_map.files(pr)
    problems = [
        f"{name}: listed for a PR <= {pr} but missing from {CORE_TREE / export_map.domain}"
        for name in files
        if not (core_dir / name).is_file()
    ]
    problems += [
        f"{name}: the core-bound tree has none to derive the core variant from"
        for name in GENERATED
        if not (core_dir / name).is_file()
    ]
    if problems:
        raise ExportError(problems)

    all_modules = {p.stem for p in core_dir.glob("*.py")}
    selected = set(files)
    staged = _stage(files, core_dir, export_map, pr, all_modules, selected, with_closure=with_closure)
    for _ in range(_MAX_STAGES):
        if not with_closure or set(staged.selected) == selected:
            break
        selected = set(staged.selected)
        staged = _stage(files, core_dir, export_map, pr, all_modules, selected, with_closure=True)
    infos, texts, cuts = staged.infos, staged.texts, staged.cuts
    closure_added, missing = staged.closure_added, staged.missing
    selected = set(staged.selected)
    registrations = export_map.registrations
    if registrations is not None and registrations.module in selected:
        # A scheduled member or a marked statement may have carried a declared
        # tuple out before this step (FEATURES, review P.23a M2); the tuple
        # names already cut are not missing.
        already = cuts[registrations.module].removed if registrations.module in cuts else []
        registered = cut_registrations(
            texts[registrations.module],
            export_map=export_map,
            exported=selected,
            modules=all_modules,
            already_cut=already,
        )
        texts[registrations.module] = registered.text
        if registered.removed:
            cuts[registrations.module] = registered
        infos[registered.name.removesuffix(".py")] = analyse_module(
            registered.name.removesuffix(".py"), registered.text
        )

    overlay_only = _overlay_only_modules(repo_root, core_dir)
    for info in infos.values():
        problems += custom_only_problems(info, export_map.domain, overlay_only)
    tests_root = repo_root / export_map.tests_source
    tests: dict[str, bytes] = {}
    for name in export_map.tests(pr):
        source = tests_root / name
        if not source.is_file():
            problems.append(f"test {name}: missing under {export_map.tests_source}")
            continue
        tests[name] = source.read_bytes()
        if name.endswith(".py"):
            test_info = analyse_module(name.removesuffix(".py"), tests[name].decode("utf-8"))
            problems += test_import_problems(test_info, export_map.domain, overlay_only)
    if missing:
        problems += [
            f"{target}: imported by {', '.join(sorted(set(where)))} but not in PRs 1..{pr}"
            " (move the code, add the file to a row, or export with --with-closure)"
            for target, where in sorted(missing.items())
        ]
    if problems:
        raise ExportError(problems)

    for module, companion in COMPANIONS.items():
        if module in closure_added and companion not in selected and (core_dir / companion).is_file():
            selected.add(companion)
            closure_added.append(companion)
    exported = [name for name in files if name in selected] + closure_added
    file_set = set(exported)
    described = _services((core_dir / SERVICES_YAML).read_text("utf-8")) if SERVICES_YAML in file_set else set()
    actions, action_problems = registered_actions(infos)
    problems += action_problems
    problems += _action_disagreement(actions, described, file_set)
    services = actions | described
    full = json.loads((core_dir / STRINGS).read_text("utf-8"))
    resolver = KeyResolver(infos, export_map.computed_keys)
    platforms = {name for name in full.get("entity", {}) if f"{name}.py" in file_set}
    platforms |= {name for name in infos if name in full.get("entity", {})}
    refs = resolver.refs(platforms, export_map.entity_platforms)
    # The strings ride what the exported code can reach: resolved translation-key sites pick the
    # entity and issue keys; literals pick everything else (WP-P.23b2, review M1 #1).
    usage = build_usage(infos, file_set, services, refs)
    subset = reduce_strings(full, usage)
    apply_strings_overrides(subset, export_map.strings_overrides, pr)
    problems += resolve_placeholders(subset, full, export_map.domain)
    problems += check_translation_keys(refs, subset, file_set)
    problems += resolver.stale_declarations(file_set)
    notes: list[str] = []

    manifest = core_manifest(json.loads((core_dir / MANIFEST).read_text("utf-8")), export_map, pr)
    try:
        quality = core_quality_scale(
            (core_dir / QUALITY_SCALE).read_text("utf-8"),
            export_map,
            pr,
            files=file_set,
            tests=_test_cases(tests),
            actions=actions,
        )
    except ExportError as err:
        problems += err.problems
        quality = QualityResult("", {}, [], [])
    warnings = quality.warnings
    if not tests:
        warnings.append(f"no core tests for PRs 1..{pr} under {export_map.tests_source} (P.22 ports them)")

    component = {name: texts[name].encode() if name in texts else (core_dir / name).read_bytes() for name in exported}
    component[MANIFEST] = _dump_json(manifest)
    component[STRINGS] = _dump_json(subset)
    icons = reduce_icons(json.loads((core_dir / ICONS).read_text("utf-8")), subset, services)
    if icons:
        component[ICONS] = _dump_json(icons)
    component[QUALITY_SCALE] = quality.text.encode()
    component = _core_style(component)
    tests = _core_style(tests)
    if pr <= export_map.guard_through:
        problems += _internal_reference_problems(component, tests)
    if problems:
        raise ExportError(problems)
    return Export(
        pr=pr,
        component=component,
        tests=tests,
        closure_added=closure_added,
        warnings=warnings,
        notes=notes,
        unmet=quality.unmet,
        cuts={name: sorted(cut.removed) for name, cut in cuts.items()},
        strict_typing=quality.statuses.get("strict-typing") == "done",
    )


def check_core_checkout(dest: Path) -> None:
    """Refuse to write into anything that is not a Home Assistant core checkout."""
    if not (dest / "homeassistant" / "components").is_dir() or not (dest / "script" / "hassfest").is_dir():
        raise ExportError([f"{dest}: not a Home Assistant core checkout (homeassistant/components, script/hassfest)"])


def update_strict_typing(dest: Path, domain: str, *, enabled: bool) -> bool:
    """Add or remove the domain's line in core's ``.strict-typing``, keeping its order; returns whether it changed."""
    path = dest / STRICT_TYPING_FILE
    line = f"homeassistant.components.{domain}.*"
    lines = path.read_text("utf-8").splitlines() if path.is_file() else []
    if (line in lines) == enabled:
        return False
    if not enabled:
        lines.remove(line)
    else:
        index = next(
            (i for i, text in enumerate(lines) if text.startswith("homeassistant.components.") and text > line),
            len(lines),
        )
        lines.insert(index, line)
    path.write_text("\n".join(lines) + "\n", "utf-8")
    return True


def write_export(export: Export, dest: Path, domain: str) -> tuple[Path, Path]:
    """Replace the integration and its test directory in ``dest`` with the export."""
    check_core_checkout(dest)
    update_strict_typing(dest, domain, enabled=export.strict_typing)
    component_dir = dest / "homeassistant" / "components" / domain
    tests_dir = dest / "tests" / "components" / domain
    for target, files in ((component_dir, export.component), (tests_dir, export.tests)):
        if target.exists():
            shutil.rmtree(target)
        if not files:
            continue
        for name, content in files.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    return component_dir, tests_dir


def _print_listing(export: Export, domain: str) -> None:
    """Print the exported files, warnings, readiness and notes."""
    print(f"PR {export.pr}: {len(export.component)} component files, {len(export.tests)} test files")
    for name in sorted(export.component):
        tag = " (closure)" if name in export.closure_added else " (generated)" if name in GENERATED else ""
        print(f"  homeassistant/components/{domain}/{name}{tag}")
    for name in sorted(export.tests):
        print(f"  tests/components/{domain}/{name}")
    for name, removed in sorted(export.cuts.items()):
        print(f"cut: {name}: {', '.join(removed)}")
    for warning in export.warnings:
        print(f"warning: {warning}")
    if export.unmet:
        print(f"submission: NOT READY - {len(export.unmet)} rules of the declared tier are not met")
    if export.strict_typing:
        print(f"strict typing: homeassistant.components.{domain}.* in {STRICT_TYPING_FILE}")
    for note in export.notes:
        print(f"note: {note}")


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--pr", type=int, required=True, help="core PR number (plan section 3)")
    parser.add_argument("--dest", type=Path, help="core checkout to write into; without it, list only")
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP, help="export map, relative to the repository")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help=argparse.SUPPRESS)
    parser.add_argument(
        "--with-closure",
        action="store_true",
        help="add modules of later rows that the row files import, instead of failing (listed in the output)",
    )
    args = parser.parse_args(argv)
    try:
        export = build_export(args.repo_root, args.pr, map_path=args.map, with_closure=args.with_closure)
        domain = load_map(args.repo_root / args.map).domain
        if args.dest is not None:
            component_dir, tests_dir = write_export(export, args.dest.resolve(), domain)
    except ExportError as err:
        print(f"export_core: PR {args.pr} cannot be exported:", file=sys.stderr)
        for problem in err.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    _print_listing(export, domain)
    if args.dest is not None:
        print(f"written: {component_dir}")
        print(f"written: {tests_dir}" if export.tests else f"removed (no tests): {tests_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
