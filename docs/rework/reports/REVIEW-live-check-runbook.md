# Review: `docs/live-check-runbook` — owner live-check runbook

- Reviewed commit: `74a09b6` (`docs: add the owner live-check runbook`, single
  commit, single file `docs/live-checks/owner-runbook.md`, 1520 insertions)
- Base at review: `main` at `def3952` (branch was cut at `44e1899`;
  `LIVE-CHECKS.md` and `docs/spec/entities/foundation.md` are byte-identical
  between `44e1899` and `def3952`, so every line-number citation and spec
  reference in the runbook is still valid at the merge base — checked with
  `git diff --stat 44e1899 main -- LIVE-CHECKS.md docs/spec/entities/foundation.md`).
- Merged as `ba4fdd7` (merge commit), report committed on top; landed on
  `refs/heads/main` via compare-and-swap against the observed `def3952`.
- Verdict: **merged** (approve). All findings below are NIT/SUGGESTION level;
  none blocks.

## 1. Coverage — two-way diff against `LIVE-CHECKS.md`

Independent open-entry list built from `LIVE-CHECKS.md` (all `###` entry
blocks whose `**Result:**` is open, minus retired rows), not from the
runner's summary:

| Family | Open entries found | Runbook sections | Diff |
|---|---|---|---|
| `F#` | 24 (incl. both `F#17` rows, sensor and intercom) | 24 | none |
| `LC-R.5a-*` | 17 open of 18 (`LC-R.5a-17` retired 2026-11-03) | 17 | none |
| `LC-I.*` | 15 open of 16 (`LC-I.F7-1` retired) | 15 | none |
| Regression sweep | 9 rows (`#475`, `#491`, `#514`, `#486/#457/#487`, `#413`, `#501`, `#512`, `#402`, `#466`) | 9 | none |
| **Total open** | **56** | **56 + 9 sweep = 65 sections** | — |

Programmatic section extraction (`## ` headings per part): Part 1 = 14,
Part 2 = 42, Part 3 = 9 → 65. No duplicate headings; the two `F#17` rows are
disambiguated as `## F#17 sensor` / `## F#17 intercom`, matching the
`LIVE-CHECKS.md:8-9` two-rows-same-number rule. Missing-in-runbook: none.
Extra-in-runbook: none. Appendix lists only retired/resolved-closed rows:
`LC-R.5a-17`, `LC-I.F7-1` (retired, "do not run") and the five settled runs
(`F#1`, `F#2`, `F#3`, `F#27`, Gen 1 baseline sweep), plus the correct note
that `F#22` itself stays open (its 2026-09-10 INCONCLUSIVE attempt is
evidence, not closure) and the correctly-not-ported protocol rows
(`F#8`–`F#12`, `F#15`, `F#20`).

## 2. Blocking order and gating

The 14 Part 1 sections match the source's own blocking marks exactly
(set-difference empty, computed from each entry's `**Blocking:** yes` field,
plus `F#4`–`F#7` which sit under `## Blocking — these send commands to
hardware`):

`F#4`, `F#5`, `F#6`, `F#7`, `LC-R.5a-1`, `-2`, `-3`, `-5`, `-6`, `-9`, `-18`,
`LC-I.F8-1`, `LC-I.F8-3`, `LC-I.G11-2`.

`LC-I.F8-2` / `LC-I.G11-1` / `LC-I.G10-1` carry `Blocking: no` in their
entries and sit in Part 2 accordingly. `LC-I.F7-2` has no `Blocking` field
(read-only registry export); the runbook keeps it in Part 2 with a bold
"gates the whole parity chain — run it first among the takeover checks" and
the `entity_contract.json` privacy handling — faithful to the entry's own
"This entry gates the whole parity chain" without inflating it into the
command-safety blocking set.

