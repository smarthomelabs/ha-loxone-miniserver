# WP-P.22b — plain-Switch tests ported to the core layout

Branch `wp/P.22b-core-tests-switch` from the P.22a head `dfea213`. Two
commits: `8381f1c` (the ported suite) and this run's report plus the snapshot
export row. Scope per the brief: only the plain `Switch`-row tests of
`tests/platforms/test_switch.py`; sibling `../aioloxone` untouched;
`pyproject.toml` and every other protected path untouched (no
`ALLOW_PROTECTED_EDIT`, no `--no-verify`, no `SKIP=`).

## Delivered

| File | Role |
| --- | --- |
| `tests_core/loxone_miniserver/test_switch.py` | the 5 ported tests on `FakeClient` at `_build_session` |
| `tests_core/loxone_miniserver/conftest.py` | added `init_module()`, `Loaded`, the `fake_miniserver` fixture (`structure`/`states`/`platforms`); flow fixtures unchanged |
| `tests_core/loxone_miniserver/snapshots/test_switch.ambr` | the new snapshot, 4 entries |
| `docs/core/export-map.yaml` | `prs: 1: tests:` now lists `test_switch.py` and `snapshots/test_switch.ambr` |
| `CHANGELOG.md` | `## Unreleased` entry (no user-visible change) |

The fake house is a synthetic three-control document (`SWITCH_HOUSE`):
"Hall Light" (plain `Switch`), "Porch Switch" (`details.jLockable`, states
`active` + `jLocked`) and "Garage Socket" (`restrictions: 2`, read-only, never
built). `states={}` serves no read state, so every switch starts unknown and
a command never moves a state.

The seam: `init_module()` resolves, when called, the module whose
`async_setup_entry` reads `_build_session` — the flat package in core
(`__init__.py` imports it from `entry.py` and calls it from its own globals),
the outer package's `_core` attribute in the custom build (same
patch-where-read rule as `flow_module()`). The platform restriction the source
`_set_up(platforms=...)` did rides as `fake_miniserver(platforms=...)`,
patching `entry.PLATFORMS` through the package's `entry_helpers` alias, which
both trees bind.

## Ported tests and their meaning (all kept)

| Test | Source counterpart |
| --- | --- |
| `test_the_switch_inventory` | same name; plain rows only (the cross-row presence/override assertions belong to later PRs); still proves the read-only Garage is absent and the built pair are main-named, uncategorised |
| `test_a_switch_reads_back_and_never_assumes` | source row `switch` inlined: unknown → `push 0.0` → off → `turn_on` sends exactly `<uuid>/on` and moves nothing → `push 1.0` → on → `turn_off` sends `<uuid>/off` and leaves on |
| `test_a_locked_switch_refuses_and_sends_nothing` | verbatim meaning: `{"locked":1,"reason":"x"}` on `jLocked` → attribute `locked: True`, both services raise `ServiceValidationError` with `control_locked_by_visualisation`, nothing on the wire |
| `test_a_rejected_command_raises_command_failed` | same fault (`Fault.LL_CODE_477` armed on `jdev/sps/io/<uuid>`), same translated `HomeAssistantError`; steered through Hall Light instead of the intercom's mute, a row PR 1 ships |
| `test_every_switch_entity` | snapshot with Hall Light reported, as the source (its other pushes belong to other rows) |

Wire-command check: `SentCommand.route == "jdev/sps/io"` + `args`, the
`FakeClient` counterpart of the harness's `sent` filter.

## Not ported (per the brief / core convention)

- `TimedSwitch`, `IntercomV2`, `IRoomControllerV2`, `LightControllerV2`,
  `AudioZoneV2` rows and their `ROUND_TRIPS` parameters (core PR 9+).
- `test_a_compat_switch_keeps_the_frozen_device_type` — a takeover-compat
  attribute on a taken-over entry (owner decision D-4), custom build only.
- `test_the_description_defaults_are_never_a_silent_switch` and
  `test_the_comfort_id_comes_from_the_timer_modes_or_is_the_documented_one`
  — unit tests over platform internals (`LoxoneSwitchDescription`,
  `comfort_mode_id`); core-layout tests drive the public entry and service
  API only. The source suite keeps them.

## Snapshot explained line by line

