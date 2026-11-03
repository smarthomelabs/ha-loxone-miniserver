# WP-F.7 review — spec foundation, identity, storage layout, services and events

| | |
|---|---|
| Branch | `wp/F.7-spec-foundation` @ `76da640` (9 commits on base `57901fd`) |
| Merge base | `57901fd` (main had moved to `6400f8b` — F.1/F.2/F.4/F.5 merged concurrently) |
| Merge commit | `edb5ff2` (`--no-ff` onto `6400f8b`) |
| Reviewer | fixer subagent, 2026-11-03; review skill + `reference/checklist.md`, package `WP-F.7-spec-foundation-identity-takeover.md`, findings source `REVIEW-2026-11-02-int-spec.md` (E-10, E-14…E-26, E-28, E-31…E-33, E-37, E-40, E-65, E-89) |
| Verdict | **approve — merged** |

## What was re-run

| Check | Result |
|---|---|
| `git diff --stat main...wp/F.7-spec-foundation` (files touched) | only the four owned `docs/spec/entities/` files + `docs/rework/reports/WP-F.7.md`. Scope honoured. |
| `LIVE-CHECKS.md` vs main | unchanged (0-line diff) — the package rule "draft in the report, do not file" is honoured; the three drafts are in report §7, correctly marked read-only. |
| `grep -n '(loxone, <' docs/spec/entities/*.md` | one hit, `scene.md:29` — byte-identical on base `57901fd`, in a file F.8 owns; **zero** in the four owned files. Hand-off §8.1 names it. Not introduced here. |
| `grep -n 'last_bell\|/camera'` | no hits. |
| `grep -n 'PARALLEL_UPDATES' foundation.md` | present, §3, with the Q4 rule. |
| citation lint (`wt/aioloxone-main/scripts/provenance/citations.py docs/spec --report-only --root …`, run from the ha checkout) | branch tip **11 hits in 6 files**, main **11 hits in 6 files**, identical hit lists (pre-existing "fork"/`PyLoxone` prose + the stored-title interface row). No new hits. |
| `uv run prek run --cd <F.7 worktree> --all-files` | all 16 hooks passed (ruff, format, mypy --strict, gitleaks, protected files, agent-files sync, fast pytest, …). |
| `git log main..branch --format=%B \| grep -iE 'co-authored-by\|assisted-by\|signed-off-by'` | silent. No AI attribution, no DCO trailer. |
| Report §4 tag-count table vs `grep -o` of the tip files | matches exactly (incl. README's own legend tags). |
| Merge into current main (`git merge-tree`, then the real merge) | conflict-free; no overlap with F.1/F.2/F.4/F.5 churn. |

Note: the environment denies `cd` into `~/github/wt`, so the lint and prek ran from
the shared checkout with `--root`/`--cd` pointing at the F.7 worktree (same
substitution the run report used); results are equivalent — verified the tool
resolves targets correctly by cross-checking the base run.

## Deliverables vs the package — all present

- **E-14** device rule stated once: `(loxone_miniserver, <uuidAction>/<serial>)`,
  in-place rewrite with `async_update_device(new_identifiers=…,
  new_config_entry_id=…)`, foreign identifiers kept, "the tuple must not
  change" explicitly retired (`foundation.md` §1.2, `storage-layout.md` §2/§4).
- **E-15** hub: no MAC/IP with reasons, serial + configuration URL, type-code
  model table with a never-blank fallback.
- **E-16/E-17** unique-id rows: `<contact uuid>-window/-state/-lock` + one
  device per contact; `<sub-control uuidAction>` circuit row, state-uuid form
  gone from both tables.
- **E-18/E-19** new-id table frozen at first release; `-camera`,
  `-last-visitor`, `/last_bell` retired without a trace; one row per kept
  E-19 entity with builder; three candidates explicitly left unspecced.
- **E-21** §8 = five + three lock attributes, eight, no platform may drop one.
- **E-10/E-31/E-32/E-89/E-40** PARALLEL_UPDATES 0/1 with reason; −1 scoped to
  the library's analog value + `LC-F.7-1` [I]; encoding delegated to the
  library (AGENTS rule 3 restored); epochs retagged [I] on `LC-A.12-9` /
  `LC-A.10-4` with `F#21`'s date half open; §1.4 last-applied-area rule with
  owner-wins.
- **E-22 provenance circularity — fixed, the central item.** §3a names its
  provenance per row class (one recorded [O] row, format-derived [D] units,
  everything else [I] → `LC-F.7-2`), states "a table copied out of the
  platform specs would prove nothing", and gates the whole parity chain:
  *"an unrecorded row may not be used to reject a taken-over entity"*, the
  registry dump wins when it lands, `entity_contract.json` is generated from
  the dump, and B.30/C.7 are ordered never to use the platform specs as the
  oracle (hand-off rows B.30/C.7). This is exactly the E-22 fix.
- **E-28** v4 shape: `data` empty, keys in `options`, `null` vs absent
  `unique_id` equivalent, serial found on the hub device identifier or read on
  connect at `takeover_confirm`.
- **E-23/E-65** carried-options table (absent→off, `true` kept), dropped keys
  with reasons incl. `hvac_auto_mode`'s decision, six new options each with
  key, default and owner.
- **E-24/E-25** D11 default on under `legacy_compat`; exact payload tables for
  all four interface events + the per-value rule; internal signals stay
  non-interface.
- **E-26** notifications sensor continues: B.11 builds, C.3 adopts, never
  re-paired with the event entity.
- **E-33** `sync_areas` → `areas` options step owned by B.4; the C.6 alias runs
  that same sync and owns no logic.
- **E-37** settled keys (`firmware_unsupported`, `yaml_config_present` by C.3),
  `auth_failed` dropped with the reauth argument, the three non-user-fixable
  issues demoted to logs/diagnostics, message-centre ids from the library's
  `message_center_issue_id`.

## Evidence tags

Every new or retouched Loxone/legacy-behaviour claim carries [D]/[O]/[R]/[X]/[I]
or is an HA-contract/policy rule per README §How to read; every [I] names its
live check (`LC-F.7-1/2/3`, `LC-R.5a-11`, `LC-R.5a-10`, `F#21` half-open,
library `LC-A.12-9`/`LC-A.10-4`). The §3a table's blanket "[I] unless tagged"
rule is explicit. No legacy file paths or commits; interface strings only.
Report §6's dependency list against unmerged aioloxone F.12 is correct and
honest (names verified against `main`).

## Findings

1. [SUGGESTION] `foundation.md` §1.4: one over-long wrapped sentence ("…leaves
   every area to the owner. The integration never renames…" runs on the same
   line). Cosmetic; whitespace hook passes. F.10 may rewrap.
2. [NIT][PRE-EXISTING] `scene.md:29` keeps `(loxone, <uuidAction>)` (F.8's
   file, identical on base). The package's repo-wide grep cannot go green
   until F.8 fixes it; already hand-off item §8.1.
3. [NIT] The package wording "add a new suffix for … ventilation presence" is
   deliberately deviated from (presence keeps its frozen `<state uuid>`
   identity). The deviation is registered in `storage-layout.md` §3 and report
   §12.2 with a sound reason (a suffix would mint a second identity for one
   reading). Accepted.

None blocking. No secrets, no protocol claims without tags, no scope creep,
no trailers.

## OWNER DECISIONS this merge takes at defaults (reverse any before B/C runs build on it)

- **Q1 Device namespace** — `loxone_miniserver` everywhere; takeover rewrites
  `(loxone, x)` → `(loxone_miniserver, x)` **in place**; frozen part is the
  value, foreign identifiers kept.
- **Q2 Hub MAC** — **no MAC/IP connection**; serial + configuration URL only.
  Reversing this also requires updating the `takeover-migration` skill.
- **Q3 Legacy events for taken-over entries** — **on** (D11): option
  `legacy_compat`, only on takeover entries, one minor release, then a
  deprecation issue and removal.
- **Q4 PARALLEL_UPDATES** — 0 read-only, 1 command; platform packages cite
  `foundation.md` §3.
- **Q5 Statistics-visible changes at takeover** — keep the legacy unit/device
  class/state class for moved entities unless the owner approves a named
  `declared_exceptions` entry (`binary_sensor.presence_to_occupancy`,
  `binary_sensor.info_only_inference`, `sensor.reset_counter_state_class`,
  `button.intercom_output_domain`).
- **E-26 notifications sensor** — continues (B.11 builds, C.3 adopts).
- **E-37 repairs** — `firmware_unsupported` is the spelling; `auth_failed`
  dropped; `yaml_config_present` raised only by C.3 during adoption.
- **`sync_areas`** — gone as a service; becomes the `areas` options step
  (default: create missing areas = yes) owned by B.4.
- **New options** — `climate_auto_mode` (0), `climate_override_duration`
  (3600 s), `fan_override_duration` (3600 s), `areas` (yes),
  `legacy_compat` (on for taken-over), `excluded` (none); `hvac_auto_mode`
  dropped, not silently re-interpreted (owner note goes in `takeover_review`).
- **Live checks to file and run (owner)** — `LC-F.7-1` (genuine −1 on an
  analog stream), `LC-F.7-2` (masked legacy entity-registry export —
  **gates the whole takeover-parity chain**: B.30 must not reject an entity on
  an unrecorded §3a row until it lands), `LC-F.7-3` (one real
  `loxone_event`/`loxone_nfc_auth` payload). Drafts in report §7; all
  read-only. Library `LC-A.12-9`/`LC-A.10-4` gate the epoch rules.
- `F-QUEUE.md` step 3 should tick these once noted.

## Merge mechanics

Merged `wp/F.7-spec-foundation` (`76da640`) with `--no-ff` into a detached
worktree at current main `6400f8b` → merge commit `edb5ff2`; this review
committed on top (this commit). Advancing `main`: `git fetch .
HEAD:refs/heads/main` refuses on this git (main checked out in the shared
checkout, same as the REVIEW-F.5 note). The shared checkout was additionally
dirty from another (likely orphaned) session, so the F.5 `merge --ff-only`
substitution was unsafe too. Landed instead with a compare-and-set ref
update, `git -C <shared> update-ref refs/heads/main e625c7b 6400f8b` — a pure
fast-forward (`6400f8b` is an ancestor of `e625c7b`, verified with
`merge-base --is-ancestor`), touching no working tree or index of any
checkout; fails instead of clobbering if main moved (recreate-retry
semantics). Verified after: `git log --oneline -3 main`. The F.7 branch and
its worktree are left in place. Nothing pushed, tagged or published; no live
device contacted.

MERGED
