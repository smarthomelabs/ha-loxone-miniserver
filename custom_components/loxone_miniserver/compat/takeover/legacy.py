"""Read and classify stored legacy ``loxone`` config entries (WP-C.1).

A takeover must recognise what is already on an owner's disk before it touches
any registry. Entries of the legacy domain load without their integration code
("Stored entries load without their integration; state ``NOT_LOADED``" [D] -
R8 §2.1, ``core:homeassistant/config_entries.py:2455-2531``), so everything
known about an old install is what ``.storage`` holds. This module reads that
data — nothing else: it never loads the old integration, never contacts a
Miniserver and never copies the legacy session token.

The stored shapes implemented here are the ones ``docs/spec/entities/
storage-layout.md`` §1 describes (the only spec file that documents another
integration's data, and only because a takeover has to reproduce these strings
byte for byte); the classification table is R8 §2.3 "Detect and classify".
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, fields
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from custom_components.loxone_miniserver.compat.takeover import TAKEOVER_DATA_KEY
from custom_components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_LEGACY_COMPAT,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
)
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

if TYPE_CHECKING:
    from collections.abc import Mapping

    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.config_entries import ConfigEntry, ConfigEntryDisabler, ConfigEntryState
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

#: The legacy domain. The **only** place its name is spelled as a string in
#: this integration (WP-C.1); every other module, C.2-C.9 and the tests
#: included, imports this constant, and there is no re-export from ``const.py``.
LEGACY_DOMAIN = "loxone"

#: The entry version of the stamped v5 shape and the last version the older
#: distribution reaches (``storage-layout.md`` §1: the migration chain 1 to 5;
#: "The older distribution of the legacy integration stops at version 4").
LEGACY_VERSION_FIVE = 5
LEGACY_VERSION_FOUR = 4

#: The integration-owned token keys of a version-5 entry's ``data``
#: (``storage-layout.md`` §1). They are never read into :class:`LegacyEntry`:
#: a takeover creates its own session and gets its own token (R8 §2.3, R8 §7.2
#: R5), and copying a token would duplicate a credential between integrations.
#: Written as constants so tests can seed them without naming a secret value.
LEGACY_TOKEN_KEYS: frozenset[str] = frozenset({"token", "hash_alg", "valid_until", "unsecure_password"})

#: The option keys only the smartmacherei distribution writes [X] (R8 §2.3,
#: smartmacherei 1.8.4). Their presence on a version-4 entry marks it; the
#: markers themselves await a volunteer's redacted ``.storage`` in ``LC-C.1-1``.
_SMARTMACHEREI_OPTION_KEYS: frozenset[str] = frozenset({"udp_port", "auto_configure_udp"})

#: The unique-id suffixes of the two smartmacherei connection sensors [X]
#: (R8 §2.3). Like the option keys above, pending ``LC-C.1-1``.
_SMARTMACHEREI_UNIQUE_ID_SUFFIXES: tuple[str, ...] = ("-udp_status", "-ha_connected")

#: The legacy port default (``storage-layout.md`` §1: "TCP port, integer,
#: default 8080"). A stored entry missing the key reads as this.
DEFAULT_LEGACY_PORT = 8080

#: The legacy model label of the hub device (``storage-layout.md`` §2: the
#: Miniserver itself carries legacy model ``Miniserver``). It is what tells the
#: hub apart from a control device when an entry has no stamped serial to look
#: the hub identifier up with.
LEGACY_HUB_MODEL = "Miniserver"


class Variant(StrEnum):
    """Which distribution and entry version wrote the stored entry (R8 §2.3)."""

    UPSTREAM_V1_V3 = "upstream_v1_v3"
    UPSTREAM_V4 = "upstream_v4"
    LEGACY_V5 = "legacy_v5"
    SMARTMACHEREI = "smartmacherei"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class LegacyEntry:
    """What a takeover may copy from one stored legacy entry (R8 §2.3).

    Credentials only, plus what the flow needs to present and match the entry.
    The token keys are not fields and never become fields (:data:`LEGACY_TOKEN_KEYS`);
    the password is redacted in :meth:`__repr__` so an entry never lands in a log.
    """

    entry_id: str
    title: str
    variant: Variant
    host: str
    port: int
    username: str
    password: str
    verify_ssl: bool
    serial: str | None
    disabled_by: ConfigEntryDisabler | None
    state: ConfigEntryState

    def __repr__(self) -> str:
        """Return the entry with the password replaced by ``**redacted**``."""
        parts = []
        for field in fields(self):
            value = getattr(self, field.name)
            parts.append(f"{field.name}={'**redacted**' if field.name == 'password' else value!r}")
        return f"{type(self).__name__}({', '.join(parts)})"


def _is_marker_entity(entity: er.RegistryEntry) -> bool:
    """Return whether *entity* is one of smartmacherei's connection sensors [X] (R8 §2.3)."""
    return (
        entity.platform == LEGACY_DOMAIN
        and bool(entity.unique_id)
        and entity.unique_id.endswith(_SMARTMACHEREI_UNIQUE_ID_SUFFIXES)
    )


