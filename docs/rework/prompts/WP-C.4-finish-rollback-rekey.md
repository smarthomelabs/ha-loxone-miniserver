# WP-C.4: Finish, rollback, "Miniserver replaced", duplicate-uuid guard

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/C.4-finish-rollback-rekey` off `main` |
| Depends on | WP-C.3 (adoption), WP-B.29 (`repairs.py` with the fix-flow registry), both merged |
| Runs in parallel with | C.5, C.9 (file-disjoint); `takeover/shims.py` belongs to C.6 — C.4 imports its API and never creates or edits that file, so it runs after C.6 merged (see Inputs) |
| Size | M (≈ 2 days) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-C.4 -b wp/C.4-finish-rollback-rekey main
cd ~/github/wt/ha-loxone-miniserver-C.4
```

Read first: `AGENTS.md`, `.agents/skills/takeover-migration/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`docs/rework/research/08-domain-switch-workplan.md` §2.1 ("Old entries when
the old code is uninstalled", "Disabling vs removing"), §2.5, §3 (the two
guards), §7.2 R2/R4; R6 §6.5.

## Goal

1. **Finish**: a fixable issue `takeover_finish` whose fix flow removes the
   disabled legacy entry (nothing is linked to it any more), optionally
   deletes the snapshot after a second confirmation, and tells the user to
   uninstall the old integration.
2. **Rollback**: a fixable issue `takeover_rollback`, offered only while the
   legacy entry exists **and** its code is installed, that restores the exact
   pre-takeover registries.
3. **Miniserver replaced**: a reconfigure path for the case where the probed
   serial differs from the entry's unique id. `storage-layout.md` §4 (K-46)
   decides: **replace the entry, never re-key an id**.
4. **Duplicate uuid across Miniservers**: an entity whose
   `(domain, loxone_miniserver, uid)` is registered to another config entry
   is skipped and the issue `duplicate_uuid_across_miniservers` is raised
   (R8 §3 guard 1, copied Loxone projects).

## Inputs
### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/storage-layout.md` §4 (what a takeover writes, the snapshot,
  rollback while the legacy entry exists) and §1 (what must never be rewritten).
- `docs/spec/entities/services-and-events.md` §5 for the names that keep resolving
  after the finish step.
- `docs/spec/entities/foundation.md` — what every entity shares: identity and the hub
  device (§1), naming (§2), state fan-out and availability (§3), the command path (§4),
  locked controls (§5), units and formats (§6), the shared on/off decoder (§7),
  attributes (§8), the frozen `device_type` labels (§9).
- The library, read-only: `git -C ~/github/aioloxone show main:<path>` for
  `docs/contract.md` and the library's `docs/spec/` — what `aioloxone` exposes and
  promises, so the platform stays thin.
- `LIVE-CHECKS.md` — recorded results (`F#<n>`, `LC-<WP>-<n>`). A result is a fact; an
  `[I]` rule waits for its row.
- Home Assistant's own developer documentation, and `AGENTS.md`'s deprecation calendar
  for which API is current.
- The Loxone documents — *Structure File* v17 and *Communicating with the Miniserver*
  v16, cited by page — and the research copies in this repository
  (`docs/rework/research/01…09`) for the Home Assistant findings. Where a research copy
  cites another project's files, read that as provenance only: the spec owns the
  behaviour.
- Test cases come from the spec's rules, its "Needs evidence" rows and the live-check
  rows this package owns — never from another project's test suite.

Where the spec marks a shape **frozen (takeover)** — unique ids, device identifiers,
legacy names — reproduce it byte for byte. Where it leaves naming, icons or
enabled-by-default free, improve it and say so in the report.


### Research and core behaviour

- R8 §2.5 rollback order, exactly:
  1. remove the `loxone.*` service aliases and legacy event listeners
     (otherwise the old integration's `has_service` guard, which returns early
     when the domain already has the service, keeps its own handlers and drops our
     own services never register);
  2. `async_set_disabled_by(new_id, USER)` (unloads; entities leave
     `entity_sources`);
  3. devices back: `new_config_entry_id=old_id` and `new_identifiers` =
     the **snapshot's full identifier set restored verbatim** — every
     identifier including foreign ones, not just the re-`loxone`-namespaced
     value (`storage-layout.md` §4); changed device fields (area,
     `name_by_user`, labels) come back from the snapshot too;
  4. entities back: `async_update_entity_platform(eid, "loxone",
     new_config_entry_id=old_id, new_unique_id=snapshot_uid if changed)`;
  5. `async_set_disabled_by(old_id, None)`;
  6. `async_remove(new_id)` (removes only entities new since the takeover).
