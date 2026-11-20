# WP-B.25 — Dynamic and stale devices, structure caching

| | |
|---|---|
| Branch | `wp/B.25-dynamic-stale-devices` |
| Base | `cc5a118` (`main` moved under the run with the WP-B.28 merge; all work was re-anchored and verified against it — the base already wired `dynamic.async_watch_structure` in `entry.py` and `devices.async_setup_control_devices`) |
| Commits (`git log --oneline main..`) | round 1: `3e6c756 feat(dynamic): …`, `0eed682 docs(rework): …`; review round 2: `9a77369`, `3979dc9`, `a702691`, `a2cacd5`, `3ec4091`, `f85516c`, `d843417` + report `e82080a`; review round 3: `8e9e917`, `3b5444c`, `5da073b` + this report — see the round sections (the branch sits on merge-base `cc5a118`; `main` itself has moved to `2d77f24`, WP-C.1) |
| Status | done; gates green on the final tree, incl. the HA 2026.11.0 floor row |

## 1. What changed (one line per file)

| File | Change |
|---|---|
| `custom_components/loxone_miniserver/structure_cache.py` | new: `StructureFileStore` over `Store(hass, 1, "<domain>.structure.<entry id>")` implementing the library `StructureStore` seam (CG-F12-7); load/save per marker, corrupt store reads as absent, never logged; `async_remove_structure_store` for `async_remove_entry` |
| `custom_components/loxone_miniserver/stale.py` | new: `structure_uuids` (every uuid token anywhere in the raw file, incl. as data, lower-cased), `leading_uuid`, `takeover_review_open`, `async_remove_stale` with `STALE_REMOVAL_MAX_SHARE = 0.5` (strictly-over guard: one warning log line, no repair issue), and `async_remove_config_entry_device` (present control refused, hub always refused) |
| `custom_components/loxone_miniserver/dynamic.py` | stubs → full watch: `async_watch_structure` (baseline + setup-time sweep), 5 s `async_call_later` debounce re-armed per event and cancelled on unload, `_async_apply_change` = rename → plan swap → area pass → gated stale sweep → one debounced entry reload when controls arrive, a kept control's plan rows move, or the extras signature of the non-control sections moves (reviews 1–2, r2-1); area pass and sweep on **every** settled pass |
| `custom_components/loxone_miniserver/entity.py` | `async_structure_updated(control)` default implementation (the card's documented one-file touch): value-guarded re-point at the re-parsed control, per-stream re-subscribe on moved state uuids, riding-entity name re-strip; entities stay `unknown` until reported (rule 7) |
| `custom_components/loxone_miniserver/devices.py` | area record store (`foundation.md` §1.4, entry-scoped `.storage/<domain>.areas.<entry id>`), `async_apply_room_areas` for the live pass, `async_seed_room_areas` as the C.3 seeding API (adopt → seed → review → cleanup) |
| `custom_components/loxone_miniserver/__init__.py` | `async_remove_config_entry_device` delegating to `stale.py` |
| `custom_components/loxone_miniserver/entry.py` | injects `structure_store=StructureFileStore(...)` into the session; `async_remove_entry` deletes the store before the kill-token session (cache off there) |
| `quality_scale.yaml`, `tests/quality_scale/ownership.json`, `docs/quality-scale.md` | `dynamic-devices` and `stale-devices` flipped to done, evidence filled |
| `tests/dynamic/` | new suite: `conftest.py` (plain house, `Deployer`, `settle`/`fire_time`, download counter) + 28 tests across `test_dynamic_devices.py`, `test_dynamic_parts.py`, `test_stale.py`, `test_stale_data.py`, `test_structure_cache.py` |
| `CHANGELOG.md`, `docs/integration.md`, `LIVE-CHECKS.md` | Unreleased entry (prose voice); "Data updates" paragraph; `LC-B.25-1` and `LC-B.25-2`, both open |

`strings.json`, `translations/`, `icons.json`: unchanged — this WP shows no new
user-facing text (the stale guard is a log line; no repair issue exists for
it), so there is nothing for a `strings/en/dynamic.json` fragment to hold.

Kept as one commit: `stale.py` is imported by `dynamic.py` and by
`__init__.py`, and `tests/dynamic/conftest.py` couples the stale tests to
`dynamic` internals, so a smaller split is not easy without intermediate
commits that fail collection or pay the full commit-hook suite each time.

## 2. Verification (final tree, everything actually run)

| Command | Result |
|---|---|
| `uv sync --frozen` + `uv run --frozen prek install` | done at setup |
| `uv run --frozen pytest -q` | **1450 passed, 10 skipped**, 452 snapshots (3:57) |
| `uv run --frozen python scripts/check_coverage.py --report` | gate exit 0; `dynamic.py` 98.16 (119/119), `stale.py` 98.02 (71/71), `structure_cache.py` 100 (26/26), `entity.py` 99.62 (203/203), `devices.py` 97.66 (95/96), `entry.py` 99.47 (150/150), `__init__.py` 100 (14/14). Sub-95 rows (`camera.py` 92.99, `event.py` 95.80) are base-state files this WP did not touch (per-module gate lands with WP-B.30) |
| `uv run --frozen ruff check .` / `ruff format --check .` / `mypy` | Passed (inside `prek`, and the commit hook) |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json` up to date (the takeover oracle is untouched) |
| `uv run --frozen prek run --all-files` | all hooks Passed |
| Floor row: `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | ref check OK (`b9b5ac2` == library `main`); **1450 passed, 10 skipped** on HA 2026.11.0 (4:01) |
| HA 2026.9 row | skipped: below floor |
| `docker run … ghcr.io/home-assistant/hassfest` | skipped: Docker not running (binary present, daemon down) — CI covers |

Device-registry calls used by this WP and none is deprecated on the floor:
`dr.async_get_device_by_identifier`, `dr.async_update_device(name=…)`,
`dr.async_update_device(area_id=…)`, `dr.async_remove_device`,
`er.async_get_entity_id`, `er.async_remove`, `ar.async_get_area_by_name`,
`ar.async_create` — verified by the green HA 2026.11.0 floor row; the
deprecated `remove_config_entry_id=` is not used here (see §5 for where it
still is).

Debounce value: `DEBOUNCE_SECONDS = 5.0`, `async_call_later`, re-armed per
event (one settled pass applies a burst), cancelled with the entry.

Cache behaviour observed (fake Miniserver, asserted on `harness.sent`):
second setup with an unchanged marker → 1 download total; moved marker →
downloads and `session.structure` carries the new document; unreadable
cache → falls back to the download; entry removal deletes the store for good.

Flake found at commit-hook time and fixed (test side): the suite's `loaded`
fixture now depends on `freezer`, so the websocket channel is created under
the frozen clock. A channel created before the freeze stamps
`last_frame_at` with the real monotonic clock and the aioloxone watchdog
then sees a gap of decades the moment `freeze_time` starts (`no frame from
the Miniserver for 1794415237 s`), closing the socket in a loop-scheduling
race under load. Real hardware has no clock switch, so this is a test
environment artefact; the library needs no change for it.

## 3. Non-vacuity evidence

`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` on the clean
committed tree, `UV_FROZEN=1`; every one of the 13 exited 0 (fails with the
defect, passes without, files hash-verified after revert):

| Defect reintroduced (production only) | Test that fails with it |
|---|---|
| skip the `added` branch (devices and entities never built) | `test_a_new_control_gets_a_device_and_its_entities` — `assert None is not None` |
| share guard `>=` instead of `>` | `test_exactly_half_stale_is_removed` — `assert not True` (exactly-half removed nothing) |
| repair issue instead of the warning line | `test_over_half_stale_removes_nothing_and_warns` — `assert 0 == 1` on captured warnings |
| hub device allowed out of the removal gate | `test_the_removal_gate_refuses_present_controls_and_the_hub_allows_leftovers` — `assert True is False` |
| structure rename overwrites `name_by_user` | `test_a_user_rename_of_the_device_survives_a_structure_rename` — `assert 'Corridor Lamp' == 'Hall Light'` |
| structure cache never attached (always download) | `test_a_restart_with_an_unchanged_marker_skips_the_download` — `assert 2 == 1` downloads |
| `async_structure_updated` returns before any work | `test_an_entity_follows_a_moved_state_uuid` — state never arrives (timeout) |
| quiet period 0 s (no debounce) | `test_the_change_waits_for_the_quiet_period` — apply lands before the window (timeout on the pending-timer wait) |
| baseline guard removed (unchanged pass re-plans) | `test_a_pass_over_an_unchanged_structure_changes_nothing` — `plan is not plan_before` |
| area pass + sweep only on a non-empty diff | `test_a_machine_placed_device_follows_its_room` — device kept no area |
| uuid comparison case-sensitive | `test_case_differences_do_not_make_objects_stale` — uppercase-id device removed |
| sweep ignores an open `takeover_review` issue | `test_the_sweep_waits_for_the_takeover_review` — taken-over object removed while review open |
| uuid pattern without the Loxone 8-4-4-16 shape | `test_the_setup_sweep_removes_objects_of_unknown_uuids` — nothing judged, nothing removed |

The first seven are the exact set the card names; the last six cover the
guards this run added or sharpened (hub refusal, debounce, baseline,
area-pass-on-every-pass, the uuid shape the fixture family uses).

## 4. Evidence

- **[D]** `jdev/sps/LoxAPPversion3` marker drives the download decision, and
  `globalStates.modifications` / `StructureChanged` is the push path — both
  are library behaviour (A.6/A.7/CG-F12-7) consumed as-is.
- **[D]** Loxone uuid shapes: the printable 8-4-4-16 form and the standard
  8-4-4-4-12 both occur (Structure File doc; both accepted in the pattern —
  defect row 13 above shows the tests really exercise the Loxone shape).
- **[D]** Takeover exemption keys on `takeover_review_<entry id>` (spec
  `foundation.md` §1.3, `storage-layout.md` §4; C.3 raises it, C.5 resolves
  it, HA removes entry-scoped issues with the entry).
- **[I]** `STALE_REMOVAL_MAX_SHARE = 0.5`, strictly-over, log-only — the
  card's own safety choice (`LC-R.5a-11` confirms on a rebuilt house).
- **[I]** The 5 s debounce width and the assumption that a Config deploy's
  events arrive inside one burst → **`LC-B.25-1`** (open).
- **[I]** `Last-Modified` stability across Miniserver restarts (a volatile
  marker would make the cache useless but never wrong) → **`LC-B.25-2`**
  (open).

Both live-check entries are drafted in `LIVE-CHECKS.md` with read-only
observations first; nothing here relies on them yet (the debounce works for
bursts of any width ≤ 5 s, wider bursts simply settle as a second pass).

## 5. Deviations from the card, and owner items

1. **Live-check ids** `LC-B.25-1`/`LC-B.25-2` instead of the card's
   `LC-I.B25-1`/`LC-I.B25-2` (this run's instructions fixed the
   `LC-B.25-<n>` form). Mapping: `LC-B.25-1` ≈ card's `LC-I.B25-2` (deploy →
   entity appears without restart), `LC-B.25-2` ≈ card's `LC-I.B25-1`
   (marker stability).
