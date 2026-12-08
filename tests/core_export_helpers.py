"""Throw-away repository and core trees for the core export script tests (WP-P.21)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "loxone_miniserver"


def load_script(name: str) -> ModuleType:
    """Import ``scripts/<name>.py`` as a module (scripts/ is no package)."""
    if name in sys.modules:
        return sys.modules[name]
    path = REPO_ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


BASE_MANIFEST: dict[str, Any] = {
    "domain": DOMAIN,
    "name": "Loxone Miniserver",
    "codeowners": ["@owner"],
    "config_flow": True,
    "dhcp": [{"macaddress": "504F94*"}],
    "documentation": "https://example.invalid/custom-docs",
    "iot_class": "local_push",
    "issue_tracker": "https://example.invalid/issues",
    "loggers": ["custom_components.loxone_miniserver", "aioloxone"],
    "requirements": ["aioloxone==0.1.0"],
    "version": "0.1.0",
}

BASE_STRINGS: dict[str, Any] = {
    "config": {
        "flow_title": "{name}",
        "step": {
            "user": {"title": "Add", "data": {"host": "Host"}},
            "dhcp_confirm": {"title": "Found"},
        },
        "error": {"cannot_connect": "No", "invalid_auth": "Auth"},
        "abort": {
            "already_configured": "[%key:common::config_flow::abort::already_configured_device%]",
            "reauth_successful": "Done",
        },
    },
    "entity": {
        "switch": {"pulse": {"name": "Pulse"}, "cause_a": {"name": "A"}, "unused": {"name": "U"}},
        "sensor": {"temp": {"name": "Temperature"}},
    },
    "exceptions": {
        "command_failed": {"message": "Failed"},
        "not_connected": {"message": "[%key:component::loxone_miniserver::exceptions::command_failed::message%]"},
        "sensor_only": {"message": "S"},
    },
    "selector": {"mode": {"options": {"a": "A"}}, "other": {"options": {"b": "B"}}},
    "services": {"quick_shade": {"name": "Shade"}},
    "issues": {"weak_password": {"title": "Weak"}},
}

BASE_ICONS: dict[str, Any] = {
    "entity": {"switch": {"pulse": {"default": "mdi:pulse"}, "unused": {"default": "mdi:x"}}, "sensor": {"temp": {}}},
    "services": {"quick_shade": {"service": "mdi:shade"}},
}

BASE_QUALITY = """rules:
  # Bronze
  action-setup: done
  brands:
    status: done
    comment: local brand/ directory
  config-flow: done
  docs-triggers:
    status: exempt
    comment: No triggers.
  test-before-setup: todo

  # Silver
  test-coverage: done
