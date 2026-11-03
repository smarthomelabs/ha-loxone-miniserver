# WP-F.8 review — control-platform specs (light, scene, switch, button, select, number, text, cover, climate, fan, valve, lock)

Reviewed: `wp/F.8-spec-platforms-control` @ `094a2b9` (17 commits on `57901fd`).
Reviewer: fixer subagent, 2026-11-03. Merged at `0ddaed719687941a543d7f16c92e7266d30019d6` (this commit's
parent merge) onto `main` @ `3c3a0a3` — note the queue moved while this
review ran: F.6 landed at `acfba34` after the branch was cut, so the test
merge target was current main, not `381c5d7` as the dispatch assumed.

## Findings

1. [SUGGESTION] `climate.md` §1.3 — "floored at the documented 0.5 step" for
   the economy-offset writers: the library records that floor as **its own
   choice** (the document's 0.5 step belongs to other commands — aioloxone
   main `controls/climate.md`, economy-offset write row). Re-word for B.9 via
   F.10; the sign rule itself is correct and matches the library.
2. [SUGGESTION] `scene.md` §1 — mood scenes are created "as soon as the
   controller pushes its mood list" with no mention of the entry option
   `generate_scenes`, which `storage-layout.md` §1 carries over **with its
   meaning** (gate mood-scene creation). B.7 reads both files; F.10 should
   add the one gating sentence to `scene.md` §1 so the wave cannot read the
   push rule as unconditional.
3. [NIT] `LC-F.8-2` has no explicit "Test (owner runs it)" line — acceptable:
   four existing entries omit it for purely observational checks, and the
   order question is settled by the read-only watch. No change needed.
4. [NOTE] Branch-local `foundation.md`/`storage-layout.md` still carried the
   pre-F.7 `(loxone, <…>)` namespace (base `57901fd`). Not an F.8 violation —
   those files are F.7-owned and untouched here — and the merge resolves it:
   the merged tree carries F.7's rewritten namespace, and `scene.md`'s
   `(loxone_miniserver, <uuidAction>)` device line now matches F.7's
   foundation §1.2. Verified on the merged tree.

No [CRITICAL] or [PROBLEM] findings. Package compliance: diff touches exactly
the twelve owned platform files + `LIVE-CHECKS.md` + the report — no code, no
F.7-owned files. All twelve files checked against the package deliverables and
every F.8-tagged finding in `REVIEW-2026-11-02-int-spec.md` (E-41/42/44/45/48/
49/50/51/52/53/54/56/57/58/59/60/61/62/63/64/65/66/67/68/69/70/72/73/74) is
closed with the prescribed fix; E-43/E-46/E-47/E-55 are F.10's and are lodged
in `light.md`/`select.md` as the report claims (verified present). E-71 stays
library-owned; `valve.md` carries the blocking dependency header and B.24 is
told not to start. Every inferred hardware rule carries [I] (or [O]/[R]/[X])
with a live-check id; owner-question defaults Q1/Q2/Q3 applied as bracketed
defaults and each is marked in its file.

## F.7-id alignment (the resume commits) — verified real

- `<uuidAction>/quit`, `/mute`, `/ack-filter-change` used **verbatim** in
  `button.md` §1 and marked "new id, registered", matching
  `storage-layout.md` §3 "New ids" on main line for line.
- `/confirm` (`button.md` §1) and `<uuidAction>-scene` (`scene.md` §2) are
  marked **pending registration**, with B.15 explicitly blocked from shipping
  `/confirm` before it is registered — correct handling of F.7's E-19
  hand-off.
- `valve.md` uses `<uuidAction>/zone<id>`, registered verbatim by F.7.
- `scene.md` §2 device line: `(loxone_miniserver, <uuidAction>)` — matches
  F.7's rewritten foundation §1.2 namespace.
- No `(loxone, <` identifier hits remain in the twelve F.8-owned files
  (remaining hits on the merged tree are only in F.7's README, which main
  already carries).
- `climate.md` cites `climate_auto_mode` and `climate_override_duration`,
  `fan.md` cites `fan_override_duration`, all under `storage-layout.md` §1 —
  the correct section for the new-options table (default 0 / 3600 s / owner
  B.9 / B.10, ADR-constant escape honoured in both files).
- `generate_scenes_delay` stated dead in `scene.md` §3, matching
  `storage-layout.md` §1.
- `switch.md` reason-3 comfort filter matches the library's reason table
  (1 presence, 2 window, 17 load shedding excluded); `override/{comfortId}`
  sits in the library's `override/{modeId}` space.

## LIVE-CHECKS

Exactly `LC-F.8-1..3` added, in a WP-F.8 section, each with Blocking/Owned-by,
Spec pointer, doubt, read-only observation, exact owner-run test (see finding
3), pass/fail and "Result: open". Referenced from the rule lines they gate
(`light.md` §1.1/§6 + needs-evidence table, `switch.md` §2 + needs-evidence
table). Library-owned checks (`LC-A.*`) are cited, never duplicated.

## Re-runs (on the test-merged tree = this merge)

- `grep -n 'p/100|precooling|addMood|autoState' docs/spec/entities/*.md` →
  **nothing** (package grep scope). Repo-wide, the only new hit is
  `WP-F.8.md` itself quoting the dropped rules; every other hit is
  byte-identical to main (research/prompts/review reports and the vendored
  skill table — pre-existing, not F.8-owned).
- `citations.py docs/spec --report-only` (library-main copy of the script;
  shared checkout is on a WIP branch without it) → exit 0, **11 hits, hit set
  identical to main** (all pre-existing "legacy fork"/`PyLoxone` prose; the
  `lock.md`/`valve.md` hits are the two documented legit ones, unchanged on
  both trees).
- `uv run prek run --all-files` → **all hooks Passed** (mypy, ruff, gitleaks,
  agent-files, fast pytest subset).
- Trailers: `git log 57901fd..094a2b9 --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'` → **empty**. Secrets grep over
  the diff → nothing (the one numeric "IP" is the Config version 17.2.8.28).
- Test merge onto current main (`3c3a0a3`, post-F.6): `merge-tree
  --write-tree` → clean, zero conflicts; no docs/spec file both branches
  touched.

## Ids hand-off for F.7 / F.10

- Confirmed registered (F.8 confirms F.7's rows): `/quit`, `/mute`,
  `/ack-filter-change`, `/zone<id>`.
- **Pending registration** (register before the B run builds them):
  `<uuidAction>/confirm` (smoke-alarm confirm button), `<uuidAction>-scene`
  (type-511 pushbutton scene) — add both to `storage-layout.md` §3 "New ids".
- `climate_auto_mode` / `climate_override_duration` / `fan_override_duration`
  are read from F.7's registered options; if B.9/B.10's ADR pins the
  durations as constants, F.10 drops the option rows.

Overall assessment: **approve — MERGED** at `0ddaed719687941a543d7f16c92e7266d30019d6` (merge of `094a2b9`
into `3c3a0a3`).
