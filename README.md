# Loxone Miniserver for Home Assistant

> **Beta.** `0.1.0-beta.1` is the first release for testing. It runs against
> a real Miniserver, but expect rough edges: make a backup of your Home
> Assistant configuration before you install it, and certainly before you
> take over an existing `loxone` (PyLoxone) setup. `LIVE-CHECKS.md` lists
> which control types have been checked on real hardware.

A custom Home Assistant integration for the Loxone Miniserver: domain
`loxone_miniserver`, local push over the Miniserver's own websocket, built
to the Platinum rules of the Integration Quality Scale as a
self-assessment (custom integrations always show as "Custom"). The protocol
lives in the separate Apache-2.0 library
[`aioloxone`](https://github.com/smarthomelabs/aioloxone).

## Install

While the repository is private, use the release zip (step 2).

1. HACS → Custom repositories → add `https://github.com/smarthomelabs/ha-loxone-miniserver`
   (category: integration) → install "Loxone Miniserver".
2. Or download `loxone_miniserver.zip` from a release, create
   `config/custom_components/loxone_miniserver/` in your Home Assistant
   config and unpack the zip's contents into it: the integration files sit
   at the root of the zip (`manifest.json` at the top), so unpacking into
   that directory is the whole install.
3. Restart Home Assistant and add the Miniserver under
   Settings → Devices & Services.

## Trademarks

Loxone and Miniserver are trademarks of Loxone Electronics GmbH. This
project is not affiliated with, endorsed by or supported by Loxone.

"Home Assistant" is a trademark of the Open Home Foundation and is used
only to describe compatibility.

## Credits

Based on the experience of [PyLoxone](https://github.com/JoDehli/PyLoxone)
by [Joachim Dehli](https://github.com/JoDehli) and contributors
(2019-2026, Apache-2.0), whose live-hardware findings this repository ports
(see `LIVE-CHECKS.md`, entries `F#<n>`). Thanks to everyone who ran those
checks on real Miniservers.

## Development

User documentation: **[docs/integration.md](docs/integration.md)**. The user
pages also build as a MkDocs Material site (`uvx --with 'mkdocs<2' --with
'mkdocs-material~=9.2' mkdocs build --strict`); hosting on GitHub Pages is a
later owner step — until it exists the site URL is not linked anywhere.
See [`docs/development.md`](docs/development.md) for setup, tests and the
CI matrix, and [`CONTRIBUTING.md`](CONTRIBUTING.md) for the ground rules.
Licensed under Apache-2.0 (see `LICENSE` and `NOTICE`).
