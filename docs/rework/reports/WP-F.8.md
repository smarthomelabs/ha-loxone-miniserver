# WP-F.8 run report — Spec team: control platforms (light, scene, switch, button, select, number, text, cover, climate, fan, valve, lock)

Branch `wp/F.8-spec-platforms-control`, 17 commits on `57901fd` (the last one
is this report). Not merged; left for review
(`docs/rework/queue/REVIEW-template.md`). Spec-team package: nothing outside
`docs/spec/entities/` (the twelve owned files) + `LIVE-CHECKS.md` (own
section) + this report. No code touched.

**Run context.** Three runners worked this package. The first crashed mid-run
(provider 502) with an uncommitted diff over `button/light/number/scene/
select/switch`; the second re-verified that diff rule-by-rule against library
`main` (all library claims held: `activeMoods` → tuple of ints + README
value-rule 4; `red/green/blue` 0–255 [O]; ColorPickerV2 sub-control-only [D];
`alarm_ack_command` and `command_ack_filter_change` exist as frozen/builder
names; Pushbutton type table 511/71; TimedSwitch countdown −1/0/other; lamelle
jitter default 0.005 [I LC-A.10-1]), kept it with six corrections (one commit
per file), and wrote the remaining six files plus the LC sweep. The third
runner (cancelled near the end, this report finalized by the resuming runner)
verified every deliverable against the package prompt and the **WP-F.7
report's hand-offs**, and landed the alignment pass described in §8 — button
and scene ids rewritten to the strings WP-F.7 actually registered, and the
registered options cited by key in `climate.md`/`fan.md`.

## 1. Finding → file:section

