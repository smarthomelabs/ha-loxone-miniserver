"""The repair issues and the fix-flow registry, raised and cleared on the fake (WP-B.29).

Real ``hass``, the library's fake. Every issue is raised by its condition on
the device (old firmware, close 4008, ``unsecurePass``, ``httpsStatus`` 2, a
Message Center entry) and disappears through
``ir.async_refresh_issues`` when the condition goes; offline rounds keep the
standing issues instead of letting them blink (``services-and-events.md`` §4).
The Message Center mirror **never sends a request of its own** — it reads the
entries B.6's sensor fetched on ``changed`` (``sensor.md`` §7). The keys that
are deliberately **not** issues (``command_unconfirmed``, ``user_rights``) are
asserted absent.
"""

from __future__ import annotations

import copy
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone import Command, CommandResult
from aioloxone.structure import MINIMUM_SUPPORTED_FIRMWARE
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import health, issues, repairs
from custom_components.loxone_miniserver.commands import signal_unverified
from custom_components.loxone_miniserver.const import CONF_TOKEN_UNSECURE_PASSWORD, DOMAIN
from homeassistant.components.repairs import RepairsFlow
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed
from pytest_homeassistant.components.repairs import start_repair_fix_flow
from tests.helpers import wait_until

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
MESSAGE_CENTER, MESSAGE_CENTER_CHANGED = P + "d151", P + "d152"

#: One open error entry (mirrors), two open warnings (below the mirror's
#: threshold; raw severity 2 is still a warning) and one historic one (counted out) — the same synthetic set
#: B.6's sensor tests answer with.
ENTRIES: Final[dict[str, list[dict[str, Any]]]] = {
    "entries": [
        {"entryUuid": "e1", "severity": 3, "title": "Battery", "timestamps": [1], "isHistoric": False},
        {"entryUuid": "e2", "severity": 1, "title": "Info", "timestamps": [1], "isHistoric": False},
        {"entryUuid": "e4", "severity": 2, "title": "Update", "timestamps": [1], "isHistoric": False},
        {"entryUuid": "e3", "severity": 5, "title": "Gone", "timestamps": [1], "isHistoric": True},
    ]
}


def issues_for(hass: HomeAssistant, entry_id: str) -> dict[str, ir.IssueEntry]:
    """This integration's live issues bound to one config entry, keyed by issue id."""
    return {
        issue.issue_id: issue
        for issue in ir.async_get(hass).issues.values()
        if issue.domain == DOMAIN and issue.config_entry_id == entry_id
    }


def _run_pass(hass: HomeAssistant) -> None:
    """Advance past the health interval so one issue-check pass runs."""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))


# ------------------------------------------------------------------- firmware


