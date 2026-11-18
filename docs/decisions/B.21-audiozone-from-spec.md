# B.21 — The music-server zone, built from the documented surface only (`media_player.md`)

Status: **decided** in WP-B.21 inside the room `media_player.md` §1-§8
leaves. Nothing here is blocked on hardware to ship; the open questions —
`F#5`, `F#6`, `F#7`, `F#14` (all **open**), `LC-R.5a-4`, `LC-I.F9-1`, library
`LC-A.12-4` and the three rows this package files, `LC-B.21-1`…`LC-B.21-3` —
all *confirm* shipped behaviour or decide a future addition. The owner's house
has no Audioserver, so those rows wait for Dave's installation or a volunteer.

## Context

The legacy media player was fiction both ways: it read states and sent words
that Loxone documents nowhere for this block (the fiction list,
`media_player.md` §3), and the open checks `F#5`-`F#7` and `F#14` have not
shown any of them working. An unknown command is answered `Code 200` with `"0"`
either way [O, contract], so a dead button looks like a live one.
`media_player.md` is the
rewrite from the Structure File alone; this record fixes the choices it leaves
open — how the two reported power/play states compose, where the volume mapping
lives, how the pulse-zone rule is enforced twice, what `play_media` accepts
with no list to check against, and how text-to-speech waits for WP-B.28.

## Decision

1. **State composes from the two reports alone** (`audio_zone_state`).
   `power` off → `off` whatever `playState` says — it is the zone's only power
   claim [D SF17 p. 39]. Otherwise the documented table: `2` → `playing`,
   `1` → `paused`, `0` → `idle` (**idle, not stopped** — Home Assistant's own
   state list, §8). The documented `-1` and anything unrecognised render as
   *unknown*: never `off` (a power claim the play state does not make) and
   never `idle` for a zone whose server was simply never reached. Junk on the
   `power` stream is **dropped, not stored** — the last readable power keeps
   show, with one debug line (`foundation.md` §7, the same ruling the alarm
   panel applies to its `level`). `is_on` is the decoded `power` state alone —
   unknown until reported, never derived from the play state and never assumed
   from a sent command.
2. **Reachability is the library's decision, delegated.** `_zone_reachable`
   calls `AudioZoneV2.availability(client, server)` — available only when
   **both** connection states report `online` [D p. 39; whether one alone
   suffices is library `LC-A.12-4`]. Missing values read not-online there, so
   a zone is unavailable until both have arrived. What `-1` never renders is
   *off* or *idle*: the `-1` **play state** shows unknown while the zone is
   reachable, the `-1` volume shows no volume — §8's "Sentinels are rendered
   as unknown". Each flip is logged **once** at info — going grey names
   the two words (the line prints `server not_reachable, client unknown` —
   the state keys, the same words the sensors carry), the return says so
   too; the entity seeds its reachability silently at add, so a reload is not
   an event. The *durable* reason lives in the two diagnostic sensors
   (`<uuidAction>-server_state` / `-client_state`, media_diagnostics word
   tables over the codes of `AudioZoneV2.availability`, fed by the same
   subscription, readable exactly when the player is
   not) — Home Assistant hides attributes of an unavailable entity, so
   attributes alone would hide the fact the owner needs at that moment (§2,
   E-84).
3. **One volume mapping, one flip point** (`ha_volume` / `wire_volume`, §4).
   Wire 0-100 ↔ Home Assistant 0.0-1.0; `round`, not truncation (0.5 → 50, not
   49), clamped both ways; a **negative pushed volume is *no volume***, not
   zero — it is what an externally driven zone pushes [D, `LIB audio`]. That
   the pushed value shares the command's scale is [I] (`LC-I.F9-1`), and these
   two helpers are its only flip point. The shown `volume_level` only ever
   follows the zone's push, never the write.
4. **A pulse-driven zone is refused absolute volume twice** (§4). The feature
   list is gated on the library's `accepts_absolute_volume(volume_modes)` —
   such a zone shows no slider, only `volume_up`/`volume_down` (`volUp` /
   `volDown`, the words every zone accepts). `async_set_volume_level` checks
   the same predicate again and raises the translated
   `volume_absolute_unsupported` **before** anything is sent: reaching that
   second guard (core calling the method directly, a future core) must still
   not put a `volume/{v}` on a pulse zone's wire: §4 quotes the document's rule
   — such a zone "is commanded with `volUp`/`volDown` *instead of* absolute
   values [D] p. 38", up/down sent in place of a value. Whether the zone would
   have taken one anyway is `LC-B.21-2`; if it would, this gate loosens in one
   place.
