"""The entry's optional features: one hook list that later modules join (WP-P.21r).

The config-entry hooks in ``__init__.py``, the session helpers in ``entry.py``,
the planner in ``platform_setup.py`` and the config flow do what every entry
needs: connect, register the hub and the control devices, plan, forward the
platforms, start the push stream, unload, remove. Everything else is a feature
module that *joins* those steps instead of being called by name: the actions
(``services.py``), the repair cards (``issues.py``), the structure cache
(``structure_cache.py``), the structure watch (``dynamic.py``), value links,
unsupported controls, the health pass, stale devices, selective import and the
options and subentry flows.

A feature module declares one module-level :data:`FEATURE`, a :class:`Feature`
whose fields are the steps it takes part in. Its name goes into
``const.FEATURES``; that one line is the whole registration, the same shape as a
platform's line in ``const.PLATFORMS``. No core-bound module that every entry
needs names a feature module, so a Home Assistant core pull request carries the
entry hooks without the features that later pull requests add.

The order of ``const.FEATURES`` is the order in which features run inside one
step; the step order is fixed here and in the callers:

1. ``prepare_domain``, then ``setup_domain``, from ``async_setup``;
2. ``structure_store`` when a session is built (the first one wins);
3. ``identity_mismatch`` / ``identity_confirmed`` from the identity check;
4. ``control_excluded`` while the entry is planned;
5. ``before_updates`` after the platforms are forwarded (and after a wrapping
   build's ``after_platforms``, :mod:`.extension`), before ``start_updates()``;
6. ``after_updates`` after ``start_updates()``, before a wrapping build's
   ``after_start`` (:mod:`.extension`);
7. ``structure_changed`` on each ``StructureChanged`` event, as an entry task;
8. ``firmware_refused`` when ``connect()`` refuses the firmware;
9. ``remove_entry`` from ``async_remove_entry``, after the area record is gone;
10. ``remove_device`` from ``async_remove_config_entry_device`` (the first
    feature that answers decides; none refuses);
11. ``options_flow`` and ``subentry_types`` from the config flow's classmethods.

The feature modules load with the package in Home Assistant's import executor.
Entry setup loads the platform modules through Home Assistant's platform loader.
"""

import importlib
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .const import FEATURES

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine, Mapping
    from typing import Any

    from aioloxone import StructureChanged, StructureStore
    from aioloxone.structure import Control
    from homeassistant.config_entries import ConfigSubentryFlow, OptionsFlow
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import AnyDeviceEntry

    from .runtime import LoxoneConfigEntry

    #: One entry step a feature runs inside the setup's error mapping.
    type EntryStep = Callable[[HomeAssistant, LoxoneConfigEntry], Awaitable[None]]
    #: The structure-change step, run as an entry task.
    type StructureStep = Callable[[HomeAssistant, LoxoneConfigEntry, StructureChanged], Coroutine[Any, Any, None]]

_PACKAGE = __name__.rpartition(".")[0]


@dataclass(frozen=True, slots=True, kw_only=True)
class Feature:
    """The steps one feature module takes part in (module docstring); every field is optional."""

    #: What must be ready before any entry of the domain is set up.
    prepare_domain: Callable[[HomeAssistant], Awaitable[None]] | None = None
    #: Domain-level setup from ``async_setup``: the actions (``action-setup``).
    setup_domain: Callable[[HomeAssistant], None] | None = None
    #: The structure cache a session of the entry reads and writes, built from the entry id.
    structure_store: Callable[[HomeAssistant, str], StructureStore] | None = None
    #: The entry's own serial answered a setup that got past the login.
    identity_confirmed: Callable[[HomeAssistant, LoxoneConfigEntry], None] | None = None
    #: Another serial answered at the entry's address (the new serial is passed).
    identity_mismatch: Callable[[HomeAssistant, LoxoneConfigEntry, str], None] | None = None
    #: An entry option excludes this control, ``(options, control, parent)``.
    control_excluded: Callable[[Mapping[str, object], Control, Control | None], bool] | None = None
    #: After the platforms are forwarded, before the push stream starts.
    before_updates: EntryStep | None = None
    #: After the push stream started.
    after_updates: EntryStep | None = None
    #: The session applied a new structure.
    structure_changed: StructureStep | None = None
    #: ``connect()`` refused a firmware below the library's floor.
    firmware_refused: Callable[[HomeAssistant, LoxoneConfigEntry], None] | None = None
    #: The entry is being removed, by entry id.
    remove_entry: Callable[[HomeAssistant, str], Awaitable[None]] | None = None
    #: Whether the user may delete this device of the entry.
    remove_device: Callable[[HomeAssistant, LoxoneConfigEntry, AnyDeviceEntry], bool] | None = None
    #: The entry's options flow.
    options_flow: Callable[[], OptionsFlow] | None = None
    #: The subentry types the entry offers right now.
    subentry_types: Callable[[LoxoneConfigEntry], dict[str, type[ConfigSubentryFlow]]] | None = None


