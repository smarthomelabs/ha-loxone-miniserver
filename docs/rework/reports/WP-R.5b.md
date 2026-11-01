# WP-R.5b run report — prompt and repository amendments

Branch `wp/R.5b-prompt-amendments` — nine commits on `main`, the last one being this
report; the eight that carry the changes are listed in §1. Worktree
`~/github/wt/ha-loxone-miniserver-R.5b`. Documentation, dispatch cards and one CI job:
nothing under `custom_components/` or `tests/` changed, no test was added or removed,
nothing was pushed, merged, tagged or published, and no issue or pull request was
opened or commented on. No `mcp__loxone__*` call was made; the live Miniserver and the
owner's Home Assistant were never contacted. The library repository was read read-only
(`git -C ~/github/aioloxone show main:<path>`) for WP-R §3/§4/§7.2 and the provenance
scripts' real command lines; **the legacy project's checkout was never opened**, which
matters in a package whose whole subject is instructions that told workers to open it.
No secret, password, hash, NFC state, real serial, MAC, IP or house name appears in a
file, a command output or this report; the paths that do appear are the owner's own
capture and research directories, named as such.

## 1. What changed, and the commits

| Area | Files | What |
|---|---:|---|
| `docs/rework/prompts/WP-B.3…WP-B.30`, `WP-C.1…WP-C.9` | 37 | `### Port from (fork at d266d8e)` replaced by `### Specification sources (clean room — WP-R §3)` pointing at the spec files, the Loxone documents, the plan documents and `LIVE-CHECKS.md`; clean-room rule under `## Rules`, first in all but `WP-B.10`; legacy paths, legacy prompt-archive pointers and legacy venv pointers removed; capture/research paths labelled for what they are |
| `docs/rework/queue/RUN-B.3…30`, `RUN-C.1…9` | 37 | "Both are local git repositories with no remote" replaced by the true private-`origin` wording (agents never push, never open issues/PRs); the hard-coded HA-matrix venv shortcut replaced by a pointer to `prompts/README.md` §4.6; `RUN-C.8` rewritten for the legacy-bridge exception |
| `LIVE-CHECKS.md` | 1 | every `**Fork code:**` bullet deleted, `**Settles:**` added for each open row (+ the two that were missed in the first pass), preamble corrected, +113/−96 lines |
| `docs/provenance/README.md`, `owner-patches/{NOTICE-clean-room.patch,guard-bash-push-policy.patch,guard-push-cases.sh}` | 4 | the gate explained with its measured baseline, and the two protected-file changes drafted as patches with a 25-case evidence script |
| `.github/workflows/ci.yaml`, `.gitignore` | 2 | report-only `provenance` job; `/provenance/` ignored for report output |
| `CHANGELOG.md` | 1 | `## Unreleased`: one Added bullet (gate + patches), three Changed bullets (prompts/cards, `LIVE-CHECKS.md`, remotes) |
| `docs/rework/reports/WP-R.5b.md` | 1 | this report (the ninth commit) |

```
b3d0a70 docs(live-checks): say what F#13 and F#14 settle, and say it precisely for the rest
10cb85a docs: record the R.5b amendments under Unreleased
4e29d6a docs(provenance): say what the gate checks, and what it reports today
ca545bc ci: run the provenance gate, report-only
85516f1 docs(provenance): draft the two protected-file changes as patches
19a620d docs(queue): tell the dispatch cards the truth about remotes and venvs
5167fd7 docs(prompts): point every B and C work package at its spec sources
6054bd2 docs(live-checks): restate the ported F# rows in this repo's own words
```

## 2. The three review defects, fixed at the source

* **N2 — the fake Miniserver was being copied.** `WP-B.3` told the worker to copy the
  library's `tests/testing/harness.py` into this repository and re-sync it by hand. It
  now says the shipped `aioloxone.testing` package is the single harness
  (`from aioloxone.testing import FakeMiniserver`), that this package never copies a
  harness file, and that a missing fault-injection hook is a **library gap to report
  with the signature**, not something to duplicate here. `tests/conftest.py` stays this
  package's deliverable; only the fake moved out of the copy business.
