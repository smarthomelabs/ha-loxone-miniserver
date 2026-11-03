# WP-G.1: The library's fake Miniserver runs under the real `hass` fixture, and the unloading check accepts B.3's thin `__init__.py`

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/G.1-b3-harness-wiring` off `main` |
| Depends on | – (library main as is; no library change needed) |
| Runs in parallel with | WP-G.2, WP-G.3, WP-G.4, WP-G.13, WP-G.14 (they edit prompts only; this package edits no prompt) |
| Size | S (≈ ½ day) |
| Must merge before WP-B.3 | **yes** (J-1, J-2, J-6) |
| Owner | none |

```
P=~/github/wt/G.1
mkdir -p "$P"
git -C ~/github/ha-loxone-miniserver worktree add "$P/ha-loxone-miniserver" -b wp/G.1-b3-harness-wiring main
git -C ~/github/aioloxone worktree add --detach "$P/aioloxone" main   # ../aioloxone = library main, no rewrites
cd "$P/ha-loxone-miniserver"
uv sync --frozen
scripts/check-aioloxone-ref.sh
```

Read first: `AGENTS.md`; `.agents/skills/ha-testing/SKILL.md` and
`reference/harness.md`; `tests/conftest.py`; `pyproject.toml`
`[tool.pytest.ini_options]`; the library's `src/aioloxone/testing/pytest_plugin.py`
and its root `conftest.py` plus `pyproject.toml` addopts (`-p no:aioloxone`),
read with `git -C ../aioloxone show HEAD:<path>`; `tests/quality_scale/checks.py`
§"runtime / types" and `check_config_entry_unloading`;
`tests/quality_scale/test_selftest.py` (the entry-setup cases).

## Goal

WP-B.3 can write `async def test_x(hass, fake_miniserver)` and it runs, in the
same way, on the locked toolchain and on the prebuilt floor runner. The
quality-scale checks B.3 flips accept the layout B.3 is told to write.

## Findings

- **J-1** (blocking-for-B.3). phcc disables socket creation for every test
  (pytest-socket). The library's `fake_miniserver` starts a real 127.0.0.1
  server, so a test that requests `hass` and `fake_miniserver` errors with
  `HASocketBlockedError: A test tried to use socket.socket`, raised from
  `asyncio.create_server`. Requesting pytest-socket's `socket_enabled` first
  makes the same test pass on HA 2026.10.4 and on 2026.11.0b0.
- **J-2** (blocking-for-B.3). The fake fixtures arrive only through the library's
  `pytest11` entry point. They exist in the uv venv (editable install) and are
  missing on the PYTHONPATH floor runner (`pytest-ha2026.11b`, nothing
  installed). Declaring `pytest_plugins = ["aioloxone.testing.pytest_plugin"]`
  raises `ValueError: Plugin already registered under a different name` in the
  uv venv unless `-p no:aioloxone` is also given.
- **J-6** (blocking-for-B.3). `check_config_entry_unloading` (`checks.py:933-942`)
  requires every module-level `async_unload_entry` to call
  `async_unload_platforms_or_raise`. It does not follow the delegation that
  `entry_setup_functions` follows for setup. A wrapper
  `async def async_unload_entry(hass, entry): await _entry.async_unload_entry(hass, entry)`
  in `__init__.py` is reported as a defect; a re-export is clean.

## Deliverables

1. `pyproject.toml` addopts: add `-p no:aioloxone` with a comment (one plugin
   source for both toolchains; the library does the same). `tests/conftest.py`:
   `pytest_plugins = ["aioloxone.testing.pytest_plugin"]` at module level.
2. `tests/conftest.py`: a `pytest_collection_modifyitems` hook (or an equivalent
   fixture) that adds pytest-socket's `socket_enabled` **before** the fake
   fixtures for every test whose `fixturenames` include `fake_miniserver` or
   `fake_miniserver_factory`, and for nothing else. Document in the docstring why
   this does not reopen the network. phcc's `socket_allow_hosts(["127.0.0.1"])`
   still restricts `connect` — verify that, don't assume it. If it turns out not
   to hold, restore the restriction in the same hook with
   `pytest_socket.socket_allow_hosts(["127.0.0.1", "::1"])`.
3. `tests/test_harness_wiring.py` (real `hass` fixture, no mocks):
   - HA's own session (`async_get_clientsession(hass)`) GETs
     `f"{fake_miniserver.url}/jdev/cfg/apiKey"` → 200, and opens and closes
     `fake_miniserver.ws_url`;
   - a test **without** the fake fixtures asserts that `socket.socket()` still
     raises phcc's blocked-socket error (sockets stay closed elsewhere);
   - a test with the fake asserts that a `connect` to `192.0.2.1:80` (TEST-NET-1)
     is refused by pytest-socket immediately (loopback only).
4. `tests/quality_scale/checks.py`: generalise the entry-setup resolver to take the
   function name (`async_setup_entry` / `async_unload_entry`).
   `check_config_entry_unloading` resolves the entry unload exactly as setup is
   resolved: `__init__.py` definition, re-export, or pure wrapper; platform
   modules ignored; missing, cycle, or delegation to a missing module → problem.
   It then checks only the resolved function. Keep the existing messages' shape.
5. `tests/quality_scale/test_selftest.py`: cases for wrapper-clean,
   re-export-clean, wrapper-to-module-without-`or_raise` → problem, no unload →
   problem, delegation to a missing `entry.py` → problem.
6. `docs/development.md`: a short "Fake Miniserver in tests" paragraph (plugin
   wiring, sockets, a 6-line example). In the report, hand WP-G.13 the sentence for
   B.3's harness section: "fixtures come from `aioloxone.testing` via
   `tests/conftest.py`; never add a second registration".

## Tests and non-vacuity

Record each in the commit body (failing run, restore, passing run):
- Remove the `socket_enabled` wiring → `test_harness_wiring.py` errors with the
  blocked-socket error.
- Remove `-p no:aioloxone` → collection fails with "Plugin already registered"
  in the uv venv.
- Remove `pytest_plugins` → on the floor runner the fixture `fake_miniserver` is
  not found.
- Unloading check: revert to the old body → the wrapper-clean selftest fails.
  Drop the `or_raise` call in the synthetic `entry.py` → the problem selftest
  stays red under the new body.

## Out of scope

The B.3 harness fixtures themselves (`feed`, `sent_commands`, `loxapp3_with`…),
any `custom_components/` change, prompt files (WP-G.13), protected files.

## Rules

- Real `hass` fixture; nothing under `homeassistant.*` is patched; the fake comes
  from `aioloxone.testing` and is never copied into this repository.
- Protected files only as owner patches (none expected here).
- Never push, tag or open anything on GitHub; never contact a Miniserver or a live
  Home Assistant; never use `mcp__loxone__*`.
- Small conventional commits (`test(harness): …`, `test(quality-scale): …`). No AI
  attribution trailers, no agent `Signed-off-by`. Never push.

## Verification

```
scripts/check-aioloxone-ref.sh
uv sync --frozen
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run prek run --all-files
PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha2026.11b -q   # same pass/skip set plus the new tests
git -C ~/github/aioloxone worktree remove "$P/aioloxone"                         # when done
```

## Report

README §4.8, plus: both toolchains' summary lines, the three non-vacuity runs
for the wiring and the two for the check, and the hand-off sentence for WP-G.13.
