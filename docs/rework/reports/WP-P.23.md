# WP-P.23 — Home Assistant docs page draft (integration)

Branch `wp/P.23-core-docs` from `main` `854245c`. Role: docs writer.
Scope: core plan row P.23 and section 2.3 (`~/github/wt/P.0/reports/core-plan.md`).

## What changed

| File | Change |
|---|---|
| `docs/core/loxone_miniserver.markdown` | New. The `home-assistant.io` page draft, PR 1 scope, in template order. |
| `docs/core/README.md` | New. What the folder is, that the owner opens the docs PR (OS-9), which core PR each page part belongs to. |
| `docs/integration.md` | Cleaned (audit A-m7 leftovers). No behaviour claim changed. |
| `docs/rework/reports/WP-P.23.md` | This report. |

No Python, `strings.json`, translations or protected path touched. No owner patch.

## Sources consulted

- `home-assistant/home-assistant.io`, branch `current`, read with `gh api` (read only):
  - `source/_integrations/_integration_docs_template.markdown` — section order, front matter, `configuration_basic`, `details`/`example` blocks, removal wording.
  - `source/_includes/integrations/config_flow.md` — renders `## Configuration`; `page.ha_dhcp` switches on the "auto-discovered" text.
  - `source/_includes/integrations/remove_device_service.md` and `remove_device_service_steps.md`.
  - `source/_integrations/nanoleaf.markdown` — a synced page, for the shape of a live page.
  - Note from the template: "The title and the ha_ keys, except ha_domain and ha_release, come from the integration manifest in core. A new page needs them until its integration is synced from core, the sync then removes them." So the brief's full front matter is right for a new page.
- `docs/style-guide.md` section 7 (voice, 20-word sentences, bold UI labels, banned words).
- Integration code at `854245c` and `../aioloxone` (library) for every claim below. No other web source.

## Front matter decisions

| Key | Value | Why |
|---|---|---|
| `ha_category` | `Hub`, `Switch` | Hub integration; PR 1 ships the switch platform only. |
| `ha_release` | `"2027.x"` | Placeholder (brief). |
| `ha_iot_class` | `Local Push` | `manifest.json` `iot_class: local_push`. |
| `ha_config_flow` | `true` | `manifest.json`. |
| `ha_codeowners` | `@alxzndr` | `manifest.json`; owner confirms the login (OS-6). |
| `ha_domain` | `loxone_miniserver` | `manifest.json`. |
| `ha_integration_type` | `hub` | `manifest.json`. |
| `ha_platforms` | `switch` | PR 1 only (plan section 3, row 1). |
| `ha_quality_scale` | `bronze` | Placeholder: PR 1 declares Bronze (plan 2.7). |
| `ha_dhcp` | not set | DHCP is PR 2. Setting it would also render the "auto-discovered" text of the config flow include. Recorded in `docs/core/README.md`. |

## Claim → code (core page)

