# WP-P.19 — repository layout for core

Branch `wp/P.19-repo-layout` from `main` `854245c`. Library `../aioloxone` at `v0.1.0`
(`e4ecd1f`), read only. Scope: core plan row P.19 and §1.1–1.3
(`~/github/wt/P.0/reports/core-plan.md`). Move code, change no behaviour.

## Result in one paragraph

The source now lives in two trees and the shipped tree is generated from them.
`git diff 854245c HEAD -- custom_components` is **empty**: every byte HACS installs
is the same as on `main`, and the release zip built before and after has the same
sha256. Ten imports from the core-bound tree into the takeover package are recorded
as an allow-list in a meta test that P.20 empties. Two owner patches (CI/prek/release
gate, AGENTS.md map) are proposed, not applied.

## 1. Layout

| Path | Content | Hand-edited |
|---|---|---|
| `integration/loxone_miniserver/` | core-bound: 54 modules and data files — every module of today's integration except `takeover/`, plus `strings.json`, `icons.json`, `services.yaml`, `quality_scale.yaml` and a core manifest | yes |
| `custom/overlay/` | custom-only: `takeover/` (10 modules incl. `shims.py` = `loxone.*` shim and `legacy.py` = legacy attributes), `translations/{en,de,nl,cs}.json`, `brand/` (4 PNG), `manifest.json` with only `documentation` (GitHub), `issue_tracker`, `version` | yes |
| `custom_components/loxone_miniserver/` | generated = core tree + overlay; committed (HACS) | never |

`scripts/build_custom.py` (stdlib only):

- a file in one tree only is copied byte for byte;
- `custom/overlay/manifest.json` is a key patch over the core manifest (`null` deletes a key), written in hassfest order (`domain`, `name`, rest sorted) — this reproduces today's manifest exactly;
- an overlay `.py` that collides with a core `.py` replaces it and the core module is written to `_core/<path>` with one extra leading dot on each relative `from` import (located by AST, so docstrings are untouched); `_core/__init__.py` is the core `__init__.py` when that one collides, else a one-line docstring stub;
- any other collision, or a `_core/` in either source, stops the build (exit 2);
- `--check` exits 1 and names each `missing`, `stale` and `not from any source` file; a build deletes files no source produces.

