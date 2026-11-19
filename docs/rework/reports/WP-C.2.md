# WP-C.2 run report — takeover config-flow steps

Branch `wp/C.2-takeover-flow`, worktree `~/github/wt/C.2/ha-loxone-miniserver`,
based on `main` at `2d77f24` (WP-C.1 merged). Home Assistant is the pinned
**2026.11.0** (`uv.lock`), test plugin `pytest-homeassistant==2026.11.0`,
library `aioloxone==0.0.1` editable from `../aioloxone` at `b9b5ac2` ==
library `main` (step 0 `scripts/check-aioloxone-ref.sh`: OK). No library
change was needed.

Nothing was pushed, merged or tagged; no issue or PR was opened, commented
on or closed; the owner's Miniserver and Home Assistant were never
contacted. All flows ran against the library's fake Miniserver and the C.1
storage fixtures (`.invalid` hosts, fake serials, placeholder credentials;
AGENTS.md rule 2). Every `uv` command ran with `--frozen`. No commit carries
an AI trailer or a `Signed-off-by`. Clean room held throughout: no legacy
project checkout, package, log or page was opened; behaviour comes from
`docs/spec/entities/storage-layout.md` §1/§3, R8 §2.1/§2.3/§7.1–§7.2 and
Home Assistant's own 2026.11 code.

## 1. What changed, and the commits

```
598f51b feat(takeover): the takeover config-flow steps
1c090ac test(takeover): flow-step suite on booted storage fixtures
2afb3de docs(changelog): the takeover flow steps under Unreleased
dd89f28 test(takeover): prove the disable-before-create order and keep it green
```

(four commits, each single-topic; this report is the last commit.)

