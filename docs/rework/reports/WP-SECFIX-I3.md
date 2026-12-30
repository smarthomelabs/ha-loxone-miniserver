# WP SECFIX-I3 · NFC privacy and legacy events

Branch `wp/SECFIX-I3`, head `d3219be`. Both this branch and
`staged/after-0.3.0` pointed at the 0.3.0 release. The brief described I1
and I2 as included. Their changes were on separate branches here. No merge,
rebase, staging or commit was performed. Reconcile the entry hooks, constants,
takeover shims, export map, entry tests, docs and changelog when combining
the branches. Rebuild translations and the custom tree after combining sources.

Evidence comes from SI-17 and SI-13 in SEC-I-r1 and VER-SI-r1, the owner
rulings of 2026-12-29, and the in-memory fake. No new hardware assumptions,
snapshot changes, dependencies, quality-scale status changes or protected
patches. No open questions.

## STEP 1 READY: Make NFC names optional and preserve existing entries

The Entities page saves `show_nfc_user_names`. Missing means off, including
new takeovers. Migrating a version 1.0 or 1.1 entry to 1.2 enables the
option while preserving existing options and any explicit choice. With names
off, the main sensor keeps its ID, skips the name stream and shows `unknown`.
Other reader states continue to work. New and restored access events retain
their type and timestamp without a user attribute. The core export includes
the option and helper from the first sensor row. Both migration test trees
expect 1.2.

The new tests in `tests/test_nfc_privacy.py` cover sensor seeding and pushes,
access classification, upgrade and opt-out through the real options flow.
The previous sensor, event and options tests now exercise the intended setting.
The user guide, migration guide, changelog and sensor, event and storage specs
describe the behavior and Recorder exclusions.

## STEP 2 READY: Filter takeover events and warn on legacy secured sends

Compatibility remains on for takeovers. The bridge excludes every NFC last-user
UUID before subscribing unless names are enabled. It also skips seeding and
tracking names for `loxone_nfc_auth`, preserving the nullable `user` key.
The tests exercise both events before and after enabling names.

A `loxone_send_secured` event with string fields routed to one entry raises
the translated warning `legacy_send_secured` for that entry. It carries no
payload or placeholders and clears on teardown. The test uses a blocking
`loxone_miniserver.send_secured_command` service call and a real bus event.
Both take the secured route and only the event raises the warning. The guide
and services-and-events spec describe the caller's exposure, including the
admin action's `call_service` event. A listener cannot remove a caller's event.

## Non-vacuity evidence for review

Before the fixes, the four tests failed on the visible sensor name, missing
migration, both legacy authentication names and missing warning.

```text
4 failed, 5 warnings in 0.90s
```

Ran the repository's `prove_nonvacuous.sh` through an in-memory adaptation
for frozen uv, worktree-local temporary output and a generated-tree rebuild
before each pytest invocation. Used its dirty-tree mode and source-only
defect patches. The script checked restoration after each reversal.
The last two proofs include the blocking action check.

