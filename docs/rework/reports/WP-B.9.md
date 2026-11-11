# WP-B.9 report: the climate platform

Branch `wp/B.9-climate` off integration `main@9c27a9d` (B.6 light, B.8 cover,
B.14 switch merged), library pinned by layout to `aioloxone main@4c2478b`
(`scripts/check-aioloxone-ref.sh`: OK). Prerequisites present on `main`: B.5
(registry, generic entity, `climate.py` stub, `PARALLEL_UPDATES`, B.3 harness)
and A.11 (`aioloxone.controls.climate` with `capability_modes`,
`set_temperature_plan`, `override_command`, `OVERRIDE_UNTIL_OPEN`,
`active_state_from_raw`, `schedule_preset_commands`, `parse_override_entries`).
Nothing pushed or merged; no contact with any Miniserver or Home Assistant.
Clean room: built from `docs/spec/entities/climate.md`, `foundation.md`, the
library's `docs/spec/controls/climate.md` and code on `main`, `LIVE-CHECKS.md`,
the Structure File v17 text and the HA 2026.11 climate source; no legacy code
was opened.

## 1. What changed

| File | Change |
|---|---|
| `custom_components/loxone_miniserver/climate.py` | `SCHEMAS` (3 rows), `LoxoneRoomControllerV2`, `LoxoneRoomController`, `LoxoneAcControl` on a shared `LoxoneClimate` base; `PARALLEL_UPDATES = 1`; named helpers for every [I] rule |
| `strings/en/climate.json`, `icons/climate.json` (+ generated `strings.json`, `translations/en.json`, `icons.json`) | preset states `schedule`/`custom` (+ icons); exceptions `temperature_out_of_range`, `mode_not_supported`, `custom_preset_read_only`, `economy_offset_unverified`, `building_protection_target_unverified`, `legacy_room_controller_unverified`, `legacy_target_index_unknown` |
| `tests/platforms/test_climate.py`, `tests/platforms/snapshots/test_climate.ambr`, `tests/fixtures/controls/B.9.json` | 72 tests on real `hass` + fake Miniserver, 12 snapshots, synthetic overlay (uuids `…e9xx`) |
| `tests/parity/pending/climate.txt` | deleted (both climate records delivered) |
| `tests/registry/test_registry.py`, `tests/registry/dummy.py` | **shared, additive**: `climate.SCHEMAS` in its alphabetical place in the ordered sum; the dummy registry blanks `climate.SCHEMAS` like `cover` |
| `docs/decisions/B.9-irc-override-until.md` | the override-end ADR (O6) |
| `CHANGELOG.md`, `docs/integration.md` | climate entry under `## Unreleased`; climate row of "Supported functionality" |
| `LIVE-CHECKS.md` | "Where (WP-B.9)" lines on F#4, F#32, LC-R.5a-15, LC-R.5a-18, LC-I.G11-1, LC-I.G11-2; v17 note on F#26. No new ids |
| `docs/provenance/proposed-patches/B.9-aioloxone-automatic-modes-read-auto.patch` (+ README row) | **unapplied library patch**, see §6 F1 |

Commits (`git log --oneline main..`, before this report):

```
e64efeb docs(climate): changelog, user docs, the override-end decision and live-check notes
22f9009 test(climate): every climate family on the fake Miniserver, plus the snapshot
bc633b0 feat(climate): room controllers V2 and legacy, and the AC unit
```

No AI attribution trailers, no `Signed-off-by`.

## 2. Parity

Both climate records of `tests/snapshots/entity_names.json` are delivered and
pass `tests/parity/test_parity.py` field by field: `…a401`
(`IRoomControllerV2`, `climate.living_room_office_climate`) and `…b901`
(`IRoomController`, `climate.living_room_old_room_climate`), unique id =
`uuidAction`, `original_name` None, device model = control type. The parity
house's controllers carry `details: {}`; they get the safe superset of modes.
An `IRCV2Daytimer` sub-control builds no entity (asserted in
`test_one_climate_per_controller_on_its_own_device`).

