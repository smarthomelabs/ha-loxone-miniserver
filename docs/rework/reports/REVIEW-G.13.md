# REVIEW-G.13: align prompts WP-B.3 … B.16 (branch `wp/G.13-align-b3-b16`, tip `96c13a4`)

Reviewed from a fresh detached worktree of `96c13a4`. Base: merge-base with
`main` is `b921ae5` (main has since taken only night-log commits, `eabd1b8`,
`3e84bae`); the package diff `b921ae5...96c13a4` is the audited set. Library
facts read with `git -C ~/github/aioloxone show main:<path>` only (shared
library checkout untouched); the review also used a `git archive` extract of
library `main` that is byte-identical to it (`docs/spec/testing.md` blob hash
matches).

## Verdict

**NOT MERGED.** Two hand-offs of the package's own source documents are not
carried (findings 1 and 2), one of them creating a direct contradiction
between the B.13 prompt and the merged RUN card. The rest of the package is
in good shape: scope, clean-room greps, verification battery and `prek` all
re-run green here.

## Findings (ranked)

1. `[PROBLEM]` `docs/rework/prompts/WP-B.13-binary-sensor.md:7` and `:182` —
   the G.12 hand-off "B.13's prompt must gain **B.12 merged first**"
   (`WP-G.12.md` §8 "To G.13"; already reflected in the merged
   `docs/rework/queue/RUN-B.13.md:3` "B.12 merged first", K-42) was not
   carried: `Depends on` still reads `WP-B.5, WP-A.9, WP-A.10 (merged)`, and
   `:182` now asserts "this package **does not wait for** or read B.12" —
   flatly contradicting the merged RUN card a runner pastes. The package
   prompt's "delete the B.12 dependency **for binary states**" is compatible
   with the queue order (don't *consume* B.12's work; still merge after it);
   the alignment collapsed both into a contradiction. Fix: `Depends on` →
   "WP-B.5, WP-B.12 (merged first — queue order per `RUN-B.13`; nothing of
   its output is consumed), WP-A.9, WP-A.10", and at `:182` keep only
   "does not read B.12's outputs".
2. `[PROBLEM]` `docs/rework/prompts/WP-B.16-event.md:7` — the G.12
   per-package CG-F12 table assigns **B.16 → CG-F12-8**
   (`WP-G.12.md` §2), `foundation.md` §11 requires "a prompt's **Depends on**
   line names the items", and the G.12 hand-off fixes the wording "applied
   to `contract.md` and implemented on library `main`". B.16's `Depends on`
   names no gate (the B.3 header shows the required shape), and the inline
   citation at `:106-107` lists `CREDENTIAL_STATES` surfaced as
   `StructureIndex.credential_state_uuids` — CG-F12-8" among "Code from
   earlier WPs" with no pending marker (`credential_state_uuids` itself is
   on library `main` — verified in `structure/index.pyi`; the *pending* part
   is `lastid` in ordering guarantee 5). Fix: add the gate to `Depends on`
   with the prescribed wording and mark the `:106` citation as pending.
3. `[SUGGESTION]` `docs/rework/prompts/WP-B.12-sensor-energy.md:168` — the
   `supplyTimeRemaining` row names the helper "(this package)", but the
   package's own prompt names the library helper and it ships on library
   `main`: `controls/energy.pyi` exports `supply_time_remaining(supply_time:
   int | None) -> datetime | None` and `controls/energy.md` documents Unix
   seconds with `0` = unknown — exactly the row's rule. Add
   `supply_time_remaining` to the `:122-124` "Code from earlier WPs" list and
   name it in the helper column; do not re-implement the conversion.
4. `[SUGGESTION]` `docs/rework/prompts/WP-B.11-sensor-core.md:184` — "−1 =
   no reading until its **§13 row** lands" cites a row `sensor.md` §13 does
   not contain (its rows are `LC-R.5a-10`, `LC-I.F7-2`, …); `sensor.md` §1
   pins that interim behaviour to "the library's WP-F.12 **public-API row**"
   (interface regeneration). Re-cite. The prompt should also carry the
   positive rule of `foundation.md` §6 — "the integration inherits the
   decoder and adds **no −1 rule of its own**" — which is the line G.10 §7
   ("−1 readings are data") is about; the current bullet states only the
   interim mapping.
5. `[NIT]` `docs/rework/prompts/WP-B.3-entry-runtime-harness.md:172-183` —
   G.10 §7's B.3 line lists "no `suggested_area`" among the hub rules; B.3's
   `hub_device_info` field list omits it (only B.5:69 states the global
   "No `suggested_area` anywhere"). One clause in the field list closes the
   letter of the hand-off.
