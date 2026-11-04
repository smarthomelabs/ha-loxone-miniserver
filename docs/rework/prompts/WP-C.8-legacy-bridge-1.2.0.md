# WP-C.8: Legacy bridge release 1.2.0

| | |
|---|---|
| Repository | **the legacy integration** (`domain loxone`) — the owner's maintained continuation of the original author's project. The working checkout path comes from the owner: `L=<path the owner supplies>` |
| Branch | `release/1.2.0-bridge` off that project's default branch |
| Depends on | WP-C.2 merged in `ha-loxone-miniserver` (the `integration_discovery` contract: data `{"legacy_entry_id": …}` and `data.takeover.legacy_entry_id`/`phase` on new entries) |
| Runs in parallel with | none (wave 12a, after wave 11b merged; a different repository anyway) |
| Size | M (≈ 1.5 days) |
| Owner | ships the **same day** as `loxone_miniserver` 1.0, never before (R8 §7.1 "Order"); the owner tags and publishes |

Work in a git worktree of the legacy integration:

```
L=<the path the owner supplies>
git -C "$L" fetch --all --prune
git -C "$L" worktree add "$HOME/github/wt/legacy-bridge-1.2.0" -b release/1.2.0-bridge "<default branch>"
cd "$HOME/github/wt/legacy-bridge-1.2.0"
```

## The one exception, stated plainly

This is the only work package in the plan whose working target is the legacy
integration. It has to be: the bridge can only live where the users already are.
That exception is about *where you edit*, never about *where requirements come
from*:

- The clean-room rule (WP-R §3) still holds for `loxone_miniserver` in both
  directions: nothing in the legacy integration is a specification source for
  this repository, nothing here is copied there, and no rule in this repository is
  justified by tracing a legacy implementation. Do not grep, `git show` or
  `git log -p` that codebase to decide anything for this repository.
- Requirements here come from the behaviour users see, from the plan
  (`docs/rework/research/08-domain-switch-workplan.md` §2.6 is the authority for
  this WP; §2.1 "Discovery card from the bridge", §2.5 — rollback relies on step 4
  below — and §7.2 R2/R4), from R6 §6.3 step 4 and §7.3 (banner text), and from
  `docs/spec/entities/storage-layout.md` and
  `docs/spec/entities/services-and-events.md` §2 and §4.
- Do not read this repository's `docs/spec/` as a description of the legacy code
  in front of you, and do not read the legacy code as authority for a
  `loxone_miniserver` rule: something true only because the old integration did it
  that way is [I] until a live check names it (`AGENTS.md` rule 6).

Read first: this repository's `CHANGELOG.md` (voice), and the plan sections above.

## Specification sources (clean room — WP-R §3)

- `docs/spec/entities/storage-layout.md` §1–§4 — the `.storage` layout the bridge
  must leave untouched — and §5, the redaction guarantees that keep credentials out
  of stored data and display
- `docs/spec/entities/services-and-events.md` §2 — why the legacy status event must
  stay silent, and the event that replaces it; §4 for the repair keys
- `docs/spec/entities/foundation.md` §1 (identity) and §2 (naming) — why entity ids
  and history must survive the bridge
- `docs/rework/research/08-domain-switch-workplan.md` §2.1, §2.5, §2.6, §7.2, and
  R6 §6.3/§7.3 — the bridge's contract and wording
- the legacy integration's own public documentation (readme, wiki, issue tracker),
  cited by URL in the evidence column — never cloned, never searched for code

## Goal

The legacy integration's last feature-frozen release points users to Loxone
Miniserver and makes the takeover safe, with **no data changes**:

1. A non-fixable repair issue `moved_to_loxone_miniserver` linking the migration
   guide, created for every loaded entry.
2. A "Discovered: Loxone Miniserver" card when the new integration is installed
   (`integration_discovery` flow per legacy entry).
3. Refuse to set up an entry that has been taken over (unless rolled back), so a
   hand-re-enabled old entry cannot create `…_2` duplicates and a second websocket
   session (R8 §7.2 R4).
4. Register the domain services unconditionally, so a rollback always gets real
   services even if an alias lingered (R8 §2.5 step 1, §2.6 item 4).
5. Readme banner, release note, changelog.

## Behaviour to preserve

Written from what users and the takeover depend on, not from a trace of the old
implementation. Locate each behaviour by reading the file you are editing.

- The domain services are registered during integration setup and removed when the
  last entry unloads; there is an early return that skips registration when a
  handler for the legacy event service already exists (that is the bug R8 §2.6
  item 4 removes — confirm it by reading the registration function in the file you
  are editing, which is your working target and not a source of truth for this
  repository).
- Repair issues are translated in every language the legacy integration ships, and
  its test suite already checks that every issue id has every language; the new
  key must satisfy that same test.
- Entries do a first refresh and an auth escalation during setup; the takeover
  refusal must happen before anything opens a connection.

## What to build

1. **Issue** `moved_to_loxone_miniserver` in `async_setup_entry` (after a
   successful setup, `is_fixable=False`, `is_persistent=False`, severity warning,
   `learn_more_url` = the migration guide URL; use a constant
   `MIGRATION_GUIDE_URL` with the URL from the owner, default to this
   repository's `docs/migration.md` on GitHub under `<org>` (D3) and say in the
   report that the owner must confirm it). One issue for the domain (issue id
   without entry id), deleted when the last entry is removed.
