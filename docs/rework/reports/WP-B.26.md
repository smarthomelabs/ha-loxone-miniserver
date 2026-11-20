# WP-B.26 — Unsupported controls visible, selective import, generated support page

Branch `wp/B.26-unsupported-selective-import` on `cc5a118` (WP-B.28 merge).
Round 1 was 3 feature commits plus report `aff1e6d`; review round 1 (FIX-FIRST,
`~/github/wt/B.26/B.26-review.md`) listed 9 fix items, each fixed in its own
commit — see §7. Library `../aioloxone` untouched, detached at `b9b5ac2a`
(= main, ref-checked). Nothing pushed; merge and PR are the owner's. Both runs
were solo (no lanes): everything finished and verified in-session.

## 1. What changed

| File | Change |
| --- | --- |
| `custom_components/loxone_miniserver/registry.py` | `type_unsupported_controls` (visualised, non-empty type, no row lists it) — the type-level rule the sensors and the page share; optional `live_checks` / `notes` fields on `ControlSchema` that the generated page reads (no row populates them yet). |
| `custom_components/loxone_miniserver/unsupported.py` | The unsupported sensor: one `SensorEntity` per unsupported control, disabled by default, DIAGNOSTIC, state = the Loxone type string, attributes = state *names* only, unique id `<uuidAction>-unsupported`, device named for its own control; `async_setup_unsupported` (one debug line per type, no repair issue, devices only when the sensor platform is loaded, stale sweep on reload); `async_update_unsupported_debug(structure)` returns the debug section (count, state names, shape-only snippet per type) for WP-B.29 to embed; the snippet's redaction is **local** — every value becomes its JSON type name and only schema-shaped details keys survive (`_SCHEMA_KEY`, since `cef365f`) — and the finished payload then passes the library's `redacted_payload` as a backstop. |
| `custom_components/loxone_miniserver/selective.py` | New: parsing of the `excluded` option (`{"rooms": […], "types": […], "controls": […]}`), `is_excluded` / `control_excluded` (room, type, single control, sub-controls follow their parent's room), `preview` (rooms/types/controls with the entity count each is worth, the always-built unsupported sensor included), `select_options` / `control_options` for the flow. |
| `custom_components/loxone_miniserver/options_flow.py` | `import` + `import_controls` steps (menu entry "Controls to import"): multi-selects labelled with the preview counts, one save on the second page, stored under `excluded`; defaults are the stored set intersected with what the step offers, and stored values the step does not offer are merged back verbatim on submit, so submitting the page as shown never loses a stored decision — behaviour the three flow tests of `6982556` pin, not an intent. |
| `custom_components/loxone_miniserver/platform_setup.py` | `_unplanned_reason` gate: an excluded control plans as `Unplanned.NOT_WANTED`, so the existing plan-and-sweep removes its entities and emptied devices on options reload. |
| `custom_components/loxone_miniserver/entry.py` | `await unsupported.async_setup_unsupported(hass, entry)` after the platforms are forwarded and updates started. |
| `strings/en/unsupported.json`, `icons/unsupported.json` | Hand-written fragments: entity name `unsupported_control` with `{type}`, attributes, flow step/field strings, sensor icon. |
| `strings.json`, `translations/en.json`, `icons.json` | Regenerated (`scripts/build_strings.py`). |
| `custom_components/loxone_miniserver/climate.py` | Round 2 (`9a6d00b`): a `nothing_built` row marking the four daytimer types (`Daytimer`, `IRCDaytimer`, `IRCV2Daytimer`, `PoolDaytimer`) **known** — `climate.md` intro gives them no entity, so they never grow a sensor and never land on the Unsupported table; `custom_components/loxone_miniserver/energy.py` points its two existing rows at the shared sentinel. |
| `tests/fixtures/controls/B.26.json` | Synthetic overlay: `Sauna` (`…d801`, unknown type with details), `MyFutureType` (`…d811`, unknown to the library too) and a `type: ""` helper (`…d821`, *do not visualise*). (The round-1 text here claimed a `Radio` probe `…d831`: no such fixture control exists — the "known type that builds nothing" case is an empty `Radio` built inline in `test_the_type_level_rule_excludes_supported_types_the_plan_flags`.) |
| `tests/unsupported/test_unsupported.py` | 10 tests: sensors built/disabled/DIAGNOSTIC, unique ids and device naming, the type-less helper gets no sensor and no device, one debug line per type and *no* repair issue, the debug section (counts, state names, snippets), snippet shape-only / key-filtered / library-hook spy, the type-level rule skipping known-but-never-built types, the frozen description shape. (The round-1 text here listed "exclusion removes sensors" and "sweep on structure change": exclusion-removal is pinned in `tests/selective/test_selective.py`, not this file, and no structure-change sweep test exists anywhere — this branch has no `StructureChanged` path, §5.) |
| `tests/unsupported/test_spec_consumed_types.py` | Round 2 (`9a6d00b`), 3 tests: the B.9 room controller's `IRCV2Daytimer` sub-control grows no `-unsupported` sensor; no daytimer type — sub-control or standalone — is listed unsupported; the page's Unsupported table has no daytimer row. |
| `tests/selective/test_selective.py`, `tests/selective/test_options_flow.py` | 15 tests: exclusion parsing and room/type/control rules, the parent-room fallback on a **real** sub-control (B.6 circuit, `4631fa8`), preview counts equal what the entity registry holds and respect the entry's other options (`a72989b`), room out and back with devices, the two flow pages with counts, save and clear through the real flow, and the three stored-decision cases of `6982556`. |
| `tests/config_flow/test_options.py`, `tests/config_flow/test_extension_points.py` | Menu now `entities / areas / import`; the extension-point tests walk the new `import` step (and submit its second page). (Round-1 text claimed the counts "gained the always-built unsupported sensor": the diff only extends the step lists — the asserted field sets are unchanged.) |
| `scripts/gen_supported.py` | New generator: crosses `aioloxone`'s `CONTROL_TYPES` with the registry rows → `docs/supported-controls.md`; since-version, evidence (D/O/I), live-check ids and notes read from the row; types whose every row is `registry.nothing_built` render `(none in 1.0)` and are counted apart from the types that build; `--check` mode. |
| `docs/supported-controls.md` | Generated page: 56 rows for the 56 library types — 47 supported (**41 build entities, 6 build none in 1.0**) and **9 unsupported**; the "block newer than the integration" and alias behaviour in prose sections. |
| `tests/docs/test_supported_page.py` | 7 tests: committed page == current tree rendered, tables partition the types, a registry row moves its type across the sections, `--check` exit codes against a tampered copy (`a72989b`), nothing-built rows say `(none in 1.0)` not `(main entity)`, the headline counts are recounted from the registry, the card's Evidence (D/O/I) column is present. (Round-1 text called the fourth test a check that "the unknown-type statement holds" — it was the tautology review 7 flagged, since replaced.) |
| `docs/integration.md` | Links the page under Supported functionality; describes the Controls to import step and the diagnostic sensor. |
| `CHANGELOG.md` | One prose `Added` entry under `## Unreleased`. |
| `scripts/gen_entity_names.py`, `tests/fixtures/controls/parity.json`, `tests/snapshots/entity_names.json`, `tests/test_unique_ids.py`, `tests/parity/README.md` | Parity house gains one `MyFutureType` block; the frozen identity list gains `sensor.hallway_future_thing_unsupported_myfuturetype` (disabled, original name "Unsupported MyFutureType") and `test_unique_ids.py` freezes the `<uuidAction>-unsupported` id as an independently spelled case. Since `a03afa7` the record's `source` and the parity README mark the display **words** a B.26 choice awaiting the owner (§7, owner question). |

```
Round 1: 82d2c77 unsupported: visible unknown types and selective import
         94d05c0 docs: generated supported-controls page and its user docs
         d0fccf8 parity: the unsupported sensor in the frozen identity list
         aff1e6d docs(rework): WP-B.26 report - verification, non-vacuity, deviations
Round 2: 9a6d00b fix(climate): the daytimer types are known and build nothing
         6982556 fix(options): the import step never rejects its own defaults
         eefdbe2 docs: no diagnostics download before WP-B.29 ships
         cef365f fix(unsupported): shape-only keys, and the redaction is called what it is
         9780e3d fix(docs-page): nothing-built rows, recounted headline, evidence column
         4631fa8 test(selective): the parent-room fallback on a real sub-control
         a72989b test: the check command and the preview's option sensitivity
         a03afa7 test(parity): mark the -unsupported display words as a B.26 choice
         09f41ef test(selective): the counts comment says house six and overlay two
```

(plus this report commit; `git log --oneline cc5a118..`)

## 2. Verification

Every command run in this session on the **round-1 tree** (`cc5a118..aff1e6d`),
with what it printed — the equivalent table for the final tree is §7's last
block:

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

`selective.py` stands at 94.70 % (98/98 statements): round 1's two uncovered
lines were the `planned_rows` helper — dead code with no caller (grep across
`custom_components`, `tests` and `scripts` found only its definition),
removed in round 2 (`20f2da2`); what remains are seven partial branches, the
defensive `room is not None` / `control.type` guards inside `preview`. Every
flow file stays at the enforced 100 %.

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

Test names are those of the run; `eefdbe2` later renamed
`test_the_diagnostics_section_lists_types_with_counts_and_snippets` to
`test_the_debug_section_…` (no diagnostics download exists yet, §7 item 3).
Round-2 proofs (each with `prove_nonvacuous.sh`, real failing lines in §7).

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
keys and value-type names only, produced by the local shape reduction with
the library hook as backstop):