async def test_old_firmware_raises_firmware_unsupported_bound_to_the_entry(
    hass: HomeAssistant,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """The pre-connect floor refusal raises the repair, ``config_entry_id=`` and all (card goal 3)."""
    harness = await loxone_harness_factory(loxone_fake_config_factory(firmware_version="9.0.0.0"))
    entry = loxone_entry_factory(harness)
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    issue = issues_for(hass, entry.entry_id)[f"firmware_unsupported_{entry.entry_id}"]
    assert issue.translation_key == "firmware_unsupported"
    assert issue.config_entry_id == entry.entry_id
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.learn_more_url == issues.LEARN_MORE_URL
    # the floor in the text is the library constant, not a hard-coded version (P.23b2 M1 #4)
    floor = ".".join(str(part) for part in MINIMUM_SUPPORTED_FIRMWARE)
    assert issue.translation_placeholders == {"entry_id": entry.entry_id, "minimum_firmware": floor}


async def test_a_healthy_pass_clears_the_firmware_issue_and_keeps_foreign_keys(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The refresh drops the stale key (the pass proved the floor is met) and touches no other key."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: health.health_state(mock_config_entry) is not None)
    issues.async_raise_firmware_unsupported(hass, mock_config_entry)
    ir.async_create_issue(
        hass,
        DOMAIN,
        "some_other_key",
        translation_key="firmware_unsupported",
        is_fixable=False,
        is_persistent=False,
        severity=ir.IssueSeverity.WARNING,
        config_entry_id=mock_config_entry.entry_id,
    )

    _run_pass(hass)
    firmware_key = f"firmware_unsupported_{mock_config_entry.entry_id}"
    await wait_until(lambda: firmware_key not in issues_for(hass, mock_config_entry.entry_id))

    assert "some_other_key" in issues_for(hass, mock_config_entry.entry_id)  # pattern owns only B.29 keys


# ------------------------------------------------------------------- weak password


async def test_weak_password_issue_is_fixable_and_carries_only_the_entry_id(
    hass: HomeAssistant,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """``unsecurePass`` in the token data raises the repair; its data names only the entry."""
    harness = await loxone_harness_factory(loxone_fake_config_factory(unsecure_pass=True))
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry)

    await wait_until(lambda: f"weak_password_{entry.entry_id}" in issues_for(hass, entry.entry_id))
    issue = issues_for(hass, entry.entry_id)[f"weak_password_{entry.entry_id}"]
    assert issue.is_fixable is True
    assert issue.data == {"entry_id": entry.entry_id}  # never a credential (services-and-events.md §4)

    # the flag going away (a re-issued secure token) drops the issue on the next pass
    hass.config_entries.async_update_entry(entry, data={**dict(entry.data), CONF_TOKEN_UNSECURE_PASSWORD: False})
    _run_pass(hass)
    await wait_until(lambda: f"weak_password_{entry.entry_id}" not in issues_for(hass, entry.entry_id))


async def test_the_weak_password_fix_flow_hands_over_to_reauth(  # noqa: PLR0913 - fixtures supply the scene
    hass: HomeAssistant,
    hass_client: Any,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Submitting the fix opens the entry's reauth flow and aborts into it — no credential in sight."""
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "repairs", {})
    harness = await loxone_harness_factory(loxone_fake_config_factory(unsecure_pass=True))
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry)
    await wait_until(lambda: f"weak_password_{entry.entry_id}" in issues_for(hass, entry.entry_id))
    client = await hass_client()

    result = await start_repair_fix_flow(client, DOMAIN, f"weak_password_{entry.entry_id}")

    assert result["type"] == "abort"
    assert result["reason"] == "reauth_started"
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    reauth = [flow for flow in flows if flow["context"].get("source") == SOURCE_REAUTH]
    assert [flow["context"]["entry_id"] for flow in reauth] == [entry.entry_id]

    # a second submission joins the reauth flow that is already open, never a copy
    again = await start_repair_fix_flow(client, DOMAIN, f"weak_password_{entry.entry_id}")
    assert again["reason"] == "reauth_started"
    assert len(hass.config_entries.flow.async_progress_by_handler(DOMAIN)) == len(flows)


async def test_a_fix_flow_for_a_stale_issue_aborts_without_touching_any_entry(
    hass: HomeAssistant,
    hass_client: Any,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Issue data naming an entry that is gone: the flow aborts ``entry_not_found``, starts no flow."""
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "repairs", {})
    await setup_integration(hass, mock_config_entry)
    # The first health pass is an entry background task whose issue refresh drops a
    # weak_password issue this entry does not back (no unsecurePass flag); if it ends
    # after the seed below, the fix flow finds no issue (CI run 46891537631, min row).
    monitor = mock_config_entry.runtime_data.health  # the pass owner (audit M5: on the runtime)
    await wait_until(lambda: monitor.state.sys_info is not None and not monitor._polling)  # noqa: SLF001
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"weak_password_{mock_config_entry.entry_id}",
        is_fixable=True,
        is_persistent=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="weak_password",
        data={"entry_id": "entry_long_gone"},
        config_entry_id=mock_config_entry.entry_id,
    )
    client = await hass_client()

    result = await start_repair_fix_flow(client, DOMAIN, f"weak_password_{mock_config_entry.entry_id}")

    assert result["type"] == "abort"
    assert result["reason"] == "entry_not_found"
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []


# ------------------------------------------------------------------- slots and certificate


async def test_event_slots_exhausted_fires_on_4008_and_clears_on_the_next_connection(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Close 4008 (library ``SlotsExhausted``) raises the repair; a fresh CONNECTED clears it."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: health.health_state(mock_config_entry) is not None)

    loxone_harness.inject(Fault.CLOSE_4008)
    key = f"event_slots_exhausted_{mock_config_entry.entry_id}"
    await wait_until(lambda: key in issues_for(hass, mock_config_entry.entry_id))

    # the supervisor reconnects; the pass after the new connection re-checks and the issue goes
    await wait_until(lambda: key not in issues_for(hass, mock_config_entry.entry_id), within=30.0)


async def test_certificate_expired_follows_the_probe(
    hass: HomeAssistant,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """``httpsStatus == 2`` on the probe raises the repair; a renewed certificate clears it after a reconnect."""
    harness = await loxone_harness_factory(loxone_fake_config_factory(https_status=2))
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry)
    key = f"certificate_expired_{entry.entry_id}"
    await wait_until(lambda: key in issues_for(hass, entry.entry_id))

    harness.fake.config.https_status = None  # the owner renewed the certificate
    harness.inject(Fault.DROP_TCP)
    await wait_until(lambda: key not in issues_for(hass, entry.entry_id), within=30.0)


# ------------------------------------------------------------------- message centre mirror


@pytest.fixture
def message_center_document(loxapp3_with: Loxapp3With) -> dict[str, Any]:
    """The fixture house plus one Message Center block (the B.6 shapes, synthetic)."""
    document = loxapp3_with()
    document["messageCenter"] = {
        MESSAGE_CENTER: {
            "uuid": MESSAGE_CENTER,
            "name": "System Status",
            "uuidAction": MESSAGE_CENTER,
            "states": {"changed": MESSAGE_CENTER_CHANGED},
        }
    }
    return document


@pytest.fixture
def loxone_fake_config(
    message_center_document: dict[str, Any],
    loxone_fake_config_factory: FakeConfigFactory,
) -> FakeMiniserverConfig:
    """The fake serving the message-centre house."""
    return loxone_fake_config_factory(message_center_document)


def _answer_entries(fake: Any, payload: dict[str, Any]) -> None:
    """Answer ``getEntries`` from ``payload`` as it stands when the request arrives."""

    def handler(_command: str, _args: tuple[str, ...], _fake: Any) -> str:
        return json.dumps(payload)

    fake.add_handler(f"jdev/sps/io/{MESSAGE_CENTER}/getEntries", handler)


def _entries_sent(harness: MiniserverHarness) -> int:
    return sum(1 for sent in harness.sent if f"{MESSAGE_CENTER}/getEntries" in sent.command)


async def test_the_mirror_uses_the_sensor_entries_and_never_polls(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """One open critical entry mirrors as an issue with the library's id; the health pass sent no request (B.6 §7)."""
    entries = copy.deepcopy(ENTRIES)  # a test must not leave the module constant emptied for later tests
    _answer_entries(loxone_harness.fake, entries)
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: _entries_sent(loxone_harness) == 0)  # setup alone fetches nothing

    loxone_harness.push(MESSAGE_CENTER_CHANGED, 100.0)  # B.6's counter-driven fetch
    await wait_until(lambda: _entries_sent(loxone_harness) == 1)
    _run_pass(hass)
    mirror = f"message_center.{mock_config_entry.entry_id}:e1"
    await wait_until(lambda: mirror in issues_for(hass, mock_config_entry.entry_id))

    live = issues_for(hass, mock_config_entry.entry_id)
    assert live[mirror].translation_key == "message_center_entry"
    assert live[mirror].severity is ir.IssueSeverity.ERROR
    # the warning entry and the historic one never mirror
    assert f"message_center.{mock_config_entry.entry_id}:e2" not in live
    assert f"message_center.{mock_config_entry.entry_id}:e3" not in live
    assert f"message_center.{mock_config_entry.entry_id}:e4" not in live

    entries["entries"].clear()  # the owner resolved the entry in the Message Center
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 200.0)
    await wait_until(lambda: _entries_sent(loxone_harness) == 2)
    _run_pass(hass)
    await wait_until(lambda: mirror not in issues_for(hass, mock_config_entry.entry_id))

    assert _entries_sent(loxone_harness) == 2  # every request came from a ``changed`` move, none from the pass


