# Run WP-C.8: Legacy bridge release 1.2.0

Repo `the legacy loxone integration (checkout path from the owner)` · wave 12 ·
depends on C.2 · size M · owner marks: ships with 1.0, MANUAL

Paste everything below the line into a fresh coding agent.

---

You are implementing one work package of a planned rewrite: the Home Assistant
integration **Loxone Miniserver** (`~/github/ha-loxone-miniserver`) and its
protocol library **aioloxone** (`~/github/aioloxone`). Both have a private
`origin` on the `smarthomelabs` GitHub organisation, and that remote is the
owner's, not yours: you work on a branch in your own worktree, you never push,
and you never open, comment on or close an issue or pull request (AGENTS.md rule
10). Nothing is pushed, tagged or published without the owner's explicit
instruction. You never contact the owner's live Miniserver or Home Assistant, and
never use any `mcp__loxone__*` tool.

This package changes the **legacy integration**, not the new integration: it is
the plan's one exception, because a bridge can only live where the users already
are. Work in the checkout the owner supplies, off that project's default branch.
The exception is about where you edit, never about where requirements come from —
the package's own section "The one exception, stated plainly" governs, and
nothing in the legacy integration is a specification source for
`loxone_miniserver`. The guard hooks refuse edits outside the integration
checkout, so this package runs only once the owner has opened that checkout to
you; otherwise your whole report is `BLOCKED: legacy checkout not open`.

**Your package:** WP-C.8, Legacy bridge release 1.2.0.
**Repository:** the legacy integration checkout the owner supplies (`L=<path>`).
**Prerequisites:** C.2 must already be merged on `main`. Before starting, confirm their deliverables exist on `main` (each package lists them under Deliverables). If any is missing, do not start: write `BLOCKED: <missing>` as your whole report.

**Work in your own worktree, never in the shared checkout** (other agents may be
working there on other branches):

```bash
L=<the path the owner supplies>
git -C "$L" fetch --all --prune
git -C "$L" worktree add "$HOME/github/wt/legacy-bridge-1.2.0" -b wp/C.8-legacy-bridge-1.2.0 "<default branch>"
cd "$HOME/github/wt/legacy-bridge-1.2.0"
```

**Read first, in this order:**
1. `AGENTS.md` in the worktree root. Its hard rules override this prompt.
   Rule 11: commit messages carry no AI attribution trailers of any kind
   (no `Co-Authored-By`, no `Assisted-by`) and no `Signed-off-by` added by you.
2. The skills under `.agents/skills/`: ha-integration-dev, ha-quality-scale, ha-testing, loxone-protocol, live-check, takeover-migration, release, review, untrusted-input. Read at least
   the ones your package names.
3. `docs/rework/prompts/README.md`: conventions (§4), verification (§4.6),
   report format (§4.8), decisions (§5).
4. Your package: `docs/rework/prompts/WP-C.8-fork-bridge-1.2.0.md`.


**How to work:**
- Do exactly what the package says; its out-of-scope list is binding. Defects or
  questions outside your scope go in your report, not in your diff.
- Evidence tags on every protocol statement: [D] documented, [O] observed,
  [R] reverse-engineered, [X] other implementation, [I] inferred. Inferred
  behaviour goes behind a named helper plus a `LIVE-CHECKS.md` entry with the
  id scheme the README gives (`LC-C.8-<n>`).
- Tests: in the integration, the real `hass` fixture and real
  `hass.services.async_call(..., blocking=True)`; in the library, the fake
  Miniserver and recorded frames. Prove every new test non-vacuous by
  reintroducing the defect once and recording the failing run.
- Secrets (tokens, hashes, visualisation passwords, NFC codes, real serials,
  addresses, house names) never appear in code, fixtures, logs or your report.
  The owner's real structure file is never copied into a repository.
- Small conventional commits; `CHANGELOG.md` under `## Unreleased` in the
  file's prose voice.

**Before reporting, run the full verification; everything must be green, or
you report the blocker instead of skipping it:**

```bash
# That project has its own tooling — run what it ships, from that worktree:
V="$L/.venv"                                      # the owner supplies it
"$V/bin/python" -m pytest -q                      # its pinned HA
PATH="$V/bin:$PATH" scripts/lint --check          # if it has a lint entry point
# plus its HA matrix: the versions its CI already tests, and the current beta
# (the throwaway-virtualenv recipe is docs/rework/prompts/README.md §4.6)
```

**Report** (write it to `docs/rework/reports/WP-C.8.md` in your worktree, commit
it, and also print it): what changed and why, the commits, the non-vacuity
evidence per test, live-check entries added, assumed decisions and placeholders,
out-of-scope findings, the exact commands run with results, and notes for the
packages that depend on this one. Do not merge, tag or publish anything; leave the
branch `wp/C.8-legacy-bridge-1.2.0` for review.
