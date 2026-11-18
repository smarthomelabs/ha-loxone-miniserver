# WP-B.20: alarm_control_panel platform — report

Branch `wp/B.20-alarm-control-panel` (base `main@0bf8ed4`), integration
worktree `~/github/wt/B.20/ha-loxone-miniserver`, library pinned to
`main@6c0b771` (`scripts/check-aioloxone-ref.sh`: `OK: aioloxone resolves to
/Users/alexandergeeraerts/github/wt/B.20/aioloxone at 6c0b771… ==
~/github/aioloxone@main`). Prerequisites confirmed before starting: B.5,
A.10, B.4, A.6, A.7 merged on `main`, and library item **CG-F12-2** on
library `main` (`MiniserverSession.secured_command` at
`src/aioloxone/transport/session.py`, `LoxoneSecuredCodeError` in
`src/aioloxone/errors.py`, the `secured_command` row in `docs/contract.md`).
Not merged; left for review. Nothing pushed.

Review round 1 (`../B.20-review.md`, verdict FIX-FIRST) is answered in
**§8 Review round 2**; §3 and §4 row 1 are from the round-2 tree; §4 rows 2–5 are the round-1 replays on the 36-row module.

## 1. What changed and the commits

```
41e887f test(alarm): the panel on the fake, every belief pinned and proven
137cde6 docs(alarm): match the F#1 wording to what F#1 actually read back
2b9214f docs(live-checks): safer, honest LC-B.20-1 and the armedAt step for LC-R.5a-12
3ea9982 fix(alarm): refuse junk levels and empty codes, keep reads total
9f546bd docs(live-checks): LC-B.20-1 — the firing alarm against the panel
e9085b3 docs(alarm): the changelog and the platform table
d5993b7 feat(alarm): one alarm panel per Alarm block, honest before it is sure
```

Review round 2 (fixes for the review findings, §8):

```
3fad778 docs(alarm): the changelog and user docs for the two review-round fixes
586edc1 docs(alarm): armed_delay is the window between the timestamps, not a countdown
79ddcff test(alarm): core refuses uncoded arms, and the snapshot shows the §5 attributes
e834673 test(alarm): a secured disarm travels as a secured command
ad0f97e fix(alarm): arming ends when armedAt passes, even with no push
23be4d5 fix(alarm): an unreadable level never clears a real trigger
934f440 docs(live-checks): LC-B.20-1 safe to run in a lived-in house
```

