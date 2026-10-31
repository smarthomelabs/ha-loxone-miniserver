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
