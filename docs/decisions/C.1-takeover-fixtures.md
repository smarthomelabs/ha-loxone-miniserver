# C.1 — Takeover fixtures are spec-built, not recorded

Status: **decided** (WP-C.1, 2026-11-19). The takeover fixtures under
`tests/fixtures/takeover/` are **hand-built from the spec and tagged
[spec]**, per the WP card and the clean-room rule (WP-R §3). They are
assembled by `scripts/record_takeover_fixtures.py` from
`docs/spec/entities/storage-layout.md` §1–§3 (stored entry, devices, frozen
unique ids) and the smartmacherei markers of R8 §2.3. Nothing was recorded
from, copied out of, or run from the legacy project: its code and web pages
are off-limits here, and its registry entries were never created through a
config flow this machine can replay. R8 §6 had preferred recording from a
throwaway instance running the old integration; the card overrides that for
this repository, and `docs/decisions/` exists to keep the override from
silently rotting into "we copied a fixture from somewhere".

## What is pinned

| File | Stored version | Built by |
|---|---|---|
| `core.config_entries` | 1.5 — **1.1** for `upstream_v4_oldwrite` (see below) | `config_entries.STORAGE_VERSION(_MINOR)`, HA 2026.11.0 |
| `core.entity_registry` | 1.24 (incl. `data.settings.entity_id_parts`, which core reads unconditionally in `_async_load`) | `entity_registry.STORAGE_VERSION(_MINOR)` |
| `core.device_registry` | 3.4 — **1.12** for `legacy_v5_dr2026_10` | `device_registry.STORAGE_VERSION(_MINOR)` |

Each folder's `meta.json` records the generating command, the HA version and
these versions per file. Every field current core reads on load is present
in each record, so nothing in the current-version fixtures relies on a
migration; the two deviations below exist precisely so that a migration does
run, on the only shape where it can.

## The two deviations, both forced by core itself

* **`upstream_v4_oldwrite` stores its config entries at 1.1.** The card asks
  for a v4 entry whose `unique_id` **key is absent** (the very old write,
  `storage-layout.md` §1); R8 §6 names the other v4 shape, `unique_id: null`.
  Both exist in the fixture set: `upstream_v4` is stored at 1.5 with the key
  null (what any HA since config-entries storage 1.2 rewrote old files into),
  `upstream_v4_oldwrite` keeps the key-absent record. A document stored at
  1.5 in that shape does not boot: `ConfigEntries.async_initialize` reads
  `entry["unique_id"]` directly
  (`core:homeassistant/config_entries.py:2498`), and the migration that adds
  the key runs only below storage 1.2. On a real old install the file *is*
  pre-1.2 and core's own migration adds `unique_id: null` on first boot -
  the fixture models that path, and its boot test proves it.
* **The card calls the old device-registry format "2026.10 (1.x)".** It is
  historically off: 2026.8 already wrote 3.x; minor 1.12 is the last 1.x a
  real 2026.7 install left on disk. `legacy_v5_dr2026_10` is written at 1.12
  so core's one-config-entry-per-device migration runs on load. The variant
  name keeps the card's spelling.

## Regenerating

```bash
uv run --frozen python scripts/record_takeover_fixtures.py
```

The script is deterministic (fixed synthetic ids, one fixed timestamp, no
clock, no randomness) and overwrites the folders it owns. Re-run it when
Home Assistant bumps a storage version: update the three version constants'
use, the record builders' field sets against the new
`as_storage_fragment`/loader, and the boot tests' `EXPECTED` counts only if
the fixture content changes. The files carry no real credentials, serials,
hosts or names (spec §5): placeholder password and token, `.invalid` hosts,
serials `504F94000001`/`504F94000002` (the harness fake's) and uuids of the
`00000000-…` family only.

## The smartmacherei refusal is in the fixture set

`smartmacherei/` is the smallest variant on purpose: the takeover **refuses**
this distribution in 1.0 (R8 §2.3, risk R6), so the fixture only has to make
`classify` return `SMARTMACHEREI` - by the options markers, the entity
markers, or either alone - and the flow aborts with
`smartmacherei_not_supported`. Its markers are [X]: the open question is
`LC-C.1-1` (a volunteer's redacted `.storage` confirming them); the folder
`README.md` repeats this. Best-effort support is 1.1 work, out of scope here.
