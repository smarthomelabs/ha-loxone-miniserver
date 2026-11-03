# media_player (WP-B.21)

One control: a music-server zone (the audio zone block of the second
generation). Sources: Structure File v17 `AudioZoneV2` p. 37–41 and the
`mediaServer` section p. 13–14. Library side: aioloxone
`docs/spec/controls/audio.md` (`LIB audio`: the fiction list, the two
connection-state tables, `PlayState`, `ZoneAvailability`,
`accepts_absolute_volume`, `volume_command`, `volume_step_command`,
`tts_command`, `favourite_command`, `bluetooth_command`, `presence_command`,
`previous_command`, `next_command`, `PLAY`, `PAUSE`,
`RESET_BLUETOOTH_PAIRINGS`), read at library `main`. **The names below are the
shipped interface's** (`docs/provenance/interface/aioloxone/controls/media.pyi`
and the `AudioZoneV2` methods on it); `controls/audio.md` §Commands spells the
same builders with a `command_` verb prefix, a naming disagreement inside the
library that WP-G.11's report hands to the library's audio lane. Where a constant exists, it is cited. Checks **still open** in this repository: `F#5`
(power), `F#6` (mute), `F#7` (sources), `F#14` (stop) — `LIB audio` restates
their structure-file findings as facts for the library's own negative pins, and
this file follows that *documented absence*, not a confirmed live check.
Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `AudioZoneV2` | one media player, main entity | `<uuidAction>` | — | enabled |
| `AudioZoneV2` | two diagnostic sensors — why the zone is unusable | `<uuidAction>-server_state`, `<uuidAction>-client_state` (new ids, §2) | diagnostic | enabled |

One media player per zone. Group membership (`groupObjects`, `groupName`,
`playerGroup` [D] p. 38–39) is shown as attributes; the integration does **not**
create a group entity — Home Assistant's media-player grouping is the owner's
choice and a second, synthetic player entity would double the commands.

Device class is a speaker. An audio zone whose details say no output is
connected (`validOutputs` false — "no audio output wired, the zone cannot make
sound" [D] p. 38) is still created, and it says so in its own attributes: the
wiring is a fact about the installation, not an unknown (`LIB audio`).

`AudioZone` (first generation) is out of scope: the library models the
documented Gen. 2 surface only [D] (`LIB audio`).

## 2. Playback state, power and reachability

The zone reports a playback state, its own power flag, and two connection
states [D] p. 39 (`LIB audio` decodes all three):

| Reported `playState` | Home Assistant state |
|---|---|
| `2` | `playing` |
| `1` | `paused` |
| `0` | `idle` — Home Assistant has no "stopped" media-player state, and `OFF` would be a power claim the play state does not make |
| `-1` (documented "unknown"), a boolean payload, or anything unrecognised | `unknown` — never `off`, never `idle` |
| nothing received yet | `unknown` |

* `is_on` comes from the **`power`** state — "whether or not the client power is
  active", read-only [D] p. 39 — and is the only power claim this entity makes.
  When power is off the state is `off` whatever the play state says; before the
  first push both are unknown.
* `−1` is a documented value meaning *unknown*, and it is what a zone carries
  before the music server has been reached. Rendering it as `off` or `idle`
  hides that the server is unreachable — which is the thing `F#5`/`F#7` were
  opened for and are still **open**.
* **Reachability** is two documented states, `serverState` (−5 rebooting,
  −2 not reachable, −1 unknown, 0 offline, 1 initialising, 2 online) and
  `clientState` (same plus −4 updating) [D] p. 39. The entity is available only
  when **both** are `online` [D tables; whether playback works with only one is
  undocumented → library `LC-A.12-4`]. A missing or non-numeric pushed value
  decodes as unknown, never as a crash (`LIB audio`).
* **The reason lives in sensors, not attributes** (E-84). Home Assistant does
  not show attributes of an unavailable entity, and "the entity is grey because
  the music server is offline" is exactly the fact the owner needs at that
  moment. So the two connection states are also **two diagnostic sensors on the
  zone's device**, whose state is the human word for the code:
  `online`, `offline`, `not_reachable`, `rebooting`, `initialising`,
  `updating` (translated, `translation_key`, enum device class). **The option
  list is static and carries no option literally named `unknown`**: a code
  outside the table, a missing value or a non-numeric payload leaves the
  sensor's state `None` (Home Assistant's own *unknown* state) rather than
  inventing an option the code table does not name — the enum options are what
  the library's state tables contain (`ZoneAvailability`'s
  `server_online` / `client_online` / `server_rebooting` / `client_rebooting` /
  `client_updating`, aioloxone `controls/media`), never a fallback label:

  | Sensor | Unique id | Reads | Notes |
  |---|---|---|---|
  | `Server state` | `<uuidAction>-server_state` | `serverState` | enum, diagnostic, enabled |
  | `Client state` | `<uuidAction>-client_state` | `clientState` | enum, diagnostic, enabled |

  These are **new ids** for F.7's new-id table (`storage-layout.md` §3):
  a hyphenated suffix pair on the control's `uuidAction`, in the same shape
  family as `-device_state`. The sensors are fed by the same subscription as
  the player and stay available while the player is not, because their whole
  point is the unavailable case.
