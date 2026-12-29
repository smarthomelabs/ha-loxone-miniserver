"""The repair issues this integration raises of its own, and the pass that re-checks them (WP-B.29).

Every issue passes ``config_entry_id=`` (the 2026.11 rule,
``services-and-events.md`` §4): Home Assistant then deletes it with the entry,
so there is **no issue cleanup in ``async_remove_entry`` and none in unload**.
Where more than one Miniserver can raise the same kind — every key here can —
the entry id is part of the ``issue_id`` (same rule), so the keys are
``firmware_unsupported_<entry>``, ``event_slots_exhausted_<entry>``,
``weak_password_<entry>``, ``certificate_expired_<entry>``, ``sys_info_refused_<entry>`` and, for the
Message Center mirror, the library's own
:func:`aioloxone.controls.system.message_center_issue_id` with the namespace
``message_center.<entry id>`` — the id format is never invented here
(``sensor.md`` §7). The translation placeholders carry the entry id so a
multi-server owner can tell them apart; the key text itself never does.

The re-check pass is :func:`async_run_issue_checks`, wrapped in
:meth:`homeassistant.helpers.issue_registry.async_refresh_issues` with the
:data:`ISSUE_ID_PATTERN` constant below — a pattern the issue module owns, so
a refresh can never reach another package's keys (``services-and-events.md``
§4). An issue that could not be re-checked this pass (Miniserver offline,
entries fetch failed) is **kept** with
:meth:`~homeassistant.helpers.issue_registry.IssuesRefresh.async_keep`
instead of blinking. The refresh wraps the *check*, never
``async_forward_entry_setups`` (same rule).

Not issues, on purpose (``services-and-events.md`` §4): ``auth_failed``
(reauth is Home Assistant's mechanism), an unsupported control type (B.26,
diagnostics), the per-control unconfirmed-command counter (diagnostics and
the log — the owner cannot act on it from the Issues page), a skipped stale
cleanup (B.25) and ``user_rights``: a rights repair is gated on
``LC-I.G10-1`` (K-47) — until that live check records a decodable source for
the raw ``token_rights`` (CG-F12-4), the rights picture is diagnostics
content only, never an issue.

``firmware_unsupported`` is raised during entry setup when ``connect()`` refuses
the device: the library's pre-connect floor check (CG-F12-6, landed) raises
``LoxoneUnsupportedError(reason=ErrorReason.FIRMWARE_BELOW_FLOOR)`` against the corrected
constant (10.2 [D — library ``auth.md`` §4.9 / SR-2.3]), so the integration
keeps no floor of its own and raises this repair from that signal.
"""

import re
from typing import TYPE_CHECKING, Final

from aioloxone.controls.system import Severity, message_center_issue_id
from aioloxone.structure import MINIMUM_SUPPORTED_FIRMWARE
from homeassistant.helpers import issue_registry as ir
from homeassistant.util.hass_dict import HassKey

from .const import CONF_TOKEN_UNSECURE_PASSWORD, DOMAIN
from .devices import duplicate_issue_id, duplicate_issue_prefix
from .features import Feature
from .hardware_ids import mask_hardware_ids

if TYPE_CHECKING:
    from aioloxone.controls.system import MessageEntry
    from homeassistant.core import HomeAssistant

    from .health import HealthState  # type-only: health.py imports this module at runtime
    from .runtime import LoxoneConfigEntry

#: The one pattern this module's refresh may reach, so a re-check can never
#: delete another package's keys (``services-and-events.md`` §4). Every key
#: B.29 raises starts with one of these prefixes; the message-centre mirror's
#: ids start with the namespace the library helper is given below.
ISSUE_ID_PATTERN: Final = (
    r"^(?:firmware_unsupported|event_slots_exhausted|weak_password|certificate_expired|sys_info_refused)_"
    r"|^message_center\."
)

#: Issue key of the D-3 repair: raised by entry setup when a *different* serial
#: answers at the entry's address; fixable by :mod:`.replaced`. Deliberately
#: outside :data:`ISSUE_ID_PATTERN`: the health refresh must never retire this
#: card — it stands until the fix runs or the entry goes.
ISSUE_KEY_REPLACED: Final = "miniserver_replaced"

#: The serial that answered instead of the entry's own, by entry id, for the fix
#: flow's form. It is not in the issue: Home Assistant shows an issue's
#: placeholders and data to every signed-in user, the fix flow only to an
#: administrator. The issue is not persistent either, so both start over
#: together after a restart.
_REPLACED_BY: Final[HassKey[dict[str, str]]] = HassKey(f"{DOMAIN}_replaced_by")

#: The namespace of :func:`message_center_issue_id` for one entry: ids read
#: ``message_center.<entry id>:<entry uuid>``, unique per entry and per
#: message, format supplied by the library's frozen helper.
MESSAGE_CENTER_NAMESPACE: Final = "message_center"

#: The one fix-data key B.29 issues carry: the entry id, and never a
#: credential (``services-and-events.md`` §4). The weak-password fix flow
#: resolves it to start that entry's reauth.
ISSUE_DATA_ENTRY_ID: Final = "entry_id"

