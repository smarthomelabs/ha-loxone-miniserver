"""The core-bound tree stays core-bound (WP-P.19, core plan §1.1; fixes WP-P.19b).

``integration/loxone_miniserver/`` holds exactly what a Home Assistant core PR
contains. Core has no takeover, no ``loxone.*`` shim and no legacy attributes
(owner decision D-1), so no file of that tree may import a module that only the
custom overlay (``custom/overlay/``) provides — today the ``takeover`` package,
from P.20 on ``compat`` — and every import of the integration's own modules is
relative, so the tree works unchanged under ``homeassistant.components``.

Enforcement rules, one per review escape (WP-P.19b and WP-P.19c):

* a relative import is resolved against the importing module's package at any
  level, so ``from ..takeover import …`` in a nested module names the same
  module path as ``from .takeover import …`` at the top level;
* every imported name is a key of its own: a name that is a module is
  recorded as ``<pkg>.<name>``, any other name as ``<pkg>:<name>``, so
  widening an allow-listed import by one submodule or one symbol
  (``from .takeover import TAKEOVER_KEY_PHASE``) is a new coupling;
* a module counts as custom-only by comparing the two source trees: it, or a
  package it lives in, exists in the overlay and not in the core-bound tree.
  Each level is judged on its own, so an overlay-only child of a package both
  trees share couples, and a directory without ``__init__.py`` counts as the
  namespace package Python imports it as. An overlay file that replaces a
  shared module (P.20's ``custom/overlay/entity.py``) is not a coupling —
  the core-bound import resolves inside the core tree — while an
  overlay-only module still fails;
* absolute self-imports are offenders in both spellings,
  ``homeassistant.components.loxone_miniserver…``/``custom_components…`` and
  the bare ``loxone_miniserver…`` root, including
  ``from homeassistant.components import loxone_miniserver``;
* a relative import that resolves above the integration package is an
  offender at any depth, not just in a top-level file;
* every relative import is resolved against both trees and must land on a
  module one of them has (or a name the package's ``__init__.py`` binds),
  and the moved ``takeover`` root stays reserved as custom-only: P.20 moved
  it under ``compat/``, and a stale ``from .takeover import …`` resolved in
  neither tree, so the presence-on-disk rule passed it (review P.20 item 2).

The allow-list of coupling points is empty since WP-P.20a fix round 2: the
last couplings became the seams of ``extension.py``, which the overlay
``__init__.py`` fills, and ``tests/test_core_standalone.py`` runs the tree
alone. The list must match the tree exactly, so any coupling fails.
"""

from __future__ import annotations

import ast
import shutil
from pathlib import Path
from typing import Final

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CORE = REPO_ROOT / "integration" / "loxone_miniserver"
OVERLAY = REPO_ROOT / "custom" / "overlay"
#: Module roots that are custom-only whether or not either tree has them on disk:
#: ``compat`` (P.20's package for the custom-only code) and ``takeover``, its old
#: root before P.20 moved it under ``compat/`` (review P.20 item 2: a stale
#: ``from .takeover import …`` resolved in neither tree, so it was no coupling).
RESERVED_OVERLAY_ROOTS: Final = frozenset({"compat", "takeover"})

#: Absolute import spellings that reach this integration by its installed name.
_ABSOLUTE_SELF_PREFIXES: Final = (
    "custom_components",
    "homeassistant.components.loxone_",
    "loxone_miniserver.",
)
#: Containers an absolute ``from`` may name while importing the package itself.
_SELF_IMPORT_CONTAINERS: Final = ("custom_components", "homeassistant.components")

#: Core-bound file and what it takes from the overlay, as of WP-P.19c: a bare dotted
#: path is a module import (``from . import takeover``, ``from .takeover import issues``),
#: ``module:name`` is one imported name (``from .takeover import TAKEOVER_DATA_KEY``).
#: Per-name keys (review P.19b M-3) make widening an import a new coupling. P.20
#: empties this: each line becomes an overlay replacement file (core plan §1.3) or a
#: deleted import.
ALLOWED_COUPLING: Final[frozenset[tuple[str, str]]] = frozenset()
#: Empty since WP-P.20a fix round 2: the last couplings (``entity.py``, ``scene.py``,
#: ``stale.py``) became the seams of ``extension.py``, which the overlay
#: ``__init__.py`` fills at import, and ``tests/test_core_standalone.py`` sets an
#: entry up from the core-bound tree alone. Any coupling is a new one.


