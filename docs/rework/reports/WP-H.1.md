# WP-H.1 run report — the health live findings: degrade on refusal, scrub the serial everywhere

| | |
|---|---|
| Package | WP-H.1 — F-1 (refused `/jdev/sys/info` degrades cleanly), F-2 (diagnostics serial leak in Message Center uuids), F-3 (live results recorded) |
| Branch | `wp/H.1-health-live-findings`, off `main` at `59468e2` |
| Worktree | `~/github/wt/H.1/ha-loxone-miniserver`; library `~/github/wt/H.1/aioloxone` detached at library `main` (with WP-L.3, `07220c9`), read-only throughout |
| Written | `health.py`, `issues.py`, `diagnostics.py`, `strings/{en,de,nl,cs}/issues.json` + generated `strings.json`/`translations/*`, `icons` untouched, `tests/health/test_health.py`, `tests/diagnostics/test_diagnostics.py` + reviewed `.ambr`, `tests/test_quality_scale.py`, `LIVE-CHECKS.md`, `CHANGELOG.md`, `docs/integration.md`, this report |
| Not written | the library, `unique_ids.py`, `tests/snapshots/entity_names.json`, `AGENTS.md`, the spec, `tests/fixtures/recorded/**`, any device on the network |
| Evidence | F-1/F-2/F-3 = the coordinator's live checks at the owner's house 2026-11-25 (Gen 1, firmware 17.3.11.10, test HA main `59468e2`, library `9af5803` + WP-L.3) [O]; refusal semantics per library `LC-L.1-1` and `WP-L.3`; repair rule per `quality_scale.yaml`/checklist §`repair-issues` |
| Coverage | per-module gate passes: *check_coverage: Coverage gate passed for 62 modules*; `diagnostics.py` stays at 100 % (enforced) |

No push, merge, tag, issue or PR; no `git stash`, `--no-verify` or guard-bypass
variables; no AI attribution or `Signed-off-by` trailers; every `uv` call
`--frozen`; no LAN host contacted; no owner serial, host, name or room in any
file, command output or in this report.

Commits, oldest first:

| commit | subject |
|---|---|
| `a7aa838` | fix(health): degrade cleanly when the Miniserver refuses the sys_info read |
| `f4a6770` | fix(diagnostics): replace the serial in every spelling, keys included |
| `c5df31d` | docs(live-checks): record the 2026-11-25 house results for B29-1, F9-5, C.3-2 and R.5a-8 |
| `7d0fd7b` | docs: tell the owner what a refusing Miniserver looks like |
| this report | `docs/rework/reports/WP-H.1.md` |

---

## 1. F-1 — a refused health read is a degraded fact, not an error loop (item 1)

**The observation [O].** The owner's Gen 1 (fw 17.3.11.10) refuses `/jdev/sys/info`
to the integration's app token (permission 4): the `?autht=` token form answers
HTTP 200 carrying LL Code 403, the authenticated websocket answers
`dev/sys/info` with LL 403, and the same user over a password login gets the
XML. Since WP-L.3 the library raises `LoxoneCommandRejected` for that answer
instead of returning the envelope as text; before this package the integration
logged "The /jdev/sys/info health read failed (LoxoneError…)" on every pass and
the sys_info sensors sat `unknown`.

**Any code, not just 403 — per the library report.** The integration branches
on the *class*, never on a code. WP-L.3 §1: "A refusal is an `LL` envelope
carrying a **concrete code outside the 2xx band**", and the class is the
contract's own row: "`LoxoneCommandRejected` — the contract §'Errors' row for
exactly this: *'non-success LL `Code` (carries `code`)'*, whose Home Assistant
mapping is the plain `HomeAssistantError`". So `except LoxoneCommandRejected`
catches the refusal however the device numbers it (403 observed; the class
docstring lists 404/500 meanings too), and nothing maps it to reauth —
`LoxoneAuthError` is the reauth family and is **not** what the library raises
here [O: the same user under basic auth serves the XML, so a reauth would heal
nothing].

**Owner decision, implemented:**

