# WP-B.29 run report — diagnostics, system health, repairs and health sensors

Branch `wp/B.29-diagnostics-health-repairs` — fifteen commits on `main`, the last one
this report: six from the first pass (§1) and nine from review round 1 (§8). Worktree `~/github/wt/B.29/ha-loxone-miniserver`, library worktree
`~/github/wt/B.29/aioloxone` read-only throughout (no library file was touched; the
findings an upstream change would address are in §6). Nothing was pushed, merged,
tagged or published; no issue or pull request was opened, commented on or closed.
The live Miniserver and the owner's Home Assistant were never contacted — everything
runs against `aioloxone.testing`'s fake. No secret, password, hash, NFC state, real
serial, MAC, IP or house name appears in a file, a command output or this report;
test credentials are the synthetic canaries of `tests/diagnostics/test_diagnostics.py`.

Versions of the final tree: Home Assistant **2026.11.0**, `aioloxone==0.0.1`
(pinned in `manifest.json`, source `../aioloxone` per J-4).

## 1. What shipped, and the commits

| Commit | Area | What |
|---|---|---|
| `7706c0a` feat(health) | `health.py`, `issues.py`, `repairs.py`, `entry.py`, strings/icons fragments + generated files, `tests/health/`, `tests/repairs/`, two platform snapshots | The one health pass per entry: `/jdev/sys/info` every 15 min + once per reconnect, 26 frozen-key diagnostic sensors grown lazily per reported child, Message Center **mirror** (reads B.6's sensor entries, sends no command), issue re-check in one `async_refresh_issues` with a kept-when-uncheckable rule, `weak_password` fix flow that hands the owner to reauth, prefix fix-flow registry so WP-C.4 registers its own prefix without editing here |
| `039cf69` feat(system-health) | `system_health.py`, `tests/test_system_health.py` | One info row per entry id, fed only by the runtime and the health state — works offline, sends nothing |
| `1f9fc5f` feat(diagnostics) | `diagnostics.py`, `tests/diagnostics/` | Entry and device payloads through the one library hook + `async_redact_data` + a serial-inside-values walk; NFC states structurally absent; 100 % file with two syrupy snapshots and a leak test |
| `d4f36fe` quality(scale) | `quality_scale.yaml`, `tests/quality_scale/ownership.json`, `tests/test_quality_scale.py` | `diagnostics`, `repair-issues`, `appropriate-polling` → done with evidence; two new guards: safe issue ids (never NFC material) and health-key translations + icons |
| `f55a7c7` docs | `CHANGELOG.md`, `docs/integration.md`, `LIVE-CHECKS.md` | Unreleased entry, five Troubleshooting rows (the `learn_more_url` anchor), `LC-I.B29-1` and `LC-I.B29-2` |
| this report | `docs/rework/reports/WP-B.29.md` | — |

## 2. Decisions worth the reviewer's attention

- **Frozen key set.** `HEALTH_KEYS` copies the pinned library's 26
  `KNOWN_SYS_INFO_CHILDREN` tags once (verified `len(KNOWN_SYS_INFO_CHILDREN) == 26`)
  so a library or firmware rename cannot silently move a shipped unique id
  (`<serial>-health_<key>`). Children a device does not report grow no entity;
  unknown tags stay diagnostics-only (`LC-A.12-6`).
- **The pass sends no Message Center command.** The first implementation fetched
  entries itself and silently broke B.6's "the Message Center never polls" proofs.
  The shipped design mirrors `LoxoneMessageCenterSensor.entries` through the entity
  registry (unique id = block `uuidAction`, checked against this entry), so entries
  traffic stays exactly where B.6 pinned it. A block whose sensor never fetched is
  *not checked* — its issues are kept by the refresh instead of blinking.
- **One refresh, one pattern.** `ISSUE_ID_PATTERN` is owned by `issues.py`; the
  refresh wraps the check, never platform setup; every issue passes
  `config_entry_id=` (2026.11 rule), so unload and removal clean up by themselves.
  Mirror ids are the library's `message_center.<entry id>:<uuid>` via
  `message_center_issue_id` — the id format is never invented here.
- **`firmware_unsupported`** rides the library's pre-connect floor
  (CG-F12-6): `entry.py` raises the repair from `LoxoneUnsupportedError(reason=
  "firmware-below-floor")` and the entry exists in the registry while it is shown;
  a later healthy pass clears it.
- **Card deviations, kept and raised (not silent).** The card freezes the health
  key set "in the integration's id module" — `HEALTH_KEYS` ships in `health.py`,
  because `unique_ids.py` is on the owner's protected list and the set is a
  sensor-key table, not a unique-id format. The card names a "last boot" sensor —
  `Boot` is a root attribute, not a child, and `sensor.md` §8.1 is per-child, so
  no entity grows. Both are owner questions (§6 d, e), as is the narrower scope
  of `last_errors` (§6 f). Review round 1, finding 9.
- **Diagnostics use the structure path** for the control payload (see §6, finding a);
  the serial is replaced by `<serial>` inside values, keeping id shapes; token
  validity ships relative. The snapshot renders the five NFC state uuids of the
  control's states *map* as `<credential-state-uuid>` — the repo's own gitleaks rule
  forbids any value, pointer included, next to those names in a committed file
  (found by the hook, fixed in the test, reviewed `.ambr` diff is 5 value lines).

## 3. Validation on the final tree (first pass)

One serial full run after all five code/doc commits; every `uv` command `--frozen`.

```
$ uv run --frozen pytest
--------------------------- snapshot report summary ----------------------------
462 snapshots passed.
=========== 1638 passed, 9 skipped, 7 warnings in 303.45s (0:05:03) ============
```

```
$ uv run --frozen python scripts/check_coverage.py
  100.00     85/85   custom_components/loxone_miniserver/diagnostics.py
   96.36    181/184  custom_components/loxone_miniserver/health.py
  100.00     46/46   custom_components/loxone_miniserver/issues.py
  100.00     53/53   custom_components/loxone_miniserver/repairs.py
  100.00     24/24   custom_components/loxone_miniserver/system_health.py
100 % file diagnostics.py: enforced
Coverage gate passed for 56 modules.
```

`health.py`'s three uncovered lines are the `pragma: no cover` "no sensor platform
loaded" guard — unreachable while the entry forwards the sensor platform.

```
$ uv run --frozen pytest tests/test_quality_scale.py -q
22 passed, 9 skipped, 5 warnings in 34.56s        # skips are the todo rules owned by WP-B.30/C.9/C.10

$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date

$ uv run --frozen python scripts/build_strings.py --check
generated translations and icons are up to date
```

```
$ uv run --frozen prek run --all-files
protected files (owner-only list, licence, policy, released CHANGELOG).......................Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).........................Passed
guard parity (scripts/guard/* against PARITY.sha256).........................................Passed
agent files in sync with AGENTS.md...........................................................Passed
agent files meta test........................................................................Passed
pytest (fast subset, no network).............................................................Passed
```

(all 18 hooks passed; the tail is shown). 29 WP tests: `tests/health/` 5,
`tests/repairs/` 13, `tests/diagnostics/` 7, `tests/test_system_health.py` 4.

## 4. Non-vacuity proofs

`ALLOW_DIRTY=1 prove_nonvacuous.sh <defect.patch> <node>` — each fails with the
defect re-introduced and passes after the exact revert (the script hash-checks the
revert). Defect patches: `/tmp/wp29r/`.

| Defect | Node | Result |
|---|---|---|
| `d1_redact_off` — bare `to_jsonable(..., redact=False)` instead of the hook | `test_no_personal_value_survives_either_payload` | fails `1 failed`, passes `1 passed` |
| `d2_keep_credential_states` — NFC states not dropped from the state section | `test_device_diagnostics_snapshot` | fails `1 failed`, passes `1 passed` |
| `d3_no_config_entry` — issues created without `config_entry_id=` | `test_old_firmware_raises_firmware_unsupported_bound_to_the_entry` | fails `1 failed`, passes `1 passed` |
| `d4_poll_30s` — health interval 30 s instead of 15 min | `test_the_pass_polls_at_the_frozen_interval_only` | fails `1 failed`, passes `1 passed` |
| `d5_unconfirmed` — unverified writes mint an `unverified_writes_<entry>` issue | `test_unverified_writes_never_raise_an_issue` | fails `1 failed`, passes `1 passed` |
| `d6_no_health_state` — system health rows stop reading the health state | `test_the_rows_are_keyed_by_entry_id_and_carry_the_health_facts` | fails `1 failed`, passes `1 passed` |

Note on d2: the library already redacts credential-bearing text states **before
caching** (`transport/session.py`, "Redact a credential-bearing text state before it
is cached or delivered"), so no test can ever see a raw `lastcode` value in a
snapshot; the integration-level guard is that the five *keys* are absent from the
state section, and that is what the snapshot pins — hence d2's node. The two earlier
targets (`test_the_credential_secrets_are_absent_from_the_state_snapshot`,
`test_no_personal_value_survives_either_payload`) were verified VACUOUS for this
defect by the same script before the node was corrected.

## 5. Live checks opened (hardware assumptions still [I])

- `LC-I.B29-1` — the frozen `/jdev/sys/info` child set and counters against what the
  owner's Miniserver actually reports (sensors exist, values plausible).
- `LC-I.B29-2` — `unsecurePass` as the weak-password signal: read
  `unsecure_password` once in the diagnostics download while the current password
  stays as it is — **no change to the Miniserver, no password change** — and
  judge the flag against the password actually used for this user (wording
  aligned with `LIVE-CHECKS.md`, review round 1 finding 7; the entry now also
  cites `auth.md` §4.1 for the flag, not transport §3.6).

## 6. Findings for the library / owner (out of scope here, nothing changed)

- **(a) Bare-control redaction gap.** `redacted_payload(bare_control)` judges the
  control under its own class name and **keeps `control.name`**; only the structure
  path resolves it as an SR-7.5 personal field. The integration works around this by
  taking the entry out of the structure payload (documented in
  `_redacted_control_payload`); a library fix should make the class-name table apply
  to a directly serialised control too.
- **(b) No public recent-error or last-close counters.** The library exposes
  `ConnectionChanged.close_code` per event but no last-close or recent-error
  aggregate, so `HealthState` tracks those two itself (close code + last 10 error
  *class names*). If the library later ships them, `health.py` should defer.
- **(c) Fake-kit quirk observed.** With an entry whose platforms are only
  binary sensors, `session.sys_info()` on the fake timed out (`LoxoneTimeoutError`)
  during B.6 snapshot work; every entry that loads the sensor platform is fine.
  Not worked around here (the health pass records the failure as an error row by
  design); worth a look in `aioloxone.testing`.
- **(d) Owner question — card deviation, kept.** The card freezes the health key
  set "in the integration's id module"; `HEALTH_KEYS` lives in `health.py`.
  `unique_ids.py` is on the owner's protected-file list, and the set is a
  sensor-key table rather than a unique-id format (the ids themselves,
  `<serial>-health_<key>`, are built in `health.py`'s sensor). Move it only on
  the owner's word.
- **(e) Owner question — card deviation, kept.** The card names a "last boot"
  sensor. `Boot` is a root attribute of `/jdev/sys/info`, not a child, and
  `sensor.md` §8.1 keys entities per child, so no entity grows, and the
  root attributes (including `Boot`) are not shipped in the diagnostics either. Say the word if a root-attribute sensor should
  become a new pattern.
- **(f) Owner question — `last_errors` scope.** `HealthState.last_errors` is
  narrower than the card's "last N library errors": it records the health
  pass's own `sys_info` read and parse failures only (class name + moment).
  Feeding it from session events would duplicate what the connection signal and
  the recorded close code already carry. Kept as is; a rename to
  `last_health_errors` (or a wider feed) awaits the owner's choice. No
  behaviour changed (review round 1, finding 11).
- **(g) Library request (no `CG` number here — the library repo assigns it).**
  `session.sys_info()` → `reads._get` reads the whole body with
  `response.text()` before `parse_sys_info` applies `MAX_SYS_INFO_BYTES`, so
  the 1 MiB cap runs after the read and an endless reply is still read in
  full. Worth bounding the way `fetch_file` is bounded. Out of scope here
  (hard rule 3); recorded from review round 1, finding 12.

## 7. Definition of done, item by item

Hard rule 12: `prek run --all-files` and `pytest` pass on the pinned HA (§3), this
report is committed, `CHANGELOG.md` `## Unreleased` carries the WP. Snapshots updated
and reviewed (two platform `.ambr` gain 4+4 health-entity rows; the diagnostics
`.ambr` value-line change is in §2). `strings.json`/`translations/en.json` in sync
(generator `--check` above); `quality_scale.yaml` statuses true with enforcing tests
(`test_every_done_rule_is_enforced` green); user-visible behaviour documented in
`docs/integration.md`; live-check entries for both hardware assumptions (§5). The
non-vacuity proofs are §4 and named in the commit bodies. The card deviations and
the `last_errors` scope are raised as owner questions (§2, §6 d–f), not silent
choices. Review round 1's fixes, their proofs and the final-tree runs are §8.

## 8. Review round 2 — fixes for review round 1

Review round 1 (FIX-FIRST: one HIGH privacy leak, four MEDIUM, six LOW/INFO). Each
code item in one small commit, its test proven in the foreground before the fix;
the failing line below is the real output. No existing test was loosened; no
protected file touched; the library stayed read-only.

| Item (finding) | Change | Commit | Fails-before / evidence |
|---|---|---|---|
| 1 (HIGH) | Device states ship numeric and bool values verbatim, every other value as the marker `"<text>"`; the leak test plants name/IP/MAC/host/URL canaries in text states and screens the entry payload **and every device** of the entry | `36cbc29` | `test_text_states_never_ship_their_raw_values`: `tests/diagnostics/test_diagnostics.py:335 AssertionError: assert ['https://zqxcloud.invalid/status'] == []` |
| 2 | `/jdev/sys/info` children ship the numeric `n` counter only; unknown children ship tag names — no attributes | `b927c0c` | `test_sys_info_ships_counters_and_tags_never_child_attributes`: `AssertionError: {'LAN': {'ip': …, 'link': 'up', 'mac': …, 'n': '7'}} != {'LAN': 7}` (planted IP/MAC canaries elided here, present in the commit body) |
| 3 | Forbidden set derived from the library's `PERSONAL_FIELDS` (walk of `to_jsonable(structure, redact=False)` via `owner_hint` / `is_personal_field` / `mapping_values_are_marked`) plus host/user/password/token/NFC canaries; fixture plants every `msInfo` field; CHANGELOG sentence corrected (the quality-scale comment is now true as written) | `1bb004f` | Proven: `r3_host_not_redacted` (CONF_HOST out of the redaction keys) and `r3_serial_walk_off` (`_redact_serial` passthrough), each vs `test_no_personal_value_survives_either_payload` — `1 failed` with the defect, `1 passed` after revert; before the fix both defects were caught only by snapshots |
| 4 | `_take_message_entries()` left the `sys_info` `try` — a local read must not freeze the mirror when the health reply fails | `dfec4c1` | `test_a_failing_sys_info_read_does_not_stop_the_mirror`: `TimeoutError` from `wait_until` (`asyncio/timeouts.py:115`) — the mirror key never appeared |
| 5 | Test: `HTTP_STATUS 401` armed on exactly `/jdev/sys/info` → one error row, no `SOURCE_REAUTH` flow, no issue, entry `LOADED` and connected | `c296202` | Proven: `Non-vacuous: …test_a_401_on_the_health_read_starts_no_reauth_and_keeps_the_entry fails with r5_auth401_starts_reauth.patch applied (1 failed), passes without it (1 passed)`; the reviewer's defect was green against the whole suite before |
| 6 | Removed the four unsourced claims (reserve-a-slot + Air gateways + reboot; "Loxone can drop support…"; "(Loxone certificate or your own)"; "or wait for the next connection attempt" — the firmware error is a `ConfigEntryError`, reload only); regenerated `strings.json`/`translations/en.json`; same sentence out of `docs/integration.md`; LC-I.B29-2 cites `auth.md` §4.1 (TokenData, v16 p. 30), drops the Loxone Config user-settings claim, Pass/Fail read against the real password; §5 above aligned ("no password change") | `64662a9` | docs only |
| 7 (finding 8) | `kick()` during a running pass records one rerun, run in the `finally`; a third kick adds nothing — the standing `event_slots_exhausted` clears through the post-reconnect pass | `8da8c6c` | `test_a_second_kick_during_a_running_pass_schedules_one_rerun`: `TimeoutError` from `wait_until` on the second call (`asyncio/timeouts.py:115`) |
| 8 (findings 9, 11) | Card deviations and `last_errors` scope raised as owner questions (§6 d–f); behaviour unchanged | this report | docs only |
| 9 (finding 10) | The mirror test answers the fake from `copy.deepcopy(ENTRIES)` and clears its own copy | `0a1a920` | no new test: latent flake — any later test after the in-place `clear()` saw the emptied constant under random ordering |
| 10 (finding 12) | Recorded as a library request | this report | docs only (§6 g) |

**Floor-row fix found by the final checks.** The first floor-row run failed
`test_entry_diagnostics_snapshot`: with `PYTHONPATH=../aioloxone/src` the library
is imported without distribution metadata, `aioloxone.__version__` falls back to
`0.0.0+unknown`, and the snapshot pinned the installed `0.0.1`. The snapshot
already stabilises the integration and Home Assistant versions for the same
reason; the `aioloxone` key was missing from `VOLATILE`. Reviewed `.ambr` diff:
one value line (`51c0c24`).

**Final checks on the final tree** — one serial foreground run at HEAD
`51c0c24`; this report's own commit (docs only) is the single later change.
Every `uv` command `--frozen`. Last line of each, pasted verbatim:

```
$ uv run --frozen pytest
=========== 1643 passed, 9 skipped, 7 warnings in 327.05s (0:05:27) ============

$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 56 modules.

$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date

$ uv run --frozen python scripts/build_strings.py --check
generated translations and icons are up to date

$ uv run --frozen prek run --all-files
pytest (fast subset, no network).............................................................Passed   (all 18 hooks passed)

$ scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q
1643 passed, 9 skipped, 8 warnings in 320.56s (0:05:20)
```