def _exists(base: Path, dotted: str) -> bool:
    """Whether ``dotted`` names an importable module under ``base``.

    A ``.py`` file, a regular package, or a directory without ``__init__.py``,
    which Python imports as a namespace package (review P.19b M-2:
    ``from .probe_namespace import only``).
    """
    path = base.joinpath(*dotted.split("."))
    return path.with_suffix(".py").is_file() or path.is_dir()


def custom_only(dotted: str) -> bool:
    """Whether the module ``dotted``, or a package it lives in, exists in the overlay only.

    Comparing the two source trees (WP-P.19b, review M-3) is what allows an
    overlay file that replaces a shared module: ``entity`` exists on both
    sides, so a core-bound ``from .entity import …`` resolves inside the core
    tree. Every prefix is judged on its own, so an overlay-only child of a
    package both trees share is custom-only (WP-P.19c, review P.19b M-2).
    The reserved roots (:data:`RESERVED_OVERLAY_ROOTS`) are custom-only
    whether they exist or not: ``compat`` before P.20 created it, ``takeover``
    after P.20 moved it away.
    """
    if dotted.partition(".")[0] in RESERVED_OVERLAY_ROOTS:
        return True
    parts = dotted.split(".")
    for depth in range(1, len(parts) + 1):
        prefix = ".".join(parts[:depth])
        if _exists(OVERLAY, prefix) and not _exists(CORE, prefix):
            return True
    return False


def _is_any_module(dotted: str) -> bool:
    return _exists(OVERLAY, dotted) or _exists(CORE, dotted)


def _resolved_prefix(rel: Path, node: ast.ImportFrom) -> str | None:
    """Dotted package the level-``n`` import resolves against, or None if it lands above the root."""
    dirs = rel.parent.parts
    up = node.level - 1
    if up > len(dirs):
        return None
    return ".".join(dirs[: len(dirs) - up])


def _is_absolute_self_import(dotted: str) -> bool:
    return dotted == "loxone_miniserver" or dotted.startswith(_ABSOLUTE_SELF_PREFIXES)


def _join(*parts: str) -> str:
    return ".".join(part for part in parts if part)


def _coupling_keys(rel: Path, node: ast.ImportFrom) -> set[str]:
    """What one relative import takes from the overlay: module paths and ``module:name`` keys.

    Each imported name is judged on its own (WP-P.19c, review P.19b M-2/M-3).
    A name that is a module in either tree (or any name of ``from . import``)
    is a module import and couples when that module is custom-only, whatever
    its parent is. Any other name is a symbol and couples, as
    ``module:name``, when the module it comes from is custom-only.
    """
    prefix = _resolved_prefix(rel, node)
    if prefix is None:
        return set()
    module = _join(prefix, node.module or "")
    keys: set[str] = set()
    for alias in node.names:
        child = _join(module, alias.name)
        if not module or _is_any_module(child):
            if custom_only(child):
                keys.add(child)
        elif custom_only(module):
            keys.add(f"{module}:{alias.name}")
    return keys


def coupling_points() -> set[tuple[str, str]]:
    """Every (core file, overlay module or ``module:name``) the core-bound tree imports."""
    found: set[tuple[str, str]] = set()
    for path in sorted(CORE.rglob("*.py")):
        rel = path.relative_to(CORE)
        name = rel.as_posix()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=name)):
            if isinstance(node, ast.ImportFrom) and node.level:
                found |= {(name, key) for key in _coupling_keys(rel, node)}
    return found


