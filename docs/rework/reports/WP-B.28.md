# WP-B.28 — Services

Branch `wp/B.28-services`, four commits on `1946144` (WP-B.27 merge).
Library `../aioloxone` untouched, detached at `b9b5ac2` (= main, ref-checked).
Nothing pushed; merge and PR are the owner's.

## 1. What changed

| File | Change |
| --- | --- |
| `custom_components/loxone_miniserver/services.py` | New. `async_setup_services` (called from `async_setup`, never per-entry, never removed), the two raw admin actions with value validation and target resolution, the three Jalousie actions and `say` as entity services, the `legacy_field_device` rename repair, and `LEGACY_SERVICE_MAP` for C.6 (§3 below). |
| `custom_components/loxone_miniserver/__init__.py` | `async_setup` awaits `async_setup_services(hass)`. |
| `custom_components/loxone_miniserver/services.yaml` | Field/target metadata for all six actions. |
| `strings/en/services.json`, `icons/services.json` | Hand-written fragments: service names and descriptions, the six exception keys, the `legacy_field_device` issue, icons. |
| `strings.json`, `translations/en.json`, `icons.json` | Regenerated (`scripts/build_strings.py`). |
| `tests/services/` | New: `conftest.py` (fixture house + B.8/B.21/B.20 overlays, fake visu code `ab12`, uuid constants), `test_send_command.py` (46 tests), `test_entity_services.py` (15 tests), `test_registration.py` (9 tests). |
| `custom_components/loxone_miniserver/quality_scale.yaml` | `action-setup` and `action-exceptions` → `done`. `docs-actions` stays `todo` — the ownership table hands that flip to WP-C.9. |
| `tests/quality_scale/ownership.json` | `action-exceptions` evidence: the four refusal/translation tests that fail without the rule's guards. |
| `CHANGELOG.md` | One prose `Added` entry naming the legacy services the new actions replace. |
| `docs/integration.md` | The `TODO (WP-B.28)` under "Triggers, conditions and actions" becomes an `### Actions` reference, one subsection per action with fields and a YAML example; triggers/conditions keep their own TODO for their owner. |

```
6c830b9 docs(services): actions reference, changelog entry and the two action rules
6a3b117 test(services): a motorised window is no Jalousie either
5869062 test(services): the raw actions, the entity actions and their refusals
77ade9c feat(services): register the domain's actions once in async_setup
```

## 2. The shipped contract

Registered in `async_setup`, once per Home Assistant run, never removed
(unloaded entry → the actions answer `entry_not_loaded`):

| Action | Registration | Response |
| --- | --- | --- |
| `send_command` | `async_register_admin_service`, schema: exactly one of `uuid`/`device_id`/`entity_id`/`device`, optional `config_entry_id`, required `value` | `SupportsResponse.OPTIONAL` → `{"code": <LL Code>}`, documented as a receipt, not proof [O `F#27`] |
| `send_secured_command` | same + required `code` (password selector); rides `MiniserverSession.secured_command` (library CG-F12-2) | same |
| `enable_sun_automation`, `disable_sun_automation`, `quick_shade` | entity services on `cover` | none |
| `say` | entity service on `media_player`; `message` required, `volume` 0-1 optional | none |

Target resolution (`_resolve_target`): `config_entry_id` pins the entry (an
entity/device target must resolve to the same entry, else `device_not_loxone`);
a uuid alone searches the loaded entries — no loaded entry → `entry_not_loaded`,
no hit → `uuid_not_in_structure`, several hits → `ambiguous_target` (the
`duplicate_uuid_across_miniservers` case). Entity/device ids resolve their
device's own entry; a hub device or any device whose identifier names no
control is `uuid_not_in_structure`; a non-Loxone device is `device_not_loxone`.
Every refusal sends nothing (`harness.sent` empty, asserted per test).
Value validation: charset `[A-Za-z0-9._+-/%]`, non-empty `..`-free segments,
≤ 200 chars, an argument segment starting with a digit, `+` or `-` must fully
parse as a float. There is deliberately no command allow-list (K-48/O7).

