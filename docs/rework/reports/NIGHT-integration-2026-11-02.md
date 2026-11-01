# Night log — integration queue (ha-loxone-miniserver), 2026-11-02

Plan change: the project is in a clean-room rewrite (`WP-R-clean-room-rewrite.md`,
owner-held, library repo). This orchestrator runs **R.5 only** (this repo), in
two runs: R.5a entity behaviour spec (spec team), R.5b prompt/repo amendments
(after R.5a merges). **B.3 and every later B/C package are halted** until R.5
is merged and the owner has installed the clean-room deny profile; the A.7
poller was stopped (SIGTERM, confirmed) and nothing dispatches B/C work.
Nothing is pushed — the owner pushes; the 2026-11-01 full-path push was an
orchestrator mistake recorded in WP-R §7.2 and is not repeated.

| Time | Package | Result | Artifact | Wave |
|---|---|---|---|---|
| 14:40 | — | session start; main `c9df26a` (B.1 `077ee9b`, B.2 `68e6d4a`); library main `6e41f54` (R.1 not merged: no `docs/spec/`/`docs/provenance/`); A.7 poller killed; B/C queue frozen | this file | R.5 |
| 14:42 | R.5a | run dispatched: fresh runner, worktree `~/github/wt/ha-loxone-miniserver-R.5a`, branch `wp/R.5a-entity-spec`; spec-team scope (may read fork `d266d8e`), writes `docs/spec/entities/*.md` only + live-check entries | — | R.5 |

Frozen: B.3…B.30, C.1…C.9 (blocked on R.5 merge + owner deny profile; B.3
additionally on library A.7). Carried follow-ups unchanged (B.30: short MDI
names in `tests/quality_scale/rulefile.py`; `docs/integration.md` platform WP
numbering off by one).
