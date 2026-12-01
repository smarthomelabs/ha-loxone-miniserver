# WP-CI.2 — dry-run loopback guard test fails on Linux CI

**Verdict: the probe (test) was wrong; the guard (product) is correct. Test-only
change; no product code touched, so no CHANGELOG entry.**

## Finding reproduced on Linux (verified, not inferred)

Docker was reachable through the Rancher Desktop socket (`DOCKER_HOST=unix://$HOME/.rd/docker.sock`;
the active docker context points at a stopped Docker Desktop socket). In a `python:3.14-slim`
container (repo mounted read-only, `aiohttp` installed from PyPI — no LAN host contacted; every
off-loopback probe is refused by the guard before the kernel, and TEST-NET addresses are unroutable
by design), the test's own probe code — extracted from `test_loopback_guard_refuses_everything_off_loopback`
with `ast`, not retyped — produced:

```
sendmsg_lb = refused: [Errno 22] Invalid argument
```

every other key correct (all eight off-loopback probes `refused: [Errno 13] takeover dry run: … (loopback only)`,
all loopback probes `allowed`). That is exactly CI run 46692982163 (`AssertionError: refused: [Errno 22] Invalid
argument`, the loopback assertion at line 718).

## Cause (lead confirmed)

The `sendmsg` probes passed ancillary data `(IPPROTO_IP, IP_TTL, struct.pack('B', 2))`.
Linux's `ip_cmsg_send()` requires an `int`-sized payload for `IP_TTL` (`ip(7)`) and returns
`EINVAL` for the 1-byte payload; XNU accepts both (verified locally: `'B'` and `'I'` both send fine).
So `sendmsg_lb` died in the **kernel**, after the guard had already let it through — the guard behaved
correctly on both platforms.

## Change (tests/takeover/test_dry_run.py only)

1. **Portable probe**: the `IP_TTL` cmsg now carries `struct.pack('I', 2)` (int-sized, valid per
   `ip(7)`; verified accepted on macOS 27 arm64 and on Linux in `python:3.14-slim`).
2. **ICMP race closed**: the `sendmsg` probes use a second UDP socket. On Linux an unconnected UDP
   socket reports a pending ICMP port-unreachable (from the earlier `sendto_lb` datagram to the
   closed discard port) as `ECONNREFUSED` on the *next* send of the same socket — a latent second
   Linux-only flake once the probe actually sends. 10/10 container runs with the fix show no flake.
3. **Kernel error can no longer masquerade as a guard refusal** (the strengthening the CI failure
   demanded): the eight off-loopback assertions now require the guard's own signature —
   `startswith("refused: [Errno 13] takeover dry run:")` **and** `"loopback only" in …` — not merely
   `startswith("refused")`. The guard raises `OSError(errno.EACCES, …)` (`scripts/takeover_dry_run.py`,
   `_install_loopback_guard`); a kernel `EINVAL`/`ECONNREFUSED` can no longer pass. The refusal-leak
   and `aiohttp`/resolver checks are unchanged, and nothing was loosened.

## Non-vacuity proof (Linux-only defect, so proven in the container, per rule 5)

- **Before**: `git show HEAD:tests/takeover/test_dry_run.py` run in the same container
  (`uv sync --frozen` from the lock): `FAILED …::test_loopback_guard_refuses_everything_off_loopback`
  — reproduces CI at pytest level.
- **After**: the whole file in the container: `23 passed, 1 skipped in 34.52s` (the skip is
  `test_dry_run…`: "chmod 0 does not refuse a read to root" — the container runs as root).
- **New assertion bites**: probe variant without the guard + 1-byte payload on Linux yields
  `refused: [Errno 22] Invalid argument`; the old weak assertion accepts it (`True`), the new
  one rejects it (`False`) — i.e. a guard hole hidden by a kernel error now fails the test.

## Verification (all `--frozen`, foreground)

| Check | Last line |
|---|---|
| `pytest -q -p no:cacheprovider` | `2095 passed, 4 skipped, 7 warnings in 389.31s (0:06:29)` |
| `ruff check` | `All checks passed!` |
| `ruff format --check` | `191 files already formatted` |
| `mypy` | `Success: no issues found in 192 source files` |
| `build_strings --check --require-complete` | `generated translations and icons are up to date` |
| `gen_entity_names --check` | `entity_names.json is up to date` |
| `gen_supported --check` | `docs/supported-controls.md is up to date` |
| `gen_compat --check` | `docs/compatibility.md is current` |
| `check_coverage` | `Coverage gate passed for 62 modules.` |
| `prek run --all-files` | all hooks Passed (incl. `pytest (fast subset, no network)`) |
| floor row (`check-aioloxone-ref.sh --path ../aioloxone` + `PYTHONPATH=../aioloxone/src:. pytest-ha202611 -q`) | `2095 passed, 4 skipped, 8 warnings in 388.54s (0:06:28)` |
| guard test file, Linux `python:3.14-slim` | `23 passed, 1 skipped, 5 warnings in 34.52s` |

Known flaky `tests/takeover/test_shims_events.py:302` did not fire. No strings/translations files
touched (WP-CI.1 owns them). No product/guard/library change; no unique_id, snapshot or workflow touch.

## Review fixes (integrator, after the Opus review)

- The `connect` probe uses `create_connection`, which resolves first, so the guard's DNS
  branch refused it and the `socket.connect` branch was never exercised. New probe
  `connect_raw` (`socket.socket().connect(...)`) reaches that branch.
- Every off-loopback refusal is now pinned to the branch that must refuse it
  (`DNS lookup of`, `socket.connect to`, `socket.bind to`, `socket.getnameinfo for`,
  `socket.sendto to`, `socket.sendmsg to`), and the aiohttp refusal must carry the
  guard's `DNS lookup of` reason, not just any `refused`.
- `nameinfo_lb` uses `NI_NUMERICHOST | NI_NUMERICSERV`, so it never does a reverse
  lookup of 127.0.0.1 that could leave the machine unseen by the audit hook.
- Correction to the udp2 reasoning above: an unconnected UDP socket without `IP_RECVERR`
  never sees the ICMP error, so there was no ECONNREFUSED race. udp2 stays as a defensive
  choice only.
- Result: test file `24 passed` on macOS; the loopback test `1 passed` in
  `python:3.14-slim` on Linux.
