"""The two fix flows of the takeover's last mile: finish and rollback (WP-C.4).

Registered with B.29's prefix registry (:func:`~..repairs.register_fix_flow`)
under ``takeover_finish`` and ``takeover_rollback`` — the issues that
:mod:`.issues` (re)creates carry the new entry's id and this fix data
(:data:`~..issues.ISSUE_DATA_ENTRY_ID`), so every card resolves to its own
entry and a house with two Miniservers gets two independent flows.

A diagnostic button cannot host the rollback: it would belong to the entry
being rolled back (R8 §2.5). A repair fix flow on the **new** entry can.

**Finish** (:class:`TakeoverFinishFlow`, R8 §2.5): ``confirm`` — name what is
about to happen and remove the disabled legacy entry, whose records are all
gone (the precondition :mod:`.issues` checks before raising the issue:
removal deletes whatever is still linked [D core, ``config_entries.py``
``_async_clean_up``, 2026.11.0 ``:2421-2437``]); then ``delete_snapshot`` —
the **second** confirmation, default keep (R8 §2.5, ``storage-layout.md`` §4:
the snapshot is the rollback anchor and the audit trail); then the final
``uninstall`` message: Home Assistant cannot uninstall an integration, the
owner does that in Settings → Marketplace, and the text also names the one
leftover the finish cannot clean up — the old integration's session token,
which lives on the Miniserver and is deleted there in Loxone Config (K-52).
Sets ``data.takeover.phase = "finished"``; :mod:`.issues`' refresh then
retires both cards.

Both ``init`` and ``confirm`` abort with ``review_open`` while the takeover
review still stands (owner decision Q2, enforced at the last moment: the
adoption no longer creates the card and the scan can reopen the review over
a standing one — WP-CI.3 review M1).

**Rollback** (:class:`TakeoverRollbackFlow`, R8 §2.5, R6 §6.5): ``confirm``
lists what goes back (the snapshot's entity and device counts) and refuses
while the legacy entry or its code is missing — after the legacy entry is
gone the HA backup is the way back. Submitting runs
:func:`.rollback.async_rollback`, whose six steps are documented there; the
flow is idempotent because the rollback is, and it ends with the legacy entry
loaded and this entry removed.

Neither flow deletes a repair issue by hand: the finish retires its cards by
running :func:`.issues.async_refresh_takeover_issues` once more (the refresh
mechanism, not a manual delete), and the new entry's removal deletes what is
bound to it ("Home Assistant deletes the issue when the config entry is
removed", ``services-and-events.md`` §4).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import probatio
from custom_components.loxone_miniserver.issues import ISSUE_DATA_ENTRY_ID
from custom_components.loxone_miniserver.repairs import IssueData, register_fix_flow
from custom_components.loxone_miniserver.stale import takeover_review_open
from homeassistant.components.repairs import RepairsFlow
from homeassistant.helpers import selector

from . import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_DONE,
    TAKEOVER_PHASE_FINISHED,
    TAKEOVER_PHASE_ROLLBACK,
)
from .adopt import _set_phase
from .issues import ISSUE_KEY_FINISH, ISSUE_KEY_ROLLBACK, async_refresh_takeover_issues
from .legacy import LEGACY_DOMAIN
from .rollback import RollbackError, async_rollback
from .store import SNAPSHOT_KEY_DEVICES, SNAPSHOT_KEY_ENTITIES, SNAPSHOT_VERSION, async_load_snapshot, snapshot_key

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.components.repairs.models import RepairsFlowResult
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .store import Snapshot

_LOGGER = logging.getLogger(__name__)

#: The delete-snapshot checkbox of the finish flow's second confirmation.
CONF_DELETE_SNAPSHOT = "delete_snapshot"


class _TakeoverFixFlow(RepairsFlow):
    """Shared entry lookup for the two takeover fix flows."""

    def _entry(self) -> LoxoneConfigEntry | None:
        """Return the new entry this issue belongs to, or ``None`` when it is gone or never taken over."""
        data = self.data or {}
        entry_id = data.get(ISSUE_DATA_ENTRY_ID)
        if not isinstance(entry_id, str):
            return None
        entry = self.hass.config_entries.async_get_entry(entry_id)
        if entry is None or not isinstance(entry.data.get(TAKEOVER_DATA_KEY), dict):
            return None
        return entry

    def _legacy(self, entry: LoxoneConfigEntry) -> ConfigEntry | None:
        """Return the legacy entry the record names, or ``None`` when it no longer exists."""
        record = entry.data[TAKEOVER_DATA_KEY]
        legacy_id = record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID)
        return self.hass.config_entries.async_get_entry(legacy_id) if isinstance(legacy_id, str) else None


class TakeoverFinishFlow(_TakeoverFixFlow):
    """Remove the disabled legacy entry, optionally its snapshot, and say what is left to do."""

    async def async_step_init(self, user_input: None = None) -> RepairsFlowResult:  # noqa: ARG002 - the flow step signature
        """Show the first confirmation: what removing the legacy entry means."""
        entry = self._entry()
        legacy = self._legacy(entry) if entry is not None else None
        if entry is None or entry.data[TAKEOVER_DATA_KEY].get(TAKEOVER_KEY_PHASE) != TAKEOVER_PHASE_DONE:
            return self.async_abort(reason="not_available")
        if legacy is None:
            return self.async_abort(reason="legacy_not_found")
        if takeover_review_open(self.hass, entry):
            # Owner decision Q2 at the last moment: the card is only offered
            # once the review closes, and the scan can reopen the review over
            # a standing card (WP-C.5) - an unread review must hold the
            # finish back whatever left the card here (WP-CI.3 review M1).
            return self.async_abort(reason="review_open")
        return self.async_show_form(
            step_id="confirm",
            data_schema=probatio.Schema({}),
            description_placeholders={"legacy_title": legacy.title},
        )

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:  # noqa: ARG002 - the submit carries no fields
        """Re-check the precondition, remove the legacy entry, close the takeover, then ask about the snapshot."""
        entry = self._entry()
        legacy = self._legacy(entry) if entry is not None else None
        if entry is None or entry.data[TAKEOVER_DATA_KEY].get(TAKEOVER_KEY_PHASE) != TAKEOVER_PHASE_DONE:
            return self.async_abort(reason="not_available")
        if legacy is None:
            return self.async_abort(reason="legacy_not_found")
        if takeover_review_open(self.hass, entry):
            # The review reopened while this dialog stood open: do not
            # remove the rollback anchor over an unread report (Q2).
            return self.async_abort(reason="review_open")
        if _legacy_holds_records(self.hass, legacy.entry_id):
            # Refused records still live under the legacy entry: removing it
            # now would delete them (core ``_async_clean_up``). The issue's
            # own condition excludes this case; this is the flow's re-check.
            return self.async_abort(reason="still_linked")
        await self.hass.config_entries.async_remove(legacy.entry_id)
        _set_phase(self.hass, entry, {TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_FINISHED})
        # WP-C.4 review r2, finding L5: the legacy entry is gone with this
        # step, so both cards' conditions are false from here on. Re-check
        # them now instead of at the last step only: an owner who closes the
        # dialog at the next form must not keep two dead cards until restart.
        await async_refresh_takeover_issues(self.hass, entry)
        return self.async_show_form(
            step_id="delete_snapshot",
            data_schema=probatio.Schema(
                {probatio.Required(CONF_DELETE_SNAPSHOT, default=False): selector.BooleanSelector()}
            ),
        )

    async def async_step_delete_snapshot(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Ask the second confirmation, default keep: delete the snapshot only when the owner ticks the box."""
        entry = self._entry()
        if entry is None:  # pragma: no cover - the entry leaves only by the rollback, which ends this flow's issue
            return self.async_abort(reason="not_available")
        legacy_id = entry.data[TAKEOVER_DATA_KEY].get(TAKEOVER_KEY_LEGACY_ENTRY_ID)
        if user_input is not None and user_input.get(CONF_DELETE_SNAPSHOT) and isinstance(legacy_id, str):
            from homeassistant.helpers.storage import Store  # noqa: PLC0415 - one call site

            await Store(hass=self.hass, version=SNAPSHOT_VERSION, key=snapshot_key(legacy_id)).async_remove()
        return self.async_show_form(step_id="uninstall", data_schema=probatio.Schema({}))

    async def async_step_uninstall(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:  # noqa: ARG002 - the final message has no fields
        """Show the final message and end: retire this issue's family through the refresh, then close."""
        entry = self._entry()
        if entry is not None:
            await async_refresh_takeover_issues(self.hass, entry)
        return self.async_create_entry(title="", data={})


class TakeoverRollbackFlow(_TakeoverFixFlow):
    """Restore the exact pre-takeover registries while the legacy entry and its code exist."""

    #: Phases the rollback flow acts on. ``rollback`` stands after an attempt
    #: that stopped part-way (the phase is the rollback's first write, before
    #: step 2, so any stop after it is marked): the records already back under
    #: the legacy entry stay there and Submit again finishes the rest - every
    #: step reads current state (R8 §2.3 "Idempotency", WP-C.4 review r2,
    #: finding M2: refusing here left the owner with a marked-but-unfinished
    #: rollback and an ``not_available`` abort over the card).
    _OPEN_PHASES: frozenset[str] = frozenset({TAKEOVER_PHASE_DONE, TAKEOVER_PHASE_ROLLBACK})

    async def async_step_init(self, user_input: None = None) -> RepairsFlowResult:  # noqa: ARG002 - the flow step signature
        """Show the counts the snapshot restores, or refuse with the reason rollback is unavailable."""
        entry = self._entry()
        if entry is None or entry.data[TAKEOVER_DATA_KEY].get(TAKEOVER_KEY_PHASE) not in self._OPEN_PHASES:
            return self.async_abort(reason="not_available")
        return await self._confirm_form(entry)

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:  # noqa: ARG002 - the submit carries no fields
        """Run the six-step rollback; it ends with the legacy entry loaded and this entry removed."""
        entry = self._entry()
        if entry is None or entry.data[TAKEOVER_DATA_KEY].get(TAKEOVER_KEY_PHASE) not in self._OPEN_PHASES:
            return self.async_abort(reason="not_available")
        refused = await self._refusal(entry)
        if refused is not None:
            return refused
        snapshot = await self._snapshot(entry)
        if snapshot is None:
            return self.async_abort(reason="snapshot_missing")
        try:
            await async_rollback(self.hass, entry, snapshot)
        except RollbackError as err:
            _LOGGER.warning("The takeover rollback did not complete and can be retried: %s", err)
            return self.async_abort(reason="rollback_failed")
        return self.async_create_entry(title="", data={})

    async def _confirm_form(self, entry: LoxoneConfigEntry) -> RepairsFlowResult:
        """Show the ``confirm`` step with counts from the snapshot, after every refusal check."""
        refused = await self._refusal(entry)
        if refused is not None:
            return refused
        snapshot = await self._snapshot(entry)
        if snapshot is None:
            return self.async_abort(reason="snapshot_missing")
        return self.async_show_form(
            step_id="confirm",
            data_schema=probatio.Schema({}),
            description_placeholders={
                "entity_count": str(len(snapshot.get(SNAPSHOT_KEY_ENTITIES, ()))),
                "device_count": str(len(snapshot.get(SNAPSHOT_KEY_DEVICES, ()))),
            },
        )

    async def _refusal(self, entry: LoxoneConfigEntry) -> RepairsFlowResult | None:
        """Why rollback is unavailable right now, or ``None``: legacy entry missing, code missing, or mid-takeover."""
        legacy = self._legacy(entry)
        if legacy is None:
            return self.async_abort(reason="legacy_not_found")
        from homeassistant.loader import (  # noqa: PLC0415 - the probe of the flow's own availability
            IntegrationNotFound,
            async_get_integration,
        )

        try:
            await async_get_integration(self.hass, LEGACY_DOMAIN)
        except IntegrationNotFound:
            return self.async_abort(reason="legacy_code_missing")
        return None

    async def _snapshot(self, entry: LoxoneConfigEntry) -> Snapshot | None:
        """Return the pre-takeover snapshot, or ``None`` when it was never written or has been deleted."""
        legacy_id = entry.data[TAKEOVER_DATA_KEY].get(TAKEOVER_KEY_LEGACY_ENTRY_ID)
        if not isinstance(legacy_id, str):
            return None
        return await async_load_snapshot(self.hass, legacy_id)


def _legacy_holds_records(hass: HomeAssistant, legacy_entry_id: str) -> bool:
    """Whether a registry record still lives under the legacy entry (the finish re-check)."""
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415 - local to the one check
    from homeassistant.helpers import entity_registry as er  # noqa: PLC0415 - local to the one check

    return bool(
        er.async_entries_for_config_entry(er.async_get(hass), legacy_entry_id)
        or dr.async_entries_for_config_entry(dr.async_get(hass), legacy_entry_id)
    )


def _finish_flow(_hass: HomeAssistant, _issue_id: str, _data: IssueData) -> RepairsFlow:
    """Return the finish fix flow; the manager supplies ``hass``, context and data."""
    return TakeoverFinishFlow()


def _rollback_flow(_hass: HomeAssistant, _issue_id: str, _data: IssueData) -> RepairsFlow:
    """Return the rollback fix flow; the manager supplies ``hass``, context and data."""
    return TakeoverRollbackFlow()


#: Import-time registration, like C.5's review flow: B.29's prefix dispatch
#: answers whenever the issues exist. ``entry.py`` imports this module so the
#: registration is in place before the repairs platform can be asked.
register_fix_flow(ISSUE_KEY_FINISH, _finish_flow)
register_fix_flow(ISSUE_KEY_ROLLBACK, _rollback_flow)
