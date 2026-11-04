# WP-G.13 run report — align WP-B.3 … B.16 with the closed specs and the library

Branch `wp/G.13-align-b3-b16` (off `main` at `b921ae5`): one commit per
package, a RUN-card commit, and this report. Prompt files and RUN
header/dependency lines
only; no `docs/spec/`, no code, no `pyproject.toml`/`uv.lock` in any commit.

## Package → items closed

| Package | Items of the package closed (per-package bullets + shared rules) |
|---|---|
| B.3 | all 12: depends line with CG-F12-1 + testing lane; two-phase setup order; contract-§Lifecycle construction; `const.py` entry keys; `**event.token.to_mapping()`; `async_remove_entry` kill; hub per foundation §1.2; `meets_minimum_firmware` + 10.2 note; conftest over `miniserver_harness`; non-vacuity `start_updates()` order; `async_start_reauth`; LC-B.3-1 deleted |
| B.4 | all 9: serial normaliser + lowercase-MAC test; dyndns host under TLS; `title_placeholders`; reauth token drop; `unique_id_mismatch`; `LoxoneInvalidCredentialsError`/`LoxoneUserDisabledError`; every storage-layout §1 options key (legacy_compat/excluded declared-not-rendered); probe example dropped; const.py split vs B.5 (both headers) |
| B.5 | all 6: identifiers/circuit/window-contact rule; eight shared attributes + library helper names; no `suggested_area`; `NEW_SUFFIXES` full §3 list keyed by (suffix, control type); SCHEMAS pre-wire (`energy`/`health`/`unsupported`/`value_links`/media into `sensor.py`, `health` into `binary_sensor.py`) |
| B.6 | all 9: §2 on/off + tokens; §6 plain turn-on; effects = Miniserver strings; ONOFF until `LC-F.8-1`; colour classes; LightsceneRGB on/off; library names; counts/"already on" deleted; §7 attributes |
| B.7 | all 4: every mood incl. 0/777/778 gated on `generate_scenes`; live add/remove/rename keeps id, no delay; `<uuidAction>-scene` (is_scene, pulse); off-mood non-vacuity |
| B.8 | all 7: `lamelle_command(position, jitter=0)`; `cover_kind` no awning, 3/6 classless; gate position read-only `LC-R.5a-5`; five helper names; legacy device class deleted; §6 attributes, safety/locked are attributes; `autoActive` |
| B.9 | all 7: `capability_modes` + TURN_ON/OFF aliases; one preset list; `override_command` + `OVERRIDE_UNTIL_OPEN`, preset overrides without until; option keys per §1 as G.11 left them; decode helpers; Eco+ read-only (`LC-A.11-7`), step/IRCv2 fan/swing dropped; ADR = duration option, not argument order |
| B.10 | all 5: `setTimer/{fan_override_duration}/{speed}/{modeId}/-1` + −1/−2/−3/0 semantics, 0 % is an override; no TURN_ON/TURN_OFF until `LC-R.5a-3`; readings = `sensor.md` §2.8 (B.11); presence = B.13's binary_sensor (uuid from the snapshot oracle, fan.py lines named); helpers `ventilation_presets`/`ventilation_speed` (+ all builders verified against the library stub) |
| B.11 | all 13: `SCHEMAS` import names; "1.1.1 fix" deleted; `-device_state` = bitmap per §6; `CREDENTIAL_STATES` via `StructureIndex.credential_state_uuids` (CG-F12-8); counters per §9; comfort-cool; no TextInput sensor; Tracker per §4; notifications continue; MessageCenter one request per `changed` via `command()`; presence guarded per §10 without a declared exception; §2.8 rows owned here; `analog_value`; `parse_window_states` |
| B.12 | all 8: storage battery/measurement/% with raw fallback; EFM root nodes behind `LC-I.F9-3`, no totals; price rows with no class/unit unless bare currency (`LC-I.F9-6`); wallbox `session` attribute, `supplyTimeRemaining` timestamp (0 = unknown); no Wallbox/PowerUnit binary sensors in 1.0; contract values from `storage-layout.md` §3a; F#19 kept open; the garbled Tests sentence repaired |
| B.13 | all 6: Goal 7 (`-locked`) deleted everywhere + a test that no `-locked` entity exists; `infer_digital_kind`; class `presence`, occupancy move refused; `SmokeCause`/`smoke_causes` with verbatim names and registered `-cause_` ids; window `-lock` after a lock-bit push or registry presence; B.12 dependency deleted |
| B.14 | all 5: countdown remaining + total as switch attributes (no B.11 sensor); lowercase `on`/`off`; `isStairwayLs` pulse/on/refuse; comfort override only reason 3 via `override/{comfortId}`/`stopOverride`; LCV2 presence bits 0 **and** 1 |
| B.15 | all 4: registered ids `/quit` `/mute` `/ack-filter-change` `/confirm`; smoke buttons only with `availableAlarms`; `updown_pulse_command` + library button names; type 511 → B.7, never a button; secured-alarm `quit` reported as a gap |
| B.16 | all 5: four `event_types`; one `history_command()` per `historyDate` change via `command()`, `user` from `NfcAccessEvent.user`, never credential states; tracker event disabled by default; tests echo the history reply with `harness.fake.add_handler`; "NFC history polling" deleted; CG-F12-8 carried |
| shared | `L=~/github/aioloxone/src` and the orphan floor comment gone from all cards; `PARALLEL_UPDATES` values + `foundation.md` §3 citation in every platform card (0 for sensor/binary_sensor/event, 1 otherwise); audit rows replaced by the owning spec sections in B.3/B.4/B.5/B.6/B.7/B.8/B.10/B.11/B.12/B.14/B.15; counts and uuid-family literals replaced by "every record of your domain in `tests/snapshots/entity_names.json`"; hashes/issue numbers/legacy `file:line` gone; harness names from testing.md §8.4; platform cards never edit `unique_ids.py` (B.13/B.15/B.16 explicit); invented `LC-B.<n>-<m>` replaced by the spec ids (table), with `LC-I.B4-1`/`LC-I.B5-1`/`LC-I.B7-1` for the three integration-own gates that have no spec id |
| RUN cards | line 3 + Prerequisites re-synced: B.3 (testing lane, CG-F12-1 with the "applied to `contract.md` **and** implemented on library `main`" wording), B.5 (A.8 both lines), B.7 + B.15 (ids registered), B.11 (A.10 + A.11 both lines), B.8 + B.10 (LC re-mapping) |

