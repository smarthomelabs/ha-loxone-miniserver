# WP-B.3: entry.py, typed runtime_data, hub device, availability, test harness

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.3-entry-runtime-harness` off `main` |
| Depends on | WP-B.1, WP-A.6/A.7/A.8 (merged — B.3 uses the session constructor A.6 exports, per the library contract §Lifecycle, and the `aioloxone.structure` model) **and the WP-F.3 toolchain switch-over** — B.3 waits for it: this package writes the 2026.11 entry APIs (`None` returns, `async_unload_platforms_or_raise`) and the locked toolchain still runs 2026.10.4 until a phcc release tracks the floor (finding I-3, `docs/development.md` "phcc ↔ HA version mapping"); until then this package is BLOCKED, do not write bool returns as a stopgap. **Library gates, each applied to `contract.md` and implemented on library `main`** (not "WP-F.12 merged" — `foundation.md` §11): CG-F12-1 (`connect()` / `start_updates()` split — §3's setup order and the `snapshot()` seeding fallback below); **the library `testing` lane** shipping `docs/spec/testing.md` §8.4's names (`MiniserverHarness`, `run_harness`, fixture `miniserver_harness`) |
| Runs in parallel with | WP-B.2, WP-A.13, WP-A.14, WP-A.15; must not run with WP-B.4 or WP-B.5 (they build on this harness) |
| Size | M (≈ 2 days) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.3 -b wp/B.3-entry-runtime-harness main
cd ~/github/wt/ha-loxone-miniserver-B.3
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; the library's `docs/contract.md`
(`~/github/aioloxone/docs/contract.md`, WP-A.2); in this repository:
`docs/rework/research/02-ha-best-practices.md` §2.2, §2.5 (migrations,
return `None`), §2.6, §2.7, §3; `docs/rework/research/07-platinum-gap-audit.md`
§2 rows `runtime-data`, `test-before-setup`, `config-entry-unloading`,
`log-when-unavailable`, `devices`, `inject-websession`, and §8.1, §8.3;
`docs/spec/entities/foundation.md` §1.2 (the hub device), §3 (setup order,
fan-out, availability), §11 (the CG-F12 gates); `docs/spec/entities/storage-layout.md`
§1 (the entry `data` keys a token refresh writes); `docs/spec/entities/services-and-events.md`
§4 (setup vs runtime auth, the `firmware_unsupported` floor); in aioloxone, `git -C
~/github/aioloxone show main:docs/spec/transport.md` §3.2/§3.7 (the two-phase
bootstrap) and §7.5 (the bounded transient-401 escalation window during a
Miniserver reboot — there is no incident file in either repository; the
behaviour lives in that spec section).

## Goal

The integration connects to a Miniserver through `aioloxone`, exposes the
connection as typed runtime data, registers the hub device, and gives
every later WP a wire-level test harness on the real `hass` fixture.

1. `async_setup_entry` builds the session through the constructor A.6 exports
   (injected `aiohttp.ClientSession`, host, credentials, `ssl`, `token_store`,
   per the library `docs/contract.md` §Lifecycle; use the names A.6 actually
   exported) on Home Assistant's aiohttp session, awaits `session.connect()`
   (the two-phase bootstrap's first phase: probe → auth → structure, library
   `transport.md` §3.7 — there is **no HTTP-only bootstrap step**), maps
   library errors to `ConfigEntryNotReady`, `ConfigEntryAuthFailed` (reauth
   starts) and `ConfigEntryError`, all with translation keys and **no log
   before raising**.
2. `session.start_updates()` runs only after the platforms are forwarded
   (`transport.md` §3.7: nothing is delivered to a subscriber before step 3;
   CG-F12-1). Until CG-F12-1 is in the pin, the pinned single-phase
   `connect()` already arms the push stream — then every entity seeds its
   first state from the session `snapshot()` on attach, `None` before the
   first `CONNECTED` (`foundation.md` §3). The session's supervisor task
   stays owned by the entry (`entry.async_create_background_task`).
3. `entry.runtime_data` is a `LoxoneRuntime` dataclass; the alias
   `type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]` is used in every
   signature. Nothing goes into `hass.data[DOMAIN]`; nothing is stamped
   onto the `ConfigEntry` object.
4. Availability comes from one connection signal; the loss is logged once
   at **info** and the recovery once (R7 `log-when-unavailable`: a warning per
   disconnect is the noise that rule exists to stop).
5. Token changes are persisted into `entry.data` without a reload; there
   is **no update listener** at all (a listener plus
   `async_update_reload_and_abort` breaks in 2026.12, R7 §8.1). Unload
   never kills the token; only `async_remove_entry` runs the library's
   token kill (aioloxone `docs/spec/auth.md` §4.8: `killtoken` is sent
   only when the user removes the integration — never on reload, never on
   errors).
6. The hub device has full `DeviceInfo` — the 2026.11 **dataclass**, so
   `DeviceInfo(identifiers=…, name=…, …)` with attribute reads and writes,
   never a dict literal, never `info["name"]`/`.get(...)`/`.update(...)`;
   an unset field reads `UNDEFINED` (truthy!), so a test asserts
   `entity.device_info.<field> is UNDEFINED`, never `is None`, and a device
   info that is stored or serialised goes out as `.as_dict()`
   (`foundation.md` §1.2). The hub is a **main** device
   (`async_get_or_create` / `async_get_or_create_from_info`), never a child of
   anything.
7. A test harness every later B-WP uses (below), plus stub hooks for
   takeover (C.3) and dynamic devices (B.25).

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/foundation.md` §1 (identity, the hub device), §3 (state fan-out
  and availability) and §4 (the command path) — what the runtime, the hub device and
  the entity base must expose to every platform.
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

