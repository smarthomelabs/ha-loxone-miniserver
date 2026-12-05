# Loxone Miniserver for Home Assistant

**Loxone Miniserver for Home Assistant** connects a Loxone Miniserver to
Home Assistant over the Miniserver's own websocket API: no cloud, no polling,
no virtual-input plumbing. Every supported Loxone control becomes a native
Home Assistant entity that updates the moment the Miniserver pushes a change,
grouped by the Miniserver's own rooms and devices.

The integration grew out of PyLoxone, the community integration by Joachim
Dehli and contributors, and is rebuilt around a standalone async library,
[`aioloxone`](protocol.md). Its tests run on real Home Assistant, and its
hardware behaviour claims rest on recorded live checks (see the
[compatibility matrix](compatibility.md)). It takes over an existing PyLoxone
installation —
entity ids, history and dashboards included. See the
[migration guide](migration.md).

## What it does

- **Local push.** State arrives over one websocket connection; nothing is
  polled and no entity shows a state the Miniserver has not reported.
- **Native entities.** Lights, covers, climate, ventilation, sensors, events,
  scenes and more, one device per control, rooms as areas. The full list per
  control type is [generated from the code](supported-controls.md).
- **A migration, not a reinstall.** The [takeover](migration.md) moves your
  existing entities and devices; entity ids, history, statistics and your
  dashboard stay where they are.
- **Commands that fail loudly.** Every command waits for the Miniserver's
  reply; a refused command is an error you can branch on, not a silent drop.
- **Compared with the alternatives:** Matter (built into Loxone) exposes a
  small subset of controls; REST and virtual inputs are one-way and manual.
  This integration is bidirectional, push-based, and reads the full structure
  file — see [Supported controls](supported-controls.md) for which control
  types are modelled and which are not.

## Start here

| I want to … | Go to |
|---|---|
| install and configure the integration | [Using the integration](integration.md) |
| move from the old `loxone` integration | [Migration guide](migration.md) |
| check my Miniserver generation and firmware | [Compatibility matrix](compatibility.md) |
| know whether my Loxone blocks are supported | [Supported controls](supported-controls.md) |
| understand the protocol or the library | [Protocol and library](protocol.md) |
| help develop this integration | [Contributing](contributing.md) |
| follow the docs look and voice rules | [Style guide](style-guide.md) |

## Trademark

Loxone and Miniserver are trademarks of Loxone Electronics GmbH. This project
is not affiliated with, endorsed by or supported by Loxone.

"Home Assistant" is a trademark of the Open Home Foundation; it is named here
only to describe compatibility.
