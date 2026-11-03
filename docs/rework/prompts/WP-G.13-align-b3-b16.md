# WP-G.13: Align WP-B.3 … B.16 with the closed specs and the library (replaces F.10, part 1)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (prompt work: writes only `docs/rework/prompts/WP-B.{3..16}-*.md` and the header/dependency lines of `docs/rework/queue/RUN-B.{3..16}.md`) |
| Branch | `wp/G.13-align-b3-b16` off `main` |
| Depends on | WP-G.10, G.11, G.12 merged |
| Must merge before | the B.3 run (and every B.4–B.16 run) |
| Runs in parallel with | G.14 (disjoint files) |
| Size | M (≈ 1.5 days) |
| Owner | none |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-G.13 -b wp/G.13-align-b3-b16 main
    cd ~/github/wt/ha-loxone-miniserver-G.13

Read first: `AGENTS.md`; the merged `docs/spec/entities/*.md`; the G.10/G.11/G.12 reports; this review (K-ids); library `docs/contract.md`, `docs/spec/{testing,transport}.md`, `controls/*.md`, `*.pyi` and `WP-F.12.md` (`git -C ~/github/aioloxone show main:<path>`).

## Every package (B.3–B.16)

- Delete the dangling `L=~/github/aioloxone/src` line and the orphan "below the recommended floor" comment (E-12; B.14:178, B.15:176, B.16:188).
- `PARALLEL_UPDATES`: cite foundation §3 and state the value (0 sensor, binary_sensor, event; 1 the rest). B.6:113-114 drops "unless B.5…" (E-10).
- Delete every reading of the legacy-code audit (`01-current-state-audit.md` R1 rows) and replace it with the owning spec section (E-7). Lines:

  | Prompt | Lines |
  |---|---|
  | B.3 | 26-27, 207-208 |
  | B.4 | 61, 154 |
  | B.5 | 23-24, 136 |
  | B.6 | 27, 91, 144 |
  | B.7 | 21 |
  | B.8 | 21-22, 106 |
  | B.10 | 30 |
  | B.11 | 22-23, 146 |
  | B.12 | 22, 139 |
  | B.14 | 23, 73 |
  | B.15 | 24 |

- Remove every count, legacy uuid and legacy name; replace with "every record of your domain in `tests/snapshots/entity_names.json`" (E-8).
- Delete every commit hash, issue number and legacy `file:line`: B.3:44 and :207; B.6:142; B.8:106-112; B.12:140; B.13:125-128; B.14:135-138 and :185-187; B.7:32-35.
- Harness names from library testing.md §8.4, marked "pending gate": `MiniserverHarness`, `run_harness`, fixture `miniserver_harness`, `harness.push`/`push_text`, `harness.sent`, `harness.inject(Fault.…)`, `harness.fake.add_handler`. No consumer `fake_miniserver*`, `feed`, `sent_commands`, `drop_connection` or `stall_connection` (B.4:116; B.5:105, :239-245; B.6:102-103, :155; B.10:134; B.14:113; B.16:128).
- Platform packages never edit `unique_ids.py` (B.13:46-48, B.15:94-95, B.16:105-106).
- Replace invented `LC-B.<n>-<m>` ids with the spec's ids:

  | Prompt | Spec ids |
  |---|---|
  | B.6 | LC-F.8-1/2, F#29 |
  | B.8 | LC-R.5a-5, LC-A.10-2 |
  | B.9 | LC-A.11-1/2/4/5 |
  | B.10 | LC-A.11-6, `fan_override_duration` |
  | B.12 | LC-A.12-1/3, the F.9 LCs |
  | B.13 | the F.9 LC (renamed by G.10) |
  | B.14 | LC-F.8-3 |
  | B.15 | LC-R.5a-10 |
  | B.16 | F#21 + LC-A.10-4, F#17 + LC-A.10-5 |

## Per package