* The attributes remain too (`§6`), for cards that already show the entity.

## 3. Commands

Only the library's builders, only the documented words [D] p. 39–41
(`LIB audio` §Commands). An unknown command still answers `Code 200` with
`"0"` [O, contract], so a word that is not in this table is a silently dead
button, which is what the fiction list below is a guard against.

| Panel action | Segment (library name: function / `AudioZoneV2` method) | Evidence |
|---|---|---|
| Play | `play` (`PLAY`, `AudioZoneV2.play()`) | [D] p. 40: "play (turns the client on if needed)" |
| Pause | `pause` (`PAUSE`, `AudioZoneV2.pause()`) | [D] p. 40 (the document spells `Pause`; words are case-insensitive on the wire [O] `F#27`, the shipped word is lower case) |
| Stop | `pause` (`PAUSE`, `AudioZoneV2.pause()`) | [D absence] no stop command is documented; the substitution is what `F#14` (**open**) is about |
| Next track | `next` (`next_command()`, `AudioZoneV2.next_track()`) | [D] p. 40 |
| Previous track | `prev` (`previous_command()`, `AudioZoneV2.previous()`) | [D] p. 39 |
| Set volume | `volume/<0-100>` (`volume_command(value)` / `set_volume(value)`, offered only when `accepts_absolute_volume(volume_modes)` says yes) | [D] p. 39, `§4` below |
| Volume up / down one step | `volUp` / `volDown` (`volume_step_command(up=…, volume_modes=…)` / `step_volume(up=…)`) | [D] p. 39 |
| Play a zone favourite | `playZoneFav/<id>` (`favourite_command(id)` / `play_favourite(id)`) | [D] p. 39 |
| Speak a text | `tts/<text>[/<volume>]` (`tts_command(text, volume=None)` / `speak(...)`) | [D] p. 39 |
| Bluetooth on / off | `bluetooth/1` / `bluetooth/0` (`bluetooth_command(enabled=…)` / `bluetooth(enabled=…)`) | [D] p. 40, since 15.0 |
| Presence on / off — **not** a media-player feature | `presence/on` / `presence/off` (`presence_command(enabled=…)` / `presence(enabled=…)`) | [D] p. 41; offered only when `AudioZoneV2.presence_allowed` (both permission bits) says yes, and then as a **switch** on the zone's device (§the presence bullet below, `switch.md` §1) |
| Reset bluetooth pairings — **not** a media-player feature | `resetbluetoothpairings` (`RESET_BLUETOOTH_PAIRINGS`, `reset_bluetooth_pairings()`) | [D] p. 41, since 15.0; wipes pairings, so an explicit admin action, never a card button (and not in 1.0 — see the bullet below) |

