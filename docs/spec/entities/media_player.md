# media_player (WP-B.21)

One control: a music-server zone (the audio zone block of the second generation).
Sources: Structure File v17 `AudioZoneV2` p. 37–41 and the `mediaServer` section p.
13–14. Hardware-confirmed facts: `F#5` (power), `F#6` (mute), `F#7` (sources), `F#14`
(stop). Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `AudioZoneV2` | one media player, main entity | `<uuidAction>` | — | enabled |

One media player per zone. Group membership (`groupObjects`, `groupName`,
`playerGroup` [D] p. 38–39) is shown as attributes; the integration does **not**
create a group entity — Home Assistant's media-player grouping is the owner's choice
and a second, synthetic player entity would double the commands.

Device class is a speaker. An audio zone whose details say no output is connected
("`validOutputs` FALSE … player is therefore not working" [D] p. 38) is created
unavailable, with the reason in the log once.

## 2. Playback state

The zone reports a single playback state [D] p. 39:

| Reported | Panel state |
|---|---|
| `2` | `playing` |
| `1` | `paused` |
| `0` | `stopped` |
| `-1` ("unknown") | `unknown` |
| nothing received yet | `unknown` |

`-1` is a documented value that means *unknown*, and it is the value a zone carries
before the music server has been reached. Rendering it as `off` or `idle` is wrong in
two ways: it hides that the server is unreachable, and `F#5`/`F#7` found the legacy
implementation doing exactly that. `unknown` is the honest rendering, and the
reachable/online picture comes from two further documented states (below).

**Server and client reachability** are separate documented states (`serverState`,
`clientState`) with their own codes [D] p. 39: server `-5` rebooting, `-2` not
reachable, `-1` unknown, `0` offline, `1` initialising, `2` online; client the same
plus `-4` updating. The entity is available only when the zone reports a usable state;
otherwise it is unavailable and the reason is visible as an attribute (`server_state`,
`client_state` as their human words: `online`, `offline`, `not reachable`, …), because
"the music server is offline" is a fact the owner needs, not a greyed card.

**Power** is its own documented state — "whether or not the client power is active"
[D] p. 39. It, not a made-up stream, is what the on/off toggle reads.

## 3. Commands

| Panel action | Command | Evidence |
|---|---|---|
| Turn on | `play` | [D] p. 40: "play (turns the client on if needed)" |
| Turn off | `pause` | [I] — no documented power-off command exists; `LC-R.5a-4` |
| Play | `play` | [D] p. 40 |
| Pause | `Pause` | [D] p. 40 |
| Stop | `Pause` | [O] `F#14` — the spec has no stop command |
| Next track | `next` | [D] p. 40 |
| Previous track | `prev` | [D] p. 39 (listed before `play`) |
| Set volume | `volume/<value>` | [D] p. 39 |
| Volume up / down one step | `volUp` / `volDown` | [D] p. 39 |
| Mute / unmute | `mute` / `unmute` | [I] `F#6` — not in the documented list |
| Bluetooth on / off | `bluetooth/1` / `bluetooth/0` | [D] p. 40, since firmware 15.0 |
| Speak a text | `tts/<text>` or `tts/<text>/<volume>` | [D] p. 39 |
| Play a zone favourite | `playZoneFav/<id>` | [D] p. 39 |
| Presence behaviour on / off | `presence/on` / `presence/off` | [D] p. 41, since 15.3 |

* Command words are case-insensitive on the wire [O] `F#27`, but the spec writes them
  exactly as documented so a log line can be compared to the document.
* **Stop is pause.** There is no documented stop; `F#14` checks that pausing is the
  accepted substitute. Advertising the stop feature while sending `pause` is fine as
  long as the resulting state is read back as `paused`, not as `stopped`.
* **`turn_off` is the weakest claim in this file.** The documented command list has no
  power-off [D] p. 39–41. `pause` leaves the client powered. Until `LC-R.5a-4` says
  otherwise, the entity either does not advertise the off button or sends `pause` and
  shows the state the zone reports — it must not pretend the zone is off.
