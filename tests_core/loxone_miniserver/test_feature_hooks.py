"""The flow's feature hooks, tested where the hooks are exported (WP-P.23a).

``supports_options``, the options factory and ``supported_subentry_types``
read ``features.py``, and the hooks themselves leave PR 1's export (the export
map puts them in the rows of the pull requests that bring the options flow and
the subentry flow). These tests therefore belong to the row that exports the
last of them, not to PR 1: a PR 1 stub-core run has neither the methods nor
the ``features`` binding, and only the None/{} defaults to assert.

Same seam as everywhere else here: patch what the flow module reads, through
the ``homeassistant.components`` spelling (see ``.conftest``).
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
    ConfigSubentryFlow,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, UnknownHandler
from pytest_homeassistant.common import MockConfigEntry

from .conftest import MINISERVER_SERIAL

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


class SyntheticSubentryFlow(ConfigSubentryFlow):
    """A subentry flow type standing in for a feature's (rule 2: invented)."""


@dataclass
class FeatureHooks:
    """The two ``features.py`` accessors the flow hooks read, steered per test.

    The hooks ask ``features`` — never ``const.FEATURES`` — so a test steers
    them by patching the accessor on the features module the flow module
    actually reads. This row's core export registers no optional features, so
    there ``options_flow()`` answers None and ``subentry_types()`` {} on its
    own; in this custom checkout the options and subentry features are
    registered, so the None/{} cases are produced through this seam, and the
    registered-side tests patch the same seam to look the same in both layouts.
    """

    options_flow: Any = None
    subentry_types: dict[str, Any] | None = None

    def __call__(self, name: str) -> AbstractContextManager[Any]:
        flow = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")
        return patch.object(
            flow.features,
            name,
            return_value=self.options_flow if name == "options_flow" else self.subentry_types or {},
        )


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

    ``entry.supports_options`` and ``entry.supported_subentry_types`` read
    ``config_entries.HANDLERS``, which the class definition fills at import.
    Importing the flow module here guarantees that happened, so the assertions
    cannot pass vacuously on an empty handler registry. The custom build
    registers the takeover subclass of the same flow; core registers the flow
    itself — either inherits the hooks under test unchanged.
    """
    flow = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")
    base = flow.LoxoneConfigFlow
    handler = config_entries.HANDLERS.get(DOMAIN)
    assert handler is not None
    assert issubclass(handler, base)


async def test_no_options_flow_means_the_entry_offers_no_options(hass: HomeAssistant) -> None:
    """No feature brings an options flow: Home Assistant's public answer is "no options"."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(options_flow=None)("options_flow"):
        assert entry.supports_options is False


async def test_an_options_flow_from_a_feature_is_offered(hass: HomeAssistant) -> None:
    """A feature registers a factory: the entry reports options support."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(options_flow=SyntheticOptionsFlow)("options_flow"):
        assert entry.supports_options is True


async def test_no_options_flow_factory_raises_unknown_handler(hass: HomeAssistant) -> None:
    """Options requested with no factory behind them: the flow is refused, not half-built.

    ``async_get_options_flow`` itself has no public route; the options
    manager's ``async_init`` is the public call that reaches it. The
    supports-options test above already proves the UI would not ask.
    """
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(options_flow=None)("options_flow"), pytest.raises(UnknownHandler):
        await hass.config_entries.options.async_init(entry.entry_id)


class SyntheticOptionsFlow(OptionsFlow):
    """An options flow standing in for a feature's (rule 2: invented)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_abort(reason="synthetic")


async def test_an_options_flow_factory_builds_the_flow(hass: HomeAssistant) -> None:
    """A feature's factory is called through the options manager: the flow runs.

    Covers ``async_get_options_flow`` returning the built flow, the other
    side of the ``UnknownHandler`` refusal above, through the same public call.
    """
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(options_flow=SyntheticOptionsFlow)("options_flow"):
        result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "synthetic"


async def test_an_unloaded_entry_offers_no_subentry_types(hass: HomeAssistant) -> None:
    """A not-loaded entry offers nothing, both in this checkout and in the row's export."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=False)
    assert entry.supported_subentry_types == {}


async def test_a_subentry_type_from_a_feature_is_offered(hass: HomeAssistant) -> None:
    """A feature's subentry type shows up as Home Assistant reports it (reconfigure-aware)."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(subentry_types={"synthetic": SyntheticSubentryFlow})("subentry_types"):
        assert entry.supported_subentry_types == {"synthetic": {"supports_reconfigure": False}}
