# WP-R.5a run report — entity behaviour specification

Branch `wp/R.5a-entity-spec` (13 commits on `main`), worktree
`~/github/wt/ha-loxone-miniserver-R.5a`. Documentation only: nothing under
`custom_components/` or `tests/` changed, no code was written, nothing pushed or merged.
No `mcp__loxone__*` call was made; the live Miniserver and the owner's Home Assistant
were never contacted. The legacy repositories were read through `git show` only. No
secret, serial, MAC, IP, house name or NFC credential left a file, a log or this report —
the identity strings in the spec are placeholders (`<serial>`,
`00000000-0000-0000-0000-000000000001`).

## 1. What was produced

Prose behaviour specification for the entity layer, under `docs/spec/entities/`, so the
implementers of packages B.5–B.30 and C.1–C.9 never have to read the legacy
implementation. Interface facts (unique-id shapes, attribute names, Loxone state/type/
command names, service and event names, config keys) are stated exactly; every behaviour
rule carries an evidence tag and, where the tag is `[I]`, a live-check id.

| File | Lines | [D] | [O] | [R] | [X] | [I] | Covers |
|---|---:|---:|---:|---:|---:|---:|---|
| `README.md` | 98 | – | – | – | – | – | index, method, tag conventions, counts |
| `foundation.md` | 245 | 7 | 3 | – | – | 4 | identity, naming, devices, fan-out, commands, locks, units, redaction |
| `light.md` | 200 | 19 | 4 | – | – | 9 | light controller + circuits, dimmer, colour picker, RGB scene light |
| `scene.md` | 57 | 5 | – | – | – | 1 | light moods as scenes |
| `cover.md` | 163 | 19 | 2 | – | – | 1 | jalousie animation types, gate, window, window monitor |
| `binary_sensor.md` | 133 | 8 | 2 | – | – | 5 | presence, smoke, contact, status, message centre |
| `climate.md` | 214 | 20 | 1 | – | – | 10 | `IRoomControllerV2`, legacy `IRoomController`, AC |
| `fan.md` | 106 | 11 | 3 | – | – | – | ventilation: timed-override speed model |
| `switch.md` | 76 | 3 | – | – | – | 1 | switch, timed switch, mute, two config toggles |
| `button.md` | 75 | 6 | – | – | – | 3 | pushbuttons, rocker sides, intercom outputs, answer |
| `sensor.md` | 251 | 15 | 2 | – | – | 13 | numeric/text/enum/diagnostic sensors, meters, energy model |
| `select.md` | 128 | 10 | – | – | – | 3 | radio outputs, sun automation, RGB scene choice |
| `number.md` | 90 | 10 | – | – | – | 2 | slider, value selector |
| `text.md` | 91 | 4 | – | 3 | – | 1 | text input: value stream and escaping |
| `alarm_control_panel.md` | 135 | 12 | 7 | – | – | 2 | alarm block: read model, arm commands, code |
| `media_player.md` | 151 | 26 | 3 | – | – | 6 | audio zone: documented states, no fabricated sources |
| `event.md` | 129 | 15 | 3 | – | – | 1 | doorbell, NFC access, presses, tracker, notifications, alarm level |
| `camera.md` | 109 | 11 | 1 | – | 4 | – | intercom video, secured details, placeholder substitution |
| `image.md` | 86 | 8 | 1 | – | – | 3 | "last visitor" bell picture |
| `weather.md` | 118 | 9 | 4 | – | – | 2 | cloud weather: table layout, units, condition mapping |
| `lock.md` | 66 | 6 | – | – | – | – | the decision not to ship a lock entity |
| `valve.md` | 100 | 11 | – | – | – | 2 | one valve per irrigation zone |
| `storage-layout.md` | 184 | – | – | 1 | 1 | 1 | legacy entry keys/versions, device identifiers, frozen unique ids |
| `services-and-events.md` | 151 | 1 | 1 | 1 | – | 1 | legacy services and events, shims, repairs |

Counts are tag *occurrences*, so a rule cited in prose and again in the file's
"Needs evidence" table is counted twice; the `[D]` share is the point — the great
majority of rules are quoted from a Loxone document, and `[I]` is the exception that
carries a live-check id.

Commits (each committed with `uv run prek run --all-files` green):

```
c8f5521 docs(spec): own live check for the climate fallback temperature span
95c4eb0 docs(spec): event, media, weather, intercom, lock and valve behaviour
3608657 docs(spec): entity behaviour for select, number, text, alarm, media player
94db4eb docs(spec): sensor and energy-model behaviour
23987ca docs(spec): fan, switch and button behaviour
1ed5d7f docs(spec): climate behaviour
d0a8164 docs(spec): cover and binary_sensor behaviour
60f76d9 docs(spec): light and scene behaviour
67af980 docs(spec): shared entity behaviour (identity, naming, fan-out, commands, units)
2ad1952 docs(spec): wording in the method section
d9e2f55 docs(spec): drop cross-repository link, correct blocking count
42617ef docs(spec): entity specification index and evidence-tag conventions
```

