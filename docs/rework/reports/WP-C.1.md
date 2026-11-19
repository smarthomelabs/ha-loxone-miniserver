# WP-C.1 run report — takeover fixtures and legacy-entry reader

Branch `wp/C.1-takeover-fixtures-and-reader`, worktree
`~/github/wt/C.1/ha-loxone-miniserver`, based on `main` at `1946144`.
Home Assistant is the pinned **2026.11.0** (`uv.lock`), test plugin
`pytest-homeassistant==2026.11.0`, library pin `aioloxone==0.0.1`. No
library change was needed.

Nothing was pushed, merged or tagged; no issue or PR was opened, commented
on or closed; the owner's Miniserver and Home Assistant were never
contacted. Fixtures carry placeholder credentials, `.invalid` hosts, the
harness fake's serials and `00000000-…`-family uuids only (spec §5). Every
`uv` command ran with `--frozen`. No commit carries an AI trailer or a
`Signed-off-by`. Clean room held throughout: no legacy project checkout,
package, log or web page was opened; the stored shapes come from
`docs/spec/entities/storage-layout.md` §1–§3 and R8 §2.1/§2.3/§3/§6.

## 1. What changed, and the commits

```
aecb046 docs(takeover): why the fixtures are spec-built, and open LC-C.1-1
8a573e9 feat(takeover): give the smartmacherei refusal its translated text
456a924 test(takeover): boot the fixtures through core and customise them like owners
3021f34 test(takeover): build the legacy storage fixtures from the spec
3816f2f feat(takeover): read and classify stored legacy loxone entries
```

(five commits, each single-topic; this report is the sixth and last.)

