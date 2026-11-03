# WP-G.3: A beta row that tests a beta, a history scan that proves it read something, the phcc switch-over checklist

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/G.3-ci-beta-and-history-floor` off `main` |
| Depends on | – (patches generated on top of `F.2-ci-checkout` → `F.3-ci-matrix` → the F.2 rest, and after WP-G.4's prek hunk if merged first) |
| Runs in parallel with | WP-G.1, WP-G.4; before WP-G.2 for `.pre-commit-config.yaml` |
| Size | S (≈ ½ day) |
| Must merge before WP-B.3 | no |
| Owner | none (the owner applies the patches this package writes) |

```
P=~/github/wt/G.3
mkdir -p "$P"
git -C ~/github/ha-loxone-miniserver worktree add "$P/ha-loxone-miniserver" -b wp/G.3-ci-beta-and-history-floor main
git -C ~/github/aioloxone worktree add --detach "$P/aioloxone" main
cd "$P/ha-loxone-miniserver"
uv sync --frozen
```

Read first: `AGENTS.md`; `docs/development.md` ("phcc ↔ HA version mapping", "CI
matrix"); `docs/provenance/owner-patches/README-F.2.md`, `README-F.3.md`,
`F.3-ci-matrix.patch`, `F.2-secrets-history.patch`; the library's
`docs/provenance/owner-patches/12-ci-gitleaks-history.patch` (its scan-count
check), read with `git -C ../aioloxone show HEAD:<path>`.

## Goal

Every CI row and job is green or red for the reason its name states, and the
switch-over to a 2026.11 phcc is one checklist.

## Findings

- **J-7** (major). The beta row installs `"homeassistant>=$FLOOR"`
  (`F.3-ci-matrix.patch:65`). Under PEP 440, `2026.11.0b4 < 2026.11.0`, so no 2026.11
  beta ever matches. Today the row prints "no Home Assistant >= 2026.11.0 …
  on PyPI" and skips although 2026.11.0b4 exists (2026-11-03). After the final
  ships, the row runs a final release under the name "beta". Evidence:
  `uv pip install --dry-run --pre --upgrade "homeassistant>=2026.11.0"` →
  unsatisfiable; with `>=2026.11.0b0` → `homeassistant==2026.11.0b4`.
  `docs/development.md:162-166` repeats the wrong description.
- **J-12** (minor). The `gitleaks-history` hook passes on exit code alone, so a
  scan that read zero commits (shallow or empty checkout) is green. The library's
  patch 12 asserts `N commits scanned` with N > 0.
- **J-14** (minor). The only floor proof runs on 2026.11.0b0; b1–b4 have shipped.

## Deliverables

1. `docs/provenance/owner-patches/G.3-ci-beta-row.patch` (`ci.yaml`, test job):
   - specifier `"homeassistant>=${FLOOR}b0"`;
   - both notices name the floor, the locked version and what PyPI offered;
   - the row prints `Home Assistant <version> (pre-release: yes|no)`.
   It applies after `F.3-ci-matrix.patch` in the README-F.3 order; state that
   order in a new `README-G.3.md` and add one line to `README-F.3.md`.
2. `scripts/gitleaks_history.sh` (not protected): runs
   `gitleaks git --config .gitleaks.toml --redact --no-banner "$@"`, captures its
   log, and fails unless a `N commits scanned` line with N ≥ 1 is present
   *and* `git rev-list --all --count` ≥ 1. It passes through gitleaks' own exit
   code otherwise. `docs/provenance/owner-patches/G.3-gitleaks-history-floor.patch`
   points the `gitleaks-history` hook entry at it. The hook keeps
   `language: golang` and the pinned `additional_dependencies` (gitleaks must still
   be on PATH inside the hook environment).
3. `docs/development.md`: the beta-row paragraph corrected. Under "phcc ↔ HA version
   mapping" a **switch-over checklist**:
   1. PyPI shows a phcc whose `requires_dist` pins `homeassistant==2026.11.x`.
   2. `uv add --group test pytest-homeassistant-custom-component==<v>` plus the
      `requirements/ha-min.txt` mirror.
   3. `F.3-uv-lock.patch` taken from the diff. It also carries the library
      dev-group drift — say so — then `git restore uv.lock`.
   4. `uv run pytest -q` with `test_toolchain_meets_floor` now passing.
   5. Retire the b0 runner from verification blocks (or refresh it), update
      `docs/decisions/B.1-ha-floor.md` status and README-F.3.
   6. The owner applies the lock patch; the CI `min` row turns green.
4. The owner step for J-14 in `README-G.3.md`: refresh `venv-ha202611b` to the newest
   2026.11 pre-release or final and keep its `.PATCHED` sidecar current. Agents never
   install into that venv.

## Tests and non-vacuity

- `tests/test_gitleaks_history_script.py`: run the script against a scratch git
  repository under `tmp_path` with a fake `gitleaks` shim first on `PATH` (a tiny
  script that prints a chosen log line and exit code). "0 commits scanned" → non-zero;
  "3 commits scanned" plus exit 0 → 0; exit 1 → 1. Non-vacuity: delete the count
  check → the zero-commit case passes (record it).
- With the real gitleaks binary, if one is cached locally: the repository's history →
  pass and the count in the report; a scratch clone with a planted fake token →
  fail. Never plant anything in this repository's history.
- Beta row: `uv pip install --dry-run --pre --upgrade "homeassistant>=<floor>b0"`
  in this package's own venv shows a pre-release. The old specifier shows
  "unsatisfiable" or a final. Paste both.

## Out of scope

The phcc switch-over itself (gated on a release); the `min` row; WP-G.4's guard
patches; making repositories public; secrets.

## Rules

- Protected files only as owner patches; never `ALLOW_PROTECTED_EDIT`, never
  `--no-verify`.
- Read-only `gh api` GETs and PyPI JSON reads are fine; no write calls. No
  Miniserver or live Home Assistant contact; no `mcp__loxone__*`.
- Small conventional commits (`ci: …` for patch files, `build: …`, `test: …`). No AI
  attribution trailers, no agent `Signed-off-by`. Never push.

## Verification

```
uv sync --frozen
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run prek run --all-files
# full documented order on a scratch copy of main, then actionlint if available:
for p in F.2-ci-checkout F.3-ci-matrix G.3-ci-beta-row F.2-gitleaks-allowlist F.2-secrets-history G.3-gitleaks-history-floor; do git apply --check docs/provenance/owner-patches/$p.patch && git apply docs/provenance/owner-patches/$p.patch; done
PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha2026.11b -q
```

## Report

README §4.8, plus: the full patch order, the dry-run evidence, the script's
non-vacuity run, the actionlint output (or why it was unavailable), and the owner
steps.