2. **Discovery card**: in `async_setup_entry`, `try: await
   loader.async_get_integration(hass, "loxone_miniserver")`; on success
   `discovery_flow.async_create_flow(hass, "loxone_miniserver",
   {"source": SOURCE_INTEGRATION_DISCOVERY}, {"legacy_entry_id": entry.entry_id})`;
   `except IntegrationNotFound: pass`. Starting the flow loads only the new
   integration's `config_flow` (`core:homeassistant/config_entries.py` — cite the
   lines you read); the helper queues until Home Assistant has started and
   de-duplicates (`core:homeassistant/helpers/discovery_flow.py` — same). Nothing
   changes without the user's click.
3. **Refuse taken-over entries**: at the top of `async_setup_entry`, if any
   `hass.config_entries.async_entries("loxone_miniserver")` entry has
   `data.get("takeover", {}).get("legacy_entry_id") == entry.entry_id` and `phase`
   is not `"rollback"` (the value C.4 sets before it re-enables the legacy entry;
   confirm against the merged C.4 code), raise
   `ConfigEntryError(translation_domain=DOMAIN, translation_key="taken_over")`. Do
   this before any connection is opened. And **do not add any raise of a
   repair issue `auth_failed`**: that key is dropped
   (`services-and-events.md` §4) — rejected credentials are a setup
   `ConfigEntryAuthFailed`/reauth matter, and 1.0 deletes any leftover
   `auth_failed` issue at adoption.
4. **Unconditional services**: remove the skip-registration early return and make
   registration idempotent another way: track registration in a module flag set in
   `async_setup` (which runs once per Home Assistant start) and use
   `hass.services.async_register`, which replaces an existing handler (core
   semantics: re-registering overwrites; confirm in `core:homeassistant/core.py`
   `ServiceRegistry.async_register` and cite the line). Keep the
   removal-on-last-unload behaviour.
5. **Translations**: `issues.moved_to_loxone_miniserver` and `exceptions.taken_over`
   in every language that project ships.
6. **Version** `1.2.0` in `manifest.json`; a `CHANGELOG.md` section
   `## 1.2.0 - <date left as YYYY-MM-DD>` (the owner sets the date when tagging):
   what users see, the migration guide link, that nothing changes in their data,
   and the sunset (security fixes for six months, then archived; proposal §7).
7. **Readme banner** at the top (R6 §7.3 text adapted to the final names): "This
   integration continues as **Loxone Miniserver** (`loxone_miniserver`). It takes
   over your existing setup and keeps entity ids and history: see the migration
   guide. This repository receives security fixes until <date> and will then be
   archived."; plus a line in that project's own comparison document.

## Facts

- Disabled entries are never set up (`core:homeassistant/config_entries.py` — cite
  the lines), so the refusal only matters for a user who re-enables by hand.
- Users of the original author's unmodified version get no card unless that
  project ships the same hook; the migration guide makes the user-step menu the
  primary path (R8 §2.6 last paragraph). Open no issue or pull request
  anywhere (AGENTS.md rule 10).

## Tests (real `hass`, that project's harness)

- The issue exists after setup and is gone after the entry is removed.
- With a stub `loxone_miniserver` integration available (a minimal
  `custom_components/loxone_miniserver/` in the test config dir with a
  `config_flow.py` that records `async_step_integration_discovery`), a flow with
  source `integration_discovery` and the right data is started once per entry;
  without it, nothing happens and nothing is logged above debug.
- A `MockConfigEntry(domain="loxone_miniserver", data={"takeover":
  {"legacy_entry_id": <id>, "phase": "done"}})` makes the legacy entry fail with
  `ConfigEntryError` and state `SETUP_ERROR`, without any connection attempt
  (`mock_connection.open` not awaited); with the rollback phase the entry sets up
  normally.
- Services are registered even when a foreign handler for the legacy event service
  already exists, and the legacy integration's handler is the one that runs.
- The translation test pattern already in that suite covers the new keys in every
  language.
- **Non-vacuity proof:** restore the skip-registration early return; drop the
  takeover check; drop the `IntegrationNotFound` catch. Each must fail a named
  test; record in the commit bodies.

## Out of scope

Any data migration, any change to entities, the takeover itself (new integration),
changes in the original author's repository, a new feature.

## Rules

- Clean room (WP-R §3), as stated in "The one exception" above: the legacy
  integration is the working target here and never a specification source for this
  repository; nothing is copied in either direction, and no rule in this
  repository is justified by tracing its code.
- Do not push, tag, open a PR or post anything. Do not contact the live Miniserver
  or Home Assistant. The owner tags `v1.2.0` and publishes, on the same day as
  `loxone_miniserver` 1.0.
- Small commits, conventional subjects as in that project's `git log`
  (`feat(bridge): …`, `docs: …`, `release: 1.2.0` prepared but **not tagged**),
  bodies citing R8 §2.6 and the core paths; no AI attribution trailers
  (`AGENTS.md` rule 11).
- Leave that project's own lint and Python-target configuration alone; keep its
  lint entry point clean.

## Verification

Run from the worktree root with that checkout's own virtualenv (the owner supplies
it):

```
V="$L/.venv"
"$V/bin/python" -m pytest -q
PATH="$V/bin:$PATH" scripts/lint --check
```

Run its suite against the Home Assistant versions its CI already tests, plus the
current beta. `discovery_flow.async_create_flow` and `ConfigEntryError` with
translation keys must work on all of them; if an API differs on the oldest, guard
it and say so.

## Report

What changed, the non-vacuity evidence, the migration-guide URL used and whether
the owner must change it, the rollback phase value matched against C.4, and the
exact release steps the owner runs (tag `v1.2.0` on the same day as
`loxone_miniserver` 1.0).
