# WP-C.5 — automation and script scanner, `takeover_review`

Branch `wp/C.5-automation-scanner` (three commits), Home Assistant 2026.11.0
(`uv.lock`: `pytest-homeassistant==2026.11.0`, `homeassistant` `version = "2026.11.0"`).
Verification on the committed tree; every last line below is pasted from a run
of this tree, not from an intermediate one.

## 1. What changed

```
d1bc822 docs(takeover): the D8 default, the changelog entry and the review in the docs
f27abb9 test(takeover): the scanner tables, a booted house, the review and its fix flow
b4e569c feat(takeover): the review issue now scans automations and scripts
```

| File | Change |
|---|---|
| `custom_components/loxone_miniserver/takeover/scanner.py` | the whole WP: `Finding`/`FindingKind`/`FindingSource`, the pure `scan_config` walk, `async_scan` (loaded components + registry + not-continued), `async_count_findings` (replaces the C.2 stub), `async_setup_scanner` (at-started + reload listeners, `entry.async_on_unload`), the issue rebuild `_async_apply_review`, the Markdown render, and `TakeoverReviewFlow` registered with B.29's prefix registry at import. |
| `custom_components/loxone_miniserver/takeover/__init__.py` | `TAKEOVER_KEY_REVIEW_CLOSED`; `ISSUE_KEY_REVIEW`/`DROPPED_OPTION_KEYS`/`NONE_TEXT` moved here from `adopt.py` so `scanner` and `adopt` share them without a cycle (`select`/`stale` are imported lazily for the same reason). |
| `custom_components/loxone_miniserver/takeover/adopt.py` | import of the moved constants only. |
| `custom_components/loxone_miniserver/entry.py` | one added line: `await takeover_scanner.async_setup_scanner(hass, entry)` after the health setup. |
| `strings/en/takeover.json` (+ generated `strings.json`, `translations/en.json`) | the `takeover_review` issue body, per-kind headers and advice, per-service replacements with an `other` fallback, the "and {count} more" line, and the fix-flow step texts. |
| `tests/takeover/test_scanner.py` (new) | 26 tests: the pure table, the booted house, the rendered issue + reload, the fix flow. |
| `tests/takeover/test_adopt.py`, `tests/takeover/test_steps.py` | the three C.3 assertions the card says C.5 flips: the dry run now answers for real (`"0"`, `"3"` via the stub-patched case), the review is `is_fixable`, the findings placeholder is the real render (`"none"` in the fixture house). Marked as such in the comments; nothing else touched. |
| `CHANGELOG.md`, `docs/integration.md`, `docs/decisions/C.5-scanner.md` | the Unreleased entry, a troubleshooting row for the review, and the D8 record. |

## 2. Verification (committed tree, final runs, foreground)

| Command | Last line |
|---|---|
| `uv sync --frozen` | `Checked 135 packages in 4ms` |
| `uv run --frozen pytest -q` | `462 snapshots passed.` / `1830 passed, 9 skipped, 7 warnings in 350.08s (0:05:50)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `165 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 166 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `100 % file diagnostics.py: enforced` / `Coverage gate passed for 58 modules.` |
| `uv run --frozen prek run --all-files` | 18 hooks, all `Passed` (ruff, format, gitleaks, mypy --strict, protected files, aioloxone ref, guard parity, agent files, fast pytest) |
| floor row: `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/wt/C.5/aioloxone at a6c021f… == …/github/aioloxone@main` |
| floor row: `PYTHONPATH=../aioloxone/src:. $D/pytest-ha202611 -q` | `462 snapshots passed.` / `1830 passed, 9 skipped, 8 warnings in 353.46s (0:05:53)` |
| 2026.9 row | `skipped: below floor` (D2 floor is 2026.11.0, `docs/development.md`) |

The committed lock already carries the I.2 switch-over (`pytest-homeassistant
==2026.11.0`, `homeassistant 2026.11.0`), so `tests/test_bootstrap.py::
test_toolchain_meets_floor` asserts instead of skipping (verified: `1 passed`),
and the main venv run and the floor-runner run exercise the same HA version
from two directions.

## 3. Non-vacuity evidence

Each defect was re-introduced into `scanner.py` in place, the named test was
run (hash-verified restore after every mutation; `restored=True` for all ten):

