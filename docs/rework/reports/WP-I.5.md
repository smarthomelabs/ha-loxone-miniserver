# WP-I.5 — integration small items

Branch `wp/I.5-small-items` from `main` `3c45804`; library worktree `../aioloxone`
at `main` `881ef5f` (read-only, not edited). Role: int-builder. Three items, one
commit each; nothing user-visible changes, no behaviour changes anywhere.

## 1. B.10 §3 wording — an absent interval is refused too

`docs/decisions/B.10-ventilation-model.md` §3 said a profile is refused for
"an `interval` of 0 or less". Since WP-I.4 the refusal also covers a profile
that states no interval at all (the library reads the absence as `None`, never
`0`). The wording now reads:

> an `interval` that is absent (the file states none, the library reads `None`)
> or of 0 or less (0 would send the undocumented `setTimer/0/…`)

Prose only — `fan.sendable_preset` already refused both cases. The stale phrase
occurred nowhere else (grepped docs, integration, custom_components, strings).

Commit `14ccd82`.

## 2. Rename the I.4 test constant NO_INTERVAL

`tests/platforms/test_fan.py` defined `NO_INTERVAL: Final = "No Interval
Stated"` — the attic's fourth profile added by WP-I.4 — but the name reads like
the older `"No Interval"` incomplete profile sitting beside it in
`INCOMPLETE`. Renamed to `UNSTATED_INTERVAL` at the definition and its four
uses. The profile's label string is unchanged, so snapshots, fixtures and
translations are untouched.

Targeted, before the gates: `uv run --frozen --no-sync pytest -q -p no:cacheprovider
tests/platforms/test_fan.py` → `39 passed, 5 warnings in 7.93s`.

Commit `ff947ed`.

## 3. The core export's wrapped noqa import in runtime.py

`integration/loxone_miniserver/runtime.py::_no_plan` carried

```python
from .platform_setup import EntryPlan  # noqa: PLC0415 - import cycle: platform_setup -> entity -> runtime
```

a 112-column line. The core export restyles at core's 88 columns
(`scripts/export_core.py::_core_style` runs `ruff format` with core's settings):
ruff wraps the import and moves the trailing comment onto the member line, so
the noqa no longer sits on the `from` line where core ruff reports PLC0415.

Reproduced before the fix — the exported file carried

```python
    from .platform_setup import (
        EntryPlan,  # noqa: PLC0415 - import cycle: platform_setup -> entity -> runtime
    )
```

and the check failed:

```
$ ruff check --isolated --select PLC0415,I <core's isort settings> <exported runtime.py>
PLC0415 `import` should be at the top-level of a file
  --> runtime.py:55:5
55 |     from .platform_setup import (
56 |         EntryPlan,  # noqa: PLC0415 - import cycle: platform_setup -> entity -> runtime
57 |     )
Found 1 error.
```

The fix keeps one short line and moves the reason to a comment line above it,
so no formatting can separate the noqa from the statement it silences:

```python
    # Import cycle: platform_setup -> entity -> runtime; the import stays local.
    from .platform_setup import EntryPlan  # noqa: PLC0415
```

`custom_components/loxone_miniserver/runtime.py` regenerated with
`scripts/build_custom.py` (only `runtime.py` changed, copied byte for byte from
`integration/`; no overlay counterpart). Full build behaviour unchanged: the
change is comment placement only, and the full suite below passes.

Proof, after the fix (this session):

```
$ uv run --frozen --no-sync python scripts/export_core.py --pr 1 --dest ../core
PR 1: 20 component files, 0 test files
… quality-scale warnings: the partial-PR state WP-P.21's report records …
submission: NOT READY - 11 rules of the declared tier are not met
written: ../core/homeassistant/components/loxone_miniserver
removed (no tests): ../core/tests/components/loxone_miniserver

$ ruff check --isolated --select PLC0415,I <core's isort settings> <exported runtime.py>
All checks passed!

$ ruff format --isolated --line-length 88 --check <exported runtime.py>
1 file already formatted
```

The same two runs over the whole exported component directory also pass
(`All checks passed!`, `16 files already formatted`).

Notes on the proof, for the record:

- The brief names the core tree at `../core` beside the worktree; no core
  checkout existed there, so the tree was created as the skeleton the exporter
  itself checks (`homeassistant/components`, `script/hassfest`) and the export
  was written into it.
- The repo's ruff (0.15.20) predates core's `required-version >= 0.17.3` and
  cannot read core's `pyproject.toml`, so the check runs `--isolated` with
  core's `[tool.ruff.lint.isort]` settings passed explicitly — the same flags
  `scripts/export_core.py::_core_style` uses, and identical to core's table
  (`force-sort-within-sections`, `known-first-party = ["homeassistant"]`,
  `known-third-party = ["hassfest"]`, `combine-as-imports`,
  `split-on-trailing-comma = false`). Core sets no `line-length`; 88 is ruff's
  default and was passed explicitly.
- A bare `--isolated --select PLC0415,I` without those isort settings also
  flags I001 on the two import blocks of every exported file (it sorts
  `homeassistant` third-party and wants one contiguous block). That artifact
  fires identically before and after this change and for all 20 exported files;
  under core's actual isort settings I001 passes (the exporter's own
  `ruff check --select I --fix` pass normalises the sections; the pre-fix file
  failed only on PLC0415).
