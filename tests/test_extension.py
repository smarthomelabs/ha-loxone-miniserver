"""The core seams answer as core does when nothing registered (``extension.py``, WP-P.20a fix round 2).

The custom build registers the takeover's answers at import, so every other
test runs with them; this module checks the core answers themselves and that
the custom build's registration is what the readers see. The end-to-end proof
of the core answers is ``tests/test_core_standalone.py``, which sets an entry
up with nothing registered.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from custom_components.loxone_miniserver import extension
from custom_components.loxone_miniserver.compat.hooks import COMPAT_EXTENSION
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_ADOPTED,
)
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.stale import cleanup_held
from pytest_homeassistant.common import MockConfigEntry

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.core import HomeAssistant


def _adopting_entry(hass: HomeAssistant) -> LoxoneConfigEntry:
    """An entry in the middle of a takeover: the overlay holds its cleanup, core would not."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="504F94000001",
        data={TAKEOVER_DATA_KEY: {TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_ADOPTED}, "legacy_compat": True},
        options={"legacy_compat": True},
    )
    entry.add_to_hass(hass)
    return cast("LoxoneConfigEntry", entry)


async def test_the_custom_build_registered_the_takeover_answers(hass: HomeAssistant) -> None:
    """Importing the package registered the overlay's answers; the readers use them."""
    entry = _adopting_entry(hass)
    assert extension.current() is COMPAT_EXTENSION
    assert cleanup_held(hass, entry) is True


async def test_the_core_answers_hold_nothing_and_judge_nothing(hass: HomeAssistant) -> None:
    """Core answers: no hold, no first-list judgement, no report, no legacy attributes, no diagnostics."""
    entry = _adopting_entry(hass)
    core = extension.CORE
    assert core.cleanup_held(hass, entry) is False
    assert core.judge_first_mood_list(hass, entry, "0f0e0d0c-0b0a-0908-ffff0011aabbccdd") is False
    before = dict(entry.data)
    core.report_unbacked_mood_row(hass, entry, "scene.probe_mood", first_list=True)  # records nothing, raises nothing
    assert dict(entry.data) == before
    assert core.legacy_state_attributes(entry) is False
    assert core.diagnostics(entry) == {}  # no takeover section, although the entry carries a record


async def test_register_replaces_the_answers_for_every_reader(hass: HomeAssistant) -> None:
    """A registration is what ``current()`` and the core readers see; registering the core answers undoes it."""
    entry = _adopting_entry(hass)
    try:
        extension.register(extension.CORE)
        assert extension.current() is extension.CORE
        assert cleanup_held(hass, entry) is False
    finally:
        extension.register(COMPAT_EXTENSION)
    assert cleanup_held(hass, entry) is True
