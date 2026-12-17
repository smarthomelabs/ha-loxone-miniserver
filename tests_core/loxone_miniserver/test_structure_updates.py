"""Test session structure updates for platforms that read the runtime structure."""

from aioloxone.testing import FakeClient
from homeassistant.core import HomeAssistant

from .conftest import MINISERVER_SERIAL, SessionSeam, setup_entry, synthetic_entry, wait_until


async def test_a_changed_structure_is_adopted_without_a_reload(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Update the runtime structure from the session event without reloading."""
    client = FakeClient(serial=MINISERVER_SERIAL)
    fake_session.add(client)
    entry = synthetic_entry()
    await setup_entry(hass, entry)
    stamp = "2026-02-02 00:00:00"

    client.set_last_modified(stamp)

    await wait_until(lambda: entry.runtime_data.structure.last_modified == stamp)
