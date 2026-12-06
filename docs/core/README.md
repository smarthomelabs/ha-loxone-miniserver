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
| Front matter: `title`, `description`, `ha_category` (`Hub`, `Switch`), `ha_iot_class`, `ha_config_flow`, `ha_codeowners`, `ha_domain`, `ha_integration_type`, `ha_platforms: [switch]` | 1 | Each platform PR adds its `ha_category` and `ha_platforms` entries. |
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
