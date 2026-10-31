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
  release (checked 2026-10-31). It installs `homeassistant==2026.10.4`:
  **no phcc release supports 2026.11.x yet** (2026.11.0 is not final; 0.13.375
  breaks on 2026.11.0b0 with an `httpx`/`httpx2` alias clash — the owner's
  local 2026.11.0b0 venv runs a *patched* phcc 0.13.364).
- `uv.lock` therefore resolves HA 2026.10.4; local `uv run pytest` runs on
  2026.10.4 and the floor is exercised with the patched prebuilt venv
  (`docs/development.md`).
- CI's `min` row installs `requirements/ha-min.txt` and, while phcc lags,
  **warns** instead of failing when the installed HA is below the
  `hacs.json` floor; the warn branch is deleted at the switch-over described
  in `docs/development.md`.
- `requires-python = ">=3.14.2"` (not `">=3.14"`): HA 2026.10/2026.11 declare
  >=3.14.2, and uv refuses to resolve below it. Ruff still targets py314
  (README §4.3.9).

If the owner answers D2 with **2026.10.4** instead, one line changes in
`hacs.json`; if with an earlier version, the two older prebuilt venvs in
`docs/development.md` join the CI matrix.
