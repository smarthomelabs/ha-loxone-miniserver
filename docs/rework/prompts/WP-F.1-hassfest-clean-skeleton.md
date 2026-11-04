# WP-F.1: hassfest-clean skeleton (manifest order, strings shape, CONFIG_SCHEMA)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/F.1-hassfest-clean-skeleton` off `main` |
| Depends on | – (main at 504ca59 or later) |
| Runs in parallel with | WP-F.2, WP-F.4, WP-F.5 (no shared files); WP-F.3 |
| Size | S (≈ half a day) |
| Must merge before WP-B.3 | **yes** — B.3 rewrites `__init__.py` and inherits a hassfest-red tree otherwise |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.1 -b wp/F.1-hassfest-clean-skeleton main
cd ~/github/wt/ha-loxone-miniserver-F.1
git -C ../aioloxone rev-parse --abbrev-ref HEAD   # note it in the report; this WP does not depend on library behaviour
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `docs/development.md` ("Translations and
icons"). Home Assistant's hassfest sources are public and may be read read-only
(e.g. `gh api repos/home-assistant/core/contents/script/hassfest/translations.py?ref=2026.11.0b3`).

## Goal

hassfest (the CI `hassfest` job, `home-assistant/actions/hassfest@master`) passes
on the skeleton with no errors and no warnings, and the local suite catches the
same defects before CI does.

## Findings

- **I-2** (blocking-for-B.3). hassfest job of run `41356865129` on 504ca59:
  - `[ERROR] [MANIFEST] Manifest keys are not sorted correctly: domain, name, then alphabetical order`
    — `manifest.json` has `codeowners` before `categories`.
  - `[ERROR] [TRANSLATIONS] Invalid strings.json: required key not provided at 'config.step'. Got None`
    and `value should be a string at 'config.abort.not_implemented'. Got {'reason': '...'}`. The same
    errors are reported for `translations/en.json`. The source is the fragment `strings/en/config.json`.
  - `[WARNING] [CONFIG_SCHEMA] Integrations which implement 'async_setup' or 'setup' must define either 'CONFIG_SCHEMA' ...`
  - User-visible: on the real `hass` fixture,
    `async_get_translations(hass, "en", "config", [DOMAIN])` yields only
    `component.loxone_miniserver.config.abort.not_implemented.reason`. The frontend
    looks up `component.loxone_miniserver.config.abort.not_implemented`, so the
    abort shows a raw key.
  - The local suite is green because `tests/test_bootstrap.py:50-67` compares
    manifest key *sets* and nothing checks the strings shape.

## Deliverables

- `custom_components/loxone_miniserver/manifest.json`: keys in hassfest order —
  `domain`, `name`, then alphabetical (`categories`, `codeowners`, `config_flow`,
  `dhcp`, `documentation`, `integration_type`, `iot_class`, `issue_tracker`,
  `loggers`, `requirements`, `version`). Values unchanged.
- `strings/en/config.json` (never hand-edit the generated files):
  `config.abort.not_implemented` becomes a plain string, and `config.step.user`
  exists (e.g. a `description`; the stub user step aborts without a form, but the
  schema requires `step`). Check the step schema in hassfest's `translations.py`
  at a 2026.11 tag. Do not put the integration name into `title` if hassfest flags
  it. Then run `uv run python scripts/build_strings.py`; `strings.json` and
  `translations/en.json` change only through the generator. de/nl/cs fragments
  stay `{}` (English fallback).
- `custom_components/loxone_miniserver/__init__.py`:
  `CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)`; `async_setup`
  takes `config: ConfigType`. Nothing else changes: B.3 owns the entry functions.
- Tests in `tests/test_bootstrap.py` (B.1-owned bootstrap checks; `tests/conftest.py` stays untouched, B.3 owns it):
  - `test_manifest_key_order`: `list(manifest) == ["domain", "name", *sorted(rest)]`.
  - `test_strings_shape`: for `config` and `options` in `strings.json`, every
    `abort`/`error` value is a `str`; a present `config` block has a `step` mapping;
    every `step.*.data` key has a `data_description` key (the CI `translations` job
    rule, now also local); every `exceptions.*` has a string `message`. Name the hassfest
    source (file and tag) you mirrored in the docstring.
  - `test_abort_reason_resolves` (real `hass` fixture): after
    `async_setup_component`, `async_get_translations(hass, "en", "config", [DOMAIN])`
    contains `component.loxone_miniserver.config.abort.not_implemented` as a string.
    Keep the existing `test_user_flow_aborts_not_implemented`.

## Tests (real `hass` fixture) and non-vacuity

Each new test must fail on the defect and pass on the fix. Prove it with
`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` (defect patch in
production files, not under `tests/`), or by hand if the defect sits in a
generated JSON file. Record each proof in the commit body:
1. swap `categories`/`codeowners` back → `test_manifest_key_order` fails;
2. restore `{"reason": ...}` in the fragment and regenerate → `test_strings_shape`
   and `test_abort_reason_resolves` fail;
3. drop `step` from the fragment and regenerate → `test_strings_shape` fails.

## Out of scope

Any change to `async_setup_entry`/`async_unload_entry` semantics, `tests/conftest.py`,
`quality_scale.yaml` statuses, workflows (WP-F.2/F.3), the quality-suite checks (WP-F.4).

## Rules

- Do not push, tag, publish or open anything on GitHub; never contact a Miniserver or
  a live Home Assistant; never use `mcp__loxone__*`.
- Clean room (aioloxone `docs/rework/prompts/WP-R-clean-room-rewrite.md` §3): sources are
  Home Assistant's public developer docs and core code only.
- Protected files (`.github/workflows/`, `.pre-commit-config.yaml`, `uv.lock`, guards,
  `.claude/settings.json`, `opencode.json`, `.opencode/plugins/`, `AGENTS.md`,
  `NOTICE`/`LICENSE`) are not touched by this package.
- Small conventional commits (`fix(manifest): …`, `fix(strings): …`, `test(bootstrap): …`).
  No AI attribution trailers, no agent `Signed-off-by` (AGENTS.md rule 11). Never push.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen prek run --all-files
# HA matrix: the lock (2026.10.4) above, plus the prebuilt 2026.11.0b0 runner
# `pytest-ha2026.11b` named in docs/development.md "Local Home Assistant venvs":
PYTHONPATH=<aioloxone src>:. <runner dir>/pytest-ha2026.11b -q
# the 2026.9 runner is below the hacs.json floor: report "skipped: below floor".
# hassfest: if Docker runs
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest
```
If Docker is not available, say so. hassfest is then proven only by the CI job
once WP-F.2's checkout fix is applied; the hassfest job does not need the library
and runs today.

## Report

README §4.8 of `docs/rework/prompts/`, plus: the hassfest output (Docker or CI run
id) showing zero errors and zero warnings, the three non-vacuity runs, the
hassfest source file and tag the strings test mirrors, and the aioloxone branch
`../aioloxone` pointed at.
