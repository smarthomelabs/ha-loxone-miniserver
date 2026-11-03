# REVIEW-G.12 — queue gates, README ownership, RUN-card hygiene, skill patches

- Branch: `wp/G.12-queue-readme-skills`, five commits `d168f13..60712b8` off `main` at `894fd6c`.
- Reviewed 2026-11-03 against the package prompt
  `docs/rework/prompts/WP-G.12-queue-readme-skills-owner-patches.md`, findings K-5, K-6 (gate half), K-7,
  K-39…K-46, K-53, K-57 (`docs/rework/reports/REVIEW-2026-11-03-int-spec.md`) and the **merged** G.10
  spec (`5f4dacc`) plus the library at its `main` (`df26724`, read with `--git-dir`, never checked out).
- `main` moved twice during the review (`ddc2577` → `8ffd1af`, night-log rows only); every check below was
  re-run against `8ffd1af`.

**Verdict: request changes — NOT MERGED.** One blocking class: two of the four owner patches state the
opposite of the merged K-46 decision on serial-bearing ids. Everything in-tree is mergeable as it stands
(clean text merge, all hooks green); the fix is confined to the two skill patches.

## 1. Findings

1. **[PROBLEM]** `docs/provenance/owner-patches/G.12-takeover-migration-skill.patch:35-44` (the
   `SKILL.md` "two guards" hunk) — on "Miniserver replaced" it instructs **"replace (re-key), never
   abort"** and to rewrite **every serial-bearing unique id** with
   `er.async_update_entity(entity_id, new_unique_id=...)`. The merged spec decides the opposite, in the
   very section the patch cites: `docs/spec/entities/storage-layout.md:437` "**Decision: replace the
   entry, never re-key an id.**" and `:441-442` "An id whose embedded serial disagrees with the live one
   (a swapped device behind the same host) is a `takeover_review` finding, never a silent rewrite …
   rewriting ids would break exactly the history the takeover exists to keep" (WP-G.10 K-46, closed in
   `5f4dacc`; `docs/rework/reports/WP-G.10.md:31`, `docs/rework/reports/REVIEW-G.10.md:16`). K-45 exists
   because the skills contradicted the specs, and its fix is "owner patches (G.12)"; this hunk keeps the
   contradiction and widens it (three ids → seven id patterns, plus "never abort"). Implemented, it
   silently rewrites unique ids and drops the `takeover_review` branch — the history-loss branch §4 was
   written to close.
   **Fix:** rewrite the bullet to §4's decision — the takeover adopts the disabled legacy entry with an
   entry of its own, the serial read at `takeover_confirm` becomes that entry's unique id and the hub
   identifier, every id on disk moves **verbatim**; a serial mismatch is a `takeover_review` finding;
   host/port/TLS reconfigure keeps `_abort_if_unique_id_mismatch()`. `WP-C.4-finish-rollback-rekey.md:139-141`
   still says "then re-key as above" — that prompt is G.14's to align (or the owner re-adjudicates K-46 in
   the spec); the skill follows the spec either way, it does not pre-empt it.
2. **[PROBLEM]** `docs/provenance/owner-patches/G.12-ha-integration-dev-skill.patch:19` (`SKILL.md`
   reconfigure line) — same contradiction: "a taken-over entry whose Miniserver was replaced **re-keys all
   serial-bearing ids** instead of aborting (that skill and `storage-layout.md` §4 own the list and the
   decision …)". §4's decision is *never re-key*. **Fix:** "… §4 owns the list and the decision — replace
   the entry, never re-key an id; this skill adds no rule of its own." `README-G.12.md` §1/§2 ("the
   takeover-migration **re-key** path replaces") changes with it.
3. **[SUGGESTION]** `G.12-takeover-migration-skill.patch:39-43` — the hunk enumerates all seven
   serial-bearing id patterns and then, one sentence later, says the skill "must not carry a second copy
   that can drift". **Fix:** keep the pointer to `storage-layout.md` §4 only, drop the enumeration.
4. **[SUGGESTION]** `G.12-takeover-migration-skill.patch:15` — "The final per-key names and owners are
   G.10's to close — cite §2 when it lands." G.10 merged with `5f4dacc`; `storage-layout.md:84-104`
   already carries the carry-over table (`generate_lightcontroller_subcontrols`, `generate_scenes`,
   `alarm_code_format`) with owners. **Fix:** cite §2 as landed; drop the pending hedge.
5. **[SUGGESTION]** `G.12-ha-integration-dev-skill.patch:134` — attributes a quote to the contract:
   `session.stats (contract: "public counters ... never secrets")`. No such wording exists; the real
   source is the `SessionStats` docstring in the library's `src/aioloxone/contract.py:431` — "Public
   session counters, safe for diagnostics" — and `docs/contract.md` has no `stats` row at all. The
   substance is right, the quotation is not. **Fix:** cite the docstring, un-quoted.
