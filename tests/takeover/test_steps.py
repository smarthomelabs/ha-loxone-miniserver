"""The takeover config-flow steps (WP-C.2), end to end on the real ``hass``.

Every flow runs against the library's fake Miniserver (``loxone_harness``) and
the stored-installation fixtures of ``tests/fixtures/takeover/`` booted through
core's own loading code (``hass_storage`` + ``load_registries=False`` + the
``boot`` fixture, WP-C.1). The stored legacy entries start at
``miniserver-one.invalid``; each test retargets one to the fake's
``127.0.0.1`` port through ``hass.config_entries.async_update_entry`` — the
same core call a user's stored data already went through, never a patched Home
Assistant API. All names, addresses, serials and passwords are synthetic
(AGENTS.md rule 2).
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final, cast
from unittest.mock import AsyncMock, patch

import probatio
import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver._core import config_flow
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_MERGED_ENTRY,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_KEY_VARIANT,
    TAKEOVER_PHASE_PENDING,
)
from custom_components.loxone_miniserver.compat.takeover.flow import _VARIANT_LABELS, TakeoverFlowMixin
from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN, Variant
from custom_components.loxone_miniserver.const import (
    CONF_ALARM_CODE_FORMAT,
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    CONF_GENERATE_SCENES,
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DOMAIN,
    TOKEN_DATA_KEYS,
)
from homeassistant.config_entries import (
    SOURCE_DHCP,
    SOURCE_INTEGRATION_DISCOVERY,
    SOURCE_USER,
    ConfigEntryDisabler,
    ConfigEntryState,
)
from homeassistant.data_entry_flow import AbortFlow, FlowResultType
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from tests.config_flow.conftest import address, marker
from tests.quality_scale import checks
from tests.quality_scale.rulefile import EN_JSON
from tests.takeover.conftest import EXPECTED

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterator

    from aioloxone.testing import MiniserverHarness
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

pytestmark = [
    pytest.mark.usefixtures("mock_setup_entry"),
    # the boot fixture loads the stored entries and registries itself (WP-C.1 conftest)
    pytest.mark.parametrize("load_registries", [False]),
]


@pytest.fixture
def mock_setup_entry() -> Iterator[AsyncMock]:
    """Replace the integration's entry setup and unload with no-ops (2026.11 style, ``return_value=None``)."""
    with (
        patch("custom_components.loxone_miniserver.async_setup_entry", return_value=None) as setup,
        patch("custom_components.loxone_miniserver.async_unload_entry", return_value=None),
    ):
        yield setup


def retarget(hass: HomeAssistant, entry: ConfigEntry, harness: MiniserverHarness) -> None:
    """Point *entry* at the fake Miniserver through core's own update call.

    v5 keeps its connection data in ``data``, v4 and older in ``options``
    (``storage-layout.md`` §1) — the same split the reader resolves.
    """
    where = address(harness)
    stored = entry.data if entry.version == 5 else entry.options
    values = {
        **stored,
        CONF_HOST: where.host,
        CONF_PORT: where.port,
        CONF_PASSWORD: harness.fake.config.credential,
    }
    if entry.version == 5:
        hass.config_entries.async_update_entry(entry, data=values)
    else:
        hass.config_entries.async_update_entry(entry, options=values)


async def flush_registry_cleanup(hass: HomeAssistant) -> None:
    """Drain the device registry's cleanup debouncer after removing an entry.

    Removing a config entry deletes its entities, which arms a 10 s debounced
    cleanup (``device_registry.CLEANUP_DELAY``); that cleanup emits registry
    events and re-arms itself once. Both rounds are fired here (15 s of slack,
    and the boundary second is skipped) so no timer lingers at teardown.
    """
    await hass.async_block_till_done()
    for _ in range(2):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=15))
        await hass.async_block_till_done()


async def start_menu(hass: HomeAssistant) -> dict[str, Any]:
    """Start the user flow and follow the menu into ``takeover_select``."""
    result: dict[str, Any] = dict(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}))
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "user"
    assert result["menu_options"] == ["setup", "takeover_select"]
    return dict(await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "takeover_select"}))


async def configure(hass: HomeAssistant, flow_id: str, data: dict[str, Any] | None) -> dict[str, Any]:
    """Submit *data* to the flow's current step."""
    return dict(await hass.config_entries.flow.async_configure(flow_id, data))


async def to_select(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    """Select the legacy entry *entry_id* and return the next step's result.

    No Miniserver is contacted for this: the pick itself is pure registry
    reading; validation belongs to the confirm step.
    """
    result = await start_menu(hass)
    assert result["step_id"] == "takeover_select"
    return await configure(hass, result["flow_id"], {"legacy_entry": entry_id})


def selector(result: dict[str, Any], name: str) -> Any:
    """The selector instance validating field *name* of a form result."""
    schema = result["data_schema"].schema
    return next(value for key, value in schema.items() if getattr(key, "schema", key) == name)


def form_fields(result: dict[str, Any]) -> list[dict[str, Any]]:
    """The form's serialized fields exactly as the flow manager sends them to the frontend."""
    return cast(
        "list[dict[str, Any]]",
        probatio.to_field_list(result["data_schema"], custom_serializer=cv.custom_serializer),
    )


def taken_over_record(legacy_entry_id: str) -> dict[str, str]:
    """A ``data.takeover`` record as C.2 writes it (phase ``pending``)."""
    return {
        TAKEOVER_KEY_LEGACY_ENTRY_ID: legacy_entry_id,
        TAKEOVER_KEY_VARIANT: "legacy_v5",
        TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_PENDING,
    }


# --------------------------------------------------------------------- the menu and the pick


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_stored_legacy_entry_turns_the_user_step_into_a_menu(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
) -> None:
    """``_takeover_available()`` is the reader's answer: one stored legacy entry, one menu."""
    await boot(legacy_storage)

    result: dict[str, Any] = dict(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}))

    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "user"
    assert result["menu_options"] == ["setup", "takeover_select"]


@pytest.mark.parametrize("legacy_storage", ["two_miniservers"], indirect=True)
async def test_select_lists_every_legacy_entry_with_title_address_and_variant(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
) -> None:
    """Two stored Miniservers, two options (R8 §2.3: title, host, variant label)."""
    await boot(legacy_storage)

    result = await start_menu(hass)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_select"
    options = selector(result, "legacy_entry").config["options"]
    assert [option["value"] for option in options] == ["legacy-v5", "legacy-v5-two"]
    labels = [option["label"] for option in options]
    assert labels == [
        f"PyLoxone (miniserver-one.invalid) (miniserver-one.invalid:8080) - {_VARIANT_LABELS[Variant('legacy_v5')]}",
        f"PyLoxone (miniserver-two.invalid) (miniserver-two.invalid:8080) - {_VARIANT_LABELS[Variant('legacy_v5')]}",
    ]
    assert "already taken over" not in "".join(labels)


