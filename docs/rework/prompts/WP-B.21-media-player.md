# WP-B.21: media_player platform (AudioZoneV2, rebuilt from the v17 spec)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.21-media-player` off `main` |
| Depends on | WP-B.5, WP-A.12 (merged) |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5. B.28 (services) depends on this WP for the TTS/favourite entity methods |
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
`LIVE-CHECKS.md` F#5, F#6, F#7, F#14; the Structure File v17 AudioZoneV2 section
(the owner's capture at `~/Library/Caches/pyloxone/StructureFile-v17.txt` — a Loxone document kept in a cache directory named after the old project, not that project's code (WP-R §3), around line 1526).

## Goal

The legacy media player is "fiction both ways" (R4): it reads states that
do not exist (`active`, `mute`, `source`, `sourceList`, `favouriteList`,
`metadata`) and sends commands that are not documented (`on`, `off`,
`mute/…`, `source/…`). Rebuild it from what v17 documents, and nothing
else:

1. Parity: one `media_player` per `AudioZoneV2`, unique id `<uuidAction>`
   (1 record in the snapshot).
2. State from `playState` (−1 unknown → `None`, 0 stopped → `IDLE`,
   1 paused → `PAUSED`, 2 playing → `PLAYING`) and `power` (0 → `OFF`).
   Available only while `serverState == 2` **and** `clientState == 2`
   (otherwise unavailable; log once).
3. Features: play (`play`, which also powers the client on), pause
   (`pause`), stop (`F#14` used `pause`; keep that only behind the A.12
   helper and its live check), next/prev, volume set (`volume/{0–100}`,
   scaled with `maxVolume` if A.12 says so), volume step (`volUp`/`volDown`;
   **only** these when `volumeModes` has bit 2 "external up/down pulses"),
   `play_media` for zone favourites (`playZoneFav/{id}`, media type
   `favorite`), TTS via an entity method `async_speak(text, volume)`
   (`tts/{text}/{volume}`; B.28 registers the service).
4. No turn on/off, mute, source or metadata: v17 documents no such
   commands or states. `TURN_ON` maps to `play` only if A.12 documents it
   as the power-on path; say which.
5. Bluetooth (`bluetooth/{0|1}`) is not a media-player feature: list it as a
   follow-up switch (it belongs to B.14), do not add it here.
6. `tests/parity/pending/media_player.txt` is empty and deleted.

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
  `LoxoneAudioZone(LoxoneEntity, MediaPlayerEntity)`, `async_speak`,
  `async_play_favourite`; `PARALLEL_UPDATES = 1`.
- `strings/en/media_player.json` (exceptions `volume_absolute_unsupported`,
  `favorite_unknown`), `icons/media_player.json` if needed.
- `tests/platforms/test_media_player.py` + snapshot; delete
  `tests/parity/pending/media_player.txt`.
- `docs/decisions/B.21-audiozone-from-spec.md`: what was removed and why,
  written for an owner whose automations called the old mute/source features.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| States `serverState`, `clientState`, `playState`, `power`, `volume`, `volumeStep`, `maxVolume` (16.1), `bluetooth` (15.0) | D | Structure File v17 AudioZoneV2 | A.12 | – |
| Commands `play`, `pause`, `prev`, `next`, `volume/{v}`, `volUp`, `volDown`, `tts/{text}/{volume}`, `playZoneFav/{id}`, `bluetooth/[1/0]`, `presence/{on,off}` | D | same | A.12 builders | `LC-B.21-1` (HW-Dave: each command, read back `playState`/`volume`) |
| `volumeModes` bit 2: send `volUp`/`volDown` instead of absolute values | D | same (since 12.2) | `audio_zone_volume_mode(details)` | `LC-B.21-2` |
| Stop = `pause` | I | `F#14` | A.12 `audio_zone_stop_command` | F#14 carried |
| Favourite ids and names: not in the structure file | I | R4 §2.13 (Audioserver API holds them) | `play_media` accepts a numeric id only | `LC-B.21-3` |
| TTS text must be URI-encoded? | I | spec silent | A.12 `tts_command(text, volume)` | part of `LC-B.21-1` |
| `on`/`off`/`mute`/`source` for AudioZoneV2 | fiction | R4 §1.6 [D][R] | removed | F#5–F#7 closed as "not documented" |

## Tests (real `hass` + fake Miniserver)

- Unknown until `playState`; each `playState` and `power` value maps as in
  Goal 2; unavailable until both server and client states are `2`.
- `media_play`, `media_pause`, `media_stop`, `media_next_track`,
  `media_previous_track`, `volume_set`, `volume_up`, `volume_down`,
  `play_media` (favourite) via `hass.services.async_call("media_player", …,
  blocking=True)` send the documented commands; with `volumeModes` bit 2,
  `volume_set` raises the translated error and `volume_up` sends `volUp`.
- Supported features exclude TURN_ON/OFF (unless justified), VOLUME_MUTE,
  SELECT_SOURCE.
- `async_speak` sends the encoded TTS command (direct entity-method test;
  the service test is B.28's).
- `snapshot_platform`.
- **Non-vacuity proof:** reintroduce `on`/`off` power commands; ignore
  `volumeModes`; read availability from `power`. Each must fail a named test.

## Documentation

- `CHANGELOG.md` "Changed/Removed": mute, source and power controls are
  gone because Loxone does not document them; metadata needs the
  Audioserver API (post-1.0, with Dave).
- `LIVE-CHECKS.md` `LC-B.21-1`…`3`; close F#5–F#7 as superseded.

## Out of scope

Audioserver metadata, cover art, browse media and grouping (post-1.0,
A.14 and later), the bluetooth switch (follow-up for B.14), presence
simulation, AudioZone v1 and CentralAudioZone.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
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
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run python scripts/build_strings.py --check
uv run python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
L=~/github/aioloxone/src
# below the recommended floor; only if D2 allows, else report "skipped: below floor"
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

## Report

README §4.8, plus: the list of removed features, the exact checklist
for Dave (`LC-B.21-1`…`3`), and whether `TURN_ON` maps to `play`.