| commit | files |
|---|---|
| `d5993b7` feat(alarm) | `custom_components/loxone_miniserver/alarm_control_panel.py` (the 33-line WP-B.5 stub becomes the platform: `alarm_panel_state`, `alarm_attributes`, `alarm_code_format`, `LoxoneAlarmPanelDescription`, `LoxoneAlarmPanel`, one `SCHEMAS` row), `custom_components/loxone_miniserver/commands.py` (additive `wrong_code_key` parameter on `async_send`/`translate_error`, default unchanged — see §5), `strings/en/alarm_control_panel.json` (exceptions `invalid_code`, `code_required`) + regenerated `strings.json`/`translations/en.json`, `tests/fixtures/controls/B.20.json` (new overlay), `tests/registry/test_registry.py` + `tests/registry/dummy.py` (the delivered-platform wiring), `tests/parity/pending/alarm_control_panel.txt` (deleted — its single id is now produced and matches the frozen record) |
| `e9085b3` docs(alarm) | `CHANGELOG.md` (one Added entry), `docs/integration.md` (the `alarm_control_panel` table row replaces the TODO) |
| `9f546bd` docs(live-checks) | `LIVE-CHECKS.md` (new `LC-B.20-1`) |
| `3ea9982` fix(alarm) | `custom_components/loxone_miniserver/alarm_control_panel.py` (review pass: non-finite parses are no information in `_number`; `code_required` → `ServiceValidationError`, fired on empty as well as missing code; `_PANEL_BY_MODE` read defaulted to unknown instead of `KeyError`; evidence retagging — level resting value and outranking now [I] pointing at `LC-B.20-1`/`LC-B.16-1`, numeric-text reading cites `LC-R.5a-16` not `F#27`) |
| `2b9214f` docs(live-checks) | `LIVE-CHECKS.md` (`LC-B.20-1` rewritten: wiring pre-flight, dial-out/external-siren caveat, history-log recording, no-escalation branch, Loxone-app fallback stop; `LC-R.5a-12` gained its missing `armedAt` step) |
| `137cde6` docs(alarm) | `CHANGELOG.md`, `docs/integration.md` (F#1 wording: an *earlier revision* of the legacy integration had the direction inverted, per what `F#1` actually read back) |
| `41e887f` test(alarm) | `tests/platforms/test_alarm_control_panel.py` (36 rows), `tests/platforms/snapshots/test_alarm_control_panel.ambr` (4 snapshots) |

Round-2 commits (per-file detail of §8):

| commit | files |
|---|---|
| `934f440` docs(live-checks) | `LIVE-CHECKS.md` (`LC-B.20-1` rewritten for a lived-in house: abort path prepared before step 1 and stated at the top, Arm home instead of Arm away, contact trigger in step 2 with a motion-only-zone branch, abort-during-exit-delay instruction and observation, new step 5 final disarm with `disarmed` + `level` 0 confirmation, the `quit` citation corrected — `LC-R.5a-10` removed, the documented sources named — and the F#1 unwired-block note in the pre-flight) |
| `23be4d5` fix(alarm) | `custom_components/loxone_miniserver/alarm_control_panel.py` (unreadable `level` dropped with one debug line, last decoded level stays — ruling 2026-11-18), `tests/platforms/test_alarm_control_panel.py` (`test_junk_after_a_real_trigger_keeps_the_trigger`) |
| `ad0f97e` fix(alarm) | `alarm_control_panel.py` (one-shot `async_track_point_in_utc_time` re-evaluation at `armedAt`, replaced when `armedAt` moves, cancelled on removal), `tests/platforms/test_alarm_control_panel.py` (`test_arming_ends_when_armed_at_passes_without_a_new_push`), `LIVE-CHECKS.md` (`LC-R.5a-12` dated note: disarm during the exit delay, does the block push anything?) |
| `e834673` test(alarm) | `tests/platforms/test_alarm_control_panel.py` (`test_a_secured_disarm_travels_as_a_secured_command`) |
| `79ddcff` test(alarm) | `tests/platforms/test_alarm_control_panel.py` (`test_a_secured_arm_without_a_code_is_refused_by_core_before_the_wire`, four rows; the snapshot pushes `level`/`armedAt`/`nextLevelAt` on a fixed epoch), `tests/platforms/snapshots/test_alarm_control_panel.ambr` (gains `armed_at`, `next_level_at`, `armed_delay: 600`, `level: 0` on House Alarm) |
| `586edc1` docs(alarm) | `alarm_control_panel.py` (`alarm_attributes` docstring), `docs/integration.md` — `armed_delay` named exactly (finding 5 wording; no behaviour change) |
| `3fad778` docs(alarm) | `CHANGELOG.md`, `docs/integration.md` (the junk-level rule and the `armedAt` re-check in the unreleased WP-B.20 entry and the platform row) |

Behaviour implemented (spec citations in the code):

* **State from reports only** (`alarm_control_panel.md` §2).
  `alarm_panel_state(values, now)` is the single decider, first match wins:
  level ≥ 1 → `triggered` [D SF17 p. 28 — `0` is "no active alarm", the
  levels 1–6 are documented and the panel does not branch on them]; no
  `armed` report at all → `unknown` (never a defaulted `disarmed`);
  `DISARMED` + `armedAt` in the future → `arming` [I, `_exit_delay_running`,
  `LC-R.5a-12`]; otherwise the library's `alarm_mode_from_states(armed,
  disabledMove)` — `armed_home` / `armed_away` / `disarmed`; an `armed`
  report with the movement flag still unreported stays `unknown`. `PENDING`
  is unreachable: the code never produces it and a test pins that a future
  `nextLevelAt` yields `armed_away`, not `pending` (§2, decision final).
* **The F#1 direction, once** (`alarm_control_panel.md` §3). The four HA
  methods call `Alarm.arm(AlarmArmMode.HOME/AWAY)` — home and night collapse
  to `delayedon/0` (movement suppressed), away and vacation to
  `delayedon/1`, disarm to `Alarm.disarm()` (the library's
  `alarm_disarm_command()`) — [O `F#1`, read back
  2026-09-13]. No string is built here; the regression test asserts the wire
  form for all five services.
