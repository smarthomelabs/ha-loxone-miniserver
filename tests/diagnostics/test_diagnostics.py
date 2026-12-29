"""Entry and device diagnostics: one redaction path, personal data proven absent (WP-B.29).

Real ``hass``, the library's fake, the fixture house plus overlays (``B.11``,
``B.16``, ``B.19``, ``B.22``). The five NFC credential states are attached to
the keypad **in the test** (never in a fixture file) and pushed with synthetic
secrets, so the leak test can show they are structurally absent — not redacted,
absent (``foundation.md`` §10). The forbidden values are **built from the
library's own table**: every ``ms_info`` field is planted in the fixture, the
unredacted serialisation of the loaded structure is walked with
``aioloxone.redaction``'s helpers, and everything ``is_personal_field`` marks
must be missing from every shipped payload — plus host, credentials, token and
the NFC canaries, which are not structure fields (card goal 1, review round 1
finding 3: no hand list).
"""

from __future__ import annotations

import json
import re
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone import to_jsonable
from aioloxone.redaction import (
    PERSONAL_FIELDS,
    is_personal_field,
    is_personal_section,
    mapping_values_are_marked,
    owner_hint,
    redacted_payload,
)
from custom_components.loxone_miniserver import health
from custom_components.loxone_miniserver.const import CONF_TOKEN, CONF_TOKEN_VALID_UNTIL, CONFIG_ENTRY_VERSION, DOMAIN
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.components.diagnostics import (
    get_diagnostics_for_config_entry,
    get_diagnostics_for_device,
)
from tests.conftest import FAKE_SERIAL
from tests.helpers import wait_until

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from pytest_homeassistant.typing import ClientSessionGenerator
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
KEYPAD: Final = P + "e201"  # "Garage Keypad" (NfcCodeTouch, the B.16 overlay)

#: The five credential state names of foundation.md §10, with synthetic uuids
#: added by this module only — a fixture file never pairs a credential name
#: with a value (same rule as B.11's tests).
CREDENTIAL_STATES: Final = {
    "lastcode": P + "e2c0",
    "lasttag": P + "e2c1",
    "events": P + "e2c2",
    "lastid": P + "e2c3",
    "nfcLearnResult": P + "e2c4",
}
SECRET_CODE: Final = "SECRETCODE4242"  # noqa: S105 - synthetic, the point of the test
SECRET_TAG: Final = "SECRETTAG7777"  # noqa: S105 - synthetic
LEAK_USER: Final = "leakuser"
LEAK_PASSWORD: Final = "leakpass8899"  # noqa: S105 - synthetic

#: Values the snapshot cannot carry verbatim: ephemeral ports, ticking counters
#: and the versions of the three packages under test (churn, not payload).
#: The five NFC state names are handled separately — see ``_CREDENTIAL_POINTER``.
VOLATILE: Final = frozenset(
    {
        "port",
        "seconds_since_keepalive",
        "valid_in_seconds",
        "version",
        "home_assistant",
        # on a PYTHONPATH floor row the package resolves without distribution
        # metadata and reports 0.0.0+unknown — churn like the other two.
        "aioloxone",
        "id",
        "via_device_id",
        "messages_in",
        "messages_out",
        "bytes_in",
        "bytes_out",
        "reconnects",
        "refresh_failures",
        "client_uuid",
    }
)


#: Every ``ms_info`` field the pinned library marks personal, planted so the
#: walk over the table has a value to find for each one (SR-7.5, synthetic).
PLANTED_MS_INFO: Final = {
    "hostname": "zqxhost.invalid",
    "localUrl": "http://zqxlocal.invalid",
    "remoteUrl": "https://zqxremote.invalid",
    "currency": "ZQXEU",
    "location": "Zqxstreet 9, Zqxcity",
    "latitude": 51.999999,
    "longitude": 4.111111,
    "altitude": 777.7,
}

