# WP-G.12 — Queue, README, RUN cards and agent-skill patches

Branch `wp/G.12-queue-readme-skills` off `main` (`894fd6c`). Process docs
only; protected files delivered as patches under `docs/provenance/owner-patches/`.
No `docs/spec/` and no `WP-*.md` prompt-body edits (except the C.8 file rename).

## 1. What changed

| File(s) | Change | Findings |
|---|---|---|
| `docs/rework/queue/QUEUE.md` | wave gates now name the G-packages; every library gate = "named CG-F12 items applied to `contract.md` **and implemented on library `main`**" with the per-package table; waves split 11a/11b/12a/12b; C.9 → 11b; B.12-before-B.13 noted; C.8 row renamed (title + repo column de-named) | K-5, K-7, K-42, K-40 |
| `docs/rework/queue/F-QUEUE.md` | supersession section: F.10 → G.13/G.14; G.1/G.3/G.10–G.14 pointed to `G-QUEUE.md` | deliverable 1 |
| `docs/rework/prompts/README.md` | §2 ownership rows rewritten (sole `NEW_SUFFIXES` owner + full pre-wire under one name `SCHEMAS`; no-scene.txt row gone; B.4 owns every option step/key; `shims.py`→C.6, `issues.py`→C.4; one strings fragment per package; `docs/integration.md` append rule; `const.py` B.4∥B.5 fixed); §3 gates + 11a/11b/12a/12b; §4.1 pin refresh + `uv sync --locked` before relock; §4.6 `L=~/github/wt/aioloxone-main/src` + floor venv via `docs/development.md`; clean-room wording, dead link, [R] file list, all legacy-named paths out | K-41, K-43, K-42, K-39, K-40 |
| `docs/rework/prompts/WP-C.8-fork-bridge-1.2.0.md` → `WP-C.8-legacy-bridge-1.2.0.md` | `git mv`; README:105, QUEUE C.8 row and RUN-C.8:51 updated (reports under `docs/rework/reports/` keep the old name — prose history) | K-40 |
| 36 RUN cards (B/C with the pin block) | `checkout --detach main` refresh + `uv sync --locked` before `uv lock && uv sync` | K-39 |
| 38 RUN cards | standard clean-room sentence → "the legacy checkout and package listed in `AGENTS.md`" | K-40 |
| `RUN-C.10.md` | pin block, standard clean-room paragraph (incl. O4 default), legacy-named below-floor venv row → README §4.6 floor venv | K-39, K-40 |
| `RUN-C.8.md` | prompt pointer renamed | K-40 |
| `RUN-B.30/C.7/C.9/C.8/C.10.md` | wave headers 11a/11b/11b/12a/12b; `RUN-B.13.md` depends line gains "B.12 merged first" | K-42 |
| 16 `RUN-A.*.md` | marked **"Copy, see library"** (choice over deletion: the authoritative cards exist at `aioloxone:docs/rework/queue/`, verified on library `main`) | K-39 |
| `docs/provenance/owner-patches/G.12-*.patch` + `README-G.12.md` | four owner patches (§4) | K-12, K-18, K-20, K-23, K-36, K-45, K-46, K-53, K-57 |

Commits (`git log --oneline main..`): `d168f13` queue gates/waves,
`4d3c9ac` README + C.8 rename, `011a7b8` RUN cards, `e60fc06` owner patches,
plus this report.

## 2. Gates — before → after

| Gate | Before | After |
|---|---|---|
| before wave 6 | WP-F.6, WP-F.7, aioloxone WP-F.12 merged | **WP-G.1, WP-G.10, WP-G.12, WP-G.13 merged** (the G-QUEUE before-B.3 set) **and** B.3's CG-F12-1 applied to `contract.md` **and implemented on library `main`**, plus the R.3 `testing` lane (§8.4 names) |
| before wave 8 | WP-F.8, WP-F.9, WP-F.10 merged | **WP-G.11 and WP-G.14 merged**, and each wave-8 package's named CG-F12 items applied to `contract.md` and implemented on `main` |

CG-F12 per-package table (mirrors K-7; G.10's library-dependency list stays
canonical, G.13/G.14 copy it into each "Depends on"):
B.3 → CG-F12-1 · B.20/B.28 → CG-F12-2 · B.22 → CG-F12-3 · B.25 → CG-F12-7 ·
B.29 → CG-F12-3, -4, -5, -6, -9 · B.16/C.6 → CG-F12-8.

## 3. Waves — before → after

| Before | After |
|---|---|
| 8: B.6–B.23, B.25, B.29, C.1, A.16 | 8: same, **B.12 merges before B.13 starts** |
| 10: C.4, C.5, C.6, C.9 | 10: C.4, C.5, C.6 |
| 11: B.30, then C.7 | 11a: B.30 · 11b: C.7 + **C.9** |
| 12: C.8, C.10 | 12a: C.8 · 12b: C.10 |

C.9's C.4–C.6 input is satisfied by real ordering (11b starts after wave 10
merges), so no soft-input hack was needed.

