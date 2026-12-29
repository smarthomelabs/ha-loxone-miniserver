"""The issue ids of the duplicate-uuid repair, and what they stand for.

Home Assistant writes every issue id of the domain into every diagnostics
download, also those of a disabled entry, and lists the texts of an issue to
every signed-in user. A control's uuid can end in a Miniserver's hardware
address, so the id is a keyed digest of the uuid. The key is random, made once
per install and kept in ``.storage``: different uuids have different ids, an id
stays the same over restarts, and without the key it cannot be searched for the
few unknown digits of an address. The names behind a card are looked up when an
administrator opens it (:func:`clash_details`).

Up to 0.3.0 the id ended in the uuid itself. :func:`async_prepare_ids` retires
those ids for the whole domain before any entry is set up. An entry that is
disabled or cannot connect raises no card yet, so the ignored ones are
remembered until that entry has planned (:func:`_async_carry_ignored_over`).
"""

import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .features import Feature
from .hardware_ids import mask_hardware_ids

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

ISSUE_KEY_DUPLICATE: Final = "duplicate_uuid_across_miniservers"

_STORE_VERSION: Final = 1
_KEY_BYTES: Final = 32


@dataclass(slots=True)
class _DuplicateIds:
    """The install's key, the ignored cards that wait for their entry, and what each raised card stands for."""

    store: Store[dict[str, Any]]
    key: bytes
    ignored: set[str]
    #: ``issue id -> (entry id, platform, uuid)`` of the cards raised since the start.
    clashes: dict[str, tuple[str, str, str]] = field(default_factory=dict)

    async def async_save(self) -> None:
        """Write the key and the waiting cards."""
        await self.store.async_save({"key": self.key.hex(), "ignored": sorted(self.ignored)})


_DATA: Final[HassKey[_DuplicateIds]] = HassKey(f"{DOMAIN}_duplicate_ids")


def _entry_prefix(entry_id: str) -> str:
    """Return what every duplicate-uuid issue id of one entry starts with."""
    return f"{ISSUE_KEY_DUPLICATE}_{entry_id}_"


def duplicate_issue_id(hass: HomeAssistant, entry_id: str, uid: str) -> str:
    """Return the issue id of one duplicate uuid on one entry (module docstring)."""
    digest = hmac.new(hass.data[_DATA].key, uid.encode(), hashlib.sha256).hexdigest()
    return f"{_entry_prefix(entry_id)}{digest[:32]}"


def note_clash(hass: HomeAssistant, entry_id: str, platform: str, uid: str) -> str:
    """Remember what the card of this clash stands for, and return its issue id."""
    issue_id = duplicate_issue_id(hass, entry_id, uid)
    hass.data[_DATA].clashes[issue_id] = (entry_id, platform, uid)
    return issue_id


def clash_details(hass: HomeAssistant, issue_id: str) -> dict[str, str] | None:
    """Name the control and the entry that serves it, or return ``None`` when the clash is over.

    For the repair form only, which needs an administrator. The control's name
    is the one the first Miniserver reports: a copied project names the same
    control.
    """
    if (clash := hass.data[_DATA].clashes.get(issue_id)) is None:
        return None
    entry_id, platform, uid = clash
    registry = er.async_get(hass)
    holder = registry.async_get(registry.async_get_entity_id(platform, DOMAIN, uid) or "")
    if holder is None or holder.config_entry_id is None or holder.config_entry_id == entry_id:
        return None
    other = hass.config_entries.async_get_entry(holder.config_entry_id)
    return {
        "control": holder.name or holder.original_name or holder.entity_id,
        "unique_id": mask_hardware_ids(uid),
        "other_entry": other.title if other is not None else holder.config_entry_id,
    }


async def _async_load(hass: HomeAssistant) -> _DuplicateIds:
    """Read the key back, or make one; an unreadable store must not stop the integration."""
    store: Store[dict[str, Any]] = Store(hass, _STORE_VERSION, f"{DOMAIN}.duplicate_ids", private=True)
    try:
        stored = await store.async_load()
        if stored is not None:
            key = bytes.fromhex(stored["key"])
            if len(key) == _KEY_BYTES:
                return _DuplicateIds(store, key, set(stored["ignored"]))
    except HomeAssistantError, NotImplementedError, KeyError, TypeError, ValueError:
        _LOGGER.info("The ids of the duplicate control repairs are unreadable and start over")
    state = _DuplicateIds(store, secrets.token_bytes(_KEY_BYTES), set())
    await state.async_save()
    return state


async def async_prepare_ids(hass: HomeAssistant) -> None:
    """Load the key and retire the ids of 0.3.0, of every entry, before any entry is set up."""
    state = hass.data[_DATA] = await _async_load(hass)
    registry = ir.async_get(hass)
    old: list[str] = []
    for issue in registry.issues.values():
        if issue.domain != DOMAIN or not issue.issue_id.startswith(f"{ISSUE_KEY_DUPLICATE}_"):
            continue
        entry_id, _, uid = issue.issue_id.removeprefix(f"{ISSUE_KEY_DUPLICATE}_").partition("_")
        if "-" not in uid:
            continue  # a digest: a uuid always has its dashes
        old.append(issue.issue_id)
        if issue.dismissed_version is not None:
            state.ignored.add(duplicate_issue_id(hass, entry_id, uid))
    if not old:
        return
    await state.async_save()  # first: the old card is the only other place that knows it was ignored
    for issue_id in old:
        ir.async_delete_issue(hass, DOMAIN, issue_id)


async def _async_forget_waiting(hass: HomeAssistant, entry_id: str) -> None:
    """Drop the ignored cards that wait for this entry."""
    state = hass.data[_DATA]
    waiting = {issue_id for issue_id in state.ignored if issue_id.startswith(_entry_prefix(entry_id))}
    if waiting:
        state.ignored -= waiting
        await state.async_save()


async def _async_carry_ignored_over(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Ignore the cards this entry's plan raised again under their new id, once."""
    registry = ir.async_get(hass)
    for issue_id in hass.data[_DATA].ignored:
        if issue_id.startswith(_entry_prefix(entry.entry_id)) and registry.async_get_issue(DOMAIN, issue_id):
            ir.async_ignore_issue(hass, DOMAIN, issue_id, ignore=True)
    await _async_forget_waiting(hass, entry.entry_id)


async def _async_remove_entry(hass: HomeAssistant, entry_id: str) -> None:
    """Forget what is kept for a removed entry; Home Assistant deletes its cards."""
    if _DATA not in hass.data:  # every entry is disabled: the domain was never set up
        await async_prepare_ids(hass)
    clashes = hass.data[_DATA].clashes
    for issue_id in [key for key in clashes if key.startswith(_entry_prefix(entry_id))]:
        del clashes[issue_id]
    await _async_forget_waiting(hass, entry_id)


#: The ids are ready before any entry plans, and the ignored cards follow once it has (``features.py``).
FEATURE: Final = Feature(
    prepare_domain=async_prepare_ids,
    before_updates=_async_carry_ignored_over,
    remove_entry=_async_remove_entry,
)
