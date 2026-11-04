# WP-C.7: Takeover end-to-end suite

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/C.7-takeover-e2e` off `main` |
| Depends on | WP-C.4, C.5, C.6 and WP-B.30 (all platforms; parity pending dir gone), merged |
| Runs in parallel with | C.9 only (both wave 11b, file-disjoint); wave 11b starts when B.30 (11a) is merged |
| Size | M (≈ 2 days; R8 §7.1 step 9, on the critical path) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-C.7 -b wp/C.7-takeover-e2e main
cd ~/github/wt/ha-loxone-miniserver-C.7
```

Read first: `AGENTS.md`, `.agents/skills/takeover-migration/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`docs/rework/research/08-domain-switch-workplan.md` §6 (tests 1–10, the
authority), §2.1 "Statistics and history", §7.2 R1/R3.

## Goal

Prove, against the hand-built spec fixtures and real HA, that a takeover keeps
everything users care about, on the minimum, latest and beta HA. C.3–C.6
tested their parts; this WP closes the gaps listed in R8 §6 and makes the
suite the release gate for the migration.

## Inputs
### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/storage-layout.md` §1–§4 and `services-and-events.md` §5 — the
  end-to-end expectations: ids kept verbatim, history preserved, names still resolvable.
- The C.1 fixtures — **hand-built from `storage-layout.md` §1–§3 and tagged
  [spec]**, not recorded from any install — the suite asserts against them,
  not against any other project's test suite.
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


- C.1 fixtures (`tests/fixtures/takeover/<variant>/`, `customise`), C.3
  engine, C.4 rollback, C.5 scanner, C.6 shims.
- The names oracle `tests/snapshots/entity_names.json` (AGENTS.md: the
  oracle for what entity ids and names a structure must produce) and the
  extended contract `tests/parity/entity_contract.json` (unit, state_class,
  device_class) from B.30, generated from `storage-layout.md` §3a **as
  corrected by the `LC-I.F7-2` dump**: rows not yet tagged from a dump
  **warn but never reject** until `LC-I.F7-2` is recorded. The single
  exception table is `declared_exceptions` (B.30's names) — there is no
  second allowlist file.
- This repository's synthetic `tests/fixtures/LoxAPP3.json` served by the
  `harness` fake.
- Core references: `core:tests/components/marketplace/test_takeover.py:196-271`
  (double boot), recorder `core:homeassistant/components/recorder/entity_registry.py:24-44`
  (reacts only to entity_id changes).

## Deliverables

`tests/takeover/test_e2e.py` (and helpers in `tests/takeover/`) covering R8
§6, item by item; reuse the existing tests where C.3–C.6 already cover an
item and reference them in a coverage table in the module docstring instead
of duplicating:

1. **End-to-end per variant** (`upstream_v4`, `legacy_v5`, `two_miniservers`,
   each plain and `customise`d): boot, flow, setup; every snapshot field of
   R8 §6's tables unchanged except platform, config entry, identifiers;
   user-disabled stays `user`, config-entry-derived becomes `None`; device ids
   unchanged; legacy entry disabled; no repair under a legacy-domain issue
   id; the carried options are on the new entry and the dropped ones are
   named in `takeover_review`; **second boot changes nothing**.
2. **Statistics**: with `recorder_mock`, `async_import_statistics` for a
   Meter energy sensor and a temperature sensor before the takeover; after it,
   `statistics_during_period` and `list_statistic_ids` are identical, and
   **no** "units changed / state class removed" issue is raised by the
   sensor statistics validator (R8 §2.1 residual risk).
3. **Idempotency and crash**: crash after N moves for N in {1, half, all-1};
   snapshot not overwritten; running the flow twice for the same serial
   aborts `already_configured`.
4. **Collisions**: fresh `loxone_miniserver` entry first (`…_2` entities)
   → legacy wins; identifier already claimed → the **legacy device wins**
   (fresh device removed, legacy device keeps id, area and labels).
5. **Guards**: legacy `LOADED` → no adoption + `takeover_blocked`; legacy
   code uninstalled → takeover works and rollback is not offered.
6. **Rollback** round trip: registries equal the fixture (except
   `modified_at`), including a device with a **foreign identifier** restored
   verbatim; aliases removed first, old services register afterwards;
   "Miniserver replaced" **replaces the entry** and rewrites no unique id.
7. **1:1 mapping**: build a v5 registry from `tests/snapshots/entity_names.json`
   into `hass_storage`, take over, set up against the same
   `LoxAPP3.json`; every `(domain, unique_id)` is claimed by a **loaded**
   entity with the identical entity_id; no entity_id ends in `_2`; the "not
   continued" list equals the single `declared_exceptions` table exactly
   (B.30's names — `binary_sensor.info_only_inference`,
   `sensor.reset_counter_state_class`, `sensor.storage_level_model` — plus
   the not-continued members C.3 lists: intercom `switch` records, the
   `TextInput` sensor duplicate, never-pushed energy registers); the
   notifications sensor is **adopted**, never on that list; unit, state
   class and device class equal `entity_contract.json`.
8. **Scanner**: covered by C.5; add the full-fixture run here (all variants
   with the C.5 YAML set) and assert the issue placeholder text.
9. **Shims**: covered by C.6; add the combined case "taken over + rollback +
   re-takeover" to prove aliases/listeners never leak.
9b. **Adoption extras**: the notifications sensor carries its frozen unique
   id after adoption; the moved rooms are in the B.25 area record store; a
   `customise`d YAML platform record raises `yaml_config_present`.
10. **Matrix**: the suite runs in CI on min/latest/beta (B.1 matrix) and
    locally in the venvs named in `docs/rework/prompts/README.md` §4.6; mark
    nothing as skipped by HA version without a reason string.

Also: `scripts/takeover_dry_run.py` for C.10: given a path to a **copy** of
a `.storage` folder, boots a throwaway HA in a temp dir with the new
integration and a fake Miniserver serving a structure file the user points
to, runs the takeover, and prints a diff report (moved, collisions, not
continued, scanner findings). It never writes to the given path: it copies
it into its own temp dir first, and it refuses to start unless the
`--i-made-a-copy` flag is passed.

## Semantics and evidence

All expectations are core behaviour already cited in R8 §2.1 ([D]) or the
**hand-built** registry shapes of the C.1 fixtures ([spec],
`storage-layout.md` §1–§3). No new inference.

## Tests

The deliverable is tests. **Non-vacuity proof** for the new cases: give one
taken-over sensor a different unit in its description (test 2 and 7 must
fail), skip one entity in adoption (test 7 fails with that unique id named),
make the second boot re-run the snapshot write (test 1 fails). Record in the
commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: one line (no user-visible change).
- `docs/decisions/C.7-not-continued.md`: the `declared_exceptions` rows the
  suite asserts and why each entry cannot be continued.
- Hand C.9/C.10 the dry-run script usage (docstring + a section in
  `docs/release/takeover-dry-run.md` if C.10 has not created the folder yet,
  create it with only that page).

## Out of scope

New takeover behaviour (fix it in a follow-up WP if a test finds a bug;
report it instead of silently patching C.3–C.6 beyond a minimal fix),
running the dry run on the owner's real storage (C.10, owner).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- No push, tag, PR or posting. No live Miniserver or owner HA.
- Commits `test(takeover): …`; a bug fix found here is its own `fix(takeover): …`
  commit with the failing test named; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen pytest -q tests/takeover -p no:randomly     # the suite alone, deterministic order
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
```

## Report

README §4.8, plus: the R8 §6 coverage table (test → test id), the
not-continued allowlist, every bug found and fixed (with its failing test),
and the run time of the takeover suite.