6. **[SUGGESTION]** `docs/rework/queue/QUEUE.md:92` and `docs/rework/prompts/README.md:225-226` drop the
   live-check half of K-7's per-package gate (`REVIEW-2026-11-03-int-spec.md:107` "B.22: CG-F12-3 **and
   LC-F.12-5**", `:109` "B.25: CG-F12-7 **and LC-F.12-4**"). G.13/G.14 copy these lines into "Depends on"
   verbatim (report §8), so the evidence gate is lost downstream. **Fix:** append
   "· B.22 also library `LC-F.12-5` · B.25 also library `LC-F.12-4`" to both lines.
7. **[SUGGESTION]** `G.12-live-checks-integration-entries.patch:57` adds a `---` immediately after the
   file's existing `---`, giving a doubled rule before `## Filed from other packages' reports …` (verified
   by applying the patch in a scratch worktree). G.11's first pass carries the same shape as a review
   finding (`NIGHT-ha-loxone-miniserver-2026-11-03.md`, 21:14: the appended block "inserts a second `##`
   section … keep `---` separation"). **Fix:** drop the added `---`, and add to `README-G.12.md`'s
   prerequisite note that this block appends at the same point as G.11's `LC-I.G11-*` section — apply
   before the G.11 re-run merges, or refresh that hunk's context.
8. **[NIT]** `docs/rework/queue/RUN-C.7.md:3` and `RUN-C.9.md:3` say `wave 11b` but their depends lines
   lose what `docs/rework/queue/QUEUE.md:77-78` now says (C.7 needs **11a merged**; C.9 *reads* C.4–C.6,
   merged after wave 10) — the whole point of the split. **Fix:** mirror those two lines into the cards,
   as `RUN-B.13.md` does.

## 2. Re-runs (scratch worktrees only; the shared checkout's tree was never written)

