# WP-F.5: docs, AGENTS.md and guard drift

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/F.5-docs-and-guard-drift` off `main` |
| Depends on | – (take the final CI-matrix wording from WP-F.3's report if it has landed; otherwise write the neutral sentence below) |
| Runs in parallel with | WP-F.1, WP-F.2, WP-F.3, WP-F.4 (files: `docs/integration.md`, `README.md`, `docs/development.md` line 10 only, owner patches) |
| Size | S (≈ half a day) |
| Must merge before WP-B.3 | no (the AGENTS.md patch is recommended before B.3; B.3 reads AGENTS.md first) |
| Owner | none (the owner applies the AGENTS.md and guard patches) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.5 -b wp/F.5-docs-and-guard-drift main
cd ~/github/wt/ha-loxone-miniserver-F.5
```

Read first: `AGENTS.md`, `docs/integration.md`, `README.md`, `docs/development.md`,
`docs/rework/prompts/` (file names only, for the platform table),
`docs/rework/prompts/WP-B.3-entry-runtime-harness.md` (Deliverables),
`scripts/guard/guard_bash.sh`, `docs/provenance/owner-patches/guard-push-cases.sh`
and `guard-bash-push-policy.patch` (the existing format).

**`AGENTS.md` and `scripts/guard/` are protected.** Deliver those changes as patches
under `docs/provenance/owner-patches/` that apply with `git apply --check` on `main`.

## Goal

What agents and users read matches the repository and the queued work packages.

## Findings

- **I-14** (minor). `docs/integration.md:45-66` maps platforms to the wrong WPs (light B.5,
  scene B.6, …, lock B.23). The prompt files say light `WP-B.6`, scene `B.7`, cover `B.8`,
  climate `B.9`, fan `B.10`, sensor `B.11` (+ energy `B.12`), binary_sensor `B.13`, switch
  `B.14`, button `B.15`, event `B.16`, select `B.17`, number `B.18`, text `B.19`,
  alarm_control_panel `B.20`, media_player `B.21`, camera and image `B.22`, weather `B.23`,
  lock and valve `B.24`.
- **I-15** (minor). Guard probes (Claude-style JSON on stdin to `scripts/guard/guard_bash.sh`):
  `git --no-pager push origin main` → exit 0; `git -P push` → exit 0;
  `git --git-dir=.git --no-replace-objects push` → exit 0; `git -C . tag v1` → exit 0.
  Expected 2 for all four. The push rule (`:30`) only tolerates `-C`, `-c`, `--git-dir`,
  `--work-tree` between `git` and `push`. The tag rule (`:42`) needs `git` directly followed by `tag`.
- **I-17** (minor). `AGENTS.md:32-34`: the map puts setup/unload/migrate in `__init__.py` and
  availability in `coordinator.py`. B.3 prescribes `entry.py` + `runtime.py`, a thin
  `__init__.py` and no coordinator. `:51`: "`uv run pytest` — full suite + coverage gate",
  but the gate is `uv run python scripts/check_coverage.py` (CI step `coverage-gate`).
  `:59-60`: "CI tests the minimum HA from `hacs.json`, the latest and the beta", which is
  false at 504ca59: all rows run 2026.10.4 (WP-F.3, I-4).
- **I-18 (part)** (minor). `docs/development.md:10` lists `build_strings` among the prek
  hooks; `.pre-commit-config.yaml` has none (generated files are checked by
  `tests/test_bootstrap.py::test_generated_files_are_current` inside `pytest-fast`).
  `README.md:12` calls Apache-2.0 "MIT-family" (aioloxone's `LICENSE` and `pyproject.toml`
  say Apache-2.0).
- **I-7 (README part)** (major, text only). `README.md:19-20` tells users to unpack
  `custom_components/loxone_miniserver/` from the release zip. After WP-F.2 the zip holds
  the integration files at its root (that is what HACS extracts into
  `custom_components/loxone_miniserver/`).

## Deliverables

- `docs/integration.md`: correct the platform table (one row per platform; camera and image
  both B.22; lock and valve both B.24; sensor B.11 with the energy model B.12).
