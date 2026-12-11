"""The quality-scale checks themselves (WP-B.2).

Each function is the custom-integration substitute for one check that only
Home Assistant core runs — hassfest skips ``quality_scale.yaml`` for custom
integrations (``validate_iqs_file`` returns early when ``not
integration.core``, R7 §1 [O] core code, ``script/hassfest/quality_scale.py``)
and the core pylint plugin does not leave core's layout (R7 §1 [D] its README).
The table in ``docs/rework/prompts/WP-B.2-quality-scale-suite.md`` maps every
function to its rule.

A check takes plain data (parsed source trees, JSON, markdown, a file path)
and returns a list of problem strings — empty means the rule is satisfied.
``tests/test_quality_scale.py`` runs them on the real tree, gated on the
rule's status; ``tests/quality_scale/test_selftest.py`` proves each one fails
on a small synthetic defective tree.
"""

from __future__ import annotations

import ast
import re
import struct
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from importlib import resources
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .ast_helpers import (
    CORE_COPY,
    PLACEHOLDER_RE,
    FoundFunction,
    Tree,
    annotation_text,
    attr_stores,
    base_names,
    call_name,
    call_name_value,
    calls_in,
    class_level_attr_stores,
    core_module,
    decorator_names,
    find_class,
    find_functions,
    iter_classes,
    iter_functions,
    keyword_of,
    literal_true,
    module_level_assign,
    raises_in,
    statement_blocks,
    string_value,
    transitive_bases,
)

if TYPE_CHECKING:
    from .rulefile import RuleEntry

#: Exceptions whose raises must carry translation_domain/translation_key
#: (pylint exception-not-translated, R7 §7.3).
TRANSLATED_RAISES = frozenset(
    {
        "HomeAssistantError",
        "ServiceValidationError",
        "ConfigEntryError",
        "ConfigEntryNotReady",
        "ConfigEntryAuthFailed",
    }
)

_CONFIG_ENTRY_PREFIX = "ConfigEntry"

#: The name of the config-entry setup function the entry-rule checks resolve.
_ENTRY_SETUP = "async_setup_entry"

#: The name of the config-entry unload function the unload rule resolves (J-6):
#: the same resolution, the other entry function.
_ENTRY_UNLOAD = "async_unload_entry"

#: The four brand images and the fixed sizes the Marketplace check uses (R7 §4 [D]).
_BRAND_FIXED_SIZES = {"icon.png": (256, 256), "icon@2x.png": (512, 512)}

#: Brand logos: name -> (min, max) of the shortest side.
_BRAND_LOGO_BOUNDS = (("logo.png", 128, 256), ("logo@2x.png", 256, 512))

#: Docs rule -> the section headings of docs/integration.md that serve it,
#: in the page-template order (R7 §3 [D] integration page structure; the
#: docs/integration.md skeleton of WP-B.1 already follows it).
DOCS_SECTIONS: dict[str, tuple[str, ...]] = {
    "docs-high-level-description": ("(intro)",),
    "docs-supported-devices": ("Supported devices", "Unsupported devices"),
    "docs-installation-instructions": ("Prerequisites", "Configuration"),
    "docs-installation-parameters": ("Configuration",),
    "docs-configuration-parameters": ("Configuration options",),
    "docs-supported-functions": ("Supported functionality",),
    "docs-actions": ("Triggers, conditions and actions",),
    "docs-examples": ("Examples",),
    "docs-data-update": ("Data updates",),
    "docs-known-limitations": ("Known limitations",),
    "docs-troubleshooting": ("Troubleshooting",),
    "docs-removal-instructions": ("Removing the integration",),
    "docs-use-cases": ("(intro)",),
}

#: All template section headings in order ("(intro)" is the unheaded top).
DOCS_ORDER: tuple[str, ...] = (
    "(intro)",
    "Supported devices",
    "Unsupported devices",
    "Prerequisites",
    "Configuration",
    "Configuration options",
    "Supported functionality",
    "Triggers, conditions and actions",
    "Examples",
    "Data updates",
    "Known limitations",
    "Troubleshooting",
    "Removing the integration",
)


# --------------------------------------------------------------------------- file


def check_rule_file(entries: Mapping[str, RuleEntry], tiers: Mapping[str, str]) -> list[str]:
    """Hassfest "file lists all rules, valid statuses, exempt has a comment" (R7 §7.3)."""
    problems = [f"rule {rule!r} is missing from quality_scale.yaml" for rule in sorted(set(tiers) - set(entries))]
    problems += [f"rule {rule!r} is not a rule of the scale (tier list)" for rule in sorted(set(entries) - set(tiers))]
    for rule, entry in sorted(entries.items()):
        if entry.status not in {"done", "todo", "exempt"}:
            problems.append(f"rule {rule!r} has status {entry.status!r}, must be done/todo/exempt")
        if entry.status == "exempt" and not entry.comment.strip():
            problems.append(f"rule {rule!r} is exempt without a comment")
    return problems


# ----------------------------------------------------------------------- manifest


def check_integration_owner(manifest: Mapping[str, Any]) -> list[str]:
    """``integration-owner``: a named owner plus the hub identity (skill reference)."""
    problems = []
    if not manifest.get("codeowners"):
        problems.append("manifest codeowners is empty")
    for key, want in (("integration_type", "hub"), ("iot_class", "local_push")):
        if manifest.get(key) != want:
            problems.append(f"manifest {key} must be {want!r}, got {manifest.get(key)!r}")
    if not manifest.get("categories"):
        problems.append("manifest categories is empty (the HACS action warns without it, R7 §4)")
    if "aioloxone" not in (manifest.get("loggers") or []):
        problems.append("manifest loggers must include aioloxone")
    return problems


