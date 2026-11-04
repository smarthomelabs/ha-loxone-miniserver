# Run WP-B.22: camera and image (intercom)

Repo `ha-loxone-miniserver` · wave 8 · depends on B.5, A.6, A.10 + library CG-F12-3 and LC-F.12-5 · size M · owner marks: volunteer hardware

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

**Your package:** WP-B.22, camera and image (intercom).
**Repository:** `~/github/ha-loxone-miniserver`.
**Prerequisites:** B.5, A.10, A.6 must already be merged on `main`. Additionally, the library items **CG-F12-3** (`fetch_file`, `MAX_FETCH_BYTES`, `file_fetch_url`) must be applied to `contract.md` and implemented on library `main` (AGENTS.md rule 3; "WP-F.12 merged" alone is not a gate). Library live check `LC-F.12-5` must be recorded; until both land the **image goal is blocked** (build the camera half, report the block). Before starting, confirm their deliverables exist on `main` (each package lists them under Deliverables). If any is missing, do not start: write `BLOCKED: <missing>` as your whole report.

**Work in your own worktree, and let the layout pin the library** — never
work in the shared checkout (other agents may be on other branches there).
One parent directory holds both worktrees, so `../aioloxone` resolves to a
fresh **detached worktree of the library's `main`** — no shared-checkout
branch can leak in (I-5), and nothing is rewritten (J-3, J-4 retired the
old link-and-relock recipe):

```bash
P=~/github/wt/B.22
git -C ~/github/ha-loxone-miniserver worktree add "$P/ha-loxone-miniserver" -b wp/B.22-camera-image main
git -C ~/github/aioloxone worktree add --detach "$P/aioloxone" main
cd "$P/ha-loxone-miniserver"
uv sync --frozen && scripts/check-aioloxone-ref.sh   # step 0: the aioloxone your tests import is the tip of library main
```

Every `uv` command carries `--frozen`: plain `uv sync` and plain `uv run`
silently rewrite the protected `uv.lock` (J-3) — see
`docs/rework/prompts/README.md` §4.1 and `docs/development.md` "Setup".
The library WPs this package depends on must already be merged on that
`main`; the step-0 check names both SHAs if your tree is not it. After the
owner merges your branch, tear the layout down:

```bash
git -C ~/github/ha-loxone-miniserver worktree remove "$P/ha-loxone-miniserver"
git -C ~/github/aioloxone worktree remove "$P/aioloxone"
rmdir "$P"
```

**Read first, in this order:**
1. `AGENTS.md` in the worktree root. Its hard rules override this prompt.
   Rule 11: commit messages carry no AI attribution trailers of any kind
   (no `Co-Authored-By`, no `Assisted-by`) and no `Signed-off-by` added by you.
2. The skills under `.agents/skills/`: ha-integration-dev, ha-quality-scale, ha-testing, loxone-protocol, live-check, takeover-migration, release, review, untrusted-input. Read at least
   the ones your package names.
3. `docs/rework/prompts/README.md`: conventions (§4), verification (§4.6),
   report format (§4.8), decisions (§5).
4. Your package: `docs/rework/prompts/WP-B.22-camera-image.md`.
5. Owner-dependent items for this package: real hardware the owner's house cannot give (no intercom; live checks need a volunteer with an Intercom (v1) and an IntercomV2): prepare everything, then stop at the hardware step and report what the owner must run.

**Clean room (WP-R §3).** You build from specifications, never from the code
the integration replaces: `docs/spec/entities/*.md` (yours is named below),
the library's `docs/contract.md` and `docs/spec/` (read them from its `main`),
this repository's `LIVE-CHECKS.md`, the Loxone documents and
`docs/rework/research/*` (the Home Assistant findings only). The legacy checkout and
package listed in `AGENTS.md`, and their web pages, are never opened, grepped
or read from history. Commit bodies cite spec sections,
`LC-<n>` ids, research sections and Home Assistant core paths — never another
project's file, line or commit.

**Your specification:** `docs/spec/entities/camera.md`, `docs/spec/entities/image.md`, `docs/spec/entities/event.md`, `docs/spec/entities/foundation.md`.


**How to work:**
- Do exactly what the package says; its out-of-scope list is binding. Defects or
  questions outside your scope go in your report, not in your diff.
- Evidence tags on every protocol statement: [D] documented, [O] observed,
  [R] reverse-engineered, [X] other implementation, [I] inferred. Inferred
  behaviour goes behind a named helper plus a `LIVE-CHECKS.md` entry with the
  id scheme the README gives (`LC-B.22-<n>`).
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
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
# below the recommended floor; only if D2 allows, else report "skipped: below floor"
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

**Report** (write it to `docs/rework/reports/WP-B.22.md` in your worktree, commit
it, and also print it): what changed and why, the commits, the non-vacuity
evidence per test, live-check entries added, assumed decisions and placeholders,
out-of-scope findings, the exact commands run with results, and notes for the
packages that depend on this one. Do not merge to `main`; leave the branch
`wp/B.22-camera-image` for review.
