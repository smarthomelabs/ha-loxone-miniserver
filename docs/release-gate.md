# Release gate (WP-B.30)

The phase-2 exit gate as an executable checklist: what is proven, by which
command, with which verdict on the pinned versions. Every row says *who
judges*: **machine** (a command in this repo), **CI** (a matrix row in
`.github/workflows/ci.yml`, owner-maintained), or **owner** (a human decision
or an external service this repo cannot run). This document never claims a
machine verdict it has not re-run; the numbers below are from the runs on
branch `wp/B.30-release-gate` at this commit.

Run everything from the worktree root with the pinned environment
(`uv sync --frozen`, never a bare `uv sync` while the J-3 dev-group drift is
open).

## 1. Gate commands

| # | Command | Judges | Proves |
|---|---|---|---|
| G1 | `uv run --frozen prek run --all-files` | machine | format, ruff, mypy strict, gitleaks, agent-file sync, protected files, fast tests |
| G2 | `uv run --frozen pytest` | machine | full suite on the pinned HA; writes `coverage.json` and compares every `.ambr` snapshot |
| G3 | `uv run --frozen python scripts/check_coverage.py` | machine | >95 % per module, 100 % for `config_flow`/`options_flow`/`subentry_flow` (and their `_core/` copies)/`compat/takeover/flow`/`diagnostics` (the `test-coverage: done` bar) |
| G4 | `uv run --frozen python scripts/build_strings.py --check --require-complete` | machine | generated `strings.json`/`translations/en.json` current **and** de/nl/cs complete against the en key set |
| G5 | `uv run --frozen python scripts/gen_entity_names.py --check` | machine | the frozen parity oracle `tests/snapshots/entity_names.json` is byte-current (it was not edited to pass: the generator's own re-render must equal it) |
| G6 | `uv run --frozen python scripts/gen_entity_contract.py --check` and `scripts/gen_supported.py --check` | machine | the attribute contract and `docs/supported-controls.md` are the generator's current output |
| G7 | floor row: `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | machine (local floor venv) | suite green on the HA floor 2026.11.0 with the pinned `aioloxone` |
| G8 | CI rows latest/beta, hassfest, `python -X dev` | CI + owner | matrix green incl. the manifest `categories` slugs, which no local tool validates (hassfest needs Docker); **owner** reads the row |
| G9 | `uv run --frozen pytest tests/meta tests/test_quality_scale.py -q` | machine | rework-doc contracts, quality-scale ownership (`test_every_done_rule_is_enforced`), changelog guard |

## 2. Parity and the attribute contract

- **Parity (machine):** `tests/parity/test_parity.py` builds a whole virtual
  house (every registered control type) and compares domain, entity_id,
  unique_id, `has_entity_name`, translated name and `disabled_by_default` of
  every entity against the frozen `tests/snapshots/entity_names.json`: 143
  records, 131 reproduced, 12 excused by the named-exception files under
  `tests/parity/declared_exceptions/` — only the exception names the WP
  allows. `tests/parity/pending/` is gone; a revived pending list is itself a
  test failure.
- **Attribute contract (machine):** `tests/parity/entity_contract.json` pins
  `device_class`, `state_class`, unit and display precision per delivered
  entity, plus the entity category and the enabled-by-default state where
  storage-layout.md §3a names them (136 rows: the 131 delivered plus the 5
  `BUILT_NEW` media-player inputs no legacy house named; not every row claims
  every field). A delivered attribute contradicting a documented or observed
  claim **rejects** the build; claims tagged `I` (inferred) warn only, never
  reject, until `LC-I.F7-2` records them on a real
  Miniserver — the warning list is empty at this commit and must stay named
  here until it can be struck. Research note 08 §2.1 names unit/state-class
  drift the statistics risk; this contract is its guard.
- **Ownership (machine):** `tests/test_quality_scale.py` fails when a `done`
  rule has neither a gated check nor `evidence` test node ids in
  `tests/quality_scale/ownership.json`.

## 3. Non-vacuity proofs (hard rule 5)

| Guard proven | Defect injected | Observed |
|---|---|---|
| contract rejects a unit change | `kWh`→`Wh` in `entity_contract.json` | `test_the_contract_matches_the_delivered_entities` fails row-by-row (`unit: contract 'kWh', delivered 'Wh'`); reverted, green |
| translation gate catches a renamed key | `absence_maximum` renamed in `strings/de/sensor.json` | G4 exits 1: `1 key(s) missing in de`; reverted, exits 0 |
| literal-raise rule | one raise changed to `translation_key=k` in `climate.py` | `test_exceptions_translated` fails; reverted, passes |
| coverage gate | the four takeover fix-flow guard tests removed from `tests/takeover/test_repairs_guards.py` | G3 exits 1: `90.26 % takeover/repairs.py (needs above 95 %)`; restored, 1992 pass and G3 green |
| each B.30 guard test | its guard broken in source (per test: entry lookup, phase/legacy/snapshot re-checks, stale-session drops, dedup, parts refusal, first-frame cap/eof/junk, mid-body truncation, 401 alert surfacing) | the test fails; per commits `0d23175` and `bd612aa` |

One guard cannot be proven non-vacuous and is said here rather than hidden:
`camera.py`'s relative-`alertImage`-without-host refusal behaves identically
without the guard (the absolute-URL check two lines below refuses the same
input) — its test pins the observable half ("no dial, no image") but cannot
see that line removed. The two `# pragma: no cover` lines this file
previously named are gone (review round 2, L1): the library substitutes both
placeholder words unconditionally, so an unfilled part leaves an empty host
that the shared scheme/hostname check already refuses, and the session
contract answers `secured_details` with an object or raises — both branches
were dead code, and `resolved_stream_url` now takes the parse's `None`
(empty reply, no information) as its only None input.

## 4. Quality-scale judgment lines (Goal 5)

What a human still has to believe after the machine is green. One line per
rule that no gated check in `tests/test_quality_scale.py` enforces — all 16
of them, not just the ones this package flipped (review round 2, finding
M6) — plus the five whose judgment is exactly what a passing check does not
prove. The evidence node ids live in `ownership.json`.

- **`action-exceptions` → done (B.28):** machine = every library failure
  reaches the caller translated, on real blocking service calls. Judgment =
  a *new* aioloxone failure class still falls to `unknown` until someone
  maps it; the mapping test cannot see a class that does not exist yet.
- **`async-dependency` → done (B.3):** machine = the typed runtime data
  holds the session, no bespoke loops. Judgment = `aioloxone` itself stays
  asyncio-native; that is the other repo's gate.
- **`devices` → done (B.5):** machine = hub and control devices carry full
  `DeviceInfo` with `via_device_id`. Judgment = model and sw strings are
  what the Miniserver answers; nothing here can prove they name the right
  product.
- **`diagnostics` → done (B.29):** machine = both snapshot shapes tested for
  redaction. Judgment = redaction only ever hides what the author thought
  of — one real diagnostics download read through before release (owner,
  with G8).
- **`discovery-update-info` → done (B.4):** machine = DHCP host updates and
  dyndns persistence. Judgment = a real DHCP advertisement only arrives on
  the owner's LAN; the tests replay it.
- **`dynamic-devices` → done (B.25):** machine = add/remove round-trip on
  the fake structure. Judgment = a real Loxone Config upload arrives as a
  websocket diff; the fake answers whole, so only the live device proves
  the timing.
- **`entity-event-setup` → done (B.5):** machine = symmetric subscribe and
  unsubscribe, subscriptions surviving an entity-id change. Judgment = none.
- **`entity-unavailable` → done (B.5):** machine = loss, return and a
  vanished control all flip availability correctly. Judgment = the close
  codes the fake sends are the ones the capture recorded (`LC-*`).
- **`entity-category`, `entity-device-class`, `entity-disabled-by-default` →
  done (B.30):** machine = the contract and parity tests reject a claimed
  drift (categories for the rows §3a names, review round 2). Judgment = the
  27 inferred-only rows warn until `LC-I.F7-2`; the dump outranks the table.
- **`entity-translations`, `exception-translations`, `icon-translations` →
  done (B.30):** machine = the AST checks pass — every raise that names an
  exception class a literal key, the two helpers that pass the key as an
  argument typed to a `Literal` whose every member a test demands from the
  catalog (round-2 addition to `test_every_command_error_key_has_text`),
  every entity a `translation_key`, icons only via `icons.json` — and G4
  proves the catalogs complete. Judgment = native-speaker review: a machine
  proves *keys*, not *wording*. Review round 2 fixed every wording defect
  the reviewer's spot-check found (M5); the full native pass over
  **German, Dutch and Czech** (owner question Q5) stays open.
- **`log-when-unavailable` → done (B.3):** machine = loss and recovery each
  log exactly once at info. Judgment = none.
- **`reauthentication-flow` → done (B.4):** machine = reauth replaces
  password and token, aborts against another Miniserver. Judgment = the real
  triggers (expired passcode, `unsecurePass`) are the owner's hardware's;
  the `LC-*` entries carry that part.
- **`repair-issues` → done (B.29), re-verified against the final issue set
  (M6):** fourteen issue kinds ship — `certificate_expired`,
  `event_slots_exhausted`, `firmware_unsupported`, `message_center_entry`,
  `weak_password`, `legacy_field_device` and the takeover eight (`takeover_blocked`,
  `takeover_conflict`, `takeover_review`, `takeover_finish`,
  `takeover_rollback`, `takeover_shims_deprecated`, `yaml_config_present`,
  `duplicate_uuid_across_miniservers`). Every one: user-fixable or
  user-notifiable only, bound with `config_entry_id=`, title and description
  translated in all four catalogs, ids free of NFC and credential material
  (`test_issue_ids_are_safe`), and cleared when the condition clears
  (`tests/repairs/`, `tests/takeover/test_repairs_guards.py`). Judgment =
  whether a condition deserves an issue at all rather than one log line is
  taste; the set has not grown since B.29 flipped the rule, and this line
  is the re-verification the card asked for.
- **`stale-devices` → done (B.25):** machine = the setup sweep and the
  over-half refusal. Judgment = a half-uploaded real structure file is the
  case the guard exists for, and the fake never sends one.
- **`strict-typing` → done (B.30):** machine = mypy strict over 185 files.
  Judgment = none.
- **`test-before-configure` → done (B.4):** machine = every user-step error
  shows and recovers. Judgment = none.
- **`test-coverage` → done (B.30):** G3 is the bar (62 modules); judgment =
  a branch covered against the fake Miniserver is not hardware evidence —
  the `LC-*` entries carry that part.
- **Manifest `categories` (I-D2):** the two slugs
  `hubs_protocols.building_automation`, `hubs_protocols.smart_home_hubs` —
  settled locally (review round 2, T2): HA 2026.11's
  `homeassistant/generated/integration_categories.json` lists
  `hubs_protocols` → `building_automation`, `smart_home_hubs`,
  `wireless_protocols`; 50 core manifests already use two subcategories of
  one category, and `control4` ships `hubs_protocols.smart_home_hubs`.
  hassfest still has the last word (G8, Docker); **recorded fallback, as in
  the card and `tests/test_bootstrap.py`: if hassfest refuses, drop to the
  single `hubs_protocols.building_automation` slug** — that decision stays
  with the owner reading G8.
- **Owner proposal for CI** (the file is owner-maintained; not changed here):
  add `python scripts/build_strings.py --check --require-complete` to the
  lint job so G4 runs on every PR.

## 5. Verdicts on this branch (recorded run)

| Gate | Verdict |
|---|---|
| G1 prek --all-files | pass (re-recorded on the round-2 tree) |
| G2 pytest | pass — 1998 passed, 4 skipped (the 4: rules whose check is `todo`-skipped by design), 472 snapshots |
| G3 coverage | pass — gate green for 62 modules; flows and diagnostics 100 % |
| G4 strings | pass — generated current, de/nl/cs complete |
| G5 entity names | pass — generator output equals the frozen file |
| G6 contract / supported | pass |
| G7 floor row 2026.11.0 | pass — same 1998 against the floor HA and pinned `aioloxone` |
| G8 CI matrix + hassfest | pending — owner reads the PR rows (categories slugs, latest/beta, `-X dev`) |
| G9 meta + quality scale | pass — 27 passed, 4 skipped |