Write steps appear only where the entry itself sanctions a command, and the
safety framing is never softened: door strike = one short pulse, never hold
(`F#17 intercom`, runbook ground rule); gate checks keep the moving part in
sight with app-stop reachable (`LC-R.5a-5`, `F#34`); alarm sections disarm
when done (`F#33`, `LC-R.5a-12`); climate writes return to `auto` (`F#4`,
`LC-I.G11-2`, `LC-R.5a-15`); HVAC/ventilation/valve/alarm actuation only
where a section explicitly asks. Gated writes are marked: B.x build (`B.6`,
`B.9`, `B.14`), missing hardware (legacy `IRoomController`, secured alarm,
`IRoomControllerV2`, TextInput, TunableWhite, configured `LightsceneRGB`),
library gate (`LC-I.G10-1` on CG-F12-4).

## 3. Fidelity (16 sections spot-checked across all three families)

`F#4`, `F#5`, `F#17 intercom`, `F#21`, `F#29`, `F#30`, `F#33`, `F#34`,
`LC-R.5a-2`, `-3`, `-5`, `-6`, `-9`, `-16`, `LC-I.B1-1`, `LC-I.F7-2`,
`LC-I.F7-3`, `LC-I.G11-2`, `LC-I.G10-1`: Goal / Steps / Observe / Record /
Unblocks restate the entries — the 777/778 mood ids and "judge by what the
lamps do, never by the reply" (`F#29`), the `Code 200` caveat everywhere a
command is judged (`F#34`, `LC-R.5a-3`, `LC-R.5a-6`, `#512`), "the app is
the reference behaviour" (`LC-I.G11-2`), NFC credential-state redaction in
the dump steps (`F#21`, `LC-R.5a-16`, `LC-I.F7-3`), three-octet OUI prefix
only (`LC-I.B1-1`), registry-export masking/hash rules verbatim
(`LC-I.F7-2`). No invented UI specifics of substance: "HA dev-tools" is the
normal call site; thin spots (staging a token expiry in `#514`, the
raw-command tool in `F#31`, the detector test in `LC-I.F9-4`) are explicitly
marked owner judgment, as promised. The result-record format matches the
conventions actually in the file (`- **Result:**` bullet → dated line → move
under `## Resolved (newest first)` with `## CONFIRMED <date>: <id>. <title>`,
per the `F#27` / `F#1` precedent; retired-row format per `LC-R.5a-17`'s own
wording).

## 4. Line-number citations (138 checked programmatically)

Every `LIVE-CHECKS.md:<n>` citation was resolved against the file at the
merge base. All land on the cited entry's `### ` heading, `**Result:**`
bullet, sweep table row, or an intentional range (`15–16`, `29–34`,
`1495–1498`, `1468–1469`). Four citations are off by one line, always
inside the same entry block (non-ambiguous for a human following them):

- `LIVE-CHECKS.md:767` for `LC-R.5a-6`'s Result (starts at `766`; `767` is
  the bullet's continuation line).
- `LIVE-CHECKS.md:1024` for `LC-R.5a-14`'s Result (actually `1025`).
- `LIVE-CHECKS.md:1150` for `LC-I.F8-2`'s Result (actually `1151`).
- `LIVE-CHECKS.md:1369` for `LC-I.F9-3`'s entry heading (actually `1368`;
  `1369` is the blank line after it).

The runbook's preamble already tells the owner to grep by id when a cite
does not match, which is exactly the mitigation; the commit message records
that the numbers are cut against `44e1899`. `[NIT]` — fix on the next touch.

## 5. Unblocks / gates against merged specs (5 spot-checked)

`foundation.md` §11 + §12 and the entry texts agree:
`LC-I.G10-1` gated on CG-F12-4 `token_rights` for the `user_rights` repair
(`foundation.md:466`, entry `LIVE-CHECKS.md:1430`); `LC-I.F7-2` gates the
parity chain, owners WP-C.1 fixtures + WP-B.30 parity data, and §12 cites it
for the area-name seeding rule (`foundation.md:483`); `LC-R.5a-11` is §12's
naming/model-table row with "WP-C.1 decides the outcome"; `LC-I.F8-1` keeps
the controller `ONOFF`-only until it passes; `LC-I.F8-3` names the B.14
build. `LC-I.F7-1`'s appendix line (library `LC-F.10-4`, finding K-8)
matches §12's replacement note.

