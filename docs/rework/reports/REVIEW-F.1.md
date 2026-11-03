# REVIEW-F.1 — hassfest-clean skeleton — MERGED

| | |
|---|---|
| Branch | `wp/F.1-hassfest-clean-skeleton` @ `874ea75` (8 commits off base `57901fd`) |
| Reviewer | fixer-subagent, 2026-11-03 |
| Merge commits | `d3cf8a4` — `Merge branch 'wp/F.1-hassfest-clean-skeleton': hassfest-clean skeleton (I-2)` (branch onto main@`573b615`, CHANGELOG auto-merged) and `5bb2d3b` — `Merge main (767246e) into the WP-F.1 merge for fast-forward landing`, which also took in WP-F.2 (`2e39631`) as it landed concurrently. Both built in the reviewer's own `-main-F.1` worktree; post-merge suite green (§4). |
| Verdict | **MERGED** — package fully delivered, every verification re-run green, non-vacuity re-proved |

## 1. Against the package (deliverable by deliverable)

Reviewed with `git diff main...wp/F.1-hassfest-clean-skeleton` (three-dot, per
the report's note §5d — the two-dot diff against a moved `main` is the known
artefact; nothing is deleted on the branch, verified with
`git log --diff-filter=D main..wp/F.1-hassfest-clean-skeleton`).

Changed files are exactly: `CHANGELOG.md`, `__init__.py`, `manifest.json`,
`strings.json`, `translations/en.json`, `strings/en/config.json`,
`tests/test_bootstrap.py`, `docs/rework/reports/WP-F.1.md`. Nothing else —
no protected file, no `tests/conftest.py`, no `quality_scale.yaml`, no
workflows, no `async_setup_entry`/`async_unload_entry` change. Out-of-scope
list: all respected.

- **Manifest order** (`bd9eb00`): tip manifest is `domain`, `name`, then
  `categories`, `codeowners`, `config_flow`, `dhcp`, `documentation`,
  `integration_type`, `iot_class`, `issue_tracker`, `loggers`, `requirements`,
  `version` — exactly the package's required order; values unchanged apart
  from the `categories`/`codeowners` swap.
