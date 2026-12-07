"""Unit tests of the adoption engine's decisions (WP-C.3).

The pure helpers carry the rules that the end-to-end tests in ``test_adopt.py``
can only exercise through a whole boot: the verbatim id map (R8 §3 decision A
over every stored format), the not-continued classification (``storage-layout.md``
§3a), the room-seed rule (``foundation.md`` §1.4, [I] ``LC-C.3-1``) and the
YAML scan.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import pytest
from custom_components.loxone_miniserver.compat.takeover.adopt import (
    NOT_CONTINUED_DOMAIN_CHANGE,
    NOT_CONTINUED_NO_PLAN_ROW,
    NOT_CONTINUED_TEXT_DUPLICATE,
    _is_room_derived_placement,
    _new_identifiers,
    _not_continued_reason,
    _planned_by_uid,
    _yaml_loxone_platform_present,
    map_unique_id,
)
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

#: Every stored format of R8 §3 / unique-id-map, with a fixture-shaped value.
UID_CASES = [
    "00000000-0000-0000-0000000000004001",  # <uuidAction>
    "00000000-0000-0000-000000000000ac01/AI1",  # <sub-control uuidAction>
    "00000000-0000-0000-000000000000ad01/sensors",  # nested Tracker child uuid
    "00000000-0000-0000-0000000000000304",  # <state uuid>
    "00000000-0000-0000-0000000000007001/answer",
    "00000000-0000-0000-0000000000007001/bell",
    "00000000-0000-0000-0000000000007001/mute",
    "00000000-0000-0000-000000000000a101/up",
    "00000000-0000-0000-000000000000a101/down",
    "00000000-0000-0000-000000000000a201/scene",
    "00000000-0000-0000-000000000000a301/sun-auto",
    "00000000-0000-0000-000000000000a401_override",
    "00000000-0000-0000-000000000000a501-code_date",
    "00000000-0000-0000-000000000000a501-history_date",
    "00000000-0000-0000-000000000000a501-device_state",
    "00000000-0000-0000-000000000000a611-window",
    "00000000-0000-0000-000000000000a611-lock",
    "00000000-0000-0000-000000000000a611-state",
    "00000000-0000-0000-000000000000ac01-777",  # <lcv2 uuid>-<moodId>
    "504F94000001-loxone_keep_alive_sensor_uuid",
    "504F94000001-loxone_software_version_uuid",
    "504F94000001-loxone_traffic_inbound",
    "504F94000001-loxone_traffic_outbound",
    "00000000-0000-0000-0000000000004001-custom",  # YAML LoxoneCustomSensor (not carried)
]


@pytest.mark.parametrize("uid", UID_CASES)
@pytest.mark.parametrize("variant", ["upstream_v1_v3", "upstream_v4", "legacy_v5", "smartmacherei"])
def test_every_stored_format_moves_verbatim(variant: str, uid: str) -> None:
    """R8 §3 decision A: the map is the identity for every variant and every stored format."""
    assert map_unique_id(variant, uid) == uid


def test_an_empty_unique_id_is_refused() -> None:
    """An empty id would silently detach the entity (``foundation.md`` §1.1)."""
    with pytest.raises(ValueError, match="must not be empty"):
        map_unique_id("legacy_v5", "")


def _planned(*pairs: tuple[str, str]) -> Any:
    """A plan-shaped iterable: only ``registry_key`` of each entity is read."""

    class _Stub:
        def __init__(self, registry_key: tuple[str, str]) -> None:
            self.registry_key = registry_key

    class _Plan:
        entities = tuple(_Stub(key) for key in pairs)

    return _Plan()


def _entry(domain: str, uid: str | None) -> Any:
    class _Entity:
        def __init__(self) -> None:
            self.domain = domain
            self.unique_id = uid

    return _Entity()


def test_a_record_is_claimed_only_by_the_same_domain() -> None:
    """A plan building this (domain, uid) claims the record; a plan building another domain does not."""
    planned = _planned_by_uid(_planned(("light", "u1"), ("button", "u2")))
    assert planned == {"u1": frozenset({"light"}), "u2": frozenset({"button"})}


def test_domain_change_text_duplicate_and_unclaimed_map_to_their_rows() -> None:
    """``storage-layout.md`` §3a: each not-continued record gets exactly the row that covers it."""
    planned = _planned_by_uid(_planned(("button", "u2"), ("text", "u3")))
    assert _not_continued_reason(_entry("switch", "u2"), planned) == NOT_CONTINUED_DOMAIN_CHANGE
    assert _not_continued_reason(_entry("sensor", "u3"), planned) == NOT_CONTINUED_TEXT_DUPLICATE
    assert _not_continued_reason(_entry("sensor", "u9"), planned) == NOT_CONTINUED_NO_PLAN_ROW
    assert _not_continued_reason(_entry("sensor", None), planned) == NOT_CONTINUED_NO_PLAN_ROW


def test_a_same_domain_plan_row_is_not_reported_as_a_domain_change() -> None:
    """A record sharing its domain with a plan row is a plain gap, never a domain change."""
    planned = _planned_by_uid(_planned(("sensor", "u1")))
    assert _not_continued_reason(_entry("sensor", "u1"), planned) == NOT_CONTINUED_NO_PLAN_ROW


def test_new_identifiers_rewrites_the_domain_and_keeps_foreign_ones() -> None:
    """R8 §2.3 step 3: ``(loxone, x)`` → ``(loxone_miniserver, x)``, foreign identifiers verbatim."""
    identifiers = frozenset({("loxone", "abc"), ("demo", "keep"), (DOMAIN, "own")})
    device = dr.DeviceEntry(
        id="d",
        identifiers=cast("Any", identifiers),
        config_entry_id="old",
        name=None,
    )
    expected: set[tuple[str, str]] = {(DOMAIN, "abc"), ("demo", "keep"), (DOMAIN, "own")}
    assert _new_identifiers(device) == expected


def _device(area_id: str | None, name: str | None, name_by_user: str | None = None) -> dr.DeviceEntry:
    identifiers = frozenset({("loxone", "abc")})
    return dr.DeviceEntry(
        id="d",
        identifiers=cast("Any", identifiers),
        config_entry_id="old",
        name=name,
        name_by_user=name_by_user,
        area_id=area_id,
    )


@pytest.mark.parametrize(
    ("area_name", "name", "name_by_user", "expected"),
    [
        ("Office", "Office Window", None, True),  # "<Room> <control>" (storage-layout.md §2)
        ("office", "Office Window", None, True),  # the registry's case, not the room's spelling
        ("Office", "Office", None, False),  # no control name after the room: not evidence of a room area
        ("Attic", "Office Window", None, False),
        ("Office", None, None, False),
        ("Office", "Attic Window", "Office Window", True),  # the owner's rename is not what travels
    ],
)
def test_the_room_seed_rule_reads_only_the_device_name(
    area_name: str,
    name: str | None,
    name_by_user: str | None,
    expected: bool,  # noqa: FBT001 - parametrised truth table
    hass: HomeAssistant,
) -> None:
    """[I] LC-C.3-1: an area opening the legacy "<room> <control>" name seeds; anything else stays owner-placed."""
    areas = ar.async_get(hass)
    area = areas.async_create(area_name)
    assert _is_room_derived_placement(_device(area.id, name, name_by_user), areas) is expected


def test_a_device_without_an_area_is_never_seeded(hass: HomeAssistant) -> None:
    """No area, nothing to remember (``foundation.md`` §1.4)."""
    assert _is_room_derived_placement(_device(None, "Office Window"), ar.async_get(hass)) is False


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("sensor:\n  - platform: loxone\n    name: x\n", True),
        ("sensor:\n  - platform: other\n", False),
        ("sensor:\n  - platform: loxone_miniserver\n", False),
        ("homeassistant:\n  name: Test\n", False),
        ("- platform: loxone\n", False),  # a top-level list is not a domain block
        (":not a yaml [\n", False),  # unreadable: Home Assistant shows the error, not a takeover repair
        ("", False),
        ("homeassistant:\n  packages:\n    lox:\n      sensor:\n        - platform: loxone\n", True),
        ("homeassistant:\n  packages:\n    lox:\n      sensor:\n        - platform: other\n", False),
    ],
)
async def test_the_yaml_scan_finds_legacy_platform_blocks_only(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    body: str,
    expected: bool,  # noqa: FBT001 - parametrised truth table
) -> None:
    """Card step 6: the scan is the only reader of the owner's YAML, read-only and forgiving."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    (tmp_path / "configuration.yaml").write_text(body, encoding="utf-8")
    assert await _yaml_loxone_platform_present(hass) is expected