- Later PR rows carry the same long-noqa shape in files PR 1 does not export:
  `unsupported.py` (×3), `selective.py` (×2), `repairs.py`,
  `value_links.py` (`energy.py` and `media_diagnostics.py` pass core's ruff
  once formatted, so they need nothing). Out of scope here;
  those exports will need the same treatment.

Commit `de6ae94`.

## Gates (the brief's, all run in this session, last lines)

```
$ uv run --frozen --no-sync pytest -q -p no:cacheprovider
472 snapshots passed.
2424 passed, 7 skipped, 7 warnings in 484.21s (0:08:04)

$ uv run --frozen --no-sync python scripts/check_coverage.py
Coverage gate passed for 71 modules.

$ uv run --frozen --no-sync mypy
Success: no issues found in 223 source files

$ uv run --frozen --no-sync ruff check .
All checks passed!

$ uv run --frozen --no-sync ruff format --check .
293 files already formatted

$ uv run --frozen --no-sync python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay

$ uv run --frozen --no-sync python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
```

## Extra gates from the int-builder skill

```
$ uv run --frozen --no-sync python scripts/gen_entity_names.py --check
entity_names.json is up to date

$ uv run --frozen --no-sync python scripts/gen_supported.py --check
docs/supported-controls.md is up to date

$ uv run --frozen --no-sync python scripts/gen_compat.py --check
docs/compatibility.md is current

$ AIOLOXONE_REPO_DIR=<the shared library checkout> bash scripts/check-aioloxone-ref.sh --path ../aioloxone
OK: aioloxone resolves to ../aioloxone at 881ef5fdd8b28389f4b4b349dd9cb442fbe15a6f == <shared library>@main
(machine path in the real output elided here; the script's own default expected-repo
path is machine-local)

$ uv run --frozen --no-sync prek run --all-files
check yaml … ruff check … mypy --strict … protected files … guard parity …
agent files … pytest (fast subset, no network): all Passed (18 hooks)
```

`gitleaks-history` is manual-stage only (CI runs it on a full-depth clone) and
`commit-trailers` is a commit-msg hook; it ran and passed on every commit here.

## Left out

- No CHANGELOG entry and no strings work: nothing user-visible changed (an ADR
  wording fix, a test-constant rename, a comment move).
- No new tests, so no non-vacuity script run: the rename is proven by the
  unchanged suite passing, and the runtime change is proven by the reproduce-
  before / pass-after export runs in item 3.
- Questions: none.
