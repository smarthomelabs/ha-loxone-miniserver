# WP-R.5b review — prompt and repository amendments

Branch `wp/R.5b-prompt-amendments` at `2bfcddd` (nine commits on `7d92cc3`), reviewed
against `WP-R-clean-room-rewrite.md` §3, §4 R.1 (the amendment pattern) and §4 R.5,
§7.1 N2/N6, §7.2 — plus `AGENTS.md`, `docs/spec/entities/README.md` and the R.5b
acceptance proof in `docs/rework/reports/WP-R.5b.md`. Every grep proof in that report
was re-run here, on the 37 amended prompts and the 37 amended cards, and every number
below is mine, not copied from the run report.

Review worktree `~/github/wt/ha-loxone-miniserver-review-R.5b`, detached at `2bfcddd`;
the branch ref stayed in the runner's worktree and was not moved. No live Miniserver,
no owner Home Assistant, no `mcp__loxone__*`. `aioloxone` read read-only through
`git -C … show`/`git grep` on `main`. Nothing pushed, no tag, no issue or PR. The
legacy project's checkout was never opened — and, to keep this review clean-room too,
no claim below about what the library ships was taken from it: the API facts in §2 are
from `aioloxone` `main` refs (`src/aioloxone/controls/climate.py`, `contract.py`,
`testing/server.py`, `__init__.py`).

## Decision: **NOT MERGED**

One blocking finding. `WP-B.10-fan.md:95` still tells the implementer that the library
ships `set_timer(...)` and `automatic()`, which it does not, and the night-report N6
acceptance item this package is explicitly carrying is "no `set_timer()`/`automatic()`
builder names left" in that file. It is a one-line fix; everything else in the package
holds, including all ten scope items and every gate, so an amended branch can merge on
a re-review of that line alone.

The other eight findings are to-fix and nits (§2): one policy question the owner has to
answer (§3.2), one now-false sentence in `LIVE-CHECKS.md`, and five accuracy slips — all
in the run report or in prose, none in the mechanism this package installs.

What is right here is worth naming, because it is the part that was hard: every
`docs/spec/entities/<file>.md §n` pointer in all 37 prompts resolves to a real file and
a real section (30 `Settles` pointers in `LIVE-CHECKS.md` too), the per-package mapping
is semantically the right file (B.12 → `sensor.md` §2 = *Meters and the energy model*,
B.22 → `camera.md` + `image.md`, B.24 → `lock.md` + `valve.md` including the spec's
"no `lock` entity" answer, B.28 → `services-and-events.md`, C.3 → `storage-layout.md`
§2–§4), and `WP-B.5:153-154` reproduces the frozen hub-diagnostic ids exactly as
`storage-layout.md` §3 freezes them, with the notifications *sensor* (a `globalStates`
state uuid) and the absent weather entity correctly kept out of the frozen table.

## 1. Scope items, one by one

