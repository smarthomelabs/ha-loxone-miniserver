"""The entry-scoped structure cache behind the library's ``structure_store`` seam (WP-B.25).

The library compares ``jdev/sps/LoxAPPversion3`` with the marker of the
structure it is about to apply and downloads ``data/LoxAPP3.json`` only when
the marker moved [D R04 §2.4 step 5, citing Structure File v17 p. 9 and
Communicating v16 p. 25]. Without a cache the whole file is re-downloaded on
every connect; this module is the persistent half, one seam like the token
store (library ``docs/contract.md`` §StructureStore, CG-F12-7): the session
gets a :class:`StructureFileStore` as ``structure_store=`` on every connect,
loads the last document through it and saves the raw bytes back after each
download (``StructureStore`` protocol, aioloxone ``contract.py``).

One entry-scoped ``Store`` holds ``{"last_modified": marker, "structure":
<raw document as text>}`` under ``.storage/loxone_miniserver.structure.<entry
id>``. The document is project data: it carries no credential, but it *is* the
project — never log it and never hand it to a shareable payload. A removed
entry has no use for it, so :func:`async_remove_structure_store` deletes it
in :func:`.entry.async_remove_entry`.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Final

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .features import Feature

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

#: The store version of the structure cache.
STRUCTURE_STORE_VERSION: Final = 1


def structure_store_key(entry_id: str) -> str:
    """Return the storage key of one entry's structure cache (``.storage/loxone_miniserver.structure.<entry id>``)."""
    return f"{DOMAIN}.structure.{entry_id}"


class StructureFileStore:
    """One entry's structure cache, shaped as the library's ``StructureStore`` protocol.

    The protocol round-trips raw file bytes plus the ``lastModified`` marker.
    Home Assistant's ``Store`` persists JSON, so the document rides as its
    UTF-8 text: no parse, no re-encode of a multi-megabyte file on the event
    loop, and the bytes that come back are the bytes that went in (review 6).
    """

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Bind the store to one config entry."""
        self._entry_id = entry_id
        self._store: Store[dict[str, Any]] = Store(hass, STRUCTURE_STORE_VERSION, structure_store_key(entry_id))

    async def load(self) -> tuple[bytes, str] | None:
        """Return ``(body, last_modified marker)``, or ``None`` when nothing usable is stored.

        A store the entry cannot read — a wrong type such as a list or a
        string, an unsupported store version (a downgrade after a future
        bump), an interrupted write, a foreign file (review 3) — reads as
        "nothing stored" and is named in one log line without content: the
        session re-downloads and :meth:`save` heals the store. Setup must
        never hinge on the cache.
        """
        try:
            data = await self._store.async_load()
        except HomeAssistantError, ValueError:
            _LOGGER.info(
                "The structure cache of entry %s is unreadable and will be rewritten after the next download",
                self._entry_id,
            )
            return None
        if data is None:
            _LOGGER.debug("structure cache miss: no record stored for entry %s yet", self._entry_id)
            return None
        if not isinstance(data, dict):
            _LOGGER.info(
                "The structure cache of entry %s holds a %s instead of a record and will be rewritten"
                " after the next download",
                self._entry_id,
                type(data).__name__,
            )
            return None
        marker = data.get("last_modified")
        document = data.get("structure")
        if not isinstance(marker, str) or not isinstance(document, str):
            _LOGGER.debug("structure cache miss: the record of entry %s has an unexpected shape", self._entry_id)
            return None
        _LOGGER.debug("structure cache loaded for marker %s", marker)
        return document.encode(), marker

    async def save(self, body: bytes, last_modified: str) -> None:
        """Persist one downloaded document with the marker it answers.

        ``body`` is the raw file the library just fetched — a document of
        megabytes that must not be re-encoded on the event loop (review 6,
        library transport spec: the bytes are never re-encoded). It is stored
        as its UTF-8 text, so Home Assistant's JSON store writes it as one
        string and :meth:`load` returns the very same bytes; only the marker
        is examined in between. The log line names the marker, never the
        document (review 4): a ``saved`` line is exactly a file fetch, which
        is what the live checks count — the library itself does not log the
        file fetch.
        """
        await self._store.async_save({"last_modified": last_modified, "structure": body.decode()})
        _LOGGER.debug("structure cache saved for marker %s", last_modified)


async def async_remove_structure_store(hass: HomeAssistant, entry_id: str) -> None:
    """Delete one entry's structure cache: the entry was removed."""
    await Store[dict[str, Any]](hass, STRUCTURE_STORE_VERSION, structure_store_key(entry_id)).async_remove()


#: The structure cache joins every session the entry builds and goes with the entry (``features.py``).
FEATURE: Final = Feature(structure_store=StructureFileStore, remove_entry=async_remove_structure_store)
