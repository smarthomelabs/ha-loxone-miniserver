# WP-I.6 — the integration adopts the aioloxone 0.2.0 public API

* Branch `wp/I.6-adopt-0.2.0`, made from `main` at `3c45804`; nothing was
  rebased, amended, reset or pushed, and there is no trailer of any kind on any
  commit. The sibling `../aioloxone` is a detached checkout of the 0.2.0
  candidate (`wp/P.10-fake-client`): read, never edited.
* Inputs read first: the library's migration note (`WP-P.8.md` §7 and §13.2,
  the M4/M6 rows), the 0.2.0 `CHANGELOG.md` Breaking/Added entries, and the
  carry-over findings in `P.8-final-review.md` (Major 1, Minors 2 and 3).
* Clean room: PyLoxone, loxone-mac and any `legacy/` directory were not opened
  (no home-relative path is spelled here: the same rule the P.8 review, minor 4,
  asked of the library's note). No network and no hardware: every socket in the
  tests is the shipped `aioloxone.testing` fake or a loopback listener. Every
  `uv` command carried `--frozen`.

## 1. Commits

| Commit | Subject | Items |
|---|---|---|
| `1b9aa22` | `api: take the client, the companions and the raw-path gate from the aioloxone root` | 1 |
| `cb09839` | `config_flow: read the probe answer through aioloxone's probe(), one attempt for discovery` | 2, 4 (and the takeover fix the gate forced, §6) |
| `c68f32a` | `services: pin the raw-command refusal order (value before target)` | 3 |
| `6cfbf56` | `pin: require aioloxone 0.2.0 in the manifest, propose the pyproject bump` | 5 |
| `758883b` | `docs: report the I.6 run` | this report |
| `f82f60f` | `docs: correct the I.6 report's counts and its clean-room line` | §1, §2, §11 |
| this commit | `docs: carry the I.6 report's gate run to the final head` | §8 |

`git log --oneline main..HEAD` showed exactly these seven commits after the I.6
run, one topic each, with `git status` clean. The last three are the report and
its two corrections; nothing in them touches code, a test or a manifest. Fix
round I.6b adds four more (§12): `5eb2afb` (item 2), `339dbb0` (item 3),
`0e0b425` (item 4), `94a678c` (item 6), and the commit carrying §12.

## 2. Item 1 — one import path, no obsolete casts, no local rule set

Adopted from the aioloxone root, in place of submodule paths:
`Structure` (`__init__`, `entry`, `entity`, `dynamic`, `runtime`,
`config_flow`, `stale`, `options_flow`, `window_contacts`), `MiniserverClient`
(`entry`, `runtime`, `config_flow`, `replaced`), `ApiKeyInfo` (`__init__`,
`devices`), `AuthFailureLedger` (`runtime`, `config_flow`), `StructureChanged`
(`entry`, `dynamic`), `validate_command_path` (`services`, the takeover
`shims`) and `probe` (`config_flow`, `replaced`).

The four casts the note calls redundant are gone — `__init__.py:147`,
`entry.py:269`, `entity.py:351`, `config_flow.py:414`, all
`cast("Structure", …)` — because `session.structure` is the structure layer's
model now, and `config_flow.py`'s comment about a contract protocol that "does
not declare `ms_info`" is no longer true.

**One cast stays, and the note allows it:** `__init__.py`'s
`probe = cast("ApiKeyInfo", session.probe)`. `MiniserverClient.probe` is
`ApiKeyInfo | None` in 0.2.0 (P.8 §7 says the accessor keeps its type and the
cast may stay), and setup reads it after `connect()` returned, so the
surrounding comment says exactly that instead of leaving a bare cast.

Shims deleted with it: `services.py`'s ~90-line command-path rule set
(`_VALUE_MAX_LENGTH`, `_VALUE_ALLOWED_CHARS`, `_NUMERIC_SPELLING`, `_HEX_ID`,
`_NON_FINITE_WORDS`, `_ESCAPE_FORBIDDEN`, `_ESCAPE_HEX`, `_ESCAPE_HEX_DIGITS`,
`_escapes_are_well_formed`, `_argument_is_well_formed`,
`validate_command_value`) — the note's own wording is that every call site
becomes `validate_command_path` — plus the `if TYPE_CHECKING: from
aioloxone.structure import Structure` and `from aioloxone.contract import
StructureChanged` shims, and the `math`, `re` and `urllib.parse` imports that
existed only for the rule set. `grep -rn validate_command_value` now finds only
history (this report and `WP-C.6.md`).

**Private imports: none.** `grep -rn "aioloxone\._"` finds only
`aioloxone.__version__` in `diagnostics.py`, which is a documented module
attribute rather than a submodule. Nothing private needed to stay.

Submodule imports that stay, and why:

* `aioloxone.transport` `DialTarget`, `HttpApi` in `config_flow.py` only — the
  DHCP step's single attempt (§5; `probe()` has no `tries` parameter).
* `aioloxone.structure`'s model names that the root does not export:
  `MINIMUM_SUPPORTED_FIRMWARE`, `Control`, `LockState`, `UNLOCKED`,
  `parse_lock`, `diff`, `MiniserverType`, `software_version_string`,
  `LockSource`, `is_writable`, `clean_unit`, `parse_format`,
  `temperature_unit`, `WindowPosition`/`parse_window_states`/`window_position`.
  `Control` is deliberately **not** taken from the root: `aioloxone.Control`
  does not exist (measured — `AttributeError: module 'aioloxone' has no
  attribute 'Control'`; mypy calls it "not valid as a type"), so the
  annotation keeps `aioloxone.structure`.
* `aioloxone.structure` `Structure`, type-only, at 11 sites where the same
  import line takes `Control`; the root exports the same class, so this is a
  spelling, not a second type.
* `aioloxone.controls.*` (the typed control model), `aioloxone.protocol.tables`
  (`WeatherTableEntry`) and `aioloxone.protocol.timebase` — not root exports.
* `aioloxone.redaction` — the root docstring names that module as the way in.

Non-vacuity: an import path has no behaviour, so the proof that the swap is not
a no-op is the suite it does not change — the library gate refuses the same 22
malformed values and accepts the same 8 documented shapes
(`tests/services/test_send_command.py`, unchanged parametrisation), and the two
service tests that pin the refusal keys still pass. The one wording assertion
that had to move is named in §7.

## 3. Item 2 — the `probe` local at the three flow sites

Sites, as the final review names them: the DHCP step and the shared
`_async_validate` (user, reauth, reconfigure, discovery_confirm) in
`config_flow.py`, and `replaced.py`'s fix flow. All three hold the library's
answer in a local named `info`; `probe` is the call, `info` is its
`ApiKeyInfo`.

One test per site, each on the real `hass` fixture with the real flow manager:

* `tests/config_flow/test_dhcp.py::test_the_probe_answer_names_the_serial_the_discovery_claims`
  — the fake's serial differs from the advertisement's MAC, so only the probe
  answer can name the card.
* `tests/config_flow/test_user.py::test_the_probe_answer_identifies_the_box_before_the_login`
  — a refused login shows `invalid_auth`, leaves no entry and no token.
* `tests/repairs/test_replaced.py::test_the_fix_flow_reads_the_new_serial_from_the_probe_answer`
  — the fix flow re-keys the entry from the probe answer alone.

Failing run, with the shadowing local reintroduced at the two `probe()` sites
(`probe = await probe(...)`, the note's literal line):

```
FAILED tests/config_flow/test_user.py::test_the_probe_answer_identifies_the_box_before_the_login
  - AssertionError: assert {'base': 'unknown'} == {'base': 'invalid_auth'}
FAILED tests/repairs/test_replaced.py::test_the_fix_flow_reads_the_new_serial_from_the_probe_answer
  - AssertionError: assert 'form' == 'create_entry'
2 failed, 5 warnings in 0.63s
```

Both map the `UnboundLocalError` through their broad `except Exception` (the m6
rule) and answer `unknown` or the form again — the same defect, which is why the
review called it a trap rather than a crash.

**The DHCP site cannot fail that way, and the first version of this section said
it did** (review I.6, Major 1; corrected here and in §12). That step keeps
`HttpApi(..., tries=1)` for item 4 and calls no `probe()`, so a local named
`probe` inside it shadows nothing the step uses. Measured with the local
renamed (`probe, _ = await HttpApi(...)`, `probe.serial`, both references):

```
$ uv run --frozen pytest tests/config_flow/test_dhcp.py -q --no-cov -p no:cacheprovider
13 passed, 5 warnings in 1.06s
```

The `UnboundLocalError` quoted here before reproduced only because the step was
*also* moved onto `probe()`, which item 4 forbids; no test of the branch can
fail on that rename. The rename is defensive — it keeps `probe` free in a step
that may one day call the library's one-call probe. What
`test_the_probe_answer_names_the_serial_the_discovery_claims` does prove is the
other half, and it bites: the card's serial comes from the probe answer, never
from the advertisement's MAC (§12, item 1). Restored, the three sites pass and
the three files pass in full (13, 20 and 16 tests).

The `tests/config_flow/test_user.py` TLS test wraps the probe to record the
dialled target (the fake has no TLS listener). Its wrapper is now `one_probe`,
for the same reason: a local named `probe` in that test body would shadow the
imported `probe()` it calls.

## 4. Item 3 — the refusal order

`_send_raw` judges the value and then resolves the target, which is `main`'s
order. The note's "move the call inside the `try`" would put the target first;
the review's minor 2 asked for the narrow edit and this branch takes it: the
validation line has its own `try: … except LoxoneArgumentError` raising the
shipped `command_value_invalid`, and `_translate_service_error` gained the same
mapping for a refusal raised at send time (`# noqa: PLR0911` on the branch
chain, as `commands.translate_error` already does).

`tests/services/test_send_command.py::test_a_call_invalid_on_both_counts_hears_about_the_value`
drives one real service call with an unknown uuid **and** a value with a space.

Failing run with the validation moved after `_resolve_target`:

```
E  AssertionError: assert 'uuid_not_in_structure' == 'command_value_invalid'
FAILED tests/services/test_send_command.py::test_a_call_invalid_on_both_counts_hears_about_the_value
1 failed, 66 deselected, 5 warnings in 0.31s
```

## 5. Item 4 — DHCP discovery keeps one attempt

The DHCP step still probes through `HttpApi(…, tries=1)`. `probe()` has no
`tries`, so "the 0.2.0 equivalent" of `tries=1` is that call, which 0.2.0 keeps
public. The step's comment says why and cites the review's minor 3 as knowingly
accepted.

`tests/config_flow/test_dhcp.py::test_the_dhcp_probe_dials_the_host_once` drives
the real flow at a loopback listener that reads the request and hangs up — a
transport-level failure, the class the library's budget retries — and counts the
connections it accepts: two for one attempt with this aiohttp (a refused or
dropped connection is redialled once by aiohttp), six under `probe()`'s three
tries. Failing run with the step moved onto `probe()`:

```
$ uv run --frozen pytest tests/config_flow/test_dhcp.py::test_the_dhcp_probe_dials_the_host_once -q --no-cov -p no:cacheprovider
FAILED tests/config_flow/test_dhcp.py::test_the_dhcp_probe_dials_the_host_once - assert 6 == 2
 +  where 6 = len([None, None, None, None, None, None])
1 failed, 5 warnings in 3.23s
```

This section first pinned the library's own `bootstrap GET try n of m` line. The
run above is the connection count instead: the number of dials is the behaviour,
the wording is the library's to reword (I.6b, Minor 6, §12).

**The counterpart of this item, stated plainly.** The user, reauth, reconfigure,
discovery-confirm and replacement flows now spend the §3.3 budget — three
tries, 1 s + 2 s back-off — on a host that stops answering, where they used to
fail on the first try. The note calls that the transport's documented budget
for a bootstrap GET and the review's minor 3 raised the latency for discovery
only, which is the case the brief carved out. It is a real change and it is in
`CHANGELOG.md`. The gate found its consequence before I looked for it: three
takeover tests model a dead address by refusing connections, and their
`count=10` ran out because one validate now costs up to six refused requests —

```
FAILED tests/takeover/test_steps.py::test_a_corrected_address_requires_a_typed_password_and_sends_the_stored_one_nowhere[legacy_v5-False]
 - AssertionError: assert None == {'base': 'cannot_connect'}
```

fixed by naming the count (`DEAD_ADDRESS = 1000`) with the reason next to it. If
the owner prefers one attempt everywhere, it is one line per site and no test
moves.

## 6. Item 5 — the pin

* `integration/loxone_miniserver/manifest.json`: `"aioloxone==0.2.0"`, and the
  generated `custom_components/loxone_miniserver/manifest.json` with it.
  `tests/test_bootstrap.py` asserts the new string and points at the patch.
* `pyproject.toml` is an owner-only path, so its one-line bump is proposed, not
  applied: `docs/provenance/proposed-patches/I.6-aioloxone-0.2.0-pin.patch`,
  sha256 `f0313d8b4db2977af334e088d435c32e30dcb20ad0e2c18a7f9b12d3e88e2a05`,
  base `wp/I.6-adopt-0.2.0@c68f32a`, with a row in that directory's README.
  Verified in a scratch clone of `c68f32a`: `git apply --check` passes,
  `git apply` changes exactly one line. The file carries no trailing
  whitespace, because the pre-commit hook trims it and a unified diff's empty
  context line is still a context line to `git apply` (checked again after the
  trim; the sha above is the trimmed file's).
* **`uv.lock` was not touched**, by hand or by a lock run, and no gate needed
  one. `[tool.uv.sources]` resolves `aioloxone` from `../aioloxone` as an
  editable install, so the suite runs the candidate's code; measured:

  ```
  $ uv run --frozen python -c "import aioloxone, importlib.metadata as m; print(m.version('aioloxone'), aioloxone.__file__)"
  0.1.0 ../aioloxone/src/aioloxone/__init__.py
  ```

  The lock names 0.1.0 because the library's own `pyproject.toml` still does;
  0.2.0 is not on PyPI, so that is the only state that can exist today.
* Deliberately left to the release, and named here: the `uv.lock` refresh
  (owner: `uv lock --upgrade-package aioloxone` once the library's own
  `pyproject.toml` says 0.2.0 and the sibling checkout is at that tag),
  `.github/workflows/ci.yaml`'s `AIOLOXONE_REF: v0.1.0`, which can only move to
  `v0.2.0` once the tag exists, and `docs/development.md`'s sentence
  "aioloxone 0.1.0 is on PyPI". All three are owner-only or describe a state
  that does not exist yet.

## 7. What moved because of the swap

* `tests/takeover/test_shims_events.py` asserted B.28's own refusal wording
  (`"well-formed command path"`) in the shim's log line. The refusal is the
  library's now, so the assertion reads the library's reason
  (`"not a well-formed action segment"`); the rule it pins — the refusal lands
  as the §2 warning and never as an unretrieved task exception — is unchanged.
* `tests/config_flow/test_user.py`'s TLS test now wraps `probe` instead of
  `HttpApi` (see §3), and asserts the https URL plus `ssl=None`.
* `tests/test_bootstrap.py` and `CHANGELOG.md` carry the pin (§6).

## 8. Gates

All run in this session, each with `--frozen`, from the worktree root. The
suite ran twice on the same code — once after the last code commit (2429
passed, 7 skipped, 472.86 s) and once at the branch tip, whose only later
commits are this report (461.70 s); the block below is the tip's.

```
$ uv run --frozen pytest -q -p no:cacheprovider
TOTAL                                                              8840     57   2326     86    99%
49 files skipped due to complete coverage.
Coverage JSON written to file coverage.json
----------------------------------------------- snapshot report summary ------------------------------------------------
472 snapshots passed.
2429 passed, 7 skipped, 7 warnings in 461.70s (0:07:41)

$ uv run --frozen python scripts/check_coverage.py
100 % file _core/config_flow.py: enforced
100 % file _core/options_flow.py: enforced
100 % file compat/takeover/flow.py: enforced
100 % file diagnostics.py: enforced
Coverage gate passed for 71 modules.

$ uv run --frozen mypy
Success: no issues found in 223 source files

$ uv run --frozen ruff check
All checks passed!

$ uv run --frozen ruff format --check
293 files already formatted

$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay

$ uv run --frozen python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
```

hassfest is the orchestrator's to run. The pre-commit hook (which includes
`mypy --strict`, gitleaks, the protected-files check, `scripts/guard` parity and
the non-slow suite) ran on every commit and passed.

## 9. Proposed owner patches

| patch | base | sha256 |
|---|---|---|
| `docs/provenance/proposed-patches/I.6-aioloxone-0.2.0-pin.patch` | `wp/I.6-adopt-0.2.0@c68f32a` | `f0313d8b4db2977af334e088d435c32e30dcb20ad0e2c18a7f9b12d3e88e2a05` |
| `docs/provenance/proposed-patches/I.6-ci-aioloxone-ref-0.2.0.patch` | `wp/I.6-adopt-0.2.0` | `4106f3a9af3837d5e7a89ee6dea4488b5c7bceaf0f6b0578ae666b3f671031eb` |

Nothing else in this package touched an owner-only path.

## 10. Questions

None: the brief answered the two the note left open (the `probe` name and the
DHCP attempt count), and the third (the `ApiKeyInfo` cast) is the note's own
explicit allowance.

## 11. What I did not do

* No `uv lock`, no `uv sync`, no `prek install`, no dependency added;
  `uv.lock` and `pyproject.toml` are untouched in the tree.
* Tests keep their `aioloxone.transport` / `aioloxone.structure` imports where
  they name a type for typing (thirteen files). Item 1 is about the integration's
  imports, the root has one path for the *public* surface, and swapping them
  would be churn with no behaviour behind it. Mechanical if wanted.
* No hardware check: nothing here turns on Miniserver semantics, so no
  `LIVE-CHECKS.md` entry.
* `scripts/check-aioloxone-ref.sh` was not run: the brief's gate list does not
  name it, it compares against `$HOME/github/aioloxone`'s ref, and this branch
  deliberately runs the unpublished candidate through the path source.
* `quality_scale.yaml` and `tests/test_quality_scale.py` are unchanged: no rule
  status moves. The requirement stays an exact pin, and
  `check_dependency_pins` reads the `==` shape, not the version.
* No snapshot changed: `--snapshot-update` was never run, and the suite reports
  472 snapshots passed.

## 12. I.6b — the fix round (review I.6)

* Review read: `P.0/reports/I.6-review-ds.md`, marked FIX FIRST. It named no
  Blocker ("None in the shipped code"), two Majors and four Minors. All six are
  fixed; none argued against. It gave no separate NIT list; Minor 5 was flagged
  NIT-level (fixed) and Minor 6 carried its own SUGGESTION (taken).
* Same branch, same base `3c45804`. No rebase, amend, reset or push; no trailer
  of any kind; every `uv` command carried `--frozen`; `uv.lock` and
  `pyproject.toml` stay untouched.

| Item | Severity | What the review found | Commit |
|---|---|---|---|
| 1 | Major 1 | §3's DHCP failing run cannot happen | this commit (§3, §12) |
| 2 | Major 2 | the `LoxoneArgumentError` row of `_translate_service_error` had no test | `5eb2afb` |
| 3 | Minor 3 | `_async_validate` still promised "one try" | `339dbb0` |
| 4 | Minor 4 | two root-exported names still came from `aioloxone.transport` in the overlay | `0e0b425` |
| 5 | Minor 5 | "the same table as `commands.translate_error`" had diverged by a row | `5eb2afb` |
| 6 | Minor 6 | the discovery pin read the library's log wording | `94a678c` |

### Item 1 — Major 1, the DHCP evidence block

I reproduced the review's measurement before changing a word: with the DHCP
step's local renamed to `probe` (`probe, _ = await HttpApi(...)`,
`probe.serial` — both references, since renaming one leaves a `NameError` that
is a different defect) the module passes:

```
$ uv run --frozen pytest tests/config_flow/test_dhcp.py -q --no-cov -p no:cacheprovider
13 passed, 5 warnings in 1.06s
```

So no test of this branch fails on that rename, exactly as the review says: the
step keeps `HttpApi(..., tries=1)` and calls no `probe()`, and the
`UnboundLocalError` the first version of §3 quoted reproduced only when the step
was *also* moved onto `probe()`, which item 4 forbids. §3 now says the rename is
defensive, keeps the two honest failing runs (the `probe()` sites, which item 1
did not touch and which the review reproduced verbatim), and states what the
DHCP test does prove — the card's serial comes from the probe answer, never from
the advertisement's MAC. That is the mutation it bites on (`title_placeholders`
reading `discovery_info.macaddress`; `OTHER_SERIAL` against the advertised
`504f94000001`):