async def test_a_missing_configuration_yaml_reads_as_absent(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No file: no repair (the scan cannot read what is not there)."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    assert await _yaml_loxone_platform_present(hass) is False


async def test_the_yaml_scan_follows_include_and_secret_tags(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`!include`/`!secret` are what real configurations.yaml files hold; `yaml.safe_load`
    raised on them and the repair never fired (review round 2, M2, production defect)."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    (tmp_path / "configuration.yaml").write_text(
        "sensor: !include sensors.yaml\n"
        "logger:\n"
        "  http: !secret logger_http\n"
        "automation: !include_dir_merge_list automations\n",
        encoding="utf-8",
    )
    (tmp_path / "sensors.yaml").write_text("- platform: loxone\n  name: legacy\n", encoding="utf-8")
    (tmp_path / "secrets.yaml").write_text("logger_http: warning\n", encoding="utf-8")
    (tmp_path / "automations").mkdir()
    (tmp_path / "automations" / "a.yaml").write_text("- alias: other\n", encoding="utf-8")
    assert await _yaml_loxone_platform_present(hass) is True


async def test_the_yaml_scan_finds_the_block_behind_an_unusable_tag(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A broken include elsewhere must not hide a legacy block in the file itself:
    the tag-tolerant retry still reads it (the secret stays undefined on purpose)."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    (tmp_path / "configuration.yaml").write_text(
        "sensor:\n  - platform: loxone\nautomation: !include nowhere.yaml\nlogger:\n  http: !secret not_defined\n",
        encoding="utf-8",
    )
    assert await _yaml_loxone_platform_present(hass) is True


async def test_the_yaml_scan_finds_the_block_in_a_package(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``homeassistant: packages:`` is a whole config document per package: the block
    behind ``!include_dir_named`` is found too (review round 3, R3-L1)."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    (tmp_path / "configuration.yaml").write_text("homeassistant:\n  packages: !include_dir_named packages\n", "utf-8")
    (tmp_path / "packages").mkdir()
    (tmp_path / "packages" / "lox.yaml").write_text("sensor:\n  - platform: loxone\n  - platform: other\n", "utf-8")
    assert await _yaml_loxone_platform_present(hass) is True