- **Unavailable, not unknown, not an error.** `HealthState.sys_info_refused`
  stands between the pass and the sensors: `LoxoneHealthSensor.available` is
  `super().available and connected and not refused`. A refusal landing after
  successful reads flips existing sensors to `unavailable` (a `refresh()` write
  per sensor, `hass`-guarded); a read that succeeds again clears the flag and
  re-renders availability even when the counters did not change. A device
  refused **from its first pass** grows no sensors at all — that is B.29's
  frozen rule ("an entity is built for a key only once a pass has actually
  reported that child"), kept verbatim; the repair issue is then the only, and
  sufficient, visible channel.
- **Back-off — re-read only after a reconnect.** Why the design supports this
  and nothing longer: `health.py` owns exactly two pass triggers (the 15-minute
  timer and the reconnect `kick()`, D20). The refusal rides the token's *rights*
  [O LC-L.1-1], a per-session property — the timer re-asking every 15 minutes
  can learn nothing a second time, and a reauth or reconfigure *reloads the
  entry*, recreating the monitor with a fresh flag. So the only trigger that
  can legitimately answer differently is a new session: `CONNECTED` sets
  `_sys_info_retry`, the next pass re-reads once, and a fresh refusal degrades
  again. No new timer was invented.
- **Logged once, no stack trace.** On the transition into refusal: one
  `_LOGGER.warning` naming the LL code and entry, no `exc_info`; while the
  refusal stands the read is not attempted, so nothing logs again (pinned by
  the test counting `caplog` records across two later passes). One
  `last_errors` row (`LoxoneCommandRejected` — class name only) per episode.
- **One repair issue.** Chosen over per-sensor text because the quality scale
  backs exactly this channel: rule `repair-issues` (checklist: *"Issues only
  for user-fixable problems, actionable text"*, reviewed as *"what, why,
  numbered steps, expected result"*), and this one is user-fixable — grant the
  right in Loxone Config. HA gives no supported per-entity "why are you
  unavailable" text, and half the affected boxes have **no** sensors at all.
  `issues.async_raise_sys_info_refused` raises `sys_info_refused_<entry>`
  (pattern extended; `config_entry_id=` as everywhere), the refresh drops it
  when a read succeeds again, and it is **not** the `user_rights` repair:
  nothing decodes `token_rights` here (that `LC-I.G10-1` gate stands) — the
  refusal is direct protocol evidence. Text ships in en/de/nl/cs
  (`build_strings --require-complete` green).
- **Everything else keeps working, no reauth.** The mirror, the issue checks
  and diagnostics run on every pass regardless (pinned:
  `message_entries_checked is True` while refused), and the refused test asserts
  `hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []`.
- Diagnostics: the health section carries `sys_info_refused` (one reviewed
  snapshot line).

**Tests and non-vacuity** (`tests/health/test_health.py`, both drive the fake's
WP-L.3 `set_read_refusal(403)`):

- `test_a_refused_health_read_degrades_the_sensors_and_raises_one_repair` —
  sensors `unavailable`, entry LOADED and connected, no flow opens, issue bound
  with its translation key, exactly one warning line without `Traceback`,
  re-pass repeats neither, clear + reconnect brings `"7"` back and drops the
  issue.
- `test_a_read_refused_from_the_start_grows_no_sensor_and_backs_off` — one read
  at setup, none across two timer passes, the second read only after
  `Fault.CLOSE_CODE` — the reconnect is the retry point.

Fails-before, pasted verbatim (tree before `a7aa838`):

```
FAILED tests/health/test_health.py::test_a_refused_health_read_degrades_the_sensors_and_raises_one_repair - AttributeError: 'HealthState' object has no attribute 'sys_info_refused'
FAILED tests/health/test_health.py::test_a_read_refused_from_the_start_grows_no_sensor_and_backs_off - AttributeError: 'HealthState' object has no attribute 'sys_info_refused'
```

The pre-existing `test_a_401_on_the_health_read_starts_no_reauth_and_keeps_the_entry`
(auth-family HTTP 401 → no issue at all) still passes unloosened — the new
issue rides only the `LoxoneCommandRejected` path. `test_issue_ids_are_safe`
gained the new prefix (additive).

## 2. F-2 — the serial leaked in every case but one (item 2)

Message Center entry uuids end in the serial *as the device spells it inside
the uuid* (`…-ffff<serial>`, lower-case), while `probe.serial` — what
`_redact_serial` compared — is the entry's own upper-case spelling; the exact
`.replace()` never fired and `data/health/message_entries/*/entry_uuid` shipped
the serial. The one walk now compiles the serial case-insensitively and
rewrites **every string key and value** (shapes preserved, `<serial>`
placeholder), covering uuids and both payloads.

`test_the_serial_never_survives_in_any_spelling` answers the block's
`getEntries` with a serial-bearing uuid, mirrors it through one health pass and
screens the entry payload case-insensitively, asserting the redacted uuid
shape `00000000-0000-0000-0000-ffff<serial>`. Fails-before, pasted verbatim:

```
FAILED tests/diagnostics/test_diagnostics.py::test_the_serial_never_survives_in_any_spelling - AssertionError: assert '00000000-000...f504f94000001' == '00000000-000...-ffff<serial>'

  - 00000000-0000-0000-0000-ffff<serial>
  + 00000000-0000-0000-0000-ffff504f94000001
```

## 3. F-3 + F-1 in LIVE-CHECKS.md (item 3)

- `LC-I.B29-1` (the health check): **partly open** — on the house box the
  comparison cannot run for the integration at all (token refused, cross-cited
  to library `LC-L.1-1` [O]); the WP-H.1 degradation is recorded as what ships
  and the Pass criteria await a box/user whose token form answers. Nothing
  passed here.
- `LC-I.F9-5` (ventilation): **passed** re-check — `temperatureIndoor −99`
  reads unknown and the `has* false` rows are absent, exactly as WP-LF.1/2
  filed it (2026-11-25, fw 17.3.11.10). No code change.
- `LC-C.3-2` (takeover `no_plan_row`): **partly open, passed so far** — dry run
  on a copy of the live config: 39/39 devices, 160/160 entities continued, one
  accepted `domain_change` (named as such), no review findings, so the
  not-continued list is empty on the house config; the real-takeover cross-check
  stays open.
- `LC-R.5a-8` (mood identifiers): **partly open, passed so far** — 46 mood
  scenes present, activating a mood switches the circuits, and the dry run
  continued them all; the raw id spelling in the structure file itself was not
  printed, so the check stays open for other firmwares.

All four carry the date and firmware 17.3.11.10; no host, serial, name or room.

## 4. Docs and changelog (item 4)

`CHANGELOG.md` `## Unreleased` gains `### Fixed`: the refused-read degradation
(what the owner sees, what to do, what is not affected) and the serial-scrub.
`docs/integration.md`: the connection section's push/polling bullet states the
degradation, and the Troubleshooting table (the issues' `learn_more_url`
anchor) gains the symptom → description → resolution row. `tests/test_docs.py`
and the docs page tests green unmodified.

## 5. Commands, final tree, foreground

Each with `--frozen` at HEAD `7d0fd7b`; last line pasted verbatim.

| command | last line |
|---|---|
| `uv run --frozen pytest -q` | `2094 passed, 4 skipped, 7 warnings in 375.78s (0:06:15)` (also `472 snapshots passed.`) |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `191 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 192 source files` |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` (`100 % file diagnostics.py: enforced`) |
| `uv run --frozen prek run --all-files` | every hook `Passed` (final: `pytest (fast subset, no network).....Passed`) |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/H.1/aioloxone at 07220c9… == /Users/alexandergeeraerts/github/aioloxone@main` |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `2094 passed, 4 skipped, 8 warnings in 374.03s (0:06:14)` |

## 6. Open items for the owner / coordinator (nothing invented here)

1. The LC-L.1-1 carrier question (WP-L.3 §5.3) is untouched: this package makes
   the refusal *visible and quiet*, not readable. If the Gen 2 half also
   refuses, the same degradation covers it.
2. The repair is intentionally not fixable (no Submit flow): the owner acts in
   Loxone Config; a "reload entry" fix button would be cheap but the `weak_password`
   precedent is a flow that can *complete* the fix — this one cannot.
3. On a never-read box the health sensors do not exist (B.29 frozen rule kept);
   if the owner wants the 26 keys visible-as-unavailable from the first boot,
   that is a spec decision for `sensor.md` §8.1, not a WP-H.1 choice.

## 7. Constraint log

Library, `unique_ids.py`, `entity_names.json`, `AGENTS.md` and the spec
untouched; `tests/fixtures/recorded/**` untouched; no existing test loosened
(the two additions and one additive prefix list are the only test edits); no
new protocol code; no new public error class; no secret, serial, host, name or
room in code, tests, docs, logs or this report; nothing pushed.
