"""The ``scene`` platform: lighting moods and scene pushbuttons (WP-B.7, ``docs/spec/entities/scene.md``).

Two kinds of scene, both **commands, not state**:

* one scene per mood of a ``LightControllerV2``, taken from the controller's
  ``moodList`` **runtime text state** (a JSON array [D Structure File v17
  p. 95-96], parsed by the library's ``parse_mood_list``), never from the
  structure file and never by scraping another platform's entities
  (``scene.md`` §1/§4). **Every** entry becomes a scene — the off moods
  (``"0"``, ``"778"``) and the all-on mood (``"777"``) are entries like any
  other; their special meaning belongs to ``light.md`` §2's on-state rule, not
  to scene creation, and silently dropping id ``0`` is the defect ``scene.md``
  §1 forbids. Unique id ``<uuidAction>-<token>`` with the library's
  normalised mood token verbatim (frozen, ``scene.md`` §2; whether that
  spelling is the one a legacy install stored stays open as ``LC-R.5a-8``).
* one scene for a ``Pushbutton`` whose ``details.type`` is **511** [D §Pushbutton
  type table], unique id ``<uuidAction>-scene`` (registered in
  ``storage-layout.md`` §3 "New ids", ``unique_ids.NEW_SUFFIXES``; the hyphen
  keeps it apart from the frozen ``<uuidAction>/scene`` RGB-scene select).
  The scene does its work inside the Loxone program: activation fires the
  press and reads nothing back (``scene.md`` §1/§3).

Activation is the one command path (``commands.py``): a mood sends
``changeTo/{moodId}`` and the pushbutton ``pulse``, both awaited, a failure
reported to the caller; **nothing is published on the bus** and nothing sleeps
(``scene.md`` §3 — the legacy scene-delay behaviour is not reproduced). The
platform has no state to track and invents none: like a button it subscribes
to nothing but the shared ``jLocked`` stream.

The option ``generate_scenes`` (default on, key owned by B.4) gates **all**
scene creation (``scene.md`` §1, K-53). The type-511 row carries the plan's
``wanted`` gate; mood scenes are not plan rows (one entity per *mood*, a
runtime fact), so this module answers the same option itself and, on every
setup, retires the mood-shaped registry rows a switched-off option no longer
wants — the option *only*: never an excluded row, a read-only control or a
refused id, and never while the entry's takeover review is open, the scope
and the K-17 gate of ``platform_setup.async_remove_unplanned``
(``foundation.md`` §1.3) — so a flip reloads to no scenes and back, the ids
returning under their frozen shape (``scene.md`` §1).

The scene list follows the mood list live (owner decision Q2, ``scene.md``
§1): the first parsed list creates its scenes — as soon as the controller
pushes it, no timer — and each later list is diffed against it: an added mood
adds its scene, a removed mood removes its scene, a renamed mood updates the
name, an identical re-push does nothing. A mood that leaves and returns comes
back under the same frozen unique id. A ``moodList`` push that is not a JSON
list logs one warning naming the controller and leaves the scenes as they are
(``scene.md`` §4); entries the library's parser skips are not registered.

``PARALLEL_UPDATES = 1``: activations send commands through the platform
semaphore; the serialised latency is the accepted cost (``foundation.md`` §3,
owner decision O2).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, cast

from aioloxone import Command
from aioloxone.controls.inputs import Pushbutton
from aioloxone.controls.lighting import LightControllerV2, parse_mood_list
from aioloxone.structure import UNLOCKED, is_writable
from homeassistant.components.scene import Scene
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from . import platform_setup, selective, stale, unique_ids
from .commands import async_send, loxone_command
from .compat.takeover import adopt
from .compat.takeover.adopt import NOT_CONTINUED_NO_PLAN_ROW
from .const import CONF_GENERATE_SCENES, DEFAULT_GENERATE_SCENES, DOMAIN
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from aioloxone import StateValue, StructureChanged
    from aioloxone.controls.lighting import Mood
    from aioloxone.structure import Control
    from homeassistant.core import CALLBACK_TYPE, HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .runtime import LoxoneConfigEntry

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

_LOGGER = logging.getLogger(__name__)

#: The state whose pushed text carries the moods (``scene.md`` §1).
_MOOD_LIST: Final = "moodList"

CONTROLLER_TYPE: Final = LightControllerV2.loxone_type


# -------------------------------------------------------------------- row parts


def _is_scene_pushbutton(control: Control) -> bool:
    """Whether a ``Pushbutton`` block is the scene type [D §Pushbutton type table 511 = scene]."""
    return cast("Pushbutton", control).is_scene


def scene_pushbutton_id(control: Control) -> str:
    """Return the registered new id ``<uuidAction>-scene`` of a type-511 block (``scene.md`` §2)."""
    return unique_ids.new_id(control.uuid_action, "-scene", Pushbutton.loxone_type)


def scene_pushbutton_command(control: Control) -> str:
    """``pulse`` — "impulse on the output" [D Structure File v17 p. 110]; the scene runs inside the program."""
    return cast("Pushbutton", control).command_pulse()


def wants_scenes(_control: Control, _parent: Control | None, options: Mapping[str, Any]) -> bool:
    """Answer the scene rows' ``wanted`` gate: the entry option; a missing key is on (``storage-layout.md`` §1)."""
    return bool(options.get(CONF_GENERATE_SCENES, DEFAULT_GENERATE_SCENES))