```json
{"detail_shape":{"history":["number"],"limits":{"max":"number","min":"number"},"maxTemp":"number","mode":"str","name":"str"},"state_names":["active","temp"],"type":"Sauna"}
```

Generated page: **56 rows** for the 56 library types — 47 supported (41 build
entities, 6 build none in 1.0) and 9 unsupported.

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
2. **Evidence (D/O/I) column** — resolved in round 2 (`9780e3d`): the page now
   carries the card's column, fed by a new optional `ControlSchema.evidence`
   field; no row's owning package has filled it yet, so every cell shows `-`.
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
6. **No hardware step is required for this package** — nothing here depends on
   unobserved behaviour (§4), so no `LIVE-CHECKS.md` entry was added.
7. **Owner question (round 2, review 1):** a *standalone* `Daytimer` block is
   visible in the Loxone tree but the spec sentence only says it "contributes
   no entity in 1.0". The four daytimer types are now marked known (no
   `-unsupported` sensor, page says "(none in 1.0)"). If you want the
   standalone daytimer's schedule *visible* in Home Assistant, that is a new
   feature (a schedule sensor or a climate-service call), not a B.26 fix —
   say the word and it becomes a card.
8. **Owner question (round 2, review 8):** the `-unsupported` sensor's display
   words are **"Unsupported {type}"** — not from a spec row (`sensor.md` §8.1
   freezes the id and the sensor, not the wording). Marked as a B.26 choice in
   the parity record and `tests/parity/README.md`; change it before the first
   release or it freezes with the name.

