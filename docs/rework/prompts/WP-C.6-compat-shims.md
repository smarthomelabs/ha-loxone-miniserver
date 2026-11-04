# WP-C.6: Compatibility shims: service aliases and legacy events

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/C.6-compat-shims` off `main` |
| Depends on | WP-C.3 (taken-over entries exist, `adopted_at` in the phase data), WP-B.28 (the new services the aliases forward to), WP-B.4 (the options flow that hosts the one added field), WP-B.16 (the shared NFC strip), WP-B.25 (the area pass `sync_areas` invokes), all merged; library gates **CG-F12-2** (secured commands) and **CG-F12-8** (the NFC states behind B.16's strip) applied to `contract.md` and implemented on library `main` |
| Runs in parallel with | C.5, C.9 (file-disjoint); this WP **owns `takeover/shims.py`** — C.4 imports its removal API and never writes that file |
| Size | M (≈ 1.5 days) |
| Owner | decision **D11** (default on for taken-over entries, one minor release, then a deprecation issue). If unanswered, use it and say so |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-C.6 -b wp/C.6-compat-shims main
cd ~/github/wt/ha-loxone-miniserver-C.6
```

Read first: `AGENTS.md`, `.agents/skills/takeover-migration/SKILL.md`,
`.agents/skills/ha-integration-dev/SKILL.md`, `.agents/skills/ha-testing/SKILL.md`;
in this repository `docs/rework/research/08-domain-switch-workplan.md` §1.1 (rows
for services and events), §4.1, §4.2, §2.5 step 1; R6 §6.4.

## Goal

Taken-over users' automations keep working for one minor release while the
`takeover_review` issue (C.5) tells them what to change:

1. `loxone.<service>` aliases forward to the new services, only when no
   `loxone` entry is loaded and nobody else owns the service.
2. An opt-in (default on for taken-over entries, unavailable for fresh ones)
   fires the legacy `loxone_event` and `loxone_nfc_auth` events, never with
   NFC credential states.
3. User-fired `loxone_send` / `loxone_send_secured` events are honoured for
   uuids of this Miniserver, while no `loxone` entry is loaded.
4. All of it can be removed cleanly (rollback, option off). The deprecation
   timing is the single rule of `services-and-events.md` §2 (K-49): the
   shim lives for **one Home Assistant minor release after the owner's
   takeover**, then a deprecation issue and removal — there is no
   day-count variant of this rule.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/services-and-events.md` — this package's whole specification:
  the legacy services and their fields, `loxone_event` and `loxone_nfc_auth`, the
  opt-in rule for taken-over entries, the credential-stripping guarantee, and the
  migration story for every legacy name.
- `docs/spec/entities/storage-layout.md` §5 for what must never leave the integration.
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

- R8 §4.1 code sketch (`LEGACY_SERVICES`, gating with
  `hass.config_entries.async_loaded_entries` (`core:homeassistant/config_entries.py:2362`)
  and `hass.services.has_service` (`core:homeassistant/core.py:2741`),
  descriptions with `service.async_set_service_schema`
  (`core:homeassistant/helpers/service.py:611`), `context` forwarded,
  `blocking=True`).
- `loxone.refresh_token` gets a **no-op alias** that returns success and an
  explanatory alias description (K-23, O5 default); C.5's scanner emits the
  matching finding. No other module registers anything under that name.
- R8 §4.2: reuse the **same** event type so users' `recorder: exclude:
  event_types: [loxone_event]` keeps working (`services-and-events.md` §2).

### Code from earlier WPs

- `services.py` (B.28) service names and schemas; `takeover/adopt.py` (C.3)
  phase; C.4's calls `async_remove_legacy_aliases(hass)` and
  `async_remove_legacy_event_bridge(hass, entry)`; aioloxone subscription
  API (`subscribe_events` / per-uuid subscribe) through the entry's runtime.

## Deliverables

1. `takeover/shims.py`:
   - `LEGACY_SERVICES` mapping each old name to the new service (domain
     services `event_websocket_command`, `event_secured_websocket_command`,
     `sync_areas`, `reload`; cover entity services `enable_sun_automation`,
     `disable_sun_automation`, `quick_shade`), built from B.28's
     `services.LEGACY_SERVICE_MAP` (B.28 renamed the actions, e.g.
     `event_websocket_command` → `send_command`, `reload` →
     `homeassistant.reload_config_entry`, and some fields); never hard-code
     a second copy of the map. The named targets: `reload` resolves the
     entry **including a passed legacy entry id** (map it to the taken-over
     entry); `sync_areas` runs B.25's area pass once **honouring the call's
     own `create_areas` field** for that run; `refresh_token` is the no-op
     success alias (it maps to no new service).
   - `async_register_legacy_aliases(hass)`: skip entirely if any `loxone`
     entry is loaded; per service skip if `has_service("loxone", svc)`;
     forwarder awaits `hass.services.async_call(DOMAIN, new, data,
     blocking=True, context=call.context)`; `async_set_service_schema` with
     the old descriptions; called from `async_setup` **and** re-evaluated
     when any `loxone` entry unloads/loads (listen to
     `EVENT_COMPONENT_LOADED` / config-entry state changes is not available
     for foreign domains, so re-check on our own entry setup and on
     `homeassistant_started`).
   - `async_remove_legacy_aliases(hass)`: removes only the aliases this
     module registered (track them).
   - `LegacyEventBridge`: per taken-over entry with the option on, fires
     `loxone_event` with the payload shape in `services-and-events.md` §2 —
     including `entry_id` carrying the **legacy** entry's id while compat is
     on (payloads automations saw, not ours) — and `loxone_nfc_auth` with
     the same fields the legacy event carried. NFC credential states are
     stripped **only through B.16's shared strip** over the five names of
     `foundation.md` §10 (`lastcode`, `lasttag`, `events`, `lastid`,
     `nfcLearnResult`) — this module never reimplements the filter.
     Listens to `loxone_send` / `loxone_send_secured` only while the
     `legacy_compat` option is on, no `loxone` entry is loaded, the
     **single** taken-over entry resolves the uuid, and the uuid belongs to
     this Miniserver's structure; validation is the same grade B.28 applies
     (`services-and-events.md` §1); `loxone_send_secured` goes through
     `MiniserverSession.secured_command` (CG-F12-2), never a hand-built
     secured URL.
   - `async_remove_legacy_event_bridge(hass, entry)`.
2. Option `legacy_compat` (boolean) in `options_flow.py` (B.4 owns the
   module; add only this field and its strings): shown only for entries with
   `data.takeover`; default on (D11).
3. Deprecation: a `takeover_shims_deprecated` issue once the Home Assistant
   **minor release** is further than the one the takeover ran on (K-49; the
   version at takeover is recorded in C.3's `data.takeover` phase data
   alongside `adopted_at` — read it, do not invent a day count), with
   `breaks_in_ha_version` set to that next release and a link to the
   migration guide.
4. Strings fragments for the option, the issue and the alias service
   descriptions.

## Semantics and evidence

| Rule | Tag | Source |
|---|---|---|
| Aliases only when no `loxone` entry is loaded and the service is free | design | R8 §4.1; `services-and-events.md` §1 explains the collision the old guard existed for |
| Reuse `loxone_event` type | design | R8 §4.2 |
| None of the five NFC names (`lastcode`, `lasttag`, `events`, `lastid`, `nfcLearnResult`) ever fires | security, [O] `F#21` | `services-and-events.md` §2 via B.16's shared strip (`foundation.md` §10), `storage-layout.md` §5 |
| `loxone_send` only for known uuids, only while `legacy_compat` is on, single-entry resolution | design | `services-and-events.md` §1 (the target must be a control this entry knows) |
| Shim lifetime: one HA minor release after the takeover, no day count | decision D11/K-49 | `services-and-events.md` §2 |