- Gate: `loader.async_get_integration(hass, "loxone")` succeeds
  (TrueNAS `async_legacy_code_installed()` probe, R8 §2.2).
- Removing an entry deletes still-linked records
  (`core:homeassistant/config_entries.py:2421-2437`, `_async_clean_up`);
  after the move nothing is linked, so finish is safe.
- A diagnostic button cannot host rollback (it would belong to the entry
  being rolled back): use a repair fix flow (R8 §2.5).
- R8 §3 "Miniserver replaced" proposed re-keying the hub identifier and the
  serial-prefixed diagnostic unique ids; `storage-layout.md` §4 (K-46)
  **overrides** that: ids whose value embeds the serial (the four frozen
  hub diagnostics, notifications, weather, every `<serial>-health_<key>`,
  the hub device identifier) move **verbatim** or not at all. A serial that
  disagrees with the ids on disk means swapped hardware: replace the entry,
  never rewrite an id.

### Code from earlier WPs

- `takeover/store.py`, `takeover/adopt.py` (C.3), `repairs.py` fix-flow
  registry keyed by issue-id prefix (B.29), `config_flow.py` reconfigure
  step (B.4), `unique_ids.py` (B.5: serial-prefixed diagnostic ids),
  `entity.py` creation path with the duplicate-uuid hook (B.5 left a stub).
- `takeover/shims.py` (**owned by C.6**): `async_remove_legacy_aliases(hass)`
  and `async_remove_legacy_event_bridge(hass, entry)` are C.6's module and
  C.4 only imports them. Never create or stub `takeover/shims.py` here; if
  C.6 has not merged, C.4 reports the rollback module blocked rather than
  writing the file.

## Deliverables

1. `takeover/repairs.py`, registered with B.29's registry for the prefixes
   `takeover_finish_` and `takeover_rollback_` (issue ids embed the new
   entry id):
   - `TakeoverFinishFlow` (`RepairsFlow`): step `confirm`, then `delete_snapshot`
     (second confirmation, default keep), then the final "uninstall the old
     integration in Settings → Marketplace" message; calls
     `hass.config_entries.async_remove(old_id)`; sets
     `data.takeover.phase = "finished"`.
   - `TakeoverRollbackFlow`: step `confirm` lists counts; performs the six
     steps above from the snapshot; idempotent on retry (each step a function
     of current registry state); finishes with the old entry loaded.
2. `takeover/rollback.py`: `async_rollback(hass, new_entry, snapshot)` holding
   the algorithm, separate from the flow for testability. Before step 5
   (re-enabling the legacy entry) set `data.takeover.phase = "rollback"` on
   the new entry: the bridge release 1.2.0 (C.8) refuses to set up a legacy
   entry that a `loxone_miniserver` entry has taken over unless that phase
   is `"rollback"`. Keep the exact string; C.8 matches it.
