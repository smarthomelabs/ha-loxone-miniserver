# WP-G.1 review — merged (J-1, J-2, J-6)

Branch `wp/G.1-b3-harness-wiring` (`894fd6c` + 4, tip `6ee2039`) reviewed
against the package `docs/rework/prompts/WP-G.1-b3-harness-wiring.md`, not the
report. Merged as `7b68de0` onto `main` at `a43c8ff`. Nothing pushed, no PR or
issue touched, no `mcp__loxone__*` call, no live device contacted. No secret in
the diff (the only `apiKey` hit is the synthetic `/jdev/cfg/apiKey` endpoint
path; the probe address is TEST-NET-1 `192.0.2.1`).

## Adjudication: the `pyproject.toml` addopts change — AUTHORIZED

The queue-run rule "never rewrite `pyproject.toml` or `uv.lock`" yields to the
package, which lists it verbatim as deliverable 1: *"`pyproject.toml` addopts:
add `-p no:aioloxone` with a comment"* — in-tree, on this branch, and the
non-vacuity list includes dropping it. It is not a protected file
(`scripts/guard/check_protected.sh` does not list it) and carries no
dependency change. Cross-checked: `git log -p 894fd6c..6ee2039 -- uv.lock` is
empty, and the `pyproject.toml` diff is exactly the addopts line plus its
explanatory comment. The registration stays single: `tests/conftest.py` is the
only `pytest_plugins`, `pyproject.toml` is the only `-p no:aioloxone`, and no
command line or prek hook re-registers the plugin. **Not a scope violation.**

## Re-runs (fresh detached checkout `6ee2039`, library main `df26724` detached)

Sandbox denied a command cwd outside the repository (same condition the run
report documents), so the scratch worktrees lived under the approved temp dir
and commands ran as equivalents: `uv sync --frozen --directory`, `env -C
<worktree> uv run --frozen --no-sync …`, and `bash <worktree>/scripts/…`.

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK — `aioloxone` at `df26724` == library `main` |
| `uv run --frozen pytest -q` | **111 passed, 25 skipped** — matches the report |
| `uv run --frozen prek run --all-files` | **16/16 passed** |
| `uv run --frozen ruff check` / `format --check` / `mypy` | green (21 files, strict) |
| `PYTHONPATH=<lib>/src pytest-ha2026.11b -q` | **112 passed, 24 skipped** — matches the report |
| trailers `git log 894fd6c..6ee2039` | no `Co-Authored-By`/`Assisted-by`/`Signed-off-by`; secrets grep clean |

Non-vacuity proofs re-run by the reviewer (both reproduced the report exactly,
tree restored clean after):

1. **Splice removed** (`requested = set()`): `1 failed, 1 passed, 5 errors`,
   9 `HASocketBlockedError: A test tried to use socket.socket` hits — restore →
   `4 passed`.
2. **Old unload-check body restored** (no resolution): **7 unload selftests
   fail**, exactly the seven the report names; restore → `47 passed`. (The
   report's honest note — re-export passed under the old body too, so that
   shape is additionally pinned through `entry_unload_functions` — checks out.)

The report's remaining five wiring proofs and the second check proof were not
re-run here (the two above are the load-bearing ones); the final tree passes
independently on both toolchains, which is their union.

## Test honesty

`tests/test_harness_wiring.py` uses the real `hass` fixture and
`async_get_clientsession(hass)`; nothing under `homeassistant.*` is patched;
the fake is the library's, never copied (AGENTS.md rule 4). `192.0.2.1` is
RFC 5737 documentation space. The one fixture-state touch — clearing phcc's
`HASocketBlockedError.instances` in the deliberate blocked-socket probe — is
teardown bookkeeping for the suite's own `verify_cleanup`, documented in the
docstring, not a mock (finding for hand-off below). The scoping claim ("for
nothing else") holds in code (`requested` gate) and is pinned by
`test_sockets_stay_blocked_without_a_fake`; loopback-only under the fake is
pinned by the TEST-NET-1 refusal test.

## J-6 fix

`entry_functions(tree, platform_names, want)` over `_EntryResolver` mirrors
setup and unload exactly (definition / re-export / pure wrapper; platforms
ignored; missing, hole, cycle → problem, never silent);
`check_config_entry_unloading(tree, platform_names)` checks only the resolved
function; message shapes kept. Sole call site updated
(`tests/test_quality_scale.py:342`). Selftests cover wrapper-clean,
re-export-clean, aliased wrapper, wrapper→module-without-`or_raise`, missing
unload, missing `__init__.py`, platform-unload ignored, missing delegate, cycle
— nine cases. Ignoring *platform* unloads is the correct reading of
`config-entry-unloading` (the rule is about the entry).

## Merge and conflict

`git merge-tree main 6ee2039` (main `a43c8ff`; main had moved twice during the
review, conflict surface unchanged): one content conflict, `CHANGELOG.md`,
both sides appending a separate bullet under `### Added`;
`docs/development.md` auto-merged (G.3's phcc checklist and G.1's "Fake
Miniserver in tests" coexist). Resolution in merge commit `7b68de0`: deleted
the three conflict markers, kept both bullets (G.3 first, G.1 below) — both
entries survive verbatim, no semantic clash. Merged result verified before the
ref move: `117 passed / 25 skipped` (uv venv), `118 passed / 24 skipped` (b0
runner; +6 G.3 gitleaks-script tests), prek 16/16, ruff/mypy green, tree
clean. (One scare was self-inflicted scratch noise: moving the merge worktree
after `uv sync` left stale absolute shebangs in the moved `.venv`, which made
a fallback interpreter choke on PEP 695; a fresh `uv sync --frozen` cleared
it — nothing in the tree was involved.)

Landed by CAS: `update-ref refs/heads/main <review-commit> a43c8ff` after
`merge-base --is-ancestor`.

## Hand-offs (from the run report, confirmed here)

* **phcc `verify_cleanup` counts blocked-socket errors** — a test that
  deliberately trips the socket block must clear
  `HASocketBlockedError.instances` or it fails in teardown. B.3 hits this if
  it probes the guard; belongs in B.3's harness section via **WP-G.13**,
  together with the registration sentence: fixtures come from
  `aioloxone.testing` via `tests/conftest.py` (one registration, `-p
  no:aioloxone` in addopts) — never add a second one.
* **Library doc nit (owner, aioloxone):** `fake_miniserver_factory` fixture
  docstring shows `await fake_miniserver_factory(config)`, but the factory is
  not callable — the API is `create()` / `stop()` / `aclose()`. One-line fix
  in the library; nothing outside this repo was touched.
* **`uv run` re-locks `uv.lock`** in a worktree whose `../aioloxone` carries
  extra dev groups (run report §6) — for **WP-G.2**: either docs/hooks say
  `uv run --frozen`, or regenerate the lock against a matching library ref.

## Verdict

**MERGED** — merge commit `7b68de0` onto `main` `a43c8ff`; this report lands
directly on top. WP-B.3 is unblocked on J-1, J-2 and J-6.