| Defect re-introduced | Test that fails | Result |
|---|---|---|
| stop descending into lists (`walk` list branch → `pass`) | `test_scan_config_finds_exactly_the_expected_patterns[service-old-key-False]` | failed-with-defect |
| only the old `service:` key (`_SERVICE_CALL_KEYS = ("service",)`) | `[service-new-key-False]` | failed-with-defect |
| ignore `UnavailableAutomationEntity` in `_component_findings` | `test_scan_lists_every_dependency_of_the_loaded_config[legacy_v5-True-False]` | failed-with-defect |
| uuid data key matched as prefix, not whole token | `test_data_key_rule_only_for_loxone_event_triggers[uuid-prefixed-but-not-a-uuid-False]` | failed-with-defect |
| service prefix without the dot (`"loxone"`) | `[new-domain-services-and-prose-never-match-False]` | failed-with-defect |
| select registry filter disabled (`if True: return True`) | `test_select_option_finding_needs_a_taken_over_select[legacy_v5-False]` | failed-with-defect |
| data-key rule without a `loxone_event` trigger | `test_data_key_rule_needs_a_loxone_event_trigger[False]` | failed-with-defect |
| no editor link (`link = None`) | the booted-house test (blueprint link assertion) | failed-with-defect |
| no `automation_reloaded` listener | `test_the_review_lists_the_findings_as_markdown_and_rebuilds_on_reload[legacy_v5-False]` | failed-with-defect |
| issue rewritten at any phase (no `phase == done` gate) | `test_a_corrupt_snapshot_finishes_best_effort_not_as_a_failed_setup[legacy_v5-False]` | failed-with-defect |

The `services.other` advice fallback is pinned by an assertion pair that fails
without it (before the fix the booted render printed the raw key
`services.loxone_miniserver_message`).

## 4. Evidence tags

* All walk patterns are **[D]** Home Assistant behaviour (the core paths cited
  in the module docstring and per function: `automation/util.py` raw_config and
  `UnavailableAutomationEntity`, `blueprint/models.py async_substitute`
  merging the instance `id` — the booted test proves the link survives,
  `config.py async_hass_config_yaml` for the read-only reload) or **[O]** the
  frozen names of `services-and-events.md` §1/§2/§5 and `storage-layout.md` §3.
