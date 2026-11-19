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
<raw document>}`` under ``.storage/loxone_miniserver.structure.<entry id>``.
The document is project data: it carries no credential, but it *is* the
project — never log it and never hand it to a shareable payload. A removed
entry has no use for it, so :func:`async_remove_structure_store` deletes it
in :func:`.entry.async_remove_entry`.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final, cast

from homeassistant.helpers.storage import Store

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

#: The store version of the structure cache.
STRUCTURE_STORE_VERSION: Final = 1


def structure_store_key(entry_id: str) -> str:
    """Return the storage key of one entry's structure cache (``.storage/loxone_miniserver.structure.<entry id>``)."""
    return f"{DOMAIN}.structure.{entry_id}"


class StructureFileStore:
    """One entry's structure cache, shaped as the library's ``StructureStore`` protocol.

    The protocol round-trips raw file bytes plus the ``lastModified`` marker;
    Home Assistant's ``Store`` persists JSON, so the document is kept as the
    parsed dict and re-serialised on load. A document the session has just
    parsed is what the library hands to :meth:`save`, so the round trip stays
    inside one JSON dialect.
    """

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Bind the store to one config entry."""
        self._store: Store[dict[str, Any]] = Store(hass, STRUCTURE_STORE_VERSION, structure_store_key(entry_id))

    async def load(self) -> tuple[bytes, str] | None:
        """Return ``(body, last_modified marker)``, or ``None`` when nothing usable is stored.

        A store that does not hold the documented shape (an interrupted write,
        a foreign file) reads as "nothing stored", so the session re-downloads
        instead of failing the pass.
        """
        data = await self._store.async_load()
        if data is None:
            return None
        marker = data.get("last_modified")
        document = data.get("structure")
        if not isinstance(marker, str) or not isinstance(document, dict):
            return None
        body = json.dumps(document).encode()
        return body, marker

    async def save(self, body: bytes, last_modified: str) -> None:
        """Persist one downloaded document with the marker it answers.

        ``body`` is what the library has just parsed as a structure, so it is
        JSON by construction; the parse result is stored, never the bytes.
        """
        document = cast("dict[str, Any]", json.loads(body))
        await self._store.async_save({"last_modified": last_modified, "structure": document})


async def async_remove_structure_store(hass: HomeAssistant, entry_id: str) -> None:
    """Delete one entry's structure cache: the entry was removed."""
    await Store[dict[str, Any]](hass, STRUCTURE_STORE_VERSION, structure_store_key(entry_id)).async_remove()
