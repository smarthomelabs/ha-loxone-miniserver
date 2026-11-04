# REVIEW-G.14 — `wp/G.14-align-b17-b30-c` @ `0c47cf2`

Reviewed against the package `WP-G.14-align-b17-b30-c.md`, merged specs
(`foundation.md` §3/§11, `storage-layout.md` §1/§3/§3a/§4,
`services-and-events.md` §1–2/§4), `WP-G.10.md` §7, `WP-G.11.md`,
`WP-G.12.md` §8 and `REVIEW-G.12-pass2.md` — not against the report.
Base `b921ae5`; observed main `3e84bae`; merge `a2c34e0` (`--no-ff`, clean,
zero overlap with the concurrent G.13 lane and the night-log commits).

## 1. Scope — clean

`git diff b921ae5...0c47cf2 --stat`: exactly the 24 prompt files
(B.17–B.30, C.1–C.10), exactly the 11 named RUN cards (B.20, B.21, B.22,
B.23, B.24, B.25, B.26, B.28, B.29, C.3, C.6 — the package's own list),
and the report. Zero `docs/spec/`, zero code, zero B.3–B.16 prompts, zero
`QUEUE.md`/`README.md`. `pyproject.toml`/`uv.lock` byte-identical to main
in the diff.

## 2. Hand-off audit

| Hand-off | Result |
|---|---|
| C.4 verbatim rollback + replace-entry-never-re-key | **Closed.** "then re-key as above" (REVIEW-G.12-pass2 finding 2, old :139-141) is gone — `grep 're-key as above'` hits only the review reports quoting it. Item 4 now: replaced Miniserver → new entry with the new serial, old entry removed, "**No `async_update_entity(new_unique_id=…)` re-keying, no hub-identifier rewrite — anywhere**"; rollback restores the snapshot's **full** identifier set verbatim incl. foreign identifiers (:86-90); the only surviving `new_unique_id` is the rollback restoring snapshot uids (:91, correct direction) and the non-vacuity defect list (:196). `:8`/`:168-169` garbled sentences repaired; issues in `takeover/issues.py`; `shims.py` imported, never created |
| C.6 owns `shims.py`, 90-day wording | **Closed.** Ownership line + C.4 mirror it. Old `now − adopted_at > 90 days` and "frozen time after 90 days" replaced by the K-49 minor-release rule; the one remaining "90" is the **negative** test ("does **not** appear merely because frozen time moves 90 days past the takeover") + "no day count anywhere" |
| B.28/C.6 alias contracts vs merged `services-and-events.md` §1–2 | **Concordant.** No `sync_areas` action (options step B.4 + alias honouring the call's own `create_areas`); no `reload`/`refresh_token` in the new domain (alias → `homeassistant.reload_config_entry`, `entry_id` = **legacy** id while compat on; `refresh_token` no-op + C.5 finding); `send_command`/`send_secured_command` admin-only, uuid-exists + value validation, no allow-list (K-48/O7), `LoxoneSecuredCodeError`→`invalid_code`; payload one-uuid-one-key with legacy `entry_id`; five NFC names dropped at the shim's own boundary via B.16's strip; `loxone_send*` gated on `legacy_compat`, single entry, §1-grade validation, secured via `secured_command` |
| B.29 | **Closed.** Owns the only `/jdev/sys/info` poll timer (15 min + reconnect); repair keys `firmware_unsupported` (local 10.2 floor until CG-F12-6), `user_rights` gated `LC-I.G10-1` + CG-F12-4, `weak_password` via `unsecure_password`, `certificate_expired` via `https_status == 2`, `message_center_issue_id`, **no** `command_unconfirmed`; one redaction path; `credential_state_uuids`/`CREDENTIAL_STATES` |
| B.30/C.7 | **Closed.** Contract from §3a as corrected by the `LC-I.F7-2` dump, untagged [I] rows **warn, never reject**, until recorded; `declared_exceptions` = the three named rows only; `presence_to_occupancy` and `button.intercom_output_domain` appear **nowhere** in the 24 files; no `exceptions.json`; oracle `tests/snapshots/entity_names.json`, no entity-count assertions; `quality_scale: platinum` moved out of B.30 into C.10 |
| C.3 legacy-device-wins | **Closed.** K-12/K-50 per §4: legacy device keeps its id/area/labels, fresh device removed; snapshot holds the full identifier set; notifications sensor verbatim; `yaml_config_present` raised, never a legacy issue id |
| C.10 O4 | **Closed.** Zero person names (`grep -iE 'jo\|daniel\|dehli\|@…'` → none); "the legacy integration's original author — **name no**…"; proposal cited in this repository; drafted-review note gone |
| LC-I renames in every C prompt | **Closed.** No `LC-F.7-*`/`LC-F.9-*` left in C prompts or B.30; `LC-I.F7-2/-3`, `LC-I.F9-1`, `LC-I.G10-1` and package-owned `LC-I.<pkg>-<n>` ids used |
| CG-F12 per-item gates | **Closed.** No "WP-F.12 merged" anywhere; every gate names the item (CG-F12-2/-3/-4/-5/-6/-7/-8/-9) with the "applied to `contract.md` and implemented on library `main`" wording |

## 3. Factual spot-checks (all against merged specs / library main `df26724`)

1. `SessionStats` docstring — `contract.py:430` ✓; 2. `MiniserverSession.secured_command` — `contract.py:528` ✓;
3. `to_jsonable` exists with **no** `redact=` parameter at main — matches report gap 3 (CG-F12-9 pending) ✓;
4. `CREDENTIAL_STATES` (`controls/security.py:710`) and `StructureIndex.credential_state_uuids` (`structure/index.py:116`) ✓;
5. `message_center_issue_id` (`controls/system.py:252`) ✓;
6. `analog_value`, `command_set_value`, `command_select`, `text_input_command`, `max_length`/`maxLength` (`controls/inputs.py`) ✓;
7. `parse_secured_details`, `resolve_stream_url`, `stream_url_from_address`, `parse_last_bell_events`, `stores_bell_images` (`controls/intercom.py`) ✓;
8. `WeatherCondition.from_type_id` (`controls/weather.py:78`) ✓;
9. `StructureDiff.last_modified_changed`, `StructureChanged`, `session.structure`, `snapshot()` ✓; `jalousie_auto_mode`/`autoActive` (`controls/shading.py`) ✓;
10. LC ids cited: `LC-F.12-1/-4/-5`, `LC-A.9-5`, `LC-A.12-4/-5` in library `LIVE-CHECKS.md`; `LC-R.5a-4/-6/-9/-10/-13/-14` in the HA `LIVE-CHECKS.md` — all exist ✓;
11. CG-F12 item numbers match `foundation.md` §11 table item-for-item (2 secured_command, 3 fetch_file/sys_info, 4 token_rights, 5 https_status, 6 firmware floor, 7 structure seam, 8 lastid, 9 redaction hook) ✓;
12. Waves vs merged QUEUE: B.30 = 11a, C.7/C.9 = 11b, C.8 = 12a, C.10 = 12b — prompt headers match ✓.

## 4. Clean-room

Fork grep (`f[o]rk|py[l]oxone|jo[d]ehli|d26[6]d8e`, case-insensitive) over
all 24 files: **0 files** — better than the package's "or only C.10"
exception, as the report claims. The six `upstream` hits are exactly the
claimed interface variant names: `upstream_v4`/`upstream v4` fixture
variants in C.1 (:36, :116, :147), C.2 (:175), C.3 (:201), plus C.7:89
reusing the folder name C.1 defines — interface strings, not legacy
citations. No new legacy instructions; no secrets (gitleaks hook green,
manual scan clean).

## 5. Re-run

- The five package greps: grep1 = 6 hits (the variant names above); grep2
  (record counts/`110`) = 0; grep3 (old harness/`anonymis`) = 0; grep4 = 3
  file-path lines + 3 "removed action"/non-vacuity lines (pattern's `\b`
  matching `camera.md` etc., as the report explains); grep5 = 0; `L=`
  lines = 0. Matches the report's table.
- Citations lint (library-main `scripts/provenance/citations.py`, repo
  venv) over `docs/rework`: 0 hits — note the script skips `docs/` except
  `docs/spec/` by design, so the 0 is by-design-vacuous; the fork grep
  above is the substantive clean-room evidence.
- `prek run --all-files` on a checkout of the tip (venv linked to a
  detached library-`main` worktree via `scripts/link-aioloxone.sh`
  semantics; `pyproject.toml`/`uv.lock` reverted with `git checkout`
  **before** measuring — `git status` clean, both files byte-identical to
  main): all hooks Passed.
- `pytest -q`: **117 passed, 25 skipped** — as expected.
- Trailers `git log b921ae5..0c47cf2`: no `Co-authored-by`/`Assisted-by`/
  `Signed-off-by`.

## 6. Merge

`git merge-tree` onto `3e84bae`: clean, zero conflicts. File sets vs
G.13 (`96c13a4`): zero overlap, including the RUN cards (G.13's are
RUN-B.3…B.16, G.14's are RUN-B.20…B.29 + RUN-C.3 + RUN-C.6) — no semantic
overlap in shared cards. Merged `--no-ff` as `a2c34e0`.

## 7. The report's six raised decisions (§3 of `WP-G.14.md`)

1. **Fragment naming tension**: B.1's fixed strings-fragment areas vs
   README §2's per-package files; prompts follow README §2 except B.29's
   owned area fragments. Reviewer picks one spelling — recommend: README
   §2 governs, B.29's named ownership of `diagnostics/health/issues` is
   the explicit exception; no prompt change needed.
2. **`auth_failed` at adoption**: spec says the legacy issue "is deleted
   at adoption like every other legacy issue" while the package says C.3
   never uses legacy issue ids. Runner's reading (never *raise* under a
   legacy id; clear the one dropped `auth_failed` by its known name) is
   sound and matches C.8's "do not raise the dropped `auth_failed`". If
   the spec means a whole family, the spec owner must name them.
3. **`to_jsonable(..., redact=True)`**: the kwarg is named by the CG-3
   contract gate but not implemented at library main (verified) — B.29
   correctly cites the doc and gates on CG-F12-9.
4. **Irrigation names pending**: no `controls/irrigation.pyi` on main —
   B.24 defers to the lane's published names; card cannot run until the
   lane lands. Correct handling.
5. **`LC-I.F7-2`/`LC-I.F7-3` not recorded**: absent from HA
   `LIVE-CHECKS.md` (owner patches unapplied by design); warn-not-reject
   and the C.10 1.0 blockers are the right posture.
6. **CG-F12-8 on C.6**: package named only CG-F12-2 for C.6, QUEUE also
   gates CG-F12-8; runner carried both (CG-F12-8 via B.16's strip, which
   the merged spec §2 requires) rather than dropping either. Correct —
   flag for the package owner, no change.

## 8. Findings

None at [CRITICAL]/[PROBLEM]. NITs, none blocking: the `upstream_v4`
reuse at C.7:89 is one line outside the package's literal C.1–C.3
exception (documented, is the same interface string — accepted); the
citations-lint command the package prescribes is vacuous for `docs/` (a
package-prompt property, not this branch's); C.4's file/branch name still
says "rekey" (renaming is not in this package's remit).

Overall assessment: **approve**.

MERGED as `a2c34e0`.
