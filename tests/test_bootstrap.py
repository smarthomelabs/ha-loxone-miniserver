"""WP-B.1 bootstrap checks on the real ``hass`` fixture.

Covers: manifest keys, hacs.json keys, the integration loads (config entries
park in retry until WP-B.3), the generated translation/icon files are
current, and the brand PNG headers carry the required sizes.
"""

from __future__ import annotations

import json
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

REPO_ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = REPO_ROOT / "custom_components" / "loxone_miniserver"

# The exact key set this skeleton declares; a new key must be a deliberate
# decision (WP-B.1 deliverable list, AGENTS.md "manifest").
EXPECTED_MANIFEST_KEYS = {
    "domain",
    "name",
    "codeowners",
    "categories",
    "config_flow",
    "dhcp",
    "documentation",
    "integration_type",
    "iot_class",
    "issue_tracker",
    "loggers",
    "requirements",
    "version",
}


def _manifest() -> dict[str, Any]:
    raw: dict[str, Any] = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
    return raw


def test_manifest_keys_and_values() -> None:
    """The manifest carries exactly the WP-B.1 decisions and no legacy keys."""
    manifest = _manifest()
    assert set(manifest) == EXPECTED_MANIFEST_KEYS
    assert manifest["domain"] == DOMAIN
    assert manifest["name"] == "Loxone Miniserver"
    assert manifest["integration_type"] == "hub"
    assert manifest["iot_class"] == "local_push"
    assert manifest["config_flow"] is True
    assert manifest["dhcp"] == [{"macaddress": "504F94*"}]
    assert manifest["loggers"] == ["custom_components.loxone_miniserver", "aioloxone"]
    # exact pin, matching pyproject; the fork's group/websockets/pycryptodome stay dropped
    assert manifest["requirements"] == ["aioloxone==0.0.1"]
    assert manifest["categories"] == ["hubs_protocols.building_automation"]
    assert manifest["version"] == "0.1.0"
    assert "dependencies" not in manifest
    # R7 §1: custom integrations cannot claim a tier; add "quality_scale" only via B.30
    assert "quality_scale" not in manifest


def test_hacs_json_keys() -> None:
    """hacs.json follows R8 §1.2: no country, zip release, the D2 floor."""
    hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert set(hacs) == {"name", "homeassistant", "zip_release", "filename"}
    assert hacs["name"] == "Loxone Miniserver"
    assert hacs["homeassistant"] == "2026.11.0"
    assert hacs["zip_release"] is True
    assert hacs["filename"] == "loxone_miniserver.zip"


async def test_integration_loads_and_entry_parks_in_retry(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The domain sets up; an entry waits with ConfigEntryNotReady, not error."""
    assert await async_setup_component(hass, DOMAIN, {})
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_user_flow_aborts_not_implemented(hass: HomeAssistant) -> None:
    """The WP-B.1 stub flow aborts with the translated reason (hassfest needs the module)."""
    assert await async_setup_component(hass, DOMAIN, {})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "abort"
    assert result["reason"] == "not_implemented"


async def test_unload_entry_is_trivially_true(hass: HomeAssistant, mock_config_entry: MockConfigEntry) -> None:
    """Unload of the skeleton always succeeds (WP-B.3 makes it symmetric)."""
    from custom_components.loxone_miniserver import async_unload_entry

    assert await async_unload_entry(hass, mock_config_entry)


def test_generated_files_are_current() -> None:
    """``build_strings --check`` is clean (translations/icons not hand-edited)."""
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "build_strings.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_strings_json_equals_english_translation() -> None:
    """The CI invariant: strings.json == translations/en.json (both generated)."""
    assert (INTEGRATION / "strings.json").read_text(encoding="utf-8") == (
        INTEGRATION / "translations" / "en.json"
    ).read_text(encoding="utf-8")


def _png_size(path: Path) -> tuple[int, int]:
    header = path.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def test_brand_png_sizes() -> None:
    """Marketplace brands rules (R7 §4): icon 256², @2x 512², logos landscape.

    Proof this is not vacuous: a 255x255 icon.png makes it fail
    (WP-B.1 non-vacuity run 3).
    """
    brand = INTEGRATION / "brand"
    assert _png_size(brand / "icon.png") == (256, 256)
    assert _png_size(brand / "icon@2x.png") == (512, 512)
    for name, low, high in (("logo.png", 128, 256), ("logo@2x.png", 256, 512)):
        width, height = _png_size(brand / name)
        assert width > height, f"{name} must be landscape"
        assert low <= height <= high, f"{name} shortest side {height} outside [{low}, {high}]"
