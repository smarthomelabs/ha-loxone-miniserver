# SECFIX-I2 identity and privileges

The worktree is based on `03a6424`. The inputs were SEC-I-r1 and VER-SI-r1.
The integration uses the pinned aioloxone 0.3.0 and Home Assistant 2026.11.0
with the matching pytest-homeassistant plugin. The library was read-only.
No hardware checks, network access or upstream interactions were used.

## Delivery and proposed commit groups

The linked worktree's Git metadata is outside the writable sandbox.
The first staging attempt returned `fatal: Unable to create .../index.lock:
Operation not permitted` (path abbreviated). No files were staged and no
commits were possible, including the report. These are the intended groups.

| Group | Changes and evidence |
| --- | --- |
| SI-6 | Register the compatibility area pass as an admin service. Track the installed wrapper for safe removal. The real service call rejects a read-only user and preserves both registries. Optional responses remain supported. |
| SI-4, NEW-1, SI-18 | Check the anonymous probe against the configured identity before setup and token cleanup. Compare the probe's final scheme, host and effective port with the requested origin. Keep the session check. Gate cache access and token updates on the session's probe. Close a mismatched retry, mark entities unavailable and raise the existing replacement repair. |
| SI-5 | Before changing a stored IP, probe the candidate with the configured port, HTTPS and verification choices. Require a normalized serial match, even when discovery first learns a configured serial on the default port. Keep named hosts and ignored entries. Bind discovery confirmation to the displayed device. |
| SI-7, NEW-2 | Compare a known legacy identity before claiming the serial or signing in. Keep host and port fallback for missing identity. Recheck the target's serial and takeover ownership against the offer and the current source on submit, before disable or adoption. |
| SI-8 | Request bounded cleanup of discarded validation tokens and unexpired, superseded tokens. Skip the retained token. Recheck the old device on removal and credential changes. A different physical replacement never receives the old token for cleanup. Ordinary reloads keep their token. |
| SI-9 | Require fresh confirmation if the proposed replacement changes. Check the session's own probe and recheck serial ownership before using the existing registry migration. A returning original device can reauthenticate. |
| SI-16 | Only use a still from the stream's origin. Disable automatic camera redirects, reject embedded credentials and validate v2 address syntax. The test records the destinations requested through Home Assistant's camera API. |

The only shared file changed from the parallel privacy scope is
`integration/loxone_miniserver/config_flow.py` and its generated copy.
Changes there are limited to discovery, validation and token cleanup.
The repair still uses private issue data and its existing issue key.
No changes to `issues.py`, `diagnostics.py`, identifier formats, snapshots,
dependencies, translations or quality-scale statuses. No owner patches
or new English strings require review. The Unreleased security section
and user guide describe the changes. No PR was opened.

## Boundaries

Home Assistant controls service-call data on its event bus, diagnostic
download filenames and which authenticated users can list repairs.
This package makes no privacy guarantees about those surfaces. The
corresponding integration and documentation work belongs to SECFIX-I1.
The admin check here controls execution of the area pass.

The brief explicitly includes revocation, despite the verification note
describing the previous removal-only policy. Cleanup is best effort.
A server acknowledgement does not prove revocation. A server that cannot
be reached or safely identified may retain a token until manual removal
or expiry. A legacy token is never copied or revoked.

## Library follow-up

- SI-4, SI-7, SI-9 and NEW-1 need expected-serial enforcement in aioloxone
  on every actual connection pass, before authentication, including
  supervised reconnects. A separate probe cannot prevent a responder swap
  between requests. By the time Home Assistant sees a session event the
  library can already have authenticated or processed data. Serial matching
  detects mix-ups. Endpoint authentication requires verified TLS.
- SI-18 needs redirect checks on every hop of the library's own requests.
  Preserve the HTTPS floor and limit changes of origin to approved cloud
  resolution paths. The current public HTTP probe exposes only the final
  URL. Integration checks reject a changed final origin before starting
  a session, but cannot stop the probe request itself from following a
  redirect, see intermediate hops or control the session's separate probe.
  Release the library changes and update the pin separately.

## Regression evidence

The tests use real Home Assistant flows, registries and service dispatch.
The in-memory FakeClient and synthetic replies at the library boundary
allow testing without a listening socket. The original code accepted the
wrong responder, offered or completed an unsafe merge, restored a switch
on the wrong device, skipped cleanup and made an off-origin still request.

