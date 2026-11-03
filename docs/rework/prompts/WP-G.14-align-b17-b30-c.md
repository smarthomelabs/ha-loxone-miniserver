# WP-G.14: Align WP-B.17 … B.30 and WP-C.1 … C.10 (replaces F.10, part 2)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (prompt work: writes only `docs/rework/prompts/WP-B.{17..30}-*.md`, `WP-C.*.md`, and the header/dependency lines of the matching `docs/rework/queue/RUN-*.md`) |
| Branch | `wp/G.14-align-b17-b30-c` off `main` |
| Depends on | WP-G.10, G.11, G.12 merged (G.12 renames the C.8 file) |
| Must merge before | wave 8 (B.17–B.30) and every C run |
| Runs in parallel with | G.13 (disjoint files) |
| Size | M–L (≈ 2 days) |
| Owner | none |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-G.14 -b wp/G.14-align-b17-b30-c main
    cd ~/github/wt/ha-loxone-miniserver-G.14

Read first: as G.13, plus `storage-layout.md` and `services-and-events.md` as G.10 closed them.

## Every package

- The common items of G.13 ("Every package"), at:
  - the `L=` lines: B.17:160, B.18:163, B.19:146, B.20:171, B.21:178, B.22:179, B.23:166, B.24:179, B.25:201, B.26:192, B.27:198, B.28:183, B.29:204, B.30:184, C.1:240, C.2:210, C.3:237, C.4:219, C.5:206, C.6:201, C.7:184;
  - the orphan comments: B.17:161 … C.1:241.
- Legacy-named cache paths and line references become page references: B.18:23-25, B.21:25-26, B.22:23-26, B.24:26 and :112, B.27:29-33.
- Legacy issue numbers are deleted: B.22:30, B.27:24-25, C.5:99. The private-notes paths are deleted: B.18:31-35, B.20:109, B.23:25-27.
- HA core citations (`homeassistant/...py:NN`) stay; legacy `file.py:NN` goes.
- `PARALLEL_UPDATES`: cite foundation §3 (the values already match).
- Harness names as in G.13: B.25:146-148, B.27:146/:151, C.1:7/:94-96, C.2:153, C.3:174, C.7:70-71.

## Per package

**B.17**
- Delete the IntercomV2 "play answer" select (goal 3, :75-77, report line).
- The scene select is read-only, never by name.
- Radio: "all off" only with a non-empty `allOff`, no fallback, numeric-id order.
- Sun automation from `autoActive` (`jalousie_auto_mode`), with no optimistic Shade.
- One LC (LC-R.5a-13).

**B.18**
- "Rejected, not clamped".
- `error` on both input kinds.
- Missing min/max → skip; placeholder range; `increase_only`.
- Delete the `number_command` row.

**B.19**
- No TextInput sensor exists (:28-30, :116-117).
- `max_length` (alias `maxLength`, cap 255).
- Raw text; the library escapes (LC-A.9-5).

**B.20**
- Depends on A.6/A.7 and CG-F12-2.
- ARMING = **not** armed + future `armedAt` (K-56); level ≥ 1 → triggered; no PENDING.
- `requires_code(is_secured=…)`; `MiniserverSession.secured_command`; `LoxoneSecuredCodeError` → `invalid_code`.
- Attribute list per §5.
- No quit/trigger on the panel.
- `alarm_delay` instead of timebase.

**B.21**
- `-server_state` and `-client_state` enum diagnostic sensors through the B.5 pre-wire.
- Volume rule per §4 with `accepts_absolute_volume`.
- Delete `async_play_favourite`; `PAUSE`.
- TTS encoding is the library's (LC-A.12-4).
- F#5–F#7 stay open.
- `presence` is not a media command.
- §2 attributes.
- B.28 depends on the TTS part only.

**B.22**
- Depends on CG-F12-3 and LC-F.12-5; the image goal is blocked until `fetch_file` exists.
- Ids `-camera` and `-last-visitor` (no `unique_ids.py` edit).
- `resolve_stream_url`, `stream_url_from_address`, `parse_secured_details`, `parse_last_bell_events`, `Intercom.stores_bell_images`.
- No STREAM, no fallback URL.
- Observation time plus the `last_bell_stamp` attribute.
- Credential lifetime per camera.md §3; `device_state` attribute.
- `add_handler` instead of an own fake.

