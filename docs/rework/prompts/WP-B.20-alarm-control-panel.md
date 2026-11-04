# WP-B.20: alarm_control_panel platform

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.20-alarm-control-panel` off `main` |
| Depends on | WP-B.5, WP-B.4 (options flow with `alarm_code_format`), WP-A.10, WP-A.6, WP-A.7 (merged), and library item **CG-F12-2** (`secured_command` in the operations table, errors mapping) applied to `contract.md` and implemented on library `main` |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5 |
| Size | S–M (≈ 1–1.5 days) |
| Owner | decision **D14** (secured code format default; if unanswered use `text`, the stored default in `storage-layout.md` §1, and say so). Hardware, after merge: `LC-I.B20-1` on the house alarm (unsecured; owner present) |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.20 -b wp/B.20-alarm-control-panel main
cd ~/github/wt/ha-loxone-miniserver-B.20
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository:
`LIVE-CHECKS.md` F#1 (the arm-home/away direction, resolved 2026-09-13), F#33 (a
secured alarm whose visualisation password contains letters) and LC-R.5a-12
(state before the first report, the code prompt),
`docs/rework/research/04-loxone-protocol-and-features.md` §3.5 (Alarm) and
§2.6 (secured commands).

## Goal

1. Parity: one panel per `Alarm`, unique id `<uuidAction>`, entity ids as
   in the snapshot — the oracle is every alarm record in
   `tests/snapshots/entity_names.json`.
2. The **live-verified** direction stays exactly: ARMED_HOME = `delayedon/0`
   (motion suppressed, `disabledMove` 1), ARMED_AWAY = `delayedon/1`;
   NIGHT = HOME, VACATION = AWAY; disarm = `off`. Read: `armed` and
   `disabledMove` → HOME, `armed` alone → AWAY.
3. State model per `alarm_control_panel.md` §2: `unknown` until `armed` is
   reported; **level ≥ 1 → `triggered`** (any level above `0` is the alarm
   going off, whatever the armed flag says); **`arming` = *not* armed and
   `armedAt` in the future** (K-56: the exit-delay reading, `[I]`
   `LC-R.5a-12`); **`PENDING` is not used** — `nextLevelAt` is an alarm
   escalation, not an entry delay, and mapping it to `pending` is a lie
   (`alarm_control_panel.md` §2).
4. Secured alarms (`isSecured`): `code_format` comes from the library rule
   `requires_code(is_secured=…)` and the entry option `alarm_code_format`
   (read per `storage-layout.md` §1, default `text`, D14); the code goes
   through `MiniserverSession.secured_command` (CG-F12-2);
   `LoxoneSecuredCodeError` (wrong code) becomes the translated
   `invalid_code` error, a missing code `code_required`. Unsecured alarms:
   `code_format=None`, `code_arm_required=False`, regardless of the option.
5. Attributes exactly per `alarm_control_panel.md` §5: `level`,
   `next_level`, `armed_at`, `next_level_at`, `armed_delay` (computed from
   the timestamps by the library's `alarm_delay` helper) — no secrets.
6. **No quit and no trigger on the panel** (`alarm_control_panel.md` §3):
   `alarm_trigger` stays unadvertised (no documented "raise the alarm now"
   command), and `quit` is B.15's `<uuidAction>/quit` button, never a panel
   action.
7. `tests/parity/pending/alarm_control_panel.txt` is empty and deleted.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/alarm_control_panel.md` — inventory, reading state from the
  reported status, commands, the code question, attributes.
- `docs/spec/entities/event.md` §1 for the alarm-level event that sits beside it.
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

`aioloxone.controls.security.Alarm` (states, arm command builders with the
verified direction, `requires_code(is_secured=…)`, `alarm_delay`, A.10); the
session's `secured_command` and `LoxoneSecuredCodeError` (A.6/A.7, library
CG-F12-2); B.4's `options_flow.py` (`alarm_code_format`); B.5's registry,
entity, command decorator.

## Deliverables

