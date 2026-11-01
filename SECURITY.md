# Security Policy

## Reporting a vulnerability

Please report security issues **privately** through GitHub's "Report a
vulnerability" form on
[smarthomelabs/ha-loxone-miniserver](https://github.com/smarthomelabs/ha-loxone-miniserver)
(private vulnerability reporting), not in a public issue. Expect an answer
within a week; pre-1.0 the latest commit is the only supported version.

## What this integration touches

- The Miniserver's HTTP and websocket API on your LAN, using a dedicated
  Loxone user account you create for it. Credentials live only in Home
  Assistant's config-entry storage, never in logs, the event bus or
  diagnostics (redaction rules in `AGENTS.md` and the skills).
- Access-control entities (NFC Code Touch and the like) never carry typed
  codes or tag ids onto the event bus (`lastcode`/`lasttag` are stripped).

## Affected components

Protocol and crypto bugs are filed against
[`smarthomelabs/aioloxone`](https://github.com/smarthomelabs/aioloxone), which this
integration pins at an exact version; fixes ship as a version bump here.