"""

CONST = '''"""Constants."""

from typing import Final

import homeassistant.const as ha_const

DOMAIN = "loxone_miniserver"
CONF_MODE = "mode"
CONF_OTHER = "other"

PLATFORMS: Final[tuple[ha_const.Platform, ...]] = (
    ha_const.Platform.SENSOR,
    ha_const.Platform.SWITCH,
)

FEATURES: Final[tuple[str, ...]] = (
    "sensor",
    "switch",
)
'''

CONFIG_FLOW = '''"""Flow."""

from homeassistant import config_entries

from .const import CONF_MODE, DOMAIN


class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    """Flow."""

    async def async_step_user(self, user_input=None):
        """User step."""
        await self._abort_if_unique_id_configured()
        errors = {"base": "cannot_connect"}
        SelectSelectorConfig(translation_key=CONF_MODE)
        return self.async_show_form(step_id="user", errors=errors)
'''

SWITCH = '''"""Switch."""

from .const import DOMAIN


class Pulse:
    """Entity."""

    _attr_translation_key = "pulse"

    def cause(self, kind):
        """Built at runtime."""
        return Desc(translation_key=f"cause_{kind}")

    def fail(self):
        """Raise translated."""
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="not_connected"
        )
'''

SENSOR = '''"""Sensor (a later PR)."""

class Temp:
    """Entity."""

    _attr_translation_key = "temp"

    def boom(self):
        """Raise."""
        raise ValueErrorish(translation_domain="x", translation_key="sensor_only")
'''


def default_map() -> dict[str, Any]:
    """An export map with two rows: switch first, sensor second."""
    return {
        "domain": DOMAIN,
        "tests_source": f"tests_core/{DOMAIN}",
        "documentation": f"https://www.home-assistant.io/integrations/{DOMAIN}",
        "brands_merged": False,
        "manifest_keys_from": {"dhcp": 2},
        "manifest_drop": ["version", "issue_tracker"],
        "manifest_loggers": ["aioloxone"],
        "registrations": {"module": "const.py", "tuples": ["PLATFORMS", "FEATURES"]},
        "members_from": {},
        "computed_translation_keys": [
            {"module": "switch.py", "expression": "f'cause_{kind}'", "section": "entity.switch", "keys": ["cause_a"]}
        ],
        "prs": {
            1: {
                "title": "one",
                "tier": "bronze",
                "files": ["__init__.py", "const.py", "config_flow.py", "switch.py"],
                "tests": ["__init__.py", "test_init.py"],
                "quality_scale": {"action-setup": "done", "config-flow": "done", "docs-triggers": "exempt"},
            },
            2: {"title": "two", "files": ["sensor.py"], "tests": []},
        },
    }


def _map_for(files: dict[str, str] | None) -> dict[str, Any]:
    """The default map; a test that replaces switch.py drops the declaration for its computed key."""
    export_map = default_map()
    if files and "switch.py" in files:
        del export_map["computed_translation_keys"]
    return export_map


def make_repo(
    root: Path,
    *,
    files: dict[str, str] | None = None,
    export_map: dict[str, Any] | None = None,
    strings: dict[str, Any] | None = None,
    overlay: dict[str, str] | None = None,
) -> Path:
    """Write a minimal repository: core-bound tree, overlay, tests source, export map."""
    core = root / "integration" / DOMAIN
    core.mkdir(parents=True)
    tree = {
        "__init__.py": '"""Init."""\n\nfrom .const import DOMAIN\n',
        "const.py": CONST,
        "config_flow.py": CONFIG_FLOW,
        "switch.py": SWITCH,
        "sensor.py": SENSOR,
        "manifest.json": json.dumps(BASE_MANIFEST, indent=2) + "\n",
        "strings.json": json.dumps(strings if strings is not None else BASE_STRINGS, indent=2) + "\n",
        "icons.json": json.dumps(BASE_ICONS, indent=2) + "\n",
        "quality_scale.yaml": BASE_QUALITY,
        "services.yaml": "quick_shade:\n  fields: {}\n",
    }
    tree.update(files or {})
    for name, text in tree.items():
        (core / name).write_text(text, encoding="utf-8")
    overlay_dir = root / "custom" / "overlay"
    (overlay_dir / "compat").mkdir(parents=True)
    (overlay_dir / "compat" / "__init__.py").write_text('"""Compat."""\n', encoding="utf-8")
    for name, text in (overlay or {"overlay_only.py": '"""Custom only."""\n'}).items():
        (overlay_dir / name).write_text(text, encoding="utf-8")
    (overlay_dir / "brand").mkdir()
    tests = root / "tests_core" / DOMAIN
    tests.mkdir(parents=True)
    (tests / "__init__.py").write_text('"""Tests."""\n', encoding="utf-8")
    (tests / "test_init.py").write_text("def test_x() -> None:\n    assert True\n", encoding="utf-8")
    (root / "docs" / "core").mkdir(parents=True)
    (root / "docs" / "core" / "export-map.yaml").write_text(
        yaml.safe_dump(export_map if export_map is not None else _map_for(files), sort_keys=False), encoding="utf-8"
    )
    return root


def make_core(root: Path) -> Path:
    """A directory that passes for a Home Assistant core checkout."""
    (root / "homeassistant" / "components").mkdir(parents=True)
    (root / "script" / "hassfest").mkdir(parents=True)
    (root / "tests" / "components").mkdir(parents=True)
    return root