## 6. Hygiene

- Commit contains exactly one file; `git log main..branch --format=%B`
  carries no `Co-Authored-By` / `Assisted-by` / `Signed-off-by` (grep empty).
- Secret scan of the 1520 lines: no IPv4 (only the documented firmware
  `17.2.8.28`), no 6-octet MAC (only the documented OUI prose `50:4F:94` /
  `EE:E0:00` / `504F94*`, as the `LC-I.B1-1` entry itself sanctions), no
  UUIDs, URLs, tokens or credential-looking strings. The doc *instructs*
  masking everywhere a dump is produced; no live-device execution artifacts.
- No CHANGELOG/`docs/integration.md` entry needed: repo-internal
  documentation, no user-visible integration behaviour changes.

## 7. prek baseline vs with-runbook

Both runs on detached scratch worktrees in the documented side-by-side
layout (library worktree `b3796a2` = the owner's `wp/A.2-day-wip`, whose
`aioloxone.testing` is still the "Filled by A.5" stub), `uv sync --frozen`
then `uv run --frozen prek run --all-files`:

- Baseline, clean `main` at `def3952` (no runbook): exit 1 — **mypy
  `--strict`** (`aioloxone.testing` has no `FakeMiniserver` /
  `FakeMiniserverConfig` / `FakeMiniserverFactory`), **agent files meta
  test** and **pytest (fast subset)** (both `No module named
  'aioloxone.testing.pytest_plugin'`). Exactly the three failures the
  runner reported (their baseline was `44e1899`; the root cause is the
  library checkout, not the HA commit).
- With the runbook (`74a09b6`): exit 1, **identical outcome on all 16
  hooks — no new failures** (diff of hook outcomes empty).

The red is pre-existing `[PRE-EXISTING]`: it clears when
`~/github/aioloxone` returns to a revision carrying the full test kit (or
A.5 merges).

## Findings

1. `[NIT]` owner-runbook.md:400,1111,1174,1288 — four `LIVE-CHECKS.md` line
   cites off by one line (see §4); same-entry, grep-by-id mitigation is in
   the preamble.
2. `[NIT]` owner-runbook.md:1276 — `LC-I.F9-2` Goal repeats
   "`sensor.md` §6" (parenthetical duplicates the sentence).
3. `[SUGGESTION]` owner-runbook.md:66 — the dated-result template hardcodes
   `fw 17.2.8.28` in the example (mirrors the `F#27` precedent); the ground
   rule to record the actual generation+firmware pair is stated above it,
   but a first-time user could copy the example firmware verbatim.

Overall assessment: **approve** — merged.

## Owner cleanup notes

- `.wt-runbook/` (the runner's in-repo worktree, branch
  `docs/live-check-runbook` at `74a09b6`) still carries an **uncommitted
  `pyproject.toml` retarget** from `scripts/link-aioloxone.sh` (absolute
  `~/github/aioloxone` path — must never be committed, J-4). The reviewed
  commit and the merge are clean of it. Kept, not deleted: removing the
  worktree is the owner's call
  (`git -C .wt-runbook restore pyproject.toml && git worktree remove .wt-runbook`
  when ready). The branch `docs/live-check-runbook` is kept per process.
- Reviewer scratch (`.wt/rev-base`, `.wt/rev-br`, `.wt/rev-merge`,
  `.wt/aioloxone` library worktree, temp probe worktrees) was created and
  removed by this review; an unrelated pre-existing `.wt/review-runbook`
  worktree at `0651c8a` and `.wt/owner-runbook` at `431173f` were left
  untouched.
