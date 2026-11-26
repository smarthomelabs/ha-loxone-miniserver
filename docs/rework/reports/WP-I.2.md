# WP-I.2 — report: the ventilation air-quality sensors appear only when the block has one

| | |
|---|---|
| Package | WP-I.2 — gate `airQualityIndoor`/`airQualityMax` on the block's `hasAirQuality` detail; check what (if anything) `hasHeatExchanger` gates |
| Branch | `wp/I.2-ventilation-air-quality` (from main `70fa75d`), first commit `b891fcc` |
| Worktree | `~/github/wt/I.2/ha-loxone-miniserver`, library `~/github/wt/I.2/aioloxone` detached at main `5ae2b0c` (carries WP-L.4) |
| Written | `custom_components/loxone_miniserver/sensor.py`, `tests/platforms/test_ventilation_flags.py`, `LIVE-CHECKS.md`, `CHANGELOG.md`, `docs/integration.md`, this report |
| Not written | the library, `unique_ids.py`, `tests/snapshots/entity_names.json`, `tests/fixtures/**` (the gate needed no fixture change — see §1.3), `docs/spec/**`, `AGENTS.md`, any device on the network |
| Evidence | live finding (owner's house, 2026-11-26, Gen 1 firmware 17.3, recorded under `LC-I.F9-5`): the block's details name `hasAirQuality: false` (and `hasHeatExchanger: false`) while `airQualityIndoor` reads 0 ppm; library `VentilationDetails.has_air_quality` (WP-L.4) and `aioloxone/docs/spec/controls/ventilation.md` §States [O owner's Gen 1, fw 17.3, 2026-11-26]: "only an explicit `false` hides the matching reading (`airQualityIndoor`, `airQualityMax`), an absent key keeps it" |
| Coverage | per-module gate passes: *Coverage gate passed for 62 modules.* |

Commits, oldest first:

| commit | subject |
|---|---|
| `b891fcc` | sensor: hide the ventilation air-quality sensors when the block answers hasAirQuality false |
| `052db04` | docs(live-checks): record the 2026-11-26 ventilation air-quality finding on LC-I.F9-5 |
| `17cd81b` | docs: tell the user the ventilation air-quality sensors appear only when the block has one |

(Code and its tests share one commit: the `pytest-fast` hook runs against the staged
tree, and a code-only commit would red the old air-quality expectations inside the
commit itself.)

---

## 1. Item 1 — the gate

### 1.1 The rows

`sensor.py`'s two air-quality rows gained exactly what the humidity rows carry:
`capability=_Capability(("hasAirQuality",), lambda details: details.has_air_quality)`.
One spelling only — the library's WP-L.4 read the flag under the observed spelling
alone, and no misspelling has ever been seen. `_reading` wires the capability through
the existing `_refuses` (owner rule `LC-I.F9-5`: hidden **only** when the block *names*
the detail in raw `control.details` and the library's parse answers `false`; silence
keeps), so no new mechanism exists anywhere in this package.

The comment above `_VENTILATION_ROWS` no longer claims `airQuality*` names no detail:
it says `hasAirQuality` joined the detail list as the library's observed flag (WP-L.4,
[O] tag), gates the two rows here (WP-I.2), and that `hasHeatExchanger` — carried but
naming no reading — gates nothing.

### 1.2 The removal path (reused, not invented)

A refused row still *applies*, so it lands in the plan as `Unplanned.NOT_ADVERTISED`
and the existing unplanned-row sweep (`foundation.md` §1.3, `NOT_WANTED`'s path) removes
an existing install's registry record for it at the next setup — this entry's records
only, never while the entry's `takeover_review` issue is open. That is precisely the
mechanism the humidity and presence rows use since WP-LF.2; the tests now pin it for
the air-quality pair as well.

### 1.3 The tests

All on the real `hass` fixture, the library's fake and the `LF.2` fixture house (whose
Quiet Handler already carried `hasAirQuality: false` and whose Full Handler names no
`hasAirQuality` — both arms were already on stage; no fixture was edited). Because the
main fixture houses (`B.11`, `parity`) name no `hasAirQuality`, the silence arm keeps
their air-quality entities and `tests/snapshots/entity_names.json` and the `.ambr`
snapshots did not move (472 snapshots pass).

Arms pinned in `tests/platforms/test_ventilation_flags.py`:

- *names `false` → hidden*: `test_a_block_that_advertises_no_feature_builds_none_of_them`
  (the Quiet Handler's `e206`/`e207` are not registered, before and after pushes) — and,
  transitively, every `DETAIL_CASES` case, whose base details now carry
  `hasAirQuality: false`.
- *names `true` → kept*: `DETAIL_CASES` gained a `hasAirQuality` case; a detail can own
  two rows, so the parametrised expectation became a tuple of kept entities
  (`test_one_detail_builds_only_its_own_entity[hasAirQuality]` keeps exactly
  `e216`+`e217`).
- *key absent → kept*: `test_a_missing_detail_keeps_the_entity` and
  `test_a_detail_without_its_state_builds_nothing` cover it with the Full Handler's
  unnamed details; `FULL_OPTIONAL` grew the pair so "kept" is now asserted, not assumed.
- *stale record removed under the same reason/mechanism*:
  `test_a_detail_answered_false_removes_what_an_existing_install_recorded` pre-registers
  `e206`/`e207` and sees them swept, while the unnamed block's record stays;
  `test_a_refused_row_is_planned_as_not_advertised` asserts their plan reason is
  `Unplanned.NOT_ADVERTISED` and — replacing the old assertion that the quality row was
  never refused — that a still-unrefused detail-less row (`mode`) stays out of the
  unplanned set entirely.
- `test_minus_ninety_nine_on_the_indoor_temperature_is_no_reading` used the Quiet
  Handler's quality push as its same-socket sentinel; that entity no longer exists, so
  the sentinel moved to the Full Handler's humidity card (`FULL_HUMIDITY`, the same
  trick the first test uses) and the -99 semantics are pinned unchanged.

## 2. Item 2 — `hasHeatExchanger`

**The integration exposes nothing from the `heatExchanger` state or a heat-exchanger
mode, so nothing changed and no owner question is filed.** Evidence: `heatExchanger`,
`heat_exchanger` and `HeatExchanger` appear nowhere under `custom_components/` (the
state is not in `_VENTILATION_ROWS` nor in any other platform table); the ventilation
`fan` carries no heat concept (its presets are the `details.timerProfiles` names); the
`airflow_mode` sensor only echoes installer-chosen `details.modes` names verbatim, of
which nothing is a heat-exchanger mode in code. The library spec agrees: `hasHeatExchanger`
"is carried for consumers; the observed `heatExchanger` state is not in the States table
and no reading is gated on it yet" [D/O `ventilation.md` §States].

## 3. Items 3–4

`LIVE-CHECKS.md` `LC-I.F9-5` gained the dated finding (2026-11-26, firmware 17.3, no
host/serial/names): the air-quality sensor shows 0 ppm; the block says `hasAirQuality`
false → hidden after WP-I.2, with the sweep and the silence arm recorded. The
CHANGELOG's WP-LF.2 sentence "no spec line and no library detail names a flag for them"
was corrected (it is the reason WP-LF.2 left the rows alone, and it no longer holds —
WP-L.4 changed that upstream) and a WP-I.2 entry was added under `## Unreleased` →
`### Changed`. `docs/integration.md`'s sensor row moved "the air-quality reading and its
limit" from the always-shown list into the list dropped when the block names its detail
`false`. Generated pages did not move: `gen_supported --check`, `gen_entity_names --check`,
`gen_compat --check` and `build_strings --check --require-complete` all pass unmodified
(the rows and their translation keys are unchanged; only their gate is).

## 4. Non-vacuity evidence (real failing lines)

The new/changed expectations were run against the **unfixed** `sensor.py` first — 12
failed, 6 passed:

```text
FAILED tests/platforms/test_ventilation_flags.py::test_a_block_that_advertises_no_feature_builds_none_of_them
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasPresence]
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasIndorHumidity]
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasIndoorHumidity]
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasHumidityMax]
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasPresenceMin]
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasPresenceMax]
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasAbsenceMin]
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasAbsenceMax]
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasAirQuality]
FAILED tests/platforms/test_ventilation_flags.py::test_a_detail_answered_false_removes_what_an_existing_install_recorded
FAILED tests/platforms/test_ventilation_flags.py::test_a_refused_row_is_planned_as_not_advertised
12 failed, 6 passed in 5.10s
```

The failing lines themselves (the unfixed gate builds the Quiet Handler's pair and
plans nothing for it):

```text
>       assert _built_optional(hass) == [*FULL_OPTIONAL, *FLAGGED_OPTIONAL]
E       AssertionError: assert [('sensor', '...0000000e206'), ...] == [...]   # the pair is still built

>       assert _entity_id(hass, Platform.SENSOR, QUIET_QUALITY) is None, "the same for the 0 ppm card (WP-I.2)"
E       AssertionError: the same for the 0 ppm card (WP-I.2)
E       assert 'sensor.pre_e206' is None

>       assert reasons[(str(Platform.SENSOR), QUIET_QUALITY)] is Unplanned.NOT_ADVERTISED, "gated since WP-I.2"
E       KeyError: ('sensor', '00000000-0000-0000-000000000000e206')
```

After the gate: `18 passed` in the file, and the full suite is green (§5). The probe
was the fix itself (it is the defect reintroduction): expectation-first, code second,
nothing reverted — the commits carry the final state.

## 5. Commands and results (each with `--frozen`, foreground)

| command | last line |
|---|---|
| `uv run --frozen pytest -q -p no:cacheprovider` | `2095 passed, 4 skipped, 7 warnings in 385.43s (0:06:25)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `191 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 192 source files` |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` |
| `uv run --frozen prek run --all-files` | all hooks `Passed` (last hook line: `pytest (fast subset, no network).............................Passed`) |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` (floor row) | `OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/I.2/aioloxone at 5ae2b0c… == /Users/alexandergeeraerts/github/aioloxone@main` then `2095 passed, 4 skipped, 8 warnings in 381.80s (0:06:21)` |

## 6. Owner questions

1. None blocking. `LC-I.F9-5` itself stays partly open (the presence-push question is
   untouched); this package settles only the air-quality half of its Result, as the new
   bullet says.
2. Reminder of WP-L.4's own owner question (library side, not ours): the interface
   snapshot delta for `has_air_quality`/`has_heat_exchanger` is owner-only (CG-G10-12)
   and still pending there; nothing here waits on it.