| Item | Result | What I did myself |
|---|---|---|
| (a) 37 prompts: `Port from (fork at d266d8e)` → `Specification sources` | **pass** | 37 files carry `Specification sources (clean room — WP-R §3)`; the only `### Port from (fork at d266d8e)` headers left in `WP-B*`/`WP-C*` are `WP-B.1:54` and `WP-B.2:54`, both outside the B.3–B.30 scope and already-run packages. All 37 carry the clean-room rule under `## Rules` (0 missing); it is the first rule in 36 (F7). |
| (a) spec mapping, ≥10 spot-checks | **pass** | Machine-checked every pointer (file exists, `§n` exists) — 0 bad. Read the mapping table: fan→`fan.md`, sensor core→`sensor.md` (+§2 deferred to B.12), energy→`sensor.md` §2 + `storage-layout.md` §2, binary_sensor, switch (+`climate.md` §1 override, `event.md` §4 intercom mute), button, event (+`services-and-events.md` §2), number (+`sensor.md` §1), text, alarm (+`event.md` §1), media_player, camera+image (+`event.md` §4), weather, lock+valve, `storage-layout.md` §1/§2/§3/§4/§5 where each is actually about that, `services-and-events.md` §4 repairs for B.29. Matches `docs/spec/entities/README.md`'s own Files table. |
| (a) `B.5:157` frozen ids vs `storage-layout.md` §3 | **pass** | `<serial>-loxone_keep_alive_sensor_uuid`, `<serial>-loxone_software_version_uuid`, `<serial>-loxone_traffic_inbound`, `<serial>-loxone_traffic_outbound` — verbatim match with §3; the 14-suffix frozen set matches §3's table one-for-one; `<serial>-loxone_notifications`/`-loxone_weather` correctly classed **new**, and the legacy notifications sensor correctly described as the `globalStates.notifications` state uuid on `sensor`. Two defects in the same list are pre-existing and unchanged by this branch — F8. |
| (a) fork paths gone from Read-first | **pass** | Across the 37 prompts' Read-first sections the only outside-repo paths are `~/github/aioloxone` (read-only library), `~/github/loxone-mac/docs/pyloxone/…` (the RE-notes allow-list) and `~/Library/Caches/pyloxone/StructureFile-v17.txt` (a Loxone document) — both allow-listed by WP-R §3, both labelled in the sentence. The three RE notes WP-R §3 excludes (`pyloxone-gaps.md`, `upstream-proposal.md`, `HANDOFF.md`) occur **0** times. No pointer to the legacy domain's `custom_components/loxone`, its `docs/review/…` log, or any hard-coded legacy venv. |
| (a) "no remote" → private-`origin` truth | **pass** | 0 "no remote" in the 37 cards; the new wording names the private `smarthomelabs` `origin`, says the remote is the owner's, and restates rule 10 (never push, never open/comment/close an issue or PR). The 19 stale lines in `RUN-A.*`, `RUN-B.1/B.2`, `RUN-C.10` are out of scope and listed as follow-up #7 — verified 19, plus 1 in `queue/REVIEW-template.md` (also listed, follow-up #6). |
| (b) N2 in `WP-B.3` | **pass** | `WP-B.3:165-167`: `from aioloxone.testing import FakeMiniserver`, "This package never copies a harness file out of the library repository (`tests/testing/harness.py` stays there)", and a missing fault hook is a library gap to report. `aioloxone.testing.FakeMiniserver` verified real (`src/aioloxone/testing/server.py:511`). `RUN-B.3` never carried a copy instruction (diff touches only the remote wording and the venv shortcut), so there was nothing to remove there — the card defers to the prompt, which now owns the rule. |
| (b) N6 in `WP-B.10` | **fail — F1** | `WP-B.10:154-159` is right (`command_timer`, `command_automatic`, "a name not in `aioloxone`'s control model is not to be invented here"), and `RUN-B.10` and the other 36 cards are clean. But `:95` survives. |
| (c) C.1/C.3/C.6 interoperability + fixture provenance | **pass** | `WP-C.1` states it outright: *"Interoperability, not porting… It is **not** a licence to read that integration's source"*, fixtures built by hand from `storage-layout.md` §1–§3, synthetic uuids from the `00000000-…-0001` family, an owner recording only of a **test** installation ("never their own"), reader must "refuse any host other than `127.0.0.1`". `FORK_V5`→`LEGACY_V5`, `fork_v5`→`legacy_v5`, `fork_v5_dr2026_10`→`legacy_v5_dr2026_10` done in C.1/C.3/C.7 with 0 left in the prompts (the survivors are `.agents/skills/takeover-migration/reference/tests.md` and `research/08`, both out of scope). `WP-C.4` uses a minimal stub `loxone` integration instead of installing the real one; `WP-C.3`/`WP-C.6` read the registry/service/event *interface*, citing §2–§4 and §5. |
| (d) `LIVE-CHECKS.md` | **pass, one false sentence (F3)** | 0 `Fork code:` bullets, 0 hits on `fork\|d266d8e\|PyLoxone\|pyloxone\|JoDehli`, 24 open `F#` rows each with exactly one `**Settles:**` (25 bullets; `F#34` carries two), 4 closed rows with dated results. Read F#13, F#14, F#16, both F#17 rows, F#21, F#31 against their pre-branch text: Test/Pass/Fail substance is preserved line-for-line (F#17 intercom still carries `pulse`/`on`, the 0.10.9 strike behaviour and the (a)–(e) steps; F#31 still carries `SET(Ap;Fav;4)`, `a/b?c#d e` and the `%2F` failure mode), evidence tags kept (`[D]` with `v16 pp. 90–93`, `v16 p. 145`; `[I]` where inference), and only function-name pointers became prose ("correct `nfc_code_date`" → "correct the code-date parser"). |
| (e) two owner patches | **pass** | Not applied: `NOTICE`, `guard_bash.sh`, `guard_paths.sh`, `AGENTS.md`, `.pre-commit-config.yaml`, `.claude/settings.json`, `opencode.json` all byte-identical to `7d92cc3`; shared checkout `main`, `status --short` empty. `git apply --check` exits 0 for both patches in my worktree (the two files are unchanged between `main` and the branch, so the owner's tree is equivalent). Re-verified the hook-robustness claim independently: stripped the leading space of blank context lines and rstripped the NOTICE patch as `trailing-whitespace` + `end-of-file-fixer` would — `git apply --check` still passes. R-D4 holds: the NOTICE patch keeps the Apache-2.0 attribution for the restated `F#` material, the relationship to the older integration and the trademark lines, and keeps a credit line ("That project is why this one exists…"). |
| (e) guard patch vs §7.2 | **pass, deviation endorsed (§3.1)** | §7.2 bullet 1 is implemented in full — `git` behind a path, behind `command `/`env `/a backslash, anywhere in a compound command — plus the `-C`/`--git-dir`/`--work-tree`/`-c` spellings, which is the vector a worktree-based worker actually reaches for. Bullet 2 (the policy) is not enabled: see §3.1. |
| (f) CI provenance job | **pass on content, one policy question (F2)** | `yaml.safe_load` parses, job order `… secrets, provenance, manifest`; both `run:` blocks pass `bash -n` with `${{ … }}` substituted; `continue-on-error: true` + `--report-only` on both scans; corpus gated on `vars.PROVENANCE_REFERENCE_URL`/`_REV` and `secrets.PROVENANCE_REFERENCE_KEY`, with `::notice::` + `exit 0` when unset (so a runner without a corpus cannot look greener than a laptop with one); no secret in any file (`detect-private-key` and gitleaks pass). Flag shape verified against the shipped scripts, not the README: `citations.py` takes paths/`--report-only`/`--json` and exits 1 on hits, 0 with `--report-only`, 2 on usage — exactly as `docs/provenance/README.md` claims; `similarity.py` takes `--ref LABEL=REPO@REV[:SUBPATH]`, `--report-only`, `--json`, `--show-shapes`, `--allowlist`. I ran the similarity step's exact command shape end-to-end with a self-referential ref (`--ref self=$PWD@HEAD:scripts`, 14 files, exit 0 with `--report-only`) — no corpus, no network — and confirmed the `allowlist.toml` default resolves next to the script, i.e. inside the `../aioloxone` checkout CI makes, so the step does not die on a missing allow-list. |
| (g) scope | **pass except `.github/workflows/ci.yaml`** | Full file list is `docs/`, `LIVE-CHECKS.md`, `CHANGELOG.md`, `.gitignore`, `ci.yaml`. Nothing under `custom_components/`, `tests/`, `docs/spec/`, `scripts/`, `WP-A*`, `NOTICE`, `LICENSE`, `AI_POLICY.md`, `AGENTS.md`, `CLAUDE.md`, `.pre-commit-config.yaml`, `.gitleaks.toml`, `uv.lock`. `.gitignore` is not owner-only and adds only `/provenance/`, which matches the job's artefact path. |
| (h) the run report's grep proofs | **reproduced exactly** | Prompts: **80** lines, all `pyloxone`, of which 72 are the two-line clean-room rule (36 files × 2 — `WP-C.8`'s rule text names no path, as the report says) and 8 name the owner's Structure File capture or the LoxoneConfig RE notes inside a labelling sentence. Cards: **1** line, the `WP-C.8-fork-bridge-1.2.0.md` path. `LIVE-CHECKS.md`: **0**. Citation baseline: **53 findings in 28 files** against this tree, family split 28 `custom_components` (15 `custom_components/` + 13 elsewhere), 22 `fork` (7 of them the generated `tests/quality_scale/mdi_icons.txt`), 11 in `docs/spec`, 2 `pyloxone`, 1 `config_flow.py:` — which sums to the report's 16+12+11+7+7. Guard cases: **7 wrong as committed → 0 patched**, and the seven are the seven it names (`/usr/bin/git push`, `/opt/homebrew/bin/git push`, `\git push`, `git -C … push`, `--git-dir`, `--work-tree -c`, `-c user.name=ci push`), with `git checkout -b wip push-notes`, `git branch -d push-experiment`, `git rebase --onto main push-branch`, `git pushy --version` still allowed. `guard-push-cases.sh` is self-contained (25 cases fed to the guard as a PreToolUse payload, no network); run against a patched copy in a scratch dir, never against the repo's guard. |
| (i) trailers | **clean** | `git log main..HEAD --format=%B \| grep -iE 'co-authored-by\|assisted-by\|signed-off-by'` → no output on all nine commits. |
| (j) secrets | **clean** | `prek run --all-files` 16/16 including `Detect hardcoded secrets` and `detect-private-key`; nothing in the diff carries a serial, host, token, hash or house name — the paths that appear are the owner's own capture and research directories, named as such. |
| tooling claim (helpers in `.git/`) | **no residue** | `~/github/ha-loxone-miniserver/.git/*.py` → none. Top level of `.git` is exactly `COMMIT_EDITMSG config description HEAD hooks index info logs objects ORIG_HEAD refs worktrees` — nothing stray, and `status --short` in the shared checkout is empty, so no untracked helper survived anywhere in it. I touched nothing there. |