* **[I]**: which event data keys real installs read (`LC-I.F7-3`, still open —
  the `DATA_KEY` finding lists every off-§2 key, as the card orders, and the
  advice text is conditional on the bridge's frozen key set). No `LC-C.5-*`
  entry was added: nothing in this WP rests on unverified hardware behaviour —
  the scan is pure config analysis. The `loxone.refresh_token` field recording
  is live in the finding detail (`(call fields: …)`, names only); there is no
  real-install corpus in the clean room, so what real calls pass will be known
  from users' own review issues once shipped.
* `script_reloaded` does **not exist** in Home Assistant 2026.11: `grep -r
  script_reloaded` over the installed `homeassistant/` package returns 0
  matches (the card's R8 timing note predates its removal). The listener is
  registered as the card requires and costs nothing; script edits surface with
  the next automation reload or restart. `automation_reloaded` is fired at
  `automation/services.py:59` — the reload test drives the real service.

## 5. Deviations and owner items

1. **D8 unanswered → README default implemented**: the old auto-created groups
   are dropped and every `group.loxone_*` reference is a finding. Recorded in
   `docs/decisions/C.5-scanner.md`; if the owner decides to recreate groups,
   only the one `advice.group` translation key changes. **Owner question
   (D8, unchanged): drop the legacy auto-groups (room/scene views) for good,
   or recreate an equivalent?**
2. **One extra `FindingKind`: `select_option`.** The card demands the B.17
   pattern (stored `Off`/`Auto`/`Shade` literals) but its enum has no kind for
   it, and every listed kind would be a lie for it. Added `select_option` with
   its own header/advice; findings only survive when the target select is a
   taken-over entity of this integration (registry check, tested both ways).
3. **The review keeps C.3's four placeholders** (`findings`, `dropped_options`,
   `not_continued`, `not_moved`) instead of inventing a new shape, so C.3's
   tests and C.4's finish flow keep working; `{findings}` is now grouped
   Markdown capped at 50 + "and N more". The fix flow closes the issue only
   when findings, refusals and dropped-option notices are empty **and** the
   not-continued notices have been accepted once (Submit) — marker
   `review_closed` in `data.takeover` (`TAKEOVER_KEY_REVIEW_CLOSED`), because
   "the issue disappears when the list is empty" cannot mean silently
   forgetting the not-continued notices C.3 introduced: a scan finding always
   reopens the issue, the notices alone do not hold it open after one accept.
4. **Translation loading is bounded** to this domain's `issues` category
   (`async_translations_loaded` → fetch → `async_get_cached_translations`):
   the first full `async_get_translations` build delayed the entry-task scan
   enough to leave a pending task at teardown in tests; the bounded load reads
   the same catalog the UI would and never fails the scan.
5. `Finding` carries one extra field beyond the card's list: `entry_id` — the
   per-entry binding of registry findings (a scan is install-wide, the issue
   per-entry; without it two taken-over Miniservers would each list the other's
   records).
6. Nothing left in the library: no `aioloxone` change was needed (the scanner
   never talks to a Miniserver).

Rendered issue for the fixture house (captured from a real booted run of this
tree — the booted test asserts the same content):

```
**Automations and scripts still calling the old integration (4)** - Replace the call with the new action named on the line.
- [Old Alarm Watcher](/config/automation/edit/fixed-id-1) at `$.actions[0].action`: loxone.miniserver_message - this old service has no new-domain equivalent; re-do the step with the new actions or entities
- [Blueprinted](/config/automation/edit/bp-instance-1) at `$.actions.action`: loxone.miniserver_message - this old service has no new-domain equivalent; re-do the step with the new actions or entities
- [Broken But Listed](/config/automation/edit/broken-id-1) at `$.actions[0].action`: loxone.reload - reload the entry from the integration page
- [Old Scene](/config/script/edit/legacy_scene) at `$.sequence[0].action`: loxone.updatetoversion10 - this old service has no new-domain equivalent; re-do the step with the new actions or entities

**Triggers on the old loxone events (1)** - The takeover replays these event names only while its compatibility switch is on, and only with the documented payload; move to the new event entities or state triggers.
- [Old Alarm Watcher](/config/automation/edit/fixed-id-1) at `$.triggers[0].event_type`: loxone_event

**References to the old automatic groups (2)** - The new integration creates no automatic groups: the Loxone room is the device's area, and an area or a group you make yourself replaces the saved view.
- [Old Alarm Watcher](/config/automation/edit/fixed-id-1) at `$.actions[1].target.entity_id`: group.loxone_home
- **Yaml Without Id** (automations.yaml) at `$.actions[0].target.entity_id`: group.loxone_evening

**Triggers reading event data keys the takeover does not replay (1)** - The compatibility bridge replays exactly the documented keys plus entry_id; a key outside them never arrives - drop the read or rework the trigger.
- [Old Alarm Watcher](/config/automation/edit/fixed-id-1) at `$.conditions[0].value_template`: button
```

(The YAML platform sensor, the select-option finding and the not-continued
group are covered by their own tests rather than by this particular house; the
`not_continued` placeholder of the same run named all eight C.3 records.)

## 6. Final run last lines (foreground, committed tree)

```
uv sync --frozen                     Checked 135 packages in 4ms
uv run --frozen pytest -q            462 snapshots passed.
                                     1830 passed, 9 skipped, 7 warnings in 350.08s (0:05:50)
uv run --frozen ruff check .         All checks passed!
uv run --frozen ruff format --check . 165 files already formatted
uv run --frozen mypy                 Success: no issues found in 166 source files
scripts/build_strings.py --check     generated translations and icons are up to date
scripts/gen_entity_names.py --check  entity_names.json is up to date
scripts/check_coverage.py            100 % file diagnostics.py: enforced
                                     Coverage gate passed for 58 modules.
uv run --frozen prek run --all-files 18 hooks, all Passed
floor (pytest-ha202611, PYTHONPATH=../aioloxone/src:.)
                                     1830 passed, 9 skipped, 8 warnings in 353.46s (0:05:53)
HA 2026.9 row                        skipped: below floor
```

## 7. Process note

Two delegated fixer lanes were dispatched early in this WP (test writing);
both stalled, were cancelled, and **never wrote a byte to this worktree** —
their self-reports described files and runs that did not exist (one admitted
it in its last message). Everything committed here was written and verified
directly in this tree; `git log -p` shows no other authorship.

## 8. Review round 2 (fixes for review `C.5-review.md`, 2026-11-22)

Rebased onto main `b81f9d0` first (B.7); the post-rebase full suite showed
exactly the predicted merge regression -
`test_a_late_review_line_after_a_restart_rebuilds_the_whole_issue` failed
`AssertionError: assert 'unknown' == 'none'` (H2). One small commit per item,
each preceded by a test that failed on the previous commit; every failing line
below is the real first failure, not a paraphrase.

| Item | Change | Commit | Red first (real failing line) |
|---|---|---|---|
| H1 | every rebuild reads the `review_closed` marker: `accepted = accept_not_continued or record.get(TAKEOVER_KEY_REVIEW_CLOSED) is True` | `ad6725b` | `test_an_accepted_review_stays_closed_through_reloads_and_restarts`: `AssertionError: assert ('loxone_miniserver', 'takeover_review_01M81T8MG3E…') not in {…}` |
| H2 | the late line goes through `scanner.async_schedule_review` (record append, rebuild, `findings=None`/"unknown" retired); a late line clears a standing accept | `b4adb5e` | `test_a_late_not_continued_line_rebuilds_the_real_review`: `AssertionError: assert False` on `after.is_fixable`; reopen case: `assert ('loxone_miniserver', 'takeover_review_01M81THKDWRV…') in {…}` (issue absent) |
| M1 | no `script_reloaded` exists on 2026.11: listen for `call_service` filtered to `script.reload` (callback filter on the event **data**, `core.py:1724`), rebuild one second later (restarting debounce) | `50666fa` | `test_a_script_reload_rebuilds_the_review`: `AssertionError: assert 'loxone.updatetoversion10' in 'none'` |
| M2 | the select finding also requires `translation_key == sun_automation` (exported from `select.py`) - a taken-over radio output named `Off` is the owner's word | `e94cb77` | `test_select_option_finding_needs_a_taken_over_select`: `Left contains one more item: 'select.loxone_miniserver_scanner_test_radio: option Off -> off'` |
| M3 | `event_type` lists judged per item via `_as_names`; dot reads `trigger.event.data.<key>` matched (`get` excluded); the two `trigger.data.…` patterns retire - the trigger variable has no `data` key (`triggers/event.py:251`); tests retargeted and the dead spelling pinned | `847fb06` | list row: `AssertionError: [] != [('event_trigger', 'loxone_event')]`; dot row: `assert [] == ['button']`; pin row: `assert ['button'] == []` |
| M4 | adoption stores the dropped-options text in `data.takeover` (`TAKEOVER_KEY_DROPPED_OPTIONS`); the scanner falls back to the record, never the issue's placeholders | `4875683` | `test_dropped_options_are_read_from_the_record_once_the_legacy_entry_is_gone`: `AssertionError: assert 'none' == 'generate_groups'` |
| M5 | `_create_review_issue` takes the rendered text; C.3's two writes go through `scanner.async_render_findings` - one owner of the body | `18f4c11` | `test_the_adoption_writes_the_rendered_findings_text_never_a_bare_count`: `AssertionError: bare count in the findings paragraph: '0'` |
| M6 | group references use `finditer` (two groups in one string are two findings); unreferenced live `group.loxone_*` states become GROUP findings (source REGISTRY, "Home Assistant groups"); owner decision: **no area named** - §5 promises one but gives no rule (`LC-C.5-1`) | `c28f79d` | `AssertionError: [('group', 'group.loxone_alpha')] != [('group', 'group.loxone_alpha'), ('group', 'group.loxone_beta')]`; `assert 'group.loxone_attic' in {…}` |
| L1 | `domain: loxone` only counts on a device node (carries `device_id` or is typed `device`) | `2474ef0` | `AssertionError: [('device_automation', 'loxone')] != []` |
| L2 | service match is a word-opening prefix `(^|[^\w])loxone\.` - `myloxone.do_it` is somebody else's | `83fe012` | `[('service', 'myloxone.do_it'), ('service', 'notifies.loxone.too')] != [('service', 'notifies.loxone.too')]` |
| L3 | under a `loxone_nfc_auth` trigger the four documented §2 keys (`uuid`, `name`, `user`, `code_date`) are not data-key findings | `40d81f5` | `Left contains 4 more items, first extra item: Finding(kind=<FindingKind.DATA_KEY: 'data_key'>, … detail='code_date' …)` |
| L4 | `advice.event_trigger` split: only `loxone_event`/`loxone_nfc_auth` are replayed; `loxone_send[_secured]` are inbound commands - point at the send actions | `c2bd98f` | text change, no failing test (the old wording was asserted nowhere; translations-sync check guards it) |
| L5 | `async_count_findings` counts AUTOMATION/SCRIPT sources only - another entry's notices and registry leftovers no longer inflate the dry-run number | `9691234` | `test_the_confirm_dry_run_counts_only_automation_and_script_references`: `assert 1 == 0` |
| L6 | `[`, `]`, `*` and backtick escaped in aliases before the Markdown line | `dbd2389` | `test_owner_aliases_are_escaped_before_the_markdown_line`: the assertion for the escaped link head failed - the raw owner alias `[Alarm ] [ * `hot`]` reached the rendered line |
| L7 | decision doc quotes `advice.group` as shipped | `afc7dd8` | docs only |
| L8 | troubleshooting row: install-wide findings repeat per taken-over entry | `fc7d078` | docs only |

### Owner decisions recorded (also in `docs/decisions/C.5-scanner.md`)

1. **D8 settled:** drop the auto-groups; every `group.loxone_*` reference is a
   finding, and unreferenced groups still served are listed too. No area is
   named for any group - §5's sentence promises "the area that replaces
   each", but §5 names none for any specific group and no rule maps one
   ("name no area §5 does not give", Q1; `LC-C.5-1` records what real
   installs would have to show).
2. **Submit holds** even while the accepted "not continued" lines are still
   listed, and keeps the K-17 cleanup gate open (H1).
3. **Script re-scan** rides the `call_service` event filtered to
   `script.reload`, debounced one second (Q3, chosen over weakening the text).
4. **A late B.7 line after Submit reopens** the review: the accept covered the
   list as it stood (Q4, implemented in H2).

### Deviations of this round

- The health-test flake fix (wait for the `/jdev/sys/info` reply, not the
  request) **rode in the H2 commit** `b4adb5e`: on the merged tree the hook's
  fast suite was red with either change alone, so neither could land first
  (stated in the commit body).
- M2's test extension changed one existing expectation (`ours` now carries the
  `sun_automation` translation key) because the review itself showed the old
  expectation was the false positive; nothing else was loosened.