* **No optimistic state** (§3, `foundation.md` §3–§4): after every service
  call the panel shows what it showed before; only pushes move it (test:
  `arm_home` on a silent fake leaves the state `unknown`).
* **Code from `isSecured`** (§4). `requires_code(is_secured=control.is_secured)`
  drives `code_arm_required` and `code_format`; the format follows the entry
  option `alarm_code_format` through `alarm_code_format(option)`, default
  `text` (decision D14, unanswered — see §5); an unsecured panel returns
  `None`/`False` whatever the option says (test pins both directions). The
  `securedDetails` flag is never read (E-82). A secured send goes through
  `async_send(secured_code=…)` → `session.secured_command`; a missing code
  stops before the wire as the translated `code_required`; a refused code
  (`Code 500`, `LoxoneSecuredCodeError`) becomes the translated
  `invalid_code`. The fake checks the hash end to end (test code `ab12`,
  synthetic).
* **Attributes exactly the card's §5 list** (`alarm_attributes`): `level`,
  `next_level`, `armed_at`, `next_level_at`, `armed_delay` — timestamps and
  delay through the library's `unix_timestamp` and `alarm_delay` (`0` =
  never/none is absent, junk is no information, no truthiness anywhere); on
  top of the shared eight of `foundation.md` §8 which the base carries.
