# Loxone Miniserver for Home Assistant

> **Work in progress — not for production.** The integration is being
> rebuilt from the ground up; today it loads and parks every config entry in
> "retry" until the real setup (WP-B.3) lands. Do not install it on your
> live system yet.

A custom Home Assistant integration for the Loxone Miniserver: domain
`loxone_miniserver`, local push over the Miniserver's own websocket, built
to the Platinum rules of the Integration Quality Scale as a
self-assessment (custom integrations always show as "Custom"). The protocol
lives in the separate Apache-2.0 library
[`aioloxone`](https://github.com/smarthomelabs/aioloxone).

## Install (once it is usable)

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
