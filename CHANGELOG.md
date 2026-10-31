# Changelog

All notable changes to **Loxone Miniserver for Home Assistant** are documented
here. The format follows [Keep a Changelog](https://keepachangelog.com/); the
versioning follows SemVer with the git tag equal to the manifest `version`
(decision D9, `docs/decisions/B.1-versioning.md`). Entries may cite finding
ids (`F#<n>`), live-check ids (`LC-<WP>-<n>`) and short commit hashes.

## Unreleased

### Added

- Repository created. This is the first skeleton of the rebuilt Loxone
  Miniserver integration: the domain `loxone_miniserver` loads in Home
  Assistant, and every config entry parks in "retry" with a translated
  message instead of half-working — the connection and entities arrive with
  WP-B.3 and later, so install nothing yet. The protocol library `aioloxone`
  (0.0.1, pinned) is a separate repository. The live-hardware questions the
  old PyLoxone integration collected are ported to `LIVE-CHECKS.md` as
  `F#<n>` entries; one new open question (`LC-B.1-1`, the Gen 1 DHCP OUI)
  waits on a read-only look at your router.
