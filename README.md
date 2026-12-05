<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/logo-light.svg">
    <img src="docs/assets/logo-light.svg" alt="Loxone for Home Assistant" height="72">
  </picture>
</p>

<h1 align="center">Loxone Miniserver</h1>

<p align="center">
  An independent, open-source Home Assistant integration for the Loxone Miniserver.
</p>

<p align="center">
  <a href="https://github.com/smarthomelabs/ha-loxone-miniserver/releases"><img alt="Version" src="https://img.shields.io/badge/version-0.1.0--beta.1-177A53?labelColor=1F2D3D"></a>
  <a href="https://www.home-assistant.io/"><img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.11.0%2B-5B6672?labelColor=1F2D3D"></a>
  <a href="LIVE-CHECKS.md"><img alt="Status: beta" src="https://img.shields.io/badge/status-beta-9A5B0E?labelColor=1F2D3D"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-5B6672?labelColor=1F2D3D"></a>
</p>

> This project is independent. It is not affiliated with or endorsed by Loxone or Home Assistant. Loxone and Home Assistant are trademarks of their respective owners.

Loxone and Miniserver are trademarks of Loxone Electronics GmbH, which does not support this project.
"Home Assistant" is a trademark of the Open Home Foundation, used only to describe compatibility.

The integration connects Home Assistant to one Miniserver over its websocket.
Controls from Loxone Config appear as devices and entities, and update live.
It needs Home Assistant 2026.11.0 or later and uses the library [`aioloxone`](https://github.com/smarthomelabs/aioloxone) for the protocol.

> [!NOTE]
> `0.1.0-beta.1` is a beta release, so expect rough edges.
> Back up Home Assistant before you install it, and certainly before you take over a PyLoxone setup.
> [`LIVE-CHECKS.md`](LIVE-CHECKS.md) lists which control types were checked on real hardware.

## Install

While the repository is private, install from the release zip.

1. Download `loxone_miniserver.zip` from a [release](https://github.com/smarthomelabs/ha-loxone-miniserver/releases).
2. Create the folder `config/custom_components/loxone_miniserver/` in your Home Assistant configuration.
3. Unpack the zip into that folder. `manifest.json` sits at the top of the zip, so the files go straight in.
4. Restart Home Assistant.
5. Go to **Settings** > **Devices & services**.
6. Select **Add integration**.
7. Search for **Loxone Miniserver** and follow the dialog.

When the repository is public, you can install through HACS instead.
Add `https://github.com/smarthomelabs/ha-loxone-miniserver` as a custom repository with the category integration.

## Coming from PyLoxone?

The takeover moves an existing `loxone` (PyLoxone) setup to the integration and keeps your entity ids and history.
The old entry is disabled, not removed, so you can roll back until you finish the takeover.
The [migration guide](docs/migration.md) has every step and lists the records that cannot move.

## Credits

Based on the experience of [PyLoxone](https://github.com/JoDehli/PyLoxone)
by [Joachim Dehli](https://github.com/JoDehli) and contributors
(2019-2026, Apache-2.0), whose live-hardware findings this repository ports
(see `LIVE-CHECKS.md`, entries `F#<n>`). Thanks to everyone who ran those
checks on real Miniservers.

## Development

The user documentation is [docs/integration.md](docs/integration.md).
Setup, tests and the CI matrix are in [docs/development.md](docs/development.md), the ground rules in [CONTRIBUTING.md](CONTRIBUTING.md).
The integration is licensed under Apache-2.0 ([LICENSE](LICENSE), [NOTICE](NOTICE)).