5. **Stop is `pause`, and the player never paints a result.** No stop word is
   documented, so `STOP` is advertised only under §3's condition: after the
   command the entity shows *whatever the zone pushes* — in practice
   `paused`, never a painted `stopped`/`idle`. That read-back rule is exactly
   what `F#14` (open) watches; if a live zone shows stop is only a pause the
   user expected to be a stop, the feature is dropped there, not worked around
   here.
6. **`play_media` accepts a number and nothing else** (§5). Content type is
   the literal `favorite`; the id must be all digits (`[0-9]+` fullmatch, **0
   is a valid id**), sent as the library's `playZoneFav/{id}` [D p. 39, as
   `media_player.md` §3 cites it]. There
   is no favourite *list* state to resolve names against — the list is project
   data — so a name or anything else is refused before the wire with the
   translated `favorite_unknown`, which says what to pass. Whether real ids
   are 0- or 1-based and what they map to is `LC-B.21-3`. No browser, no
   source list, no default.
7. **Text-to-speech waits as an entity method, not a feature.** Home
   Assistant 2026.11 has no media-player feature flag for speech; the user
   surface is WP-B.28's action, which will call
   `LoxoneAudioZone.async_speak(text, volume=None)`. The text goes to the
   library **raw** — `tts_command` percent-encodes outside the RFC 3986
   unreserved set itself, and escaping on top would double-encode (library
   `LC-A.12-4` asks whether that encoding survives firmware); a given volume
   is Home Assistant's 0.0-1.0 and rides the same §4 mapping — that the `tts`
   volume argument shares the `volume/{v}` 0-100 scale is [I], and `LC-B.21-1`
   step 9 listens for it. No
   `MEDIA_ANNOUNCE` or any other new feature bit is advertised on the strength
   of this method.
8. **Device class `speaker` for every zone** (§1), including one whose details
   say `validOutputs` false: the wiring is a fact about the installation, not
   an unknown, and it is *stated* in the attributes (`valid_outputs: false`)
   rather than punished by a missing class. Likewise the installer's
   `groupName` rides as an attribute and **no group entity** is created —
   Home Assistant grouping is the owner's choice and a synthetic player would
   double the commands (§1).
9. **Attributes are §6's eight extras.** `group_name` and `valid_outputs` are
   block *details*, not states: they ride from the moment the entity exists.
   The rest appear once their source has
   reported: `server_state`/`client_state` (the human words, not the codes),
   `volume_step`, `max_volume` (whole numbers rendered without `.0`),
   `bluetooth`, `is_locked` — the zone's own
   `isLocked` state [D p. 40], not the `jLocked` trio the shared eight already
   carry. No legacy `platform` attribute.
10. **The features a zone cannot press stay unadvertised, and nothing else
    arrives.** No `TURN_ON`/`TURN_OFF` (`play` powers the client as a side
    effect [D p. 40]), no `VOLUME_MUTE`, no `SELECT_SOURCE` — Home Assistant
    itself then refuses those services with `ServiceNotSupported`, which is
    the honest answer. Presence on this device is WP-B.14's switch (gated on
    the zone's own permission bits); a Bluetooth switch is a B.14 follow-up,
    not offered by this integration yet. Neither is ever a media control, and
    this platform does not shadow them.

## Consequences

* Removing the fiction (plain words): the legacy entity showed a power button,
  a mute control, a source picker with source and favourite lists, and
  now-playing art on every audio zone. All of it was built on states and
  commands Loxone documents nowhere for a real `AudioZoneV2`: the commands
  `on`, `off`, `mute`, `source/…`, and the states `active`, `mute`, `source`,
  `sourceList`, `favouriteList`, `metadata` — Loxone documents none of these,
  and the open checks `F#5`-`F#7` have not shown them working. This
  integration ships none of them; which automations used the removed services
  is a hand-off note to C.5's takeover scan, not behaviour this platform
  ships.
* Every command here is a documented word [D SF17 p. 39-41]; nothing sends an
  invented segment. `Code 200` still proves nothing, so no command paints a
  state — all shown state is pushed state.
* If `LC-B.21-1` finds a `playState` value the table does not name, or
  `LC-B.21-2` finds a pulse zone obeying `volume/{v}`, or `LC-B.21-3` finds
  1-based favourites, the fix is a table or a message in this platform (or
  the library for the bit reading) — never a silent fallback.
* WP-B.28's speak action calls `async_speak(text, volume)` **on the entity**
  with the volume on Home Assistant's 0-1 scale; it is not a media feature and
  must not become one without a core feature flag.
