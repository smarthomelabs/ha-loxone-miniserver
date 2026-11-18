"""Registry rows for the audio-zone diagnostics (WP-B.21, ``media_player.md`` §2).

Why the zone is grey must live in a sensor, not in attributes: Home Assistant does
not show the attributes of an unavailable entity, and "the music server is offline"
is exactly the fact the owner needs at that moment (E-84). So the zone's two
documented connection states — ``serverState`` and ``clientState`` [D Structure
File v17 p. 39] — are also two **enum diagnostic sensors** on the zone's device,
fed by the same kind of subscription as the player and staying available while the
player is not.

The ids are ``<uuidAction>-server_state`` / ``<uuidAction>-client_state``, rows of
``storage-layout.md`` §3 "New ids" that B.5 pre-registered: no ``unique_ids.py``
edit here, and none of ``sensor.py`` either — B.5 pre-wires the
``media_diagnostics.SCHEMAS`` import line (prompts README §2).

The option list is **static and carries no option named** ``unknown``
(``media_player.md`` §2): ``-1`` is the documented *unknown* code and gets Home
Assistant's own unknown state (``None``), and a code outside the table leaves
the sensor ``None`` too — never a fallback label the code table does not name.
``-1`` is deliberately absent from the tables below; that absence, not a
filter, is the rule. The codes themselves are the **library's** reading
(integrator ruling 2026-11-18, sensor and player must agree): a missing value
keeps the sensor ``None``, while a value that is present goes through
``AudioZoneV2.availability`` — an unreadable client value therefore carries the
library's offline-most ``-2`` (*not reachable*, the very code the player greys
on) and a fractional code is truncated exactly as the player truncates it.

Why ``SCHEMAS`` is built on first access: ``sensor.py`` imports this module at
module level (the WP-B.5 pre-wire) while the description and entity classes the
rows need are B.11's, defined further down that same file — a module-level
``from .sensor import …`` here would read a half-built module. The PEP 562
``__getattr__`` at the foot of this file defers the build to the first read of
``SCHEMAS``, which is after ``sensor`` has finished (the same pattern
``energy.py`` documents).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, cast

from aioloxone.controls.media import AudioZoneV2
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, Platform

from . import unique_ids
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from aioloxone.structure import Control

    from .entity import RawValue
    from .sensor import LoxoneSensorDescription

#: The ``serverState`` table as translated state words [D Structure File v17 p. 39]:
#: -5 rebooting, -2 not reachable, 0 offline, 1 initialising, 2 online. ``-1`` — the
#: documented *unknown* — is absent on purpose (module docstring, ``media_player.md`` §2).
_SERVER_STATE_WORDS: Final[Mapping[int, str]] = {
    -5: "rebooting",
    -2: "not_reachable",
    0: "offline",
    1: "initialising",
    2: "online",
}

#: ``clientState`` is the same table plus the -4 *updating* waiting state [D p. 39].
_CLIENT_STATE_WORDS: Final[Mapping[int, str]] = {-4: "updating", **_SERVER_STATE_WORDS}

#: The static enum options of the two sensors, one row per word of their own table.
SERVER_STATE_OPTIONS: Final[tuple[str, ...]] = tuple(_SERVER_STATE_WORDS.values())
CLIENT_STATE_OPTIONS: Final[tuple[str, ...]] = tuple(_CLIENT_STATE_WORDS.values())


def server_state_word(control: AudioZoneV2, client: RawValue | None, server: RawValue | None) -> str | None:
    """Return the human word for a reported ``serverState``, or ``None`` (HA *unknown*).

    The code is the **library's**: a missing value is no information and keeps the
    reading unknown, while a value that is present goes through
    :meth:`AudioZoneV2.availability` — so the word on the sensor is the word of
    the very code the player's availability is built from, so a reported value
    gives both the same reading (integrator ruling 2026-11-18; the platform's own ``_code`` decoder,
    which rejected what the library truncates, is dropped with it). A code with
    no option word — the documented ``-1``, or one outside the table — is
    ``None``.
    """
    if server is None:
        return None
    return _SERVER_STATE_WORDS.get(control.availability(client, server).server_state)


def client_state_word(control: AudioZoneV2, client: RawValue | None, server: RawValue | None) -> str | None:
    """Return the human word for a reported ``clientState``, or ``None`` (HA *unknown*).

    The library's reading again: a present value that carries no number is its
    offline-most ``-2`` — *not reachable*, the same code the player greys on; a
    missing value keeps the sensor ``None`` (module docstring).
    """
    if client is None:
        return None
    return _CLIENT_STATE_WORDS.get(control.availability(client, server).client_state)


def _server_state_value(control: Control, values: Mapping[str, RawValue]) -> str | None:
    return server_state_word(cast("AudioZoneV2", control), values.get("clientState"), values.get("serverState"))


def _client_state_value(control: Control, values: Mapping[str, RawValue]) -> str | None:
    return client_state_word(cast("AudioZoneV2", control), values.get("clientState"), values.get("serverState"))


def _server_unique_id(control: Control) -> str:
    """``<uuidAction>-server_state`` (``storage-layout.md`` §3 "New ids", B.21 row)."""
    return unique_ids.new_id(control.uuid_action, "-server_state", AudioZoneV2.loxone_type)


def _client_unique_id(control: Control) -> str:
    """``<uuidAction>-client_state`` (``storage-layout.md`` §3 "New ids", B.21 row)."""
    return unique_ids.new_id(control.uuid_action, "-client_state", AudioZoneV2.loxone_type)


def _has(name: str) -> Callable[[Control], bool]:
    """Predicate: the row builds only for a control that advertises the state."""
    return lambda control: name in control.states


def _rows(description: type[LoxoneSensorDescription], entity: type) -> tuple[ControlSchema, ...]:
    """Build the two connection-state sensors, server first (``media_player.md`` §1-§2)."""
    return (
        ControlSchema(
            control_types=frozenset({AudioZoneV2.loxone_type}),
            platform=Platform.SENSOR,
            description=description(
                key="server_state",
                translation_key="server_state",
                state_keys=("serverState",),
                unique_id_fn=_server_unique_id,
                value_fn=_server_state_value,
                device_class=SensorDeviceClass.ENUM,
                options=list(SERVER_STATE_OPTIONS),
                entity_category=EntityCategory.DIAGNOSTIC,
            ),
            entity_cls=entity,
            predicate=_has("serverState"),
        ),
        ControlSchema(
            control_types=frozenset({AudioZoneV2.loxone_type}),
            platform=Platform.SENSOR,
            description=description(
                key="client_state",
                translation_key="client_state",
                state_keys=("clientState",),
                unique_id_fn=_client_unique_id,
                value_fn=_client_state_value,
                device_class=SensorDeviceClass.ENUM,
                options=list(CLIENT_STATE_OPTIONS),
                entity_category=EntityCategory.DIAGNOSTIC,
            ),
            entity_cls=entity,
            predicate=_has("clientState"),
        ),
    )


def __getattr__(name: str) -> tuple[ControlSchema, ...]:
    """Build :data:`SCHEMAS` on first read; see the module docstring for why it is deferred."""
    if name != "SCHEMAS":
        unknown = f"module {__name__!r} has no attribute {name!r}"
        raise AttributeError(unknown)
    from .sensor import LoxoneSensor, LoxoneSensorDescription  # noqa: PLC0415 - the cycle, documented above

    schemas = _rows(LoxoneSensorDescription, LoxoneSensor)
    globals()["SCHEMAS"] = schemas
    return schemas


#: The audio-zone diagnostic rows, built once on first read (:func:`__getattr__`).
SCHEMAS: tuple[ControlSchema, ...]
