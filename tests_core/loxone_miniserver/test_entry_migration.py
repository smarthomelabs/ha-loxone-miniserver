"""Test config entry migration through Home Assistant."""

from unittest.mock import patch

from aioloxone.testing import FakeClient
from homeassistant.components.loxone_miniserver.config_flow import LoxoneConfigFlow
from homeassistant.components.loxone_miniserver.const import CONF_SHOW_NFC_USER_NAMES, DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant.common import MockConfigEntry

from .conftest import MINISERVER_SERIAL, SessionSeam, setup_entry, synthetic_entry


async def test_migrate_refuses_an_unknown_version_with_a_translated_reason(hass: HomeAssistant) -> None:
    """Expose the translated migration error on the config entry."""
    entry = MockConfigEntry(domain=DOMAIN, data={}, version=2, minor_version=0)

    # Let Home Assistant accept the major version and call the migration hook.
    with patch.object(LoxoneConfigFlow, "VERSION", entry.version):
        assert not await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert entry.error_reason_translation_key == "unknown_entry_version"
    assert entry.error_reason_translation_placeholders == {"version": "2"}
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
    assert (entry.version, entry.minor_version) == (1, 2)
    assert entry.options[CONF_SHOW_NFC_USER_NAMES] is True
