# WP-B.26 — Unsupported controls visible, selective import, generated support page

Branch `wp/B.26-unsupported-selective-import` on `cc5a118` (WP-B.28 merge);
final state = 3 feature commits plus this report commit. Library
`../aioloxone` untouched, detached at `b9b5ac2a` (= main, ref-checked).
Nothing pushed; merge and PR are the owner's. This run was solo (no lanes):
the `@fixer` dispatched in an earlier turn was killed mid-work and everything
was finished and verified in this session.

## 1. What changed

| File | Change |
| --- | --- |
| `custom_components/loxone_miniserver/registry.py` | `type_unsupported_controls` (visualised, non-empty type, no row lists it) — the type-level rule the sensors and the page share; optional `live_checks` / `notes` fields on `ControlSchema` that the generated page reads (no row populates them yet). |
| `custom_components/loxone_miniserver/unsupported.py` | The unsupported sensor: one `SensorEntity` per unsupported control, disabled by default, DIAGNOSTIC, state = the Loxone type string, attributes = state *names* only, unique id `<uuidAction>-unsupported`, device named for its own control; `async_setup_unsupported` (one debug line per type, no repair issue, devices only when the sensor platform is loaded, stale sweep on reload); `async_update_unsupported_debug(structure)` returns the diagnostics section (count, state names, shape-only snippet per type) for WP-B.29 to embed; the snippet goes through the library's `redacted_payload` hook, no local redaction list. |
| `custom_components/loxone_miniserver/selective.py` | New: parsing of the `excluded` option (`{"rooms": […], "types": […], "controls": […]}`), `is_excluded` / `control_excluded` (room, type, single control, sub-controls follow their parent's room), `preview` (rooms/types/controls with the entity count each is worth, the always-built unsupported sensor included), `select_options` / `control_options` for the flow. |
| `custom_components/loxone_miniserver/options_flow.py` | `import` + `import_controls` steps (menu entry "Controls to import"): multi-selects labelled with the preview counts, one save on the second page, stored under `excluded`; empty lists while the entry is not loaded cannot lose a stored decision. |
| `custom_components/loxone_miniserver/platform_setup.py` | `_unplanned_reason` gate: an excluded control plans as `Unplanned.NOT_WANTED`, so the existing plan-and-sweep removes its entities and emptied devices on options reload. |
| `custom_components/loxone_miniserver/entry.py` | `await unsupported.async_setup_unsupported(hass, entry)` after the platforms are forwarded and updates started. |
| `strings/en/unsupported.json`, `icons/unsupported.json` | Hand-written fragments: entity name `unsupported_control` with `{type}`, attributes, flow step/field strings, sensor icon. |
| `strings.json`, `translations/en.json`, `icons.json` | Regenerated (`scripts/build_strings.py`). |
| `tests/fixtures/controls/B.26.json` | Synthetic overlay: `Sauna` (`…d801`, unknown type with details), `MyFutureType` (`…d811`, unknown to the library too), a `type: ""` helper (`…d821`), a `Radio` probe (`…d831`, known type that builds nothing). |
| `tests/unsupported/test_unsupported.py` | 9 tests: sensors built/disabled/DIAGNOSTIC, unique ids, device naming and the no-device type-less helper, snippet shape-only and through the library hook, diagnostics section, one debug line per type and *no* repair issue, exclusion removes sensors, sweep on structure change. |
| `tests/selective/test_selective.py`, `tests/selective/test_options_flow.py` | 11 tests: exclusion parsing and room/type/control/sub-control rules, preview counts equal what the entity registry holds, room out and back with devices, the two flow pages with counts, save and clear through the real flow. |
| `tests/config_flow/test_options.py`, `tests/config_flow/test_extension_points.py` | Menu now `entities / areas / import`; the always-built unsupported sensor in the counts the extension-point tests assert. |
| `scripts/gen_supported.py` | New generator: crosses `aioloxone`'s `CONTROL_TYPES` with the registry rows → `docs/supported-controls.md`; since-version, live-check ids and notes read from the row; `--check` mode. |
| `docs/supported-controls.md` | Generated page: 56 table rows — 43 supported, 13 unsupported; the "block newer than the integration" and alias behaviour in prose sections. |
| `tests/docs/test_supported_page.py` | 4 tests: committed page == current tree rendered, tables partition the types, no type lost between sections, the unknown-type statement holds. |
| `docs/integration.md` | Links the page under Supported functionality; describes the Controls to import step and the diagnostic sensor. |
| `CHANGELOG.md` | One prose `Added` entry under `## Unreleased`. |
| `scripts/gen_entity_names.py`, `tests/fixtures/controls/parity.json`, `tests/snapshots/entity_names.json`, `tests/test_unique_ids.py`, `tests/parity/README.md` | Parity house gains one `MyFutureType` block; the frozen identity list gains `sensor.hallway_future_thing_unsupported_myfuturetype` (disabled, original name "Unsupported MyFutureType") and `test_unique_ids.py` freezes the `<uuidAction>-unsupported` id as an independently spelled case. |

```
d0fccf8 parity: the unsupported sensor in the frozen identity list
94d05c0 docs: generated supported-controls page and its user docs
82d2c77 unsupported: visible unknown types and selective import
```

(plus this report commit; `git log --oneline cc5a118..`)

## 2. Verification

Every command run in this session, with what it printed:

| Command | Result |
| --- | --- |
| `uv sync --frozen` | pass — `Checked 135 packages in 3ms` |
| `uv run --frozen pytest -q` | pass — `1447 passed, 10 skipped`, `452 snapshots passed` |
| `uv run --frozen ruff check .` / `ruff format --check .` | pass — `All checks passed!` / `131 files already formatted` |
| `uv run --frozen mypy` | pass — `Success: no issues found in 132 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | pass — `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | pass — `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | pass — `entity_names.json is up to date` |
| `uv run --frozen python scripts/check_coverage.py --report` | pass — `options_flow.py 100.00 (76/76)`, `registry.py 100.00 (52/52)`, `unsupported.py 97.22 (110/112)`, `selective.py 91.85 (98/101)`; `Coverage gate passed for 48 modules` (per-module >95 % gate is off until WP-B.30; the four 100 % files are enforced, `diagnostics.py` todo) |
| `uv run --frozen prek run --all-files` | pass — every hook Passed (run on the final code tree; each commit additionally ran the hooks on its staged content) |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | pass — `OK: aioloxone resolves to …/wt/B.26/aioloxone at b9b5ac2a… == …/github/aioloxone@main` |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | pass — `1447 passed, 10 skipped`, `452 snapshots passed` (HA 2026.11.0 floor, aioloxone from source) |
| `~/Library/Caches/pyloxone/pytest-ha2026.9` | skipped: below floor (hacs.json floor is 2026.11.0) |
| `~/Library/Caches/pyloxone/pytest-ha2026.11b` | not run — the 0.1.3-beta plugin wrapper exits with no output on HA 2026.11 (known gap, `docs/development.md`); CI's beta row installs for real |

The `selective.py` 91.85 % is 3 uncovered branch lines (defensive `None`
room/type paths); every flow file stays at the enforced 100 %.

## 3. Non-vacuity

Each defect was reintroduced, the named tests failed, then the mutation was
reverted and the subset went green again (`prove_nonvacuous.sh` pattern, run
inline because the tree was mid-commit):

| Defect reintroduced | Tests that failed |
| --- | --- |
| registry rule includes `type == ""` helpers | `test_the_unsupported_controls_get_one_disabled_diagnostic_sensor_each`, `test_the_sensor_sits_on_the_controls_own_device`, `test_the_diagnostics_section_lists_types_with_counts_and_snippets` |
| snippet carries the control's room name | `test_the_snippet_is_shape_only_and_carries_no_project_text`, `test_the_snippet_goes_through_the_library_hook` |
| `platform_setup` ignores the exclusion set | `test_the_import_pages_offer_rooms_types_and_controls_with_counts`, `test_excluding_a_room_removes_its_entities_and_devices_and_adds_them_back` |
| a repair issue is created for unsupported controls | `test_one_debug_line_per_type_and_no_repair_issue` |
| one-word hand edit of the generated page | `test_the_committed_page_is_the_current_tree_rendered` |
| sensor wiring back to per-instance `plan.unmatched` | `tests/platforms/test_sensor.py::test_snapshot` (Radio / WindowMonitor / LightControllerV2 grow sensors) |
| preview drops the always-built unsupported count | `test_the_import_pages_offer_rooms_types_and_controls_with_counts`, `test_the_preview_counts_are_what_the_entity_registry_holds` |

The first NV5 and NV6 attempts silently no-opped (the page lists no `Sauna`
row; the mutation string missed the wiring path) — both were redone until they
actually failed, as recorded above.

## 4. Evidence

- [D] Structure File v17 p. 15: an empty type string marks a *do not
  visualise* helper — such controls are skipped silently and grow no sensor
  (pinned by the first NV row; the library itself reports them
  `visualised=False`, so the rule guards on the non-empty type as well).
- [D] R4 §3.8 (tolerate blocks newer than the integration): a type string
  the library does not register behaves exactly like an unsupported type —
  stated on the page, tested with the `MyFutureType` blocks.
- [D] D18 (owner decision, prompt README §5): **nothing is excluded by
  default** — the `excluded` key is simply absent until the owner saves the
  import step; opening the step and saving without touching anything changes
  nothing.
- [O]/[I]: none needed. Nothing in this package depends on unobserved
  hardware behaviour: the sensor state is the type string read from the
  structure file, never a runtime value, and no state is inferred from a
  command. **No `LIVE-CHECKS.md` entries were added.** `ControlSchema.live_checks`
  exists so future rows can carry their LC ids into the page; no row
  populates it or `notes` yet (the page renders `-`).

Card extras: sample redacted snippet (synthetic fixture `Sauna` block,
keys and value-type names only, produced through the library's
`redacted_payload`):

```json
{"detail_shape":{"history":["number"],"limits":{"max":"number","min":"number"},"maxTemp":"number","mode":"str","name":"str"},"state_names":["active","temp"],"type":"Sauna"}
```

Generated page: **56 table rows** (43 supported, 13 unsupported) of 56
library types.

## 5. State of the branches this package was told to assume

- **WP-B.25 is not merged**: `dynamic.py` is still the 35-line WP-B.3 stub.
  The exclusion check therefore lives in `platform_setup._unplanned_reason`
  (plans `Unplanned.NOT_WANTED`) and removal rides the existing plan-and-sweep
  on options reload — not a `StructureChanged` path. When B.25 lands, its
  structure-change sweep gets exclusions for free because both go through
  `plan_entities`.
- **WP-B.29 is not on main**: there is no `diagnostics.py`. Nothing here
  imports it; `unsupported.async_update_unsupported_debug(structure)` returns
  the finished `unsupported` section for B.29 to embed.

## 6. Deviations from the prompt, and owner items

1. **Type-level rule instead of `unmatched_controls`.** The card suggested the
   registry's `unmatched_controls`; it is per-instance (no row *matches* this
   control) and would flag a supported type whose instance builds nothing —
   an empty `Radio`, a `WindowMonitor` whose entity is its contact list, a
   `LightControllerV2` whose circuits carry the entities — and deciding it
   re-runs a row predicate, repeating that row's own skip line. Goal 1 says
   "whose *type* has no schema", so `type_unsupported_controls` is the rule;
   sensor wiring, the diagnostics section and `preview` all use it (NV rows 6
   and 7 pin that agreement).
2. **No separate evidence (D/O/I) column** on the page: per-row live-check
   ids and notes render inside the Notes column, since no row carries
   per-type evidence yet.
3. **Commit subjects** follow `AGENTS.md` (`area: imperative summary`)
   rather than the card's `feat(...)` examples.
4. **Unsupported devices are named inside `async_setup_unsupported`**, gated
   on the sensor platform being loaded, so an entry forwarding no sensor
   platform grows no empty device (this had failed the registry/plan device
   hygiene tests when devices were named at plan time).
5. **Owner item (protected file, proposal only)** — `.github/workflows/ci.yaml`,
   meta job, "Generated files are current" step (≈ line 376, today only
   `sync-agent-files.py --check`): add
   `uv run --no-sync python scripts/gen_supported.py --check`
   to that step (or as a sibling step). Not a gap — the matrix pytest already
   runs `tests/docs/test_supported_page.py` — this is a fast-fail only.
6. Nothing is left undecided; no hardware step is required for this package.