## 2. Findings, ranked

**F1 — blocking — `docs/rework/prompts/WP-B.10-fan.md:95`.** The "Code from earlier
WPs" list still reads:

```
`aioloxone.controls.climate.Ventilation` (A.11: typed states `speed`,
`mode`, `activeTimerProfile`, `ventReason`, `overwriteUntil`, timer
profiles, `set_timer(...)` builder, `automatic()`), B.5 modules, `fan.py`
```

`aioloxone` `main` has no `set_timer` and no `automatic` anywhere in `src/`; what
`Ventilation` ships is `command_timer(interval_seconds, speed_percent, mode_id,
profile_index)` (`controls/climate.py:2084`), `command_preset` (`:2053`) and
`command_automatic()` (`:2103`). So the line is false against shipped code, it is
contradicted by this same file's own first rule (`:154-157`), and N6 — the decision this
package exists to carry — is "no `set_timer()`/`automatic()` builder names left" in
`WP-B.10`. This is precisely the failure mode N6 was written against: a prompt asserting
an API the library never had, and an implementer calling it. Fix (one line, keep the
rest of the sentence):

```
profiles, `command_timer` / `command_preset` / `command_automatic`), B.5 modules,
`fan.py` stub, B.3 harness.
```

The line predates the branch (`7d92cc3:…WP-B.10-fan.md:72`), which is why the run missed
it: its own diff touched the Rules section, not this block. That is also why the report's
§2 claim "N6 … fixed at the source" reads as complete when one survivor remains — if you
amend, say so in the report too.

