"""The feature seam: later modules join the entry's steps through ``features.py`` (WP-P.21r).

Every other test runs with every feature registered (``const.FEATURES``), which is
the full build. This module checks the seam itself: the registered list is the
const list in order, and the steps answer as an entry without a feature does
(core pull request 1, whose isolated setup is ``tests/test_core_pr1.py``) when the
features that would answer are taken away.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, cast

import pytest
from custom_components.loxone_miniserver import config_flow, const, features, subentry_flow, value_links
from custom_components.loxone_miniserver.features import Feature
from homeassistant.data_entry_flow import UnknownHandler
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant.common import MockConfigEntry

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.core import HomeAssistant
    from tests.conftest import SetupIntegration

PACKAGE = "custom_components.loxone_miniserver"


def _without(monkeypatch: pytest.MonkeyPatch, *names: str) -> None:
    """Replace the named feature modules' ``FEATURE`` with an empty one: the module takes part in nothing."""
    for name in names:
        monkeypatch.setattr(sys.modules[f"{PACKAGE}.{name}"], "FEATURE", Feature())


def _entry(hass: HomeAssistant) -> LoxoneConfigEntry:
    entry = MockConfigEntry(domain=const.DOMAIN, unique_id="504F94000001", data={})
    entry.add_to_hass(hass)
    return cast("LoxoneConfigEntry", entry)


def test_every_listed_feature_is_registered_in_order() -> None:
    """The registered features are the modules ``const.FEATURES`` names, in that order, each once."""
    registered = features.features()

    assert registered == tuple(sys.modules[f"{PACKAGE}.{name}"].FEATURE for name in const.FEATURES)
    assert len(set(const.FEATURES)) == len(const.FEATURES)
    assert all(isinstance(feature, Feature) for feature in registered)


async def test_the_after_updates_steps_keep_the_setup_order(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Value links, then unsupported controls, then the health pass: the order the setup always had.

    The owners are the features whose real ``FEATURE`` declares ``after_updates``;
    then each owner's ``FEATURE`` becomes one that records its call and the
    dispatcher runs, so reversing the loop in ``features.async_after_updates``
    reverses ``called`` and fails here (review P.21r item 4: reading the order
    declared in ``const.FEATURES`` alone stayed green on that mutation).
    """
    owners = [name for name in const.FEATURES if sys.modules[f"{PACKAGE}.{name}"].FEATURE.after_updates is not None]
    assert owners == ["value_links", "unsupported", "coordinator"]

    called: list[str] = []
    for name in owners:

        async def record(_hass: HomeAssistant, _entry: LoxoneConfigEntry, name: str = name) -> None:
            called.append(name)

        monkeypatch.setattr(sys.modules[f"{PACKAGE}.{name}"], "FEATURE", Feature(after_updates=record))

    await features.async_after_updates(hass, _entry(hass))

    assert called == owners


async def test_without_the_options_feature_the_flow_offers_no_options(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No options flow joined: Home Assistant is told there is none, and asking anyway is an unknown handler."""
    entry = _entry(hass)
    assert config_flow.LoxoneConfigFlow.async_supports_options_flow(entry)

    _without(monkeypatch, "options_flow")

    assert not config_flow.LoxoneConfigFlow.async_supports_options_flow(entry)
    with pytest.raises(UnknownHandler):
        config_flow.LoxoneConfigFlow.async_get_options_flow(entry)


async def test_without_the_subentry_feature_no_subentry_type_is_offered(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A loaded entry offers the value-link subentry type, and nothing once the feature is taken away.

    The entry is loaded on the fake Miniserver: an unloaded entry offers no type
    with the feature in place too, so the mutation "subentry support always
    answers ``{}``" stayed green on an unloaded one (review P.21r item 4).
    """
    await setup_integration(hass, mock_config_entry)

    assert config_flow.LoxoneConfigFlow.async_get_supported_subentry_types(mock_config_entry) == {
        value_links.SUBENTRY_TYPE: subentry_flow.ValueLinkSubentryFlow
    }
    _without(monkeypatch, "subentry_flow")

    assert config_flow.LoxoneConfigFlow.async_get_supported_subentry_types(mock_config_entry) == {}


async def test_without_the_stale_feature_no_device_is_deletable(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No feature judges devices: the delete hook refuses, it never guesses."""
    from custom_components.loxone_miniserver import async_remove_config_entry_device

    entry = _entry(hass)
    device = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, identifiers={(const.DOMAIN, "x")})
    _without(monkeypatch, "stale")

    assert await async_remove_config_entry_device(hass, entry, device) is False


async def test_without_the_cache_feature_a_session_has_no_structure_store(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The structure cache is the cache feature's: without it the session gets none."""
    assert features.structure_store(hass, "entry-id") is not None

    _without(monkeypatch, "structure_cache")

    assert features.structure_store(hass, "entry-id") is None