```
E       AssertionError: assert {'host': '127...504f94000001'} == {'host': '127...504F94000002'}
E         Differing items:
E         {'serial': '504f94000001'} != {'serial': '504F94000002'}
tests/config_flow/test_dhcp.py:103: AssertionError
1 failed
```

The test's own docstring said the same untrue thing; it carries the same
correction, in `94a678c`.

### Item 2 — Major 2, the argument row

One row in `test_every_library_failure_reaches_the_caller_translated`:

```python
pytest.param(
    LoxoneArgumentError("refused", reason="no_such_command"),
    "command_value_invalid",
    ServiceValidationError,
    id="argument",
),
```

The review's snippet, `LoxoneArgumentError("x")`, would not have run: `reason` is
keyword-only and required (contract §Errors, CG-G10-8 — the word a caller
branches on), which is how `tests/registry/test_commands.py:203` spells it too.
`services.py:144` is covered now (§4 keeps its own narrow `try`, and this row is
the mapping a refusal reaching translation carries).

Non-vacuous, branch removed from the built module:

```
$ uv run --frozen pytest tests/services/test_send_command.py::test_every_library_failure_reaches_the_caller_translated -q --no-cov -p no:cacheprovider
FAILED tests/services/test_send_command.py::test_every_library_failure_reaches_the_caller_translated[argument] - homeassistant.exceptions.HomeAssistantError: The Miniserver refused the command. Check the control in Loxone Config, then try again
1 failed, 6 passed, 5 warnings in 1.57s
```

