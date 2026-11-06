READY FOR THE OWNER APPLY — `pytest-homeassistant` 2026.11.0 final is out and the patches are cut for it

| | |
|---|---|
| Package | WP-I.2 — move the test toolchain to core's `pytest-homeassistant` |
| Branch | `wp/I.2-pytest-homeassistant`, base `main@a10380262b2eb40adaad03c5d71d617ed3a0615e` |
| Commits | `64970b5` (the four owner patches), `112fb9f` (docs + decision + CHANGELOG), `bb159d1` (this report), the REVIEW-I.2 fix round `573360b` `92838dd` `7a2ce5a` `48534ac` (findings 1-4), `c0c3926` (§0), and this commit (§0.1, the final-release round) |
| Review | `docs/rework/reports/REVIEW-I.2.md` on `review/I.2-findings` (`62d6c25`): **REVIEWED — PARKED (branch ready, dependency missing)**; its §9 findings 1-4 are fixed in §0, finding 5 is lane housekeeping owned by the orchestrator. The parked reason no longer holds — the dependency arrived; §0.1 is the delta |
| Branch state | rule 12 green as committed — 134 passed / 25 skipped, mypy clean, 18 prek hooks Passed (re-measured in §0.1); no protected file committed. The **patched** tree is green on the floor too: 135 passed / 24 skipped, floor test asserting (§0.1) |
| Blocked on | **nothing.** `pytest-homeassistant==2026.11.0` (final) is on PyPI, uploaded 2026-11-05T13:03:47Z — the one unmet dependency of this package is met, and the four patches now pin it |
| Library ref | `../aioloxone` detached at library `main`; `main` moved again since §0 (**4a551e9 → fd545dd**), the sibling was moved to `fd545ddc561645bbf8e7bc2df1c64792509cfdf7` and `bash scripts/check-aioloxone-ref.sh` prints `OK: … == …aioloxone@main`. The `uv.lock` hunk cut in §0.1 records that sha's dev group (finding J-3) |

## 0. Fix round after REVIEW-I.2 (findings 1-4)

The review came back **REVIEWED — PARKED** with five non-blocking findings.
1-4 are fixed in this round; 5 (the `$TMPDIR/wp-i2/ha-patch` and `ha-main`
worktrees still registered against the shared checkout) is lane housekeeping
the orchestrator owns and is closing outside this branch, so nothing here
touches it.

| finding | what changed |
|---|---|
| 1 | §5 now says how Non-vacuity 1 was staged — old plugin, **plus the new floor assertion in a copy of `tests/test_bootstrap.py` that keeps the old imports** — and the same clause is in the `Non-vacuity (WP-I.2)` docstring paragraph that `I.2-imports.patch` installs. In a fully patched tree the renamed `conftest.py` import aborts collection first, so the printed pytest line cannot reach that assertion there; the aborted collection is Non-vacuity 2. |
| 2 | `docs/development.md` and `CHANGELOG.md` label the "Home Assistant 2026.11.0 final + plugin 2026.11.0b6" measurement as a scratch-venv pair built with `--no-deps`: that pair is not installable (the b6 wheel pins `homeassistant==2026.11.0b6`), the installable pair today is `homeassistant==2026.11.0b6` + plugin `2026.11.0b6`. §5 and `PROBE-ha-2026-11-0.md` already said this; the two summaries did not. |
| 3 | `I.2-uv-lock-switch.patch`, "Owner step" block: the library sha this lane saw (`4a551e93a9497ac9e20b48bd75bd39fb489dbbc5`), the sha `main` carried at review (`79717e809f7e2bc39b83dfa498e6cc09335c7e0d`), and the instruction to record the sha the owner's own `uv lock` ran against in the owner-patch commit message (finding J-3). |
| 4 | `I.2-ci-matrix.patch` hoists the leftover-phcc refusal above `case "${{ matrix.ha }}"`, so `min`, `latest` **and** `beta` refuse a stale phcc; `docs/development.md` and `CHANGELOG.md` no longer describe it as a `min`-row check. |

Findings 1 and 4 change patch **content**, so §3's sha256 table is
re-recorded and §4's `--check` loop re-run. **`REVIEW-I.2.md` §6 still lists
the pre-fix-round shas; they are stale — §3 of this report is the
authoritative list.** Base (`main@a103802`), apply order and file sets are
unchanged.

Both patches were regenerated, not hand-edited: applied to a throw-away
worktree at `main@a103802`, edited there, re-diffed with the original context
width (`-U3` for the imports patch, `-U2` for the CI patch — the
end-of-file-fixer reason in its own header). There the four hunks still apply
cleanly and touch the same 11 files, `ruff check` says `All checks passed!`
and `ruff format --check` `25 files already formatted`, and the patched
`ci.yaml` still parses (`yaml.safe_load`: 10 test-job steps, matrix
`[min, latest, beta]`, no `env` on the pytest step) with `bash -n` clean on
every patched `run:` block. That worktree was removed and `git worktree
prune` run: nothing of this round stays registered.

Rule 12 re-measured on the fix-round tip: `uv run --frozen prek run
--all-files` → 18 hooks, all Passed; `uv run --frozen pytest -q` → **134
passed, 25 skipped** (coverage TOTAL 36 stmts 100 %); `uv run --frozen mypy`
→ `Success: no issues found in 26 source files`; `scripts/check_coverage.py`
→ gate passed for 4 modules. Nothing under `custom_components/` or `tests/`
changed in this round, which is why the counts are identical to §4.

## 0.1 The final release: re-cut, measured, nothing blocked (2026-11-06)

