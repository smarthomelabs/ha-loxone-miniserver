---
name: takeover-migration
description: "Rules for taking existing installs over from the legacy loxone domain (JoDehli PyLoxone upstream v4 and older, the alxzndr fork v5, smartmacherei) into loxone_miniserver: detection, config-flow steps, registry adoption order, unique-id and device-identifier contract, finish and rollback, service and event shims, the automation scan, and the required tests. Use whenever you touch custom_components/loxone_miniserver/takeover/, the takeover config-flow steps, unique_id or device identifier code, entity domains or units of existing entities, or tests/fixtures/takeover/."
license: Apache-2.0
metadata:
  version: "1"
  owner: ha-loxone-miniserver maintainers
---

# Takeover from the `loxone` domain

Users keep entity ids, history, long-term statistics, the energy dashboard, areas, names, labels,
aliases, voice exposure, dashboards and device ids. Everything below exists to keep that promise.

## Hard rules

1. **Never change an existing unique_id format or device identifier outside a tested migration.**
   Unique ids are kept **verbatim** under the new platform (decision A, R8 §3); see
   [reference/unique-id-map.md](reference/unique-id-map.md). A new entity kind gets a new format; an old
   kind keeps its old one byte for byte.
2. **Never change the entity domain, `unit_of_measurement`, `state_class` or `device_class` of an entity
   that exists in `tests/snapshots/entity_names.json`** without an entry in the "not continued" list and
   the owner's decision. Statistics are keyed by entity_id; a changed unit or state class raises
   statistics issues for every user.
3. **Never copy the legacy token** (`token`, `hash_alg`, `valid_until`, `unsecure_password`). Copy
   host, port, username, password, verify_ssl; `aioloxone` requests a fresh token for its own client UUID.
   Options are **not** all dropped either: `docs/spec/entities/storage-layout.md` §2 "Options a takeover
   carries over" is the only carry-over list — dropping it silently loses lights (circuits that were on)
   and changes alarms (a numeric code reverting to text). Today it names `generate_lightcontroller_subcontrols`
   (missing reads **off**, a migrated `true` stays `true`), `generate_scenes` (missing reads on) and
   `alarm_code_format`; C.2 copies exactly that table and nothing else, and each carried key keeps the
   meaning its new owning package gives it. G.10 closed §2 with `5f4dacc`: those three names are
   final, owned by B.6, B.7 and B.20.
4. **Order is fixed:** guard → snapshot → entities → devices → legacy issues → persist phase →
   platforms → not-continued report. Entities move **before** devices: core's `async_device_modified`
   deletes entities still on the device's old config entry, so a device-first move destroys the
   owner's records (decision `C.3-adoption-order-and-conflicts.md` §1, measured on HA 2026.11;
   this replaces R8 §2.2's written order — amend R8 before re-quoting it).
5. **Disable, never remove, the legacy entry during takeover.** Removal happens only in the
   `takeover_finish` fix flow, on user request, after nothing is linked to it.
6. **Never write to `automations.yaml`, `scripts.yaml` or any user config.** The scan is read-only.
7. **The adoption is idempotent.** Every step is a function of current registry state; a second boot
   changes nothing. The snapshot in `.storage` is never overwritten.

## Detection (`takeover/legacy.py`)

From `hass.config_entries.async_entries(LEGACY_DOMAIN)`:

| Variant | Recognised by | Credentials | Serial |
|---|---|---|---|
| Fork v5 (alxzndr ≥ 0.10) | `version == 5` | `data[host, port, username, password, verify_ssl]` | `entry.unique_id` |
| Upstream v4 (JoDehli 0.10.x) | `version == 4`, `data == {}` | `options[...]` | device `(loxone, serial)` of the entry, else read on connect |
| Upstream v1–v3 | `version < 4` | `options` | as v4 |
| smartmacherei 1.8.x | `version == 4` and options `udp_port` / `auto_configure_udp`, or entities `...-udp_status`, `...-ha_connected` | `options` | device `(loxone, serial)` |

smartmacherei is **refused in 1.0** with a translated abort reason; its devices are keyed by hardware,
not control UUIDs.

## Config flow (`config_flow.py`)

- `user`: menu "Set up a Miniserver" / "Take over existing Loxone configuration" (second item only when
  legacy entries exist).
- `takeover_select`: pick the legacy entry (title, host, variant).
- `takeover_confirm`: copy credentials **and the §2 carry-over options** (hard rule 3); connect with `aioloxone` to validate and read the serial (on
  failure, the credentials form pre-filled); `async_set_unique_id(serial)`, abort if configured; show a
  dry-run count from the scanner; then `async_set_disabled_by(old_id, ConfigEntryDisabler.USER)` and
  `async_create_entry(data={...credentials..., "takeover": {"legacy_entry_id": old_id, "variant": ..., "phase": "pending"}})`.
- `integration_discovery`: raised by the bridge release of the fork with `{"legacy_entry_id": ...}`;
  continues at `takeover_confirm`.

## Adoption, guards, finish, rollback, shims, scan

Step-by-step algorithm with the core APIs and their sharp edges:
[reference/algorithm.md](reference/algorithm.md). In short, core does **not** check for a unique_id
collision on `async_update_entity_platform` (pre-check with `async_get_entity_id`; the legacy record wins),
devices with child devices cannot be moved, and `async_get_device()` /
`add_/remove_config_entry_id` are deprecated (use `async_get_device_by_identifier` and
`new_config_entry_id`).

Two guards around verbatim unique ids:

- Entity creation finds `(domain, loxone_miniserver, uid)` registered to **another** config entry →
  skip the entity, raise issue `duplicate_uuid_across_miniservers` (a copied Loxone project).
- Reconfigure detects a different serial ("Miniserver replaced") → **replace the entry, never re-key
  an id** (finding K-46). `docs/spec/entities/storage-layout.md` §4 owns that decision and the list of
  serial-bearing ids; this skill carries no copy of the list and adds no rule of its own. The takeover
  adopts the disabled legacy entry with a new entry of its own: the serial read at `takeover_confirm`
  becomes the new entry's unique id and the hub device identifier, and every serial-bearing id already
  on disk moves with its entity **verbatim**. An id whose embedded serial disagrees with the live one
  (a swapped device behind the same host) is a `takeover_review` finding, never a silent rewrite —
  matching on host and port already covers the swap, and rewriting ids would break exactly the history
  the takeover exists to keep. Every other reconfigure (host, port, TLS) keeps the plain
  `_abort_if_unique_id_mismatch()`.

## Tests

The required test groups, fixtures and assertions: [reference/tests.md](reference/tests.md). Use the
real `hass` with `hass_storage` (see `ha-testing`). Minimum: end-to-end per variant with "second boot
changes nothing", statistics unchanged, crash/idempotency, collisions, guards, full rollback round trip,
the 1:1 mapping against `tests/snapshots/entity_names.json` including unit, state_class and
device_class, scanner findings, shims, on min/latest/beta HA.

```bash
uv run pytest tests/takeover -q
uv run pytest tests/takeover/test_mapping.py -q   # the 1:1 oracle test
```