`LIVE-CHECKS.md` gained the `## WP-R.5a — entity behaviour spec sweep` section with
`LC-R.5a-1` … `LC-R.5a-15`, each naming the spec file and section that relies on it, an
observe-first step, a test the owner runs, and pass/fail branches that say which helper
changes if it fails. `CHANGELOG.md` gained one `## Unreleased` entry. The thirteenth
commit is this report.

## 2. Verification

| Command | Result |
|---|---|
| `uv sync --frozen` | pass (lock untouched; `aioloxone` path source resolved) |
| `uv run prek run --all-files` | **pass, 16/16 hooks** |
| `uv run ruff check .` | pass |
| `uv run mypy` | success, 18 source files (strict) |
| `uv run pytest -q` | **78 passed, 24 skipped**, coverage 100 % (33 statements) |

No test was added or changed, so the non-vacuity requirement (AGENTS.md rule 5) does not
apply to this package: it ships no test. The spec's own non-vacuity mechanism is the
evidence tag plus the live check — a rule that cannot be cited is `[I]` and cannot be
shipped as behaviour until the owner's check result is recorded.

## 3. Open `[I]` rules (all 15, with what unblocks them)

| Id | Question | Spec files | Blocking |
|---|---|---|---|
| `LC-R.5a-1` | one doorbell `ring` per press, incl. two quick presses | `event.md` | **yes** |
| `LC-R.5a-2` | which presence bit is live, and what `presence/{on,off}` drives | `binary_sensor.md`, `sensor.md`, `switch.md` | **yes** |
| `LC-R.5a-3` | ventilation `stop`, zero-speed reading, level sentinels | `fan.md`, `valve.md` | **yes** |
| `LC-R.5a-4` | audio-zone power stream, `-1` sentinels, external-volume zones, `tts` | `media_player.md` | no |
| `LC-R.5a-5` | Gate `manualPosition` orientation and the self-close report | `cover.md` | **yes** |
| `LC-R.5a-6` | LightsceneRGB scene numbering, `off`, colour authority | `light.md`, `scene.md`, `select.md` | **yes** |
| `LC-R.5a-7` | intercom snapshot URL, alert-image push, stamp time zone | `camera.md`, `image.md` | no |
| `LC-R.5a-8` | mood id spelling inside the scene unique id (frozen) | `scene.md`, `storage-layout.md` | no, but C.2 needs it |
| `LC-R.5a-9` | rocker `PulseUp`/`PulseDown` and that block's real type string | `button.md` | **yes** |
| `LC-R.5a-10` | percent/meter classification, message-centre severities, misc. "does the documented word behave as documented" confirmations | `sensor.md`, `binary_sensor.md`, `number.md`, `alarm_control_panel.md`, `event.md`, `valve.md`, `lock.md` | no |
| `LC-R.5a-11` | the naming / model-label / enabled-by-default bundle the owner reviews | every platform file | no, decides the first build's feel |
| `LC-R.5a-12` | alarm `unknown` before the first push, code prompt on an unsecured alarm | `alarm_control_panel.md` | no |
| `LC-R.5a-13` | what the automation state reports after the one-shot `shade` | `select.md`, `cover.md` | no |
| `LC-R.5a-14` | weather-type id → condition table, wind direction shape, forecast cadence | `weather.md` | no |
| `LC-R.5a-15` | fallback temperature span when the structure file gives none | `climate.md` | no |

Six are blocking (they change what a command does or whether an entity ships). Existing
entries carry most of the rest: the spec cites `F#1`–`F#7`, `F#13`,
`F#16`–`F#19`, `F#21`–`F#28`, `F#29`–`F#34` by id rather than restating them.

## 4. Things a document cannot settle — owner decisions

These are recorded in the files as intended behaviour, and they are *choices*, not
claims about Loxone. They are listed here because a reviewer should not "find evidence"
for them; only the owner can agree or disagree:

1. **No `lock` entity** (`lock.md`): Loxone's control lock is admin-only and means
   "cannot be operated by API", a door opener has no state. Alternative recorded.
2. **No media sources, no now-playing** (`media_player.md`): the music server's own API
   is documented as not publicly available, so a source list would be permanently empty.
3. **No auto-created groups** (`services-and-events.md`): rooms become areas; taken-over
   entries get a repair issue naming each group they lose.
4. **Colour writes on the RGB scene light are off until `F#22` runs** (`light.md`): the
   entity is read-only rather than offering buttons that may do nothing.
5. **The legacy room controller ships read-only if `F#4` cannot be run** (`climate.md`):
   the mode table is documented but its argument syntax is not, and guessing it puts
   heating in the wrong mode.
6. **`setMode` fan presets are abandoned** (`fan.md`): `F#2` confirmed the command does
   nothing; speed is the timed override only.
