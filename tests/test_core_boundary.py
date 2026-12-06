"""The core-bound tree stays core-bound (WP-P.19, core plan §1.1; fixes WP-P.19b).

``integration/loxone_miniserver/`` holds exactly what a Home Assistant core PR
contains. Core has no takeover, no ``loxone.*`` shim and no legacy attributes
(owner decision D-1), so no file of that tree may import a module that only the
custom overlay (``custom/overlay/``) provides — today the ``takeover`` package,
from P.20 on ``compat`` — and every import of the integration's own modules is
relative, so the tree works unchanged under ``homeassistant.components``.

Enforcement rules, one per review escape (WP-P.19b, review M-2/M-3):

* a relative import is resolved against the importing module's package at any
  level, so ``from ..takeover import …`` in a nested module names the same
  module path as ``from .takeover import …`` at the top level;
* a ``from .<pkg> import <name>`` whose ``<name>`` is a submodule of the
  overlay package is recorded as ``<pkg>.<name>``, so widening an
  allow-listed package to a new submodule is a new coupling, not a hit;
* a module counts as custom-only by comparing the two source trees: it exists
  in the overlay and not in the core-bound tree. An overlay file that
  replaces a shared module (P.20's ``custom/overlay/entity.py``) is therefore
  not a coupling — the core-bound import resolves inside the core tree —
  while an overlay-only module still fails;
* absolute self-imports are offenders in both spellings,
  ``homeassistant.components.loxone_miniserver…``/``custom_components…`` and
  the bare ``loxone_miniserver…`` root, including
  ``from homeassistant.components import loxone_miniserver``;
* a relative import that resolves above the integration package is an
  offender at any depth, not just in a top-level file.

Today's coupling points are an explicit allow-list. P.20 moves each of them into
an overlay replacement file and deletes its line here; the list must match the
tree exactly, so a new coupling fails and so does a line that no longer couples.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Final

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CORE = REPO_ROOT / "integration" / "loxone_miniserver"
OVERLAY = REPO_ROOT / "custom" / "overlay"
#: The package P.20 creates for the custom-only code; forbidden in core from today.
FUTURE_OVERLAY_PACKAGES: Final = frozenset({"compat"})

#: Absolute import spellings that reach this integration by its installed name.
_ABSOLUTE_SELF_PREFIXES: Final = (
    "custom_components",
    "homeassistant.components.loxone_",
    "loxone_miniserver.",
)
#: Containers an absolute ``from`` may name while importing the package itself.
_SELF_IMPORT_CONTAINERS: Final = ("custom_components", "homeassistant.components")

#: (core-bound file, overlay module it imports), as of WP-P.19b. P.20 empties this:
#: each line becomes an overlay replacement file (core plan §1.3) or a deleted import.
ALLOWED_COUPLING: Final = frozenset(
    {
        # adoption before the hub device, finish after the platforms, takeover issues,
        # scanner, legacy shims and the event bridge: the overlay __init__.py wrapper
        ("__init__.py", "takeover"),
        ("__init__.py", "takeover.issues"),
        ("__init__.py", "takeover.scanner"),
        ("__init__.py", "takeover.shims"),
        # TakeoverFlowMixin: the overlay config_flow.py
        ("config_flow.py", "takeover.flow"),
        # legacy static attributes for legacy_compat entries (D-4): the overlay entity.py
        ("entity.py", "takeover.legacy"),
        # TAKEOVER_DATA_KEY for the compat step: the overlay options_flow.py
        ("options_flow.py", "takeover"),
        # registers the takeover repair flows' issue prefix: the overlay registers it itself
        ("repairs.py", "takeover"),
        ("repairs.py", "takeover.repairs"),
        # LegacyEventBridge type of a runtime field (TYPE_CHECKING only)
        ("runtime.py", "takeover.shims"),
        # first-mood-list judgement and the late "not continued" report: the overlay scene.py
        ("scene.py", "takeover"),
        ("scene.py", "takeover.adopt"),
        # takeover review gate (GATE_CLOSED_PHASES, phase keys): the overlay stale.py
        ("stale.py", "takeover"),
    }
)


def _is_module(base: Path, dotted: str) -> bool:
    """Whether dotted names a plain module (not a package) under base."""
    return base.joinpath(*dotted.split(".")).with_suffix(".py").is_file()


def _is_package(base: Path, dotted: str) -> bool:
    return base.joinpath(*dotted.split(".")).joinpath("__init__.py").is_file()


def custom_only(dotted: str) -> bool:
    """Whether the module ``dotted`` exists in the overlay but not in the core-bound tree.

    Comparing the two source trees (WP-P.19b, review M-3) is what allows an
    overlay file that replaces a shared module: ``entity`` exists on both
    sides, so a core-bound ``from .entity import …`` resolves inside the core
    tree. Packages a later package adds are custom-only before they exist.
    """
    if dotted.partition(".")[0] in FUTURE_OVERLAY_PACKAGES:
        return True
    in_overlay = _is_module(OVERLAY, dotted) or _is_package(OVERLAY, dotted)
    in_core = _is_module(CORE, dotted) or _is_package(CORE, dotted)
    return in_overlay and not in_core


def _resolved_prefix(rel: Path, node: ast.ImportFrom) -> str | None:
    """Dotted package the level-``n`` import resolves against, or None if it lands above the root."""
    dirs = rel.parent.parts
    up = node.level - 1
    if up > len(dirs):
        return None
    return ".".join(dirs[: len(dirs) - up])


def _is_absolute_self_import(dotted: str) -> bool:
    return dotted == "loxone_miniserver" or dotted.startswith(_ABSOLUTE_SELF_PREFIXES)


def _import_targets(rel: Path, node: ast.ImportFrom) -> list[str]:
    """Module paths a relative import names inside the package ([] if it lands above the root)."""
    prefix = _resolved_prefix(rel, node)
    if prefix is None:
        return []
    if node.module:
        return [f"{prefix}.{node.module}" if prefix else node.module]
    return [f"{prefix}.{alias.name}" if prefix else alias.name for alias in node.names]


def coupling_points() -> set[tuple[str, str]]:
    """Every (core file, custom-only module) import in the core-bound tree."""
    found: set[tuple[str, str]] = set()
    for path in sorted(CORE.rglob("*.py")):
        rel = path.relative_to(CORE)
        name = rel.as_posix()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=name)):
            if not isinstance(node, ast.ImportFrom) or node.level == 0:
                continue
            for target in _import_targets(rel, node):
                if not custom_only(target):
                    continue
                found.add((name, target))
                if node.module and not _is_module(OVERLAY, target):
                    # A package, or one a later package has not created yet: an imported
                    # name may be a submodule, and each submodule needs its own line
                    # (WP-P.19b, review M-2: `from .takeover import store`).
                    for alias in node.names:
                        dotted = f"{target}.{alias.name}"
                        if custom_only(dotted):
                            found.add((name, dotted))
    return found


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
        ("b.py", "takeover.flow"),
        ("c.py", "compat"),
        ("c.py", "compat.legacy"),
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
    assert coupling_points() == {
        ("__init__.py", "takeover"),
        ("__init__.py", "takeover.issues"),
        ("__init__.py", "takeover.store"),
    }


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
    assert coupling_points() == {("sub/x.py", "takeover"), ("sub/x.py", "takeover.store")}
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
    assert coupling_points() == {("sensor.py", "legacy_shim")}