- L4/L7/L8 change wording and docs; no behavior test exists to fail first, so
  they are honest no-test rows above.
- Machine load during this session (a local model benchmark) produced three
  unrelated timing flakes in hook runs (`test_a_switch_link_sends_on_and_off`,
  two health tests); each was proven pre-existing or fixed properly above, and
  the commits were re-run to green.

### Final runs, round 2 (foreground, committed tree)

```
uv run --frozen pytest -q            472 snapshots passed.
                                     1885 passed, 9 skipped, 7 warnings in 493.57s (0:08:13)
scripts/gen_entity_names.py --check  entity_names.json is up to date
scripts/gen_supported.py --check     docs/supported-controls.md is up to date
scripts/build_strings.py --check     generated translations and icons are up to date
scripts/check_coverage.py            Coverage gate passed for 58 modules.
uv run --frozen prek run --all-files 18 hooks, all Passed
scripts/check-aioloxone-ref.sh       OK: aioloxone resolves to … at a6c021f… == …/aioloxone@main
floor (pytest-ha202611, PYTHONPATH=../aioloxone/src:.)
                                     472 snapshots passed.
                                     1885 passed, 9 skipped, 8 warnings in 358.91s (0:05:58)
HA 2026.9 row                        skipped: below floor
```

## 9. Review round 3 (fixes for review `C.5-review-r2.md`, 2026-11-22)

