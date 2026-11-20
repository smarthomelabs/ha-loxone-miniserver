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

(four commits, each single-topic; review round 2 added seven fix commits,
listed per item in §10, plus this report's final commit carrying the report
and the two comment fixes of review 10; review round 3 added seven more,
listed in §11. The file table below describes the tree **as it stands now**,
not the first four commits.)

| File | What |
|---|---|
| `custom_components/loxone_miniserver/takeover/flow.py` | `TakeoverFlowMixin` filled in: `async_step_takeover_select` (SelectSelector of title/host/variant, already-taken-over entries named as such), `async_step_takeover_confirm` (validate → summary placeholders incl. scanner count or `unknown`; refuses smartmacherei and unknown shapes; routes to credentials/merge/create), `async_step_takeover_credentials` (user name pre-filled, password never — an empty field keeps the password in use so far **only while the address is still the stored one**, `password_required` after a corrected address, a `different_miniserver` answer refused, host+port offered on `cannot_connect`/`invalid_host`/`different_miniserver`, every try recovers), `async_step_takeover_merge` (record → disable → reload → abort `takeover_merged`; a reload returning `False` keeps the pending record for core's retry), `async_step_integration_discovery` (card id `takeover_<legacy_entry_id>` for de-dup, serial claimed only at create via `_async_takeover_claim`), and `_async_submit_takeover` — the single place every submit re-checks (stored entry, variant, loaded-elsewhere, new conflict → merge decision) and performs the abort-safe disable→create/merge, restoring the legacy entry's **own** disabled state in an `except Exception` wrapped so `AbortFlow` restores too |
| `takeover/__init__.py` | `TAKEOVER_DATA_KEY`, `TAKEOVER_KEY_LEGACY_ENTRY_ID`, `TAKEOVER_KEY_VARIANT`, `TAKEOVER_KEY_PHASE`, `TAKEOVER_PHASE_PENDING` (the record C.3's adoption reads) |
| `takeover/scanner.py` | `async_count_findings(hass) -> int | None` stub returning `None` until WP-C.5 (card deliverable 1) |
| `strings/en/config_takeover.json` + regenerated `strings.json` / `translations/en.json` | steps, data labels/descriptions, aborts `legacy_entry_missing`, `legacy_entry_loaded_elsewhere`, `takeover_merged` and errors `password_required` / `different_miniserver` (`already_configured` resolves from the integration's existing key; `already_in_progress` is central and core gives it `translation_domain`). The `menu_options` themselves are **not** here — B.4's `async_step_user` returns them in code, corrected in review round 2 |
| `tests/takeover/test_steps.py` | 42 tests (46 parametrised runs), section 3 below |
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

## 3. Tests — `tests/takeover/test_steps.py` (42 functions, 46 parametrised runs after review round 3; real `hass`, fake Miniserver only)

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
wrong password → credentials form with `invalid_auth` → two
failures and a recovery all re-validating, unreachable host →
`cannot_connect` → recovery, serial-less probe abort `no_serial`, legacy
entry removed during confirm/credentials/merge (three tests), conflict
appearing on the credentials form → merge, merge records/disables/reloads
(record contents verbatim, existing connection data untouched, no second
entry, reload awaited **after** the disable), a merge whose reload returns
`False` (record stays pending, text claims no completed reload),
re-render after the stored entry vanished (confirm and merge), merge
target removed → decision re-run → create, same serial with the takeover
already recorded → `already_configured` before any login, takeover
recorded elsewhere → submit aborts `legacy_entry_loaded_elsewhere`,
serial configured while the form was open → merge offer with nothing
disabled (same from the credentials form and with the serial in another
spelling; plus the DHCP card of the same Miniserver confirmed first),
corrected address makes an empty password a `password_required` error and
sends no login to the typed host, a host answering with another serial is
refused `different_miniserver` with nothing created, the password field
serialised `required: False` and a key-less submit keeping the stored one,
the stored secret absent from every browser-visible serialisation incl.
HA's flow HTTP API, host+port matching when no serial was recorded
(existing entry keeps its stored unique id), post-disable failure
(`RuntimeError` and `AbortFlow`) → the entry's own disabled state
restored, retry completes, discovery card (title shown, second card
`already_in_progress`, create takes the tested serial; junk/`None` cards
abort), discovery merge keeps the card id, scanner stub answer `unknown`,
carried-options only copy documented types (junk values → defaults), and
the translated-fields sweep over every takeover form, error and abort
reason. Outside this file: `tests/config_flow/test_dhcp.py` holds that a
second advertisement while a DHCP card stands still aborts
`already_in_progress` (B.4's own source keeps raising progress).

The order guard (commit `dd89f28`): the create path records
`legacy.disabled_by` inside `_async_takeover_claim` (the step's moment
between disable and create) and the merge path at the reloaded entry's
setup — both must see `USER`.

## 4. Verification (final run, review-round-3 tree, all committed)

| Command | Result (last line) |
|---|---|
| `uv run --frozen pytest -q` | `1526 passed, 10 skipped, 7 warnings in 234.65s (0:03:54)` + `452 snapshots passed.` |
| `uv run --frozen python scripts/check_coverage.py` | `100 % file config_flow.py: enforced` (214/214) · `100 % file takeover/flow.py: enforced` (224/224) · `Coverage gate passed for 49 modules.` |
| `uv run --frozen mypy` | `Success: no issues found in 135 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` (oracle untouched) |
| `uv run --frozen prek run --all-files` | all 18 hooks `Passed` (ruff, format, gitleaks, mypy --strict, protected files, agent files, fast pytest) |
| `bash scripts/check-aioloxone-ref.sh` | `OK: aioloxone resolves to .../aioloxone at b9b5ac2a… == ...@main` |
| floor row: `bash scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `OK … == ...@main` + `1526 passed, 10 skipped, 8 warnings in 237.57s (0:03:57)` + `452 snapshots passed.` |

Coverage of `takeover/flow.py` is 100 % statements **and** branches
(224/224; `[tool.coverage.run] branch = true`).
`tests/snapshots/entity_names.json` and `unique_ids.py` were not touched.
The round-1 numbers (`1511 passed`, `187/187`) and the review-round-2 ones
(`1520 passed`, `213/213`) were superseded by the later rounds' tests and
flow.py additions; all are the same commands on the tree they name.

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

Review round 2 added nine more defects re-introduced one at a time in the
foreground (merge-record undo, previous `disabled_by`, card title
placeholders, DHCP progress, password default, host/port on the form,
unknown-variant refusal, `takeover_merged` string, each duplicate-serial
guard alone) — their real failing lines are in the §10 table. Review round
3 re-introduced eight more (password `Required` again, the stored-address
gate, the serial check, the typed-password flag, a `suggested_value` leak,
the bare abort at submit, `raise_on_progress` off, the old success text) —
their lines are in §11.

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
   **Owner note (review round 1, deviation 5, next to K-52):** discarding
   that login's token leaves one untracked token on the Miniserver per
   takeover attempt until it expires — the "untraceable" credential
   storage-layout §1 warns about. The card's own test line ("**no** token
   keys") and storage-layout §1 ("a takeover … gets its own token") are
   followed; storing the earned token instead (it is the new client's own,
   not a copied one) is the alternative if the owner prefers no residue.
   Not blocked on; recorded for the owner's decision.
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
   `SelectSelectorConfig` does have a `translation_key`, but it resolves
   per option *value* and the values here are dynamic legacy entry ids,
   so it cannot carry these labels; selector labels may be literal in
   2026.11 and HA falls back to English for untranslated text anyway.
   (Round 1 stated "selector options cannot carry a translation key" —
   the conclusion held, the reason was wrong; review 10.)
9. **The discovery card claims the serial at create, not in confirm.** The
   card says the flow switches from `takeover_<legacy_entry_id>` to the
   serial "in confirm"; the code keeps the card id while the confirm and
   credentials forms stand (de-duplication survives re-rendering and a
   validation that aborts on a conflict) and switches only in
   `_async_takeover_claim`, the last step before `async_create_entry`.
   Every conflict check still runs on the validated serial before any
   disable; only the unique-id *ownership flip* is later, which the card's
   de-duplication goal favours.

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

## 9. Rendered step texts and the two-entry menu (card's Report requirement, added in review round 2)

Rendered English = `translations/en.json` templates with the live
`description_placeholders` from a real flow run against the `legacy_v5`
fixture and the fake Miniserver (probe run on this tree, then removed;
the same renderings are asserted by committed tests — the discovery-card
title by `test_integration_discovery_de_dups_and_takes_over` and
`test_the_discovery_card_title_renders_without_a_stamped_serial`).

User menu with two stored legacy entries (`two_miniservers`): step `user`
with `menu_options: ["setup", "takeover_select"]` — B.4's menu, unchanged;
both entries appear in one select list, no de-selection, distinguishing
labels:

* `PyLoxone (miniserver-one.invalid) (miniserver-one.invalid:8080) - PyLoxone fork (entry version 5)`
* `PyLoxone (miniserver-two.invalid) (miniserver-two.invalid:8080) - PyLoxone fork (entry version 5)`

A taken-over one appends `" (already taken over)"`.

`takeover_select` — "Take over an existing Loxone configuration / Choose
the existing Loxone configuration to take over. Home Assistant reads the
address, user name and password stored by the old integration; it never
copies the old session token."

`takeover_confirm` (placeholders filled): title "Take over PyLoxone
(miniserver-one.invalid)"; description — "Home Assistant has logged in to
127.0.0.1:<port> with the stored credentials to confirm them and will now
create a new Loxone Miniserver entry. The old configuration (PyLoxone fork
(entry version 5)) is disabled, not removed; its 11 entities on 7 devices
stay registered in the meantime. The old session token is never copied.
Automations, scripts and dashboards that call loxone services, listen for
loxone events or use device triggers of the old devices may need to be
updated. Findings from the automation and script check (dry run): unknown."

`takeover_credentials` (after a refused password), title "Check the
credentials": "Home Assistant could not use the settings the old
configuration (PyLoxone (miniserver-one.invalid)) stored for
127.0.0.1:<port>: it could not reach that address or the Miniserver refused
the sign-in - the error above says which. Confirm or correct the values
below. The password field starts empty and never shows the stored password;
leaving it empty keeps the password in use so far, but after you change the
address the password must be typed again." — error lines rendered
separately: "The Miniserver refused the user name or password. User names
are case-sensitive." (for `cannot_connect`: "Could not connect to the
Miniserver. Check the host, the port and the HTTPS setting, and that the
Miniserver is running."; for a password left empty after an address
correction (`password_required`): "You changed the address, so type the
password again: the password the old configuration stored is never sent to
an address you typed."; for another Miniserver answering the typed address
(`different_miniserver`): "127.0.0.1:<port> answered as a different
Miniserver than the one the old configuration was for. Correct the address
or choose another configuration; nothing was taken over."); host and port
fields appear on the connection errors, on `different_miniserver` and
while a `password_required` error stands.

`takeover_merge`: "A Loxone Miniserver entry for this Miniserver already
exists: Fresh Miniserver. Continuing does not create a second entry: it
records this takeover on that entry, disables the old configuration
(PyLoxone fork (entry version 5) at 127.0.0.1:<port>, 11 entities on 7
devices) without removing it, and reloads the entry. …"

Discovery card title (`flow_title` rendered with the card's placeholders):
stamped — `Miniserver 504F94000001 (127.0.0.1:<port>)`; without a stamped
serial the address stands in: `Miniserver 127.0.0.1 (127.0.0.1:<port>)`.

Aborts, verbatim: `takeover_merged` — "The takeover was recorded on the
Loxone Miniserver entry that already owns this Miniserver, and Home
Assistant was asked to reload that entry; the old configuration was
disabled, not removed. No second entry was created."; `legacy_entry_missing` — "There is no old Loxone
configuration to take over: it was removed while this flow was open, or the
request did not name a stored one. Nothing was changed.";
`legacy_entry_loaded_elsewhere`, `smartmacherei_not_supported` and
`unknown_variant_not_supported` as shipped in
`translations/en.json` (`already_configured` resolves from the integration
key B.4 shipped).

Core behaviour that differed from R8 §2.1: a new entry's first setup runs
as a background task (order assertions moved to the claim/setup moments,
§5 note), `async_set_disabled_by` reloads the *disabled* entry but not its
legacy-domain successor expectations, and the device-registry cleanup
debouncer re-arms once — all already noted under §5/§8.

## 10. Review round 2

One commit per item (items 1+4 and 5+6 each share one commit because they
touch the same code path in the same lines). "Failing line" is the real
captured line from the defect re-introduced in the foreground before the
fix; proofs were run one at a time.

| Item | Change | Commit | Failing line with the defect re-introduced |
|---|---|---|---|
| 1 (review 1, HIGH) failed merge fully undone | keep the merge entry's `data`+`options` before writing the record; restore them in the `except` path; retry test reaches `takeover_merge` again after an injected `async_reload` raise | `610ff3d` | `AssertionError: assert 'takeover' not in mappingproxy({'host': '192.0.2.9', …, 'takeover': {'legacy_entry_id': 'legacy-v5', 'variant': 'legacy_v5', 'phase': 'pending'}})` |
| 2 (review 2, HIGH) bridge card renders | discovery step supplies every `flow_title` placeholder (`serial` = stamped unique id, address when unstamped — never a credential; `host` = host:port); two tests format the shipped `flow_title` with the card's placeholders | `422a2e2` | `KeyError: 'serial'` |
| 3 (review 3, MED-HIGH) DHCP card no longer kills the takeover card | `_async_claim_serial` treats `SOURCE_INTEGRATION_DISCOVERY` like `SOURCE_USER` (`_SOURCES_WINNING_OVER_PROGRESS`); B.4's sources keep `already_in_progress`; test: open DHCP card, bridge card reaches `takeover_confirm`, create ends the DHCP card | `a967257` | `AssertionError: assert <FlowResultType.ABORT: 'abort'> is <FlowResultType.FORM: 'form'>` (reason `already_in_progress`) |
| 4 (review 4, MED) previous `disabled_by` restored | `previous_disabler = stored.disabled_by` captured before the disable and restored in `except`; test starts from a user-disabled legacy entry and ends `disabled_by is USER` | `610ff3d` | `AssertionError: assert None is <ConfigEntryDisabler.USER: 'user'>` |
| 5 (review 5, MED, owner decision) password never a form value | username pre-filled only; password field has no default; empty submit keeps the password in use so far (first submit = the stored one); description and `data_description` say so; serialized-field test (`to_field_list` + `cv.custom_serializer`) asserts no `default` key on the wire | `89f0143` | `AssertionError: assert 'default' not in {'default': 'test', 'name': 'password', …}` |
| 6 (review 6, LOW-MED) `cannot_connect` correctable | credentials form offers host+port on `cannot_connect`/`invalid_host`; corrections flow into validation, placeholders and stored data; step description reworded neutral (the error line names the specific failure); test corrects a moved Miniserver on the form; both errors asserted to map to their own texts | `89f0143` | `AssertionError: assert {'host', 'port'} <= {'password', 'username'}` |
| 7 (review 11, MED, owner decision) unknown variant refused | `refusal_reason` returns `unknown_variant_not_supported` for `Variant.UNKNOWN` (entry version > 5) — nothing taken over from an unread shape; translated abort in `takeover.json`; unit test (`version=9`) + flow test (abort, nothing created, entry untouched). The submit re-check shares the same variant-independent guard (proven by d03); confirm refuses first, so submit is unreachable for a fresh unknown entry — recorded as defence-in-depth | `976617e` | `AssertionError: assert None == 'unknown_variant_not_supported'` |
| 8 (review 7–8, LOW) strings honest + merge success text | "greyed out" → describes the label suffix; "can be undone" removed (C.4 owns rollback wording); `legacy_entry_missing` covers an entry that never existed; merge success aborts `takeover_merged` with its own text | `ce9aa4a` | `KeyError: 'takeover_merged'` (translation sweep before the string landed) |
| 9 (review 9, LOW) duplicate-serial guards split | two new tests: serial in another spelling (only the submit re-check's `same_serial` catches it before the disable) and a rival created during the one `await` between re-check and create (only the claim's `_abort_if_unique_id_configured` can see it); removing either guard alone now fails | `8b14d5b` | `AssertionError: assert <FlowResultType.CREATE_ENTRY: 'create_entry'> is <FlowResultType.ABORT: 'abort'>` (both, per guard) |
| 10 (review 10, LOW) report and comments | this section + §9 rendered texts + two-entry menu; "menu option" claim corrected (§1); deviations 5 (owner note), 8 (fixed reason), 9 (new: serial claimed at create); comments fixed in `flow.py`: `_VARIANT_LABELS` (translation_key exists but keys per option value, values are dynamic ids) and the card-id comment (ignoring does create an ignored `takeover_<id>` entry) | this report's commit | docs only |

Owner-decision notes: item 5's "use the stored one" is implemented as
"keep the password in use so far" — identical on the first submit, and on a
re-submit it keeps what was in use, including a correction made earlier in
this flow. Stated honestly (corrected in review round 3): after an
`invalid_auth` refusal the password in use so far **is** the one just
refused, so leaving the field empty re-fails — the keep exists to protect
the stored secret from ever becoming a form value, not to skip retyping
after a refusal. Review round 3 additionally scoped the keep to the stored
address (r2-2). Item 7's refusal
also answers review 11: C.3 will no longer receive `variant: "unknown"`
from any flow this version runs.

Final verification: §4 was re-run on this review-round-2 tree and its
table now carries the numbers of the final, review-round-3 run (§11); Home
Assistant 2026.11.0. The floor row was added too — see §4.

## 11. Review round 3

One small commit per item again; every code item's defect was re-introduced
in the foreground first and the real failing line captured. The reviewer's
probes were read and their patterns adopted where they beat the existing
ones (second fake via `dataclasses.replace` of the harness config,
`Fault.REFUSE_CONNECTIONS, count=10` for a dead address, `issued_tokens`
for "no login reached it", the HTTP flow API for the serialisation sweep);
they were rewritten to this repo's fixtures and naming, not copied.

| Item | Change | Commit | Failing line with the defect re-introduced |
|---|---|---|---|
| 1 (r2-1, MED-HIGH) password submittable from the real frontend | `probatio.Optional(CONF_PASSWORD)` (serialises `required: False`, `optional: True`) and reading via `user_input.get(CONF_PASSWORD) or ""` — the key-less submit is exactly what the 2026.11 frontend sends for an untouched field; the test asserts `required is False` on the wire and submits without the key | `ce85c52` | `assert True is False` (field back to `Required`: `password_field["required"]` was `True`) |
| 2 (r2-2, MED-HIGH) no wrong-Miniserver takeover, stored password stays at the stored address | (a) the keep is allowed only while host+port are still the legacy entry's (`_async_address_is_stored`) or a password was **typed** in this flow (`_takeover_password_typed` — a submit that merely kept the stored one does not set it); else a `password_required` field error with its own text and **no validation call at all**, asserted as `other.fake.issued_tokens == ()`; host/port stay editable under the error. (b) `_async_takeover_choice` refuses an answering serial that is neither the legacy entry's stamped nor absent through `same_serial` → `different_miniserver` on the credentials form (`_ADDRESS_ERRORS` extended), nothing created, legacy entry byte-identical (`legacy.data == before`) | `1ad9a59` | gate removed: `AssertionError: assert 'takeover_confirm' == 'takeover_credentials'`; serial check removed: same line; typed-flag replaced by "any earlier submit": same line (the two-stage leak) |
| 3 (r2-3, LOW-MED) never-in-the-browser, proven | the form's serialised fields carry no `suggested_value` (field, whole schema and result), the password tests also check the placeholders, and a new test drives HA's own flow HTTP API (`/api/config/config_entries/flow…`, plus `async_progress()` repr) asserting the stored secret appears in no response body | `dcc7d8f` | `assert 'suggested_value' not in '{"selector"...}` and `assert 'kept-<credential>' not in '{"type":"fo...credentials"}'` (mutation: password into `description={"suggested_value": …}`) |
| 4 (r2-4, LOW-MED) rival at submit gets the merge decision | `_async_submit_takeover` hands a serial-claiming rival to `_async_takeover_decide` instead of aborting `already_configured`: no-takeover rival → merge offer → normal merge; rival carrying takeover data still aborts. Tests: the two re-check tests' expectations updated (review-mandated behaviour change) and a new DHCP-confirmed-first test: card submit → `takeover_merge` → `takeover_merged`, record on the DHCP-created entry, legacy disabled | `8c08bce` | `AssertionError: assert <FlowResultType.ABORT: 'abort'> is <FlowResultType.FORM: 'form'>` (all three tests, bare abort restored) |
| 5 (r2-5, LOW) B.4 sources still de-dup | new `tests/config_flow/test_dhcp.py` test: second advertisement while a DHCP card stands aborts `already_in_progress` and leaves one flow | `ce7f617` | `AssertionError: assert <FlowResultType.FORM: 'form'> is <FlowResultType.ABORT: 'abort'>` (`raise_on_progress=False` for every source) |
| 6 (r2-6, LOW) False reload claims nothing | decision: keep the pending record (core retries NotReady entries; C.3 adopts at the next successful setup — undo would race), make `takeover_merged` say Home Assistant was **asked** to reload; test: merged abort with `async_reload` returning `False`, record still `pending`, legacy disabled, text contains no "was reloaded" (choice consistent with the round-1 item-1 success-text decision) | `54662ca` | `AssertionError: assert 'was reloaded' not in 'The takeove...was created.'` (old text restored) |
| 7 (r2-7, LOW) docs describe the code | CHANGELOG Unreleased bullet rewritten (username-only pre-fill, keep scoped to the stored address, different-Miniserver refusal, address correction, unknown-shape refusal, merge at submit, own-disabled-state restore); report §1 table, §3 counts and list, §9 rendered texts and §10 owner-note corrected; §4 refreshed from the final run; this section | this report's commit | docs only |

Numbers: `tests/takeover/test_steps.py` is 42 functions / 46 runs, the
`tests/takeover/` package 103 runs, and the suite's totals in §4 are from
this exact tree. Home Assistant 2026.11.0.