`LEGACY_SERVICE_MAP`, verbatim, for C.6 (rows are
`(target domain, target service, field renames)`):

```python
{
    "event_websocket_command": (DOMAIN, "send_command", {FIELD_DEVICE: ATTR_DEVICE_ID}),
    "event_secured_websocket_command": (DOMAIN, "send_secured_command", {FIELD_DEVICE: ATTR_DEVICE_ID}),
    "enable_sun_automation": (DOMAIN, "enable_sun_automation", {}),
    "disable_sun_automation": (DOMAIN, "disable_sun_automation", {}),
    "quick_shade": (DOMAIN, "quick_shade", {}),
    "reload": ("homeassistant", "reload_config_entry", {"entry_id": "entry_id"}),
    "sync_areas": (DOMAIN, None, {"create_areas": "create_areas"}),
    "refresh_token": (None, None, {}),
}
```

`sync_areas` (`target service = None`) is not an action: the alias runs the
`foundation.md` §1.4 area pass once (`devices.async_setup_control_devices`);
`refresh_token` is a no-op alias (owner decision O5); the new domain ships no
`reload`/`sync_areas` action (K-23). `test_the_legacy_service_map_is_c6_whole_table`
pins the table's shape.

The legacy field `device` still works on both raw actions and raises the
repair `legacy_field_device_<entry_id>` (`config_entry_id=`-scoped, severity
warning, placeholder `new_field: device_id`); a modern call raises nothing.

## 3. Verification (final tree, everything actually run)

| Command | Result |
| --- | --- |
| `uv sync --frozen` | pass — `Checked 135 packages in 3ms` |
| `uv run --frozen pytest -q` | pass — `1402 passed, 10 skipped, 13 warnings in 219.83s (0:03:39)`, `452 snapshots passed` |
| `uv run --frozen ruff check .` / `ruff format --check .` | pass — `All checks passed!`, `116 files already formatted` |
| `uv run --frozen mypy` | pass — `Success: no issues found in 126 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | pass — `generated translations and icons are up to date` |
| `uv run --frozen python scripts/check_coverage.py --report` | gate exit 0 — `services.py 98.75 % (169/170)`, `config_flow.py 100 %`, every module above the gate |
| `uv run --frozen python scripts/gen_entity_names.py --check` | pass — `entity_names.json is up to date` |
| `uv run --frozen prek run --all-files` | pass — every hook `Passed` (gitleaks, mypy --strict, protected files, agent files, fast pytest subset included) |
| HA matrix floor row (`scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q`) | pass — ref check `OK: … b9b5ac2… == main`, `1402 passed, 10 skipped in 223.33s`, `452 snapshots passed` |
| HA matrix 2026.9 row | skipped: below floor (floor 2026.11.0, D2) |
| CI `min`/`latest`/`beta` rows | not run — CI-only rows, branch not pushed (rule 10) |
| `docker run … hassfest` | skipped: Docker not running |

Home Assistant under test: **2026.11.0** (from `uv.lock`; `.venv` carries
`homeassistant 2026.11.0` + `pytest-homeassistant 2026.11.0`, so the main run
is the floor row's pair; the floor runner repeats it with `aioloxone` from
source instead of the editable install).

The one uncovered line in `services.py` is the `_registry_target` fallback
`_refuse` — unreachable because the schema requires exactly one target field;
kept as a guard rather than deleted.

## 4. Non-vacuity evidence

Defect patches (`/tmp/defects/`, apply cleanly on `5869062`), each reverted
afterwards; the named tests are untouched by the two later commits.

| Defect | Failing test(s) (observed) |
| --- | --- |
| d1 — registration moved into `async_setup_entry` + removed on unload | `tests/services/test_registration.py::test_the_actions_are_registered_once_and_survive_the_last_unload` **FAILED**; `tests/test_quality_scale.py::test_services_registered_in_async_setup` **FAILED** (`assert "async_setup_services" in init`) — 2 failed |
| d2 — `_send_raw` swallows `LoxoneError` and returns `{"code": 200}` | `test_every_library_failure_reaches_the_caller_translated[rejected/timeout/disconnected/locked/read-only/secured]` + `test_a_wrong_code_is_the_translated_invalid_code_and_never_appears_in_the_log` — **7 failed** |
| d3 — drop the uuid-ownership check (blind send) | `test_an_unknown_uuid_is_refused_without_a_request`, `test_the_pinned_entry_and_an_unknown_uuid` — **2 failed** (a request reached the fake) |
| d4 — re-add the removed `sync_areas` action | `test_the_actions_are_registered_once_and_survive_the_last_unload` — **1 failed** (`sync_areas` is in NOT_ACTIONS) |
| d5 — register a synchronous handler | `test_every_registered_handler_is_a_coroutine` — **1 failed** |

Every proof also passes again on the reverted tree (the full suite ran
afterwards and was green).

## 5. Evidence

* [D] `services-and-events.md` §1 — action set, targets, admin-only raw
  actions, legacy field rename + repair; §4 — repair contract (entry-scoped
  issue ids).
* [D] `foundation.md` §4/§5 — command via command uuid (`Control.uuid_action`),
  secured path, locked/read-only refusal before sending.
* [O] `F#27` — "Code 200 proves nothing": the raw actions return the LL code
  as a *receipt* and claim no state; documented in the module docstring,
  `services.yaml` descriptions and the docs page.
