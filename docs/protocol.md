# Protocol and library

Everything about the wire lives in the Python library
**[`aioloxone`](https://github.com/smarthomelabs/aioloxone)**: HTTP and
websocket transport, authentication and token lifecycle, the binary framing,
the typed structure model and the control classes. This repository — the
integration — is a thin consumer: config entry setup, the declarative
control-type table, the entities, flows, services, repairs, diagnostics and
the takeover. If the library lacks something, the fix is made there and the
pin in `manifest.json` is bumped; the integration never re-implements a wire
detail or works around a library bug.

## Where the promises are written

| Document | What it owns |
|---|---|
| the library's `docs/contract.md` | the consumer-facing contract: session lifecycle, events, errors, ordering guarantees — what the integration may rely on |
| the library's `docs/spec/` | the protocol specification behind the contract |
| this repository's `docs/spec/entities/` | what the integration builds on top: identity, naming, entities, storage, services and events |
| this repository's `LIVE-CHECKS.md` | every hardware behaviour claim this project makes, with its evidence |

## What the protocol looks like, in one paragraph

The Miniserver serves plain HTTP and a websocket on its web port (HTTPS on
the Miniserver Gen 2 and Compact). A client authenticates with a visualisation
user and receives a **session token** valid for a fixed period; the
integration logs in with its own token and never copies or shares one.
Commands are short command paths (`.../Cmd/arg`), and the reply is an LL
envelope whose `Code` algebra says whether the command was accepted —
a receipt only: `Code 200` proves nothing about the result. State is **push**:
after one `enablebinstatusupdate` the Miniserver pushes every state change on
the same connection, plus whole
binary tables (weather, daytimers), and the library dispatches the updates per
state uuid; a
small keepalive every 30 seconds keeps the connection alive. The Miniserver serves at most 31
visualisation clients; when no event slot is free the connection closes and
the integration keeps retrying and says so. Controls the project marks
*secured* take their commands over an encrypted path with the visualisation
password. The project itself is read as a **structure file** (JSON), with the
control tree, the rooms and the state uuids; the integration re-reads it only
when the Miniserver reports a new version. Loxone's own documents —
*Communicating with the Miniserver* and the *Structure File* description —
are the protocol references; firmware below 10.2 is refused at setup.

## Evidence tags

Every protocol or hardware statement in this repository's specs, code, tests
and docs carries a tag: **[D]** documented in Loxone's documents, **[O]**
observed on real hardware (a `LIVE-CHECKS.md` entry), **[R]**
reverse-engineered from the configuration software, **[X]** seen in another
implementation, **[I]** inferred. An [I] statement may not drive code until
its live check has recorded a result — that rule is why this integration's
behaviour is trustworthy on the devices it claims to support.

## Trademark

Loxone and Miniserver are trademarks of Loxone Electronics GmbH. This project
is not affiliated with, endorsed by or supported by Loxone.