@pytest.mark.parametrize("legacy_storage", ["two_miniservers"], indirect=True)
async def test_select_marks_an_already_taken_over_entry(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
) -> None:
    """A legacy entry another entry's ``takeover`` record names is listed as unavailable (the card's rule)."""
    await boot(legacy_storage)
    MockConfigEntry(
        domain=DOMAIN,
        title="Taken over",
        unique_id="504F94000001",
        data={CONF_HOST: "192.0.2.9", CONF_PORT: 80, TAKEOVER_DATA_KEY: taken_over_record("legacy-v5")},
    ).add_to_hass(hass)

    result = await start_menu(hass)

    options = selector(result, "legacy_entry").config["options"]
    by_id = {option["value"]: option["label"] for option in options}
    assert by_id["legacy-v5"].endswith("(already taken over)")
    assert "already taken over" not in by_id["legacy-v5-two"]


# --------------------------------------------------------------- end to end, per variant

#: How many connection attempts the "this address is dead" fault refuses. High
#: enough that no validate in these tests can exhaust it: the identity probe
#: spends the library's §3.3 budget (three tries, each of which aiohttp may redial
#: once), so a count calibrated to a single attempt would let the last one through.
DEAD_ADDRESS: Final = 1000

#: The fixture each full-path run takes over, and the options its carried-over
#: table entry must produce (``storage-layout.md`` §1: a version-1 migrant's
#: ``true`` stays ``true``; missing keys read as their documented defaults).
FULL_PATH: dict[str, dict[str, Any]] = {
    "legacy_v5": {
        "entry_id": "legacy-v5",
        "options": {
            CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: False,
            CONF_GENERATE_SCENES: True,
            CONF_ALARM_CODE_FORMAT: "text",
        },
    },
    "upstream_v4": {
        "entry_id": "legacy-upstream-v4",
        "options": {
            CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: True,
            CONF_GENERATE_SCENES: True,
            CONF_ALARM_CODE_FORMAT: "number",
        },
    },
}


@pytest.mark.parametrize("legacy_storage", list(FULL_PATH), indirect=True)
async def test_takeover_creates_the_entry_and_disables_the_legacy_one(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """menu → select → confirm → create: copied credentials, no token, carried options, legacy ``disabled_by=USER``."""
    await boot(legacy_storage)
    variant, case = _variant_and_case(legacy_storage)
    legacy = hass.config_entries.async_get_entry(case["entry_id"])
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)

    result = await to_select(hass, case["entry_id"])

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_confirm"
    placeholders = result["description_placeholders"]
    assert placeholders["title"] == legacy.title
    assert placeholders["variant"] == _VARIANT_LABELS[Variant(variant)]
    assert placeholders["entities"] == str(EXPECTED[variant]["entities"])
    assert placeholders["devices"] == str(EXPECTED[variant]["devices"])
    assert placeholders["findings"] == "0"  # C.5 replaced the stub: the dry run answers for real

    disabled_at_claim: list[Any] = []
    real_claim = TakeoverFlowMixin._async_takeover_claim  # noqa: SLF001 - the order is only observable inside the step

    async def spy_claim(self: TakeoverFlowMixin) -> None:
        disabled_at_claim.append(legacy.disabled_by)
        await real_claim(self)

    # the card's order, read at the moment it matters: the claim that precedes
    # the create runs after the disable, so the legacy entities have left the
    # entity sources before anything new is created (R8 §2.1)
    with patch.object(TakeoverFlowMixin, "_async_takeover_claim", spy_claim):
        result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert disabled_at_claim == [ConfigEntryDisabler.USER]
    entry = result["result"]
    config = loxone_harness.fake.config
    where = address(loxone_harness)
    assert entry.unique_id == config.serial
    assert entry.title == config.device_name
    assert entry.data == {
        CONF_HOST: where.host,
        CONF_PORT: where.port,
        CONF_USERNAME: config.username,
        CONF_PASSWORD: config.credential,
        CONF_VERIFY_SSL: True,
        TAKEOVER_DATA_KEY: {
            TAKEOVER_KEY_LEGACY_ENTRY_ID: case["entry_id"],
            TAKEOVER_KEY_VARIANT: variant,
            TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_PENDING,
        },
    }
    assert not set(entry.data) & TOKEN_DATA_KEYS  # the token is never copied (storage-layout.md §1)
    assert entry.options == case["options"]  # exactly the carried-over table, dropped keys absent
    assert legacy.disabled_by is ConfigEntryDisabler.USER
    assert legacy.state is ConfigEntryState.NOT_LOADED
    assert legacy.entry_id in {e.entry_id for e in hass.config_entries.async_entries(LEGACY_DOMAIN)}