#: Owners the personal walk may resolve to: the table's groups plus the owners
#: named only by ``project_names`` leaves (``control.name`` -> ``control``).
_PERSONAL_OWNERS: Final = frozenset(PERSONAL_FIELDS) | {
    leaf.split(".", 1)[0] for leaf in PERSONAL_FIELDS["project_names"]
}


def _snake(name: str) -> str:
    """Snake-case a payload key the way the library's table spells field names."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def personal_values(node: Any, owner: str = "") -> list[Any]:
    """Every value ``PERSONAL_FIELDS`` marks inside an unredacted payload walk.

    Mirrors the hook's own resolution (:func:`owner_hint` names the owner from
    the container key, unrecognised keys inherit it), so the forbidden set is
    the library's table and not a second list to forget (review round 1,
    finding 3).
    """
    found: list[Any] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if is_personal_section(key):
                continue  # the whole section is personal: nothing inside it may ship at all
            if mapping_values_are_marked(key) and isinstance(value, dict):
                found.extend(item for item in value.values() if isinstance(item, str))
                continue
            if is_personal_field(owner, _snake(key)) and value is not None:
                found.append(value)
            found.extend(personal_values(value, owner_hint(key, owner)))
    elif isinstance(node, list):
        for item in node:
            found.extend(personal_values(item, owner))
    return found


@pytest.fixture
def leaky_document(loxapp3_with: Loxapp3With) -> dict[str, Any]:
    """The B.16 house with the credential states on the keypad and every ms_info field planted."""
    document = loxapp3_with("B.16")
    document["controls"][KEYPAD]["states"].update(CREDENTIAL_STATES)
    document["msInfo"].update(PLANTED_MS_INFO)
    return document


@pytest.fixture
def loxone_fake_config(
    leaky_document: dict[str, Any],
    loxone_fake_config_factory: FakeConfigFactory,
) -> FakeMiniserverConfig:
    """The fake serving that house with synthetic leak-canary credentials."""
    return loxone_fake_config_factory(leaky_document, username=LEAK_USER, credential=LEAK_PASSWORD)


@pytest.fixture
async def loaded_entry(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> MockConfigEntry:
    """The entry, loaded, connected, with one health pass behind it."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: (st := health.health_state(mock_config_entry)) is not None and st.sys_info is not None)
    loxone_harness.push(CREDENTIAL_STATES["lastcode"], SECRET_CODE)
    loxone_harness.push(CREDENTIAL_STATES["lasttag"], SECRET_TAG)
    await hass.async_block_till_done()
    return mock_config_entry


def forbidden_values(entry: MockConfigEntry) -> list[str]:
    """Every value the shipped payloads must not contain: the library's table plus the non-structure secrets.

    The structure part is **derived from** :data:`PERSONAL_FIELDS` (walk of the
    unredacted payload, review round 1 finding 3); host, user, password, token
    and the NFC canaries are the card's additions — none of them structure
    fields, all of them shipped nowhere.
    """
    values = [str(value) for value in personal_values(to_jsonable(entry.runtime_data.structure, redact=False))]
    values += [
        str(entry.data[CONF_HOST]),
        LEAK_USER,
        LEAK_PASSWORD,
        str(entry.data[CONF_TOKEN]),
        SECRET_CODE,
        SECRET_TAG,
    ]
    assert FAKE_SERIAL in values  # the walk really found the planted serial
    assert "Test Project" in values
    assert any(value.endswith("zqxremote.invalid") for value in values)  # the planted URLs came along too
    return sorted({value for value in values if len(value) >= 5})


def assert_clean(payload: object, forbidden: list[str]) -> None:
    """No forbidden value appears anywhere in the serialised payload — as a substring."""
    rendered = json.dumps(payload)
    leaks = sorted({value for value in forbidden if value in rendered})
    assert leaks == []