* **Not offered, and not to be re-added** (the fiction list: these appear in no
  structure-file section and a real Miniserver accepts and sends none of them
  [D absence, `LIB audio` §Fiction, restated from `F#5`–`F#7`/`F#14`]):
  `on`, `off`, `mute`, `mute/1`, `source`, `source/{n}`, and the states
  `active`, `mute`, `source`, `sourceList`, `favouriteList`, `metadata`.
  Consequences: **no turn-on/turn-off feature** (power is read and changes as a
  side effect of `play`), **no mute feature** (no mute word, and no documented
  mute *state* — `F#6` **open**), **no source selection and no metadata**
  (`§5`).
* **Stop is pause.** `MediaPlayerEntityFeature.STOP` may only be advertised
  while `F#14` is open if the resulting state is read back as what the zone
  reports — with `pause` that is `paused`, never `idle`/`stopped`. Sending
  `pause` and painting `stopped` is the defect the check was opened for.
* **Bluetooth** is only offered when the zone's hardware bitmask says Bluetooth
  is supported [D] p. 39, and the command errors when the parameter is
  controlled by logic [D] p. 40 — the `bluetooth` state is checked **before**
  writing (`LIB audio`) and the error is surfaced to the caller, not swallowed.
  `resetbluetoothpairings` (15.0+) wipes pairings and needs a confirmation flow
  the entity does not have: **not in 1.0**.
* **Presence behaviour** (`presence/on` / `presence/off`, since 15.3 [D] p. 41)
  is offered only when `details.presence` has **both** permission bits set — the
  library's `AudioZoneV2.presence_allowed` [D] p. 41 (`LIB audio`); it is a
  **switch on the zone's device**, inventoried in `switch.md` §1 and built by
  B.14 (decided by WP-G.11 so the row and this claim are the same rule), not a
  media-player control surface.
* Every command is awaited and a failure raises a translated
  `HomeAssistantError`; no command sets a state locally (`foundation.md` §3–§4).

## 4. Volume: one mapping rule

* The wire volume is a number in the range the zone's own volume states use,
  and Home Assistant's is `0.0`–`1.0`. **One rule, one place:**
  `wire = round(ha_volume * 100)` clamped to `0…100` on the way out,
  `ha_volume = wire / 100` clamped to `0…1` on the way in, using the library's
  `volume_command` for the write. Rounding, not truncation, so `0.5` is 50 and
  not 49.
* `maxVolume` (16.1+) is **not** used as a scale ceiling in 1.0: whether a zone
  with `maxVolume` 80 accepts `volume/100`, caps it itself, or ignores the
  excess is not documented [D absence]. [I] → `LC-I.F9-1` (observe, read-only:
  set 100 % on a zone with a lower `maxVolume` and read the `volume` state back;
  the same check settles whether the pushed `volume` state is the same 0–100
  scale as the command argument). Until it lands, the mapping above is what the
  code does and the entity reports whatever the zone pushes.
* A negative volume (`-1`, "not available" on a zone whose volume is driven
  externally) is **no volume**, not zero [D] (`LIB audio` records that a 0
  volume *is* a real value, so the two are never collapsed).
* **External-pulse zones are stepped, not set.** `details.volumeModes` is read
  as one bit per documented mode (bit 2 = "external up/down pulses") [I,
  library `LC-A.12-4`], and the document's rule is normative for the mode: such
  a zone is commanded with `volUp`/`volDown` *instead of* absolute values [D]
  p. 38. Use the library's `accepts_absolute_volume`; when it says no, the
  entity advertises no `volume_set`, only the step buttons — sending an absolute
  value to a pulse-driven zone silently does nothing.
* `volumeStep` [D] p. 39 is published as the `volume_step` attribute so a card
  can size its buttons; it is not a Home Assistant contract field.

## 5. Sources and now-playing: not available