def check_manifest_flow(manifest: Mapping[str, Any]) -> list[str]:
    """``config-flow`` + ``discovery`` manifest half: config_flow true, a dhcp matcher."""
    problems = []
    if manifest.get("config_flow") is not True:
        problems.append("manifest config_flow must be true")
    if not manifest.get("dhcp"):
        problems.append("manifest has no dhcp discovery matcher (expected macaddress 504F94*)")
    return problems


def check_dependency_pins(manifest: Mapping[str, Any]) -> list[str]:
    """``dependency-transparency``: every requirement is an exact ``==`` pin (hassfest core check)."""
    exact = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*==[A-Za-z0-9._+!-]+$")
    return [
        f"requirement {req!r} is not an exact == pin"
        for req in manifest.get("requirements", [])
        if not exact.fullmatch(str(req))
    ]


# -------------------------------------------------------------------------- flows


def check_flow_steps(tree: Tree) -> list[str]:
    """``config-flow``/``discovery``/``reconfiguration-flow``/``unique-config-entry``.

    AST: the flow implements the user, dhcp, reauth and reconfigure steps, and
    every call to ``async_set_unique_id`` is paired with a call to
    ``_abort_if_unique_id_configured`` in the same function.
    """
    module = core_module(tree, "config_flow.py")
    if module is None:
        return ["config_flow.py is missing"]
    required_steps = ("async_step_user", "async_step_dhcp", "async_step_reauth", "async_step_reconfigure")
    present = {found.name for found in iter_functions(Tree({"config_flow.py": module}))}
    problems = [f"config_flow.py does not define {step}" for step in required_steps if step not in present]
    for found in iter_functions(tree):
        calls = calls_in(found.node)
        if any(call_name(c).endswith("async_set_unique_id") for c in calls) and not any(
            call_name(c).endswith("_abort_if_unique_id_configured") for c in calls
        ):
            problems.append(f"{found.module}: {found.name} sets a unique id without _abort_if_unique_id_configured")
    return problems


def check_flow_fields_translated(steps: Mapping[str, Mapping[str, Sequence[str]]], en: Mapping[str, Any]) -> list[str]:
    """pylint config-flow-field-not-translated: every schema field of every flow
    step has ``data`` and ``data_description`` in translations/en.json.

    *steps* maps the flow kind (``config``/``options``) to step id to the
    field names the flow manager showed for that form.
    """
    problems = []
    for flow, by_step in steps.items():
        for step_id, fields in by_step.items():
            step = en.get(flow, {}).get("step", {}).get(step_id)
            if step is None:
                problems.append(f"{flow}.step.{step_id} has no strings in en.json")
                continue
            problems += [
                f"{flow}.step.{step_id}.{part} is missing the field {field!r}"
                for field in fields
                for part in ("data", "data_description")
                if field not in step.get(part, {})
            ]
    return problems


# ----------------------------------------------------------------- runtime / types


def _module_level_function(module: ast.Module, name: str) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    """The module-level function *name* of *module*, or ``None``."""
    for stmt in module.body:
        if isinstance(stmt, ast.FunctionDef | ast.AsyncFunctionDef) and stmt.name == name:
            return stmt
    return None


def _relative_module(tree: Tree, parts: Sequence[str]) -> str | None:
    """Tree key of the package-relative module ``a.b`` (``a/b.py`` or ``a/b/__init__.py``)."""
    stem = "/".join(parts)
    for candidate in (f"{stem}.py", f"{stem}/__init__.py"):
        if candidate in tree:
            return candidate
    return None


def _module_bindings(module: ast.Module) -> dict[str, list[str]]:
    """Local names bound by relative imports, to package path segments.

    ``from . import entry as _e`` -> ``{"_e": ["entry"]}``,
    ``from .entry import async_setup_entry as _s`` -> ``{"_s": ["entry", "async_setup_entry"]}``.
    """
    bindings: dict[str, list[str]] = {}
    for stmt in module.body:
        if not isinstance(stmt, ast.ImportFrom) or not stmt.level:
            continue
        prefix = stmt.module.split(".") if stmt.module else []
        for alias in stmt.names:
            if alias.name == "*":
                continue
            bindings[alias.asname or alias.name] = [*prefix, alias.name]
    return bindings


def _call_target_stem(call: ast.Call, bindings: Mapping[str, list[str]], want: str) -> str | None:
    """Package path (``"entry"`` or ``"pkg/sub"``) a call addresses for ``want``, via *bindings*.

    Understands ``x.async_setup_entry(...)`` (``x`` an imported module) and a bare
    imported function name (``_s(...)`` bound by ``from .entry import async_setup_entry as _s``).
    Tree-independent on purpose: a delegation to a module that is *missing from the
    tree* must be reported as a broken delegation, not mistaken for a real setup.
    """
    parts = call_name(call).split(".")
    if not parts[0] or parts[0] not in bindings:
        return None
    segments = bindings[parts[0]]
    if len(parts) == 1:
        if segments[-1] != want:
            return None
        target = segments[:-1]
    else:
        if parts[-1] != want:
            return None
        target = [*segments, *parts[1:-1]]
    return "/".join(target)


def _delegation_target(fn: ast.FunctionDef | ast.AsyncFunctionDef, module: ast.Module, want: str) -> list[str] | None:
    """The module(s) *fn* delegates to when its body only awaits/returns such a call.

    ``None`` means "not a pure delegator" — *fn* is then the real thing. A trailing
    bare ``return``/``return None`` (HA 2026.11 entry functions return ``None``)
    is tolerated; anything else in the body makes it a real definition.
    """
    bindings = _module_bindings(module)
    body = list(fn.body)
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        body = body[1:]  # docstring
    if (
        body
        and isinstance(body[-1], ast.Return)
        and (body[-1].value is None or (isinstance(body[-1].value, ast.Constant) and body[-1].value.value is None))
    ):
        body = body[:-1]
    if not body:
        return None
    targets: set[str] = set()
    for stmt in body:
        called: ast.expr | None = None
        if isinstance(stmt, ast.Return) and stmt.value is not None:
            called = stmt.value
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Await):
            called = stmt.value.value
        if isinstance(called, ast.Await):
            called = called.value
        if not isinstance(called, ast.Call):
            return None
        target = _call_target_stem(called, bindings, want)
        if target is None:
            return None
        targets.add(target)
    return sorted(targets)