| File | What |
|---|---|
| `custom_components/loxone_miniserver/takeover/flow.py` | `TakeoverFlowMixin` filled in: `async_step_takeover_select` (SelectSelector of title/host/variant, already-taken-over entries named as such), `async_step_takeover_confirm` (validate → summary placeholders incl. scanner count or `unknown`; refuses smartmacherei; routes to credentials/merge/create), `async_step_takeover_credentials` (pre-filled, `invalid_auth`/`cannot_connect`, every try recovers), `async_step_takeover_merge` (record → disable → reload → abort `already_configured`), `async_step_integration_discovery` (card id `takeover_<legacy_entry_id>` for de-dup, serial claimed only at create via `_async_takeover_claim`), and `_async_submit_takeover` — the single place every submit re-checks (stored entry, variant, loaded-elsewhere, new conflict) and performs the abort-safe disable→create/merge, re-enabling the legacy entry in an `except Exception` wrapped so `AbortFlow` re-enables too |
| `takeover/__init__.py` | `TAKEOVER_DATA_KEY`, `TAKEOVER_KEY_LEGACY_ENTRY_ID`, `TAKEOVER_KEY_VARIANT`, `TAKEOVER_KEY_PHASE`, `TAKEOVER_PHASE_PENDING` (the record C.3's adoption reads) |
| `takeover/scanner.py` | `async_count_findings(hass) -> int | None` stub returning `None` until WP-C.5 (card deliverable 1) |
| `strings/en/config_takeover.json` + regenerated `strings.json` / `translations/en.json` | steps, menu option, data labels/descriptions, aborts `legacy_entry_missing`, `legacy_entry_loaded_elsewhere` (`already_configured` resolves from the integration's existing key; `already_in_progress` is central and core gives it `translation_domain`) |
| `tests/takeover/test_steps.py` | 28 tests (32 parametrised runs), section 3 below |
| `tests/config_flow/test_extension_points.py` | the C.1 stub expectation replaced: select with nothing stored aborts `legacy_entry_missing` |
| `CHANGELOG.md` | one Unreleased bullet: the flow steps now, adoption follows |

`quality_scale.yaml` untouched (card: none of the steps changes a rule).
`docs/integration.md` untouched: its takeover note is a `TODO (WP-C.2/C.4)`
line that the migration-guide package owns; the card asks for no new
section here.

## 2. Semantics implemented, with sources

| Rule | Tag | Source | Where |
|---|---|---|---|
| Menu (`setup` + `takeover_select`) only while a legacy entry is stored; plain form otherwise | [D] | R8 §2.3 | `async_step_user` (B.4) via `_takeover_available` |
| Disable (`ConfigEntryDisabler.USER`), never remove; disable happens after the last re-check and before the create | [D] core | R8 §2.1, `core:config_entries.py` `async_set_disabled_by` | `_async_submit_takeover` |
| Re-enable on anything raising after the disable, `AbortFlow` included | decision | R8 §2.1 | `except Exception` wrapper + `suppress(UnknownEntry)` |
| Never copy the token; created data is `host/port/username/password/verify_ssl + takeover` only | [I]→decision | R8 §2.3, §7.2 R5; storage-layout §1 | `_async_takeover_data`, create |
| Carried options exactly `glcs`, `generate_scenes`, `alarm_code_format`, `const.py` spellings, junk values read as documented defaults; dropped keys absent | [D spec] | storage-layout §1 carried table | `_carried_options`, `_stored_bool` |
| Conflict: serial match (any spelling, `same_serial`) **without** takeover → merge offer; **with** the same takeover → `already_configured`; no recorded serial → host+port fallback, settle on the serial the connection test reports | [D spec] | R8 §2.3, storage-layout §1 | `_async_takeover_existing`, `_async_takeover_record` |
| smartmacherei refused with its translated abort, also when its markers appear while a form stands open | decision | R8 §2.3, §7.2 R6 | confirm step + submit re-check |
| Discovery card via `SOURCE_INTEGRATION_DISCOVERY`, card unique id `takeover_<id>` while open (de-dup), serial only at create | [D] core | R8 §2.1, `core:helpers/discovery_flow.py:38-82` | `async_step_integration_discovery`, `_async_takeover_claim` |
| `step_id` explicit on every `async_show_form`/`async_show_menu` | [D] | R2 §2.5 (mandatory 2027.5) | all steps |
| Nothing is assumed from `Code 200`: the summary renders only after a real validated connection; on submit everything is re-read | rule 7 | AGENTS.md | confirm + submit re-checks |

## 3. Tests — `tests/takeover/test_steps.py` (28 functions, 32 parametrised runs; real `hass`, fake Miniserver only)

Booted through the C.1 `boot` fixture (`hass_storage` + core's
`async_load_base_functionality`, `load_registries=False`), every connection
against `loxone_harness`, stored entries retargeted to the fake with core's
own `async_update_entry` — no Home Assistant API is mocked anywhere.

Menu and select (menu appears; select lists title/host/variant; already
taken-over entry carries the `(already taken over)` label; empty store
aborts — the last one lives in `test_extension_points.py`), full create
path per variant `legacy_v5` and `upstream_v4` (credentials from `data` vs
`options`, takeover record, unique id = fake serial, exact `data` and
`options`, **no token keys**, legacy `disabled_by=USER` + `NOT_LOADED` +
still present), smartmacherei refusal (nothing connected, nothing changed),
refusal when smartmacherei markers appear while the confirm form is open,
wrong password → pre-filled credentials form with `invalid_auth` → two
failures and a recovery all re-validating, unreachable host →
`cannot_connect` → recovery, serial-less probe abort `no_serial`, legacy
entry removed during confirm/credentials/merge (three tests), conflict
appearing on the credentials form → merge, merge records/disables/reloads
(record contents verbatim, existing connection data untouched, no second
entry, reload awaited **after** the disable), re-render after the stored
entry vanished (confirm and merge), merge target removed → decision re-run
→ create, same serial with the takeover already recorded →
`already_configured` before any login, takeover recorded elsewhere →
submit aborts `legacy_entry_loaded_elsewhere`, serial configured while the
form was open → `already_configured` with nothing disabled, host+port
matching when no serial was recorded (existing entry keeps its stored
unique id), post-disable failure (`RuntimeError` and `AbortFlow`) →
re-enabled, retry completes, discovery card (title shown, second card
`already_in_progress`, create takes the tested serial; junk/`None` cards
abort), discovery merge keeps the card id, scanner stub answer `unknown`,
carried-options only copy documented types (junk values → defaults), and
the translated-fields sweep over every takeover form and abort reason.

The order guard (commit `dd89f28`): the create path records
`legacy.disabled_by` inside `_async_takeover_claim` (the step's moment
between disable and create) and the merge path at the reloaded entry's
setup — both must see `USER`.

## 4. Verification (final run, all on the committed tree)

| Command | Result (last line) |
|---|---|
| `uv run --frozen pytest -q` | `1511 passed, 10 skipped, 7 warnings in 241.35s (0:04:01)` + `452 snapshots passed.` |
| `uv run --frozen python scripts/check_coverage.py` | `100 % file config_flow.py: enforced` · `100 % file takeover/flow.py: enforced` · `Coverage gate passed for 49 modules.` |
| `uv run --frozen mypy` | `Success: no issues found in 135 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` (oracle untouched) |
| `uv run --frozen prek run --all-files` | all 18 hooks `Passed` (ruff, format, gitleaks, mypy --strict, protected files, agent files, fast pytest) |
| `bash scripts/check-aioloxone-ref.sh` | `OK: aioloxone resolves to .../aioloxone at b9b5ac2a… == ...@main` |

Coverage of `takeover/flow.py` is 100 % statements **and** branches
(187/187, 62/62 branch arcs, `[tool.coverage.run] branch = true`).
`tests/snapshots/entity_names.json` and `unique_ids.py` were not touched.

## 5. Non-vacuity evidence

Each defect below was re-introduced in production code and removed again
with `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` (hash-checked
revert; `uv.lock` unchanged throughout). Every line is the script's own
verdict, node ids under `tests/takeover/test_steps.py` unless shown.

| # | Defect re-introduced (`flow.py` unless noted) | Failing test | Verdict |
|---|---|---|---|
| d01 | token copied: created `data` merges `stored.data` | `test_takeover_creates_the_entry_and_disables_the_legacy_one` | fails with defect (`1 failed`), passes without (`2 passed`) |
| d02 | smartmacherei refusal dropped at the confirm form | `test_the_smartmacherei_distribution_is_refused` | fails with, passes without |
| d03 | smartmacherei refusal dropped at the submit re-check | `test_smartmacherei_markers_appearing_while_the_confirm_form_is_open_are_refused` | fails with, passes without |
| d04 | re-enable after a post-disable failure dropped | `test_anything_failing_after_the_disable_re_enables_the_legacy_entry` | fails with, passes without |
| d05 | carried option `generate_scenes` dropped | `test_takeover_creates_the_entry_and_disables_the_legacy_one` | fails with (`1 failed`), passes without (`2 passed`) |
| d06 | `(already taken over)` marking dropped | `test_select_marks_an_already_taken_over_entry` | fails with, passes without |
| d07 | loaded-elsewhere guard dropped from the submit | `test_a_takeover_recorded_elsewhere_aborts_the_submit` | fails with, passes without |
| d08 | host+port fallback dropped (serial matching only) | `test_a_legacy_entry_without_serial_matches_the_existing_entry_by_host_and_port` | fails with, passes without |
| d09 | submit re-check of the stored entry dropped | `test_merging_a_legacy_entry_that_disappeared_aborts` | fails with, passes without |
| d10 | `takeover_credentials` field strings removed (`translations/en.json`) | `test_every_takeover_form_and_abort_reason_is_translated` | fails with, passes without |
| d11 | entry created **before** the legacy entry is disabled | `test_takeover_creates_the_entry_and_disables_the_legacy_one` | fails with, passes without |
| d12 | existing entry reloaded **before** the legacy entry is disabled (merge) | `test_merge_records_the_takeover_disables_the_legacy_entry_and_reloads` | fails with, passes without |

First-run note kept honest: d10 initially looked vacuous against
`tests/test_quality_scale.py::test_config_flow_fields_translated` — that
probe only starts the five plain-flow sources and never reaches a takeover
form; the takeover sweep test is the one that guards these strings, and it
fails (see d10). Likewise d11 was vacuous against a setup-time capture,
because core schedules a new entry's first setup as a background task; the
order is asserted at `_async_takeover_claim` instead (commit `dd89f28`).

## 6. Live checks

No new `LIVE-CHECKS.md` entry: the flow adds no hardware assumption —
every claim it makes is read from the registries or from the validated
connection (B.4's helper), and the fake Miniserver answered every flow.
`LC-C.1-1` (smartmacherei markers) stays open from C.1 and gates nothing
here beyond what C.1 already gated.

## 7. Deviations from the card

1. **Test file name.** The card's implied `tests/takeover/test_flow.py`
   collides with `tests/value_links/test_flow.py` (no `__init__.py` under
   `tests/`, pytest's default import mode → duplicate module name, full
   collection refused). The suite lives as `test_steps.py`; `test_flow.py`
   keeps its only meaning in the repo.
2. **The entity_sources order probe (card's non-vacuity recipe) is
   impossible in this environment** — the legacy integration's code is not
   installed, so its platform never fills `entity_sources` and legacy
   entities are never loaded even before the disable. The order the probe
   protects is instead asserted where it is observable (d11/d12,
   `dd89f28`).
3. **Already-taken-over entries are marked in their label**
   (`"… (already taken over)"`) rather than greyed out: HA 2026.11's
   `SelectOptionDict` has no `disabled` field, and selecting one anyway
   lands on the flow's own conflict aborts.
4. **`smartmacherei_not_supported` stays in `strings/en/takeover.json`**
   where C.1 shipped it; `config_takeover.json` holds the new steps and
   aborts. A duplicate leaf key across fragments breaks
   `scripts/build_strings.py`.
5. **The created entry stores no token key at all** — not even the one the
   validation login earned (card: "no token copied, ever"; the runtime
   re-logs in at setup). This is the strict reading; it is flagged here
   because decision D7's token-refresh notes assume a token is earned at
   setup, which is exactly what still happens — nothing is lost, but a
   reviewer should know the validation token is deliberately discarded.
6. **"Not loaded elsewhere" is interpreted as**: another
   `loxone_miniserver` entry carries a `takeover` record naming this legacy
   id → abort `legacy_entry_loaded_elsewhere`. Aborting merely because the
   legacy entry is LOADED would break the bridge path (starting the flow
   loads nothing, but a loaded legacy entry is not itself a conflict) and
   no spec source demands it.
7. **Submit re-checks live in one function.** The card sketches
   per-step re-checks; `async_step_takeover_confirm`/`_merge` now hand
   every submit straight to `_async_submit_takeover`, which re-reads the
   stored entry, variant, merge target, loaded-elsewhere and conflict
   state itself. Same guarantees, one code path, and it is what makes
   d09/d03 observable.
8. **Variant labels are a small English dict** (`_VARIANT_LABELS`):
   selector options cannot carry translation keys; HA falls back to
   English for untranslated text anyway.

## 8. Out-of-scope findings (not fixed here)

* `takeover/scanner.async_count_findings` answers `None` until WP-C.5; the
  confirm form renders `unknown` (placeholder key `findings`).
* The quality-scale flow probe (`tests/test_quality_scale.py`) starts
  `integration_discovery` with `data=None`; the step now tolerates a bare
  `None` card (aborts `legacy_entry_missing`). C.8's bridge always sends a
  dict, so this only hardens the contract.
* `docs/integration.md` line 313 keeps its `TODO (WP-C.2/C.4)` marker; the
  takeover user documentation should land with the adoption package so
  users are not pointed at a flow whose second half (entity adoption)
  ships later.
* The fake Miniserver answers `msInfo.msName` as the entry title when the
  legacy title is empty; a taken-over entry renames itself from the
  device, not the config entry (B.3 behaviour, noted for the adoption
  package).