* **No trigger, no quit** (§3): `_attr_supported_features` has no `TRIGGER`,
  and no path in the module can build `quit` (tests pin both; `quit` stays
  WP-B.15's button).

## 2. Wiring and parity

* Registry row: `Alarm` → one panel, `primary=True` (main entity, `name=None`),
  unique id `unique_ids.primary` = `<uuidAction>` (frozen §1.1 shape),
  `writes=True`, `PARALLEL_UPDATES = 1` (command platform, owner decision O2).
* `tests/registry/test_registry.py`: the delivered-platform concatenation
  gains `alarm_control_panel.SCHEMAS` first (platform order); the house's
  matched-set assertion is unchanged because the registry fixture house has
  no `Alarm` control. `tests/registry/dummy.py`: `alarm_control_panel.SCHEMAS`
  blanked for the dummy suites.
* Parity: the built panel matches the frozen oracle record
  (`alarm_control_panel`, unique id `…ad01`, `entity_id
  alarm_control_panel.hallway_house_alarm`, `has_entity_name`, no original
  name, enabled); `tests/parity/pending/alarm_control_panel.txt` deleted,
  and the parity suite passes with the deletion.
* `scripts/gen_entity_names.py --check`: the alarm rules were already frozen
  in the generator; implementing the platform changed nothing in the oracle.

## 3. Verification

All commands on the final code tree (`3fad778`), every line copied from the
run that produced it. The only commit that follows is this report's, touches
only this file, so these results stand for the final tree.

* `uv sync --frozen` — `Checked 135 packages in 2ms`.
* `uv run --frozen pytest`:

  ```
  436 snapshots passed.
  1072 passed, 11 skipped, 7 warnings in 160.78s (0:02:40)
  ```

* `uv run --frozen python scripts/check_coverage.py`:

  ```
    100.00    143/143  custom_components/loxone_miniserver/alarm_control_panel.py
  per-module gate: gated off (quality_scale rule test-coverage is not done; WP-B.30 flips it)
  Coverage gate passed for 46 modules.
  ```

* `uv run --frozen python scripts/build_strings.py --check` —
  `generated translations and icons are up to date`;
  `uv run --frozen python scripts/gen_entity_names.py --check` —
  `entity_names.json is up to date`.
* Module alone: `uv run --frozen pytest tests/platforms/test_alarm_control_panel.py`
  — `43 passed`, `4 snapshots passed`.
* `uv run --frozen prek run --all-files` — exit 0, every hook Passed
  (check yaml/json/toml, broken symlinks, large files, private keys, end of
  files, trailing whitespace, ruff check, ruff format, gitleaks,
  mypy --strict, protected files, aioloxone-ref, guard parity, agent files,
  agent files meta test, fast pytest).
* CI matrix, floor row (HA 2026.11.0 = `hacs.json` floor) with the pinned
  library on the path:
  `scripts/check-aioloxone-ref.sh --path ../aioloxone` —
  `OK: aioloxone resolves to …/wt/B.20/aioloxone at 6c0b7712dc6eec09fcc1ad4f737c9811810260a5 == ~/github/aioloxone@main`;
  `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q`:

  ```
  436 snapshots passed.
  1072 passed, 11 skipped, 8 warnings in 161.64s (0:02:41)
  ```

* CI matrix, 2026.9 row — **could not run and says so**, per
  `docs/development.md` ("a row that cannot install its version says so"):
  the runner venv has no `pytest-homeassistant` plugin, so collection stops
  in `tests/conftest.py`: `ModuleNotFoundError: No module named
  'pytest_homeassistant'`. The version is below the 2026.11.0 floor anyway;
  nothing on this branch claims 2026.9 support.

## 4. Non-vacuity evidence

Each defect was injected into the platform, the module run against it, the
failure captured verbatim, the file restored and verified byte-clean
(`git status` empty for `custom_components/` after every row). The table
holds five replays; the sixth defect tried is recorded below the table as
the archived vacuous one — six defects, five rows. Row 1 was re-run in
round 2 as the **full four-mode swap** (`arm_home`/`arm_night` → `AWAY`,
`arm_away`/`arm_vacation` → `HOME`) on the round-2 tree, and fails the five
rows the reviewer's true four-method swap fails.

| # | defect re-injected | rows that failed (verbatim ids) | module line |
|---|---|---|---|
| 1 | arm direction swapped — all four arm modes exchanged (`HOME`↔`AWAY`) | `test_an_arm_call_sends_the_live_verified_command_once[arm-home]`, `[…arm-night-is-home]`, `[…arm-away]`, `[…arm-vacation-is-away]`, `test_a_secured_arm_travels_as_a_secured_command` | `5 failed, 38 passed` |
| 2 | code format ignores the option (hard `NUMBER`) | `test_a_secured_panel_shows_the_option_as_its_code_format[absent-option-is-text]`, `[…the-text-option]`, `[…an-unknown-option-falls-back]`, `test_changing_the_code_format_option_reloads_and_the_panel_follows`, `test_every_alarm_panel_entity` | `5 failed, 31 passed` |
| 3 | code dropped from the wire (forced unsecured send) | `test_a_secured_arm_travels_as_a_secured_command`, `test_a_wrong_code_is_the_translated_invalid_code`, `test_the_visualisation_code_reaches_neither_logs_nor_attributes` | `3 failed, 33 passed` |
| 4 | escalation read as entry delay (`nextLevelAt` → `pending`) | `test_a_future_next_level_at_never_shows_pending` | `1 failed, 35 passed` |
| 5 | arming row keyed on the wrong mode | `test_a_future_armed_at_on_an_unarmed_block_reads_as_arming`, `test_a_zero_or_past_armed_at_reads_as_disarmed[the-documented-zero-never-armed]`, `[…a-timestamp-in-the-past]` | `3 failed, 33 passed` |

Forward non-vacuity for the two rows added after the review pass, proven
against the pre-`3ea9982` blob:

* non-finite level: with the old `_number`, the `inf` row fails —
  `AssertionError: assert 'triggered' == … 'armed_away'` (junk reached the
  loudest state);
* empty-string code: the pre-change module fails both `code_required` rows
  (plain `HomeAssistantError`, not `ServiceValidationError`) —
  `2 failed` on `-k disarm_without`, observed while the rows were written.

**Archived as vacuous (honest negative):** a sixth defect reverting the
empty-string code arm to `code is None` only leaves the whole module green
(`2 passed` on the `code_required` rows): core's `code_or_default_code`
normalises an empty code to `None` before the platform sees it, so the
empty-string half of the check is **not pinnable through the service layer**
and is kept as defence-in-depth. The patch
(`defect-6-empty-string-arm-VACUOUS-via-service-layer`) and this sentence
record it; the sentinel design of the junk test (same-socket `nextLevel`
sentinel, attribute-absence assertion) exists precisely because a weaker
first version of that row proved vacuous in exactly this way.

## 5. Decisions, deviations and owner items

* **D14 unanswered → default `text`.** The card's rule was followed:
  `alarm_code_format` defaults to `text` (`storage-layout.md` §1); an unknown
  stored value also reads as `text` so a secured alarm is never locked behind
  a numeric field that rejects its own password. **Owner question:** confirm
  `text` as the default when `F#33`'s volunteer check can run (the house has
  no secured alarm, so `F#33` stays open and the secured path here rests on
  the [R] note + the fake's hash check, not on the owner's hardware).
