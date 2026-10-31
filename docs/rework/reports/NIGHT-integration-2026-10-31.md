# Night log — integration queue (ha-loxone-miniserver), 2026-10-31/11

Orchestrator: night integration queue (B.1–B.30, C.1–C.10 except the MANUAL
C.8/C.10). Library packages (A.*) belong to the second orchestrator; nothing
pushed, no hardware touched.

| Time | Package | Result | Artifact | Wave |
|---|---|---|---|---|
| 23:12 | B.1 | reported: run finished earlier (branch `wp/B.1-repo-bootstrap`, 11 commits + `420ef13` docs: WP-B.1 run report, added by the runner because the run predates the report-file protocol); full verification was green in that run | `docs/rework/reports/WP-B.1.md` on the branch | 1 |
| 23:16 | B.1 | review dispatched (REVIEW-template; shared checkout is occupied by the B.1 branch with the owner's pending edits, so the reviewer must use the fallback main worktree) | — | 1 |

Notes for the owner:

- Shared checkout `~/github/ha-loxone-miniserver` sits on `wp/B.1-repo-bootstrap`
  with ~63 uncommitted owner files (AGENTS.md rule-11 edit, copilot-instructions,
  docs/rework prompt edits, skills, guard.ts, .gemini, untracked AI_POLICY.md).
  Untouched by the queue; they block the template's "merge in the shared
  checkout" path until committed.
- `~/github/wt/aioloxone` symlink → `~/github/aioloxone` lets B worktrees
  resolve the `[tool.uv.sources]` path `../aioloxone`; the library checkout is
  on `wp/A.2-session-contract` (its own in-progress edits), which the
  bootstrap tests do not import.
- Decisions D2/D3/D9/D10 were still unanswered at run time; B.1 used the
  defaults (floor 2026.11.0, `<org>`, SemVer 0.1.0, placeholder brand art).
- phcc 0.13.375 cannot install the 2026.11 floor (no release supports it
  yet); uv.lock is on HA 2026.10.4, the CI min row warns, and the floor runs
  on the patched prebuilt venv. Switch-over documented in docs/development.md.
| 23:55 | B.1 | **MERGED** — review `077ee9b` merge (no-ff) into main, review report `99456fd docs: WP-B.1 review report`; reviewer re-ran full verification on the merged result (pytest 36/100 % cov, prek 15/16 with only preexisting prompt-file whitespace, mypy/ruff/build_strings clean), re-ran two non-vacuity proofs, zero merge conflicts (guard overlap byte-identical to bcc39ae) | `docs/rework/reports/REVIEW-B.1.md` on main; 8 non-blocking follow-ups listed there | 1 done |
| 23:56 | B.2 | run dispatched (wave 2; depends only on B.1). Runner told: use `uv sync --frozen` (committed uv.lock vs the `../aioloxone` path source breaks under `--locked` while library A.2 WIP adds a dev dep — REVIEW-B.1 finding 5, CI-relevant at A.2 merge); skip pytest-ha2026.9/2026.8 (below floor); do not fix B.1 follow-ups outside scope | — | 2 |
| 00:40 | B.2 | run reported: branch `wp/B.2-quality-scale-suite`, 9 commits on `3c6c008`, report committed (`473586d`); runner claims 78 passed/24 skipped at 100 % cov on pinned HA and the 2026.11 floor, check_coverage.py ships with gate gated off until B.30, no LC entries needed, uv.lock untouched | `docs/rework/reports/WP-B.2.md` on branch | 2 |
| 00:41 | B.2 | review dispatched (REVIEW-template; shared checkout still occupied, fallback main worktree; main freed by removing the log worktree) | — | 2 |
