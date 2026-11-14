# Declared parity exceptions

A frozen identity record (`tests/snapshots/entity_names.json`) that a platform
package decides **not** to reproduce moves here instead of staying pending: an
artefact the spec calls fiction (the never-pushed energy registers,
`sensor.md` §2.6), or a deliberate domain change that a registry move cannot
bridge (`storage-layout.md` §3a "Not continued").

One file per pending list, named by `checks.list_file` — `<platform>.yaml`, and
`sensor_energy.yaml` for the energy blocks (`sensor.md` §2.6 names that file;
its records are `sensor` records whose control type is an energy block, so the
energy split has the same stem in `pending/` and here). A record of one stem
may only be listed in the file of that stem. One entry per unique id:

```yaml
"00000000-0000-0000-000000000000a703":
  reason: the register is never pushed by the Miniserver (phantom entity)
  evidence: "[O] LC-I.F7-2 registry dump"
  owner: WP-B.12
  decision: docs/decisions/B.12-energy-registers.md
```

`tests/parity/test_parity.py` asserts that every declared id is a record of
that file, is absent from the running integration and appears in no pending
list. C.7's "not continued" list must equal the union of these files
(prompts README §2).
