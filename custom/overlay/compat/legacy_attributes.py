"""The five static state attributes a taken-over entry keeps (owner decision D-4, audit M3).

``uuid``, ``device_type``, ``state_uuid``, ``room`` and ``category`` never
change at runtime and travel in device diagnostics on a plain entry. Automations
written against the legacy integration may read them from the state, so an
entry carrying takeover data with ``legacy_compat`` on keeps them there until
the bridge release line ends (core plan §1.4). The attribute values come from
the core-bound :func:`~..entity.static_attributes_of`, which diagnostics uses
too, so the two never drift; this module only decides *whether* an entry
keeps them on its states.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .takeover.legacy import legacy_compat_enabled

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry


def legacy_attributes_wanted(entry: LoxoneConfigEntry) -> bool:
    """Whether *entry* keeps the five static attributes on its states: takeover data and ``legacy_compat`` on."""
    return legacy_compat_enabled(entry)
