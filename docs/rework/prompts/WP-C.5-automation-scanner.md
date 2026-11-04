# WP-C.5: Automation and script scanner, `takeover_review`

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/C.5-automation-scanner` off `main` |
| Depends on | WP-C.3 merged |
| Runs in parallel with | C.4, C.6, C.9 (file-disjoint: this WP owns `takeover/scanner.py` and its strings) |
| Size | M (≈ 1.5 days) |
| Owner | decision **D8** (auto-groups). If unanswered, use the recommendation: the groups are dropped and every `group.loxone_*` reference is a finding; say so in the report |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-C.5 -b wp/C.5-automation-scanner main
cd ~/github/wt/ha-loxone-miniserver-C.5
```

Read first: `AGENTS.md`, `.agents/skills/takeover-migration/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`docs/rework/research/08-domain-switch-workplan.md` §1.1 (what is keyed on
`loxone`), §2.4, §4.3 (the scanner, authoritative), §7.3 step 5.

## Goal

After a takeover, one fixable repair issue `takeover_review` lists every
automation, script and template that still depends on the old integration,
each with a link, so the user knows exactly what to edit. The scan is
read-only and repeats when automations or scripts reload. The fix flow
re-scans and closes the issue when nothing remains.

## Inputs
### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/services-and-events.md` §1, §2 and §5 — the service calls, event
  types, group and attribute references an automation can hold; the scanner's pattern
  list is that file's contents, nothing else.
- `docs/spec/entities/storage-layout.md` §3 — the entity ids a YAML file may name.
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


### Research

- R8 §4.3 "Read the loaded components, not files": UI automations live in
  `automations.yaml`/`scripts.yaml` (`core:homeassistant/components/config/automation.py:44`,
  `script.py:41`); packages and `!include` make file parsing unreliable;
  use `hass.data[automation.DATA_COMPONENT].entities`
  (`core:homeassistant/components/automation/const.py:20`) and
  `hass.data["script"].entities`; each has `raw_config`
  (`automation/entity.py:89,160`); blueprint automations carry the
  substituted config and `referenced_blueprint`
  (`automation/config.py:175-215`); failed automations remain as
  `UnavailableAutomationEntity` with `raw_config`.
- Timing: `async_at_started`, then again on `automation_reloaded` /
  `script_reloaded`.
- Pattern table (R8 §4.3), all of them:
  service calls `action`/`service` starting with `loxone.` (also inside
  template text); event triggers with `event_type` in `{loxone_event,
  loxone_nfc_auth, loxone_send, loxone_send_secured}`; fired events
  `event: loxone_send[_secured]`; any `domain: loxone` key (device
  automations; neither legacy variant ships them, kept for third-party
  variants); templates containing `integration_entities('loxone')` /
  `("loxone")` or reading the `platform` attribute of Loxone entities
  `services-and-events.md` §5); `group.loxone_*` references (D8,
  `services-and-events.md` §5); legacy YAML sensors = registry entries with
  `platform == "loxone"` and `config_entry_id is None`
  (`storage-layout.md` §3, `services-and-events.md` §5).
- Also listed as text (no scan possible): `logger:` keys
  `custom_components.loxone` → `custom_components.loxone_miniserver` and
  `aioloxone`; the `recorder: exclude: event_types: [loxone_event]` advice
  `services-and-events.md` §2) stays valid while the C.6 shim fires `loxone_event`.
- Not findings: device ids and entity ids (they survive).
- "Not continued" entities from C.3 (`takeover/adopt.py`), the dropped-option
  notices C.3 puts into the review's initial content, and one notice naming
  the `legacy_compat` end (when the compat events and aliases stop — the
  single timing rule of `services-and-events.md` §2, no invented dates) are
  all listed in the same issue.
- `loxone.refresh_token` is a **no-op alias** that returns success (C.6;
  `services-and-events.md` §1, K-23 with the O5 default). The scanner
  reports calls to it as a finding pointing at the real story — the new
  session refreshes its own token, there is nothing left to call — and the
  scan records what arguments real installs pass.

### Code from earlier WPs