## Spec or library gaps found (reported, not filled)

1. `storage-layout.md` §1 still lists the `climate_override_duration` option
   row, which `climate.md` §1.4 (owner decision O6) retires — the row should
   go, or move to the dead-options table like `generate_scenes_delay`.
2. `button.md` §1 still calls `<uuidAction>/confirm` "new id, pending
   registration", but `storage-layout.md` §3 registers it (and lists it as
   added) — the `button.md` row needs the resync G.10 left behind.
3. The G.13 LC table cites `LC-F.8-1/2/3` for B.6/B.14; the entries filed in
   `LIVE-CHECKS.md` still carry exactly those ids, while earlier hand-offs
   speak of `LC-I.F8-*` renames — prompts cite the spelling actually filed
   (`LC-F.8-*`); the rename remains an owner patch, not a prompt choice.
4. The package's B.15 row says `LC-R.5a-10`; the filed rocker check is
   `LC-R.5a-9` (type string + impulse verbs, with `LC-A.9-4`) — `LC-R.5a-10`
   is the sensor/message-centre entry. The prompt cites the spec ids.
5. `LC-I.F7-2` and `LC-I.F9-2…F9-6` are cited by `sensor.md`,
   `binary_sensor.md` and `storage-layout.md` but have no entries in
   `LIVE-CHECKS.md` yet — filing them is the same owner patch family as (3).
6. Secured-alarm `quit` (does it need a code first?) is not settled by the
   documents — carried as a B.15 report gap, per package.
