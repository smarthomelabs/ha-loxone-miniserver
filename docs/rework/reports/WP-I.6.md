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

`git log --oneline main..HEAD` shows exactly these seven commits, one topic
each, and `git status` is clean. The last three are the report and its two
corrections; nothing in them touches code, a test or a manifest.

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

Failing run, with the shadowing local reintroduced at all three sites
(`probe = await probe(...)`, the note's literal line):

```
FAILED tests/config_flow/test_dhcp.py::test_the_probe_answer_names_the_serial_the_discovery_claims
  - UnboundLocalError: cannot access local variable 'probe' where it is not associated with a value
    custom_components/loxone_miniserver/_core/config_flow.py:242
FAILED tests/config_flow/test_user.py::test_the_probe_answer_identifies_the_box_before_the_login
  - AssertionError: assert {'base': 'unknown'} == {'base': 'invalid_auth'}
FAILED tests/repairs/test_replaced.py::test_the_fix_flow_reads_the_new_serial_from_the_probe_answer
  - AssertionError: assert 'form' == 'create_entry'
3 failed, 5 warnings in 0.63s
```

The DHCP step raises the `UnboundLocalError` itself. The other two map it
through their broad `except Exception` (the m6 rule) and answer `unknown` or the
form again — the same defect, which is why the review called it a trap rather
than a crash. Restored, the three pass, and the three files pass in full
(13, 20 and 16 tests).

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
transport-level failure, the class the library's budget retries — and asserts
one `bootstrap GET try 1 of 1 failed` line. Failing run with the step moved onto
`probe()`:

```
FAILED tests/config_flow/test_dhcp.py::test_the_dhcp_probe_dials_the_host_once - assert 3 == 1
 +  where 3 = len(['bootstrap GET try 1 of 3 failed: ServerDisconnectedError',
                   'bootstrap GET try 2 of 3 failed: ServerDisconnectedError',
                   'bootstrap GET try 3 of 3 failed: ServerDisconnectedError'])
1 failed, 5 warnings in 3.19s
```

The log line is the library's own statement of the budget, so the test pins the
number of tries rather than aiohttp's own redial of a dead connection (a refused
connection is redialled once by aiohttp, which is why counting sockets was not
the assertion).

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
  0.1.0 /…/I.6/aioloxone/src/aioloxone/__init__.py
  ```

  The lock names 0.1.0 because the library's own `pyproject.toml` still does;
  0.2.0 is not on PyPI, so that is the only state that can exist today.
* Deliberately left to the release, and named here: the `uv.lock` refresh
  (owner: `uv lock --upgrade-package aioloxone` once 0.2.0 is published),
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
