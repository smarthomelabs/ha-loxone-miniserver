# WP-R.5b second-pass review — merged

Branch `wp/R.5b-prompt-amendments` at `a64be6c` (fifteen commits from the
merge-base, the last five on top of the first-pass review `3391fd7`),
re-reviewed against `REVIEW-R.5b.md`. Review worktree
`~/github/wt/ha-loxone-miniserver-review-R.5b2`, detached at `a64be6c`;
the branch ref stayed in the runner's worktree and was not moved. No live
Miniserver, no `mcp__loxone__*`. `aioloxone` read read-only through
`git -C … show`/`git grep` on `main`. Nothing pushed, no tag, no issue or
PR.

## Decision: **MERGED** — `e37eac1`

`--no-ff` into `main` in the shared checkout (branch `main`, `status
--short` empty before the merge). The merge's first parent is `60d0582`,
not `7d92cc3`: three orchestrator log commits (`089c01e`, `66476a6`,
`60d0582`, night-report lines only) landed on `main` during the re-run;
they touched nothing the branch touches and the merge has no conflicts.
The merge message records the F2 ratification request and the two waiting
owner patches, per §3 below.

Every finding was re-verified from source, not from the runner's §10
claims. The re-run diff `3391fd7..a64be6c` is four commits, four files
(`WP-B.10-fan.md`, `LIVE-CHECKS.md`, `CHANGELOG.md`, `WP-R.5b.md`), +60/−14
— exactly the claimed fixes and nothing else.

## 1. Per-finding verdicts

| Finding | Verdict | What I verified myself |
|---|---|---|
| **F1** blocking | **fixed** | `WP-B.10-fan.md:95` now reads ``timer profiles, `command_timer` / `command_preset` / `command_automatic`)`` — the sentence's rest untouched. Library facts re-derived from `aioloxone` `main`: `def command_timer(…)` `controls/climate.py:2084`, `def command_preset(…)` `:2088`, `def command_automatic()` `:2103`; `git grep -nE 'def set_timer\|def automatic' main -- src/` → no matches. My own grep for `set_timer\|automatic` over the 37 prompts and 37 cards (excluding `command_automatic`): six survivors, all legitimate — the N6 prohibition sentence itself (`WP-B.10:157`), the preset **name** string `"automatic"` (`:36`, `:102`, `:132`), the protocol shape `` `setTimer/0` = back to automatic `` (`:122`), and English prose in `WP-B.25:132` ("automatic removal"). Zero non-prohibition builder-name occurrences. (First-pass review cited `command_preset` at `:2053`; current `main` measures `:2088` — a review nit on a line number, the fact and the fix are unaffected; the review file stands as historical evidence, unedited.) |
| **F2** policy | **stands for owner, merge message carries the request** | `git diff 3391fd7..HEAD -- .github/workflows/ci.yaml` → empty; job still `continue-on-error: true` with `--report-only` on both scans, order `… secrets, provenance, manifest`, `yaml.safe_load` parses. Ratification requested in the merge message (advisory `guard_paths.sh` path; binding protected-files hook passes in both pre- and post-merge `prek` runs). |
| **F3** to-fix | **fixed** | `LIVE-CHECKS.md` F#21 now: "(the credential rule; no test exists yet — enforcement lands with `WP-B.16` and `WP-C.6`)". Truthful: `grep -rniE 'lastcode\|lasttag' tests/ custom_components/` → no matches. Both named packages own it: `WP-B.16` evidence table `:119` ("A.8 credential list \| test") and deliverables `:132`/`:140`; `WP-C.6:154` ("write that test") with the non-vacuity proof at `:162`. |
| **F4** nit | **fixed** | Report §2 B.5 bullet now `<serial>-loxone_traffic_inbound` / `_outbound`; matches `storage-layout.md:126` and `WP-B.5:154` verbatim. |
| **F5** nit | **fixed** | Report §3 venv row now "0 hard-coded legacy paths; 2 relative to `$L`, in the `WP-C.8` exception (`WP-C.8:193`, `RUN-C.8:77`)". Both lines exist exactly there (`V="$L/.venv"` ×2); my own grep over the 37 in-scope files finds no other `.venv` hit — the two hard-coded `/Users/…/PyLoxone/.venv` lines sit in `WP-B.1`/`WP-B.2`, outside the amended set, as the row's "amended" scoping says. |
| **F6** nit | **fixed** | `git diff --numstat 7d92cc3..a64be6c -- LIVE-CHECKS.md` → `113 96`, matching report §1; follow-up #5 and the §10 note now cite `RUN-C.8.md` line **52** — and line 52 is verbatim the package pointer (`prompts/README.md:102` re-checked, still the C.8 row). |
| **F7** nit | **fixed** (changelog softened, bullet order left as-is — the review allowed either) | `CHANGELOG.md` now says "first rule in every prompt but `WP-B.10`, which leads with the rule to use the names the library ships". Verified programmatically over all 37 prompts: `## Rules` first bullet contains the clean-room rule in 36; only `WP-B.10` leads with the N6 names rule. Report §1 table carries the same wording. |
| **F8** follow-up | **named verbatim in #11** | Report follow-up #11 now includes: "include `WP-B.5:161-163` (`REVIEW-R.5b.md` F8): its new-id examples list `/camera` and omit `-last-visitor`, while `camera.md` §1 and `storage-layout.md §3` freeze `<uuidAction>-camera` and `<uuidAction>-last-visitor` …". The B.22 worker will find it, not rediscover it. |
| **F9** informational | **skipped — judgement accepted** | `WP-B.3:7` unchanged. The review itself marks this informational and only "considers" a hedge; wording a forward reference to a class that has not landed (`MiniserverSession` protocol exists, session/transport A.6/A.7 has not) is a prompt-author decision. Not a defect; no new blocker. If the B.3 worker starts before A.7 merges, `WP-B.4:117`'s "name as exported" habit remains the suggested pattern. |
| N6 report note (§5 step 3) | **done** | Report §2 now records that the rules-section fix "left one survivor: `:95` … until `REVIEW-R.5b.md` F1 caught it". |