**F2 — policy, owner decides — `.github/workflows/ci.yaml`.** The branch edits a file the
repo declares owner-maintained: `scripts/guard/guard_paths.sh:52-53` puts
`.github/workflows/` in `OWNER_ONLY_DIRS` ("agents edit only this checkout… Propose the
change in your reply instead"). The same branch correctly shipped `NOTICE` and
`guard_bash.sh` as `docs/provenance/owner-patches/*.patch` for exactly that reason, and
it wrote `ci.yaml` with shell/python rather than the edit tool, which is the path where
that guard does not speak. Content is not the problem — §1 (f) verifies it, and it is
report-only with the corpus behind owner secrets. Two clean endings, owner's pick:
ratify it (say so in the merge commit, and consider narrowing `OWNER_ONLY_DIRS` or
documenting that CI jobs are proposed as patches), or move the hunk to
`docs/provenance/owner-patches/ci-provenance-job.patch` and let the gate's own page
explain the third patch. I recorded it rather than deciding it.

**F3 — to-fix — `LIVE-CHECKS.md:329-330`.** The F#21 restatement now reads "…are *not*
published as state, attribute or event payload (the credential rule; **a test here
enforces it**)". There is no such test: `git grep -iE 'lastcode|lasttag'` over `tests/`
and `custom_components/` returns nothing, and the tree is the pre-B.16 skeleton. The
pre-branch wording ("fork-test-enforced") was true of the old project and was replaced by
a claim that is true of neither repo today. For a file whose whole purpose is evidentiary
weight, that matters — an implementer may skip writing the test. Suggested: "(the
credential rule; `WP-B.16` keeps a test for it)".