#: The probe's ``httpsStatus`` read for an expired certificate [D — session
#: ``https_status`` (CG-F12-5): 1 TLS available, 2 certificate expired].
HTTPS_STATUS_CERT_EXPIRED: Final = 2

#: The docs anchor every issue's ``learn_more_url`` points at.
LEARN_MORE_URL: Final = (
    "https://github.com/smarthomelabs/ha-loxone-miniserver/blob/main/docs/integration.md#troubleshooting"
)


def _issue_id(prefix: str, entry: LoxoneConfigEntry) -> str:
    """``<prefix>_<entry id>``: every key here can be raised by more than one Miniserver (§4)."""
    return f"{prefix}_{entry.entry_id}"


def _create(  # noqa: PLR0913 - the issue's full shape, keyword-only beyond the first three
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    issue_id: str,
    translation_key: str,
    *,
    is_fixable: bool = False,
    severity: ir.IssueSeverity = ir.IssueSeverity.WARNING,
    placeholders: dict[str, str] | None = None,
    data: dict[str, str | int | float | None] | None = None,
) -> None:
    """Create one of this integration's issues, always bound to its entry (§4, 2026.11)."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=is_fixable,
        is_persistent=False,
        issue_domain=DOMAIN,
        config_entry_id=entry.entry_id,
        data=data,
        learn_more_url=LEARN_MORE_URL,
        translation_key=translation_key,
        translation_placeholders={"entry_id": entry.entry_id, **(placeholders or {})},
        severity=severity,
    )


def async_raise_firmware_unsupported(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Raise the firmware repair: ``connect()`` refused the device below the library floor [D]."""
    floor = ".".join(str(part) for part in MINIMUM_SUPPORTED_FIRMWARE)
    _create(
        hass,
        entry,
        _issue_id("firmware_unsupported", entry),
        "firmware_unsupported",
        placeholders={"minimum_firmware": floor},
    )


def async_raise_miniserver_replaced(hass: HomeAssistant, entry: LoxoneConfigEntry, *, new_serial: str) -> None:
    """Raise the replaced repair when setup met a *different* serial than the entry's (D-3).

    The card carries the entry id only; :mod:`.replaced`'s fix flow shows both
    serials (:func:`async_replaced_serial`) and re-keys the entry onto the new one.
    """
    hass.data.setdefault(_REPLACED_BY, {})[entry.entry_id] = new_serial
    _create(
        hass,
        entry,
        _issue_id(ISSUE_KEY_REPLACED, entry),
        ISSUE_KEY_REPLACED,
        is_fixable=True,
        data={ISSUE_DATA_ENTRY_ID: entry.entry_id},
    )


def async_replaced_serial(hass: HomeAssistant, entry: LoxoneConfigEntry) -> str:
    """Return the serial the entry's replaced card stands for, or an empty string without one."""
    return hass.data.get(_REPLACED_BY, {}).get(entry.entry_id, "")


