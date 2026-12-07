"""AST helpers for the quality-scale self-checks (WP-B.2).

Parses every module under ``custom_components/loxone_miniserver`` — or a
synthetic tree written into ``tmp_path`` by ``test_selftest.py`` — into one
flat "tree" (posix-relative path to parsed module) and offers the lookups
the checks in ``checks.py`` need: functions (also inside classes), classes,
bases resolved across modules, raises, calls, ``self._attr_*`` assignments
and decorators.

Pure stdlib on purpose (the pylint-plugin substitute must run on source
text without Home Assistant), so nothing here imports ``homeassistant``.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

#: ``{name}`` placeholder in a translated string (exception-translations).
PLACEHOLDER_RE = re.compile(r"\{(\w+)}")

#: A parsed source tree: posix-relative path -> parsed module. Keys look like
#: ``__init__.py`` or ``compat/takeover/flow.py``, relative to the parsed root.
Tree = dict[str, ast.Module]


@dataclass(frozen=True)
class FoundFunction:
    """One function definition found in a tree, with its location."""

    module: str
    name: str
    node: ast.FunctionDef | ast.AsyncFunctionDef
    class_name: str | None


#: Where ``scripts/build_custom.py`` puts a core-bound module that a custom
#: overlay file replaces (WP-P.20): ``_core/config_flow.py`` and so on.
CORE_COPY = "_core"


def core_module(tree: Tree, name: str) -> ast.Module | None:
    """The core-bound version of module *name*: its ``_core/`` copy when the overlay replaces it.

    A core quality-scale rule is about the core-bound code; in the custom build
    an overlay replacement (``config_flow.py``, ``__init__.py``) only adds the
    takeover around it, so a rule that asks "does ``config_flow.py`` define the
    reauth step" reads the core flow, wherever the build put it.
    """
    return tree.get(f"{CORE_COPY}/{name}", tree.get(name))


def parse_tree(root: Path) -> Tree:
    """Parse every ``*.py`` under *root* into a :data:`Tree` keyed by relative path."""
    tree: Tree = {}
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        tree[rel] = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
    return tree


def parse_sources(sources: dict[str, str]) -> Tree:
    """Parse *sources* (relative path -> code) into a :data:`Tree` (selftest helper)."""
    return {name: ast.parse(code, filename=name) for name, code in sources.items()}


def iter_functions(tree: Tree) -> Iterator[FoundFunction]:
    """Yield every function/method defined anywhere in *tree*."""
    for module, parsed in tree.items():
        for node in ast.walk(parsed):
            if isinstance(node, ast.ClassDef):
                for sub in node.body:
                    if isinstance(sub, ast.FunctionDef | ast.AsyncFunctionDef):
                        yield FoundFunction(module, sub.name, sub, node.name)
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                yield FoundFunction(module, node.name, node, None)


def find_functions(tree: Tree, name: str) -> list[FoundFunction]:
    """All functions or methods named *name* in *tree*."""
    return [found for found in iter_functions(tree) if found.name == name]


def iter_classes(tree: Tree) -> Iterator[tuple[str, str, ast.ClassDef]]:
    """Yield ``(module, name, node)`` for every class in *tree*."""
    for module, parsed in tree.items():
        for node in ast.walk(parsed):
            if isinstance(node, ast.ClassDef):
                yield module, node.name, node


def find_class(tree: Tree, name: str) -> tuple[str, ast.ClassDef] | None:
    """The class named *name* (first hit wins) with its module path, or ``None``."""
    for module, cls_name, node in iter_classes(tree):
        if cls_name == name:
            return module, node
    return None


def call_name(call: ast.Call) -> str:
    """Dotted source name of a call's callee (``"", if not a plain name chain)."""
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        prefix = call_name_value(call.func.value)
        return f"{prefix}.{call.func.attr}" if prefix else call.func.attr
    return ""


def call_name_value(node: ast.expr) -> str:
    """Dotted name of an expression when it is a plain Name/Attribute chain."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = call_name_value(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def calls_in(node: ast.AST) -> list[ast.Call]:
    """Every call inside *node* (including *node* itself when it is a call)."""
    return [sub for sub in ast.walk(node) if isinstance(sub, ast.Call)]


def raises_in(node: ast.AST) -> list[ast.Raise]:
    """Every raise statement inside *node*."""
    return [sub for sub in ast.walk(node) if isinstance(sub, ast.Raise)]


def base_names(node: ast.ClassDef) -> list[str]:
    """Names of a class' direct bases (``Name`` or dotted ``Attribute``)."""
    return [call_name_value(base) for base in node.bases if call_name_value(base)]