```text
Non-vacuous: tests/test_nfc_privacy.py::test_new_reader_keeps_anonymous_access fails with sensor.patch applied (1 failed, 5 warnings in 0.59s), passes without it (1 passed, 5 warnings in 0.46s).
Non-vacuous: tests/test_nfc_privacy.py::test_new_reader_keeps_anonymous_access fails with event.patch applied (1 failed, 5 warnings in 0.56s), passes without it (1 passed, 5 warnings in 0.44s).
Non-vacuous: tests/test_nfc_privacy.py::test_upgrade_preserves_names_until_opt_out fails with migration.patch applied (1 failed, 5 warnings in 0.79s), passes without it (1 passed, 5 warnings in 0.54s).
Non-vacuous: tests/test_nfc_privacy.py::test_upgrade_preserves_names_until_opt_out fails with restore.patch applied (1 failed, 5 warnings in 0.57s), passes without it (1 passed, 5 warnings in 0.48s).
Non-vacuous: tests/test_nfc_privacy.py::test_takeover_filters_names_on_both_events fails with legacy-state.patch applied (1 failed, 5 warnings in 0.57s), passes without it (1 passed, 5 warnings in 0.47s).
Non-vacuous: tests/test_nfc_privacy.py::test_takeover_filters_names_on_both_events fails with legacy-auth.patch applied (1 failed, 5 warnings in 0.54s), passes without it (1 passed, 5 warnings in 0.44s).
Non-vacuous: tests/test_nfc_privacy.py::test_secured_event_warns_until_unload fails with warning.patch applied (1 failed, 5 warnings in 0.57s), passes without it (1 passed, 5 warnings in 0.52s).
Non-vacuous: tests/test_nfc_privacy.py::test_secured_event_warns_until_unload fails with unload.patch applied (1 failed, 5 warnings in 0.61s), passes without it (1 passed, 5 warnings in 0.49s).
```

## Local checks

Home Assistant 2026.11.0, real hass and aioloxone.testing.FakeClient.
Used the existing environment with offline, no-sync uv. The default cache
was unwritable, so the cache and temporary files stayed in the worktree.
The library ref check against its default main reported a mismatch. The
imported checkout is the release tag pinned in the manifest and CI.
With local absolute paths omitted, the pinned check was

```text
AIOLOXONE_EXPECTED_REF=v0.3.0 scripts/check-aioloxone-ref.sh --path ../aioloxone
OK: aioloxone resolves to [checkout] at e0c8a536267c6132d1c5e7e64270b8a2ef3b311e == [repository]@v0.3.0
```

```text
uv run --frozen ruff check
All checks passed!
uv run --frozen ruff format --check
315 files already formatted
uv run --frozen mypy
Success: no issues found in 245 source files
uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
uv run --frozen python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current
git diff --check
```

Final targeted selection, excluding the loopback reload and optional MkDocs
build, with the two relevant full export checks included

```text
uv run --frozen pytest -p no:cacheprovider --no-cov -q tests/test_nfc_privacy.py tests/config_flow/test_options.py tests/test_docs.py tests/test_build_strings.py tests/test_custom_build.py tests/test_bootstrap.py tests/test_fake_client_session.py tests/test_core_boundary.py tests/docs/test_p20_docs.py tests/test_export_core.py::test_real_guard_and_migration_strings_ride_their_rows tests/test_export_core.py::test_const_keeps_one_line_per_exported_module -k 'not test_mkdocs_build_strict and not test_a_change_reloads_the_entry' --tb=short --show-capture=no --disable-warnings
101 passed, 2 deselected, 5 warnings in 11.73s
uv run --frozen pytest -p no:cacheprovider --no-cov -q tests/test_quality_scale.py -k 'not test_config_flow_fields_translated' --tb=short --show-capture=no --disable-warnings
31 passed, 1 skipped, 1 deselected, 5 warnings in 61.02s (0:01:01)
```

A broader run including all of test_export_core initially had five formatting
failures. Ruff skipped the exporter's scratch directories under the ignored
virtual environment. All five failed nodes passed when rerun with TMPDIR set
to the worktree root. No exporter changes were required.

```text
5 failed, 296 passed, 2 deselected, 5 warnings in 197.53s (0:03:17)
5 passed, 5 warnings in 2.28s
```

The brief reserves the full suite and coverage for the orchestrator because
loopback tests cannot run here. The other pinned HA versions, standalone core
tests and full prek run remain unverified. The hook configuration invokes
unfrozen uv and includes external hooks, outside this offline assignment.

## Translation review

English sources are `strings/en/options.json` and
`custom/strings/en/takeover.json`. German, Dutch and Czech counterparts are
present for language review. Review the label **Show NFC user names** and
its description about recording who used the reader and when, plus the
warning **Replace the loxone_send_secured event** and its three steps.
