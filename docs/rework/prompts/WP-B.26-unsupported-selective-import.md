# WP-B.26: Unsupported controls, selective import, supported-blocks page

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.26-unsupported-selective-import` off `main` |
| Depends on | WP-B.4, WP-B.5 (merged), and library item **CG-F12-9** (the serialisation redaction hook) applied to `contract.md` and implemented on library `main`; best after most platform WPs, so the generated page is meaningful (it regenerates anyway) |
| Runs in parallel with | WP-B.27 (B.27 owns `subentry_flow.py`; this WP implements B.4's declared selective-import step, it owns no new step) and WP-B.28, all in wave 9a; C.2 and C.3 run in waves 9b/9c, not with this WP |
| Size | M (≈ 2 days) |
| Owner | **D18** selective-import default (if unanswered: import everything; the preview offers exclusions) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.26 -b wp/B.26-unsupported-selective-import main
cd ~/github/wt/ha-loxone-miniserver-B.26
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`docs/rework/00-rework-proposal.md` §5.1 items 14–15;
`docs/rework/research/05-community-and-competitors.md` (differentiators 4
and 6; `grep -n "differentiator" …`);
`docs/rework/research/04-loxone-protocol-and-features.md` §3.8 ("stay
tolerant of unknown types"), §3 (the catalogue: what is supported);
`docs/rework/research/07-platinum-gap-audit.md` §2.3 `docs-supported-functions`;
`docs/rework/research/02-ha-best-practices.md` §2.3 (generated docs).

## Goal

1. **Unsupported controls are visible, not dropped.** Every control (and
   visualised sub-control) whose type has no schema gets one diagnostic
   sensor **on the control's own device**, **disabled by default**, named
   by translation key (`unsupported_control`, placeholder `type`), unique
   id `<uuidAction>-unsupported` (the frozen bare `<uuidAction>` is never
   used — `storage-layout.md` §3; pre-registered by B.5, no
   `unique_ids.py` edit), with state = the Loxone
   type and attributes listing its state names (not values). Controls with
   `type == ""` (do not visualise, R4 §2.9) are skipped silently.
2. **No repair issue** (`services-and-events.md` §4): unsupported types go
   to **diagnostics plus one debug log line** per type (the diagnostics
   export lists the types with counts and a **copyable, redacted structure
   snippet** per type — state names, details keys and value types, no
   names, rooms, uuids or values beyond enums — so a user can paste it into
   a "new control type" issue). Redaction goes through the **library's
   redaction hook** (CG-F12-9, pending gate) — no local `TO_REDACT` list,
   no local redaction tool.
3. **Selective import with a preview**: the options step comes from **B.4's
   declared field** (B.4 creates the step and the `excluded` key per
   `storage-layout.md` §1 — B.26 fills the schema and honours it, never
   adds a step or key): a list of
   the Miniserver's controls grouped by room and type, with counts of the
   entities each would create; the user unchecks rooms, types or single
   controls; the exclusion set is stored in options; excluded controls get
   no entities and their existing devices are removed on reload; nothing
   is excluded by default (D18).
4. **Generated supported-blocks page**: `scripts/gen_supported.py` writes
   `docs/supported-controls.md` from the registry (type → platforms,
   entity names, notes, evidence/live-check status), and a test fails when
   the committed page is stale.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- The **Entity inventory** section of every file in `docs/spec/entities/` — together
  they are the supported-control list the docs page and the selective-import options
  are built from; anything not in an inventory is unsupported and must be listed as
  such, not dropped in silence.
- `docs/spec/entities/foundation.md` §1 for how a control becomes an entity at all.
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
### Code from earlier WPs

B.5 `registry.unmatched_controls`, `platform_setup`, `ControlSchema`;
B.4 `options_flow.OPTION_STEPS` (declares the selective-import step and the
`excluded` key — B.26 fills it, never adds to it); B.25 `dynamic.py` (must
respect the
exclusion set: add one call `selective.is_excluded(entry, control)` where
B.25 builds entities; if B.25 is not merged yet, add the check to
`platform_setup` only and note it); A.8 `Structure` (rooms, categories);
the library's redaction hook (CG-F12-9) — **not** the CLI redaction helper.

## Deliverables

- `unsupported.py`: schema `UNSUPPORTED_SCHEMA` (platform sensor,
  `entity_category=DIAGNOSTIC`, `entity_registry_enabled_default=False`,
  unique id `<uuidAction>-unsupported` (`storage-layout.md` §3 — never the
  bare `<uuidAction>`, pre-registered by B.5), on the control's own
  device), `structure_snippet(control) -> str` (JSON, shape only, redacted
  through the library hook). `sensor.py` already carries B.5's pre-wired
  import of `unsupported.SCHEMAS` — **do not edit `sensor.py`** (B.11 owns
  it); `async_update_unsupported_debug(structure)` emits the one debug
  line per type and contributes the diagnostics section.
- `selective.py`: option key `excluded` (`{"rooms": [...], "types":
  [...], "controls": [...]}` of uuids/type names), `is_excluded(entry,
  control) -> bool`, `preview(structure, schemas) -> list[PreviewRow]`.
- `options_flow.py`: **no new step or key** (B.4 declared the selective
  step and `excluded` per `storage-layout.md` §1 — README §2 freezes it);
  implement the step's schema and handler: a
  multi-select per room and per type, plus a "single controls" step for
  controls inside included rooms/types (keep it to two pages); the preview
  text lists entity counts.
- `scripts/gen_supported.py` and `docs/supported-controls.md`; table
  columns: Loxone type, HA platforms, entities (translation-key names),
  since version, evidence (D/O/I) and open live checks (read
  `LIVE-CHECKS.md` IDs from the schema's `live_checks` field: add an
  optional `live_checks: tuple[str, ...] = ()` and `notes: str = ""` to
  `ControlSchema`, a small edit to B.5's dataclass, documented).
- `strings/en/unsupported.json`, `icons/unsupported.json` — **your own
  fragments** (README §2, one fragment per package): the entity names and
  the config/options subtree for your step both live here; never edit B.4's
  `config`/`options` fragments.
- `tests/unsupported/`, `tests/selective/`, `tests/docs/test_supported_page.py`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Unknown types must be tolerated, logged once at debug, never crash setup | [R] + design | R4 §3.8 | `unmatched_controls` | – |
| `type == ""` means "do not visualise" | [D] Structure File | R4 §2.9 | skip in `unsupported.py` | – |
| User value: see what is unsupported and file a precise request | user need | R5 differentiators 4 and 6 | issue + snippet | – |
| The snippet must not leak names, rooms, uuids, serial, users | security | proposal §3 rule 5 | `structure_snippet` | – |

## Tests (real `hass`, fake Miniserver)

- Fixture overlay with two unknown types (`Sauna`, `MyFutureType`) and one
  `type: ""`: two disabled diagnostic sensors exist on their controls'
  devices (ids `…-unsupported`), none for `""`; the entry's diagnostics
  list both types with counts and snippets; one debug log per type; no
  repair issue is created; the snippet contains no uuid, name,
  room or serial (regex over the snippet against the fixture values).
- Options `import`: exclude a room → reload → its controls have no
  entities and their devices are gone; include it again → back; the
  preview counts match the entities created (compare with the entity
  registry).
- `docs/supported-controls.md` up to date (`gen_supported.py --check`).
- **Non-vacuity proof:** create entities for `type == ""`; leave the room
  name in the snippet; ignore the exclusion set in `platform_setup`;
  raise an `unsupported_controls` repair issue;
  hand-edit the generated page. Each must fail a named test; record in
  commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: unsupported blocks show up as disabled
  diagnostics listed in the entry's diagnostics; choose which blocks to
  import; prose voice.
- `docs/integration.md`: "Supported functionality" links
  `supported-controls.md`; "Configuration options" gains the import step
  (append rule: your own rows only).

## Out of scope

Implementing support for any new type; the docs site build (C.9);
excluding single entities of a control (users disable entities in HA).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- No content from the owner's private structure file in tests or docs.
- Small commits (`feat(unsupported): …`, `feat(options): …`, `docs: …`),
  no `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/gen_supported.py --check
uv run --frozen python scripts/check_coverage.py --report
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: the D18 answer used, a sample redacted snippet, the
generated page's row count, and whether B.25 was merged (exclusion check
location).
