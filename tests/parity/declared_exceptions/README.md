# Declared parity exceptions

A frozen identity record (`tests/snapshots/entity_names.json`) that a platform
package decides **not** to reproduce is either an **exception** here or a
**removal** one level up in `../not_continued.yaml`; both mean *the entity must
not exist* and `checks.entity_problems` enforces that for either. The release
gate drew the line at the card's words — "those are removals, not exceptions"
(owner decision Q2): the never-pushed energy registers (`sensor.md` §2.6), and
the intercom `switch` records and `TextInput` sensor duplicate of
`storage-layout.md` §3a "Not continued", are removals; nothing else retires a
frozen id without an entry in one of the two lists.

One file per platform stem, named by `checks.list_file` — `<platform>.yaml`
(the `sensor_energy` split carried `sensor.md` §2.6's list name until its
records moved to `../not_continued.yaml` at the release gate). A record of one
stem may only be listed in the file of that stem. One entry per unique id:

```yaml
"00000000-0000-0000-000000000000a703":
  reason: the register is never pushed by the Miniserver (phantom entity)
  evidence: "[O] LC-I.F7-2 registry dump"
  owner: WP-B.12
  decision: docs/decisions/B.12-energy-registers.md
```

A dot-styled key is a **named exception** (`sensor.storage_level_model`): it
excuses an attribute claim of `entity_contract.json`, not an identity record,
and only the three names of the release-gate card may exist
(`checks.NAMED_EXCEPTIONS`): `binary_sensor.info_only_inference`,
`sensor.reset_counter_state_class` and `sensor.storage_level_model` — a fourth
invented name is a problem, not an exception (review M3).

`tests/parity/test_parity.py` asserts that every declared or removed id is a
frozen record, that neither list carries an incomplete entry or a name it may
not use, and that none of these entities exists in the running integration.
C.7's "not continued" review list must cover the ids of
`../not_continued.yaml` (prompts README §2).