7. Library-G.5 check (orchestrator note, G.4 blocked): none of the B.3–B.16
   prompts cites library `G.5` or the guard lanes — the only "guard" wording
   is the integration's own duplicate-uuid hook in B.5 (C.4 owns it), the
   `sensor.md` §10 guarded presence path, and a research-copy section title.
   Nothing needed neutralising; guards stay byte-identical and the library
   lanes own them.

## Verification

Run in the worktree, battery exactly as the package gives it over the 14
prompt files:

| Check | Before (`main`) | After |
|---|---|---|
| hashes / `upstream` / `#NNN` / `01-current-state-audit` / `R1 §` | 28 | 0 |
| counts / `domain ...: N` / uuid-family literals | 16 | 0 |
| `MiniserverClient` / `fake_miniserver` / `sent_commands` / `drop_connection` / `feed(` | 19 | 0 |
| `L=~/github/aioloxone/src` / invented `LC-B.<n>` / orphan floor comment | 63 | 0 |
| forbidden words (`fork`/`py…`/`jo…`) | 0 | 0 |
| `NEW_SUFFIXES` | — | only B.5, as required |
| `PARALLEL_UPDATES` | — | every platform card cites `foundation.md` §3 with the value |

- `citations.py docs/rework/prompts --report-only` (script taken from library
  `main`, `git archive`): **vacuous, corrected in the re-run below** — the
  tool skips `docs/` except `docs/spec/` (its own docstring), so the run
  reports `0 hit(s) in 0 file(s)` for this path and flags nothing there.
  The pass-1 claim that a probe file was flagged is not reproducible for
  `docs/rework/prompts` (the probe was inside the skipped tree); the
  substantive clean-room check over the prompts is the grep battery above.
- `uv run prek run --all-files`: **all hooks Passed** (mypy --strict and the
  fast pytest subset included).
- Library facts read with `git -C ~/github/aioloxone show main:<path>` only;
  every builder/helper/class named in the twelve touched prompt files exists
  on library `main`.

## Deviations and notes for review

- Beyond the five listed RUN-card re-syncs, the owner lines of RUN-B.6,
  B.9, B.12 and B.16 were re-mapped too: they pointed at the `LC-B.*` family
  the prompts no longer contain, so leaving them would have created dangling
  ids (same LC re-mapping item).
- The session inherited stale in-context copies of B.10/B.11: their first
  alignment pass in an earlier turn went to a phantom copy outside this
  repository (two commit hashes it reported do not exist in this object
  database; the shared checkout was verified clean at `b921ae5` throughout).
  Both packages were re-aligned from disk in this run, and the B.9 commit
  message was corrected to match its actual content.
- Worktree location: the sandbox denied `~/github/wt`, so the worktree lives
  at `ha-loxone-miniserver/.git/wt/G.13`. For the package verifications the
  repo's own `scripts/link-aioloxone.sh` pointed the local (uncommitted,
  since restored) `pyproject.toml`/`uv.lock` at a read-only `git archive`
  extract of library `main` under `.git/g13-aioloxone-main`; that extract and
  the `.git/wt/aioloxone` symlink remain so a reviewer can re-run `uv run
  prek` in place — they live under `.git/` and touch neither repository.
- Commits carry no AI attribution trailers and no `Signed-off-by`.
  Non-vacuity proofs are the packages' own work (prompt work: each prompt
  keeps an explicit non-vacuity bullet, and the two whose old bullet was
  stale — B.9, B.10 — were rewritten).


## Re-run (pass 2, 2026-11-04, after `REVIEW-G.13.md`)

All six findings fixed on top of `96c13a4`/`851b70a` (both untouched); prompt
files and this report only. Library facts re-verified with
`git -C ~/github/aioloxone show main:<path>` only (shared checkout never
switched); the verification ran against a fresh `git archive` extract of
library `main`, byte-identical to the pass-1 extract (only `__pycache__`
directories differ).

