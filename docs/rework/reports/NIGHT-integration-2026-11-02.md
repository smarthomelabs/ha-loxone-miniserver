# Night log — integration queue (ha-loxone-miniserver), 2026-11-02

Plan change: the project is in a clean-room rewrite (`WP-R-clean-room-rewrite.md`,
owner-held, library repo). This orchestrator runs **R.5 only** (this repo), in
two runs: R.5a entity behaviour spec (spec team), R.5b prompt/repo amendments
(after R.5a merges). **B.3 and every later B/C package are halted** until R.5
is merged and the owner has installed the clean-room deny profile; the A.7
poller was stopped (SIGTERM, confirmed) and nothing dispatches B/C work.
Nothing is pushed — the owner pushes; the 2026-11-01 full-path push was an
orchestrator mistake recorded in WP-R §7.2 and is not repeated.

| Time | Package | Result | Artifact | Wave |
|---|---|---|---|---|
| 14:40 | — | session start; main `c9df26a` (B.1 `077ee9b`, B.2 `68e6d4a`); library main `6e41f54` (R.1 not merged: no `docs/spec/`/`docs/provenance/`); A.7 poller killed; B/C queue frozen | this file | R.5 |
| 14:42 | R.5a | run dispatched: fresh runner, worktree `~/github/wt/ha-loxone-miniserver-R.5a`, branch `wp/R.5a-entity-spec`; spec-team scope (may read fork `d266d8e`), writes `docs/spec/entities/*.md` only + live-check entries | — | R.5 |
| 15:14 | R.5a | run reported: 13 commits, 29 files +3742 — 24 spec files (20 platforms + `storage-layout.md` + `services-and-events.md` + README), 15 `LC-R.5a-*` entries (6 blocking), 15 open [I] rules, report §4 lists 10 owner-only decisions; runner claims 78/24 green, prek 16/16; **flagged for review**: runner trimmed trailing whitespace in `docs/rework/prompts/WP-A.1*`/`WP-B.15*` (prek was red) — out of the spec-team write scope, reviewer must adjudicate | `docs/rework/reports/WP-R.5a.md` on branch | R.5 |
| 15:15 | R.5a | review dispatched (REVIEW-template + spec-gate checks: no code/identifiers, rule sourcing, [I]/LC consistency, redaction; shared checkout is clean on main so the template's in-place merge path is allowed; **no push** — owner pushes) | — | R.5 |
| 15:40 | R.5a | **NOT MERGED (1st pass)** — 18 findings, 5 blocking: five frozen takeover rows wrong (traffic ids `‑traffic_inbound/_outbound`; notifications/weather frozen rows; subcontrols default vs `light.md`; valve zone numbering vs `currentZone`/`select/0`) and `foundation.md` §7 restates a legacy decoder docstring (coined “the number rule”) untagged; 7 fix + 6 nit; whitespace-trim ruling **accepted** (proved preexisting, hygiene not scope violation); all verification green (prek 16/16) | `docs/rework/reports/REVIEW-R.5a.md` on `review/R.5a-findings` (`8425b93`, ff-onto branch) | R.5 |
| 15:41 | R.5a | re-run dispatched (one-shot per protocol): same branch/worktree, ff-merge the findings commit, fix all findings, add commits (no rewrite); second NOT MERGED parks R.5a | — | R.5 |
| 16:20 | R.5a | re-run reported: 12 additive commits, all 18 findings fixed (3 new LC rows 16–18, counts 18 [I]/8 blocking; also fixed a wrong traffic-id string in `sensor.md` the review had missed; shingle scan now 0 runs ≥ 9 words; CW16 pp. 22–23 still needs a human eye); two R.5b follow-ups left untouched as instructed; all verification green (prek 16/16, 78/24, 100 %) | branch `wp/R.5a-entity-spec`, report §§8–9 | R.5 |
| 16:21 | R.5a | second-pass review dispatched — merge or park (protocol: second NOT MERGED is final) | — | R.5 |
| 17:05 | R.5a | **MERGED** (2nd pass) — merge `c01660c` (29 commits, +4348/−3), review report `fbb71be` on `main`; all 18 first-pass fixes verified by re-derivation; clean-room gate green (0 shared-wording runs ≥ 9 words); CW16 weather pages machine-checked (human eye item closed); 10 new NON-blocking findings F1–F10 (F1 `loxone_climate` bus event exists upstream — must fix `services-and-events.md` §2 before C.6; F2 `switch.md` SF17 pages; F3–F10 citations/wording) | `docs/rework/reports/REVIEW-R.5a-pass2.md` | R.5a done |
| 17:06 | R.5b | run dispatched: worktree `~/github/wt/ha-loxone-miniserver-R.5b`, branch `wp/R.5b-prompt-amendments`; scope: B.3–B.30/C.1–C.9 prompts+RUN files → Specification sources, clean-room rules, N2/N6, C.1/C.3/C.6 interoperability wording, LIVE-CHECKS F# restatement, NOTICE + guard (§7.2) owner patches under `docs/provenance/owner-patches/` (not applied), CI report-only provenance gate (library R.1 merged `5909b56`); carry-overs B.5:157 frozen ids fixed | — | R.5 |
| 18:10 | R.5b | run reported: 9 commits — 37 prompts + 37 RUN cards amended (fork-port sections → Specification sources, clean-room rule, private-origin/never-push truth, N2/N6/B.5-ids/C-interop fixes, C.8 rewritten with bridge exception), LIVE-CHECKS 29 F# rows restated (0 `Fork code:`), NOTICE + guard §7.2 drafted as unapplied owner patches + 25-case evidence script, report-only CI provenance job, CHANGELOG; all verification green (78/24, prek 16/16, patches `git apply --check` clean, guard cases 7→0); **deviations for review**: guard patch ships deny-all with commented §7.2 flip (AGENTS.md rule 10 protected); `WP-C.8` filename kept (link stability); C.10 untouched (out of scope); duplicate F#17 rows kept; runner edited via Python helpers inside main checkout `.git/` (claims removed) — reviewer must verify no residue | `docs/rework/reports/WP-R.5b.md` on branch | R.5 |
| 18:11 | R.5b | review dispatched | — | R.5 |
| 19:00 | R.5b | **NOT MERGED (1st pass)** — 1 blocking: `WP-B.10-fan.md:95` still asserts the library ships `set_timer()`/`automatic()` (it ships `command_timer`/`command_automatic`; contradicts the same file's new N6 rule); 9 findings total. Adjudications: guard deny-all deviation **upheld** (§7.2 flip ships as commented one-edit tied to an AGENTS.md change); `ci.yaml` in-place edit = protected-file ratification question for the owner (advisory guard lists workflows, binding hook does not). `.git/` helper claim verified: no residue. Review on branch as `3391fd7` | `docs/rework/reports/REVIEW-R.5b.md` | R.5 |
| 19:01 | R.5b | re-run dispatched (one-shot): fix F1 + F3 false claim + cheap nits; second NOT MERGED parks R.5b | — | R.5 |
| 19:40 | R.5b | re-run reported (first attempt died on an HTTP 502 without commits; re-dispatched clean): 5 commits to `a64be6c` — F1 fixed verbatim (`WP-B.10:95` → `command_timer`/`command_preset`/`command_automatic`, library facts re-derived), F3 truthful (enforcement → B.16/C.6), F4–F7 mechanical fixes, F8 named follow-up #11, F2 kept for owner ratification, F9 skipped as prompt-author judgement; verification green | branch tip `a64be6c`, report §10 | R.5 |
| 19:41 | R.5b | second-pass review dispatched — merge or park | — | R.5 |

Frozen: B.3…B.30, C.1…C.9 (blocked on R.5 merge + owner deny profile; B.3
additionally on library A.7). Carried follow-ups unchanged (B.30: short MDI
names in `tests/quality_scale/rulefile.py`; `docs/integration.md` platform WP
numbering off by one).