2. **`platform_setup.build_entities` does not exist.** Additions build from
   the entry plan's rows (`plan_entry` on the new structure →
   `item.schema.entity_cls(...)` → stored `add_entities` callback). Same
   semantics as the card's line, real API.
3. **`entry.py` was touched** although the card's file-disjoint list names
   only `__init__.py` and `entity.py` as outside touches: the cache store
   must be injected where the session is built, and `async_remove_entry`
   must delete it before the kill-token session. Documented in the commit.
4. **No `strings/en/dynamic.json`**: nothing to hold (§1); `strings/en/entry.json`
   untouched, as the card asks.
5. **Area pass and stale sweep run on every settled pass, not only on a
   non-empty diff** — the library `diff()` compares *resolved room uuids*,
   so a room renamed in place (the usual reorganisation) is no diff member,
   yet `foundation.md` §1.4 moves the machine-placed device anyway
   (`test_a_machine_placed_device_follows_its_room` proves it). Both passes
   are idempotent; the cost is one store read and one registry comparison
   per device.
6. **Test-side clock fix** (`loaded` depends on `freezer`) — §2's flake note.
7. **Out of scope, found here:** `platform_setup.py:249` still calls
   `dr.async_update_device(..., remove_config_entry_id=…)`, deprecated on
   the 2026.11 floor. Home Assistant's own message
   (`.venv/.../helpers/device_registry.py:4061-4076`) says the replacement
   is removal: *"a device now belongs to a single config entry and
   subentry. Move a device with `new_config_entry_id` and/or
   `new_config_subentry_id`, or remove it with `async_remove_device`"*
   (`breaks_in_ha_version="2027.8.0"`) — corrected in review round 1, my
   §5.7 first named the wrong replacement. WP-B.29 is **not** on `main`
   yet; whoever lands it should convert this call. Not touched by this WP.