The mapped key it reads without the branch is `command_failed` — that class has
no branch of its own here, which is why the row is the proof.

### Item 3 — Minor 3, the docstring

"one try, no credentials" → "no credentials, and the §3.3 three-try budget the
transport gives every bootstrap GET". The step that does spend one attempt is
the DHCP one, and its own comment says so.

### Item 4 — Minor 4, the two overlay imports

`custom/overlay/compat/takeover/flow.py` and `shims.py` now take
`AuthFailureLedger` and `MiniserverClient` from the `aioloxone` root, and the
generated tree was rebuilt (`scripts/build_custom.py`, then `--check`: current).
Both names are in the 0.2.0 root's `__all__`. After this the only runtime
submodule import of the client side is `DialTarget`/`HttpApi` in
`config_flow.py` (neither is a root export), the line item 4 defends.
`Structure`, a root export, still comes from `aioloxone.structure` at 11
`TYPE_CHECKING` sites, on the line that also takes `Control` (which the root
does not export); it is the same class (`aioloxone.Structure is
aioloxone.structure.Structure`), so there is still one `Structure` type.

### Item 5 — Minor 5, the "same table" claim

Both places that made the claim now name the divergence: the rows are
`commands.translate_error`'s, and three keys are spelled differently because no
entity stands behind a raw command — the lock holder (`control_locked`), the
secured code (this domain's `secured_command_invalid_code`, review F9), and the
argument refusal (`command_value_invalid` here, `command_argument_invalid`
there). The docstrings say why: a raw command has no typed builder choosing the
argument, so a refusal is the caller's *value*.

### Item 6 — Minor 6, the discovery pin

`test_the_dhcp_probe_dials_the_host_once` counted the library's
`bootstrap GET try n of m` lines; it now counts the connections the loopback
listener accepts — the behaviour rather than the wording — two for one attempt
with this aiohttp (it redials the connection it sees dropped) and six under
`probe()`'s three tries, the numbers the review measured. Non-vacuous, step
moved onto `probe()`:

```
$ uv run --frozen pytest tests/config_flow/test_dhcp.py::test_the_dhcp_probe_dials_the_host_once -q --no-cov -p no:cacheprovider
FAILED tests/config_flow/test_dhcp.py::test_the_dhcp_probe_dials_the_host_once - assert 6 == 2
 +  where 6 = len([None, None, None, None, None, None])
1 failed, 5 warnings in 3.23s
```

### Gates

All run in this session, each with `--frozen`, from the worktree root, on the
head carrying the four code and test commits; this section's commit adds nothing
but this section.

```
$ uv run --frozen pytest -q -p no:cacheprovider
TOTAL                                                              8840     56   2326     85    99%
472 snapshots passed.
2430 passed, 7 skipped, 7 warnings in 499.72s (0:08:19)

$ uv run --frozen python scripts/check_coverage.py
100 % file config_flow.py: enforced
100 % file options_flow.py: enforced
100 % file subentry_flow.py: enforced
100 % file _core/config_flow.py: enforced
100 % file _core/options_flow.py: enforced
100 % file compat/takeover/flow.py: enforced
100 % file diagnostics.py: enforced
Coverage gate passed for 71 modules.

$ uv run --frozen mypy
Success: no issues found in 223 source files

$ uv run --frozen ruff check
All checks passed!

$ uv run --frozen ruff format --check
293 files already formatted

$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay

$ uv run --frozen python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
```

One test more than §8 (2430 against 2429: the argument row) and one line better
covered (56 missed against 57: `services.py:144`).

### What I did not run

`prek run --all-files`, hassfest, `scripts/check-aioloxone-ref.sh` and the CI
matrix are the orchestrator's, as in §8 and §11. The per-commit hook (mypy
--strict, gitleaks, protected files, guard parity, the non-slow subset of the
suite) ran on all four commits and passed; that is what the hook printed.