#: The five NFC state names appear in the control's states *map*, which pairs
#: each name with its uuid; the repo's gitleaks rule (AGENTS.md rule 2)
#: forbids any value next to them, pointer included, so the snapshot shows a
#: placeholder — the rule exempts text starting with ``<``.
_CREDENTIAL_POINTER: Final = "<credential-state-uuid>"


def stabilize(node: Any) -> Any:
    """Replace the volatile leaves of a diagnostics payload so the snapshot is byte-stable."""
    if isinstance(node, dict):
        return {
            key: (
                _CREDENTIAL_POINTER
                if key in CREDENTIAL_STATES
                else "«volatile»"
                if key in VOLATILE
                else stabilize(value)
            )
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [stabilize(item) for item in node]
    return node


async def test_entry_diagnostics_snapshot(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
    snapshot: SnapshotAssertion,
) -> None:
    """The entry payload carries the card's content and survives the leak screen (snapshotted)."""
    payload = await get_diagnostics_for_config_entry(hass, hass_client, loaded_entry)

    assert stabilize(payload) == snapshot
    assert payload["connection"]["connected"] is True
    assert payload["health"]["ran"] is True
    assert payload["structure"]["control_count"] > 0
    assert payload["structure"]["type_counts"]["NfcCodeTouch"] == 1  # counts count, not just appear
    assert "token_rights" in payload["connection"]["token"]  # diagnostics content, never an issue (K-47)


async def test_device_diagnostics_snapshot(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
    snapshot: SnapshotAssertion,
) -> None:
    """The keypad's device payload: redacted control entry, states without credentials, named rows."""
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, KEYPAD), loaded_entry.entry_id)
    assert device is not None

    payload = await get_diagnostics_for_device(hass, hass_client, loaded_entry, device)

    assert stabilize(payload) == snapshot
    states = payload["states"]
    assert "lastuser" in states  # a shown state stays
    for name in CREDENTIAL_STATES:  # the five are structurally absent, not redacted (§10)
        assert name not in states
    rows = payload["entities"]
    with_attributes = [row for row in rows if "attributes" in row]
    assert with_attributes  # D-4: the static attributes a planned row explains travel here
    for row in with_attributes:
        assert set(row["attributes"]) <= {"uuid", "device_type", "state_uuid"}  # room/category names stay out
        assert row["attributes"]["uuid"] == KEYPAD


async def test_no_personal_value_survives_either_payload(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
) -> None:
    """The leak test against the library's own table: every device of the entry and the entry itself."""
    forbidden = forbidden_values(loaded_entry)

    entry_payload = await get_diagnostics_for_config_entry(hass, hass_client, loaded_entry)
    assert_clean(entry_payload, forbidden)

    for device in dr.async_entries_for_config_entry(dr.async_get(hass), loaded_entry.entry_id):
        device_payload = await get_diagnostics_for_device(hass, hass_client, loaded_entry, device)
        assert_clean(device_payload, forbidden)  # the hub device is one of these: its ids carry the serial
        assert all(
            FAKE_SERIAL not in str(row["unique_id"]).replace("<serial>", "") for row in device_payload["entities"]
        )

    keypad = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, KEYPAD), loaded_entry.entry_id)
    assert keypad is not None
    rows = (await get_diagnostics_for_device(hass, hass_client, loaded_entry, keypad))["entities"]
    assert rows
    assert all("entity_id" not in row and "original_name" not in row for row in rows)


def test_the_unredacted_path_is_what_the_shipped_path_avoids(
    loaded_entry: MockConfigEntry,
    leaky_document: dict[str, Any],
) -> None:
    """Guard: ``to_jsonable(..., redact=False)`` leaks the typed personal fields; the hook does not."""
    structure = loaded_entry.runtime_data.structure
    unredacted = json.dumps(to_jsonable(structure, redact=False))
    shipped = json.dumps(redacted_payload(structure))

    for value in (leaky_document["msInfo"]["msName"], leaky_document["msInfo"]["projectName"], FAKE_SERIAL):
        assert value in unredacted  # the raw serialisation carries the personal fields
        assert value not in shipped  # the one hook the integration uses does not


