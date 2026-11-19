# WP-B.27 run report — value links: Home Assistant values into Loxone virtual inputs

Branch `wp/B.27-value-picker`, based on `main` at `70680a2`. Worktrees
`~/github/wt/B.27/ha-loxone-miniserver` and its sibling `../aioloxone`, the
library checkout detached at `main` = `b9b5ac2` and read-only throughout (step
0 passed; nothing in this package needed a library change, so §4 carries
proposals instead of a patch). Home Assistant is the pinned **2026.11.0**
(`uv.lock`), the test plugin `pytest-homeassistant==2026.11.0`, the library pin
`aioloxone==0.0.1` (`manifest.json`) served editable from `../aioloxone`.

Nothing was pushed, merged or tagged; no issue or PR was opened, commented on or
closed; the owner's Miniserver and Home Assistant were never contacted and
`mcp__loxone__*` was never called — everything runs on the fake Miniserver from
`aioloxone.testing` and the real `hass` fixture. Every `uv` command ran with
`--frozen`. Commit messages carry no AI trailer and no `Signed-off-by`. Fixture
names, serials and uuids are synthetic.

## 1. What changed, and the commits

```
4624e6c test(value_links): pin the transform, the flow, the wire and the sensor
26b54fe fix(value_links): read attributes as text, answer edges as edges, check the picker at submit
4d94179 docs(value_links): what a value link does, and why it is stored this way
2d92e37 test(config_flow): the subentry type is gated on a loaded entry
e68fd56 feat(value_links): send Home Assistant values to Loxone virtual inputs
```

(`git log --oneline main..HEAD`, five commits, each single-topic; the tree is
clean — this report is the sixth.)

| File | What |
|---|---|
| `custom_components/loxone_miniserver/value_links.py` | the package: `ValueLink` + `link_from_subentry`, `is_value_link_target`/`eligible_targets`, `transform_value` (numeric/boolean/text), `verify_spec`, `build_command`, `_LinkTarget` (the write handle that follows `jLocked`), `_ActiveLink` (send-on-change, `min_interval` coalescing, reconnect resend, unconfirmed counter), `ValueLinkSensor`, `signal_value_link`, `async_setup_value_links` + the link watcher, `SCHEMAS = ()` |
| `custom_components/loxone_miniserver/subentry_flow.py` | `ValueLinkSubentryFlow` (steps `user` → `target` → `transform`, plus `reconfigure`) and `async_get_supported_subentry_types`, which answers `{"value_link": …}` only while the entry is loaded |
| `custom_components/loxone_miniserver/entry.py` | one call, `await value_links.async_setup_value_links(hass, entry)` after `start_updates()`, plus the module docstring's setup order and token wording |
| `custom_components/loxone_miniserver/sensor.py`, `unique_ids.py` | **not edited** — B.5's `*value_links.SCHEMAS` import line and the `("-link_{subentry_id}", ANY_CONTROL)` row in `NEW_SUFFIXES` are the pre-wired seams this package fills |
| `strings/en/value_links.json`, `icons/value_links.json` + regenerated `strings.json`/`translations/en.json`/`icons.json` | flow texts and aborts, the sensor name, the sensor icon |
| `tests/fixtures/controls/B.27.json` | the overlay: `Slider` "Hall Slider" (0-40, step 0.5), `UpDownAnalog` "Living Rocker", `TextInput` "Hall Text" (`maxLength` 12), a `restrictions: 2` slider, a slider with a `jLocked` state, a `TextInput` with no `maxLength` |
| `tests/value_links/` | 122 tests: `test_transform.py` (75, pure), `test_flow.py` (24, the subentry flow), `test_link.py` (18, the wire), `test_link_sensor.py` (5, the sensor), `conftest.py` (the B.27 house, link helpers, the frozen clock) |
| `tests/config_flow/test_extension_points.py` | the B.4 placeholder assertion is now the real rule (the type is gated on a loaded entry) |
| `docs/integration.md` | new own section "Sending values to Loxone" |
| `docs/decisions/B.27-value-links.md` | D17 default applied, the rival shapes refused, the target-type rule, the diagnostics-not-repair test |
| `CHANGELOG.md`, `LIVE-CHECKS.md` | the Unreleased entry; `LC-B.27-1` |
| `docs/rework/reports/WP-B.27.md` | this report |