The Structure File is explicit about the music server: browsing services,
stations and per-zone favourites is a direct API on the server, and "This API
is not covered in this documentation and is not publicly available as of now"
[D] p. 14. Accordingly the zone's documented states contain **no** source list,
no current source and no now-playing metadata [D] p. 39–40, and `F#7` exists to
confirm that on hardware and is **open**.

Therefore, in this specification:

* **No `select_source`** and no source list. A source entity built from guessed
  stream names is empty on real hardware, which is worse than no entity.
* **No metadata** (title, artist, artwork). Nothing documented carries it;
  track metadata never arrives on the Miniserver push stream at all
  (`LIB audio`).
* **Favourites are playable but not enumerable**: `playZoneFav/<id>` takes an id
  and the favourite list itself is project data, not a state [D] p. 39
  (`LIB audio`), so `play_media` accepts a favourite id an owner or an
  automation already knows, and there is no browser, no default and no list to
  show. `media_content_type` is the literal `favorite`.
* The only playback-adjacent thing the zone does report is the documented `tts`
  command, exposed as an action (see `services-and-events.md`, B.28). The text is
  a URL path segment: the library percent-encodes everything outside the RFC 3986
  unreserved set so a `/` inside the text cannot split the path [I, library
  `LC-A.12-4`].
* If a later work package reaches the audio server's own API, sources and
  metadata come from there — that is a library question (`aioloxone`), not an
  entity question, and it needs its own capture before any of this changes.

## 6. Attributes

The eight shared attributes (`foundation.md` §8 — `uuid`, `device_type` with the
takeover label for this family (`foundation.md` §9), `state_uuid`, `room`,
`category`, and the three lock attributes), plus `server_state`,
`client_state`, `volume_step`, `max_volume`, `group_name`, `valid_outputs`,
`bluetooth`, `is_locked`. The legacy `platform` attribute is not reproduced
here either, as on every platform (`foundation.md` §8). Attributes describe the
entity while it is shown; the unavailable-time story is the sensors of §2.

## 7. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Power stream and the on/off commands; does a documented power *write* exist on the owner's firmware | [I] | `F#5` (**open**) + `LC-R.5a-4` |
| `mute` / `unmute` and a mute state | [I] | `F#6` (**open**) |
| Source selection and stream shapes | [I] | `F#7` (**open**) |
| `pause` as stop | [I] | `F#14` (**open**) |
| Volume scale: is the pushed `volume` the same 0–100 as the command, and what does `maxVolume` accept | [I] | `LC-I.F9-1` |
| Volume-mode bit mapping, absolute volume with a mixed/empty mask, `tts` encoding accepted by firmware, presence bit order, and whether one connection state alone is "available" | [I] | library `LC-A.12-4` (+ `LC-R.5a-4`) |
| Whether an external-pulse zone refuses `volume/{value}` | [D] + confirm | `LC-R.5a-4` |
| Whether `tts/{text}` is acceptable as an integration action on the owner's zones | [D] + confirm | `LC-R.5a-4` |

## 8. Improvements

* **Sentinels are rendered as unknown.** `-1` play state and negative volume
  become `unknown`/no-volume instead of `off`/`0 %`, which is what made a zone
  look switched off while its server was simply unreachable.
* **`idle`, not `stopped`, and not `off`.** Home Assistant's own state list is
  used, so a card does not claim the client is powered down.
* **Reachability is visible while it matters** — as two diagnostic sensors, not
  as attributes of the entity that just went grey.
* **Features follow the control's own capabilities** (`validOutputs`,
  `accepts_absolute_volume`, the Bluetooth support bit, the presence permission
  bits): the card does not offer buttons that the zone cannot honour.
* **No fabricated sources, metadata, mute or power commands.** The fiction list
  is a negative pin, not a style preference: every one of those words answered
  `Code 200` and did nothing.
* **No optimistic transport state.** Pressing play does not paint `playing`; the
  state arrives with the zone's push.
* **Group members stay individuals.** Group attributes are informative; no
  synthetic group player that would duplicate commands.