## 7. Review round 2

Review round 1 (FIX-FIRST) listed 10 findings; 9 needed work (the 10th is the
report-text fix, item 9 below). One commit per item; every code/test item was
proved by making a new test fail against the pre-fix tree first — the real
failing line is quoted below, copied from the pytest output of that run.

| # | Item (review n) | Change | Commit | Real failing line before the fix |
| --- | --- | --- | --- | --- |
| 1 | Daytimer sub-controls must not be "unsupported" (HIGH) | Daytimer family (`Daytimer`, `IRCDaytimer`, `IRCV2Daytimer`, `PoolDaytimer`) marked known via a `climate.py` row with the shared `registry.nothing_built` exclude (the mechanism `energy.py` already used); page regenerated; 3 new tests | `9a6d00b` | `assert not ['00000000-0000-0000-000000000000e912-unsupported']` (B.9 Bath schedule); also `assert ['IRCV2Daytim...PoolDaytimer'] == []` and ``assert '| `Daytimer` |' not in …`` (page) |
| 2 | Import step rejected its own defaults (MEDIUM-HIGH) | Defaults = stored ∩ offered; on submit the stored values the step does not offer are merged back verbatim per part; 3 new flow tests pin (a) control-survives-room-exclusion, (b) not-loaded entry, (c) values that left the structure | `6982556` | `assert ['00000000-00...00000000d801'] == []` (a: default must be empty, held the hidden control); `…0102'] == []` (b); `…0199'] == []` (c) |
| 3 | No diagnostics download exists (MEDIUM) | CHANGELOG, `docs/integration.md`, the generator's Unsupported text and the `unsupported.py` docstrings now say what exists (one debug line per type) and label the snippet section as what WP-B.29 will embed; test renamed to `test_the_debug_section_…` | `eefdbe2` | docs only |
| 4 | Snippet copied free-form details keys (MEDIUM) | `_SCHEMA_KEY = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,39}")` — only schema-shaped keys survive, every other key collapses to the fixed `<key>`; wording now says plainly the shape reduction is **local redaction** and `redacted_payload` is a backstop (chosen over bending the hook: it refuses raw `details` by design, CG-G10-6 rule 3) | `cef365f` | `assert '0f1e2d3c' not in '{"detail_shape":{"0f1e2d3c-1234-…'` |
| 5 | Page lied about nothing-built types; evidence column missing (MEDIUM-LOW) | `nothing_built` rows render `(none in 1.0)`; headline recounting **41 build / 6 none in 1.0 / 9 unsupported** of 56; card's `Evidence (D/O/I)` column added between Since and Open live checks (all cells `-` — no package fills `ControlSchema.evidence` yet) | `9780e3d` | `assert '(none in 1.0)' in '\| \`EnergyManager\` \| sensor \| (main entity) \| 0.1.0 \| - \| - \|'`; headline `assert 'of the **56** library control types, **41** build' in …` |
| 6 | Vacuous sub-control test (LOW-MEDIUM) | Test now uses the B.6 overlay's real circuit "Hall Spots" (`…c101/AI1`, no room of its own, parent in the Hallway); removing the parent-room fallback fails it | `4631fa8` | with the fallback removed: `E AssertionError: assert False is True` — `prove_nonvacuous.sh`: "Non-vacuous: … fails with nv6-no-parent-room.patch applied (1 failed …), passes without it" |
| 7 | Tautological page test; preview ignored options (LOW) | `test_the_check_command_fails_on_a_tampered_page` runs `main()` with `--check` on a temp copy: exit 0 committed, exit 1 tampered; `test_the_preview_counts_what_this_entrys_options_build` asserts circuits count 0 with `generate_lightcontroller_subcontrols` off, 1 each on | `a72989b` | nv7a (`--check` always returns 0): `E assert 0 == 1`; nv7b (preview passes `options=None`): `E assert 0 == 1` — both "Non-vacuous" per `prove_nonvacuous.sh` |
| 8 | "Unsupported {type}" wording is not spec-quoted (LOW) | Parity `Rule` source gains "; name: B.26 choice, owner to confirm"; `tests/parity/README.md` says the words are open (unique id untouched, still frozen); owner question §6.8 | `a03afa7` | docs only |
| 9 | Report claims not in the tree (LOW) | All six review-10 bullets fixed in §1 (no `d831` fixture, real test lists, extension-point diff is step-lists only, docs-test description, tested-decision wording), `test_options_flow.py` count comment corrected, counts recounted from output | `09f41ef` + this commit | docs only |

