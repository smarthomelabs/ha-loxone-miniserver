"""The ``media_player`` platform: one music-server zone (WP-B.21, ``media_player.md``).

One ``media_player`` per ``AudioZoneV2``, the control's main entity with unique id
``<uuidAction>`` (§1, frozen takeover id). The legacy player was "fiction both
ways": it read states (``active``, ``mute``, ``source``, ``sourceList``,
``favouriteList``, ``metadata``) and sent words (``on``, ``off``, ``mute``,
``source/…``) that Loxone documents nowhere for this block — and the open checks
``F#5``, ``F#6``, ``F#7`` have not shown any of them working [D absence,
Structure File v17 p. 37-41]. An unknown command is answered ``Code 200`` with
``"0"`` either way [O, contract], so a dead button looks like a live one.
This platform ships only the documented surface:
states ``playState``, ``power``, ``volume``, ``volumeStep``, ``maxVolume``,
``serverState``, ``clientState``, ``bluetooth``, ``isLocked`` and the library's
builders for ``play``, ``pause``, ``prev``, ``next``, ``volume/{v}``, ``volUp`` /
``volDown``, ``playZoneFav/{id}`` and ``tts/{text}`` (§3).

* **State, never assumed** (§2): ``unknown`` until ``playState`` arrives; ``2`` →
  ``playing``, ``1`` → ``paused``, ``0`` → ``idle`` (Home Assistant has no
  "stopped", and ``off`` there would be a power claim), ``-1`` or junk →
  ``unknown``. ``is_on`` is the ``power`` state — the only power claim — and a
  zone whose ``power`` reads off shows ``off`` whatever the play state says.
  ``STOP`` is advertised although ``F#14`` (**open**) has not settled what stop
  is: it sends ``pause``
  and the shown state stays whatever the zone reports — ``paused``, never painted
  ``stopped`` or ``idle`` (§3).
* **Reachable only while both connection states read** ``online`` [D p. 39]; the
  library's ``ZoneAvailability.available`` is that single decision (whether one
  connection state alone suffices is library ``LC-A.12-4``). The *reason* for an
  unavailable zone lives in the two diagnostic sensors of
  :mod:`.media_diagnostics`, not in attributes (§2), and each reachability flip
  of a zone is logged once at info — per entity there is nothing else to log it
  from, and the entry's own connection loss stays ``entry.py``'s one line.
* **Volume, one rule in one place** (§4): ``wire = round(ha * 100)`` out,
  ``ha = wire / 100`` in; a negative pushed volume is *no volume*, not zero;
  ``maxVolume`` is not used as a ceiling until ``LC-I.F9-1`` lands. An
  external-pulse zone (``accepts_absolute_volume`` says no) advertises no
  ``volume_set``, steps with ``volUp``/``volDown`` only, and its
  :meth:`LoxoneAudioZone.async_set_volume_level` refuses with a translated error [D
  p. 38; bit reading is library ``LC-A.12-4``, and whether a pulse-driven zone
  accepts an absolute value at all is ``LC-R.5a-4``].
* **Sources and now-playing do not exist here** (§5): the documented states
  contain no source list, no current source and no metadata [D p. 14, 39-40;
  ``F#7`` **open**], so no ``select_source``, no metadata, and no browse media.
  Favourites are playable but not enumerable: ``play_media`` (content type
  ``favorite``) accepts the numeric id an automation already knows (§5,
  ``LC-B.21-3``).
* **TTS** rides the entity method :meth:`LoxoneAudioZone.async_speak` (the
  action is not registered until the live check ``LC-R.5a-4`` passes); the text goes to the library's ``tts_command``
  **raw** — the library owns the percent-encoding (``LC-A.9-5``'s sibling
  ``LC-A.12-4``), and a second escape here would be a double-encode.

Bluetooth and presence are **not** media-player controls here: the Bluetooth
switch is a follow-up for WP-B.14 and ``presence_command`` is B.14's switch
(never a media command, §3); ``resetbluetoothpairings`` wipes pairings and is not
in 1.0. Group membership is attributes only — no group entity, no second player
(§1). ``PARALLEL_UPDATES`` follows ``foundation.md`` §3 (the platform sends
commands).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, cast

from aioloxone.controls.inputs import analog_value, digital_value_is_on
from aioloxone.controls.media import AudioZoneV2, PlayState, accepts_absolute_volume
from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityDescription,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError

from . import media_diagnostics, platform_setup, unique_ids
from .commands import async_send, loxone_command
from .const import DOMAIN
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone import StateValue
    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

_LOGGER = logging.getLogger(__name__)

# The zone's state names, verbatim from the Structure File's Music Server Zone
# Gen. 2 section (v17 p. 39-41); the library keeps the same names in its typed
# control. ``jLocked`` is subscribed by the base for every entity.
_PLAY_STATE: Final = "playState"
_POWER: Final = "power"
_VOLUME: Final = "volume"
_VOLUME_STEP: Final = "volumeStep"
_MAX_VOLUME: Final = "maxVolume"
_SERVER_STATE: Final = "serverState"
_CLIENT_STATE: Final = "clientState"
_BLUETOOTH: Final = "bluetooth"
_IS_LOCKED: Final = "isLocked"

#: This platform's extra attributes on top of the shared eight (§6; the §2
#: connection story is the two sensors, these attributes stay for cards).
ATTR_SERVER_STATE: Final = "server_state"
ATTR_CLIENT_STATE: Final = "client_state"
ATTR_VOLUME_STEP: Final = "volume_step"
ATTR_MAX_VOLUME: Final = "max_volume"
ATTR_GROUP_NAME: Final = "group_name"
ATTR_VALID_OUTPUTS: Final = "valid_outputs"
ATTR_BLUETOOTH: Final = "bluetooth"
ATTR_IS_LOCKED: Final = "is_locked"

#: The only ``play_media`` content type this zone honours: a favourite id, as
#: ``media_player.md`` §5 spells the literal. No browser, no list, no default.
MEDIA_CONTENT_TYPE_FAVOURITE: Final = "favorite"

#: A favourite id is a number an automation already knows (§5): the list itself is
#: project data, not a state, so nothing here can resolve a name to an id.
_FAVOURITE_ID: Final = re.compile(r"[0-9]+$")

#: The transport features every documented zone has. ``STOP`` is ``pause`` and is
#: advertised only together with the read-back rule (§3, ``F#14`` **open**);
#: ``TURN_ON``/``TURN_OFF``, ``VOLUME_MUTE`` and ``SELECT_SOURCE`` are fiction and
#: stay unadvertised while ``F#5``-``F#7`` are open (§3 fiction list).
_BASE_FEATURES: Final = (
    MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.PLAY_MEDIA
    | MediaPlayerEntityFeature.VOLUME_STEP
)

#: The documented ``playState`` values as Home Assistant states (§2). ``PlayState.
#: UNKNOWN`` is absent: it renders as Home Assistant's own *unknown* (``None``).
_STATE_BY_PLAY: Final[Mapping[PlayState, MediaPlayerState]] = {
    PlayState.PLAYING: MediaPlayerState.PLAYING,
    PlayState.PAUSED: MediaPlayerState.PAUSED,
    PlayState.STOPPED: MediaPlayerState.IDLE,
}


# ------------------------------------------------------------------ the §4 volume rule


def ha_volume(wire_volume: float | None) -> float | None:
    """Map the zone's pushed volume to Home Assistant's 0.0-1.0 (``media_player.md`` §4).

    ``ha = wire / 100`` clamped; a **negative** volume is *no volume*, not zero —
    it is what a zone whose volume is driven externally pushes, and collapsing it
    with 0 would lie about a real 0 [D, ``LIB audio``]. [I] that the pushed value
    shares the command's 0-100 scale is ``LC-I.F9-1``; this helper and
    :func:`wire_volume` are its one flip point.
    """
    if wire_volume is None or wire_volume < 0:
        return None
    return min(max(wire_volume / 100.0, 0.0), 1.0)


def wire_volume(ha_value: float) -> int:
    """Map a Home Assistant volume to the zone's 0-100 argument (§4).

    ``wire = round(ha * 100)`` clamped to 0-100 — rounding, not truncation, so
    0.5 is 50 and not 49 (§4). [I] same ``LC-I.F9-1`` flip point as
    :func:`ha_volume`.
    """
    return min(max(round(ha_value * 100), 0), 100)


# ------------------------------------------------------------------ the §2 state rules


def audio_zone_state(*, power: bool | None, raw_play_state: RawValue | None) -> MediaPlayerState | None:
    """Derive the shown state from the two reported states alone (§2).

    ``power`` off → ``off`` whatever the play state says (it is the only power
    claim, [D] p. 39); otherwise the play-state table: ``None`` for the documented
    ``-1`` and for anything unrecognised — never ``off`` (a power claim the play
    state does not make) and never ``idle`` for a zone whose server was simply
    never reached (§2, the improvement §8 names). No play state yet → ``None``.
    """
    if power is False:
        return MediaPlayerState.OFF
    return _STATE_BY_PLAY.get(PlayState.from_value(raw_play_state))


def _zone_reachable(entity: LoxoneEntity) -> bool:
    """Return whether the zone is reachable: **both** connection states report ``online``.

    ``ZoneAvailability.available`` is the library's single decision (whether one
    state alone suffices is undocumented — library ``LC-A.12-4``); the library
    reads a missing value as a not-online code (-1 server, -2 client), so the zone
    is unavailable until both have arrived.
    """
    control = cast("AudioZoneV2", entity.control)
    return control.availability(entity.values.get(_CLIENT_STATE), entity.values.get(_SERVER_STATE)).available


def _whole_if_whole(value: float) -> float | int:
    """Render a documented whole-number reading (a volume step, a max volume) without ``.0``."""
    return int(value) if value.is_integer() else value


def audio_zone_attributes(control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the §6 extras: the connection words, the volume details, the group facts.

    ``group_name`` and ``valid_outputs`` are installation *details* [D] p. 38, not
    states, and ride from the start; the rest appear only once their source has
    been reported. The
    wiring of a zone (``valid_outputs: false`` = no audio output wired) is a fact
    the entity states, never an unknown (§1). ``is_locked`` is the zone's own
    ``isLocked`` state — the Reset input [D] p. 40 — not the ``jLocked`` trio the
    shared eight already carry.
    """
    attributes: dict[str, Any] = {}
    zone = cast("AudioZoneV2", control)
    client_raw = values.get(_CLIENT_STATE)
    if (server := media_diagnostics.server_state_word(zone, client_raw, values.get(_SERVER_STATE))) is not None:
        attributes[ATTR_SERVER_STATE] = server
    if (client := media_diagnostics.client_state_word(zone, client_raw, values.get(_SERVER_STATE))) is not None:
        attributes[ATTR_CLIENT_STATE] = client
    if (step := analog_value(values.get(_VOLUME_STEP))) is not None:
        attributes[ATTR_VOLUME_STEP] = _whole_if_whole(step)
    if (maximum := analog_value(values.get(_MAX_VOLUME))) is not None:
        attributes[ATTR_MAX_VOLUME] = _whole_if_whole(maximum)
    group_name = control.details.get("groupName")
    if isinstance(group_name, str) and group_name:
        attributes[ATTR_GROUP_NAME] = group_name
    valid_outputs = control.details.get("validOutputs")
    if isinstance(valid_outputs, bool):
        attributes[ATTR_VALID_OUTPUTS] = valid_outputs
    if (bluetooth := digital_value_is_on(values.get(_BLUETOOTH))) is not None:
        attributes[ATTR_BLUETOOTH] = bluetooth
    if (locked := digital_value_is_on(values.get(_IS_LOCKED))) is not None:
        attributes[ATTR_IS_LOCKED] = locked
    return attributes