def transitive_bases(tree: Tree, cls_name: str, _seen: set[str] | None = None) -> set[str]:
    """Every base name of the class *cls_name*, resolved across *tree*.

    Names that are not defined in *tree* (external bases such as ``Entity``
    or ``ConfigEntryNotReady``) are kept as leaves. A cyclic hierarchy
    terminates; the cycle members are in the returned set.
    """
    seen = _seen if _seen is not None else set()
    found: set[str] = set()
    hit = find_class(tree, cls_name)
    if hit is None:
        return found
    _, node = hit
    for base in base_names(node):
        root = base.split(".", 1)[0]
        if root in seen:
            continue
        seen.add(root)
        found.add(base)
        found |= transitive_bases(tree, root, seen)
    return found


def _assign_targets(stmt: ast.stmt) -> list[ast.expr]:
    """Store targets of an assignment statement (empty for annotation-only lines)."""
    if isinstance(stmt, ast.Assign):
        return list(stmt.targets)
    if isinstance(stmt, ast.AugAssign):
        return [stmt.target]
    if isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
        return [stmt.target]
    return []


def attr_stores(node: ast.AST, attr: str, *, on: str = "self") -> list[ast.AST]:
    """Assignments ``on.attr = ...`` (any form) inside *node*."""
    return [
        stmt
        for stmt in ast.walk(node)
        if isinstance(stmt, (ast.Assign, ast.AugAssign, ast.AnnAssign))
        for target in _assign_targets(stmt)
        if isinstance(target, ast.Attribute)
        and target.attr == attr
        and isinstance(target.value, ast.Name)
        and target.value.id == on
    ]


def class_level_attr_stores(node: ast.AST, attr: str) -> list[ast.stmt]:
    """Class-body assignments ``attr = ...`` (bare ``Name`` target) anywhere inside *node*.

    The class-attribute idiom is Home Assistant's own (``_attr_entity_category =
    EntityCategory.DIAGNOSTIC`` on a base class), so a rule that forbids setting
    ``_attr_x`` must see it too — the icon rule missed
    ``_attr_icon = "mdi:…"`` written this way (WP-B.30 review round 2, finding M4).
    """
    return [
        stmt
        for cls in ast.walk(node)
        if isinstance(cls, ast.ClassDef)
        for stmt in cls.body
        for target in _assign_targets(stmt)
        if isinstance(target, ast.Name) and target.id == attr
    ]


def module_level_assign(module: ast.Module, name: str) -> ast.stmt | None:
    """The module-level assignment statement of *name*, or ``None``."""
    for stmt in module.body:
        if isinstance(stmt, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in stmt.targets
        ):
            return stmt
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.target.id == name:
            return stmt
    return None


def keyword_of(call: ast.Call, name: str) -> ast.keyword | None:
    """The ``name=...`` keyword of *call*, or ``None``."""
    return next((kw for kw in call.keywords if kw.arg == name), None)


def string_value(node: ast.expr | None) -> str | None:
    """The literal value of a string constant expression, else ``None``.

    Accepts ``None`` because dict keys and keyword values are optional in the
    AST (``ast.Dict.keys`` is ``expr | None``).
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def literal_true(node: ast.expr) -> bool:
    """Whether *node* is the literal ``True``."""
    return isinstance(node, ast.Constant) and node.value is True


def annotation_text(fn: ast.FunctionDef | ast.AsyncFunctionDef, param: str) -> str | None:
    """Source text of the annotation of parameter *param* of *fn* (``None`` if absent)."""
    for arg in [*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs]:
        if arg.arg == param and arg.annotation is not None:
            return ast.unparse(arg.annotation)
    return None


def decorator_names(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    """Source names of *fn*'s decorators."""
    return [ast.unparse(dec) for dec in fn.decorator_list]


def statement_blocks(root: ast.AST) -> Iterator[list[ast.stmt]]:
    """Every statement list reachable from *root* (module/function/class/compound bodies)."""
    for node in ast.walk(root):
        for field in ("body", "orelse", "finalbody"):
            block = getattr(node, field, None)
            if isinstance(block, list) and block and isinstance(block[0], ast.stmt):
                yield block
        for handler in getattr(node, "handlers", []) or []:
            yield handler.body
