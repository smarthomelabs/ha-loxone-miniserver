# REVIEW-G.11-pass2 — platform specs realigned with the library — MERGED

Second pass over `wp/G.11-spec-platforms-realign` at `69c1a9b` (fix commit on
top of the pass-1 review commit `9f265d2` and the original `96b8ea8`), against
`REVIEW-G.11.md` (pass 1) and the package `WP-G.11.md` (with its new §6 re-run
section). Verified on a fresh `git worktree add --detach` of `69c1a9b` (the
stale first-pass temp worktree at the branch tip was never read).
Merged observed-main `b9d2c3c` → merge commit `6581dd2`.

## 1. Pass-1 findings → fix verification

| # | Pass-1 finding | Fix at `69c1a9b` | Verdict |
|---|---|---|---|
| 1 | [MAJOR] K-36 LC-id renames not carried — live `LC-F.7-2`/`LC-F.9-1…6` citations in the four platform files | All renamed 1:1: `grep -o` census at `69c1a9b` — `LC-I.F7-2` ×8, `LC-I.F9-1` ×2, `F9-2` ×2, `F9-3` ×2, `F9-4` ×2, `F9-5` ×3, `F9-6` ×2 = **21**, per file `sensor.md` 13, `binary_sensor.md` 5, `media_player.md` 2, `alarm_control_panel.md` 1 — identical id multiset to `96b8ea8`'s `LC-F.*` occurrences (8/2/2/2/2/3/2). `grep -n 'LC-F\.7\|LC-F\.9' docs/spec/entities/*.md` → hits **only** in the four G.10-owned files (`foundation.md` 4, `README.md` 3, `services-and-events.md` 3, `storage-layout.md` 6 lines), zero in every platform file. `LC-F.7-3` stays in `services-and-events.md` (G.10's), as pass 1 directed | **fixed** |
| 2 | [MAJOR] dangling citation of the deleted `presence_to_occupancy` §3a row | §3 rewritten to the decision itself, citing the **merged** `storage-layout.md` §3a sticky-columns rule (owner decision Q5 — rule text re-read at `main`: "Statistics columns are sticky … unless the owner approves a `declared_exceptions` entry", and the §3a exceptions table at `main` carries no `presence_to_occupancy` row). The new sentence states the row "**not in** `storage-layout.md` §3a — the row was removed and the exception retired by the ids owner": that is a reference to an **absence**, consistent with merged `main`, not a citation of a row that exists — exactly the pass-1 mandated rewrite ("rewrite the sentence to the decision itself"). Trailing `LC-F.7-2` renamed with the rest | **fixed** |
| 3 | [NIT] "out of the library's public surface" overclaim | Rewritten: sentinel "retired by that spec, with the interface regeneration pending the library's WP-F.12 public-API row — the shipped interface file still exports the sentinel and `analog_value` still maps −1 to 'no reading' until that row lands". Re-verified against library `main` (`df26724`): `docs/provenance/interface/aioloxone/controls/inputs.pyi:7,9` still export `LOXONE_ERROR_VALUE`; `src/aioloxone/controls/inputs.py:93,265` still map −1 → no reading. Claim now exactly true. Package sentinel grep (`DENIED_NFC_TYPES\|STREAM_NAMES\|command_play\|LOXONE_ERROR_VALUE`) still hits only `foundation.md:221` (G.10's file) | **fixed** |
| 4 | [NIT] `LC-I.G11-1`/`LC-I.G11-2` missing `**Why it matters:**` | Both lines present, sibling style, content correct (economy-offset sign; no-op heat/cool write) | **fixed** |

**21-vs-22 census adjudication:** the re-run's arithmetic is right and
pass 1's "22" was off by one. A `grep -o` occurrence census over the four
files at `96b8ea8` counts **21** (5 + 13 + 2 + 1), and pass 1's own enumerated
line list contains exactly 21 lines with no line carrying two ids. The fix
commit renamed exactly those 21.

**Presence grep note:** `grep -rn presence_to_occupancy docs/spec/entities/`
at `69c1a9b` hits `binary_sensor.md:82` (the rewritten decision sentence,
which must name the refused row to record the refusal) and
`storage-layout.md:345` (G.10-owned file, branch-base version; the merge takes
`main`, where the grep is **zero**). Post-merge tree: the only remaining hit
is `binary_sensor.md:82`.

## 2. Re-runs (second-pass reviewer, fresh detached worktrees)

| Check | Result |
|---|---|
| Write scope `894fd6c..69c1a9b` | 20 platform files + `LIVE-CHECKS.md` + two report files; **none** of the four G.10 files (pass 1's prose said "19 platform files" — the directory has 20 non-G.10 entity files and the branch touched all 20; wording nit in both reports, the zero-hit claim itself verified over all 20) |
| LC-id greps (§1 row 1 above) | pass |
| `presence_to_occupancy` vs merged §3a (§1 row 2 above) | pass |
| sentinel wording vs library stub (§1 row 3 above) | pass |
| `grep 'F\.10'` | 3 hits, all G.10 base-tree files (`README.md:79`, `storage-layout.md:235/:244`) — zero platform hits, matches pass 1 |
| `` grep "`mode` state" select.md cover.md `` | 2 hits, both "never read" |
| `grep -niE 'f[o]rk\|older project'` | 2 hits, `storage-layout.md:68/:394` only (G.10, branch base) |
| LIVE-CHECKS.md diff `894fd6c...69c1a9b` | exactly three changes: `LC-R.5a-17` → dated **retired** result transferring the plan to library `LC-F.12-1`; `LC-I.G11-1` (Blocking: no, read-only first) and `LC-I.G11-2` (Blocking: yes, app-reference first) with the Why lines. Nothing else |
| citation lint (library-`main` `scripts/provenance/citations.py` copied via `git show`, repo venv python, `--report-only`, tree as root) | branch `69c1a9b` **3 hits / 1 file** (`storage-layout.md` 17/68/394) = pass 1's number; baseline `894fd6c` **7 / 3**; strict subset, **no new hits**. Merged tree **1 / 1** (`storage-layout.md:17` — the `PyLoxone (<host>)` legacy-title literal), better than baseline |
| `uv run --frozen prek run --all-files` on `69c1a9b` | **all 16 hooks Passed** (gitleaks, protected files, fast pytest subset incl.) |
| Trailers `git log 894fd6c..69c1a9b --format=%B` | empty |
| Secrets grep over the diff | clean — all matches prose (mood-token wording, `NfcHistoryType` names, "no password … ever an attribute"); no IPs/MACs/serials/tokens |
| Library spot-check table (pass-1 §5) | **stands un-re-run by design** (pass-1 §8): all 16 groups verified at `96b8ea8`; `69c1a9b` changes only LC ids, the two prose passages and the two LC entries — none of the table's cited claims, and the one table row touched by the re-run (finding 3's sentinel row) re-verified above at library `main` `df26724` |
| Test-merge onto current `main` (`b9d2c3c`, several night-log/review commits since pass 1) | **automatic merge clean**; file-overlap check `894fd6c..main` × `894fd6c..69c1a9b` = **zero** files; `main` moved only the four G.10 files in `docs/spec/entities` (never `LIVE-CHECKS.md`) — no semantic conflict: the merged §3a already carries the sticky rule the rewritten passage cites, and G.10's files on `main` already carry the `LC-I.F7-2` ids the platform renames point at (post-merge grep: no live `LC-F.7-*`/`LC-F.9-*` citation anywhere; the two `README.md` hits describe the collision itself) |

## 3. Merge

Merged at observed `main` = `b9d2c3c` via `git merge --no-ff
wp/G.11-spec-platforms-realign` in a fresh detached worktree → merge commit
**`6581dd2`**, landed on `refs/heads/main` with a compare-and-set
(`update-ref refs/heads/main <tip> b9d2c3c`) after
`merge-base --is-ancestor`; this report is the commit on top. Branch
`wp/G.11-spec-platforms-realign` kept.

Open follow-ups unchanged from pass 1 §7 (owner LC patch: file `LC-I.F7-2/3`,
`LC-I.F9-1…6`, `LC-I.G10-1`, `LC-I.G11-1/2` and restate the README census;
library lanes: audio verbs, mood-token pin, probe-result type, `irrigation.pyi`).

**MERGED** — merge commit `6581dd2`, tip after this report on `main`.