async def test_the_pass_re_raises_a_standing_slot_exhaustion(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The check re-raises a standing exhaustion on every pass and drops it once it is gone."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: health.health_state(mock_config_entry) is not None)
    state = health.health_state(mock_config_entry)
    assert state is not None
    key = f"event_slots_exhausted_{mock_config_entry.entry_id}"

    state.slots_exhausted = True  # the standing state the event leaves between outages
    _run_pass(hass)
    await wait_until(lambda: key in issues_for(hass, mock_config_entry.entry_id))

    state.slots_exhausted = False  # a fresh CONNECTED ended the outage
    _run_pass(hass)
    await wait_until(lambda: key not in issues_for(hass, mock_config_entry.entry_id))


async def test_a_failing_sys_info_read_does_not_stop_the_mirror(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Review round 1, finding 4 (MEDIUM): the mirror is a local read — a broken ``sys_info`` must not freeze it.

    ``sys_info`` answers garbage while a critical Message Center entry is
    open: the mirror must still raise its issue, and clear it once the
    entry is resolved — the issue checks never ride on the health read.
    """
    entries: dict[str, list[dict[str, Any]]] = copy.deepcopy(ENTRIES)
    _answer_entries(loxone_harness.fake, entries)
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: health.health_state(mock_config_entry) is not None)

    loxone_harness.fake.set_sys_info("this is not xml")  # the health read now always fails
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 100.0)
    await wait_until(lambda: _entries_sent(loxone_harness) == 1)
    _run_pass(hass)
    mirror = f"message_center.{mock_config_entry.entry_id}:e1"
    await wait_until(lambda: mirror in issues_for(hass, mock_config_entry.entry_id))
    state = health.health_state(mock_config_entry)
    assert state is not None
    assert state.last_errors  # the sys_info failure is still recorded

    entries["entries"].clear()  # resolved in the Message Center, still with sys_info broken
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 200.0)
    await wait_until(lambda: _entries_sent(loxone_harness) == 2)
    _run_pass(hass)
    await wait_until(lambda: mirror not in issues_for(hass, mock_config_entry.entry_id))


async def test_a_mirror_without_a_fetch_keeps_its_issues(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The sensor never fetched entries (no ``changed`` move): not checked, so issues are kept, not blinked (§4).

    A stale ``certificate_expired`` issue rides the same refresh: it is checked
    (no expired cert) and therefore **deleted** — proving the refresh ran at
    all, while the unchecked message-centre key must survive it.
    """
    await setup_integration(hass, mock_config_entry)
    mirror = f"message_center.{mock_config_entry.entry_id}:e9"
    cert = f"certificate_expired_{mock_config_entry.entry_id}"
    for issue_id, key in ((mirror, "message_center_entry"), (cert, "certificate_expired")):
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=key,
            config_entry_id=mock_config_entry.entry_id,
        )

    _run_pass(hass)
    await wait_until(lambda: cert not in issues_for(hass, mock_config_entry.entry_id))

    assert mirror in issues_for(hass, mock_config_entry.entry_id)  # not checked this round: kept


# ------------------------------------------------------------------- non-issues


async def test_unverified_writes_never_raise_an_issue(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The B.5 unverified signal counts in the health state; no repair key exists for it (§4)."""
    from homeassistant.helpers.dispatcher import async_dispatcher_send

    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: health.health_state(mock_config_entry) is not None)

    async_dispatcher_send(
        hass,
        str(signal_unverified(mock_config_entry.entry_id)),  # the untyped overload: the payload's first slot is unused
        None,
        Command(uuid=P + "ffff", action="on"),
        CommandResult(code=200, value="1", verified=False),
    )

    def unverified() -> int:
        state = health.health_state(mock_config_entry)
        return -1 if state is None else state.unverified_writes

    await wait_until(lambda: unverified() == 1)
    _run_pass(hass)
    await hass.async_block_till_done()

    keys = " ".join(issues_for(hass, mock_config_entry.entry_id))
    assert "unverified" not in keys
    assert "unconfirmed" not in keys


async def test_user_rights_stay_out_of_the_issue_registry(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """``user_rights`` is gated on ``LC-I.G10-1``: after any number of passes, no such key (K-47)."""
    await setup_integration(hass, mock_config_entry)
    _run_pass(hass)
    await hass.async_block_till_done()

    all_ids = " ".join(issues_for(hass, mock_config_entry.entry_id))
    assert "user_rights" not in all_ids


# ------------------------------------------------------------------- fix-flow registry


class _StubFlow(RepairsFlow):
    """A registered test flow: proves the dispatch reaches the right factory."""


async def test_the_registry_dispatches_by_prefix(
    hass: HomeAssistant,
) -> None:
    """A registered prefix gets its factory's flow; an unregistered one gets the refusal, not a crash."""
    sentinel = _StubFlow()
    repairs.register_fix_flow("wp29test", lambda _hass, _issue_id, _data: sentinel)
    try:
        assert await repairs.async_create_fix_flow(hass, "wp29test_1", None) is sentinel
        unknown = await repairs.async_create_fix_flow(hass, "nothing_like_it", None)
        assert isinstance(unknown, repairs.NoFixFlow)
    finally:
        repairs.FIX_FLOWS.pop("wp29test", None)

    result = await unknown.async_step_init()
    assert result["reason"] == "no_fix_available"


async def test_the_mirror_text_hides_the_serial_inside_the_entry_uuid(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """SI-14: the listing is readable by every user, and a real entry uuid ends in the box's serial.

    The issue *id* is the library's own format and still carries it: that part needs a library release.
    """
    entry_uuid = "1b2c3d4e-0001-0002-ffff504f94000001"
    entries = copy.deepcopy(ENTRIES)
    entries["entries"][0]["entryUuid"] = entry_uuid
    _answer_entries(loxone_harness.fake, entries)
    await setup_integration(hass, mock_config_entry)
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 100.0)
    await wait_until(lambda: _entries_sent(loxone_harness) == 1)
    _run_pass(hass)
    mirror = f"message_center.{mock_config_entry.entry_id}:{entry_uuid}"
    await wait_until(lambda: mirror in issues_for(hass, mock_config_entry.entry_id))

    placeholders = issues_for(hass, mock_config_entry.entry_id)[mirror].translation_placeholders or {}
    assert placeholders["message_uuid"] == "1b2c3d4e-0001-0002-ffff…"