# ------------------------------------------------------------------------- entity


@dataclass(frozen=True, kw_only=True)
class LoxoneMediaZoneDescription(LoxoneEntityDescription, MediaPlayerEntityDescription):
    """A music-server zone: the states above, read through the helpers above."""


class LoxoneAudioZone(LoxoneEntity, MediaPlayerEntity):
    """One media player per ``AudioZoneV2`` (§1)."""

    entity_description: LoxoneMediaZoneDescription
    control: AudioZoneV2

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the zone; ``volume_set`` is offered only if this zone accepts absolute values (§4)."""
        super().__init__(entry, control, description, device_control=device_control)
        features = _BASE_FEATURES
        if accepts_absolute_volume(self.control.volume_modes):
            features |= MediaPlayerEntityFeature.VOLUME_SET
        self._attr_supported_features = features
        #: Last reachability decision; ``None`` = not decided yet (each flip logs once, §2).
        self._reachable: bool | None = None

    # ------------------------------------------------------------------ reading

    @property
    def is_on(self) -> bool | None:
        """The ``power`` state through the shared decoder (§2); unknown until reported."""
        return digital_value_is_on(self.values.get(_POWER))

    @property
    def state(self) -> MediaPlayerState | None:
        """What the zone reported — never what a command asked for (§2, ``foundation.md`` §3)."""
        return audio_zone_state(power=self.is_on, raw_play_state=self.values.get(_PLAY_STATE))

    @property
    def volume_level(self) -> float | None:
        """The pushed volume on Home Assistant's scale; no volume at all until one arrives (§4)."""
        return ha_volume(analog_value(self.values.get(_VOLUME)))

    async def async_added_to_hass(self) -> None:
        """Seed and subscribe, then take the seeded reachability as the silent baseline (§2)."""
        await super().async_added_to_hass()
        self._reachable = _zone_reachable(self)

    @callback
    def _on_value(self, name: str, value: StateValue) -> None:
        """Store a report, except junk on ``power``; log a reachability flip once (§2, §7).

        Unreadable ``power`` is no information: it is dropped so the last readable
        power keeps showing (``foundation.md`` §7 — the same ruling the alarm
        panel applies to its ``level``). A reachability flip is one info line
        each way; the reason itself lives in the §2 sensors, not here.
        """
        if name == _POWER and digital_value_is_on(value.value) is None:
            _LOGGER.debug(
                "%s: ignored an unreadable power report; the last readable power stays in force",
                self.entity_id,
            )
            return
        was_reachable = self._reachable
        super()._on_value(name, value)
        now_reachable = _zone_reachable(self)
        if now_reachable == was_reachable:
            return
        self._reachable = now_reachable
        if now_reachable:
            _LOGGER.info("%s: the music server and its client are online again", self.entity_id)
        else:
            client_raw = self.values.get(_CLIENT_STATE)
            server = media_diagnostics.server_state_word(self.control, client_raw, self.values.get(_SERVER_STATE))
            client = media_diagnostics.client_state_word(self.control, client_raw, self.values.get(_SERVER_STATE))
            _LOGGER.info(
                "%s: the zone went unreachable: server %s, client %s",
                self.entity_id,
                server or "unknown",
                client or "unknown",
            )

    # ----------------------------------------------------------------- writing

    @loxone_command
    async def async_media_play(self) -> None:
        """``play`` — which turns the client on if needed [D p. 40]; there is no ``on`` (§3)."""
        await async_send(self, self.control.play())

    @loxone_command
    async def async_media_pause(self) -> None:
        """``pause`` [D p. 40]; the shown state follows the zone's next report."""
        await async_send(self, self.control.pause())

    @loxone_command
    async def async_media_stop(self) -> None:
        """Stop **is** ``pause``: no stop word is documented (§3, ``F#14`` **open**).

        The state afterwards is whatever the zone pushes — ``paused`` in practice;
        painting ``stopped`` or ``idle`` after this command is the defect
        ``F#14`` was opened for.
        """
        await async_send(self, self.control.pause())

    @loxone_command
    async def async_media_next_track(self) -> None:
        """``next`` [D p. 40]."""
        await async_send(self, self.control.next_track())

    @loxone_command
    async def async_media_previous_track(self) -> None:
        """``prev`` [D p. 39]."""
        await async_send(self, self.control.previous())

    @loxone_command
    async def async_volume_up(self) -> None:
        """``volUp`` — the step word every zone accepts, pulse-driven ones included (§3-§4)."""
        await async_send(self, self.control.step_volume(up=True))

    @loxone_command
    async def async_volume_down(self) -> None:
        """``volDown``, the same rule."""
        await async_send(self, self.control.step_volume(up=False))

    @loxone_command
    async def async_set_volume_level(self, volume: float, **_kwargs: Any) -> None:
        """``volume/<0-100>`` through the library's builder, the §4 mapping applied first.

        A pulse-driven zone is not advertised with ``volume_set`` at all (§4), so
        Home Assistant refuses the call before it reaches here; this refusal is
        the second guard — reaching it (a future core, or the method called
        directly) must still not put a silently dead ``volume/{v}`` on a
        pulse-driven zone's wire [D p. 38; ``LC-R.5a-4``].
        """
        if not accepts_absolute_volume(self.control.volume_modes):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="volume_absolute_unsupported")
        await async_send(self, self.control.set_volume(wire_volume(volume)))

    @loxone_command
    async def async_play_media(self, media_type: str, media_id: str, **_kwargs: Any) -> None:
        """``playZoneFav/<id>`` for a numeric favourite id (§5); nothing else is playable.

        There is no list to check the id against — the favourites are project
        data — so anything that is not a plain number stops as
        ``favorite_unknown`` instead of sending ``playZoneFav/<name>`` and hoping
        (``LC-B.21-3`` asks what ids a real project carries).
        """
        if media_type != MEDIA_CONTENT_TYPE_FAVOURITE or not _FAVOURITE_ID.fullmatch(media_id):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="favorite_unknown")
        await async_send(self, self.control.play_favourite(int(media_id)))

    # ------------------------------------------------- entity method (WP-B.28's action)

    @loxone_command
    async def async_speak(self, text: str, volume: float | None = None) -> None:
        """``tts/<text>[/<volume>]``: the text goes to the library **raw** (§5).

        ``tts_command`` percent-encodes every character outside the RFC 3986
        unreserved set — that is its own live question (library ``LC-A.12-4``);
        escaping here on top would double-encode. ``volume`` is Home Assistant's
        0.0-1.0 and rides the command on the same §4 scale — [I] that the ``tts``
        volume argument shares the ``volume/{v}`` 0-100 scale, heard against the
        zone in ``LC-B.21-1`` step 9; ``None`` sends the
        bare ``tts/<text>``. WP-B.28's action calls this method.
        """
        await async_send(self, self.control.speak(text, None if volume is None else wire_volume(volume)))


# ------------------------------------------------------------------------------ rows


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({AudioZoneV2.loxone_type}),
        platform=Platform.MEDIA_PLAYER,
        description=LoxoneMediaZoneDescription(
            key="audio_zone",
            # §1: the zone is a speaker; an output-less zone says so in its
            # attributes rather than losing the class.
            device_class=MediaPlayerDeviceClass.SPEAKER,
            # jLocked is subscribed by the base for every entity (foundation.md §5).
            state_keys=(
                _PLAY_STATE,
                _POWER,
                _VOLUME,
                _VOLUME_STEP,
                _MAX_VOLUME,
                _SERVER_STATE,
                _CLIENT_STATE,
                _BLUETOOTH,
                _IS_LOCKED,
            ),
            unique_id_fn=unique_ids.primary,
            primary=True,
            writes=True,
            available_fn=_zone_reachable,
            attrs_fn=audio_zone_attributes,
        ),
        entity_cls=LoxoneAudioZone,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.MEDIA_PLAYER)
