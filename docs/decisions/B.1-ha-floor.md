# B.1 — Minimum Home Assistant version (D2 unanswered: default used)

Status: **default applied**, D2 still open for the owner.

Decision D2 is unanswered, so WP-B.1 uses the recommended default: **floor
2026.11.0** (`hacs.json` `"homeassistant": "2026.11.0"`). Nothing in the
skeleton needs a 2026.11 API yet, so lowering the floor later costs one
`hacs.json` line; raising it later is harder — HACS hides releases below the
floor from users on older installs.

Consequences taken in this package:

- `requirements/ha-min.txt` pins
  `pytest-homeassistant-custom-component==0.13.375`, the newest phcc
  release (re-checked on PyPI 2026-11-03). It installs `homeassistant==2026.10.4`:
  **no phcc release supports 2026.11.x yet** (0.13.375 breaks on
  2026.11.0b0 twice — `httpx`/`httpx2` alias clash and a moved
  `_clear_logger_overwrites` import; the owner's local 2026.11.0b0 venv runs a
  *patched* phcc 0.13.375 behind an import-order wrapper).
- `uv.lock` therefore resolves HA 2026.10.4; local `uv run pytest` runs on
  2026.10.4 and the floor is exercised with the patched prebuilt venv
  (`docs/development.md`).
- CI's `min` row installs `requirements/ha-min.txt` and — since the WP-F.3
  matrix patch (`docs/provenance/owner-patches/F.3-ci-matrix.patch`), with the
  warn branch deleted — **fails** while phcc cannot install the floor, and
  `tests/test_bootstrap.py::test_toolchain_meets_floor` says the same from
  inside the suite on that row (`HA_REQUIRE_FLOOR=1`, set there only);
  elsewhere in the suite it skips with the switch-over reason while the lock
  lags, so rule 12's bare commands stay green. The row is red by design until
  the switch-over in `docs/development.md`. WP-B.3 waits for that switch-over (finding I-3: it
  writes the 2026.11 entry APIs — `None` returns,
  `async_unload_platforms_or_raise` — that 2026.10.4 rejects).
- `requires-python = ">=3.14.2"` (not `">=3.14"`): HA 2026.10/2026.11 declare
  >=3.14.2, and uv refuses to resolve below it. Ruff still targets py314
  (README §4.3.9).

If the owner answers D2 with **2026.10.4** instead, one line changes in
`hacs.json`; if with an earlier version, the two older prebuilt venvs in
`docs/development.md` join the CI matrix.
