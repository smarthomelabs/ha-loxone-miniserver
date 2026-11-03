# Owner patches from WP-F.5 (docs, AGENTS.md and guard drift)

One patch for a protected file (`AGENTS.md`, finding I-17), the guard case
script that writes down the hole WP-F.5 was not allowed to patch here
(finding I-15), and the doc corrections themselves (I-14, I-18, the README
half of I-7), which are ordinary commits on the branch. Nothing else is
protected and nothing was touched in `scripts/guard/`.

```bash
git apply docs/provenance/owner-patches/F.5-agents-md.patch
git diff                      # read it
bash docs/provenance/owner-patches/guard-push-cases.sh
```

`F.5-agents-md.patch` touches `AGENTS.md` and the generated
`.github/copilot-instructions.md` only, so it neither depends on nor conflicts
with `README-F.2.md`'s patches; apply in any order. It applies with
`git apply --check` on `main` and on the branch base `57901fd`, and it still
applies after `trailing-whitespace` and `end-of-file-fixer` have rewritten the
patch file itself (report `docs/rework/reports/WP-F.5.md` §5).

## 1. `F.5-agents-md.patch` — AGENTS.md says what the tree does (I-17)

Three claims in the file every agent reads first are wrong or about to be:

1. **Repository map** (`AGENTS.md:32-34`). Setup/unload/migrate in
   `__init__.py`, availability in `coordinator.py`. WP-B.3 - the harness every
   later B-WP builds on - delivers `entry.py` (the three entry functions),
   `runtime.py` (`LoxoneRuntime`, `type LoxoneConfigEntry`) and `devices.py`
   (hub `DeviceInfo`), keeps `__init__.py` thin, and has no coordinator:
   availability is one pushed connection signal, not a polled update. The map
   now says that and drops the `coordinator.py` line rather than marking it
   "none: push only" - a map line for a file that must not exist invites
   someone to create it.
2. **Commands** (`AGENTS.md:51`). "`uv run pytest` - full suite + coverage
   gate". The gate is not in pytest: `uv run pytest` prints coverage and writes
   `coverage.json`, `uv run python scripts/check_coverage.py` is the gate
   (> 95 % per module, 100 % `config_flow.py` and `diagnostics.py`, CI step
   `coverage-gate`). Two lines now, each doing one job.
3. **CI** (`AGENTS.md:59-60`). "CI tests the minimum HA from `hacs.json`, the
   latest and the beta" is not true (I-4: every row installs what
   `pytest-homeassistant-custom-component` pins, 2026.10.4). The patch uses
   the neutral sentence the package prescribes, because
   `docs/rework/reports/WP-F.3.md` did not exist when WP-F.5 ran: *"CI runs
   the HA versions listed in `docs/development.md` (CI matrix); a row that
   cannot install its version says so."* When WP-F.3 lands, its wording
   replaces this line.

**When to apply:** the commands and CI lines are true of the repository today;
the map describes WP-B.3's layout. `coordinator.py` is not in the tree and
nothing in B.3 names it, so that line is wrong on its own; `entry.py`,
`runtime.py` and `devices.py` arrive with B.3, so apply this with or after
B.3's merge and the map stays a description rather than a promise.

`.github/copilot-instructions.md` is regenerated inside the patch (it is AGENTS.md
plus a review preamble - Copilot reads that file, not AGENTS.md), so
`agent-files` and `agent-files-test` are green on the owner's first commit
after applying.

## 2. Why there is no guard patch in WP-F.5 (I-15)

The finding reproduces. Against `scripts/guard/guard_bash.sh` on `main`, each
of these exits 0:

```
git --no-pager push origin main              git -P push
git --git-dir=.git --no-replace-objects push git -C . tag v1
```

`guard-push-cases.sh` carries them as deny cases (plus `git --no-pager tag v1`)
and three allow cases that must stay allowed - `git --no-pager log`,
`git -C . tag -l`, `git --no-pager tag --list` - so a future pattern cannot fix
the hole by turning the guard into a wall. Five of the 33 cases fail on today's
guard; that is I-15, and it is the only thing this script now reports as
broken (the seven cases `guard-bash-push-policy.patch` closed were applied at
`0a729d0` and pass).

WP-F.5 deliberately does **not** ship the pattern. F-QUEUE is explicit:

> Guard scripts stay byte-identical with the library: F.5's guard patch is
> regenerated from aioloxone WP-F.2's result (take that file, do not hand-merge).

All seven files in `scripts/guard/` are byte-identical to `aioloxone main`
today (sha256, checked one by one; `guard_bash.sh` is `5f927df8…` in both), and
the fix is not on library `main` yet: `wp/F.2-clean-room-enforcement` is not
merged, its guard has no global-option handling at all
(`git -C ~/github/aioloxone show main:scripts/guard/guard_bash.sh | grep -c no-pager`
prints `0`), and `05-guard-root-and-segments.patch` - the library's own
"git global options (`-C`, `--git-dir`, `--work-tree`, `-c`, `--no-pager`) are
normalised before matching subcommands" - is not there either. Writing an
integration-side pattern would be the hand-merge the queue forbids: two copies
of a guard whose only job is to fail the same way in both repositories.

WP-F.5 therefore ships the measurement and leaves the pattern to the library.
When aioloxone WP-F.2 merges, regenerate from it - do not merge by hand:

```bash
cd ~/github/ha-loxone-miniserver                       # clean main
git -C ~/github/aioloxone show main:scripts/guard/guard_bash.sh > /tmp/guard_new.sh
cp /tmp/guard_new.sh scripts/guard/guard_bash.sh
git diff -U2 -- scripts/guard/guard_bash.sh > /tmp/F.5-guard-git-global-options.patch
git checkout -- scripts/guard/guard_bash.sh            # keep the tree clean
# before: five failures; after applying: "all push guard cases behave"
bash docs/provenance/owner-patches/guard-push-cases.sh
git apply /tmp/F.5-guard-git-global-options.patch
bash docs/provenance/owner-patches/guard-push-cases.sh
```

Then mirror the five deny and three allow cases into the library's own
`docs/provenance/owner-patches/guard-push-cases.sh`: unlike the guard, that
script is **not** the shared file - it differs between the repositories
already (the library's prints `3ef413f0…`, this one `0dbf3bd9…`, compare with
`git -C ~/github/aioloxone show main:docs/provenance/owner-patches/guard-push-cases.sh | shasum -a 256`),
so the edit is deliberately made twice instead of copied across.

The cases are not wishful: against a throwaway guard copy that tolerates any
run of git global options between `git` and the subcommand, all 33 cases pass,
including every allow case that must stay allowed (report WP-F.5 §3). That copy
lives in a scratch directory only; it is not in this repository and is not the
deliverable.
