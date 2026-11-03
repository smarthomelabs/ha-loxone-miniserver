# Loxone Miniserver

User documentation for the Home Assistant custom integration **Loxone Miniserver** (domain `loxone_miniserver`), written in the section order of the Home Assistant [integration page template](https://github.com/home-assistant/home-assistant.io/blob/current/source/_integrations/_integration_docs_template.markdown). This is a skeleton: each section states what will be documented there. The integration is a work in progress, not for production. WP-C.9 completes the whole document.

This integration connects Home Assistant to a [Loxone](https://www.loxone.com) Miniserver, exposing its controls (lights, shades, climate, audio, alarms and more) as native Home Assistant entities over the Miniserver's WebSocket API.

**Use cases:** controlling a Loxone installation from Home Assistant automations and dashboards, and bridging it to ecosystems Loxone does not speak natively. Concrete scenarios (moods as scenes, presence-based alarm arming, energy dashboards) will be listed here.

TODO (WP-C.9): use cases with concrete scenarios.

## Supported devices

Miniserver generations and the firmware versions tested against this integration will be listed here, with a compatibility matrix.

TODO (WP-C.9): supported Miniserver generations and tested firmware matrix.

## Unsupported devices

Known-unsupported devices and controls will be listed here; the per-control unsupported list lands with the compatibility work.

TODO (WP-B.26): unsupported-controls page content.

## Prerequisites

Numbered steps to prepare the installation before adding the integration: creating a dedicated Loxone user with the right access, and network access from Home Assistant to the Miniserver.

TODO (WP-B.4): numbered prerequisites (Loxone user creation, required rights, network access).

## Configuration

Step-by-step of the config flow (Add Integration → search "Loxone Miniserver") and each field it asks for (host, port, user, password), with what each field means and how DHCP discovery and takeover of the legacy `loxone` integration appear in the flow.

TODO (WP-B.4): config flow steps and field descriptions.

## Configuration options

The options flow (gear icon) and every option it exposes, with defaults and when to change them.

TODO (WP-B.4): configuration options reference.

## Supported functionality

What each Home Assistant platform exposes, per platform, with the Loxone control types behind it.

| Platform | Supported |
|---|---|
| light | TODO (WP-B.6) |
| scene | TODO (WP-B.7) |
| cover | TODO (WP-B.8) |
| climate | TODO (WP-B.9) |
| fan | TODO (WP-B.10) |
| sensor | TODO (WP-B.11; energy model WP-B.12) |
| binary_sensor | TODO (WP-B.13) |
| switch | TODO (WP-B.14) |
| button | TODO (WP-B.15) |
| event | TODO (WP-B.16) |
| select | TODO (WP-B.17) |
| number | TODO (WP-B.18) |
| text | TODO (WP-B.19) |
| alarm_control_panel | TODO (WP-B.20) |
| media_player | TODO (WP-B.21) |
| camera | TODO (WP-B.22) |
| image | TODO (WP-B.22) |
| weather | TODO (WP-B.23) |
| lock | TODO (WP-B.24) |
| valve | TODO (WP-B.24) |

## Triggers, conditions and actions

The automation triggers, conditions and service actions the integration provides, with their fields and examples of each.

TODO (WP-B.28): triggers/conditions/actions reference.

## Examples

UI-first automation examples (with YAML in collapsible blocks) showing typical flows such as reacting to Loxone events and invoking its actions.

TODO (WP-C.9): UI-first automation examples.

## Data updates

How state reaches Home Assistant: the Miniserver pushes changes over the WebSocket connection (no polling), and how connection loss and recovery are represented.

TODO (WP-B.3): data-update section (push via websocket, connection state).

## Known limitations

Current limitations of the integration and anything a user should not expect from it yet.

TODO (WP-C.9): known limitations.

## Troubleshooting

Common problems in symptom → description → resolution form.

| Symptom | Description | Resolution |
|---|---|---|
| TODO (WP-C.9) | | |

## Removing the integration

How to remove the integration and clean up devices, and what happens to a taken-over legacy `loxone` entry.

TODO (WP-C.2/C.4): removal steps and takeover/migration note (legacy `loxone` users are taken over; see the migration guide).