**Not added:** the `ACControl` identity row the parity README lists as
"pending for addition, B.9". It hinges on the open type string
(`LC-R.5a-18`), and adding it means editing the shared generator, parity house
and `entity_names.json` while B.11/F1 are in review. The AC entity ships (unique
id `uuidAction`, the frozen §3 shape); the owner decides whether the row lands
now with `AcControl` or after `LC-R.5a-18`.

## 3. Verification (all in the worktree, library at `main@4c2478b`)

| Command | Result |
|---|---|
| `uv sync --frozen` | ok, `uv.lock` untouched |
| `uv run --frozen pytest -q` | **571 passed, 11 skipped**, 82 snapshots; total coverage 99 %; `climate.py` 97 % |
| `uv run --frozen ruff check .` / `ruff format --check .` | pass / 96 files formatted |
| `uv run --frozen mypy` | no issues, 97 files |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/check_coverage.py` | passed for 44 modules (per-module gate still gated off until B.30) |
| `uv run --frozen prek run --all-files` | exit 0 |
| floor venv: `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` (HA 2026.11.0) | ref OK; **571 passed, 11 skipped** |
| HA 2026.9 venv | skipped: below floor (2026.11.0) |
| library, with the proposed patch applied in my detached worktree, then reverted | `tests/controls/test_climate.py` 114 passed, ruff clean; `git apply --check` of the committed (whitespace-trimmed) patch passes |

## 4. Non-vacuity

Each defect re-introduced in `climate.py` with
`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` (fails with, passes
without):

| Defect | Failing test |
|---|---|
| wrong argument order of the temperature plan (`low`/`high` swapped) | `test_set_temperature_sends_what_the_library_plans` |
| wrong argument order of the legacy temperature command (`settemp/{t}/{index}`) | `test_the_legacy_write_table_round_trips_once_f4_passes` |
| `"F" in fmt` unit test restored | `test_a_fahrenheit_miniserver_reports_in_its_own_unit` |
| optimistic target (store the requested target after sending) | `test_the_target_changes_only_on_read_back` |
| automatic heat-only reads `heat` (the library's current table) | `test_the_operating_mode_reads_through_the_one_table` |
| `heat` writes automatic 1 instead of manual 4 | `test_hvac_mode_writes_the_one_table` (`heat-LC-I.G11-2`) |
| preset override carries an `{until}` | `test_presets_are_the_timer_modes_schedule_and_a_read_only_custom` |
| economy offsets no longer refused | `test_economy_offsets_are_refused_while_lc_i_g11_1_is_open` |
| fan feature without a published list | `test_ac_modes_fan_and_swing_come_from_the_published_lists` |
| unknown operating mode guessed as off | `test_an_unknown_operating_mode_keeps_the_last_mode_and_warns_once` |
| legacy writes open while F#4 is open | `test_the_legacy_controller_is_read_only_while_f4_is_open` |

## 5. Evidence

Confirmed in *Structure File* v17 (`StructureFile-v17.txt`):

- IRCv2 details p. 72–73: `format`, `timerModes` (`{name, id}`, manual id 3
  exists but is not listed), `possibleCapabilities` bits 1 heat / 2 cool (1-based
  list), `SingleComfortTemperature` (15.1+), `linkedAcControls` (15.1+).
- States p. 73–77: `activeMode` 0 economy … 4 off; `operatingMode` −1 … 5 with
  the meanings §1.1 uses; `overrideEntries` (`end` 0 = active) and **reasons
  0–20 all documented in v17 p. 74** (F#26 was written against v16's 0–8);
  `prepareState` −1/0/1; `tempActual`, `tempTarget`, `comfortTemperature`,
  `comfortTemperatureCool` (12.1+), `absentMinOffset`/`absentMaxOffset`
  ("offset of the economy mode"), `frostProtectTemperature`,
  `heatProtectTemperature`, `openWindow`, `currentMode` ("values identical to
  operatingMode"), `fan`/`ventMode` (16.2+).
- Commands p. 77–78: `override/{modeId}/[{until}]/[{temp}]` (`until` seconds
  since 2009), `stopOverride`, `setComfortTemperature(Cool)`,
  `setAbsentMin/MaxTemperature/{offset}`, `setManualTemperature`,
  `setOperatingMode`, `setComfortModeTemp`, `setFan`/`setAirDir` (16.2+, not
  built per `climate.md`), `increase/decreasetemperature` (not built). The
  Eco+ writers are **absent** from v17 (→ `LC-A.11-7`).
- `ACControl` p. 150–153: `status`, `mode` "Active mode (1-5)" unnamed,
  `fan` (1-6), `ventMode` (1-7), `operatingmodes`/`fanspeeds`/`airflows`
  "Json-array with configured … names", `minTemp`/`maxTemp` (15.3+),
  `on`/`off`/`setTarget`/`setMode`/`setFan`/`setAirDir`.

Stays [I], each behind one named helper/constant: heat/cool write codes
(`IRC_HVAC_TO_MODE`, `LC-I.G11-2`); economy offset sign
(`economy_targets`, `LC-I.G11-1`); schedule preset branches (`is_overridden`
→ library `schedule_preset_commands`, F#32 / `LC-A.11-5`); fallback span
(`FALLBACK_SPAN`, `LC-R.5a-15`); AC type string and mode/list meanings
(`AcControl.loxone_type`, `ac_hvac_modes`, `LC-R.5a-18` / `LC-A.11-2`);
legacy command forms (`LEGACY_ROOM_CONTROLLER_VERIFIED`, F#4 / `LC-A.11-4`);
override `{until}` fill (library `OVERRIDE_UNTIL_OPEN`, `LC-A.11-1`).
F#27 (casing) is confirmed and needs nothing. **No new live-check ids.**

## 6. Decisions, deviations and findings

**F1 — the library's mode tables contradict `climate.md` (library patch
proposed).** `climate.md` §1.1 says the IRCv2 read "is exactly the library's
`OperatingMode.climate_mode`" and that it maps all three automatic codes to
`auto`; on `main@4c2478b` it maps 1 → HEAT and 2 → COOL, and
`IRoomController.MODE_TO_CLIMATE` maps legacy 1/2 the same way (pinned by the
library's tests). With the library tables, `auto` written with
`climate_auto_mode` = 1 or 2 would read back as heat/cool, breaking §6's
read/write symmetry; `LC-I.G11-2` also calls the read path "settled" on that
premise. The integration therefore carries the spec's two read tables
(`IRC_MODE_TO_HVAC`, `LEGACY_MODE_TO_HVAC`) as presentation onto HVACMode, and
`docs/provenance/proposed-patches/B.9-aioloxone-automatic-modes-read-auto.patch`
aligns the library (two table rows each, tests updated). After it lands the
integration may read `climate_mode` directly. Owner question: apply the
library patch, or amend `climate.md` §1.1 to say the read table is the
integration's?

**F2 — the prompt contradicts itself on IRCv2 fan/swing.** Goal 3 says
`setFan`/`setAirDir` on IRCv2 are not built (not in `climate.md`); the test
list says "fan/swing only appear on an IRCv2 with linked AC controls". I
followed the goal and the spec: no fan/swing on any room controller, asserted
on "Bath Climate", which has `linkedAcControls`; the linked AC unit carries
them.

**F3 — `capability_modes` returns no modes for an unreadable mask**, while
`climate.md` §1.1 wants the safe superset; `irc_hvac_modes` applies the
superset when the library returns none (minus `heat_cool` on single comfort).
Not a library bug (the library's spec chose "no plausible default"); noted for
consistency.

**F4 — AC list shape.** The library's `parse_named_modes` accepts only
`{id, name}` records; a plain-name list yields nothing, so such a unit gets no
fan/swing (and the documented 1-5 mode range). If `LC-R.5a-18` finds plain
names, the "ids from position" rule belongs in the library first.

**Decisions within the spec's room:**

- Heat/cool **writes ship** (spec table rows, [I] behind `IRC_HVAC_TO_MODE`,
  test ids carry `LC-I.G11-2`): `climate.md` does not ask for a read-only V2,
  unlike §2 for the legacy controller. `LC-I.G11-2` is marked blocking, so it
  gates the **release**; if you want a code gate like the cover's
  `GATE_POSITION_VERIFIED`, it is one flag on that table.
- The **legacy controller ships read-only** (§2, F#4 open): mode list shown,
  `TARGET_TEMPERATURE` kept so the target is visible, no `TURN_ON`/`TURN_OFF`,
  every write refused with `legacy_room_controller_unverified`; the full write
  table is implemented behind `LEGACY_ROOM_CONTROLLER_VERIFIED`.
- **Building protection is read-only** also for a single-number request while
  that window is active: the plan would fall through to `setComfortModeTemp`,
  which changes a different target than the one shown.
- `native_target_temperature` is `tempTarget` [D]; the range pair is the active
  window's (§1.3) and is offered only when `heat_cool` is.
- `hvac_action` precedence: open window → idle; prepare 1 → preheating, −1 →
  cooling; `currentMode` off → off; otherwise idle; unknown until reported.
- A timer mode the installer named `schedule` or `custom` is dropped from the
  list so the platform's own keys stay unambiguous.
- Attributes (`climate.md` §4): raw `operating_mode`/`active_mode` (V2),
  `operating_mode`/`service_mode` (legacy), `operating_mode` +
  `operating_mode_name` (AC). Override entries are read only to decide
  "overridden"; their personal `source` text is never exposed.
- `temperature_out_of_range` is the entity's own check behind Home Assistant's
  (for direct callers of the entity methods); fan/swing names are the
  installer's and get no translation keys, so the prompt's "fan/swing
  translation keys" deliverable has nothing to translate.

**Legacy behaviour changed for existing users:** overrides end on their own
(no duration option); `auto` honours `climate_auto_mode` (replaces
`hvac_auto_mode`, not re-interpreted); automatic heat-only/cool-only read
`auto`; the entity has no "`<room>` Climate" name of its own; temperatures are
reported in °F where the Miniserver is °F; the legacy `IRoomController` no
longer writes until F#4.

## 7. Owner and volunteer live checks (no room controller in the house)

Nothing in the owner's house can run these; each needs a volunteer with the
named block, read-only first:

1. **LC-I.G11-2** (blocking): from HA select `heat`, `cool`, `auto` on an
   `IRoomControllerV2`; compare `operatingMode` with the app's own selection.
2. **LC-I.G11-1**: read `comfortTemperature`, `absentMinOffset`,
   `absentMaxOffset` and the reported target during an economy slot.
3. **F#32 / LC-A.11-5**: "Schedule" during an app-started override, and while
   automatic heat-only (watch `operatingMode`).
4. **LC-A.11-1**: a temperature on a packed custom active mode
   (`override/{packed}/-1/{t}`) — accepted, and does it end?
5. **LC-A.11-7**: whether `setecoplusmin/maxtemperature` exist (read-back).
6. **F#26 / LC-A.11-3**: reason codes vs the app's wording (v17 now documents 0–20).
7. **F#4 / LC-A.11-4**: a legacy `IRoomController`: `service/1`, `service/0`
   + `mode/3`, `settemp/{ix}/{t}` — pass flips `LEGACY_ROOM_CONTROLLER_VERIFIED`.
8. **LC-R.5a-18 / LC-A.11-2**: an AC unit's real type string, mode ids 1–5 and
   list shapes.
9. **LC-R.5a-15**: set 5 °C and 40 °C; accepted, clamped or refused?

## 8. Notes for dependent packages

- **B.11** (IRC sub-sensors): the climate entity reads `overrideReason` and
  `overrideEntries` only for "overridden"; the reason sensor stays yours.
  v17 p. 74 documents codes 0–20 (F#26).
- **B.14**: the comfort-override switch and this entity both subscribe to
  `overrideEntries`; no conflict.
- **B.18**: comfort/eco config numbers must respect the same offset sign
  (`climate.economy_targets`, `LC-I.G11-1`).
- **B.28**: if an override duration is ever wanted, it is an action
  parameter (ADR `B.9-irc-override-until.md`).
- **Registry test**: when B.11/F1 land, the ordered sum is
  `climate + cover + light + sensor? + switch` in module order; my edit only
  inserted `climate.SCHEMAS` first.

Teardown after merge:
`git -C ~/github/ha-loxone-miniserver worktree remove ~/github/wt/B.9/ha-loxone-miniserver && git -C ~/github/aioloxone worktree remove ~/github/wt/B.9/aioloxone && rmdir ~/github/wt/B.9`.

## 9. Review round (2026-11-11, review verdict CHANGES)

Merged `main@5664910` (F1, B.11, B.10), with the library worktree moved to
`aioloxone main@b5c8bbb`; conflicts resolved as the review sketched
(`dummy.py` blanks `climate` next to `cover`/`sensor`/`fan`; the registry test
sums `climate + cover + fan + light + sensor + switch` with the matched set
unchanged; B.9's climate row replaces the TODO; CHANGELOG and LIVE-CHECKS keep
both sides; generated JSON rebuilt).

| Item | Change |
|---|---|
| C1 partial write | `LoxoneRoomControllerV2.async_set_temperature` range-checks, resolves the mode code, plans and runs `_refuse_unverified` before the first send; tests `test_a_refused_target_with_a_mode_sends_nothing[economy / building-protection-pair / building-protection-one-number]` |
| C2 stale mode | the plan uses the operating mode written in the same call (`_target_state(operating_mode)`); from auto, `hvac_mode=heat, temperature=20` sends `setOperatingMode/4` + `setManualTemperature/20` (`test_a_target_with_a_mode_is_planned_against_the_mode_written`) |
| C3 gate | `IRC_HEAT_COOL_WRITES_VERIFIED = False`: heat/cool offered and read, writes refused with `heat_cool_write_unverified` naming LC-I.G11-2 (also via `set_temperature(hvac_mode=…)`); the `[heat/cool-LC-I.G11-2]` table tests flip the flag |
| C4 | fixture rows Loft (single comfort, no mask), Porch (mask 4), Studio (inline runtime mask), Garage AC (fan list only), Cabin AC (unparsable mode list); tests for range on a non-range controller, unknown preset, AC `heat_cool`, `hvac_mode`+target on legacy and AC; dead `mode is None` branch removed |
| S2 / S4 | `climate.md` §1.1 no longer cites a nonexistent docstring and records the ruling; §2 states the legacy 3/4 vs V2 1/2 asymmetry for F#4 |
| S3 | `irc_hvac_modes` falls back to an inline runtime `capabilities` mask, the library's own source order |
| S5, F4 addendum | LC-R.5a-18 notes the exact-match `ACControl`/`AcControl` risk; an unparsable published `operatingmodes` list now offers 1-5 **without** `dry`/`fan_only` (fixed, not only documented: offering an optional mode a unit lacks sends a mode it cannot run, while auto/heat/cool keep it usable) |
| Transitional tables | `IRC_MODE_TO_HVAC` / `LEGACY_MODE_TO_HVAC` marked transitional; per the owner's ruling (automatic reads `auto`, library change on aioloxone `wp/climate-auto-modes`) they go once that is on `main` and `climate_mode` is read. Proposed patch unchanged. |
| Found while fixing | an AC `minTemp`/`maxTemp` pair that is no span (0/0 before a firmware fills it) made the range 0..0 and refused every target (the old snapshot showed it); such a pair now reads as not reported |

Mutations (each with `prove_nonvacuous.sh` against `tests/platforms/test_climate.py`, all killed):
reviewer survivors M3 (superset keeps `heat_cool` on single comfort), M4 (`TURN_ON`
unconditional), M5 (fan/swing lists swapped), M10 (range without capability);
plus C1 (mode sent before the refusal), C2 (plan against the reported mode),
C3 (heat/cool ungated), S3 (no runtime mask), F4 (unreadable list offers all),
AC zero span used.

Verification of this round: `uv run --frozen pytest -q` 733 passed, 11 skipped,
202 snapshots (`climate.py` 99 %, total 99 %); ruff, ruff format, mypy (103
files), `build_strings --check`, `gen_entity_names --check`, `check_coverage`
(46 modules) and `prek run --all-files` all pass. Library `main` moved from
`b5c8bbb` to `a7e5605` during the run (anonymiser/record checklist only, no
climate change); the library worktree now sits at `a7e5605`, the ref check
passes, and the floor venv (`pytest-ha202611`, HA 2026.11.0) gives 733 passed,
11 skipped.