7. **Alarm shows `unknown` before the first status** (`alarm_control_panel.md`): a
   visible behaviour change on every restart, chosen over a guessed "disarmed".
8. **`loxone_event` becomes opt-in and credential-stripped** (`services-and-events.md`):
   keeps the name for taken-over entries, off by default.
9. **Names, icons and the enabled-by-default set are free to improve**
   (`foundation.md` §7, `LC-R.5a-11`): the takeover does not pin them, so the first
   build's entity list is the review artefact.
10. **Room-name entity renaming is dropped** in favour of the device's area
    (`foundation.md` §7): the legacy naming produced names that repeated the room and
    entities whose names changed when a room was renamed.

## 5. Improvements written into the files

Each platform file ends with an "Improvements" section stating the behaviour the rewrite
intends. The recurring ones, so an implementer can see the shape of the whole set:

* **No truthiness or `or`-chain decoding** anywhere: `"0"` is off, `0` is off, `-1` is
  "not a reading", and a default is an explicit named constant, never `value or 255`
  (`foundation.md` §6, echoed in `light.md`, `switch.md`, `number.md`, `sensor.md`).
* **State is read back, never assumed** — no optimistic switch, cover, alarm or
  media-player state; the command awaits its reply and a failure is an error at the
  caller (`Code 200` proves nothing).
* **Sentinels render as `unknown`**, not as `off`/`0`: play state `-1`, negative volume,
  `-1` numeric readings, an alarm before its first push.
* **Documented command words only**, at the documented address: no invented child
  addresses, no `setMode/4` for off, no `scene/<name>` write, no `red/50`, no
  `setTimer` step taken from the maximum, no private feature bits in
  `CoverEntityFeature`'s range.
* **Features follow the control's own capabilities** (animation type, volume mode,
  Bluetooth support bit, `validOutputs`, sun-automation flag), so the UI does not offer
  buttons the block cannot honour.
* **Translations and icons from the registry** (`translation_key`, `icons.json`): no
  hard-coded English sub-entity names, no `_attr_icon`.
* **One entity per fact**: no duplicate sensor for a value another platform already
  shows, no device per sub-state, no synthetic group player.
* **Credentials structurally invisible**: the NFC code/tag states and the intercom's
  secured details have no code path to a state, attribute, event, log or diagnostic.

## 6. Out-of-scope findings (for other packages)

Found while reading, not acted on here:

* **Library gaps.** `aioloxone` needs a secured-details request (camera), an irrigation
  control model (WP-B.24 already plans it), a weather event-table decoder (identifier 7)
  and a control-history/NFC history reader (event). None is protocol work that belongs in
  this repository.
* **`Radio` has documented `next`/`prev` commands** (firmware 13.3.1.10+) that nothing
  uses; if a "next station" button is ever wanted it belongs to `button.md`, not a new
  select feature.
* **Intercom video settings** (`setvideosettings`, `setnumberbellimages`) are documented
  configuration actions; they are not entity material and no package has claimed them.
* **The audio server's own API** (sources, favourites, metadata) is a separate
  connection to a different host on the same network; if it is ever done it is a library
  work package with its own capture, not an entity change.
* **`docs/rework/prompts/WP-A.1-repo-bootstrap.md` and `WP-B.15-button.md` had trailing
  whitespace** that kept `prek run --all-files` red on a branch that only adds docs;
  trimmed in `c8f5521` so this branch's verification is honest.
* **Two WP numbers in `LIVE-CHECKS.md`'s older entries** referred to packages by their
  pre-rename numbers; the `LC-R.5a-*` rows use the numbers in
  `docs/rework/prompts/` (`WP-B.16` event, `B.17` select, `B.18` number, `B.19` text,
  `B.20` alarm, `B.24` lock/valve). Older rows were left alone.

## 7. What a reviewer should check

1. Spot-check five `[D]` citations against *Structure File* v17 (page numbers in each
   file's header): `Alarm` p. 27–29, `AudioZoneV2` p. 37–41, `Radio` p. 112–113,
   `Irrigation` p. 85–87, "Locking and Unlocking Controls" p. 16–17.
2. Confirm no file quotes, paraphrases or names a symbol from the legacy implementation:
   the only legacy-derived content is interface strings (unique ids, attribute names,
   `device_type` labels, service/event names, config keys) marked frozen or listed in
   `storage-layout.md` / `services-and-events.md`.
3. Check the frozen list in `storage-layout.md` §3 against
   `docs/rework/prompts/WP-B.5-registry-and-entity.md`: the two must agree character for
   character, because C.2 builds its migration test from both.
4. Confirm every `[I]` in the spec files resolves to an id in `LIVE-CHECKS.md`
   (`grep -oh "LC-R\.5a-[0-9]*" docs/spec/entities | sort -u` ⊆ the entries there).
5. Confirm no real serial, MAC, IP, house name or NFC payload appears anywhere
   (`uv run prek run --all-files` runs gitleaks; the identity strings are placeholders).
