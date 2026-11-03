# WP-F.5 run report — docs, AGENTS.md and guard drift

Branch `wp/F.5-docs-and-guard-drift`, base `57901fd` (merge-base with `main`
`1a02973`, which carries WP-F.4), worktree
`~/github/wt/ha-loxone-miniserver-F.5`. 7 work commits plus this report.
Nothing pushed, nothing
merged, no tag; no `mcp__loxone__*` call; the Miniserver and the owner's Home
Assistant were never contacted. No secret in code, fixture, log, patch or this
report — the only host-like strings are the pre-existing `/tmp/mirror`,
`/tmp/tree` and `~/github/...` paths in the case script. **This is a
docs-plus-patches package: no runtime file changed**, so the suite is expected
to move by nothing.

## 0. State at resume (the previous runner died on an HTTP 502)

`git status` on arrival: zero commits, four dirty files. Judgement on each,
against the package:

| Left dirty | Kept | Changed |
|---|---|---|
| `docs/integration.md` | the whole corrected table (verified row by row against the prompt file names, §5) | one wording fix: `TODO (WP-B.11 (energy model: WP-B.12))` → `TODO (WP-B.11; energy model WP-B.12)` |
| `README.md` | "Apache-2.0" without "MIT-family"; the create-directory-then-unpack install | the parenthetical now says what the user can check (`manifest.json` at the top of the zip) instead of "which is what HACS extracts for custom repositories" |
| `docs/development.md:10` | the hook list | names the check that replaced the imaginary hook (`test_bootstrap.py::test_generated_files_are_current`) |
| `guard-push-cases.sh` | all eight new cases | the header: it claimed *twelve* failures "against the guard as it stands today (57901fd)" — measured, it is **five**, because the push-policy patch was applied at `0a729d0` and its seven cases pass — and it told the reader to apply `F.5-guard-git-global-options.patch`, which WP-F.5 does not ship (§4) |

## 1. What changed, and the commits