## 2. Regression battery, re-run here

| command | branch (`a64be6c`) | merged (`e37eac1`) |
|---|---|---|
| `uv sync --frozen` | pass | — |
| `uv run pytest -q` | **78 passed, 24 skipped**, coverage 100 % (33/33 stmts) | **78 passed, 24 skipped** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy` | pass / 18 files formatted / no issues | — |
| `build_strings.py --check`, `check_coverage.py` | up to date; 4 modules at 100 % | — |
| `uv run prek run --all-files` | **16/16** | **16/16** |
| first-pass grep battery re-run | prompts **80** lines (rule text + labelled capture/research mentions), cards **1** (the `WP-C.8` filename), `LIVE-CHECKS.md` **0** — reproduces `REVIEW-R.5b.md` §1 (h) exactly | — |
| `ci.yaml` | `yaml.safe_load` parses; job order and report-only flags intact | — |
| trailer scan | 15/15 branch commits clean; re-run over `7d92cc3..e37eac1` (incl. the three night-log commits) clean | clean |
| scope: `git diff --name-only main...HEAD` | 84 files, all `docs/rework/`, `docs/provenance/`, `LIVE-CHECKS.md`, `CHANGELOG.md`, `.gitignore`, `ci.yaml`; zero hits on `custom_components/`, `tests/`, `docs/spec/`, `NOTICE`, `AGENTS.md`, `scripts/guard/`, `opencode.json`, `.claude/settings.json` | — |
| owner patches present | `docs/provenance/owner-patches/` → `NOTICE-clean-room.patch`, `guard-bash-push-policy.patch`, `guard-push-cases.sh` | — |

## 3. What the owner still has to do

1. **Ratify the `ci.yaml` hunk or send it back** (F2) — the request is in
   the merge message; alternative remains moving it to
   `docs/provenance/owner-patches/ci-provenance-job.patch`.
2. **Apply or reject the two waiting patches** under
   `docs/provenance/owner-patches/`: NOTICE (porting-source line reads as
   a build instruction) and the guard push-pattern superset (deny-all
   kept; owner questions 2–3 in report §9 decide the canonical pattern).
3. **F9 judgement** — leave `WP-B.3:7` as a forward reference or add the
   `WP-B.4:117`-style "name as exported" hedge.
4. **The 12 follow-ups** in `WP-R.5b.md` §8 (owner: #2–#4; agent: #1,
   #5–#9, #11, #12 — the R.2/R.4 sweep), and with them the **F1–F10 spec
   fixes from `REVIEW-R.5a-pass2.md`** already tracked as follow-up #10
   (F1 blocks C.6) — cited, not restated.

Nothing in this package needs a live check; nothing touched hardware,
code or the spec.
