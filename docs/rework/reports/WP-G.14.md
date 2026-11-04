# WP-G.14 — Align prompts WP-B.17 … B.30 and WP-C.1 … C.10

Branch `wp/G.14-align-b17-b30-c` off `main` (`b921ae5`, itself carrying
G.10/G.11/G.12). Prompt and RUN-card text only — no `docs/spec/`, no code,
no `pyproject.toml`/`uv.lock` changes. File-disjoint from the concurrent
WP-G.13 lane (B.3–B.16).

Commits (`git log --oneline main..`): `69a5a12` B.17–B.24, `f944116`
B.25–B.27, `1f6204e` B.28–B.30 + C.1–C.10 (single commit for the aligned
B/C tail), `2f06154` RUN cards, `0854d27` B.30 leftover path line, plus this
report.

## 1. Package → items closed

"pkg" = the binding item list of `WP-G.14-align-b17-b30-c.md`; "§7" =
G.10 report §7 hand-offs; "G.12§8" = G.12 §8 hand-offs; ids in parentheses
are the findings/decisions the change cites.

| Package | Items closed |
|---|---|
| B.17 | IntercomV2 select deleted; scene select read-only (`LC-R.5a-6`/F#22, never by name); radio all-off only with non-empty `allOff`, numeric-id order, `0`→unknown; sun-automation auto from `autoActive`, no optimistic write; PARALLEL_UPDATES cites foundation §3; `L=` line, orphan comment, `entity_names` oracle wording (pkg, §7) |
| B.18 | cache path → by-page; rejected-not-clamped; error both kinds; skip-on-missing-range; placeholder never actionable; `increase_only`; library names `command_set_value`/`analog_value`; stale number_command row deleted; `LC-R.5a-9/10`; private-notes paths deleted (pkg) |
| B.19 | no TextInput sensor anywhere; `max_length` alias `maxLength`, cap 255; raw text + library escaping (`LC-A.9-5`); F#31 kept (pkg) |
| B.20 | header gains A.6/A.7 + **CG-F12-2**; arming = not-armed + future `armedAt` (K-56), no PENDING; `requires_code(is_secured=…)`/`MiniserverSession.secured_command`; `LoxoneSecuredCodeError`→`invalid_code`; §5 attributes; `alarm_code_format` read per storage-layout §1 (§7); `LC-I.B20-1` (pkg, §7) |
| B.21 | B.28 needs only `async_speak`; diagnostics via `media_diagnostics.py` `SCHEMAS`; `accepts_absolute_volume`; `async_play_favourite` deleted — stop via the `PAUSE` builder (interpretation, §5); TTS encoding in the library (`LC-A.12-4`); presence not a media command; §6 attributes; `LC-I.B21-1…3` (pkg) |
| B.22 | **CG-F12-3** + `LC-F.12-5` gate — image goal blocked until both land (build camera half, report); ids `-camera`/`-last-visitor`; `parse_secured_details`/`resolve_stream_url`/`parse_last_bell_events`; no `/jpg/image.jpg` fallback; legacy issue numbers + cache path deleted; `LC-F.12-5` (pkg) |
| B.23 | `actual`-table first entry, no current precipitation; mm per forecast entry; `WeatherCondition.from_type_id` (verified at library `main`); `solar_radiation` attribute; double-conversion non-vacuity; `LC-R.5a-14`/`LC-A.12-5`; private-notes read-first fixed (pkg) |
| B.24 | library irrigation lane + second worktree deleted — irrigation is the library's pending lane; `command_select`, zero-based zones 0–7, id≥8 skipped, `IRRIGATION_ALL_ZONES`/`IRRIGATION_IDLE_ZONE`; single `LC-F.12-1`; lock stubs → `lock.md` (pkg, G.11) |
| B.25 | **CG-F12-7** + `LC-F.12-4`; ownership + `stale.py`, area record store, C.3 seeding API; stale rule foundation §1.3 (takeover exemption, hub refused); `StructureStore`/`StructureDiff.last_modified_changed`/`StructureChanged(last_modified)`/`session.structure`; option key `excluded`; `LC-I.B25-1/2` (pkg, §7) |
| B.26 | **CG-F12-9** dependency; `-unsupported` on the control's device; no repair → diagnostics + debug log; library redaction hook, not the A.15 helper; own strings fragment; harness names (pkg) |
| B.27 | wave-9a sync; `-link_<subentry-id>`; `max_length`; library input classes + `text_input_command`; unconfirmed → repair-or-diagnostics decision; `harness.sent`/`harness.inject(Fault.DROP_TCP)`; legacy issue numbers + cache path deleted; `LC-I.B27-1` (pkg) |
| B.28 | header B.21-only-`async_speak` + **CG-F12-2**; **no `sync_areas` action** (option + C.6 alias only); **no `play_favorite`**; `send_command` admin-only + legacy `device`=entity mapping; validation uuid-exists + value (K-48/O7); field aliases + rename repair; `invalid_code`; alias-only rows in `LEGACY_SERVICE_MAP`; `say` gated `LC-R.5a-4` (pkg, §7) |
| B.29 | header CG-F12-3/-4/-5/-6/-9, not A.15; one redaction path (`to_jsonable(..., redact=True)`/`redacted_payload`/`PERSONAL_FIELDS`, CG-3 at library `main`); `credential_state_uuids`/`CREDENTIAL_STATES`; repair keys per §4 (`firmware_unsupported` + local 10.2 floor until CG-F12-6, `user_rights` gated `LC-I.G10-1`, `weak_password`, `certificate_expired` via `https_status == 2`, `message_center_issue_id`, **no** `command_unconfirmed`); health keys frozen in the id module; issue tests on the 2026.11 floor (K-58); `LC-I.B29-1/2` (pkg, §7) |
| B.30 | wave 11a alone (C.7/C.9 in 11b); record counts deleted; `declared_exceptions` only (`binary_sensor.info_only_inference`, `sensor.reset_counter_state_class`, `sensor.storage_level_model`) + C.7 not-continued additions; contract from §3a, untagged [I] rows warn-not-reject until `LC-I.F7-2`; `exceptions.json` deliverable deleted; `quality_scale: platinum` moved to C.10; judgment list + `repair-issues` re-verify; local venvs; upstream/[O] semantics rows replaced (pkg, §7, K-42) |
| C.1 | hand-built fixtures tagged **[spec]**, no flow REST calls, no "legacy code version"; new cases (carried/dropped options, v4 without `unique_id`, hub device, foreign identifier, window contacts, notifications sensor); `R1 §` deleted; `LEGACY_DOMAIN` only in `takeover/legacy.py`; harness names; wave-8 header (pkg, §7 "C.1 owns the fixture format and the legacy domain name constant") |
| C.2 | carried options per §1 with B.3/B.4 `const.py` keys, v4 credentials from `options`; **abort-safe disable** (re-check, re-enable on failure); merge path disables the legacy entry; host+port fallback match; harness fixture; wave-9b header (pkg) |
| C.3 | wave 9c alone, depends + B.11, B.25; **legacy device wins** the collision (K-12, storage-layout §4 — fresh device removed, never the legacy one); snapshot holds the **full identifier set**; notifications sensor adopted verbatim; area seeding through B.25's API; `yaml_config_present` raised, never a legacy issue id raised, only the dropped `auth_failed` cleared by name (E-37); not-continued tied to `declared_exceptions`; dropped-option notices to the review; `adopted_at` in the phase data; harness names (pkg, §7 K-12/K-50, G.12§8) |
| C.4 | both garbled sentences repaired (:8, :168-169); rollback restores the snapshot identifier set **verbatim** incl. foreign identifiers and changed device fields; **Miniserver-replaced replaces the entry, never re-keys an id** (K-46; fixes REVIEW-G.12-pass2 finding 2 at :139-141); issues in `takeover/issues.py`; imports C.6's `shims.py`, never creates it (pkg, G.12§8) |
| C.5 | legacy line reference deleted; `refresh_token` = no-op alias + finding (K-23, O5); `loxone_event` data keys outside §2 reported (`LC-I.F7-3`); review notices for dropped options and the `legacy_compat` end (pkg, §7) |
| C.6 | owns `takeover/shims.py`; D11 timing = one HA minor release after the takeover, no day count (K-49, **90-day wording deleted**); named alias targets (`reload` incl. legacy entry id, `sync_areas` honouring `create_areas`, `refresh_token` no-op); payloads per §2 with the **legacy** `entry_id`; five NFC names (`lastcode`, `lasttag`, `events`, `lastid`, `nfcLearnResult`) stripped only via B.16's shared strip; `loxone_send*` gated on `legacy_compat`, single entry, §1-grade validation, secured via `secured_command` (CG-F12-2, K-49/D11/E-24) (pkg, §7) |
| C.7 | wave 11b after B.30; hand-built [spec] fixtures; oracle `tests/snapshots/entity_names.json`, no counts; **one** exception table (allowlist file deleted); contract from §3a with the warn-until-`LC-I.F7-2` rule; E2E gains options carried, notifications, areas, rollback with foreign identifiers, replace-entry-not-re-key, `yaml_config_present`; legacy-device-wins collision test; local venvs; harness names (pkg, §7) |
| C.8 | renamed file (G.12) honoured; **do not raise the dropped `auth_failed`** (E-37); wave-12a header (pkg, G.12§8) |
| C.9 | garbled README line references deleted; Deliverables under their own heading; option keys of §1 listed (and asserted equal in tests); migration guide covers option changes, sun-automation values, `areas`, per-value events and the `legacy_compat` end; wave-11b header (pkg, G.12§8) |
| C.10 | `"quality_scale": "platinum"` added here after the full B.2 suite passes; proposal cited **in this repository** (`docs/rework/00-rework-proposal.md`); drafted-review note deleted; `LC-I.F7-2`/`LC-I.F7-3` named as 1.0 blockers; **neutral person wording per O4** (no person names, texts renamed, "the legacy integration"/"its original author"); wave 12b after C.8 (pkg, G.12§8, O4) |
| All 24 | clean-room sentence → the G.12 K-40 standard ("the legacy checkout and package listed in `AGENTS.md`"); harness names per testing.md §8.4 (`harness`, `harness.fake.add_handler`, `harness.inject(Fault.DROP_TCP)`, …); 20 `L=~/github/aioloxone/src` lines deleted (README §4.6 venvs); "anonymis\*" → redact\*; stale "Runs in parallel with" headers (B.27:8, B.30:8, C.1/C.2/C.3/C.7/C.8/C.9:8); LC ids renamed to `LC-I.<pkg>-<n>` where package-owned (pkg "Every package", K-40, K-42) |

**RUN cards**: line 3, Prerequisites and specification lines re-synced for
B.20, B.21, B.22, B.23, B.24, B.25, B.26, B.28, B.29, C.3, C.6 — the named
CG-F12 gates per QUEUE ("applied to `contract.md` **and implemented on
library `main`**"), the irrigation lane for B.24, A.3 for B.23, B.11+B.25
for C.3, B.4/B.16/B.25 for C.6.

## 2. Dependency graph after the edits

Every edge below points to a package in an **earlier** wave (wave numbers
from QUEUE; the graph is acyclic — no package gained an edge forward in the
wave order, and nothing was renamed out from under a dependent):

| Package (wave) | Depends on (wave) |
|---|---|
| B.20 (8) | B.4 (6), B.5 (6), A.6/A.7/A.10 (lib) + CG-F12-2 gate |
| B.21 (8) | B.5 (6), A.12 (lib) |
| B.22 (8) | B.5 (6), A.6/A.10 (lib) + CG-F12-3, `LC-F.12-5` gate |
| B.23 (8) | B.5 (6), A.3/A.12 (lib) |
| B.24 (deferred) | B.5 (6), A.10/A.12 (lib) + library irrigation lane, `LC-F.12-1` |
| B.25 (8) | B.5 (6), A.6/A.7/A.8 (lib) + CG-F12-7, `LC-F.12-4` |
| B.26 (9a) | B.4/B.5 (6) + CG-F12-9 gate |
| B.27 (9a) | B.4/B.5 (6), A.9 (lib) |
| B.28 (9a) | B.4/B.5 (6), B.8 (8), B.21 (8, `async_speak` only) + CG-F12-2 gate |
| B.29 (8) | B.3/B.5 (6), A.12 (lib) + CG-F12-3/-4/-5/-6/-9 gates |
| B.30 (11a) | B.6–B.23, B.25–B.29 (≤10) |
| C.1 (8) | B.3 (6), A.5 (lib) |
| C.2 (9b) | C.1 (8), B.4 (6) |
| C.3 (9c) | C.2 (9b), B.11/B.25 + wave-8 platforms (8) |
| C.4 (10) | C.3 (9c), B.29 (8); **intra-wave**: runs after C.6 merged (imports its `shims.py`) |
| C.5 (10) | C.3 (9c) |
| C.6 (10) | C.3 (9c), B.4/B.16/B.25 (6–8), B.28 (9a) + CG-F12-2/-8 gates |
| C.7 (11b) | C.4–C.6 (10), B.30 (11a) |
| C.8 (12a) | C.2 (9b) |
| C.9 (11b) | B.26 (9a), C.3 (9c) |
| C.10 (12b) | C.7/C.9 (11b), C.8 (12a), A.16, B.30 (11a) |

The one ordering C.4's rewrite introduces is *within* wave 10 (C.6 → C.4,
shims ownership); QUEUE already runs the wave-10 trio together and C.4's
card states the rule ("report blocked rather than stub the file"). No cycle
results.

## 3. Gaps found (reported, not filled)

1. **Fragment naming tension**: B.1's fixed list of strings fragment areas
   vs README §2's per-package `<wp>.json` example. The prompts follow
   README §2 ("own fragment per README §2") except B.29, which keeps the
   area fragments `diagnostics/health/issues` as sole owner. The reviewer
   should pick one spelling of the rule; nothing else changed.
2. **`auth_failed` at adoption** (`services-and-events.md` §4): the spec
   says the legacy `auth_failed` issue "is deleted at adoption like every
   other legacy issue" while the package tells C.3 "never the legacy issue
   ids". Resolved as: C.3 never *raises* under a legacy id; it clears the
   dropped `auth_failed` by that known name only, never by sweeping the
   legacy domain's issue list. If the spec means adoption to delete a whole
   family of legacy ids, the spec must name them — gap for the spec owner.
3. **`to_jsonable(..., redact=True)`**: the `redact=` keyword is named in
   the contract-gate doc (CG-3) but the parameter itself is part of
   CG-F12-9's pending implementation; B.29 cites the doc and gates on the
   item, as instructed.
4. **Irrigation names pending**: the library lane publishes no
   `controls/irrigation.pyi` yet; B.24 now says "names published by the
   lane, not invented here" — the lane must land before the card can run.
5. **`LC-I.F7-2` / `LC-I.F7-3` not recorded**: B.30/C.7 warn-not-reject on
   untagged contract rows; C.5 lists `data_key` findings without gating the
   fix-flow close. Both are 1.0 blockers named in C.10.
6. **CG-F12-8 on C.6**: QUEUE names CG-F12-8 as C.6's wave-10 gate; the
   G.14 package's C.6 RUN-card item named only CG-F12-2. Both are now on
   the C.6 prompt and card (CG-F12-8 via B.16's shared strip). Flagging the
   discrepancy between package and QUEUE rather than dropping either.

## 4. Grep counts before → after

Over all 24 package files (`WP-B.17…B.30`, `WP-C.1…C.10`); "before" =
`main`.

| Verification grep | Before | After | Remaining hits |
|---|---|---|---|
| `\b[0-9a-f]{7} \(` \| `upstream` \| `#[0-9]{3}` \| `01-current-state-audit` \| `R1 §` \| `Caches/py` | 27 | 6 | the interface variant names `upstream_v4`/`upstream v4` in C.1 (:36, :116, :147), C.2 (:175), C.3 (:201) — the exception the package allows, listed here — plus C.7:89, which reuses the same fixture folder name `upstream_v4` created by C.1 (same identifier, one line outside the literal exception range) |
| `\(?[0-9]+ records?` \| `\b110\b` | 3 | 0 | — |
| `fake_miniserver` \| `sent_commands` \| `drop_connection` \| `redacted_state_uuids` \| `anonymis` | 18 | 0 | — |
| `/camera\b` \| `/last_bell` \| `sync_areas.*action` \| `play_favorite` | 5 | 6 | before: 2 legacy unique-id endpoint lines (`<uuidAction>/camera`, `/last_bell`, deleted), 1 real `play_favorite` service row (deleted), 3 file-path lines. after: the 3 file-path lines (`docs/spec/entities/camera.md`, `camera.py`, `strings/en/camera.json` — the grep's `\b` also matches `camera.md`, a pattern limitation, no endpoint is named) + B.28's two "there is **no** `sync_areas` action / **no `play_favorite` action**" removed-lines + one non-vacuity line ("re-add the removed `sync_areas` action") |
| fork-word grep (`fork`/legacy-package/legacy-account/commit-hash, case-insensitive) — files hit | 23 files (63 lines) | **0** | C.10 included: O4's default (no named people) plus the AGENTS.md-named clean-room sentence make the whole lane clean without needing the "only C.10" exception |
| `L=~/github/aioloxone/src` (package line-22 list) | 20 | 0 | replaced by the README §4.6 local-venv note where missing |

`citations.py docs/rework/prompts --report-only` (from library `main`):
**0 hits**.

## 5. Deviations and notes for the reviewer

- **Worktree**: created under the approved temp dir
  (`.../T/opencode/wt-G.14`) because `~/github/wt` is sandbox-denied for the
  file tools; the session was moved there with `session_move`.
- **B.21 stop**: "`async_play_favourite`; `PAUSE`" is implemented as:
  favourites via `play_media`, stop via the `PAUSE` command builder (no
  `audio_zone_stop_command`); flagged inside the prompt as an
  interpretation.
- **B.18/B.19 harness wording** was aligned only where the package
  enumerates it; generic prose ("the fake serves …") was left.
- **B.27 `value_link_unconfirmed`**: the prompt now states the §4 rule
  (a repair only if the owner can act on it, else diagnostics) and asks the
  implementer to record the choice.
- **Verification environment**: `prek run --all-files` and `uv run pytest`
  (117 passed, 25 skipped) pass. The hooks need the library's R.3 testing
  lane (`aioloxone.testing.pytest_plugin`), which exists on library `main`
  but not in the user's checked-out branch; the repo's own
  `scripts/link-aioloxone.sh` was used to point **this worktree's venv** at
  a detached `main` library worktree
  (`.../T/opencode/aioloxone-g14`) — pyproject/uv.lock rewrites were
  reverted (`git checkout`), both files are byte-identical to `main` on
  this branch, and no library file was modified.