def _is_smartmacherei(entry: ConfigEntry[Any], ent_reg: er.EntityRegistry) -> bool:
    """Return whether the smartmacherei distribution wrote *entry* [X] (R8 §2.3).

    Recognised by its option keys **or** by registry entities of this entry whose
    unique id ends in ``-udp_status`` / ``-ha_connected``; entities registered by
    another platform do not count (the takeover only ever moves ``loxone`` ones).
    """
    if _SMARTMACHEREI_OPTION_KEYS & entry.options.keys():
        return True
    return any(_is_marker_entity(entity) for entity in er.async_entries_for_config_entry(ent_reg, entry.entry_id))


def classify(
    entry: ConfigEntry[Any],
    ent_reg: er.EntityRegistry,
    dev_reg: dr.DeviceRegistry,  # noqa: ARG001 - part of the signature C.2 calls with
) -> Variant:
    """Classify the distribution and entry version behind a stored legacy entry.

    Follows the R8 §2.3 table: ``version == 5`` is the stamped v5 shape;
    ``version < 4`` is upstream v1 to v3; ``version == 4`` with ``data == {}``
    is upstream v4 "unless smartmacherei markers are present" — the markers win
    over the v4 read because copying a v4 entry's credentials would seed a UDP
    install the takeover refuses. A v4 entry that carries ``data`` does not
    match any stored shape in ``storage-layout.md`` §1 and is classified v4
    anyway: its version is upstream's, and C.2 reads credentials from
    ``options`` for everything below v5. Any other version is :attr:`Variant.UNKNOWN`.

    *dev_reg* is part of the signature the takeover chain (C.2) calls with;
    classification itself needs only the entity registry.
    """
    if entry.version == LEGACY_VERSION_FIVE:
        return Variant.LEGACY_V5
    if entry.version < LEGACY_VERSION_FOUR:
        return Variant.UPSTREAM_V1_V3
    if entry.version > LEGACY_VERSION_FIVE:
        return Variant.UNKNOWN
    if _is_smartmacherei(entry, ent_reg):
        return Variant.SMARTMACHEREI
    return Variant.UPSTREAM_V4


def refusal_reason(variant: Variant) -> str | None:
    """Return the translation key the flow aborts with for *variant*, if any.

    smartmacherei is refused in 1.0 with a clear message (R8 §2.3, R8 §7.2 R6);
    its devices are keyed by hardware, not control uuids. Best-effort support
    is out of scope (1.1). An entry version above 5 is refused too (owner
    call, review round 1): nothing is taken over from a storage shape nobody
    has read — a future v6 may not keep credentials where v5 does, and C.3
    must not receive ``variant: "unknown"``. Every known variant proceeds.
    """
    if variant is Variant.SMARTMACHEREI:
        return "smartmacherei_not_supported"
    if variant is Variant.UNKNOWN:
        return "unknown_variant_not_supported"
    return None


def _port(value: object) -> int:
    """Return a stored port as an integer; raise ``TypeError``/``ValueError`` for anything else.

    An ``int`` or a string of digits is a port; ``None``, a list, a ``bool``
    (``True`` would read as port 1) and a float (``8080.9`` would truncate) are
    refused rather than guessed.
    """
    if isinstance(value, bool) or not isinstance(value, int | str):
        msg = "port is not an integer"
        raise TypeError(msg)
    return int(value)


def _credentials(source: Mapping[str, Any]) -> tuple[str, int, str, str, bool]:
    """Read host, port, username, password and verify_ssl out of *source*.

    ``storage-layout.md`` §1: the port is an integer defaulting to 8080, and
    ``verify_ssl`` validates the certificate by default ("default on"). A
    missing host or credential reads as the empty string — the v4/v5 split is
    decided by the caller, which passes the mapping its variant stores them in.
    A port that is not an integer raises: refusing to guess is safer than
    connecting somewhere unintended later; :func:`read_legacy_entries` turns
    that raise into a skip of this one entry.
    """
    return (
        str(source.get(CONF_HOST, "")),
        _port(source.get(CONF_PORT, DEFAULT_LEGACY_PORT)),
        str(source.get(CONF_USERNAME, "")),
        str(source.get(CONF_PASSWORD, "")),
        bool(source.get(CONF_VERIFY_SSL, True)),
    )