async def test_the_credential_secrets_are_absent_from_the_state_snapshot(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
) -> None:
    """Even after the keypad pushes its ``lastcode``/``lasttag``, neither value is anywhere near."""
    snapshot_values = {str(value.value) for value in loaded_entry.runtime_data.session.snapshot().states.values()}
    assert SECRET_CODE not in snapshot_values  # the credential states never reach the states in the clear either
    assert SECRET_TAG not in snapshot_values

    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, KEYPAD), loaded_entry.entry_id)
    assert device is not None
    payload = await get_diagnostics_for_device(hass, hass_client, loaded_entry, device)
    assert SECRET_CODE not in json.dumps(payload)
    assert SECRET_TAG not in json.dumps(payload)


#: Overlays carrying the free-form text states the review planted: Tracker
#: delivery log (B.11), intercom address (B.22), Text/TextInput text (B.11,
#: B.19) and the NFC ``lastuser`` (B.11).
TEXT_HOUSE_OVERLAYS: Final = ("B.11", "B.16", "B.19", "B.22")

#: Synthetic canaries by (control uuid, state name) — a person's name, an IP
#: (RFC 5737 TEST-NET-2), a MAC, a URL and a host name (RFC 6761 ``.invalid``).
PLANTED_TEXTS: Final = {
    (P + "d0e1", "entries"): "Zqxname Bob opened the door",
    (P + "e911", "address"): "198.51.100.55",
    (P + "e927", "address"): "02:11:22:33:44:55",
    (P + "d061", "textAndIcon"): "https://zqxcloud.invalid/status",
    (P + "ea01", "text"): "zqxhost.invalid",
    (P + "d081", "lastuser"): "Zqxuser Alice",
}


@pytest.fixture
def text_house(loxapp3_with: Loxapp3With) -> dict[str, Any]:
    """The house with every overlay that owns a free-form text state."""
    document = loxapp3_with(*TEXT_HOUSE_OVERLAYS)
    document["controls"][KEYPAD]["states"].update(CREDENTIAL_STATES)
    document["msInfo"].update(PLANTED_MS_INFO)
    return document


@pytest.fixture
def text_house_config(
    text_house: dict[str, Any],
    loxone_fake_config_factory: FakeConfigFactory,
) -> FakeMiniserverConfig:
    """A fake serving that house with the same synthetic leak canaries."""
    return loxone_fake_config_factory(text_house, username=LEAK_USER, credential=LEAK_PASSWORD)