* No snapshot moved and no `strings.json` text changed: what this round touched
  in English is a docstring, two test docstrings and this report.
* No new hardware assumption, so no `LIVE-CHECKS.md` entry.

## 13. I.6c — the text round (final review I.6)

The final review closed I.6 as MERGE with no blocker, four text defects with
exact edits for each, one item it carried as a suggestion, and one condition
outside the branch. This round applies the edits verbatim, takes the suggestion
and cuts the owner patch for the condition. Nothing in it can change behaviour:
the code diff is two docstrings and one comment, plus the two generated copies
`scripts/build_custom.py` wrote from them.

* `841217b` text: the six minors and the pin.
* `0dac96f` patch: the CI library ref, as an owner patch.
* this section's commit: the report only.

| final review | where | what changed |
|---|---|---|
| Minor 1 | `WP-I.6.md` §12 item 4 and §2's "submodule imports that stay" list | the false completeness sentence replaced, the `Structure` bullet added |
| Minor 2 | `integration/loxone_miniserver/services.py` (`_translate_service_error`) | "three rows", not "three keys"; `control_read_only` named as the same key in both tables |
| Minor 3 | `custom/overlay/compat/takeover/shims.py` | the comment names `validate_command_path` and `LoxoneArgumentError`; the stale sentence in `tests/takeover/test_shims_events.py` too (the review's optional half) |
| Minor 4 | `integration/loxone_miniserver/runtime.py:24`, `:65` | `~aioloxone.AuthFailureLedger`, `aioloxone.MiniserverClient` |
| Minor 5 | `WP-I.6.md` §6 | `/…/I.6/aioloxone/…` → `../aioloxone/…` |
| Minor 6 | `WP-I.6.md` §6 | the lock trigger is the library's `pyproject.toml` version, not a PyPI publication |

The three I.6b-review-ds leftovers land in the final review's own spelling: its
items A and B are Minors 1 and 2 above, so the same sentence is not worded
twice, and its item C is the DHCP pin below. The final review carried item C as
"Suggestion (carried, not required)"; I read that as agreement with the change
and not only with the diagnosis, because it measures the same 2 and says the
looser pin "still fails at 6 under `probe()` and no longer depends on aiohttp's
retry count". A reader who takes "not required" strictly may revert one line,
and nothing else moves with it.

### The DHCP attempt pin (I.6b item C)

`assert len(connections) == 2` → `assert len(connections) in {1, 2}`. The 2 is
one attempt plus aiohttp's redial of the connection the hang-up listener drops,
which the test's docstring already discloses; the tolerance drops the dependency
on aiohttp's retry count and keeps the pin. It still bites, measured in a
scratch copy of this tree under `/tmp` (`.venv` and `../aioloxone` symlinked,
the library read only) with the discovery step's `tries=1` changed to `tries=3`
— the same six dials as moving that step onto `probe()`:

```
$ uv run --frozen python scripts/build_custom.py
wrote _core/config_flow.py
$ uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/config_flow/test_dhcp.py
FAILED tests/config_flow/test_dhcp.py::test_the_dhcp_probe_dials_the_host_once - assert 6 in {1, 2}
 +  where 6 = len([None, None, None, None, None, None])
1 failed, 12 passed, 5 warnings in 4.22s
```

The docstring sentence "one attempt costs two connections with this aiohttp,
which redials the connection it sees dropped" stays: that is still what this
aiohttp does, and the assertion now also tolerates an aiohttp that stops
redialling, which is the whole point of the tolerance.

### Major 1 — the CI library ref, as an owner patch

New file `docs/provenance/proposed-patches/I.6-ci-aioloxone-ref-0.2.0.patch`,
base `wp/I.6-adopt-0.2.0` (`ci.yaml` there is `main@3c45804`'s), sha256
`4106f3a9af3837d5e7a89ee6dea4488b5c7bceaf0f6b0578ae666b3f671031eb`. It changes
`AIOLOXONE_REF: v0.1.0` → `v0.2.0` and the comment above it, `(aioloxone==0.1.0)`
→ `(aioloxone==0.2.0)`. Nothing else. `.github/` is untouched in this branch:
the patch is the proposal and the owner applies it.

```
$ git apply --check -v docs/provenance/proposed-patches/I.6-ci-aioloxone-ref-0.2.0.patch
Checking patch .github/workflows/ci.yaml...
exit 0
```

Applied in a clone of this branch: `1 file changed, 2 insertions(+), 2 deletions(-)`,
those two lines and no more. The file carries no trailing whitespace, so the
`trailing-whitespace` hook has nothing to trim, and it ends on a non-blank
context line, so a trim could not cut the tail. The hunk's empty context line is
written empty, which `git apply` reads as a context line — the same way
`I.6-aioloxone-0.2.0-pin.patch` is cut — and the committed copy was re-checked
after the hook had run on it: same sha256 (`git show HEAD:… | shasum -a 256`),
`git apply --check` exit 0. The patches README gains its row and a paragraph on
the landing order.

**Main must not be pushed with I.6 until aioloxone v0.2.0 is tagged and this
patch plus `I.6-aioloxone-0.2.0-pin.patch` are applied.** At `v0.1.0` every job
that runs Python dies while `tests/conftest.py` loads
(`ImportError: cannot import name 'MiniserverClient' from 'aioloxone'`), so a
push of main before those two patches turns main's CI red.

### Gates

All run in this session, each with `--frozen`, from the worktree root, on
`841217b` (the patch commit moves no Python):

```
$ uv run --frozen ruff check
All checks passed!

$ uv run --frozen ruff format --check
293 files already formatted

$ uv run --frozen mypy
Success: no issues found in 223 source files

$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay

$ uv run --frozen pytest -q -p no:cacheprovider tests/config_flow/test_dhcp.py tests/takeover/test_shims_events.py tests/test_custom_build.py
54 passed, 5 warnings in 12.25s
```

`tests/test_custom_build.py` is in that list because the generated tree moved
with the two docstrings and the comment.

The pre-commit hook ran on both commits and passed: `ruff check`, `ruff format`,
`mypy --strict`, gitleaks, the protected-files check, guard parity and
`pytest (fast subset, no network)` (`-x -q -m "not slow"`) on the text commit;
the `commit-msg` stage passed `commit message trailers` on both, so neither
message carries a trailer.

### What I did not run

* The full suite and `scripts/check_coverage.py`: the final review and the I.6b
  round ran both at `b94d88d` (2430 passed / 7 skipped, 472 snapshots,
  `Coverage gate passed for 71 modules`), and this round changes no executable
  line — two docstrings, one comment, one assertion's tolerance, report prose
  and a new patch file.
* `prek run --all-files` as a standalone command: the same hooks ran through the
  commit hook above, which is what a commit here enforces.
* hassfest, the CI matrix and `scripts/check-aioloxone-ref.sh`: the
  orchestrator's, as in §8, §11 and §12.
* No `uv lock`, no `uv sync`, no dependency change: `.github/`, `pyproject.toml`
  and `uv.lock` are untouched, and the patch is unapplied as committed.
* No new hardware assumption, so no `LIVE-CHECKS.md` entry.
