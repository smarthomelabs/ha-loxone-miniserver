"""The bridge repair issue for ``legacy_compat`` entries (WP-P.20b, core plan §1.4 item 4).

One informational card per config entry that keeps the compatibility switch on:
the ``loxone.*`` actions, the ``loxone.*`` events and the static attributes end
when the custom folder goes and the core integration takes the entries over —
whether or not the Miniserver answers on the way. The lifecycle under test is
exactly what the plan constrains: raised at setup for a compat entry, never
raised for an entry without compat, retired by turning the option off (real
options flow, reload — also when that reload cannot connect) and retired with
the entry (itself one per entry when two Miniservers are taken over). Real
``hass``, real config-entry removal, real options flow — nothing of Home
Assistant is mocked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from custom_components.loxone_miniserver.compat.takeover import (
    CONF_LEGACY_COMPAT,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
)
from custom_components.loxone_miniserver.compat.takeover.shims import MIGRATION_URL
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry
from tests.conftest import initial_states
from tests.takeover.shims_helpers import (  # noqa: F401 - loxone_fake_config registers the fixture override
    TEST_CODE,
    loxone_fake_config,
    shim_document,
    taken_over_entry,
)

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, Loxapp3With, SetupIntegration

#: The issue key the bridge raises (asserted as a literal: a test must not import
#: the very constant production uses to hide a renamed key).
BRIDGE_KEY = "legacy_compat_ends"


def bridge_issues(hass: HomeAssistant) -> list[ir.IssueEntry]:
    """Every open bridge issue of this integration."""
    return [
        issue
        for issue in ir.async_get(hass).issues.values()
        if issue.domain == DOMAIN and issue.translation_key == BRIDGE_KEY
    ]


async def set_up(  # noqa: PLR0913 - the fixture set plus the two shape knobs
    hass: HomeAssistant,
    harness: MiniserverHarness,
    entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    *,
    compat: bool = True,
    taken_over: bool = True,
    record_overrides: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """One entry of the requested shape, set up without entity platforms."""
    if taken_over:
        entry = taken_over_entry(harness, entry_factory, record_overrides=record_overrides)
        options = {CONF_LEGACY_COMPAT: compat}
    else:
        entry = entry_factory(harness)
        options = {}
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options=options)
    await setup_integration(hass, entry, platforms=[])
    return entry


async def test_a_compat_entry_gets_one_informational_bridge_issue(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Core plan §1.4 item 4: compat on raises the card, and it is a warning no flow can fix."""
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    issues = bridge_issues(hass)
    assert len(issues) == 1
    issue = issues[0]
    assert issue.translation_key == BRIDGE_KEY
    assert issue.is_fixable is False
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.config_entry_id == entry.entry_id
    assert issue.is_persistent is False  # it must leave with the entry, not haunt the install
    assert issue.learn_more_url == MIGRATION_URL  # the existing migration guide, no new URL


async def test_a_fresh_entry_never_gets_the_bridge_issue(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A fresh entry has no compat and no takeover record: the card is never raised for it."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration, taken_over=False)
    assert bridge_issues(hass) == []


async def test_a_compat_off_entry_never_gets_the_bridge_issue(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The brief's never-clause: a taken-over entry with the switch off is a plain setup."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration, compat=False)
    assert bridge_issues(hass) == []


async def test_switching_compat_off_removes_the_bridge_issue(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The owner closes the window through the real options flow; the reload retires the card."""
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    assert len(bridge_issues(hass)) == 1
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(str(result["flow_id"]), {"next_step_id": "compat"})
    await hass.config_entries.options.async_configure(str(result["flow_id"]), {CONF_LEGACY_COMPAT: False})
    await hass.async_block_till_done()
    assert entry.options[CONF_LEGACY_COMPAT] is False
    assert bridge_issues(hass) == []


async def test_turning_compat_off_clears_the_issue_while_the_miniserver_is_down(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """P.20b review item 1: the reload that cannot connect still retires the card.

    The options flow saves the new value before Home Assistant reloads, and a
    reload whose Miniserver does not answer stops at ``SETUP_RETRY`` without
    ever reaching the after-start hook. The card must go anyway: entry setup
    reconciles it from the saved options before the connection is attempted.
    """
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    assert len(bridge_issues(hass)) == 1
    await loxone_harness.fake.stop()  # the port stays in the entry; nothing listens on it now
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(str(result["flow_id"]), {"next_step_id": "compat"})
    await hass.config_entries.options.async_configure(str(result["flow_id"]), {CONF_LEGACY_COMPAT: False})
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "cannot_connect"
    assert bridge_issues(hass) == []


async def test_removing_the_entry_removes_the_bridge_issue(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The card is entry-bound and non-persistent: removal takes it, with no custom code."""
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    assert len(bridge_issues(hass)) == 1
    await hass.config_entries.async_remove(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert bridge_issues(hass) == []


async def test_two_taken_over_entries_get_one_issue_each(  # noqa: PLR0913 - the fixture set plus the second Miniserver's
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxapp3_with: Loxapp3With,
) -> None:
    """§1.4: one issue per entry — two taken-over Miniservers, two cards, never one per install."""
    first = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    document = shim_document(loxapp3_with)  # same house, second synthetic serial
    second_config = loxone_fake_config_factory(
        document, serial="504F94000002", states=initial_states(document), visu_code=TEST_CODE
    )
    second_harness = await loxone_harness_factory(second_config)
    second = await set_up(
        hass,
        second_harness,
        loxone_entry_factory,
        setup_integration,
        record_overrides={TAKEOVER_KEY_LEGACY_ENTRY_ID: "legacy02"},
    )
    issues = bridge_issues(hass)
    assert len(issues) == 2
    # The entry-suffixed registry ids are asserted as literals too: one global
    # id would collapse the two cards into one and must fail here.
    assert {issue.issue_id for issue in issues} == {f"{BRIDGE_KEY}_{first.entry_id}", f"{BRIDGE_KEY}_{second.entry_id}"}
    assert {issue.config_entry_id for issue in issues} == {first.entry_id, second.entry_id}
