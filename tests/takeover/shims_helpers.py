"""Shared builders for the WP-C.6 shim tests (like ``customise.py``: helpers, not tests).

The taken-over entry these suites need is a config entry whose ``data`` carries a
finished takeover record — the shape ``adopt.py`` leaves behind after a completed
takeover (R8 §2.3 step 7). The fake's document is the B.28 suite's house (covers,
alarm) plus the WP-B.16 reader with its credential states added in-test, exactly
like ``tests/platforms/test_event.py`` does, so no fixture file pairs a credential
name with a value. All ids and secrets are synthetic (AGENTS.md rule 2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_ADOPTED_AT,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_KEY_VARIANT,
    TAKEOVER_PHASE_DONE,
)
from custom_components.loxone_miniserver.const import CONF_LEGACY_COMPAT
from custom_components.loxone_miniserver.options_flow import OPTION_STEP_COMPAT
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from tests.conftest import EntryFactory, FakeConfigFactory, Loxapp3With

#: The legacy entry id the takeover record names (synthetic; events must carry it, K-14).
LEGACY_ID: Final = "legacy01"

#: The synthetic visualisation password the fake accepts (the B.28 suite's value).
TEST_CODE: Final = "ab12"

P: Final = "00000000-0000-0000-000000000000"
#: The "Garage Keypad" reader (the B.16 overlay) and its states (the same uuids as the event suite).
KEYPAD, HISTORY_DATE, CODE_DATE, LAST_USER = P + "e201", P + "e202", P + "e203", P + "e205"
#: The "Garden Bell" doorbell's ``deviceState`` (the event suite's ``e003``): a plain value stream.
DEVICE_STATE = P + "e003"
LAST_CODE, LAST_TAG, EVENTS, LAST_ID, LEARN_RESULT = P + "e211", P + "e212", P + "e213", P + "e214", P + "e215"

#: The five credential state uuids SR-7.1 classifies; the bridge must never subscribe to them.
CREDENTIAL_UUIDS: Final = (LAST_CODE, LAST_TAG, EVENTS, LAST_ID, LEARN_RESULT)


def shim_document(loxapp3_with: Loxapp3With, *, uuid_shift: int = 0) -> dict[str, Any]:
    """The shim suites' structure: B.8 covers, B.20 alarm, B.16 reader with credential states."""
    document = loxapp3_with("B.8", "B.20", "B.16", uuid_shift=uuid_shift)
    document["controls"][KEYPAD]["states"].update(
        {
            "lastcode": LAST_CODE,
            "lasttag": LAST_TAG,
            "events": EVENTS,
            "lastid": LAST_ID,
            "nfcLearnResult": LEARN_RESULT,
        }
    )
    return document


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the shim suites' overlays (a module-local override, like ``tests/services``).

    Overriding ``loxone_fake_config`` in ``tests/takeover/conftest.py`` instead
    would silently change the harness for every takeover test in the directory.
    """
    from tests.conftest import initial_states

    document = shim_document(loxapp3_with)
    return loxone_fake_config_factory(document, states=initial_states(document), visu_code=TEST_CODE)


def taken_over_entry(
    harness: MiniserverHarness,
    entry_factory: EntryFactory,
    *,
    record_overrides: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """A config entry carrying a *done* takeover record for ``LEGACY_ID`` (nothing runs from it)."""
    record: dict[str, Any] = {
        TAKEOVER_KEY_LEGACY_ENTRY_ID: LEGACY_ID,
        TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_DONE,
        TAKEOVER_KEY_VARIANT: "legacy_v5",
        TAKEOVER_KEY_ADOPTED_AT: "2026-11-16T12:00:00+00:00",
        **(record_overrides or {}),
    }
    return entry_factory(harness, **{TAKEOVER_DATA_KEY: record})


async def save_compat(hass: HomeAssistant, entry: MockConfigEntry, *, value: bool) -> None:
    """Drive the real options flow (menu → compat → save); the flow reloads the entry itself."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        str(result["flow_id"]), {"next_step_id": OPTION_STEP_COMPAT}
    )
    await hass.config_entries.options.async_configure(str(result["flow_id"]), {CONF_LEGACY_COMPAT: value})
    await hass.async_block_till_done()
