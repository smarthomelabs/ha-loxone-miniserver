# WP-B.15 report: the button platform

Branch `wp/B.15-button` off `main` `b38141b` (the WP-B.13 merge), worktree
`~/github/wt/B.15/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.15/aioloxone`. Not pushed, not merged.

**Library ref.** `scripts/check-aioloxone-ref.sh` → `OK: aioloxone resolves to
~/github/wt/B.15/aioloxone at 6c0b7712dc6eec09fcc1ad4f737c9811810260a5 ==
~/github/aioloxone@main`. No library change was needed: every command builder
this platform sends already exists there (`Pushbutton.command_pulse`,
`UpDownDigital.command_pulse` with `UpDownDirection`, `Intercom(V2).answer_command`,
`Alarm.acknowledge`, `SmokeAlarm.mute_command` / `confirm_command`, `smoke_causes`,
`Ventilation.command_ack_filter_change`). No command string is built by hand here.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/button.py` | the delivered platform: `PARALLEL_UPDATES = 1`, nine `SCHEMAS` rows, one `LoxoneButtonEntity` carrying a `press_cmd` per description; named predicates `_is_scene`, `_under_intercom`, `_alarm_needs_no_code`, `smoke_alarm_advertises_handling`; named press helpers (`pushbutton_press`, `rocker_up_press`/`rocker_down_press`, `answer_press`, `alarm_ack_press`, `smoke_mute_press`, `smoke_confirm_press`, `filter_change_press`), each a one-line call of the library builder; unique ids through `_suffixed` (frozen) and `_new_id` (new suffixes) — nothing hand-built |
| `strings/en/button.json`, `icons/button.json` (+ generated `strings.json`, `translations/en.json`, `icons.json`) | names `Answer`, `Up`, `Down`, `Acknowledge`, `Acknowledge filter change`, `Mute siren`, `Confirm alarm`; icons for all seven translation keys; the two `primary=True` rows need neither |
| `tests/platforms/test_button.py`, `tests/platforms/snapshots/test_button.ambr` | 21 tests (9 functions, several parametrised) on the fake Miniserver; 30 snapshot records |
| `tests/fixtures/controls/B.15.json` | synthetic overlay, `0000…d5xx` family: plain push button, type-511 scene push button, type-71 virtual input, read-only push button, locked pair, rocker, `Intercom` + output, `IntercomV2` + two outputs, SmokeAlarm with and without `availableAlarms`, unsecured and secured `Alarm`, `Ventilation` |
| `tests/parity/pending/button.txt` | deleted: all five frozen `button` records are produced |
| `tests/registry/test_registry.py`, `tests/registry/dummy.py` | `button.SCHEMAS` joins the delivered-rows assertion and the dummy blanking; the parity push button enters the matched set |
| `tests/platforms/test_light.py` | the plan tripwire updated: the "Front Door" intercom's device now legitimately exists — its `Answer` button claims it (WP-B.15); it is still no light and its `Switch` sub-control is still unmatched |
| `CHANGELOG.md`, `docs/integration.md`, `LIVE-CHECKS.md` | Unreleased entry; the `button` row of "Supported functionality"; `F#17` and `F#18` carry what this package made testable, `LC-R.5a-9` notes the words now live in the library, new `LC-B.15-1` |

Commits (`git log --oneline main..`):

```
<this>    docs(report): WP-B.15 report
a9aa391   docs(button): changelog, user docs and the live checks the button package leaves open
cf2114b   feat(button): deliver push buttons, intercom outputs and answer, rockers, smoke mute/confirm, alarm and filter acknowledges
```

No AI attribution trailer, no `Signed-off-by`. No protected file touched; no
owner patch. Nothing contacted the Miniserver or the owner's Home Assistant.

## 2. What the platform builds

| Row | Control | Unique id | Press sends (to `uuid_action`) |
|---|---|---|---|
| `pushbutton` | `Pushbutton` (top-level, not type 511) | `<uuidAction>`, main entity, own name | `command_pulse()` → `pulse` |
| `intercom_output` | `Pushbutton` **sub-control** of `Intercom`/`IntercomV2` (`parent_predicate`) | `<output uuidAction>`, main entity of the intercom's device, the output's own name | `pulse` **on the output's uuid**, never the parent's |
| `rocker_up` / `rocker_down` | `UpDownDigital` | `<uuidAction>/up`, `/down` (frozen) | `command_pulse(UP/DOWN)` → `PulseUp` / `PulseDown` |
| `answer` | `Intercom`, `IntercomV2` | `<uuidAction>/answer` (frozen) | `answer_command()` → `answer`, stops the bell |
| `acknowledge_alarm` | `Alarm`, only when `not requires_code()` | `<uuidAction>/quit` (new) | `acknowledge()` → `quit` |
| `mute_smoke_alarm` / `confirm_smoke_alarm` | `SmokeAlarm`, only when `smoke_alarm_advertises_handling` | `<uuidAction>/mute`, `/confirm` (new) | `mute_command()` / `confirm_command()` |
| `acknowledge_filter` | `Ventilation` | `<uuidAction>/ack-filter-change` (new) | `command_ack_filter_change()` → `ackFilterChange` |

