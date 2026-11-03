# REVIEW-G.12 pass 2 — queue gates, README ownership, RUN-card hygiene, skill patches

- Branch `wp/G.12-queue-readme-skills`, re-run commits `20d7a42`/`e9f5e19`/`2747e1c` on
  top of the pass-1 review `668fe2a` and original `60712b8`; reviewed against `main`
  at `22a906c` (the night log moved `63d0d12` → `22a906c` during the package window;
  the delta is two night-log rows in `docs/rework/reports/NIGHT-*.md`, which the
  branch does not touch, so every check below was re-run at `22a906c`).
- The library was read with `--git-dir` at its `main` (`df26724`); the shared library
  checkout and the shared HA checkout were never switched or written. All patch work
  happened in detached scratch worktrees.

**Verdict: MERGED** as `d3b56c3` (merge of `2747e1c` into `22a906c`).

## 1. Pass-1 findings → fix verification

| # | Pass-1 finding | Verified fix at `2747e1c` |
|---|---|---|
| 1 (blocking) | `G.12-takeover-migration-skill.patch` commanded "replace (re-key), never abort" and `er.async_update_entity(entity_id, new_unique_id=…)` — the opposite of merged `storage-layout.md` §4 (K-46) | The regenerated hunk now restates §4's decision almost verbatim: **replace the entry, never re-key an id**; the serial read at `takeover_confirm` becomes the new entry's unique id and the hub identifier; every serial-bearing id on disk moves **verbatim**; a disagreeing embedded serial is a `takeover_review` finding, never a silent rewrite; host/port/TLS reconfigure keeps the plain `_abort_if_unique_id_mismatch()`. `git grep -nE '^\+.*new_unique_id' 2747e1c -- docs/provenance/owner-patches/` → empty. The one remaining `new_unique_id` grep hit is a **`-` (deletion) line**: the patch removes exactly the bad instruction that still sits in `SKILL.md:76` on `main` — that is the defect being fixed, not a command to re-key. Wording cross-read against `git show main:docs/spec/entities/storage-layout.md` §4 "Serial-bearing ids — one decision, listed once (K-46)": consistent, no second copy of the decision |
| 2 (blocking) | `G.12-ha-integration-dev-skill.patch` reconfigure line said the takeover "re-keys all serial-bearing ids" | Now: "The **one** exception is the takeover path: `storage-layout.md` §4 owns the list of serial-bearing ids and the decision — replace the entry, never re-key an id — and this skill adds no rule of its own". `README-G.12.md` §1/§2 changed with it ("re-key path" wording gone) |
| 3 | seven-id enumeration duplicated the list the sentence then said must not be duplicated | Enumeration dropped from both patches; pointer to §4 only ("this skill carries no copy of the list") |
| 4 | stale "cite §2 when it lands" | "G.10 closed §2 with `5f4dacc`: those three names are final, owned by B.6, B.7 and B.20" — matches the landed carry-over table |
| 5 | fabricated `session.stats` contract quote | Pattern now cites the real source un-quoted: "SessionStats docstring in contract.py: public session counters, safe for diagnostics". Verified against `git --git-dir=~/github/aioloxone/.git show main:src/aioloxone/contract.py` (lines ~430): the `SessionStats` docstring reads "**Public session counters, safe for diagnostics.**" — word-for-word match |
| 6 | gate lines dropped the live-check half of K-7 | `QUEUE.md:92` and `README.md:226` both carry "B.22 also library `LC-F.12-5` · B.25 also library `LC-F.12-4`"; both ids exist in the library's `LIVE-CHECKS.md` (`:2173`, `:2215`) |
| 7 | doubled `---` before the new `## Filed …` section; missing apply-order note vs G.11 | Added `---` removed from the section top; the section now opens after the file's existing rule and closes with one `---` before `## Regression sweep` (full apply inspected: single rule per `##`, no doubled rule anywhere in the result). `README-G.12.md` "Prerequisites" now states the order: apply **after** G.11's LIVE-CHECKS changes; G.11 merged `6581dd2`, and at current `main` the section lands **after** the merged `LC-I.G11-*` block (verified by full apply, §2 below). `RUN-C.7.md:3` mirrors "B.30 is wave 11a — merged first", `RUN-C.9.md:3` mirrors "reads C.4–C.6 (merged after wave 10)" — finding 8 fixed too |

Report §9 carries the same fix table; `60712b8` and `668fe2a` untouched, no history rewrite.

## 2. Patch integrity — full apply in a scratch clone of current `main` (`22a906c`)

The re-run stores whitespace-normalized patches with regenerated `-U2`-style headers
for hook stability; that claim was tested, not accepted. All four exported from
`2747e1c` into a scratch worktree detached at `22a906c`:

| Patch | `git apply --check` | full `git apply` |
|---|---|---|
| `G.12-takeover-migration-skill.patch` | ok | **applied cleanly** (SKILL.md + `reference/algorithm.md` + `reference/tests.md`) |
| `G.12-ha-integration-dev-skill.patch` | ok | **applied cleanly** (SKILL.md + `reference/patterns.md`) |
| `G.12-live-checks-integration-entries.patch` | ok | **applied cleanly**, hunks 5–6 with offsets (+4, +68); result inspected on top of `main`'s merged `LC-I.G11-*` section: the `## Filed from other packages' reports … (WP-G.12)` section lands after G.11's section (heading order `LC-I.G11-2` → new section → `## Regression sweep`), single `---` per transition, renames `LC-I.B1-1`/`LC-I.F8-1…3` in place |
| `G.12-wp-b1-venv-line.patch` | ok | **applied cleanly** (legacy-checkout venv line + `~/Library/Caches/pyloxone` gone, floor-venv wording per README §4.6) |

`git apply --check --reverse` then passes for all four against the applied tree —
the patches round-trip and nothing outside them moved. Markdown structure of the
applied `LIVE-CHECKS.md` sanity-checked (heading levels, rule placement); the four
patches touch only markdown. Nothing was applied to the shared checkout or the
branch; all scratch worktrees removed after review.

## 3. Owner patches — list, prerequisites, ordering (post-merge)

| Patch | Protected targets | Prerequisite | Order |
|---|---|---|---|
| `G.12-takeover-migration-skill.patch` | `.agents/skills/takeover-migration/**` | none (G.10 §4/§2 merged) | free |
| `G.12-ha-integration-dev-skill.patch` | `.agents/skills/ha-integration-dev/**` | none | free |
| `G.12-live-checks-integration-entries.patch` | `LIVE-CHECKS.md` | G.10 (`5f4dacc`) ✓, **G.11 (`6581dd2`) ✓ — both merged; the LC-I.G11 section is on `main` and this patch applies after it** | after any future LIVE-CHECKS move, refresh hunk context |
| `G.12-wp-b1-venv-line.patch` | `docs/rework/prompts/WP-B.1-repo-bootstrap.md` | none (B.1 merged) | free |

Apply order among the four is free (disjoint files); then commit per
`docs/provenance/README.md` §"Patches for protected files" (owner-only) and re-run
`uv run prek run --all-files` (the agent-files hooks re-check the skill tree).

## 4. Still-clean pass-1 goods (re-run at `22a906c`)

- `git merge-tree --write-tree main 2747e1c` → clean tree, 0 conflicts.
- Scope: `git diff --name-only main...2747e1c` — `docs/provenance/owner-patches/`,
  `docs/rework/**` only. **No `docs/spec/`**, no protected in-tree file
  (`LIVE-CHECKS.md`, `.agents/`, `AGENTS.md`, `custom_components/` untouched; the
  protected-files hook passes).
- Package greps: `F.10` in `QUEUE.md`/`README.md` → only the supersession sentence
  (`QUEUE.md:103-104`); forbidden-name grep over the branch diff — the only added
  lines carrying a legacy name are the removed-line context inside the B.1 patch
  (needs the old text to delete it), the sanctioned [R] evidence pointers (already
  on `main`), and one rename note in the report prose.
- `uv run --frozen prek -C <branch-worktree> run --all-files` → **16 hooks Passed**.
- Trailers: `git log 60712b8..2747e1c --format=%B | grep -iE 'co-authored-by|assisted-by|signed-off-by'` → empty.
- Secrets: no serial, MAC, IP, token, house name or capture path added; the only
  absolute local paths are removed lines inside the B.1 patch (gitleaks passes).
- Gate waves, §4.1 pin+lock order, §4.6 floor venv, clean-room de-naming, RUN-A
  "Copy, see library", RUN-C.10 O4 wording — unchanged from pass 1's accepted
  table; the C.8 rename carried through (`ls` shows one name).

## 5. Owner question O4

Unchanged from pass 1: **no** named people in C.10 announcement texts; neutral
wording, names only in the private NOTICE thread. `RUN-C.10.md` states the default
and hands the prompt body to G.14. Accepted.

## 6. Remaining (non-blocking, for the record)

1. **[NIT]** `docs/rework/reports/WP-G.12.md` §4 patch table still describes the
   takeover patch as carrying a "complete serial-bearing id list + one
   replace-or-abort rule (K-46)" — that was the pass-1 content; §9's fix table
   overrides it ("enumeration dropped, pointer only"). History-as-written is the
   house style for reports; no re-wording, noted so a later reader goes to §9.
2. Carried from pass 1, unchanged: `WP-C.4-finish-rollback-rekey.md:139-141` still
   says "then re-key as above" — G.14's prompt-body alignment (or an owner
   re-adjudication of K-46), not G.12's.

## 7. Merge

Merged as `d3b56c3` (`--no-ff` into `main` = `22a906c`), landing this review file
on top. Branch `wp/G.12-queue-readme-skills` kept. The four owner patches stay
unapplied until the owner applies them (owner-only files).

MERGED