## 4. Owner patches — apply checks

`git apply --check` on pristine `main`: passes at the branch base `894fd6c`
and at current `main` (`683b13f`, post-G.3); target files are unchanged
between the two. All four are stored hook-stable (no trailing whitespace,
one final newline, no hunk ending on a blank line) — the trailing-whitespace
and end-of-file hooks leave them byte-identical; the B.1 patch was
regenerated with `-U2` for exactly that reason. Order among the four is free
(disjoint files).

| Patch | Targets | Content |
|---|---|---|
| `G.12-takeover-migration-skill.patch` | `takeover-migration` SKILL.md + `reference/algorithm.md` + `reference/tests.md` | options carry-over (§2 table, K-53); **legacy device wins** on collision (K-12); defined alias targets incl. `refresh_token` no-op + scanner finding (K-23, O5 default); five SR-7.1 credential states (K-20); complete serial-bearing id list + one replace-or-abort rule (K-46) |
| `G.12-ha-integration-dev-skill.patch` | `ha-integration-dev` SKILL.md + `reference/patterns.md` | hub device without MAC/IP (K-18); two-phase bootstrap with CG-F12-1 gate + `snapshot()` fallback (K-3); `MiniserverSession`/`StateValue`/`errors.py` hierarchy + except order (K-6, K-35, K-45); library redaction replaces `TO_REDACT`, five names, no phantom `client.diagnostics()` (K-20, K-45); one replace-or-abort pointer (K-46) |
| `G.12-live-checks-integration-entries.patch` | `LIVE-CHECKS.md` | O8 prefix; renames `LC-B.1-1`→`LC-I.B1-1`, `LC-F.8-1…3`→`LC-I.F8-1…3`; retires `LC-I.F7-1` into library `LC-F.10-4` (K-8); files `LC-I.F7-2/3`, `LC-I.F9-1…6` from the F.7/F.9 report drafts (verbatim, incl. the K-14 legacy-`entry_id` note in F7-3); files `LC-I.G10-1` quoted from WP-G.10's report — **apply after G.10 merges**, keep G.10's final text if it differs |
| `G.12-wp-b1-venv-line.patch` | `WP-B.1-repo-bootstrap.md` | kills the legacy-checkout venv line + legacy-named cache paths (K-57) |

## 5. Verification (all run in the worktree)

| Command | Result |
|---|---|
| `grep -n 'F.10' QUEUE.md README.md` | only the "superseded by WP-G.13 and WP-G.14" sentence (QUEUE.md:103-104); README has none |
| `grep -liE 'f[o]rk|py[l]oxone|jo[d]ehli|d26[6]d8e' RUN-*.md README.md` | nothing |
| `ls docs/rework/prompts/WP-C.8-*` | only `WP-C.8-legacy-bridge-1.2.0.md` |
| `git apply --check` on all four patches | ok (branch base and current `main`) |
| `uv run prek run --all-files` | **all hooks Passed** (yaml/json/toml/symlinks/large/private-key/eof/ws, ruff check+format, gitleaks, mypy --strict, protected files, agent-files sync + meta tests, pytest fast) |

Non-vacuity: this package adds no tests (process docs + patches). The
equivalent guard for the greps: before the fixes, `RUN-C.10.md` and
`RUN-C.8.md` matched the forbidden-word grep and `QUEUE.md:91` carried the
F.10 gate — the same commands now come up clean, so they discriminate.

## 6. Owner questions / decisions

- **O4 (package prompt): do C.10's announcement texts keep named people?
  Answer used: no** — RUN-C.10 now states "name no person — neutral wording,
  names live only in the private NOTICE thread". C.10's *prompt body*
  (announcement drafts) is G.14's to align; flagged in the hand-offs.
- The skill patches use the review defaults **O5** (`refresh_token` = no-op +
  scanner finding) and **O8** (`LC-I.<pkg>-<n>`), both explicitly; G.10's
  spec remains the source of truth where cited.

## 7. Deviations

- Wave-6 gate names **G.1** in addition to G.10/G.12/G.13: G.1 is in the
  G-QUEUE before-B.3 set and B.3 sits in wave 6 — the deliverable's three
  names would have let B.3 run without its harness fix.
- RUN-A cards were **marked, not deleted** — the library cards were verified
  to exist on library `main`, so the copy is useful for wave planning; the
  banner says the library's version governs.
- `RUN-B.24.md`'s `L=~/github/wt/aioloxone-B.24/src` was left alone: it
  deliberately points at a second library branch (B.24's own worktree), not
  at the shared checkout.
- `docs/development.md` and `docs/provenance/README.md` were not touched
  (G.2/G.3 own them per J-13); the README/§4.6 text defers the venv path to
  `docs/development.md`, which G.3 already owns post-J-14.

## 8. Hand-offs

**To G.13 (B.3–B.16):**
- copy the CG-F12 table (§2) into each package's "Depends on", wording it
  "applied to `contract.md` and implemented on library main"; add the
  testing-lane + §8.4-names gate to B.3;
- B.13's prompt must gain "B.12 merged first"; B.4's and B.5's "Runs in
  parallel with" lines and `const.py` split per README §2 (B.4 first, keys
  vs constants); B.21's media diagnostics go through
  `media_diagnostics.SCHEMAS` — `sensor.py` is B.11's only;
