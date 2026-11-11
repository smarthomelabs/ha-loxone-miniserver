"""Config subentry flows of a Miniserver entry (extension point, WP-B.4).

A Miniserver is one config entry; subentries are reserved for things that
hang off it. WP-B.27 adds the ``value_link`` subentry type here (owner
decision D17) and nothing else edits ``config_flow.py`` for it: the flow
handler only delegates to :func:`async_get_supported_subentry_types`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry, ConfigSubentryFlow


def async_get_supported_subentry_types(config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:  # noqa: ARG001 - WP-B.27 reads the entry
    """Return the subentry types an entry supports: none yet (WP-B.27 adds ``value_link``)."""
    return {}