6. `[NIT]` `docs/rework/reports/WP-G.13.md` (Verification) — the
   `citations.py` claim overstates: the tool **skips `docs/` except
   `docs/spec/`** (its own docstring), so the package-mandated run over
   `docs/rework/prompts` is a no-op — re-run here it reports "0 hit(s) in 0
   file(s)" and did **not** flag a planted probe (`miniserver.py:412`,
   `d266d8e`, `#123`) under `docs/rework/prompts/`. The claim "sanity-checked
   against a probe file, which it flagged" is not reproducible as written.
   The substantive check is the grep battery, which this review re-ran and it
   is clean. Fix the report wording; report the vacuous verification line to
   the owner (it comes from the G.13 package's own Verification block, so
   G.14's package prompt has the same dead command — same owner patch).

## Hand-off audit

| Hand-off (source) | Where it must land | Status |
|---|---|---|
| setup order `connect()` → hub → platforms → `start_updates()`, CG-F12-1 pending + `snapshot()` seeding fallback (G.10 §7) | B.3:50-54, 145-148, sem table :266, non-vacuity :305 | carried |
| hub: no MAC/IP, serial verbatim from probe `snr`, `sw_version` via `software_version_string`, no `suggested_area` (G.10 §7, O1) | B.3:173-183, :270, :277 | carried except `suggested_area` (finding 5) |
| B.4 owns EVERY option key + step; carried 3 + `climate_auto_mode` + `fan_override_duration` + `areas`; `legacy_compat`/`excluded` declared not rendered; no other package edits the flow (G.10 §7) | B.4:70-88 | carried; `climate_override_duration` correctly excluded per `climate.md` §1.4/O6, spec-row staleness reported (run report gap 1) |
| §3 closed id list = sole id source, frozen-vs-new keyed (suffix, control type); `PARALLEL_UPDATES` cites foundation §3 (G.10 §7) | B.5:190-199, :215; values 0 for sensor/binary_sensor/event, 1 elsewhere in B.6-B.16 | carried; list matches §3 "New ids" row-for-row (20 ids incl. both `<serial>-`) |
| B.6/B.7 read `generate_lightcontroller_subcontrols` / `generate_scenes`; `-scene` registered (G.10 §7) | B.6:51, B.7:23, :48-50, :53 | carried |
| build only registered ids; `-locked` NOT built (+ no-`-locked` test); `/confirm`,`-scene`,`-server_state`,`-client_state` may be; −1 is data; no presence→occupancy (G.10 §7) | B.13:58-59, :68-72, :134, :162, :167; B.15:43-46; B.11 −1 row (see finding 4); B.13:39-44 occupancy refusal | carried (B.21 leg belongs to G.14) |
| LC-I naming (G.10 §7); `LC-F.8-*`/`LC-R.5a-*`/`LC-A.*` stand per G.11 | all 14 files — `LC-B.*` count 0 | carried; `LC-I.F7-2`/`LC-I.F9-*` cite the spec spellings; unfiled entries reported (run report gap 5) |
| CG-F12 per-package table in Depends-on, wording "applied to `contract.md` and implemented on library `main`" (G.12) | B.3:7 exact wording | B.3 carried; **B.16 → CG-F12-8 not carried (finding 2)**; other 12 packages have no item in the table |
| testing-lane + §8.4 names gate on B.3 (G.12) | B.3:7, :117, :207-218 (names verified against testing.md §8.4: `MiniserverHarness`, `run_harness`, `miniserver_harness`, `push`/`push_text`, `sent`, `inject(Fault.…)`, `fake.add_handler`) | carried |
| B.13 gains "B.12 merged first" (G.12) | B.13 header | **not carried — contradiction (finding 1)** |
| B.4/B.5 `const.py` split, B.4 first, keys vs constants, both headers (G.12) | B.4:8, B.5:8 | carried |
| media diagnostics via `media_diagnostics.SCHEMAS`, `sensor.py` is B.11's only (G.12) | B.5:211, :225-230 | carried (B.5 pre-wire; B.21 file is G.14's) |
| harness registration sentence + `HASocketBlockedError.instances` clearing (REVIEW-G.1) | B.3:219-227 verbatim in spirit (`aioloxone.testing` via `tests/conftest.py`, `-p no:aioloxone`, never a second registration, `instances` cleared) | carried |
| G.11 B-lanes: B.9 `LC-I.G11-1/2` gates (B.9:44, :61, :147, :165); B.11 §2.8 single reading inventory, fan keeps none (B.10:130, B.11:91, :176, :212); B.7 `-scene` §3 registration (B.7:48) | | carried |
| RUN-card re-syncs (package §RUN cards) + owner-line LC re-maps | line 3 / Prerequisites / item-5 lines only, 11 cards; B.11 line 3 already correct upstream | carried; scope-conformant, deviations declared in the run report |

## Spot-checks (all against merged spec / library `main`, never a switched checkout)