* **N6 — invented fan command names.** `WP-B.10` listed `set_timer()` /
  `automatic()` / `ventilation_set_timer_command`. The rules section now states the
  names the library actually ships — `command_timer` and `command_automatic` — and says
  plainly that a name not in `aioloxone`'s control model is not to be invented here.
  The rules-section fix left one survivor: `:95`, in the older `### Code from
  earlier WPs` block, still named `set_timer(...)` / `automatic()` until
  `REVIEW-R.5b.md` F1 caught it; the re-run commit replaces them with the
  shipped names.
* **C interoperability.** The takeover packages no longer ask for the legacy
  integration's code or for a run of it. `WP-C.1` builds each `.storage` fixture by hand
  from `docs/spec/entities/storage-layout.md` §1–§3 (or takes an owner's anonymised
  recording of a **test** installation, never their own), refuses any host but
  `127.0.0.1`, and dropped the legacy venv it used to boot. `WP-C.4`'s reader tests use
  a minimal `loxone` stub integration in the test config dir instead of installing the
  real one, because the shim's contract is a *registry shape*, not the old code. Data
  variants renamed `FORK_V5` → `LEGACY_V5`, `fork_v5` → `legacy_v5`,
  `fork_v5_dr2026_10` → `legacy_v5_dr2026_10`. `WP-C.5`, `WP-C.6` and `WP-C.9` cite the
  spec sections for the names a takeover must keep resolving.
* **B.5 carry-over.** Traffic entity ids are `<serial>-loxone_traffic_inbound` /
  `_outbound`; the legacy notifications sensor keeps `globalStates.notifications`'
  state uuid as its id; no frozen weather id is claimed; `<serial>-loxone_notifications`
  and `<serial>-loxone_weather` are marked **new**, not parity.
* **`WP-C.8`** is the one package whose *working target* is the legacy integration. It
  says so in a section ("The one exception, stated plainly"), keeps requirements on the
  spec/plan side, names `L=<path the owner supplies>` instead of a hard-coded checkout,
  drops the `d266d8e`/`master` pinning, and adds the practical blocker: the guard hooks
  refuse edits outside this checkout, so the card tells the worker to report
  `BLOCKED: legacy checkout not open` rather than improvise. Its filename is unchanged
  (§6).

## 3. The grep proof (this package's acceptance test)

```bash
grep -niE 'fork|d266d8e|PyLoxone|pyloxone|JoDehli' <the 37 amended prompts>
grep -niE 'fork|d266d8e|PyLoxone|pyloxone|JoDehli' <the 37 amended cards>
grep -niE 'fork|d266d8e|PyLoxone|pyloxone|JoDehli' LIVE-CHECKS.md
```

| check | result |
|---|---|
| amended prompts (37 files) | **80 lines, all accounted for**: 72 are the two-line clean-room rule inside each file's `## Rules` (36 files × 2 — `WP-C.8` is rewritten so its rule text names no path), 8 name the owner's Structure File capture or the LoxoneConfig research notes inside a sentence that says what they are ("a Loxone document kept in a cache directory named after the old project, not that project's code (WP-R §3)") |
| amended cards (37 files) | **1 line**: the path of `WP-C.8-fork-bridge-1.2.0.md`, kept because renaming a referenced file is not this package's call (§6) |
| `LIVE-CHECKS.md` | **0 lines**, 0 `Fork code:` bullets, 25 `Settles` bullets over 29 `F#` rows (4 closed rows carry a dated result instead) |
| `### Port from (fork at …)` sections left in scope | 0 (37 `Specification sources (clean room — WP-R §3)` sections in their place) |
| pointers to the legacy project's `docs/review/…` live-check log | 0 in the amended files (B.19 → `F#31`, B.20 → `F#1`/`F#33`/`LC-R.5a-12`, B.21 → `F#5,F#6,F#7,F#14`) |
| legacy venv paths (`…/.venv`, `Caches/pyloxone/venv-*`) | 0 hard-coded legacy paths; 2 relative to `$L`, in the `WP-C.8` exception (`WP-C.8:193`, `RUN-C.8:77`) |
| "repositories with no remote" in the amended cards | 0; 19 still sit in `RUN-A.*`, `RUN-B.1/B.2`, `RUN-C.10` (out of scope, §6) |