- `custom_components/loxone_miniserver/alarm_control_panel.py`: `SCHEMAS`,
  `LoxoneAlarmPanel`; `PARALLEL_UPDATES = 1` (the command platform value —
  `foundation.md` §3).
- `strings/en/alarm_control_panel.json` (exception `invalid_code`,
  `code_required`), `icons/alarm_control_panel.json` if needed.
- `tests/platforms/test_alarm_control_panel.py` + snapshot; delete
  `tests/parity/pending/alarm_control_panel.txt`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `delayedon/0` = HOME (motion off), `/1` = AWAY | **O** (verified 2026-09-13) | `F#1` (RESOLVED in `LIVE-CHECKS.md`) | `alarm_arm_command(mode)` (A.10) | F#1 resolved; keep the regression test |
| `level` 1–6, `≥ 1` = triggered | D | `alarm_control_panel.md` §2 | A.10 | `LC-I.B20-1`: trigger a test alarm on the house with the owner present; read `level`, panel shows `triggered`, then quit via the B.15 button |
| ARMING = not armed + future `armedAt`; no PENDING | D/I | `alarm_control_panel.md` §2 (K-56) | `alarm_delay` | `LC-R.5a-12` carried |
| `armedAt`, `nextLevelAt` are Unix seconds, `0` = never/none | D | `alarm_control_panel.md` §2 | `alarm_delay` (library timestamp helper) | – |
| Secured command, wrong code → `LoxoneSecuredCodeError` | D | `foundation.md` §5 (errors) | `MiniserverSession.secured_command` (CG-F12-2) | F#33 (secured alarm, letter in the code) carried |

## Tests (real `hass` + fake Miniserver)

- Unknown before `armed`; `armed=1, disabledMove=1` → `armed_home`;
  `disabledMove=0` → `armed_away`; `level=2` → `triggered` (even with the
  armed flag clear); `armed=0` + future `armedAt` → `arming`; disarmed →
  `disarmed`; a future `nextLevelAt` never yields `pending`.
- `alarm_arm_home`, `alarm_arm_away`, `alarm_arm_night`,
  `alarm_arm_vacation`, `alarm_disarm` via
  `hass.services.async_call("alarm_control_panel", …, blocking=True)` send
  the exact commands; state does not change until the push arrives.
- `alarm_trigger` is not advertised on the panel entity and no panel path
  sends `quit`.
- Secured alarm (overlay `tests/fixtures/controls/B.20.json`): `code_format`
  follows `requires_code(is_secured=…)` and the option (`text`/`number`),
  code `ab12` reaches the fake through `secured_command` (the fake checks
  the hash), wrong code → `invalid_code`; missing code → `code_required`;
  the unsecured alarm ignores the option.
- Options change via `hass.config_entries.options.async_init/async_configure`
  reloads the entry and the attribute follows.
- No code, salt or hash appears in logs (caplog DEBUG) or attributes.
- `snapshot_platform`.
- **Non-vacuity proof:** swap `/0` and `/1`; hard-code `CodeFormat.NUMBER`;
  send the code unsecured via `io`; map `nextLevelAt` to `PENDING`; require
  `armed` for the `arming` row. Each must fail a named test.

## Documentation

`CHANGELOG.md`; `LIVE-CHECKS.md` `LC-I.B20-1`, F#1 (resolved) and F#33
carried; `docs/integration.md` alarm section (append rule: your own section
only — the direction table, the option).

## Out of scope

The acknowledge button (B.15), the alarm level event (B.16), the motion
switch `dismv` (follow-up; list it in the report), the `<alarm>/sensors`
Tracker sensor (B.11), `checkuservisupwd` stored codes (post-1.0, R4 S11),
CentralAlarm.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish, open PRs or issues, or comment on GitHub.
  Never contact the Miniserver or the owner's Home Assistant; never call
  `mcp__loxone__*` tools.
- Never log or store the code.
- Conventional commits (`feat(alarm): …`); no AI attribution trailers
  (`AGENTS.md` rule 11).
  No `Signed-off-by`.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

## Report

README §4.8, plus: the D14 default used and whether the owner chose it, and
the exact owner steps for `LC-I.B20-1`.