**The dependency arrived.** `https://pypi.org/pypi/pytest-homeassistant/json`,
fetched in this run, reports `info.version: 2026.11.0`; the final was uploaded
2026-11-05T13:03:47Z, next to the 2020 squats `0.1.0`-`0.1.3` and the betas
`2026.11.0b4`-`b6`. The published wheel
(`pytest_homeassistant-2026.11.0-py3-none-any.whl`, read with `unzip -p …
dist-info/METADATA`) says `Requires-Python: >=3.14.2` and
`Requires-Dist: homeassistant==2026.11.0` plus exact pins
`bleak-retry-connector==4.7.1`, `freezegun==1.5.5`, `paho-mqtt==2.1.0`,
`pytest==9.0.3`, `pytest-aiohttp==1.1.1`, `pytest-asyncio==1.4.0`,
`pytest-freezer==0.4.9`, `pytest-socket==0.8.1`, `pytest-xdist==3.8.0`,
`requests-mock==1.12.1`, `respx==0.23.1`, `syrupy==6.1.1`. Two beliefs the
previous cut inferred from b6 are now measured on the final: the wheel ships
**no `py.typed`** marker, so the mypy override in `I.2-uv-lock-switch.patch`
is still needed; and the plugin's own metadata still tells consumers to carry
`addopts = "-p no:respx"`, so that hunk stands verbatim. What the final
changes in substance is the lock: a plain `uv lock` resolves the floor pair
with no `--prerelease=allow` switch, so `I.2-uv-lock-switch.patch` can - and
now does - carry `uv.lock`.

**Library ref first.** `git -C ../aioloxone checkout --detach $(git -C
~/github/aioloxone rev-parse main)` moved the sibling `4a551e9 -> fd545dd`
(library `main` again; §0 saw `4a551e9`, the review saw `79717e8`).
`bash scripts/check-aioloxone-ref.sh` → `OK: aioloxone resolves to
…/wt/I.2/aioloxone at fd545ddc561645bbf8e7bc2df1c64792509cfdf7 ==
…/github/aioloxone@main`, and `tests/meta` there is **30 passed**, so the
vendored skills did not drift with it.

**What was re-cut, and what was not.** Only `I.2-uv-lock-switch.patch`. The
`pyproject.toml` and `requirements/ha-min.txt` pins did not move (the previous
cut already wrote `2026.11.0`, which is now a real version); the b6 evidence in
its comments and header is replaced by the final-wheel evidence above, and the
patch gained its lock hunk. The other three patches are byte-identical to the
shas §3 recorded, so §3's apply order still holds.

### Patch table as of this round (authoritative - supersedes §3 and `REVIEW-I.2.md` §6)

| # | patch | sha256 | files | this round |
|---|---|---|---|---|
| 1 | `I.2-imports.patch` | `3bae551e123b414216f320e12f9628a70164a1ee95ca017896155d84dbc476f5` | `tests/**` (6 files) | unchanged |
| 2 | `I.2-uv-lock-switch.patch` | `78ead38b6319254b3b3cc8b7e204e14ce19c04706915bc991ee0c7716509ebc6` | `pyproject.toml`, **`uv.lock`**, `requirements/ha-min.txt` | **re-cut** |
| 3 | `I.2-ci-matrix.patch` | `dd5912cad0823f0a75136a6dd112378e0809dd30c5f7ecdfacdf268072642ede` | `.github/workflows/ci.yaml` | unchanged |
| 4 | `I.2-agents-md.patch` | `6661258cd7215e4f279b4d46fdb21c9807fa3fc5331b80f5fede8caaafba3013` | `AGENTS.md`, `.github/copilot-instructions.md` | unchanged |

Base `main@a10380262b2eb40adaad03c5d71d617ed3a0615e`, apply order 1 → 2 → 3 →
4 with 1+2 in one commit (each alone is red) - unchanged. Re-verified twice in
this round: on the branch tip (`git apply --check` → four `ok` lines, the §4
loop) and, this time without registering a worktree - `git archive
main@a103802 | tar -x` into `$TMPDIR`, so REVIEW-I.2 finding 5 cannot recur -
where all four `--check` clean **and** a real `git apply` of all four in order
succeeds. The three files the patch relocks are byte-identical between
`a103802` and this tip (`git diff a103802 HEAD -- pyproject.toml uv.lock
requirements/ha-min.txt` → empty), which is why the base needed no re-cut.

**The lock hunk, and which library sha it carries (finding J-3).** 3642 →
3189 lines, revision 3, `requires-python >=3.14.2` unchanged. Generated by
`uv lock` in this worktree with `../aioloxone` at `fd545dd`, then restored
with `git restore pyproject.toml uv.lock requirements/ha-min.txt`. It adds
`pytest-homeassistant 2026.11.0`, the Home Assistant 2026.11 httpx-alias chain
(`httpcore2`, `httpx2`, `httpx2-jsfetch`) and `pyserial`; moves `homeassistant
2026.10.4 -> 2026.11.0` and eight other transitive pins (`cryptography`,
`hass-nabucasa`, `orjson`, `pillow`, `python-slugify`, `securetar`, `uv`,
`zeroconf`); drops `pytest-homeassistant-custom-component` and the 32 packages
only it needed (`nab` and its four subpackages, `numpy`, `pydantic`,
`pydantic-core`, `pygithub`, `pipdeptree`, `pytest-codspeed`, `pytest-picked`,
`pytest-timeout`, `pytest-unordered`, `rich`, `tqdm`, `tomli`, `tomli-w`,
`unidiff`, …); leaves `pytest-cov 7.1.0` and `respx 0.23.1` where they were -
`respx` is now the plugin's dependency, which is precisely why `-p no:respx`
is load-bearing. The hunk also carries the J-3 drift, visibly: `aioloxone`'s
`[package.metadata.requires-dev] dev` gains `hypothesis`, `mutmut`,
`pytest-benchmark` and `types-jsonschema` because library `main` moved. An
owner whose sibling sits elsewhere should re-run `uv lock` on the sha they
intend and record that sha in the owner-patch commit message; the patch header
says so.

