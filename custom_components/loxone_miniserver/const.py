"""Constants for the Loxone Miniserver integration.

Append-only for later work packages (WP-B.1 deliverable): add here, never
rename what is already set.
"""

from __future__ import annotations

from typing import Final

from homeassistant import const as ha_const

DOMAIN = "loxone_miniserver"

#: The legacy custom integration this project takes over from (upstream
#: PyLoxone and its fork). The name itself is spelled in exactly one place —
#: ``takeover/legacy.py:LEGACY_DOMAIN`` (WP-C.1) — which everything else
#: imports; there is deliberately no re-export here.

MANUFACTURER = "Loxone"

# --- entry.data keys (WP-B.3) ------------------------------------------------------------
# Every key of a config entry's ``data`` is named here and nowhere else, so no
# module reads a bare string key. The connection keys are Home Assistant's own
# spellings (``storage-layout.md`` §1 lists the same words for the legacy v5
# entry); the token keys are the library's ``TokenData.to_mapping()`` keys
# (aioloxone ``docs/contract.md`` §TokenData), written back on every
# ``TokenChanged`` and never typed by a user.

#: Host name or IP of the Miniserver.
CONF_HOST: Final = ha_const.CONF_HOST
#: TCP port of the Miniserver's HTTP or HTTPS endpoint.
CONF_PORT: Final = ha_const.CONF_PORT
#: The Miniserver user the integration logs in as.
CONF_USERNAME: Final = ha_const.CONF_USERNAME
#: That user's password (Home Assistant stores entry data in plain text).
CONF_PASSWORD: Final = ha_const.CONF_PASSWORD
#: Whether the entry talks HTTPS/WSS to the Miniserver (WP-B.4's TLS choice).
CONF_SSL: Final = ha_const.CONF_SSL
#: Whether the HTTPS certificate is validated; only meaningful with ``CONF_SSL``,
#: and absent from ``data`` while TLS is off (WP-B.4's conditional field).
CONF_VERIFY_SSL: Final = ha_const.CONF_VERIFY_SSL

#: Defaults for the two TLS keys when an entry does not carry them.
DEFAULT_SSL: Final = False
DEFAULT_VERIFY_SSL: Final = True

#: The token-store keys of ``TokenData.to_mapping()`` (contract §TokenData). The
#: setup reads them back with ``TokenData.from_mapping``; the four always present
#: are listed first, the two the library omits while unknown after them.
CONF_TOKEN: Final = "token"  # noqa: S105 - a key name, not a secret
CONF_TOKEN_VALID_UNTIL: Final = "valid_until"  # noqa: S105 - a key name, not a secret
CONF_TOKEN_HASH_ALG: Final = "hash_alg"  # noqa: S105 - a key name, not a secret
CONF_TOKEN_UNSECURE_PASSWORD: Final = "unsecure_password"  # noqa: S105 - a key name, not a secret
CONF_TOKEN_RIGHTS: Final = "token_rights"  # noqa: S105 - a key name, not a secret
CONF_CLIENT_UUID: Final = "client_uuid"

#: Every integration-owned key a token refresh writes (``storage-layout.md`` §1:
#: a write that touches only these is a refresh, not a configuration change).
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

#: The config entry's major and minor version (the flow's ``VERSION`` and
#: ``MINOR_VERSION``). Major 1 has only minor steps; ``entry.async_migrate_entry``
#: refuses a higher major version with a translated error.
CONFIG_ENTRY_VERSION: Final = 1
CONFIG_ENTRY_MINOR_VERSION: Final = 1

# --- config flow and options (WP-B.4) ------------------------------------------------------
# B.4 creates every option key and every options-flow step up front
# (``storage-layout.md`` §1 "Options a takeover carries over", ownership K-43/K-53);
# later packages read their key and never add one here.

#: The Miniserver's plain HTTP port when the user names none.
DEFAULT_PORT: Final = 80

