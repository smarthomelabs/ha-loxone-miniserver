"""The seams a wrapping build fills: one registered set of answers, core defaults otherwise (WP-P.20).

The core-bound tree imports nothing outside itself. A build that wraps it (the
custom distribution's overlay ``__init__.py``) changes seven answers without
the core importing that build: it calls :func:`register` once, at import of
its own package, and every core reader asks :func:`current`. The direction is
one way, overlay into core; core code never names the overlay.

The core answers, used when nothing registered, are what core does on its own:

``cleanup_held``
    ``False``: the stale sweep (``stale.py``), the option sweep
    (``platform_setup.py``) and the mood-scene sweeps (``scene.py``) always
    act on their own rule. A wrapping build holds them back while an entry
    still has something to review first.
``judge_first_mood_list``
    ``False``: a controller's first mood list is judged like every later one.
``report_unbacked_mood_row``
    nothing: with ``cleanup_held`` false and no first list judged this is never
    reached on core; a wrapping build records the row in its own report.
``legacy_state_attributes``
    ``False``: a state carries the lock attributes only; the static
    attributes travel in device diagnostics (``entity.static_attributes_of``).
``after_platforms`` / ``after_start``
    nothing: the core hooks run no extra steps of their own. A wrapping
    build runs its takeover report between the platform forward and the
    first push update, and its compat start after the push stream runs
    (WP P.23a2, review M1) — both inside the core setup's error mapping,
    at the positions :mod:`.__init__` calls them.
``diagnostics``
    nothing: the entry download has no extra ``config`` sections. A wrapping
    build adds facts and counts about what it keeps in ``entry.data``, never
    names or entity ids: the download is attached to public reports.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping
    from typing import Any

    from homeassistant.core import HomeAssistant

    from .runtime import LoxoneConfigEntry


def _never_held(_hass: HomeAssistant, _entry: LoxoneConfigEntry) -> bool:
    return False


def _never_first(_hass: HomeAssistant, _entry: LoxoneConfigEntry, _uuid_action: str) -> bool:
    return False


def _no_report(_hass: HomeAssistant, _entry: LoxoneConfigEntry, _entity_id: str, *, first_list: bool) -> None:  # noqa: ARG001 - the seam's signature
    return None


def _no_legacy_attributes(_entry: LoxoneConfigEntry) -> bool:
    return False


def _no_diagnostics(_entry: LoxoneConfigEntry) -> Mapping[str, Any]:
    return {}


async def _no_step(_hass: HomeAssistant, _entry: LoxoneConfigEntry) -> None:
    return None


@dataclass(frozen=True, slots=True, kw_only=True)
class Extension:
    """The seven answers a wrapping build may replace (module docstring); every field has the core default."""

    #: Whether every registry cleanup of the entry waits (stale, option and mood-scene sweeps).
    cleanup_held: Callable[[HomeAssistant, LoxoneConfigEntry], bool] = _never_held
    #: Whether this list is the controller's first one that must be reported, never deleted; marks it judged.
    judge_first_mood_list: Callable[[HomeAssistant, LoxoneConfigEntry, str], bool] = _never_first
    #: Record one registry row the first list does not back, instead of removing it.
    report_unbacked_mood_row: Callable[..., None] = _no_report
    #: Whether the entry's states keep the static attributes (decided once per entity).
    legacy_state_attributes: Callable[[LoxoneConfigEntry], bool] = _no_legacy_attributes
    #: Run the wrapping build's step between the platform forward and ``start_updates()`` (WP P.23a2).
    after_platforms: Callable[[HomeAssistant, LoxoneConfigEntry], Awaitable[None]] = _no_step
    #: Run the wrapping build's step after ``start_updates()``, last inside the setup's error mapping.
    after_start: Callable[[HomeAssistant, LoxoneConfigEntry], Awaitable[None]] = _no_step
    #: Extra ``config`` sections of the entry diagnostics: facts and counts, no names or ids.
    diagnostics: Callable[[LoxoneConfigEntry], Mapping[str, Any]] = _no_diagnostics


#: The core answers (module docstring).
CORE: Final = Extension()
_registered: Final[list[Extension]] = [CORE]


def register(extension: Extension) -> None:
    """Make *extension* the answer for every entry; a wrapping build calls this at import, once."""
    _registered[0] = extension


def current() -> Extension:
    """Return the registered answers, or :data:`CORE` when no build registered any."""
    return _registered[0]