def _mood_token_command(token: str) -> Callable[[Control], str]:
    """Build the per-mood command factory: ``changeTo/{moodId}`` with the token verbatim [D p. 97]."""

    def build(control: Control) -> str:
        return cast("LightControllerV2", control).command_change_mood(token)

    return build


# --------------------------------------------------------------------- entities


def _no_command(_control: Control) -> str:
    """Default ``activate_cmd``: a scene row without a command is a defect, never a silent no-op."""
    msg = "a scene row without a command"
    raise NotImplementedError(msg)


@dataclass(frozen=True, kw_only=True)
class LoxoneSceneDescription(LoxoneEntityDescription):
    """A Loxone scene: the one library builder an activation runs.

    Attributes:
        activate_cmd: The action segment an activation sends, built by the
            library from the control (may refuse by raising, e.g. an argument
            the control cannot take).
    """

    activate_cmd: Callable[[Control], str] = _no_command
    writes: bool = True


class LoxoneSceneEntity(LoxoneEntity, Scene):
    """One Loxone scene; it reports no device state and assumes none (``scene.md`` §1/§3)."""

    entity_description: LoxoneSceneDescription

    @loxone_command
    async def async_activate(self, **kwargs: Any) -> None:  # noqa: ARG002 - the scene service's shape; a Loxone scene takes no arguments
        """Send the row's command to the control's action uuid and await its reply."""
        await async_send(
            self,
            Command(uuid=self.control.uuid_action, action=self.entity_description.activate_cmd(self.control)),
        )

    def async_update_mood_name(self, name: str) -> None:
        """Follow a renamed mood (``scene.md`` §1); write nothing until the shown name moved.

        The registry's ``original_name`` follows on the state write: Home
        Assistant refreshes it when the calculated name differs. A write
        before the entity is added is a no-op (``entity`` guards on the
        platform state), so a rename racing the add is harmless.
        """
        if name != self.name:
            self._attr_name = name
            if self.entity_id is not None:  # a rename racing the first add writes nothing; the add itself will
                self.async_write_ha_state()


def _mood_unique_id(token: str) -> Callable[[Control], str]:
    """Build the frozen ``<uuidAction>-<token>`` unique id function of one mood."""

    def build(control: Control) -> str:
        return unique_ids.mood(control.uuid_action, token)

    return build


def mood_description(mood: Mood) -> LoxoneSceneDescription:
    """Build the description of one mood scene: frozen unique id, mood name shown as it is (``scene.md`` §2)."""
    return LoxoneSceneDescription(
        key="mood",
        name=mood.name,
        unique_id_fn=_mood_unique_id(mood.id),
        activate_cmd=_mood_token_command(mood.id),
    )


# ------------------------------------------------------------------ mood scenes