def _variant_and_case(legacy_storage: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Return ``(variant name, case)`` of the parameterised full-path variant."""
    variant = next(name for name, case in FULL_PATH.items() if case["entry_id"] in _entry_ids(legacy_storage))
    return variant, FULL_PATH[variant]


def _entry_ids(storage: dict[str, Any]) -> set[str]:
    return {entry["entry_id"] for entry in storage["core.config_entries"]["data"]["entries"]}


# ------------------------------------------------------------------- refusals and errors


@pytest.mark.parametrize("legacy_storage", ["smartmacherei"], indirect=True)
async def test_the_smartmacherei_distribution_is_refused(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
) -> None:
    """smartmacherei is refused with its translated abort, nothing connected, nothing changed (R8 §2.3)."""
    await boot(legacy_storage)

    result = await to_select(hass, "legacy-smartmacherei")  # no connect happens before the refusal

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "smartmacherei_not_supported"
    refused = hass.config_entries.async_get_entry("legacy-smartmacherei")
    assert refused is not None
    assert refused.disabled_by is None
    assert hass.config_entries.async_entries(DOMAIN) == []


@pytest.mark.parametrize("legacy_storage", ["upstream_v4"], indirect=True)
async def test_smartmacherei_markers_appearing_while_the_confirm_form_is_open_are_refused(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The submit re-reads the variant too: markers added while the form stood open still refuse, before any disable."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-upstream-v4")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    result = await to_select(hass, "legacy-upstream-v4")
    assert result["step_id"] == "takeover_confirm"

    hass.config_entries.async_update_entry(
        legacy, options={**legacy.options, "udp_port": 7090, "auto_configure_udp": True}
    )
    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "smartmacherei_not_supported"
    assert legacy.disabled_by is None
    assert hass.config_entries.async_entries(DOMAIN) == []


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_legacy_shape_the_takeover_does_not_know_is_refused(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
) -> None:
    """An entry version above 5 is refused whole like smartmacherei — nothing is taken over blind (review 11)."""
    await boot(legacy_storage)
    MockConfigEntry(
        domain=LEGACY_DOMAIN,
        entry_id="legacy-v9",
        version=9,
        title="Future fork",
        options={CONF_HOST: "miniserver-future.invalid", CONF_PORT: 80, CONF_USERNAME: "test", CONF_PASSWORD: "test"},
    ).add_to_hass(hass)

    result = await to_select(hass, "legacy-v9")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unknown_variant_not_supported"
    assert hass.config_entries.async_entries(DOMAIN) == []  # nothing was created
    refused = hass.config_entries.async_get_entry("legacy-v9")
    assert refused is not None
    assert refused.disabled_by is None  # and nothing was touched


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_wrong_password_shows_the_credentials_form_and_every_try_recovers(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Wrong stored password: the form (user name pre-filled, password not) shows ``invalid_auth``; tries recover."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    where = address(loxone_harness)
    hass.config_entries.async_update_entry(legacy, data={**legacy.data, CONF_HOST: where.host, CONF_PORT: where.port})

    result = await to_select(hass, "legacy-v5")

    assert result["step_id"] == "takeover_credentials"
    assert result["errors"] == {"base": "invalid_auth"}
    assert result["description_placeholders"] is not None
    assert marker(result, CONF_USERNAME).default() == "test"
    # the stored password is never a form default: it never leaves the server as a value (review 5)
    assert marker(result, CONF_PASSWORD).default is probatio.UNDEFINED
    field_names = {field["name"] for field in form_fields(result)}
    assert CONF_HOST not in field_names  # host and port only join the form on a connection error

    result = await configure(hass, result["flow_id"], {CONF_USERNAME: "test", CONF_PASSWORD: "still-wrong"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_credentials"
    assert result["errors"] == {"base": "invalid_auth"}

    result = await configure(hass, result["flow_id"], {CONF_USERNAME: "test", CONF_PASSWORD: "test"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_confirm"

    result = await configure(hass, result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert legacy.disabled_by is ConfigEntryDisabler.USER


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_unreachable_host_shows_cannot_connect_and_recovers(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A Miniserver that stops answering lands on the credentials form with ``cannot_connect``, then recovers."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    loxone_harness.inject(Fault.HTTP_STATUS, code=500, path="/jdev/cfg/apiKey")

    result = await to_select(hass, "legacy-v5")

    assert result["step_id"] == "takeover_credentials"
    assert result["errors"] == {"base": "cannot_connect"}

    loxone_harness.fake.clear_faults()
    result = await configure(hass, result["flow_id"], {CONF_USERNAME: "test", CONF_PASSWORD: "test"})
    assert result["step_id"] == "takeover_confirm"
    result = await configure(hass, result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_empty_password_keeps_the_stored_one_and_the_form_never_defaults_it(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """No password default reaches the browser; a key-less (frontend) submit keeps the stored one (review 5, r2-1)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    where = address(loxone_harness)
    loxone_harness.inject(Fault.HTTP_STATUS, code=500, path="/jdev/cfg/apiKey")
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_credentials"

    fields = form_fields(result)
    password_field = next(field for field in fields if field["name"] == CONF_PASSWORD)
    assert "default" not in password_field
    # no suggested_value anywhere on the form: the stored secret never leaves
    # the server as a form value, in any spelling (review r2-3)
    assert "suggested_value" not in json.dumps(password_field)
    assert "suggested_value" not in json.dumps(fields)
    # the description placeholders carry no secret either (only title/host/serial)
    assert "suggested_value" not in json.dumps({key: value for key, value in result.items() if key != "data_schema"})
    # the 2026.11 frontend will not submit a required field while it is empty
    # ("not all required fields") — only required:False lets the user leave it
    assert password_field["required"] is False
    assert next(field for field in fields if field["name"] == CONF_USERNAME)["default"] == "test"

    loxone_harness.fake.clear_faults()
    # exactly what the frontend sends when the field was never touched: the key
    # is absent, not empty (review r2-1)
    result = await configure(
        hass, result["flow_id"], {CONF_HOST: where.host, CONF_PORT: where.port, CONF_USERNAME: "test"}
    )
    assert result["step_id"] == "takeover_confirm"
    result = await configure(hass, result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_PASSWORD] == loxone_harness.fake.config.credential


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_http_flow_api_never_serialises_the_stored_password(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
) -> None:
    """Every body HA's own flow HTTP API returns about a takeover flow is free of the stored secret (review r2-3)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    secret = f"kept-{loxone_harness.fake.config.credential}"  # stored and wrong: lands on the form
    hass.config_entries.async_update_entry(legacy, data={**legacy.data, CONF_PASSWORD: secret})
    assert await async_setup_component(hass, "config", {})
    client = await hass_client()

    bodies: list[str] = []
    response = await client.post("/api/config/config_entries/flow", json={"handler": DOMAIN})
    bodies.append(await response.text())
    flow_id = (await response.json())["flow_id"]
    response = await client.post(f"/api/config/config_entries/flow/{flow_id}", json={"next_step_id": "takeover_select"})
    bodies.append(await response.text())
    response = await client.post(f"/api/config/config_entries/flow/{flow_id}", json={"legacy_entry": "legacy-v5"})
    bodies.append(await response.text())
    assert (await response.json())["step_id"] == "takeover_credentials"  # the form the secret must never reach
    response = await client.get(f"/api/config/config_entries/flow/{flow_id}")
    bodies.append(await response.text())
    bodies.append(repr(hass.config_entries.flow.async_progress()))
    for body in bodies:
        assert secret not in body


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_connection_error_lets_the_user_correct_host_and_port_on_the_form(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: Any,
) -> None:
    """cannot_connect is no dead end: the form offers host and port, and each error keeps its own text (review 6)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    stale = await loxone_harness_factory(loxone_harness.fake.config)  # the same Miniserver's shape, another address
    stale_where = address(stale)
    where = address(loxone_harness)
    hass.config_entries.async_update_entry(
        legacy,
        data={**legacy.data, CONF_HOST: stale_where.host, CONF_PORT: stale_where.port},
    )
    stale.inject(Fault.REFUSE_CONNECTIONS, count=DEAD_ADDRESS)  # the Miniserver moved; the stored address stays dead

    result = await to_select(hass, "legacy-v5")

    assert result["step_id"] == "takeover_credentials"
    assert result["errors"] == {"base": "cannot_connect"}
    field_names = {field["name"] for field in form_fields(result)}
    assert {CONF_HOST, CONF_PORT} <= field_names
    en = json.loads(EN_JSON.read_text(encoding="utf-8"))
    assert "Could not connect" in en["config"]["error"]["cannot_connect"]
    assert "refused the user name or password" in en["config"]["error"]["invalid_auth"]

    result = await configure(
        hass,
        result["flow_id"],
        {
            CONF_HOST: where.host,
            CONF_PORT: where.port,
            CONF_USERNAME: "test",
            CONF_PASSWORD: loxone_harness.fake.config.credential,
        },
    )
    assert result["step_id"] == "takeover_confirm"
    result = await configure(hass, result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_HOST] == where.host  # the corrected address is what gets stored
    assert result["result"].data[CONF_PORT] == where.port


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_corrected_address_requires_a_typed_password_and_sends_the_stored_one_nowhere(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: Any,
) -> None:
    """After a corrected address the password is required; the stored secret never goes there (review r2-2)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    # the same Miniserver at its new address: same serial, same credentials —
    # were the stored secret sent there, it would authenticate and be taken over
    moved = await loxone_harness_factory(loxone_harness.fake.config)
    moved_where = address(moved)
    loxone_harness.inject(Fault.REFUSE_CONNECTIONS, count=DEAD_ADDRESS)  # the old address is dead

    result = await to_select(hass, "legacy-v5")
    assert result["errors"] == {"base": "cannot_connect"}

    # the user submits the form once without touching anything: still the
    # stored address, so the empty password may keep the stored one — this
    # must not later read as "a password was typed in this flow"
    result = await configure(hass, result["flow_id"], {CONF_USERNAME: "test"})
    assert result["errors"] == {"base": "cannot_connect"}

    # the user corrects the address and again does not touch the password field
    # — exactly the key-less submit the 2026.11 frontend makes (review r2-1)
    result = await configure(
        hass,
        result["flow_id"],
        {CONF_HOST: moved_where.host, CONF_PORT: moved_where.port, CONF_USERNAME: "test"},
    )
    assert result["step_id"] == "takeover_credentials"
    assert result["errors"] == {CONF_PASSWORD: "password_required"}
    en = json.loads(EN_JSON.read_text(encoding="utf-8"))
    assert en["config"]["error"]["password_required"]  # it has its own translated text
    names = {field["name"] for field in form_fields(result)}
    assert {CONF_HOST, CONF_PORT} <= names  # the address stays editable under the error
    await hass.async_block_till_done()
    assert moved.fake.issued_tokens == ()  # not one login attempt reached the typed address
    assert legacy.disabled_by is None
    assert list(hass.config_entries.async_entries(DOMAIN)) == []  # no new entry either

    # typing the password for that address is the way through
    result = await configure(
        hass,
        result["flow_id"],
        {
            CONF_HOST: moved_where.host,
            CONF_PORT: moved_where.port,
            CONF_USERNAME: "test",
            CONF_PASSWORD: loxone_harness.fake.config.credential,
        },
    )
    assert result["step_id"] == "takeover_confirm"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_miniserver_answering_with_another_serial_is_refused(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: Any,
) -> None:
    """A host answering as another Miniserver is refused: nothing created, the legacy entry untouched (review r2-2)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    where = address(loxone_harness)
    stale = await loxone_harness_factory(loxone_harness.fake.config)  # the stored address, now dead
    stale_where = address(stale)
    # another Miniserver the user might type: it shares the credentials and
    # would take the takeover if the serial were not checked
    other = await loxone_harness_factory(dataclasses.replace(loxone_harness.fake.config, serial="504F94FFFFFF"))
    other_where = address(other)
    hass.config_entries.async_update_entry(
        legacy, data={**legacy.data, CONF_HOST: stale_where.host, CONF_PORT: stale_where.port}
    )
    stale.inject(Fault.REFUSE_CONNECTIONS, count=DEAD_ADDRESS)
    before = dict(legacy.data)

    result = await to_select(hass, "legacy-v5")
    assert result["errors"] == {"base": "cannot_connect"}

    # the user corrects to the wrong box *and* types its password: the sign-in
    # succeeds — only the serial can refuse it
    result = await configure(
        hass,
        result["flow_id"],
        {
            CONF_HOST: other_where.host,
            CONF_PORT: other_where.port,
            CONF_USERNAME: "test",
            CONF_PASSWORD: loxone_harness.fake.config.credential,
        },
    )
    assert result["step_id"] == "takeover_credentials"
    assert result["errors"] == {"base": "different_miniserver"}
    en = json.loads(EN_JSON.read_text(encoding="utf-8"))
    assert en["config"]["error"]["different_miniserver"].format(host="placeholder")  # the {host} placeholder renders
    names = {field["name"] for field in form_fields(result)}
    assert {CONF_HOST, CONF_PORT} <= names  # correcting the address is what the form must allow
    assert other.fake.issued_tokens  # the refusal came from the serial, not from a failed login
    assert legacy.disabled_by is None
    assert legacy.data == before  # the legacy entry is untouched
    assert list(hass.config_entries.async_entries(DOMAIN)) == []  # nothing was created

    # the right address still works
    result = await configure(
        hass,
        result["flow_id"],
        {
            CONF_HOST: where.host,
            CONF_PORT: where.port,
            CONF_USERNAME: "test",
            CONF_PASSWORD: loxone_harness.fake.config.credential,
        },
    )
    assert result["step_id"] == "takeover_confirm"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_probe_without_serial_aborts(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """``no_serial`` (raised inside B.4's validation) is not a conflict: the takeover flow lets it abort."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    loxone_harness.fake.add_handler("jdev/cfg/apiKey", lambda *_: "{'version': '17.0.0.0'}")

    result = await to_select(hass, "legacy-v5")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_serial"
    assert legacy.disabled_by is None


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_legacy_entry_removed_while_the_confirm_form_is_open_aborts(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The submit re-check reads the stored entry again: removed means abort, nothing disabled."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_confirm"

    await hass.config_entries.async_remove("legacy-v5")
    await flush_registry_cleanup(hass)
    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "legacy_entry_missing"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_legacy_entry_removed_while_the_credentials_form_is_open_aborts(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Every takeover step re-reads the legacy entry, not just the confirm one."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    where = address(loxone_harness)
    hass.config_entries.async_update_entry(legacy, data={**legacy.data, CONF_HOST: where.host, CONF_PORT: where.port})
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_credentials"

    await hass.config_entries.async_remove("legacy-v5")
    await flush_registry_cleanup(hass)
    result = await configure(hass, result["flow_id"], {CONF_USERNAME: "test", CONF_PASSWORD: "test"})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "legacy_entry_missing"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_conflict_appearing_on_the_credentials_form_offers_the_merge(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Correcting the password re-runs the whole decision: a serial claimed in between lands on the merge offer."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    where = address(loxone_harness)
    hass.config_entries.async_update_entry(legacy, data={**legacy.data, CONF_HOST: where.host, CONF_PORT: where.port})
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_credentials"
    MockConfigEntry(
        domain=DOMAIN,
        title="Added meanwhile",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.11", CONF_PORT: 80},
    ).add_to_hass(hass)

    result = await configure(hass, result["flow_id"], {CONF_USERNAME: "test", CONF_PASSWORD: "test"})

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_merge"


# ----------------------------------------------------------------------- conflict paths


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_merge_records_the_takeover_disables_the_legacy_entry_and_reloads(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    mock_setup_entry: AsyncMock,
) -> None:
    """Merge path (R8 §2.3): record, disable, reload the existing entry, then abort ``takeover_merged``."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    existing = MockConfigEntry(
        domain=DOMAIN,
        title="Fresh Miniserver",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.9", CONF_PORT: 80, CONF_USERNAME: "test", CONF_PASSWORD: "test"},
    )
    existing.add_to_hass(hass)
    await hass.config_entries.async_setup(existing.entry_id)
    assert existing.state is ConfigEntryState.LOADED
    mock_setup_entry.reset_mock()

    result = await to_select(hass, "legacy-v5")

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_merge"
    assert result["description_placeholders"]["entry_title"] == "Fresh Miniserver"

    shown_again = await configure(hass, result["flow_id"], None)
    assert shown_again["type"] is FlowResultType.FORM
    assert shown_again["step_id"] == "takeover_merge"

    disabled_at_setup: list[Any] = []
    mock_setup_entry.side_effect = lambda *_args: disabled_at_setup.append(legacy.disabled_by)

    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "takeover_merged"  # its own success text, not "already configured" (review 8)
    assert existing.data[TAKEOVER_DATA_KEY] == {
        TAKEOVER_KEY_LEGACY_ENTRY_ID: "legacy-v5",
        TAKEOVER_KEY_VARIANT: "legacy_v5",
        TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_PENDING,
        TAKEOVER_KEY_MERGED_ENTRY: "true",  # Q4: this entry predates the takeover, so a rollback keeps it
    }
    assert existing.data[CONF_HOST] == "192.0.2.9"  # the merge never touches the entry's own connection data
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1  # no second entry
    assert legacy.disabled_by is ConfigEntryDisabler.USER
    assert legacy.state is ConfigEntryState.NOT_LOADED
    mock_setup_entry.assert_awaited_once()  # the reload the card orders, after the disable
    # the order itself: when the existing entry was set up again, the legacy entry was disabled already
    assert disabled_at_setup == [ConfigEntryDisabler.USER]


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_merge_whose_reload_reports_failure_keeps_the_record_and_claims_no_more(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    mock_setup_entry: AsyncMock,
) -> None:
    """A False reload claims no completed reload: the record stays pending for the retry (review r2-6)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    existing = MockConfigEntry(
        domain=DOMAIN,
        title="Fresh Miniserver",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.9", CONF_PORT: 80},
    )
    existing.add_to_hass(hass)
    await hass.config_entries.async_setup(existing.entry_id)
    mock_setup_entry.reset_mock()
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_merge"

    with patch.object(hass.config_entries, "async_reload", return_value=False) as reload:
        result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "takeover_merged"
    # the disable of the legacy entry reloads through the same call; the
    # merge's own reload is the one aimed at the existing entry
    assert [c.args for c in reload.await_args_list if c.args == (existing.entry_id,)] == [(existing.entry_id,)]
    # not undone: Home Assistant retries the NotReady entry itself and C.3's
    # adoption runs at the next successful setup — undoing here would race
    mock_setup_entry.assert_not_awaited()
    assert existing.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_PENDING
    assert legacy.disabled_by is ConfigEntryDisabler.USER
    en = json.loads(EN_JSON.read_text(encoding="utf-8"))
    assert "was reloaded" not in en["config"]["abort"]["takeover_merged"]  # the text claims no completed reload


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_re_rendering_a_takeover_form_after_the_legacy_entry_vanished_aborts(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Re-showing confirm or merge (``user_input`` ``None``) after the stored entry is gone aborts like a submit."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_confirm"
    await hass.config_entries.async_remove("legacy-v5")
    await flush_registry_cleanup(hass)

    result = await configure(hass, result["flow_id"], None)  # a re-render, not a submit

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "legacy_entry_missing"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_merging_a_legacy_entry_removed_before_a_re_render_aborts(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The merge step's re-render re-reads the stored entry too."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    MockConfigEntry(
        domain=DOMAIN,
        title="Fresh Miniserver",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.9", CONF_PORT: 80},
    ).add_to_hass(hass)
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_merge"
    await hass.config_entries.async_remove("legacy-v5")
    await flush_registry_cleanup(hass)

    result = await configure(hass, result["flow_id"], None)  # a re-render, not a submit

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "legacy_entry_missing"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_merging_a_legacy_entry_that_disappeared_aborts(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The merge submit re-reads the legacy entry too: gone means abort with nothing written."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    MockConfigEntry(
        domain=DOMAIN,
        title="Fresh Miniserver",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.9", CONF_PORT: 80},
    ).add_to_hass(hass)
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_merge"

    await hass.config_entries.async_remove("legacy-v5")
    await flush_registry_cleanup(hass)
    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "legacy_entry_missing"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_vanished_merge_target_re_runs_the_decision(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """When the merge target is removed while its offer is open, the flow re-validates and offers a plain create."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    existing = MockConfigEntry(
        domain=DOMAIN,
        title="Fresh Miniserver",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.9", CONF_PORT: 80},
    )
    existing.add_to_hass(hass)
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_merge"

    await hass.config_entries.async_remove(existing.entry_id)
    await flush_registry_cleanup(hass)
    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_confirm"  # the create form, after a fresh validation
    assert legacy.disabled_by is None

    result = await configure(hass, result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_takeover_of_a_serial_whose_entry_already_has_takeover_data_aborts(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The same serial with the same takeover recorded is ``already_configured`` — before any login."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    MockConfigEntry(
        domain=DOMAIN,
        title="Taken over",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.9", CONF_PORT: 80, TAKEOVER_DATA_KEY: taken_over_record("legacy-v5")},
    ).add_to_hass(hass)

    result = await to_select(hass, "legacy-v5")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert loxone_harness.fake.issued_tokens == ()  # identity checked before the login: no token issued
    assert legacy.disabled_by is None


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_takeover_recorded_elsewhere_aborts_the_submit(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Another entry already carries this legacy entry's takeover: the submit aborts, the legacy entry stays enabled."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    MockConfigEntry(
        domain=DOMAIN,
        title="Another Miniserver",
        unique_id="504F94000002",  # another serial: the conflict only shows when matching the legacy id
        data={CONF_HOST: "192.0.2.12", CONF_PORT: 80, TAKEOVER_DATA_KEY: taken_over_record("legacy-v5")},
    ).add_to_hass(hass)

    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_confirm"

    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "legacy_entry_loaded_elsewhere"
    assert legacy.disabled_by is None


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_serial_configured_while_the_confirm_form_is_open_offers_the_merge(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    mock_setup_entry: AsyncMock,
) -> None:
    """An entry added while the confirm form was open gets the merge decision, before any disable (review r2-4)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    result = await to_select(hass, "legacy-v5")
    rival = MockConfigEntry(
        domain=DOMAIN,
        title="Added meanwhile",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.11", CONF_PORT: 80},
    )
    rival.add_to_hass(hass)
    await hass.config_entries.async_setup(rival.entry_id)
    mock_setup_entry.reset_mock()

    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_merge"  # the decision, not a bare already_configured abort
    assert legacy.disabled_by is None  # nothing happened before the offer

    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "takeover_merged"
    assert rival.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_LEGACY_ENTRY_ID] == "legacy-v5"
    assert legacy.disabled_by is ConfigEntryDisabler.USER
    mock_setup_entry.assert_awaited_once()  # handled exactly as a merge seen before the form


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_bridge_card_submits_as_a_merge_when_the_dhcp_card_was_confirmed_first(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """DHCP card of the same Miniserver confirmed first: the bridge card's submit offers the merge (review r2-4)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    where = address(loxone_harness)
    config = loxone_harness.fake.config
    with patch.object(config_flow, "DHCP_PROBE_PORT", where.port):
        dhcp: dict[str, Any] = dict(
            await hass.config_entries.flow.async_init(
                DOMAIN,
                context={"source": SOURCE_DHCP},
                data=DhcpServiceInfo(ip=where.host, hostname="loxone-test", macaddress="504f94000001"),
            )
        )
    card: dict[str, Any] = dict(
        await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_INTEGRATION_DISCOVERY}, data={"legacy_entry_id": "legacy-v5"}
        )
    )
    assert card["step_id"] == "takeover_confirm"  # the bridge card stood open

    with patch.object(config_flow, "DHCP_PROBE_PORT", where.port):
        result = await configure(
            hass, dhcp["flow_id"], {CONF_USERNAME: config.username, CONF_PASSWORD: config.credential}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY  # the user finishes the DHCP card first
    dhcp_entry = result["result"]

    result = await configure(hass, card["flow_id"], {})

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_merge"  # merge decision, not already_configured (review r2-4)
    assert legacy.disabled_by is None

    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "takeover_merged"
    assert dhcp_entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_LEGACY_ENTRY_ID] == "legacy-v5"
    assert legacy.disabled_by is ConfigEntryDisabler.USER


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_submit_re_check_matches_the_serial_in_another_spelling(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The submit re-check uses the shared normaliser, where the claim's exact unique-id check cannot see (review 9).

    The entry below spells the same serial in lower case: only
    :func:`~.serial.same_serial` matches it, so removing the re-check lets
    this flow create a second entry for the same Miniserver — this test is
    that guard's own proof. A matched rival without takeover data is handled
    as the merge it is (review r2-4).
    """
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    result = await to_select(hass, "legacy-v5")
    MockConfigEntry(
        domain=DOMAIN,
        title="Added meanwhile, other spelling",
        unique_id=loxone_harness.fake.config.serial.lower(),
        data={CONF_HOST: "192.0.2.13", CONF_PORT: 80},
    ).add_to_hass(hass)

    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_merge"  # the other spelling matched: merge, not second entry
    assert legacy.disabled_by is None  # re-checked before the disable, as every re-check is
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_claim_catches_an_entry_appearing_during_the_disable(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The claim's check is the last guard: an entry appearing during the disable still stops the create (review 9).

    The submit re-check ran with nothing configured; the rival appears in the
    one ``await`` between re-check and create. Removing the claim's
    ``_abort_if_unique_id_configured`` lets this flow through — this test is
    that guard's own proof.
    """
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_confirm"
    original = hass.config_entries.async_set_disabled_by

    async def disabled_by_with_rival(entry_id: str, disabler: Any) -> bool:
        outcome = await original(entry_id, disabler)
        if not hass.config_entries.async_entries(DOMAIN):  # once, on the flow's own disable
            MockConfigEntry(
                domain=DOMAIN,
                title="Added during the disable",
                unique_id=loxone_harness.fake.config.serial,
                data={CONF_HOST: "192.0.2.12", CONF_PORT: 80},
            ).add_to_hass(hass)
        return outcome

    with patch.object(hass.config_entries, "async_set_disabled_by", new=disabled_by_with_rival):
        result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1  # the rival only, no takeover entry
    assert legacy.disabled_by is None  # the failed attempt is undone like every other failure


# ------------------------------------------------------------- no serial: host + port match


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_legacy_entry_without_serial_matches_the_existing_entry_by_host_and_port(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """``storage-layout.md`` §1: no recorded serial means matching falls back to host and port.

    The stored hub device loses its serial identifier, the way a half-broken
    legacy install has none; the existing entry answers with a *different*
    serial (a swapped device behind the same address). The takeover still
    offers to merge into it and keeps the unique id it already stored.
    """
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    dev_reg = dr.async_get(hass)
    serial_ids = {
        identifier
        for device in dr.async_entries_for_config_entry(dev_reg, legacy.entry_id)
        for identifier in device.identifiers
        if any(part.startswith("504F94") for part in identifier)
    }
    assert serial_ids  # the fixture stamps a serial in both places
    assert legacy.unique_id
    for device in dr.async_entries_for_config_entry(dev_reg, legacy.entry_id):
        if device.identifiers & serial_ids:
            # a device cannot end up identifier-less, and any remaining
            # legacy-domain id would read as the serial again: the hub keeps a
            # foreign-domain id, the way a half-broken install shows no serial
            dev_reg.async_update_device(device.id, new_identifiers={("other_installation", "hub")})
    hass.config_entries.async_update_entry(legacy, unique_id=None)
    retarget(hass, legacy, loxone_harness)
    where = address(loxone_harness)
    existing = MockConfigEntry(
        domain=DOMAIN,
        title="Swapped Miniserver",
        unique_id="504F94000003",
        data={CONF_HOST: where.host, CONF_PORT: where.port, CONF_USERNAME: "test", CONF_PASSWORD: "test"},
    )
    existing.add_to_hass(hass)

    result = await to_select(hass, legacy.entry_id)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_merge"

    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "takeover_merged"  # the merge's own success text (review 8)
    assert existing.unique_id == "504F94000003"  # a stored unique id is never re-spelt here
    assert existing.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_LEGACY_ENTRY_ID] == legacy.entry_id
    assert legacy.disabled_by is ConfigEntryDisabler.USER


# ---------------------------------------------------------------- failure after the disable


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param(RuntimeError("connection lost"), id="lost-connection"),
        pytest.param(AbortFlow("synthetic_abort"), id="aborted-flow"),
    ],
)
@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_anything_failing_after_the_disable_re_enables_the_legacy_entry(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    failure: Exception,
) -> None:
    """The abort-safe wrapper re-enables after any failure — an abort included; a retry then completes."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_confirm"

    # a "lost connection" leaves the flow manager through the step; an abort leaves it as an abort result
    with (
        patch.object(TakeoverFlowMixin, "_async_takeover_claim", new=AsyncMock(side_effect=failure)),
        contextlib.suppress(RuntimeError),
    ):
        await configure(hass, result["flow_id"], {})

    assert legacy.disabled_by is None  # re-enabled: a failed takeover never strands the install

    # a retry in a fresh flow completes normally
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_confirm"
    result = await configure(hass, result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert legacy.disabled_by is ConfigEntryDisabler.USER


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_failed_merge_is_fully_undone_and_can_be_retried(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    mock_setup_entry: AsyncMock,
) -> None:
    """A merge whose reload raises leaves nothing behind: no record, the legacy entry back as it was (review 1)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    existing = MockConfigEntry(
        domain=DOMAIN,
        title="Fresh Miniserver",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.9", CONF_PORT: 80, CONF_USERNAME: "test", CONF_PASSWORD: "test"},
    )
    existing.add_to_hass(hass)
    await hass.config_entries.async_setup(existing.entry_id)
    assert existing.state is ConfigEntryState.LOADED
    mock_setup_entry.reset_mock()
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_merge"

    with (
        patch.object(hass.config_entries, "async_reload", new=AsyncMock(side_effect=RuntimeError("reload boom"))),
        pytest.raises(RuntimeError),
    ):
        await configure(hass, result["flow_id"], {})

    assert TAKEOVER_DATA_KEY not in existing.data  # the record the submit wrote is undone
    assert existing.state is ConfigEntryState.LOADED  # the entry itself was never touched
    mock_setup_entry.assert_not_awaited()
    assert legacy.disabled_by is None  # back in its previous state, not left disabled next to a pending record
    # a retry in a fresh flow reaches the merge offer again — not already_configured
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_merge"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_failed_takeover_leaves_a_user_disabled_legacy_entry_disabled(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The rollback restores what the user had set: a pre-disabled legacy entry stays disabled (review 4)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    await hass.config_entries.async_set_disabled_by("legacy-v5", ConfigEntryDisabler.USER)
    assert legacy.disabled_by is ConfigEntryDisabler.USER
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_confirm"

    with (
        patch.object(
            TakeoverFlowMixin, "_async_takeover_claim", new=AsyncMock(side_effect=RuntimeError("lost connection"))
        ),
        pytest.raises(RuntimeError),
    ):
        await configure(hass, result["flow_id"], {})

    # the disable the flow did is undone; the user's own disable stands — not switched back on
    assert legacy.disabled_by is ConfigEntryDisabler.USER