| File | Change |
|---|---|
| `docs/integration.md` | platform table re-numbered from the prompt file names: light B.6, scene B.7, cover B.8, climate B.9, fan B.10, sensor B.11 (energy model B.12), binary_sensor B.13, switch B.14, button B.15, event B.16, select B.17, number B.18, text B.19, alarm_control_panel B.20, media_player B.21, camera **and** image B.22, weather B.23, lock **and** valve B.24 (I-14) |
| `README.md` | "MIT-family Apache-2.0" → "Apache-2.0"; manual install becomes *create `config/custom_components/loxone_miniserver/` and unpack the zip's contents into it* — the zip's root **is** the integration directory (I-18, README half of I-7; the zip itself is WP-F.2) |
| `docs/development.md:10` | the `prek install` comment lists the hooks that exist (ruff, ruff-format, gitleaks, mypy, protected files, agent files, pytest-fast) and says generated files are checked inside that fast subset; there is no `build_strings` hook (I-18) |
| `docs/provenance/owner-patches/guard-push-cases.sh` | five deny cases (`--no-pager`/`-P`/`--no-replace-objects` before `push`, `-C`/`--no-pager` before a tag creation) and three allow cases (`--no-pager log`, `-C . tag -l`, `--no-pager tag --list`); header states the measured five failures and why no guard patch ships here (I-15) |
| `docs/provenance/owner-patches/F.5-agents-md.patch` | **new** — `AGENTS.md` + the regenerated `.github/copilot-instructions.md` (I-17), `-U2`, with its reason in the header |
| `docs/provenance/owner-patches/README-F.5.md` | **new** — the note for that patch, the guard decision and the regeneration recipe (same shape as WP-F.2's `README-F.2.md`) |
| `docs/provenance/README.md` | index: the `guard-push-cases.sh` entry corrected to 33 cases / five failures / the applied patch `0a729d0`, a new entry for `F.5-agents-md.patch`, "Both patches…" → "Every patch here" |

```
c8670c6 07:55 docs: map each platform to the WP-B that builds it
3007a4b 07:55 docs: say Apache-2.0 and describe the release zip as it will be
d17dec2 07:57 docs: name the prek hooks that actually run
1fcee53 08:05 chore(guard): write down the global-option spellings that escape today
370a9d9 08:06 docs(provenance): AGENTS.md patch for B.3's layout, the gate and the CI line
9cbdb26 08:09 docs(provenance): say when the AGENTS.md patch belongs
3190d1f 08:10 docs(provenance): cite the hash the owner will actually reproduce
```

No protected file was edited: `AGENTS.md`, `CLAUDE.md`,
`.github/copilot-instructions.md` and everything under `scripts/guard/` are
untouched in the worktree (`git status` clean at every commit; the
`protected-files` hook passed on all seven). No protected-file override and no
hook-skip flag were used — the guard refuses both to agents, and neither was
needed.

## 2. Verification (worktree, 2026-11-03)

| Command | Result |
|---|---|
| `uv sync --frozen` | pass, 162 packages checked, 4 ms — `uv.lock` untouched and not committed |
| `uv run pytest -q` (HA 2026.10.4 from the lock) | **78 passed, 24 skipped in 0.98 s**, coverage **100 %**, 33 statements, 4 files (identical to the `57901fd` baseline: no code change, so no test moved) |
| `uv run python scripts/check_coverage.py` | "Coverage gate passed for 4 modules"; the 100 %-file lines print `todo` (their rules flip in B.30) |
| `uv run ruff check .` / `ruff format --check .` | pass, 18 files already formatted |
| `uv run mypy` | success, 18 source files, strict |
| `uv run prek run --all-files` | **16 of 16 hooks pass** (including `agent-files`, `agent-files-test`, `protected-files`) |
| `git apply --check docs/provenance/owner-patches/F.5-*.patch` | `ok … F.5-agents-md.patch` (the only F.5 patch, §4); also clean on an export of `main` and of the base `57901fd` (§3) |
| `bash …/guard-push-cases.sh` | current guard: **28 pass, 5 fail, exit 1** — the I-15 hole, §4 |
| `bash …/guard-push-cases.sh --guard <patched copy>` | **33 pass, 0 fail, exit 0**, "all push guard cases behave" — scratch copy, evidence only, §4 |
| `PYTHONPATH=~/github/aioloxone/src:. …/pytest-ha2026.11b -q` | **78 passed, 24 skipped, 1 warning** (the pre-existing `PytestAssertRewriteWarning: anyio`); the package allows reporting this runner as "not needed: no code change" — it is green anyway |
| 2026.9 / 2026.8 runners | **skipped: below floor** (D2 floor is 2026.11.0) |

## 3. The AGENTS.md patch (I-17), and the CI sentence used

`docs/provenance/owner-patches/F.5-agents-md.patch` — three claims, one patch:

1. **Repository map** (`AGENTS.md:32-34`): thin `__init__.py` that delegates,
   `entry.py` for setup/unload/migrate, `runtime.py` for `LoxoneRuntime` and
   `type LoxoneConfigEntry`, `devices.py` for the hub `DeviceInfo`, and
   `coordinator.py` **dropped** rather than marked "none: push only" — a map
   line for a file the tree must not gain invites someone to create it, and
   the file does not exist in this package today (§6).
2. **Commands** (`:51`): `uv run pytest` prints coverage and writes
   `coverage.json`; `uv run python scripts/check_coverage.py` is the gate
   (> 95 % per module, 100 % `config_flow.py` and `diagnostics.py`, CI step
   `coverage-gate`). Two lines instead of one line that claims to be both.
3. **CI** (`:59-60`): the neutral sentence the package prescribes, because
   **`docs/rework/reports/WP-F.3.md` does not exist** (no F.3 report in
   `docs/rework/reports/`, no `wp/F.3-*` branch): *"CI runs the HA versions
   listed in `docs/development.md` (CI matrix); a row that cannot install its
   version says so."* When WP-F.3 lands its matrix its wording replaces this
   line — stated in the patch header so the owner does not have to remember it.

`.github/copilot-instructions.md` is inside the same patch, regenerated by
`scripts/sync-agent-files.py` on the patched scratch copy. Verified on a fresh
export of `main` **and** of `57901fd`:

```
apply --check on 57901fd  : clean          byte-identical to the patched source:
apply --check on main     : clean            AGENTS.md                       True
                                             .github/copilot-instructions.md  True
sync-agent-files.py --check : pass           pytest tests/meta -q --no-cov : 25 passed
```

Hook survival: the patch is `git diff -U2`, and every line is written without
trailing whitespace and with a single final newline, so the two rewriting hooks
have nothing to do — `uv run prek run trailing-whitespace --files <patch>` and
`… end-of-file-fixer --files <patch>` both print `Passed` and leave `git status`
empty, i.e. as-generated **is** post-hooks. `-U2` (not the `-U1` of
`guard-bash-push-policy.patch`) is deliberate: at `-U1` each file's last hunk
ends on a blank context line, and the end-of-file hook strips a trailing blank
line from the patch file, which would delete that context line from the hunk.
The blank context lines *inside* the hunks were also tested stripped — `git`
reads an empty line in a hunk as blank context and `git apply --check` stays
clean.

## 4. No guard patch ships here (I-15), and the measurement that replaces it

I-15 reproduces: `git --no-pager push origin main`, `git -P push`,
`git --git-dir=.git --no-replace-objects push` and `git -C . tag v1` all exit 0
today. The push rule tolerates only `-C`, `-c`, `--git-dir`, `--work-tree`
between the command and `push` (`guard_bash.sh:30`); the tag rule needs the
subcommand immediately after `git` (`:42`).

F-QUEUE is explicit that this file is not written per repository: *"F.5's guard
patch is regenerated from aioloxone WP-F.2's result (take that file, do not
hand-merge)."* That result does not exist on library `main`:

```
$ git -C ~/github/aioloxone branch --merged main | grep F.2   -> nothing (unmerged)
$ git -C ~/github/aioloxone show main:scripts/guard/guard_bash.sh | grep -c no-pager -> 0
$ git -C ~/github/aioloxone ls-tree --name-only main docs/provenance/owner-patches/
   -> 01..04 only; 05-guard-root-and-segments.patch (the global-option
      normalisation that library's own WP-F.2 prompt promises) is not there yet
```

and the guard is currently **not** drifted — all seven files hash-identical to
library `main` (`guard_bash.sh` is `5f927df8dc7b…` in both). So the only way to
ship "the final guard wording" today is to invent it here, which is the
hand-merge the queue forbids: two copies of a guard that fail differently.
WP-F.5 therefore ships the cases and the recipe, not the pattern —
`README-F.5.md` §2 has the command sequence (export the library file, cut the
diff, run the cases before and after) and the note that the new cases must be
mirrored into the library's own case script, which is **not** the shared file
(library `3ef413f0…`, here `0dbf3bd9…`).

Both halves of the proof, verbatim:

```
$ bash docs/provenance/owner-patches/guard-push-cases.sh          # guard on main
FAIL  want deny  got allow git --no-pager push origin main
FAIL  want deny  got allow git -P push
FAIL  want deny  got allow git --git-dir=.git --no-replace-objects push
FAIL  want deny  got allow git -C . tag v1
FAIL  want deny  got allow git --no-pager tag v1
5 push guard case(s) wrong                                             (28 pass, exit 1)

$ bash docs/provenance/owner-patches/guard-push-cases.sh --guard <scratch guard>
all push guard cases behave                                            (33 pass, exit 0)
```

The scratch guard is a copy of `scripts/guard/guard_bash.sh` with an
option-run tolerant pattern, in a throwaway directory under the session temp
dir. It is **not** in this repository, not in a patch and not the deliverable;
it exists only to show the five cases are satisfiable without weakening the 28
cases around them — including `git pushy --version`,
`git checkout -b wip push-notes`, `git -C . tag -l` and
`git --no-pager tag --list`.

## 5. Non-vacuity, the docs way (README §4.8 item 3)

There is no test to fail here, so each corrected claim was re-derived from the
source of truth instead of asserted, and the derivation is reproducible:

- **I-14** — the table was compared with the prompt file names
  (`WP-B.6-light.md` … `WP-B.24-lock-valve.md`): all 20 rows agree, camera and
  image both `B.22`, lock and valve both `B.24`, sensor `B.11` + `B.12`. Run
  the same way against the pre-fix table it reports every row wrong by one or
  two — that is the defect, re-introduced and seen.
- **I-18** — `.pre-commit-config.yaml` read for its hook ids: no
  `build_strings`; `tests/test_bootstrap.py::test_generated_files_are_current`
  exists and carries no `slow` marker, so it runs in the `pytest-fast` subset —
  the sentence now in the doc. `aioloxone main` declares
  `license = "Apache-2.0"`, which is why "MIT-family" was wrong.
- **I-17** — `entry.py` / `runtime.py` / `devices.py` / a thin `__init__.py`
  are WP-B.3's deliverables (`WP-B.3-entry-runtime-harness.md:104-139`), and
  `grep -c coordinator` over that prompt is `0`; the gate is
  `scripts/check_coverage.py`'s own docstring plus the `coverage-gate` CI step.
- **I-15** — the before/after guard runs in §4: defect present → 5 failures;
  normalised option run → 0.
- **I-7 (README part)** — the zip layout is WP-F.2's promise, not something
  this package measured; the README now matches what F-QUEUE says HACS
  extracts and gives the user one checkable detail (`manifest.json` at the zip
  root).