#: The noun each resolvable entry function is called by in a problem message.
_ENTRY_NOUNS: dict[str, str] = {_ENTRY_SETUP: "entry setup", _ENTRY_UNLOAD: "entry unload"}


@dataclass
class _EntryResolver:
    """One config-entry hook (setup or unload), resolved through a thin ``__init__.py``.

    The two entry functions are resolved by the *same* walk (WP-G.1 / J-6): what
    differs is only the name to look for and the noun the messages use.
    """

    tree: Tree
    platform_names: frozenset[str]
    name: str
    noun: str
    seen: set[str] = field(default_factory=set)

    def resolve(self, module_key: str) -> tuple[list[FoundFunction], list[str]]:
        """The hook as *module_key* means it: its own definition, re-export or wrapper."""
        module = self.tree[module_key]
        if module_key != "__init__.py" and Path(module_key).stem in self.platform_names:
            return [], [f"{module_key}: platform modules are not {self.noun}s ({self.name} of a platform is ignored)"]
        found_fn = _module_level_function(module, self.name)
        if found_fn is not None:
            targets = _delegation_target(found_fn, module, self.name)
            if targets is None:
                return [FoundFunction(module_key, self.name, found_fn, None)], []
            return self._follow(targets, module_key)
        binding = _module_bindings(module).get(self.name)
        if binding is not None and binding[-1] == self.name:
            return self._follow(["/".join(binding[:-1])], module_key)
        return [], [
            f"{module_key}: no resolvable {self.noun} (__init__.py defines no {self.name} "
            "and neither re-exports nor delegates to one)"
        ]

    def _follow(self, stems: list[str], origin: str) -> tuple[list[FoundFunction], list[str]]:
        """Follow delegation/re-export hops from *origin*; cycles and holes are problems."""
        if len(stems) > 1:
            return [], [f"{origin}: {self.name} delegates to several modules: {stems}"]
        (stem,) = stems
        parts = stem.split("/") if stem else []
        target = _relative_module(self.tree, parts) if parts else "__init__.py"
        if target is None:
            return [], [f"{origin}: {self.name} delegates to {stem}.py, which is not in the tree"]
        if target in self.seen:
            return [], [f"{origin}: {self.noun.replace(' ', '-')} delegation cycle through {target}"]
        self.seen = self.seen | {origin}
        return self.resolve(target)


def entry_functions(
    tree: Tree, platform_names: frozenset[str], want: str = _ENTRY_SETUP
) -> tuple[list[FoundFunction], list[str]]:
    """Resolve one config-entry hook — the ``__init__.py`` ``async_*_entry`` only.

    *want* is :data:`_ENTRY_SETUP` (the entry ``async_setup_entry``,
    :func:`entry_setup_functions`) or :data:`_ENTRY_UNLOAD` (the entry
    ``async_unload_entry``, :func:`entry_unload_functions`): the same walk
    resolves both, which is the point (WP-G.1 / J-6 — the
    ``config-entry-unloading`` check must accept the thin ``__init__.py`` that
    WP-B.3 is told to write).

    The hook is the module-level function of that name in ``__init__.py``. Two
    delegating shapes of a thin ``__init__.py`` (WP-B.3 keeps the real code in
    ``entry.py``) are followed to the module that defines it: a re-export
    (``from .entry import async_setup_entry``, aliased or not) and a wrapper
    whose body only awaits/returns a call to another package module's function
    of the same name (``_e.async_setup_entry(hass, entry)`` or a bare imported
    name). Platform modules (stem in *platform_names*) are never entry hooks —
    a platform's ``async_setup_entry`` has three parameters and belongs to no
    entry rule, and a platform's ``async_unload_entry`` is not the entry's
    either. Without any resolvable hook an empty list comes with a problem; the
    result is never empty and silent (WP-F.4 / I-6, WP-G.1 / J-6).
    """
    if "__init__.py" not in tree:
        return [], [f"__init__.py is missing; cannot resolve the {_ENTRY_NOUNS[want]}"]
    resolver = _EntryResolver(tree, platform_names, want, _ENTRY_NOUNS[want], seen=set())
    # WP-P.20: in the custom build the overlay ``__init__.py`` wraps the core hooks,
    # which the build ships as ``_core/__init__.py``; the core rules judge those.
    core_init = f"{CORE_COPY}/__init__.py"
    return resolver.resolve(core_init if core_init in tree else "__init__.py")


def entry_setup_functions(tree: Tree, platform_names: frozenset[str]) -> tuple[list[FoundFunction], list[str]]:
    """The entry ``async_setup_entry`` (see :func:`entry_functions`)."""
    return entry_functions(tree, platform_names, _ENTRY_SETUP)


def entry_unload_functions(tree: Tree, platform_names: frozenset[str]) -> tuple[list[FoundFunction], list[str]]:
    """The entry ``async_unload_entry`` (see :func:`entry_functions`)."""
    return entry_functions(tree, platform_names, _ENTRY_UNLOAD)


def _assign_targets(stmt: ast.AST) -> list[ast.expr]:
    """Store targets of an ``Assign``/``AnnAssign`` (annotation-only lines store nothing)."""
    if isinstance(stmt, ast.Assign):
        return list(stmt.targets)
    if isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
        return [stmt.target]
    return []


