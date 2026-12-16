"""The flow's options hooks, tested where the hooks are exported (review P.23a Minor 2).

``supports_options`` and the options factory read ``features.py``, and
``async_get_options_flow`` / ``async_supports_options_flow`` leave PR 1's
export with the export map putting them in row 20, the row that ships
``options_flow.py``. Until this file existed they shipped there untested: the
single ``test_feature_hooks.py`` arrived only with the subentry hook, so
PRs 20-26 exported the options hooks without the four tests that cover them.

Same seam as everywhere else here: patch what the flow module reads, through
the ``homeassistant.components`` spelling (see ``.conftest``). The helpers are
duplicated in ``test_feature_hooks.py`` on purpose: each file must run alone
against its own row's export, and the exporter takes files, not a shared
helper module.
"""

from __future__ import annotations

import importlib
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any
from unittest.mock import patch

import pytest
from aioloxone.testing.device import FAKE_PASSWORD, FAKE_USER
from homeassistant import config_entries
from homeassistant.components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_USERNAME,
    DOMAIN,
)
from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, UnknownHandler
from pytest_homeassistant.common import MockConfigEntry

from .conftest import MINISERVER_SERIAL

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


@dataclass
class OptionsHookSeam:
    """The ``features.options_flow`` accessor the options hooks read, steered per test.

    The hooks ask ``features`` — never ``const.FEATURES`` — so a test steers
    them by patching the accessor on the features module the flow module
    actually reads. A row whose export registers no optional feature answers
    None on its own; in this custom checkout the options feature is
    registered, so the None case is produced through this seam, and the
    registered-side tests patch the same seam to look the same in both layouts.
    """

    options_flow: Any = None

    def __call__(self) -> AbstractContextManager[Any]:
        flow = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")
        return patch.object(flow.features, "options_flow", return_value=self.options_flow)


def entry_for_hass(hass: HomeAssistant, *, loaded: bool) -> MockConfigEntry:
    """Return an added entry for the domain in *loaded* state.

    Entry setup is patched away suite-wide, so nothing is dialled either way.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MINISERVER_SERIAL,
        data={CONF_HOST: "192.0.2.10", CONF_USERNAME: FAKE_USER, CONF_PASSWORD: FAKE_PASSWORD},
        state=ConfigEntryState.LOADED if loaded else ConfigEntryState.NOT_LOADED,
    )
    entry.add_to_hass(hass)
    return entry


def ensure_handler_registered() -> None:
    """Make Home Assistant's public entry properties consult our flow class.

    ``entry.supports_options`` reads ``config_entries.HANDLERS``, which the
    class definition fills at import. Importing the flow module here
    guarantees that happened, so the assertions cannot pass vacuously on an
    empty handler registry. The custom build registers the takeover subclass
    of the same flow; core registers the flow itself — either inherits the
    hooks under test unchanged.
    """
    flow = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")
    base = flow.LoxoneConfigFlow
    handler = config_entries.HANDLERS.get(DOMAIN)
    assert handler is not None
    assert issubclass(handler, base)


class SyntheticOptionsFlow(OptionsFlow):
    """An options flow standing in for a feature's (rule 2: invented).

    It finishes with a create-entry result, not an invented abort reason:
    core's test harness refuses an abort whose ``options.abort`` translation
    does not exist (dry run P.23), and shipping a string for a flow that
    only exists in this test would be worse.
    """

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_create_entry(title="Synthetic", data={})


async def test_no_options_flow_means_the_entry_offers_no_options(hass: HomeAssistant) -> None:
    """No feature brings an options flow: Home Assistant's public answer is "no options"."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=True)
    with OptionsHookSeam(options_flow=None)():
        assert entry.supports_options is False


async def test_an_options_flow_from_a_feature_is_offered(hass: HomeAssistant) -> None:
    """A feature registers a factory: the entry reports options support."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=True)
    with OptionsHookSeam(options_flow=SyntheticOptionsFlow)():
        assert entry.supports_options is True


async def test_no_options_flow_factory_raises_unknown_handler(hass: HomeAssistant) -> None:
    """Options requested with no factory behind them: the flow is refused, not half-built.

    ``async_get_options_flow`` itself has no public route; the options
    manager's ``async_init`` is the public call that reaches it. The
    supports-options test above already proves the UI would not ask.
    """
    entry = entry_for_hass(hass, loaded=True)
    with OptionsHookSeam(options_flow=None)(), pytest.raises(UnknownHandler):
        await hass.config_entries.options.async_init(entry.entry_id)


async def test_an_options_flow_factory_builds_the_flow(hass: HomeAssistant) -> None:
    """A feature's factory is called through the options manager: the flow runs.

    Covers ``async_get_options_flow`` returning the built flow, the other
    side of the ``UnknownHandler`` refusal above, through the same public call.
    """
    entry = entry_for_hass(hass, loaded=True)
    with OptionsHookSeam(options_flow=SyntheticOptionsFlow)():
        result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.CREATE_ENTRY
