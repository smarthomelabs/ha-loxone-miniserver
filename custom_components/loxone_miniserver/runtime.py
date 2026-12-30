"""Store runtime data and connection state for Miniserver entries."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from aioloxone import AuthFailureLedger
from homeassistant.config_entries import ConfigEntry
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.signal_type import SignalType

from .const import CONF_SHOW_NFC_USER_NAMES, DEFAULT_SHOW_NFC_USER_NAMES, DOMAIN

if TYPE_CHECKING:
    from aioloxone import MiniserverClient, Structure, WeatherEvent
    from homeassistant.const import Platform
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import LoxoneHealthCoordinator, MessageCenterSensorView  # feature: coordinator
    from .cover import LoxoneCover  # feature: cover
    from .dynamic import StructureWatch  # feature: dynamic
    from .platform_setup import EntryPlan


@dataclass(slots=True, kw_only=True)
class LoxoneRuntime:
    """Hold the live session and entity plan for a loaded entry."""

    session: MiniserverClient
    structure: Structure
    hub_device_id: str
    serial: str
    plan: EntryPlan
    connected: bool = False
    add_entities: dict[Platform, AddConfigEntryEntitiesCallback] = field(default_factory=dict)
    health: LoxoneHealthCoordinator | None = None  # feature: coordinator
    structure_watch: StructureWatch | None = None  # feature: dynamic
    message_center_sensors: dict[str, MessageCenterSensorView] = field(default_factory=dict)  # feature: coordinator
    covers: dict[str, LoxoneCover] = field(default_factory=dict)  # feature: cover
    #: The latest table on the structure's weather streams on the current connection, for a weather
    #: platform set up after it arrived; ``None`` again once the connection goes.
    weather_table: WeatherEvent | None = None


type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]


def show_nfc_user_names(entry: LoxoneConfigEntry) -> bool:
    """Expose reader names only for entries that explicitly enable them."""
    return entry.options.get(CONF_SHOW_NFC_USER_NAMES, DEFAULT_SHOW_NFC_USER_NAMES) is True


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