* **The live-check id is `LC-B.20-1`.** The run card used `LC-I.B20-1`; the
  README scheme (`LC-<WP>-<n>`) wins, the card's spelling is recorded in the
  entry itself. The exact owner steps (in person, house alarm **unsecured**
  — the run never exercises the secured path — stop via the WP-B.15
  Acknowledge button) are in `LIVE-CHECKS.md`.
* **A small seam in `commands.py` (B.5's file).** The card (§4, Deliverables)
  names the panel's wrong-code error `invalid_code`; B.5's shared path maps
  every `LoxoneSecuredCodeError` to the generic `secured_code_wrong`. Rather
  than reword shared text for every platform, `async_send`/`translate_error`
  gained an additive keyword `wrong_code_key` (default
  `"secured_code_wrong"`); only the alarm panel passes `invalid_code`. No
  existing behaviour or test changed. Flagged for the reviewer as a
  deliberate, minimal deviation.
* **`armed_delay` is the whole window between the two timestamps**, computed
  by the library's `alarm_delay` as the card pins: `nextLevelAt - armedAt`,
  constant while a delay counts down (the integration runs no timer and
  subtracts nothing from the clock). The §5 wording "remaining" reads loosely
  against the pinned helper; every description (code docstring,
  `docs/integration.md`, `CHANGELOG.md`, this report) now says exactly this.
  **Owner question 1 (review 5):** what should `armed_delay` mean — keep this
  window, or ask the library for a remaining-time helper (`next_level_at −
  now`), which is what a card reader likely expects? `LC-B.20-1` step 3
  records what the values look like on a real escalation either way.
* **`armed_delay_total` is not built.** §5 lists it, but the card's Goal 5 —
  the operative enumeration — lists exactly the five attributes implemented,
  and the pre-13.0 counter states it would read (`armedDelay`,
  `armedDelayTotal`, `nextLevelDelayTotal`…) are named in the Structure File
  only, not in `docs/spec` or the library, which the run rules forbid naming
  in code. **Owner question 2 (review 5):** once `docs/spec` (or the library)
  names those old counter states, should `armed_delay_total` be built as the
  counter fallback? Until then old-firmware blocks simply show no
  `armed_delay` attribute unless the timestamps exist.
* **Missing code on ARM is blocked by Home Assistant core itself** for a
  secured panel (`code_arm_required=True` → core's own
  `code_arm_required` error in the `alarm_control_panel` domain, before the
  entity runs); core passes disarm through unvalidated, which is where the
  integration's own translated `code_required` fires. The card's
  "missing code → `code_required`" is therefore implemented and tested on
  the disarm path.

## 6. Out-of-scope findings (report, not diff)

* `dismv/{0,1}` movement-only toggle: follow-up as planned; its polarity
  question stays the library's `LC-R.2c-1`.
* `<alarm>/sensors` tracker sub-control: B.11's row (already delivered).
* `checkuservisupwd` stored codes: post-1.0 (R4 S11), untouched.
* `CentralAlarm` and `AalSmartAlarm` have no row anywhere; if a structure
  visualises them they land in B.26's unmatched/unsupported input — which
  matches `alarm_control_panel.md` §1 ("no entity") rather than contradicting
  it.
* Stale spec bookkeeping found while grounding (report only, `docs/spec`
  untouched per the run rules): `foundation.md` §11 and
  `alarm_control_panel.md` §4 still say CG-F12-2 (`secured_command`, the
  `LoxoneSecuredCodeError` mapping) is "not yet applied" at library `main`
  and that "WP-B.20 blocks" on it — it has been on `main` since before this
  package started (verified at `6c0b771`, §3). Also: §2 row 5 says "at least
  one state has been received" while the code is deliberately stricter (the
  `armed` report itself); the §1 support text for the `AalSmartAlarm`
  exclusion mis-describes its documented commands/states (Structure File
  v17 p. 26 lists `confirm`, `disable/{seconds}`, `startDrill` and an
  `alarmLevel` state); `storage-layout.md` line 104 cites §5 for the option,
  which lives in §4; and §6's `quit` row cites `LC-R.5a-10` for firmware
  acceptance, but that id's real title is `sensor / binary_sensor:
  classification — percent vs meter, severities, message centre` — no
  live-check row owns the `quit` acceptance question (the command itself is
  [D]: Structure File v17 `Alarm` p. 27-29, `button.md` §2; `LC-B.20-1` was
  reworded in round 2 not to cite the wrong id). Fix with the next
  spec-touching package.
* No missing library builder or decoder was encountered; every read and
  command went through `aioloxone` as required.

## 7. Notes for dependent packages

* **Takeover (C.x):** the panel's unique id is the plain `<uuidAction>` and
  the oracle record matches byte for byte; `alarm_code_format` in `options`
  is read per `storage-layout.md` §1 (absent = `text`), so a stored `number`
  survives a takeover.
* **B.26 (unsupported controls):** `Alarm` is matched now; the panel is the
  only entity B.20 adds on it — `/quit` stays the button and `/level` the
  event.
* **Follow-up wanting a secured write:** reuse
  `async_send(entity, cmd, secured_code=…, wrong_code_key=…)`; do not add a
  second translation site for `LoxoneSecuredCodeError`.

## 8. Review round 2

Answers `../B.20-review.md` (round 1, verdict FIX-FIRST). Each item is one
small commit; every code or test item carries the real failing line from
reintroducing the defect (module run against the mutated platform, file
restored byte-clean after each row).

| item | change | commit | failing line (defect re-injected) |
|---|---|---|---|
| 1 (high, owner safety) | `LC-B.20-1` rewritten: abort line at the top, Loxone app + keypad/NFC prepared before step 1, Arm home instead of Arm away (owner moves inside), contact trigger in step 2 with a motion-only-zone branch, abort-during-exit-delay with the `LC-R.5a-12` observation, new step 5 (Disarm, confirm `disarmed` + `level` 0, else Loxone app and record), `LC-R.5a-10` citation removed with the documented `quit` sources named, F#1 unwired-block note in the pre-flight; the wrong §6 pointer filed as a spec-owner finding (§6), spec untouched | `934f440` | docs only |
| 2 (medium, safety) | unreadable `level` dropped with one debug line, last decoded level stays in force (ruling 2026-11-18); junk before any valid level still means no level; `test_junk_after_a_real_trigger_keeps_the_trigger` (level 2 → `triggered`, `"inf"` → still `triggered`, `level` 2, one debug record) | `23be4d5` | `E AssertionError: assert 'armed_away' == <AlarmControl...: 'triggered'>` |
| 3 (medium) | one-shot `async_track_point_in_utc_time` re-evaluation at `armedAt` while the countdown runs, replaced whenever `armedAt` moves, cancelled on removal; `test_arming_ends_when_armed_at_passes_without_a_new_push` (frozen clock + `async_fire_time_changed`, no push after arming); `LC-R.5a-12` gained the dated "disarm during the exit delay: does the block push anything?" note | `ad0f97e` | `E TimeoutError` — `wait_until` `arming → disarmed` times out, panel stays `arming` |
| 4 (medium, test gap) | `test_a_secured_disarm_travels_as_a_secured_command`: exactly one sent command, `secured is True`, route ends `{vault}/off`, no plain io write | `e834673` | `E aioloxone.errors.LoxoneUnsupportedError: a secured control is written through secured_command() reason=secured-control` (mutating the disarm to the plain send) |
| 5 (owner question) | every description of `armed_delay` (code docstring, `docs/integration.md`; `CHANGELOG.md` never described it) now says exactly: the library's `alarm_delay` = `nextLevelAt - armedAt`, the whole window, not spec §5's remaining time; behaviour unchanged; the two owner questions filed in §5 | `586edc1` | docs only |
| 6 (nit, tests) | `test_a_secured_arm_without_a_code_is_refused_by_core_before_the_wire` (4 arm rows: core's `code_arm_required`, alarm domain, nothing sent) and the snapshot pushes `level`/`armedAt`/`nextLevelAt` on a fixed epoch so `§5` attributes show | `79ddcff` | `E AssertionError: assert 'loxone_miniserver' == <EntityPlatfo...ontrol_panel'>` (mutating `code_arm_required` to `False`); snapshot row proven forward by the pre-update mismatch — the `.ambr` diff is exactly `armed_at`, `next_level_at`, `armed_delay: 600`, `level: 0` |
| 7 (nit, report) | §3 now states the final code tree (`3fad778`) and that the report commit after it is docs-only; §4 says five rows plus the archived vacuous sixth; §4 row 1 re-run as the full four-mode swap, failing the five rows with `5 failed, 38 passed` | this commit | docs only |
| (done) | CHANGELOG and `docs/integration.md` describe the two behaviour additions from items 2 and 3 | `3fad778` | docs only |

