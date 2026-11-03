# Second review 2026-11-03: work packages WP-G.1 … G.4, G.10 … G.14 (ha-loxone-miniserver)

Two independent Opus reviews of integration `main` at `e9f551c` (library at `2ad4fd0`), after the WP-F round:
- **code, tests, CI and patches** — patches applied in a throwaway worktree, tests on 2026.10.4 and 2026.11.0b0
  (findings J-1…J-15, `docs/rework/reports/REVIEW-2026-11-03-int-code.md`);
- **specs and prompts** — every E-finding re-verified against the library as it now stands
  (findings K-1…K-58, `REVIEW-2026-11-03-int-spec.md`).

Package prompts: `docs/rework/prompts/WP-G.<n>-*.md`. **WP-F.10 is superseded by WP-G.13 and WP-G.14**: the
specs left their unfinished edits to F.10, which may not edit specs, and several F.10 items are now wrong.

**No B/C package runs until every "before B.3" package is merged.** B.3 additionally waits for library R.3
lanes and A.6/A.7, and for a pytest-homeassistant-custom-component release that supports HA 2026.11 (none
on PyPI on 2026-11-03; newest 0.13.375 pins 2026.10.4, HA is at 2026.11.0b4).

| Wave | WP | Title | Kind | Depends on | Before B.3? |
|---|---|---|---|---|---|
| 1 | G.1 | Fake Miniserver under the real `hass` fixture; unloading check accepts B.3's thin `__init__.py` (J-1, J-2, J-6) | tests | – | **yes** |
| 1 | G.3 | CI beta row that installs a beta; history scan with a floor (J-7, J-12, J-14) | owner patches + script | – | no |
| 1 | G.10 | Spec team: foundation and takeover closure | spec team | – | **yes** |
| 1 | G.11 | Spec team: platform specs re-aligned with the library | spec team | – | before B.6–B.24 |
| 1 | G.12 | Queue, README, skills, owner patches | process docs | – | **yes** |
| 2 | G.13 | Align prompts B.3–B.16 (replaces F.10, part 1) | prompt work | G.10, G.11, G.12 | **yes** |
| 2 | G.14 | Align prompts B.17–B.30 and C.1–C.10 (replaces F.10, part 2) | prompt work | G.10, G.11, G.12 | before wave 8 and every C run |
| 3 | G.2 | Verification commands that run (`uv sync --frozen`), a library pin that cannot be stale (J-3, J-4) | prompts + script + owner patch | G.13, G.14 (same files) | **yes** |
| 3 | G.4 | Push/tag rule over git global options (library patch `19`), re-vendored skills, gitleaks schema (J-8, J-10, J-15) | owner patches + tests | **library WP-G.5** (owns guard sync, CODEOWNERS, gates comment, `07i`/`08i`) | **yes** |

Guards stay byte-identical with the library; the library's WP-G.2/G.3/G.5 define them. Do not hand-merge.

## Owner steps

1. Hold all owner patches here until library WP-G.5 and this repository's G.4 have produced the reconciled
   set (today `08` and `F.2-codeowners` collide, `07` is rejected, and I-15 is still open after `05`–`08`).
2. CI needs `AIOLOXONE_READ_TOKEN` as an Actions secret (0 secrets today), or both repositories public.
3. Repair the local library links (J-4): `~/github/wt/aioloxone` points at the shared checkout on a WIP branch;
   `~/github/wt/aioloxone-main` is 196 commits behind. G.2 replaces them with a per-package layout.
4. Refresh the 2026.11 floor venv (`venv-ha202611b`) to the newest beta (J-14).
5. Decisions (defaults stand unless changed): those listed in `F-QUEUE.md` plus the K-findings' owner items.

## Run prompt (paste into a fresh agent; replace `<ID>`, e.g. `G.1`)

```
You are running work package WP-<ID> of the Loxone Miniserver rework in ~/github/ha-loxone-miniserver. Read
AGENTS.md, then docs/rework/queue/G-QUEUE.md (your wave, dependencies and kind), then the package prompt
docs/rework/prompts/WP-<ID>-*.md, and do exactly what it says; its out-of-scope list is binding. If its
"Depends on" items are not merged (in this repository, or in aioloxone where named), report BLOCKED and
stop. Use the package's own worktree recipe; never work in the shared checkout and never rewrite
pyproject.toml or uv.lock. Spec-team packages write only under docs/spec/ (+ LIVE-CHECKS.md entries and the
report), no code. Protected files only as patches under docs/provenance/owner-patches/; never apply them.
Scrub GIT_* from the environment before creating scratch git repositories. Tests use the real hass fixture
and real service calls, each new test proven non-vacuous. Never contact a real Miniserver or Home
Assistant, never use mcp__loxone__* tools, no secrets. Commits carry no AI attribution trailers and no
Signed-off-by from you; never push, tag or open PRs; never work around a guard. Run the package's
verification, write docs/rework/reports/WP-<ID>.md (commit it and print it), and leave the branch for review
with docs/rework/queue/REVIEW-template.md.
```
