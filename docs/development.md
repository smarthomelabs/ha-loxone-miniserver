# Development

Commands from the prompts README §4.6; `AGENTS.md` is the rulebook, the
skills in `.agents/skills/` are the detail.

## Setup

```bash
uv sync                      # creates .venv from uv.lock (aioloxone from ../aioloxone, editable)
uv run prek install          # hooks: ruff, ruff-format, gitleaks, mypy, protected files, agent files, pytest-fast; generated files are checked in that subset (test_bootstrap.py::test_generated_files_are_current), not by a hook
```

Requires Python >= 3.14.2 (Home Assistant 2026.10/2026.11 declare that
floor) and `uv`. This repository is **not** a distributable Python package:
`pyproject.toml` has no `[build-system]`, the integration ships as a zip
built by `.github/workflows/release.yml`.

`aioloxone` resolves as `../aioloxone` (editable). That is correct for the
main checkouts `~/github/ha-loxone-miniserver` and `~/github/aioloxone`; in
a worktree run `scripts/link-aioloxone.sh [path]` (do not commit the
rewrite) — or just keep the worktree of *this* repo under `~/github/wt/`,
since `../aioloxone` is resolved relative to the project root, not the cwd.

## Everyday commands

```bash
uv run pytest -q                              # full suite + coverage (real hass fixture, fake Miniserver)
uv run pytest tests/test_x.py -x -q
uv run ruff check . && uv run ruff format --check .
uv run mypy                                   # strict, configured in pyproject
uv run python scripts/build_strings.py        # regenerate translations/icons from strings/ + icons/
uv run python scripts/build_strings.py --check
uv run python scripts/make_placeholder_brand.py   # regenerate placeholder brand art (D10)
uv run prek run --all-files
uv run python scripts/sync-agent-files.py     # after editing AGENTS.md
```

Never install `pytest-home-assistant` next to
`pytest-homeassistant-custom-component` (R2 §3): two competing `hass`
fixtures. Only phcc is used.

Tests use the real `hass` fixture and call services with
`hass.services.async_call(..., blocking=True)`; only the Miniserver is
faked (`aioloxone.testing`). Every new test is proved non-vacuous
(`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` or the manual
reintroduce-fail-restore dance; the proof goes into the commit body).

## Translations and icons (conflict-free for 20 parallel WPs)

Never hand-edit `custom_components/loxone_miniserver/strings.json`,
`translations/*.json` or `icons.json`. Edit your own fragment
`strings/<lang>/<area>.json` or `icons/<area>.json` (languages: en, de, nl,
cs; areas listed in `scripts/build_strings.py`), then run
`uv run python scripts/build_strings.py`. The generator refuses a key path
defined in two fragments. `strings.json` and `translations/en.json` are the
same English merge (a CI job asserts they match). de/nl/cs may lag behind
en; HA falls back to English (WP-B.30 completes them).

## Local Home Assistant venvs (prebuilt, shared with the fork — do not pip-install into them)

`aioloxone` from source plus the repo root on `PYTHONPATH`, nothing
installed:

```bash
L=~/github/aioloxone/src
D=~/Library/Caches/pyloxone
PYTHONPATH=$L:. $D/pytest-ha2026.11b -q    # HA 2026.11.0b0, phcc 0.13.364 *patched locally* (venv-ha202611b.PATCHED)
PYTHONPATH=$L:. $D/pytest-ha2026.9 -q      # HA 2026.9.1
PYTHONPATH=$L:. /Users/alexandergeeraerts/github/PyLoxone/.venv/bin/python -m pytest -q   # HA 2026.8.1
```

The 2026.9 and 2026.8 rows only matter if the D2 floor is set at or below
them; with the current floor 2026.11.0 they are reported as "skipped: below
floor". All three venvs already have `syrupy`, `pytest-cov`,
`pytest-asyncio` and `freezegun` — nothing was missing at the time of
writing.

## phcc ↔ HA version mapping (floor-vs-reality, decision D2)

