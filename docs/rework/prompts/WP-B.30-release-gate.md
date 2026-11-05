# WP-B.30: Release gate: parity, translations, coverage, quality scale

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (specs, fixtures and tests only) |
| Branch | `wp/B.30-release-gate` off `main` |
| Depends on | WP-B.6 to WP-B.29 merged (B.24 may be absent: post-1.0) |
| Runs in parallel with | none — wave 11a runs alone (this WP owns `tests/parity/`, `strings/{de,nl,cs}/`, `quality_scale.yaml` flips listed below); C.7 and C.9 run in 11b **after** this WP merged |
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

1. **Parity complete:** `tests/parity/pending/` is gone; every record in
   the frozen identity list is reproduced with the same domain,
   entity_id, unique_id, `has_entity_name`, original name and
   disabled-by-default state. Any record that cannot be reproduced is in an
   explicit, reasoned exception list: the per-platform files
   `tests/parity/declared_exceptions/<platform>.yaml` defined by B.5 —
   the **named** entries only: `binary_sensor.info_only_inference`,
   `sensor.reset_counter_state_class`, `sensor.storage_level_model`
   (each entry names the WP and the decision record); anything else is a
   finding, not an exception. This set is what C.7's takeover "not
   continued" list must equal (C.7 additionally lists the intercom
   `switch` records, the TextInput sensor duplicate and the never-pushed
   energy registers as **not continued** — those are removals, not
   exceptions).
2. **Extended contract:** for the same fixture, `unit_of_measurement`,
   `state_class`, `device_class` and `suggested_display_precision` equal the
   values the takeover replaces, so a takeover never triggers the recorder's
   "units changed / state class removed" issues. The expected values come
   from **`storage-layout.md` §3a** (the legacy entity contract) — *not*
   from the platform specs (that would copy the oracle from the code's own
   rulebook) — applied to the frozen identity list, and commit them as
   `tests/parity/entity_contract.json`. **Until the `LC-I.F7-2` dump
   lands, no untagged [I] row rejects** (§3a's governing rule): [I] rows
   are defaults the dump corrects, so the contract test warns on them and
   fails only on tagged rows; when the dump lands, regenerate the file
   from it and flip [I] rows to rejecting. B.12 committed an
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
   their B.2 checks pass — **and for every rule without an automated B.2
   check, record an explicit judgment line in `docs/release-gate.md`**
   (rule, who judged, one-line reason); `repair-issues` is **re-verified
   against the final issue set** (B.26's unsupported listing is
   diagnostics-only, B.25's stale skip is a log, B.29 raises no
   `command_unconfirmed`, and every issue carries
   `config_entry_id=` — the `tests/test_quality_scale.py` agreement and
   the §4 key list must match). Every rule ends `done` or `exempt` except
   the docs rules (C.9) and `dependency-transparency` (C.10).
   **Do not add `"quality_scale": "platinum"` to the manifest — that step
   belongs to C.10**, after the full B.2 suite passes at release time.
   **Do add `"categories"` to `manifest.json` here** — this is the package the
   spec names for it (`docs/spec/entities/README.md`, owner decision **I-D2**):
   `hubs_protocols.building_automation` first, `hubs_protocols.smart_home_hubs`
   second, or the single `hubs_protocols.building_automation` if hassfest or the
   Marketplace catalog refuses two subcategories of one category (core lists
   "one to three categories"; for a custom integration the key is optional and
   "Hassfest only warns about a category it doesn't know", so a rejected value
   cannot fail the build but is worthless in the catalog) [D — HA
   contributors.home-assistant.io/blog/2026/10/20/integration-categories/].
   Record which form ran, run the hassfest step of the Verification block, and
   if the owner answered I-D2 differently, use that answer and write the choice
   back into the spec's I-D2 row.
6. **CI matrix green** on the floor, latest and beta — and run the suite
   in the **local venvs** named in README §4.6 (floor/latest/beta, plus a
   throwaway venv for 2026.11.x stable if it has shipped); CI links alone
   are not the gate.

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
- `tests/parity/entity_contract.json` with a header field naming the spec
   files and sections each row comes from (§3a rows, LC-I.F7-2 state at
   generation time) and the script that assembled it.
- Exception entries live only in the named `tests/parity/declared_exceptions/<platform>.yaml`
   files (Goal 1) — there is no separate `exceptions.json`.
- `strings/de/*.json`, `strings/nl/*.json`, `strings/cs/*.json` complete;
  `scripts/build_strings.py --require-complete`; CI uses it.
- Any small test additions needed to push a module over 95 % (no
  `# pragma: no cover` except for `TYPE_CHECKING` blocks; each pragma
  needs a comment).
- `quality_scale.yaml` flips listed in Goal 5 (no manifest `quality_scale`
  key — that is C.10's; the manifest **`categories`** key **is** yours, Goal 5).
- `docs/release-gate.md`: the gate checklist with today's results
  (parity count, contract diffs, coverage table, CI run links left blank
  for the owner).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Statistics are keyed by entity_id; the unit / device class / state class of a moved entity stay at the legacy value (sticky columns) | D rule + [I] rows | `storage-layout.md` §3a | extended contract | `LC-I.F7-2` (the dump corrects the [I] rows) |
| Unique ids verbatim (D16) | decision | `storage-layout.md` §3 | `unique_ids.py` | – |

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
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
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
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check --require-complete
uv run --frozen python scripts/check_coverage.py --report
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
# nothing outside this worktree changes: the report states that the legacy
# project was never opened (WP-R §3), and the provenance job’s citations check runs next.
```

If HA 2026.11.x stable has shipped, create a throwaway venv for it in your
scratch directory (`uv venv` + phcc for that version) and run the suite
there too; report the version.

## Report

README §4.8, plus: parity numbers (reproduced count against the frozen
identity list / exceptions), every
contract difference found and which WP owns the fix, the [I]-row warning
list and the `LC-I.F7-2` state, coverage table,
translation notes per language, quality-scale status of every rule
(including the judgment lines for rules without a B.2 check).