Item 3, the dead-code question: `async_update_unsupported_debug` keeps
returning the section because **tests consume it** —
`test_the_debug_section_lists_types_with_counts_and_snippets` and the two
snippet tests pin its shape for WP-B.29; entry.py calls it for the debug
lines. B.29 should embed that section when it adds the diagnostics download.

Item 1, the spec sweep (every "no entity" sentence in `docs/spec/entities/`,
and what became of each type):

* `climate.md` — "**Daytimer sub-controls create no entity.** A room
  controller's schedule blocks (`IRCV2Daytimer`, and the legacy
  `IRCDaytimer`) … A standalone daytimer block contributes no entity in 1.0
  either." → the four types marked known (item 1).
* `alarm_control_panel.md` — "| `AalSmartAlarm` | **no entity** |". Needs no
  row: `AalSmartAlarm` is **not a library type** (absent from
  `CONTROL_TYPES`), so the page never lists it and a real block behaves like
  any type newer than the library (generic control, diagnostic sensor only,
  per the page's blanket sentence). The spec row forbids a *panel* entity,
  and none is built. If the library ever registers the type, that package
  must mark it known.
* `light.md` — standalone `ColorPickerV2` "no entity source exists for it
  outside a controller". No row needed: the type has registry rows (circuits
  of a `LightControllerV2`), so it is known at type level; the sentence is
  instance-level behaviour, already given by the rows' parent predicate.