class _MoodScenes:
    """One controller's scenes follow its ``moodList`` state (``scene.md`` §1).

    Created during the platform's setup, before ``start_updates()``, so the
    first pushed list — a live Miniserver pushes it right after connecting —
    creates the scenes with no timer and no reload. The subscription follows a
    ``StructureChanged`` that moves the ``moodList`` stream (library contract
    §StructureChanged); when the control leaves the structure the subscription
    stops and the entities go with the control through B.25's gated sweep.

    Removal goes through the entity registry (``stale.py``'s pattern): removing
    the row makes the entity remove itself with its state, and a mood that
    returns re-registers under the frozen unique id, keeping its ``entity_id``
    and therefore its history (``scene.md`` §1, owner decision Q2). An entity's
    own ``async_remove`` alone would leave the row and an unavailable restored
    state behind. The first real list after a (re)subscribe also sweeps this
    controller's registry rows the list no longer carries — moods deleted
    while Home Assistant was down have no entity for the diff to remove —
    reported while the takeover review is open (K-17) **and** while this
    controller's first list after the takeover is still unjudged (R2-H1:
    Submit may have beaten that list), retired like the option pass only
    after both.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: LoxoneConfigEntry,
        control: Control,
        add_entities: AddConfigEntryEntitiesCallback,
    ) -> None:
        """Bind to one controller; nothing is subscribed until :meth:`start`."""
        self._hass = hass
        self._entry = entry
        self._runtime = entry.runtime_data
        self._control = control
        self._add_entities = add_entities
        self._moods: dict[str, LoxoneSceneEntity] = {}
        self._stream_uuid: str | None = None
        self._unsub: CALLBACK_TYPE | None = None
        self._bad_list_logged = False
        self._first_list_pending = True

    def start(self) -> None:
        """Subscribe to the current ``moodList`` stream and follow the structure."""
        self._resubscribe()
        self._entry.async_on_unload(self._stop)
        self._entry.async_on_unload(self._runtime.session.subscribe_structure_changed(self._on_structure_changed))

    def _stop(self) -> None:
        """Release the stream subscription (the structure subscription is released by ``async_on_unload``)."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    def _resubscribe(self) -> None:
        """Follow the control's ``moodList`` stream; re-seed like a first subscribe (``foundation.md`` §3)."""
        stream = self._control.states.get(_MOOD_LIST)
        if stream == self._stream_uuid:
            return
        self._stop()
        self._stream_uuid = stream
        if stream is None:
            return
        self._unsub = self._runtime.session.subscribe(stream, self._on_value)
        self._first_list_pending = True  # a (re)subscribe sweeps against its first real list (review 2)
        snapshot = self._runtime.session.snapshot()
        if snapshot is not None and (seeded := snapshot.states.get(stream)) is not None:
            self._apply(seeded.value)

    @callback
    def _on_value(self, value: StateValue) -> None:
        """One pushed ``moodList`` text; identical content changes nothing (``scene.md`` §1)."""
        self._apply(value.value)

    @callback
    def _on_structure_changed(self, _event: StructureChanged) -> None:
        """Re-point at the control after a redeploy and follow a moved ``moodList`` stream."""
        control = self._runtime.structure.all_controls.get(self._control.uuid_action)
        if control is None:
            self._stop()  # the control left the structure; B.25's sweep removes the entities with it
            self._moods.clear()
            return
        self._control = control
        self._resubscribe()

    def _apply(self, raw: object) -> None:
        """Diff one pushed list against the scenes held; §4's one warning names the controller."""
        if not _is_list_payload(raw):
            if not self._bad_list_logged:
                self._bad_list_logged = True
                _LOGGER.warning(
                    "The mood list pushed by controller %s is not a JSON list; its scenes stay as they are",
                    self._control.uuid_action,
                )
            return
        self._bad_list_logged = False
        self._sync(parse_mood_list(raw))

    def _sync(self, moods: tuple[Mood, ...]) -> None:
        """Add, rename and remove so the scenes are exactly ``moods`` (``scene.md`` §1)."""
        new: dict[str, LoxoneSceneEntity] = {}
        added: list[LoxoneSceneEntity] = []
        for mood in moods:
            entity = self._moods.get(mood.id)
            if entity is None:
                entity = LoxoneSceneEntity(
                    self._entry, self._control, mood_description(mood), device_control=self._control
                )
                added.append(entity)
            else:
                entity.async_update_mood_name(mood.name)
            new[mood.id] = entity
        removed = [entity for token, entity in self._moods.items() if token not in new]
        self._moods = new
        if added:
            self._add_entities(added)
        registry = er.async_get(self._hass)
        for entity in removed:
            if entity.entity_id is not None:
                registry.async_remove(entity.entity_id)  # the entity's registry listener drops it and its state
        if self._first_list_pending:
            self._first_list_pending = False
            self._sweep_rows_outside_the_list(registry, {token.lower() for token in new})

    def _rows_outside_the_list(self, registry: er.EntityRegistry, tokens: set[str]) -> list[er.RegistryEntry]:
        """Return this controller's registered mood rows that the list ``tokens`` does not carry.

        The registered ``-scene`` id is never a mood and never judged here.
        """
        prefix = f"{self._control.uuid_action}-".lower()
        unbacked: list[er.RegistryEntry] = []
        for registered in er.async_entries_for_config_entry(registry, self._entry.entry_id):
            if registered.platform != DOMAIN or registered.domain != str(Platform.SCENE):
                continue
            lowered = (registered.unique_id or "").lower()
            if not lowered.startswith(prefix) or lowered.endswith("-scene"):
                continue
            if lowered.removeprefix(prefix) not in tokens:
                unbacked.append(registered)
        return unbacked

    def _sweep_rows_outside_the_list(self, registry: er.EntityRegistry, tokens: set[str]) -> None:
        """Drop or report this controller's registry rows the first real list does not carry (review 2).

        A mood deleted while Home Assistant was down leaves a row with no
        entity behind it: the in-memory diff cannot see it, B.25's sweep keeps
        it (the controller is in the structure) and the retire pass keeps it
        (the option is on) — without this sweep it would sit restored and
        unavailable forever (``scene.md`` §1: a removed mood removes its
        scene). While the entry's takeover review is open the sweep is
        skipped, so adopted rows wait for the review (K-17, ``foundation.md``
        §1.3) — but a first list that does not back an adopted row is exactly
        what that review must show: the report ran before any list existed
        (WP-C.3 review r3, finding r2-1), so while the review is open these
        rows are reported to it instead of waiting unnamed (WP-B.7 review r4,
        finding 1); :func:`.compat.takeover.adopt.report_late_not_continued` owns the
        record and the issue, and names them ``no_plan_row``, C.3's own reason
        for a record no §3a row claims. Reporting also covers the shape the
        gate cannot: a review **already accepted** when the controller's first
        list after the takeover arrives (Submit beat the list) still gets its
        line and reopens — :func:`.compat.takeover.adopt.judge_first_mood_list` marks
        the judged controller so every later list follows the plain rule
        again (WP-C.5 review R2-H1, owner decision a: nothing an adopted row
        dies over goes unseen). A record the owner disabled is never named -
        the standing opt-out the report itself honours (finding D).
        """
        unbacked = self._rows_outside_the_list(registry, tokens)
        # The controller's first list after the takeover is judged by report,
        # never by delete (R2-H1, owner decision a): Submit can beat that
        # list, and an adopted row must never die unseen.
        judged_first = adopt.judge_first_mood_list(self._hass, self._entry, self._control.uuid_action)
        if judged_first or stale.takeover_review_open(self._hass, self._entry):
            for registered in unbacked:
                if registered.disabled_by is not None:
                    # C.3's rule for the report, quoted (adopt._async_finish): "an unserved
                    # disabled record is a standing opt-out, not a silent removal - the
                    # review lists surprises" - so the owner's own choice never becomes ours to name.
                    continue
                # The first list is reported whatever became of the review (R3-H1);
                # a row the report declines (an unfinished takeover) stays where
                # it is - the adoption's sweeps own it, never this list.
                adopt.report_late_not_continued(
                    self._hass,
                    self._entry,
                    registered.entity_id,
                    NOT_CONTINUED_NO_PLAN_ROW,
                    first_list=judged_first,
                )
            return
        for registered in unbacked:
            registry.async_remove(registered.entity_id)