def check_runtime_data_assigned(tree: Tree, platform_names: frozenset[str]) -> list[str]:
    """``runtime-data``: the entry setup assigns entry.runtime_data.

    Only the resolved entry setup is checked (:func:`entry_setup_functions`) —
    not every module-level ``async_setup_entry`` — and an annotated assignment
    (``entry.runtime_data: LoxoneRuntime = ...``) counts (WP-F.4 / I-6).
    """
    setups, problems = entry_setup_functions(tree, platform_names)
    for found in setups:
        assigned = any(
            isinstance(target, ast.Attribute) and target.attr == "runtime_data"
            for stmt in ast.walk(found.node)
            for target in _assign_targets(stmt)
        )
        if not assigned:
            problems.append(f"{found.module}: async_setup_entry does not assign entry.runtime_data")
    return problems


def check_entry_annotations(tree: Tree, *, alias: str = "LoxoneConfigEntry") -> list[str]:
    """``runtime-data``/``strict-typing``: every entry-taking function annotates its entry.

    Covers ``async_setup_entry``/``async_unload_entry``/``async_migrate_entry``
    (init and platform modules), the diagnostics functions and
    ``async_get_options_flow`` (R7 §5.2 [D] the places hassfest looks at).
    """
    wanted = {
        "async_setup_entry",
        "async_unload_entry",
        "async_migrate_entry",
        "async_get_config_entry_diagnostics",
        "async_get_device_diagnostics",
        "async_get_options_flow",
    }
    problems = []
    for found in iter_functions(tree):
        if found.name not in wanted:
            continue
        annotation = annotation_text(found.node, "entry") or annotation_text(found.node, "config_entry")
        if annotation != alias:
            problems.append(f"{found.module}: {found.name} annotates its entry as {annotation!r}, expected {alias!r}")
    return problems


def check_no_hass_data_domain(tree: Tree, domain: str) -> list[str]:
    """pylint use-runtime-data: no ``hass.data[DOMAIN]`` access anywhere."""
    problems = []
    for module, parsed in tree.items():
        for node in ast.walk(parsed):
            key = _hass_data_key(node)
            if key is None:
                continue
            if (isinstance(key, ast.Constant) and key.value == domain) or (
                isinstance(key, ast.Name) and key.id == "DOMAIN"
            ):
                problems.append(f"{module}: line {getattr(node, 'lineno', '?')} touches hass.data[{domain}]")
    return problems


def _hass_data_key(node: ast.AST) -> ast.expr | None:
    """The key expression when *node* indexes or ``setdefault``s ``hass.data``."""
    if isinstance(node, ast.Subscript) and _is_hass_data(node.value):
        return node.slice
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and _is_hass_data(node.func.value)
        and node.func.attr in {"setdefault", "pop", "get"}
        and node.args
    ):
        return node.args[0]
    return None


def _is_hass_data(node: ast.expr | None) -> bool:
    """Whether *node* is ``hass.data`` (possibly via ``self.hass.data``)."""
    if node is None:
        return False
    parts = call_name_value(node).split(".")
    return len(parts) >= 2 and parts[-2:] == ["hass", "data"]


# ------------------------------------------------------------------------ setup


def check_test_before_setup_raises(tree: Tree, platform_names: frozenset[str]) -> list[str]:
    """``test-before-setup``: the entry setup raises a ConfigEntry* error.

    Only the resolved entry setup is checked (:func:`entry_setup_functions`), so a
    delegating ``__init__.py`` and platform setups report nothing (WP-F.4 / I-6).
    A package exception counts when its AST-resolvable base chain reaches a
    ``ConfigEntry*`` error (e.g. the ``NotImplementedYet`` skeleton class).
    """
    setups, problems = entry_setup_functions(tree, platform_names)
    for found in setups:
        names = {_exc_name(r) for r in raises_in(found.node)} - {""}
        if not any(_is_config_entry_error(tree, n) for n in names):
            problems.append(f"{found.module}: async_setup_entry never raises a ConfigEntry* error")
    return problems


def _exc_name(raise_node: ast.Raise) -> str:
    """The exception name of a raise (``""`` for a bare re-raise)."""
    if raise_node.exc is None:
        return ""
    if isinstance(raise_node.exc, ast.Call):
        return call_name(raise_node.exc).split(".", 1)[0]
    return call_name_value(raise_node.exc).split(".", 1)[0]


def _is_config_entry_error(tree: Tree, name: str) -> bool:
    """Whether *name* is, or (inside *tree*) derives from, a ConfigEntry* error."""
    if name.startswith(_CONFIG_ENTRY_PREFIX):
        return True
    return any(base.split(".", 1)[0].startswith(_CONFIG_ENTRY_PREFIX) for base in transitive_bases(tree, name))


def check_no_log_and_raise(tree: Tree) -> list[str]:
    """pylint log-and-raise: no ``_LOGGER.*`` call immediately before a raise in the same block."""
    problems = []
    for module, parsed in tree.items():
        for block in statement_blocks(parsed):
            problems += [
                f"{module}: line {current.lineno} raises after a _LOGGER call in the same block"
                for previous, current in pairwise(block)
                if isinstance(current, ast.Raise) and _is_logger_call(previous)
            ]
    return problems


def _is_logger_call(stmt: ast.stmt) -> bool:
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Call)
        and call_name(stmt.value).split(".")[:1] == ["_LOGGER"]
    )


# ---------------------------------------------------------------------- platforms


def check_parallel_updates(tree: Tree, platform_names: frozenset[str]) -> list[str]:
    """pylint missing-parallel-updates: every platform module defines PARALLEL_UPDATES."""
    return [
        f"{module}: platform module without a module-level PARALLEL_UPDATES"
        for module, parsed in tree.items()
        if Path(module).stem in platform_names and module_level_assign(parsed, "PARALLEL_UPDATES") is None
    ]


# ----------------------------------------------------------------------- entities


def _entity_classes(tree: Tree) -> list[tuple[str, str, ast.ClassDef]]:
    """Classes that are Home Assistant entities (a base name ends in ``Entity``)."""
    out = []
    for module, name, node in iter_classes(tree):
        bases = set(base_names(node)) | transitive_bases(tree, name)
        if any(base.split(".", 1)[0].endswith("Entity") for base in bases):
            out.append((module, name, node))
    return out