async def test_text_states_never_ship_their_raw_values(  # noqa: PLR0913 - fixtures supply the scene
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    text_house: dict[str, Any],
    text_house_config: FakeMiniserverConfig,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Free-form states (Tracker log, intercom address, text, NFC user) ship a marker, never the text.

    Review round 1, finding 1: these values are installer or user text and
    normally carry names, hosts or addresses. Only numeric state values travel
    verbatim; anything else is replaced by its type marker.
    """
    harness = await loxone_harness_factory(text_house_config)
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry)
    await wait_until(lambda: (st := health.health_state(entry)) is not None and st.sys_info is not None)

    for (control_uuid, state_name), value in PLANTED_TEXTS.items():
        harness.push(text_house["controls"][control_uuid]["states"][state_name], value)
    harness.push(CREDENTIAL_STATES["lastcode"], SECRET_CODE)
    await hass.async_block_till_done()

    forbidden = sorted({*PLANTED_TEXTS.values(), *forbidden_values(entry)})

    entry_payload = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    assert_clean(entry_payload, forbidden)

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert len(devices) >= 5  # the hub plus the planted controls are all devices
    for device in devices:
        assert_clean(await get_diagnostics_for_device(hass, hass_client, entry, device), forbidden)

    intercom = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, P + "e911"), entry.entry_id)
    assert intercom is not None
    states = (await get_diagnostics_for_device(hass, hass_client, entry, intercom))["states"]
    assert states["address"] == "<text>"  # the marker is there — the fact a text state exists survives
    assert states["bell"] is not None  # a numeric state keeps its value


#: A reply with personal-shaped attributes planted on children: a MAC and an
#: IP on a known tag, an owner name on an unknown one (all synthetic).
SYS_INFO_WITH_ATTRS: Final = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<MiniserverInfo Version="14.0.0.0" ContentVersion="1" Boot="0" Load="0">'
    '<LAN mac="02:11:22:33:44:55" ip="198.51.100.56" link="up" n="7"/>'
    '<ZqxOwner name="Zqxname Alice" n="3"/>'
    "</MiniserverInfo>"
)


async def test_sys_info_ships_counters_and_tags_never_child_attributes(  # noqa: PLR0913 - fixtures supply the scene
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Review round 1, finding 2: children ship their numeric ``n`` and the unknown tags, nothing else.

    The attribute map of a child is firmware- and tag-specific (the unknown
    set is by definition unpinned, ``LC-A.12-6``), so no attribute other than
    the counter is trusted with a download.
    """
    harness = await loxone_harness_factory(loxone_fake_config_factory(sys_info_text=SYS_INFO_WITH_ATTRS))
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry)
    await wait_until(lambda: (st := health.health_state(entry)) is not None and st.sys_info is not None)

    payload = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    sys_info = payload["health"]["sys_info"]
    assert sys_info["known"] == {"LAN": 7}  # the counter only: no mac, no ip, no link attribute
    assert "unknown" not in sys_info  # the tags ride the unknown_children list, attributes never do
    assert payload["health"]["unknown_children"] == ["ZqxOwner"]  # the tag name only
    assert_clean(payload, ["02:11:22:33:44:55", "198.51.100.56", "Zqxname Alice"])