8. **Owner items:** run `LC-B.25-1` and `LC-B.25-2` on the real
   Miniserver; decide the schedule for the `platform_setup.py:249` finding;
   C.3 consumes `devices.async_seed_room_areas` as its seeding API, and
   B.26 reads the `excluded` option through the same plan rows this WP
   already filters (`excluded` is read, never created, per the card).

## Review round 2 (review of `0eed682`, FIX-FIRST → all 7 findings fixed)

One commit per item, each fix preceded by a failing test proved with
`prove_nonvacuous.sh` (or the same apply/fail/revert cycle by hand), one at a
time on the clean tree:

| # | Change | Commit | Real failing line with the defect reintroduced |
|---|---|---|---|
| 1 HIGH | `_remove` deleted: live removals (diff members and leftovers alike) now go through the one gated judge `stale.async_remove_stale` — share guard + warning, takeover gate, hub never judged. Tests: empty live control list, >half removal and open-review removal each remove nothing; the one-of-many removal still removes exactly its own device and entities (`test_a_removed_control_loses_its_entities_and_device` gained a third control so its premise is 3/7, not 3/5 — assertions unchanged). Proof: revert of the diff (ungated `_remove` restored) | `9a77369` | `E AssertionError: assert None is not None` + `where None = async_get_entity_id(Platform.SWITCH, 'loxone_miniserver', '00000000-0000-0000-0000000000001001')` — in all three of `test_a_live_structure_without_any_control_removes_nothing`, `test_a_live_removal_of_more_than_half_the_judged_objects_removes_nothing`, `test_an_open_takeover_review_blocks_live_removal` |
| 2 HIGH | Adds and moved plan-row sets end in one debounced `async_schedule_reload` after the gated removal and rename pass (restart semantics as oracle, no reload loop — the reload's fresh watch baseline prevents a second schedule); `_async_add` gone; removals/renames/moved states keep the cheap live path. New real-platform tests: `test_a_deployed_overlay_lands_exactly_what_a_reload_builds` [B.11/B.13/parity] with the no-duplicates check, `test_a_kept_control_whose_type_changed_is_reconciled` (Switch → Pushbutton, read from the fixture), `test_a_pure_removal_never_reloads_the_entry`. Proof: revert of the diff (plan-rows-only add) | `3979dc9` | `E AssertionError: assert ({'00000000-0000-0000-0000000000001001'} - {'00000000-0000-0000-0000000000001001'})` (type change) and `E AssertionError: assert _Watch(...) is not _Watch(...)` (no reload scheduled) — all four tests failed with the defect |
| 3 MEDIUM | `StructureFileStore.load` catches `(HomeAssistantError, ValueError)` (covers `UnsupportedStorageVersionError`) and returns `None` for a non-dict body, naming it in one log line without content; the download rewrites the store | `a702691` | `E AssertionError: assert <ConfigEntryState.SETUP_ERROR: 'setup_error'> is <ConfigEntryState.LOADED: 'loaded'>` — in all three parametrisations of `test_a_malformed_cache_store_never_blocks_setup` (`[list]`, `[string]`, `[version-2]`) |
| 4 MEDIUM | `structure_cache` logs `structure cache hit for marker <token>` / `structure cache miss …` per load and `structure cache saved for marker <token>` per save — a `saved` line is exactly a file fetch; `LC-B.25-1` and `LC-B.25-2` rewritten to observe these lines; `dynamic.py`'s debounce comment now cites `LC-B.25-1` (grepped `LIVE-CHECKS.md`) | `a2cacd5` | `E assert False` + `where False = any(<generator object test_the_cache_names_hit_miss_and_save_without_naming_the_document…>)` (reverting the debug lines; the test also pins that no line carries document content) |
| 5 LOW | `async_remove_config_entry_device` returns `False` when `entry.state is not ConfigEntryState.LOADED` | `3ec4091` | `E AttributeError: 'MockConfigEntry' object has no attribute 'runtime_data'` (`test_the_removal_gate_refuses_without_complaining_on_an_unloaded_entry`) |
| 6 LOW | The document rides the store as its UTF-8 text: `save` stores `body.decode()`, `load` returns `document.encode()` — no parse, no re-encode of the multi-MB file on the loop; `json` import gone | `f85516c` | `E At index 0 diff: b'{"Controls": {"a": 1}}' != b'{\n  "Controls": {\n    "a": 1\n  }\n}'` (`test_the_round_trip_returns_the_very_bytes_that_went_in`) |
| 7 LOW | CHANGELOG and `docs/integration.md` describe the review-1/2 behaviour (quiet self-reload for arrivals, gated removals on both paths); the sweep's always-true `device.config_entry_id == entry.entry_id` check dropped with a comment (no behaviour change — devices were listed through this entry, one entry per device on 2026.11); report §5.7 and the header commit count corrected in this commit | `d843417` + this report | docs only (the check drop is behaviour-preserving; existing sweep tests cover the removal) |

### Deviation notes from round 2

- Review 1 offered (a) drop `_remove` and let the sweep judge, or (b) gate
  `_remove`. Taken (a): one shared function, no copy, and the takeover gate and
  share warning cover diff removals and leftovers alike.
- Review 2's "simplest correct route" (reload) taken over the reconcile
  alternative, as directed.
- Round 1's §2 "cache behaviour observed" sentence (parsed dict stored) is
  superseded by round 2 item 6: the text rides the store.

### Verification after the last round 2 commit (final tree, each run in the foreground)

| Command | Last line |
|---|---|
| `uv run --frozen pytest -q` | `1464 passed, 10 skipped, 7 warnings in 230.16s (0:03:50)` |
| `uv run --frozen python scripts/check_coverage.py --report` | gate exit 0; `dynamic.py 100.00 (85/85)`, `stale.py 99.03 (73/73)`, `structure_cache.py 100.00 (38/38)`, `entity.py 99.62 (203/203)`, `devices.py 98.44 (95/96)`, `entry.py 99.47 (150/150)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `134 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 135 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen prek run --all-files` | all 18 hooks `Passed` |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `OK: aioloxone resolves to …/wt/B.25/aioloxone at b9b5ac2… == …@main` / `1464 passed, 10 skipped, 8 warnings in 232.54s (0:03:52)` |
| HA 2026.9 row | skipped: below floor |
| `docker run … ghcr.io/home-assistant/hassfest` | skipped: Docker not running — CI covers |

## Review round 3 (review of `e82080a`, MERGE-WITH-FIXES → all 3 findings fixed)

| # | Change | Commit | Real failing line with the defect reintroduced |
|---|---|---|---|
| 1 MEDIUM | Reload trigger extended: `_extras_signature(structure)` = `(weather_server is not None, "notifications" in global_states.states, frozenset(contact uuids of monitored_contacts), frozenset(MessageCenter uuid_action with changed_state_uuid))`; a settled pass reloads once when it differs between baseline and new structure. New test `test_a_deployed_structure_section_lands_exactly_what_a_reload_builds` [weatherServer / notifications] on every real platform: the section deploys live, the watch object is replaced (reload), live == reload, and the built row is present (`…-loxone_weather` / the notifications uuid). Proof: revert of the diff (no signature comparison) | `8e9e917` | `E AssertionError: assert _Watch(baseline=Structure(last_modified='2026-05-01 00:00:01', …)) is not _Watch(…)` — in both parametrisations (`[weatherServer]`, `[notifications]`) |
| 2 LOW | `structure_cache.py` load line renamed `structure cache hit …` → `structure cache loaded for marker …` (the library calls `load()` *before* comparing markers, so the old line did not mean "no fetch"); `LIVE-CHECKS.md` reworded in both named places: a fetch is exactly a `saved` line, and `loaded` with no `saved` after it is the cache serving the connect; test renamed to `test_the_cache_names_load_miss_and_save_without_naming_the_document` with the assertion moved to the new line | `3b5444c` | `E assert False` + `where False = any(<generator object test_the_cache_names_load_miss_and_save_without_naming_the_document…>)` (old `hit` line restored) |
| 3 LOW | Report §1 dynamic.py row now reads rename → plan swap → area pass → gated sweep → one debounced reload (adds / row moves / extras moves); `async_watch_structure` docstring, `platform_setup.py` module docstring and the `runtime.add_entities` field docstring say what is true now — the field has no reader, keeping or dropping it is the follow-up below | `5da073b` | docs only |

### Extras inventory (review r2-1: what platform setup builds besides plan rows)

Grepped every platform's `async_setup_entry`/`extra_entities`:

| Builder | Reads from the structure | In the signature? |
|---|---|---|
| `weather.extra_entities` | `structure.weather_server` (weather entity, serial-bearing id) | yes — `weather_server is not None` |
| `sensor.extra_entities` | `global_states["notifications"]` (hub notification sensor); `MessageCenter.all_from_structure` (message-centre sensor per block); `monitored_contacts` with `windowStates` (contact position sensors) | yes (all three) |
| `event.extra_entities` | `global_states["notifications"]` (hub notifications event, serial-bearing id) | yes — same key as the sensor |
| `binary_sensor.extra_entities` + `async_create_contact_devices` | `monitored_contacts` (window-contact binary sensors and their devices) | yes — contact uuid set |
| `sensor.extra_entities` hub diagnostics (keep-alive, firmware, …) | the serial only | no — the serial never moves within a loaded entry |

Window contacts moved by a kept monitor's row set before (covered "by luck",
review r2-1); now they are covered by the signature itself. Removal needs no
signature: serial-bearing ids are never judged, live and restart both keep the
old row.

### Follow-ups added in round 3

- 9. `runtime.add_entities` has no reader since the reload route (review r2-3):
  a later WP drops it (and the store in `async_setup_platform`) or gives it a
  real user. Kept as-is here, docstrings say so.

### Verification after round 3 (final code tree `5da073b`; this report is markdown-only and the suite and prek were re-run green on the final tree after committing it)

| Command | Last line |
|---|---|
| `uv run --frozen pytest -q` | `1466 passed, 10 skipped, 7 warnings in 238.34s (0:03:58)` |
| `uv run --frozen python scripts/check_coverage.py` | gate exit 0; `dynamic.py 100.00 (90/90)`, `platform_setup.py 100.00 (99/99)`, `runtime.py 100.00 (29/29)`, `stale.py 99.03 (73/73)`, `structure_cache.py 100.00 (38/38)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `134 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 135 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen prek run --all-files` | all 18 hooks `Passed` |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `OK: aioloxone resolves to …/wt/B.25/aioloxone at b9b5ac2… == …@main` / `1466 passed, 10 skipped, 8 warnings in 237.56s (0:03:57)` |
| HA 2026.9 row | skipped: below floor |
| `docker run … ghcr.io/home-assistant/hassfest` | skipped: Docker not running — CI covers |