## Tests (real `hass`, fake Miniserver, C.1 fixtures)

- Alias registered for a taken-over entry; calling
  `hass.services.async_call("loxone", "event_websocket_command", {"uuid": …,
  "value": "on"}, blocking=True)` reaches the fake Miniserver as the right
  `io` command; `context` is preserved (assert on the forwarded call's
  context id via a `call_service` event listener).
- Not registered when a stub `loxone` integration entry is loaded, or when
  `loxone.event_websocket_command` already exists.
- Cover alias calls the entity method on the right entity.
- Legacy events fired only for taken-over entries with the option on; the payload
  equals the shape in `services-and-events.md` §2; an `NfcCodeTouch` update with
  `lastcode`/`lasttag` never appears in any captured `loxone_event` — write that
  test yourself, from §2's guarantee, and prove it fails when the strip is
  removed.
- `loxone_send` for a known uuid is sent; for an unknown uuid it is
  ignored; ignored while a `loxone` entry is loaded.
- Removal APIs leave no alias and no listener (`hass.bus.async_listeners()`
  counts).
- Deprecation issue appears when the Home Assistant **minor release** is
  taken past the recorded takeover version, and does **not** appear merely
  because frozen time moves 90 days past the takeover.
- **Non-vacuity proof:** drop the credential filter; drop the loaded-entry
  gate; forward without `context`; fire with the new entry's id instead of
  the legacy one; count days instead of the minor-release rule. Each fails a
  named test.

## Documentation

- `CHANGELOG.md` `## Unreleased`: the compatibility switch and when it goes
  away.
- `docs/decisions/C.6-shims.md` (D11 outcome, removal plan per K-49: one
  Home Assistant minor release after the takeover, then the deprecation
  issue, then removal — no day count anywhere).

## Out of scope

Device-trigger aliases (none exist in either legacy variant, R8 §0),
auto-group recreation, the legacy bridge (C.8). `loxone.refresh_token` is
**in** scope now as the no-op alias above.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- No push, tag, PR or posting. No live Miniserver or owner HA.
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

README §4.8, plus: the D11 default used, the alias/new-service field map,
and any old service whose fields could not be forwarded one to one.
