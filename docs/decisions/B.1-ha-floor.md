# B.1 — Minimum Home Assistant version (D2 unanswered: default used)

Status: **default applied**, D2 still open for the owner. The
floor-vs-reality tension this record used to carry is **resolved in principle
and pending in practice**: WP-I.2 prepared the switch-over to Home Assistant's
own `pytest-homeassistant` plugin, whose pin installs the floor exactly, and
the plugin's `2026.11.0` final has been on PyPI since 2026-11-05; the patches
sit unapplied because the files they touch are owner-only, not because the
release is missing. See `docs/development.md` "Test toolchain" and
`docs/rework/reports/WP-I.2.md`.

Decision D2 is unanswered, so WP-B.1 uses the recommended default: **floor
2026.11.0** (`hacs.json` `"homeassistant": "2026.11.0"`). Nothing in the
skeleton needs a 2026.11 API yet, so lowering the floor later costs one
`hacs.json` line; raising it later is harder — HACS hides releases below the
floor from users on older installs.

What is true **as committed today** (before the owner applies the `I.2-*.patch`
set, which is the interim state while those files wait for the owner):

- `requirements/ha-min.txt` pins
  `pytest-homeassistant-custom-component==0.13.375`, the newest release of the
  now-discouraged package (it pins `homeassistant==2026.10.4`; no release ever
  supported 2026.11.x and upstream declared it broken on 2026-11-03).
- `uv.lock` therefore resolves Home Assistant 2026.10.4; local
  `uv run --frozen pytest -q` runs on 2026.10.4 and the floor is exercised with
  the patched prebuilt venv (`docs/development.md` "Local Home Assistant
  venvs").
- CI's `min` row installs `requirements/ha-min.txt` and — since the WP-F.3
  matrix patch — **fails** while the toolchain cannot install the floor, and
  `tests/test_bootstrap.py::test_toolchain_meets_floor` says the same from
  inside the suite on that row (`HA_REQUIRE_FLOOR=1`, set there only);
  elsewhere it skips with the switch-over reason, so rule 12's bare commands
  stay green. The row is red by design until the patches land, and WP-B.3 waits
  for that switch-over (finding I-3: it writes the 2026.11 entry APIs — `None`
  returns, `async_unload_platforms_or_raise` — that 2026.10.4 rejects).
- `requires-python = ">=3.14.2"` (not `">=3.14"`): HA 2026.10/2026.11 declare
  >=3.14.2, and uv refuses to resolve below it. Ruff still targets py314
  (README §4.3.9).

What becomes true **when the owner applies `I.2-*.patch` (and `I.3-*.patch`,
which sits on top of it) and re-locks**: the
test group pins `pytest-homeassistant==2026.11.0`, which pins
`homeassistant==2026.11.0`, so floor, lock and `requirements/ha-min.txt` agree
and the floor is installable exactly as declared. The `min` row turns green
without any opt-in (the floor test asserts unconditionally and
`HA_REQUIRE_FLOOR` is retired), the CI beta row installs the plugin and Home
Assistant as a matching pair, and the D2 tension recorded here is closed — the
floor stays 2026.11.0 and nothing about it needs a workaround any more.

If the owner answers D2 with **2026.10.4** instead, one line changes in
`hacs.json` (and the plugin pin in `pyproject.toml`,
`requirements/ha-min.txt` and the CI floor check move with it — under the new
plugin those three plus `hacs.json` are the whole surface); if with an earlier
version, the two older prebuilt venvs in `docs/development.md` join the CI
matrix.