def _class_node(tree: Tree, name: str) -> ast.ClassDef | None:
    """The ClassDef of *name* when it is defined in *tree*."""
    hit = find_class(tree, name)
    return hit[1] if hit else None


def _chain_classes(tree: Tree, cls_name: str) -> set[str]:
    """Class names in *tree* that *cls_name* (transitively) derives from, itself included."""
    chain = {cls_name}
    for base in transitive_bases(tree, cls_name):
        root = base.split(".", 1)[0]
        if find_class(tree, root) is not None:
            chain.add(root)
    return chain


def check_has_entity_name(tree: Tree) -> list[str]:
    """pylint missing-has-entity-name: True is set on every entity class or one of its bases."""
    problems = []
    cache: dict[str, bool] = {}
    for module, name, _node in _entity_classes(tree):
        if name not in cache:
            cache[name] = any(
                any(
                    isinstance(stmt, ast.Assign) and literal_true(stmt.value)
                    for stmt in (*attr_stores(cls, "_attr_has_entity_name"), *_class_level_stores(cls))
                )
                for cls_name in _chain_classes(tree, name)
                if (cls := _class_node(tree, cls_name)) is not None
            )
        if not cache[name]:
            problems.append(f"{module}: entity {name} never sets _attr_has_entity_name = True")
    return problems


def _class_level_stores(cls: ast.ClassDef) -> list[ast.Assign]:
    """Class-body ``_attr_has_entity_name = ...`` - Home Assistant's own idiom (WP-B.5's base entity)."""
    return [
        stmt
        for stmt in cls.body
        if isinstance(stmt, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "_attr_has_entity_name" for target in stmt.targets)
    ]


def check_unique_id_set(tree: Tree) -> list[str]:
    """pylint missing-entity-unique-id: every entity class reaches a unique id."""
    problems = []
    for module, name, _node in _entity_classes(tree):
        reached = any(
            _has_unique_id(cls)
            for cls_name in _chain_classes(tree, name)
            if (cls := _class_node(tree, cls_name)) is not None
        )
        if not reached:
            problems.append(f"{module}: entity {name} never sets a unique id (_attr_unique_id or unique_id property)")
    return problems


def _has_unique_id(cls: ast.ClassDef) -> bool:
    """Whether the class sets ``_attr_unique_id`` or defines a ``unique_id`` property."""
    if attr_stores(cls, "_attr_unique_id"):
        return True
    return any(isinstance(stmt, ast.FunctionDef) and stmt.name == "unique_id" for stmt in cls.body)


def check_exceptions_translated(tree: Tree, en: Mapping[str, Any], domain: str) -> list[str]:
    """pylint exception-not-translated / -translation-key-missing / -placeholder-mismatch.

    Every raise of a translated exception carries ``translation_domain=DOMAIN``
    and a ``translation_key`` whose text exists under ``exceptions`` in
    en.json, with placeholders equal to ``translation_placeholders``. A raise
    of a package exception whose ``__init__`` supplies the translation
    arguments (the ``exceptions.py`` pattern) counts as translated.
    """
    ctx = _ExceptionCheckContext(tree=tree, en=en, domain=domain, init_keys=_translated_init_keys(tree))
    problems = []
    for module, parsed in tree.items():
        for raise_node in raises_in(parsed):
            problems += _raise_problems(module, raise_node, ctx)
    return problems


@dataclass(frozen=True, slots=True)
class _ExceptionCheckContext:
    """Everything one raise needs, bundled to keep _raise_problems small."""

    tree: Tree
    en: Mapping[str, Any]
    domain: str
    init_keys: Mapping[str, tuple[str, set[str]]]


def _raise_problems(module: str, raise_node: ast.Raise, ctx: _ExceptionCheckContext) -> list[str]:
    """Check one raise against the translated-exception rule."""
    if raise_node.exc is None:  # bare re-raise keeps the original translated error
        return []
    tree, en, domain, init_keys = ctx.tree, ctx.en, ctx.domain, ctx.init_keys
    name = _exc_name(raise_node)
    bases = transitive_bases(tree, name)
    targeted = (
        name in TRANSLATED_RAISES
        or name.startswith(_CONFIG_ENTRY_PREFIX)
        or any(base.split(".", 1)[0] in TRANSLATED_RAISES for base in bases)
    )
    if not targeted:
        return []
    problems: list[str] = []
    call = raise_node.exc if isinstance(raise_node.exc, ast.Call) else None
    if call is None:
        if name not in init_keys:
            return [f"{module}: line {raise_node.lineno} raises {name} without translation arguments"]
        key, placeholders = init_keys[name]
    elif _translated_init(name, call, ctx):
        # the class's __init__ supplies the translation arguments (the exceptions.py
        # pattern); the positional arguments of the raise are its own parameters
        key, placeholders = init_keys[name]
    else:
        problems, raised_key, placeholders = _direct_raise_problems(module, name, raise_node, call, domain)
        if raised_key is None:
            return problems
        key = raised_key
    message = en.get("exceptions", {}).get(key, {}).get("message")
    if message is None:
        problems.append(f"{module}: exceptions.{key}.message is missing from en.json")
        return problems
    wanted = set(PLACEHOLDER_RE.findall(str(message)))
    if placeholders != wanted:
        problems.append(
            f"{module}: exceptions.{key} uses placeholders {sorted(wanted)} but the raise passes {sorted(placeholders)}"
        )
    return problems


def _translated_init(name: str, call: ast.Call, ctx: _ExceptionCheckContext) -> bool:
    """Whether ``name``'s ``__init__`` supplies the translation and this raise does not override it."""
    return (
        name in ctx.init_keys
        and _keyword_string(call, "translation_key") is None
        and not _has_translation_domain(call, ctx.domain)
    )