- B.29's named items are CG-F12-3/-4/-5/-6/-9; B.29 owns the only
  `/jdev/sys/info` poll timer.

**To G.14 (B.17–B.30, C.1–C.10):**
- C.6 owns `takeover/shims.py`; C.4 owns `takeover/issues.py` and must not
  edit `adopt.py`/`shims.py`; per-package strings fragments; the
  `docs/integration.md` append rule; C.9/C.10 wave headers (11b/12b) and the
  C.8 → 12a dependency line;
- sync the stale "Runs in parallel with" headers: B.30:8, C.2:8, C.3:8,
  C.7:8, C.8:8, C.9:8, B.27:8, B.4:8 vs B.5:8 (K-42 list);
- C.10 prompt body: neutral person wording per O4.

**To the owner / reviewer:**
- apply `G.12-live-checks-integration-entries.patch` only after G.10 merges
  (it quotes G.10's `LC-I.G10-1` draft and G.10's filing list; G.10 at
  `wp/G.10-spec-foundation-closure` was still unmerged at run time);
- the skill patches touch `.agents/skills/` — after applying, the
  agent-files hooks re-check the tree (they were green against the patched
  files as generated).

## 9. Re-run (pass 2, 2026-11-03, after `REVIEW-G.12.md`)

Pass 1 returned **NOT MERGED** (two blocking findings: the skill patches
contradicted the merged K-46 decision of `storage-layout.md` §4). All eight
findings are fixed on this branch; `60712b8` and `668fe2a` are untouched.

| Finding | Fix |
|---|---|
| 1 (blocking) | `G.12-takeover-migration-skill.patch` regenerated: the "two guards" bullet now states §4's decision — **replace the entry, never re-key an id** — the serial read at `takeover_confirm` becomes the new entry's unique id and the hub device identifier, every serial-bearing id on disk moves **verbatim**, a mismatched embedded serial is a `takeover_review` finding (never a silent rewrite), host/port/TLS reconfigure keeps `_abort_if_unique_id_mismatch()`. `async_update_entity(new_unique_id=…)` and "never abort" are gone; the skill follows the spec, not C.4's stale prompt wording (G.14's to align, as the review notes) |
| 2 (blocking) | `G.12-ha-integration-dev-skill.patch` regenerated: the reconfigure line reads "§4 owns the list and the decision — replace the entry, never re-key an id — and this skill adds no rule of its own"; the library claims the reviewer verified at `df26724` are unchanged |
| 3 | the seven-id enumeration is dropped from both patches — pointer to `storage-layout.md` §4 only |
| 4 | "cite §2 when it lands" replaced with the landed fact: G.10 closed §2 in `5f4dacc`, three keys, owners B.6/B.7/B.20 |
| 5 | the fabricated `session.stats` contract quote is gone; the pattern cites the real source un-quoted — the `SessionStats` docstring in the library's `contract.py`: public session counters, safe for diagnostics (verified via `git -C ~/github/aioloxone show main:src/aioloxone/contract.py`, library checkout never switched) |
| 6 | QUEUE.md gate line and README.md §3 items sentence both carry "B.22 also library `LC-F.12-5` · B.25 also library `LC-F.12-4`" |
| 7 | the doubled `---` is gone: the new `LC-I.*` section keeps the existing `---` before it, and a `---` before `## Regression sweep` restores the file's one-rule-per-`##` style; README-G.12 now states the apply order vs G.11's `LC-I.G11-*` block (apply **after** any G.11 LIVE-CHECKS changes) |
| 8 (NIT) | `RUN-C.7.md` depends line mirrors QUEUE (B.30 = wave 11a, merged first); `RUN-C.9.md` reads "reads C.4–C.6 (merged after wave 10)" |

`README-G.12.md` §1/§2/§3 changed with the patches (no "re-key path replaces"
wording left). The three regenerated patches are stored hook-stable (running
the eof/trailing-whitespace hooks over the worktree leaves them
byte-identical): content edited on an applied scratch worktree of `main`,
re-diffed with `-U2`, then whitespace-normalized with the hunk headers
adjusted for any dropped trailing-blank context lines.

Apply checks on pristine `main`: all four patches `git apply --check` **ok**
at `4927e31` (when the three skill/LIVE-CHECKS patches were regenerated; G.11
had merged in `6581dd2` since pass 1) and re-confirmed at the final `main`
= `63d0d12`. The live-checks hunk lands after G.11's `LC-I.G11-*` section
(offset +68, verified by a full `git apply` in a scratch clone of `4927e31`).
Package greps re-run clean (§5 table commands). `uv run --frozen prek
run --all-files` green on this worktree — twice, the second run proving the
regenerated patches hook-stable.
