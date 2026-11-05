# WP-I.2: Move the test toolchain to core's `pytest-homeassistant`

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/I.2-pytest-homeassistant` off `main` |
| Depends on | `pytest-homeassistant` **2026.11.0 final** on PyPI (check `https://pypi.org/pypi/pytest-homeassistant/json`; on 2026-11-05 only `2026.11.0b4…b6` existed). Until it exists, prepare everything and report **BLOCKED on the release** with the branch ready. |
| Runs in parallel with | WP-I.1 (file-disjoint) |
| Size | S–M (≈ 1 day) |
| Must merge before | WP-B.3 (its verification runs on the floor) |
| Role | tests, docs and owner patches; no `custom_components/` change |

## Goal

`pytest-homeassistant-custom-component` is discontinued: its last release (0.13.375) pins
Home Assistant 2026.10.4, and its maintainer points custom integrations to core's
`pytest-homeassistant`, which publishes one version per HA release and pins it. CI's
`test (beta)` row fails today because the beta row installs HA 2026.11.0 next to the old
plugin (`ImportError: cannot import name '_clear_logger_overwrites'`), and the `min` row is red
by design until the lock reaches the 2026.11.0 floor. After this package both rows test what
their names say, and the floor is installable as declared.

`docs/rework/reports/PROBE-ha-2026-11-0.md` §"What the switch-over needs" is the plan; it
measured 135 passed / 24 skipped / 0 failed on HA 2026.11.0 final with `pytest-homeassistant`
2026.11.0b6 and the floor test passing. Follow it; the steps below restate it with owners.

## Deliverables

1. **Imports**: the five `pytest_homeassistant_custom_component` imports become
   `pytest_homeassistant` (same submodule paths: `.common`, `.plugins`).
2. **pytest config** (`pyproject.toml` `[tool.pytest.ini_options]` addopts): add
   `-p no:respx` next to `-p no:aioloxone` (HA 2026.11 aliases `httpx` to `httpx2`; respx's
   plugin needs the real httpx). Keep G.1's `pytest_plugins` registration and the
   `socket_enabled` wiring. Add a mypy override for `pytest_homeassistant.*` if needed.
3. **Dependencies — owner patch** (lock and protected files): replace
   `pytest-homeassistant-custom-component` with `pytest-homeassistant==2026.11.0` in the test
   group, drop `syrupy`/`freezegun` lines the plugin now brings, keep `pytest-cov`; mirror it in
   `requirements/ha-min.txt` with the HA version it forces. Deliver as
   `docs/provenance/proposed-patches/I.2-uv-lock-switch.patch` (pyproject + lock + ha-min),
   generated with `uv lock` in **your own worktree only** and reverted there; say which
   library `main` sha `../aioloxone` pointed at (the lock records its dev group).
4. **CI — owner patch** `I.2-ci-matrix.patch`: `min` installs `requirements/ha-min.txt`
   (plugin pins the floor → the row turns green); `beta` installs **both**
   `homeassistant` and `pytest-homeassistant` at the newest matching pre-release (they pin
   each other — a bare HA beta breaks the plugin), with the import-order wrapper only if the
   probe shows it is still needed; `latest` follows the lock. Keep the deploy-key checkout
   lines as they are.
5. **Retirements**: the patched prebuilt runner `venv-ha202611b` and its `.PATCHED` note in
   the docs, the "no phcc release supports 2026.11" paragraphs, the
   `test_toolchain_meets_floor` skip-with-switch-over branch, the phcc↔HA mapping table
   (replace with "plugin version == HA version, upgrade together"),
   `docs/decisions/B.1-ha-floor.md` status (the D2 tension is resolved), and the AGENTS.md
   line about phcc (owner patch `I.2-agents-md.patch`; then `scripts/sync-agent-files.py`).
6. **Docs**: `docs/development.md` test-toolchain section rewritten for the new plugin.

## Tests and non-vacuity

- The full suite on HA 2026.11.0 with `pytest-homeassistant` 2026.11.0: pass/skip counts
  equal to or better than the probe's; `HA_REQUIRE_FLOOR=1 uv run pytest
  tests/test_toolchain.py` (or wherever the floor test lives) passes.
- Non-vacuity: with the old plugin installed in a scratch venv, the floor test fails
  (record it); without `-p no:respx` on a tree that imports respx, the import-order failure
  appears (or record that it no longer does).

## Out of scope

`custom_components/`, specs and B/C prompts (WP-I.1), the library, applying any patch.

## Rules

Protected files only as patches under `docs/provenance/proposed-patches/`; never
`ALLOW_PROTECTED_EDIT`, never `--no-verify`, never commit a rewritten `uv.lock` or
`pyproject.toml` retarget. Per-package layout with a detached library worktree beside yours
(G.2). Scrub `GIT_*` before scratch repositories. No Miniserver or live HA contact, no
`mcp__loxone__*`. No AI attribution trailers, no agent `Signed-off-by`. Never push.

## Verification

```bash
uv sync --frozen
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run prek run --all-files
for p in docs/provenance/proposed-patches/I.2-*.patch; do git apply --check "$p" && echo "ok $p"; done
```

## Report

`docs/rework/reports/WP-I.2.md`: versions used, pass/skip counts per HA version, every patch
with sha256 and base, the apply order (with the deploy-key CI patch already on `main`), the
retirements done, and the owner steps.