| Claim | Backed by |
|---|---|
| Local web service and websocket at the address you enter | `config_flow.py:352-417` (`HttpApi.probe_api_key`, `MiniserverClient(url)`), `devices.py:99-108` (`miniserver_url`) |
| Push, no polling | `manifest.json` `local_push`; `__init__.py:154` `session.start_updates()`; switch reads only reported values `switch.py:280-283` |
| Firmware 10.2 or newer | `aioloxone/structure/firmware.py:57` `MINIMUM_SUPPORTED_FIRMWARE = (10, 2, 0)`; `config_flow.py:491-505`; `__init__.py:189-195` |
| Four generations | `devices.py:110-121` (`hub_model` from the library's generation table); `strings.json` `ssl` data_description |
| Audioserver/Intercom stand-alone and Loxone Cloud unsupported | Core plan section 4 point 2 (scope statement, not code). See Q2. |
| Prerequisites: user, case-sensitive names | `strings.json` `config.step.user.data_description.username`; error `invalid_auth` |
| Ports 80 / 443, HTTPS only Gen 2 and Compact | `const.py:83` `DEFAULT_PORT = 80`; `strings.json` `port` and `ssl` data_description |
| Six fields, labels as in `strings.json` | `strings.json` `config.step.user.data`; schema `config_flow.py:424-440` |
| **Verify the certificate** shown only with HTTPS | `config_flow.py:436-439` (`visible={"field": CONF_SSL, "value": True}`) |
| Connects and logs in before saving | `config_flow.py:352-417` |
| Serial identifies the entry, no duplicates | `config_flow.py:339-349` (`async_set_unique_id`, `_abort_if_unique_id_configured`); abort `already_configured` |
| Entry title is the Miniserver name | `config_flow.py:419-421` |
| Hub device plus one device per control, via the hub | `devices.py:124-150`, `devices.py:182-198`; `__init__.py:133-148` |
| Device name is the control name | `devices.py:194` |
| Room → area, created when missing, owner placement kept | `devices.py:409-441`; default `const.py:115` `DEFAULT_CREATE_AREAS = True` |
| Switch row: Loxone type `Switch`, on/off | `switch.py:329-341`, `switch.py:154-161`; library `controls/inputs.py:665-677` |
| Switch takes the device name | `switch.py:335` `primary=True`; `entity.py:284-288` |
| Unknown until reported | `switch.py:76-78`; library `digital_value_is_on` returns `None` for no information |
| Command never paints state | `switch.py:280-298` (`is_on` reads reported values only; turn on/off only send) |
| `locked` always; `locked_by`, `lock_reason` while locked | `entity.py:331-347` |
| Locked control refuses; error names the holder when known | `commands.py:128-147`, `commands.py:205`; exceptions `control_locked`, `control_locked_by_logic`, `control_locked_by_visualisation` |
| Read-only and timeout errors | `commands.py:150-162`; exceptions `control_read_only`, `command_timeout` |
| Keepalive 30 s, 90 s silence, back-off one second to five minutes | `aioloxone/transport/tuning.py:44,48,86-89` |
| Unavailable while disconnected, back by itself | `entity.py:321-329` (`self._runtime.connected`) |
| Loss and recovery logged once | `entry.py:244-255` (`_LOGGER.info`) |
| Setup form errors and their texts | `config_flow.py:133-138`, `config_flow.py:491-505`; `strings.json` `config.error` |
| Blocked user: retrying lengthens the block | Existing `docs/integration.md` troubleshooting (close code 4003); `strings.json` `user_blocked` |
| No YAML configuration | No `CONFIG_SCHEMA` for entries; `async_setup` registers actions only (`__init__.py:80`) |
| Removal revokes the token, best effort | `__init__.py:235-264` |
| Loxone user stays behind | Existing removal section; the integration never writes the Loxone program |

Left out on purpose: takeover, `loxone.*` compatibility, value links, options, DHCP, reauth, reconfigure, repairs, diagnostics, every other platform.

## `docs/integration.md` cleanup (A-m7)

- Removed ten section briefs (the template's placeholder sentences under Prerequisites, Configuration, Configuration options, Supported functionality, Triggers/conditions/actions, Examples, Data updates, Known limitations, Troubleshooting, Removing the integration).
- Removed the authoring note about the page template from the intro.
- Internal ids out of user text: "decision O6", "a B.14 follow-up", "spec-listed knobs", "§5"/"§6" (now "section 5/6"; link anchors unchanged).
- Escapes: two literal `—` in the alarm row are now em dashes.
- Two stray `)` removed (ventilation and image/lock/valve bullets); "can be differ" → "can differ".
- No fact removed, no behaviour claim changed. `grep` for `LC-`, `WP-`, `CG-`, `F#`, `§`, `\u` now finds nothing.

## Gate output

```
$ uv run --frozen pytest -q -p no:cacheprovider tests/docs tests/test_docs.py tests/test_build_strings.py
41 passed, 1 skipped, 5 warnings in 1.95s
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current
$ relative-link check (inline script over docs/core/README.md, docs/core/loxone_miniserver.markdown, docs/integration.md; files and #anchors)
bad 0
```

The skipped test is `test_mkdocs_build_strict` (mkdocs not installed; owner-only dependency).
```
$ uv run --frozen prek run --all-files
check yaml / json / toml / broken symlinks / large files / private key ....... Passed
fix end of files / trim trailing whitespace .................................. Passed
ruff check / ruff format / Detect hardcoded secrets / mypy --strict .......... Passed
protected files / aioloxone uv source / guard parity ......................... Passed
agent files in sync / agent files meta test / pytest (fast subset) ........... Passed
```

The repository has no markdown-specific prek hook; the whitespace and end-of-file hooks cover the new files.

Not run: the full `uv run --frozen pytest` suite (docs-only change; the docs tests and the fast subset ran).

## Questions

None blocks this package. For the orchestrator or the owner:

- **Q1 — "Switch/Pushbutton rows" in PR 1.** The plan's PR 1 row says `switch` "Switch/Pushbutton rows only". In the code, `Pushbutton` is not a switch row: it is a button (`button.py:210-222`), a scene for type 511 (`scene.py`) and a disabled event entity (`event.py:690`). The page documents the `Switch` row only.
  Options: (a) keep as is and fix the plan wording (recommended, no cost); (b) add `Pushbutton` to PR 1 as the button platform, which adds `button` to `ha_platforms` and a section, and grows PR 1.
- **Q2 — Unsupported devices.** "Audioserver and Intercom as stand-alone devices" and "Loxone Cloud services" come from plan section 4, not from code. Options: (a) keep (recommended; reviewers ask what the domain scope is); (b) drop the two bullets and keep only the firmware floor.
- **Q3 — Placeholders.** `ha_release` and `ha_quality_scale` need the real values when the core PR merges; `ha_codeowners` waits for OS-6.
