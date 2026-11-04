# WP-B.24: lock and valve platforms (post-1.0)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (integration only — the irrigation model is the **library's** implementation, see Depends on) |
| Branch | `wp/B.24-lock-valve` off `main` |
| Depends on | WP-B.5, WP-A.10, WP-A.12 (merged); the **library irrigation lane** (`controls/irrigation.md` applied to `contract.md`, the `Irrigation` model + builders implemented on library `main` — names currently **pending lane**, no `controls/irrigation.pyi` yet) and library live check **`LC-F.12-1`** (the zone-numbering question, G.11's single id for this family); not needed for 1.0 |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5 |
| Size | S (≈ 1 day) |
| Owner | **post-1.0**: run only when the owner schedules it. Hardware: none in the house (volunteer with an Irrigation block, behind `LC-F.12-1`) |

You work in one worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.24 -b wp/B.24-lock-valve main
cd ~/github/wt/ha-loxone-miniserver-B.24
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/loxone-protocol/SKILL.md`; in this repository:
`docs/rework/research/04-loxone-protocol-and-features.md` §2.9 (control
fields: `jLockable`, `lockcontrol`), §3.7 (Irrigation), §5 C2 and C3; the
*Structure File* v17 Irrigation section and the lock commands, cited **by
page** (WP-R §3).

## Goal

The brief lists `lock` and `valve` "where applicable". This WP decides and
delivers:

1. **ADR** `docs/decisions/B.24-lock-and-valve.md`:
   - `lock`: per `lock.md` — the control lock (`lockcontrol`/`unlockcontrol`,
     `jLocked`) is an administration switch ("Controls that are locked can't
     be controlled via API or logic inputs", admin-only), not a door lock,
     and the gate opener's documented inputs are momentary. **No `lock`
     entity**; what is delivered instead is `lock.md`'s table (the shared
     `locked` / `locked_by` / `lock_reason` attributes, the cover safety
     attributes) — cite it, do not restate it. **There is no "locked"
     diagnostic sensor from B.13**: that id was dropped; lock state is
     attributes on the control's own entities. Door openers stay buttons
     (B.15). Record the decision and the alternative.
   - `valve`: one `valve` entity per Irrigation **zone** (`valve.md` §1).
2. **Library**: **none to write.** The zone decode and every command builder
   are the library's irrigation lane (`irrigation_zone_records`,
   `irrigation_active_zone`, `irrigation_is_running`, `command_select`,
   `command_stop`, … — `valve.md` header). B.24 **runs only when those names
   are implemented on library `main`** (they are pending lane: the lane spec
   exists, no `controls/irrigation.pyi` at `main` yet); until then report the
   lane gap and stop — do not create `aioloxone.controls.irrigation` here or
   in a side branch (`AGENTS.md` rule 3).
3. **Integration**: `valve.py` with one `ValveEntity` per zone, **zero-based
   zone ids 0–7 only** (`valve.md` §1: `zones[].id` is the single numbering;
   a `zones` entry with id ≥ 8 is skipped with one log line — `currentZone`
   `8` is `IRRIGATION_ALL_ZONES`, not a ninth zone; `−1` is
   `IRRIGATION_IDLE_ZONE`). Open = the library `command_select(zone)`; close
   = `command_stop` only when this zone is the active one; `is_closed` from
   `irrigation_active_zone`; an id outside the enumeration is **refused**
   (zones are an enumeration — no clamping); `reports_position = False`,
   `ValveDeviceClass.WATER`, unique id `<uuidAction>/zone<id>` (new id,
   pre-registered by B.5 — no `unique_ids.py` edit); `PARALLEL_UPDATES = 1`
   (command platform value — `foundation.md` §3). `lock.py` stays a stub
   with an empty `SCHEMAS` and a comment pointing to `lock.md` and the ADR.
4. No parity records for either platform (the previously installed
   integration had neither).

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/lock.md` — why neither lock-shaped thing becomes a `lock`
  entity, and what is delivered instead.
- `docs/spec/entities/valve.md` — one valve per irrigation zone, the zone numbering
  (zero-based 0–7, `IRRIGATION_ALL_ZONES` for `8`), state, rain awareness; its
  single live-check id is library **`LC-F.12-1`**.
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

`aioloxone.structure` (A.8: `jLocked`, restrictions), the library's
irrigation lane once implemented on `main` (`valve.md` header list), B.5's
registry, entity, unique ids, devices; the shared lock attributes
(`foundation.md` §5, B.5's entity base).

## Deliverables

- `custom_components/loxone_miniserver/valve.py`,
  `strings/en/valve.json` (zone name placeholder: the Loxone zone name is
  user text, so use `translation_placeholders`), `icons/valve.json`,
  `tests/platforms/test_valve.py` + snapshot, overlay
  `tests/fixtures/controls/B.24.json`, the ADR.
- No library deliverables (see Goal 2); no new `LIVE-CHECKS.md` entry — the
  live check is the library's `LC-F.12-1`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Irrigation states and commands per the library lane table | D | `valve.md` header/§2 | `irrigation_zone_records`, `irrigation_active_zone`, `command_select`, `command_stop` (library, pending lane) | `LC-F.12-1` (library-owned, volunteer: select a zone and read `currentZone`) |
| Zero-based zone ids 0–7; `currentZone` `8` = all zones, `−1` = idle; ids outside the enumeration refused | D | `valve.md` §1 | `IRRIGATION_ALL_ZONES`, `IRRIGATION_IDLE_ZONE`, `IRRIGATION_MAX_ZONES` | part of `LC-F.12-1` |
| `lockcontrol` is admin-only and locks operation, not a door | D | `lock.md` §1 | – (ADR) | – |

## Tests

- Integration (real `hass` + fake Miniserver): one valve per zone from the
  overlay's `zones` JSON; `valve.open_valve` / `close_valve` via
  `hass.services.async_call(..., blocking=True)` send the library-built
  commands; state unknown until `currentZone`; closing a zone that is not
  active sends nothing and raises a translated error; a `zones` entry with
  id ≥ 8 is skipped with one log line; `snapshot_platform`.
- **Non-vacuity proof:** use 1-based zone ids in `is_closed`; send `stop`
  for an inactive zone; treat `currentZone == 8` as zone "9" instead of the
  all-zones marker. Each must fail a named test.

## Documentation

ADR; `CHANGELOG.md`; `docs/integration.md` row for Irrigation (append rule:
your own rows only). `LIVE-CHECKS.md`: reference the library's
`LC-F.12-1`; do not open an integration entry for it.

## Out of scope

A `lock` entity; the admin `lock_control` service (separate, if the owner
wants it); rain/precipitation sensors (follow-up for B.11); setting zone
durations from HA (`setDuration`, follow-up as a `number`).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish, open PRs or issues, or comment on GitHub.
  Never contact the Miniserver or the owner's Home Assistant; never call
  `mcp__loxone__*` tools.
- Conventional commits (`feat(valve): …`, `docs(adr): …`); no AI attribution
  trailers (`AGENTS.md` rule 11).
  No `Signed-off-by`.

## Verification

Integration worktree (the library pin must already carry the irrigation
lane — if it does not, this package does not run):

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

## Report

README §4.8, plus: the ADR's decision for `lock`, the library-lane state
(you ran against which implemented irrigation names), and the open
zone-numbering evidence state of `LC-F.12-1`.