async def test_a_gone_control_and_an_unchecked_health_pass_stay_redacted(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The hub device (no control) and a not-yet-run health pass degrade to shape, never to raw data."""
    hub = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, FAKE_SERIAL), loaded_entry.entry_id)
    assert hub is not None
    monkeypatch.setattr(health, "health_state", lambda _entry: None)
    monkeypatch.setattr(loaded_entry.runtime_data.session, "snapshot", lambda: None)

    entry_payload = await get_diagnostics_for_config_entry(hass, hass_client, loaded_entry)
    assert entry_payload["health"] == {"ran": False}  # unchecked, not guessed

    registry = er.async_get(hass)
    own_rows = er.async_entries_for_device(registry, hub.id, include_disabled_entities=True)
    assert own_rows  # the hub carries the entry's diagnostic entities
    # move a *disabled* row (never added to Home Assistant, so the move is
    # safe) to a second, never-loaded entry: the row stays listed for the
    # device but names another entry — the shape a takeover hand-over leaves
    # for a moment.
    other = MockConfigEntry(
        domain=DOMAIN,
        title="Other",
        data={CONF_HOST: "example.invalid"},
        version=CONFIG_ENTRY_VERSION,
        unique_id="504F94000002",
    )
    other.add_to_hass(hass)
    moved_row = next(row for row in own_rows if row.disabled_by is not None)
    registry.async_update_entity(moved_row.entity_id, config_entry_id=other.entry_id)

    payload = await get_diagnostics_for_device(hass, hass_client, loaded_entry, hub)

    assert payload["control"] is None
    assert payload["states"] == {}  # no snapshot: no states, no guesses
    assert all(row["unique_id"] != moved_row.unique_id for row in payload["entities"])  # not this entry's row
    assert payload["entities"]  # the entry's own rows are still there
    assert_clean(payload, [FAKE_SERIAL, "Test Miniserver"])


async def test_a_missing_token_validity_ships_as_relative_none(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
) -> None:
    """``valid_until`` is never shipped raw; without it the relative field is ``None``."""
    raw_valid_until = str(loaded_entry.data[CONF_TOKEN_VALID_UNTIL])
    data = {key: value for key, value in dict(loaded_entry.data).items() if key != CONF_TOKEN_VALID_UNTIL}
    hass.config_entries.async_update_entry(loaded_entry, data=data)

    payload = await get_diagnostics_for_config_entry(hass, hass_client, loaded_entry)

    assert payload["connection"]["token"]["valid_in_seconds"] is None
    assert raw_valid_until not in json.dumps(payload["config"])  # even while stored, the value was redacted


# ------------------------------------------------------------------ the serial inside ids (WP-H.1, F-2)

#: A Message Center block (the B.6 shape, synthetic) and one entry whose
#: ``entryUuid`` ends in the serial **as the device spells it inside the uuid** —
#: lower-case, while ``probe.serial`` (the entry's own spelling) is upper-case
#: ``504F94000001``. On the live box the entries end ``…-ffff<serial>`` and the
#: exact-match-only replacement left the serial in ``health/message_entries``
#: (F-2, coordinator live check 2026-11-25).
MESSAGE_CENTER: Final = P + "d151"
MESSAGE_CENTER_CHANGED: Final = P + "d152"
SERIAL_BEARING_UUID: Final = "00000000-0000-0000-0000-ffff" + FAKE_SERIAL.lower()
MC_ENTRIES: Final[dict[str, Any]] = {
    "entries": [
        {"entryUuid": SERIAL_BEARING_UUID, "severity": 1, "title": "Info", "timestamps": [1], "isHistoric": False}
    ]
}


async def test_the_serial_never_survives_in_any_spelling(  # noqa: PLR0913 - fixtures supply the scene
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loxapp3_with: Loxapp3With,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Every spelling of the serial is replaced in every string of the payload, keys included.

    The Message Center entry uuid carries the serial in the device's own
    lower-case inside ``…-ffff<serial>``; the leak (F-2) was a replacement
    that only ever matched the entry's own spelling. What ships instead is
    the placeholder inside the unchanged uuid shape.
    """
    document = loxapp3_with()
    document["messageCenter"] = {
        MESSAGE_CENTER: {
            "uuid": MESSAGE_CENTER,
            "name": "System Status",
            "uuidAction": MESSAGE_CENTER,
            "states": {"changed": MESSAGE_CENTER_CHANGED},
        }
    }

    def _answer(_command: str, _args: tuple[str, ...], _fake: Any) -> str:
        return json.dumps(MC_ENTRIES)

    harness = await loxone_harness_factory(loxone_fake_config_factory(document))
    harness.fake.add_handler(f"jdev/sps/io/{MESSAGE_CENTER}/getEntries", _answer)
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry)
    harness.push(MESSAGE_CENTER_CHANGED, 100.0)  # B.6's counter-driven fetch
    await wait_until(lambda: sum(1 for sent in harness.sent if "getEntries" in sent.command) == 1)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))  # one health pass mirrors them
    await wait_until(lambda: bool((st := health.health_state(entry)) and st.message_entries))

    payload = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert payload["health"]["message_entries"][0]["entry_uuid"] == "00000000-0000-0000-0000-ffff<serial>"
    assert_clean(payload, [FAKE_SERIAL, FAKE_SERIAL.lower()])
    assert FAKE_SERIAL.lower() not in json.dumps(payload).lower()  # the whole payload, case-insensitively


# ------------------------------------------------------------------ SECFIX-I1: what an allow-list must keep out

#: A taken-over entry's record as the adoption writes it (``compat/takeover/adopt.py``): every list names
#: entity ids or group ids, which Home Assistant builds from room, device and control names (synthetic here).
TAKEOVER_RECORD: Final[dict[str, Any]] = {
    "legacy_entry_id": "zqx-legacy-entry",
    "variant": "fork_v5",
    "phase": "done",
    "review_closed": True,
    "adopted_at": "2026-12-01T10:00:00+00:00",
    "ha_version": "2026.11.0",
    "dropped_options": "",
    "dropped_groups": {"group.loxone_zqxbedroom": ["light.zqxbedroom_anna", "light.zqxbedroom_bob"]},
    "not_moved": ["light.zqxattic_anna: device has child devices"],
    "collisions": ["light.zqxhall_anna: removed, the taken-over record continued in its place"],
    "not_continued": ["sensor.zqxcellar_anna: no_plan_row"],
}