**B.3**
- L7: depends on B.1, A.7, A.8, the F.3 switch-over, the library `testing` lane (testing.md §8.4) and CG-F12-1. Replace `MiniserverClient` and `testing.FakeMiniserver` with "the session constructor A.6 exports (`MiniserverSession` contract) and `MiniserverHarness`".
- L38-45 and L124-128 order: `await session.connect()` → takeover hook → hub → runtime_data → forward → structure watch → `await session.start_updates()`. No HTTP-only bootstrap (transport §3.2/§3.7). Delete the issue reference.
- L98-101: construction per contract §Lifecycle: injected session, host, credentials, `ssl`, `token_store`, optional `structure_store` (CG-F12-7).
- L120: every `entry.data` key in `const.py`, including TLS.
- L131-134: `**event.token.to_mapping()`.
- L136-138: add `async_remove_entry` → the library token kill.
- L141-149 and L217-219: hub per foundation §1.2 as decided by G.10 (no MAC connection unless O1 changed), `serial_number`, `configuration_url`, the model fallback; firmware from the probe.
- L211 and L252: delete LC-B.3-1.
- L156-158: firmware check via `meets_minimum_firmware` plus the 10.2 note (CG-F12-6).
- L167-197: conftest uses a consumer-prefixed fixture over `miniserver_harness`.
- L240-242: non-vacuity "call `start_updates()` before forwarding" must fail.
- Runtime auth: `async_start_reauth`, not a raise from a callback (G.10).

**B.4**
- One serial normaliser for DHCP MAC, probe `snr` and msInfo, plus a lowercase colon-MAC test.
- The DHCP host update keeps a dyndns host under TLS.
- `title_placeholders` without the name.
- Reauth drops the token keys.
- The `unique_id_mismatch` string.
- Errors `LoxoneInvalidCredentialsError` → `invalid_auth` and `LoxoneUserDisabledError` → `user_disabled`.
- Create every options step and key of storage-layout §1: `areas`, `climate_auto_mode`, `fan_override_duration`, any duration G.11 kept; `legacy_compat`/`excluded` as declared fields that their packages wire.
- Drop the `async_probe_api_key` example.
- Header: not in parallel with B.5 (`const.py`).

**B.5**
- Identifiers `(loxone_miniserver, <uuidAction>)`; the window-contact device rule; circuit = the sub-control's own uuidAction.
- The eight shared attributes (keep `device_type` and `state_uuid`; lock trio `locked`, `locked_by`, `lock_reason`).
- No `suggested_area`; area via `area_id` under the option.
- Name the library helpers: `parse_lock`/`LockState`/`LockSource`/`is_writable`, `digital_value_is_on`, `parse_format`/`clean_unit`/`temperature_unit`.
- `NEW_SUFFIXES` is the full final list from storage-layout §3; the suffix test is keyed by (suffix, control type).
- Pre-wire `energy`, `health`, `unsupported`, `value_links` and media diagnostics into `sensor.py`, and `health` into `binary_sensor.py`, all named `SCHEMAS`.

