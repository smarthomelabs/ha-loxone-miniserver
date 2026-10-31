# Fixtures and snapshots

## Layout

| Path | Content | Rules |
|---|---|---|
| `tests/fixtures/recorded/<capture-id>/` | `meta.json` (firmware, Miniserver type, date, source, redaction tool version), `LoxAPP3.json` (redacted), `frames.jsonl` (direction, time offset, kind, payload) | Format shared with `aioloxone` (canonical there). Immutable: add a new capture, never edit one. Redacted before commit |
| `tests/fixtures/structure/` | Small, focused `LoxAPP3.json` variants for one control type each | May be hand-written, but every state/command name must exist in the v17 Structure File [D] or a capture [O]; hand-written semantics are labelled in a sibling `README.md` |
| `tests/fixtures/takeover/<variant>/` | `core.config_entries`, `core.entity_registry`, `core.device_registry` storage files | See the `takeover-migration` skill |
| `tests/fixtures/quality_scale/` | `tiers.json`, `mdi_icons.txt` | Vendored inputs for `tests/test_quality_scale.py` |
| `tests/snapshots/__snapshots__/*.ambr` | syrupy snapshots (directory name set by syrupy) | Changed only with `--snapshot-update` and a reviewed diff |
| `tests/snapshots/entity_names.json` | 110 entities from the predecessor fork: domain, entity_id, unique_id, name, device | Compatibility oracle for the takeover; never regenerate it from new code |

Never copy the owner's real structure file or captures into the repository. Volunteer captures enter only
after redaction (names, rooms, users, serials, MACs, IPs, URLs, codes) and with the contributor's consent
recorded in `meta.json` (`"source": "volunteer, consent on <issue>"`).

## Redaction checklist (before `git add`)

- No `token`, `key`, `salt`, `hash`, `password`, `visupass` values; no `jdev/sys/getjwt/...`,
  `authwithtoken/...`, `jdev/sps/ios/<hash>/...` with a real hash.
- NFC Code Touch: `lastcode`, `lasttag`, `events` states removed or replaced by fixed placeholders.
- `msInfo.serialNr`, `snr`, MACs, `localUrl`, `remoteUrl`, `hostname`, `projectName`, user and room
  names replaced by synthetic values (`504F94000000`, `Room 1`, `User 1`).
- Run `uv run prek run gitleaks --all-files` (or the full `prek`) before committing.

## Snapshots

```python
@pytest.mark.usefixtures("fake_miniserver")
async def test_sensors(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
    mock_config_entry: MockConfigEntry,
) -> None:
    with patch("custom_components.loxone_miniserver.PLATFORMS", [Platform.SENSOR]):
        mock_config_entry.add_to_hass(hass)
        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()
    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)
```

- `snapshot_platform` comes from `pytest_homeassistant_custom_component.common`.
- One test per platform; it pins registry entries (unique ids, translation keys, device classes, entity
  categories, disabled-by-default) and states.
- Diagnostics: `get_diagnostics_for_config_entry(hass, hass_client, entry)` compared to `snapshot`;
  add an explicit assertion that the serialised result contains none of the fixture's secret placeholders.
- Device registry: snapshot `dr.async_entries_for_config_entry(device_registry, entry.entry_id)`.
- A snapshot diff in a PR is a behaviour change: the PR text says why each changed line is intended.
  A changed `unique_id`, `unit_of_measurement`, `state_class` or `device_class` of an existing entity is a
  takeover/statistics break; stop and check the `takeover-migration` skill.

## Non-vacuity proof

`scripts/prove_nonvacuous.sh <defect.patch> <node>`:

1. Write the fix and the test.
2. Produce a patch that reintroduces the defect in production code only, e.g.
   `git diff HEAD -- custom_components/ > /tmp/fix.patch` then reverse it, or hand-write the one-line
   regression, saved as `defect.patch`.
3. Commit the fix locally (never push), or set `ALLOW_DIRTY=1`. Run the script: it refuses a patch that
   touches `tests/`, applies the patch, expects the test to fail (pytest exit 1), reverts in a trap,
   checks the files are byte-identical to before, and expects the test to pass. Exit codes: 0 proven,
   1 vacuous, 2 inconclusive (collection/usage error), 3 test fails without the defect.
4. Paste its output line into the PR: `Non-vacuous: tests/test_x.py::test_y fails with defect.patch
   applied (1 failed), passes without it.`
