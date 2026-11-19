# WP-B.28 — Services

Branch `wp/B.28-services` on `1946144` (WP-B.27 merge); final state = 16
commits — 5 round 1 (§1), 10 round 2 and this report commit (both listed
below). Library
`../aioloxone` untouched, detached at `b9b5ac2` (= main, ref-checked).
Nothing pushed; merge and PR are the owner's.

> **Review round 2 amended this package.** `say` no longer ships — owner
> decision, see *Review round 2 → F2*. Where §1–§6 below describe `say`
> or six actions, the round 2 section is the truth; §5's deviation 1 is
> withdrawn.

## 1. What changed (round 1; round 2 changes are in the section below)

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
| `uv run --frozen ruff check .` / `ruff format --check .` | pass — `All checks passed!`, `116 files already formatted` — note: the round 1 run actually passed the paths `custom_components/loxone_miniserver tests/` to both commands, so 116 is the scoped count, not the whole repo (round 2 runs `.` and gets 125) |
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

## Review round 2 (review of `42c823f`, FIX-FIRST → all 10 findings fixed)

One commit per finding; every code or test finding carries a test written
first, with the real failing line of that pre-fix run.

| Item | Change | Commit | Real failing line (pre-fix, or "docs only") |
| --- | --- | --- | --- |
| F1 selectors | `code` → `text: {type: password}`, `volume` → `number:` selector; new test runs every field and target selector of `services.yaml` through `homeassistant.helpers.selector.validate_selector` | `8052a2d` | `probatio.error.Invalid: Unknown selector type float found` (the `password:` type fails the same way — the review's own probe printed `Unknown selector type password found`) |
| F2 drop `say` | **`say` dropped by owner decision (`LC-R.5a-4` open); it returns in a later package.** Registration, schema, `_say`, `services.yaml` entry, strings/icon subtrees, docs subsection, CHANGELOG lines and the four tests gone; removed from `ACTIONS`; `async_speak` stays on the entity, unexposed. `LEGACY_SERVICE_MAP` is kept exactly as the card states it and has **no `say` row**, so C.6 has nothing to retarget — no legacy service ever mapped to `say`. `LC-B.21-1` steps 8-9: call `async_speak` from a dev branch meanwhile. The B.21 overlay leaves the services conftest; `set_up` now loads `cover` only | `6d43526` | tests removed with the feature; the rest of the suite green (see verification) |
| F3 value grammar | `(`, `)`, `,`, `;`, `:` join the character set; the number rule applies to fully number-shaped arguments only and demands a **finite** parse; digit-starting non-numbers must be hex (ids); `nan`/`inf`/`1e400` refused; percent escapes must be well-formed and may not rebuild `. ? # @ \` or a control byte; `%2F` stays allowed. Docstring claim fixed: query/fragment/userinfo cannot be expressed raw **or encoded** | `ad56d70` | 10 rows failed before the fix: the four rows `test_a_documented_command_shape_passes_the_validator[hsv/temp/node-uuid-list/uuid-shaped-argument]` raised `homeassistant.exceptions.ServiceValidationError: The command is not a well-formed command path: … Nothing was sent` (the escaped-text and `changeTo/ID12` rows already passed), and the six rows `test_a_malformed_value_is_refused_before_the_wire[nan-argument/inf-argument/overflowing-number/malformed-escape/encoded-dot-dot/encoded-query-char]` refused nothing — the call reached the fake |
| F4 secured wording | strings/docs/CHANGELOG now claim only "this integration never logs, echoes or stores" the code, and say plainly that core debug-logs `service_data` on a schema failure and fires `call_service` with `service_data.code`; the docs tell the owner to use `!secret` and mind recorder/traces | `e0600a3` | docs only |
| F5 implicit targets | `required_features` semantics: raise only for entities in the call's explicit set (`helpers/target.async_extract_referenced_entity_ids`, `all` never explicit); implicitly reached non-Jalousies and incapable Jalousies are skipped. New test covers `entity_id: all` and an area target over blind+shutter+gate+window: only the blind is sent, nothing raises | `115298f` | `homeassistant.exceptions.ServiceValidationError: This cover has no sun automation: it is not configured as an automatic shading block in Loxone Config` (`cover.py:343`) and `Quick shade needs a blind with slats; this cover has none` (`cover.py:337`) |
| F6 list targets | `entity_id`/`device_id`/`device` accept a one-element list and unwrap it; two ids are refused ("one id is required; several ids address several controls"), never first-one-wins | `b1b102c` | `probatio.error.MultipleInvalid: value should be a string at 'entity_id'` |
| F7 repair field | `_LEGACY_FIELD_RENAMES = {device: entity_id}` (the legacy field held an entity id); strings and comments follow; test asserts `translation_placeholders == {"new_field": "entity_id"}` | `869f070` | `AssertionError: assert {'new_field': 'device_id'} == {'new_field': 'entity_id'}` |
| F8 false claims | Docs: the select entity is named the **primary** control and the actions "stay for the automations written against the old integration"; the alias sentence now says the aliases are **not shipped yet** and an old name today reports the action does not exist. CHANGELOG matches | `e96b752` | docs only |
| F9 own error key | New B.28 key `secured_command_invalid_code` in `strings/en/services.json`, mapped from `LoxoneSecuredCodeError` in `_translate_service_error`; B.20's alarm-worded `invalid_code` untouched for the alarm entity's own path; the wrong-code test renamed and the `action-exceptions` evidence follows it | `e182069` | `AssertionError: assert 'invalid_code' == 'secured_command_invalid_code'` |
| F10 nits | `inspect.iscoroutinefunction` (the deprecated asyncio alias gone); `test_the_fixture_serial_stays_synthetic` removed — the constant is defined once in `tests/conftest.py` and the behaviour is asserted by `tests/test_runtime.py` (hub identifier `504F94000001`) and by this suite's two-Miniserver row (`tests/test_entry.py` drives the same pattern); the report count slips fixed in the intro and the §3 ruff row | `af074f7` | guard re-proved after the `inspect` switch: sync-handler defect → `AssertionError: enable_sun_automation` / `assert False` in `test_every_registered_handler_is_a_coroutine` |

### F3 — where the grammar comes from (quoted)

* Spec (§1, K-48/O7): "validation is (a) the uuid exists on this entry and
  (b) the value is validated: **path segments well-formed, no credential
  material, and the arguments of the named command parse**" — plus the
  escape-hatch rule "they **must stay usable**". The grammar therefore
  accepts the syntax the documents themselves spell commands in and nothing
  more:
* `docs/spec/entities/light.md` §Commands: "Commands [D] p. 55–56:
  `setBrightness/{value}`, `hsv({hue},{saturation},{value})`,
  `temp({brightness},{temperature})`" → `(`, `)`, `,` belong to documented
  commands (library `lighting.py`: "Build ``hsv({hue},{saturation},{value})``
  … ``hsv(200,100,100)`` [D §ColorPickerV2 2208, 2261-2262]", "state example
  ``temp(100,4483)`` [D §ColorPickerV2 2203]").
* Library `energy.py`: "Return the ``getNodeValue/{view}/{uuid;uuid;…}``
  action segment" → `;` is a documented separator.
* Library `climate.py`: "`setTimer/{interval}/{speed}/{modeId}/{timerProfileIdx}`",
  and the `{modeId}` argument takes "the *project's own* ids" — ids start with
  digits freely, hence hex-shaped segments pass and the number rule applies
  only to fully number-shaped ones. `:` joins the set on the reviewer's
  instruction; no documented command needs it and it carries no structure.
* Non-finite refusal: library `_shared.py` — "refuses a value that is not a
  finite number at all", written once in `_refuse_non_finite` and enforced on
  the way out too, "so no builder can spell ``nan`` into a command".
* `%2F` stays legal on the same "stay usable" rule: it is the library's own
  escape of a `/` inside a text argument (contract `LC-A.12-4`, escapes once),
  and the LL transport routes on the **literal** `/` alone, so refusing the
  escape would only make documented text commands impossible.
* Still refused, per the spec's "no credential material": whitespace, `?`,
  `#`, `@`, `\` — raw **and** percent-encoded (the review's `.`-rebuilding
  escapes are refused too, extended to the whole refused set so the
  docstring's claim is true).

### Verification after the last round 2 commit

All commands from the original prompt plus `gen_entity_names --check`,
`prek run --all-files` and the floor row, on the final tree; Home Assistant
2026.11.0 (uv.lock), library `b9b5ac2`. Last lines as printed:

| Command | Last line |
| --- | --- |
| `uv sync --frozen` | `Checked 135 packages in 3ms` |
| `uv run --frozen pytest -q` | `452 snapshots passed.` / `1413 passed, 10 skipped, 7 warnings in 224.63s (0:03:44)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `125 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 126 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/check_coverage.py --report` | gate exit 0 — `99.30  197/198  custom_components/loxone_miniserver/services.py` (the one uncovered line is still the unreachable `_registry_target` fallback) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen prek run --all-files` | exit 0, every hook `Passed` (last: `pytest (fast subset, no network).............................................................Passed`) |
| floor row `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `OK: aioloxone resolves to … b9b5ac2… == …@main` / `452 snapshots passed.` / `1413 passed, 10 skipped, 8 warnings in 224.25s (0:03:44)` |
| `docker run … hassfest` | not run: Docker down (`docker-down`) — F1's selector test is the local stand-in |

Test counts in `tests/services/`: 59 (`test_send_command.py`) + 13
(`test_entity_services.py`) + 9 (`test_registration.py`) = 81; full suite
1413 passed / 10 skipped (round 1: 1402/10 — F5, F6 and the selector test
added, the four `say` tests and the constant test removed).

Round 1 §4's proofs still hold; two names moved: the wrong-code proof
(`d2`) now names `test_a_wrong_code_is_the_translated_secured_code_error_and_never_appears_in_the_log`
(F9 rename, same assertion), and the sync-handler proof (`d5`) was re-run
after the `inspect` switch with the result quoted in the table.

### Left for the owner (round 2)

1. **`LC-R.5a-4`** — run it on the real house; when it passes, `say`
   returns in its own package (the entity method is already there).
2. **`never stored` vs the event bus** — spec §1 promises the secured
   code "never … never stored". A service field cannot guarantee that on
   Home Assistant: every accepted call is on the bus as `call_service`
   with its data, traces and recorders keep what they see, and a
   schema-failing call is debug-logged with `service_data`. The wording
   now claims only what the integration controls. Owner question: does
   spec §1 get a footnote ("stored by Home Assistant's own event
   machinery, not by the integration"), or does the owner require more
   (an event exclusion is not available for `call_service`)?
3. **`LEGACY_SERVICE_MAP` rename direction** — the map keeps the card's
   `{device: device_id}` for the C.6 aliases (kept verbatim as
   instructed), while the new-domain repair now points at `entity_id`
   (F7). Both address the control — the resolver takes an entity id in
   either field — but C.6 should know which one it is telling users:
   owner call, or a card amendment for C.6.
4. **cover.py's own guards on implicit targets** (review F5's note) —
   `sun_automation_unsupported` / `quick_shade_unsupported` raise
   whatever the caller; the entity services no longer reach them for
   implicit targets, but e.g. the select entity's own path is unchanged.
   Noted for B.8; no cover.py edit was in this package's scope.

## Integrator fixes at merge

Review round 2 (`~/github/wt/B.28/B.28-review-r2.md`, MERGE-WITH-FIXES) — fixed by the integrator:

| Item | Change | Failing line before the fix |
|---|---|---|
| R1 | A `;`-separated argument is checked item by item, and a hex id may carry hyphens, so a digit-starting Loxone uuid (`getNodeValue/actual/1f2e3d4c-0123-4567-ffff403fb0c34b9e`) passes. | `FAILED tests/services/test_send_command.py::test_a_documented_command_shape_passes_the_validator[digit-starting-loxone-uuid]` |
| R2 | The dot-segment rule also runs on the percent-decoded path (`x/a%2F..%2F..%2Fsys`), and `%25` may not be escaped (`%252E%252E`). | `FAILED …::test_a_malformed_value_is_refused_before_the_wire[dot-dot-behind-escaped-slashes]`, `…[double-escaped-dot-dot]` |
| R3 | A named list with a cover that cannot do the action moves nothing: each handler checks the whole named set first; only the unfit entity raises. | `FAILED tests/services/test_entity_services.py::test_a_named_list_with_an_unfit_cover_moves_nothing[enable-with-a-gate]` |
| R4 | The password wording says what is possible: the recorder can only exclude every action call (`call_service`), traces keep the call data. The owner item about `call_service` is corrected accordingly. | docs only |
| R5 | Stale `say`/TTS prose in `docs/integration.md` and `media_player.py`, and the old `invalid_code` key in the `services.py` docstring. | docs only |
| R6 | Two or more ids are refused with the translated `one_target_only`, not an untranslated schema error. | `FAILED tests/services/test_send_command.py::test_a_one_element_target_list_from_a_yaml_target_block_works` |

Left as is: R7 (C.6 card amendment, owner item 3) and R8 (redundant `all` branch; `inf`/`nan` text arguments refused).
