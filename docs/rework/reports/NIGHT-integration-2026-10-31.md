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
| 01:20 | B.2 | **MERGED** — merge `68e6d4a` (no-ff) into main, review report `3e4b27b`; reviewer re-ran full verification on the merged result (78 passed/24 skipped, 100 % cov, floor row green, prek 15/16 preexisting-only, non-vacuity both proofs reproduced, tiers.json verified identical against core ALL_RULES @ 56d268c2, no trailers/secrets) | `docs/rework/reports/REVIEW-B.2.md` on main; 5 non-blocking follow-ups listed there | 2 done |
| 01:22 | — | library cross-check: A.2 merged on aioloxone (`607714c`, REVIEW-A.2 on their main); their queue stops at the **owner contract-review gate**, so A.3/A.5/A.6/A.7/A.8 do not land tonight | — | — |
| 01:23 | — | **Night run ends. Nothing further runnable.** | — | 6 (blocked) |

## Final state (end of night, 2026-11-01 ~01:25)

Merged tonight on `main`: **B.1** (`077ee9b`, review `99456fd`) and **B.2**
(`68e6d4a`, review `3e4b27b`). No package failed review; no re-runs needed.
No HW/MANUAL package was in range (first HW ones sit in wave 8).

The queue stands at **wave 6, package B.3**, blocked on library packages
**A.7 and A.8** (plus A.5/A.6/A.15 for later dependents), which are themselves
behind the library queue's **owner contract-review gate** (after wave 1). Even
if the library catches up, wave 7 is gated by the owner recording the house
corpus via A.15, and wave 8 by the A.16 phase-1 acceptance run.

### Owner actions unlocked by tonight's work

1. **Contract-review gate + contract questions 1–3 and D19** (library side) —
   single biggest unblock: everything after B.3 chains behind it.
2. **Decisions D2 (HA floor), D3 (org name), D9 (versioning), D10 (brand art)**
   — defaults used (floor 2026.11.0, `<org>`, SemVer 0.1.0, placeholder art);
   each has an ADR/placeholder to replace.
3. **uv.lock re-lock now real**: A.2 merged on aioloxone, so the dev group of
   the `../aioloxone` path source gained `jsonschema[format]` — the committed
   `uv.lock` is stale against library main (REVIEW-B.1 finding 5): CI
   `uv sync --locked` will fail on the next push until re-locked with library
   main checked out.
4. Review follow-ups (non-blocking): 8 in `REVIEW-B.1.md` (top: platform WP
   numbers off-by-one in `docs/integration.md`), 5 in `REVIEW-B.2.md` (top:
   `rulefile.py:91` drops short MDI names — fix before the B.30 icon flip).
5. Shared checkout still sits on `wp/B.1-repo-bootstrap` with ~64 uncommitted
   owner files (incl. untracked `AI_POLICY.md` referenced by CONTRIBUTING.md);
   committing those frees the template's plain merge path.

Worktrees: all review/run/merge worktrees removed; `~/github/wt` holds only
the `aioloxone` symlink (needed by B-worktree uv path sources). Nothing
pushed, no hardware touched, `~/github/aioloxone` untouched by this orchestrator.