| Finding | File:section | What the rule now says |
|---|---|---|
| E-41 | light.md §2 | One rule for an empty `activeMoods`: real value ("no mood active"), circuits have authority, master decides only before the first circuit level; [I] → `F#29` / `LC-A.9-1` |
| E-42 | light.md §2; scene.md §2, §4 | Mood ids decoded through the library (ints, numeric strings per value-rule 4); the **unique-id string** keeps the delivered spelling (`LC-R.5a-8`) |
| E-44 | light.md §6 | `addMood`/`removeMood`/editing out of scope; multi-mood effect: first listed non-off entry wins, unmatched ids ignored, off-only → no effect; ordering [I] → `LC-F.8-2` |
| E-45 | light.md §1.1, §8 | `BRIGHTNESS` only after `LC-F.8-1`; write = Dimmer `{pos}` at `masterValue`; ships `ONOFF` until then |
| E-48 | light.md intro, §1 | Standalone `ColorPickerV2` row dropped (sub-control-only [D]); `pickerType` values are not models; circuits ride the controller device (foundation §1.2) |
| E-50 | light.md §5; scene.md §1; select.md §1, §4 | Scene choice is a **select**; "scene entity for an RGB scene" is stale and must not be implemented; §-references corrected |
| E-58 | switch.md §2 (words + reason filter); button.md §4; light.md §5 | lowercase `on`/`off`; comfort switch on only for reason 3; no frozen button label (frozen *ids* `/up`,`/down` kept); RGB channels 0–255 |
| E-49 | scene.md §1, §2, §3 | Mood 0 kept (frozen `<uuid>-0`); 777/778 become scenes like any entry; scene list follows mood-list pushes live (Q2 default) with frozen id kept for a returning mood; `generate_scenes_delay` treated as dead per `storage-layout.md` §1 |
| E-19 (rows) | scene.md §1–§3 (511 row); button.md §1–§2 (ack/mute/confirm/ack-filter rows); select.md §1.1 (play-answer excluded) | Every queued entity has a row or an explicit exclusion |
| E-51 | switch.md §2 | On = countdown ≠ 0 (0 off, −1 permanently on); turn-on per `isStairwayLs`: `pulse` / `on` / refuse; [I] → `LC-F.8-3`; turn-off `off` always |
| E-52 | select.md §3; cover.md §6, §7 | Select follows the `mode` marker decoded off/auto (library helper names); `autoActive` is the run-flag attribute, never the select source |
| E-53 | select.md §3 | No optimistic option; `Shade` is an action, never the current option (`LC-R.5a-13` covers the push-behaviour question) |
| E-54 | select.md §3 | Lowercase translation keys, visible text translated; change recorded for the C.5 scanner |
| E-21 (select half) | select.md §5 | The complete shared set of foundation §8 applies; platform adds nothing |
| E-56 | number.md §1–§4 | `UpDownAnalog` **in** (details min/max/step, bare `{value}`); out-of-range is **rejected** by the entity, never clamped into a different command; type-string risk rides `LC-R.5a-9` |
| E-57 | text.md §1, §2, §5 | `max_length` [O] with `maxLength` alias; **one entity per TextInput** — text.md states it, sensor.md must link (F.9 hand-off) |
| E-59 | cover.md §3 | `moveToPosition/{p}`, whole percentages 0–100 (0 = closed) |
| E-60 | cover.md §3, §8 | Jitter banned (Q1 default); lamelle builder called with jitter `0`; `LC-A.10-1` decides |
| E-69 | cover.md §3, §7 | Gate position retagged [I] under the **one** id `LC-R.5a-5`; writes refused until it passes |
| E-70 | cover.md §5 | Animation 6 loses its `awning` class (documented range 0–5); unknown → no class |
| E-74 (cover) | cover.md §3, §6 | Formatting is the library's shortest-decimal rule (no three-decimal convention); `target_position` = raw 0…1 Loxone scale; F#34 described as open |
| E-61 | climate.md §1.3, §1.4 | `override/{packed}/{until or -1}/{temp}` via the library builder, never hand-assembled; preset override = `override/{modeId}` with **no** until slot (permanent until stopped/schedule) |
| E-62 | climate.md §1.2, §1.4 | Decode via library helpers; 14 is not a code; one preset list: timer modes + Schedule + read-only **Custom** that refuses selection |
| E-63 | climate.md §1.3 | Offset sign defined once (non-negative deviation, read = inverse of write); Eco+ writers [R] → `LC-A.11-7`, building-protection target read-only until it passes |
| E-64 | climate.md §1.5 | Action from `openWindow`/`prepareState`/`currentMode`; pre-cooling is not in HA's vocabulary and is not invented; demand/valve fallbacks (states the library does not model) removed |
| E-65 (climate) | climate.md §1.1, §1.4 | Auto-mode mapping is the registered entry option `climate_auto_mode` (`storage-layout.md` §1, default 0, B.9), replacing legacy `hvac_auto_mode`; override duration, where a request needs one, is the registered `climate_override_duration` (B.9's ADR may pin it as a constant — F.10 drops the row then); B.9 invents no other key |
| E-66 | climate.md §1.5 | One rule: `native_*` temperature properties + `temperature_unit` (no pre-conversion), and `TURN_ON`/`TURN_OFF` declared as aliases of the mode table, never a second state source |
| E-74 (climate) | climate.md intro, §1.3 | Daytimer sub-controls create no entity; fallback span speaks Fahrenheit too; AC type-string fix point is the library's registered name |
| E-67 | fan.md §1–§3 | Mode id read from `mode`; presets from `activeTimerProfile`: −2 automatic, −3 no preset, −1 no preset + override shown, index 0 a real profile |
| E-68 | fan.md §5, §6 | Decided: every ventilation reading is a **sensor** (rows owned by sensor.md — F.9); fan keeps only foundation §8 + domain properties; message state is `controlInfo` |
| (0 %) | fan.md §2, §4 | Range includes 0; a 0 % write is the timed override at speed 0 (real value, reverts like any override), interval = registered `fan_override_duration`; no `TURN_OFF` advertised until `LC-R.5a-3` |
| E-72 | valve.md §1–§3, §5 | One open command `select/{z+1}`, one id `LC-R.5a-17`; zones capped 0–7 (8 = all, never a valve); close during an all-zones run refused with an explanation; whole-system actions deferred (no bogus services-file pointer); the §11 reference replaced by foundation §1.3 + B.25; irrigation library-spec dependency stated |
| E-73 | lock.md §3 | Gate safety points at the cover attributes `prevent_open`/`prevent_close` (cover.md §6); no binary sensors promised |
| E-83 (button half) | button.md §1, §2 | Acknowledge button row (`<uuidAction>/quit`), `quit` never arms/disarms, panel state only from pushes |

F.10-owned findings are **lodged in the specs** so the B-prompt fixes can copy
them: E-43/E-46 (light.md — colour writes gated by `F#22`, ONOFF mode, all-on
mood on turn-on), E-47 (light.md §1 — `Rgb` → `COLOR_TEMP` + `HS`), E-55
(select.md §2/§7 — no "all off" fallback unless the block can select nothing;
numeric-id option order).

## 2. Ids for WP-F.7 / WP-F.10 (storage-layout.md §3 new-id table)

**Confirmed rows already registered by WP-F.7** (per F.7's E-19 arbitration,
F.8 confirms each):

| Suffix | Entity | File |
|---|---|---|
| `/quit` | alarm acknowledge button | button.md §1 |
| `/mute` | smoke-alarm mute button (distinct `uuidAction` keeps it apart from the frozen intercom-mute *switch*) | button.md §1 |
| `/ack-filter-change` | ventilation filter-change acknowledge button | button.md §1 |
| `/zone<id>` | irrigation zone valve (id 0–7) | valve.md §1 |

**Requested — not yet registered** (F.7's registration deliberately left these
to the package that wants them; register before the B run builds them):

| Suffix | Entity | File | Note |
|---|---|---|---|
| `/confirm` | smoke-alarm confirm button | button.md §1 | F.7: "if F.8 wants it, register the id first" — F.8 wants it (E-19/E-83 ask for mute **and** confirm) |
| `-scene` | type-511 pushbutton scene | scene.md §2 | E-19 arbitration punted 511 to the wanting package; differs from the frozen `<uuidAction>/scene` (separator is part of the string) |

The play-answer select is **excluded** (select.md §1.1), so it needs no id.
Nothing here drops a row F.7 registered.

**Further F.7 hand-offs:** (a) the HVAC auto-mode entry option — now cited by
key (`climate_auto_mode`) in climate.md §1.1; F.7 already registered key,
default and owner; (b) E-74's foundation points — the locked-control error
class (`ServiceValidationError` for service input, translated
`HomeAssistantError` otherwise) and the one device-name rule — belong to
foundation §5/§1.2, not to platform files; (c) the new-id table itself: the
platform files all say "§3 New ids" — if F.7 lands it elsewhere, re-point the
files.

**F.9 hand-offs:** sensor.md must drop the TextInput shadow sensor and link
text.md §1 (E-57 decided); sensor.md must gain the ventilation rows fan.md §5
lists (E-68 decided); alarm_control_panel.md should point its `quit`
capability at button.md (E-83); binary_sensor.md builds no gate-safety
sensors — lock.md now says so, keep it that way.

## 3. New LC ids

`LC-F.8-1`, `LC-F.8-2`, `LC-F.8-3` — full draft entries are committed in
`LIVE-CHECKS.md` under "WP-F.8 — control-platform spec sweep"; the spec files
reference them from the rules that need them (`light.md` §1.1 + §6 needs-
evidence table, `switch.md` §2 + needs-evidence table):

* **LC-F.8-1** (blocking): does `{pos}` at `masterValue` dim the whole
  controller — gates controller `BRIGHTNESS`; fail → drop the feature.
* **LC-F.8-2** (non-blocking): `activeMoods` ordering with several active
  moods — decides the effect dropdown's pick; fail → lowest matching id.
* **LC-F.8-3** (blocking): TimedSwitch turn-on verb per `isStairwayLs` and
  the refusal when the detail is missing.

`F#34`, `LC-R.5a-5`, `LC-R.5a-13`, `F#32`, `F#31`, `F#29`, `F#26` reused as
found; `LC-A.9-1`, `LC-A.10-1`, `LC-A.11-1`, `LC-A.11-6`, `LC-A.11-7` cited
as library-owned checks (never duplicated here).

## 4. Owner questions — defaults used

* **Q1 slat jitter**: banned; the library lamelle builder is called with
  jitter `0` (cover.md §3, §8); `LC-A.10-1` decides revisiting.
* **Q2 live add/remove of scenes**: yes (scene.md §1); a returning mood keeps
  its frozen id.
* **Q3 alarm acknowledge as a button**: yes (button.md §1, §2).

Defaults taken where the package left the decision to the spec (stated here
for the owner, each marked in its file): gate position writes **refused**
until `LC-R.5a-5` (cover.md §3/§4); fan offers **no TURN_OFF** until
`LC-R.5a-3` — "return to automatic" is the automatic preset (fan.md §4);
valve close during an all-zones run is **refused**, not `stop` (valve.md §2);
irrigation whole-system actions **deferred** out of 1.0 (valve.md §2, §3);
override durations default to the registered `climate_override_duration` /
`fan_override_duration` options with the F.7 ADR-constant escape left to
B.9/B.10.

## 5. WP prompts F.10 must align

* **B.6**: ONOFF-only controller until LC-F.8-1; mood ids decoded as ints for
  logic; multi-mood effect rule; no `addMood`/`removeMood`; circuits never a
  picker device; scene activation is the select, not a scene entity.
* **B.7**: keep mood 0 and all entries; live scene-list diff (add/remove/
  rename), no reload, no timer; type-511 scene row — **register `<uuidAction>-scene`**
  first (§2 above).
* **B.8**: `moveToPosition/{p}`; lamelle command called with jitter 0;
  "keep the legacy device class" (animation 6) deleted; gate position writes
  gated; library number formatting; `target_position` raw scale.
* **B.9**: library override builder (the `temperature*2560+112` form is
  dead); one preset list + read-only Custom; positive offsets; Eco+
  read-only; action mapping without the invented pre-cooling value;
  `native_*` + TURN_ON/TURN_OFF; daytimer sub-controls create nothing; read
  `climate_auto_mode` / `climate_override_duration` from the registered table
  (or pin the duration as a constant and tell F.10 to drop the row) — invent
  no keys.
* **B.10**: `mode`/`activeTimerProfile` per fan.md §1–§3; no TURN_OFF yet,
  0 % override semantics; interval from `fan_override_duration`; readings as
  sensors; `controlInfo`.
* **B.14**: verb per `isStairwayLs` incl. refusal; reason-3 filter; lowercase
  words.
* **B.15**: buttons on `/quit`, `/mute`, `/ack-filter-change` (registered);
  `/confirm` **blocked until registered** (§2 above); 511 routes to scene.
* **B.17**: drop the play-answer select; translated keys; no optimistic
  shade; `mode` as source.
* **B.18**: UpDownAnalog; "rejected", not "clamped".
* **B.19**: `max_length` (+ alias); one entity.
* **B.24**: `select/{z+1}` (delete the `select/{zone}` wording); zones 0–7;
  all-zones close refused; actions deferred; **blocked until aioloxone
  WP-F.12 lands the irrigation family spec and builders (E-71)**.
* **Storage-layout merge**: add `/confirm` and `-scene` to §3 when accepted;
  the E-19 keep-list otherwise stands as F.7 wrote it.

## 6. Library dependency

aioloxone WP-F.12 is not merged; every library name here is quoted from
library `main` (read via `git show main:<path>`; the specs at
`cdcfdce`/`44b9a80`). `controls/irrigation.md` does not exist there yet —
valve.md states the dependency in its header and B.24 must not start before
it lands.

## 7. Verification (final runner, on `c319ebb` + this report)

* `grep -n 'p/100\|precooling\|addMood\|autoState' docs/spec/entities/*.md`
  → nothing (exit 1).
* `uv run --no-sync python …/scripts/provenance/citations.py docs/spec
  --report-only` (script taken from `~/github/wt/aioloxone-main`, the library
  `main` checkout — the shared aioloxone checkout sits on a WIP branch
  without the script) → exit 0, 11 report-only term hits, byte-identical in
  count and location to the base (the pre-existing prose "fork"/`PyLoxone`
  uses; e.g. `lock.md`/`valve.md` show 2 hits on this branch and on `main`).
* `uv run --no-sync prek run --all-files` (cwd = worktree) → exit 0, every
  hook Passed (incl. the fast pytest subset).
* Commit hygiene: `git log 57901fd..HEAD --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'` → empty. `uv.lock` untouched;
  nothing pushed.

## 8. Deviations / notes

* **F.7 alignment pass (last two commits).** The predecessors wrote spec work
  on `57901fd`, before WP-F.7's registrations existed on their base; the
  final runner honoured F.7's report hand-offs: button ids `-quit`/`-mute`/
  `-ack_filter` → the registered `/quit`/`/mute`/`/ack-filter-change` (with
  `/confirm` marked pending), scene.md's device line rewritten to the
  `(loxone_miniserver, <uuidAction>)` namespace (it was the last
  `(loxone, <` hit F.7's verification was waiting on), `generate_scenes_delay`
  stated dead, and `climate.md`/`fan.md` citing `climate_auto_mode` /
  `climate_override_duration` / `fan_override_duration` by key instead of
  "an option" (the earlier "no override-duration option may be invented"
  contradicted the row F.7 had just registered; the ADR-constant escape from
  F.7's table replaces it). Note that inside this branch alone, `scene.md`
  now names a namespace its (pre-F.7) `foundation.md` does not yet carry —
  correct at merge time, when F.7's foundation lands.
* The package's verification names `~/github/aioloxone/scripts/provenance/
  citations.py` directly; the shared checkout is on a WIP branch without it,
  so it ran from the library's `main` worktree — same script, same arguments.
* The salvaged diff's button.md header cited the library's *line numbers* as
  Structure-File pages (`p. 1121–1122`, `p. 5283–5290`) — corrected to
  `Alarm p. 27–29`, `SmokeAlarm p. 120–122` per this repository's page
  convention; its §4 claim "the legacy never had a rocker button" contradicted
  the frozen `/up` `/down` ids — rewritten to freeze ids, not labels; the
  number.md parenthetical now cites README §Command construction faithfully
  (the Slider builder clamps; the entity layer is what rejects); the
  scene.md live-sync rule is labelled an owner decision instead of [I] (it is
  not a hardware claim); select.md no longer names the superseded stream
  spelling it rejects (it also kept the verification grep clean).
