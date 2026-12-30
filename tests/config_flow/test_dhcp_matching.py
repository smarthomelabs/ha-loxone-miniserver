"""DHCP address changes through the inputs of Home Assistant's own matching (D-2, P.15; audit P.2 M-3).

``tests/config_flow/test_dhcp.py`` starts the discovery flow by hand, so it
never sees the manifest matchers or the device registry. Core's DHCP watcher
(``homeassistant.components.dhcp.WatcherBase.async_process_client``) forwards an
advertisement to this domain when either

1. a matcher core's loader builds from ``manifest.json`` (``async_get_dhcp``)
   matches the MAC's OUI, or
2. the loader lists ``registered_devices`` for the domain **and**
   ``DeviceRegistry.async_get_devices(connections={("mac", format_mac(mac))})``
   finds a device of one of the domain's entries.

**Limit, stated on purpose.** The watcher itself cannot be imported in this
test environment: the ``dhcp`` component imports ``aiodhcpwatcher``,
``aiodiscover`` and ``cached-ipaddress``, none of which is a dev dependency
here, and adding one is an owner decision (``pyproject.toml``/``uv.lock`` are
protected). So these tests run the two real inputs of that decision — core's
loader on the real manifest and core's registry lookup on the hub device a real
entry setup registers — and then the flow core would start. What is not run is
the watcher's own ten-line ``if`` that joins them.

The Miniserver's MAC (= its serial) is deliberately **outside** ``504F94*``, so
path 1 cannot match and only path 2 can carry the advertisement to the entry.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.config_entries import SOURCE_DHCP, ConfigEntryState
from homeassistant.const import CONF_HOST, Platform
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, format_mac
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.loader import async_get_dhcp
from tests.probe import probe_reply

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant
    from tests.conftest import EntryFactory, SetupIntegration

#: A Miniserver serial outside the ``504F94`` OUI (synthetic), in the spelling core's watcher hands on.
FOREIGN_MAC: Final = "ac87a8112233"

#: RFC 5737 documentation address: where the Miniserver moved to.
NEW_ADDRESS: Final = "192.0.2.20"


async def _core_routes_to_domain(hass: HomeAssistant, mac: str) -> bool:
    """Whether core's two inputs send an advertisement of *mac* to this domain (module docstring).

    Path 1 (the OUI matcher) is checked too, so the result is ``False`` only
    when neither path holds — exactly when the watcher starts no flow.
    """
    matchers = [matcher for matcher in await async_get_dhcp(hass) if matcher["domain"] == DOMAIN]
    oui = mac.upper()[:6]
    by_oui = any(str(matcher.get("macaddress", "")).startswith(oui) for matcher in matchers)
    if by_oui:
        return True
    if not any("registered_devices" in matcher for matcher in matchers):
        return False
    devices = dr.async_get(hass).async_get_devices(connections={(CONNECTION_NETWORK_MAC, format_mac(mac))})
    for device in devices:
        entry = hass.config_entries.async_get_entry(device.config_entry_id) if device.config_entry_id else None
        if entry is not None and entry.domain == DOMAIN:
            return True
    return False


async def _advertise(hass: HomeAssistant, mac: str) -> dict[str, Any] | None:
    """Start the DHCP flow the way core's watcher does, but only when core's inputs route *mac* here."""
    if not await _core_routes_to_domain(hass, mac):
        return None
    info = DhcpServiceInfo(ip=NEW_ADDRESS, hostname="loxone-test", macaddress=mac)
    return dict(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=info))


async def _set_up_foreign(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> Any:
    """Set a Miniserver with a serial outside the OUI up for real, then unload it (the hub device stays).

    Not loaded while the address changes, so the host update does not reload
    onto an address the test cannot reach.
    """
    loxone_harness.fake.config.serial = FOREIGN_MAC.upper()
    entry = loxone_entry_factory(loxone_harness)
    assert entry.unique_id == FOREIGN_MAC.upper()
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    return entry


async def test_a_registered_miniserver_outside_the_prefix_is_routed_and_followed(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A set-up Miniserver outside the OUI moves address: core's inputs route it here and the host follows.

    Fails without ``{"registered_devices": true}`` in the manifest (core's loader
    then lists no such matcher) and without the hub device's MAC connection
    (core's registry lookup then finds no device for the MAC).
    """
    entry = await _set_up_foreign(hass, loxone_harness, loxone_entry_factory, setup_integration)

    with probe_reply(FOREIGN_MAC):
        result = await _advertise(hass, FOREIGN_MAC)

    assert result is not None, "core's matching inputs did not route the advertisement to the domain"
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == NEW_ADDRESS
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_an_unregistered_mac_outside_the_prefix_is_not_routed(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The control case: a MAC outside the OUI that no hub device carries reaches no flow."""
    entry = await _set_up_foreign(hass, loxone_harness, loxone_entry_factory, setup_integration)
    host = entry.data[CONF_HOST]

    assert await _advertise(hass, "ac87a8445566") is None
    assert entry.data[CONF_HOST] == host


async def test_the_oui_matcher_still_routes_a_new_miniserver(hass: HomeAssistant) -> None:
    """Path 1 stays: an unregistered ``50:4F:94`` device is routed by the manifest's OUI matcher alone."""
    assert await _core_routes_to_domain(hass, "504f94aabbcc")