def _legacy_identifier(device: dr.DeviceEntry) -> str | None:
    """Return the value of *device*'s legacy-domain identifier, or ``None``."""
    return next((value for domain, value in device.identifiers if domain == LEGACY_DOMAIN), None)


def _serial_from_device(entry: ConfigEntry[Any], dev_reg: dr.DeviceRegistry) -> str | None:
    """Return the serial the entry's hub device identifier holds, or ``None``.

    The hub's legacy-domain identifier value **is** the serial and the hub is
    the one device with legacy model ``Miniserver`` (``storage-layout.md`` §2).
    This runs only when the entry has no stamped serial: a stamped v5 entry
    already carries the same value as its unique id
    (``storage-layout.md`` §1), so a ``(loxone, entry.unique_id)`` identifier
    lookup via ``async_get_device_by_identifier(identifier, config_entry_id)``
    would never change the answer; the deprecated ``async_get_device()`` is not
    used at all (it reports an error since 2026.11, R8 §2.1,
    ``core:homeassistant/helpers/device_registry.py:2206-2214, 2237``).
    Without a stamped serial only the hub qualifies: a control device's legacy
    identifier is a ``uuidAction``, and returning one as a serial would be a guess.
    """
    return next(
        (
            serial
            for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
            if device.model == LEGACY_HUB_MODEL and (serial := _legacy_identifier(device)) is not None
        ),
        None,
    )


def read_legacy_entries(hass: HomeAssistant) -> list[LegacyEntry]:
    """Read every stored legacy ``loxone`` entry, without loading the old code.

    ``hass.config_entries.async_entries(LEGACY_DOMAIN)`` returns the entries
    even when their integration is gone (R8 §2.1). Credentials come from
    ``data`` for the stamped v5 shape and from ``options`` for everything up to
    v4 (``storage-layout.md`` §1); the serial is the entry's unique id when
    stamped, else the ``(loxone, <serial>)`` identifier of the hub device (the
    one device with legacy model ``Miniserver``, §2), else ``None`` — C.2
    reads it on connect at ``takeover_confirm``
    (R8 §2.3). Token keys are never read (:data:`LEGACY_TOKEN_KEYS`).

    One unreadable entry (a stored port that is not an integer) is skipped
    with a warning naming the entry by id only — no credentials — and the
    remaining entries are still read, so one broken install cannot hide a
    healthy one from the takeover menu.
    """
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    entries: list[LegacyEntry] = []
    for entry in hass.config_entries.async_entries(LEGACY_DOMAIN):
        variant = classify(entry, ent_reg, dev_reg)
        source = entry.data if variant is Variant.LEGACY_V5 else entry.options
        try:
            host, port, username, password, verify_ssl = _credentials(source)
        except (TypeError, ValueError) as err:  # a malformed stored value, never guessed
            _LOGGER.warning(
                "Skipping legacy entry %s: its stored connection data is unreadable (%s)",
                entry.entry_id,
                err,
            )
            continue
        serial = entry.unique_id or _serial_from_device(entry, dev_reg)
        entries.append(
            LegacyEntry(
                entry_id=entry.entry_id,
                title=entry.title,
                variant=variant,
                host=host,
                port=port,
                username=username,
                password=password,
                verify_ssl=verify_ssl,
                serial=serial,
                disabled_by=entry.disabled_by,
                state=entry.state,
            )
        )
    return entries


def legacy_compat_enabled(entry: LoxoneConfigEntry) -> bool:
    """Whether this entry keeps the taken-over compatibility on (D11: default on, taken-over only).

    The one predicate behind two consumers: the ``loxone.*`` shims (their
    ``_legacy_compat_enabled`` is this) and the five static §8 attributes an
    entity keeps on its state (:mod:`..entity`, owner decision D-4). A fresh
    entry never has compat on: the options flow hides the switch unless the
    entry carries takeover data, and an entry without that data gets neither
    shims nor legacy attributes even if a stray stored option names the key.
    """
    record = entry.data.get(TAKEOVER_DATA_KEY)
    if not isinstance(record, dict):
        return False
    return bool(entry.options.get(CONF_LEGACY_COMPAT, True))
