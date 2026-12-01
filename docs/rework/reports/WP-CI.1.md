# WP-CI.1 — value-link subentry texts at the top level (report)

Date 2026-12-01, branch `wp/CI.1-subentry-strings` from main `2bfa0e0`,
library worktree `../aioloxone` at `e4ecd1f` (== `/Users/alexandergeeraerts/github/aioloxone@main` == tag `v0.1.0`;
`scripts/check-aioloxone-ref.sh`: `OK: aioloxone resolves to … e4ecd1f02160f0cd9a4196d3648641304d01b289`).

CI finding (hassfest run 46692982163 on main `2bfa0e0`):

```
[ERROR] [TRANSLATIONS] Invalid strings.json: not a valid option at 'config.config_subentries'. ...
[ERROR] [TRANSLATIONS] Invalid translations/en.json: not a valid option at 'config.config_subentries'. ...
```

Commits, one per item: `a0196da` fix (fragments + generated files +
build_strings test + the two value-link tests re-pointed), `5d14e45` test
(HA resolves the texts itself), `87dce0e` docs (CHANGELOG `### Fixed`).

## What Home Assistant actually does (verified, not from memory)

Two facts were read out of the installed `homeassistant` package
(`.venv/lib/python3.14/site-packages/homeassistant`, HA 2026.11.x):

1. The translation helper builds one **category per top-level key** of a
   component's translation tree and flattens it under
   `component.<domain>.<category>.` —
   `homeassistant/helpers/translation.py`, `_TranslationCache._build_category_cache`:

   ```python
   categories = {
       category
       for component in translation_strings.values()
       for category in component
   }

   for category in categories:
       new_resources = build_resources(translation_strings, components, category)
       category_cache = cached.setdefault(category, {})
       for component, resource in new_resources.items():
           ...
           prefix = f"component.{component}.{category}."
           flat = recursive_flatten(prefix, resource)
   ```

   With `config_subentries` nested under `config`, the only key HA ever
   produces is `component.loxone_miniserver.config.config_subentries.…`;
   `component.loxone_miniserver.config_subentries.<type>.entry_type` (what
   the config-entries UI reads, and what hassfest validates against) can
   never exist. `homeassistant/config_entries.py:344` confirms the flow
   family is its own category namespace:
   `CONFIG_SUBENTRIES_FLOW = "config_subentries_flow"`, dispatched at
   `config_entries.py:1801` to `hass.config_entries.subentries`.

2. Core's own subentry integrations carry the key at the **top level**:

   ```
   $ python -c "import json; print(list(json.load(open(
       '.../homeassistant/components/forecast_solar/strings.json')).keys()))"
   ['config', 'config_subentries', 'entity', 'exceptions', 'options', 'selector', 'services']
   ```

   and identically in `forecast_solar/translations/en.json` and
   `nederlandse_spoorwegen/translations/en.json` — `config_subentries` is a
   sibling of `config`, `options`, `entity`, keyed by subentry type with
   `entry_type`, `initiate_flow`, `step`, `abort`, `error` under it. That is
   the shape hassfest's schema accepts.

## Item 1 — move, do not rewrite (`a0196da`)

Fixed at the source of the generation chain: `strings/<lang>/value_links.json`
(en, de, nl, cs) now declare `config_subentries` as a **top-level fragment
key**; the generator needed no change (its merge is key-generic, so
`scripts/build_strings.py --check --require-complete` stays the single truth —
it regenerated `strings.json` + all four `translations/<lang>.json` and the
check confirms zero drift). The emptied `config` wrapper was dropped from the
fragments.

Text invariance proof (leaf-path compare of every fragment, HEAD vs working
tree, after rewriting the `config.config_subentries…` prefix to
`config_subentries…`):

```
en identical after move: True
de identical after move: True
nl identical after move: True
cs identical after move: True
```

New test `tests/test_build_strings.py::test_generated_files_place_config_subentries_at_the_top_level`
asserts for `strings.json` and all four `translations/<lang>.json` that
`config_subentries.value_link.entry_type` and `.initiate_flow.user` exist at
the top level and that `config` contains no `config_subentries`. The two
existing value-link translation tests were re-pointed to the new location
(paths only; no assertion weakened).

## Item 2 — HA itself resolves the texts (`5d14e45`)