#: One light per lighting-controller circuit (read by WP-B.6, ``light.md`` §1);
#: carried over by a takeover; a missing key means off.
CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: Final = "generate_lightcontroller_subcontrols"
DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: Final = False
#: Scene entities for lighting moods (read by WP-B.7, ``scene.md`` §1); carried over.
CONF_GENERATE_SCENES: Final = "generate_scenes"
DEFAULT_GENERATE_SCENES: Final = True
#: What a secured alarm asks for (read by WP-B.20); carried over; default per D14.
CONF_ALARM_CODE_FORMAT: Final = "alarm_code_format"
ALARM_CODE_FORMAT_TEXT: Final = "text"
ALARM_CODE_FORMAT_NUMBER: Final = "number"
ALARM_CODE_FORMATS: Final = (ALARM_CODE_FORMAT_TEXT, ALARM_CODE_FORMAT_NUMBER)
DEFAULT_ALARM_CODE_FORMAT: Final = ALARM_CODE_FORMAT_TEXT
#: The room-controller operating mode an HVAC ``auto`` write sends (read by WP-B.9,
#: ``climate.md`` §1.1): one of the three automatic codes 0, 1, 2 [D p. 73-74].
CONF_CLIMATE_AUTO_MODE: Final = "climate_auto_mode"
CLIMATE_AUTO_MODES: Final = (0, 1, 2)
DEFAULT_CLIMATE_AUTO_MODE: Final = 0
#: Seconds of the ventilation ``setTimer`` speed override (read by WP-B.10,
#: ``fan.md`` §2; 3600 is the interval ``F#3`` observed).
CONF_FAN_OVERRIDE_DURATION: Final = "fan_override_duration"
DEFAULT_FAN_OVERRIDE_DURATION: Final = 3600
#: The ventilation override's bounds in seconds: one minute to one day. A policy
#: choice, not a Loxone limit (``fan.md`` §2: ``setTimer`` takes any duration);
#: the options form enforces them and the fan clamps a stored value into them.
FAN_OVERRIDE_MIN: Final = 60
FAN_OVERRIDE_MAX: Final = 86_400
#: The ``areas`` options step: create a Home Assistant area for a Loxone room
#: that has none (``foundation.md`` §1.4, ``services-and-events.md`` §1).
CONF_CREATE_AREAS: Final = "create_areas"
DEFAULT_CREATE_AREAS: Final = True
#: Declared here, rendered by WP-B.26's own step, never by WP-B.4: the
#: selective-import exclusions (D18; default: nothing excluded). The custom
#: build's ``legacy_compat`` option lives with the takeover (``compat/takeover``).
CONF_EXCLUDED: Final = "excluded"

# --- entity registry constants (WP-B.5) --------------------------------------------------
# B.4's option keys are above; B.5 owns only what follows
# (README §2: ``const.py`` is split between the two packages, append-only).

#: Every platform an entry forwards (README §2). Audit M9 removed ``lock``,
#: ``valve`` and ``image``: their schema tables were and are empty, the modules
#: built nothing, and forwarding a platform that can never build an entity only
#: costs a setup slot and a docs row. When a work package grows real rows
#: (``lock.md``), the platform is added back with them.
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

#: The feature modules that join the entry's steps (``features.py``, WP-P.21r), in
#: the order they run inside one step: each name is a module of this package with a
#: feature's whole registration. The tuple itself rides ``features.py``, its only
#: reader, scheduled with row 8 of the export map (review P.23a M2).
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

#: The Loxone state name every lockable control carries its lock in (``foundation.md`` §5,
#: [D] Structure File v17 "locking of controls"); every entity subscribes to it.
STATE_LOCKED: Final = "jLocked"

#: The shared attributes of ``foundation.md`` §8 — those eight, no less, on every entity.
ATTR_UUID: Final = "uuid"
ATTR_DEVICE_TYPE: Final = "device_type"
ATTR_STATE_UUID: Final = "state_uuid"
ATTR_ROOM: Final = "room"
ATTR_CATEGORY: Final = "category"
ATTR_LOCKED: Final = "locked"
ATTR_LOCKED_BY: Final = "locked_by"
ATTR_LOCK_REASON: Final = "lock_reason"

#: The refinement ``foundation.md`` §9 freezes beside the digital family's legacy
#: ``digital_sensor`` label: the real control type or sub-kind. A takeover filter
#: reads it, so it is naming material like ``device_type`` and stays out of the
#: recorder (§8) while it stays on the state.
ATTR_DEVICE_TYPE_SUB: Final = "device_type_sub"
