"""The DHCP discovery test, ported to the core layout (WP-P.22a2).

The DHCP step is exported with core PR 2 (``docs/core/export-map.yaml``), so
this test lives in its own file, listed on that row. Against the PR 1 export
``async_step_dhcp`` is cut and Home Assistant's default step falls through to
the user form, so the test cannot live in ``test_config_flow.py`` where P.22a
review blocker 1 found it red.
"""

from typing import Any
from unittest.mock import patch

import pytest
from aioloxone import ApiKeyInfo
from homeassistant.components.loxone_miniserver.const import DOMAIN
from homeassistant.config_entries import SOURCE_DHCP
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .conftest import (
    FakeDevice,
    _probe_answer,
    address,
    start_user,
    submit,
    user_input,
)

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


async def test_a_pending_discovery_does_not_end_a_manual_add(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """A DHCP card for the same Miniserver is pending: the manual add still creates the entry, and the card goes."""
    where = address(miniserver)

    class ProbeApi:
        """The in-memory stand-in for the library's one-shot probe client."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def probe_api_key(self) -> tuple[ApiKeyInfo, str]:
            return _probe_answer(miniserver), ""

    # The source suite pointed the flow's one-shot probe at the wire fake's
    # port; the in-memory fake listens nowhere, so the probe client itself is
    # the seam.
    with patch("homeassistant.components.loxone_miniserver.config_flow.HttpApi", ProbeApi):
        card = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_DHCP},
            data=DhcpServiceInfo(ip=where.host, hostname="loxone-test", macaddress="504f94000001"),
        )
    assert card["step_id"] == "discovery_confirm"
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == miniserver.serial
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []
