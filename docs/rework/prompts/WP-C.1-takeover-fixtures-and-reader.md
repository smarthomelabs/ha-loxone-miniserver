# WP-C.1: Takeover fixtures and legacy-entry reader

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/C.1-takeover-fixtures-and-reader` off `main` |
| Depends on | WP-B.3 (entry, `takeover/__init__.py` stub, the `harness` fixture), WP-A.5 (`aioloxone.testing`), both merged |
| Runs in parallel with | the wave-8 platform WPs (B.17–B.24), B.25, B.29, A.16; must not run with C.2 |
| Size | M (≈ 2 days) |
| Owner | none |

You work in a git worktree of the integration repository:

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-C.1 -b wp/C.1-takeover-fixtures-and-reader main
cd ~/github/wt/ha-loxone-miniserver-C.1
```

Read first: `AGENTS.md`, `.agents/skills/takeover-migration/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, and in this repository
`docs/rework/research/08-domain-switch-workplan.md`
§1 (inventory), §2.1 (core APIs), §2.3 "Detect and classify", §3 and §6
(fixtures and variants). R8 is the authority for this WP; cite its sections
in commit bodies.

## Goal

The takeover (C.2–C.7) needs two things before any registry is touched:

1. **Registry fixtures in the exact storage format** HA 2026.11 writes for
   the stored shapes users have on disk — **hand-built from the spec and
   tagged [spec]**, so every later test starts from the documented shape,
   not from a guess and not from a copy of another project's code.
2. **A reader that classifies every legacy `loxone` config entry** (upstream
   v1–v4, the stamped v5 shape, smartmacherei) and extracts its credentials and serial,
   without loading the old integration.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/storage-layout.md` — the legacy `loxone` domain's stored data:
  entry keys and versions, the options defaults, the migration chain, the device
  identifiers, the frozen unique ids and the redaction guarantees. This is the file
  this package implements.
- `docs/spec/entities/services-and-events.md` §1 and §2 — the legacy service and event
  names a reader must recognise.
- The spec-built fixtures (C.1 creates them, synthetic uuids and placeholder
  serials only).

**Interoperability, not porting.** C.1 reads the legacy domain's *data* — the shape of
a stored config entry, the identifier and unique-id strings, the service and event
names — because a takeover has to recognise what is already on an owner's disk. That is
an interface, and it is the one place in the plan where another integration's data is
described (`storage-layout.md` says so itself). It is **not** a licence to read that
integration's source: the spec and the spec-built fixtures are the source,
and the variant names below are names of *stored shapes*, not of code.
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

- R8 §2.1: `async_entries("loxone")` returns entries whose code is gone
  (`core:homeassistant/config_entries.py:2455-2531`); state `NOT_LOADED`.