- `README.md`: "Apache-2.0" without "MIT-family". Manual install becomes: create
  `config/custom_components/loxone_miniserver/` and unpack the zip's contents into it.
- `docs/development.md:10`: the hook list matches `.pre-commit-config.yaml` (ruff, ruff-format,
  gitleaks, mypy, protected-files, agent files, pytest-fast); generated files are checked
  by the fast test subset.
- `docs/provenance/owner-patches/F.5-agents-md.patch` (`AGENTS.md`):
  - repository map: `__init__.py` thin (delegates), `entry.py` setup/unload/migrate,
    `runtime.py` the typed runtime and the `LoxoneConfigEntry` alias, `devices.py`; drop
    `coordinator.py` (or mark it "none: push only");
  - commands: `uv run pytest` = full suite with coverage report; `uv run python
    scripts/check_coverage.py` = the gate;
  - CI sentence: if WP-F.3 has landed, its wording. Otherwise: "CI runs the HA versions
    listed in `docs/development.md` (CI matrix); a row that cannot install its version says so."
  - Regenerate `.github/copilot-instructions.md` in the same patch
    (`uv run python scripts/sync-agent-files.py` on a patched scratch copy) so the
    agent-files check stays green after the owner applies it.
- `docs/provenance/owner-patches/F.5-guard-git-global-options.patch` (`scripts/guard/guard_bash.sh`):
  push and tag rules accept any run of git global options between `git` and the
  subcommand: `-<letter>`, `--<name>[=<value>]`, and the argument-taking `-C <dir>`,
  `-c <k=v>`, `--git-dir <d>`, `--work-tree <d>`, `--namespace <n>`, `--exec-path[=<p>]`.
  `git tag -l/--list/-n` stays allowed in every spelling.
- `docs/provenance/owner-patches/guard-push-cases.sh` (not protected): add deny cases
  `git --no-pager push origin main`, `git -P push`,
  `git --git-dir=.git --no-replace-objects push`, `git -C . tag v1`, `git --no-pager tag v1`,
  and allow cases `git --no-pager log`, `git -C . tag -l`, `git --no-pager tag --list`.

## Tests and non-vacuity

- The guard patch: run `bash docs/provenance/owner-patches/guard-push-cases.sh` against
  the **current** guard (the four new deny cases must FAIL) and against a patched copy
  (`--guard /tmp/<copy>/guard_bash.sh`, all cases pass). Paste both summaries.
- The AGENTS.md patch: on a scratch copy with the patch applied,
  `uv run python scripts/sync-agent-files.py --check` and
  `uv run pytest tests/meta -q --no-cov` pass.
- `uv run pytest -q` stays green (no code changes).

## Out of scope

The HA matrix itself (WP-F.3), CI workflows (WP-F.2), the quality checks (WP-F.4), the
release zip script (WP-F.2), credits/NOTICE wording.

## Rules

- Protected files only as patches; never `ALLOW_PROTECTED_EDIT`, never `--no-verify`.
- Do not push, tag, publish or open anything on GitHub; never contact a Miniserver or
  a live Home Assistant; never use `mcp__loxone__*`.
- Small conventional commits (`docs: …`, `chore(guard): …` for the patch files). No AI
  attribution trailers, no agent `Signed-off-by`. Never push.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen prek run --all-files
for p in docs/provenance/owner-patches/F.5-*.patch; do git apply --check "$p" && echo "ok $p"; done
bash docs/provenance/owner-patches/guard-push-cases.sh                       # current guard: new cases FAIL
bash docs/provenance/owner-patches/guard-push-cases.sh --guard <patched copy>  # all pass
# HA matrix: docs-only package; the lock run above is enough. Report the 2026.11.0b0
# runner (`pytest-ha2026.11b`, docs/development.md) as "not needed: no code change".
```

## Report

README §4.8, plus: the guard case summaries (before/after), the AGENTS.md patch summary,
and the CI sentence used (WP-F.3's or the neutral one).