### The patched tree on the final pair - scratch copy, not branch verification

`/tmp/claude-501/i2-verify`: this worktree copied without `.venv`/`.git`, with
`../aioloxone` reachable as a sibling symlink to the library worktree at
`fd545dd`; all four patches applied in order, then `uv sync`. Deleted after
the run, together with the `/tmp/claude-501/aioloxone` symlink.

```
installed: homeassistant 2026.11.0, pytest-homeassistant 2026.11.0,
           pytest-homeassistant-custom-component ABSENT, pytest 9.0.3,
           syrupy 6.1.1, respx 0.23.1, freezegun 1.5.5, pytest-cov 7.1.0,
           python 3.14.8

$ uv sync                     # clean install of the patched lock
$ uv sync --frozen            # Checked 133 packages - the lock hunk IS in sync with the patched pyproject
$ uv lock --locked            # Resolved 147 packages in 7ms, nothing to change
$ uv run pytest -q
135 passed, 24 skipped, 7 warnings in 4.72s      # coverage TOTAL 36 stmts 100 %
$ HA_REQUIRE_FLOOR=1 uv run pytest -q tests -k floor
1 passed, 158 deselected, 5 warnings in 0.15s
$ uv run pytest -q tests/test_bootstrap.py --no-cov
13 passed, 5 warnings in 0.22s
$ uv run ruff check .
All checks passed!
$ uv run ruff format --check .
25 files already formatted
$ uv run mypy .
Success: no issues found in 26 source files
```

135 / 24 equals the probe's and §5's b6 numbers, and the +1 pass / −1 skip
against the branch's 134 / 25 is exactly the floor gate: `pytest -q -rs` shows
all 24 skips as `tests/test_quality_scale.py` `-> WP-B.x / WP-C.x` ownership
skips, no toolchain skip left. `HA_REQUIRE_FLOOR` survives in
`tests/test_bootstrap.py` only in the docstring that announces its retirement,
so in the command above the env var is a no-op and the pass is unconditional -
which is what the next block proves is not vacuous.

**Non-vacuity on the floor, on the final pair.** Raising the declared floor in
the scratch copy fails the gate; restoring it (byte-identical, `diff` against
the worktree empty) passes again. No env var, no old plugin, no staged copy:

```
$ python3 -c "… hacs.json homeassistant 2026.11.0 -> 2026.12.0 …"
$ uv run pytest -q tests/test_bootstrap.py::test_toolchain_meets_floor --no-cov
E       AssertionError: the test toolchain runs Home Assistant 2026.11.0, below the floor 2026.12.0 declared in hacs.json: the plugin pin in pyproject.toml and requirements/ha-min.txt must move to pytest-homeassistant==2026.12.0 (docs/development.md 'Test toolchain')
E       assert (2026, 11) >= (2026, 12)
FAILED tests/test_bootstrap.py::test_toolchain_meets_floor - AssertionError: ...
1 failed, 5 warnings in 0.13s
$ # hacs.json restored
1 passed, 5 warnings in 0.08s
```

That replaces §5's staged `suite-old` route for Non-vacuity 1 in a fully
patched tree: the assertion is reachable there because the tree runs on the
floor and the floor is read from `hacs.json`.

**CI rows, measured against the final.** The `min` row's install list is exact
and already satisfied: `uv pip install --dry-run -r requirements/ha-min.txt`
against the patched venv → "Would make no changes". The patched `ci.yaml`
still parses (`yaml.safe_load`: `test` matrix `['min', 'latest', 'beta']`, 10
steps, `continue-on-error` only for `beta`). The min-row floor gate was run as
a unit with `homeassistant.const.__version__` stubbed - the block is pure
version logic, so this tests the gate without a fourth venv:

```
2026.11.0    -> minimum Home Assistant 2026.11.0 matches hacs.json 2026.11.0
2026.10.4    -> min row ran Home Assistant 2026.10.4, below the hacs.json floor 2026.11.0: …
2026.11.0b6  -> min row ran the pre-release Home Assistant 2026.11.0b6: the floor is the final, …
2026.12.0    -> min row installs 2026.12.0, above the hacs.json floor 2026.11.0: …
```

So `min` turns green with the apply and still refuses below, above and
pre-release: three ways to fail, all load-bearing. The `beta` selector, run
with the patch's own expression on today's PyPI, says `newest matching
pre-release: 2026.11.0b6`, `newest of any kind: 2026.11.0` - see §8 for what
that means now that the lock holds a final.

**What did not work / what a reviewer should know**

- The `prek` `trailing-whitespace` hook rewrote the new patch file once: `git
  diff` writes an empty context line as a single space, the hook stores it
  empty. Applicability above was measured **after** that rewrite, in both
  trees, with a real `git apply` and not only `--check`, so the file as
  committed is the file that was verified. (§0's note about the same hook on
  patches 1-3 was the same effect.)
- `prek run --all-files` was deliberately **not** run in the scratch copy: that
  tree has no `.git`, and `protected-files` / `check_uv_sources` read staged
  state, so anything they reported would be about the harness, not the tree.
  Branch-level rule 12 is re-measured below.