- A.2 `aioloxone.contract` (`MiniserverSession`, `ConnectionState`,
  events `ConnectionChanged`, `StructureChanged`, `AuthRequired`,
  `TokenChanged`), `aioloxone.errors`.
- A.6/A.7 `aioloxone` — the session class the constructor exports per the
  contract §Lifecycle (injected `aiohttp.ClientSession`, host, credentials,
  `ssl`, `token_store`, plus the optional `structure_store` seam when
  CG-F12-7 is in the pin, marked pending until then); use the names
  A.6/A.7 actually exported, read their docs.
- A.5 + the library `testing` lane — `aioloxone.testing`: `MiniserverHarness`,
  `run_harness`, the `miniserver_harness` fixture and the `FakeMiniserver`
  behind them (`docs/spec/testing.md` §8.4).
- A.8 `aioloxone.structure.Structure`, `MsInfo`.
- B.1 `const.py`, `strings/`, `scripts/build_strings.py`.

## Deliverables

- `custom_components/loxone_miniserver/runtime.py`:
  `@dataclass class LoxoneRuntime` with `session`, `structure`,
  `hub_device_id: str`, `serial: str`, `connected: bool`,
  `add_entities: dict[Platform, AddEntitiesCallback]` (filled by platform
  setups, used by B.25), `unsubs: list[CALLBACK_TYPE]`;
  `type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]`; helper
  `signal_connection(entry_id) -> str` (dispatcher signal name, internal)
  or a small listener list on the runtime; pick one and document it.
- `custom_components/loxone_miniserver/entry.py`:
  `async_setup_entry`, `async_unload_entry`, `async_migrate_entry`
  (VERSION 1: only minor-version steps; raise `ConfigEntryError` with a
  translation key for unknown future versions), all returning `None` and
  raising on failure (R2 §2.5, 2026.11).
  - Session: `async_get_clientsession(hass, verify_ssl=<the TLS key of the
    entry data>)`; **every `entry.data` key is a constant in `const.py`
    (B.1), including the TLS/verify key** — no bare string keys. If the
    library needs an isolated cookie jar for cloud access, use
    `async_create_clientsession` and say why in a comment. SSL contexts
    come from `homeassistant.util.ssl` (never built in the loop).
  - Order (`foundation.md` §3, `transport.md` §3.7): build the session →
    `await session.connect()` → `await takeover.async_adopt_if_needed(hass,
    entry)` → register hub device → `entry.runtime_data = …` →
    `async_forward_entry_setups` → `await dynamic.async_watch_structure(hass,
    entry)` → `await session.start_updates()`. There is no separate
    HTTP-only bootstrap step (§3.2: the structure download travels the
    authenticated socket); the supervisor task stays
    `entry.async_create_background_task`-owned.
  - Library events: `ConnectionChanged` → update `runtime.connected`, log
    once per flip at info, notify entities; `AuthRequired` /
    `ConnectionChanged(AUTH_REQUIRED)` **at runtime** → call
    `entry.async_start_reauth(hass)` and mark the entry's entities
    unavailable — never raise a setup exception from the callback
    (`services-and-events.md` §4); `TokenChanged` →
    `hass.config_entries.async_update_entry(entry, data={**entry.data,
    **event.token.to_mapping()})` (the field names are the library's
    `TokenData.to_mapping()` keys; never logged); `StructureChanged` →
    forwarded to `dynamic` (stub).
  - Unload: `await hass.config_entries.async_unload_platforms_or_raise(...)`
    (the 2026.11 name — "It raises a translated `ConfigEntryError` when a
    platform fails to unload, instead of returning `False`", and the entry
    functions themselves "now return `None` instead of a boolean. They either
    succeed, or raise one of the `ConfigEntry*` exceptions"
    [D — HA
    contributors.home-assistant.io/blog/2026/10/23/config-entry-methods-return-none/]),
    then `await session.close()` (no token
    kill), run `unsubs`.
  - `async_remove_entry` (entry removed by the user): run the library's
    token kill — the auth spec's kill policy (§4.8) reserves `killtoken`
    for exactly this moment; the integration builds the command nowhere.
    Best-effort: a transport failure is recorded at most, removal proceeds.
    **No repair-issue cleanup here**: an issue created with
    `config_entry_id=entry.entry_id` is deleted with the entry by Home
    Assistant (2026.11), so a delete loop over this domain's issue ids in
    `async_remove_entry` is a finding, not a feature
    (`services-and-events.md` §4).
