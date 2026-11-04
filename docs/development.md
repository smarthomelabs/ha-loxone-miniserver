# Development

Commands from the prompts README §4.6; `AGENTS.md` is the rulebook, the
skills in `.agents/skills/` are the detail.

## Setup

```bash
uv sync --frozen               # creates .venv from uv.lock as committed (aioloxone from ../aioloxone, editable); plain `uv sync` can rewrite the protected uv.lock - a path dependency records the library's dev-group metadata there, and main carries more than when the lock was cut
uv run --frozen prek install          # hooks: ruff, ruff-format, gitleaks, mypy, protected files, agent files, pytest-fast; generated files are checked in that subset (test_bootstrap.py::test_generated_files_are_current), not by a hook
```

Requires Python >= 3.14.2 (Home Assistant 2026.10/2026.11 declare that
floor) and `uv`. This repository is **not** a distributable Python package:
`pyproject.toml` has no `[build-system]`, the integration ships as a zip
built by `.github/workflows/release.yml`.

`aioloxone` resolves as `../aioloxone` (editable), relative to the project
root. For the main checkouts `~/github/ha-loxone-miniserver` and
`~/github/aioloxone` that is right as-is. In a worktree, use **one parent
directory per package** so `../aioloxone` is a fresh detached worktree of
the library's `main` — the shared library checkout may sit on a WIP branch
(finding I-5), and the old link-into-`~/github/wt`-and-relock recipe kept
stale trees silently and rewrote two protected files in every worktree
(J-3, J-4, superseded here):

```bash
P=~/github/wt/<WP>                                                    # e.g. ~/github/wt/B.6
git -C ~/github/ha-loxone-miniserver worktree add "$P/ha-loxone-miniserver" -b wp/<WP>-<slug> main
git -C ~/github/aioloxone worktree add --detach "$P/aioloxone" main   # fresh main, detached; never the shared checkout
cd "$P/ha-loxone-miniserver"
uv sync --frozen && scripts/check-aioloxone-ref.sh                    # step 0: nothing is rewritten; the pin is proven
```

Nothing needs a relock for this to work — `uv sync --frozen` is the whole
setup, and every `uv` command here carries `--frozen`: plain `uv sync` and
plain `uv run <cmd>` **silently rewrite the protected `uv.lock`** while the
library's dev-group metadata drifts ahead of the committed lock (finding
J-3; the refresh is gated on the phcc switch-over below). If a bare `uv`
command slipped through, `git restore uv.lock` before anything commits.

`scripts/check-aioloxone-ref.sh` proves the checkout the tests import is at
the tip of the expected ref (default `main`, override with
`AIOLOXONE_EXPECTED_REF`); it names both SHAs and exits non-zero when they
differ. It is step 0 of every run card that depends on merged library work
(e.g. `docs/rework/queue/RUN-B.3.md`); `--path ../aioloxone` covers a
`PYTHONPATH` floor run, where nothing installed resolves the import
("Local Home Assistant venvs"). CI does not use it — CI checks the
library out itself (`env.AIOLOXONE_REF`).

Teardown after the owner merges:

```bash
git -C ~/github/ha-loxone-miniserver worktree remove "$P/ha-loxone-miniserver"
git -C ~/github/aioloxone worktree remove "$P/aioloxone"
rmdir "$P"
```