async def test_the_takeover_record_ships_as_counts_never_as_entity_ids(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
) -> None:
    """SI-1: a taken-over entry's stored lists, and any key the allow-list does not know, stay home.

    The review is closed in this record: submitting it keeps the lists in ``entry.data``.
    """
    hass.config_entries.async_update_entry(
        loaded_entry,
        data={**loaded_entry.data, "takeover": TAKEOVER_RECORD, "zqx_future_key": "zqx-future-value"},
    )

    payload = await get_diagnostics_for_config_entry(hass, hass_client, loaded_entry)

    client_uuid = str(loaded_entry.data["client_uuid"])
    assert_clean(payload, ["zqx", client_uuid])
    assert set(payload["config"]["data"]) == {"port", "ssl"}  # verify_ssl ships too, when it is stored
    assert payload["config"]["takeover"] == {
        "phase": "done",
        "variant": "fork_v5",
        "review_closed": True,
        "legacy_compat": True,
        "counts": {"collisions": 1, "dropped_groups": 1, "not_continued": 1, "not_moved": 1},
    }


#: The hardware address of the Miniserver a project was *created* on, in the tail of its uuids (synthetic).
FOREIGN_MAC: Final = "504f94abcdef"
OTHER_MAC: Final = "504f94fedcba"


def _add_rows(hass: HomeAssistant, entry: MockConfigEntry, device: dr.DeviceEntry, *unique_ids: str) -> None:
    """Registry rows of the entry that its plan does not know: what a takeover or a hardware swap leaves."""
    for unique_id in unique_ids:
        er.async_get(hass).async_get_or_create(
            "sensor",
            DOMAIN,
            unique_id,
            config_entry=entry,
            device_id=device.id,
            disabled_by=er.RegistryEntryDisabler.USER,
        )


async def test_every_hardware_address_inside_a_uuid_is_replaced_consistently(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
) -> None:
    """SI-3: a copied project's uuids carry another box's MAC; one stand-in per address, shape kept."""
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, KEYPAD), loaded_entry.entry_id)
    assert device is not None
    _add_rows(
        hass,
        loaded_entry,
        device,
        f"1b2c3d4e-0001-0002-ffff{FOREIGN_MAC}",
        f"1b2c3d4e-0001-0003-ffff{FOREIGN_MAC.upper()}",
        f"1b2c3d4e-0001-0004-ffff{OTHER_MAC}",
        f"1b2c3d4e-0001-0005-ffff{FAKE_SERIAL.lower()}",
    )

    payload = await get_diagnostics_for_device(hass, hass_client, loaded_entry, device)

    assert [row["unique_id"] for row in payload["entities"] if row["unique_id"].startswith("1b2c")] == [
        "1b2c3d4e-0001-0002-ffff<hardware-id-1>",
        "1b2c3d4e-0001-0003-ffff<hardware-id-1>",
        "1b2c3d4e-0001-0004-ffff<hardware-id-2>",
        "1b2c3d4e-0001-0005-ffff<serial>",
    ]
    rendered = json.dumps(payload).lower()
    assert FOREIGN_MAC not in rendered
    assert OTHER_MAC not in rendered