# ------------------------------------------------------------------- option gate


def _mood_scenes_wanted(entry: LoxoneConfigEntry, control: Control) -> bool:
    """Whether one controller's mood scenes are built: the option on, not excluded, writable (``scene.md`` §1)."""
    options = entry.options
    return bool(
        wants_scenes(control, None, options)
        and not selective.control_excluded(options, control, None)
        and is_writable(control, UNLOCKED)
    )


def is_mood_scene_served(entry: LoxoneConfigEntry, unique_id: str | None) -> bool | None:
    """Answer the takeover report about one mood-scene unique id (WP-C.3 review r3, finding r2-1).

    ``takeover/adopt.py``'s "not continued" report runs once, before the first
    state push, while a mood scene exists only from the first pushed mood list
    on — neither the plan nor the added entities can see it there. The report
    asks this instead: ``False`` — any id of the mood-scene shape
    ``<uuidAction>-<token>`` of a lighting controller in the structure whose
    ``generate_scenes`` option is off: after the review that row retires on
    the option alone (:func:`async_remove_retired_mood_scenes`), whatever the
    selection or the controller's ``moodList``, so the owner's real fate is
    named for them too (WP-B.7 review r4, finding 4: report and retire pass
    judge by the same rule); ``True`` — such a record of a controller this
    entry serves (imported, writable, carrying a ``moodList``) with the option
    on: the scene entity arrives with that first list and the record
    continues; ``None`` — not a mood scene this entry serves with the option
    on: ids of other control types never match the shape, controllers the
    entry excludes or may not write are the review's other rows, and a
    controller without a ``moodList`` state builds no scenes at all
    (``scene.md`` §1) — all keep C.3's own reasons. Case follows the sweeps of
    this module: the shape is judged lower-cased, the token verbatim.
    """
    if not unique_id:
        return None
    lowered = unique_id.lower()
    for control in entry.runtime_data.structure.all_controls.values():
        if control.type != CONTROLLER_TYPE or not lowered.startswith(f"{control.uuid_action}-".lower()):
            continue
        if not wants_scenes(control, None, entry.options):
            return False  # the option ends this row after the review, whatever else is true of it
        if lowered.endswith("-scene") or _MOOD_LIST not in control.states:
            return None  # the registered id, or a controller whose list can never arrive
        if selective.control_excluded(entry.options, control, None) or not is_writable(control, UNLOCKED):
            return None  # excluded or read-only: another row of the review, not this predicate's
        return True
    return None


