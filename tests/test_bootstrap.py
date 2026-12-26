"""WP-B.1 bootstrap checks on the real ``hass`` fixture.

Covers: manifest keys and their order, hacs.json keys, the integration loads
(config entries park in retry until WP-B.3), the shape of the generated
translations (what hassfest's ``manifest``, ``translations`` and
``config_schema`` plugins check), that the generated translation/icon files
are current, and the brand PNG headers carrying the required sizes.
"""

from __future__ import annotations

import json
import re
import struct
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations
from homeassistant.setup import async_setup_component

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
    # D-2 (core plan P.15): the OUI matcher plus registered_devices, so a Miniserver
    # is followed to a new address through its registered MAC even outside 504F94*.
    assert manifest["dhcp"] == [{"macaddress": "504F94*"}, {"registered_devices": True}]
    # the requirement's loggers only (audit P.2 minor 2, plan P.12): core's manifest
    # schema lists the third-party libraries an integration uses, never its own package
    assert manifest["loggers"] == ["aioloxone"]
    # exact pin, equal to pyproject's (both move together in the owner's release
    # script); the fork's group/websockets/pycryptodome stay dropped
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    pins = [dep for dep in project["dependencies"] if dep.startswith("aioloxone")]
    assert len(pins) == 1
    assert re.fullmatch(r"aioloxone==\d+\.\d+\.\d+", pins[0])
    assert manifest["requirements"] == pins
    # decision I-D2 at the WP-B.30 release gate: two subcategories of hubs_protocols,
    # building_automation first; CI's hassfest judges, and a refusal falls back to the
    # single building_automation (recorded in docs/release-gate.md)
    assert manifest["categories"] == ["hubs_protocols.building_automation", "hubs_protocols.smart_home_hubs"]
    assert manifest["version"] == "0.1.0-beta.1"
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
    2026.11 APIs. A row named `min` has to run the floor, so this test fails
    rather than warns below it.

    WP-I.2 retires the skip branch (with its `HA_REQUIRE_FLOOR=1` opt-in). It
    existed only because no test toolchain could install the floor while
    `pytest-homeassistant-custom-component` pinned Home Assistant 2026.10.4;
    core's `pytest-homeassistant` publishes one version per HA release and
    pins it, so the lock now reaches the floor and a below-floor toolchain is
    a defect, not a known gap (`docs/development.md` "Test toolchain").
    `HA_REQUIRE_FLOOR` is gone with it - the assertion is unconditional, so
    the CI `min` row needs no opt-in to be honest.

    Non-vacuity (WP-I.2): with the old plugin in a scratch venv - phcc
    0.13.375, which installs Home Assistant 2026.10.4 - plus the new floor
    assertion in a copy of this file that keeps the old
    `pytest_homeassistant_custom_component` import, this test fails with the
    below-floor message instead of skipping. In a fully patched tree the
    renamed `tests/conftest.py` import aborts collection before this assertion
    is reached, which is Non-vacuity 2 (report
    docs/rework/reports/WP-I.2.md).
    """
    from homeassistant.const import __version__ as installed

    floor = _ha_floor()
    assert _year_and_minor(installed) >= _year_and_minor(floor), (
        f"the test toolchain runs Home Assistant {installed}, below the floor {floor} declared in"
        " hacs.json: the plugin pin in pyproject.toml and requirements/ha-min.txt must move to"
        f" pytest-homeassistant=={floor} (docs/development.md 'Test toolchain')"
    )


async def test_abort_reason_resolves(hass: HomeAssistant) -> None:
    """The frontend looks the abort reason up as a plain key and finds a string.

    A flow abort such as ``no_serial`` (WP-B.4) is rendered by the frontend as
    ``component.<domain>.config.abort.<reason>``. While a string was nested one
    level too deep, that key was missing and only ``...abort.<reason>.reason``
    existed, so the UI showed a raw key.
    """
    assert await async_setup_component(hass, DOMAIN, {})
    translations = await async_get_translations(hass, "en", "config", [DOMAIN])
    reason = translations.get(f"component.{DOMAIN}.config.abort.no_serial")
    assert isinstance(reason, str), f"abort reason is not a translated string, keys: {sorted(translations)}"
    assert reason
    assert not [key for key in translations if key.endswith(".reason")], (
        "abort reasons must not be nested under a 'reason' key"
    )


def test_generated_files_are_current() -> None:
    """``build_strings --check --require-complete`` is clean (WP-B.30 release gate).

    Translations and icons are generated, not hand-edited, and every
    non-English language ships every English key - a fragment added in
    English alone fails here, the same gate CI's translations step runs.
    """
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "build_strings.py"), "--check", "--require-complete"],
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

    There are no dark variants: one icon and one logo serve light and dark
    (docs/style-guide.md §1).

    Proof this is not vacuous: a 255x255 icon.png makes it fail
    (WP-B.1 non-vacuity run 3); a 127-px-tall logo.png fails the
    shortest-side bound (WP-BR.1 logo v2 run).
    """
    brand = INTEGRATION / "brand"
    assert _png_size(brand / "icon.png") == (256, 256)
    assert _png_size(brand / "icon@2x.png") == (512, 512)
    for name, low, high in (
        ("logo.png", 128, 256),
        ("logo@2x.png", 256, 512),
    ):
        width, height = _png_size(brand / name)
        assert width > height, f"{name} must be landscape"
        assert low <= height <= high, f"{name} shortest side {height} outside [{low}, {high}]"