- `uv run --frozen python scripts/check-aioloxone-ref.sh` - the invocation §4
  quoted - dies with `SyntaxError: closing parenthesis ')' does not match
  opening parenthesis '['`: it is a shell script. `bash
  scripts/check-aioloxone-ref.sh` is the correct call, and §4 and
  `docs/development.md` now read that way (the python form is fixed in
  WP-I.3; the transcript below is left as it was measured).
- The `uv.lock` hunk is bound to library `fd545dd` as described above; if the
  sibling moves, re-lock and expect the J-3 dev-group hunk to be the part that
  changes.

**Branch rule 12, re-measured on this round's tip** (only `docs/**` changes
here): `uv run --frozen pytest -q` → **134 passed, 25 skipped** (the committed
phcc toolchain, Home Assistant 2026.10.4 - unchanged from §4); `uv run --frozen
mypy` → `Success: no issues found in 26 source files`; `ruff check` → `All
checks passed!` and `ruff format --check` → `25 files already formatted`; `uv
run --frozen prek run --all-files` → **18 hooks, all Passed**, exit 0; `git
status --short` before this report was written listed the one re-cut patch
file and nothing else.

## 1. The blocker, as measured 2026-11-05 — superseded by §0.1

Kept as history: the final landed 2026-11-05T13:03:47Z, so every "no final"
sentence below describes 2026-11-05, not now.

`https://pypi.org/pypi/pytest-homeassistant/json` (fetched twice in this run,
identical):

| release | uploaded | note |
|---|---|---|
| `0.1.0` | 2020-05-30T23:07:38 | squat: the 2020 Aaron Godfrey plugin that held the name |
| `0.1.1` | 2020-06-16T01:59:32 | squat |
| `0.1.2` | 2020-08-07T00:09:39 | squat |
| `0.1.3` | 2020-08-12T04:51:22 | squat — and this is what PyPI reports as `info.version`, i.e. "latest" |
| `2026.11.0b4` | 2026-11-03T14:15:57 | core plugin |
| `2026.11.0b5` | 2026-11-04T12:38:47 | core plugin |
| `2026.11.0b6` | 2026-11-04T16:39:32 | core plugin, newest |

**No final.** Meanwhile `homeassistant` 2026.11.0 final has been on PyPI since
2026-11-04T18:00:10 (`info.version: 2026.11.0`). The CI pair selector in
`I.2-ci-matrix.patch` states the gap in one line, run for real on 2026-11-05:

```
newest matching pre-release: 2026.11.0b6
newest release of any kind: 2026.11.0b6
```

i.e. the newest version published for **both** names is still a beta. Because
the plugin pins its Home Assistant exactly (published `2026.11.0b6` metadata
reads `homeassistant==2026.11.0b6`, and `requires_python >=3.14.2`), there is
no way to reach the floor with a final Home Assistant until the plugin's final
sync appears. Nothing here is a judgement call: the package's "Depends on" is
unmet, so the dependency, pytest-config, CI and AGENTS.md changes are delivered
as owner patches and never applied.

**If a final appears before this is merged**: say so at the top of the review,
then the owner steps in §3 are the whole remaining job. The branch and the
patches need no re-authoring, only the lock.

## 2. What a reader has today, and what lands with the patches

As committed on this branch (and on `main`): the test group still pins
`pytest-homeassistant-custom-component==0.13.375`, `uv.lock` resolves Home
Assistant **2026.10.4**, `uv run --frozen pytest -q` runs on 2026.10.4,
`tests/test_bootstrap.py::test_toolchain_meets_floor` **skips** (measured
output in §4), the CI `min` row is red by design, and the patched
`venv-ha202611b` runner is still the only local floor proof.

After the owner applies the four patches and re-locks: the plugin pin
`pytest-homeassistant==2026.11.0` installs Home Assistant `2026.11.0` — the
`hacs.json` floor — the floor test asserts unconditionally (no
`HA_REQUIRE_FLOOR` anywhere), the `min` row is green because it installs what
its name says, and `beta` installs a matching pair. `docs/development.md`
"Test toolchain" and `docs/decisions/B.1-ha-floor.md` carry both states
labelled, so nobody has to guess which sentence is which. Measured on the
final pair in a scratch copy: `uv run pytest -q` → **135 passed, 24 skipped**,
the floor test asserting, ruff and mypy clean (§0.1).

## 3. Owner steps, in the one apply order

All four patches are cut against `a103802`, apply cleanly to it **and** to this
branch tip, and are file-disjoint from WP-I.1 (which owns `docs/spec/**` and
the B/C prompts). None of my four files is in WP-I.1's set, so no re-cut is
expected even after WP-I.1 merges; if `main` moves to something that touches
`pyproject.toml`, `requirements/ha-min.txt`, `.github/workflows/ci.yaml`,
`AGENTS.md`, `.github/copilot-instructions.md` or `tests/**`, re-cut that one
patch and re-record its sha256.

| # | patch | sha256 | files |
|---|---|---|---|
| 1 | `I.2-imports.patch` | `3bae551e123b414216f320e12f9628a70164a1ee95ca017896155d84dbc476f5` | `tests/**` (6 files) |
| 2 | `I.2-uv-lock-switch.patch` | `c20a33679dfcdaa06c5b10890f61cf88b92a4459f444501a26b3a8a5b26283aa` | `pyproject.toml`, `requirements/ha-min.txt` || 3 | `I.2-ci-matrix.patch` | `dd5912cad0823f0a75136a6dd112378e0809dd30c5f7ecdfacdf268072642ede` | `.github/workflows/ci.yaml` |
| 4 | `I.2-agents-md.patch` | `6661258cd7215e4f279b4d46fdb21c9807fa3fc5331b80f5fede8caaafba3013` | `AGENTS.md`, `.github/copilot-instructions.md` |