- R8 §6 "Fixtures": storage versions `core.config_entries` 1.5,
  `core.entity_registry` 1.24, `core.device_registry` 3.4; one extra variant
  in the 2026.10 device-registry format (1.x, with a `config_entries` list).
  That stored **field** is not the deprecated **property**: a regular device is
  still serialised with `config_entries`, `config_entries_subentries` and
  `primary_config_entry`, "computed internally without reporting", so a fixture
  carries them and the reader parses them as data — while Python code that
  reads `DeviceEntry.config_entries` on a live entry logs a warning ("a
  custom integration keeps working with a logged warning until Home Assistant
  Core 2027.10"; the enforcement landed in 2026.10, so it is live on this
  package's floor venv — `foundation.md` §1.2 carries the URL), so no fixture
  helper exposes those properties and nothing in C.1–C.4 reads them
  (`foundation.md` §1.2: use `DeviceEntry.config_entry_id`).
  Neither does anything read stored restore state through
  `RestoreStateData.last_states`: "As a consequence,
  `RestoreStateData.last_states` has been removed. Integrations which read
  stored states directly from `RestoreStateData` must use the new
  `RestoreStateData.async_get_stored_state` method instead"
  [D — HA
  contributors.home-assistant.io/blog/2026/10/06/restore-state-last-states-removal/].
  The attribute is gone in 2026.11; this integration has no `RestoreEntity`
  at all, and the same page leaves that route untouched ("Integrations which
  restore state by extending `RestoreEntity` … and call `async_get_last_state`
  or `async_get_last_extra_data` are not affected"); if a later package ever
  needs a stored state it calls `async_get_stored_state(entity_id)`.
- R6 §6.2, §6.6 (smartmacherei).

### Code from earlier WPs

- `custom_components/loxone_miniserver/const.py` (`DOMAIN`), the
  `takeover/__init__.py` stub from B.3, `tests/conftest.py` (`harness`,
  `setup_integration`) and `tests/harness.py` (`harness` per
  `docs/rework/research/harness.md` §5).

## Deliverables

1. `custom_components/loxone_miniserver/takeover/legacy.py`:
   - `LEGACY_DOMAIN = "loxone"` — the **only place** the legacy domain's name
     is spelled as a string anywhere in the integration; every other module
     (C.2–C.9, tests) imports the constant, and there is no re-export from
     `const.py`.
   - `class Variant(StrEnum)`: `UPSTREAM_V1_V3`, `UPSTREAM_V4`, `LEGACY_V5`,
     `SMARTMACHEREI`, `UNKNOWN`.
   - `@dataclass(frozen=True) class LegacyEntry`: `entry_id`, `title`,
     `variant`, `host`, `port`, `username`, `password`, `verify_ssl`,
     `serial: str | None`, `disabled_by`, `state`. `__repr__` redacts the
     password.
   - `classify(entry: ConfigEntry, ent_reg, dev_reg) -> Variant` following
     the R8 §2.3 table: `version == 5` → `LEGACY_V5`; `version == 4` and `data == {}`
     → upstream v4 unless smartmacherei markers are present; `version < 4` →
     v1–v3; smartmacherei detected by option keys **or** registry entities
     whose unique id ends in `-udp_status` / `-ha_connected`.
   - `read_legacy_entries(hass) -> list[LegacyEntry]`: all entries of
     `LEGACY_DOMAIN`, credentials from `data` (v5) or `options` (≤ v4);
     serial from `entry.unique_id` (v5), else from the device
     `(loxone, <serial>)` linked to the entry
     (`dr.async_get_device_by_identifier`, never the deprecated
     `async_get_device`), else `None` ("read when connecting", C.2).
   - Token keys are never read into `LegacyEntry` (R8 §2.3: do not copy
     the token; R8 §7.2 R5).
   - `refusal_reason(variant) -> str | None` returns the translation key
     `smartmacherei_not_supported` for smartmacherei (refuse in 1.0, R8 §2.3).
 2. `scripts/record_takeover_fixtures.py` (dev tool, not shipped): **builds each
    fixture by hand**: the script assembles the three `.storage` files from
    `docs/spec/entities/storage-layout.md` §1–§3 (synthetic uuids from the
    `00000000-…-000000000001` family, placeholder serials) and serialises them.
    C.1 never installs, copies or runs another project's integration to get a
    fixture, and **never creates registry entries through a config-flow REST
    call**: the stored shapes are written directly from the spec, because the
    flow of the code that wrote them no longer exists on the test machine.
    Optionally the script then *boots* the built files in a **throwaway** Home
    Assistant (a throwaway virtualenv per `docs/rework/prompts/README.md` §4.6,
    run as `python -m homeassistant -c <tmp>` on the pinned beta) purely to
    record what core's migrations do to them; any local server it starts must
    refuse hosts other than `127.0.0.1`. If a variant cannot be built from the
    spec, report it as blocked and name the missing fact; the alternative is the
    owner recording a test installation and redacting it (never their own).
    Document every step in the module docstring; it is re-runnable when Home
    Assistant's storage versions bump.
3. `tests/fixtures/takeover/<variant>/{core.config_entries,core.entity_registry,core.device_registry}`
   for `upstream_v4`, `legacy_v5`, `two_miniservers` (two legacy entries, the
   second built from a uuid-shifted copy of the fixture, plus one deliberate
   shared uuid), `smartmacherei` (hand-built from the R8 §2.3 markers and
   `storage-layout.md` §1; say so in a `README.md` in that folder), and `legacy_v5_dr2026_10` (device registry in
   the 2026.10 1.x format with a `config_entries` list, to exercise core's own
   migration on load). Each folder carries `meta.json`: how it was produced
   (command, HA version, date) and that it contains no real credentials (the
   harness fake's test user only).
4. `tests/takeover/customise.py`: `customise(storage: dict) -> dict`, the
   Marketplace-style `_customize` (R8 §6 "customised"): a renamed entity_id,
   a user-disabled entity, a hidden entity with labels, aliases, an entity
   area, a device area, a device `name_by_user`, the voice exposure option
   `conversation.should_expose`, a unit override `sensor.unit_of_measurement`,
   and a YAML `platform: loxone` sensor record (`config_entry_id: None`).
5. `tests/takeover/conftest.py`: a fixture `legacy_storage(variant, customised)`
   that loads a fixture into `hass_storage`, and a helper
   `boot(hass_storage, variant)`; the pattern is
   `@pytest.mark.parametrize("load_registries", [False])` +
   `hass_storage` as in `core:tests/components/marketplace/test_takeover.py:196-271`.
6. Translation fragment `strings/en/takeover.json` with the refusal text.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Stored entries load without their integration; state `NOT_LOADED` | [D] core | `core:homeassistant/config_entries.py:2455-2531` | `read_legacy_entries` | – |
| The stamped v5 shape keeps credentials in `data`, unique id = serial | [spec] built fixture | `storage-layout.md` §1 | `classify` | – |
| Upstream v4 keeps everything in `options`, `unique_id` null | [spec] built fixture | `storage-layout.md` §1 ("Upstream … stops at version 4") | `classify` | – |
| smartmacherei markers | [X] | R8 §2.3, smartmacherei 1.8.4 | `classify` | LC-C.1-1 (a volunteer's smartmacherei `.storage`, redacted, confirms the markers) |
| Serial from device `(loxone, serial)` | [spec] built fixture | `storage-layout.md` §2 | `read_legacy_entries` | – |
| `async_get_device()` reports an error since 2026.11; use `async_get_device_by_identifier(identifier, config_entry_id)` | [D] core | `core:homeassistant/helpers/device_registry.py:2206-2214, 2237` | – | – |

## Tests

Real `hass` fixture, no patched registry APIs.

- `classify` for each fixture variant and for hand-made `MockConfigEntry`s
  (v1, v2, v3, v4, v4 + smartmacherei options, v4 + smartmacherei entities
  only, v5, an unknown v6 → `UNKNOWN`).
- `read_legacy_entries`: credentials from `data` vs `options`; serial from
  unique id, from the device, and `None`; token keys absent from the result
  and from `repr`.
- Each fixture boots: `hass_storage` + `load_registries=False`, then
  `er.async_load` / `dr.async_load`; assert entity and device counts, and
  that `legacy_v5_dr2026_10` is migrated by core to one config entry per device
  without errors in the log.
- The built fixtures also carry, per `storage-layout.md` §1–§3: the **carried**
  and the **dropped** option keys (so C.2 has both to tell apart), a v4 entry
  whose `unique_id` is absent (key missing, not null), a hub device with the
  legacy identifier shape, a **foreign** device identifier on the same entry
  (not `loxone`-namespaced — C.4's rollback must not touch it), window-contact
  entities and the notifications sensor. `read_legacy_entries` and the loader
  assert each shape round-trips.
- `customise` is idempotent and every customised field is present after a
  boot.
- **Non-vacuity proof:** swap the `version == 5` and `data == {}` checks,
  read credentials only from `data`, drop the smartmacherei entity marker:
  each must fail a named test. Record the commands and failing test names in
  the commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: one prose line ("The integration can now
  recognise existing Loxone installations; the takeover itself follows.").
- `docs/decisions/C.1-takeover-fixtures.md`: why spec-built fixtures, how to
  regenerate them, the storage versions pinned, and the smartmacherei
  refusal.
- `LIVE-CHECKS.md`: `LC-C.1-1` as above (no hardware of the owner; needs a
  volunteer's redacted storage).

## Out of scope

The config-flow steps (C.2), any registry mutation (C.3), the scanner (C.5),
best-effort smartmacherei support (1.1), recording from the owner's real HA
(C.10 dry run only, never here).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, open a PR or post anything. Never contact the live
  Miniserver or the owner's Home Assistant; the throwaway HA
  runs in a temp dir on localhost against the fake Miniserver only, and is
  stopped and deleted at the end.
- No real credentials, serials or names in fixtures; the fake Miniserver's
  serial and this repository's synthetic `tests/fixtures/LoxAPP3.json` only.
- Commits: `test(takeover): …`, `feat(takeover): …`; bodies cite R8 sections
  and core paths; no AI attribution trailers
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
```

## Report

README §4.8, plus: how each fixture was generated, the
storage versions found in the files, whether core's 2026.10→2026.11
device-registry migration ran cleanly, and any field from R8 §6's table that
the built files do not contain.
