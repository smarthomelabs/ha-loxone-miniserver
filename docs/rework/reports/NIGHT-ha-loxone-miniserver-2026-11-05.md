# Night log — ha-loxone-miniserver round I (HA 2026.11), 2026-11-05

Orchestrator for `docs/rework/queue/I-QUEUE.md`: WP-I.1 (align specs and B/C prompts with
Home Assistant 2026.11) and WP-I.2 (move the test toolchain to core's `pytest-homeassistant`),
run in parallel with the queue's run prompt, each reviewed against
`docs/rework/queue/REVIEW-template.md` by a separate reviewer that re-ran the verification.
WP-I.1 **merged** after four review passes and three fix rounds; WP-I.2 **PARKED** — its
dependency does not exist yet — with its branch ready. Base of the queue: `main@a103802`.
Nothing was pushed, tagged, published, opened or commented on; no guard was worked around
(`ALLOW_PROTECTED_EDIT` and `--no-verify` never used, every protected file reached only as a
patch under `docs/provenance/proposed-patches/`, never applied); no live Miniserver or Home
Assistant contact, no `mcp__loxone__*`, no secret in any file, log or commit text; no commit
carries an AI attribution trailer or an agent `Signed-off-by`. Times from `git log`.

| Time | WP | Result | Artifact | Wave |
|---|---|---|---|---|
| ~09:25 | staging | both worktrees + detached library worktrees created; PyPI checked for I.2's dependency | `wt/I.1`, `wt/I.2` | 1 |
| 09:25 | I.1, I.2 | launched as two parallel async workers, each in its own worktree | runs `afd03d6d`, `369183e8` | 1 |
| ~10:00 | I.2 | asked one decision: the `tests/**` rename cannot be committed while the fix lives in protected files | Option A approved: patch + green branch | 1 |
| 10:54 | I.1 | hit the 30-minute async wall with +405 lines uncommitted | resumed `a8c89a7e`, commit-first | 1 |
| 11:24 | I.2 | hit the same wall with 0 commits and its patches still in scratch | resumed `d1ddc57e` | 1 |
| 12:05 | I.1 | done: 27 commits, `docs/rework/reports/WP-I.1.md`, verification re-run at the tip | `wp/I.1-ha-2026-11-alignment@1b3666e` | 1 |
| 12:20 | I.2 | **BLOCKED** (as the package instructs): 4 owner patches + docs + report, branch green under rule 12 | `WP-I.2.md`, `wp/I.2-pytest-homeassistant@bb159d1` | 1 |
| 12:33 | I.1 | review 1: **NOT MERGED** — 3 blockers (dead citation URLs, a false cause in the report, I-D1 contradicting `light.md`) | `REVIEW-I.1.md` on `review/I.1-findings@07675a9` | 1 |
| 12:55 | I.2 | review 1: **PARKED (branch ready)** — 5 non-blocking findings | `REVIEW-I.2.md` on `review/I.2-findings@facae6e` | 1 |
| 13:05 | I.2 | fix round 1 (findings 1-4) | `@c0c3926` | 1 |
| 13:40 | I.2 | review 2: findings 1-4 closed, still **PARKED**; one owner-side nit `P2-1` | `REVIEW-I.2-pass2.md@9a1f1ec` | 1 |
| 13:20-15:18 | I.1 | fix round 1 → **NOT MERGED** again (pass 2, finding 11: option (a) rested on a false claim about the takeover data) → owner ruled option (b) → round 3 → **NOT MERGED** (pass 3, finding 13: evidence filed in `docs/spec/`) → round 4 | `ecf26e4`, `43639bc`, `f0ad76f` | 1 |
| 15:55 | I.1 | pass 4: findings 1-14 closed, **MERGED** `--no-ff` | merge `f8c404c`, `REVIEW-I.1-pass4.md@1d50a74` | 1 |
| 16:00 | queue | merged content re-verified by the orchestrator; staging torn down | `main@1d50a74` | – |

## Repository state at the end

`main` = `1d50a74` (`f8c404c` = the WP-I.1 merge, 59 commits off `a103802`, 27 files,
~+1800/-60). Re-verified in the merged tree: `pytest -q` **134 passed / 25 skipped** (identical
to the `a103802` baseline — no test lost, no new skip), `pytest tests/meta -q` **30 passed**,
`prek run --all-files` 18 hooks with **exit 0**, `mypy` clean on 26 files. That run needed the
documented per-package layout (throw-away `main` worktree beside a detached library-`main`
worktree at `fd545dd`, both removed and pruned afterwards): in the shared checkout the same
command fails with `No module named 'aioloxone.testing.pytest_plugin'`, because its `../aioloxone`
sits on the `wp/A.2-day-wip` branch — finding I-5, not a defect in the merged tree. Shared
checkout clean apart from another lane's untracked `.wt-runbook/`, which was never touched. Branches kept: `wp/I.1-ha-2026-11-alignment` (merged), `wp/I.2-pytest-homeassistant`
(parked, ready), `review/I.1-findings`, `review/I.2-findings`.

## WP-I.1 — what merged, and what it took

Items 1-13 of the package are in: `DeviceInfo` as a dataclass with `UNDEFINED` tested
explicitly, child devices as a documented mechanism, climate `native_*`, repairs tied to the
config entry with `async_refresh_issues`/`async_keep_issue` instead of delete-and-recreate,
`step_id` everywhere plus conditional form fields, entry functions returning `None`,
manifest `categories`, entity naming, camera two-way audio as an optional follow-up, energy
derivation for power-only meters, the `last_states`/`DeviceEntry.config_entries` removals, the
new lifecycle hooks, and Marketplace instead of HACS. New live checks `LC-I.I1-1` and
`LC-I.I1-2`, both open.

Four things are worth carrying into the next round:

1. **Every Home Assistant citation URL on the branch was dead, 47 sites in total.** The house
   style writes blog dates hyphen-separated (`blog/2026-10-13/device-info-class`); both sites
   route on slashes with a trailing slash. The trap is that `curl -L` reports **200** for those
   404s, because the site serves a soft-404 page — which is how the runner concluded the URLs
   were fine and blamed sandbox egress, and how the orchestrator's own first reachability probe
   was fooled too. A reviewer that used `curl -sIL` and byte-level greps caught it. Citation
   checks in this repository must run `curl -s -o /dev/null -w '%{http_code}' <url>` with **no
   `-L` and no `-f`**. `README.md` now states the rule and both traps; `docs/` on `main` holds
   zero hyphen-form blog URLs.
2. **The I-D1 ruling nearly merged on a fabricated fact.** Round 2 put a `LightControllerV2`
   circuit on its own child device and justified it by claiming the legacy takeover data already
   keyed a device on the circuit's own `uuidAction`. The reviewer read the legacy code and the
   legacy project's own entity-name oracle: in both lineages the circuit's device has always been
   the controller's, and the circuit's `uuidAction` was only ever the *entity* unique id. Had it
   merged, `WP-C.3` would have had no defined path for a taken-over circuit — either re-home the
   entity's device (which the takeover contract forbids) or open a `takeover_review` repair for
   every circuit of every taken-over house.
3. **Owner decision I-D1, ruled 2026-11-05 (option b).** A sub-control that rode its parent
   control's device keeps riding it; a `LightControllerV2` circuit gets no device of its own.
   Child devices are reserved for a part that already has its own legacy device with identical
   identifiers, so that the conversion is in place — and **no Loxone part is in that case today**,
   so nothing in this integration is a child device. The create-a-child-and-re-home path is
   recorded as explicitly not taken: it changes a taken-over entity's device, and needs an owner
   device decision, a live check and a tested migration in that order before anyone does it.
   This is the owner's call, taken mid-run, not the agent's inference.
4. **Owner decision I-D2 is still open.** Default: `hubs_protocols.building_automation` +
   `hubs_protocols.smart_home_hubs`, with the platform-category alternative and its consequence
   written up; the manifest edit itself is named as `WP-B.30`'s. Nothing can guess this one —
   it is what a user would look under.

## WP-I.2 — PARKED, branch ready

`pytest-homeassistant` 2026.11.0 **final is not on PyPI**: releases are the `0.1.0`–`0.1.3`
squats plus `2026.11.0b4`/`b5`/`b6`, re-confirmed by both the runner and the reviewer. The
package is blocked exactly as written, and everything it can do without the release is done on
`wp/I.2-pytest-homeassistant@c0c3926`, green under rule 12 as committed (134/25, mypy 26 files,
prek 18 hooks, no protected file on the branch). Four owner patches under
`docs/provenance/proposed-patches/`, sha256 as re-recorded after the fix round:

| patch | sha256 (first 16) | content |
|---|---|---|
| `I.2-imports.patch` | `3bae551e123b4142` | the five `pytest_homeassistant_custom_component` → `pytest_homeassistant` renames, the floor-gate retirement, the non-vacuity docstring |
| `I.2-uv-lock-switch.patch` | `c20a33679dfcdaa0` | phcc out, `pytest-homeassistant==2026.11.0`, redundant `syrupy`/`freezegun` out, `pytest-cov` kept, `-p no:respx`, mypy override, `requirements/ha-min.txt` mirror |
| `I.2-ci-matrix.patch` | `dd5912cad0823f0a` | `min` installs the floor, `beta` installs both packages at the newest matching pre-release, `latest` follows the lock, phcc refusal hoisted above the matrix `case` |
| `I.2-agents-md.patch` | `6661258cd7215e4f` | the AGENTS.md phcc line; the owner then runs `scripts/sync-agent-files.py` |

`WP-I.2.md` §0 and `REVIEW-I.2-pass2.md` (on `review/I.2-findings`) carry the authoritative sha
table and the apply order; pass 1's sha list is superseded. **`P2-1`, owner-side, do it in the
apply commit:** now that the phcc refusal sits before the matrix `case` it guards the synced
venv, not what a row installs — hoist it into a `refuse_phcc()` and call it both before and
after the `case`. And land all four patches **and** the relock together, or every CI row is red
in between. Two facts the docs now state honestly because the reviewer made them: the
`homeassistant==2026.11.0` + plugin `2026.11.0b6` pair used for measurement is **not
installable** (b6 pins `homeassistant==2026.11.0b6`; it needed `--no-deps` in a scratch venv,
which these same docs forbid in CI), and the installable pair today is `b6` + `b6`.

## Process events, so the next round plans for them

- **Four 30-minute async walls and one provider connection error**, across six runs. Every one
  was resumed, never restarted, and no work was lost — but two of them lost *uncommitted* work
  to the wall (I.1 had +405 lines sitting unstaged, I.2 had its patches only in `$TMPDIR`). From
  then on every dispatch said *commit first, then continue*, and that is the rule for the next
  orchestrator: long packages need checkpoint commits, not a final save.
- **A pre-commit refusal is information, not an obstacle.** I.2's first `git commit` of the
  renamed imports was refused by mypy (5 missing stubs) and the fast-pytest hook (no such
  module) because the fix lives in protected files. The compliant answer was the fourth patch,
  not a bypass; the runner asked instead of improvising, which is the behaviour to reward.
- **Display can lie about a diff.** The pass-2 reviewer found that its own diff/grep rendering
  silently rewrote slash-form dates into hyphen form — the same corruption that had muddied
  pass 1. Verdicts after that came from byte-level counts and scripted `curl` runs only.
- **One gate is invisible to `prek` and CI.** The provenance citation lint is not a prek hook
  and CI runs it `--report-only`, which always exits 0. It is the only check that sees
  `docs/spec/` citing the reference project, and it went unrun for two rounds until a reviewer
  ran it by hand — `docs/spec/` findings 1 → 23, then back to the baseline 1. `WP-I.1.md` §13
  records this; whoever restores that gate to a hard check closes the class.
- **One orchestrator error worth recording:** the I.2 lane's scratch worktrees were left
  registered against the shared checkout (`$TMPDIR/wp-i2/ha-patch`, `ha-main`), which the
  reviewer flagged as housekeeping. Removed and pruned; scratch worktrees get removed in the
  same turn that creates them.

## Teardown

`wt/I.1`, `wt/review-I.1`, `wt/review-I.2` and their library worktrees removed and pruned in
both repositories. `wt/I.2/ha-loxone-miniserver` + `wt/I.2/aioloxone` stay, so the parked
switch-over has its tree and venv for the day the release lands. `~/github/wt/aioloxone-main`
(a stale detached tree from the F round, J-4) was left alone — repairing it is the owner's
one-time call. `wp/I.1-ha-2026-11-alignment` can be deleted now that it is merged; that is the
owner's branch to remove.

## Final state

**Round I: 1 of 2 merged, 1 parked on its dependency.** `main` = `1d50a74`: the specs and every
B/C prompt now describe Home Assistant 2026.11 as it actually ships, with one answer per rule,
real citations behind every rule, and the I-D1 device question settled by the owner instead of
inherited as a contradiction by `WP-B.5`. `WP-B.3` is **still not runnable**: it also needs the
library side (`start_updates()` split, `MiniserverHarness`) and the toolchain switch that is
parked here.

**Owner steps**

1. Decide **I-D2** (manifest categories) — default `hubs_protocols.building_automation` +
   `hubs_protocols.smart_home_hubs`, alternative in `docs/spec/entities/README.md`; `WP-B.30`
   applies whichever you pick.
2. Watch for `pytest-homeassistant==2026.11.0` on PyPI. When it appears: apply the four
   `I.2-*.patch` files in the order in `WP-I.2.md`, run `uv lock` in your own tree, apply
   `P2-1`'s three lines to the CI refusal in the same commit, run `scripts/sync-agent-files.py`,
   and record the library `main` sha your `uv lock` ran against in the commit message. Then
   `wp/I.2-pytest-homeassistant` merges and the `min` and `beta` CI rows should turn green.
3. **`LC-I.I1-1`** — after a takeover on the real house, confirm a `LightControllerV2`'s
   circuits land on the controller's device with the controller's area, read-only first. This is
   the unobserved condition under option (b).
4. **`LC-I.I1-2`** — whether an intercom can receive audio back over a stream Home Assistant
   uses; until then two-way audio stays undeclared.
5. Optional hardening: make the provenance citation lint a blocking check (it currently only
   reports), so a `docs/spec/` pointer into the reference tree cannot reach a reviewer again.

Nothing was pushed, tagged, published, or sent upstream; the live Miniserver and Home Assistant
were never contacted; owner patches exist as files only.