`scripts/link-aioloxone.sh` stays for layouts that cannot carry a sibling
library worktree — its retarget is a local-only rewrite that must never be
committed (see the script's own message). The old persistent links
`~/github/wt/aioloxone` and `~/github/wt/aioloxone-main` (J-4: a WIP branch
and a tree 196 commits behind, kept silently) are retired: repairing or
deleting them is a one-time owner call on the owner's machine; nothing in
the documented flow uses them any more.

## Everyday commands

```bash
uv run --frozen pytest -q                              # full suite + coverage (real hass fixture, fake Miniserver)
uv run --frozen pytest tests/test_x.py -x -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy                                   # strict, configured in pyproject
uv run --frozen python scripts/build_strings.py        # regenerate translations/icons from strings/ + icons/
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/make_placeholder_brand.py   # regenerate placeholder brand art (D10)
uv run --frozen prek run --all-files
uv run --frozen python scripts/sync-agent-files.py     # after editing AGENTS.md
```

Never install `pytest-home-assistant` next to
`pytest-homeassistant-custom-component` (R2 §3): two competing `hass`
fixtures. Only phcc is used.

Tests use the real `hass` fixture and call services with
`hass.services.async_call(..., blocking=True)`; only the Miniserver is
faked (`aioloxone.testing`). Every new test is proved non-vacuous
(`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` or the manual
reintroduce-fail-restore dance; the proof goes into the commit body).

### Fake Miniserver in tests

`fake_miniserver` and `fake_miniserver_factory` are the library's, registered
**once**: `tests/conftest.py` carries
`pytest_plugins = ["aioloxone.testing.pytest_plugin"]` and the pytest addopts
carry `-p no:aioloxone`, because aioloxone also ships the plugin as a `pytest11`
entry point — without that flag the installed library registers it a second time
and pytest aborts with "Plugin already registered under a different name";
without `pytest_plugins` the fixtures are simply missing on the PYTHONPATH floor
runner, where nothing is installed. Never add a second registration (no
`-p aioloxone...` on a command line, no copy of the fixtures here).

The fake is a real HTTP + websocket server on an ephemeral `127.0.0.1` port, so
it cannot start under phcc, which blocks `socket.socket` for every test:
`tests/conftest.py` splices pytest-socket's `socket_enabled` in *before* the fake
fixtures, for tests that request one and for no other test. That re-enables
socket *creation* only — the `connect` guard phcc installed with
`socket_allow_hosts(["127.0.0.1"])` stays, so a `connect` anywhere else still
fails immediately. `tests/test_harness_wiring.py` pins all of this.

```python
async def test_switch_sends_on(hass, fake_miniserver, setup_integration) -> None:  # WP-B.3's fixtures
    await setup_integration()                                   # connects aioloxone to fake_miniserver
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.hall"}, blocking=True)
    assert fake_miniserver.sent[-1].command.endswith("/on")      # what went over the wire
    # and never the state: that arrives from the Miniserver, not from this call (hard rule 7)
```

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
installed — so nothing resolves the import for you, and the ref check is
mandatory (J-4: these lines used to name `~/github/aioloxone/src`, a
working tree that can sit on a WIP branch, or a worktree 196 commits
behind, ref-checked by nothing). Run from a package worktree ("Setup"),
where `../aioloxone` is the detached library worktree, and let
`scripts/check-aioloxone-ref.sh --path` refuse anything else:

```bash
D=~/Library/Caches/pyloxone
scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. $D/pytest-ha2026.11b -q   # HA 2026.11.0b0, phcc 0.13.375 *patched locally* (venv-ha202611b; the runner imports homeassistant before pytest, see its comment); tests the library's main
scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. $D/pytest-ha2026.9 -q    # HA 2026.9.1
```

The 2026.9 row only matters if the D2 floor is set at or below it; with the
current floor 2026.11.0 it is reported as "skipped: below floor". Both venvs
already have `syrupy`, `pytest-cov`, `pytest-asyncio` and `freezegun` —
nothing was missing at the time of writing. The local patch in
`venv-ha202611b` is recorded in the sidecar note
`venv-ha202611b.PATCHED` (a plain file, not a venv): phcc's
`_clear_logger_overwrites` import moved in HA 2026.11; together with the
runner's import-order wrapper that is what makes phcc 0.13.375 run on
2026.11.0b0. Neither workaround exists in CI — that is the phcc gap below.

## phcc ↔ HA version mapping (floor-vs-reality, decision D2)

| pytest-homeassistant-custom-component | Home Assistant it pins |
|---|---|
| 0.13.375 (this repo's pin) | 2026.10.4 |
| 0.13.375, locally patched + import-order wrapper | 2026.11.0b0 (only in the prebuilt venv above) |

There is **no phcc release that supports Home Assistant 2026.11.x** (re-checked
on PyPI 2026-11-03: the newest of 582 releases is 0.13.375, uploaded
2026-10-25, `requires_dist` pins `homeassistant==2026.10.4`; no release
mentions 2026.11, and phcc publishes no betas). On 2026.11.0b0 unpatched phcc
breaks twice: an `httpx`/`httpx2` alias clash unless `homeassistant` is
imported first (the prebuilt runner's `-c` wrapper) and a moved
`_clear_logger_overwrites` import (the owner's local patch). Consequences, all
documented in `docs/decisions/B.1-ha-floor.md`: `uv.lock` resolves HA 2026.10.4,
`hacs.json` declares the 2026.11.0 floor,
`tests/test_bootstrap.py::test_toolchain_meets_floor` skips with that
switch-over reason on a below-floor toolchain (and **fails**, never warns,
when `HA_REQUIRE_FLOOR=1` demands the floor — only the CI `min` row sets it,
via `F.3-ci-matrix.patch`), and the floor itself is exercised locally on the
patched prebuilt venv.

Until the switch-over, local `uv run pytest -q` and
`uv run prek run --all-files` need no env var and no owner patch (AGENTS.md
rule 12): the floor test skips with the reason on the locked venv — the skip
is the exception, stated explicitly in its output. The hard assertion lives
where the floor is the point: the CI `min` row runs pytest with
`HA_REQUIRE_FLOOR=1` (`F.3-ci-matrix.patch`) and is red by design until the
switch-over, alongside its final floor-assert step.

**Switch-over** (WP-F.3 path A — single PR, once phcc ships a release whose
`requires_dist` pins `homeassistant==2026.11.x`; check
`https://pypi.org/pypi/pytest-homeassistant-custom-component/json`).
WP-G.3 condensed it into one checklist:

1. PyPI shows a phcc release whose `requires_dist` pins
   `homeassistant==2026.11.x` (the JSON API above; today none of the
   releases does — that is the whole gap).
2. `uv add --group test pytest-homeassistant-custom-component==<v>` and
   mirror `<v>` in `requirements/ha-min.txt` (its comment too).
3. Take the `uv.lock` diff as `docs/provenance/owner-patches/F.3-uv-lock.patch`
   (`uv.lock` is protected). Say so in the patch header when it also carries
   the library dev-group drift (a path dependency records the library's
   dev-group metadata — see "Setup"), then `git restore uv.lock`.
4. `uv run pytest -q` passes with `test_toolchain_meets_floor` **passing**
   (not skipping) — the floor is finally on the locked toolchain.
5. Retire the 2026.11.0b0 runner from the verification blocks above (or
   refresh it — `README-G.3.md`, J-14), update
   `docs/decisions/B.1-ha-floor.md` (status line), this table and
   `docs/provenance/owner-patches/README-F.3.md`.
6. The owner applies `F.3-uv-lock.patch`; the CI `min` row turns green
   (its `HA_REQUIRE_FLOOR=1` may stay or be dropped — on a
   floor-satisfying lock the test passes either way).

The exact commands for steps 2–3:

```bash
uv add --group test pytest-homeassistant-custom-component==<v>  # bumps pyproject.toml + lock
# mirror <v> in requirements/ha-min.txt (its comment too)
uv lock
uv sync --frozen && uv run pytest -q                             # plain, no env: the floor test must PASS now
git diff -- uv.lock > docs/provenance/owner-patches/F.3-uv-lock.patch   # uv.lock is protected:
git restore uv.lock                                             # deliver as owner patch, restore
```

and in the same PR retire the skip path's reason: on the floor-satisfying
lock `test_toolchain_meets_floor` passes everywhere, with or without the
`min` row's `HA_REQUIRE_FLOOR=1`, so that env may stay or be dropped
(`F.3-ci-matrix.patch` already made every row honest). Update `docs/decisions/B.1-ha-floor.md` (status
line) and this table. The owner applies `F.3-uv-lock.patch` alongside the PR.

## CI matrix (`.github/workflows/ci.yaml`)

- `test` matrix (after the owner applies `F.2-ci-checkout.patch`,
  `F.3-ci-matrix.patch` **and** `G.3-ci-beta-row.patch`, in the
  `README-G.3.md` order): `min` installs `requirements/ha-min.txt` over the
  synced venv and **fails hard** unless the installed Home Assistant is the
  `hacs.json` floor — the old warn branch hid a row that never ran the floor
  (finding I-4); `latest` uses the lock as committed; `beta` installs the
  newest `homeassistant` **pre-release** `>= <floor>b0` over the synced venv
  (phcc publishes no betas, so its pin stays). A bare `>= <floor>` would
  never match (finding J-7, PEP 440: `2026.11.0b4 < 2026.11.0`, so no beta
  satisfies `>= 2026.11.0` and the row skipped while 2026.11.0b4 sat on
  PyPI); `>= <floor>b0` means the floor's first beta, the floor itself and
  anything newer. When PyPI has nothing newer than the lock, the row prints
  a `::notice::` naming the floor, the locked version and what PyPI offers
  and skips its tests instead of re-running `latest` under a new name.
  Every row prints `Home Assistant <version> (pre-release: yes|no)`; `tests/test_bootstrap.py::test_toolchain_meets_floor`
  repeats the floor assertion inside the suite (skips with the switch-over
  reason while the phcc pin lags the floor; fails when `HA_REQUIRE_FLOOR=1` —
  set on `min` only — demands it; see the switch-over above). Until that
  switch-over the `min` row is **red by design**: it refuses to pretend it tested 2026.11. The `beta` row may fail
  on the local-patch gap described above; it stays `continue-on-error` for
  that reason.
- `lint` (ruff, ruff-format, full prek), `typing` (mypy), `translations`,
  `hassfest`, `hacs` (skipped with a notice while the repository is
  private), `agent-files`, `secrets` (gitleaks over the whole history, via
  the manual-stage `gitleaks-history` hook — with
  `G.3-gitleaks-history-floor.patch` it runs `scripts/gitleaks_history.sh`,
  which fails when the scan read no commits instead of logging "0 commits
  scanned." and passing, finding J-12), `manifest`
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
