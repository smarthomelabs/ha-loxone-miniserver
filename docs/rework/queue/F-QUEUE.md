# Review findings 2026-11-02: work packages WP-F.1 … WP-F.10 (ha-loxone-miniserver)

Four independent Opus reviews of both repositories on 2026-11-02 (integration at `504ca59`) produced these
packages. Findings with evidence: `docs/rework/reports/REVIEW-2026-11-02-int-code.md` (I-1…I-18) and
`REVIEW-2026-11-02-int-spec.md` (E-1…E-97). Package prompts: `docs/rework/prompts/WP-F.<n>-*.md`.

**No B/C package runs until every package marked "before B.3" is merged.** B.3 additionally waits for the
library: aioloxone WP-F.12 and the R.3 lanes, then A.6/A.7.

| Wave | WP | Title | Kind | Depends on | Before B.3? |
|---|---|---|---|---|---|
| 1 | F.1 | hassfest-clean skeleton: manifest order, strings shape, CONFIG_SCHEMA (I-2) | code + tests | – | **yes** |
| 1 | F.2 | CI that runs, a release zip HACS can install, gates that exist (I-1, I-7–I-10) | owner patches + script | – | **yes** (owner applies) |
| 1 | F.4 | Quality-scale suite: no false failures, no silent gaps (I-6, I-11–I-13) | tests | – | **yes** |
| 1 | F.5 | Docs, AGENTS.md and guard drift (I-14, I-15, I-17, I-18) | docs + patches | – | no (AGENTS.md patch recommended) |
| 1 | F.6 | Queue, RUN cards and README: clean-room hygiene and wave fixes (E-1…E-13) | process docs | – | **yes** |
| 1 | F.7 | Spec team: foundation, identity, storage layout, services and events (E-14…E-40) | spec team | – (names from aioloxone F.12 or main) | **yes** |
| 1 | F.8 | Spec team: light, scene, switch, button, select, number, text, cover, climate, fan, valve, lock | spec team | – (ids with F.7) | before B.6–B.10, B.14–B.19, B.24 |
| 1 | F.9 | Spec team: sensor, binary_sensor, event, alarm, media_player, camera, image, weather | spec team | – (ids with F.7) | before B.11–B.13, B.16, B.20–B.23 |
| 2 | F.3 | HA 2026.11 test toolchain, honest CI matrix, B.3 readiness (I-3–I-5, I-16) | owner patches + docs | F.2's ci.yaml patch; lock switch waits for a pytest-homeassistant-custom-component release that supports 2026.11.0 | **yes** |
| 2 | F.10 | Align the B/C prompts with the corrected specs (E-…) | prompt work | F.6–F.9 merged; aioloxone WP-F.12 merged | **superseded** by WP-G.13 and WP-G.14 (see G-QUEUE.md) |

Guard scripts stay byte-identical with the library: F.5's guard patch is regenerated from aioloxone WP-F.2's
result (take that file, do not hand-merge).

## Superseded by the 2026-11-03 review (G round)

The second 2026-11 review (`G-QUEUE.md`, findings K-1…K-58) reopened this queue's assumptions. **WP-F.10 is
superseded by WP-G.13 and WP-G.14** — the specs left their unfinished edits to F.10, which may not edit
specs. The follow-up packages, in full: G.1, G.3 and G.10–G.14 (wave 1: G.1, G.3, G.10, G.11, G.12; wave 2:
G.13, G.14; wave 3: G.2, G.4). Rows, waves and gates: `G-QUEUE.md`; package prompts:
`docs/rework/prompts/WP-G.*.md`. The wave gates in `QUEUE.md` and `docs/rework/prompts/README.md` now name
the G-packages, not F.10. Nothing else in the F table changes: F.1–F.9 stayed valid and are merged.

## Owner steps

1. Apply the patches F.2, F.3 and F.5 produce under `docs/provenance/owner-patches/` (CI checkout and library
   credential, gitleaks over history, HACS check, release zip, `uv.lock` switch to 2026.11, AGENTS.md, guards).
2. Make both repositories public (HACS validation and branch protection need it) and add repository topics,
   or give CI a read-only deploy key for the private library.
3. Decide (defaults in the packages): device identifier namespace (default `loxone_miniserver`, rewritten in
   place at takeover — E-14); hub MAC connection; D11 legacy events default; `PARALLEL_UPDATES` (default 0 for
   read-only platforms, 1 for command platforms); statistics-visible improvements (storage sensor, daily
   totals); slat jitter; the `auth_failed` repair key.

## Run prompt (paste into a fresh agent; replace `<ID>`, e.g. `F.1`)

```
You are running work package WP-<ID> of the Loxone Miniserver rework in ~/github/ha-loxone-miniserver. Read
AGENTS.md, then docs/rework/queue/F-QUEUE.md (your wave, dependencies and kind), then the package prompt
docs/rework/prompts/WP-<ID>-*.md, and do exactly what it says; its out-of-scope list is binding. If its
"Depends on" items are not merged, report BLOCKED and stop. Work in your own worktree
(~/github/wt/ha-loxone-miniserver-<ID> on the package's branch off main), never in the shared checkout.
Spec-team packages write only under docs/spec/ (+ LIVE-CHECKS.md entries and the report), no code. Changes
to protected files are delivered only as patches under docs/provenance/owner-patches/. Tests use the real
hass fixture and real service calls, each new test proven non-vacuous. Never contact a real Miniserver or
Home Assistant, never use mcp__loxone__* tools, no secrets. Commits carry no AI attribution trailers and no
Signed-off-by from you; never push, tag or open PRs; never work around a guard. Run the package's
verification, write docs/rework/reports/WP-<ID>.md (commit it and print it), and leave the branch for review
with docs/rework/queue/REVIEW-template.md.
```