* `lock.md` — "`lock.py` … contributes no entities": a statement about the
  lock **platform** stub, not a control type; nothing to mark.
* `weather.md` — "No entity at all when the `weatherServer` section is
  absent": the weather entity is a Miniserver setting with no `uuidAction`,
  not a control; outside the registry and B.26's rule.
* `select.md` — intercom play answer "Excluded from 1.0: no entity, no id":
  a feature-level exclusion of one proposed select; `IntercomV2` is a known
  type building its own entities.
* `camera.md` §("worse than no entity"), `image.md` ("an intercom that stores
  no pictures gets no entity"), `media_player.md`, `number.md` ("Missing
  limits mean no entity plus one log line"), `sensor.md` (line 440) — all
  **instance-level conditions** on types that have rows; none is a type-level
  "no entity" claim, none changes the unsupported rule.

Daytimer arithmetic on the page: unsupported 13 → **9**, supported 43 → **47**
(41 building + 6 building none: `EnergyManager`, `EnergyFlowMonitor` and the
four daytimers).

Round-2 cleanup beyond the items: `selective.planned_rows` (added by `82d2c77`,
never called by anything — `20f2da2`).

### Final verification (every command foreground, final code tree `20f2da2`)

The commit below changes only this report text; all commands ran on the tree
of `20f2da2` afterwards. Last line of each, as printed:

| Command | Last line |
| --- | --- |
| `uv sync --frozen` | `Checked 135 packages in 3ms` |
| `uv run --frozen pytest -q` | `1458 passed, 10 skipped, 7 warnings in 233.78s (0:03:53)` (`452 snapshots passed`) |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `132 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 133 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 48 modules.` (`options_flow.py 100.00 79/79`, `registry.py 100.00 55/55`, `unsupported.py 97.28 113/115`, `selective.py 94.70 98/98`) |
| `uv run --frozen prek run --all-files` | 18 hooks `Passed`, none failed |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/wt/B.26/aioloxone at b9b5ac2a… == …/github/aioloxone@main` |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `1458 passed, 10 skipped, 8 warnings in 231.07s (0:03:51)` (`452 snapshots passed`, HA 2026.11.0 floor, aioloxone from source) |
| `~/Library/Caches/pyloxone/pytest-ha2026.9` | not run — below the hacs.json floor (2026.11.0) |
| `PYTHONPATH=… ~/Library/Caches/pyloxone/pytest-ha2026.11b` | not run — that owner venv cannot collect this suite: `ModuleNotFoundError: No module named 'turbojpeg'` (env gap, unchanged known item; CI's beta row installs for real) |

Round 1 gained 11 tests (1447 → 1458): 3 spec-consumed-type, 3 stored-decision
flow, 1 snippet key-filter, 1 real sub-control, 1 preview-options, 3 docs-page
(net of the replaced tautology).

## Integrator fixes at merge

Review round 2 (`~/github/wt/B.26/B.26-review-r2.md`, MERGE-WITH-FIXES):

| Item | Change | Failing line before the fix |
|---|---|---|
| r2-1 | A details key holding a run of eight or more hex characters with a digit (a dash-less uuid or serial) becomes `<key>` too (`_HEX_RUN`); the docstrings and this report now say plainly that a single identifier-like word (`Kitchen`, `LivingRoom`) passes by design. | `E AssertionError: a1b2c3d4` in `tests/unsupported/test_unsupported.py::test_details_keys_that_are_not_schema_keys_never_reach_the_snippet` |
| r2-2 | CHANGELOG: the debug line names the type and the control count (what the log call prints), not the state names. | docs only |
| r2-3 | No user-facing text points at a future diagnostics download or names WP-B.29: CHANGELOG, `docs/integration.md`, the generator text (page regenerated) and the debug log line. | docs only |

Open: r2-4 (nit) — test 2(a) could also assert that re-including the room shows the control ticked again; the reviewer confirmed the behaviour on real hass.