**B.23**
- Current conditions from the `actual` table, no precipitation; forecast in mm per entry; `datetime` from the library.
- `WeatherCondition.from_type_id`.
- `solar_radiation` is an attribute.
- LC-R.5a-14 / LC-A.12-5.
- No `NEW_SUFFIXES` edit.
- Non-vacuity "double conversion fails".

**B.24 (deferred)**
- Delete the library sub-package; depend on the library irrigation implementation.
- `command_select`; zones 0–7; zone 8 per valve.md; one LC (G.11 decision).
- `-locked` is gone; lock per lock.md.

**B.25**
- CG-F12-7, LC-F.12-4.
- Ownership adds `stale.py`, `__init__.py`, `entity.py`, the area record store, plus a seeding API for C.3.
- Stale rule per foundation §1.3 (uuid anywhere, case-insensitive; more than half → log only), and the takeover skip (G.10).
- Hub refused.
- `StructureStore` / `structure_store=`; `StructureDiff(..., last_modified_changed)`; `StructureChanged(last_modified)` + `session.structure`.
- Delete the stale-removal repair and its strings.
- Option key `excluded`.

**B.26**
- `-unsupported` on the control's device.
- No repair: diagnostics plus a debug log (fix strings, tests and the CHANGELOG line).
- Redaction via the library (CG-F12-9), not the anonymiser.
- `sensor.py` line pre-wired by B.5.
- The options step comes from B.4's declared field.

**B.27**
- `-link_<subentry-id>`.
- `max_length`.
- Library control and builder names (`Slider`, `Switch`, `Pushbutton`, `TextInput`, `UpDownAnalog`, `command_*`, `text_input_command`).
- The `value_link_unconfirmed` repair passes the user-fixable test or becomes diagnostics.
- Pre-wired `sensor.py`.

**B.28**
- Depends on B.4 and CG-F12-2.
- No `sync_areas` action.
- `send_command` admin-only; legacy `device` = entity id.
- Field aliases + rename repair.
- Validation per services-and-events §1 as G.10 decided.
- No `play_favorite`; `say` gated on LC-R.5a-4.
- Coroutine-handler test (no "port").
- `LoxoneSecuredCodeError`.
- `reload` per G.10.

**B.29**
- Depends on CG-F12-3, -4, -5, -6 and -9 and their lanes (not A.15).
- One redaction path: `to_jsonable(..., redact=True)` / `redacted_payload`, with a leak test against `PERSONAL_FIELDS` and `redact=False` in the non-vacuity list.
- `redacted_state_uuids` → `StructureIndex.credential_state_uuids` / `CREDENTIAL_STATES`.
- Repair keys per services-and-events §4: `firmware_unsupported` (10.2 note); `user_rights` gated; `weak_password` via `unsecure_password`; `certificate_expired` via `https_status == 2`; no `command_unconfirmed` repair.
- `message_center_issue_id`.
- Health sensors: known keys, `sys_info`, B.29-owned timer.
- No B.26 issue.

**B.30**
- Wave 11a.
- Contract from storage-layout §3a as corrected by the LC-F.7-2 dump; [I] rows never reject.
- Named `declared_exceptions` entries only; no `exceptions.json`.
- `quality_scale: platinum` moves to C.10.
- Missing B.2 checks or the judgment list; re-verify `repair-issues`.
- Local venvs.
- Delete "upstream" and the R8 [O] line at :130-132.

**C.1**
- Hand-built fixtures, tagged spec; HA only normalises them; no flow REST calls; no "legacy code version".
- Cases: carried and dropped options, a v4 entry with `unique_id` absent, a hub device, a foreign identifier, window contacts, the notifications sensor.
- Delete "R1 §4.2".
- `LEGACY_DOMAIN` only in `takeover/legacy.py`.

**C.2**
- Copy the carried options per storage-layout §1 with B.3/B.4 `const.py` keys; v4 credentials from options.
- Abort-safe disable (re-check, re-enable on failure).
- The merge path disables the legacy entry.
- Host+port fallback match.

