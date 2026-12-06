"""The core-bound tree stays core-bound (WP-P.19, core plan §1.1).

``integration/loxone_miniserver/`` holds exactly what a Home Assistant core PR
contains. Core has no takeover, no ``loxone.*`` shim and no legacy attributes
(owner decision D-1), so no file of that tree may import from the custom overlay
(``custom/overlay/``: today the ``takeover`` package, from P.20 on ``compat``),
and every import of the integration's own modules is relative, so the tree works
unchanged under ``homeassistant.components``.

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

#: (core-bound file, overlay module it imports), as of WP-P.19. P.20 empties this:
#: each line becomes an overlay replacement file (core plan §1.3) or a deleted import.
ALLOWED_COUPLING: Final = frozenset(
    {
        # adoption before the hub device, finish after the platforms, takeover issues,
        # scanner, legacy shims and the event bridge: the overlay __init__.py wrapper
        ("__init__.py", "takeover"),
        ("__init__.py", "takeover.shims"),
        # TakeoverFlowMixin: the overlay config_flow.py
        ("config_flow.py", "takeover.flow"),
        # legacy static attributes for legacy_compat entries (D-4): the overlay entity.py
        ("entity.py", "takeover.legacy"),
        # TAKEOVER_DATA_KEY for the compat step: the overlay options_flow.py
        ("options_flow.py", "takeover"),
        # registers the takeover repair flows' issue prefix: the overlay registers it itself
        ("repairs.py", "takeover"),
        # LegacyEventBridge type of a runtime field (TYPE_CHECKING only)
        ("runtime.py", "takeover.shims"),
        # first-mood-list judgement and the late "not continued" report: the overlay scene.py
        ("scene.py", "takeover"),
        ("scene.py", "takeover.adopt"),
        # takeover review gate (GATE_CLOSED_PHASES, phase keys): the overlay stale.py
        ("stale.py", "takeover"),
    }
)


def overlay_modules() -> frozenset[str]:
    """Top-level module and package names the overlay contributes."""
    names = {path.stem for path in OVERLAY.glob("*.py")}
    names |= {path.parent.name for path in OVERLAY.glob("*/__init__.py")}
    return frozenset(names | FUTURE_OVERLAY_PACKAGES)


def _imported_modules(node: ast.ImportFrom) -> list[str]:
    """Package-relative module a level-1 ``from`` import reads: ``X`` of ``from .X import``, else each name."""
    if node.module:
        return [node.module]
    return [alias.name for alias in node.names]


def coupling_points() -> set[tuple[str, str]]:
    """Every (core file, overlay module) import in the core-bound tree."""
    forbidden = overlay_modules()
    found: set[tuple[str, str]] = set()
    for path in sorted(CORE.rglob("*.py")):
        name = path.relative_to(CORE).as_posix()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=name)):
            if not isinstance(node, ast.ImportFrom) or node.level != 1:
                continue
            for module in _imported_modules(node):
                if module.split(".")[0] in forbidden:
                    found.add((name, module))
    return found


def test_core_tree_imports_no_overlay_module_outside_the_allow_list() -> None:
    """A new import of takeover/compat from core fails; so does an allow-list line that no longer couples."""
    found = coupling_points()
    assert found - ALLOWED_COUPLING == set(), "new coupling from the core-bound tree to the custom overlay"
    assert ALLOWED_COUPLING - found == set(), "allow-list lines that no longer couple: delete them"


def test_core_tree_imports_itself_relatively() -> None:
    """No absolute ``custom_components``/``homeassistant.components`` self-import and no parent-relative import."""
    offenders: list[str] = []
    for path in sorted(CORE.rglob("*.py")):
        name = path.relative_to(CORE).as_posix()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=name)):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if node.level == 0 and module.startswith(("custom_components", "homeassistant.components.loxone_")):
                    offenders.append(f"{name}:{node.lineno} from {module}")
                if node.level > 1 and "/" not in name:
                    offenders.append(f"{name}:{node.lineno} imports above the package")
            elif isinstance(node, ast.Import):
                offenders += [
                    f"{name}:{node.lineno} import {alias.name}"
                    for alias in node.names
                    if alias.name.startswith(("custom_components", "homeassistant.components.loxone_"))
                ]
    assert offenders == []


def test_core_tree_carries_no_custom_only_files() -> None:
    """Translations, brand assets and the takeover live in the overlay only."""
    for custom_only in ("translations", "brand", "takeover", "compat", "_core"):
        assert not (CORE / custom_only).exists(), custom_only
    assert (OVERLAY / "translations").is_dir()
    assert (OVERLAY / "brand").is_dir()


def test_detector_sees_every_import_form(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Non-vacuity: each import spelling of an overlay module is found, a core import is not."""
    core = tmp_path / "core"
    overlay = tmp_path / "overlay"
    (overlay / "takeover").mkdir(parents=True)
    (overlay / "takeover" / "__init__.py").write_text("")
    core.mkdir()
    (core / "a.py").write_text("from . import takeover, const\n")
    (core / "b.py").write_text("from .takeover.flow import Mixin\n")
    (core / "c.py").write_text("def f():\n    from .compat import legacy\n")
    (core / "d.py").write_text("from .const import DOMAIN\n")
    monkeypatch.setattr(f"{__name__}.CORE", core)
    monkeypatch.setattr(f"{__name__}.OVERLAY", overlay)
    assert coupling_points() == {("a.py", "takeover"), ("b.py", "takeover.flow"), ("c.py", "compat")}
