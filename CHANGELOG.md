# Changelog

All notable changes to **Loxone Miniserver for Home Assistant** are documented
here. The format follows [Keep a Changelog](https://keepachangelog.com/); the
versioning follows SemVer with the git tag equal to the manifest `version`
(decision D9, `docs/decisions/B.1-versioning.md`). Entries may cite finding
ids (`F#<n>`), live-check ids (`LC-<WP>-<n>`) and short commit hashes.

## Unreleased

### Added

- The Integration Quality Scale self-check: `quality_scale.yaml` now states
  the Platinum ambition rule by rule, `tests/test_quality_scale.py` re-runs
  the quality checks Home Assistant's own tooling skips for custom
  integrations (hassfest does not read a custom `quality_scale.yaml`), and
  `scripts/check_coverage.py` gates coverage per module. Each check enforces
  itself the moment its rule is flipped to `done`; two rules are `done` from
  day one (`brands`, `integration-owner`) and `docs/quality-scale.md` names
  the work package that flips every other.
- Repository created. This is the first skeleton of the rebuilt Loxone
  Miniserver integration: the domain `loxone_miniserver` loads in Home
  Assistant, and every config entry parks in "retry" with a translated
  message instead of half-working — the connection and entities arrive with
  WP-B.3 and later, so install nothing yet. The protocol library `aioloxone`
  (0.0.1, pinned) is a separate repository. The live-hardware questions the
  old PyLoxone integration collected are ported to `LIVE-CHECKS.md` as
  `F#<n>` entries; one new open question (`LC-B.1-1`, the Gen 1 DHCP OUI)
  waits on a read-only look at your router.
