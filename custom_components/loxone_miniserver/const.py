"""Constants for the Loxone Miniserver integration.

Append-only for later work packages (WP-B.1 deliverable): add here, never
rename what is already set.
"""

from __future__ import annotations

from typing import Final

from homeassistant import const as ha_const

DOMAIN = "loxone_miniserver"

#: The legacy custom integration this project takes over from (upstream
#: PyLoxone and its fork); WP-B.3 and the takeover packages key on it.
LEGACY_DOMAIN = "loxone"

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