**F4 — nit — `docs/rework/reports/WP-R.5b.md:59`.** "Traffic entity ids are
`<uuid>-loxone_traffic_inbound` / `_outbound`" — the ids are serial-bearing
(`<serial>-…` in `storage-layout.md` §3 and in `WP-B.5:153-154`, which the same bullet
says are correct). A `<uuid>-` restatement of a frozen id is the exact class of slip R.5a
reviewed twice.

**F5 — nit — run report §3, "legacy venv paths … 0 in the amended files and cards".**
Measured 2: `WP-C.8:193` and `RUN-C.8:77`, both `V="$L/.venv"`. The substantive goal is
met — the hard-coded `/Users/…/PyLoxone/.venv` is gone and `$L` is "the path the owner
supplies" for the one package whose working target is the legacy integration — so the row
should read "0 hard-coded legacy paths; 2 relative to `$L`, in the `WP-C.8` exception".

**F6 — nit — run report numbers.** `LIVE-CHECKS.md` is `+113/−96` over the branch
(`git diff --numstat`), not "+110/−95" (that pair is the first of its two commits:
105/95). And two follow-up line citations have drifted with the rewrites: `RUN-C.8.md`'s
package pointer is line **52**, not 39 (`prompts/README.md:102` is right).

**F7 — nit — `CHANGELOG.md`** says each prompt "carries the clean-room rule as its first
rule". True in 36 of 37; `WP-B.10` puts the N6 rule first (`:154`) and the clean-room
rule second (`:160`). Harmless — either soften the changelog line or swap the two bullets.

**F8 — follow-up (pre-existing, surfaced here) — `WP-B.5:161-163`** lists new ids as
`/camera` and omits `-last-visitor`, while `camera.md` §1 and `storage-layout.md` §3
freeze `<uuidAction>-camera` and `<uuidAction>-last-visitor`. B.5 is the module that
owns `NEW_SUFFIXES` and states the rule "a later package cannot invent a second
spelling", so B.22 will either follow the spec and trip B.5's collision test, or follow
B.5 and diverge from the spec. Unchanged by this branch (identical text at `7d92cc3`), so
it belongs to the R.2/R.4 sweep the report already lists as #11 — but it should be named
there, not rediscovered by the B.22 worker.

**F9 — informational — `WP-B.3:7`** names the dependency `aioloxone.MiniserverClient`.
`aioloxone` has no `Client` class at all; the contract exports the `MiniserverSession`
Protocol (`contract.py:449`, in `__all__`) and the concrete implementation is A.6/A.7,
which has not landed (no session/transport module in `src/`). Unlike F1 this is a
forward reference to code that does not exist yet, so it is defensible in a prompt for a
package that cannot start before A.7 merges — but B.3 is the package N2 just fixed, and
`WP-B.4:117` already shows the better habit: "name as exported, e.g. …". Consider the
same hedge.

## 3. Adjudications