## 4. Verification

| command | result |
|---|---|
| `uv sync --frozen` | pass (162 packages checked) |
| `uv run pytest -q` | **78 passed, 24 skipped**, coverage 100 % (33/33 statements, 4 files complete) — identical to the R.5a baseline: this package adds no code and breaks none |
| `uv run ruff check .` | pass |
| `uv run ruff format --check .` | pass (18 files formatted) |
| `uv run mypy` | pass (18 source files, strict) |
| `uv run python scripts/build_strings.py --check` | pass (translations and icons up to date) |
| `uv run python scripts/check_coverage.py coverage.json` | pass (4 modules at 100 %; per-module gate still `gated off` until WP-B.30 flips `test-coverage`) |
| `uv run prek run --all-files` | **16/16 hooks pass**, including `protected-files` and gitleaks |

## 5. The non-vacuity equivalent

There is no new test, so the package proves itself the way a patch and a CI job can.

* **Guard patch**: `docs/provenance/owner-patches/guard-push-cases.sh` feeds the guard
  25 command lines as a PreToolUse hook would. Against `guard_bash.sh` **as committed**
  it reports 7 failures (`/usr/bin/git push`, `/opt/homebrew/bin/git push`, `\git push`,
  `git -C … push`, `git --git-dir=… push`, `git --work-tree=… -c … push`,
  `git -c user.name=ci push`); against the patched copy **0 failures**, and
  `git checkout -b wip push-notes`, `git branch -d push-experiment`,
  `git rebase --onto main push-branch`, `git pushy --version` stay allowed. That is the
  defect and the fix, with the over-blocking check in the same run.
* **Both patches**: `git apply --check` passes on each as generated **and** after
  simulating the two hooks that rewrite files on commit (`trailing-whitespace` strips a
  blank context line's leading space; `end-of-file-fixer` rstrips the file — the first
  attempt at the NOTICE patch died exactly there, "corrupt patch at line 63", which is
  why the hunks are cut with non-blank final context).
* **CI job**: the YAML parses (`yaml.safe_load`, job order intact) and both `run:` blocks
  pass `bash -n` with the expressions substituted. The citation command was run for real
  against this tree (53 findings, exit 0 with `--report-only`); the similarity command's
  flag surface was exercised with a self-referential ref (`--ref self=$PWD@HEAD:scripts`)
  so no reference corpus had to be opened.

## 6. The provenance job, and why it is report-only

`.github/workflows/ci.yaml` gained a `provenance` job: it checks `aioloxone` out at
`../aioloxone` like every other job, runs `citations.py custom_components tests docs/spec
--report-only` and uploads both reports as `provenance-reports`. `continue-on-error: true`
because the baseline is known, measured, and not a derivation:

| family | findings | retired by |
|---|---:|---|
| self-references to `custom_components.loxone_miniserver` | 16 | integration-side term subset (R.4) |
| path hits on that same directory (`custom_components` is a citation term) | 12 | same |
| `docs/spec/entities/*.md` prose about what the legacy integration lacked | 11 | WP-R R.2's wording, not this gate |
| `fork*` inside the generated `tests/quality_scale/mdi_icons.txt` | 7 | exclude the generated list |
| comments that name the integration a user takes over from (`const.py`'s `LEGACY_DOMAIN` note, one `ownership.json` note, four test comments) | 7 | reword or `provenance-allow` with a reason |

The similarity scan runs only when the owner sets `PROVENANCE_REFERENCE_URL`,
`PROVENANCE_REFERENCE_REV` and the read-only key `PROVENANCE_REFERENCE_KEY`; otherwise the
step prints `::notice::` and exits 0, so a runner without the corpus cannot look greener
than a laptop with it. `docs/provenance/README.md` carries the same numbers, the local
commands and the five-step flip to blocking in R.4.

## 7. Deviations from the dispatch text

1. **The guard patch does not allow `git push origin main`.** The dispatch text allowed
   implementing WP-R §7.2's recommended policy; AGENTS.md rule 10 ("never push") is a
   hard rule and `AGENTS.md` is protected, so a guard that permitted a push would put the
   guard ahead of the policy it enforces. The patch therefore **tightens detection and
   keeps deny-all**, and ships the §7.2 alternative as the commented block the owner can
   flip in one edit — with a note that flipping means editing AGENTS.md in the same
   commit.
2. **`WP-C.8`'s filename is unchanged** (`WP-C.8-fork-bridge-1.2.0.md`), because
   `docs/rework/prompts/README.md` and `RUN-C.8.md` link it by name and README is out of
   scope here. Its content says "Legacy bridge"; only the slug still carries the old word.
3. **`WP-C.10` was not amended** although the glob `WP-C.1*` catches it: the dispatch
   scope is C.1–C.9. Its card keeps the two stale lines (`no remote`, the venv shortcut).
4. **The duplicate `F#17` rows were not renumbered.** Both are cited by spec files
   (`storage-layout.md`, `sensor.md`); renumbering would break those citations without a
   sweep that belongs to R.2. `LIVE-CHECKS.md`'s preamble says a number can appear twice
   and that the subject must be cited with it.
5. **`docs/spec/entities/*` content was not touched** (out of scope, binding), including
   its 11 `fork` wordings and the `tests/snapshots/entity_names.json` vs
   `tests/parity/pending/` split: `WP-B.5`, `WP-B.30` and `WP-C.7` now name
   `tests/snapshots/entity_names.json` as the identity oracle (AGENTS.md and the spec)
   while pending lists stay `tests/parity/pending/`. Which directory finally owns the
   parity artefacts is R.4's call, not a per-prompt invention.

## 8. Follow-ups, in the order they unblock each other

| # | Follow-up | Owner or agent |
|---|---|---|
| 1 | Apply the two patches (`git apply`, read, `ALLOW_PROTECTED_EDIT=1 git commit`), run `guard-push-cases.sh` before and after. NOTICE needs one confirmation: whether any **released** code of this integration derives from the legacy custom component — the patch says no, the changelog says the tree is the first skeleton of the rebuild | owner |
| 2 | Decide the canonical push pattern: this superset, or the library's shorter `01-guard-push-policy.patch`. `guard_bash.sh` is byte-identical in both repositories, so whichever lands second should be replaced by the first | owner |
| 3 | Whether an orchestrator may ever fast-forward `main` (WP-R §7.2). If yes, AGENTS.md rule 10 and the guard change in one commit; if no, delete the commented block and this line | owner |
| 4 | Set `PROVENANCE_REFERENCE_URL`/`_REV` + deploy key, or accept that the similarity scan is local-only until then. Note D3 blocks both: CI cannot clone a private `smarthomelabs` repository with the default token, which also affects the `../aioloxone` checkout in five existing jobs | owner |
| 5 | Rename `WP-C.8-fork-bridge-1.2.0.md` → `WP-C.8-legacy-bridge-1.2.0.md` and fix its two references (`prompts/README.md` line 102, `RUN-C.8.md` line 52), plus `queue/QUEUE.md`'s row "Fork bridge release 1.2.0 \| PyLoxone (the old fork)" | agent |
| 6 | `docs/rework/prompts/README.md` §1/§4 still describes fork-porting conventions, the legacy evidence table ([O]/[R] rows name the legacy log and its `docs/review/` path) and the legacy venvs in §4.6; `queue/REVIEW-template.md` still says "local, no remote" | agent |
| 7 | The same two stale lines in `RUN-A.*`, `RUN-B.1`, `RUN-B.2`, `RUN-C.10` (19 occurrences) | agent |
| 8 | `WP-A.*` prompts (A.1–A.16) still carry `### Port from (fork at d266d8e)` sections and legacy `docs/review/…` live-check pointers; the A wave is finished, so the honest fix is a header saying those pointers are history, not a rewrite | agent |
| 9 | `docs/rework/research/01…09` still cite legacy file paths; the amended prompts already say to read them for Home Assistant findings only. R.2-style stripping, or a banner on each | agent |
| 10 | Spec fixes F1–F10 from `REVIEW-R.5a-pass2.md` (F1 blocks C.6), and the `F#17` renumbering with its spec citations | agent (R.2) |
| 11 | Reconcile `tests/snapshots/entity_names.json` vs `tests/parity/` for B.5/B.30/C.7, then make the prompts say one thing; include `WP-B.5:161-163` (`REVIEW-R.5b.md` F8): its new-id examples list `/camera` and omit `-last-visitor`, while `camera.md` §1 and `storage-layout.md` §3 freeze `<uuidAction>-camera` and `<uuidAction>-last-visitor` — settle it there so the B.22 worker is not forced to pick between B.5's table and the spec | agent (R.4) |
| 12 | CI baseline to zero: integration allow-list + term subset, drop `--report-only`, drop `continue-on-error`, reword `const.py`'s `LEGACY_DOMAIN` comment and the four test comments | agent (R.4) |

## 9. Owner questions this package could not answer

1. NOTICE: does any released code of this integration derive from the legacy custom
   component, or is the live-check material the only derived content? (The patch assumes
   the latter.)
2. Is the bridge release (`WP-C.8`) still planned as a release **in the legacy project**,
   published by you from your own checkout? The prompt and card now assume that, and that
   no agent runs it unattended.
3. `docs/spec/entities/storage-layout.md` keeps `PyLoxone (<host>)` as a *stored title*
   value a takeover may re-title. That string is data, not a citation; the citation lint
   flags it. Confirm it stays verbatim (R.4 would then allow-list that one line).

## 10. Re-run — fixes for the first review (`REVIEW-R.5b.md`)

Re-run after the first review returned **NOT MERGED** with one blocking finding.
Four commits on top of `3391fd7`, history not rewritten, nothing pushed or
merged; `ci.yaml` untouched by them. Per finding:

* **F1 (blocking)** — `WP-B.10:95` now names the shipped builders
  `command_timer` / `command_preset` / `command_automatic` (re-verified
  read-only against `aioloxone` `main`: `controls/climate.py:2084/:2088/:2103`;
  no `set_timer`/`automatic` anywhere in `src/`). The whole-file grep leaves
  only the prohibition sentence at `:157` ("there is no `set_timer()` or
  `automatic()`"), which is the N6 rule itself.
* **F3** — `LIVE-CHECKS.md` F#21 now reads "(the credential rule; no test
  exists yet — enforcement lands with `WP-B.16` and `WP-C.6`)". Verified:
  `lastcode`/`lasttag` appear in no test, and both named packages carry the
  guarantee with a test.
* **F4** — §2 B.5 bullet: traffic ids are `<serial>-loxone_traffic_inbound` /
  `_outbound`, not `<uuid>-`.
* **F5** — §3 venv row now reads "0 hard-coded legacy paths; 2 relative to
  `$L`, in the `WP-C.8` exception (`WP-C.8:193`, `RUN-C.8:77`)".
* **F6** — `LIVE-CHECKS.md` is `+113/−96` over the branch (re-measured with
  `git diff --numstat` from the merge-base); follow-up #5's pointer now says
  `RUN-C.8.md` line 52.
* **N6 note (review §5 step 3)** — §2 now records that the rules-section fix
  left `:95` behind until review caught it.
* **F7** — changelog softened: the clean-room rule is first in every prompt
  but `WP-B.10`, which leads with the library-names rule; the §1 scope table
  carries the same correction.
* **F8** — named in follow-up #11 (`WP-B.5:161-163` lists `/camera` and omits
  `-last-visitor` against `camera.md` §1 / `storage-layout.md` §3), so the
  B.22 worker does not rediscover it.
* **F2** — deliberately unchanged: the `ci.yaml` hunk stays and the owner
  ratifies it in the merge message (review §3.2, accepted option).
* **F9** — skipped as not mechanical: the review marks it informational and
  only "considers" a hedge; phrasing a forward reference to a client class
  that has not landed is a prompt-author decision, not a one-line citation fix.

Verification of this re-run: `uv sync --frozen` pass; `uv run pytest -q` 78
passed, 24 skipped, coverage 100 %; `uv run prek run --all-files` 16/16.
