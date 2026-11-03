"""WP-B.1 bootstrap checks on the real ``hass`` fixture.

Covers: manifest keys and their order, hacs.json keys, the integration loads
(config entries park in retry until WP-B.3), the shape of the generated
translations (what hassfest's ``manifest``, ``translations`` and
``config_schema`` plugins check), that the generated translation/icon files
are current, and the brand PNG headers carrying the required sizes.
"""

from __future__ import annotations

import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations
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


def test_manifest_key_order() -> None:
    """The manifest keys are ordered the way hassfest's sort check wants.

    Mirrors ``script/hassfest/manifest.py`` (``sort_manifest``, which delegates
    to ``sort_manifest`` in ``packages/hassfest/hassfest/manifest_util.py``) at
    Home Assistant tag ``2026.11.0b3``, read read-only (tag and files listed in
    ``docs/rework/reports/WP-F.1.md``): that helper sorts with ``domain`` and
    ``name`` mapped to ``.domain``/``.name``, so those two come first and the
    rest follows in alphabetical order. The CI job says
    so as ``Manifest keys are not sorted correctly``.
    ``test_manifest_keys_and_values`` compares key *sets*, so it cannot see a
    wrong order; this test can.
    """
    keys = list(_manifest())
    assert keys[:2] == ["domain", "name"], f"hassfest wants domain and name first, got {keys[:2]}"
    assert keys[2:] == sorted(keys[2:]), f"keys after name must be alphabetical, got {keys}"


def test_strings_shape() -> None:
    """``strings.json`` has the shape hassfest's translations plugin accepts.

    Mirrors ``script/hassfest/translations.py`` at Home Assistant tag
    ``2026.11.0b3``, read read-only (tag and files listed in
    ``docs/rework/reports/WP-F.1.md``):
    ``gen_data_entry_schema()`` marks ``step`` as Required and validates
    ``abort``, ``error`` and ``progress`` as ``{str:
    translation_value_validator}`` - a plain string, so a ``{"reason": ...}``
    object is rejected - while ``data_description_validator()`` refuses a
    ``data_description`` key with no matching ``data`` key, and
    ``_EXCEPTIONS_SCHEMA`` validates ``exceptions.*.message`` as a translation
    string and this test asks for one per exception as well. The extra
    direction - every ``data`` field carries a ``data_description`` - is the
    rule the CI ``translations`` job applies, checked here so it never reaches CI.
    """
    strings: dict[str, Any] = json.loads((INTEGRATION / "strings.json").read_text(encoding="utf-8"))

    for flow in ("config", "options"):
        block: Any = strings.get(flow)
        if block is None:
            continue  # both blocks are optional in the schema
        assert isinstance(block, dict), f"{flow} must be a mapping"
        for section in ("abort", "error", "progress"):
            for reason, text in block.get(section, {}).items():
                assert isinstance(text, str), f"{flow}.{section}.{reason} must be a string, got {type(text).__name__}"
        steps: Any = block.get("step")
        assert isinstance(steps, dict), f"{flow} needs a step mapping (hassfest requires 'step')"
        for step_id, step in steps.items():
            fields: Any = step.get("data", {})
            described: Any = step.get("data_description", {})
            undocumented = sorted(set(fields) - set(described))
            assert not undocumented, f"{flow}.step.{step_id} has data fields with no data_description: {undocumented}"
            unknown = sorted(set(described) - set(fields))
            assert not unknown, f"{flow}.step.{step_id}.data_description names fields that are not in data: {unknown}"

    for name, exception in strings.get("exceptions", {}).items():
        assert isinstance(exception.get("message"), str), f"exceptions.{name} needs a string message"


def test_domain_declares_an_entry_only_config_schema() -> None:
    """``async_setup`` means hassfest requires a ``CONFIG_SCHEMA``; ours allows no YAML.

    Mirrors ``script/hassfest/config_schema.py`` at Home Assistant tag
    ``2026.11.0b3``, read read-only (tag and files listed in
    ``docs/rework/reports/WP-F.1.md``): when ``__init__.py`` defines
    ``async_setup`` or ``setup``, the plugin wants an assignment or import of
    ``CONFIG_SCHEMA``/``PLATFORM_SCHEMA``/``PLATFORM_SCHEMA_BASE``, or a
    ``config.py`` with ``async_validate_config``, and reports the notice of
    finding I-2 without one - a warning for a single-integration run, an error
    otherwise. Its own message names ``cv.config_entry_only_config_schema`` for
    a domain set up from config entries only, which is what this is: an empty
    configuration passes untouched and YAML for the domain is reported instead
    of half-applied.
    """
    from custom_components.loxone_miniserver import CONFIG_SCHEMA

    assert callable(CONFIG_SCHEMA)
    assert CONFIG_SCHEMA({}) == {}