4 entries, only Switch-row entities, no secrets, synthetic values only:
`switch.synthetic_room_hall_light` (registry entry: `unique_id` =
`…e001`, `original_name`/`name`/`translation_key` `None`, `has_entity_name`
True, its own control device; state `on` after the push, attribute
`locked: False`) and `switch.synthetic_room_porch_switch` (same shape, state
`unknown`, never pushed). Garage is absent (read-only), no sensor entities
(the platform is restricted to switch, as the source did).

## Non-vacuity (hard rule 5)

`scripts/prove_nonvacuous.sh`, defects in the generated production tree,
reverted by the script:

- `D1-wrongword.patch` (`switch_on` returns `command_off()`):
  `test_a_switch_reads_back_and_never_assumes` **fails** with it (1 failed),
  passes without — the exact-wire-word and no-assume assertions are live.
- `D2-lockkey.patch` (`_LOCK_KEYS[VISU]` → generic key):
  `test_a_locked_switch_refuses_and_sends_nothing` fails / passes.
- `D3-cmdfailed.patch` (`_error("command_failed")` → wrong key):
  `test_a_rejected_command_raises_command_failed` fails / passes.
- `D4-readonly.patch` (read-only build gate disabled — Garage gets built):
  `test_the_switch_inventory` **and** `test_every_switch_entity` each fail
  with it and pass without (the snapshot is pinned to the two-entity set).

## Stub-core export proof (P.22a2 recipe)

`uv run --frozen python scripts/export_core.py --pr 1 --dest /tmp/p22b-exp`
→ "PR 1: 20 component files, 5 test files", now carrying
`tests/components/loxone_miniserver/test_switch.py` and
`snapshots/test_switch.ambr`. Stub core tree (`homeassistant/components` +
`script/hassfest` dirs, `tests/__init__.py` chain, exported component
appended to `homeassistant.components.__path__` via a `-p` plugin, run from
the tree's cwd so pytest-homeassistant loads no `custom_components`):
**24 passed** (19 flow + 5 switch), `4 snapshots passed`,
`PROOF custom_components in sys.modules: False`,
`PROOF component __file__: /private/tmp/p22b-exp/homeassistant/components/loxone_miniserver/__init__.py`.
The switch tests therefore run the exported code through the core spelling.

## Gates (all `uv run --frozen`, all run in this session)

- `pytest -q -p no:cacheprovider tests_core` → **25 passed** (was 20)
- `pytest -q -p no:cacheprovider tests/platforms/test_switch.py` → **27 passed** (source suite intact)
- `pytest -q -p no:cacheprovider` (full, regenerates `coverage.json`) → **2431 passed, 7 skipped** in 8:02
- `python scripts/check_coverage.py` → **Coverage gate passed for 71 modules**
- `mypy` → **Success: no issues found in 230 source files**
- `ruff check` → **All checks passed!**; `ruff format --check` → **300 files already formatted**
- `python scripts/build_custom.py --check` → **current**
- `python scripts/export_core.py --pr 1` → exit 0, **"20 component files, 5 test files"**, lists `test_switch.py` + `snapshots/test_switch.ambr`; the `test_switch.py`-citing rules (`entity-event-setup`, `entity-unique-id`, `has-entity-name`, `action-exceptions`, `entity-unavailable`, `entity-translations`) no longer warn — remaining warnings name only `test_init.py` rules of later packages; submission still NOT READY (expected until P.22c+)
- prek hooks ran on `8381f1c` and passed (fast pytest subset, mypy, ruff, gitleaks, protected files, trailer check). `prek run --all-files` was not run separately: not in this brief's gate list.

## Notes

- New English strings needing nl/de/cs review: none (tests only).
- Proposed owner patches: none.
- The `snapshot_platform` of this plugin version insists on one entity domain
  per entry, so `fake_miniserver(platforms=[Platform.SWITCH])` restricts the
  forwarded platforms exactly like the source fixture's `platforms=`; in a
  core checkout PR 1's `PLATFORMS` is `(SWITCH,)` already and the patch is a
  no-op there.
- `docs/rework/reports/WP-P.21.md` and `scripts/export_core.py` were not
  opened or grepped, per the brief.
- No live checks: no hardware semantics are asserted here beyond what the
  source suite already encoded.