- C.2 stub `takeover.scanner.async_count_findings(hass) -> int | None`
  (used by the confirm step's dry run); C.3 creates `takeover_review` with
  placeholders from a stub; B.29 `repairs.py` registry.

## Deliverables

1. `takeover/scanner.py`:
   - `@dataclass(frozen=True) class Finding`: `kind` (enum: `service`,
     `event_trigger`, `event_fire`, `device_automation`, `template`,
     `group`, `yaml_sensor`, `not_continued`, `data_key`), `source` (`automation` /
     `script` / `registry`), `item_id`, `alias`, `path` (JSON path inside
     `raw_config`), `detail` (e.g. the service name), `link`
     (`/config/automation/edit/<id>` for UI automations with an `id`,
     `/config/script/edit/<object_id>` for scripts, `None` for YAML-only
     with the alias and file shown instead).
   - `scan_config(raw_config) -> list[Finding]`: pure, recursive walk of
     dicts/lists/strings; unit-testable without `hass`.
   - `async_scan(hass) -> list[Finding]`: automations, scripts, registry
     YAML sensors, C.3's not-continued list; read-only.
   - `async_count_findings(hass)` (replace the C.2 stub).
   - `async_setup_scanner(hass, entry)`: run with `async_at_started` and on
     `automation_reloaded` / `script_reloaded` (`hass.bus.async_listen`,
     unsubscribed via `entry.async_on_unload`); only for entries with
     `data.takeover`.
2. Issue `takeover_review_<entry_id>` (fixable, `config_entry_id=`):
   description lists the findings as Markdown links grouped by kind, capped
   at 50 with "and N more"; removed when the list is empty.
   `TakeoverReviewFlow` (registered with B.29) re-scans and either closes or
   shows the remaining list.
3. `strings/en/takeover.json` additions for the issue and flow; per-kind
   short explanations with the replacement (e.g. `loxone.event_websocket_command`
   → `loxone_miniserver.send_command` as named by B.28).

## Semantics and evidence

All patterns are [D] HA behaviour (core paths above) or [O] the legacy names and
stored shapes in `services-and-events.md` §1, §2 and §5 and `storage-layout.md`
§3. The auto-group handling is decision D8.

One extra pattern, from `services-and-events.md` §2: an automation whose
`loxone_event` trigger **reads event data keys that §2 does not list** is a
finding: the compat bridge replays exactly the §2 keys plus the legacy
entry id, nothing else. This question is live-check `LC-I.F7-3` (a 1.0
blocker, the owner records it); until it is recorded the finding is listed,
and the report says which keys appeared in the wild.

One further pattern beyond R8 §4.3, from B.17: the Jalousie sun-automation
`select` changes its option values from the stored `Off`/`Auto`/`Shade` to
the translated keys `off`/`auto`/`shade`. Report any `select.select_option`
call or state condition/trigger on a `select.*` entity taken over from
`loxone` whose option/state literal is one of the old capitalised values
(take the exact old→new map from B.17's `select.py` constant).

## Tests (real `hass`)

- Pure `scan_config` table tests: every pattern in R8 §4.3, nested in
  `choose`/`if`/`repeat`/`parallel`, the old `service:` key and the new
  `action:` key, a templated service name containing `loxone.`, a
  false-positive guard (`loxone_miniserver.send_command` is **not** a
  finding; an entity id containing `loxone` is not a finding).
- Integration test with fixture `automations.yaml` / `scripts.yaml` written
  into `hass.config.config_dir`, `automation`/`script` set up through
  `async_setup_component`, including a blueprint automation (fixture
  blueprint under `blueprints/automation/test/`), and one automation that
  fails validation (it must still be scanned through `raw_config`). Assert
  the exact findings list and links.
- Reload: edit the YAML, fire `automation.reload` via
  `hass.services.async_call(..., blocking=True)`, findings update; fix flow
  closes the issue when the last finding is removed.
- YAML sensor registry record from C.1's `customise` fixture is reported; so
  is an `loxone_event` trigger reading a data key outside §2 (`data_key`),
  while one reading a listed key is not a finding.
- Never writes: assert file mtimes of the YAML files unchanged.
- **Non-vacuity proof:** stop descending into lists; only check `service:`
  (not `action:`); ignore `UnavailableAutomationEntity`. Each must fail a
  named test.

## Documentation

- `CHANGELOG.md` `## Unreleased`.
- `docs/decisions/C.5-scanner.md` with the D8 outcome.

## Out of scope

Rewriting any automation (never), shims (C.6), dashboards/Lovelace scan
(entity ids survive; out of scope).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Read-only towards user configuration. No live Miniserver or owner HA.
- Commits `feat(takeover): …`; no AI attribution trailers
  (`AGENTS.md` rule 11).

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
```

## Report

README §4.8, plus: the D8 choice used, the rendered issue text for the
fixture set, and any core attribute (`raw_config`, `referenced_blueprint`)
that behaved differently on 2026.11b than R8 §4.3 says.