**C.3**
- Depends on B.11, B.25 and the wave-8 platforms; wave 9c alone.
- The collision branch is legacy-device-wins (K-12); the snapshot holds the full identifier sets.
- Notifications sensor adopted verbatim.
- Area seeding into the B.25 record.
- Raise `yaml_config_present`; never the legacy issue ids.
- "Not continued" tied to `declared_exceptions`.
- Dropped-option notices go to the review.

**C.4**
- Repair the two garbled sentences (:8, :168-169).
- Rollback restores the snapshot identifier set verbatim and the changed device fields.
- Re-key every serial-bearing id per storage-layout §4.
- Issues in `takeover/issues.py`; import `shims.py` from C.6, never create it.

**C.5**
- Delete the legacy line reference at :99-100; `refresh_token` per G.10.
- Report the `loxone_event` data keys outside §2 (LC-F.7-3).
- Review notices for dropped options and the `legacy_compat` end.

**C.6**
- Depends on B.4/B.25 (areas), B.16 (the shared NFC strip) and CG-F12-2.
- Owns `takeover/shims.py`.
- D11 timing per spec.
- Aliases with the named targets from G.10.
- Payloads per §2, with the legacy `entry_id` while compat is on.
- `loxone_send*` gated, one entry, validated; secured via `secured_command`.
- `adopted_at` moves into C.3's phase data (C.3's prompt).

**C.7**
- Wave 11b (after B.30).
- Fixtures are hand-built [spec]; oracle `tests/snapshots/entity_names.json`; no count; one exception table; contract from §3a.
- E2E cases: options carried, notifications, areas, rollback with foreign identifiers, full re-key, `yaml_config_present`.
- Local venvs.

**C.8**
- Renamed file (G.12).
- Do not raise the dropped `auth_failed`.

**C.9**
- Delete the garbled README line references (:31-33).
- Fix the Deliverables structure.
- List the option keys of storage-layout §1.
- Migration guide covers the option changes, the sun-automation values, `areas`, the per-value events and the `legacy_compat` end.
- Wave per G.12.

**C.10**
- Add `"quality_scale": "platinum"` after the full B.2 suite passes.
- "In this repository" for the proposal.
- Delete the drafted-review note (:83-84).
- LC-F.7-2/-3 are 1.0 blockers.
- Wording per O4.
- Depends on C.8 in wave 12a.

**RUN cards**
Re-sync line 3, the Prerequisites line and the spec line of every edited package:
- B.20: CG-F12-2;
- B.21: sensor.md and storage-layout;
- B.22: CG-F12-3;
- B.23: A.3 consistent;
- B.24: library implementation;
- B.25: CG-F12-7;
- B.26: CG-F12-9;
- B.28: B.4 and CG-F12-2;
- B.29: CG list;
- C.3: B.11 and B.25;
- C.6: B.16, B.25 and CG-F12-2.

## Rules

As G.13. A spec gap is reported, not filled. When removing a legacy reference, never restate it.
Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by`.

## Verification

    F=$(ls docs/rework/prompts/WP-B.{17,18,19,20,21,22,23,24,25,26,27,28,29,30}-*.md docs/rework/prompts/WP-C.*.md)
    grep -nE '\b[0-9a-f]{7}\b \(|upstream|#[0-9]{3}\b|01-current-state-audit|R1 §|Caches/py' $F   # nothing (C.1–C.3 interface variant names excepted, listed in the report)
    grep -nE '\(?[0-9]+ records?\b|\b110\b' $F                                                    # nothing
    grep -nE 'fake_miniserver\b|sent_commands|drop_connection|redacted_state_uuids|anonymis' $F  # nothing
    grep -nE '/camera\b|/last_bell|sync_areas.*action|play_favorite' $F                           # only "removed" lines
    grep -liE 'f[o]rk|py[l]oxone|jo[d]ehli|d26[6]d8e' $F                                          # nothing, or only C.10 if O4 excepts it
    uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/rework/prompts --report-only
    uv run prek run --all-files

## Report

A table "package → items closed (K/E ids)", the dependency graph after the edits (acyclic, every edge in an earlier wave), spec or library gaps, and grep counts before and after.