- `custom_components/loxone_miniserver/__init__.py`: thin; delegates to
  `entry.py`; `async_setup` stays (B.28 adds services there).
- `custom_components/loxone_miniserver/devices.py` (B.5 extends it):
  `hub_device_info(probe, structure, entry) -> DeviceInfo` per
  `foundation.md` §1.2 as closed by WP-G.10: identifiers `{(DOMAIN, serial)}`
  with the serial the connection probe's `snr` used **verbatim** (never
  `msInfo.serial_nr`); **no `connections` at all** — no MAC, no IP (owner
  decision O1); manufacturer `Loxone`; `model` from the Miniserver type code
  (`0` Gen 1, `1` Go Gen 1, `2` Gen 2, `3` Go Gen 2, `4` Compact, anything
  else → the plain `Miniserver` — never blank); `sw_version` = the probe's
  `version` rendered by the library's `software_version_string` (the probe
  is the only firmware source; `msInfo` carries no firmware field on current
  firmware); `serial_number` = the serial; `name` from `msInfo.msName`;
  `configuration_url` built from the entry's host/port/TLS; **no
  `suggested_area`** (areas arrive via the option in B.4/B.5).
- `custom_components/loxone_miniserver/takeover/__init__.py`:
  `async def async_adopt_if_needed(hass, entry) -> None: return None`
  with a docstring "filled by WP-C.3". `custom_components/loxone_miniserver/dynamic.py`:
  `async def async_watch_structure(hass, entry) -> None` and
  `async def async_handle_structure_changed(hass, entry, event) -> None`,
  both no-ops with "filled by WP-B.25".
- Exceptions in `strings/en/exceptions.json`: `cannot_connect`,
  `invalid_auth`, `user_blocked`, `user_disabled`, `firmware_unsupported`,
  `unknown_entry_version`, `not_implemented` removed. Setup runs the
  **local pre-connect firmware gate**: the probe's version against a 10.2
  floor written here, through the library's `meets_minimum_firmware` —
  until CG-F12-6 lands with a corrected library constant (the pinned
  `MINIMUM_SUPPORTED_FIRMWARE` is still `(7, 0, 0)` against the documented
  10.2 floor), firmware 7.0–10.1 must land on the `firmware_unsupported`
  repair, not in a reauth loop (`services-and-events.md` §4).
  The synthetic structure fixture `tests/fixtures/LoxAPP3.json` is **authored
  here**: control types, states and details from the Structure File v17 sections
  and the inventories in `docs/spec/entities/`, uuids from the synthetic
  fixture family of `storage-layout.md` §5, serial `504F94000001`. It is
  then frozen (README §2); a WP that needs more controls adds
  `tests/fixtures/controls/<WP>.json`. Nothing is copied in from another
  project's fixture.

  **N2 (night-report decision): the fake Miniserver and the harness come
  from the library.** Tests drive `aioloxone.testing`'s shipped harness —
  `MiniserverHarness`, `run_harness` and the `miniserver_harness` fixture,
  the names fixed in the library's `docs/spec/testing.md` §8.4 (marked
  pending until the `testing` lane lands). This package never copies a
  harness file out of the library repository and defines no harness, fake
  or fault helper of its own; steering is `harness.push` /
  `harness.push_text`, assertions are on `harness.sent`, faults go through
  `harness.inject(Fault.…)`, and routes the fake does not model get
  `harness.fake.add_handler(prefix, fn)`. If the kit lacks something a B
  test needs (a fault, a route), that is a library gap: report it with the
  exact signature, and open a library issue; do not keep a duplicate copy
  here.
  **Registration (WP-G.1, merged):** the kit's fixtures come from
  `aioloxone.testing` via `tests/conftest.py` (registered once there, with
  `-p no:aioloxone` in the pytest addopts); never add a second registration —
  no `-p aioloxone…` on a command line and no copy of the fixtures into this
  repository — and never re-declare them in a platform test file. A test
  that deliberately trips the pytest-socket block must clear
  `HASocketBlockedError.instances` (phcc's cleanup counts blocked-socket
  errors), or it fails in teardown with "the test opens sockets".