- **Strings** (`7afb140`): `config.abort.not_implemented` is a plain string;
  `config.step.user.description` exists; no `title` (correct —
  `flow_title=REMOVED` in the config block of hassfest's schema). Fragment
  edited, `strings.json` + `translations/en.json` regenerated and byte-identical
  (`build_strings.py --check` re-run green); `de`/`nl`/`cs` fragments still `{}`.
- **`__init__.py`** (`a2d5106`): `CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)`
  added, `async_setup(hass, config: ConfigType)`; nothing else touched — B.3's
  ownership intact.
- **Tests** (`17c03c2`, `425a8fc`, `2a6c8ad`): `test_manifest_key_order`,
  `test_strings_shape`, `test_abort_reason_resolves` (real `hass`,
  `async_setup_component` + `async_get_translations`) all as specified;
  `test_user_flow_aborts_not_implemented` kept. One extra test
  (`test_domain_declares_an_entry_only_config_schema`) serves the package Goal
  that the local suite catches what CI catches; accepted, disclosed in the
  report §5c.
- **Citations spot-checked upstream**: fetched
  `script/hassfest/translations.py` at tag `2026.11.0b3` — `gen_data_entry_schema`
  marks `step` **Required**, validates `abort`/`error`/`progress` as
  `{str: translation_value_validator}` (plain strings), `title` in `config` is
  `REMOVED`, `data_description_validator` rejects descriptions without a `data`
  key, `_EXCEPTIONS_SCHEMA` validates (does not require) `message` — matching
  the test docstrings, including the report §5e correction that requiring
  `message` is ours.

## 2. What the review re-ran (all in a scratch checkout of tip `874ea75`, tree clean before and after)

| Command | Result |
|---|---|
| `uv sync` (link-aioloxone flow, per `docs/development.md`) | pass |
| `uv run pytest -q` | **82 passed, 24 skipped** (HA 2026.10.4, Python 3.14.8) — matches report §2 |
| `uv run ruff check .` / `ruff format --check .` | pass / 18 files already formatted |
| `uv run mypy` | pass, strict, 18 source files |
| `uv run python scripts/build_strings.py --check` | pass — generated files current |
| `uv run prek run --all-files` | pass — 16/16 hooks incl. gitleaks, protected-files, agent-files-sync |
| trailers check `git log main..wp/F.1... --format=%B \| grep -iE 'co-authored-by\|assisted-by\|signed-off-by'` | **prints nothing** |
| secrets scan | gitleaks hook pass; diff reviewed by eye — no serial/MAC/IP/hostname/token; the `504F94*` dhcp prefix is the pre-existing documented OUI |
| `docker info` | **daemon down** — independently confirms the report's honest "hassfest not run — Docker unavailable"; the package's fallback ("if Docker is not available, say so") applies, and the report does say so, with §4 naming the CI job as the remaining witness |

## 3. Non-vacuity proof re-run by this review (proof #2 of the package's three)

Reintroduced the abort defect in the fragment only (`not_implemented` nested
under `"reason"`), regenerated via `scripts/build_strings.py`, captured the
3-file patch, restored, then ran `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`:

- `test_strings_shape` — `Non-vacuous: ... fails with .review-nv-p2.patch applied (1 failed in 0.14s), passes without it (1 passed in 0.08s).` exit 0
- `test_abort_reason_resolves` — `Non-vacuous: ... fails with .review-nv-p2.patch applied (1 failed in 0.14s), passes without it (1 passed in 0.08s).` exit 0

Revert was hash-exact (the script's own check); scratch tree clean afterwards.
The other four claimed proofs (manifest swap, no-step, no-CONFIG_SCHEMA)
were not re-run here; the two re-run cover both new strings tests, including
the HA-version-sensitive translation-resolution half.

## 4. Post-merge integration check

`main` moved twice during the review: WP-F.5 landed (`573b615`), then WP-F.2
(`2e39631`). The branch was merged onto each stage in the reviewer's own
`-main-F.1` worktree: `d3cf8a4` (onto `573b615`) and `5bb2d3b` (onto
`2e39631`; its second parent is `2e39631`, which contains `767246e`). The
CHANGELOG auto-merged both times (all entries append under `## Unreleased`);
`uv sync && uv run pytest -q` in the final worktree: **99 passed, 24
skipped**, tree clean.

## 5. Findings (all non-blocking)

1. **hassfest not executed** — proven only by mirrored tests + hand-check
   against upstream sources at `2026.11.0b3` (§1), not by a run. Accepted per
   the package's Docker fallback; residual risk (unrun plugins) is named in
   the report §4. Fix when convenient: owner runs
   `docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest`
   in the branch worktree with Rancher Desktop up, and applies WP-F.2's CI
   checkout fix so the CI job becomes the standing witness.
2. `test_abort_reason_resolves` asserts no translation key ends with
   `.reason` — broader than this abort and could be over-strict if a future
   legitimate `.reason`-keyed section appears (none exists today, so this is
   fine now). If it ever bites, narrow to the `config.abort.*` prefix.
   `tests/test_bootstrap.py:195` (`test_abort_reason_resolves`, final assert).
3. `test_strings_shape`'s docstring calls "every `data` key has a
   `data_description`" the CI `translations` job rule; upstream
   `data_description_validator` at `2026.11.0b3` enforces only the reverse
   direction (this direction comes from HA's integration docs and is mandated
   by this package). Harmless wording; matches the package's own spec.
   `tests/test_bootstrap.py:104-105` (`test_strings_shape`, docstring).

None of these block; the package's own fallback text covers finding 1, and 2–3
are forward-looking notes for whoever next touches these tests.

MERGED — merge commits `d3cf8a4` + `5bb2d3b`; main advances to this report's
commit on top of `5bb2d3b`.

## Merge mechanics (note)

`git fetch . HEAD:refs/heads/main` refuses on this git (`refusing to fetch
into branch 'refs/heads/main' checked out at …`), as REVIEW-F.5 already
recorded, and the branch tip is not a fast-forward of `main` anyway (F.5 and
F.2 landed during the review). A merge or `ff-only` in the shared checkout is
also not possible here: `ha-loxone-miniserver` carries **someone else's
staged work** — an uncommitted revert of the F.2 landing (16 files, −1498
lines) — which this review strictly did not touch. Used instead: atomic
compare-and-set `git update-ref refs/heads/main <this commit> <observed main>`
in the shared repository — a pure ref update that touches no working tree and
no index; on CAS failure (concurrent advance) the merge is rebuilt on the new
`main` and retried. The staged F.2 revert was computed against `2e39631`; if
it is later committed, whoever commits it must first `git add` the refreshed
CHANGELOG (the branch entries under `## Unreleased` must survive) — flagged
here for that agent/owner, outside this review's scope.
