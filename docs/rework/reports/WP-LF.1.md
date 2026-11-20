# WP-LF.1 — follow-ups from the live checks of 2026-11-20

Branch `wp/LF.1-live-check-followups` (integration) off `main` 818f8fc, library
worktree detached at `a6c021f2a6afff9303f864f77782b7f6ca0bf959` (library
`main`); `scripts/check-aioloxone-ref.sh --path ../aioloxone` passed before the
first edit and again after the last one (below). Home Assistant `2026.11.0`
(from `uv.lock`), `aioloxone 0.0.1` (editable `../aioloxone`).

All observed facts below are [O], dated 2026-11-20, owner's house,
coordinator-run, integration at main 818f8fc. No name, address, serial, IP or
room name is recorded anywhere in this package.

## Commits

| Commit | Subject |
|---|---|
| `4aec89d` | `docs(live-checks): record the 2026-11-20 results from the owner's house` |
| `e630bad` | `feat(light): open controller brightness now that LC-I.F8-1 passed` |
| (this file) | `docs(rework): report the WP-LF.1 live-check follow-ups` |

## 1. Ventilation `has*` details and `-99` — no code change (spec owner questions)

The card's code item was conditional: "quote what they say about the `has*`
details — if the spec does not name them, quote the Structure File rows the
library documents and file a spec owner question instead of inventing". The
spec does not name them.

* `docs/spec/entities/sensor.md` §2.8 gives exactly one conditional for the
  ventilation rows: "Which of these states a Gen-2 block actually pushes (in
  particular `presence`, `airQualityIndoor` on a non-CO₂ project, and the
  limits) is [I] → `LC-I.F9-5`. A state that is not in the control's `states`
  map creates no entity, so the failure mode is a missing card, never an
  orphan."
* `docs/spec/entities/binary_sensor.md` §1 (table): "`Ventilation` | one
  binary sensor (`presence`), only when the block reports the state"; §2:
  "`Ventilation` → `presence`, a digital "the presence input of the
  ventilation block is active" [D] p. 96". "Reports the state" is the
  `states`-map rule, not a detail rule.
* `docs/decisions/B.10-ventilation-model.md` mentions the presence input only
  as "the presence input is WP-B.13's `binary_sensor`" (§6) — no `has*`.
* `grep -n "has[A-Z]" docs/spec/entities/*.md docs/decisions/B.10-ventilation-model.md`
  → no matches: no spec row anywhere is tied to a `has*` detail.

The library documents the details without any consumer rule
(aioloxone `docs/spec/controls/ventilation.md`, §States, Details paragraph):
"Details: `hasPresence`, `hasAbsenceMin/Max`, `hasPresenceMin/Max`,
`hasHumidityMax`, `hasIndorHumidity` — accept the documented misspelling **and**
a corrected spelling if one appears; `type` (0 generic, 1 leaf); `modes`;
`timerProfiles` … [D §Ventilation 5906-5990]". The library parses seven of
them into `VentilationDetails` (`has_presence`, `has_absence_min/max`,
`has_presence_min/max`, `has_humidity_max`, `has_indoor_humidity` —
`climate.py`, `VentilationDetails`); `hasAirQuality` and `hasHeatExchanger` are
in neither the documented line nor the parsed model.