Branch at `a8a17d9` (round 2 tip), review verdict MERGE-WITH-FIXES: one new
finding (R2-H1) and seven low items. One small commit per item, each preceded
by a test that failed without the fix; every failing line below is the real
first failure (defect probes were made by editing the fix away and back, never
by touching the committed tests).

| Item | Change | Commit | Red first (real failing line) |
|---|---|---|---|
| R2-H1 | owner decision (a): `adopt.judge_first_mood_list` marks each controller's first post-takeover list in the new persisted `data.takeover` key `mood_lists_judged`; until then the scene sweep reports unbacked adopted rows whatever the gate says, so Submit can no longer beat the first list into a silent delete | `abc52e8` | `test_the_first_mood_list_after_a_submit_reports_its_row_and_reopens_the_review`: `AssertionError: assert {'switch.inte…no_plan_row'} == {'scene.kitch…no_plan_row'}` - extra in the expected set: `'scene.kitchen_loft: no_plan_row'` (test_adopt_scenes.py:350, the reviewer's exact silent-delete shape, now driven through the real Submit → first-list path) |
| R2-L1 | new test pins the M1 mechanism: 200 unrelated service calls and a `script.turn_on` schedule no rescan; three `script.reload` calls fold into one rebuild; unload cancels the pending debounce | `7c6e679` | by mutation: filter returning `True` → `assert ['01M82AJ54K1TEHJBGHRCMFQ9R4'] == []`; debounce not restarted → `Left contains 2 more items, first extra item: '01M82AJC0DEPSB9YMW1X9S363B'` |
| R2-L2 | the accept test now also drives the debounced script rebuild and a simulated whole-HA restart (scan waits for STARTED, marker and closed review survive) | `706ed10` | by mutation: round-1's unread-marker defect → `assert ('loxone_miniserver', 'takeover_review_01M82AWZ9A0R5RQDW5F5K5CJHY') not in {…}` at the script-reload step; scanning at setup instead of at started → `assert ['scan'] == []` |
| R2-L3 | the broken-reply health test waits for the first reply to be **parsed** (`state.sys_info`) before serving the broken one and jumping the clock - the reviewer's remedy, all assertions kept | `b95dc19` | reviewer environment only: 3 of 3 fail `AssertionError: assert 'LoxoneTimeoutError' == 'LoxoneProtocolError'` with a 50 ms reply delay in the fake (the jump fires the in-flight read's timeout). On the work machine the in-flight timer never fired (both shapes green with a 300 ms injected delay), so the red line quoted is the review's reproduction, honestly marked as not locally re-failable |
| R2-L4 + WP-C.6 wording | description, fix-flow step and `docs/integration.md` say what Submit actually accepts (the "not continued" records **and the dropped groups** while the scan list is empty), and the shim window is worded as C.6 decided: never switched off by the integration, a repair issue at the window's end, removal only in a later integration release, events replayed only while the *legacy compatibility* option is on | `9cd3a41` | wording, no behaviour test; translations sync guards it |
| R2-L5 + R2-L8 | adoption snapshots `group.loxone_* → members` into `data.takeover` (`dropped_groups`); the review lists from it (live states still add missed spellings), the lines are an accepted notice Submit clears, and a line names the replacing area only when every member device shares one (§5's exact rule; `LC-C.5-1` closed without a hardware run); new `dropped_groups` placeholder + `group_area` string | `6956d5f` | by mutation: old accept rule → `assert 'form' == 'create_entry'` (Submit could not clear); snapshot ignored → `assert 'group.loxone_attic' in 'none'` after the states go away; lenient area rule → `assert 'group.loxone_mixed (area' not in 'group.loxon…ea: Kitchen)'` |
| R2-L7 | dot reads exclude the dict's own members (`get`, `keys`, `items`, `values`, `pop`, `popitem`, `update`, `setdefault`, `clear`, `copy`, `fromkeys`) and dunder reads | `c9cf0bb` | by mutation (filter removed): `assert ['__str__', 'items', 'keys'] == []` |
| R2-L6 | the debounce comment names why there is nothing to wait for: `script/services.py:_reload_service` fires no event after `async_process_config` and `script_started` is the domain's only script event; automation's event has no such gap (fires after re-setup, `automation/services.py:59`) | `6da5e44` | comment only |

### Owner decisions recorded (also in `docs/decisions/C.5-scanner.md`)

1. **R2-H1 option (a):** a per-controller "first mood list judged" marker in
   `data.takeover` gates the report-before-delete rule; until set, unbacked
   adopted rows are reported regardless of the review's shape (the late line
   reopens; nothing is deleted unseen); once set, normal behaviour.
2. **R2-L8:** name a replacement area for a dropped group **only** when all
   its member devices share one area (quote: §5 "the Loxone room becomes the
   device's **area**"); otherwise name none; `LC-C.5-1` updated accordingly.
3. **R2-L4:** describe the exact acceptance window rather than accepting
   findings on Submit (an unread finding must not be accepted by a click
   meant for the notices).

### Deviations of this round

- The `TAKEOVER_KEY_DROPPED_GROUPS` constant rode in the **R2-H1 commit**
  `abc52e8` (both new `data.takeover` keys were added to `takeover/__init__.py`
  in one edit; the constant was inert until `6956d5f`).
- The R2-L4 wording and the WP-C.6 alignment edit the **same sentences** of
  one description string and landed as one commit (`9cd3a41`); R2-L5 and
  R2-L8 share the snapshot format and the renderer and landed as one commit
  (`6956d5f`), each item still carrying its own mutation proof above.
- R2-L3's red is the reviewer's, not a local one: the injected-delay race
  never fires the in-flight aiohttp timer on this machine (verified by probe);
  the added wait removes the window by construction.

### Final runs, round 3 (foreground, committed tree)

```
FINALRUNS
```
