# WP-C.2: Takeover config-flow steps

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/C.2-takeover-flow` off `main` |
| Depends on | WP-C.1 (legacy reader, fixtures), WP-B.4 (config flow with the `TakeoverFlowMixin` extension point), both merged |
| Runs in parallel with | none (wave 9b alone); C.1 and C.3 bracket it and must not run with it (all touch flow modules) |
| Size | M (≈ 1.5 days) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-C.2 -b wp/C.2-takeover-flow main
cd ~/github/wt/ha-loxone-miniserver-C.2
```

Read first: `AGENTS.md`, `.agents/skills/takeover-migration/SKILL.md`,
`.agents/skills/ha-integration-dev/SKILL.md`, `.agents/skills/ha-testing/SKILL.md`,
and in this repository `docs/rework/research/08-domain-switch-workplan.md` §2.1
("Disabling vs removing", "Discovery card from the bridge"), §2.3 "Config
flow", §7.1 step 3.

## Goal

A user with an existing `loxone` installation can start the takeover from
**Add integration → Loxone Miniserver**, or from the "Discovered" card the
bridge release (C.8) raises, and ends with:

1. a new `loxone_miniserver` entry with the copied credentials, validated by
   a real connection, unique id = Miniserver serial;
2. the legacy entry **disabled by the user** (`ConfigEntryDisabler.USER`),
   so it unloads and its entities leave `entity_sources`;
3. `entry.data["takeover"] = {"legacy_entry_id", "variant", "phase": "pending"}`,
   which C.3's adoption reads at setup;
