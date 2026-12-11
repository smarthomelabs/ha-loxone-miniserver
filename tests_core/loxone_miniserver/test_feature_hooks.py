"""The flow's subentry hook, tested where the hook is exported (WP-P.23a).

``supported_subentry_types`` reads ``features.py``, and
``async_get_supported_subentry_types`` leaves PR 1's export with the export
map putting it — and ``subentry_flow.py`` itself — in row 28 (review P.23a
Minor 1). These tests therefore belong to that row, not to PR 1: a PR 1
stub-core run has neither the method nor the ``features`` binding, and only
the {} default to assert. The options half of this file moved to
``test_options_flow_hooks.py``, the row that ships the options hooks (Minor 2).

Same seam as everywhere else here: patch what the flow module reads, through
the ``homeassistant.components`` spelling (see ``.conftest``). The helpers are
duplicated there on purpose: each file must run alone against its own row's
export.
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
    ConfigSubentryFlow,
)
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from .conftest import MINISERVER_SERIAL

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


class SyntheticSubentryFlow(ConfigSubentryFlow):
    """A subentry flow type standing in for a feature's (rule 2: invented)."""


@dataclass
class SubentryHookSeam:
    """The ``features.subentry_types`` accessor the subentry hook reads, steered per test.

    The hook asks ``features`` — never ``const.FEATURES`` — so a test steers
    it by patching the accessor on the features module the flow module
    actually reads. A row whose export registers no optional feature answers
    {} on its own; in this custom checkout value links are registered, so the
    {} case is produced through this seam, and the registered-side test patches
    the same seam to look the same in both layouts.
    """

    subentry_types: dict[str, Any] | None = None

    def __call__(self) -> AbstractContextManager[Any]:
        flow = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")
        return patch.object(flow.features, "subentry_types", return_value=self.subentry_types or {})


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

    ``entry.supported_subentry_types`` reads ``config_entries.HANDLERS``, which
    the class definition fills at import. Importing the flow module here
    guarantees that happened, so the assertions cannot pass vacuously on an
    empty handler registry. The custom build registers the takeover subclass
    of the same flow; core registers the flow itself — either inherits the
    hook under test unchanged.
    """
    flow = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")
    base = flow.LoxoneConfigFlow
    handler = config_entries.HANDLERS.get(DOMAIN)
    assert handler is not None
    assert issubclass(handler, base)


async def test_an_unloaded_entry_offers_no_subentry_types(hass: HomeAssistant) -> None:
    """A not-loaded entry offers nothing, both in this checkout and in the row's export."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=False)
    assert entry.supported_subentry_types == {}


async def test_a_subentry_type_from_a_feature_is_offered(hass: HomeAssistant) -> None:
    """A feature's subentry type shows up as Home Assistant reports it (reconfigure-aware)."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=True)
    with SubentryHookSeam(subentry_types={"synthetic": SyntheticSubentryFlow})():
        assert entry.supported_subentry_types == {"synthetic": {"supports_reconfigure": False}}
