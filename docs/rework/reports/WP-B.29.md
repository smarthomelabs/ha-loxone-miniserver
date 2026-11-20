# WP-B.29 run report — diagnostics, system health, repairs and health sensors

Branch `wp/B.29-diagnostics-health-repairs` — six commits on `main`, the last one this
report. Worktree `~/github/wt/B.29/ha-loxone-miniserver`, library worktree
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
- **Diagnostics use the structure path** for the control payload (see §6, finding a);
  the serial is replaced by `<serial>` inside values, keeping id shapes; token
  validity ships relative. The snapshot renders the five NFC state uuids of the
  control's states *map* as `<credential-state-uuid>` — the repo's own gitleaks rule
  forbids any value, pointer included, next to those names in a committed file
  (found by the hook, fixed in the test, reviewed `.ambr` diff is 5 value lines).

## 3. Validation on the final tree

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
- `LC-I.B29-2` — `unsecurePass` as the weak-password signal: change to a weak
  password, expect the fixable `weak_password` issue and the reauth hand-over.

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

## 7. Definition of done, item by item

Hard rule 12: `prek run --all-files` and `pytest` pass on the pinned HA (§3), this
report is committed, `CHANGELOG.md` `## Unreleased` carries the WP. Snapshots updated
and reviewed (two platform `.ambr` gain 4+4 health-entity rows; the diagnostics
`.ambr` value-line change is in §2). `strings.json`/`translations/en.json` in sync
(generator `--check` above); `quality_scale.yaml` statuses true with enforcing tests
(`test_every_done_rule_is_enforced` green); user-visible behaviour documented in
`docs/integration.md`; live-check entries for both hardware assumptions (§5). The
non-vacuity proofs are §4 and named in the commit bodies.