| File | What |
|---|---|
| `custom_components/loxone_miniserver/takeover/legacy.py` | the reader: `LEGACY_DOMAIN` (the only spelling of the legacy domain in the integration, no re-export from `const.py`), `Variant`, redacting `LegacyEntry`, `classify` (R8 §2.3 table), `refusal_reason`, `read_legacy_entries` (credentials from `data`/`options`, serial from `unique_id` else the hub device, token keys never read) |
| `scripts/record_takeover_fixtures.py` | the hand fixture builder: assembles all five variants' three `.storage` documents from the spec, deterministically, and documents every choice in its docstring |
| `tests/fixtures/takeover/<variant>/` | `upstream_v4`, `legacy_v5`, `two_miniservers`, `smartmacherei` (+`README.md`), `legacy_v5_dr2026_10`; each with the three storage files + `meta.json` (command, HA version, per-file storage versions, no-secrets note) |
| `tests/takeover/conftest.py` | `legacy_storage(variant [, customised])`, `variant_case`, and `boot` — core's own `async_load_base_functionality` over `hass_storage`, nothing patched |
| `tests/takeover/customise.py` | the Marketplace `_customize` extended per the card: renamed entity, user-disabled and hidden-with-labels records, aliases, entity and device areas, device `name_by_user`, `conversation.should_expose`, a unit override, the YAML `platform: loxone` sensor with no config entry; idempotent, targets records by frozen unique id |
| `tests/takeover/test_boot.py` | 17 tests: every variant boots with pinned counts, `NOT_LOADED` state and zero warnings; the card's shape facts (carried and dropped options, absent `unique_id` key, hub identifier shape, foreign identifier, window contacts, notifications sensor); customise idempotence and survival |
| `tests/takeover/test_legacy.py` | 25 reader tests (classify per version and marker, credentials from the right mapping, serial precedence, junk port refusal, defaults, redaction, refusal) |
| `strings/en/takeover.json` + regenerated `strings.json` / `translations/en.json` | `config.abort.smartmacherei_not_supported` |
| `CHANGELOG.md` | one Unreleased line: recognition now, takeover follows |
| `docs/decisions/C.1-takeover-fixtures.md` | why spec-built, pinned versions, the two deviations, how to regenerate |
| `LIVE-CHECKS.md` | `LC-C.1-1` (smartmacherei markers, needs a volunteer's redacted `.storage`) |
| `docs/rework/reports/WP-C.1.md` | this report |

## 2. Verification

| Command | Result |
|---|---|
| `uv sync --frozen` | clean |
| `pytest` (full suite) | `1373 passed, 11 skipped, 7 warnings in 207.95s`, 452 snapshots passed |
| `pytest tests/takeover` | `42 passed` (25 reader + 17 boot/customise) |
| `coverage run -m pytest` + `python scripts/check_coverage.py` | `Coverage gate passed for 47 modules.`; `takeover/legacy.py` **100 %**, whole `takeover/` package 100 %, total 99 % |
| `ruff check .` / `ruff format --check .` | `All checks passed!` / `126 files already formatted` |
| `mypy` | `Success: no issues found in 127 source files` (strict, via the prek hook too) |
| `python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` (untouched) |
| `uv run --frozen prek run --all-files` | every hook Passed |
| HA matrix | the pinned 2026.11.0 venv ran everything above; no local min/beta venv present (CI runs the matrix) |

One environment note: the suite runs with
`-o addopts="-p no:aioloxone -p no:respx"` because the pinned venv carries
no `pytest-cov` (the dev-group drift of J-3); coverage was produced with
`coverage run` directly, same source and config.

## 3. Non-vacuity evidence

Reader (reintroduced in `takeover/legacy.py`, each watched to fail, named
failing tests in the commit body of `3816f2f`): swapping the `version == 5`
and `data == {}` checks; reading credentials only from `data`; dropping the
entity-marker branch of the smartmacherei detection; un-redacting the
`LegacyEntry` repr; defaulting a junk stored port instead of raising; the
`verify_ssl` default; removing the hub-device serial lookup; widening it to
any identifier (control identifiers leaking as serials); letting the device
identifier outrank the stamped `unique_id`.

Fixtures and harness (commands and failing tests in the commit bodies of
`3021f34`/`456a924`): dropping the notifications entity from the
`upstream_v4` fixture fails
`test_fixture_boots_and_the_reader_classifies_it[upstream_v4]` (the pinned
counts catch a record core would skip silently); deleting
`data.settings.entity_id_parts` from a fixture fails the same test with
`KeyError: 'settings'` at `entity_registry.py:2595` — which also proves
the boot goes through core's real loader, not a stub; removing the aliases
line from `customise` fails
`test_every_customised_field_survives_the_boot`.

## 4. Fixtures: how they were built and what core did with them

Each file was **assembled by hand** by `scripts/record_takeover_fixtures.py`
from the spec (uuids of the `00000000-…` family, `00000001-…` for the
second Miniserver, serials `504F94000001`/`504F94000002`, fixed timestamp,
placeholder credentials). No install, copy, run or replay of another
project was involved; the card's [spec] tag applies to every record. The
optional throwaway-HA recording step was not needed: the boot tests load
the same files through core's real loading and migration code inside the
pinned venv, which is the evidence that step was meant to produce.

Storage versions found in the built files (per `meta.json`):

| Variant | config_entries | entity_registry | device_registry |
|---|---|---|---|
| `upstream_v4` | **1.1** | 1.24 | 3.4 |
| `legacy_v5`, `two_miniservers`, `smartmacherei` | 1.5 | 1.24 | 3.4 |
| `legacy_v5_dr2026_10` | 1.5 | 1.24 | **1.12** |

Core's migrations ran cleanly on load, with zero warnings in the boot log:
the 1.12→3.4 device-registry rewrite turns each `config_entries` list into
the single `config_entry_id`/`primary_config_entry` shape (6 devices, one
deleted device, all entities still attached), and the config-entry 1.1→1.5
migration adds `unique_id: null` to the `upstream_v4` record. The current-
version fixtures load with no migration at all.

Contents per variant (entries / entities / devices): `upstream_v4` 1/7/5,
`legacy_v5` 1/10/6, `two_miniservers` 2/14/10 (uuid-shifted second house,
one deliberate shared uuid `…00aa` on both entries), `smartmacherei` 1/3/3
(marker options, marker entities, `dev_key`-keyed device),
`legacy_v5_dr2026_10` 1/10/6 (identical to `legacy_v5` plus one deleted
device). Every variant carries a foreign (`demo`) device identifier, the
carried and dropped option keys where the shape has them, and frozen §3
unique-id shapes only.

**Fields of R8 §6's table the built files do not contain:** every named
*field* is present as a stored key in the appropriate records. What no
record carries is a non-default value for: entity `icon`, `capabilities`,
non-empty `categories`, `previous_unique_id` (core only sets it during a
unique-id rewrite — C.4's domain), `hidden_by`/`disabled_by` of
`integration`/`config_entry` kind, and device `labels`, `disabled_by`,
`config_subentry_id`. `customise` covers the owner-placed ones (name,
area, labels, aliases, options); a C.x test that needs the rest can add a
targeted record without changing the stored format.

## 5. Evidence

* **[D] core** (installed 2026.11.0, read directly): stored entries load
  without their integration and sit `NOT_LOADED`
  (`config_entries.py:2455-2531`, asserted per variant);
  `async_get_device_by_identifier` is the current lookup, `async_get_device`
  reports an error (`device_registry.py:2206-2214, 2237`, cited in the
  reader's docstring); the entity-registry loader reads
  `data["settings"]["entity_id_parts"]` unconditionally
  (`entity_registry.py:2595`); a stored 1.5 config-entry record without the
  `unique_id` key raises (`config_entries.py:2498`), and the key-adding
  migration runs only below storage 1.2 (`_async_migrate_func`).
* **[spec]**: the v5 stamped shape, the v4 options shape, absent-vs-null
  `unique_id`, options carried/dropped, hub and contact device shapes,
  frozen unique ids, redaction — all from `storage-layout.md` §1–§3, §5,
  embodied in the fixtures and asserted by the boot tests.
* **[X]**: the smartmacherei markers (R8 §2.3) are *not* hardware truth;
  `LC-C.1-1` asks a volunteer for a redacted `.storage`. The classifier,
  the fixture and the folder README all name this dependency.
* **[R] left open** honestly: `storage-layout.md` §6 expects "C.1 fixtures"
  to answer whether any installed entry still sits at version ≤ 3. Spec-
  built fixtures cannot answer what owners have on disk; the reader and the
  classifier handle ≤ 3 either way, and the population question stays open
  until C.10's dry run or volunteer storage lands.

## 6. Deviations from the card (and two forced by core)

1. **`upstream_v4` stores `core.config_entries` at 1.1, not the 1.5 the
   card names.** A 1.5 file whose entry lacks the `unique_id` key crashes
   `ConfigEntries.async_initialize` (`entry["unique_id"]`,
   `config_entries.py:2498`); such a record exists on disk only below
   storage 1.2, where core's own migration adds it as null. The fixture
   now models the real path — old write on disk, key added by core at first
   boot — and the card's "unique_id absent (key missing, not null)" holds
   for the file itself.
2. **The "2026.10 device-registry format (1.x)" is 1.12, last written by
   2026.7**: 2026.8 already wrote 3.x. The variant keeps the card's name,
   `meta.json` records the truth; the migration exercise is unchanged.
3. **The `(loxone, serial)` device-identifier lookup is gone.** The card's
   wording (serial from `entry.unique_id`, else from the device identifier
   `(loxone, <serial>)`) is provably dead code: an entry whose `unique_id`
   is set short-circuits it, and the legacy domain stamps the hub device's
   identifier with the serial only at setup — an entry old enough to lack
   `unique_id` never has that identifier pattern to find. The real fallback
   is what `read_legacy_entries` implements: the hub device of the entry,
   recognised by the legacy model label `Miniserver` (§2), taking the
   serial from *its* legacy identifier value. A non-serial control
   identifier on the hub is refused (named test). This is a deliberate
   reading of spec §1 ("where the serial is then found: … the legacy-domain
   device identifier of the entry's hub device"); if C.2's connect step
   finds owners' installs shaped differently, it is its own question.
4. **`LEGACY_DOMAIN` lives in `takeover/legacy.py` and is not exported
   from `const.py`** — the card's "sole spelling, no re-export" applied
   literally; C.2–C.9 import it from `takeover.legacy`.
5. **Boot harness differs from the marketplace test's shape** in one
   operational way: `async_load_base_functionality` already loads both
   registries *and* initialises the entry store, so nothing may be
   re-initialised afterwards (a second `er.async_load` raises); the fixture
   documents go into `hass_storage` and that one call does the start.
6. **Registry list fields are lists, not frozensets** (`.aliases`,
   `.labels` come back as `list` from the 2026.11 registry); the boot test
   compares sets to say so loudly.
7. The suite had to run with an `addopts` override because the pinned venv
   has no `pytest-cov` (J-3 dev-group drift); this changes nothing about
   the tests themselves.

Nothing needs an owner decision or a hardware step. The one external
request is `LC-C.1-1`: a volunteer's redacted smartmacherei `.storage`
(option keys and unique-id suffixes kept, all identifiers and credentials
placeholdered) to confirm the refusal markers.