def async_delete_miniserver_replaced(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Retire the replaced card once setup met the entry's own serial again (audit P.2 M-1).

    The health refresh never touches this key (it is outside
    :data:`ISSUE_ID_PATTERN`); the identity check that raised it is the one
    place that knows it no longer holds. A no-op when no card stands.
    """
    hass.data.get(_REPLACED_BY, {}).pop(entry.entry_id, None)
    ir.async_delete_issue(hass, DOMAIN, _issue_id(ISSUE_KEY_REPLACED, entry))


def async_raise_event_slots_exhausted(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Raise the event-slot repair on a ``SlotsExhausted`` event (close 4008 / LL 901 [D])."""
    _create(hass, entry, _issue_id("event_slots_exhausted", entry), "event_slots_exhausted")


def async_raise_sys_info_refused(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Raise the refused-system-information repair (``LC-L.1-1`` [O], WP-H.1).

    This is **not** the gated ``user_rights`` repair: nothing here decodes
    ``token_rights`` (that gate on ``LC-I.G10-1`` stands) — the refusal is
    direct protocol evidence, the ``LoxoneCommandRejected`` the health pass
    caught, and the owner can act on it in Loxone Config.
    """
    _create(hass, entry, _issue_id("sys_info_refused", entry), "sys_info_refused")


def issue_worthy_severity(severity: Severity) -> bool:
    """Whether a Message Center entry's severity earns a repair issue.

    [I] which severities deserve an issue is ours (``sensor.md`` §7) and waits
    on ``LC-R.5a-10``; until it lands the mirror covers ``ERROR`` and
    ``CRITICAL`` — a warning the owner lives with daily must not pile up in
    the Issues page. Historic (resolved) entries never reach this: the
    summary of the pinned library counts them out [X].
    """
    return severity >= Severity.ERROR


def _message_center_issue_id(entry: LoxoneConfigEntry, message: MessageEntry) -> str:
    """Return the library's stable id for one message, scoped to this entry (``sensor.md`` §7)."""
    return message_center_issue_id(message.entry_uuid, namespace=f"{MESSAGE_CENTER_NAMESPACE}.{entry.entry_id}")


def _async_ids_matching(hass: HomeAssistant, entry: LoxoneConfigEntry, pattern: re.Pattern[str]) -> list[str]:
    """Ids of this entry's live issues whose id matches ``pattern`` — the keep list's source."""
    return [
        issue.issue_id
        for issue in ir.async_get(hass).issues.values()
        if issue.domain == DOMAIN and issue.config_entry_id == entry.entry_id and pattern.match(issue.issue_id)
    ]


_MESSAGE_CENTER_PATTERN: Final = re.compile(rf"^{MESSAGE_CENTER_NAMESPACE}\.")
_ALL_PATTERN: Final = re.compile(ISSUE_ID_PATTERN)


async def async_run_issue_checks(hass: HomeAssistant, entry: LoxoneConfigEntry, state: HealthState) -> None:
    """Re-check every B.29 issue for one loaded entry inside one refresh (``services-and-events.md`` §4).

    Called by ``health.py`` from its single pass (event loop only, as the
    refresh API requires). An entry that is not connected right now cannot be
    re-checked: its standing issues are **kept**, not deleted, so they do not
    blink across a reconnect. A failed Message Center fetch keeps only the
    message-centre issues; the entry-level keys were checked and re-raised or
    dropped as usual.
    """
    refresh = ir.async_refresh_issues(hass, DOMAIN, issue_id_pattern=ISSUE_ID_PATTERN, config_entry_id=entry.entry_id)
    with refresh:
        runtime = entry.runtime_data
        if not runtime.connected:
            refresh.async_keep(_async_ids_matching(hass, entry, _ALL_PATTERN))
            return
        # Loaded and connected: the pre-connect firmware floor was passed [D],
        # so the firmware issue is simply not re-raised and the refresh drops it.
        if runtime.session.https_status == HTTPS_STATUS_CERT_EXPIRED:  # [D] certificate expired
            _create(hass, entry, _issue_id("certificate_expired", entry), "certificate_expired")
        if entry.data.get(CONF_TOKEN_UNSECURE_PASSWORD) is True:  # [D] unsecurePass flag from the token data
            _create(
                hass,
                entry,
                _issue_id("weak_password", entry),
                "weak_password",
                is_fixable=True,
                data={ISSUE_DATA_ENTRY_ID: entry.entry_id},
            )
        if state.slots_exhausted:
            async_raise_event_slots_exhausted(hass, entry)
        if state.sys_info_refused:  # rights refusal of /jdev/sys/info, direct evidence [O] (WP-H.1)
            async_raise_sys_info_refused(hass, entry)
        if state.message_entries_checked:
            for message in state.message_entries:
                if not message.is_historic and issue_worthy_severity(message.severity_class):
                    _create(
                        hass,
                        entry,
                        _message_center_issue_id(entry, message),
                        "message_center_entry",
                        severity=ir.IssueSeverity.ERROR,
                        placeholders={"message_uuid": mask_hardware_ids(message.entry_uuid)},
                    )
        else:
            refresh.async_keep(_async_ids_matching(hass, entry, _MESSAGE_CENTER_PATTERN))


__all__ = [
    "ISSUE_ID_PATTERN",
    "ISSUE_KEY_REPLACED",
    "async_delete_miniserver_replaced",
    "async_raise_event_slots_exhausted",
    "async_raise_firmware_unsupported",
    "async_raise_miniserver_replaced",
    "async_raise_sys_info_refused",
    "async_replaced_serial",
    "async_run_issue_checks",
    "issue_worthy_severity",
]


def _identity_mismatch(hass: HomeAssistant, entry: LoxoneConfigEntry, new_serial: str) -> None:
    """Raise the replaced card for the serial that answered (the identity check, ``__init__.py``)."""
    async_raise_miniserver_replaced(hass, entry, new_serial=new_serial)


async def _async_retire_old_duplicate_ids(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Drop the duplicate-uuid cards whose id is the uuid itself, the format up to 0.3.0.

    Home Assistant keeps the id of a non-persistent issue on disk, so the old
    ones would stay in every diagnostics download. This runs after the plan has
    raised the cards that still apply, so an ignored card stays ignored.
    """
    registry = ir.async_get(hass)
    prefix = duplicate_issue_prefix(entry.entry_id)
    old = [
        issue
        for issue in registry.issues.values()
        if issue.domain == DOMAIN and issue.issue_id.startswith(prefix) and "-" in issue.issue_id[len(prefix) :]
    ]
    for issue in old:
        current = duplicate_issue_id(entry.entry_id, issue.issue_id[len(prefix) :])
        if issue.dismissed_version is not None and registry.async_get_issue(DOMAIN, current) is not None:
            ir.async_ignore_issue(hass, DOMAIN, current, ignore=True)
        ir.async_delete_issue(hass, DOMAIN, issue.issue_id)


#: The setup-failure cards join the identity check and the firmware refusal (``features.py``).
FEATURE: Final = Feature(
    identity_confirmed=async_delete_miniserver_replaced,
    identity_mismatch=_identity_mismatch,
    firmware_refused=async_raise_firmware_unsupported,
    before_updates=_async_retire_old_duplicate_ids,
)