| Check | Result |
|---|---|
| `git diff 894fd6c...60712b8 --stat` scope | 66 files: process docs, RUN cards, the four patches, the report. **No `docs/spec/`**, no prompt bodies (only the `git mv` of the C.8 prompt), no protected files (`protected files` hook passed) |
| Gates (K-5, K-7) | `QUEUE.md:91-92`: before wave 6 = G.1, G.10, G.12, G.13; before wave 8 = G.11, G.14; both word the library gate "applied to `contract.md` and implemented on library `main`"; README §3 agrees; per-package CG-F12 items match `foundation.md` §11 (gap: finding 6). Adding G.1 to the wave-6 gate is a justified deviation (G-QUEUE's before-B.3 set) |
| F-QUEUE supersession | section added; F.10 → G.13/G.14; wave list matches `G-QUEUE.md:18-26` |
| Waves 11a/11b/12a/12b, C.9 → 11b, B.12 before B.13 | `QUEUE.md:77-81`, `README.md:204-215`; C.9's input satisfied by real ordering — report §3's reasoning accepted |
| README §2 (K-41, K-43) | sole `NEW_SUFFIXES` owner + pointer to §3 "New ids" (`storage-layout.md:218`), "no scene.txt" row gone, one `SCHEMAS` name incl. `media_diagnostics`, B.4 owns every option step/key, `shims.py`→C.6, `issues.py`→C.4, one strings fragment per package, `docs/integration.md` append rule, `const.py` B.4∥B.5 ordered |
| §4.1 pin + lock order | refresh `checkout --detach main`, then `uv sync --locked` **before** `uv lock && uv sync`; ordering verified in all 39 cards that carry it (B.1/B.2 carry only the lock check; C.8 has no pin by design) |
| §4.6 floor venv | `L=~/github/wt/aioloxone-main/src`; venv path deferred to `docs/development.md`; below-floor reported as skipped, never run from another checkout |
| Clean-room de-naming (K-40) | dead link gone; the 18-file [R] list matches the real notes folder exactly (excluded there: `HANDOFF.md`, `pyloxone-gaps.md`, `upstream-proposal.md`, `README.md`, `live/`); C.8 prompt renamed and `README.md:104`, `QUEUE.md:80`, `RUN-C.8.md:52` point at the new name; `ls docs/rework/prompts/WP-C.8-*` → one name |
| Package greps | `grep -n 'F\.10' QUEUE.md README.md` → only the supersession sentence (`QUEUE.md:103-104`); forbidden-word grep over `RUN-*.md` + README → nothing; the only added lines carrying a legacy name are the [R] folder path (sanctioned evidence pointer) and one rename note in the report (prose history, as the existing reports do) |
| RUN-A cards | 16 cards marked "Copy, see library"; `RUN-A.1`, `RUN-A.8`, `RUN-A.16` verified present at `aioloxone:docs/rework/queue/` on `main` (library checkout never switched) |
| RUN-C.10 | pin block + standard clean-room paragraph + O4 neutral-person wording + floor-venv row |
| Library claims in the skill patches | verified at `aioloxone` `main`: `MiniserverSession` is the only session type (`contract.py:24`, `__init__.py:86`); `subscribe(uuid, cb: [StateValue])`; `StateValue(value, ts, confirmed)`; `snapshot()` exists and `start_updates()` does not (CG-F12-1 pending — the snippet is commented out); `LoxoneLockedError(LoxoneCommandError)` and `LoxoneTimeoutError(LoxoneConnectionError)`, so the except order is right; `LoxoneLockedError` → `ServiceValidationError` (`contract.md:171`); no `client.diagnostics()`; no `aioloxone.redaction` yet and the named module matches CG-F12-9 (`WP-F.12.md:299`); SR-7.1 = five names (`structure.md:796-810`) |
| Spec-decision alignment in the patches | **O1** hub without MAC/IP ✓ `foundation.md` §1.2; **O5** `refresh_token` no-op + scanner finding ✓ `services-and-events.md` §1; alias targets (`reload` → entry reload, `sync_areas` → area pass honouring `create_areas`) ✓ §1; legacy device wins ✓ §4:424; options carry-over ✓ §2:84-104; five credential names ✓; **serial-bearing ids ✗ → findings 1-2** |
| `uv run --frozen prek -C <branch worktree> run --all-files` | **16 hooks Passed** (yaml/json/toml/symlinks/large/private-key/eof/ws, ruff check+format, gitleaks, mypy --strict, protected files, agent-files sync + meta, pytest fast) |
| Trailers | `git log 894fd6c..60712b8 --format=%B \| grep -iE 'co-authored-by\|assisted-by\|signed-off-by'` → nothing |
| Secrets | no serial, MAC, IP, token or capture path added; the only absolute local path in the diff is a *removed* line inside the B.1 patch |
| Merge test | `git merge-tree` of `main` (`8ffd1af`) with `60712b8` → 0 conflict markers; zero file overlap between `894fd6c..main` and the branch (text merge clean; the semantic conflict is finding 1) |

## 3. Owner patches — apply checks against current `main` (`8ffd1af`)

Merge-as-files; nothing was applied to the repository. Checked in scratch worktrees of `main`.

| Patch | at `ddc2577` | at `8ffd1af` (current) | on `wp/G.11-spec-platforms-realign` | Content verdict |
|---|---|---|---|---|
| `G.12-takeover-migration-skill.patch` | ok | **ok** | n/a | options carry-over ✓, legacy-device-wins ✓, alias targets + O5 ✓, five SR-7.1 names ✓, **serial-bearing-id decision ✗ (finding 1)** |
| `G.12-ha-integration-dev-skill.patch` | ok | **ok** | n/a | hub without MAC/IP ✓ O1; two-phase bootstrap with `snapshot()` seeding ✓; contract names and except order ✓; library redaction over `TO_REDACT` ✓; **replace-or-abort wording ✗ (finding 2)**; stats quote (finding 5) |
| `G.12-live-checks-integration-entries.patch` | ok | **ok** | **ok** — applies cleanly and lands after G.11's `LC-I.G11-*` section | renames `LC-B.1-1`, `LC-F.8-1…3` → `LC-I.*`; retires `LC-I.F7-1` into library `LC-F.10-4` (exists, `aioloxone:LIVE-CHECKS.md:2055`); files `LC-I.F7-2/3` and `LC-I.F9-1…6` content-faithfully from the F.7/F.9 drafts, with the K-14 legacy-`entry_id` note added and the redaction list corrected to five names; `LC-I.G10-1` **verbatim equal to the merged `WP-G.10.md` §4 text** — the report's G.10 prerequisite is satisfied (G.10 merged in `5f4dacc`); doubled `---` (finding 7) |
| `G.12-wp-b1-venv-line.patch` | ok | **ok** | n/a | removes the legacy-checkout venv line and the legacy-named cache path (K-57), consistent with README §4.6 |

Apply order among the four is free (disjoint files).

## 4. Owner question O4

Answer taken: **no** — no named people in C.10's announcement texts, neutral wording, names only in the
private NOTICE thread. `RUN-C.10.md:66-72` states it and hands the prompt body to G.14 ✓ accepted.

## 5. Non-vacuity of the package's own greps

Accepted as argued: before the fixes `RUN-C.10.md`/`RUN-C.8.md` matched the forbidden-word grep and
`QUEUE.md:91` carried the F.10 gate; both greps are clean now and still match at `894fd6c`, so they
discriminate.

## 6. Fix list before re-review

1. Findings 1-2 (blocking): re-word the serial-bearing-id rule in both skill patches to §4's decision, and
   move C.4's re-key wording into G.14/spec work instead of encoding it in a skill.
2. Findings 3-7: pointer-only id list, the "when it lands" hedge, the stats quote, the two missing
   `LC-F.12-4`/`LC-F.12-5` gate references, the doubled `---` plus the prerequisite note.
3. Optional: finding 8 (card depends lines).
4. Re-run `uv run prek run --all-files` on the branch and restate the patch table against the then-current
   `main`.

NOT MERGED