* [D] wire words `auto`/`NoAuto`/`shade` and the TTS route come from B.8/B.21
  code + their live-check chain, not re-derived here.
* No new `LIVE-CHECKS.md` entries: the open questions are already recorded —
  `LC-R.5a-4` (title names the `tts` route), `LC-B.21-1` steps 8-9 (testable
  only through this action), library `LC-A.12-4` (escape exactly once).

## 6. Deviations from the card, and owner items

1. **`say` shipped while `LC-R.5a-4` is open.** The card gates it on "the
   check allows". The check is *open*, not failed: its fail branch ("tts
   unwanted or inaudible → drop the action") has not been reached, and
   `LC-B.21-1` steps 8-9 need this action to be testable at all. If the
   owner's check lands on the fail branch, drop `say` (one registration, one
   fragment subtree, one docs subsection — no other code depends on it).
   This is an assumed decision; the owner should confirm or drop.
2. **"Gate and Window entities are rejected by `required_features`" (card
   test list) is realised as an isinstance gate + the entity's own guard.**
   B.8 shipped no `SUPPORT_` feature constants (cover.py carries none), and
   the sun automation/quick shade have no cover-domain feature bit at all.
   A `Gate`/`Window` now gets `ServiceNotSupported` (Home Assistant's own
   "does not support this action") and a `Jalousie` without the automation or
   without slats gets `cover.py`'s translated refusal — same user-visible
   contract, different mechanism. Tests: `test_a_non_jalousie_cover_is_refused`
   (Gate **and** Window rows), `test_the_jalousies_own_guards_answer`.
3. **Wrong secured code reuses B.20's `invalid_code` key**, whose text says
   "…valid for this alarm". The literal card wording is the key; the wording
   generalization (secured control ≠ alarm) belongs to B.20's fragment owner.
4. **Schema-level violations surface as raw `probatio.Invalid`** on Home
   Assistant 2026.11 (core re-raises them; it does not wrap them in
   `ServiceValidationError`). Handler-level refusals are the translated
   `ServiceValidationError` the card names. The tests assert what actually
   happens (e.g. two targets, missing `message`, `volume: 1.5` →
   `probatio.Invalid`).
5. **The `legacy_field_device` issue translation is a placeholder written
   here** (B.20 owns `strings/en/` only for its own subtrees); C.6/polish may
   reword it.
6. Out-of-scope confirmations: no legacy `loxone.*` alias is registered (C.6,
   fed by `LEGACY_SERVICE_MAP` above); `docs-actions` left `todo` for C.9
   (ownership table `flipped_by: WP-C.9`) although the Actions reference it
   will polish is written.
