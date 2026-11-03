# WP-G.12: Queue, README, RUN cards and agent-skill patches

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (process docs: `docs/rework/prompts/README.md`, `docs/rework/queue/*.md`; protected files only as patches under `docs/provenance/owner-patches/`) |
| Branch | `wp/G.12-queue-readme-skills` off `main` |
| Depends on | – |
| Must merge before | WP-G.13, WP-G.14 (they follow its README §2 and wave lines) |
| Runs in parallel with | G.10, G.11 (does not touch `docs/spec/` or `WP-*.md` prompt bodies, except the C.8 file rename) |
| Size | S–M (≈ 1 day) |
| Owner | applies the skill and LIVE-CHECKS patches; O4 |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-G.12 -b wp/G.12-queue-readme-skills main
    cd ~/github/wt/ha-loxone-miniserver-G.12

Read first: `AGENTS.md`; `docs/rework/queue/{F-QUEUE,QUEUE}.md`; `docs/rework/prompts/README.md`; this review's K-5, K-6 (gate half), K-7, K-36, K-39–K-45, K-57.

## Deliverables

1. **Gates (K-5, K-7).**
   - QUEUE.md and README §3: before wave 6, G.10, G.12 and G.13 merged; before wave 8, G.11 and G.14 merged.
   - Every library gate names its CG-F12 items "applied to `contract.md` and implemented on library main" (table from G.10's library-dependency list).
   - F-QUEUE: add G.10–G.14; mark F.10 "superseded by G.13/G.14".
2. **Waves (K-42).** 11a B.30, 11b C.7; 12a C.8, 12b C.10; C.9 moves to wave 11 (or its C.4–C.6 input becomes soft); note the B.12 → B.13 order inside wave 8.
3. **README §2 (K-41, K-43).**
   - B.5 is the sole `NEW_SUFFIXES` owner and pre-wires `energy`, `health`, `unsupported`, `value_links` and the media diagnostics under one name (`SCHEMAS`).
   - Delete the "add one line each" and "no scene.txt" rows.
   - Add ownership rows: B.4 creates every option step and key; C.6 owns `takeover/shims.py`; C.4 owns `takeover/issues.py`; per-package strings fragments; an append rule for `docs/integration.md`.
4. **README §4.6 and RUN cards (K-39).**
   - `L=~/github/wt/aioloxone-main/src`.
   - Every card refreshes the pin worktree with `checkout --detach main`.
   - The lock check runs `uv sync --locked` before any relock.
   - RUN-C.10 gets the pin, the standard clean-room paragraph and floor venvs.
   - The RUN-A cards in this repository are deleted (or marked "copy, see library") and say so.
5. **Clean room (K-40).**
   - README:10-11 dead link removed.
   - README:317 names the allowed note files explicitly.
   - The standard clean-room paragraph (README and every RUN card) is reworded to "the legacy checkout and package listed in AGENTS.md" without naming them.
   - Rename the C.8 prompt to `WP-C.8-legacy-bridge-1.2.0.md` (`git mv docs/rework/prompts/WP-C.8-*.md …`) and update README:105, QUEUE.md:81 and RUN-C.8.md:51.
6. **Owner patches (K-18, K-20, K-36, K-45, K-46, K-57).** Under `docs/provenance/owner-patches/G.12-*.patch`:
   - `takeover-migration` skill: options carry-over, the legacy-device-wins collision rule, the alias targets per G.10, the five credential names, all serial-bearing ids;
   - `ha-integration-dev` skill: hub per foundation §1.2, two-phase bootstrap, contract names (`MiniserverSession`, the `StateValue` callback, error hierarchy, library redaction instead of `TO_REDACT`), one replace-or-abort rule;
   - `LIVE-CHECKS.md`: the integration LC entries drafted by F.7, F.9 and G.10, under the O8 prefix;
   - WP-B.1:264 venv line.
   Each patch is verified with `git apply --check` on `main`.

## Owner questions

O4: does C.10 keep named people in its announcement texts [no; neutral wording, names in NOTICE]?

## Rules

- No spec edits, no prompt-body edits beyond the C.8 rename. Protected files only as patches.
- Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by`.

## Verification

    grep -n 'F.10' docs/rework/queue/QUEUE.md docs/rework/prompts/README.md     # only "superseded by G.13/G.14"
    grep -liE 'f[o]rk|py[l]oxone|jo[d]ehli|d26[6]d8e' docs/rework/queue/RUN-*.md docs/rework/prompts/README.md   # nothing
    ls docs/rework/prompts/WP-C.8-*                                            # only the legacy-bridge name
    for p in docs/provenance/owner-patches/G.12-*.patch; do git apply --check "$p"; done
    uv run prek run --all-files

## Report

Gate and wave table before and after, the patch list with apply checks, and the owner question.