4. no token copied, ever.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/storage-layout.md` §1 (versions, which keys sit where, why the
  token is never copied) and §3 (the ids the flow must keep intact).
- `docs/spec/entities/services-and-events.md` §1 for the service names a legacy user's
  automations still call.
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

- R8 §2.3 "Config flow": `user` menu, `takeover_select`, `takeover_confirm`,
  `integration_discovery`.
- R8 §2.1: both `import` and `integration_discovery` are discovery sources
  (`core:homeassistant/config_entries.py:199-213`); use
  `SOURCE_INTEGRATION_DISCOVERY`; `discovery_flow.async_create_flow`
  queues until started and de-duplicates (`core:homeassistant/helpers/discovery_flow.py:38-82`);
  starting a flow loads only `config_flow` (`config_entries.py:4423-4445`).
- R8 §2.1 "Disabling vs removing": `async_set_disabled_by(old_id, USER)`
  unloads and re-derives `disabled_by=CONFIG_ENTRY` on the old entities
  (`config_entries.py:2696-2731`).
- R2 §2.5: `step_id` always passed on `async_show_form`, `async_show_menu`,
  `async_show_progress` and `async_external_step` alike (mandatory in 2027.5,
  deprecated now); central abort reasons not duplicated, and one aborted
  **explicitly** carries `translation_domain=HOMEASSISTANT_DOMAIN`, because a
  central abort resolves its text from that domain and not from a local key
  [D — HA contributors.home-assistant.io/blog/2026/09/28/central-config-flow-abort-reasons/].

### Code from earlier WPs

- `takeover/legacy.py` (`read_legacy_entries`, `LegacyEntry`, `Variant`,
  `refusal_reason`) from C.1; `takeover/flow.py` stub `TakeoverFlowMixin`
  and the connection test helper from B.4 (`config_flow.py`), the
  credential-encoding check, `async_set_unique_id` + abort logic.

## Deliverables

1. `takeover/flow.py`, `TakeoverFlowMixin` (mixed into the config flow by B.4):
   - `async_step_user` becomes a **menu** (`async_show_menu`,
     `menu_options=["setup", "takeover_select"]`) only when
     `read_legacy_entries` is non-empty; otherwise B.4's form is shown as
     today. Keep B.4's step id for the form (`setup` delegating to it).
   - `async_step_takeover_select`: a `SelectSelector` of legacy entries
     (title, host, variant label). Entries already taken over (a
     `loxone_miniserver` entry whose `data.takeover.legacy_entry_id` matches)
     are listed as unavailable.
    - `async_step_takeover_confirm`: refuse smartmacherei with
      `async_abort(reason="smartmacherei_not_supported")`; connect with the
      copied credentials through B.4's test helper (v4 credentials sit in the
      legacy entry's `options`, v5 in `data` — C.1's `LegacyEntry` has already
      resolved which); on failure show the credentials form pre-filled
      (`takeover_credentials` step) and retry; on success
      `async_set_unique_id(serial)`; if a `loxone_miniserver` entry with that
      serial exists **without** `takeover`, offer the "merge into existing
      entry" path (`takeover_merge` step: write `data.takeover` into the
      existing entry with `async_update_entry`, **disable the legacy entry
      exactly as the submit path below does**, then reload the existing entry;
      R8 §2.3 conflict rule, collisions resolved by C.3); if it exists
      **with** the same takeover, abort `already_configured`. When C.1
      returned `serial=None` ("read when connecting"), fall back to matching
      existing `loxone_miniserver` entries by **host + port** for the
      merge/create decision, and settle on the serial the connection test
      reports.
   - The confirm form shows placeholders: number of entities and devices
     that will move (from the registries), the legacy variant, and the
     scanner dry-run count from `takeover.scanner.async_count_findings(hass)`.
     C.5 implements it; create the stub here returning `None`, and render
     "unknown" when it is `None`.
    - On submit (**abort-safe order**): re-check the legacy entry still
      exists and is not loaded elsewhere, then `await
      hass.config_entries.async_set_disabled_by(old_id,
      ConfigEntryDisabler.USER)`, then create the new entry. Its data is
      `{host, port, username, password, verify_ssl, "takeover": {…}`
      and its **options are the carried keys of `storage-layout.md` §1**
      — `generate_lightcontroller_subcontrols` (a version-1 migrant's `true`
      stays `true`), `generate_scenes`, `alarm_code_format` — written with
      the `const.py` key names B.3/B.4 define; the dropped keys
      (`generate_groups`, `generate_scenes_delay`, `verify_ssl`-as-option,
      `hvac_auto_mode`) are not copied (C.5's review lists them). Order
      matters: disable first, so the entities are unloaded before C.3 runs in
      the new entry's setup. If anything after the disable fails (abort, lost
      connection, unexpected error), re-enable the legacy entry
      (`async_set_disabled_by(old_id, None)`) before returning — wrapped so
      it runs on abort too — a failed takeover must never strand the user
      with a dead integration.
   - `async_step_integration_discovery(discovery_info)`: data
     `{"legacy_entry_id": …}`; set `title_placeholders` to the legacy
     entry's title; `async_set_unique_id(f"takeover_{legacy_entry_id}")`
     only for de-duplication of the discovery card, then switch to the serial
     in confirm (call `async_set_unique_id(serial, raise_on_progress=False)`);
     continue into `takeover_confirm`.
2. `strings/en/config_takeover.json`: every step title, description,
   `data` and `data_description`, the menu options, the abort reasons
   (`smartmacherei_not_supported`, `legacy_entry_missing`,
   `legacy_entry_loaded_elsewhere`), with the warnings about services,
   events and device triggers (R8 §2.3 "Warn about …").
3. Regenerate `translations/en.json` with `scripts/build_strings.py`.
4. `quality_scale.yaml`: none of the takeover steps changes a rule; do not
   flip anything.

## Semantics and evidence

| Rule | Tag | Source | Where |
|---|---|---|---|
| Disable, not remove, the legacy entry | [D] core | R8 §2.1, `core:homeassistant/config_entries.py:2696-2731` | confirm |
| Discovery card via `integration_discovery`, not `import` | [D] core | `config_entries.py:199-213`, `:1671`; `discovery_flow.py:38-82` | discovery step |
| Never copy the token | [I]→ decision | R8 §2.3, §7.2 R5 | confirm |
| smartmacherei refused in 1.0 | decision | R8 §2.3 | confirm |
| `step_id` on every result | [D] | R2 §2.5, §2.11 (2027.5) | all steps |

## Tests (real `hass`, 100 % of `takeover/flow.py`)

Use the C.1 fixtures (`hass_storage`, `load_registries=False`) plus the
`harness` fixture so the connection test is real.

- No legacy entry → the plain user form (no menu).
- Legacy v5 and upstream v4: menu → select → confirm → `CREATE_ENTRY`; the
  created entry has the credentials (v4 read from `options`), `takeover` data
  with variant and phase `pending`, unique id = fake serial, **no** token
  keys, the three carried options set and none of the dropped keys present;
  the legacy entry is `disabled_by=USER` and `NOT_LOADED`.
- A failure injected **after** the disable (aborted flow, lost connection) →
  the legacy entry is back to enabled; a retry completes normally.
- Wrong copied password (fake Miniserver rejects) → credentials form with
  `invalid_auth`, then success → `CREATE_ENTRY` (every error recovers).
- Unreachable host → `cannot_connect`, recover.
- smartmacherei → abort `smartmacherei_not_supported`.
- Existing `loxone_miniserver` entry for the serial without takeover → merge
  path writes `data.takeover`, disables the legacy entry and reloads; with
  takeover → `already_configured`.
- Legacy fixture whose entry carries no serial → the merge/create decision
  matches the existing entry by host + port.
- `integration_discovery` with `legacy_entry_id` → card shows the title,
  confirm works; a second discovery for the same legacy entry is
  de-duplicated (`already_in_progress`).
- Every `FlowResult` carries an explicit `step_id` — on `async_show_form`,
  `async_show_menu`, `async_show_progress` and `async_external_step` alike,
  in the options and subentry flows too; "Custom integrations that leave it out
  log a deprecation warning … In Home Assistant 2027.5.0, `step_id` becomes a
  required argument" [D — HA
  contributors.home-assistant.io/blog/2026/10/23/flow-results-require-step-id/],
  so "where HA requires one" is no longer a test a takeover step can pass by
  accident.
- **Non-vacuity proof:** create the entry before disabling the legacy one
  (assert on the order via the legacy entities still in `entity_sources`
  at create time); copy `token` into `data`; drop the smartmacherei check;
  drop the re-enable on post-disable failure; drop a carried option copy.
  Each must fail a named test; record in the commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: "Add integration offers to take over an
  existing Loxone configuration…", prose voice.
- `docs/integration.md`: no section yet (C.9 writes the guide); add a
  `TODO(C.9)` comment only if the headings test allows it, otherwise nothing.

## Out of scope

Moving entities or devices (C.3), the scanner (C.5, stub only), rollback
(C.4), the bridge side (C.8).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, open PRs or post. No contact with the live Miniserver or
  the owner's HA; the fake Miniserver only.
- Commits `feat(takeover): …`, `test(takeover): …`; cite R8 sections and
  core paths; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py      # takeover/flow.py and config_flow.py at 100 %
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
```

## Report

README §4.8, plus: screenshots are not possible, so paste the rendered
English texts of each step; how the menu behaves with two legacy entries;
any core behaviour that differed from R8 §2.1.