Re-recorded in the REVIEW-I.2 fix round (§0): patches 1, 2 and 3 changed
content, so their sha256 values moved; patch 4 is byte-identical to the file
the review hashed. `REVIEW-I.2.md` §6 still lists the pre-fix-round values —
they are stale, **this table is the authoritative list** (base, apply order
and file sets are unchanged).

**Superseded by §0.1.** Since the final arrived, `I.2-uv-lock-switch.patch`
was cut a third time: sha256
`78ead38b6319254b3b3cc8b7e204e14ce19c04706915bc991ee0c7716509ebc6`, file set
`pyproject.toml`, **`uv.lock`**, `requirements/ha-min.txt`. Patches 1, 3 and 4
keep the values above byte-for-byte, so only row 2 of this table is stale —
**§0.1's table is the authoritative list** from 2026-11-06.

```bash
# 0. no wait: pytest-homeassistant 2026.11.0 (final) is on PyPI (see §0.1)
git apply docs/provenance/proposed-patches/I.2-imports.patch        # tests/**
git apply docs/provenance/proposed-patches/I.2-uv-lock-switch.patch # pyproject + uv.lock + ha-min  (1+2 land in ONE commit: neither is green alone)
uv sync --frozen                     # no `uv lock` needed: the patch carries the lock (measured: uv lock --locked is clean)
uv run --frozen pytest -q                     # 135 passed / 24 skipped, floor test PASSING (§0.1, measured on exactly this pair)
git apply docs/provenance/proposed-patches/I.2-ci-matrix.patch     # .github/workflows/ci.yaml
git apply docs/provenance/proposed-patches/I.2-agents-md.patch     # AGENTS.md + generated copy
uv run --frozen prek run --all-files
uv run --frozen pytest -q
```

`I.2-ci-matrix.patch` sits after `F.2-ci-checkout.patch`, `F.3-ci-matrix.patch`
and `G.3-ci-beta-row.patch`, which are already on `main` (its context is that
state; `git apply --check docs/provenance/owner-patches/G.3-ci-beta-row.patch`
correctly fails today because it is applied). `I.2-agents-md.patch` includes
the regenerated `.github/copilot-instructions.md` hunk; applying only the
AGENTS.md half and running `uv run python scripts/sync-agent-files.py` gives
the same result (that is how the hunk was produced).

Owner steps that are **not** in any patch:

- Delete or retire `~/Library/Caches/pyloxone/venv-ha202611b`, its
  `pytest-ha2026.11b` runner and `venv-ha202611b.PATCHED` (agents never touch
  that cache). `docs/development.md` now says the switch-over retires them;
  `README-G.3.md`'s J-14 refresh step becomes moot — that file is protected, so
  it is listed as a request in §9.
- Move the four files from `docs/provenance/proposed-patches/` to
  `docs/provenance/owner-patches/` when applying (the 2026-11-04 delivery
  ruling).

## 4. Branch verification (rule 12, on the branch as committed)

```
$ uv run --frozen pytest -q
134 passed, 25 skipped, 2 warnings in 5.32s        # coverage: TOTAL 36 stmts 100%
$ uv run --frozen mypy
Success: no issues found in 26 source files
$ uv run --frozen ruff check . && uv run --frozen ruff format --check .
All checks passed!
25 files already formatted
$ uv run --frozen prek run --all-files
18 hooks, all Passed/Skipped (PREK EXIT=0), including mypy --strict,
protected files, guard parity, agent files in sync, agent files meta test and
pytest (fast subset, no network)
$ bash scripts/check-aioloxone-ref.sh      # not python - the finding above, applied (WP-I.3)
OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/I.2/aioloxone at
4a551e93a9497ac9e20b48bd75bd39fb489dbbc5 == /Users/alexandergeeraerts/github/aioloxone@main
$ git status --short            # empty after every commit; uv.lock/pyproject.toml untouched
```

The 25th skip is the floor gate, which is the interim truth, stated by the test
itself:

```
SKIPPED [1] tests/test_bootstrap.py:220: Home Assistant 2026.10.4 is below the declared floor 2026.11.0: no pytest-homeassistant-custom-component release tracks the floor yet (phcc switch-over pending, docs/development.md); HA_REQUIRE_FLOOR=1 turns this skip into a failure - the CI min row sets it
```

Patch applicability, the package's own loop, on the branch tip:

```
$ for p in docs/provenance/proposed-patches/I.2-*.patch; do git apply --check "$p" && echo "ok $p"; done
ok docs/provenance/proposed-patches/I.2-agents-md.patch
ok docs/provenance/proposed-patches/I.2-ci-matrix.patch
ok docs/provenance/proposed-patches/I.2-imports.patch
ok docs/provenance/proposed-patches/I.2-uv-lock-switch.patch
```

and in a throw-away worktree at `main@a10380262b2eb40adaad03c5d71d617ed3a0615e`
(`git worktree add --detach $TMPDIR/wp-i2/ha-main main`, GIT_* scrubbed), all
four `git apply --check` clean and the worktree left clean. Extra checks on the
patched content, run in a second throw-away worktree with the hunks applied:
patched `ci.yaml` parses (`yaml.safe_load`: 10 test-job steps,
matrix `[min, latest, beta]`, no `env` left on the pytest step) and its three
`run:` blocks pass `bash -n`; patched `pyproject.toml`/`ha-min.txt` parse;
`tests/meta` there is **30 passed** with the AGENTS.md hunk applied, so
`sync-agent-files.py --check` and the agent-file budget survive the rewrite.