def _is_list_payload(raw: object) -> bool:
    """Whether one pushed value is a list (possibly as JSON text), i.e. a list we may sync to.

    Empty text and the value table's numbers are *no information* — no scenes
    are touched for them. Text that is not a JSON list is ``scene.md`` §4's
    bad mood list; an empty JSON list is a real, empty mood list and removes
    every scene.
    """
    if isinstance(raw, (list, tuple)):
        return True
    if not isinstance(raw, str) or not raw.strip():
        return False
    try:
        return isinstance(json.loads(raw), list)
    except ValueError:
        return False


def async_remove_retired_mood_scenes(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Remove this entry's mood-shaped scene rows the option switched off.

    Mood scenes are not plan rows (they exist per mood, a runtime fact), so
    :func:`.platform_setup.async_remove_unplanned` cannot see them; this is
    their share of the flip, judged by the *same* rule and gate that function
    applies. A row retires only when the ``generate_scenes`` option is off for
    its controller — that option's own ``NOT_WANTED`` — and never for an
    excluded row or a read-only control, which the shared rule leaves alone
    because "a takeover may have moved such an entry here before its review"
    (``foundation.md`` §1.3, K-17). While that review is open
    (:func:`.stale.takeover_review_open`) nothing here is judged either, so
    adopted rows wait for it — the order is adopt → review → cleanup. A row is
    judged only when its unique id has the mood-scene shape
    ``<uuidAction>-<token>`` of a lighting controller in the structure whose
    option is off; rows of a wanted controller are left to the live diff and
    the first-list sweep, ids of any other control type never match the shape,
    and entities of other entries or domains are never touched.
    """
    if stale.takeover_review_open(hass, entry):
        return  # K-17: adopted rows wait for the review, exactly as the shared rule (§1.3)
    options = entry.options
    structure = entry.runtime_data.structure
    controllers = [control for control in structure.all_controls.values() if control.type == CONTROLLER_TYPE]
    prefixes = {f"{control.uuid_action}-".lower(): control for control in controllers}
    retired = {control.uuid_action.lower() for control in controllers if not wants_scenes(control, None, options)}
    registry = er.async_get(hass)
    for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
        if registered.platform != DOMAIN or registered.domain != str(Platform.SCENE):
            continue
        lowered = (registered.unique_id or "").lower()
        owner = next((control for prefix, control in prefixes.items() if lowered.startswith(prefix)), None)
        if owner is not None and owner.uuid_action.lower() in retired:
            registry.async_remove(registered.entity_id)


# -------------------------------------------------------------------------- rows


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Pushbutton.loxone_type}),
        platform=Platform.SCENE,
        entity_cls=LoxoneSceneEntity,
        description=LoxoneSceneDescription(
            key="scene_pushbutton",
            primary=True,
            unique_id_fn=scene_pushbutton_id,
            activate_cmd=scene_pushbutton_command,
        ),
        predicate=_is_scene_pushbutton,
        wanted=wants_scenes,
        live_checks=("LC-B.7-1",),
        evidence="D",
        notes="type 511 only; activation sends pulse",
    ),
)
# A writable scene row must name its builder (minor m9), checked at table build.
assert all(  # noqa: S101 - a table-build invariant, cheap and loud
    not d.writes or d.activate_cmd is not _no_command
    for row in SCHEMAS
    if isinstance(d := row.description, LoxoneSceneDescription)
), "a writable scene row without a command builder"


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry, then follow the controllers' mood lists."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.SCENE)
    async_remove_retired_mood_scenes(hass, entry)
    runtime = entry.runtime_data
    for control in runtime.structure.all_controls.values():
        if control.type == CONTROLLER_TYPE and _mood_scenes_wanted(entry, control):
            _MoodScenes(hass, entry, control, async_add_entities).start()
