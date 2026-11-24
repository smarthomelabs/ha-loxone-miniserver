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
| G3 | `uv run --frozen python scripts/check_coverage.py` | machine | >95 % per module, 100 % for `config_flow`/`options_flow`/`subentry_flow`/`takeover/flow`/`diagnostics` (the `test-coverage: done` bar) |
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
  `device_class`, `state_class`, unit, icon and category per delivered entity
  (136 rows: the 131 delivered plus the 5 `BUILT_NEW` media-player inputs no
  legacy house named). A delivered attribute contradicting a row **rejects**
  the build; rows whose value was inferred carry `"source": "inferred"` and
  warn only, never reject, until `LC-I.F7-2` records them on a real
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

What a human still has to believe after the machine is green:

- **`test-coverage` → done:** G3 is the bar (62 modules); judgment = a branch
  covered against the fake Miniserver is not hardware evidence — the `LC-*`
  entries carry that part.
- **`entity-category`, `entity-device-class`, `entity-disabled-by-default` →
  done:** enforced by the contract and parity tests (evidence node ids in
  `ownership.json`); judgment = the `"source": "inferred"` rows stay warnings
  until `LC-I.F7-2`.
- **`entity-translations`, `exception-translations`, `icon-translations` →
  done:** the AST checks pass (every raise a literal key, every entity a
  `translation_key`, icons only via `icons.json`) and G4 proves the catalogs
  complete. Judgment = native-speaker review: a machine proves *keys*, not
  *wording*. Languages needing review: **German, Dutch, Czech**.
- **`strict-typing` → done:** mypy strict over 185 files is the machine;
  judgment = none.
- **Manifest `categories` (I-D2):** the two slugs
  `hubs_protocols.building_automation`, `hubs_protocols.smart_home_hubs`.
  Nothing local validates slug existence (hassfest needs Docker — G8);
  **recorded fallback: if CI's hassfest rejects a slug, drop to the single
  `hubs_protocols` slug** — that decision stays with the owner reading G8.
- **Owner proposal for CI** (the file is owner-maintained; not changed here):
  add `python scripts/build_strings.py --check --require-complete` to the
  lint job so G4 runs on every PR.

## 5. Verdicts on this branch (recorded run)

| Gate | Verdict |
|---|---|
| G1 prek --all-files | pass |
| G2 pytest | pass — 1992 passed, 4 skipped (the 4: rules whose check is `todo`-skipped by design), 472 snapshots |
| G3 coverage | pass — gate green for 62 modules; flows and diagnostics 100 % |
| G4 strings | pass — generated current, de/nl/cs complete |
| G5 entity names | pass — generator output equals the frozen file |
| G6 contract / supported | pass |
| G7 floor row 2026.11.0 | pass — same 1992 against the floor HA and pinned `aioloxone` |
| G8 CI matrix + hassfest | pending — owner reads the PR rows (categories slugs, latest/beta, `-X dev`) |
| G9 meta + quality scale | pass — 27 passed, 4 skipped |
