# Platinum (3 rules)

Conventions as in [bronze.md](bronze.md). These rules are mostly met in the `aioloxone` repository;
verify there too, at the version pinned in `manifest.json`.

| Rule | Requirement | How this project meets it | Check |
|---|---|---|---|
| `async-dependency` | The library is asyncio-native | `aioloxone` is asyncio + aiohttp; CPU-bound crypto (`cryptography`) is short; structure parse off the loop for large payloads | review the library's transport; `tests/test_init.py` runs with HA's blocking-call detection active (no `Detected blocking call` in `caplog`) |
| `inject-websession` | The library accepts HA's `aiohttp.ClientSession`, and **all** HTTP and the websocket go through it | `aioloxone.Miniserver(session, ...)`; websocket via `session.ws_connect`; the integration passes `async_get_clientsession(hass, verify_ssl=...)` (or `async_create_clientsession` if cloud cookies must stay isolated); no `websockets` package, no own `SSLContext` | QS `test_session_injected` (AST: no `ClientSession(` call in the integration; the client constructor receives a session); library test that it never creates a session |
| `strict-typing` | Library ships `py.typed`; typed config entry everywhere; mypy strict passes; no exemptions | `mypy --strict` for `custom_components/loxone_miniserver` and `tests/` in CI; `LoxoneConfigEntry` on every entry point, platform setup, diagnostics, options flow | `uv run mypy`; QS `test_py_typed_in_aioloxone`, `test_entry_points_annotated` |

The tier text also mentions "data efficiency" and "code comments" without rule ids; there is nothing
to mark in `quality_scale.yaml` for them, but changed-only state writes (`ha-integration-dev`) cover
the former.
