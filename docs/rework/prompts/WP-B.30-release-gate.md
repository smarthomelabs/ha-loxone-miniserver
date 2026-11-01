# WP-B.30: Release gate: parity, translations, coverage, quality scale

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (specs, fixtures and tests only) |
| Branch | `wp/B.30-release-gate` off `main` |
| Depends on | WP-B.6 to WP-B.29 merged (B.24 may be absent: post-1.0) |
| Runs in parallel with | C.4, C.5, C.6, C.9 (this WP owns `tests/parity/`, `strings/{de,nl,cs}/`, `quality_scale.yaml` flips listed below) |
| Size | M (≈ 2 days) |
| Owner | none (translation review by native speakers is welcome but not required; say which languages need it) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.30 -b wp/B.30-release-gate main
cd ~/github/wt/ha-loxone-miniserver-B.30
```

Read first: `AGENTS.md`, `.agents/skills/ha-quality-scale/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`docs/rework/00-rework-proposal.md` §6 (phase 2 exit criterion: "every
unique id in `entity_names.json` reproduced; snapshots green on
min/latest/beta HA"); `docs/rework/research/08-domain-switch-workplan.md`
§2.1 (statistics residual risk: unit / state class must not change for
the same entity_id), §6 test 7; `docs/rework/research/07-platinum-gap-audit.md`
§5, §7; `docs/rework/prompts/WP-B.2-quality-scale-suite.md` (rule
ownership table).

## Goal

The phase-2 exit gate, made executable:

1. **Parity complete:** `tests/parity/pending/` is gone; every one of the 110
   records in the frozen identity list is reproduced with the same domain,
   entity_id, unique_id, `has_entity_name`, original name and
   disabled-by-default state. Any record that cannot be reproduced is in an
   explicit, reasoned exception list: the per-platform files
   `tests/parity/declared_exceptions/<platform>.yaml` defined by B.5
   (expected to be empty or hold only deliberate domain changes; each
   entry names the WP and the decision record), which C.7's takeover
   "not continued" list must equal.
2. **Extended contract:** for the same fixture, `unit_of_measurement`,
   `state_class`, `device_class` and `suggested_display_precision` equal the
   values the takeover replaces, so a takeover never triggers the recorder's
   "units changed / state class removed" issues (R8 §2.1). Produce the expected
   values from the specs — each platform file's identity and attribute sections
   plus `storage-layout.md` §3 — applied to the frozen identity list, never by
   running another project's code and never from the implementation under test;
   commit them as `tests/parity/entity_contract.json`. B.12 committed an
   energy-only subset as `tests/parity/energy_contract.json`: fold it into
   the new file (values must agree; a difference is a finding) and delete it.
3. **Translations complete** in `de`, `nl` and `cs` for every key in `en`
   (`build_strings.py` gains a `--require-complete` flag used by CI from
   now on); every `de`/`cs`/`nl` string is ours — machine translation is allowed
   and reviewed, nothing is lifted from another project's translation files.
4. **Coverage:** every module > 95 %, flow and diagnostics modules 100 %;
   flip `test-coverage`.
5. **Quality scale:** flip `entity-category`, `entity-device-class`,
   `entity-disabled-by-default`, `entity-translations`,
   `exception-translations`, `icon-translations`, `strict-typing` after
   their B.2 checks pass; every rule is now `done` or `exempt` except the
   docs rules (C.9) and `dependency-transparency` (C.10). Add
   `"quality_scale": "platinum"` to the manifest only when those three
   groups are done (it is informational for custom integrations, R7 §1);
   otherwise leave it out and say so.
6. **CI matrix green** on the floor, latest and beta.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/storage-layout.md` §3 and §4 — the frozen unique ids, the new
  ids, and the oracle rule for `tests/snapshots/entity_names.json`.
- The identity and attribute sections of every platform file in
  `docs/spec/entities/` — they are the parity contract a takeover depends on.
- `docs/spec/entities/services-and-events.md` §5 for the shared state attributes.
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

B.5 `tests/parity/`, B.1 `scripts/build_strings.py`, B.2
`tests/test_quality_scale.py`, `scripts/check_coverage.py`, every
platform module.

## Deliverables

- `tests/parity/test_parity.py`: pending mechanism removed; asserts the
  directory is gone; exception list support; extended-contract assertions.
- `tests/parity/entity_contract.json` with a header field naming the spec files
  and sections each row comes from (and the script that assembled it).
- `tests/parity/exceptions.json` (likely `[]`).
- `strings/de/*.json`, `strings/nl/*.json`, `strings/cs/*.json` complete;
  `scripts/build_strings.py --require-complete`; CI uses it.
- Any small test additions needed to push a module over 95 % (no
  `# pragma: no cover` except for `TYPE_CHECKING` blocks; each pragma
  needs a comment).
- `quality_scale.yaml` flips listed in Goal 5; manifest `quality_scale`
  per the rule above.
- `docs/release-gate.md`: the gate checklist with today's results
  (parity count, contract diffs, coverage table, CI run links left blank
  for the owner).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Statistics are keyed by entity_id; a changed unit or state class raises recorder issues but loses no data | [O] core code | R8 §2.1 | extended contract | – |
| Unique ids verbatim (D16) | decision | R8 §3 | `unique_ids.py` | – |
| Intercom outputs were `switch` upstream and `button` in the stamped legacy shape; upstream ids cannot be continued | [O] | R8 §3 last paragraph | exception list only if the frozen identity list is affected (it is not: the frozen list already uses `button`) | – |

## Tests

- The parity and contract tests above; the translation completeness
  check; `check_coverage.py` strict.
- **Non-vacuity proof:** change one unit (`kWh` → `Wh`) in a meter
  description; rename one translation key in `de`; delete a test that
  carries a module over 95 %. Each must fail the gate; restore; record in
  commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: "Translations for German, Dutch and
  Czech" and the parity statement, prose voice.
- `docs/release-gate.md`.

## Out of scope

Fixing platform behaviour beyond what parity requires (report gaps as
findings against the owning WP instead), the docs site (C.9), takeover
tests (C.7), the release (C.10).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- Nothing outside this repository changes; no other checkout is touched.
- Machine translation is allowed; mark strings you are unsure of in the
  report, never leave English in a non-English file.
- Small commits (`test(parity): …`, `i18n: …`, `chore(quality-scale):
  …`), no `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run python scripts/build_strings.py --check --require-complete
uv run python scripts/check_coverage.py --report
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
L=~/github/aioloxone/src
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
# nothing outside this worktree changes: the report states that the legacy
# project was never opened (WP-R §3), and the provenance job’s citations check runs next.
```

If HA 2026.11.x stable has shipped, create a throwaway venv for it in your
scratch directory (`uv venv` + phcc for that version) and run the suite
there too; report the version.

## Report

README §4.8, plus: parity numbers (110 reproduced / exceptions), every
contract difference found and which WP owns the fix, coverage table,
translation notes per language, quality-scale status of all 54 rules.