* **Mute is unproven.** `mute`/`unmute` mirror sub-command naming seen elsewhere; they
  are not in the documented list, and there is no documented mute *state* either, only
  a per-source volume and a lock state (`isLocked`) [O] `F#6`. Until proven: do not
  advertise the mute feature rather than show a mute toggle that never changes state.
* **Volume** is 0–100 on the wire and 0.0–1.0 in Home Assistant; the conversion happens
  in one place. A negative volume (`-1`, "not available" on a zone whose volume is
  driven externally) is rendered as *no volume*, not as zero — see `LC-R.5a-4`.
  `volumeStep` [D] p. 39 is published as an attribute; `maxVolume` [D] p. 40 (since
  16.1) is the scale ceiling.
* **External-volume zones** (the volume-mode bitmask saying "external up/down pulses")
  must be commanded with `volUp`/`volDown` instead of an absolute value [D] p. 38. The
  entity reads that bitmask and either advertises absolute volume or only the step
  buttons; sending an absolute value to a pulse-driven zone silently does nothing.
* **Bluetooth** is only offered when the zone's hardware bitmask says Bluetooth is
  supported [D] p. 39 (bit 12), and the command reports an error when the parameter is
  controlled by logic [D] p. 40 — that error is surfaced to the caller, not swallowed.

## 4. Sources and now-playing: not available

The Structure File is explicit about the music server: browsing services, stations and
per-zone favourites is a direct API on the server, and "This API is not covered in
this documentation and is not publicly available as of now" [D] p. 14. Accordingly the
zone's documented states contain **no** source list, no current source and no
now-playing metadata [D] p. 39–40, and `F#7` exists to confirm that on hardware.

Therefore, in this specification:

* **No `select_source`** and no source list. A source entity built from guessed stream
  names is empty on real hardware, which is worse than no entity.
* **No metadata** (title, artist, artwork). Nothing documented carries it.
* The only playback-adjacent thing the zone does report is the documented `tts`
  command, which the integration may expose as an action (a spoken announcement is a
  legitimate use of a zone; see `services-and-events.md`).
* If a later work package reaches the audio server's own API, sources and metadata come
  from there — that is a library question (`aioloxone`), not an entity question, and it
  needs its own capture before any of this changes.

## 5. Attributes

The five shared attributes (`foundation.md` §8 — `uuid`, `device_type` with the
takeover label for this family, `state_uuid`, `room`, `category`; the label
itself per `foundation.md` §9), plus `server_state`, `client_state`,
`volume_step`, `max_volume`, `group_name`, `valid_outputs`, `bluetooth`,
`is_locked`. The legacy `platform` attribute is not reproduced here either, as
on every platform (`foundation.md` §8).

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Power source and the `-1` volume sentinel; does a documented `power` state exist on the owner's firmware | [I] | `F#5`, `LC-R.5a-4` |
| `mute` / `unmute` and a mute state | [I] | `F#6` |
| Source selection and stream shapes | [I] | `F#7` |
| `pause` as stop | [I] | `F#14` |
| Whether an external-pulse zone refuses `volume/{value}` | [D] + confirm | `LC-R.5a-4` |
| Whether `tts/{text}` is acceptable as an integration action on the owner's zones | [D] + confirm | `LC-R.5a-4` |

## 7. Improvements

* **Sentinels are rendered as unknown.** `-1` play state and negative volume become
  `unknown`/no-volume instead of `off`/`0 %`, which is what made a legacy zone look
  switched off while its server was simply unreachable.
* **Reachability is visible.** The server and client states are surfaced, so "no music"
  has a reason attached instead of a dead card.
* **Features follow the control's own capabilities** (`validOutputs`, the volume-mode
  bitmask, the Bluetooth support bit): the card does not offer buttons that the zone
  cannot honour.
* **No fabricated sources or metadata.** The legacy player advertised source selection
  built from stream names that the documented API does not provide; dropping it removes
  a permanently empty selector.
* **No optimistic transport state.** Pressing play does not paint `playing`; the state
  arrives with the zone's push.
* **Group members stay individuals.** Group attributes are informative; no synthetic
  group player that would duplicate commands.