| pytest-homeassistant-custom-component | Home Assistant it pins |
|---|---|
| 0.13.375 (this repo's pin) | 2026.10.4 |
| 0.13.364, locally patched | 2026.11.0b0 (only in the prebuilt venv above) |

There is **no phcc release that supports Home Assistant 2026.11.x yet**
(checked 2026-10-31): 0.13.375 installs `homeassistant==2026.10.4` and
breaks on 2026.11.0b0 with an `httpx`/`httpx2` alias clash — which is why
the owner's 2026.11 venv carries a local phcc patch. Consequences, all
documented in `docs/decisions/B.1-ha-floor.md`: `uv.lock` resolves HA
2026.10.4, `hacs.json` declares the 2026.11.0 floor, the CI "min" row runs
what phcc can install and *warns* about the lag, and the floor itself is
exercised locally on the patched venv.

**Switch-over** (single PR): when phcc ships a release requiring
homeassistant>=2026.11, bump the pin in `pyproject.toml` and
`requirements/ha-min.txt`, delete the warn branch in the "min" job of
`.github/workflows/ci.yaml`, and re-run everything.

## CI matrix (`.github/workflows/ci.yaml`)

- `test` matrix: `min` (installs `requirements/ha-min.txt` over the synced
  venv), `latest` (uv.lock as committed), `beta` (weekly schedule or manual
  dispatch, `continue-on-error: true`).
- `lint` (ruff, ruff-format, full prek), `typing` (mypy), `translations`,
  `hassfest`, `hacs` (skipped with a notice while the repository is
  private), `agent-files`, `secrets` (gitleaks over the whole history, via
  the manual-stage `gitleaks-history` hook), `manifest`
  (exact `aioloxone==x.y.z` pin; on tags, tag == manifest version).
- Coverage: `coverage.json` is uploaded per matrix row; the gate script
  (`scripts/check_coverage.py`, every module > 95 %, `config_flow.py` and
  `diagnostics.py` 100 %) is wired by WP-B.2.

### aioloxone in CI

Jobs that run `uv` check out **both** repositories side by side inside the
runner workspace - `ha-loxone-miniserver/` and `aioloxone/` - and run every
step with `working-directory: ha-loxone-miniserver` (`env.AIOLOXONE_REPO` /
`env.AIOLOXONE_REF` steer the library checkout). uv's `[tool.uv.sources]`
path `../aioloxone` is relative to the project root, so it resolves to the
sibling directory the runner actually holds. (Until WP-F.2 the jobs checked
the library out to `path: ../aioloxone`, which actions/checkout refuses:
outside the workspace root is not a legal target - finding I-1.) The library
is private (D3), so the checkout authenticates with the read-only repository
secret `AIOLOXONE_READ_TOKEN` and falls back to `github.token` while it is
unset; once the library is public the secret can be deleted. Owner setup:
`docs/provenance/owner-patches/README-F.2.md`. **Switch-over:** while
aioloxone has no release, `AIOLOXONE_REF: main`; once `v0.1.0` (or the
version in `manifest.json` `requirements`) is tagged, set
`AIOLOXONE_REF: v<that version>` and keep it equal to the pin from then on.

The release zip is built by `scripts/build_release_zip.py` (entries
relative to the integration directory, so HACS's `extractall` layout works;
deterministic; `--check-version` ties the tag to the manifest version),
covered by `tests/test_release_zip.py`.

### hassfest locally

```bash
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest
```

(Rancher Desktop or any working Docker; otherwise rely on the CI job.)

## Commits

Conventional Commit subjects (`feat:`, `fix:`, `chore:`, `build:`, `ci:`,
`docs:`, `test:`), small single-topic commits, bodies cite fork
file:line, research sections (`R7 §4`), finding ids and the non-vacuity
proof. No `Signed-off-by` from agents (the human signs the DCO) and **no AI
attribution trailers** — commit messages carry none; AI help is disclosed
in the PR description (AGENTS.md rule 11).