# -------------------------------------------------------------------------- discovery


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_pending_dhcp_card_does_not_block_the_bridge_takeover_card(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A DHCP card pending for the same Miniserver must not swallow the takeover card (R8 §2.6)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    where = address(loxone_harness)
    with patch.object(config_flow, "DHCP_PROBE_PORT", where.port):
        dhcp = dict(
            await hass.config_entries.flow.async_init(
                DOMAIN,
                context={"source": SOURCE_DHCP},
                data=DhcpServiceInfo(ip=where.host, hostname="loxone-test", macaddress="504f94000001"),
            )
        )
    assert dhcp["type"] is FlowResultType.FORM  # the DHCP card stands, holding the serial
    assert dhcp["step_id"] == "discovery_confirm"

    card: dict[str, Any] = dict(
        await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_INTEGRATION_DISCOVERY},
            data={"legacy_entry_id": "legacy-v5"},
        )
    )

    assert card["type"] is FlowResultType.FORM  # not already_in_progress: the legacy user's normal state
    assert card["step_id"] == "takeover_confirm"

    result = await configure(hass, card["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == loxone_harness.fake.config.serial
    # core ends the now-redundant DHCP card as the entry is created
    assert all(flow["flow_id"] != dhcp["flow_id"] for flow in hass.config_entries.flow.async_progress())


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_integration_discovery_de_dups_and_takes_over(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The bridge's card: title shown, second card de-duplicated, confirm creates with the tested serial."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)

    card: dict[str, Any] = dict(
        await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_INTEGRATION_DISCOVERY},
            data={"legacy_entry_id": "legacy-v5"},
        )
    )
    progress = hass.config_entries.flow.async_progress()
    assert card["type"] is FlowResultType.FORM
    assert card["step_id"] == "takeover_confirm"
    where = address(loxone_harness)
    assert progress[0]["context"]["title_placeholders"] == {
        "title": "PyLoxone (miniserver-one.invalid)",
        "serial": "504F94000001",  # the stamped unique id, not a probed value
        "host": f"{where.host}:{where.port}",
    }
    # the frontend renders the card through ``flow_title`` — every placeholder
    # it names must be there or the card shows a broken title (review 2)
    en = json.loads(EN_JSON.read_text(encoding="utf-8"))
    assert en["config"]["flow_title"].format(**progress[0]["context"]["title_placeholders"]) == (
        f"Miniserver 504F94000001 ({where.host}:{where.port})"
    )
    assert progress[0]["context"]["unique_id"] == "takeover_legacy-v5"

    second: dict[str, Any] = dict(
        await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_INTEGRATION_DISCOVERY},
            data={"legacy_entry_id": "legacy-v5"},
        )
    )
    assert second["type"] is FlowResultType.ABORT
    assert second["reason"] == "already_in_progress"

    result = await configure(hass, card["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == loxone_harness.fake.config.serial  # the serial the test reported
    assert legacy.disabled_by is ConfigEntryDisabler.USER


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_discovery_card_title_renders_without_a_stamped_serial(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """No stamped serial: the card title still renders — the address stands in, nothing raises (review 2)."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    hass.config_entries.async_update_entry(legacy, unique_id=None)

    await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_INTEGRATION_DISCOVERY},
        data={"legacy_entry_id": "legacy-v5"},
    )
    placeholders = hass.config_entries.flow.async_progress()[0]["context"]["title_placeholders"]
    where = address(loxone_harness)
    assert placeholders["serial"] == where.host
    en = json.loads(EN_JSON.read_text(encoding="utf-8"))
    assert en["config"]["flow_title"].format(**placeholders) == (f"Miniserver {where.host} ({where.host}:{where.port})")


@pytest.mark.parametrize(
    "discovery_data",
    [
        pytest.param(None, id="no-data-at-all"),
        pytest.param({}, id="no-legacy-entry-id"),
        pytest.param({"legacy_entry_id": "other-domain"}, id="not-a-legacy-entry"),
    ],
)
async def test_integration_discovery_without_a_stored_legacy_entry_aborts(
    hass: HomeAssistant,
    discovery_data: dict[str, Any] | None,
) -> None:
    """A bare, malformed or unrelated card aborts ``legacy_entry_missing`` with nothing started."""
    MockConfigEntry(domain=DOMAIN, entry_id="other-domain", unique_id="504F94000009").add_to_hass(hass)

    result = dict(
        await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_INTEGRATION_DISCOVERY}, data=discovery_data
        )
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "legacy_entry_missing"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_integration_discovery_of_a_claimed_serial_offers_the_merge_and_keeps_the_card_id(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Even the merge offer keeps ``takeover_<id>`` as the card's unique id, so cards keep de-duplicating."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    MockConfigEntry(
        domain=DOMAIN,
        title="Fresh Miniserver",
        unique_id=loxone_harness.fake.config.serial,
        data={CONF_HOST: "192.0.2.9", CONF_PORT: 80},
    ).add_to_hass(hass)

    card: dict[str, Any] = dict(
        await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_INTEGRATION_DISCOVERY},
            data={"legacy_entry_id": "legacy-v5"},
        )
    )

    assert card["type"] is FlowResultType.FORM
    assert card["step_id"] == "takeover_merge"
    progress = hass.config_entries.flow.async_progress()
    assert progress[0]["context"]["unique_id"] == "takeover_legacy-v5"


# --------------------------------------------------------------------- scanner and texts


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_scanner_answer_shows_up_once_c5_answers(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The confirm form renders the scanner dry-run count; since C.5 that is a number, never "unknown"."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    result = await to_select(hass, "legacy-v5")
    assert result["description_placeholders"]["findings"] == "0"  # real scan, empty fixture house
    flow_id = result["flow_id"]

    with patch(
        "custom_components.loxone_miniserver.compat.takeover.flow.async_count_findings",
        AsyncMock(return_value=3),
    ):
        shown = await configure(hass, flow_id, None)  # re-renders the confirm form (POST without a body)

    assert shown["step_id"] == "takeover_confirm"
    assert shown["description_placeholders"]["findings"] == "3"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_carried_options_only_copy_documented_types(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A stored flag that is not a bool and a format outside ``text``/``number`` read as the defaults."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    hass.config_entries.async_update_entry(
        legacy,
        options={
            CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: "yes",
            CONF_GENERATE_SCENES: 1,
            CONF_ALARM_CODE_FORMAT: "numeric",
        },
    )

    result = await to_select(hass, "legacy-v5")
    result = await configure(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].options == {
        CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: False,
        CONF_GENERATE_SCENES: True,
        CONF_ALARM_CODE_FORMAT: "text",
    }


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_every_takeover_form_and_abort_reason_is_translated(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """``config-flow-field-not-translated`` over the real takeover forms, plus this flow's abort reasons."""
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    where = address(loxone_harness)
    hass.config_entries.async_update_entry(
        legacy, data={**legacy.data, CONF_HOST: where.host, CONF_PORT: where.port}
    )  # the stored (wrong) password stands so the credentials form is reached

    select = await start_menu(hass)
    credentials = await configure(hass, select["flow_id"], {"legacy_entry": "legacy-v5"})
    assert credentials["step_id"] == "takeover_credentials"

    steps = {
        "takeover_select": ["legacy_entry"],
        "takeover_credentials": [CONF_HOST, CONF_PORT, CONF_USERNAME, CONF_PASSWORD],
    }
    en = json.loads(EN_JSON.read_text(encoding="utf-8"))
    assert checks.check_flow_fields_translated({"config": steps}, en) == []
    for step in ("takeover_select", "takeover_confirm", "takeover_credentials", "takeover_merge"):
        assert en["config"]["step"][step]["title"], step
        assert en["config"]["step"][step]["description"], step
    for reason in (
        "legacy_entry_missing",
        "legacy_entry_loaded_elsewhere",
        "already_configured",
        "takeover_merged",
    ):
        assert en["config"]["abort"][reason], reason
    for error in ("password_required", "different_miniserver"):
        assert en["config"]["error"][error], error  # the credentials form's own errors (review r2-2)
    assert en["config"]["abort"]["smartmacherei_not_supported"]  # shipped with the C.1 reader fragment
    assert en["config"]["abort"]["unknown_variant_not_supported"]  # refused since the owner call on review 11
