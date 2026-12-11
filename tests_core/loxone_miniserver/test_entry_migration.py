"""The entry-version migration hook (``async_migrate_entry``).

Home Assistant 2026.11 refuses an entry whose major version is above the
flow's ``VERSION`` before it calls the hook
(``test_newer_major_version_is_a_migration_error`` in ``test_init.py``);
these tests call the hook itself, so it ships with the row that documents
it (export-map row 24, WP-P.23b M2#14).
"""

from __future__ import annotations

import homeassistant.components.loxone_miniserver as integration
import pytest
from aioloxone.testing import FakeClient
from homeassistant.components.loxone_miniserver.const import DOMAIN
from homeassistant.components.loxone_miniserver.exceptions import UnknownEntryVersionError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant.common import MockConfigEntry

from .conftest import MINISERVER_SERIAL, SessionSeam, setup_entry, synthetic_entry


async def test_migrate_refuses_an_unknown_version_with_a_translated_reason(hass: HomeAssistant) -> None:
    """``async_migrate_entry`` raises the translated ``unknown_entry_version`` for a newer major version.

    Home Assistant 2026.11 refuses such an entry before it calls the hook
    (test in ``test_init.py``), so the hook is called directly here: the rule
    stays true for any caller, and its text exists.
    """
    entry = MockConfigEntry(domain=DOMAIN, data={}, version=2, minor_version=1)

    with pytest.raises(UnknownEntryVersionError) as raised:
        await integration.async_migrate_entry(hass, entry)

    assert raised.value.translation_key == "unknown_entry_version"
    assert raised.value.translation_placeholders == {"version": "2"}
    translations = await async_get_translations(hass, "en", "exceptions", [DOMAIN])
    assert "{version}" in translations[f"component.{DOMAIN}.exceptions.unknown_entry_version.message"]


async def test_older_minor_version_is_migrated_and_loads(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """VERSION 1 has only minor steps: a 1.0 entry is lifted to the current minor and set up."""
    fake_session.add(FakeClient(serial=MINISERVER_SERIAL))
    entry = synthetic_entry(version=1, minor_version=0)

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (1, 1)
