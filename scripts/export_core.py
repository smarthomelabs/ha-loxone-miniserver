#!/usr/bin/env python3
"""Write one core pull request's file subset into a Home Assistant core checkout (WP-P.21).

Core plan section 1.1: a file not yet merged in core has this repository as its
source, and this script writes it into a core checkout. Which files belong to
which pull request is ``docs/core/export-map.yaml`` (plan section 3); an export
for PR ``n`` is cumulative over the rows ``1..n``.

What it writes under ``<dest>/homeassistant/components/loxone_miniserver/``:

* the row files of ``integration/loxone_miniserver/``, byte for byte;
* ``manifest.json``, the core variant (plan 2.1): no ``version``, no
  ``issue_tracker``, the core documentation URL, ``loggers: ["aioloxone"]``,
  ``quality_scale`` set to the row's tier, and keys the map schedules for a
  later PR (``dhcp`` from PR 2) left out;
* ``strings.json`` reduced to the keys the exported files use (plan 2.4), and a
  check that every ``translation_key`` in those files resolves in it;
* ``icons.json`` reduced to the entity keys and actions that survive;
* ``quality_scale.yaml`` for that PR (plan 2.7): a rule is ``done`` or
  ``exempt`` only when a row up to ``n`` claims it, every other rule ``todo``,
  and ``brands`` stays ``todo`` until the map says the brands PR merged;
* never ``brand/`` or ``translations/`` (custom build only).

And under ``<dest>/tests/components/loxone_miniserver/`` the row's tests from
the map's ``tests_source``. Both target directories are replaced as a whole, so
the checkout holds exactly the subset.

It fails loudly (exit 1, nothing written) when an exported file imports
custom-only code (``compat``, ``takeover``, ``legacy_compat``, any module only
``custom/overlay/`` has, or this integration by an absolute name), when a row
file imports a module of a later row (``--with-closure`` adds those instead and
lists them), when a ``translation_key`` does not resolve, or when a claimed
``done`` rule is not ``done`` in the repository's own ``quality_scale.yaml``.

Usage::

    uv run --frozen python scripts/export_core.py --pr 1                 # list only
    uv run --frozen python scripts/export_core.py --pr 1 --dest ../core  # write
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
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
#: Home Assistant flow helpers that abort with a fixed reason the code never spells out.
IMPLIED_KEYS = {
    "_abort_if_unique_id_configured": frozenset({"already_configured"}),
    "_abort_if_unique_id_mismatch": frozenset({"unique_id_mismatch"}),
    "async_update_reload_and_abort": frozenset({"reauth_successful", "reconfigure_successful"}),
}
#: Data files a module cannot work without; a closure that adds the module adds them.
COMPANIONS = {"services.py": SERVICES_YAML}
#: Rules that a PR without core tests cannot honestly claim.
TEST_RULES = frozenset({"config-flow-test-coverage", "test-coverage"})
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
class PrRow:
    """One row of plan section 3 as the exporter needs it."""

    number: int
    title: str
    tier: str | None
    files: tuple[str, ...]
    tests: tuple[str, ...]
    quality_scale: dict[str, tuple[str, str | None]]
    merged: bool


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

    def claims(self, pr: int) -> dict[str, tuple[str, str | None]]:
        """Quality-scale claims of rows ``1..pr``; a later row overrides an earlier one."""
        merged: dict[str, tuple[str, str | None]] = {}
        for row in self.rows(pr):
            merged.update(row.quality_scale)
        return merged


def _claim(rule: str, value: Any, where: str) -> tuple[str, str | None]:
    if isinstance(value, str):
        status, comment = value, None
    elif isinstance(value, dict) and set(value) <= {"status", "comment"} and "status" in value:
        status, comment = value["status"], value.get("comment")
    else:
        raise ExportError([f"{where}: quality_scale.{rule} must be a status or {{status, comment}}"])
    if status not in QUALITY_STATUSES:
        raise ExportError([f"{where}: quality_scale.{rule} has unknown status {status!r}"])
    if status == "exempt" and not comment and not isinstance(value, str):
        raise ExportError([f"{where}: quality_scale.{rule} is exempt without a comment"])
    return status, comment


def load_map(path: Path) -> ExportMap:  # noqa: C901 - one validation ladder, each branch one map rule
    """Read and validate the export map."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("prs"), dict) or not data["prs"]:
        raise ExportError([f"{path}: needs a mapping with a non-empty 'prs' mapping"])
    problems: list[str] = []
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