def _direct_raise_problems(
    module: str, name: str, raise_node: ast.Raise, call: ast.Call, domain: str
) -> tuple[list[str], str | None, set[str]]:
    """Problems of a raise that spells its own translation; the key and placeholders it declares."""
    problems: list[str] = []
    if call.args:
        problems.append(f"{module}: line {raise_node.lineno} raises {name} with a positional message")
    if not _has_translation_domain(call, domain):
        problems.append(f"{module}: line {raise_node.lineno} raises without translation_domain={domain!r}")
    raised_key = _keyword_string(call, "translation_key")
    if raised_key is None:
        problems.append(f"{module}: line {raise_node.lineno} raises without a translation_key")
        return problems, None, set()
    return problems, raised_key, _placeholder_keys(call)


def _has_translation_domain(call: ast.Call, domain: str) -> bool:
    domain_kw = keyword_of(call, "translation_domain")
    if domain_kw is None:
        return False
    return (isinstance(domain_kw.value, ast.Name) and domain_kw.value.id == "DOMAIN") or (
        string_value(domain_kw.value) == domain
    )


def _is_super_init(call: ast.Call) -> bool:
    """Whether *call* is ``super().__init__(...)``."""
    return (
        isinstance(call.func, ast.Attribute)
        and call.func.attr == "__init__"
        and isinstance(call.func.value, ast.Call)
        and call_name(call.func.value) == "super"
    )


def _keyword_string(call: ast.Call, name: str) -> str | None:
    """The literal string passed as ``name=...``, ``None`` when absent or not a literal."""
    kw = keyword_of(call, name)
    return string_value(kw.value) if kw is not None else None


def _placeholder_keys(call: ast.Call) -> set[str]:
    """The keys of the translation_placeholders dict of a call, if it passes one."""
    placeholders_kw = keyword_of(call, "translation_placeholders")
    if placeholders_kw is not None and isinstance(placeholders_kw.value, ast.Dict):
        return {key for k in placeholders_kw.value.keys if (key := string_value(k)) is not None}
    return set()


def _translated_init_keys(tree: Tree) -> dict[str, tuple[str, set[str]]]:
    """Classes whose ``__init__`` calls ``super().__init__`` with a translation key."""
    out: dict[str, tuple[str, set[str]]] = {}
    for _module, name, node in iter_classes(tree):
        for call in calls_in(node):
            if not _is_super_init(call):
                continue
            key_kw = keyword_of(call, "translation_key")
            key = string_value(key_kw.value) if key_kw is not None else None
            if key is not None:
                out[name] = (key, _placeholder_keys(call))
    return out


def check_entity_translations(tree: Tree, en: Mapping[str, Any], platform_names: frozenset[str]) -> list[str]:
    """``entity-translations``: every translation_key exists under ``entity.<platform>``.

    Also the hard-coded-name half of the rule: no ``_attr_name`` string literal
    outside tests (names come from translations or from the device name).
    """
    problems = []
    entity_strings: Mapping[str, Any] = en.get("entity", {})
    for module, parsed in tree.items():
        platform = Path(module).stem
        if platform in platform_names:
            problems += [
                f"{module}: entity.{platform}.{key}.name is missing from en.json"
                for key in _translation_keys_in(parsed)
                if key not in entity_strings.get(platform, {})
            ]
        problems += [
            f"{module}: line {stmt.lineno} sets _attr_name to a hard-coded string"
            for stmt in attr_stores(parsed, "_attr_name")
            if isinstance(stmt, ast.Assign) and string_value(stmt.value) is not None
        ]
    return problems


def _translation_keys_in(parsed: ast.Module) -> list[str]:
    """Literal translation keys used in the module (attribute stores and description kwargs)."""
    keys = [
        key
        for stmt in attr_stores(parsed, "_attr_translation_key")
        if isinstance(stmt, ast.Assign) and (key := string_value(stmt.value)) is not None
    ]
    for call in calls_in(parsed):
        if not call_name(call).endswith("Description"):
            continue
        key_kw = keyword_of(call, "translation_key")
        if key_kw is not None and (key := string_value(key_kw.value)) is not None:
            keys.append(key)
    return keys


def check_icons(tree: Tree, icons_json: Mapping[str, Any], mdi_names: frozenset[str]) -> list[str]:
    """pylint mdi-icon-not-found + hassfest icons.json + "never _attr_icon"."""
    problems = []
    for module, parsed in tree.items():
        problems += [
            f"{module}: line {getattr(stmt, 'lineno', '?')} sets _attr_icon (use icons.json)"
            # both spellings: self._attr_icon = ... and the class-body _attr_icon = ... (finding M4)
            for stmt in (*attr_stores(parsed, "_attr_icon"), *class_level_attr_stores(parsed, "_attr_icon"))
        ]
        problems += [
            f"{module}: line {call.lineno} passes icon= to a description (use icons.json)"
            for call in calls_in(parsed)
            if call_name(call).endswith("EntityDescription") and keyword_of(call, "icon") is not None
        ]
    problems += [
        f"icons.json uses mdi:{icon}, not a name of the vendored MDI list"
        for icon in _mdi_names(icons_json)
        if icon not in mdi_names
    ]
    return problems


def _mdi_names(node: Any) -> Iterable[str]:
    """Every ``mdi:<name>`` value inside nested JSON dicts/lists."""
    for value in _walk_strings(node):
        if value.startswith("mdi:"):
            yield value.removeprefix("mdi:")


def _walk_strings(node: Any) -> list[str]:
    """Every string inside nested JSON dicts/lists."""
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [s for value in node.values() for s in _walk_strings(value)]
    if isinstance(node, list):
        return [s for item in node for s in _walk_strings(item)]
    return []


# ----------------------------------------------------------------------- services