The repository proof script ran with the generated production changes
reversed to the base and restored. Its shell input was adapted in memory
to add `--frozen` and keep scratch output inside this worktree. No tracked
script was edited. The script stops at the first failing parameter with
the defect and runs all parameters after restoration.

```text
Non-vacuous: tests/takeover/test_shims_aliases.py::test_sync_areas_requires_admin fails with areas.patch applied (1 failed, 5 warnings in 0.36s), passes without it (1 passed, 5 warnings in 0.21s).
Non-vacuous: tests/config_flow/test_identity.py::test_setup_refuses_before_login fails with identity.patch applied (1 failed, 5 warnings in 0.34s), passes without it (1 passed, 5 warnings in 0.19s).
Non-vacuous: tests/config_flow/test_identity.py::test_removal_checks_identity fails with identity.patch applied (1 failed, 5 warnings in 0.30s), passes without it (1 passed, 5 warnings in 0.18s).
Non-vacuous: tests/config_flow/test_identity.py::test_wrong_reconnect_stays_unavailable fails with identity.patch applied (1 failed, 5 warnings in 0.80s), passes without it (1 passed, 5 warnings in 0.54s).
Non-vacuous: tests/config_flow/test_identity.py::test_redirect_is_refused_before_login fails with identity.patch applied (1 failed, 5 warnings in 0.26s), passes without it (1 passed, 5 warnings in 0.18s).
Non-vacuous: tests/config_flow/test_identity.py::test_wrong_takeover_neither_logs_in_nor_merges fails with identity.patch applied (1 failed, 5 warnings in 0.32s), passes without it (2 passed, 5 warnings in 0.20s).
Non-vacuous: tests/config_flow/test_identity.py::test_discarded_validation_token_is_revoked fails with identity.patch applied (1 failed, 5 warnings in 0.39s), passes without it (1 passed, 5 warnings in 0.25s).
Non-vacuous: tests/config_flow/test_identity.py::test_merge_rechecks_target fails with identity.patch applied (1 failed, 5 warnings in 0.36s), passes without it (2 passed, 5 warnings in 0.21s).
Non-vacuous: tests/config_flow/test_identity.py::test_repair_redisplays_changed_candidate fails with identity.patch applied (1 failed, 5 warnings in 0.43s), passes without it (1 passed, 5 warnings in 0.18s).
Non-vacuous: tests/config_flow/test_identity.py::test_superseded_token_is_revoked fails with identity.patch applied (1 failed, 5 warnings in 0.31s), passes without it (2 passed, 5 warnings in 0.20s).
Non-vacuous: tests/config_flow/test_dhcp.py::test_advertisement_cannot_redirect_login fails with identity.patch applied (1 failed, 5 warnings in 0.36s), passes without it (2 passed, 5 warnings in 0.25s).
Non-vacuous: tests/platforms/test_camera.py::test_alert_must_share_stream_origin fails with identity.patch applied (1 failed, 5 warnings in 0.98s), passes without it (3 passed, 5 warnings in 0.78s).
Non-vacuous: tests/config_flow/test_identity.py::test_repair_rechecks_login_identity fails with identity.patch applied (1 failed, 5 warnings in 0.36s), passes without it (1 passed, 5 warnings in 0.24s).
Non-vacuous: tests/config_flow/test_identity.py::test_swap_during_login_cannot_persist_project_or_token fails with final.patch applied (1 failed, 5 warnings in 0.33s), passes without it (1 passed, 5 warnings in 0.17s).
```

## Verification

Home Assistant and its test plugin were both pinned at 2026.11.0. No other
matrix environment was installed or fetched. The local quality checks use
the repository's cached rule text. The regression checks ran with
`uv run --frozen pytest -p no:cacheprovider --no-cov -q`. Output excerpts
below omit local paths. The focused run covers the identity module, DHCP
refusals, the intercom origin cases and the admin alias.

```text
Focused regression run
20 passed, 5 warnings in 1.85s

tests/test_export_core.py -k real_pr1
16 passed, 228 deselected, 5 warnings in 15.27s

Core boundary, documentation and two export checks
45 passed, 1 skipped, 5 warnings in 6.20s

AIOLOXONE_EXPECTED_REF=v0.3.0 scripts/check-aioloxone-ref.sh --path ../aioloxone
OK: aioloxone resolves to [library] at e0c8a536267c6132d1c5e7e64270b8a2ef3b311e == [checkout]@v0.3.0

uv run --frozen mypy
Success: no issues found in 246 source files

uv run --frozen python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date

uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay

uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date

uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date

uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current

uv run --frozen prek run --all-files
error: Failed to open log file
  caused by: failed to open file [cache path]: Operation not permitted (os error 1)

With the existing prepared hooks copied to a worktree-local cache
uv run --frozen prek run --all-files --log-file /dev/null
error: Failed to run hook `end-of-file-fixer`
  caused by: failed to open file `.agents/skills/ha-quality-scale/SKILL.md`: Operation not permitted (os error 1)
prek exit 2
```