def load() -> None:
    """Import every module named in ``const.FEATURES``; ``__init__.py`` calls this once, at import."""
    for name in FEATURES:
        importlib.import_module(f"{_PACKAGE}.{name}")


def features() -> tuple[Feature, ...]:
    """Every registered feature, in ``const.FEATURES`` order.

    Read from the loaded modules each time, so a test that replaces a module's
    :data:`FEATURE` steers the next call. A module is looked up in
    ``sys.modules`` only: :func:`load` imported it, and nothing imports in the
    event loop here.
    """
    found: list[Feature] = []
    for name in FEATURES:
        feature: Feature = sys.modules[f"{_PACKAGE}.{name}"].FEATURE
        found.append(feature)
    return tuple(found)


# One runner per step, so a caller makes one call and the order rule lives here.


async def async_prepare_domain(hass: HomeAssistant) -> None:
    """Run every feature's step that must be done before the first entry is set up."""
    for feature in features():
        if feature.prepare_domain is not None:
            await feature.prepare_domain(hass)


def setup_domain(hass: HomeAssistant) -> None:
    """Run every feature's domain setup (``async_setup``); each is a plain callback."""
    for feature in features():
        if feature.setup_domain is not None:
            feature.setup_domain(hass)


def structure_store(hass: HomeAssistant, entry_id: str) -> StructureStore | None:
    """Return the structure cache the first feature that offers one builds, or ``None``."""
    for feature in features():
        if feature.structure_store is not None:
            return feature.structure_store(hass, entry_id)
    return None


def identity_confirmed(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Tell every feature the entry's own serial answered."""
    for feature in features():
        if feature.identity_confirmed is not None:
            feature.identity_confirmed(hass, entry)


def identity_mismatch(hass: HomeAssistant, entry: LoxoneConfigEntry, new_serial: str) -> None:
    """Tell every feature another serial answered at the entry's address."""
    for feature in features():
        if feature.identity_mismatch is not None:
            feature.identity_mismatch(hass, entry, new_serial)


def control_excluded(options: Mapping[str, object], control: Control, parent: Control | None) -> bool:
    """Whether any feature's entry option excludes ``control``."""
    return any(
        feature.control_excluded is not None and feature.control_excluded(options, control, parent)
        for feature in features()
    )


async def async_before_updates(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Run every feature's step that comes before the push stream starts."""
    for feature in features():
        if feature.before_updates is not None:
            await feature.before_updates(hass, entry)


async def async_after_updates(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Run every feature's step that comes after the push stream started."""
    for feature in features():
        if feature.after_updates is not None:
            await feature.after_updates(hass, entry)


def structure_changed_steps() -> list[StructureStep]:
    """Return every feature's structure-change step; the session-event handler runs each as an entry task."""
    return [feature.structure_changed for feature in features() if feature.structure_changed is not None]


def firmware_refused(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Tell every feature ``connect()`` refused the firmware."""
    for feature in features():
        if feature.firmware_refused is not None:
            feature.firmware_refused(hass, entry)


async def async_remove_entry(hass: HomeAssistant, entry_id: str) -> None:
    """Run every feature's removal step for the entry."""
    for feature in features():
        if feature.remove_entry is not None:
            await feature.remove_entry(hass, entry_id)


def remove_device(hass: HomeAssistant, entry: LoxoneConfigEntry, device: AnyDeviceEntry) -> bool:
    """Whether the user may delete ``device``: the first feature that judges devices decides, none refuses."""
    for feature in features():
        if feature.remove_device is not None:
            return feature.remove_device(hass, entry, device)
    return False


def options_flow() -> Callable[[], OptionsFlow] | None:
    """Return the first feature's options flow factory, or ``None`` when no feature brings one."""
    for feature in features():
        if feature.options_flow is not None:
            return feature.options_flow
    return None


def subentry_types(config_entry: LoxoneConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
    """Collect the subentry types every feature offers for ``config_entry`` now."""
    types: dict[str, type[ConfigSubentryFlow]] = {}
    for feature in features():
        if feature.subentry_types is not None:
            types.update(feature.subentry_types(config_entry))
    return types
