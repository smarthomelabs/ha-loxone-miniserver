# Night log — integration queue (ha-loxone-miniserver), 2026-11-01

Continuation of `NIGHT-integration-2026-10-31.md` (B.1 `077ee9b`, B.2 `68e6d4a`).
Orchestrator runs the integration queue to exhaustion: every package merged,
parked on an owner item, or blocked on the library. Library (A.*) is driven by
a second orchestrator; this repository only reads it. Remote `origin` =
`smarthomelabs/ha-loxone-miniserver` (private); `main` is pushed after every
merge; CI's clone of `smarthomelabs/aioloxone` fails until both repos are
public — local verification is authoritative.

| Time | Package | Result | Artifact | Wave |
|---|---|---|---|---|
| 10:28 | — | session start; main `67664b0` (B.1+B.2 merged, uv.lock re-locked `e396e25`, D3=smarthomelabs, D7=4, D19=yes; D2/D9/D10 defaults). Library main: A.1, A.2, A.3 (`6cd5679`), A.8 (`695cb56`) merged; A.4, A.9–A.11 in flight; A.5→A.6→A.7 to follow | — | 6 |
| 10:30 | B.3 | NOT runnable yet: needs A.7 (not merged). Nothing else runnable either (every other B/C package chains behind B.3, except C.1 which additionally needs A.5). Background poller watching library main for the A.7 merge; will re-lock `uv.lock` and dispatch RUN-B.2-style agent when it lands | — | 6 |

Carried-forward known follow-ups (for B.30 flips): `tests/quality_scale/rulefile.py:91`
drops 77 short MDI names (REVIEW-B.2); `docs/integration.md` platform WP numbers
off by one (REVIEW-B.1). Owner-side CI note: both GitHub repos private until the
owner flips them.