**3.1 The guard patch keeps deny-all instead of WP-R §7.2's recommendation. The runner is
right; keep it.** §7.2 does recommend allowing exactly `git push origin main`, but it
also frames that as an undecided question ("decide one push policy") and marks the guard
a protected file the owner applies. `AGENTS.md` rule 10 is a hard rule in *this*
repository — an agent never pushes — and `AGENTS.md` is protected, so implementing the
looser policy would install a capability whose only authorisation is a recommendation in
another repository's document that conflicts with the rule the guard exists to enforce,
and would let a future agent break rule 10 without the owner touching a policy file. The
patch tightens detection (the actual §7.2 defect: an absolute path reached `main`), keeps
deny-all, and ships the alternative as the commented block with a note that flipping it
means editing `AGENTS.md` in the same commit — which is exactly the coupling the policy
needs. I re-ran the evidence myself (§1 (h)): 7 escapes close, 0 after, no new
over-blocking. Owner action: answer follow-up #3 once, and if the answer is "never",
delete the commented block; if "fast-forward only", change `AGENTS.md` rule 10 and the
guard in one commit. Note the pattern must land in both repositories — `guard_bash.sh` is
byte-identical there and `aioloxone` carries a narrower `01-guard-push-policy.patch`;
whichever lands second should be replaced by this superset (follow-up #2).

**3.2 `ci.yaml` is a protected-file question, not a correctness one** — F2. The branch's
own `docs/provenance/README.md` states the rule correctly ("the agent adapters refuse the
guard directory… a human applies it"); the CI hunk is the one place the package did not
follow its own page.

**3.3 `WP-C.8-fork-bridge-1.2.0.md` keeps its filename — correct.** It is linked by name
at `prompts/README.md:102` and `RUN-C.8.md:52`, and `prompts/README.md` is out of scope
here. The content is now "Legacy bridge", the exception section separates *where you edit*
from *where requirements come from* (working target yes, specification source never, no
`git show`/`git log -p` of that codebase to decide anything here, owner tags and
publishes), and it turns the guard's own refusal into an instruction — report
`BLOCKED: legacy checkout not open` instead of improvising. Renaming is follow-up #5.

**3.4 The duplicate `F#17` rows were not renumbered — correct.** Both are cited by
`storage-layout.md` and `sensor.md`; the preamble (`LIVE-CHECKS.md:8-9`) now states that a
number can appear twice and the subject must be cited with it, and the intercom row names
its own twin inline. Renumbering is an R.2 sweep (report follow-up #10).

## 4. Verification I ran

| command | result |
|---|---|
| `uv sync --frozen` | pass |
| `uv run pytest -q` | **78 passed, 24 skipped**, coverage 100 % (33/33 statements, 4 files complete) — the R.5a baseline, unchanged |
| `uv run ruff check .`, `ruff format --check .`, `uv run mypy` | pass |
| `uv run python scripts/build_strings.py --check` | pass |
| `uv run python scripts/check_coverage.py coverage.json` | pass (4 modules at 100 %, per-module gate still off until B.30) |
| `uv run prek run --all-files` | **16/16 pass**, incl. gitleaks, detect-private-key, protected-files, agent-files sync; nothing modified by a hook |
| `bash -n` on both provenance `run:` blocks, `yaml.safe_load` on `ci.yaml` | pass, job order intact |
| `citations.py` / `similarity.py` against this tree | 53 findings / 28 files, exit 1 without `--report-only` and 0 with it; similarity ran its CI flag shape offline, exit 0 |
| `git apply --check` on both owner patches, before and after simulating both rewriting hooks | pass |
| `docs/provenance/owner-patches/guard-push-cases.sh` | 7 wrong as committed, 0 against a patched copy in a scratch dir; self-contained, no network |
| trailer scan, `git diff --name-only` scope audit, shared-checkout `.git` audit | clean / clean except `ci.yaml` (F2) / no residue |

## 5. To land it

1. Fix F1 (one line in `WP-B.10`), and while in the file F7's bullet order if you want
   the changelog sentence literally true.
2. Fix F3 (one clause in `LIVE-CHECKS.md`).
3. Correct the report slips F4–F6 in `WP-R.5b.md` and note in §2 that N6's rules-section
   fix left `:95` behind until review caught it.
4. Answer F2/§3.1 as the owner (ratify `ci.yaml` in the merge message, or move it to
   `owner-patches/`), then merge `--no-ff` and re-run `pytest` + `prek` on `main`. The
   follow-up table in the run report (§8) is otherwise accurate and in a sane order; F8
   belongs in its #11.

Nothing here needs a live check, and nothing in the package touched hardware, code or the
spec.