def _top_level_names(module: Path) -> set[str]:
    """Names a package's ``__init__.py`` binds at its top level: definitions, assignments and imports.

    Not its own ``from . import name`` (review P.20a item 2): inside the
    package's initializer that line binds ``name`` only when ``name`` is a
    submodule, which :func:`_is_any_module` decides; counting it as a binding
    let a stale ``from . import moved_module`` vouch for itself while Python
    raises ``ImportError`` on it.
    """
    names: set[str] = set()
    package = module.parent
    for node in ast.parse(module.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module is None:
            # The package's own submodules are no binding by themselves, but an
            # alias of a REAL submodule (``from . import const as settings``)
            # binds its alias name (review P.20a round 2 item 1).
            names |= {
                alias.asname
                for alias in node.names
                if alias.asname and ((package / f"{alias.name}.py").is_file() or (package / alias.name).is_dir())
            }
            continue
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names |= {target.id for target in node.targets if isinstance(target, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, ast.TypeAlias):
            names.add(node.name.id)
        elif isinstance(node, ast.Import | ast.ImportFrom):
            names |= {(alias.asname or alias.name).partition(".")[0] for alias in node.names}
    return names


def _package_binds(dotted: str, name: str) -> bool:
    """Whether the package ``dotted`` (``""`` is the integration) binds ``name`` in its ``__init__.py``.

    The core tree's ``__init__.py`` when the package exists there, the
    overlay's only for an overlay-only package (a coupling of its own). Not
    the overlay's for a shared package: in the custom build the overlay
    ``__init__.py`` binds ``takeover`` (``from .compat import takeover``), so
    ``from . import takeover`` would import there and fail in core.
    """
    parts = [part for part in dotted.split(".") if part]
    base = CORE if CORE.joinpath(*parts).is_dir() else OVERLAY  # an overlay-only package couples anyway
    init = base.joinpath(*parts, "__init__.py")
    return init.is_file() and name in _top_level_names(init)


def unresolved_imports() -> list[str]:
    """Relative imports of the core-bound tree that name a module neither tree has (review P.20 item 2).

    Every relative import is resolved against both trees: the module it
    imports from must exist in one of them, and a name it imports from a
    package must be a module of either tree or a name the core-bound
    ``__init__.py`` of that package binds. Whether a resolved target is custom-only is
    :func:`coupling_points`'s question; this one catches what resolves
    nowhere - an import left behind when a module moved (``from .takeover
    import …`` after P.20 moved ``takeover/`` under ``compat/``).
    """
    offenders: list[str] = []
    for path in sorted(CORE.rglob("*.py")):
        rel = path.relative_to(CORE)
        name = rel.as_posix()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=name)):
            if not isinstance(node, ast.ImportFrom) or not node.level:
                continue
            prefix = _resolved_prefix(rel, node)
            if prefix is None:
                continue  # above the package: self_import_offenders reports it
            module = _join(prefix, node.module or "")
            if module and not _is_any_module(module):
                offenders.append(f"{name}:{node.lineno} from {'.' * node.level}{node.module or ''}: no such module")
                continue
            if module and not (
                OVERLAY.joinpath(*module.split(".")).is_dir() or CORE.joinpath(*module.split(".")).is_dir()
            ):
                continue  # a plain module: its names are symbols, not resolved here
            source = f"{name}:{node.lineno} from {'.' * node.level}{node.module or ''}"
            offenders += [
                f"{source} import {alias.name}: no such module or name"
                for alias in node.names
                if not _is_any_module(_join(module, alias.name)) and not _package_binds(module, alias.name)
            ]
    return offenders


def self_import_offenders() -> list[str]:
    """Absolute self-imports and relative imports above the package, file:line first."""
    offenders: list[str] = []
    for path in sorted(CORE.rglob("*.py")):
        rel = path.relative_to(CORE)
        name = rel.as_posix()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=name)):
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    if _resolved_prefix(rel, node) is None:
                        offenders.append(f"{name}:{node.lineno} relative import above the package")
                    continue
                module = node.module or ""
                if module in _SELF_IMPORT_CONTAINERS and any(
                    _is_absolute_self_import(alias.name) for alias in node.names
                ):
                    names = ", ".join(alias.name for alias in node.names)
                    offenders.append(f"{name}:{node.lineno} from {module} import {names}")
                elif _is_absolute_self_import(module):
                    offenders.append(f"{name}:{node.lineno} from {module}")
            elif isinstance(node, ast.Import):
                offenders += [
                    f"{name}:{node.lineno} import {alias.name}"
                    for alias in node.names
                    if _is_absolute_self_import(alias.name)
                ]
    return offenders


def test_core_tree_imports_no_overlay_module_outside_the_allow_list() -> None:
    """A new import of takeover/compat from core fails; so does an allow-list line that no longer couples."""
    found = coupling_points()
    assert found - ALLOWED_COUPLING == set(), "new coupling from the core-bound tree to the custom overlay"
    assert ALLOWED_COUPLING - found == set(), "allow-list lines that no longer couple: delete them"


def test_core_tree_relative_imports_resolve() -> None:
    """Every relative import names a module (or a package-level name) that one of the two trees has."""
    assert unresolved_imports() == []


def test_core_tree_imports_itself_relatively() -> None:
    """No absolute self-import in any spelling and no relative import above the package."""
    assert self_import_offenders() == []