## 5. Scratch-venv evidence — NOT branch verification

> Kept as the b6-era measurement. §0.1 measures the same thing on the **final**
> pair, with a real install (`--no-deps` is no longer needed at all) and the
> numbers this section predicts.

Every number in this section comes from throw-away venvs under `$TMPDIR/wp-i2`
(plain `python3.14 -m venv` + `pip`, probe precedent; the repo venv, `uv.lock`
and `pyproject.toml` were never touched — `git status --short` stayed empty).
They show what the **patches** do; they are not the branch's verification and
must not be quoted as such. The wanted pair — HA 2026.11.0 **final** + plugin
**2026.11.0 final** — is unobtainable until the release exists; the closest
real pair is HA 2026.11.0 final + plugin `2026.11.0b6`, installed as
`homeassistant==2026.11.0` + the plugin's exact dep pins + the plugin
`--no-deps` (the probe's recipe; `--no-deps` is a scratch-only device and is
forbidden in CI).

```
$ PYTHONPATH=$TMPDIR/wp-i2/aioloxone/src:. $TMPDIR/wp-i2/venv-new/bin/python -m pytest -q
135 passed, 24 skipped, 7 warnings in 4.19s     # HA 2026.11.0 + plugin 2026.11.0b6, imports + -p no:respx patched
```

Exactly the probe's counts (135/24/0), and the 24 skips are the same
`-> WP-B.x / WP-C.x` ownership skips, not toolchain skips — which is the point:
the patches reproduce the probe's one-line-per-file delta and nothing else.

```
$ ... -m pytest tests/test_bootstrap.py -q --no-cov
13 passed                      # floor test PASSES on the floor, with and without HA_REQUIRE_FLOOR set
```

Non-vacuity 1 — the retired skip branch is load-bearing. Old toolchain
(`phcc==0.13.375`, which installs Home Assistant 2026.10.4), the **new** hard
floor test — the old plugin, plus the new floor assertion in a copy of
`tests/test_bootstrap.py` that keeps the old imports (the staged
`$TMPDIR/wp-i2/suite-old` copy):

```
$ $TMPDIR/wp-i2/venv-old/bin/python -c "...": homeassistant 2026.10.4 / phcc 0.13.375
$ PYTHONPATH=... venv-old/bin/python -m pytest tests/test_bootstrap.py::test_toolchain_meets_floor -q --no-cov
>       assert _year_and_minor(installed) >= _year_and_minor(floor), (
            f"the test toolchain runs Home Assistant {installed}, below the floor {floor} declared in"
            " hacs.json: the plugin pin in pyproject.toml and requirements/ha-min.txt must move to"
            f" pytest-homeassistant=={floor} (docs/development.md 'Test toolchain')"
        )
E       AssertionError: the test toolchain runs Home Assistant 2026.10.4, below the floor 2026.11.0 declared in hacs.json: the plugin pin in pyproject.toml and requirements/ha-min.txt must move to pytest-homeassistant==2026.11.0 (docs/development.md 'Test toolchain')
E       assert (2026, 10) >= (2026, 11)
FAILED tests/test_bootstrap.py::test_toolchain_meets_floor - AssertionError: ...
1 failed in 0.24s
```

No env var involved: the failure is unconditional, which is what §4's on-branch
skip becomes. How that run was staged is part of the evidence: the line above
only reaches the assertion in the staged copy — in a fully patched tree the
renamed `conftest.py` import aborts collection first, and that aborted
collection is Non-vacuity 2. The same clause is in the `Non-vacuity (WP-I.2)`
docstring paragraph `I.2-imports.patch` installs, so a reviewer working from
the test text alone gets the same instruction (REVIEW-I.2 finding 1).

Non-vacuity 2 — the imports are load-bearing: the **unmodified**
tree on the new plugin aborts at collection,
`ImportError while loading conftest '.../tests/conftest.py'` /
`tests/conftest.py:31: in <module> from pytest_homeassistant_custom_component.common import MockConfigEntry` /
`E   ModuleNotFoundError: No module named 'pytest_homeassistant_custom_component'`.

Non-vacuity 3 — `-p no:respx`. Today the suite passes without the flag
(`135 passed, 24 skipped`), because pytest happens to register
`pytest_homeassistant.bootstrap` before `respx.plugin`. Force the other order
and the alias clash is fatal, verbatim:

```
$ ... -m pytest -p respx tests/test_bootstrap.py -q --no-cov
  File ".../pytest_homeassistant/__init__.py", line 6, in <module>
    import homeassistant  # noqa: F401
  File ".../homeassistant/__init__.py", line 12, in <module>
    httpx2.alias_httpx()
  File ".../httpx2/_alias.py", line 51, in _alias
    raise RuntimeError(f"{alias} was already imported; call `alias_httpx()` before any `import {alias}`.")
RuntimeError: httpx was already imported; call `alias_httpx()` before any `import httpx`.
```

So the flag is not superstition: it removes an import-order dependency that B.3's
HTTP tests would otherwise inherit silently.

Beta wrapper (deliverable 4, "only if the probe shows it is still needed"):
with the new plugin a plain run and the old wrapper both work —

```
$ venv-new/bin/python -c "import homeassistant, sys, pytest; sys.exit(pytest.main(sys.argv[1:]))" tests/test_bootstrap.py -q --no-cov
13 passed, 6 warnings in 0.24s
$ venv-new/bin/python -m pytest tests/test_bootstrap.py -q --no-cov
13 passed, 5 warnings in 0.24s
```

