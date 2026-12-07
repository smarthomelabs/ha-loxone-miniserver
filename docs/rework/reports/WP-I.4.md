# WP-I.4 — a ventilation preset with no interval (integration)

Branch `wp/I.4-fan-interval-none` from `main` `ea71fc3`; library worktree
`../aioloxone` at `main` `983b240` (read-only, not edited). Role: int-builder.

The library now types `VentilationPreset.interval_seconds` as `int | None`: an
interval the structure file does not state is *unreadable*, never `0`. The
integration compared it with a number, so selecting such a preset failed with a
`TypeError` instead of the translated refusal. Fixed in the source of truth,
`integration/loxone_miniserver/fan.py`, and regenerated.

## 1. Regression test first

New fixture profile in `tests/fixtures/controls/B.10.json`: the attic
ventilation gains a fourth timer profile, *No Interval Stated*, that states no
`interval` key at all (speed 50 %, `defaultMode` 1, mode list `[1]`) — the only
way through the library to `interval_seconds is None`. Synthetic data, as the
rest of that overlay.

New test `tests/platforms/test_fan.py::test_a_profile_with_no_stated_interval_is_offered_but_refused`
(real `hass` fixture, `fan.set_preset_mode` through
`hass.services.async_call(..., blocking=True)`, the fake Miniserver): the label
is in `preset_modes`, selecting it raises `ventilation_profile_incomplete` with
`{"profile": "No Interval Stated", "detail": "interval"}`, and the fake
received no `io` write at all.

The existing inventory assertion
(`test_the_presets_are_automatic_and_the_installers_profiles`) now expects the
fourth label, so "still offered" is pinned there too.

Before the fix, on the pre-fix generated module:

```
FAILED tests/platforms/test_fan.py::test_a_profile_with_no_stated_interval_is_offered_but_refused - TypeError: '<=' not supported between instances of 'NoneType' and 'int'
1 failed, 1 passed, 37 deselected, 5 warnings in 2.28s
```

(The "offered as a preset" half passed before the fix — only the refusal was
broken — so the defect is exactly the comparison, not the offering.)

## 2. The fix

`sendable_preset` treated only a non-positive interval as missing:

```python
if preset.interval_seconds is None or preset.interval_seconds <= 0:
    missing = "interval"
```

`None` is now handled like `0`: the profile stays offered, selecting it names
`interval`, nothing is sent. The docstring says the same in words ("whose
`interval` is not a positive number — absent is `None`, never `0`").

**Audit of every other use of `interval_seconds` in `integration/`:** one place
only, `fan.py:200`. `preset_labels` and `current_preset` read `index` and
`name`; `override_seconds` is the entry option (`fan_override_duration`), not a
profile field; nothing renders or compares a profile interval anywhere else
(`grep -rn interval integration custom` leaves only unrelated poll/override/link
intervals). No sensor, diagnostics or repair surface exposes it.

`custom_components/loxone_miniserver/fan.py` regenerated with
`scripts/build_custom.py`; only that file changed.

## 3. Snapshot

`uv run --frozen pytest tests/platforms/test_fan.py --snapshot-update` — two
lines added, both explained:

- `test_every_fan_entity[fan.hallway_attic_ventilation-entry]` and `…-state]`:
  the attic fan's `preset_modes` gains `'No Interval Stated'` after
  `'No Speed'`. Nothing else in `test_fan.ambr` moved.

## 4. Changelog and strings

One `### Fixed` bullet in `CHANGELOG.md` `## Unreleased`: a timer profile that
states no interval is no longer an internal error; the fan offers it, the
refusal names the missing interval, nothing is sent.

No new English string: the existing `exceptions.ventilation_profile_incomplete`
key and its `profile` / `detail` placeholders are reused, so nothing new needs
nl/de/cs review. `docs/integration.md` is unchanged: the documented preset
behaviour ("Automatic plus the ventilation's own timer profiles") is what the
fix restores, and the refusal is not a new user-facing promise.

## 5. Non-vacuity

Defect patch (one line, `custom_components/loxone_miniserver/fan.py`, the
generated module the test imports) applied and reverted by the skill script:

```
Non-vacuous: tests/platforms/test_fan.py::test_a_profile_with_no_stated_interval_is_offered_but_refused fails with wp-i4-defect.patch applied (1 failed, 5 warnings in 0.40s), passes without it (1 passed, 5 warnings in 0.23s).
```

`git status --short` was empty after the revert.

## 6. Gates (all run in this session, last lines)

```
$ uv run --frozen --no-sync pytest -q -p no:cacheprovider
472 snapshots passed.
2273 passed, 7 skipped, 7 warnings in 432.67s (0:07:12)

$ uv run --frozen --no-sync python scripts/check_coverage.py
Coverage gate passed for 71 modules.

$ uv run --frozen --no-sync mypy
Success: no issues found in 217 source files

$ uv run --frozen --no-sync ruff check .
All checks passed!

$ uv run --frozen --no-sync ruff format --check .
287 files already formatted

$ uv run --frozen --no-sync python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay

$ uv run --frozen --no-sync python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date

$ uv run --frozen --no-sync prek run --all-files
pytest (fast subset, no network).............................................................Passed
```

Also run, all clean: `scripts/gen_entity_names.py --check` ("entity_names.json
is up to date"), `scripts/gen_supported.py --check` ("docs/supported-controls.md
is up to date"), `scripts/gen_compat.py --check` ("docs/compatibility.md is
current") and `scripts/check-aioloxone-ref.sh` (OK: aioloxone resolves to the
library worktree at `983b2402f5f7…`, equal to the owner's `main`).

## 7. Left out / open

- No library change and no pin bump: `aioloxone` remains the local `../aioloxone`
  source at `983b240`; `manifest.json` untouched.
- No live check: the refusal is a validation of the structure file, not a
  hardware claim. The preset command itself (`setTimer/{interval}/{speed}/{mode}`)
  is unchanged and already covered by the `F#3` evidence.
- Nothing was pushed, tagged or merged; no protected path was touched.