**B.6**
- Controller on/off per light.md §2 with library tokens.
- Plain turn-on per §6.
- Effect = Miniserver strings only (delete "Manual").
- Controller ONOFF until LC-F.8-1.
- `Rgb`/`Lumitech` → COLOR_TEMP + HS; `TunableWhite` → COLOR_TEMP; no standalone ColorPickerV2.
- LightsceneRGB on/off only (F#22).
- Names `EIBDimmer`, `LightsceneRGB`, `LightControllerSwitch`, `Switch` (from `controls.inputs`), `percent_to_position`, `color_temp_range`, `plan_turn_on`, `PickerType`.
- Delete the house inventory counts and "nothing when already on".
- light.md §7 attributes.

**B.7**
- Every mood is a scene (including 0, 777, 778), gated on `generate_scenes`.
- Live add/remove/rename; a returning mood keeps its id; no delay.
- Type-511 scene id `<uuidAction>-scene` (`Pushbutton.is_scene`, `command_pulse`).
- Non-vacuity "an off-mood filter" must fail.

**B.8**
- `lamelle_command(..., jitter=0)`, jitter banned.
- `cover_kind`: no awning; 3 and 6 give no class.
- Gate position read-only until LC-R.5a-5.
- Helpers `jalousie_open_percent`, `gate_position_command`, `jalousie_auto_command`, `gate_stop_command`, `window_stop_command`.
- Delete "legacy device class".
- cover.md §6 attributes; safety/locked are attributes, not B.13 sensors.
- Sun automation from `autoActive` (G.11).

**B.9**
- Modes from `capability_modes`; TURN_ON/TURN_OFF aliases.
- One preset list (timerModes + Schedule + read-only Custom).
- `override_command` with the open-end fill; preset override without until.
- Option keys per storage-layout §1 as G.11 left them.
- `IRoomControllerV2`/`IRoomController`; `activeMode` via the library decode.
- Eco+ read-only; drop the step commands and the IRCv2 fan/swing commands (not in climate.md).
- The ADR is about the duration option, not "argument order".

**B.10**
- `setTimer/{fan_override_duration}/{speed}/{mode}/-1`; −2, −3, −1 and 0 semantics; 0 % is an override.
- No TURN_ON/OFF until LC-R.5a-3.
- Readings are B.11's sensors per sensor.md §2.8 (G.11).
- Presence is B.13's `<state uuid>` binary_sensor; delete the `fan.py` lines and the uuid.
- Helpers `ventilation_presets`, `ventilation_speed`.

**B.11**
- `sensor.py` imports the pre-wired `SCHEMAS`.
- Delete "the 1.1.1 fix".
- `-device_state` per sensor.md §6.
- Credentials via `StructureIndex.credential_state_uuids` and `CREDENTIAL_STATES` (CG-F12-8).
- Counters per §9.
- Comfort-cool sensor.
- No TextInput sensor.
- Tracker per §4.
- The notifications sensor continues.
- MessageCenter: one request per `changed` via `command()`.
- Presence lux/noise guarded per §10 (no declared exception).
- §2.8 ventilation rows owned here.
- `analog_value` only.
- `parse_window_states`.

**B.12**
- Storage `battery`/`measurement`/`%`.
- EFM per-node only behind LC-F.9-3; no EFM totals.
- Prices with no class or unit unless the token is a bare currency.
- Wallbox2 session as an attribute; PowerUnit `supply_time_remaining`.
- No Wallbox/PowerUnit binary sensors in 1.0.
- Contract values from storage-layout §3a, not sensor.md (E-22).
- F#19 stays open.
- Repair the garbled sentence at :158.

**B.13**
- Delete Goal 7 (`-locked`) everywhere, and add a test that no `-locked` entity exists.
- `infer_digital_kind`.
- Presence class `presence`; the occupancy move is refused.
- Smoke causes from `SmokeCause`.
- Window lock appears once a lock bit has been seen.
- Delete the B.12 dependency for binary states.

**B.14**
- Remaining and total seconds are switch attributes, not B.11 sensors.
- Lowercase `on`/`off`.
- `isStairwayLs` rule (`pulse`/`on`/refuse).
- Comfort override on only with reason 3; `override/{comfortId}` and `stopOverride`.
- LCV2 presence needs bits 0 and 1.

**B.15**
- Ids `/quit`, `/mute`, `/ack-filter-change`, `/confirm` (registered by G.10); smoke buttons only when `availableAlarms` advertises them.
- `updown_pulse_command`; library button names.
- Type 511 → B.7, never a button.
- Secured-alarm quit: report it as a gap.

**B.16**
- `event_types` `access_granted`, `access_denied`, `access_first_factor`, `access`.
- One `history_command()` per `historyDate` change via `command()`; `user` from `NfcAccessEvent.user`; never the credential states.
- Tracker event disabled by default.
- Tests echo the history reply with `harness.fake.add_handler`.
- Delete "NFC history polling".

**RUN cards B.3–B.16**
Re-sync line 3 and the Prerequisites line with each header:
- RUN-B.3: testing lane + CG-F12-1;
- RUN-B.5: A.8 in both lines;
- RUN-B.7 and RUN-B.15: ids now registered;
- RUN-B.11: A.10 and A.11 in both lines;
- RUN-B.8 and RUN-B.10: LC re-mapping.

## Rules

- Change prompts and RUN header lines only. A spec gap you find is reported, not filled.
- Clean room: when removing a legacy reference, never restate it. These prompts contain none of the forbidden words (AGENTS.md list).
- Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by`.

## Verification

    P='docs/rework/prompts/WP-B.'; F=$(ls ${P}{3,4,5,6,7,8,9,10,11,12,13,14,15,16}-*.md)
    grep -nE '\b[0-9a-f]{7}\b|upstream|#[0-9]{3}\b|01-current-state-audit|R1 §' $F             # nothing
    grep -nE '\(?[0-9]+ (core |energy )?records?\b|domain `[a-z_]+`: [0-9]+|[0-9a-f]{8}-[0-9a-f]{4}-' $F   # nothing
    grep -nE 'MiniserverClient|fake_miniserver\b|sent_commands|drop_connection|feed\(' $F       # nothing
    grep -nE 'L=~/github/aioloxone/src|NEW_SUFFIXES' $F                                         # NEW_SUFFIXES only in B.5
    grep -liE 'f[o]rk|py[l]oxone|jo[d]ehli|d26[6]d8e' $F                                        # nothing
    grep -n 'PARALLEL_UPDATES' $F                                                               # matches foundation §3
    uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/rework/prompts --report-only
    uv run prek run --all-files

## Report

A table "package → items closed (K/E ids)", spec or library gaps found, and grep counts before and after.