def check_action_setup(tree: Tree) -> list[str]:
    """``action-setup``: registered from async_setup, never elsewhere, never removed."""
    setups = [f for f in find_functions(tree, "async_setup") if f.class_name is None]
    if not setups:
        return ["no module-level async_setup found"]
    problems = []
    # WP-P.21r: the actions may also join the domain setup as a feature (features.py):
    # ``async_setup`` calls ``features.setup_domain`` and a module declares
    # ``FEATURE = Feature(setup_domain=async_setup_services)``. That route counts only
    # while the declaring module is the one ``const.FEATURES`` lists — the list is the
    # feature's whole registration and ``features.load()`` resolves each listed name to
    # the exact package-root module ``<name>.py`` and imports nothing else, so a
    # declaration that is not that module never loads and registers no actions (review
    # P.21r item 3). A namesake in a subpackage (``_core/services.py`` against the
    # listed ``services``) is a different module even though its stem matches (review
    # P.21r2 item 1). Either route from ``async_setup_entry`` is a problem.
    declared = _modules_declaring_setup_domain_feature(tree)
    registered = _registered_features(tree)
    loaded = {f"{name}.py" for name in registered}
    unlisted = [module for module in declared if module not in loaded]
    problems += [
        f"{module}: declares FEATURE(setup_domain=async_setup_services) but const.FEATURES does not "
        "list this exact module — features.load() imports the package-root <name>.py of each "
        "listed name and nothing else — so it never loads"
        for module in unlisted
    ]
    reaching = (
        ("async_setup_services", "setup_domain")
        if declared and len(unlisted) < len(declared)
        else ("async_setup_services",)
    )
    if not any(any(call_name(c).endswith(reaching) for c in calls_in(found.node)) for found in setups):
        problems.append("async_setup does not call services.async_setup_services")
    problems += [
        f"{found.module}: services registered in async_setup_entry instead of async_setup"
        for found in find_functions(tree, "async_setup_entry")
        if any(call_name(c).endswith(reaching) for c in calls_in(found.node))
    ]
    problems += [
        f"{found.module}: {found.name} removes services domain-side; services must never be removed"
        for found in iter_functions(tree)
        for call in calls_in(found.node)
        if call_name(call).rsplit(".", 1)[-1] in {"async_remove_service", "async_remove"}
        # the services namespace on any receiver spelling (hass, self.hass): a
        # bare ``async_remove`` is also how config entries and stores go away,
        # which this rule is not about
        and "services" in call_name(call).split(".")[:-1]
        # WP-C.6: the rollback (R8 §2.5 step 1) reclaims only the legacy-domain
        # aliases takeover/shims.py registered itself - the rule guards actions
        # of THIS domain, and those are indeed never removed.
        and not (call.args and isinstance(call.args[0], ast.Name) and call.args[0].id == "LEGACY_DOMAIN")
    ]
    return problems


def _modules_declaring_setup_domain_feature(tree: Tree) -> tuple[str, ...]:
    """Every module declaring ``FEATURE = Feature(setup_domain=async_setup_services)`` (WP-P.21r)."""
    declared: list[str] = []
    for module, parsed in tree.items():
        for stmt in parsed.body:
            if not (isinstance(stmt, (ast.Assign, ast.AnnAssign)) and isinstance(stmt.value, ast.Call)):
                continue
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            if not any(isinstance(target, ast.Name) and target.id == "FEATURE" for target in targets):
                continue
            if any(
                keyword.arg == "setup_domain"
                and isinstance(keyword.value, ast.Name)
                and keyword.value.id == "async_setup_services"
                for keyword in stmt.value.keywords
            ):
                declared.append(module)
    return tuple(declared)


def _registered_features(tree: Tree) -> frozenset[str]:
    """The module names in ``const.FEATURES``: ``features.load()`` imports exactly these."""
    const = tree.get("const.py")
    if const is None:
        return frozenset()
    for stmt in const.body:
        if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            continue
        targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
        if not any(isinstance(target, ast.Name) and target.id == "FEATURES" for target in targets):
            continue
        value = stmt.value
        if not isinstance(value, (ast.Tuple, ast.List)):
            return frozenset()
        return frozenset(
            element.value
            for element in value.elts
            if isinstance(element, ast.Constant) and isinstance(element.value, str)
        )
    return frozenset()


def check_setup_services_callback(tree: Tree) -> list[str]:
    """pylint ``home-assistant-invalid-setup-services`` (WP-P.2, audit M2).

    The rule's example registers the domain's actions from ``async_setup``
    through a plain ``@callback``: :func:`async_setup_services` is module-level,
    not ``async``, carries ``@callback``, and ``async_setup`` calls it without
    ``await``. Missing either half is a problem, never a silent pass.
    """
    found = [f for f in find_functions(tree, "async_setup_services") if f.class_name is None]
    if not found:
        return ["no module-level async_setup_services found"]
    problems = [
        f"{f.module}: async_setup_services is async; the rule wants a sync @callback"
        for f in found
        if isinstance(f.node, ast.AsyncFunctionDef)
    ] + [
        f"{f.module}: async_setup_services lacks @callback" for f in found if "callback" not in decorator_names(f.node)
    ]
    for setup in (f for f in find_functions(tree, "async_setup") if f.class_name is None):
        problems += [
            f"{setup.module}: async_setup awaits async_setup_services; a @callback is called plainly"
            for node in ast.walk(setup.node)
            if isinstance(node, ast.Await)
            and isinstance(node.value, ast.Call)
            and call_name(node.value).endswith("async_setup_services")
        ]
    return problems


# -------------------------------------------------------------------------- brand


def png_size(path: Path) -> tuple[int, int] | None:
    """(width, height) from the PNG IHDR header, ``None`` when not a PNG."""
    header = path.read_bytes()[:24]
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", header[16:24])


