# Run WP-B.20: alarm_control_panel

Repo `ha-loxone-miniserver` · wave 8 · depends on B.4, B.5, A.6, A.7, A.10 + library CG-F12-2 · size S–M · owner marks: D14; HW (after merge)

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

**Your package:** WP-B.20, alarm_control_panel.
**Repository:** `~/github/ha-loxone-miniserver`.
**Prerequisites:** B.5, A.10, B.4, A.6, A.7 must already be merged on `main`. Additionally, the library items **CG-F12-2** (secured commands: `secured_command`, the error mapping) must be applied to `contract.md` and implemented on library `main` (AGENTS.md rule 3; "WP-F.12 merged" alone is not a gate). Before starting, confirm their deliverables exist on `main` (each package lists them under Deliverables). If any is missing, do not start: write `BLOCKED: <missing>` as your whole report.

**Work in your own worktree, never in the shared checkout** (other agents may be
working there on other branches):

```bash
cd ~/github/ha-loxone-miniserver
git worktree add ~/github/wt/ha-loxone-miniserver-B.20 -b wp/B.20-alarm-control-panel main
cd ~/github/wt/ha-loxone-miniserver-B.20
```

**Pin the library to its `main` before you build or test** — the shared
`~/github/aioloxone` checkout may sit on a work-in-progress branch, and the
relative path in `pyproject.toml` resolves wrongly from a worktree:

```bash
git -C ~/github/aioloxone worktree add --detach ~/github/wt/aioloxone-main main 2>/dev/null || true
git -C ~/github/wt/aioloxone-main checkout --detach main 2>/dev/null \
  || { echo "BLOCKED: cannot create or refresh the library pin worktree ~/github/wt/aioloxone-main"; exit 1; }
scripts/link-aioloxone.sh ~/github/wt/aioloxone-main
uv sync --locked   # check the COMMITTED lockfile here, before anything relocks it
uv lock && uv sync   # local only: never commit the rewritten pyproject.toml or the lockfile
[ "$(git -C ~/github/wt/aioloxone-main rev-parse HEAD)" = "$(git -C ~/github/aioloxone rev-parse main)" ] \
  || { echo "BLOCKED: ~/github/wt/aioloxone-main does not equal the library's main - refresh it before building"; exit 1; }
```

**Read first, in this order:**
1. `AGENTS.md` in the worktree root. Its hard rules override this prompt.
   Rule 11: commit messages carry no AI attribution trailers of any kind
   (no `Co-Authored-By`, no `Assisted-by`) and no `Signed-off-by` added by you.
2. The skills under `.agents/skills/`: ha-integration-dev, ha-quality-scale, ha-testing, loxone-protocol, live-check, takeover-migration, release, review, untrusted-input. Read at least
   the ones your package names.
3. `docs/rework/prompts/README.md`: conventions (§4), verification (§4.6),
   report format (§4.8), decisions (§5).
4. Your package: `docs/rework/prompts/WP-B.20-alarm-control-panel.md`.
5. Owner-dependent items for this package: decision(s) D14: if unanswered in docs/rework/prompts/README.md §5, use the package's stated default and list it in your report. Real hardware, **after merge**: `LC-B.20-1` on the house alarm (unsecured, owner present) — prepare everything and list what the owner must run.

**Clean room (WP-R §3).** You build from specifications, never from the code
the integration replaces: `docs/spec/entities/*.md` (yours is named below),
the library's `docs/contract.md` and `docs/spec/` (read them from its `main`),
this repository's `LIVE-CHECKS.md`, the Loxone documents and
`docs/rework/research/*` (the Home Assistant findings only). The legacy checkout and
package listed in `AGENTS.md`, and their web pages, are never opened, grepped
or read from history. Commit bodies cite spec sections,
`LC-<n>` ids, research sections and Home Assistant core paths — never another
project's file, line or commit.

**Your specification:** `docs/spec/entities/alarm_control_panel.md`, `docs/spec/entities/event.md`, `docs/spec/entities/foundation.md`, plus `docs/spec/entities/storage-layout.md` §1 (`alarm_code_format` is read per that table).

**How to work:**
- Do exactly what the package says; its out-of-scope list is binding. Defects or
  questions outside your scope go in your report, not in your diff.
- Evidence tags on every protocol statement: [D] documented, [O] observed,
  [R] reverse-engineered, [X] other implementation, [I] inferred. Inferred
  behaviour goes behind a named helper plus a `LIVE-CHECKS.md` entry with the
  id scheme the README gives (`LC-B.20-<n>`).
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
you report the blocker instead of skipping it. Your package's verification,
with the library pinned to its `main` worktree as above:**

```
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run python scripts/build_strings.py --check
uv run python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
# below the recommended floor; only if D2 allows, else report "skipped: below floor"
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

**Report** (write it to `docs/rework/reports/WP-B.20.md` in your worktree, commit
it, and also print it): what changed and why, the commits, the non-vacuity
evidence per test, live-check entries added, assumed decisions and placeholders,
out-of-scope findings, the exact commands run with results, and notes for the
packages that depend on this one. Do not merge to `main`; leave the branch
`wp/B.20-alarm-control-panel` for review.