Honest note on item 3's first test version: it jumped the frozen clock by
301 s, and proved **vacuous** — the jump also fires aioloxone's 90 s read
watchdog, and the resulting disconnect's `_on_connection` state write mimicked
the fix. The kept version jumps 31 s (under the watchdog), and fails with the
defect re-injected (see the table). All round-2 proofs were run through
`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` or by the same
inject-run-restore cycle, on this tree.

## Integrator fixes at merge (review r2: code ready, LC-B.20-1 docs first)

| r2 finding | change |
|---|---|
| 1 | LC-B.20-1 step 2 no longer offers Arm away for motion-only zones: with no contact off the movement input, the run stops and goes to a volunteer. "Never arm away for this run." |
| 2 | The pre-flight picks the step-2 contact in Loxone Config: a door or window contact on an alarm input of this block that is not the movement input; step 2 opens that contact. The entry says that nothing in the repository shows which inputs Arm home leaves armed beyond movement off. |
| 3 | Step 1: after an abort during the exit delay, either stop or Arm home again and wait for `armed_home`. |
| 4 | This report: §4 rows 2–5 are named as round-1 replays. |
| 6 | Step 5 and Pass allow a `level` attribute that never appeared (record which). |

Finding 5 (no test pins that a past `armedAt` schedules nothing) is left as a nit: such a timer fires at once and rewrites the same state.
