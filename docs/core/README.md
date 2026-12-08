# Home Assistant core documentation draft

This folder holds the draft of the `home-assistant.io` page for a future Loxone Miniserver integration in Home Assistant core.
It is not the documentation of the custom integration: that is [`docs/integration.md`](../integration.md).

- [`loxone_miniserver.markdown`](loxone_miniserver.markdown) becomes `source/_integrations/loxone_miniserver.markdown` in the `home-assistant.io` repository.
- The owner opens the docs pull request against the `next` branch, together with the core pull request it documents (owner step OS-9).
  The core pull request links to it.
- The page uses Home Assistant's Liquid includes (`{% include integrations/config_flow.md %}`, `{% configuration_basic %}`, `{% details %}`).
  They render on `home-assistant.io` only, not on GitHub.

## What belongs to which core pull request

The page describes only what the core pull request that ships with it contains.
Each later pull request appends its own sections and front matter, and its docs pull request carries the change.
The numbers are the rows of section 3 of the core plan.

| Page part | Core PR | Notes |
|---|---|---|
| Front matter: `title`, `description`, `ha_categories` (the manifest's `categories`), `ha_iot_class`, `ha_config_flow`, `ha_codeowners`, `ha_domain`, `ha_integration_type`, `ha_platforms: [switch]` | 1 | Each platform PR adds its `ha_platforms` entry. |
| `ha_release`, `ha_quality_scale` | 1 | Placeholders: the merge release and the tier in the merged manifest. Silver, Gold and Platinum follow the plan's tier steps. |
| `ha_dhcp: true` | 2 | Not set in PR 1: it also switches on the "auto-discovered" text of the config flow include. |
| Introduction, supported and unsupported devices, prerequisites | 1 | |
| Configuration: config flow include and the parameter block (user step) | 1 | |
| Configuration: DHCP discovery | 2 | |
| Configuration: reauthentication and reconfigure | 3 | |
| Configuration options | 20 | The section is added with the options flow. |
| Supported functionality: devices, areas, lock attributes, **Switch** | 1 | The area paragraph moves to PR 24 if the reviewer cuts area assignment from PR 1. |
| Supported functionality: one subsection per platform | 4 to 19, 22, 23 | Including the remaining switch rows in PR 9. |
| Actions (`source/_actions/` files and the actions include) | 8, 27 | Drafted by a separate package. |
| Examples | 1 | Each platform PR may add one. |
| Data updates | 1 | |
| Known limitations | 1 | The first bullet shrinks with each platform PR. |
| Troubleshooting: setup errors, command errors | 1 | |
| Troubleshooting: repair issues, diagnostics | 21, 25, 26 | |
| Removing the integration | 1 | |

## Export tooling (WP-P.21)

| Script | What it does |
|---|---|
| `scripts/export_core.py --pr <n> [--dest <core>] [--with-closure]` | Writes the files of rows `1..n` of [`export-map.yaml`](export-map.yaml) into `<core>/homeassistant/components/loxone_miniserver/` and the row tests into `<core>/tests/components/loxone_miniserver/`, replacing both directories. Generates the core `manifest.json`, the reduced `strings.json` and `icons.json` and that PR's `quality_scale.yaml`. Fails on custom-only imports (in exported tests too), on any translation key the exported code uses that is missing or cannot be resolved (computed keys are declared under `computed_translation_keys`), on a false `done` claim, and on imports of a later row unless `--with-closure` (a diagnostic). A `done` claim whose named code or tests are not exported is written `todo` with a warning, and the listing says `submission: NOT READY` while the tier has unmet rules. With `strict-typing` done it adds the domain to core's `.strict-typing`. Without `--dest` it only lists. |
| `scripts/sync_from_core.py --core <core> [--apply \| --init-base]` | For rows marked `merged: true`, core is the source: shows the diff (dry run), pulls core's version with `--apply` when only core changed, and refuses a local edit of a merged file. Base hashes live in `core-sync.json` (written by `--init-base` when a PR merges). `--init-base` never moves a recorded base over a local edit: it refuses and prints what a later `--apply` would discard; `--init-base --force-base` re-bases on purpose. A merged file the exporter rewrites (a cut, a `# feature:` marker, or the ruff pass that formats every Python file to core's style) is never written: it is compared against `export_core.build_export` of the highest merged row and its diff is for the source, by hand. While that export fails, no Python file is pulled at all. |
| `scripts/core_test.sh [--core <core>] {venv,hassfest,import,pylint,pytest,all}` | Builds `<core>/.venv-loxone` (offline unless `--online`) and runs core's checks on the exported tree. `--help` lists the venv recipe and exit codes (2 usage or setup, 3 only for a package missing offline). `--any-ha` allows a core tag other than this repository's pinned Home Assistant; it must still be a released tag, because the venv installs `pytest-homeassistant` at the checkout's version. |

A new core PR package (P.26 to P.52) adds its test files to its row's `tests`, its `quality_scale` claims (each `done` claim names its `files` and `tests`), and `merged: true` to the previous row once that PR is merged.
