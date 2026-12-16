"""Define constants for the Loxone Miniserver integration."""

from __future__ import annotations

from typing import Final

from homeassistant import const as ha_const

DOMAIN = "loxone_miniserver"


MANUFACTURER = "Loxone"


CONF_HOST: Final = ha_const.CONF_HOST
CONF_PORT: Final = ha_const.CONF_PORT
CONF_USERNAME: Final = ha_const.CONF_USERNAME
CONF_PASSWORD: Final = ha_const.CONF_PASSWORD
CONF_SSL: Final = ha_const.CONF_SSL
#: Certificate verification is stored only for TLS connections.
CONF_VERIFY_SSL: Final = ha_const.CONF_VERIFY_SSL

DEFAULT_SSL: Final = False
DEFAULT_VERIFY_SSL: Final = True

#: These keys match the library's token serialization format.
CONF_TOKEN: Final = "token"  # noqa: S105 - a key name, not a secret
CONF_TOKEN_VALID_UNTIL: Final = "valid_until"  # noqa: S105 - a key name, not a secret
CONF_TOKEN_HASH_ALG: Final = "hash_alg"  # noqa: S105 - a key name, not a secret
CONF_TOKEN_UNSECURE_PASSWORD: Final = "unsecure_password"  # noqa: S105 - a key name, not a secret
CONF_TOKEN_RIGHTS: Final = "token_rights"  # noqa: S105 - a key name, not a secret
CONF_CLIENT_UUID: Final = "client_uuid"

#: A token refresh updates only these entry fields.
TOKEN_DATA_KEYS: Final = frozenset(
    {
        CONF_TOKEN,
        CONF_TOKEN_VALID_UNTIL,
        CONF_TOKEN_HASH_ALG,
        CONF_TOKEN_UNSECURE_PASSWORD,
        CONF_TOKEN_RIGHTS,
        CONF_CLIENT_UUID,
    }
)

CONFIG_ENTRY_VERSION: Final = 1
CONFIG_ENTRY_MINOR_VERSION: Final = 1


DEFAULT_PORT: Final = 80

#: Create one light per lighting-controller circuit when enabled.
CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: Final = "generate_lightcontroller_subcontrols"
DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: Final = False
#: Create scene entities for lighting-controller moods when enabled.
CONF_GENERATE_SCENES: Final = "generate_scenes"
DEFAULT_GENERATE_SCENES: Final = True
CONF_ALARM_CODE_FORMAT: Final = "alarm_code_format"
ALARM_CODE_FORMAT_TEXT: Final = "text"
ALARM_CODE_FORMAT_NUMBER: Final = "number"
ALARM_CODE_FORMATS: Final = (ALARM_CODE_FORMAT_TEXT, ALARM_CODE_FORMAT_NUMBER)
DEFAULT_ALARM_CODE_FORMAT: Final = ALARM_CODE_FORMAT_TEXT
#: Automatic operating mode sent to a room controller.
CONF_CLIMATE_AUTO_MODE: Final = "climate_auto_mode"
CLIMATE_AUTO_MODES: Final = (0, 1, 2)
DEFAULT_CLIMATE_AUTO_MODE: Final = 0
#: Duration in seconds of a ventilation speed override.
CONF_FAN_OVERRIDE_DURATION: Final = "fan_override_duration"
DEFAULT_FAN_OVERRIDE_DURATION: Final = 3600
#: The options form enforces these bounds and the fan clamps stored values to them.
FAN_OVERRIDE_MIN: Final = 60
FAN_OVERRIDE_MAX: Final = 86_400
CONF_CREATE_AREAS: Final = "create_areas"
DEFAULT_CREATE_AREAS: Final = True
CONF_EXCLUDED: Final = "excluded"

PLATFORMS: Final[tuple[ha_const.Platform, ...]] = (
    ha_const.Platform.ALARM_CONTROL_PANEL,
    ha_const.Platform.BINARY_SENSOR,
    ha_const.Platform.BUTTON,
    ha_const.Platform.CAMERA,
    ha_const.Platform.CLIMATE,
    ha_const.Platform.COVER,
    ha_const.Platform.EVENT,
    ha_const.Platform.FAN,
    ha_const.Platform.LIGHT,
    ha_const.Platform.MEDIA_PLAYER,
    ha_const.Platform.NUMBER,
    ha_const.Platform.SCENE,
    ha_const.Platform.SELECT,
    ha_const.Platform.SENSOR,
    ha_const.Platform.SWITCH,
    ha_const.Platform.TEXT,
    ha_const.Platform.WEATHER,
)

#: Run feature hooks in this order within each entry setup phase.
FEATURES: Final[tuple[str, ...]] = (
    "structure_cache",
    "issues",
    "selective",
    "dynamic",
    "value_links",
    "unsupported",
    "coordinator",
    "services",
    "stale",
    "options_flow",
    "subentry_flow",
)

#: State stream name for a control's lock.
STATE_LOCKED: Final = "jLocked"

ATTR_UUID: Final = "uuid"
ATTR_DEVICE_TYPE: Final = "device_type"
ATTR_STATE_UUID: Final = "state_uuid"
ATTR_ROOM: Final = "room"
ATTR_CATEGORY: Final = "category"
ATTR_LOCKED: Final = "locked"
ATTR_LOCKED_BY: Final = "locked_by"
ATTR_LOCK_REASON: Final = "lock_reason"

#: Record the control subtype for controls that share the same device type.
ATTR_DEVICE_TYPE_SUB: Final = "device_type_sub"
