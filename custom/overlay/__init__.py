"""The custom build's entry hooks: the core hooks plus the takeover and the compat shims (WP-P.20, core plan §1.3).

The core-bound ``__init__.py`` (``_core/__init__.py`` in the custom build,
written by ``scripts/build_custom.py``) knows nothing of the legacy ``loxone``
integration. This file wraps its hooks and adds, in this order:

``async_setup``
    the core domain setup (the actions), then the whole ``loxone.*`` alias
    home (WP-C.6 / audit M2: the initial reassessment, the started re-check
    and the config-entry-change listener).

``async_setup_entry``
    1. **the adoption, before the core setup** (core plan §1.3/§1.4): it moves
       the legacy entry's registry records under this entry, entities before
       devices (AGENTS.md takeover contract). It reads only the registries and
       the entry, so it runs before the session is even built - a failed
       connect or a different Miniserver answering no longer keeps the
       records under the legacy entry; a retry finds nothing left to move
       (the adoption is idempotent). Its own refusals (blocked, conflict)
       fail the setup before anything connects.
    2. the core setup, with two steps inside its error mapping:
       ``after_platforms`` - :func:`~.compat.takeover.adopt.async_finish_after_platforms`,
       the "not continued" report, which must run after the platforms
       registered what they serve and before the first push update (the
       first mood list can arrive inside ``start_updates()``, and its
       judgement reads the closed phase, ``scene.py``);
       ``after_start`` - the takeover scanner, the finish/rollback issue
       refresh, the alias re-check for this entry, the legacy event bridge
       and the ``legacy_compat`` bridge card (WP-P.20b), last because nothing
       after them may fail the setup.

``async_unload_entry``
    the core unload, then the alias reassessment (WP-C.6 review L5: the
    removed entry is unloaded before its removal completes, and an
    options reload may drop the last compat-wanting entry). The bridge goes
    with the entry's own unload callbacks (``compat/takeover/shims.py``).

Importing this package registers the custom build's answers to the core
seams (:mod:`.extension`, :data:`.compat.hooks.COMPAT_EXTENSION`): the
takeover review gate that holds every registry cleanup, the first-mood-list
report and the five legacy state attributes. The core-bound modules ask the
registered answers and never import ``compat`` (WP-P.20a fix round 2).

Importing this package also registers the takeover's repair fix flows
(``takeover_finish_…``, ``takeover_rollback_…``, WP-C.4): Home Assistant
imports the integration package before its ``repairs`` platform, so a repair
opened on a fresh start finds them.

Every other hook is the core one, re-exported unchanged. Code inside the core
hooks reads its own globals in ``_core/__init__.py``: a test that patches one
patches it there.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ._core import (
    CONFIG_SCHEMA,
    async_migrate_entry,
    async_remove_config_entry_device,
    async_remove_entry,
)
from ._core import async_setup as _core_async_setup
from ._core import async_setup_entry as _core_async_setup_entry
from ._core import async_unload_entry as _core_async_unload_entry
from .compat import takeover
from .compat.bridge_issue import async_refresh_bridge_issue
from .compat.hooks import COMPAT_EXTENSION
from .compat.takeover import issues as takeover_issues
from .compat.takeover import repairs as _takeover_repairs  # noqa: F401 - side effect: fix-flow registration
from .compat.takeover import scanner as takeover_scanner
from .compat.takeover.shims import (
    async_note_legacy_entry,
    async_setup_legacy_event_bridge,
    async_setup_legacy_shims,
)
from .extension import register as _register_extension
from .services import async_setup_services

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .runtime import LoxoneConfigEntry

__all__ = [
    "CONFIG_SCHEMA",
    "async_migrate_entry",
    "async_remove_config_entry_device",
    "async_remove_entry",
    "async_setup",
    "async_setup_entry",
    "async_setup_services",
    "async_unload_entry",
]

# The core seams answer for the takeover from here on (module docstring): the
# package is imported before any platform, flow or repairs module runs.
_register_extension(COMPAT_EXTENSION)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set the domain up as core does, then the ``loxone.*`` alias home (WP-C.6)."""
    await _core_async_setup(hass, config)  # always True: the actions cannot fail to register
    async_setup_legacy_shims(hass)
    return True


async def _async_finish_takeover(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """After the platform forward: the takeover's "not continued" report and the phase close (WP-C.3)."""
    await takeover.async_finish_after_platforms(hass, entry, entry.runtime_data.plan)


async def _async_start_compat(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """After the core start: scanner, takeover issues, bridge card, alias re-check, legacy event bridge."""
    # WP-C.5: the takeover scan (no-op on a plain entry); its first pass
    # waits for Home Assistant to be started, so no config is read yet.
    await takeover_scanner.async_setup_scanner(hass, entry)
    # WP-C.4: the finish/rollback cards, re-checked on every setup inside
    # their own issue refresh - the refresh wraps the check, never the
    # platform forward (services-and-events.md §4). No-op on a plain entry.
    await takeover_issues.async_refresh_takeover_issues(hass, entry)
    # WP-C.6 compat shims last (nothing after them may fail the setup): the
    # alias re-check covers a foreign `loxone` entry that unloaded since the
    # last check, and the bridge starts the legacy events / inbound
    # listeners for a taken-over entry whose option is on.
    async_note_legacy_entry(hass, entry.entry_id)
    await async_setup_legacy_event_bridge(hass, entry)
    # WP-P.20b (core plan §1.4 item 4): the bridge card for a compat entry —
    # what ends when the custom folder goes; retired by the same pass when
    # the switch is off. Raising an issue cannot fail the setup.
    async_refresh_bridge_issue(hass, entry)


async def async_setup_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Adopt the legacy records first, then the core setup with the takeover's two steps (module docstring)."""
    await takeover.async_adopt_if_needed(hass, entry)
    # WP-P.20b2 (P.20b review item 1): reconcile the bridge card from the saved
    # options before the connection-dependent setup. Home Assistant saves the
    # options before scheduling the reload, so an entry whose Miniserver is
    # unreachable still loses the card when the owner turns the switch off:
    # the post-start step alone never runs on a retrying setup.
    async_refresh_bridge_issue(hass, entry)
    # WP P.23a (review B1): the core hook takes no extra steps (PR 1 has nothing
    # behind them); the takeover runs its two steps right after, once the core
    # setup has returned without error.
    await _core_async_setup_entry(hass, entry)
    await _async_finish_takeover(hass, entry)
    await _async_start_compat(hass, entry)


async def async_unload_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Unload as core does, then reassess the ``loxone.*`` aliases (WP-C.6 review L5)."""
    await _core_async_unload_entry(hass, entry)
    async_note_legacy_entry(hass, entry.entry_id, unloading=True)