No library change was needed: every protocol detail this package needed at
library `main` is already there — `command_set_value`, `command_on`/`command_off`,
`command_pulse`, `command_set_text`/`text_input_command`, `is_writable`,
`parse_lock`, `VerifySpec`, `CommandResult.verified`, and the fake's `echo` and
`Fault` set. §4 lists the two places where the library's wording costs this
integration something, as proposals for the owner to file.

## 2. Verification (round 1 tree, as run)

> Review round 2 superseded this tree: §6 lists every gate re-run on the current
> tree with the last line of each. The commands below ran on the round 1 tree.

Every command on the final tree, commit `4624e6c`, working tree clean but for
this report; `uv.lock` untouched throughout (`git diff uv.lock` empty).

| Command | Result |
|---|---|
| `uv run --frozen prek run --all-files` | all 18 hooks Passed (ruff check + format, mypy --strict, gitleaks, protected files, guard parity, fast pytest subset) |
| `uv run --frozen pytest` | **1314 passed, 11 skipped** in 206.56 s, 452 snapshots passed, coverage + `coverage.json` written |
| `uv run --frozen python scripts/check_coverage.py` | gate passed for 46 modules; `subentry_flow.py` **100 %** (103/103, enforced), `value_links.py` **98.10 %** (334/338) |
| `uv run --frozen mypy` | Success: no issues found in 121 source files |
| `uv run --frozen pytest tests/value_links` | 122 passed (the package's own four suites) |

The four `value_links.py` lines still missing are two guards the fake's instant
replies never reach: cancelling a send task that is still running when the entry
unloads (545–546) and dropping a wanted value when the connection is lost in the
moment between a source change and the pump (590–592). The module is above the
>95 % bar the gate asks for; `subentry_flow.py` is at 100 % as the gate enforces.

Definition of done (`AGENTS.md` rule 12): `uv run --frozen prek run --all-files`
and `uv run --frozen pytest` pass on the pinned HA versions, `## Unreleased` is
updated, and the non-vacuity proof is stated (§3).

## 3. Non-vacuity evidence

Each row: the defect reintroduced in production code, the node that must fail
with it, and the line `prove_nonvacuous.sh` printed. The defect diffs live in
the machine's temp workspace (`b27-defects/d01…d21.diff`) and apply cleanly to
`26b54fe`; every run is the script's own fail-with/pass-without cycle on the
final tree. **20 of 21 non-vacuous; the 21st is a joint guard, recorded below.**

```
[PASS] d01-equal-value: test_a_change_goes_out_and_a_value_the_target_already_has_does_not
       fails with d01-equal-value.diff applied (1 failed), passes without it (1 passed).
[PASS] d02-edge-suppressed: test_a_pushbutton_link_sends_one_impulse_per_rising_edge
       fails with d02-edge-suppressed.diff applied (1 failed), passes without it (1 passed).
[SEE BELOW] d03-clamp: test_a_value_outside_the_targets_range_goes_out_clamped
       passes with d03-clamp.diff applied — jointly guarded, recorded.
[PASS] d04-step: test_the_current_value_goes_out_when_the_link_is_set_up (fails with / passes without)
[PASS] d05-unknown-fallback: test_a_source_a_numeric_link_cannot_read_sends_nothing[not-a-number]
[PASS] d06-timer-drop: test_a_burst_goes_out_as_its_newest_value_once_the_interval_is_spent
[PASS] d07-coalesce-oldest: test_a_burst_goes_out_as_its_newest_value_once_the_interval_is_spent
[PASS] d08-reconnect: test_the_current_value_goes_out_again_after_a_reconnect
[PASS] d09-unconfirmed-counter: test_three_accepted_sends_without_a_read_back_warn_once
[PASS] d10-warn-every-time: test_three_accepted_sends_without_a_read_back_warn_once
[PASS] d11-failure-log: test_a_refused_send_is_not_counted_as_unconfirmed
[PASS] d12-sensor-required: test_a_link_runs_without_its_sensor_platform
[PASS] d13-dead-link-crash: test_a_link_whose_target_left_the_structure_sends_nothing
[PASS] d14-empty-picker: test_a_miniserver_without_a_linkable_input_says_what_to_add
[PASS] d15-submit-recheck: test_an_input_the_logic_locked_between_the_picker_and_the_submit_is_refused
[PASS] d16-attribute-text: test_an_attribute_of_the_source_is_what_goes_out
[PASS] d17-empty-state: test_a_text_link_cuts_to_the_blocks_length_detail[an-empty-text-sends-nothing]
[PASS] d18-escaped-readback: test_a_text_read_back_asks_for_the_text_the_block_reports_not_the_text_that_went_out
[PASS] d19-lock-offered: test_the_reported_lock_decides_the_target[locked-by-logic]
[PASS] d20-junk-scale: test_junk_in_a_stored_number_reads_as_that_fields_default[text-is-not-a-scale]
[PASS] d21-state-filter: test_unknown_and_unavailable_never_open_a_text_send
summary: 20 / 21 non-vacuous
```

Each `test_…` is the node id under `tests/value_links/` named in the run
(`test_link.py`, `test_flow.py` or `test_transform.py` as the name shows); every
line is the script's own verdict with the fail-with/pass-without counts it
printed, trimmed to fit. Two suite decisions the proof run forced, recorded
here because they shaped the tests: a multi-send test installs its fake echo
rules *before* the first send (without a read-back each send holds the link for
the library's full 10 s verify timeout and the next send never happens inside a
test), and the sensor suite's file is `test_link_sensor.py` because the fast
pytest hook collects test modules by basename, which `test_sensor.py` already
occupies under `tests/platforms/`.

**d03-clamp, corrected in round 2.** The defect removes the manual
`min(max(scaled, min), max)` in `transform_value`. The test still passes with it
because the library's `command_set_value` clamps to the control's range on its
way to the wire, so no test of this integration alone can kill the defect. The
round 1 text here kept the manual clamp and justified it with the sensor's
"last value sent" — that reasoning was wrong, as the review said (finding 8):
the transform's *output* already is `command_set_value(scaled)`, so the wire
text, the sensor's record, the equal-value comparison and the read-back all come
from the library's one clamp, and the integration's was dead code. It is removed
in `11062ab`; removing it changed no test, no wire text and no sensor reading,
which is exactly what d03 had shown. The clamp tests stay and now say which
layer clamps.

Two rows guard absence with a bounded window (`pytest.raises(TimeoutError)`
around a 0.5 s `wait_until`) rather than a bare `async_block_till_done`: on a
local socket a rogue send lands within milliseconds, and the window is what
makes "nothing went out" a witnessed fact instead of a race — proven by d01 and
d21 failing exactly there.

## 4. Evidence

**[D] — documented, cited.** A virtual input is visualised as Pushbutton
("Virtual Input (Pushbutton)", `details.type` 71), Slider ("Virtual Input
(Slider)"), Switch ("Virtual Input (Switch)"), TextInput ("Virtual text input")
or UpDownLeftRight — *Structure File* v17, the "Covered Config Items" of those
sections; that set is `KIND_BY_TYPE` and nothing else. The command words
(`on`/`off`, `pulse`, the bare `{value}`, the text) are R4 §3.7 and the
library's builders (`foundation.md` §4 leaves the spelling there). A read-only
control (`restrictions` bit 1/5) and a locked one (`jLocked`) refuse commands —
`foundation.md` §5, the library's `is_writable`/`parse_lock`, so the target
filter is the library's gate and not a local rule. A `TextInput`'s length limit
is its `maxLength` detail (`text.md` §2).

**[O] — observed, already recorded.** A `Code 200` reply does not prove the
value arrived (`foundation.md` §4, R4 §2.8, F#27): hence the read-back on every
send and `unconfirmed` as a distinct outcome. `jLocked` streams as text carrying
`{"locked": <code>}` and is decoded by the library (F#28's family).

**[I] — inferred, waiting for hardware.** That rounding to the block's `step`
and clamping to its `min`/`max` is what Loxone itself does with an out-of-range
value (R4 §3.7) is `LC-B.27-1`, open; the code does it and says so. That a
`Pushbutton`'s `active` is a momentary press echo is `button.md` §3 with
`LC-B.16-2` open, which is why a pulse is never read back rather than checked
and called broken. The `min_interval` default of 5 s is this integration's own
choice (no document prescribes a rate) and is per-link and editable, so it needs
no live check.

**Live checks added:** `LC-B.27-1` (numeric rounding and clamping against a
real virtual-input Slider; the boolean half is testable in the owner's house,
the numeric half needs a volunteer with a `Slider`, because the house has
neither a Slider nor a TextInput nor an UpDownAnalog).

**Eligible targets in the test fixture.** The shared fixture house
(`tests/fixtures/LoxAPP3.json`) offers exactly two: "Hall Light" (`Switch`,
`…0000000000001001`) and "Hallway Button" (`Pushbutton`, `…0000000000005001`).
`tests/fixtures/controls/B.27.json` adds the numeric and text types the house
lacks — Slider, UpDownAnalog and two TextInputs, plus a read-only Slider, a
lockable Slider — so the eligibility filter, the numeric transform and the text
path are all exercised on the fake.

**Home Assistant APIs used, and their age at the floor.** Config subentries and
their flows (`ConfigSubentryFlow`, `async_get_supported_subentry_types`,
`hass.config_entries.subentries.async_init((entry_id, subentry_type), context=
{"source": …})`, `async_add_subentry`/`async_remove_subentry`,
`ConfigSubentryFlow.async_update_and_abort`, `_get_entry`,
`_get_reconfigure_subentry`) are the 2025.2–2025.4 developer-cycle shape
(`developers.home-assistant.io/blog/2025-02-16/config-subentries`,
`…/blog/2025-03-24/config-subentry-flow-changes`) and are unchanged at 2026.11.
The entity tag `config_subentry_id` on the add-entities callback
(`AddConfigEntryEntitiesCallback`, `homeassistant/helpers/entity_platform.py`)
and `ConfigEntry.get_subentries_of_type` are likewise older than this
integration's 2026.11.0 floor, so nothing here needs a compatibility branch.

**Library proposals (nothing was edited in `aioloxone`).**

1. `TextInput.typed_details.max_length` reads only the `maxLength` spelling
   (`controls/inputs.py`), while this integration's `text.py` helper (WP-B.19)
   accepts `max_length` as an alias per `text.md` §2. Since round 2 the value
   link reads through that helper too, so the parser's blind spot is invisible
   to this integration; it remains a trap for anyone reading
   `typed_details.max_length` directly. The fix belongs in the library's
   parser, not a second parse here (AGENTS.md rule 3: no protocol code in this
   repository).
2. `StructureIndex`/the snapshot exposes the reported `jLocked` value per
   control only as a raw state uuid; `value_links._lock_of` re-implements the
   three-line lookup (states → snapshot → `parse_lock`) that
   `entity.LoxoneEntity` also carries. If a third caller appears, the library is
   the place for `lock_of(control, snapshot)`.

## 5. Deviations from the prompt, and what is left for the owner

**Deviations.**

1. **`LC-B.27-1`, not `LC-I.B27-1`.** The card names its live check
   `LC-I.B27-1`; README §4.5 numbers new entries `LC-<WP>-<n>` and the file
   already follows that (`LC-B.23-1`, `LC-B.22-1`, …), so the id is `LC-B.27-1`
   and the card's table is the only place the old spelling stands.
2. **The unconfirmed state is diagnostics only** — decided by the test the card
   asked for, recorded in `docs/decisions/B.27-value-links.md`. No repair issue,
   no `value_link_unconfirmed` string, and **this tree has no `diagnostics.py`
   yet** (WP-B.29 owns it), so the sensor's attributes are the only surface for
   it today. When diagnostics lands, the counter belongs there too; the seam
   B.5 left (`commands.signal_unverified`) is untouched and still WP-B.29's.
3. **No registry row, so `SCHEMAS = ()`.** The card expects B.5's import line in
   `sensor.py` to receive the link sensors; a registry row is chosen by control
   type and cannot carry a `config_subentry_id`, while the sensor must be tagged
   with its subentry (that tag is what makes removal clean up). The sensors
   therefore arrive through `runtime.add_entities[Platform.SENSOR](…,
   config_subentry_id=…)`, the path WP-B.25 already uses, and `SCHEMAS` stays
   empty by design with the reason written above the line.
4. **The watcher is a dispatcher listener, not `entry.add_update_listener`.** HA
   2026.11 raises `ValueError: Config entry update listeners should not be used
   with OptionsFlowWithReload` for an entry that has a reloading options flow —
   which this entry has (`options_flow.py`), and the first version of this
   package broke `tests/config_flow/test_options.py` with exactly that. The
   watcher rides `SIGNAL_CONFIG_ENTRY_CHANGED`/`ConfigEntryChange.UPDATED` and
   reloads only when the stored links differ, so the token write on `entry.data`
   still never reloads (R7 §8.1).
5. **A `SelectSelector` has no option groups at 2026.11** (`SelectOptionDict` is
   `value` and `label` only), so the card's "control picker grouped by room" is
   a flat list ordered room by room with the room in the label
   `"Hall Slider (Hallway)"`.
6. **The card's "ask B.3's hook if one exists"** — none existed; `entry.py` grew
   one call after `start_updates()`, documented in its setup-order docstring
   (step 7).
7. **A link runs without its sensor when no `sensor` platform is loaded** for
   the entry instead of failing the entry's setup. Sending never depended on the
   diagnostic reading, and an entry that stops loading is worse than an entry
   without one. (This branch is what a test that narrows `PLATFORMS` hits.)
8. **A `Pushbutton` link gets no read-back** and a **text read-back is skipped**
   when the value contains a double quote (the read-back language cannot spell
   it). Both show as `no read back` rather than being guessed at.
9. **Docs placement.** `docs/integration.md` grows its own section; the
   `sensor` row of the platforms table is B.11's line and was not touched, so
   the link's sensor is described in the new section only. C.9 polishes.
10. **`quality_scale.yaml` is unchanged**: nothing this package adds turns a
    rule on or off — the entity, device, flow and translation rules it touches
    were already `done`, and `tests/test_quality_scale.py` passes with the new
    docs section.

**Left for the owner.**

- **D17** (value-picker storage) is still unanswered. The card's recommendation
  — one config subentry per link — is built and recorded as the default in
  `docs/decisions/B.27-value-links.md`. Question: *confirm config subentries per
  link, or ask for the `entry.options` list instead; nothing is frozen by a
  takeover here, so the answer is still cheap before the first release.*
- **`LC-B.27-1`**: needs a volunteer project with a "Virtual input (Slider)".
  Question: *may this be filed as a volunteer request (and by whom — the owner's
  own channel), and is the owner willing to run the boolean half at home on one
  of the house's `Switch` blocks?* (Round 1 said "two plain `Switch` blocks";
  WP-A.9 records the type, not a count — see review round 2, finding 13.)
- The two library proposals in §4 (the `max_length` alias in the parser, and a
  shared `lock_of(control, snapshot)`).

## 6. Review round 2

Review round 1 (`~/github/wt/B.27/B.27-review.md`, verdict FIX-FIRST) found 13
things; 1–10 and 12–13 are fixed here, one commit each. Finding 11 (the
no-sensor-platform branch) was **not** in this round's fix prompt and the
review itself marks its fix optional — it stands as deviation §5.7. Every code
or test row below was proven with `prove_nonvacuous.sh` on the final tree; the
"real failing line" column gives the pre-fix pytest line where one was captured,
else the script's own verdict. Defect diffs live in the machine's temp
workspace (`b27-defects/r*.diff`), not in the repo.

| Item | Change | Commit | Real failing line |
|---|---|---|---|
| 1 HIGH | Pulse on a real *off → on* change of the transformed value: `start()` and `_on_connection` skip edge targets, `_on_source` transforms both states of the event pair and needs a change. Four windowed tests, each closed by a delivery proof. | `febdd2f` | `E Failed: DID NOT RAISE <class 'TimeoutError'>` — ×4 (`test_a_pushbutton_link_sends_nothing_when_the_source_is_already_on`, `…_on_a_reload`, `…_on_a_reconnect`, `test_a_pushbutton_link_ignores_an_attribute_only_update`) |
| 2 HIGH | Offer only top-level controls (`structure.controls` — the same line `devices.device_control` reads); `link_from_subentry` refuses a `control.parent`. Tests merge the B.6 overlay: no LightControllerV2 circuit offered, an answer with one is `InvalidData`, a stored one builds no link, devices unchanged. | `3c8c243` | `E AssertionError: assert [('Hall Light…'], …] == [('Hall Light…'], …)` and `E AssertionError: assert ValueLink(…) is None` |
| 3 MEDIUM | Read the limit through `text.max_length_detail` (both spellings, junk is no limit, cap at 255) — function-local import because `registry` imports `sensor` which imports this module. Tests: `max_length` alias, a 0 limit, 400 capped, and that no limit reading can produce the empty command the contract refuses. | `8cf6869` | `E AssertionError: assert 'abcdef' == 'abcd'`, `E AssertionError: assert '' == 'some text'` (and the 400-vs-255 param's length-mismatch assert) |
| 4 MEDIUM | The watcher already compared the stored link *data* (grep before changing), so: tests only. Removal's absence is now a 0.5 s window after a delivery sentinel; a reconfigure to a new target proves the rocker takes the value and the slider stays silent. Deleting the reload, and a watcher comparing ids instead of data, each fail a test. | `5a8d5c5` | proofs `r04a` / `r04b` below (the tests passed before — they were vacuous, not red) |
| 5 MEDIUM | LC-B.27-1 rewritten: the raw values go to the plain command path `GET jdev/sps/io/<uuidAction>/<value>` (the route the planned `loxone_miniserver.send_command` action will use — `services-and-events.md` §1; grep: no `services.yaml` in this tree yet), the link only compares afterwards. Its Fail branches are now reachable. | `1cb7ba5` | docs only |
| 6 LOW | A fourth send matching the standing echo clears the record: `result` back to `confirmed`, `unconfirmed_sends` to 0; docstring says the clearing is per confirmed send, not per wall clock. | `af0fb1e` | proof `r06` below (m5 had shown the counter surviving) |
| 7 LOW | Docs and the constant's comment now say what `_record` does: `unconfirmed` from the **first** accepted-but-unreported send, `unconfirmed_sends` counts the run, the log warns once from three, a confirmed send clears. | `54e8341` | docs only |
| 8 LOW | Dead clamp removed from `_transform_numeric`; docstrings say where the clamp lives (the library's `command_set_value`); report §3 d03 reasoning corrected. | `11062ab` | no test can fail here — removal kept the full suite green, which *was* the finding |
| 9 LOW | The connected guard gets its test: the wire is silent without it too (a command on a closed session dies in the library), so the test pins what the guard actually changes — no `failed` record and no "did not go through" debug line per change across a drop — beside the absence window and the reconnect's exactly-one resend. The *second* equal-value return (`value_links.py:642`) stays uncovered: it is not in this round's fix list. | `673983c` | proof `r09` below |
| 10 LOW | `_finish`'s abort loses its pragma and gains a test: the target accepted, the lock report arriving while the transform form sits open, the final submit aborting with `value_link_target_unavailable` and storing nothing. `subentry_flow.py` stays 100 % (now 105/105). | `eaf9cf7` | proof `r10` below |
| 12 NIT | "owner decision D17" → "D17 default" in `value_links.py:1`, `subentry_flow.py:4` and the CHANGELOG line, as the decision doc and README already have it. | `aa586c6` | docs only |
| 13 NIT | The "two plain `Switch` blocks" count is gone wherever it stood (live check in `1cb7ba5`, this report's owner question now); the abort text reads "…left the reported structure, or logic or the project has it locked or read-only…" (fragment + regenerated `strings.json`/`translations/en.json`); the decision doc's entity id is `sensor.<device>_value_link` and its three-send wording became the per-send one. | `1cb7ba5`, `aa586c6` | docs only |

`sensor.md:670` (finding 13's last bullet): the spec row says the sensor shows
"where a control's input is currently linked", the code exposes no source
attribute — matching the card's Goal 5. `docs/spec/` is out of edit scope for
this WP (hard rule), so the mismatch is recorded here for the owner to settle
spec-side.

Proof re-runs on the final tree (`prove_nonvacuous.sh`, script's own lines):

```
[PASS] r01a-setup-pulse  :: test_a_pushbutton_link_sends_nothing_when_the_source_is_already_on
       fails with r01a-setup-pulse.diff applied (1 failed, 5 warnings in 0.39s), passes without it (1 passed)
[PASS] r01a-setup-pulse  :: test_a_pushbutton_link_sends_nothing_on_a_reload
       fails with r01a-setup-pulse.diff applied (1 failed, 5 warnings in 0.45s), passes without it (1 passed)
[PASS] r01b-reconnect    :: test_a_pushbutton_link_sends_nothing_on_a_reconnect
       fails with r01b-reconnect-pulse.diff applied (1 failed, 5 warnings in 1.24s), passes without it (1 passed)
[PASS] r01c-attribute    :: test_a_pushbutton_link_ignores_an_attribute_only_update
       fails with r01c-attribute-pulse.diff applied (1 failed, 5 warnings in 0.43s), passes without it (1 passed)
[PASS] r02a-offered      :: test_a_sub_control_sharing_a_virtual_input_type_is_not_a_target
       fails with r02a-subcontrol-offered.diff applied (1 failed, 5 warnings in 0.14s), passes without it (1 passed)
[PASS] r02a-offered      :: test_a_sub_control_of_the_light_controller_is_neither_offered_nor_answerable
       fails with r02a-subcontrol-offered.diff applied (1 failed, 5 warnings in 0.44s), passes without it (1 passed)
[PASS] r02b-built        :: test_a_stored_link_to_a_sub_control_is_not_built
       fails with r02b-subcontrol-built.diff applied (1 failed, 5 warnings in 0.14s), passes without it (1 passed)
[PASS] r03-textlimit     :: test_the_text_limit_is_read_the_way_the_text_platform_reads_it[the-other-spelling-of-the-detail]
       fails with r03-textlimit.diff applied (1 failed, 5 warnings in 0.15s), passes without it (1 passed)
[PASS] r03-textlimit     :: test_a_limit_that_leaves_nothing_to_send_never_reaches_the_command
       fails with r03-textlimit.diff applied (1 failed, 5 warnings in 0.15s), passes without it (1 passed)
[PASS] r04a-reload       :: test_removing_the_link_removes_its_sensor_and_stops_the_sending
       fails with r04a-reload-dropped.diff applied (1 failed, 5 warnings in 0.39s), passes without it (1 passed)
[PASS] r04b-reconfigure  :: test_a_reconfigured_link_stops_the_old_target_and_serves_the_new
       fails with r04b-reconfigure-ignored.diff applied (1 failed, 5 warnings in 5.44s), passes without it (1 passed)
[PASS] r06-no-clear      :: test_the_sensor_counts_accepted_sends_the_control_never_reports
       fails with r06-no-clear.diff applied (1 failed, 5 warnings in 0.53s), passes without it (1 passed)
[PASS] r09-guard         :: test_a_disconnected_link_sends_nothing_and_says_nothing_about_it
       fails with r09-guard-dropped.diff applied (1 failed, 5 warnings in 0.93s), passes without it (1 passed)
[PASS] r10-no-recheck    :: test_a_lock_that_arrives_while_the_transform_form_is_open_is_refused
       fails with r10-no-final-recheck.diff applied (1 failed, 5 warnings in 0.38s), passes without it (1 passed)
```

(Trimmed to the node and the two counts; the node ids are under
`tests/value_links/` as §3 spells them. The pre-fix red runs for items 1–3 were
captured while the defect still stood, before the fixes — the lines in the
table above are verbatim from those runs.)

### Round 2 verification (final tree, as run)

After commit `aa586c6`, working tree clean but for this report; the report
commit that follows is docs-only. `uv.lock` untouched (`git diff uv.lock`
empty). `tests/value_links` is 136 tests (122 + 14 new).

| Command | Last line |
|---|---|
| `uv run --frozen pytest` | `1328 passed, 11 skipped, 7 warnings in 206.17s (0:03:26)` (452 snapshots passed) |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 46 modules.` — `subentry_flow.py` **100.00** 105/105, `value_links.py` **98.58** 337/340 |
| `uv run --frozen prek run --all-files` | every hook `Passed` (ruff, format, mypy --strict, gitleaks, protected files, guard parity, fast pytest subset) |
| `uv run --frozen mypy` | `Success: no issues found in 121 source files` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/wt/B.27/aioloxone at b9b5ac2a2156f1cbe9a0ffad54d7b63a92113430 == /Users/alexandergeeraerts/github/aioloxone@main` |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `1328 passed, 11 skipped, 8 warnings in 207.72s (0:03:27)` |

The three `value_links.py` lines still missing shifted with the fixes and the
round 1 note's numbers no longer name them: 580–581 (cancelling a send task
still running when the entry unloads — the fake replies too fast for it), 642
(the second equal-value return in `_pump`, which `_offer` already makes on every
path the tests take), and one partial branch 496→498 (seeding the lock from a
snapshot that does not yet carry the control's `jLocked` value). The connected
guard, previously among them, is covered by `673983c`.

## Integrator fixes at merge

| Item | Change | Failing line before the fix |
|---|---|---|
| Review r2 finding 1 (HIGH) | A push-button link pulses only when the old state carried a value (`source_value(old) is not None`): a source that comes back on from `unavailable`, `unknown` or not existing yet is no rising edge. | `FAILED tests/value_links/test_link.py::test_a_pushbutton_link_sends_nothing_when_the_source_comes_back_on[unavailable]` (also `[unknown]`, `[absent]`) |
| Review r2 finding 3 (NIT) | The removal test's absence window asserts that the write count does not change, not only that `30` is absent. | test only |

Open, not fixed here: review r2 finding 2 (LOW, the link sensor's device is built from a bare identifier; only reachable when another entry refused the control during a takeover) and finding 4 (NIT, LC-B.27-1 raw write wording).