- `tests/conftest.py` (owned by this WP; later WPs only add fixtures in
  their own `tests/<area>/conftest.py`):
  - `loxapp3` (session-scoped, deep-copied per test) loaded from
    `tests/fixtures/LoxAPP3.json`;
  - `loxapp3_with(*overlays: str | dict) -> dict`: deep-merges
    `tests/fixtures/controls/<name>.json` files (or dicts) into
    `controls`, so a platform test can add one control without touching the
    shared fixture;
  - `loxone_harness` — the consumer-prefixed fixture every platform test
    uses: it **requests** the kit's `miniserver_harness` and returns a
    derived harness bound to `tests/fixtures/LoxAPP3.json`, credentials
    `test`/`test`, serial `504F94000001` (synthetic). It never redefines a
    kit fixture name — redefining `miniserver_harness` (or any
    `aioloxone.testing` fixture) in a `conftest.py` replaces the plugin
    fixture, the kit's teardown stops owning the device, and fakes or
    sockets outlive the test (`testing.md` §8.4, "Extending the fixture
    without shadowing it"). If the merged socket-splice in `tests/conftest.py`
    keys on kit fixture names, extend it to cover tests requesting
    `loxone_harness` too — the splice position (before the fake binds), not
    the mere presence of a fixture, is what makes the fake start;
  - `mock_config_entry` (`MockConfigEntry` with `data` pointing at the
    harness fake's host/port, `unique_id` = serial);
  - `setup_integration(hass, entry, *, platforms=None)`: patches
    `PLATFORMS` when a test wants one platform (bosch_alarm pattern, R2 §3),
    sets up, waits for the session to reach `CONNECTED`;
  - state steering and assertions use the harness methods above
    (`push`/`push_text`, `harness.sent`, `harness.inject(Fault.DROP_TCP)`,
    `Fault.STALL`, `Fault.CLOSE_4003`, …, `harness.clear_faults()`), not
    consumer-named passthroughs — a consumer name for a kit behaviour is
    the drift N2 exists to prevent.
- `tests/test_entry.py` and `tests/test_runtime.py` (cases below).
- `quality_scale.yaml`: flip `runtime-data`, `test-before-setup`,
  `config-entry-unloading`, `log-when-unavailable`, `async-dependency`,
  `inject-websession` to `done` (B.2 table) once their checks pass.

## Semantics and evidence

| Rule | Tag | Source | Where | Live check |
|---|---|---|---|---|
| `start_updates()` only after the platforms are forwarded; nothing is delivered to a subscriber before it | [D] | aioloxone `transport.md` §3.2 (a socket open too early dies on the auth deadline) and §3.7, `foundation.md` §3 | `entry.py` order | – |
| Token persisted on every change, not killed on reload (kill only on entry removal) | [O] | `storage-layout.md` §1 (the integration-owned keys a refresh writes), aioloxone `auth.md` §4.8 | `TokenChanged` handler, `async_remove_entry` | – |
| Transient 401 during a Miniserver reboot must not start reauth at once | [O] recorded | aioloxone `docs/spec/transport.md` §7.5 (bounded escalation window; the 2026-09-02 reboot incident it records); A.7 owns the window | only react to `AuthRequired` | – |
| Serial and firmware come from the connection probe (`snr`, `version`), never `msInfo` | [D] | `foundation.md` §1.2, aioloxone `transport.md` §2 / `structure.md` §2 | `hub_device_info` | – |
| The hub registers no MAC or IP connection; matched by serial | — decided | owner decision O1, `foundation.md` §1.2 | hub `connections` empty | – |
| HA logs `ConfigEntryNotReady` itself; log-and-raise is a violation | [D] rule | R7 `test-before-setup` | `entry.py` | – |
| Options listener + reload helpers break in 2026.12 | [D] blog | R7 §8.1 | no listener; options via `OptionsFlowWithReload` (B.4) | – |

## Tests (real `hass`, fake Miniserver, no patched HA APIs)

- Setup succeeds; `entry.runtime_data` is a `LoxoneRuntime`; hub device
  fields (identifier `(loxone_miniserver, <serial>)`, `serial_number`, **no
  connections**, `model` from the type code including the plain-`Miniserver`
  fallback for an unknown code, `sw_version` = probe `version` through
  `software_version_string`, `configuration_url` from the entry data).
- Fake server unreachable → `ConfigEntryState.SETUP_RETRY`; no
  `ERROR`/`WARNING` record from this integration during the attempt
  (assert `caplog`).
- Wrong password → `SETUP_ERROR` with reauth flow in progress
  (`hass.config_entries.flow.async_progress()`).
- User blocked (fake closes 4003) after setup → reauth **started via
  `async_start_reauth` from the callback, not raised from it**, entities
  stay unavailable, no reconnect storm (count connection attempts).
- `harness.inject(Fault.DROP_TCP)` → `runtime.connected` false, one info
  log; the fake accepts the reconnect → true, one info log; exactly two
  log lines.
- Token refresh on the fake → the `TokenData.to_mapping()` keys in
  `entry.data` updated, entry not reloaded (track `async_setup_entry` call
  count), no token in any log.
- Unload → `NOT_LOADED`, websocket closed, no `killtoken` sent, no pending
  tasks (`hass.async_block_till_done` and assert the session task done);
  removing the entry does send the kill.
- Two entries against two fake servers with disjoint structures
  (`loxapp3_with` + uuid shift): unloading one leaves the other connected.
- Migration: an entry at `VERSION 2` → `MIGRATION_ERROR` with translated
  reason.
- Harness self-tests: `harness.push()` reaches a subscriber registered on
  `runtime.session`; `harness.sent` sees a command sent through the
  session.
- **Non-vacuity proof:** (1) call `start_updates()` before
  `async_forward_entry_setups` — the test asserting no value reaches an
  entity before its platform is set up must fail; (2) add a
  `_LOGGER.warning` before the `ConfigEntryNotReady` raise; (3) log the
  loss at warning; (4) reload on token change. Each must fail a test;
  restore; record in commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: "Connects to the Miniserver; the
  Miniserver appears as a device" in prose voice.
- `docs/development.md`: a "Test harness" section documenting every
  fixture above with a 10-line example; later prompts point here.
- `LIVE-CHECKS.md`: no live-check entry owned by this package (the serial
  vs router-MAC question left with the hub's no-MAC decision — owner
  decision O1, `foundation.md` §1.2).

## Out of scope

Entities and the registry (B.5), the config flow (B.4), services (B.28),
diagnostics/system health/repairs (B.29), structure diff (B.25), takeover
(C.*). Do not implement any platform.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the code of
  the legacy checkout and package listed in `AGENTS.md`, and never copy from
  them or from a rewrite of them. A rule whose only witness is a legacy
  implementation is [I]: it needs its live-check id before code may rely on
  it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- No workaround for a library bug in the integration (R9 §6.4): if
  `aioloxone` lacks something, stop and report the exact gap. The same holds for
  the test harness: it is imported from `aioloxone.testing` and never copied
  into this repository (night-report N2).
- Secrets never in logs, events or test output.
- Small commits (`feat(entry): …`, `test(harness): …`), no
  `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
scripts/check-aioloxone-ref.sh                 # step 0: ../aioloxone must be the tip of aioloxone main (I-5)
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py --report
# HA matrix: CI runs min/latest/beta; the local floor venv is the one
# documented in docs/development.md (README §4.6).
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: the library API names you used (so B.4/B.5 can rely
on them), any library gap found, the harness fixture list, which
quality-scale rules you flipped.