so the wrapper is **not needed** and `I.2-ci-matrix.patch` drops it. Two probe
claims did not reproduce on the published b6 wheel and are corrected here
rather than repeated: a standalone `python -c "import pytest_homeassistant.common"`
exits 0 (no `patch_recorder` assertion), and importing `homeassistant` before
pytest is tolerated rather than fatal. The probe's warning that a beta-pinned
lock would *fail* the `min` row is also wrong for the shipped step —
`key("2026.11.0b6") == key("2026.11.0")` — which is exactly why
`I.2-ci-matrix.patch` adds a pre-release rejection to that step (flagged in the
patch header as the one addition beyond the letter of deliverable 4, so a
reviewer can strike it).

Lock shape, proven for real without fabricating anything: in a throw-away copy
under `$TMPDIR` with the patched pyproject and the pin temporarily set to the
newest **published** release, `uv lock` refused the beta pair

```
hint: `homeassistant` was requested with a pre-release marker (e.g., homeassistant==2026.11.0b6), but pre-releases weren't enabled (try: `--prerelease=allow`)
```

and `uv lock --prerelease=allow` then resolved `pytest-homeassistant 2026.11.0b6`
with `homeassistant 2026.11.0b6`, zero `pytest-homeassistant-custom-component`
entries, the library dev-group metadata recorded (finding J-3), 3192 lock lines
against the committed 3642. Two conclusions: the `I.2-uv-lock-switch.patch`
hunk is resolvable as written, and a beta pin is not a sane locked state — uv
itself needs a switch to produce one. When the final lands, a plain `uv lock`
needs no such switch.

## 6. Why deliverables 1 and 5 are patches, not branch commits

Deliverable 1 (the five imports) and deliverable 5's floor-gate retirement were
implemented on the branch first, and a plain `git commit` — no `--no-verify`, no
`ALLOW_PROTECTED_EDIT` — was **refused by the installed pre-commit gate**:

```
mypy --strict................................................................................Failed
- hook id: mypy
- exit code: 1

  tests/conftest.py:31: error: Cannot find implementation or library stub for module named "pytest_homeassistant.common"  [import-not-found]
  tests/test_quality_scale.py:34: error: Cannot find implementation or library stub for module named "pytest_homeassistant.common"  [import-not-found]
  tests/test_harness_wiring.py:36: error: Cannot find implementation or library stub for module named "pytest_homeassistant.plugins"  [import-not-found]
  tests/quality_scale/test_selftest.py:23: error: Cannot find implementation or library stub for module named "pytest_homeassistant.common"  [import-not-found]
  tests/quality_scale/test_selftest.py:23: note: See https://mypy.readthedocs.io/en/stable/running_mypy.html#missing-imports
  tests/test_bootstrap.py:25: error: Cannot find implementation or library stub for module named "pytest_homeassistant.common"  [import-not-found]
  Found 5 errors in 5 files (checked 26 source files)
protected files (owner-only list, licence, policy, released CHANGELOG).......................Passed
pytest (fast subset, no network).............................................................Failed
- hook id: pytest-fast
- exit code: 4

  ImportError while loading conftest '/Users/alexandergeeraerts/github/wt/I.2/ha-loxone-miniserver/tests/conftest.py'.
  tests/conftest.py:31: in <module>
      from pytest_homeassistant.common import MockConfigEntry
E   ModuleNotFoundError: No module named 'pytest_homeassistant'
```

**No commit was created and no guard was bypassed**; the edits were reverted
from that tree and shipped as `I.2-imports.patch` instead. The reason is
structural, not convenience: the fix for both failures is protected content —
the `[[tool.mypy.overrides]]` module list, the dependency swap and `-p no:respx`
all live in `pyproject.toml` — so a branch that renames the imports can only be
green by bypassing a gate or by committing a rewritten lock. The supervisor
approved this route (Option A) before implementation.

Rejected third route, so it is not re-raised in review: a `try/except
ImportError` compat import (`pytest_homeassistant` with a phcc fallback). It
would keep resolving **phcc** on today's lock — a fake switch-over with a shim
to delete later — it still fails `mypy --strict` on `pytest_homeassistant.*`
because the override is protected, and it hides the exact thing the package is
retiring the skip branch to make loud.

## 7. Deliverable status

| # | deliverable | status |
|---|---|---|
| 1 | five imports → `pytest_homeassistant` | prepared, patch-only (`I.2-imports.patch`), reasons in §6 |
| 2 | pytest config `-p no:respx`, keep J-2 wiring, mypy override | prepared, patch-only (protected `pyproject.toml`, `I.2-uv-lock-switch.patch`); `py.typed` absence verified on the installed wheel, so the override is needed |
| 3 | dependency swap + `requirements/ha-min.txt` mirror + lock | done as one patch: `I.2-uv-lock-switch.patch` now carries `pyproject.toml`, `uv.lock` (generated by `uv lock`, §0.1) and `requirements/ha-min.txt`; §5's shape proof is superseded by the real install in §0.1 |
| 4 | CI rows | `I.2-ci-matrix.patch`, verified as in §4; deploy-key checkout lines untouched; `continue-on-error` for `beta` kept |
| 5 | retirements | done in docs on-branch (mapping table, "no phcc release supports 2026.11" gate, `venv-ha202611b` + `.PATCHED`, the F.3 switch-over checklist, AGENTS.md line as a patch); the code half (skip branch, `HA_REQUIRE_FLOOR`) is patch-only |
| 6 | `docs/development.md` test-toolchain section | done on-branch, with today/after labelled |

## 8. Corrections and findings for the queue