async def test_the_serial_of_a_previous_hub_is_replaced_and_its_registry_rows_stay(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
) -> None:
    """A takeover keeps ids verbatim, so a box swapped before it leaves its serial in them (storage-layout.md §4)."""
    registry = dr.async_get(hass)
    hub = registry.async_get_device_by_identifier((DOMAIN, FAKE_SERIAL), loaded_entry.entry_id)
    assert hub is not None
    prior = FOREIGN_MAC.upper()
    colons = ":".join(OTHER_MAC[at : at + 2] for at in range(0, 12, 2))
    identifiers = {*hub.identifiers, (DOMAIN, prior), (DOMAIN, colons)}
    hub = registry.async_update_device(hub.id, new_identifiers=identifiers)
    assert hub is not None
    retained = {f"{prior}-loxone_traffic_inbound", f"{colons}-loxone_software_version_uuid"}
    _add_rows(hass, loaded_entry, hub, *retained)

    payload = await get_diagnostics_for_device(hass, hass_client, loaded_entry, hub)

    rendered = json.dumps(payload).lower()
    for address in (FOREIGN_MAC, OTHER_MAC, colons):
        assert address not in rendered
    assert len(payload["device"]["identifiers"]) == 3
    assert f"{DOMAIN}:<serial>" in payload["device"]["identifiers"]
    rows = [row["unique_id"] for row in payload["entities"] if row["unique_id"].startswith("<hardware-id-")]
    assert sorted(row.split(">-")[1] for row in rows) == ["loxone_software_version_uuid", "loxone_traffic_inbound"]

    kept = registry.async_get(hub.id)
    assert kept is not None
    assert kept.identifiers == identifiers
    ids = {
        row.unique_id for row in er.async_entries_for_device(er.async_get(hass), hub.id, include_disabled_entities=True)
    }
    assert retained <= ids


async def test_options_ship_as_known_switches_and_counts(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
) -> None:
    """An option nobody listed stays home, in the entry's own options and in an entity's."""
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={
            "generate_scenes": False,
            "fan_override_duration": 120,
            "excluded": {"rooms": ["zqx-room-1", "zqx-room-2"], "types": ["ZqxType"], "zqx_part": ["zqx"]},
            "zqx_future_option": "zqx-future-value",
        },
    )
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, KEYPAD), loaded_entry.entry_id)
    assert device is not None
    registry = er.async_get(hass)
    row = next(iter(er.async_entries_for_device(registry, device.id)))
    registry.async_update_entity_options(row.entity_id, "cloud.zqxassistant", {"account": "zqx-account-7788"})

    entry_payload = await get_diagnostics_for_config_entry(hass, hass_client, loaded_entry)
    device_payload = await get_diagnostics_for_device(hass, hass_client, loaded_entry, device)

    assert entry_payload["config"]["options"] == {
        "generate_scenes": False,
        "fan_override_duration": 120,
        "excluded": {"controls": 0, "rooms": 2, "types": 1},
    }
    assert "zqx" not in json.dumps(entry_payload).lower()
    counts = {item["unique_id"]: item["option_count"] for item in device_payload["entities"]}
    assert counts[row.unique_id] == 1
    assert sum(counts.values()) == 1
    assert all("options" not in item for item in device_payload["entities"])
    assert "zqx" not in json.dumps(device_payload).lower()


async def test_device_diagnostics_leave_foreign_identifiers_out(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loaded_entry: MockConfigEntry,
) -> None:
    """NEW-5: a taken-over device keeps other domains' identifiers in the registry, not in the download."""
    registry = dr.async_get(hass)
    device = registry.async_get_device_by_identifier((DOMAIN, KEYPAD), loaded_entry.entry_id)
    assert device is not None
    foreign = ("zqxdomain", "zqx-foreign-account-7788")
    device = registry.async_update_device(device.id, new_identifiers={*device.identifiers, foreign})
    assert device is not None

    payload = await get_diagnostics_for_device(hass, hass_client, loaded_entry, device)

    assert payload["device"]["identifiers"] == [f"{DOMAIN}:{KEYPAD}"]
    assert_clean(payload, ["zqx"])
    kept = registry.async_get(device.id)
    assert kept is not None
    assert foreign in kept.identifiers  # the registry itself is untouched
