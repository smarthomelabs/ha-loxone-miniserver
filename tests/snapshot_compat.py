"""One syrupy serializer that keeps registry snapshots identical across HA minors (WP-CI.4).

Home Assistant 2026.12 moved three sets of unit/tilt attributes into the
entity *capability* attributes, straight from core defaults and the
instance's unit system — never from this integration:

* climate: ``temperature_unit`` (core#191531, "Move the climate temperature
  unit to capability attributes"; ``homeassistant/components/climate/
  entity.py`` ``capability_attributes`` in 2026.12.0b3 reports
  ``hass.config.units.temperature_unit`` and its ``state_attributes`` no
  longer carry the unit; the member ``ClimateEntityCapabilityAttribute.
  TEMPERATURE_UNIT`` does not exist in 2026.11.0);
* cover: ``open_tilt_position``, ``closed_tilt_positions``,
  ``tilt_start_angle``, ``tilt_end_angle`` on every ``SET_TILT_POSITION``
  cover (core#193982, "Add tilt capability attributes to cover";
  ``homeassistant/components/cover/entity.py`` ``capability_attributes`` in
  2026.12.0b3 resolves to the core defaults 100 and ``[0]`` unless an
  integration overrides them, which this one does not;
  ``CoverEntityCapabilityAttribute`` only knows ``SUPPORTED_SPEEDS`` in
  2026.11.0);
* weather: the whole unit set ``temperature_unit``, ``pressure_unit``,
  ``wind_speed_unit``, ``visibility_unit``, ``precipitation_unit``
  (core#191533, "Move the weather units to capability attributes";
  ``homeassistant/components/weather/entity.py`` ``capability_attributes``
  in 2026.12.0b3; 2026.11.0 has no ``capability_attributes`` and no
  ``WeatherEntityCapabilityAttribute`` at all).

Core merges capabilities into the state attributes first and the state
attributes over them (``homeassistant/helpers/entity.py``
``_async_compute_state_data``, byte-identical in 2026.11.0 and 2026.12.0b3),
and StrEnum keys with the same value collide: the line that 2026.11 wrote
under ``ClimateEntityStateAttribute.TEMPERATURE_UNIT`` now arrives keyed by
the *capability* enum member instead, and the cover tilt lines appear in the
state attributes for the first time.

Two consequences, both handled by the serializer below and neither evidence
about a Miniserver control:

* ``capabilities`` in an entity-registry entry gains those keys (2026.11:
  ``None`` or only the pre-existing ones) — dropped here, exactly the keys
  listed in ``HA_2026_12_CAPABILITY_ATTRIBUTES``;
* a *state*'s attributes carry the same keys under the capability enum — the
  climate/weather unit lines are swapped back onto the deprecated state-enum
  members ``state_twin`` names (same key string, same value, the line
  2026.11 snapshotted), the four cover tilt lines, which 2026.11 never put
  in a state at all, are dropped.

Nothing else is touched: the rest of every capabilities/attributes dict
still snapshots verbatim, and the platform tests still prove everything this
integration reports. ``test_climate.py``, ``test_cover.py`` and
``test_weather.py`` each pin what HA actually stores in the registry, per
version, so this drop list cannot rot silently: if a future core moves or
renames one of these attributes, the pinning test fails and this module gets
revisited.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Any, Final

from homeassistant.const import MAJOR_VERSION, MINOR_VERSION
from homeassistant.core import State
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.syrupy import HomeAssistantSnapshotExtension, HomeAssistantSnapshotSerializer

if TYPE_CHECKING:
    from syrupy.types import (
        PropertyFilter,
        PropertyMatcher,
        PropertyPath,
        SerializableData,
    )

#: ``True`` from Home Assistant 2026.12 on, when core began storing the
#: capability attributes named in the module docstring.
HA_STORES_2026_12_CAPABILITIES: Final = (MAJOR_VERSION, MINOR_VERSION) >= (2026, 12)

#: ``(capability enum class name, attribute name)`` for every capability
#: attribute that 2026.12 added to the entity registry. The capability enums
#: are ``StrEnum``, so the attribute name is the key's string value; the enum
#: class name keeps a same-named key of another domain (fan's, sensor's,
#: water heater's) out of reach. Matched by name instead of imported member
#: because the members themselves do not exist on the floor version this
#: suite also runs on.
HA_2026_12_CAPABILITY_ATTRIBUTES: Final = frozenset(
    {
        ("ClimateEntityCapabilityAttribute", "temperature_unit"),
        ("CoverEntityCapabilityAttribute", "open_tilt_position"),
        ("CoverEntityCapabilityAttribute", "closed_tilt_positions"),
        ("CoverEntityCapabilityAttribute", "tilt_start_angle"),
        ("CoverEntityCapabilityAttribute", "tilt_end_angle"),
        ("WeatherEntityCapabilityAttribute", "temperature_unit"),
        ("WeatherEntityCapabilityAttribute", "pressure_unit"),
        ("WeatherEntityCapabilityAttribute", "wind_speed_unit"),
        ("WeatherEntityCapabilityAttribute", "visibility_unit"),
        ("WeatherEntityCapabilityAttribute", "precipitation_unit"),
    }
)

#: ``(capability enum class name, attribute name)`` -> ``(module, state enum
#: class name)`` for the ones whose key/value line a 2026.11 state already
#: carried under the domain's *state* attribute enum. ``homeassistant.
#: components.<domain>.const`` defines both enums on 2026.11.0 and on
#: 2026.12.0b3, where the state members are kept (deprecated) next to the new
#: capability ones. The cover tilt attributes are absent on purpose: 2026.11
#: put no tilt capability into any state.
HA_2026_12_STATE_TWIN_CLASSES: Final = {
    ("ClimateEntityCapabilityAttribute", "temperature_unit"): (
        "homeassistant.components.climate.const",
        "ClimateEntityStateAttribute",
    ),
    ("WeatherEntityCapabilityAttribute", "temperature_unit"): (
        "homeassistant.components.weather.const",
        "WeatherEntityStateAttribute",
    ),
    ("WeatherEntityCapabilityAttribute", "pressure_unit"): (
        "homeassistant.components.weather.const",
        "WeatherEntityStateAttribute",
    ),
    ("WeatherEntityCapabilityAttribute", "wind_speed_unit"): (
        "homeassistant.components.weather.const",
        "WeatherEntityStateAttribute",
    ),
    ("WeatherEntityCapabilityAttribute", "visibility_unit"): (
        "homeassistant.components.weather.const",
        "WeatherEntityStateAttribute",
    ),
    ("WeatherEntityCapabilityAttribute", "precipitation_unit"): (
        "homeassistant.components.weather.const",
        "WeatherEntityStateAttribute",
    ),
}

#: The pinned attributes, for the pinning tests (plain strings, so they
#: import safely on every HA version in the CI matrix).
CLIMATE_TEMPERATURE_UNIT: Final = "temperature_unit"
COVER_OPEN_TILT_POSITION: Final = "open_tilt_position"
COVER_CLOSED_TILT_POSITIONS: Final = "closed_tilt_positions"


def _is_ha_2026_12_capability(key: object) -> bool:
    """Whether this attribute key is one of the ones 2026.12 moved to capabilities."""
    return (type(key).__name__, str(key)) in HA_2026_12_CAPABILITY_ATTRIBUTES


def _state_twin(key: object) -> object | None:
    """The state-enum member a 2026.11 state carried this key/value line under, if any."""
    twin = HA_2026_12_STATE_TWIN_CLASSES.get((type(key).__name__, str(key)))
    if twin is None:
        return None
    module_name, class_name = twin
    enum_class = getattr(sys.modules[module_name], class_name, None)
    return getattr(enum_class, str(key).upper(), None) if enum_class is not None else None


def _neutralize_attributes(attributes: dict[Any, Any]) -> dict[Any, Any]:
    """Rewrite a serialized attribute dict to its 2026.11 key set."""
    neutral: dict[Any, Any] = {}
    for key, value in attributes.items():
        if not _is_ha_2026_12_capability(key):
            neutral[key] = value
            continue
        if (twin := _state_twin(key)) is not None:
            neutral[twin] = value
    # A state's attributes are a ReadOnlyDict and the amber serializer names
    # the mapping type; hand back the same kind the state carried.
    return type(attributes)(neutral)


# The plugin ships no type information, so its classes are Any to mypy.
class CapabilityNeutralSerializer(HomeAssistantSnapshotSerializer):  # type: ignore[misc]
    """The plugin's serializer, minus what core moved to capabilities in 2026.12."""

    @classmethod
    def _serialize(  # noqa: PLR0913 - the plugin's hook signature, mirrored
        cls,
        data: SerializableData,
        *,
        depth: int = 0,
        exclude: PropertyFilter | None = None,
        include: PropertyFilter | None = None,
        matcher: PropertyMatcher | None = None,
        path: PropertyPath = (),
        visited: set[Any] | None = None,
    ) -> str:
        """Neutralize one registry entry or state before handing it to the plugin."""
        if isinstance(data, er.RegistryEntry):
            serializable = cls._serializable_entity_registry_entry(data)
            capabilities = serializable.get("capabilities")
            if isinstance(capabilities, dict) and capabilities:
                neutral = {key: value for key, value in capabilities.items() if not _is_ha_2026_12_capability(key)}
                # An entry whose only capabilities were the moved ones stored
                # None on 2026.11 (weather), so an emptied dict becomes None
                # again; an entity that stores an empty dict on every version
                # (media_player) keeps it.
                serializable["capabilities"] = neutral or None
            result: str = super()._serialize(
                serializable,
                depth=depth,
                exclude=exclude,
                include=include,
                matcher=matcher,
                path=path,
                visited=visited,
            )
            return result
        if isinstance(data, State):
            serializable = cls._serializable_state(data)
            attributes = serializable.get("attributes")
            if isinstance(attributes, dict):
                serializable["attributes"] = _neutralize_attributes(attributes)
            typed_result: str = super()._serialize(
                serializable,
                depth=depth,
                exclude=exclude,
                include=include,
                matcher=matcher,
                path=path,
                visited=visited,
            )
            return typed_result
        plain_result: str = super()._serialize(
            data,
            depth=depth,
            exclude=exclude,
            include=include,
            matcher=matcher,
            path=path,
            visited=visited,
        )
        return plain_result


class CapabilityNeutralSnapshotExtension(HomeAssistantSnapshotExtension):  # type: ignore[misc]
    """The plugin's amber extension with :class:`CapabilityNeutralSerializer`."""

    # The plugin documents VERSION as bumping with its serializer; the amber
    # format here is unchanged (the same dict, the moved lines normalized),
    # so the plugin's "1" is kept and the committed .ambr files stay
    # comparable.
    serializer_class: type[HomeAssistantSnapshotSerializer] = CapabilityNeutralSerializer