@dataclass(slots=True)
class TranslationRef:
    """One ``translation_key`` in code: a literal, an f-string prefix, or unresolved."""

    module: str
    lineno: int
    kind: str
    value: str | None = None
    prefix: str | None = None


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
    translation_refs: list[TranslationRef] = field(default_factory=list)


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
    info = ModuleInfo(name=name)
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
                ImportRef(node.lineno, node.module, names, node.level, type_checking=id(node) in type_checking)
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
        if isinstance(node, ast.Call):
            for keyword in node.keywords:
                if keyword.arg == "translation_key":
                    info.translation_refs.append(_translation_ref(name, _call_kind(node), keyword.value))
        if isinstance(node, ast.Assign | ast.AnnAssign):
            for target_name in _string_targets(node):
                if target_name in {"_attr_translation_key", "translation_key"} and node.value is not None:
                    info.translation_refs.append(_translation_ref(name, "entity", node.value))
    return info


def _translation_ref(module: str, kind: str, value: ast.expr) -> TranslationRef:
    ref = TranslationRef(module=module, lineno=value.lineno, kind=kind)
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        ref.value = value.value
    elif isinstance(value, ast.JoinedStr) and value.values:
        first = value.values[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str) and first.value:
            ref.prefix = first.value
    elif isinstance(value, ast.Name):
        ref.value = None
        ref.prefix = f"\0name:{value.id}"
    return ref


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


# --- strings -------------------------------------------------------------------------


@dataclass(slots=True)
class Usage:
    """String identifiers the exported code names."""

    literals: set[str]
    prefixes: set[str]
    files: set[str]
    services: set[str]

    def uses(self, key: str) -> bool:
        """Whether ``key`` is named by the code, literally or by an f-string prefix."""
        return key in self.literals or any(key.startswith(p) for p in self.prefixes)


def build_usage(infos: dict[str, ModuleInfo], files: set[str], services: set[str]) -> Usage:
    """The identifier pool: literals of exported modules; of ``const``-like modules only referenced constants."""
    referenced: set[str] = set()
    for info in infos.values():
        if info.name != "const":
            referenced |= info.used_names
    literals: set[str] = set()
    prefixes: set[str] = set()
    for helper, keys in IMPLIED_KEYS.items():
        if helper in referenced:
            literals |= keys
    for info in infos.values():
        prefixes |= info.prefixes
        if info.name == "const":
            for target, found in info.top_level_literals.items():
                if target in referenced:
                    literals |= found
            continue
        literals |= info.literals
    return Usage(literals=literals, prefixes=prefixes, files=files, services=services)


def _keyed(section: dict[str, Any], usage: Usage) -> dict[str, Any]:
    return {key: value for key, value in section.items() if usage.uses(key)}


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
                else:
                    section[key] = child
            reduced: dict[str, Any] = section
        elif top == "entity":
            reduced = {}
            for platform, keys in value.items():
                if f"{platform}.py" in usage.files and isinstance(keys, dict):
                    kept = _keyed(keys, usage)
                    if kept:
                        reduced[platform] = kept
        elif top == "services":
            reduced = {key: child for key, child in value.items() if key in usage.services}
        elif top == "system_health":
            reduced = value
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


def check_translation_refs(
    infos: dict[str, ModuleInfo], subset: dict[str, Any], files: set[str]
) -> tuple[list[str], list[str]]:
    """Every literal ``translation_key`` resolves in the subset; returns (problems, unresolved notes)."""
    constants: dict[str, str] = {}
    for info in infos.values():
        constants.update(info.constants)
    entity = subset.get("entity", {})
    platforms = {name for name in entity if f"{name}.py" in files}
    problems: list[str] = []
    notes: list[str] = []
    for info in infos.values():
        for ref in info.translation_refs:
            where = f"{ref.module}.py:{ref.lineno}"
            value, prefix = ref.value, ref.prefix
            if prefix is not None and prefix.startswith("\0name:"):
                value, prefix = constants.get(prefix.removeprefix("\0name:")), None
            if value is None and prefix is None:
                notes.append(f"{where}: {ref.kind} translation_key computed at runtime, not checked")
                continue
            if ref.kind == "entity":
                scopes = [ref.module] if ref.module in platforms else sorted(platforms)
                keys = {key for scope in scopes for key in entity.get(scope, {})}
                label = f"entity.{ref.module if ref.module in platforms else '<platform>'}"
            else:
                keys = set(subset.get(ref.kind, {}))
                label = ref.kind
            if value is not None and value not in keys:
                problems.append(f"{where}: translation_key {value!r} is not in strings.json {label}")
            elif prefix is not None and not any(key.startswith(prefix) for key in keys):
                problems.append(f"{where}: no strings.json {label} key starts with {prefix!r}")
    return problems, notes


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