The cache was temporary. The skills directory is read-only in this
sandbox. No hooks were bypassed and no skill files were edited.

## Full suite and remaining gates

```text
uv run --frozen pytest -q -p no:cacheprovider
TOTAL                                                                8984   3592   2412    224    54%
Coverage JSON written to file coverage.json
77 failed, 1244 passed, 5 skipped, 6 warnings, 1292 errors in 656.62s (0:10:56)

Rerun of the 77 failing nodes with --no-cov --tb=line
77 failed, 5 warnings in 30.81s

uv run --frozen python scripts/check_coverage.py
 70.59 %  custom_components/loxone_miniserver/_core/config_flow.py  (needs 100 %, rule config-flow-test-coverage)
 60.42 %  custom_components/loxone_miniserver/camera.py  (188/289 lines, needs above 95 %)
 58.28 %  custom_components/loxone_miniserver/compat/takeover/flow.py  (needs 100 %, rule config-flow-test-coverage)
 35.56 %  custom_components/loxone_miniserver/compat/takeover/shims.py  (133/313 lines, needs above 95 %)
 68.27 %  custom_components/loxone_miniserver/entry.py  (116/158 lines, needs above 95 %)
 60.43 %  custom_components/loxone_miniserver/replaced.py  (73/105 lines, needs above 95 %)
coverage exit 1

uv run --frozen ruff check
All checks passed!

uv run --frozen ruff format --check
316 files already formatted

uv run --frozen mypy
Success: no issues found in 246 source files
```

The coverage excerpt shows affected modules. The full run started before
the last export annotations, flow refinements and the extra login race
test. The focused run of 20 cases and the 16 real PR 1 export checks
cover the final edits. All 14 new regression functions have a failing
run against the original implementation above.

### Loopback restrictions

The sandbox denies socket binds with `PermissionError`. Fake server
fixtures failed during setup across the suite, especially platforms
(636 errors), takeover (239) and dynamic controls (71). The full output
contained 1,438 mentions of bind failures, including repeated messages.
The failed cases also include tests that start the listener inside the
test body, 13 dry-run checks and the two standalone core subprocesses.
The rerun reproduced the permission errors, including the dry-run and
standalone subprocess failures. The counts do not establish that every
blocked test would pass outside this environment.

### Separate temporary directory failure

`tests/test_check_aioloxone_ref.py::test_path_plain_directory_exits_two`
got exit 1 instead of 2. Scratch directories had to be inside this
worktree. Git can find the surrounding checkout from the test's plain
directory. The actual sibling library ref check passed. No test or
guard was relaxed for this environment.

The full suite, coverage and hooks still need a run outside the sandbox
with ordinary temporary storage and loopback available. No further owner
decision is requested. The Git permission failure prevents delivery of
the requested commits. The changes and this report remain in the worktree.

## Orchestrator follow-up

STEP 1 READY: Allowed plain path segments after the v2 host and optional port so the split-frame endpoint resolves, while preserving SI-16 origin checks and disabled redirects.

The timeout in `test_the_first_frame_is_reassembled_across_reads` was at
the wait for the camera to become idle. The validator rejected the slash
in the pushed address before the first request. The library appends its
fixed stream path to that address. The test needs the resulting path
`/split/mjpg/video.mjpg`. Only the camera source and its generated copy
changed in this step. The existing test and its timeout are unchanged.

A direct assertion on the generated URL failed before this correction
and passed afterwards. The socket-free frame check used the test fixture's
multipart payload and split position with an aiohttp stream reader kept
open. The full loopback test still needs the orchestrator's rerun.

```text
3 accepted v2 URLs and 14 rejected inputs verified
Split fixture frame reassembled before EOF within the test bound
9 passed, 39 deselected, 5 warnings in 0.84s
All checks passed!
316 files already formatted
Success: no issues found in 246 source files
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
```

The nine camera cases include all three cross-origin refusal cases.
No staging or commit was attempted in this step.
