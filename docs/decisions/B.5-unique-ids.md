# B.5 — Unique ids: the frozen shapes, verbatim, no serial prefix (D16)

Status: **default applied** — owner decision D16 is listed in
`docs/rework/prompts/README.md` §5 with its recommendation ("the frozen shapes
of `storage-layout.md` §3, no serial prefix") and no recorded answer, so WP-B.5
uses that default. Reversing it is a tested unique-id migration (AGENTS.md
rule 8), never an edit of `unique_ids.py`.

## Decision

Every unique id is built in `custom_components/loxone_miniserver/unique_ids.py`
and nowhere else, one function per shape of `docs/spec/entities/storage-layout.md`
§3, reproduced byte for byte:

| Shape | Builder | Note |
|---|---|---|
| `<uuidAction>` | `primary(control)` | the main entity |
| `<sub-control uuidAction>` | `sub_control(uuid)` | Loxone's `<controller>/AI<n>` circuit form, never the parent's uuid |
| `<state uuid>` | `state(uuid)` | includes the legacy notifications sensor (`globalStates.notifications`) |
| `<uuidAction>/answer` `/bell` `/mute` `/up` `/down` `/scene` `/sun-auto`, `_override`, `-code_date` `-history_date` `-device_state`, `<contact uuid>-window` `-state` `-lock` | `suffixed(uuid, suffix)` over `FROZEN_SUFFIXES` | the separator is part of the string |
| `<light-controller uuidAction>-<mood id>` | `mood(uuid, mood_id)` | the mood id is the library's normalised token (`LC-R.5a-8`) |
| `<serial>-loxone_keep_alive_sensor_uuid` and the three other hub diagnostics | `miniserver_diag(serial, kind)` | the only frozen ids carrying the serial — raw, no hash |
| the "New ids" table | `new_id(owner, suffix, control_type, **fields)` over `NEW_SUFFIXES` | complete and final, entered once |

Both suffix tables are keyed by **(suffix, control type)**: `/mute` is the frozen
`IntercomV2` mute switch and the new `SmokeAlarm` siren-mute button, and only the
control type keeps them apart (`storage-layout.md` §3 note). `tests/test_unique_ids.py`
compares both tables with the two spec tables and every builder with the literal
strings of `tests/snapshots/entity_names.json`, which `scripts/gen_entity_names.py`
spells from the spec templates as text — two independent spellings.

## Why no serial prefix (R8 §3)

The `research/08-domain-switch-workplan.md` §3 comparison: unique ids belong to the
project, the serial to the hardware. A prefix would orphan every entity when a
failed Miniserver is replaced and the same project restored, and it would force a
per-record re-key on takeover and rollback. Cross-entry duplicates are allowed by
the 2026.11 registry (identifiers are unique per config entry); the one residual
risk — one project copied onto a second Miniserver — is the guard
`claim_unique_id` (`devices.py`), returning True until WP-C.4 implements the
`duplicate_uuid_across_miniservers` issue.

## Consequences

- Platform packages never edit `unique_ids.py`; an id the spec does not list is
  not built (`UnregisteredIdError`).
- Spec gap found while building the table: none of the "New ids" rows names the
  control **type** that carries it; B.5 took the types from the platform
  inventories (`event.md`, `camera.md`, `image.md`, `valve.md`, `button.md`,
  `binary_sensor.md`, `scene.md`, `media_player.md`, `sensor.md` §8.1). The rocker
  rows use the library's `UpDownDigital`; the real type string is `LC-R.5a-9`.
