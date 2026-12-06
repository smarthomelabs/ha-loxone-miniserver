"""The repairs platform: dispatch to fix flows by issue-id prefix (WP-B.29).

Home Assistant's repairs integration loads this module as the ``repairs``
platform of the domain and calls :func:`async_create_fix_flow` for a fixable
issue; the flow is chosen from :data:`FIX_FLOWS`, a registry keyed by
**issue-id prefix** so a package whose issues arrive later — the takeover's
``takeover/repairs.py`` (WP-C.4) — registers its own prefix with
:func:`register_fix_flow` instead of editing this dispatch (prompts README §2).

The one fix flow B.29 ships is ``weak_password``: the flag says the token was
issued for a password the Miniserver deemed unsecure, and the owner's move is
to set a better password and reauthenticate — exactly the reauth flow, so the
fix flow starts it and hands the UI over (``services-and-events.md`` §4; the
issue and its fix data never carry the password, the token or any other
credential — only the entry id).

Every other B.29 issue is not fixable from here: ``firmware_unsupported`` is
fixed by updating the Miniserver in Loxone Config, ``certificate_expired`` by
renewing the certificate, ``event_slots_exhausted`` by closing visualisation
clients, and the Message Center mirror in the Loxone Message Center — none of
them a flow Home Assistant could run. The text of each issue says what to do
(``strings/<lang>/issues.json``).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final

from homeassistant.components.repairs import RepairsFlow
from homeassistant.components.repairs.const import FlowType
from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlowContext, ConfigFlowResult

from .const import DOMAIN
from .issues import ISSUE_DATA_ENTRY_ID

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.components.repairs.models import RepairsFlowResult
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

#: The issue-data shape Home Assistant hands :func:`async_create_fix_flow`.
type IssueData = dict[str, str | int | float | None] | None

#: Fix-flow factories keyed by issue-id prefix. A factory is called as
#: ``factory(hass, issue_id, data)``; ``data`` is the issue's data (never a
#: credential — ``services-and-events.md`` §4: a repair never carries one).
FIX_FLOWS: dict[str, Callable[[HomeAssistant, str, IssueData], RepairsFlow]] = {}


def register_fix_flow(prefix: str, factory: Callable[[HomeAssistant, str, IssueData], RepairsFlow]) -> None:
    """Register the factory that builds the fix flow for issue ids starting with ``prefix``.

    Used by ``takeover/repairs.py`` (WP-C.4) for its takeover keys; the B.29
    key is registered here at import. Re-registering a prefix replaces its
    factory — one registry, last writer decides, so a test can install and
    remove its own prefix.
    """
    FIX_FLOWS[prefix] = factory


def _match_prefix(issue_id: str) -> str | None:
    """Return the registered prefix of ``issue_id``: the key itself or ``<prefix>_…``."""
    for prefix in FIX_FLOWS:
        if issue_id == prefix or issue_id.startswith(f"{prefix}_"):
            return prefix
    return None


class NoFixFlow(RepairsFlow):
    """Refuse to fix an issue no registered flow owns: the issue stays, the flow ends."""

    async def async_step_init(self, user_input: None = None) -> RepairsFlowResult:  # noqa: ARG002 - the flow step signature
        """Abort — the issue text already carries the owner's steps."""
        return self.async_abort(reason="no_fix_available")


class WeakPasswordFixFlow(RepairsFlow):
    """Start the entry's reauth flow: the owner sets a better password there."""

    async def async_step_init(self, user_input: None = None) -> RepairsFlowResult:  # noqa: ARG002 - the flow step signature
        """Hand the owner over to the reauth flow of the issue's entry (``data`` names it)."""
        data = self.data or {}
        entry_id = data.get(ISSUE_DATA_ENTRY_ID)
        entry = self.hass.config_entries.async_get_entry(entry_id) if isinstance(entry_id, str) else None
        if entry is None:
            return self.async_abort(reason="entry_not_found")
        flow_id = await self._async_reauth_flow_id(entry.entry_id)
        return self.async_abort(reason="reauth_started", next_flow=(FlowType.CONFIG_FLOW, flow_id))

    async def _async_reauth_flow_id(self, entry_id: str) -> str:
        """Return the flow id of the entry's reauth flow, starting one when none runs.

        ``ConfigEntry.async_start_reauth`` returns nothing (2026.11), so the
        hand-over initialises the flow the way core's own reauth path does —
        same ``SOURCE_REAUTH`` context, so the flow the owner sees is the
        reauth form, not a second copy of it.
        """
        progress = self.hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        existing = next((flow for flow in progress if _flow_entry_id(flow) == entry_id), None)
        if existing is not None:
            flow_id: str = existing["flow_id"]
            return flow_id
        result = await self.hass.config_entries.flow.async_init(
            DOMAIN,
            context=ConfigFlowContext(source=SOURCE_REAUTH, entry_id=entry_id),
        )
        started: str = result["flow_id"]
        return started


def _flow_entry_id(flow: ConfigFlowResult) -> str | None:
    """Return the config entry a progress row belongs to, from its context."""
    context: object = flow.get("context", {})
    entry_id: object = context.get("entry_id") if isinstance(context, dict) else None
    return entry_id if isinstance(entry_id, str) else None


def _weak_password_flow(hass: HomeAssistant, issue_id: str, data: IssueData) -> RepairsFlow:  # noqa: ARG001 - the registry's factory shape
    """Return the weak-password fix flow; the manager supplies ``hass``, context and data."""
    return WeakPasswordFixFlow()


#: The B.29 prefix. The message-centre mirror's ids carry the namespace
#: ``message_center.<entry>``, not this prefix, and are deliberately not
#: fixable: the owner resolves them in the Loxone Message Center.
WEAK_PASSWORD_PREFIX: Final = "weak_password"  # noqa: S105 - an issue-id prefix, not a password
register_fix_flow(WEAK_PASSWORD_PREFIX, _weak_password_flow)


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: IssueData,
) -> RepairsFlow:
    """Build the fix flow registered for the issue's prefix (the repairs platform entry point)."""
    prefix = _match_prefix(issue_id)
    if prefix is None:
        # Make sure the takeover's own fix flows (``takeover_finish_…`` and
        # ``takeover_rollback_…``, WP-C.4) are registered: a repair can be
        # opened on a fresh Home Assistant before this integration's setup
        # has imported them. The import registers into ``FIX_FLOWS``.
        from . import replaced as _replaced  # noqa: F401, PLC0415 - side effect: prefix registration
        from .takeover import repairs as _takeover_repairs  # noqa: F401, PLC0415 - side effect: prefix registration

        prefix = _match_prefix(issue_id)
    if prefix is None:
        _LOGGER.debug("No fix flow is registered for issue %r", issue_id)
        return NoFixFlow()
    return FIX_FLOWS[prefix](hass, issue_id, data)
