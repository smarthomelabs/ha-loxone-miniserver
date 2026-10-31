# B.1 — Versioning (D9 unanswered: default applied)

Status: **default applied**, D9 still open for the owner.

Decision D9 is unanswered, so WP-B.1 uses the recommended default:
**SemVer, git tag equals the manifest `version`, starting at 0.1.0.**

Applied here:

- `custom_components/loxone_miniserver/manifest.json` `"version": "0.1.0"`
  — the shipped version; `pyproject.toml` carries the same number as
  informational metadata only (this repository is not a Python package).
- `0.x` while the integration is pre-release (it parks every entry in
  "retry"); `1.0.0` is released by WP-C.10 after the takeover suite is
  green. Before 1.0, breaking user-visible changes (unique ids, entity
  domains) may land in `0.x` minors — the takeover contract (unique ids
  verbatim) is what freezes later.
- `.github/workflows/release.yml` fires on a *published* GitHub release,
  refuses to zip when `v<tag>` != manifest `version`, and attaches
  `loxone_miniserver.zip` (hacs.json `zip_release`). Agents never create
  releases or tags; the owner publishes.
- The CI `manifest` job additionally checks the exact `aioloxone==x.y.z`
  pin on every push, so "version X of the integration uses aioloxone Y" is
  always answerable (dependency-transparency).