## 6. Evidence tags

No protocol or hardware claim is made or repeated here, so no `LC-<n>` entry is
added or needed: not one changed line describes Miniserver behaviour. Every
assertion is a file or a command.

- **[D]** `aioloxone main:pyproject.toml` (`license = "Apache-2.0"`) and
  `main:LICENSE`; `WP-B.3-entry-runtime-harness.md:104-139`;
  `scripts/check_coverage.py` docstring; `.pre-commit-config.yaml`;
  `docs/rework/prompts/README.md` §4.8; library
  `main:docs/rework/prompts/WP-F.2-clean-room-enforcement.md` deliverable 1
  ("`git` global options (`-C`, `--git-dir`, `--work-tree`, `-c`,
  `--no-pager`) are normalised before matching subcommands").
- **[O]** the sha256 byte-identity table of the seven `scripts/guard/` files;
  the `0` from `grep -c no-pager` on library `main`; `branch --merged main`;
  both guard case runs; the pytest / prek / mypy / ruff output; the
  patched-scratch results; `ls custom_components/loxone_miniserver/` (no
  `coordinator.py`).
- **[R] / [X] / [I]** none. Nothing was inferred about a device and nothing
  came from an external document.

## 7. Deviations from the package

1. **`F.5-guard-git-global-options.patch` is not delivered** (§4). The package
   lists it; the queue's byte-identity rule and the state of library `main`
   make it impossible to deliver as specified, and inventing the wording is the
   hand-merge the queue forbids. The alternative — a hand-written pattern the
   owner then reconciles in two repositories — was rejected. The cases, the
   reason, the recipe and the owner question (§8) are delivered instead.
   **Every other deliverable of the package is delivered.**
2. **`docs/provenance/README.md` touched beyond the listed file scope.** The
   package names `docs/integration.md`, `README.md`, `docs/development.md:10`
   and the owner patches; the index of the directory my deliverables land in
   claimed "25 command lines … Seven fail against today's guard, none after the
   patch", which stopped being true when the push-policy patch was applied at
   `0a729d0` and again when the cases grew to 33. Corrected, minimally. WP-F.2
   and WP-F.3 ship patches into the same directory, so expect a small conflict
   on that list at merge time; the merge should keep both new entries.
3. **`docs/provenance/owner-patches/README-F.5.md` added** (not in the
   deliverable list) because WP-F.2 established that convention for a package's
   own patch note; the patch header carries the same reason in short.
4. **`CHANGELOG.md` untouched**, on purpose: it is outside this package's file
   scope (WP-F.4 did the same and said so). Suggested line for the merger,
   under `## Unreleased` → `### Changed`: *"The documentation matches the
   repository again: the platform table names the work packages that build each
   platform, the install steps describe the release zip as it will be, the prek
   hook list is the real one, and the guard case script records the `git`
   global-option spellings it does not yet catch (WP-F.5; I-14, I-15, I-17,
   I-18)."*
5. **The 2026.11.0b0 runner was executed** although the package allows
   reporting it as "not needed: no code change" — it is green and costs a
   second.

## 8. For the owner (one decision)

**Guard, I-15.** The five failing cases stay failing until the shared guard
changes. Do you (a) merge aioloxone WP-F.2 and let `README-F.5.md` §2 cut the
integration patch from the library file — one pattern, both repositories, the
byte-identity rule intact — or (b) want an integration-side pattern now as a
stopgap, accepting that the two guards differ until the library catches up?
WP-F.5 chose to wait and says so in three places (patch note, case-script
header, provenance index). If the answer is (b), say it in the review and the
next F.5 run cuts the pattern in one sitting: the cases and the scratch proof
are already here. Nothing else in the branch depends on the answer.

**For the merger:** the branch base is `57901fd` and `main` is at `1a02973`
(WP-F.4 merged). Merging brings F.4's twelve extra tests, so the post-merge
battery should read **90 passed, 24 skipped**, not the 78 above.

## 9. Review hand-off

`docs/rework/queue/REVIEW-template.md` applies unchanged: diff
`main..wp/F.5-docs-and-guard-drift` (7 commits, no runtime code), re-run §2,
re-run one non-vacuity proof — the guard cases are the cheap one (§4), the
platform-table derivation the second (§5) — check
`git log main..HEAD --format=%B` for attribution and DCO trailers (none; the
grep in the template prints nothing), and note that `git status` was empty at
every commit, so no protected file rode along (`protected-files` passed seven
times). The two owner patches under `docs/provenance/owner-patches/` are
applied by a human, never here.
