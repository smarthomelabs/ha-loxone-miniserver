# WP-B.21: media_player platform (AudioZoneV2, rebuilt from the v17 spec)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.21-media-player` off `main` |
| Depends on | WP-B.5, WP-A.12 (merged) |
| Runs in parallel with | every other platform WP except B.11 (`sensor.py` is B.11's — your two diagnostic sensors ride the `media_diagnostics.SCHEMAS` pre-wire B.5 installs); must not run with B.3/B.4/B.5. B.28 (services) depends on this WP **only** for the TTS entity method (`async_speak`) |
| Size | M (≈ 1.5 days) |
| Owner | hardware: the owner's house has no Audioserver. Live checks need Dave's installation (HW-Dave) or a volunteer; D15 decides when Dave is invited |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.21 -b wp/B.21-media-player main
cd ~/github/wt/ha-loxone-miniserver-B.21
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository:
`docs/rework/research/04-loxone-protocol-and-features.md` §1 finding 6, §3.6
(AudioZoneV2), §4 row "Audioserver", §5 M1/M3;
`LIVE-CHECKS.md` F#5, F#6, F#7, F#14; the *Structure File* v17 AudioZoneV2
section, cited **by page** (WP-R §3).

## Goal

The legacy media player is "fiction both ways" (R4): it reads states that
do not exist (`active`, `mute`, `source`, `sourceList`, `favouriteList`,
`metadata`) and sends commands that are not documented (`on`, `off`,
`mute/…`, `source/…`). Rebuild it from what v17 documents, and nothing
else:

1. Parity: one `media_player` per `AudioZoneV2`, unique id `<uuidAction>` —
   the oracle is every media record in `tests/snapshots/entity_names.json`.
   **Plus** the two diagnostic sensors `media_diagnostics.py` exports as
   `SCHEMAS`: `<uuidAction>-server_state` and `<uuidAction>-client_state`
   (enum, diagnostic, enabled — `media_player.md` §2; ids from
   `storage-layout.md` §3, already pre-registered by B.5 — **no
   `unique_ids.py` and no `sensor.py` edit**: B.5 pre-wires the
   `media_diagnostics.SCHEMAS` import line). Static option list, no option
   named `unknown`; an unseen code leaves the sensor state `None`.
2. State from `playState` (−1/unknown payload → `unknown`, 0 → `idle`
   — Home Assistant has no "stopped", 1 → `paused`, 2 → `playing`) and
   `power` → `is_on` (the only power claim). Available only while
   `serverState` and `clientState` are both `online` (otherwise
   unavailable; log once; the *reason* is the two sensors, not an
   attribute — §2).
3. Features and commands, using the **shipped `media.pyi` names only**
   (`media_player.md` §3): `PLAY`, `PAUSE`, `previous_command`,
   `next_command`, `volume_command`, `volume_step_command`, `tts_command`,
   `favourite_command`. Volume follows §4: `accepts_absolute_volume`
   (from `volumeModes`) decides whether `volume_set` is offered at all —
   an external-pulse zone gets `volUp`/`volDown` steps only and a
   translated refusal for absolute sets; `maxVolume` is **not** used as a
   scale ceiling (open `LC-I.F9-1`); a negative volume reads as
   no-volume. `play_media` (content type `favorite`) accepts a numeric
   favourite id and sends `favourite_command(id)` — no list, no browser,
   no `async_play_favourite` entity method. TTS via the entity method
   `async_speak(text, volume)`; **the encoding is the library's**
   (`tts_command` percent-encodes; `LC-A.12-4`) — the entity never
   escapes.
4. No turn on/off, no mute, no source, no metadata: v17 documents none
   (`media_player.md` §3 fiction list). `TURN_ON`/`TURN_OFF` stay
   unadvertised while `F#5` is open — **`F#5`, `F#6` and `F#7` stay open**
   and the prompt does not close them.
5. Attributes exactly per `media_player.md` §6: the shared set
   (`foundation.md` §8) plus `server_state`, `client_state`, `volume_step`,
   `max_volume`, `group_name`, `valid_outputs`, `bluetooth`, `is_locked`;
   group membership is attributes only — no group entity, no second player.
   The unavailable-time story is the two §2 sensors, not attributes.
6. Bluetooth (`bluetooth_command`, gated on the hardware bit) is a
   follow-up switch (B.14), and `presence` is **not** a media-player
   feature: `presence_command` is B.14's switch territory (`switch.md`),
   never a media command here.
7. `tests/parity/pending/media_player.txt` is empty and deleted.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/media_player.md` — inventory, playback state, commands, and
  §4, which states plainly that sources and now-playing are **not available** on this
  hardware; do not ship controls for state the Miniserver does not push.
- `LIVE-CHECKS.md` `F#5`, `F#6`, `F#7`, `F#14`, `LC-R.5a-4`.
- `docs/spec/entities/foundation.md` — what every entity shares: identity and the hub
  device (§1), naming (§2), state fan-out and availability (§3), the command path (§4),
  locked controls (§5), units and formats (§6), the shared on/off decoder (§7),
  attributes (§8), the frozen `device_type` labels (§9).
- The library, read-only: `git -C ~/github/aioloxone show main:<path>` for
  `docs/contract.md` and the library's `docs/spec/` — what `aioloxone` exposes and
  promises, so the platform stays thin.
- `LIVE-CHECKS.md` — recorded results (`F#<n>`, `LC-<WP>-<n>`). A result is a fact; an
  `[I]` rule waits for its row.
- Home Assistant's own developer documentation, and `AGENTS.md`'s deprecation calendar
  for which API is current.
- The Loxone documents — *Structure File* v17 and *Communicating with the Miniserver*
  v16, cited by page — and the research copies in this repository
  (`docs/rework/research/01…09`) for the Home Assistant findings. Where a research copy
  cites another project's files, read that as provenance only: the spec owns the
  behaviour.
- Test cases come from the spec's rules, its "Needs evidence" rows and the live-check
  rows this package owns — never from another project's test suite.

Where the spec marks a shape **frozen (takeover)** — unique ids, device identifiers,
legacy names — reproduce it byte for byte. Where it leaves naming, icons or
enabled-by-default free, improve it and say so in the report.
### Code from earlier WPs

`aioloxone.controls.media.AudioZoneV2` (states, `volumeModes` bits,
command builders, A.12); B.5's registry, entity, command decorator. The
Audioserver listen-only module (A.14) is **not** used here.

## Deliverables

- `custom_components/loxone_miniserver/media_player.py`: `SCHEMAS`,
  `LoxoneAudioZone(LoxoneEntity, MediaPlayerEntity)`, `async_speak`;
  `PARALLEL_UPDATES = 1` (the command platform value — `foundation.md` §3).
- `custom_components/loxone_miniserver/media_diagnostics.py`: `SCHEMAS`
  with the two enum diagnostic sensors (hook named `SCHEMAS` like every
  other module; consumed by B.5's pre-wired import in `sensor.py` — you
  never edit `sensor.py`).
- `strings/en/media_player.json` (exception `volume_absolute_unsupported`,
  `favorite_unknown`, plus the two sensor names under an
  `{"entity": {"sensor": …}}` subtree in **your own** fragment — README §2,
  one fragment per package; never edit B.11's `sensor` fragment),
  `icons/media_player.json` if needed.
- `tests/platforms/test_media_player.py` + snapshot; delete
  `tests/parity/pending/media_player.txt`.
- `docs/decisions/B.21-audiozone-from-spec.md`: what was removed and why,
  written for an owner whose automations called the old mute/source features.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| States `serverState`, `clientState`, `playState`, `power`, `volume`, `volumeStep`, `maxVolume` (16.1), `bluetooth` (15.0) | D | `media_player.md` §2/§3 | A.12 | – |
| Commands via the shipped `media.pyi` names: `PLAY`, `PAUSE`, `previous_command`, `next_command`, `volume_command`, `volume_step_command`, `tts_command`, `favourite_command`, `bluetooth_command` (`presence_command` is B.14's switch, **not** built here) | D | `media_player.md` §3 | A.12 builders | `LC-I.B21-1` (HW-Dave: each command, read back `playState`/`volume`) |
| `accepts_absolute_volume(volume_modes)`: false → `volume_set` refused with a translated error, `volume_up`/`down` send `volUp`/`volDown` only | D | `media_player.md` §4 | `accepts_absolute_volume` | `LC-I.B21-2`, `LC-R.5a-4` |
| Stop = `PAUSE` (`AudioZoneV2.pause()`); STOP advertised only while the state reads back as what the zone reports (`paused`, never painted `stopped`) | I | `F#14` (**open**) | `PAUSE` | F#14 carried |
| Favourite ids and names: not in the structure file; `play_media` accepts a numeric id only, no `async_play_favourite` method | I | `media_player.md` §5 | `favourite_command(id)` | `LC-I.B21-3` |
| TTS text encoding is the library's (`tts_command` percent-encodes outside the RFC 3986 unreserved set); the entity passes the text raw | I | `media_player.md` §5 | A.12 `tts_command(text, volume=None)` | library `LC-A.12-4`; part of `LC-I.B21-1` |
| Volume scale (`maxVolume` ceiling, pushed-vs-command scale) | I | `media_player.md` §4 | – | `LC-I.F9-1` |
| `on`/`off`/`mute`/`source` for AudioZoneV2 | fiction, not re-added | `media_player.md` §3 fiction list | removed | **F#5–F#7 stay open** |

## Tests (real `hass` + fake Miniserver)

- Unknown until `playState`; each `playState` and `power` value maps as in
  Goal 2 (`0` → `idle`, `−1` → `unknown`); unavailable until both
  connection states read online, and the two `-server_state`/
  `-client_state` sensors stay available and show the human word for the
  code while the player is grey; an unseen code leaves the sensor
  `unknown`, never an invented option.
- `media_play`, `media_pause`, `media_stop`, `media_next_track`,
  `media_previous_track`, `volume_set`, `volume_up`, `volume_down`,
  `play_media` (favourite, content type `favorite`) via
  `hass.services.async_call("media_player", …,
  blocking=True)` send the documented commands; when
  `accepts_absolute_volume` says no, `volume_set` raises the translated
  error and `volume_up` sends `volUp`.
- Supported features exclude TURN_ON/OFF, VOLUME_MUTE, SELECT_SOURCE.
- `async_speak` sends `tts_command`'s output **verbatim** (direct
  entity-method test; the service test is B.28's); the entity adds no
  escaping of its own.
- `snapshot_platform`.
- **Non-vacuity proof:** reintroduce `on`/`off` power commands; ignore
  `accepts_absolute_volume`; read availability from `power`; escape the TTS
  text entity-side (double escaping); paint `stopped` after `PAUSE`. Each
  must fail a named test.

## Documentation

- `CHANGELOG.md` "Changed/Removed": mute, source and power controls are
  gone because Loxone does not document them; metadata needs the
  Audioserver API (post-1.0, with Dave).
- `LIVE-CHECKS.md` `LC-I.B21-1`…`3`; F#5–F#7 **stay open** (the spec
  restates the fiction findings; do not close them here).

## Out of scope

Audioserver metadata, cover art, browse media and grouping (post-1.0,
A.14 and later), the bluetooth switch (follow-up for B.14), presence
simulation, AudioZone v1 and CentralAudioZone.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish, open PRs or issues, or comment on GitHub.
  Never contact the Miniserver or the owner's Home Assistant; never call
  `mcp__loxone__*` tools.
- Parity unique id byte-for-byte; no `_attr_icon`; no hard-coded English.
- Conventional commits (`feat(media_player): …`); no AI attribution trailers
  (`AGENTS.md` rule 11).
  No `Signed-off-by`.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

## Report

README §4.8, plus: the list of removed features, the exact checklist
for Dave (`LC-I.B21-1`…`3`), and confirmation that `TURN_ON`/`TURN_OFF`
stay unadvertised while `F#5` is open.
