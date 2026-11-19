# WP-B.25 — Dynamic and stale devices, structure caching

| | |
|---|---|
| Branch | `wp/B.25-dynamic-stale-devices` |
| Base | `cc5a118` (`main` moved under the run with the WP-B.28 merge; all work was re-anchored and verified against it — the base already wired `dynamic.async_watch_structure` in `entry.py` and `devices.async_setup_control_devices`) |
| Commits (`git log --oneline main..`) | `3e6c756 feat(dynamic): live structure updates, stale sweep and structure cache` (the branch is one commit ahead of the merge-base; `main` itself has since moved to `2d77f24`, WP-C.1) |
| Status | done; gates green on the final tree, incl. the HA 2026.11.0 floor row |

## 1. What changed (one line per file)

| File | Change |
|---|---|
| `custom_components/loxone_miniserver/structure_cache.py` | new: `StructureFileStore` over `Store(hass, 1, "<domain>.structure.<entry id>")` implementing the library `StructureStore` seam (CG-F12-7); load/save per marker, corrupt store reads as absent, never logged; `async_remove_structure_store` for `async_remove_entry` |
| `custom_components/loxone_miniserver/stale.py` | new: `structure_uuids` (every uuid token anywhere in the raw file, incl. as data, lower-cased), `leading_uuid`, `takeover_review_open`, `async_remove_stale` with `STALE_REMOVAL_MAX_SHARE = 0.5` (strictly-over guard: one warning log line, no repair issue), and `async_remove_config_entry_device` (present control refused, hub always refused) |
| `custom_components/loxone_miniserver/dynamic.py` | stubs → full watch: `async_watch_structure` (baseline + setup-time sweep), 5 s `async_call_later` debounce re-armed per event and cancelled on unload, `_async_apply_change` = add → remove → rename → plan swap → area pass → stale sweep, area pass and sweep on **every** settled pass |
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
   the 2026.11 floor (its replacement is `async_remove_config_entry_device`
   semantics per the deprecation calendar). WP-B.29 is **not** on `main`
   yet; whoever lands it should convert this call. Not touched by this WP.
8. **Owner items:** run `LC-B.25-1` and `LC-B.25-2` on the real
   Miniserver; decide the schedule for the `platform_setup.py:249` finding;
   C.3 consumes `devices.async_seed_room_areas` as its seeding API, and
   B.26 reads the `excluded` option through the same plan rows this WP
   already filters (`excluded` is read, never created, per the card).