3. Issue lifecycle in `takeover/issues.py` (this package owns that file):
   `takeover_finish` exists while `phase == "done"` and the legacy entry
   exists; `takeover_rollback` exists while the legacy entry exists and the
   code probe succeeds; both pass `config_entry_id=` and are refreshed with
   `ir.async_refresh_issues` on setup. Three 2026.11 details, all of
   `services-and-events.md` §4:
   - the refresh wraps **the check**, not the setup, and carries an
     `issue_id_pattern` that matches only C.4's own keys; it never wraps
     `async_forward_entry_setups` ("it does not raise when a platform fails or
     is retried later, so the refresh would delete issues that were never
     checked");
   - an issue this package could not re-check — the legacy entry is there but
     the probe did not answer — is kept with `ir.async_keep_issue`, not left to
     the refresh's delete;
   - nothing deletes these issues by hand. Removing the **new** entry deletes
     them with it ("Home Assistant deletes the issue when the config entry is
     removed"), so there is no delete loop in `async_remove_entry` and none in
     `takeover_finish`. The one delete C.4 keeps is the last-resort removal of
     the **legacy-domain** `auth_failed` that C.3 names, which belongs to
     another integration's namespace and no `config_entry_id` can reach.
   Because the ids embed the entry id, a house with two Miniservers gets two
   independent finish/rollback cards — assert that in the tests.
4. Reconfigure "Miniserver replaced" in `config_flow.py` (B.4's reconfigure
   step): when the probed serial differs, show a `replaced_confirm` step
   instead of aborting `unique_id_mismatch`. Its text states the §4
   consequence: on confirm the entry is **replaced** — a new entry is
   created with the new serial as unique id and the same credentials, and
   the old entry is removed after it, so the old hardware's ids leave with
   it and the new device starts with fresh ids. **No `async_update_entity
   (new_unique_id=...)` re-keying, no hub-identifier rewrite — anywhere.**
   Keep the mismatch abort for reauth.
5. Duplicate-uuid guard in the entity-creation path (B.5 hook): skip, raise
   `duplicate_uuid_across_miniservers` (config_entry_id=…) with the control
   name and the other entry's title as placeholders; log once at warning.
6. `strings/en/takeover.json` and `strings/en/config_reconfigure.json`
   fragments for every new step and issue.

## Semantics and evidence

| Rule | Tag | Source |
|---|---|---|
| Rollback order (aliases first, then disable new, devices, entities, enable old, remove new) | [D] core + design | R8 §2.5 |
| Rollback only while legacy code is installed | design | R8 §2.5, R6 §6.5 |
| Removing a legacy entry after the move deletes nothing user-visible | [D] core | `config_entries.py:2421-2437` |
| Serial-bearing ids are never re-keyed; swapped hardware replaces the entry | decision K-46 | `storage-layout.md` §4 |

## Tests (real `hass`, C.1 fixtures)

- Finish: after adoption the issue exists; running the fix flow removes the
  legacy entry, every moved entity and device still exists with the same
  ids, the snapshot is kept unless the second step says delete.
- Rollback round trip per variant: registries equal the C.1 fixture except
  `modified_at` (compare full dicts); the legacy entry loads against a **minimal
  stub integration** with domain `loxone` in the test config dir (created here:
  `hass.config.config_dir` fixture, a manifest, registered services and a no-op
  setup — enough for core to load the entry again). Never copy another
  project's integration into the test config; the stub itself registers the
  legacy `event_websocket_command` service behind the same `has_service`
  guard. Aliases are removed **before** the old services register (assert
  `hass.services.has_service("loxone", "event_websocket_command")` is
  served by the legacy handler, not ours).
- Rollback not offered when `async_get_integration("loxone")` raises
  `IntegrationNotFound`.
- Rollback crash halfway, rerun → completes.
- Replaced Miniserver: the fake reports a different serial; `replaced_confirm`
  explains the consequence; on confirm the new entry carries the new serial
  as unique id and the old entry (with its serial-bearing ids) is removed;
  on decline nothing changes. No registry entity's unique id was rewritten.
- Duplicate uuid: two entries serving fixtures that share one uuid (C.1
  `two_miniservers`) → the second entry skips that entity and raises the
  issue; the first entry's entity is untouched.
- **Non-vacuity proof:** remove aliases after re-enabling the old entry;
  move entities back before devices; abort on any serial mismatch in
  reconfigure; let the duplicate through; re-key the diagnostic ids instead
  of replacing the entry; restore devices with a rebuilt identifier set that
  drops the foreign identifier. Each must fail named tests.

## Documentation

- `CHANGELOG.md` `## Unreleased` (finish, rollback, replaced Miniserver,
  duplicate uuid), prose.
- `docs/decisions/C.4-rollback.md`.
- Hand C.9 the user-facing wording (put it in the ADR's last section).

## Out of scope

Scanner (C.5), alias implementation (C.6), the full e2e matrix (C.7),
rebuilding from `deleted_entities` (stretch for 1.1, R8 §7.2 R2).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, open PRs or post. No live Miniserver or owner HA.
- Commits `feat(takeover): …`, `feat(config_flow): …`, `test(…)`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py      # config_flow.py stays at 100 %
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
```

## Report

README §4.8, plus: the registry diff after a rollback (should be empty
except `modified_at`), how the `loxone` stub integration was built for the
rollback test, and the exact repair texts.