def test_hacs_json_keys() -> None:
    """hacs.json follows R8 §1.2: no country, zip release, the D2 floor."""
    hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert set(hacs) == {"name", "homeassistant", "zip_release", "filename"}
    assert hacs["name"] == "Loxone Miniserver"
    assert hacs["homeassistant"] == "2026.11.0"
    assert hacs["zip_release"] is True
    assert hacs["filename"] == "loxone_miniserver.zip"


def _ha_floor() -> str:
    """The `homeassistant` value of `hacs.json` (the declared floor, decision D2)."""
    hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
    floor: str = hacs["homeassistant"]
    return floor


def _year_and_minor(version: str) -> tuple[int, int]:
    match = re.match(r"(\d+)\.(\d+)", version)
    assert match is not None, f"not a Home Assistant version: {version!r}"
    year, minor = match.groups()
    return int(year), int(minor)


def test_toolchain_meets_floor() -> None:
    """The test toolchain runs at least the Home Assistant floor we declare.

    Finding I-3 (WP-F.3): the toolchain lagged the floor and the CI "min" row
    only warned about it, so a green suite proved nothing about the API the
    integration targets - on 2026.10.4 a `None` return from
    `async_setup_entry` ends the entry in `SETUP_ERROR` and
    `ConfigEntries.async_unload_platforms_or_raise` does not even exist, while
    `hacs.json` declares 2026.11.0 and WP-B.3 is told to write exactly those
    2026.11 APIs. A row named `min` has to run the floor, so where the floor
    is demanded this test fails rather than warning.

    Polarity (REVIEW-F.3 R3): below the floor the test **skips with the
    switch-over reason by default**, so `uv run pytest` and the `pytest-fast`
    hook - which run on the locked venv everywhere, per AGENTS.md rule 12 -
    stay green on a fresh clone while no
    pytest-homeassistant-custom-component release tracks the floor
    (`docs/development.md` "phcc <-> HA version mapping"). The hard assertion
    is a positive opt-in: `HA_REQUIRE_FLOOR=1` makes below-floor **fail**.
    Nothing sets it in-tree; the CI `min` row sets it via
    `docs/provenance/owner-patches/F.3-ci-matrix.patch`, where the floor is
    the point and the red-by-design row lives.

    Non-vacuity (WP-F.3 re-run): on the 2026.10.4 lock this skips with the
    reason bare, and fails with `HA_REQUIRE_FLOOR=1`; on the prebuilt
    2026.11.0b0 runner it passes either way (report
    docs/rework/reports/WP-F.3.md).
    """
    from homeassistant.const import __version__ as installed

    floor = _ha_floor()
    if _year_and_minor(installed) >= _year_and_minor(floor):
        return
    if os.environ.get("HA_REQUIRE_FLOOR") == "1":
        pytest.fail(
            f"the test toolchain runs Home Assistant {installed}, below the floor {floor} declared in"
            " hacs.json, and HA_REQUIRE_FLOOR=1 demands the floor: no"
            " pytest-homeassistant-custom-component release tracks it yet"
            " (docs/development.md 'phcc <-> HA version mapping'). The way to green is the"
            " pin switch-over, not a warning."
        )
    pytest.skip(
        f"Home Assistant {installed} is below the declared floor {floor}: no"
        " pytest-homeassistant-custom-component release tracks the floor yet"
        " (phcc switch-over pending, docs/development.md); HA_REQUIRE_FLOOR=1"
        " turns this skip into a failure - the CI min row sets it"
    )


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


async def test_abort_reason_resolves(hass: HomeAssistant) -> None:
    """The frontend looks the abort reason up as a plain key and finds a string.

    The user flow aborts with ``not_implemented`` (see
    ``test_user_flow_aborts_not_implemented``); the frontend renders that as
    ``component.<domain>.config.abort.<reason>``. While the string was nested one
    level too deep, that key was missing and only
    ``...abort.not_implemented.reason`` existed, so the UI showed a raw key.
    """
    assert await async_setup_component(hass, DOMAIN, {})
    translations = await async_get_translations(hass, "en", "config", [DOMAIN])
    reason = translations.get(f"component.{DOMAIN}.config.abort.not_implemented")
    assert isinstance(reason, str), f"abort reason is not a translated string, keys: {sorted(translations)}"
    assert reason
    assert not [key for key in translations if key.endswith(".reason")], (
        "abort reasons must not be nested under a 'reason' key"
    )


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