def test_core_tree_carries_no_custom_only_files() -> None:
    """Translations, brand assets and the takeover live in the overlay only."""
    for custom_only_name in ("translations", "brand", "takeover", "compat", "_core"):
        assert not (CORE / custom_only_name).exists(), custom_only_name
    assert (OVERLAY / "translations").is_dir()
    assert (OVERLAY / "brand").is_dir()


def _scratch(tmp_path: Path, core_files: dict[str, str], overlay_files: list[str]) -> Path:
    """A fixture tree pair with ``core_files`` (relpath: source) and ``overlay_files`` paths."""
    core = tmp_path / "core"
    overlay = tmp_path / "overlay"
    for rel, source in core_files.items():
        target = core / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding="utf-8")
    for rel in overlay_files:
        target = overlay / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")
    return tmp_path


def _use_scratch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(f"{__name__}.CORE", tmp_path / "core")
    monkeypatch.setattr(f"{__name__}.OVERLAY", tmp_path / "overlay")


def test_detector_sees_every_import_form(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Non-vacuity: each import spelling of an overlay module is found, a core import is not."""
    _scratch(
        tmp_path,
        {
            "a.py": "from . import takeover, const\n",
            "b.py": "from .takeover.flow import Mixin\n",
            "c.py": "def f():\n    from .compat import legacy\n",
            "d.py": "from .const import DOMAIN\n",
        },
        ["takeover/__init__.py", "takeover/flow.py"],
    )
    _use_scratch(monkeypatch, tmp_path)
    assert coupling_points() == {
        ("a.py", "takeover"),
        ("b.py", "takeover.flow:Mixin"),
        ("c.py", "compat:legacy"),
    }


def test_escape_submodule_name_of_an_allowed_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review M-2 escape 1: `from .takeover import store` couples to takeover.store, not takeover.

    The old checker collapsed every `from .takeover import <name>` onto the
    package key, so adding a new submodule import to a file whose
    ``takeover`` line is already allow-listed stayed green.
    """
    _scratch(
        tmp_path,
        {"__init__.py": "from .takeover import issues, store\n"},
        ["takeover/__init__.py", "takeover/issues.py", "takeover/store.py"],
    )
    _use_scratch(monkeypatch, tmp_path)
    assert coupling_points() == {("__init__.py", "takeover.issues"), ("__init__.py", "takeover.store")}


def test_escape_parent_relative_from_a_nested_module(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review M-2 escape 2: `from ..takeover import store` in a nested module couples like a level-1 import.

    The old checker only looked at level-1 imports and only rejected
    level-2 at the top level, so a parent-relative import from a
    subdirectory pointed at the overlay without a sound.
    """
    _scratch(
        tmp_path,
        {"__init__.py": "", "sub/x.py": "from ..takeover import store\n"},
        ["takeover/__init__.py", "takeover/store.py"],
    )
    _use_scratch(monkeypatch, tmp_path)
    assert coupling_points() == {("sub/x.py", "takeover.store")}
    assert self_import_offenders() == [], "a level-2 import from a subdirectory resolves inside the package"


def test_escape_absolute_self_imports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review M-2 escapes 3 and 4: both absolute spellings, in either import form, are offenders.

    The old check only matched a module path starting with
    ``homeassistant.components.loxone_``, so
    ``from homeassistant.components import loxone_miniserver`` and
    ``import loxone_miniserver.const`` passed.
    """
    _scratch(
        tmp_path,
        {
            "a.py": "from homeassistant.components import http, loxone_miniserver\n",
            "b.py": "import loxone_miniserver.const\n",
            "c.py": "from custom_components import loxone_miniserver\n",
            "d.py": "from homeassistant.components import http\n",
        },
        [],
    )
    _use_scratch(monkeypatch, tmp_path)
    assert self_import_offenders() == [
        "a.py:1 from homeassistant.components import http, loxone_miniserver",
        "b.py:1 import loxone_miniserver.const",
        "c.py:1 from custom_components import loxone_miniserver",
    ]


def test_escape_relative_import_above_the_package_at_depth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A level-3 import from a subdirectory leaves the package and is an offender, as level-2 at the root is."""
    _scratch(
        tmp_path,
        {"x.py": "from .. import something\n", "sub/x.py": "from ... import something\n"},
        [],
    )
    _use_scratch(monkeypatch, tmp_path)
    assert self_import_offenders() == [
        "sub/x.py:1 relative import above the package",
        "x.py:1 relative import above the package",
    ]


def test_shared_overlay_replacement_is_not_a_coupling(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review M-3: with custom/overlay/entity.py present, the core-bound `.entity` imports stay clean.

    P.20 adds overlay files that replace core modules and wrap them via
    ``_core``; those imports resolve inside the core tree, so they must not
    be couplings — the old name-list checker flagged every
    ``from .entity import …`` the moment the overlay grew an entity.py.
    """
    _scratch(
        tmp_path,
        {"entity.py": "class LoxoneEntity: ...\n", "sensor.py": "from .entity import LoxoneEntity\n"},
        ["entity.py"],
    )
    _use_scratch(monkeypatch, tmp_path)
    assert coupling_points() == set()
    assert self_import_offenders() == []


def test_overlay_only_module_still_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review M-3: an overlay-only module is custom-only, so a core import of it is a coupling."""
    _scratch(
        tmp_path,
        {
            "entity.py": "class LoxoneEntity: ...\n",
            "sensor.py": "from .entity import LoxoneEntity\nfrom .legacy_shim import t\n",
        },
        ["entity.py", "legacy_shim.py"],
    )
    _use_scratch(monkeypatch, tmp_path)
    assert coupling_points() == {("sensor.py", "legacy_shim:t")}


def _real_tree_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """Copies of the real core-bound tree and overlay, with the checker pointed at them."""
    core = tmp_path / "core"
    overlay = tmp_path / "overlay"
    shutil.copytree(CORE, core, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(OVERLAY, overlay, ignore=shutil.ignore_patterns("__pycache__"))
    _use_scratch(monkeypatch, tmp_path)
    return core, overlay


def _append(path: Path, line: str) -> None:
    path.write_text(path.read_text(encoding="utf-8") + line + "\n", encoding="utf-8")


def test_escape_overlay_only_child_of_a_shared_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review P.19b M-2 (probe_pkg): a package in both trees with a child only the overlay has.

    The P.19b checker skipped the imported names whenever their parent
    existed in both trees, so ``from .probe_pkg import only`` stayed green.
    """
    core, overlay = _real_tree_copy(tmp_path, monkeypatch)
    for base in (core, overlay):
        (base / "probe_pkg").mkdir()
        (base / "probe_pkg" / "__init__.py").write_text("", encoding="utf-8")
    (overlay / "probe_pkg" / "only.py").write_text("", encoding="utf-8")
    _append(core / "const.py", "from .probe_pkg import only")
    assert coupling_points() - ALLOWED_COUPLING == {("const.py", "probe_pkg.only")}


def test_escape_overlay_only_namespace_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review P.19b M-2 (probe_namespace): an overlay directory without __init__.py is importable.

    Python imports it as a namespace package; the P.19b checker only knew
    ``.py`` files and regular packages, so the import stayed green.
    """
    core, overlay = _real_tree_copy(tmp_path, monkeypatch)
    (overlay / "probe_namespace").mkdir()
    (overlay / "probe_namespace" / "only.py").write_text("", encoding="utf-8")
    _append(core / "const.py", "from .probe_namespace import only")
    assert coupling_points() - ALLOWED_COUPLING == {("const.py", "probe_namespace.only")}


def test_escape_new_name_from_an_overlay_module(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review P.19b M-3: a symbol from an overlay module is a key of its own, beside the module.

    The P.19b checker folded every symbol of a module onto the module's key,
    so once ``from .compat.takeover import adopt`` was allowed,
    ``from .compat.takeover.adopt import judge_first_mood_list`` kept the gate
    green. (The allow-list is empty since WP-P.20a fix round 2; the probe adds
    both lines and expects two keys.)
    """
    core, _ = _real_tree_copy(tmp_path, monkeypatch)
    assert coupling_points() == ALLOWED_COUPLING == set(), "the copy starts from the real tree"
    _append(core / "scene.py", "from .compat.takeover import adopt")
    _append(core / "scene.py", "from .compat.takeover.adopt import judge_first_mood_list")
    assert coupling_points() == {
        ("scene.py", "compat.takeover.adopt"),
        ("scene.py", "compat.takeover.adopt:judge_first_mood_list"),
    }


def test_escape_widened_symbol_import(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review P.19b M-3: every name of one symbol import is its own key, so widening adds exactly one."""
    core, _ = _real_tree_copy(tmp_path, monkeypatch)
    _append(core / "stale.py", "from .compat.takeover import GATE_CLOSED_PHASES, TAKEOVER_KEY_PHASE")
    narrow = coupling_points()
    assert narrow == {
        ("stale.py", "compat.takeover:GATE_CLOSED_PHASES"),
        ("stale.py", "compat.takeover:TAKEOVER_KEY_PHASE"),
    }
    _append(core / "stale.py", "from .compat.takeover import TAKEOVER_KEY_VARIANT")
    assert coupling_points() - narrow == {("stale.py", "compat.takeover:TAKEOVER_KEY_VARIANT")}


#: The reviewer's scratch module (review P.20 item 2): the three spellings of the
#: pre-P.20 takeover path, which the P.20a checker passed.
_STALE_TAKEOVER_PROBE = (
    "from . import takeover\nfrom .takeover import TAKEOVER_DATA_KEY\nfrom .takeover.flow import TakeoverFlowMixin\n"
)


def test_escape_stale_import_of_the_moved_takeover_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review P.20 item 2: imports of the old ``takeover`` path couple and resolve nowhere.

    ``takeover/`` exists in neither tree since P.20 moved it under
    ``compat/``. The P.20a checker judged custom-only by presence on disk,
    so all three lines of the reviewer's scratch module passed the full
    boundary suite. The old root is reserved now, and an import that
    resolves in neither tree is an offender of its own.
    """
    core, overlay = _real_tree_copy(tmp_path, monkeypatch)
    assert not (core / "takeover").exists()
    assert not (overlay / "takeover").exists()
    (core / "probe_stale.py").write_text(_STALE_TAKEOVER_PROBE, encoding="utf-8")
    assert coupling_points() - ALLOWED_COUPLING == {
        ("probe_stale.py", "takeover"),
        ("probe_stale.py", "takeover:TAKEOVER_DATA_KEY"),
        ("probe_stale.py", "takeover.flow:TakeoverFlowMixin"),
    }
    assert unresolved_imports() == [
        "probe_stale.py:1 from . import takeover: no such module or name",
        "probe_stale.py:2 from .takeover: no such module",
        "probe_stale.py:3 from .takeover.flow: no such module",
    ]


def test_unresolved_relative_imports_are_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An import of a module neither tree has fails, whatever its name; resolvable ones do not.

    ``gone`` is no reserved root, so only the resolution check sees it: a
    module renamed or moved in either tree leaves no silent import behind.
    A name the package's ``__init__.py`` binds, a module of either tree and a
    symbol of a plain module all resolve.
    """
    _scratch(
        tmp_path,
        {
            "__init__.py": "DOMAIN = 'x'\n",
            "const.py": "X = 1\n",
            "a.py": "from . import const, DOMAIN\nfrom .const import X\nfrom .extra import y\n",
            "b.py": "from .gone import thing\n",
            "c.py": "from . import missing\n",
            "sub/__init__.py": "",
            "sub/d.py": "from ..gone.deeper import thing\nfrom .. import const\n",
        },
        ["extra.py"],
    )
    _use_scratch(monkeypatch, tmp_path)
    assert unresolved_imports() == [
        "b.py:1 from .gone: no such module",
        "c.py:1 from . import missing: no such module or name",
        "sub/d.py:1 from ..gone.deeper: no such module",
    ]


def test_package_initializer_does_not_vouch_for_its_own_stale_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review P.20a item 2 (``probe_core``): an ``__init__.py`` whose only line is ``from . import moved_module``.

    The module moved away, so Python raises ``ImportError`` on that line, but
    the binding lookup read the same line as the package binding
    ``moved_module`` and both checkers returned nothing. The initializer's own
    ``from . import`` is no binding now, at the top level and in a subpackage,
    and a sibling's ``from . import moved_module`` is not vouched for either.
    A real submodule and a name the initializer defines still resolve.
    """
    _scratch(
        tmp_path,
        {
            "__init__.py": "from . import moved_module\nfrom . import const\nfrom . import const as settings\n"
            "from . import gone as alias\nKEPT = 1\n",
            "const.py": "",
            "a.py": "from . import moved_module, KEPT\n",
            "reader.py": "from . import settings\nfrom . import alias\n",
            "probe_core/__init__.py": "from . import moved_module\n",
        },
        [],
    )
    _use_scratch(monkeypatch, tmp_path)
    assert coupling_points() == set()  # nothing custom-only: only the resolution check can see it
    assert unresolved_imports() == [
        "__init__.py:1 from . import moved_module: no such module or name",
        "__init__.py:4 from . import gone: no such module or name",
        "a.py:1 from . import moved_module: no such module or name",
        "probe_core/__init__.py:1 from . import moved_module: no such module or name",
        "reader.py:2 from . import alias: no such module or name",
    ]
