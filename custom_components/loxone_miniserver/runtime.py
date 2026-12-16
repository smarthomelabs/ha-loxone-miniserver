"""Store runtime data and connection state for Miniserver entries."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from aioloxone import AuthFailureLedger
from homeassistant.config_entries import ConfigEntry
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.signal_type import SignalType

from .const import DOMAIN

if TYPE_CHECKING:
    from aioloxone import MiniserverClient, Structure
    from homeassistant.const import Platform
    from homeassistant.core import CALLBACK_TYPE, HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import LoxoneHealthCoordinator, MessageCenterSensorView  # feature: coordinator
    from .cover import LoxoneCover  # feature: cover
    from .dynamic import StructureWatch  # feature: dynamic
    from .platform_setup import EntryPlan


def _no_plan() -> EntryPlan:
    """Return an empty plan until the setup has planned the entry (the planner imports this module)."""
    # Import cycle: platform_setup -> entity -> runtime; the import stays local.
    from .platform_setup import EntryPlan  # noqa: PLC0415

    return EntryPlan()


@dataclass(slots=True, kw_only=True)
class LoxoneRuntime:
    """Hold the live session, structure, and entity plan for a loaded entry."""

    session: MiniserverClient
    structure: Structure
    hub_device_id: str
    serial: str
    connected: bool = False
    add_entities: dict[Platform, AddConfigEntryEntitiesCallback] = field(default_factory=dict)
    unsubs: list[CALLBACK_TYPE] = field(default_factory=list)
    plan: EntryPlan = field(default_factory=_no_plan)
    health: LoxoneHealthCoordinator | None = None  # feature: coordinator
    structure_watch: StructureWatch | None = None  # feature: dynamic
    message_center_sensors: dict[str, MessageCenterSensorView] = field(default_factory=dict)  # feature: coordinator
    covers: dict[str, LoxoneCover] = field(default_factory=dict)  # feature: cover


type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]


def signal_connection(entry_id: str) -> SignalType[bool]:
    """Return the entry's dispatcher signal for connection changes."""
    return SignalType(f"{DOMAIN}_connection_{entry_id}")


#: Keep the transient 401 ledger across setup retries and reloads until entry removal.
AUTH_FAILURES: HassKey[dict[str, AuthFailureLedger]] = HassKey(f"{DOMAIN}_auth_failures")


def auth_failure_ledger(hass: HomeAssistant, entry_id: str) -> AuthFailureLedger:
    """Get or create the entry's authentication failure ledger."""
    return hass.data.setdefault(AUTH_FAILURES, {}).setdefault(entry_id, AuthFailureLedger())


def drop_auth_failure_ledger(hass: HomeAssistant, entry_id: str) -> None:
    """Forget the authentication failure ledger for a removed entry."""
    hass.data.get(AUTH_FAILURES, {}).pop(entry_id, None)