- Probe §"What the switch-over needs" step 6 claimed a beta-pinned lock fails
  the `min` row's floor check: measured, it does not (numeric compare). Fixed
  by the added pre-release rejection rather than by trusting the note.
- Probe §(b) item 4's "no standalone runner may import `homeassistant` before
  pytest any more" does not hold on the published b6 wheel (§5). The wrapper is
  unnecessary, not harmful; the CI patch drops it for the honest reason.
- The library's `main` moving mid-run (723249e → 4a551e9) is worth one line in
  the run cards: `scripts/check-aioloxone-ref.sh` caught it and the fix is a
  one-command `git -C ../aioloxone checkout --detach main`, but a lane that
  ignores the ref check would have locked a stale dev group.
- Guard observation (owner's call, no action taken): in this run's harness the
  repo guard's `uv` lane rule did **not** fire — `uv lock` ran, rewrote the
  protected `uv.lock` by 4 lines (the J-3 dev-group drift), and was reverted
  with `git checkout -- uv.lock` before anything was staged; `pip install` into
  `$TMPDIR` venvs was likewise not denied. The repo hooks themselves did fire
  (every commit ran prek, and one commit was refused by the `mypy`/`pytest-fast`
  hooks). The prek `protected-files` hook passed on every commit here, and
  `git show --stat` for both commits lists only `docs/**` and `CHANGELOG.md`.
- The `beta` row means "the newest pre-release", not "newer than the lock", and
  after the final those differ. Measured with the patch's own selector
  expression: PyPI's newest version published by **both** names as a
  pre-release is still `2026.11.0b6` (`newest of any kind: 2026.11.0`), the
  pair installs (dry-run resolves), so once `uv.lock` pins the final the row
  installs `2026.11.0b6` and tests a Home Assistant **older** than `latest`.
  The row's name stays honest (it is a pre-release, and J-7's complaint was
  running a final under the name `beta`), but it no longer buys forward
  coverage until a `2026.12.x` beta exists. If the owner wants "skip unless it
  is newer than the lock", the guard is one comparison in the `beta` case of
  `I.2-ci-matrix.patch`; it is not added here because that hunk is what
  `REVIEW-I.2.md` reviewed, `.github/workflows/` is protected, and the change
  is a policy call, not a defect.

## 9. Requests outside this package's scope

- `.agents/skills/ha-testing/**` and `.agents/skills/ha-integration-dev/**`
  still teach phcc. They are vendored byte-identical from `aioloxone`
  (`test_vendored_skills_match_the_library`), so the fix belongs to the library
  skills and a re-vendor (the WP-G.12 shape) — not to this package.
- `docs/provenance/owner-patches/README-F.3.md` and `README-G.3.md` describe the
  `HA_REQUIRE_FLOOR` polarity and the J-14 venv refresh that this switch-over
  retires; `docs/provenance/owner-patches/` is protected, so the owner may want
  to add a "superseded by WP-I.2" line when moving the `I.2-*.patch` files.
- `docs/rework/prompts/WP-B.3-*.md` gates its verification on "the floor"; after
  the apply that gate is satisfiable by `uv sync --frozen` alone. B/C prompts are
  WP-I.1's; no edit made here.
- `quality_scale.yaml` / `tests/test_quality_scale.py` need nothing: no rule is
  affected by the plugin identity.
- Two files still tell the 2026-11-05 story and are outside what this round was
  allowed to commit (`CHANGELOG.md` `## Unreleased` and
  `docs/development.md` "Test toolchain", both verified against the current
  text): the changelog says the switch-over is "**still pending** because
  `pytest-homeassistant==2026.11.0` final is not on PyPI", describes
  `I.2-uv-lock-switch.patch` as carrying "no `uv.lock` hunk … the `uv lock`
  step instead", and quotes the `--no-deps` scratch pair; `docs/development.md`
  still says the patches "are unapplied for exactly one reason" that no longer
  exists. Both are true sentences about 2026-11-05 and false about now — they
  want a one-paragraph refresh in the apply commit or a follow-up docs commit
  (the patches themselves need no change for it).

## 10. Residual risks

- If a future plugin release stops pinning Home Assistant exactly (the dev
  branch has been seen with an unpinned `homeassistant`), `ha-min.txt` still
  pins both and stays exact, but the CI `beta` pair selector would then pick a
  version pair that no longer has to exist; it fails into a `::notice::` skip
  that names floor, lock and offer, which is the honest outcome.
- The `beta` row's PyPI query has no cache; a network failure there skips the
  row with a notice rather than passing silently — acceptable, but it means a
  scheduled weekly beta run can skip for an unrelated reason.
- The `I.2-imports.patch` and `I.2-uv-lock-switch.patch` must land in one
  commit; applying either alone leaves the tree red (the patches' own headers
  say so).
- `pytest-homeassistant` pins `pytest==9.0.3`, `syrupy==6.1.1`, `respx==0.23.1`
  etc. exactly, so the repo's `pytest>=9` floor is now redundant but harmless;
  keeping it documents that the suite needs pytest 9 if the plugin pin ever
  moves down.
- The `uv.lock` hunk in `I.2-uv-lock-switch.patch` is generated against library
  `main` `fd545dd` and carries that sha's dev-group metadata (finding J-3). If
  `../aioloxone` moves before the apply, `git apply` may still succeed while
  recording a dev group the owner did not intend: run `uv lock` after moving
  the sibling and take that lock (§0.1).
- Two `I.2-*` patches (1+2) must land in one commit **and** the lock hunk must
  come from the same `uv lock` run as the pin hunk; splitting them across
  commits or hand-editing the lock reintroduces the red tree §6 documents.
