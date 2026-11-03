# WP-B.28: Services

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.28-services` off `main` |
| Depends on | WP-B.5 (command path), WP-B.8 (cover entity methods), WP-B.21 (audio-zone entity methods), WP-B.4 (merged) |
| Runs in parallel with | WP-B.26 and WP-B.27 in wave 9a (this WP owns `services.py`, `services.yaml`, `strings/*/services.json`, `icons/services.json`); C.2 and C.3 run in waves 9b/9c, not with this WP |
| Size | S–M (≈ 1.5 days) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.28 -b wp/B.28-services main
cd ~/github/wt/ha-loxone-miniserver-B.28
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`docs/rework/research/07-platinum-gap-audit.md` §2.1 `action-setup`,
§2.2 `action-exceptions`, §7.2 (Bronze/Silver rows);
`docs/rework/research/02-ha-best-practices.md` §2.8;
`docs/rework/research/08-domain-switch-workplan.md` §1.1 (service rows),
§4.1 (legacy aliases C.6 will register on top of these services);
`docs/rework/research/01-current-state-audit.md` §4.4.

## Goal

1. All actions are registered once in `async_setup` (never in
   `async_setup_entry`, never removed on unload, R7 `action-setup`) from
   `services.py: async_setup_services(hass)`.
2. Hub-wide actions take a `config_entry_id` (or resolve the entry from a
   `device_id`/entity target), check that the entry is **loaded**, and
   raise translated `ServiceValidationError` otherwise.
3. Every action awaits the Miniserver's reply through the B.5 command
   path and raises translated `HomeAssistantError` on failure: no
   fire-and-forget (R7 `action-exceptions`).
4. Entity services are registered through
   `service.async_register_platform_entity_service` in `async_setup`, not
   per platform (R7 §7.2 row `action-setup`).
5. `services.yaml` with selectors, `strings` with names/descriptions,
   `icons.json` service icons.
6. A constant `LEGACY_SERVICE_MAP` for C.6, mapping each legacy service name in
   `services-and-events.md` §1 to its new action.

### Actions

| New action | Kind | Fields | Replaces (legacy name) |
|---|---|---|---|
| `send_command` | hub | `config_entry_id` (optional when the target is a device), `uuid` xor `device_id`, `value` | `loxone.event_websocket_command` (`uuid` xor `device`) |
| `send_secured_command` | hub, admin (`async_register_admin_service`) | as above + `code` (password selector, never logged) | `loxone.event_secured_websocket_command` |
| `sync_areas` | hub | `config_entry_id`, `create_areas` (bool) | `loxone.sync_areas` |
| `enable_sun_automation`, `disable_sun_automation`, `quick_shade` | cover entity | – | same names, `required_features` from B.8's feature constants |
| `play_favorite`, `say` (TTS) | media_player entity (AudioZoneV2) | `favorite_id`; `message`, `volume` | new (R4 §4 Audioserver phase 1); only if B.21 implemented the methods, else leave out and report |

`loxone.reload` is **not** recreated: Home Assistant's
`homeassistant.reload_config_entry` does the same; C.6 aliases it.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/services-and-events.md` — the legacy services and events, what
  replaces each and why, the rules for the raw-command actions, and the repair keys.
  This file is both this package's replacement list and C.6's shim list.
- `docs/spec/entities/foundation.md` §4 and §5 for the command path behind an action.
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

B.5 `commands.async_send`, error keys; B.8 `SUPPORT_SUN_AUTOMATION`,
`SUPPORT_QUICK_SHADE` (or the names B.8 used) and entity methods; B.21
media-player methods; B.3 runtime (structure for uuid ownership).

## Deliverables

- `services.py`: `async_setup_services(hass)`, handlers, schemas,
  `LEGACY_SERVICE_MAP = {"event_websocket_command": ("loxone_miniserver",
  "send_command", {"device": "device_id"}), ...,
  "reload": ("homeassistant", "reload_config_entry", {"entry_id":
  "entry_id"})}` (field renames included).
- `__init__.py`: `async_setup` calls `async_setup_services`.
- `services.yaml`, `strings/en/services.json`, `icons/services.json`.
- `strings/en/exceptions.json` additions: `entry_not_loaded`,
  `uuid_not_in_structure`, `device_not_loxone`, `ambiguous_target`.
- Remove any per-platform entity-service registration left in `cover.py`
  (coordinate: B.8 is merged; edit only the registration lines).
- `quality_scale.yaml`: flip `action-setup`, `action-exceptions`.
- `tests/services/`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| A raw command reply `Code 200` proves nothing; the raw `send_command` cannot verify a state it does not know | [O] | R4 §2.8 | `send_command` returns the LL code as service response (`SupportsResponse.OPTIONAL`) and documents that it is not proof | – |
| Secured command: Code 500 = wrong visualisation password | [D] | R4 §2.6 | B.5 `secured_code_wrong` | – |
| Only uuids of this Miniserver's structure are accepted | [D] rule + design | `services-and-events.md` §1 | `_resolve_target` | – |
| Service registration must survive unloading the last entry | [D] rule page | R7 `action-setup` | `async_setup` | – |

## Tests (real `hass`, fake Miniserver, `hass.services.async_call(..., blocking=True)`)

- Every action happy path; `send_command` with `return_response=True`
  returns the code.
- Entry not loaded → `ServiceValidationError entry_not_loaded`; unknown
  uuid → `uuid_not_in_structure`; both `uuid` and `device_id` → schema
  error; a device of another integration → `device_not_loxone`.
- Fake replies `Code 500` to a secured command →
  `HomeAssistantError secured_code_wrong`; the code never appears in
  `caplog`.
- Unload the only entry → services still registered.
- Cover entity services only target Jalousies with the feature (Gate and
  Window entities are rejected by `required_features`).
- `sync_areas` assigns areas from Loxone rooms; `create_areas=False`
  leaves unknown rooms alone.
- All handlers are coroutines (port `test_no_sync_service_handlers.py`).
- **Non-vacuity proof:** register services in `async_setup_entry` and
  remove them on unload; swallow a command error; drop the
  uuid-ownership check. Each must fail a named test; record in commit
  bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: actions with the legacy names they replace in
  prose voice ("`loxone.event_websocket_command` is now
  `loxone_miniserver.send_command`").
- `docs/integration.md` "Actions": one subsection per action (C.9
  polishes; `docs-actions`).

## Out of scope

The legacy `loxone.*` aliases and their deprecation (C.6), new actions
beyond the table, integration triggers (`triggers.yaml`).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- Small commits (`feat(services): …`), no `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run python scripts/build_strings.py --check
uv run python scripts/check_coverage.py --report
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
L=~/github/aioloxone/src
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: the final `LEGACY_SERVICE_MAP` (C.6 consumes it),
whether the media actions shipped, and every action's response support.
