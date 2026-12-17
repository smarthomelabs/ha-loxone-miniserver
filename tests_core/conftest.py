"""Local-only alias: run the exported core tests against the custom build.

This file is NOT exported (docs/core/export-map.yaml copies only the files PR 1
lists under ``tests:`` from ``tests_core/loxone_miniserver/``). In a core
checkout the ported tests import ``homeassistant.components.loxone_miniserver``
for real; here the same spellings must resolve to the modules that actually
run — the custom build's ``_core`` code — before any test module imports them.
``sys.modules`` and the parent-package attributes are pointed at the
``custom_components`` objects so a patch through the ``homeassistant`` spelling
hits the code under test (the I.7 lesson: patch bindings where used). The
ported files resolve the flow module with ``importlib`` when they patch it:
Home Assistant's loader rebinds the package attribute to the takeover
wrapper while the ``tests/`` suites run, so an import-time binding in this
tree was order-dependent in a combined process (P.22a review minor 1).
"""

from __future__ import annotations

import importlib
import sys

import homeassistant.components

_PACKAGE = "custom_components.loxone_miniserver"

#: The ``homeassistant`` spelling -> the module that runs locally.
_ALIASES: dict[str, str] = {
    "homeassistant.components.loxone_miniserver": _PACKAGE,
    "homeassistant.components.loxone_miniserver.config_flow": f"{_PACKAGE}._core.config_flow",
    "homeassistant.components.loxone_miniserver.const": f"{_PACKAGE}.const",
    # ``exceptions`` must join the map: importing it under the ``homeassistant``
    # spelling without an entry would run the same file a second time and the
    # raised class would not be the class a test imports (P.22c).
    "homeassistant.components.loxone_miniserver.exceptions": f"{_PACKAGE}.exceptions",
    # ``entry`` must join the map for the same reason: the session seam patches
    # ``homeassistant.components.loxone_miniserver.entry.MiniserverClient``, and
    # without an entry here ``patch`` would import the file a second time and
    # patch a module object the running hooks never read (the P.22c lesson).
    "homeassistant.components.loxone_miniserver.entry": f"{_PACKAGE}.entry",
    # The builder-refusal test replaces a row on the switch module the registry reads.
    "homeassistant.components.loxone_miniserver.switch": f"{_PACKAGE}.switch",
    # The ported registry tests must resolve platform modules in the custom package.
    "homeassistant.components.loxone_miniserver.registry": f"{_PACKAGE}.registry",
}

for _ha_name, _custom_name in _ALIASES.items():
    sys.modules[_ha_name] = importlib.import_module(_custom_name)

# The custom package imports its takeover ``config_flow`` at import time, so the
# attribute (not just ``sys.modules``) already points at the subclass module;
# point the attributes at the modules whose globals the flow code reads, and
# the parent attribute at the package (``from pkg import name`` consults both).
_package = sys.modules[_PACKAGE]
_ATTRS: list[tuple[object, str, object]] = [
    (_package, "config_flow", sys.modules["homeassistant.components.loxone_miniserver.config_flow"]),
    (_package, "const", sys.modules["homeassistant.components.loxone_miniserver.const"]),
    (homeassistant.components, "loxone_miniserver", _package),
]
for _target, _attr, _module in _ATTRS:
    setattr(_target, _attr, _module)