No file collides today (the replacement files are P.20's), so no `_core/` exists yet;
the mechanism is covered by unit tests on throw-away trees.

Core manifest differences (only in `integration/`, invisible in the shipped tree):
no `version`, no `issue_tracker`, `documentation` =
`https://www.home-assistant.io/integrations/loxone_miniserver`. Everything else
(`requirements`, `dhcp`, `loggers`, `categories`, …) has one home: the core manifest.

`scripts/build_strings.py` now writes `strings.json` and `icons.json` into the core
tree and the four translations into the overlay, and after a build that changed a
file runs `build_custom.py` so `custom_components/` follows.

Kept in the core tree although the plan leaves them open: `selective.py`,
`subentry_flow.py`, `value_links.py` (O-5/O-6 undecided) and the `legacy_compat`
option key in `const.py`/`options_flow.py` (P.20 moves the compat step).

## 2. Coupling points (core-bound → custom-only)

### 2.1 Imports — the allow-list in `tests/test_core_boundary.py`

The test finds every level-1 `from .X import` / `from . import X` (also inside
functions and `TYPE_CHECKING`) whose first segment is an overlay module (`takeover`,
plus `compat` reserved for P.20) and requires the set to equal the allow-list
exactly: a new coupling fails, and so does a line that no longer couples.

| # | Core file:line | Import | What it is for | P.20 target |
|---|---|---|---|---|
| 1 | `__init__.py:27` | `from . import …, takeover, …` | `takeover.async_adopt_if_needed` before the hub device, `async_finish_after_platforms` after | overlay `__init__.py` |
| 2 | `__init__.py:44` | `from .takeover import issues` | takeover issue refresh | overlay `__init__.py` |
| 3 | `__init__.py:45` | `from .takeover import scanner` | automation scanner | overlay `__init__.py` |
| 4 | `__init__.py:46` | `from .takeover.shims import async_note_legacy_entry, async_setup_legacy_event_bridge, async_setup_legacy_shims` | `loxone.*` services and `loxone_event` bridge | overlay `__init__.py` |
| 5 | `config_flow.py:94` | `from .takeover.flow import TakeoverFlowMixin` | takeover steps in the user flow | overlay `config_flow.py` |
| 6 | `entity.py:229` | `from .takeover.legacy import legacy_compat_enabled` (function-local) | five static attributes for `legacy_compat` entries (D-4) | overlay `entity.py` |
| 7 | `options_flow.py:62` | `from .takeover import TAKEOVER_DATA_KEY` | shows the `compat` options step only for taken-over entries | overlay `options_flow.py` |
| 8 | `repairs.py:147` | `from .takeover import repairs` (function-local, side effect) | registers the takeover repair flows' issue prefix | overlay registers its own prefix |
| 9 | `runtime.py:52` | `from .takeover.shims import LegacyEventBridge` (`TYPE_CHECKING`) | type of `LoxoneRuntime.legacy_bridge` | field moves to the overlay or becomes `object` |
| 10 | `scene.py:76` | `from .takeover import adopt` | first mood-list judgement, late "not continued" report | overlay `scene.py` |
| 11 | `scene.py:77` | `from .takeover.adopt import NOT_CONTINUED_NO_PLAN_ROW` | same | overlay `scene.py` |
| 12 | `stale.py:47` | `from .takeover import GATE_CLOSED_PHASES, TAKEOVER_DATA_KEY, TAKEOVER_KEY_PHASE` | takeover review gate (`takeover_review_open`) | overlay `stale.py` |

Rows 1–3 share the allow-list key `("__init__.py", "takeover")` and rows 10–11 are two
keys of `scene.py`; the test's set has 10 entries for these 12 import statements.

### 2.2 Coupling without an import (not caught by the test; for P.20)

- `platform_setup.py:57,274` — `from .stale import takeover_review_open`; holds the platforms back while the takeover review is open (plan §1.3 lists `platform_setup.py` as a replacement file).
- `scene.py:377,487` — `stale.takeover_review_open(...)` gates the mood judgement.
- `stale.py:66,117-161` — `TAKEOVER_REVIEW_ISSUE` and the gate itself.
- `runtime.py:96,119` — `legacy_bridge` field of `LoxoneRuntime`.
- `const.py:118` — `CONF_LEGACY_COMPAT = "legacy_compat"`; `options_flow.py:286-293` — the `compat` step.
- `strings.json` (core tree) — 93 key paths that belong to the takeover/compat: 19 `config.step` takeover steps, 3 `config.abort`, 5 `options.step`, 35 `issues.takeover_*`/`legacy_field_device`, 4 `exceptions.takeover_*`/`legacy_*`, 27 flat `common.takeover_review_*` report texts. Splitting `strings.json` is P.20 (plan row P.20: "strings split").
- Overlay → core uses absolute imports in two places (`takeover/issues.py:54`, `takeover/repairs.py:54`: `from custom_components.loxone_miniserver.stale import takeover_review_open`). Allowed (the overlay is custom-only), but P.20 should make them relative when the gate moves into the overlay `stale.py`.

## 3. Tests touched

| File | Change | Why |
|---|---|---|
| `tests/test_build_strings.py` | 3 path literals (`custom_components/…/strings.json` → `integration/…`, `…/translations/en.json` → `custom/overlay/translations/en.json`); one new test `test_build_regenerates_the_custom_tree` | the builder's targets moved; the new test pins the build → custom-build chain |
| `tests/test_custom_build.py` | new, 8 tests | committed tree in sync; drift kinds; manifest merge; `_core/` copy with deeper imports; colliding `__init__.py`; refused collision; reserved `_core/`; `--check` exit codes |
| `tests/test_core_boundary.py` | new, 4 tests | allow-list; relative self-imports only; no custom-only files in the core tree; detector sees every import form |

No other test file changed. Every other test (takeover suite, snapshots, parity,
quality scale, docs, release zip) still reads `custom_components/loxone_miniserver`,
which is unchanged byte for byte. No snapshot was updated.

### Non-vacuity

```
Non-vacuous: tests/test_custom_build.py::test_committed_custom_build_is_current fails with defect-sync.patch applied (1 failed, 5 warnings in 0.17s), passes without it (1 passed, 5 warnings in 0.09s).
Non-vacuous: tests/test_core_boundary.py::test_core_tree_imports_no_overlay_module_outside_the_allow_list fails with defect-boundary.patch applied (1 failed, 5 warnings in 0.26s), passes without it (1 passed, 5 warnings in 0.18s).
Non-vacuous: tests/test_core_boundary.py::test_core_tree_imports_no_overlay_module_outside_the_allow_list fails with defect-stale-allow.patch applied (1 failed, 5 warnings in 0.26s), passes without it (1 passed, 5 warnings in 0.19s).
```

Defects: `defect-sync` appends a line to `custom_components/loxone_miniserver/const.py`
(a hand edit of the generated tree); `defect-boundary` adds `from .takeover import store`
to `integration/loxone_miniserver/const.py` (new coupling); `defect-stale-allow`
replaces the `TYPE_CHECKING` import in `runtime.py` (an allow-list line that no
longer couples). The builder's other rules are proved by
`test_check_reports_a_hand_edit_an_extra_and_a_missing_file` and
`test_detector_sees_every_import_form`, which build the defective trees themselves.

## 4. What keeps working against the generated tree, and what needs the owner

Unchanged, because they read `custom_components/loxone_miniserver/`: pytest and its
`--cov=custom_components/loxone_miniserver` (pyproject), `check_coverage.py`, mypy
(`files = ["custom_components", …]`), `gen_entity_names.py`, `gen_supported.py`,
`gen_compat.py`, `build_release_zip.py`, `takeover_dry_run.py`, CI's test/translations/
hassfest/HACS/version jobs, `release.yml`, `core-checks.yml`, `hacs.json`. ruff
lints all three trees (no config change needed; `ruff check` and `format --check`
are green). No `pyproject.toml` change is needed.

Owner patches (`docs/provenance/proposed-patches/`, base `ba076a4`, both checked with
`git apply --check` in a scratch clone; the patched YAML parses and the new hook
command passes there):

| Patch | sha256 | Files | What |
|---|---|---|---|
| `P.19-custom-build-gate.patch` | `7bbcdf6ce2a067e23ca350db285161c27f9f3d165771051031af49413d7fbb69` | `.github/workflows/ci.yaml`, `.github/workflows/release.yml`, `.pre-commit-config.yaml` | `build_custom.py --check` as a CI lint step, before the release zip is built, and as a prek hook on `integration/`, `custom/`, `custom_components/` |
| `P.19-agents-md-layout.patch` | `132e2c722c670bd6beb5d1a902e381d986cf5d17c114401789cf522a77b279f8` | `AGENTS.md`, `.github/copilot-instructions.md` (regenerated with `sync-agent-files.py`) | repository map names the three trees; `build_custom.py` in Commands. **Replaced in P.19b** (base `00ac49a`): the shorter map keeps AGENTS.md at 10,218 bytes under the 10,240 limit; the P.19b section has the proof.

Apply: `git apply docs/provenance/proposed-patches/P.19-custom-build-gate.patch` and
`…/P.19-agents-md-layout.patch`, then `uv run --frozen python scripts/sync-agent-files.py --check`.
The two blank context lines in each patch are stored without their single space
(the whitespace hook would strip it); `git apply --check` passes on exactly the
committed bytes.

Without the patches nothing is unguarded: `tests/test_custom_build.py` runs in the
full suite (CI test job) and in the prek `pytest-fast` hook.

Deliberately unchanged:

- `core-checks.yml` copies `custom_components/loxone_miniserver` into a core checkout. Pointing it at `integration/loxone_miniserver/` today would fail at import (`.takeover` is not in the core tree until P.20 removes the coupling); P.21 rewires it with `export_core.py`.
- CI's provenance job scans `custom_components tests docs/spec`. The sources are byte-identical copies of what it scans, so adding `integration custom` would only double every hit.

## 5. Release zip before and after

```
$ uv run --frozen python scripts/build_release_zip.py …/before.zip   # at 854245c
…/before.zip: 73 entries, 567037 bytes
$ uv run --frozen python scripts/build_release_zip.py …/after.zip    # at ba076a4
…/after.zip: 73 entries, 567037 bytes
$ shasum -a 256 before.zip after.zip
3911434f9cd16623c3ab03f26d0da81b540ab76123178f63da04f9d92b849729  before.zip
3911434f9cd16623c3ab03f26d0da81b540ab76123178f63da04f9d92b849729  after.zip
$ cmp before.zip after.zip && echo BYTE-IDENTICAL
BYTE-IDENTICAL
```

Expected differences: none; there are none. Rebuilt at `3986d89` (after the docs
commit): `final.zip: 73 entries, 567037 bytes`, sha256 `3911434f…b849729`, the same.

## 6. Gates (this session)

All run from outside the repository with `uv --directory <worktree> run --frozen …`;
code as at `ba076a4` (the later commits change only docs and patches; prek and
the zip ran at `3986d89`).

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2182 passed, 7 skipped, 7 warnings in 406.88s (0:06:46)
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 60 modules.                      (rc=0)
$ uv run --frozen mypy
Success: no issues found in 197 source files
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check
256 files already formatted
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ AIOLOXONE_EXPECTED_REF=v0.1.0 scripts/check-aioloxone-ref.sh
OK: aioloxone resolves to …/wt/P.19/aioloxone at e4ecd1f… == …/aioloxone@v0.1.0
$ uv run --frozen prek run --all-files
every hook Passed (check yaml/json/toml, symlinks, large files, private key, end of
files, trailing whitespace, ruff check, ruff format, gitleaks, mypy --strict,
protected files, uv sources, guard parity, agent files, agent files meta test,
pytest fast subset)                                       (rc=0)
```

Test count: 2182 includes the 13 new tests (8 + 4 + 1); I did not run `main`'s
suite in this session, so `2169` for `main` is arithmetic, not a measured number.

`check-aioloxone-ref.sh` without the override fails: it compares against library
`main` (`4053661`), while the brief fixes the library at `v0.1.0` and the manifest
pins `aioloxone==0.1.0`. This package depends on no library change, so the
override names the ref the brief gave.

## 7. Docs

- `docs/development.md`: new section "Repository layout: core-bound tree, custom overlay, generated build"; `build_custom.py` in Everyday commands; the translations section and the switch example name the source paths.
- `CHANGELOG.md` `## Unreleased` → `### Changed`: one entry (no user-visible change, zip identical).
- `.agents/skills/ha-integration-dev/SKILL.md` (file locations) and `.agents/skills/takeover-migration/SKILL.md` (description) point at the source trees.
- No new English strings; nothing for nl/de/cs review.

## 8. Left for later

- P.20: replacement files and the empty allow-list; the `strings.json` split; §2.2 above.
- P.21: `export_core.py`, `sync_from_core.py`, `core-checks.yml` on the core tree.
- `git log --follow` on a moved source file stops at this commit (git records the sources as new files because the generated copies stay at the old paths); `git log -- custom_components/loxone_miniserver/<file>` keeps the full history.

## 9. P.19b — fix round for the review (FIX FIRST items 1–5)

Reviewed `b9366fe` (report `~/github/wt/P.0/reports/P.19-review.md`); work on
`wp/P.19-repo-layout` from `00ac49a`, additions only.

### Item 1 (blocker): the AGENTS.md owner patch exceeded the size limit

- Change: `docs/provenance/proposed-patches/P.19-agents-md-layout.patch` replaced with a
  shorter repository map (three one-line entries) and a shorter Commands comment. The
  copilot copy in the patch is the `sync-agent-files.py` regeneration of the new AGENTS.md.
  Base `00ac49a`; sha256 `132e2c722c670bd6beb5d1a902e381d986cf5d17c114401789cf522a77b279f8`.
- Proof (scratch clone at `00ac49a`, python 3.14 + the package venv): the old patch grew
  AGENTS.md to 10,468 bytes (the review's number, reproduced); the new patch leaves
  `AGENTS.md` at 10,218 ≤ 10,240. In the applied scratch tree
  `scripts/sync-agent-files.py --check` exits 0 and `pytest tests/meta` gives
  `25 passed, 5 skipped` (the 5 skips are the vendored-library comparisons with no
  `../aioloxone` sibling in the scratch; the size test ran and passed).
- The hooks chewed the patch file itself, exactly as the brief warned: `trailing-whitespace`
  rewrote `" "` context lines to empty lines and `end-of-file-fixer` deleted a final blank
  context line of the skill patch, corrupting its last hunk. Both committed copies now end
  their hunks on non-blank context, both pass the two hooks repeatedly without being
  modified, and `git apply --check` passes on the committed bytes of both (shown above).

### Item 2: boundary check missed new couplings (tests/test_core_boundary.py, commit a11ef23)

- Relative imports resolve against the importing module's package at any level
  (`_resolved_prefix`); `from .<pkg> import <name>` records `<pkg>.<name>` when `<name>`
  is a submodule of the overlay package (or the package does not exist on disk yet, so
  `compat` lines land per-name from P.20); absolute self-imports are offenders in both
  spellings, including `from homeassistant.components import loxone_miniserver` and
  `import loxone_miniserver.const`; any relative import resolving above the package is an
  offender at any depth. `ALLOWED_COUPLING` re-recorded at name granularity (13 keys, all
  matching the real tree).
- Tests: `test_escape_submodule_name_of_an_allowed_package`,
  `test_escape_parent_relative_from_a_nested_module`, `test_escape_absolute_self_imports`,
  `test_escape_relative_import_above_the_package_at_depth`; updated
  `test_detector_sees_every_import_form` (`compat.legacy` now recorded).
- Non-vacuity (old checker = `b9366fe` of the same file, same fixtures):
  escape1 old `{("__init__.py","takeover")}` vs new 3 keys; escape2 old `{}` vs new 2 keys;
  escapes 3+4: old `test_core_tree_imports_itself_relatively` PASSED over both absolute
  self-imports, new reports both as offenders.

### Item 3: boundary check rejected P.20's replacement files (same commit)

- `custom_only()` compares module paths in the two source trees: custom-only means
  "exists in `custom/overlay/`, not in `integration/loxone_miniserver/`". With
  `custom/overlay/entity.py` present, core-bound `from .entity import …` is clean; an
  overlay-only module still couples.
- Tests: `test_shared_overlay_replacement_is_not_a_coupling`,
  `test_overlay_only_module_still_fails`.
- Non-vacuity (old checker): shared replacement old `{("sensor.py","entity")}` (false
  positive) vs new `{}`; overlay-only old `{("sensor.py","entity"),("sensor.py","legacy_shim")}`
  vs new `{("sensor.py","legacy_shim")}`.

### Item 4: build_strings reported success over a stale shipped tree (commit 00ac49a)

- `scripts/build_strings.py`: the custom stage runs on every invocation of a full checkout
  (`_run_custom_stage`), not only when the fragments stage wrote something, and `--check`
  carries `--check` to `build_custom.py` so shipped-file drift fails it.
- Tests: `test_build_rebuilds_the_custom_stage_after_a_failed_run` (collision fails run 1
  with exit 2, retry heals), `test_check_flags_stale_shipped_translations`.
- Non-vacuity:
  `Non-vacuous: …test_build_rebuilds_the_custom_stage_after_a_failed_run fails with p19b-defect-strings.patch applied (1 failed, 5 warnings in 0.24s), passes without it (1 passed, 5 warnings in 0.20s).`
  `Non-vacuous: …test_check_flags_stale_shipped_translations fails with p19b-defect-strings.patch applied (1 failed, 5 warnings in 0.22s), passes without it (1 passed, 5 warnings in 0.31s).`

### Item 5: release bump paths documented

- `docs/development.md` (CI section, after the release-zip paragraph): `version` bumps in
  `custom/overlay/manifest.json`, the `aioloxone==x.y.z` pin in
  `integration/loxone_miniserver/manifest.json`, regeneration with `build_custom.py` before
  tagging, and that an unregenerated bump fails the gate as `stale: manifest.json`.
- Owner patch `docs/provenance/proposed-patches/P.19b-release-skill.patch` (base `00ac49a`,
  sha256 `e0442dc5185bf19c231d6b7a0f5d21323c0921045c61bf7623acb9b94b641da8`,
  `git apply --check` in scratch and in the worktree, hook-stable) rewrites the same
  contract into the three places of `.agents/skills/release/SKILL.md` that still name the
  package manifest. The skill is vendored from aioloxone: the owner must apply the same
  change in the library (or re-vendor), or `test_vendored_skills_match_the_library` fails
  once the sibling is checked out.
- Defending test: `tests/test_custom_build.py::test_release_version_bump_needs_a_regeneration`
  — overlay bump reaches the generated manifest only through a build, and the gate reports
  the unregenerated tree as exactly `["stale: manifest.json"]`, the failure the review
  produced by editing the generated version alone. It fails if the overlay merge or the
  manifest comparison ever stops holding.

### Gates (this session, python 3.14 / HA 2026.11.0 venv, `-p no:cacheprovider`)

```
uv run --frozen pytest -q                     2191 passed, 7 skipped in 421.62s; 472 snapshots passed
uv run --frozen python scripts/check_coverage.py   Coverage gate passed for 60 modules.
uv run --frozen mypy                          Success: no issues found in 197 source files
uv run --frozen ruff check                    All checks passed!
uv run --frozen ruff format --check           256 files already formatted
uv run --frozen python scripts/build_strings.py --check --require-complete   (both current lines, exit 0)
gen_entity_names/gen_supported/gen_compat/gen_entity_contract --check        all exit 0
scripts/check-aioloxone-ref.sh (AIOLOXONE_EXPECTED_REF=v0.1.0)               OK at e4ecd1f
uv run --frozen python scripts/build_custom.py --check                       is current, exit 0
uv run --frozen prek run --all-files           all Passed after the two patch files were
                                               whitespace-fixed (see item 1); re-run of both
                                               whitespace hooks on them: Passed, files stable
```

`gen_parity_pending` still has no `--check` mode (unchanged from P.19). No new English
strings; nothing for nl/de/cs review. No questions.

## P.19c (fix round for the P.19b review, FIX FIRST at `c420b10`)

Base `c420b10`; commits `15385e7`, `b1cc7be`, `cca3a4c`, plus this report commit.
Review: `~/github/wt/P.0/reports/P.19b-review.md` (and `P.19-review.md` for context).

### Item 1: the release-skill owner patch broke the vendored-skill meta test (commit b1cc7be)

- Option taken: **move the integration-specific release steps into `docs/development.md`
  and leave the vendored skill untouched.** `docs/provenance/proposed-patches/P.19b-release-skill.patch`
  is **withdrawn** (deleted). Reason: `.agents/skills/release/` is compared byte for byte
  with the aioloxone checkout CI pins (`v0.1.0`), so even a matching pair of patches would
  stay red until a new aioloxone release and an `AIOLOXONE_REF` bump; the docs route is
  green today and needs no library change.
- `docs/development.md` gains "Releasing the integration: what the vendored release skill
  leaves out": bump paths (`custom/overlay/manifest.json` `version`,
  `integration/loxone_miniserver/manifest.json` pin), regeneration in the release commit,
  the pre-tag check, and what the skill's generic "the integration package's
  `manifest.json`" means here.
- Remaining owner patches (unchanged in this round):
  `P.19-agents-md-layout.patch` sha256 `132e2c722c670bd6beb5d1a902e381d986cf5d17c114401789cf522a77b279f8` and
  `P.19-custom-build-gate.patch` sha256 `7bbcdf6ce2a067e23ca350db285161c27f9f3d165771051031af49413d7fbb69`; both `git apply --check` clean at `cca3a4c`.
- Proof (scratch: clone of the branch at `cca3a4c` with a clone of aioloxone at `v0.1.0`
  (`e4ecd1f release: 0.1.0`) beside it, both remaining P.19 patches applied):
  ```
  applied docs/provenance/proposed-patches/P.19-agents-md-layout.patch
  applied docs/provenance/proposed-patches/P.19-custom-build-gate.patch
  AGENTS.md 10218 bytes (limit 10240)
  pytest tests/meta                  30 passed, 5 warnings in 0.52s
  sync-agent-files.py --check        exit 0
  build_custom.py --check            custom_components/loxone_miniserver is current ..., exit 0
  control: + old P.19b release-skill patch
                                     FAILED tests/meta/test_agent_files.py::test_vendored_skills_match_the_library[release]
                                     1 failed, 29 passed
  ```

### Item 2: overlay-only children of shared packages (commit 15385e7)

- `custom_only()` judges every package level on its own: a dotted path is custom-only when
  it or any package it lives in exists in the overlay and not in the core-bound tree.
  `_exists()` counts a directory without `__init__.py` as the namespace package Python
  imports it as. Each imported name is judged independently of whether its parent is
  shared. The shared `entity.py` replacement case stays green
  (`test_shared_overlay_replacement_is_not_a_coupling`).
- Regression tests (on a copy of the real core and overlay trees, the reviewer's
  experiments): `test_escape_overlay_only_child_of_a_shared_package` (probe_pkg),
  `test_escape_overlay_only_namespace_package` (probe_namespace).

### Item 3: allow-list per imported name (commit 15385e7)

- Keys are now `module` for a module import and `module:name` for every other imported
  name. `ALLOWED_COUPLING` re-recorded from the real tree: 16 keys (was 13), e.g.
  `("stale.py", "takeover:TAKEOVER_KEY_PHASE")`, `("config_flow.py", "takeover.flow:TakeoverFlowMixin")`.
  No production file changed; the gate matches the tree exactly.
- Regression tests: `test_escape_new_name_from_an_allowed_overlay_module` (the reviewer's
  `from .takeover import TAKEOVER_KEY_PHASE` appended to the real core `__init__.py`) and
  `test_escape_widened_symbol_import` (`options_flow.py`'s import widened by one name).
- Existing scratch tests re-expressed in the new key shape, nothing weakened:
  `test_detector_sees_every_import_form` (`takeover.flow:Mixin`, `compat:legacy`),
  `test_escape_submodule_name_of_an_allowed_package` (the bare `takeover` key is gone: that
  file imports two submodules, not the package),
  `test_escape_parent_relative_from_a_nested_module`, `test_overlay_only_module_still_fails`
  (`legacy_shim:t`).

Non-vacuity for items 2 and 3 (the checker is test code, so `prove_nonvacuous.sh` does not
apply): scratch clone at `15385e7` with the c420b10 checker section (allow-list through
`coupling_points`) spliced back into the new test file. The four new tests fail; the
gate's new-coupling set was empty (green) in every case on the old checker:
```
test_escape_overlay_only_child_of_a_shared_package   assert set() == {('const.py', 'probe_pkg.only')}
test_escape_overlay_only_namespace_package           assert set() == {('const.py', 'probe_namespace.only')}
test_escape_new_name_from_an_allowed_overlay_module  assert set() == {('__init__.py', 'takeover:TAKEOVER_KEY_PHASE')}
test_escape_widened_symbol_import                    assert set() == {('options_flow.py', 'takeover:TAKEOVER_KEY_PHASE')}
old checker: 8 failed, 6 passed (the 4 above + the 4 re-keyed tests); new checker: 14 passed
```

### Item 4: release error wording tied to the check that runs (commit b1cc7be)

- `docs/development.md` now names both checks: `build_custom.py --check` (reports
  `stale: manifest.json`; runs in prek and `tests/test_custom_build.py` today, in the release
  workflow only once `P.19-custom-build-gate.patch` lands) and
  `build_release_zip.py --check-version`, the one check the release workflow runs today,
  with its real message `--check-version: tag <tag> does not equal the manifest version <version>`,
  and which mutation each one catches.

### Item 5: stale-translation test observes the failing command (commit cca3a4c)

- `test_check_flags_stale_shipped_translations` uses `capfd`, clears it after the setup
  build and asserts the exact line
  `custom_components/loxone_miniserver: stale: translations/en.json` printed by the
  `build_custom.py --check` child.
- `Non-vacuous: tests/test_build_strings.py::test_check_flags_stale_shipped_translations fails with p19c-defect-silent-child.patch applied (1 failed, 5 warnings in 0.38s), passes without it (1 passed, 5 warnings in 0.38s).`
  (defect: `stdout=subprocess.DEVNULL` on the child in `scripts/build_strings.py`, the
  reviewer's mutation that the old assertion survived.)

### Item 6: release test described honestly (commit cca3a4c)

- `test_release_version_bump_needs_a_regeneration`'s docstring now says it is coverage of
  the existing build contract (passes on `b9366fe`), not a regression test, and that the
  documented steps are prose a reviewer checks by reading.

### Gates (this session, at `cca3a4c`, python 3.14 / HA 2026.11.0 venv)

```
uv run --frozen pytest -q -p no:cacheprovider      2195 passed, 7 skipped, 7 warnings in 427.23s; 472 snapshots passed
uv run --frozen python scripts/check_coverage.py   Coverage gate passed for 60 modules.
uv run --frozen mypy                               Success: no issues found in 197 source files
uv run --frozen ruff check                         All checks passed!
uv run --frozen ruff format --check                256 files already formatted
build_strings.py --check --require-complete        custom_components/loxone_miniserver is current ...; generated translations and icons are up to date
gen_entity_names / gen_supported / gen_compat / gen_entity_contract --check   all exit 0
build_custom.py --check                            custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
check-aioloxone-ref.sh (AIOLOXONE_EXPECTED_REF=v0.1.0)   OK at e4ecd1f
uv run --frozen prek run --all-files               all 18 hooks Passed, exit 0; git status clean afterwards
```

Test count 2,191 + 7 skipped (P.19b) -> 2,195 + 7 skipped: +4 boundary regression tests.
`gen_parity_pending` still has no `--check` mode. No new English strings; nothing for
nl/de/cs review. No questions. Not done here: the hosted CI matrix, hassfest and HACS
validation (orchestrator / CI).