def check_brand_art(brand: Path) -> list[str]:
    """``brands``: the local brand images meet the sizes the Marketplace checks (R7 §4 [D])."""
    if not brand.is_dir():
        return [f"{brand} does not exist"]
    problems = [
        f"brand/{entry.name} is a symlink (not allowed)" for entry in sorted(brand.iterdir()) if entry.is_symlink()
    ]
    sizes: dict[str, tuple[int, int]] = {}
    for name in ("icon.png", "icon@2x.png", "logo.png", "logo@2x.png"):
        path = brand / name
        if not path.is_file():
            problems.append(f"brand/{name} is missing")
            continue
        size = png_size(path)
        if size is None:
            problems.append(f"brand/{name} is not a PNG")
            continue
        sizes[name] = size
    for name, want in _BRAND_FIXED_SIZES.items():
        if name in sizes and sizes[name] != want:
            problems.append(f"brand/{name} must be {want[0]}x{want[1]}, got {sizes[name][0]}x{sizes[name][1]}")
    for name, low, high in _BRAND_LOGO_BOUNDS:
        if name in sizes and not low <= min(sizes[name]) <= high:
            problems.append(f"brand/{name} shortest side {min(sizes[name])} outside [{low}, {high}]")
    return problems


# --------------------------------------------------------------------------- docs


def check_docs_sections(markdown: str, statuses: Mapping[str, RuleEntry]) -> list[str]:
    """The ``docs-*`` rules: headings exist in template order, done sections have no TODO."""
    titles = [line.removeprefix("## ").strip() for line in markdown.splitlines() if line.startswith("## ")]
    headings = ["(intro)", *titles]
    problems = [f"docs/integration.md has no {title!r} section" for title in DOCS_ORDER if title not in headings]
    present = [title for title in headings if title in DOCS_ORDER]
    if present != [title for title in DOCS_ORDER if title in present]:
        problems.append(f"docs/integration.md sections are out of template order: {present}")
    bodies = _section_bodies(markdown)
    for rule, entry in statuses.items():
        if entry.status != "done" or rule not in DOCS_SECTIONS:
            continue
        problems += [
            f"docs rule {rule} is done but its section {title!r} still contains a TODO marker"
            for title in DOCS_SECTIONS[rule]
            if "TODO" in bodies.get(title, "")
        ]
    return problems


def _section_bodies(markdown: str) -> dict[str, str]:
    """Text per section heading, with ``(intro)`` for the unheaded top."""
    bodies: dict[str, str] = {}
    current = "(intro)"
    chunks: list[str] = []
    for line in markdown.splitlines():
        if line.startswith("## "):
            bodies[current] = "\n".join(chunks)
            current = line.removeprefix("## ").strip()
            chunks = []
        else:
            chunks.append(line)
    bodies[current] = "\n".join(chunks)
    return bodies


# --------------------------------------------------------------- modules & polling


def check_common_modules(tree: Tree, statuses: Mapping[str, RuleEntry]) -> list[str]:
    """``common-modules``: entity.py holds the base entity; services/diagnostics/
    repairs modules exist once the rule needing them is done (pylint enforce-class-module)."""
    problems = []
    entity = tree.get("entity.py")
    if entity is None:
        problems.append("entity.py is missing")
    elif not _entity_classes(Tree({"entity.py": entity})):
        problems.append("entity.py does not hold the base entity class")
    required = (
        ("services.py", "action-setup"),
        ("diagnostics.py", "diagnostics"),
        ("repairs.py", "repair-issues"),
    )
    problems += [
        f"{module} is missing although rule {rule} is done"
        for module, rule in required
        if rule in statuses and statuses[rule].status == "done" and module not in tree
    ]
    return problems


def check_config_entry_unloading(tree: Tree, platform_names: frozenset[str]) -> list[str]:
    """``config-entry-unloading``: the entry unload uses async_unload_platforms_or_raise.

    Only the resolved entry unload is checked (:func:`entry_functions` with
    ``want="async_unload_entry"``), exactly like the entry setup is resolved
    (WP-G.1 / J-6): a thin ``__init__.py`` that re-exports the unload or wraps
    ``entry.async_unload_entry`` is clean, because the rule is about the module
    that really unloads the platforms. A platform's own ``async_unload_entry``
    says nothing about the entry; a missing unload, a delegation cycle or a
    delegation to a module outside the tree is a problem, never a silent pass.
    """
    unloads, problems = entry_unload_functions(tree, platform_names)
    for found in unloads:
        if not any(call_name(c).endswith("async_unload_platforms_or_raise") for c in calls_in(found.node)):
            problems.append(f"{found.module}: async_unload_entry does not call async_unload_platforms_or_raise")
    return problems


def check_polling(tree: Tree, allow_comment: str) -> list[str]:
    """``appropriate-polling``: no SCAN_INTERVAL/update_interval outside the modules
    the done rule's comment allows (decision D20: WP-B.29's health-sensor poll)."""
    allowed = set(re.findall(r"([A-Za-z0-9_/]+\.py)", allow_comment))
    problems = []
    for module, parsed in tree.items():
        if module in allowed:
            continue
        if module_level_assign(parsed, "SCAN_INTERVAL") is not None:
            problems.append(f"{module}: defines SCAN_INTERVAL, not listed in the appropriate-polling comment")
        problems += [
            f"{module}: passes update_interval, not listed in the appropriate-polling comment"
            for call in calls_in(parsed)
            if keyword_of(call, "update_interval") is not None
        ]
    return problems


# --------------------------------------------------------------- library promises


def check_py_typed() -> list[str]:
    """``strict-typing`` half in hassfest: the requirements ship py.typed."""
    try:
        package = resources.files("aioloxone")
    except ModuleNotFoundError:
        return ["aioloxone is not importable"]
    if not (package / "py.typed").is_file():
        return ["aioloxone does not ship py.typed"]
    return []


def check_local_session(tree: Tree) -> list[str]:
    """``inject-websession`` review substitute: the integration creates no session itself."""
    return [
        f"{module}: line {call.lineno} creates its own ClientSession"
        for module, parsed in tree.items()
        for call in calls_in(parsed)
        if call_name(call).endswith("ClientSession")
    ]