The observation (recorded in `LC-I.F9-5`'s Result, commit `4aec89d`): the
owner's `Ventilation` block (`details.type` `Generic`) carries and streams
`presence`, `humidityIndoor`, `airQualityIndoor` and `temperatureIndoor`
despite `hasPresence`, `hasIndoorHumidity` and `hasAirQuality` all `false`
(also `hasHumidityMax`, `hasAbsenceMin/Max`, `hasPresenceMin/Max`,
`hasHeatExchanger` false). The integration therefore builds the enabled rows
the spec's table lists: the presence binary sensor is always off, indoor
humidity reads 0 %, air quality reads 0 ppm, indoor temperature shows `-99`
(outdoor streams 0).

Because no spec row and no library rule ties a reading to a `has*` flag,
gating would be an invented rule (hard rule 6: inferred hardware semantics may
not be coded without a settled check). **No code changed for this item and no
fixture/tests were added** — there is no behaviour to pin yet. The two owner
questions are §"Owner questions" below.

The same grep for `-99` as a sentinel (`grep -rn "\-99" docs/spec/entities/`
and the library's `climate.py` + `docs/spec/`) shows no document or code calls
`-99` a no-reading value; the library's `_decode_temperature` says "0 is a
reading, not absence" and passes `-99` through as a number. So the integration
correctly shows it today; whether it should is the owner question.

## 2. Light controller `BRIGHTNESS` opened (`LC-I.F8-1` passed)

`LC-I.F8-1. light: controller BRIGHTNESS — does a {pos} write at masterValue
dim the whole controller` — **PASS** 2026-11-20 (owner's house,
coordinator-run): `{pos}` at the master address (`<uuidAction>/masterValue/40`,
then `/90`) moved every lit circuit of one light controller (dimmer
80→40→90, colour pickers' brightness 100→50→100), dark circuits stayed 0, and
`activeMoods` became `[]` (manual mode) while circuits stayed lit.

* `light.CONTROLLER_BRIGHTNESS_VERIFIED` is now `True`
  (`custom_components/loxone_miniserver/light.py`); the flag's comment records
  the check and says reverting is an owner decision. That opens
  `ColorMode.BRIGHTNESS` on every `LightControllerV2` whose `masterValue`
  names a `Dimmer`: brightness reads the master's `position` over its own
  span, and a brightness write goes through `_master_command` — the Dimmer
  `{pos}` at the master's own address (`light.md` §1.1). A masterless
  controller keeps `ONOFF` (the tests' HALL still pins it).
* `tests/platforms/test_light.py::test_controller_brightness_waits_for_lc_i_f8_1`
  (it pinned the flag off: `ONOFF`, brightness request fell through to
  `changeTo/777`) is now
  `tests/platforms/test_light.py::test_controller_brightness_ships_after_lc_i_f8_1`:
  it asserts the flag itself (`assert light.CONTROLLER_BRIGHTNESS_VERIFIED`),
  `supported_color_modes == [ColorMode.BRIGHTNESS]` and the write
  `{STUDY_MASTER}/50` for `brightness=128`.
  `::test_controller_brightness_once_lc_i_f8_1_passes` became
  `::test_controller_brightness_reads_master_position_and_writes_it` and lost
  its `monkeypatch` — the flag is on by decision now. **This is the decision
  the check was waiting for, not a loosening:** both tests got *stricter*
  (the master write is now required, and the flag value itself is pinned).
* Four `.ambr` snapshot entries changed, reviewed line by line: exactly the
  two master-bearing controllers (kitchen, study) gained
  `ColorMode.BRIGHTNESS` (plus the `brightness` attribute read); the
  masterless controller and every non-controller light are unchanged.
  `tests/snapshots/entity_names.json` was not touched — no identity changed.
* Docs: `docs/spec/entities/light.md` §1 table, §1.1 (`[I]` → `[O]`, result
  quoted) and §8 row settled; `CHANGELOG.md` `## Unreleased` and
  `docs/integration.md` (light row) now describe a master-bearing controller
  as a brightness light.

### Proof (foreground, final code state)

`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` with
`/tmp/lf1_defect.patch` (production change: `CONTROLLER_BRIGHTNESS_VERIFIED =
True` → `False`):

```
Non-vacuous: tests/platforms/test_light.py::test_controller_brightness_ships_after_lc_i_f8_1 fails with lf1_defect.patch applied (1 failed, 5 warnings in 0.27s), passes without it (1 passed, 5 warnings in 0.22s).
Non-vacuous: tests/platforms/test_light.py::test_controller_brightness_reads_master_position_and_writes_it fails with lf1_defect.patch applied (1 failed, 5 warnings in 5.41s), passes without it (1 passed, 5 warnings in 0.39s).
```

The real failing line with the defect re-introduced:

```
>       assert light.CONTROLLER_BRIGHTNESS_VERIFIED  # pinned: the check passed; reverting is an owner decision
E       assert False
E        +  where False = light.CONTROLLER_BRIGHTNESS_VERIFIED
```

## 3. LIVE-CHECKS.md results (commit `4aec89d`)

Each entry got its `**Result:**` line with date 2026-11-20 and "owner's
house, coordinator-run", verdicts exactly as observed:

| Entry | Verdict recorded |
|---|---|
| `LC-I.F8-1` (controller `BRIGHTNESS`) | PASS — every lit circuit followed; flag opened (this report §2) |
| `LC-I.F8-2` (`activeMoods` ordering) | PASS — activation order (`[1, 777]` vs `[777, 1]`); `activeMoodsNum` `-1` while mixed; the order sentence is in `light.md` §6 (spec is not on the owner-only list, so the card's fallback "spec owner request" did not apply) |
| `F#29` (off moods, manual mode, plain turn-on) | partly open — off is 778; `changeTo/777` reports 777, `changeTo/0` reports 778; (a) manual mode confirmed; (b) open on one controller (its only switch circuit stayed off under 777, likely that mood's configuration) |
| `LC-R.5a-3` (ventilation durable stop) | partly open — `setTimer/300/0/<mode>/-1` → `speed` 0, `activeTimerProfile` −1, `ventReason` 7, `overwriteUntil` now+300 in Unix seconds; baseline restored after the interval; `setTimer/0` back to automatic (−2, 0), unit keeps running; physical stop not observed, step 7 not run → `TURN_ON`/`TURN_OFF` stay closed |
| `LC-R.5a-6` / `F#22` (`LightsceneRGB`) | partly open — `on` → `activeScene` 1 (first scene is 1, not 0), `color` `hsv(0,0,100)` while channels read 10 each; `off` → 0 and channels 0; `-1` before any switch since connect; `red/50` a no-op; `sceneList` `{}` on both blocks |
| `LC-B.25-2` (structure cache marker) | PASS for the restart step (loaded, no saved line); steps (2)–(3) not run |
| `LC-I.B5-1` (`restrictions` bits) | PASS — 84 controls carry `restrictions`, all `0` |
| `LC-B.12-1` / `F#19` (meters) | `LC-B.12-1` PASS (7 `legacy` meters, `actual`/`total`, formats `%.3fkW` / `%.1fkWh`, none without); `F#19` open — observation added, the four non-meter types still need a volunteer capture |
| `LC-I.F9-5` (ventilation states a Gen-2 block pushes) | partly open — states carried and streamed, details say absent; `has*` gating not specced → owner questions (this report §1) |
| `LC-B.23-1` (weather) | open — `weatherServer` section present, no weather table arrived after connect; owner likely has no weather subscription (unconfirmed); the entity questions need an install with a weather service |

`docs/decisions/B.6-lcv2-effects.md` says "display order of mixed moods stays
open under `LC-I.F8-2`" — a dated decision record, left as written; the live
register (`LIVE-CHECKS.md`) and `light.md` §6 carry the settled fact.

## Owner questions

1. **`has*` gating (spec owner).** Should a ventilation `has*` detail `false`
   suppress the reading it names — `presence` (binary_sensor), `hasIndoorHumidity`
   (→ `humidityIndoor`), `hasAirQuality` (→ `airQualityIndoor`),
   `hasHumidityMax`, `hasPresenceMin/Max`, `hasAbsenceMin/Max` — even when the
   block still carries and streams those states? [O 2026-11-20: on a block with
   all these flags `false` the presence card is always off, humidity reads 0 %,
   air quality 0 ppm.] If yes: `sensor.md` §2.8 and `binary_sensor.md` §1/§2
   must name the rule; the code change is predicates on the `_reading` rows
   and the presence row. Note `hasAirQuality` (and `hasHeatExchanger`) are in
   neither the library's documented Details line nor `VentilationDetails`, so
   gating the air-quality row first needs a library addition — proposed patch
   (NOT applied; the library was read-only here):

   ```diff
   --- a/src/aioloxone/controls/climate.py
   +++ b/src/aioloxone/controls/climate.py
   @@ class VentilationDetails:
        has_indoor_humidity: bool = False
   +    has_air_quality: bool = False
        type: int | None = None
   @@ def typed_details(self) -> VentilationDetails:
            has_indoor_humidity=_details_flag(details, "hasIndorHumidity", "hasIndoorHumidity"),
   +        has_air_quality=_details_flag(details, "hasAirQuality"),
   ```

2. **`-99` on ventilation temperatures.** Is `-99` a "no reading" sentinel
   (`temperatureIndoor` streams it while `has*` says the feature is absent;
   outdoor streams `0`)? It is documented nowhere [D absence]; until settled,
   the integration keeps showing it verbatim — no rule invented.

3. **`activeScene` `-1` on `LightsceneRGB`.** Observed: `-1` before any switch
   since connect. `light.md` §5 says scene `0` is off and "any other number
   on", so `lightscene_is_on` currently reads `-1` as on — a spurious on at
   startup. Should `-1` mean "nothing chosen yet" → state unknown (spec row +
   one helper + test)? Filed, no code changed.

## Verification (final tree, after the last commit; every uv command `--frozen`)

Run one at a time in the foreground on the final tree (report file present,
working tree otherwise clean); the last line of each, verbatim:

| Command | Last line(s) printed |
|---|---|
| `uv run --frozen pytest -q` | `452 snapshots passed.` / `1606 passed, 10 skipped, 7 warnings in 263.28s (0:04:23)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `150 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 151 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 52 modules.` |
| `uv run --frozen prek run --all-files` | every hook `Passed` (last hook line: `pytest (fast subset, no network).............................................................Passed`) |
| floor row | `OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/LF.1/aioloxone at a6c021f2a6afff9303f864f77782b7f6ca0bf959 == /Users/alexandergeeraerts/github/aioloxone@main` / `452 snapshots passed.` / `1606 passed, 10 skipped, 8 warnings in 266.81s (0:04:26)` |

The floor row is
`scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q`.

Notes:

* Two transient failures during the run came from other WP worktrees running
  full suites on this machine at the same time, not from this tree: one
  pre-commit fast-subset failure of
  `tests/value_links/test_link.py::test_a_burst_goes_out_as_its_newest_value_once_the_interval_is_spent`
  (passes standalone: `1 passed, 5 warnings in 0.48s`) and one
  `SIGKILL` of a full `pytest -q` (memory pressure). The green full-suite
  runs above are from the final tree with no concurrent suites.
* Clean-room: the legacy integration's code was never opened; nothing here
  reads `tests/snapshots/entity_names.json` differently — it was not touched.
* No library file was edited; the `VentilationDetails` patch above is a
  proposal only, blocked on owner question 1.
