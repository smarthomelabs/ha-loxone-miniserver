"""Extension points (WP-B.4) and the translated-field check over every flow form.

* ``TakeoverFlowMixin`` (WP-C.2): the user step is a form until
  ``_takeover_available()`` answers true, then a menu of ``setup`` and
  ``takeover_select``.
* ``subentry_flow.py`` (WP-B.27): the ``value_link`` type, offered only while the
  entry is loaded — the flow below checks the gate, ``tests/value_links`` the flow.
* Every form of the config and options flows gives each field ``data`` and
  ``data_description`` (pylint ``config-flow-field-not-translated``; the
  quality-scale suite covers only the first screen of each source).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from custom_components.loxone_miniserver.config_flow import LoxoneConfigFlow
from custom_components.loxone_miniserver.const import CONF_HOST, CONF_PORT, DOMAIN
from custom_components.loxone_miniserver.serial import same_serial
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from pytest_homeassistant.common import MockConfigEntry
from tests.config_flow.conftest import address, start_user, submit, submit_options, user_input
from tests.quality_scale import checks
from tests.quality_scale.rulefile import EN_JSON

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


async def test_user_step_is_a_form_without_a_takeover(hass: HomeAssistant) -> None:
    """``_takeover_available()`` is false (until WP-C.2): the user step is the connection form."""
    result = await start_user(hass)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"


async def test_user_step_is_a_menu_with_a_takeover(hass: HomeAssistant, loxone_harness: MiniserverHarness) -> None:
    """With a takeover on offer the user step is a menu; ``setup`` leads to the same connection form."""
    with patch.object(LoxoneConfigFlow, "_takeover_available", return_value=True):
        result = await start_user(hass)
        assert result["type"] is FlowResultType.MENU
        assert result["step_id"] == "user"
        assert result["menu_options"] == ["setup", "takeover_select"]

        result = await submit(hass, result["flow_id"], {"next_step_id": "setup"})
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "setup"

        result = await submit(hass, result["flow_id"], user_input(loxone_harness))

    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_takeover_select_without_stored_entries_aborts(hass: HomeAssistant) -> None:
    """The C.2 select step: the menu offers it, and with nothing stored it aborts instead of an empty pick."""
    with patch.object(LoxoneConfigFlow, "_takeover_available", return_value=True):
        result = await start_user(hass)
        assert result["type"] is FlowResultType.MENU
        result = await submit(hass, result["flow_id"], {"next_step_id": "takeover_select"})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "legacy_entry_missing"


async def test_an_entry_that_is_not_loaded_offers_no_subentry_type(hass: HomeAssistant) -> None:
    """``subentry_flow.py`` offers ``value_link`` only while the entry is loaded (WP-B.27).

    A link is chosen out of the structure the Miniserver reported, so an entry that
    never connected has nothing to offer. The loaded half of this rule, and the flow
    itself, are ``tests/value_links/test_flow.py``.
    """
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)

    assert entry.state is not ConfigEntryState.LOADED
    assert LoxoneConfigFlow.async_get_supported_subentry_types(entry) == {}


def _fields(result: dict[str, Any], steps: dict[str, list[str]]) -> None:
    steps.setdefault(str(result["step_id"]), []).extend(str(key) for key in result["data_schema"].schema)


async def test_every_form_field_is_translated(hass: HomeAssistant, loxone_harness: MiniserverHarness) -> None:
    """Each field of each config and options form has ``data`` and ``data_description`` in en.json."""
    config: dict[str, list[str]] = {}
    options: dict[str, list[str]] = {}
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="504F940000AA", data={CONF_HOST: "192.0.2.10", CONF_PORT: 80, "username": "u"}
    )
    entry.add_to_hass(hass)

    _fields(await start_user(hass), config)
    with patch.object(LoxoneConfigFlow, "_takeover_available", return_value=True):
        menu = await start_user(hass)
        _fields(await submit(hass, menu["flow_id"], {"next_step_id": "setup"}), config)
    with patch("custom_components.loxone_miniserver.config_flow.DHCP_PROBE_PORT", address(loxone_harness).port):
        info = DhcpServiceInfo(ip=address(loxone_harness).host, hostname="loxone-test", macaddress="504f94000001")
        _fields(dict(await hass.config_entries.flow.async_init(DOMAIN, context={"source": "dhcp"}, data=info)), config)
    _fields(dict(await entry.start_reauth_flow(hass)), config)
    _fields(dict(await entry.start_reconfigure_flow(hass)), config)
    for step in ("entities", "areas", "import"):
        menu = dict(await hass.config_entries.options.async_init(entry.entry_id))
        page = dict(await submit_options(hass, menu["flow_id"], {"next_step_id": step}))
        _fields(page, options)
        if step == "import":  # the second page of the two-page import step
            _fields(dict(await submit_options(hass, page["flow_id"], {"rooms": [], "types": []})), options)

    assert set(config) == {"user", "setup", "discovery_confirm", "reauth_confirm", "reconfigure"}
    assert set(options) == {"entities", "areas", "import", "import_controls"}
    en = json.loads(EN_JSON.read_text(encoding="utf-8"))
    assert checks.check_flow_fields_translated({"config": config, "options": options}, en) == []


async def test_reconfigure_hands_a_new_serial_to_the_replaced_seam(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
) -> None:
    """``_async_reconfigure_serial_changed`` (WP-C.4) may take over when another serial answers."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="504F94000002",
        data={**user_input(loxone_harness)},
    )
    entry.add_to_hass(hass)

    async def replaced(flow: LoxoneConfigFlow, *_: Any) -> Any:
        return flow.async_abort(reason="miniserver_replaced")

    with patch.object(LoxoneConfigFlow, "_async_reconfigure_serial_changed", replaced):
        result = dict(await entry.start_reconfigure_flow(hass))
        result = await submit(
            hass,
            result["flow_id"],
            {CONF_HOST: address(loxone_harness).host, CONF_PORT: address(loxone_harness).port, "ssl": False},
        )

    assert result["reason"] == "miniserver_replaced"
    assert entry.unique_id == "504F94000002"
    assert loxone_harness.fake.issued_tokens == ()  # the seam runs before any login


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        pytest.param("504F94000001", "50:4f:94:00:00:01", True, id="spellings"),
        pytest.param("504F94000001", "504F94000002", False, id="different"),
        pytest.param(None, "504F94000001", False, id="no-unique-id"),
        pytest.param("", "504F94000001", False, id="empty"),
    ],
)
def test_one_serial_normaliser(left: str | None, right: str, same: object) -> None:
    """Spellings compare through one normaliser; an entry without a unique id matches nothing."""
    assert same_serial(left, right) is same
