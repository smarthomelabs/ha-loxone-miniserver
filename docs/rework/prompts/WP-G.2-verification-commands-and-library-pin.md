# WP-G.2: Verification commands that run on main, a library pin that cannot be stale, no lockfile rewrites

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/G.2-verification-and-library-pin` off `main` |
| Depends on | WP-G.13 and WP-G.14 merged first (they edit the same `WP-*`/`RUN-*` files; rebase onto them otherwise); patch order after WP-G.4 and WP-G.3 for `.pre-commit-config.yaml` |
| Runs in parallel with | WP-G.1 |
| Size | M (≈ 1 day; mechanical across ~95 files) |
| Must merge before WP-B.3 | **yes** (J-3, J-4: B.3's own step 0 and first verification line fail today) |
| Owner | none (the owner applies the patches this package writes) |

```
P=~/github/wt/G.2
mkdir -p "$P"
git -C ~/github/ha-loxone-miniserver worktree add "$P/ha-loxone-miniserver" -b wp/G.2-verification-and-library-pin main
git -C ~/github/aioloxone worktree add --detach "$P/aioloxone" main
cd "$P/ha-loxone-miniserver"
uv sync --frozen && scripts/check-aioloxone-ref.sh
```

Read first: `AGENTS.md`; `docs/development.md` ("Setup", "Local Home Assistant
venvs"); `docs/rework/prompts/README.md` §4.1 and §4.6;
`docs/rework/queue/RUN-B.3.md`; `scripts/link-aioloxone.sh`;
`scripts/check-aioloxone-ref.sh`; `docs/provenance/owner-patches/README-F.5.md`
and `F.5-agents-md.patch`; `docs/provenance/README.md` (patch list).

## Goal

Every package's verification block runs green on a fresh worktree of `main`
without touching a protected file. The library a run imports, by `uv` or by
`PYTHONPATH`, is provably the library's `main`.

## Findings

- **J-3** (blocking-for-B.3). `uv sync --locked` fails on main ("The lockfile at
  `uv.lock` needs to be updated"). `uv.lock` records aioloxone's dev-group
  metadata, and library main has added `hypothesis`, `mutmut`,
  `pytest-benchmark`, `types-jsonschema` since the lock was cut (`uv lock` diff:
  +4 lines). It appears 99 times in 95 files, including prompts README `:351`,
  `WP-B.3…md:283` and `RUN-B.3.md:91`. `AGENTS.md:52` (and Copilot's copy `:69`;
  `F.5-agents-md.patch` keeps the line) says plain `uv sync`, which rewrites the
  protected lock. Nothing on main stops committing it (`check_protected.sh` does
  not list `uv.lock`).
- **J-4** (blocking-for-B.3).
  - `~/github/wt/aioloxone` points at the shared checkout, which is on
    `wp/A.2-day-wip`.
  - `~/github/wt/aioloxone-main` is detached at `cdcfdce`, 196 commits behind main.
  - `RUN-B.3.md:39` creates that worktree with `2>/dev/null || true`, so the stale
    tree is kept silently.
  - `RUN-B.3.md:40-41` rewrites `pyproject.toml` with an absolute path and
    `uv lock` rewrites `uv.lock`, leaving two uncommittable files in the
    worktree, guarded by nothing.
  - The PYTHONPATH floor commands (`docs/rework/prompts/README.md:359`,
    `WP-B.3…md:292`: `L=~/github/aioloxone/src`, the WIP checkout;
    `docs/development.md:92`: the stale worktree) are never ref-checked.
- **J-13** (part). `docs/rework/prompts/README.md:371-373` says "minimum" and
  "beta" are both 2026.11.0b*; `docs/provenance/README.md:116-119` lists the
  NOTICE patch as pending (it landed in amended form, af9192f; `git apply --check`
  fails forward and reverse).

## Deliverables

1. **Worktree layout without rewrites.** In `docs/rework/prompts/README.md` §4.1,
   `docs/development.md` "Setup" and every integration `RUN-*.md` setup block,
   replace the link-and-relock recipe with a per-package parent directory:
   ```
   P=~/github/wt/<WP>
   git -C ~/github/ha-loxone-miniserver worktree add "$P/ha-loxone-miniserver" -b <branch> main
   git -C ~/github/aioloxone worktree add --detach "$P/aioloxone" main
   ```
   `../aioloxone` then resolves to a fresh library worktree, `uv sync --frozen`
   works, and nothing is rewritten. Add the teardown line. Keep
   `scripts/link-aioloxone.sh` for other layouts, but make its message say
   `uv sync --frozen` and warn that the rewrite must never be committed.
2. **`uv sync --frozen`** for every integration verification line in `WP-B.*`,
   `WP-C.*`, `WP-F.*`, `RUN-*` and prompts README §4.6 (integration half only;
   the library half is the library's). One sed-able commit; list the file count
   in the body.
3. **`scripts/check-aioloxone-ref.sh --path <dir>`**: checks a given checkout (the
   one a PYTHONPATH run uses) against the expected ref, same output and exit
   codes. Every floor-runner command in the docs becomes
   `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. …`.
   Tests in `tests/test_check_aioloxone_ref.py`, against temporary git repositories
   under `tmp_path` (never the real checkouts): match → 0, mismatch → 1 and both
   SHAs printed, missing → 2.
4. **`scripts/check_uv_sources.py`** (not protected): exits non-zero when the
   *staged* `pyproject.toml` (`git show :pyproject.toml`) has
   `[tool.uv.sources].aioloxone.path` other than `../aioloxone`, and prints how to
   restore it. Unit tests on synthetic TOML text. Owner patch
   `docs/provenance/owner-patches/G.2-prek-uv-sources.patch` adds it as a `repo: local`
   prek hook (`files: ^pyproject\.toml$`, `language: system`), generated on top of
   the documented order including WP-G.4's and WP-G.3's `.pre-commit-config.yaml`
   patches if they are merged first (say which base you used).
5. **AGENTS.md**: `docs/provenance/owner-patches/G.2-agents-md.patch` **supersedes**
   `F.5-agents-md.patch`. It carries F.5's three changes plus `uv sync --frozen`
   on the commands line, and the regenerated `.github/copilot-instructions.md`.
   Delete `F.5-agents-md.patch` in the same commit and say so in `README-F.5.md`
   and the new `README-G.2.md`.
6. Docs truth: prompts README §4.6 matrix paragraph says what CI runs
   (`min` red by design until the phcc switch-over; `beta` per WP-G.3);
   `docs/provenance/README.md` marks `NOTICE-clean-room.patch` and
   `guard-bash-push-policy.patch` as landed (commit ids) and kept as provenance.

## Tests and non-vacuity

- `check-aioloxone-ref.sh --path`: point it at a temp repo one commit behind →
  exit 1 (record); at the tip → 0.
- `check_uv_sources.py`: stage a synthetic absolute path in a scratch git repo
  under `tmp_path` → non-zero; the relative path → 0.
- Show that `uv sync --frozen` leaves `git status --short uv.lock` empty, and that
  `uv sync` (plain) does not. Do that only in this package's worktree, then
  `git restore uv.lock`.

## Out of scope

Refreshing `uv.lock` (gated with the phcc switch-over, `F.3-uv-lock.patch`); any
other prompt content (WP-G.13, WP-G.14); CI workflows (WP-G.3); guard files (WP-G.4);
re-pointing `~/github/wt/aioloxone` on the owner's machine (describe it as an
owner step; don't do it).

## Rules

- Protected files (`AGENTS.md`, `.pre-commit-config.yaml`, `uv.lock`, workflows)
  only as owner patches; never `ALLOW_PROTECTED_EDIT`, never `--no-verify`.
- Don't modify or remove anyone else's worktree under `~/github/wt/`.
- Never push, tag or open anything on GitHub; no Miniserver or live Home Assistant
  contact; no `mcp__loxone__*`.
- Small conventional commits (`docs: …`, `build(provenance): …`, `test: …`). No AI
  attribution trailers, no agent `Signed-off-by`. Never push.

## Verification

```
scripts/check-aioloxone-ref.sh && scripts/check-aioloxone-ref.sh --path ../aioloxone
uv sync --frozen && git status --short uv.lock pyproject.toml   # empty
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run prek run --all-files
grep -rn -- "uv sync --locked" docs/rework/prompts/WP-[BCF].*.md docs/rework/queue/RUN-*.md   # nothing (library-only lines excepted)
for p in docs/provenance/owner-patches/G.2-*.patch; do git apply --check "$p" && echo "ok $p"; done
PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha2026.11b -q
```

## Report

README §4.8, plus: the file count per replacement, the base used for each patch,
the owner steps (apply `G.2-*`, retire `F.5-agents-md.patch`, optionally re-point
`~/github/wt/aioloxone`), and a note for WP-B.3 that its step 0 is now green on
the new layout.