`tests/value_links/test_flow.py::test_home_assistant_resolves_the_subentry_entry_texts`
loads a real `hass` with a loaded entry and asks HA's own
`homeassistant.helpers.translation.async_get_translations(hass, "en",
"config_subentries", [DOMAIN])` (the category the helper derives per the code
above; the same call the config UI's translations ride on) for
`component.loxone_miniserver.config_subentries.value_link.entry_type` ==
`"Value link"` and `.initiate_flow.user` == `"Add a value link"`.

### Non-vacuity (both tests, run by hand before any fix)

```
$ uv run --frozen pytest -q -p no:cacheprovider \
    tests/test_build_strings.py::test_generated_files_place_config_subentries_at_the_top_level \
    "tests/value_links/test_flow.py::test_home_assistant_resolves_the_subentry_entry_texts"
FAILED tests/test_build_strings.py::test_generated_files_place_config_subentries_at_the_top_level - KeyError: 'config_subentries'
FAILED tests/value_links/test_flow.py::test_home_assistant_resolves_the_subentry_entry_texts - KeyError: 'component.loxone_miniserver.config_subentries.value_link.entry_type'
2 failed, 5 warnings in 1.93s
```

After the fix the same tests pass, and the whole `tests/value_links/test_flow.py`
+ `tests/test_build_strings.py` files: `35 passed, 5 warnings in 8.63s`.

## Item 3 — hassfest locally

`docs/development.md` "hassfest locally" is the Docker command; the Rancher
daemon was down and `ghcr.io/home-assistant/hassfest` ships no arm64
manifest, so it ran as
`docker run --rm --platform linux/amd64 -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest`
on this branch. Last lines:

```
Validating triggers... done in 0.00s
Validating translations... done in 0.04s
Validating usb... done in 0.28s
...
Integrations: 1
Invalid integrations: 1

Integration loxone_miniserver - /github/workspace/custom_components/loxone_miniserver:
* [ERROR] [TRANSLATIONS] Invalid strings.json: not a valid option at 'issues.takeover_review.advice'. ...
two or more values in the same group of exclusion 'fixable' at 'issues.takeover_finish.<fixable>'. Got None
two or more values in the same group of exclusion 'fixable' at 'issues.takeover_review.<fixable>'. Got None
two or more values in the same group of exclusion 'fixable' at 'issues.takeover_rollback.<fixable>'. Got None
two or more values in the same group of exclusion 'fixable' at 'issues.weak_password.<fixable>'. Got None
```

**The `config_subentries` errors are gone**: `grep -c config_subentries` on
the full hassfest output of this branch returns `0`. The run still reports
`Invalid integrations: 1`, but solely over the `issues.*` schema
(`takeover_review.advice/group_area/kind/more/services`, and
`fixable`-group exclusions on four issues) — **pre-existing on main**: the
same command on a clean `git archive` of `2bfa0e0` reports both
`config.config_subentries` (×2) and the identical `issues.takeover_review.advice`
error (×2). Fixing the `issues` category is a separate work package outside
WP-CI.1's scope (it is a real finding: the `issues` fragment uses free-form
keys hassfest's issues schema does not allow; the `fixable` exclusions mean
HA's issues schema wants only one of `fix_flow`/`fixable`-group members per
issue).

## Item 4 — CHANGELOG (`87dce0e`)

Entry added under `## Unreleased` → `### Fixed` (top). Generated docs did not
change: `gen_entity_names.py --check`, `gen_supported.py --check` and
`gen_compat.py --check` all report "up to date"/"current", so nothing was
regenerated.

## Verification (all `--frozen`, foreground; last line each)

| command | last line |
|---|---|
| `uv run --frozen pytest -q -p no:cacheprovider` | `2097 passed, 4 skipped, 7 warnings in 386.69s (0:06:26)` |
| `uv run --frozen ruff check` | `All checks passed!` |
| `uv run --frozen ruff format --check` | `191 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 192 source files` |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` |
| `uv run --frozen prek run --all-files` | all hooks `Passed` (pytest fast subset included) |
| floor row: `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | ref check `OK: aioloxone resolves to …e4ecd1f… == …aioloxone@main`; `2097 passed, 4 skipped, 8 warnings in 385.95s (0:06:25)` |

The known flaky `tests/takeover/test_shims_events.py:302` did not trigger in
either full run; the WP-CI.2 loopback test passed untouched (not modified
here). Nothing was pushed; `git status` is clean.
