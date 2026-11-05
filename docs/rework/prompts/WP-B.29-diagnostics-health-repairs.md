# WP-B.29: Diagnostics, system health, repairs, `/jdev/sys/info` health sensors

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.29-diagnostics-health-repairs` off `main` |
| Depends on | WP-B.3, WP-B.5 (merged); WP-A.12 (`/jdev/sys/info` parser, MessageCenter model); library items **CG-F12-3** (`sys_info()`), **CG-F12-4** (`token_rights`), **CG-F12-5** (`session.https_status`), **CG-F12-6** (pre-connect firmware check — until it lands, see Goal 3's local 10.2 floor) and **CG-F12-9** (the serialisation redaction hook), each applied to `contract.md` and implemented on library `main`. Not WP-A.15 — diagnostics redact through the library hook, not the CLI redaction helper |
| Runs in parallel with | platform WPs, B.25, C.1 (this WP owns `diagnostics.py`, `system_health.py`, `repairs.py`, `health.py`, `issues.py`, `strings/*/{diagnostics,health,issues}.json`) |
| Size | M (≈ 2 days) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.29 -b wp/B.29-diagnostics-health-repairs main
cd ~/github/wt/ha-loxone-miniserver-B.29
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`docs/rework/research/07-platinum-gap-audit.md` §2.3 rows `diagnostics`,
`repair-issues`, §2.1 `appropriate-polling`;
`docs/rework/research/02-ha-best-practices.md` §1 (Gold `repair-issues`,
2026.11 `config_entry_id=` and `ir.async_refresh_issues`), §2.9;
`docs/rework/research/04-loxone-protocol-and-features.md` §2.12, §4
"System health and diagnostics", §5 S9; `docs/rework/00-rework-proposal.md`
§3 rule 5 (secrets) and §5.1 item 17.

## Goal

1. **Diagnostics** for the entry and per device, self-redacting through
   **one redaction path**: every payload that carries library data is
   serialised with `to_jsonable(..., redact=True)` /
   `aioloxone.redaction.redacted_payload` (contract gate **CG-F12-9**; the
   hook is off by default for general callers, but diagnostics must never
   call the unredacted path), and `async_redact_data` removes the
   integration-side credentials, tokens, salts, keys, visualisation codes
   and the five NFC credential states (`foundation.md` §10). **No second
   redactor, no local `TO_REDACT` list.** Personal data (serial, project
   name, location, user names — the library's `PERSONAL_FIELDS`) is proven
   absent by a leak test that asserts against `PERSONAL_FIELDS`
   themselves, not a hand list. Content: integration and library
   versions, HA version, firmware, Miniserver type, connection state and
   counters (public `SessionStats` counters — messages, reconnects, last
   close code, token valid-until as a relative time), structure summary
   (type counts, unsupported types), options, last N library errors.
   Snapshot-tested.
2. **System health**: per entry, redacted — never a serial, project name or URL
   in the clear (R7 `diagnostics`): reachable, connected
   since, firmware, event slots in use if known.
3. **Repairs** module with a fix-flow registry keyed by issue-id prefix
   (README §2: C.4 registers `takeover/repairs.py`), keys exactly per
   `services-and-events.md` §4:
   `firmware_unsupported` (the one spelling; **until CG-F12-6 lands**, run
   your own pre-connect check through the library's public
   `meets_minimum_firmware` against a **10.2** floor written in the
   integration — the library constant is still `(7, 0, 0)` — and delete
   the local floor in the same change that consumes the library signal),
   `user_rights` (**gated on `LC-I.G10-1` + CG-F12-4**: until a decodable
   rights source is recorded, the rights picture is diagnostics content,
   never an issue), `event_slots_exhausted` (library reported 4008 /
   LL 901), `weak_password` (the token data's `unsecure_password`, from
   `unsecurePass`), `certificate_expired` (`https_status == 2` — via the
   session once CG-F12-5 lands), Message Center entries (issue ids from
   the library's `message_center_issue_id`, never a locally invented
   format), **and no `command_unconfirmed` repair**: a per-control
   unconfirmed-command counter is not user-fixable from the Issues page
   (`services-and-events.md` §4 lists it as a non-repair) — keep the B.5
   `on_unverified` counter in diagnostics and the log. Every issue passes
   `config_entry_id=`; stale ones are cleared through
   `ir.async_refresh_issues` (2026.11) with an `issue_id_pattern` per key set
   that wraps the **check**, never `async_forward_entry_setups`; an issue that
   could not be re-checked this round (Miniserver offline, health key absent)
   is kept with `ir.async_keep_issue` so it does not blink; where two
   Miniservers can raise the same kind, the **entry id goes into the
   `issue_id`** because issues stay keyed by domain + issue id
   (`services-and-events.md` §4); and **nothing deletes this domain's issues by
   hand** — `config_entry_id=` issues go with the entry, so there is no cleanup
   loop in `async_remove_entry` and none in unload; **issue tests run on the 2026.11
   floor venv** (K-58: the 2026.10 bed cannot assert `config_entry_id=`).
4. **Health sensors** from `/jdev/sys/info` (`health.py`, consumed through
   the import lines B.5 pre-wires into `sensor.py` and `binary_sensor.py`
   — you never edit those two modules): one sensor per **known key** —
   the key set is **frozen in the integration's id module**, seeded once
   from `SysInfo.known_children` (`sensor.md` §8.1; the id module's frozen
   name is what `<key>` in `<serial>-health_<key>` uses, so a library or
   firmware rename cannot move a shipped id). Reboot reason, last boot,
   SD-card errors and usage, max heap, watchdog warnings, auth errors,
   socket errors, NTP errors; all diagnostic category,
   disabled by default except reboot reason. `/jdev/sys/info` is
   caller-initiated — the library never polls it: **B.29 owns the only
   poll timer** (`/jdev/sys/info` every 15 minutes and once after each
   reconnect, one owned task per entry, via the session's `sys_info()`);
   document this in `quality_scale.yaml` as the reason
   `appropriate-polling` is `done` (push for every control, a slow poll for
   health only).

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/storage-layout.md` §1 and §5 — what a stored entry holds and
  the redaction guarantees diagnostics, logs and events all share.
- `docs/spec/entities/services-and-events.md` §4 — the repair keys that already exist
  and the rule that a repair never carries a credential.
- `docs/spec/entities/foundation.md` §10.
- `docs/spec/entities/foundation.md` — what every entity shares: identity and the hub
  device (§1), naming (§2), state fan-out and availability (§3), the command path (§4),
  locked controls (§5), units and formats (§6), the shared on/off decoder (§7),
  attributes (§8), the frozen `device_type` labels (§9).
- The library, read-only: `git -C ~/github/aioloxone show main:<path>` for
  `docs/contract.md` and the library's `docs/spec/` — what `aioloxone` exposes and
  promises, so the platform stays thin.
- `LIVE-CHECKS.md` — recorded results (`F#<n>`, `LC-<WP>-<n>`). A result is a fact; an
  `[I]` rule waits for its row.
- Home Assistant's own developer documentation, and `AGENTS.md`'s deprecation calendar
  for which API is current.
- The Loxone documents — *Structure File* v17 and *Communicating with the Miniserver*
  v16, cited by page — and the research copies in this repository
  (`docs/rework/research/01…09`) for the Home Assistant findings. Where a research copy
  cites another project's files, read that as provenance only: the spec owns the
  behaviour.
- Test cases come from the spec's rules, its "Needs evidence" rows and the live-check
  rows this package owns — never from another project's test suite.

Where the spec marks a shape **frozen (takeover)** — unique ids, device identifiers,
legacy names — reproduce it byte for byte. Where it leaves naming, icons or
enabled-by-default free, improve it and say so in the report.
### Code from earlier WPs

B.3 runtime/client, B.5 `commands.on_unverified` hook, A.12
`aioloxone.controls.system` (`SysInfo` parser with `known_children`,
`MessageCenter`), A.7
connection counters and `SlotsExhausted` event, A.4 token fields
(`unsecure_password`, `token_rights` once CG-F12-4 lands), the session's
`https_status` (CG-F12-5), A.8 credential states via
`StructureIndex.credential_state_uuids` and the library's
`CREDENTIAL_STATES` set.

## Deliverables

- `diagnostics.py`: `async_get_config_entry_diagnostics`,
  `async_get_device_diagnostics` (the control's structure entry through
  `redacted_payload` / `to_jsonable(..., redact=True)`, its current states
  with the `credential_state_uuids` dropped, its
  entities' registry options).
- `system_health.py`.
- `repairs.py`: `async_create_fix_flow(hass, issue_id, data)` dispatching
  on prefix through `FIX_FLOWS: dict[str, Callable[..., RepairsFlow]]`
  with a registration function `register_fix_flow(prefix, factory)`;
  fix flows here: `weak_password` (opens reauth).
- `issues.py`: one function per issue (`async_raise_…`/`async_clear_…`),
  all with `config_entry_id=`, translated, `learn_more_url` to the docs
  page where it helps; Message Center issue ids come from the library's
  `message_center_issue_id` (`services-and-events.md` §4).
- `health.py`: descriptions for the sys/info sensors and the poller.
- `strings/en/{diagnostics,health,issues}.json`, `icons/health.json`.
- `quality_scale.yaml`: flip `diagnostics`, `repair-issues`,
  `appropriate-polling` (with the comment above).
- `tests/diagnostics/` (syrupy snapshots for entry and device
  diagnostics), `tests/repairs/`, `tests/health/`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `/jdev/sys/info` is an undocumented XML tree (`RebootReason`, `SDerrors`, `MaxHeap`, …); keys frozen in the id module from `SysInfo.known_children` | [O] | `sensor.md` §8.1 | A.12 parser; `health.py` | `LC-I.B29-1` (read-only): owner compares the health sensors with `/jdev/sys/info` fetched in a browser once |
| `https_status == 2` = certificate expired | [D] | `services-and-events.md` §4 | session `https_status` (CG-F12-5) | – (no TLS on the house) |
| 4008 / LL 901 = no event slot free (31 clients) | [D] | `services-and-events.md` §4 | `event_slots_exhausted` | – |
| `unsecure_password` (token data, from `unsecurePass`) flags a weak password | [D] | `services-and-events.md` §4 | `weak_password` | `LC-I.B29-2` (read-only): owner reads whether the house user is flagged |
| The five NFC credential states never leave (five-name list, `foundation.md` §10) | security | `storage-layout.md` §5, `F#21` | `credential_state_uuids` + `async_redact_data` + `redact=True` | – |
| An issue must be something the user can fix | [D] rule page | `services-and-events.md` §4 | no `auth_failed` issue (reauth covers it), no `command_unconfirmed` issue | – |

## Tests (real `hass`, fake Miniserver; **issue tests on the 2026.11 floor venv** per `services-and-events.md` §4/K-58)

- Diagnostics snapshots (entry and one device) with
  `get_diagnostics_for_config_entry`; a **leak test against the library's
  `PERSONAL_FIELDS`** (plus the fixture's MAC, user, password, token, room
  and control names, NFC states — feed an NfcCodeTouch `lastcode` first)
  asserts none of them appear.
- Redaction-path guard: a test that re-serialises the same payload with
  `to_jsonable(..., redact=False)` shows a typed personal field
  (serial, project name, location, user name) — proof that the redacting
  hook, not a hand list, is what keeps them out of the shipped payload.
- System health output redacted.
- Each issue: raised under its condition on the fake server (old firmware
  through the local `meets_minimum_firmware` 10.2 check, 4008 close,
  `unsecure_password`, `https_status == 2`,
  a Message Center entry), cleared when the condition goes; the
  `weak_password` fix flow starts reauth; the registry dispatch works for
  a test-registered prefix; **no `command_unconfirmed` issue exists** even
  after unverified writes (the counter shows in diagnostics);
  `user_rights` stays diagnostics until `LC-I.G10-1` passes.
- Health sensors: values from the fake `/jdev/sys/info`; the poller polls
  at the interval (freezegun) and after a reconnect; disabled by default
  except reboot reason; ids carry the frozen module key, not a live
  `SysInfo` field name.
- **Non-vacuity proof:** serialise with `redact=False` (personal field
  leaks); remove `lastcode` from the redaction set; omit
  `config_entry_id=`; poll every 30 s; raise a `command_unconfirmed`
  repair. Each must fail
  a named test; record in commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased` in prose voice.
- `docs/integration.md` "Troubleshooting": the diagnostics download and
  each repair as symptom → cause → resolution (append rule: your own
  section only; C.9 polishes).
- `LIVE-CHECKS.md`: `LC-I.B29-1`, `LC-I.B29-2`.

## Out of scope

Takeover issues (C.*), the unsupported-control listing (B.26 — diagnostics,
not an issue), the Message
Center sensor itself (B.11), statistics (A.13), an `update` entity.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- No private library attributes; report missing public counters.
- Small commits (`feat(diagnostics): …`, `feat(repairs): …`,
  `feat(health): …`), no `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py --report     # diagnostics.py must be 100 %
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: a redacted sample of the entry diagnostics, the list
of issue ids, library counters you needed and whether they were public.
