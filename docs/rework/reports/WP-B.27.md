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

## 2. Verification (final tree, as run)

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

**d03-clamp, recorded, not hidden.** The defect removes the manual
`min(max(scaled, min), max)` in `transform_value`. The test still passes with it
because the library's `command_set_value` clamps to the control's range on its
way to the wire, so the removal is unobservable through the public API — the
clamping is *jointly* guarded (integration + library) and no test of this
integration alone can kill the defect. The manual clamp stays: it is what makes
the sensor's "last value sent" the number the block receives, and rule 3 forbids
fixing it by removing the library's half.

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
   accepts `max_length` as an alias per `text.md` §2. A value link therefore
   falls back to the 255-character platform maximum on a structure file that
   spells it `max_length`. The fix belongs in the library's parser, not a second
   parse here (AGENTS.md rule 3: no protocol code in this repository).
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
  of the two plain `Switch` blocks?*
- The two library proposals in §4 (the `max_length` alias in the parser, and a
  shared `lock_of(control, snapshot)`).