| # | Claim | Source | Result |
|---|---|---|---|
| 1 | CG-F12-1 = `connect()`/`start_updates()` split; -6 = pre-connect firmware check; -7 = `structure_store` seam; -8 = `lastid` in ordering guarantee 5 | library `WP-F.12.md` §table | match |
| 2 | ~40 library names cited across the 14 prompts (`MiniserverSession`, `software_version_string`, `meets_minimum_firmware`, `parse_lock`/`LockState`/`LockSource`/`is_writable`, `digital_value_is_on`, `infer_digital_kind`, `parse_format`/`clean_unit`/`temperature_unit`, `parse_window_states`, `lamelle_command`, `jalousie_open_percent`, `gate_position_command`, `jalousie_auto_command`, `gate_stop_command`, `window_stop_command`, `ventilation_presets`/`ventilation_speed`, `updown_pulse_command`, `command_pulse`, `is_scene`, `capability_modes`, `override_command`, `OVERRIDE_UNTIL_OPEN`, `tracker_entries`, `nfc_access_events`/`NfcAccessEvent`/`NfcHistoryType`, `parse_notification`, `history_command`, `LoxoneLockedError`, `StateValue`, `alarm_ack_command`/`mute_command`/`confirm_command`, `storage_percent`, `parse_wallbox_session`, `device_info_flags`, `supply_time_remaining`, `PickerType`, `plan_turn_on`, `color_temp_range`, `EIBDimmer`, `LightsceneRGB`, `LightControllerSwitch`, `percent_to_position`, `credential_state_uuids`) | library `main` `docs/provenance/interface/**.pyi` | all present; the only omission is B.12 *not naming* `supply_time_remaining` (finding 3) |
| 3 | `NEW_SUFFIXES` = §3 "New ids" in full | `storage-layout.md` §3:59-78 | match (20 ids; `/mute` (suffix, control type) rule mirrors §3's note) |
| 4 | option keys + defaults (carried 3, `climate_auto_mode`, `fan_override_duration`, `areas`, `legacy_compat`, `excluded`; dropped `generate_groups`/`generate_scenes_delay`) | `storage-layout.md` §1:91-115 | match |
| 5 | setup order + `PARALLEL_UPDATES` 0/1 rule | `foundation.md` §3 | match |
| 6 | event types `access_granted`/`access_denied`/`access_first_factor`/`access` | `event.md`:24, :130-133 | match |
| 7 | `isStairwayLs` pulse/on/refuse, comfort reason 3, `override/{comfortId}`/`stopOverride`, LCV2 presence bits 0 **and** 1 | `switch.md`:46-51, :63, :72, :74-76 | match |
| 8 | `setTimer/{interval}/{speed}/{modeId}/-1`, `setTimer/0`, −1/−2/−3 semantics, TURN_ON/OFF gated on `LC-R.5a-3` | `fan.md`:44-77, :108-124 | match |
| 9 | moods `0`/`777`/`778` are entries; `-scene` hyphen vs frozen `/scene` select | `scene.md`:26-27, :63; `storage-layout.md` §3:73 | match |
| 10 | LC ids cited exist: `LC-F.8-1/2/3`, `LC-R.5a-3/5/9`, `LC-A.9-4`, `LC-A.11-*`, `LC-A.12-1/3`, `LC-I.G11-1/2` | `LIVE-CHECKS.md`, spec files | exist; `LC-I.F7-2`/`LC-I.F9-2…6` cited by spec, unfiled — reported as gap, not silently invented |
| 11 | −1 interim behaviour (`analog_value` still maps −1→None on shipped interface) | library `docs/controls/inputs.md`:15-16, `LOXONE_ERROR_VALUE` in `inputs.pyi`; `sensor.md` §1 | interim statement true; §13 pointer wrong (finding 4) |
| 12 | `supplyTimeRemaining` "0 means unknown, never 1970" | `sensor.md`:253; library `energy.md`:52 | match |

## Clean-room / process

- Scope `b921ae5...96c13a4 --name-only`: 14 `docs/rework/prompts/WP-B.3…16`,
  11 `docs/rework/queue/RUN-B.*` (line 3 / Prerequisites / item-5 pointer
  lines only — inspected every hunk), 1 report. Zero `docs/spec/`, zero
  code/tests, zero B.17+/C.* files. Night-log and `main` files untouched.
- Package verification battery re-run: hashes/`upstream`/`#NNN`/audit/R1 §,
  counts/uuid-family, `MiniserverClient`/`fake_miniserver`/`sent_commands`/
  `drop_connection`/`feed(`, `L=~/github/aioloxone/src` — all **0**;
  `NEW_SUFFIXES` only in B.5; forbidden-word grep 0. `LC-B.*` count 0.
- `uv run --frozen prek run --all-files` in the review worktree (library
  resolved through the run report's left-behind `git archive` extract,
  verified byte-identical to library `main`): **16/16 hooks Passed**, mypy
  `--strict` and fast pytest subset included.
- Trailers: `git log 24891ba..96c13a4 --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'` → nothing.
- Secrets grep over the diff: rule prose only, no values; the only serials
  are the synthetic `504F94000001` fixtures the prompts freeze.
- `git merge-tree --write-tree main wp/G.13-align-b3-b16` onto `main`
  `3e84bae`: **clean** (informational — nothing merged).

## Fixes needed to pass

Findings 1 and 2 (prompt text only; each is a one-line header edit plus one
in-body marker). Findings 3-6 are the run's choice or owner-follow-up notes.
Re-dispatch with those two carried and this file amended, then re-review.

NOT MERGED