| Finding | Fix |
|---|---|
| 1 (PROBLEM) | `WP-B.13-binary-sensor.md:7` now reads "WP-B.5, WP-A.9, WP-A.10 (merged) · **WP-B.12 merged first** — queue order per `RUN-B.13` (nothing of B.12's output is consumed; the order is the queue's, not a data dependency)", mirroring the merged `RUN-B.13.md:3`; `:182` no longer says "does not wait for", now "does not read B.12's outputs; it still merges after B.12 per the `RUN-B.13` queue order" — contradiction with the RUN card gone, the package prompt's "delete the B.12 dependency for binary states" preserved as the no-consumption half |
| 2 (PROBLEM) | `WP-B.16-event.md:7` `Depends on` names the gate with the prescribed wording: "**and the library gate CG-F12-8, applied to `contract.md` and implemented on library `main`** (`lastid` added to ordering guarantee 5 — not "WP-F.12 merged": `foundation.md` §11; until it lands, `services-and-events.md` §2's credential-shim rule applies)"; the body citation at `:105-108` now carries the pending marker — "`credential_state_uuids` is on library `main` today, the open half is `lastid` in ordering guarantee 5" (both halves verified: `credential_state_uuids` in `structure/index.pyi:18` on `main`, CG-F12-8 = `lastid` per `foundation.md` §11) |
| 3 | `WP-B.12-sensor-energy.md`: `supply_time_remaining` added to the "Code from earlier WPs" `aioloxone.controls.energy` list (`:125`) — shipped on library `main` (`controls/energy.pyi:110`: `supply_time_remaining(supply_time: int | None) -> datetime | None`, in `__all__`; `controls/energy.md`: Unix seconds, `0` = unknown) — and the `supplyTimeRemaining` semantics row (`:169`) names the library helper instead of "(this package)", with "do not re-implement the conversion" |
| 4 | `WP-B.11-sensor-core.md:184` cites what the merged `sensor.md` §1 actually pins — "until the library's WP-F.12 **public-API row** lands (interface regeneration, per `sensor.md` §1)" (the §13 pointer is gone; §13 has no such row) — and carries the `foundation.md` §6 positive rule: "the integration inherits the decoder and adds **no −1 rule of its own**"; Source column now `sensor.md` §1, `foundation.md` §6 |
| 5 | `WP-B.3-entry-runtime-harness.md:182-183`: the `hub_device_info` field list ends "`configuration_url` built from the entry's host/port/TLS; **no `suggested_area`** (areas arrive via the option in B.4/B.5)" |
| 6 | The Verification bullet above (`:71-77`) now states the truth: the package-mandated `citations.py docs/rework/prompts --report-only` run is **vacuous** — the tool skips `docs/` except `docs/spec/` (its own docstring and `SPEC_PREFIX`) — and the pass-1 probe claim is retracted. Re-proved here: with a planted probe (`miniserver.py:412`, `d266d8e`, `#123`) under `docs/rework/prompts/` the tool still reports `0 hit(s) in 0 file(s)`. The substantive clean-room check over the prompts is the grep battery, re-run below and clean. **Owner follow-up (as the review notes):** the dead command comes from this package's own Verification block, so `WP-G.14-*.md` carries the same no-op line — same owner patch. As real coverage, `citations.py docs/spec --report-only` was run here (read-only, `--report-only`): **1 hit** — `docs/spec/entities/storage-layout.md:17` names the legacy entry title `PyLoxone` (a wire/`storage` literal the takeover must reproduce, not a derivation citation). It is pre-existing on `main`, outside this package's file set, and reported, not touched |

Re-verification in this re-run: the package grep battery (hashes/`upstream`/
`#NNN`/audit/`R1 §`, counts/uuid-family, `MiniserverClient`/`fake_miniserver`/
`sent_commands`/`drop_connection`/`feed(`, dangling `L=`/`NEW_SUFFIXES` only
in B.5, forbidden words, `LC-B.*` count 0) — all clean; `uv run --frozen prek
run --all-files` in a scratch worktree with `../aioloxone` resolved to the
fresh `git archive` extract of library `main` — **16/16 hooks Passed**.
New commits carry no AI attribution trailers and no `Signed-off-by`.