A type-511 push button is **excluded, not unmatched** (`button.md` §2: it is
supported, as B.7's scene); a type-71 virtual input is the same library class
and behaves exactly like a push button. Buttons read no state — they subscribe
only to the shared `jLocked` stream — so they are `unknown` by definition and
available whenever the connection is. Presses go through `commands.py`: awaited,
translated `HomeAssistantError` on refusal, `ServiceValidationError` on a locked
control, `Unplanned.READ_ONLY` keeps read-only controls entity-free.

## 3. Parity

`tests/parity/pending/button.txt` is gone and the frozen-identity test passes:
all five `button` records of `tests/snapshots/entity_names.json` are produced
with their frozen ids and names —

| Record | Shape |
|---|---|
| `…5001` → `button.hallway_hallway_button` | main entity, unnamed (device name) |
| `…b501/answer` → `button.hallway_old_intercom_answer` | "Answer" (generation 1) |
| `…a001/answer` → `button.hallway_front_door_intercom_answer` | "Answer" (generation 2) |
| `…a101/up`, `…a101/down` → `…_rocker_up`, `…_rocker_down` | "Up", "Down" |

The parity intercoms carry no `Pushbutton` sub-controls, so the output row adds
nothing to parity. The parity house's SmokeAlarm (`availableAlarms: 15`),
unsecured Alarm and Ventilation now also produce `/mute`, `/confirm`, `/quit`
and `/ack-filter-change` buttons: these four suffixes are registered in
`unique_ids.NEW_SUFFIXES` (`storage-layout.md` §3) and are **not** frozen
records — nothing in any registry holds them yet, which is exactly the
distinction §3 draws.

## 4. Verification

All from the final tree (`a9aa391` + this report), after the non-vacuity runs
had reverted.

| Command | Result |
|---|---|
| `bash scripts/check-aioloxone-ref.sh` | OK — `6c0b771` == library `main` |
| `uv sync --frozen` | `Audited 135 packages`, `uv.lock` untouched |
| `uv run --frozen pytest -q` | **902 passed, 11 skipped** (one earlier run showed `2 failed` in `test_light.py` — the intercom-device tripwire, fixed in the feat commit with the row that causes it; the run above is the fixed tree) |
| `uv run --frozen python scripts/check_coverage.py` | gate passed for 46 modules; **`button.py` 100.00 (63/63)** |
| `uv run --frozen mypy` | `Success: no issues found in 107 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen ruff check .` / `ruff format --check .` | `All checks passed!` / `106 files already formatted` |
| `uv run --frozen prek run --all-files` | **all hooks pass** (ruff, mypy --strict, gitleaks, protected files, aioloxone ref, guard parity, agent files, fast pytest) |
| hassfest, the `.github` matrix | not run here (CI's) |

## 5. Non-vacuity

`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` was **not** used: it
calls plain `uv run`, which rewrites the protected `uv.lock` while the J-3
dev-group drift is open. Each defect was applied by hand and reverted with the
saved original, every run `uv run --frozen pytest <node> -q -p no:cacheprovider
--no-cov` **from the repository root** (an early run from the wrong directory
taught the lesson: the "passes with the defect" result was the wrong tree).

| # | Defect reintroduced | Test that fails | Observed |
|---|---|---|---|
| 1 | `pushbutton_press` returns `on` instead of `pulse` | `test_a_press_sends_the_documented_command_once[pushbutton]` | `assert ['…05001/on'] == ['…05001/pulse']` |
| 2 | the answer press sends a corrupted word | `…[intercom-answer]`, `…[intercomv2-answer]` | `2 failed, 19 passed` |
| 3 | the `/answer` suffix dropped (`_suffixed("")`) | `test_the_button_inventory` (+ availability, device and press tests) | `UnregisteredIdError` for the empty suffix, inventory mismatch; `21 passed` after revert (corrected at merge) |
| 4 | the press targets `control.parent` instead of the output's own `uuid_action` | `test_a_press_sends_the_documented_command_once[intercom-output-own-uuid]` | the command goes to the parent's uuid, not the output's (corrected at merge: round 1 named a test that does not exist and quoted a state assertion buttons cannot make) |
| 5 | `exclude=_is_scene` removed from the top-level row | `test_the_button_inventory`, `test_every_button_entity` | a `…d511` (type-511) button appears in the inventory |

After every revert: `21 passed`. The committed tree was re-verified against the
saved original (`diff` clean) before the commits.

## 6. Evidence

- [D] Structure File v17, cited per press in the code docstrings: `Pushbutton`
  p. 110 (`pulse`), `UpDownDigital` p. 134–135 (`PulseUp`/`PulseDown`, the hold
  verbs deliberately not used), intercom `answer` p. 81/83, `SmokeAlarm`
  p. 120–122 (`mute`, `confirm`, `availableAlarms`), `Ventilation` p. 141
  (`ackFilterChange` clearing the `controlInfo` message `fan.md` §5 surfaces).
  The intercom output shape (`Pushbutton` sub-controls, state `active`) is the
  same [D] source `F#17` records.
- [O] nothing new: every command word here was observed in earlier captured
  structure files only through the library, which owns them.
- [I], each behind a named helper: `smoke_alarm_advertises_handling` reads
  `availableAlarms` as "this block raises alarms at all", not per command →
  `LC-B.15-1`; the rocker's momentary semantics → `F#18` + `LC-R.5a-9`
  (+ library `LC-A.9-4` for the type string); the intercom row's parent-type
  filter as the *only* test for "is an output" → `F#17`.
- **New live-check id** (drafted, not run): `LC-B.15-1` — is an absent or empty
  `availableAlarms` really "no capabilities", or unknown on older firmware? A
  "fail" moves the smoke-button gate, not the ids.

## 7. Decisions, gaps and notes for later packages

Decisions taken here (argued in the code docstrings):

- **Smoke mute/confirm gate on `availableAlarms` decoding to ≥1 cause**, through
  the same `smoke_causes` decode B.13 uses — no second bit table, no per-command
  bit guessing. The rejected alternative was gating mute on `hasAcousticAlarm`
  (B.13's acoustic bit): a block listing causes but no acoustic bit would still
  get a mute button that does nothing. Both readings await `LC-B.15-1`.
- **A secured `Alarm` gets no acknowledge button.** No document says `quit`
  clears a *secured* block, and a button has no code prompt
  (`_alarm_needs_no_code`); the **gap is reported, not guessed**: an install
  with secured alarms cannot acknowledge them from Home Assistant at all until
  the panel (B.20) or a live check settles it.
- **The ventilation acknowledge is always created** — it clears a message the
  fan entity already surfaces, and there is no state predicate to gate it on.
- **Naming**: push buttons and intercom outputs are `primary=True` (own name,
  device-prefixed ids), everything actionable-generically gets a
  `translation_key`; hence `button.hallway_hallway_button` and
  intercom outputs named after the output beside `…intercom_answer`.
- The light plan tripwire (`test_light.py`) had to move **in this package**:
  the intercom device exists now because the frozen `Answer` id claims it. It
  still asserts the intercom owns no light and its `Switch` sub-control is
  unmatched.

Out-of-scope findings (reported, not built):

- **Legacy intercom output switches** (`F#17` step (e)): not this package. The
  legacy switch records are the takeover's "not continued" case
  (`storage-layout.md` §3a, `takeover_review`, WP-C.3); no spec plans a separate
  repair for the new integration (corrected at merge).
- **`availableAlarms` edge cases** beyond `LC-B.15-1`: per-command capability
  bits (mute without confirm) are not modelled because the library has no
  decoder for them; adding one is an `aioloxone` change.
- **A `Pushbutton` sub-control under a *non*-intercom parent stays unmatched.**
  The intercom row's `parent_predicate` is deliberately the only way a
  sub-control button is built; nothing else is documented to host outputs.
- **Secured-alarm `quit`** — as above, the standing gap for B.20 and the owner.

Notes for later packages:

- **B.16 (event)**: `F#17` steps (b) is the doorbell event on `bell` — the
  intercom's device and its `Answer` button already exist, B.16 adds only
  events; pushbutton-press events (if the spec wants them) must not collide
  with the `<uuidAction>` button ids.
- **B.7 (scene)**: the type-511 exclusion here is a `Predicate`, so the scene
  row can claim those blocks freely; the exclusion says "supported elsewhere",
  so B.7 must actually deliver them or they become silent.
- **B.20 (alarm panel)**: the `/quit`, `/mute` and `/confirm` buttons exist
  now. The panel must not re-express those actions as duplicate services
  without a spec ruling, and the secured-alarm acknowledge gap above is B.20's
  to close (a code prompt belongs to a panel, not a button).
