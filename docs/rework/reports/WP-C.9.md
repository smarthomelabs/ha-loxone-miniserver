# WP-C.9 — Docs site, migration guide, compatibility matrix

Branch `wp/C.9-docs-site-migration-guide`, cut from `main` at `95d1e94`.
Prerequisites checked on `main` before starting: WP-B.26 (`scripts/gen_supported.py`,
`docs/supported-controls.md`, report `WP-B.26.md`) and WP-C.3 (takeover adoption,
report `WP-C.3.md`) are both merged. Step 0 (`scripts/check-aioloxone-ref.sh`)
passed: the imported `aioloxone` is `a6c021f2a6afff9303f864f77782b7f6ca0bf959`
= library `main`.

## 1. What changed (one line per file) and the commits

| File | Change |
|---|---|
| `mkdocs.yml` | New: MkDocs Material site (D12), nav of the seven user pages, `exclude_docs` keeps the repository-internal docs out of the build, no external analytics, edit links to the repo. |
| `docs/index.md` | New: tagline "Loxone Miniserver for Home Assistant", positioning (from research 06 §7, with this project's real name), what-it-does, start-here table, the proposal §8 trademark paragraph verbatim. |
| `docs/integration.md` | Completed: every `TODO (WP-C.9)`/`TODO (WP-B.3)` section written — use cases, supported/unsupported devices with the matrix link, takeover entry point, every option key with defaults and which entries see it, lock/valve truthfulness, triggers/conditions reference, UI-first examples, data-update model, known limitations, 4003/4006 close-code rows + debug-logging row, removal section. `device` field and the secured action's field list added so the docs equal `services.yaml`. |
| `docs/migration.md` | New: R8 §7.3 items 1–9, verbatim repair/step titles from `translations/en.json`, scanner-complete update table, options carried/dropped, areas, `legacy_compat` with its K-49 end, finish, rollback, troubleshooting incl. "do not click *Remove previous configurations*" (R8 §7.2 R2), NOTICE credits, trademark. |
| `docs/img/README.md` + 8 `migration-*.png` | Screenshot list for the owner (post-2026.11.1, research 06 §6.6); the PNGs are 1×1 placeholders so `--strict` passes today. |
| `docs/compat.yaml` | New data file: HA columns, four generation rows, statuses; owner fills cells from LIVE-CHECKS.md results. |
| `scripts/gen_compat.py` | New generator: refuses to render a `verified` cell that cites a live-check id not present in `LIVE-CHECKS.md` or without a date; `--check` gates the committed page. |
| `docs/compatibility.md` | Generated: status legend, matrix (Gen 1 / 17.2.8.28 **verified** citing `F#1`/`F#2`/`F#3`/`F#27` + the 2026-09-10 baseline sweep; Gen 2 / Go / Compact **untested**), firmware-10.2 prerequisite note. |
| `docs/contributing.md` | New: setup (`uv sync --frozen`, sibling `aioloxone`), prek/pytest/coverage gates, real-`hass` + fake-Miniserver test rules, non-vacuity, live-check process (agents draft, owner runs), DCO, AI-policy pointer. |
| `docs/protocol.md` | New: thin-wrapper rule, where the promises live (library `docs/contract.md`, `docs/spec/`), one-paragraph protocol summary, evidence tags. |
| `docs/decisions/C.9-docs-host.md` | New ADR: D12 as applied, site page boundary, publishing status, why the docs deps are not in `pyproject.toml` yet. |
| `tests/test_docs.py` | New: the four drift checks + the guarded `mkdocs build --strict` (skip with reason when mkdocs is absent). |
| `custom_components/loxone_miniserver/quality_scale.yaml` | Thirteen `docs-*` rules flipped `todo → done` (B.30's card explicitly leaves the docs rules to C.9); `docs-conditions`/`docs-triggers` stay exempt. This activates the previously-skipped headings/order/TODO check. |
| `custom_components/loxone_miniserver/manifest.json` | `documentation` → `https://smarthomelabs.github.io/ha-loxone-miniserver/` (D12 + D3). |
| `CHANGELOG.md` | One Added line for WP-C.9 under `## Unreleased`. |
| `README.md` | One additive block: docs-site URL + direct link to `docs/integration.md`. |
| `.gitignore` | `site/` (mkdocs output). |

Commits (`git log --oneline main..HEAD`):

```
80fa134 docs(readme): link the documentation site and its source
14686d2 docs(changelog): the docs site under Unreleased
9fff1ff test(docs): keep the docs in step with services, options, compat and scanner
a9b71c4 docs(manifest): point documentation at the docs site (D12)
a88b598 docs(decisions): ADR for the docs host (D12)
73f41ca docs: contributing and protocol pages
abf6500 docs(migration): the guide a legacy user follows
bd1dc03 docs(compat): generated compatibility matrix
5569654 docs(integration): complete the user documentation page
a350fc7 docs: MkDocs Material site for the user docs (D12)
```

## 2. Verification — commands run, exact last lines

Layout as required (own worktree `~/github/wt/C.9`, sibling detached library
worktree). Every `uv` command carried `--frozen`.

| Command | Result (last line) |
|---|---|
| `scripts/check-aioloxone-ref.sh` (step 0) | `OK: aioloxone resolves to .../wt/C.9/aioloxone at a6c021f2a6afff9303f864f77782b7f6ca0bf959 == .../aioloxone@main` |
| `uv sync --frozen --group docs` | **blocked (see §7):** `error: Group \`docs\` is not defined in the project's \`dependency-groups\` table` — `pyproject.toml` and `uv.lock` are owner-only paths; the group cannot land without a lock refresh the agent may not perform. |
| `uvx --with mkdocs-material mkdocs build --strict` (substitute for the card's `uv run --frozen mkdocs build --strict`) | `INFO - Documentation built in 0.24 seconds`, exit 0, no warnings. |
| `uv run --frozen pytest -q` | `1996 passed, 9 skipped, 7 warnings in 336.62s (0:05:36)` (472 snapshots passed; coverage.json written). |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `182 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 183 source files` |
| `uv run --frozen python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` (100 % files `options_flow.py`, `subentry_flow.py`, `takeover/flow.py`, `diagnostics.py` enforced) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen prek run --all-files` | every hook `Passed` (ruff, format, mypy --strict, gitleaks, protected files, aioloxone ref, guard parity, agent files, fast pytest). |
| floor row: `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | ref line `OK: ... a6c021f ... == main`; `1996 passed, 9 skipped, 8 warnings in 319.91s (0:05:19)` (472 snapshots). Home Assistant **2026.11.0** (the version pinned by `uv.lock` via `pytest-homeassistant==2026.11.0`). |

The 9 skips: `tests/test_docs.py::test_mkdocs_build_strict` (mkdocs not in the
frozen venv, reason stated by the skip; the docs CI job builds the site), plus
eight pre-existing quality-scale skips owned by other packages
(`entity-category` etc. — unchanged by this WP; this WP *un-skipped*
`test_docs_sections` by flipping the docs rules).

## 3. Non-vacuity evidence (`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`)

1. **Service field.** Defect: `code` no longer named in the
   `loxone_miniserver.send_secured_command` part of `docs/integration.md`.
   `prove_nonvacuous.sh defect_service_field.patch
   tests/test_docs.py::test_every_service_field_is_documented` →
   `Non-vacuous: ... fails with defect_service_field.patch applied (1 failed),
   passes without it (1 passed)`. Failure line:
   ``field `code` of loxone_miniserver.send_secured_command is not documented``.
2. **Option.** Defect: the `fan_override_duration` row deleted from the options
   section. `prove_nonvacuous.sh defect_option.patch
   tests/test_docs.py::test_every_option_key_is_documented` →
   `Non-vacuous: ... fails with defect_option.patch applied (1 failed), passes
   without it (1 passed)`.
3. **Scanner pattern.** Defect: both `loxone_nfc_auth` mentions removed from
   `docs/migration.md` (the event type is in the scanner's imported
   `LEGACY_EVENT_TYPES`). `prove_nonvacuous.sh defect_pattern.patch
   tests/test_docs.py::test_migration_guide_names_every_scanned_event_type` →
   `Non-vacuous: ... fails with defect_pattern.patch applied (1 failed), passes
   without it (1 passed)`.
4. **Compat citation guard (by hand, generator exit code).** Defect: `F#999`
   added to the verified cell's `live_checks` → `docs/compat.yaml is not
   usable: verified cell 'Miniserver Gen 1' x '2026.11' cites unknown ids
   ['F#999']`, exit 2; restored → `docs/compatibility.md is current`.

`tests/test_docs.py::test_documented_option_keys_equal_the_spec_list` fails
under defects 2 and 3-like docs drift as well (it re-checks the whole set, not
one key); the three card-named proofs above are the recorded ones.

## 4. Evidence tags, live checks, softened statements

- **No new `LC-C.9-*` entries were needed**: no statement in the docs rests on
  a fresh inference. Claims are [D] (Loxone docs / library contract / firmware
  floor 10.2), [O] (`F#1`, `F#2`, `F#3`, `F#27`, the 2026-09-10 Gen 1 baseline
  sweep, `LC-R.5a-3/-5/-6`, `LC-I.G11-1`, `LC-I.G11-2`, library `LC-A.11-7`,
  `LC-B.22-1/-3`, `LC-B.23-1`), or code/interface facts (flows, option keys,
  event types, close-code policy, timings 30 s keepalive / 90 s read timeout /
  1 s→300 s backoff taken from the library's `transport/tuning.py` and
  `transport/policy.py`).
- **Softened or bounded statements** (the card asks for the list):
  1. The compatibility matrix explains that **verified = live checks observed
     this Miniserver's behaviour** on the cited dates — *not* an end-to-end
     install run; the page says the beta (WP-C.10) does that. The owner's
     Gen 1 / 17.2.8.28 cell is therefore verified-with-note, not "tested with
     this integration on your HA".
  2. Gen 2 / Compact "HTTPS offered" and the Go row restate the config flow's
     own field wording; Go's HTTPS is left blank (no witness on main) —
     owner question below.
  3. Everything not evidenced is written as *untested* / "not yet verified on
     hardware"; known limitations cite the open checks by their real titles'
     ids.
  4. Migration "what stays" explicitly excepts entities whose Home Assistant
     domain changed (they lose the entity id and their history continues only
     under the new record), as the merged C.3 behaviour and the review issue's
     own text state.

## 5. `docs-*` rule → section map

| Rule | Section in `docs/integration.md` |
|---|---|
| `docs-high-level-description` | intro (loxone.com link) |
| `docs-use-cases` | intro "Use cases" |
| `docs-supported-devices` | Supported devices / Unsupported devices |
| `docs-installation-instructions` | Prerequisites / Configuration |
| `docs-installation-parameters` | Configuration (field table + DHCP/reauth/reconfigure) |
| `docs-configuration-parameters` | Configuration options (all keys, defaults, which entries) |
| `docs-supported-functions` | Supported functionality + link to generated `supported-controls.md` |
| `docs-triggers` | **exempt** (no triggers.yaml; event entities) — exemption pre-existing, section documents it |
| `docs-conditions` | **exempt** (no conditions.yaml) — as above |
| `docs-actions` | Triggers, conditions and actions → Actions (five, all fields) |
| `docs-examples` | Examples (4, UI-first, YAML collapsible) |
| `docs-data-update` | Data updates |
| `docs-known-limitations` | Known limitations |
| `docs-troubleshooting` | Troubleshooting (symptom → cause → resolution) |
| `docs-removal-instructions` | Removing the integration |

## 6. D12 as used, assumed decisions, placeholders

- **D12 (answered): MkDocs Material on GitHub Pages of the organisation.**
  Site URL `https://smarthomelabs.github.io/ha-loxone-miniserver/` (D3 =
  `smarthomelabs`, so no `<org>` placeholder was needed). Built **locally
  only** in this run — nothing was deployed, pushed or published.
- HA floor/HA-version statements use **2026.11.0** from `uv.lock` (decision D2).
- Spec-to-code realisations assumed and documented: `areas` (§1) =
  `create_areas` (flow key); `climate_override_duration` is **fixed at 3600 s**
  (owner decision O6, `docs/decisions/B.9-irc-override-until.md`), documented
  as fixed rather than offered.
- Placeholders: 8 screenshot PNGs (1×1, listed in `docs/img/README.md`); the
  Pages URL until the owner's deploy exists; value-picker example entity ids
  are illustrative example names, not claims.

## 7. Blocked deliverables and the exact owner patches

Two deliverables touch **owner-only paths** (`scripts/guard/protected-paths.txt`)
and were therefore not edited; the agent-side parts are done and the ADR
records the situation. Nothing here was attempted with `--no-verify` or
`ALLOW_PROTECTED_EDIT`.

### 7.1 `pyproject.toml` docs group + lock refresh

Blocked: `pyproject.toml` and `uv.lock` are owner-only, and a dependency group
absent from the lock breaks every `uv sync --frozen` call (finding J-3) — so
the card's `uv sync --frozen --group docs` cannot be made green by an agent.
Owner patch (apply together with the gated lock refresh):

```toml
# pyproject.toml, [dependency-groups]
docs = [
    "mkdocs-material>=9.5",
]
```

then `uv lock` (owner) — after which `uv sync --frozen --group docs`,
`uv run --frozen mkdocs build --strict` and the in-suite
`tests/test_docs.py::test_mkdocs_build_strict` (currently skip-with-reason)
all go live unchanged.

### 7.2 `.github/workflows/` — docs CI job and Pages deploy

Blocked: `.github/workflows/` is owner-only. Proposed `docs` job for
`ci.yaml` (needs neither the library checkout nor the frozen lock):

```yaml
  # docs: the user documentation site must build clean (WP-C.9, D12).
  docs:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: ha-loxone-miniserver
    steps:
      - uses: actions/checkout@v7
        with:
          path: ha-loxone-miniserver
      - uses: astral-sh/setup-uv@v7
        with:
          python-version: "3.12"   # the site is plain Python, not the integration floor
      - name: mkdocs build --strict
        run: uvx --with mkdocs-material mkdocs build --strict
```

(and switch the run line to `uv sync --group docs` +
`uv run --no-sync mkdocs build --strict` once §7.1 lands).

Proposed `.github/workflows/pages.yml` (deploy on released GitHub releases
only; **no deploy from branches**):

```yaml
name: Pages
on:
  release:
    types: [published]
  workflow_dispatch:
permissions:
  contents: read
  pages: write
  id-token: write
concurrency:
  group: pages
  cancel-in-progress: false
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
      - run: uvx --with mkdocs-material mkdocs build --strict
      - uses: actions/upload-pages-artifact@v4
        with:
          path: site
  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@v4
```

## 8. Screenshot list for the owner

Eight shots, on a test install **after HA 2026.11.1** (Settings → Marketplace,
research 06 §6.6), redacted per `docs/img/README.md` (no credentials, serial,
cloud URL, house name, IP, MAC): old entry in Devices & Services; Marketplace
search; takeover menu step; takeover confirm; review repair; Legacy
compatibility options step; finish repair; rollback repair.

## 9. Out-of-scope findings (no diff)

1. **README banner is stale** ("today it loads and parks every config entry in
   retry until the real setup (WP-B.3) lands") — B.1-era wording, wrong since
   B.3; C.10's announcement prep is the natural place to rewrite it.
2. `docs/supported-controls.md` (generated, B.26 owns it) says the selective
   import page is "*Controls to import*"; the options step's actual title is
   "**Selective import**" (`translations/en.json`). One word for B.26's
   generator wording.
3. The prek pre-commit run stashes unstaged changes; a killed run once dropped
   tracked working changes (recovered from `~/.cache/prek/patches`, nothing
   lost). Worth a sentence in `docs/development.md` for future agents.
4. `docs/spec/entities/storage-layout.md` §1 names the areas option `areas`;
   the flow key is `create_areas`. The docs and tests follow the code; the
   spec may want the realisation noted (K-43 says B.4 owns the spelling).

## 10. Owner questions

1. **Miniserver Go and HTTPS**: `translations/en.json` names HTTPS as offered
   by "the Miniserver Gen 2 and Compact" only. Is that complete for Go (no
   HTTPS at all), or unverified? `docs/compat.yaml` leaves Go's `https` blank
   until answered.
2. May the Pages deploy fire on `release: published` (as proposed), or does
   the owner want it on tag-push instead (release.yml already gates on `v*`)?

## 11. Notes for dependent packages

- **C.10 (beta/1.0)**: apply §7.1 + §7.2 before announcing; the announcement
  can then link `https://smarthomelabs.github.io/ha-loxone-miniserver/`
  (and `manifest.documentation` already does). `docs/migration.md` §2 tells
  beta users to add the custom repository; that sentence stays correct until
  `hacs/default` admission. The compat matrix's Gen 1 note says the beta does
  the first end-to-end run — C.10 should fill or correct it (edit
  `docs/compat.yaml`, regenerate).
- **C.7 (takeover e2e suite)**: the migration guide quotes repair titles and
  flow text verbatim from `translations/en.json`; if C.7 changes that user
  text, `docs/migration.md` and `docs/integration.md` need the matching edit —
  `tests/test_docs.py` guards the option/service/scanner surface, not repair
  titles.
- **B.30 (release gate)**: docs rules are `done` here (flipped in this branch,
  per B.30's "except the docs rules (C.9)"); the CHANGELOG entry is appended at
  the end of `### Added`, chosen to rebase cleanly under concurrent entries.
- **Any WP adding an option key, a service field, or a scanner pattern**:
  `tests/test_docs.py` will fail until the docs match — that is the point;
  update the docs page in the same PR (docs-* quality-scale rules are done now
  and stay done).