def core_quality_scale(  # noqa: C901, PLR0912 - one rule ladder per quality-scale status
    repo_text: str, export_map: ExportMap, pr: int, *, has_tests: bool
) -> tuple[str, list[str]]:
    """``quality_scale.yaml`` for ``pr``; returns (text, warnings) or raises on a false claim."""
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
        status, comment = claims.get(rule, ("todo", None))
        if rule == "brands" and not export_map.brands_merged:
            status, comment = "todo", None
        if status == "done" and repo_status != "done":
            problems.append(f"quality_scale: PR claims {rule} done but the repository has it {repo_status}")
        if status == "exempt" and comment is None:
            comment = repo_comment
            if comment is None:
                problems.append(f"quality_scale: {rule} exempt without a comment here or in the repository")
        if status == "done" and rule in TEST_RULES and not has_tests:
            warnings.append(f"quality_scale: {rule} claimed done but the export carries no core tests")
        statuses[rule] = status
        if comment:
            lines += [f"  {rule}:", f"    status: {status}", f"    comment: {json.dumps(comment)}"]
        else:
            lines.append(f"  {rule}: {status}")
    if problems:
        raise ExportError(problems)
    tier = export_map.tier(pr)
    if tier is not None:
        required = TIERS[: TIERS.index(tier) + 1]
        unmet = sorted(r for r, t in tiers.items() if t in required and statuses.get(r) not in {"done", "exempt"})
        if unmet:
            warnings.append(
                f"quality_scale: tier {tier} declared but these rules are todo"
                f" (hassfest rejects that): {', '.join(unmet)}"
            )
    return "\n".join(lines) + "\n", warnings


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


def _dump_json(data: dict[str, Any]) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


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
    infos: dict[str, ModuleInfo] = {}
    pending = [name for name in files if name.endswith(".py")]
    selected = set(files)
    closure_added: list[str] = []
    missing: dict[str, list[str]] = {}
    while pending:
        name = pending.pop(0)
        info = analyse_module(name.removesuffix(".py"), (core_dir / name).read_text(encoding="utf-8"))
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

    overlay_only = _overlay_only_modules(repo_root, core_dir)
    for info in infos.values():
        problems += custom_only_problems(info, export_map.domain, overlay_only)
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
    services = _services((core_dir / SERVICES_YAML).read_text("utf-8")) if SERVICES_YAML in file_set else set()
    usage = build_usage(infos, file_set, services)
    full = json.loads((core_dir / STRINGS).read_text("utf-8"))
    subset = reduce_strings(full, usage)
    problems += resolve_placeholders(subset, full, export_map.domain)
    ref_problems, notes = check_translation_refs(infos, subset, file_set)
    problems += ref_problems

    tests_root = repo_root / export_map.tests_source
    tests: dict[str, bytes] = {}
    for name in export_map.tests(pr):
        source = tests_root / name
        if not source.is_file():
            problems.append(f"test {name}: missing under {export_map.tests_source}")
            continue
        tests[name] = source.read_bytes()

    manifest = core_manifest(json.loads((core_dir / MANIFEST).read_text("utf-8")), export_map, pr)
    try:
        qs_text, warnings = core_quality_scale(
            (core_dir / QUALITY_SCALE).read_text("utf-8"), export_map, pr, has_tests=bool(tests)
        )
    except ExportError as err:
        problems += err.problems
        qs_text, warnings = "", []
    if problems:
        raise ExportError(problems)
    if not tests:
        warnings.append(f"no core tests for PRs 1..{pr} under {export_map.tests_source} (P.22 ports them)")

    component = {name: (core_dir / name).read_bytes() for name in exported}
    component[MANIFEST] = _dump_json(manifest)
    component[STRINGS] = _dump_json(subset)
    component[ICONS] = _dump_json(reduce_icons(json.loads((core_dir / ICONS).read_text("utf-8")), subset, services))
    component[QUALITY_SCALE] = qs_text.encode()
    return Export(pr=pr, component=component, tests=tests, closure_added=closure_added, warnings=warnings, notes=notes)


def check_core_checkout(dest: Path) -> None:
    """Refuse to write into anything that is not a Home Assistant core checkout."""
    if not (dest / "homeassistant" / "components").is_dir() or not (dest / "script" / "hassfest").is_dir():
        raise ExportError([f"{dest}: not a Home Assistant core checkout (homeassistant/components, script/hassfest)"])


def write_export(export: Export, dest: Path, domain: str) -> tuple[Path, Path]:
    """Replace the integration and its test directory in ``dest`` with the export."""
    check_core_checkout(dest)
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
    print(f"PR {args.pr}: {len(export.component)} component files, {len(export.tests)} test files")
    for name in sorted(export.component):
        tag = " (closure)" if name in export.closure_added else " (generated)" if name in GENERATED else ""
        print(f"  homeassistant/components/{domain}/{name}{tag}")
    for name in sorted(export.tests):
        print(f"  tests/components/{domain}/{name}")
    for warning in export.warnings:
        print(f"warning: {warning}")
    for note in export.notes:
        print(f"note: {note}")
    if args.dest is not None:
        print(f"written: {component_dir}")
        print(f"written: {tests_dir}" if export.tests else f"removed (no tests): {tests_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
