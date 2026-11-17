# WP-B.19: text platform — report

Branch `wp/B.19-text` (base `main@4fc1577`), integration worktree
`~/github/wt/B.19/ha-loxone-miniserver`, library pinned to `main@6c0b771`
(`scripts/check-aioloxone-ref.sh` before every matrix run). Not merged; left
for review. Nothing pushed.

## 1. What changed and the commits

```
5af7b5b test(text): a locked TextInput refuses the write
a9710cd docs(live-checks): F#31 belongs to WP-B.19, and LC-B.19-1 asks the length-detail question
19943de docs(text): the changelog and the platform table
f9c2e6c test(text): the five text inputs against the fake Miniserver
2abf6d5 feat(text): one writable text entity per TextInput block
```

| commit | files |
|---|---|
| `2abf6d5` feat(text) | `custom_components/loxone_miniserver/text.py` (the 33-line WP-B.5 stub becomes a 207-line platform: `max_length_detail`, `_positive_whole_number`, `LoxoneTextDescription`, one `LoxoneTextEntity`, one `SCHEMAS` row), `tests/registry/dummy.py` (blanks `text.SCHEMAS` for the dummy suites), `tests/registry/test_registry.py` (the delivered-platform list gains `text`), `tests/parity/pending/text.txt` (deleted — the id was its only line) |
| `f9c2e6c` test(text) | `tests/platforms/test_text.py` (15 tests, 31 cases), `tests/platforms/snapshots/test_text.ambr` (new, 12 snapshot entries, reviewed line by line), `tests/fixtures/controls/B.19.json` (new) |
| `19943de` docs(text) | `CHANGELOG.md` (one Added entry), `docs/integration.md` (the `text` table row) |
| `a9710cd` docs(live-checks) | `LIVE-CHECKS.md` (`F#31` ownership and a `Where (WP-B.19)` line; new `LC-B.19-1`) |
| `5af7b5b` test(text) | `tests/platforms/test_text.py` + `tests/fixtures/controls/B.19.json` (lockable address on "Config Text", the lock-refusal test) |

Behaviour implemented (spec citations in the code):

* **The value is the block's own `text` state** (`text.md` §2, [D SF17
  p. 132]). `state_keys=("text",)` makes the base entity subscribe to that
  state's own uuid; the control address is only the write target. A push on
  the address moves nothing — pinned with a same-socket sentinel so the test
  cannot pass by accident of ordering.
* **Fallback for a block without a `text` state** (§2). `LoxoneTextEntity._streams`
  maps the stream to `uuidAction` and logs one WARNING naming the block; the
  `state_uuid` attribute stays absent because the entity reads the address.
* **Raw out, library escapes** (§3). `async_set_value` passes the typed text
  verbatim to `TextInput.command_set_text` (the family's `text_input_command`,
  whose escape set is library `LC-A.9-5`) and the B.5 decorator sends it.
  Every write assertion compares against `text_input_command(value)`'s own
  output, never a locally escaped copy.
* **The limit is the block's detail** (§2, [O]). `max_length_detail` reads
  `max_length` first and `maxLength` second, accepts only a positive whole
  number (booleans and strings are never numbers — `foundation.md` §7; a
  fraction is *no information*, not a truncation), and caps at the text
  domain's `MAX_LENGTH_STATE_STATE` (255). Anything else, including a missing
  detail, is the 255. A pushed value longer than the entity's own `max` is
  cut before it is stored (§2: a visible truncation beats a stale entity); it
  logs nothing at WARNING or above. A *write* longer than the limit is
  refused by Home Assistant's own text-service validation (`value_too_long`)
  before anything is sent — the platform adds no second clamp and the test
  pins that error and the silence on the wire.
* **No optimistic value** (§3, `foundation.md` §3): after `set_value` the
  entity is still `unknown`; only the next `text` report moves it.
* **Exactly one entity** (§1): one main text per `TextInput` (`primary=True`,
  `name=None`, no `strings/en/text.json` needed, no icon);
  `test_a_text_input_builds_exactly_one_entity_and_no_sensor` sets up text and
  sensor together and fails if any domain other than `text` ever keys an
  entity on any TextInput uuid (control or state).
* **Parity**: the frozen record (domain `text`, unique id `…b201`, entity_id
  `text.hallway_display_text`, `has_entity_name`, no original name, enabled)
  is produced field for field — `tests/parity/pending/text.txt` deleted,
  `gen_entity_names.py --check` green, the snapshot shows the same entity_id.

## 2. Verification (final tree, after the last commit; each last line pasted)

| command | result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | `OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/B.19/aioloxone at 6c0b7712dc6eec09fcc1ad4f737c9811810260a5 == /Users/alexandergeeraerts/github/aioloxone@main` |
| `uv sync --frozen` | exit 0 (quiet) |
| `uv run --frozen pytest -q` (HA 2026.11.0 from the lock; the floor row below re-runs the same version) | `1029 passed, 11 skipped, 7 warnings in 158.76s (0:02:38)` — incl. `432 snapshots passed.` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `111 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 112 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 46 modules.` (text.py: `60 stmts, 0 missed, 16 branches, 0 partial — 100 %`, from `uv run --frozen pytest tests/platforms/test_text.py -q --cov=custom_components/loxone_miniserver.text --cov-report=term-missing` → `31 passed, 5 warnings in 4.17s`) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| floor row: `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` (HA 2026.11.0) | `1029 passed, 11 skipped, 8 warnings in 162.66s (0:02:42)` — incl. `432 snapshots passed.` |
| 2026.9 row | skipped: below floor (the `hacs.json` floor is 2026.11.0) |
| `docker run … hassfest` | skipped: Docker is not running; CI runs hassfest and the HACS action |
| `uv run --frozen prek run --all-files` | all 18 hooks `Passed`, last line `pytest (fast subset, no network).............................................................Passed` |

The `WP-B.18` merge nits were avoided up front: no doc or comment claims
behaviour the code does not have (every sentence was re-read against the
code), no existing test was loosened, every push-then-assert test waits for
delivery through a sentinel on the same socket.

## 3. Non-vacuity evidence

`prove_nonvacuous.sh` (printed lines verbatim); defect patches
reintroduce the card's named defects, all in production code:

1. *subscribe `uuidAction` for a control that has a `text` state*
   (`streams[_TEXT_STATE] = self.control.uuid_action` unconditionally):
   `Non-vacuous: tests/platforms/test_text.py::test_a_value_pushed_at_the_control_address_leaves_the_text_alone fails with defect1-address.patch applied (1 failed, 5 warnings in 5.42s), passes without it (1 passed, 5 warnings in 0.39s).`
2. *escape entity-side with `quote(value, safe="")`*:
   `Non-vacuous: tests/platforms/test_text.py::test_setting_a_text_sends_what_the_library_builder_builds fails with defect2-escape.patch applied (1 failed, 5 warnings in 0.30s), passes without it (3 passed, 5 warnings in 0.55s).` (the failing case is `punctuation-that-survives-raw`; the third parameter `non-ascii-text` fails for the same reason — `-x` stops at the first; `characters-the-library-escapes` passes because `quote` and the library agree on `a/b%c`.)
3. *cut at the constant 255 instead of the entity's `max_length`*:
   `Non-vacuous: tests/platforms/test_text.py::test_a_longer_push_is_shown_cut_to_the_entity_limit fails with defect3-cap.patch applied (1 failed, 5 warnings in 5.38s), passes without it (1 passed, 5 warnings in 0.28s).`
4. *build a TextInput sensor duplicate* (a `TextInput` row added to
   `sensor._OWN`):
   `Non-vacuous: tests/platforms/test_text.py::test_a_text_input_builds_exactly_one_entity_and_no_sensor fails with defect4-sensor.patch applied (1 failed, 5 warnings in 0.28s), passes without it (1 passed, 5 warnings in 0.25s).`
5. *entity that never subscribes `jLocked`* (the `STATE_LOCKED` added in
   `entity._streams` removed):
   `Non-vacuous: tests/platforms/test_text.py::test_a_locked_text_input_refuses_the_write_and_sends_nothing fails with defect5-locksub.patch applied (1 failed, 5 warnings in 5.31s), passes without it (1 passed, 5 warnings in 0.24s).`
   Note: dropping only the integration's pre-send write gate in
   `commands.py` does **not** fail this test — the library refuses the
   command for a locked control too, so the refusal is double-guarded;
   the lock *subscription* is the side that can actually break.
6. *truthiness on the decoded text* (`if not decoded:`):
   `test_an_empty_text_is_a_value_not_the_absence_of_one` → `1 failed, 5 warnings in 5.36s` (`TimeoutError` — the empty text is dropped and the entity stays `unknown`).
7. *the limit ignores the details* (`max_length_detail` always 255):
   `test_the_limit_follows_the_details` and the write refusal → `3 failed, 3 passed, 5 warnings in 1.06s` (`E assert 255 == 20`, `E assert 255 == 30`, `E Failed: DID NOT RAISE <class 'homeassistant.exceptions.ServiceValidationError'>`).

After every defect the revert is hash-checked (the script) or verified
(`git status --short` empty, `31 passed`).

## 4. Evidence and live checks

| statement | tag | witness |
|---|---|---|
| value on the block's own `text` state; write is `{text}` as one segment | [D] | `text.md` §2 [D SF17 p. 132/133]; the address-vs-state behaviour itself is `F#31`'s confirm half — open |
| escape set `% / ? #` with `%` first, everything else raw | [I] | carried from `F#31` (LIVE-CHECKS.md:651, *"text: TextInput value state and command encoding (WP-7.3, PS-03; encoding relaxed in WP-7.8)"*) and library `LC-A.9-5` (library LIVE-CHECKS.md:1301, *"TextInput payload: minimal percent-encoding — volunteer wanted"*). The entity escapes nothing, so no new entry is needed here; the flip stays a one-helper library change |
| a write is confirmed by the next `text` value | [O] | `text.md` §3; pinned by `test_setting_a_text_sends_what_the_library_builder_builds` (state still `unknown` after the call) |
| `max_length` / `maxLength` detail, positive integer, cap 255 | [O] detail exists, spelling unswept | `text.md` §2; new `LC-B.19-1` (*"text: which length detail real `TextInput` blocks carry — volunteer wanted"*, LIVE-CHECKS.md:2486) carries the sweep; the integral-float acceptance (JSON `20.0`) is [I] and is part of that row |

* `F#31`: ownership moved from `WP-B.29` (the note predates a text platform in
  the plan) to `WP-B.19`, with a `Where (WP-B.19)` line naming the helper.
  Result stays **open** — the owner's house has no `TextInput`, a volunteer
  is needed.
* `LC-B.19-1` added; result open, volunteer needed.
* **Citation mismatch reported, not repeated**: the WP-B.19 card cites
  `LC-R.5a-11 (spelling sweep)` for the length-detail question, and
  `text.md` §5 carries the same citation. `LC-R.5a-11` in this repository
  (LIVE-CHECKS.md:1172) is *"naming, model labels and enabled-by-default: the
  bundle"* and does not carry a spelling sweep. The sweep now has its own row,
  `LC-B.19-1`, which says this on its face; `text.md` §5 should be re-pointed
  by its owner.
* Every live-check row touched here (`F#31`, `LC-B.19-1`) states explicitly
  that the owner's house has no `TextInput` and needs a volunteer.

## 5. Decisions, placeholders, deviations

* **`max_length_detail` reads the raw `details`, not the library's
  `typed_details`.** `aioloxone`'s `TextInputDetails.max_length` parses only
  the `maxLength` spelling and shares the value-reading rule that accepts a
  numeric string (`"20"` → 20) and negative whole numbers. `text.md` §2 names
  `max_length` as the spelling with `maxLength` as alias and says only a
  **positive integer** counts. Reading both spellings from the read-only
  details map is not a decoder (states and commands still go through the
  library exclusively); the library-side alignment is a candidate improvement
  reported in §6, not patched here (AGENTS.md rule 3).
* First **valid** spelling wins (`max_length` before `maxLength`); an invalid
  primary does not block the alias.
* Integral floats (`20.0`) are whole numbers ([I] — asked by `LC-B.19-1`);
  booleans and strings are not numbers (`foundation.md` §7).
* Truncation applies to **pushed** values only, at the entity's own `max`;
  HA-side over-long writes are refused by Home Assistant's own service
  validation (`value_too_long`), pinned, no second clamp added.
* The address-fallback reports one WARNING per entity add (per setup/reload),
  never per value.
* No `strings/en/text.json` (main entity is `name=None`), no icon, no
  options: `mode=TextMode.TEXT` is fixed per `text.md` §4.
* `F#31`'s "Owned by" rewrite is the one existing-row edit; everything else in
  shared files is append-only.

## 6. Out-of-scope findings (no code touched)

* **Library**: `aioloxone.controls.inputs.TextInputDetails.max_length` uses
  the shared number read (accepts `"20"`) and only the `maxLength` spelling;
  a future library helper could own both spellings with text.md's positive
  integer rule, letting `text.max_length_detail` shrink to a call. Library
  `LC-A.9-5` still gates the escape set itself.
* `docs/integration.md`'s number row carries a pre-existing typo from
  WP-B.18 ("can be differ from the block's own").
* `docs/spec/entities/text.md` §5 cites `LC-R.5a-11` for the spelling sweep
  (see §4); the spec owner should re-point it at `LC-B.19-1`.

## 7. Notes for packages that build on this one

* **Sensor owner (B.11) and its review**: the `text.md` §1 hand-off is in
  force — `sensor.py` has no `TextInput` row, and
  `test_a_text_input_builds_exactly_one_entity_and_no_sensor` (text + sensor
  in one setup) turns any future shadow sensor into a test failure.
* **Takeover / C-packages**: the frozen record is *delivered* — the parity
  scaffold checks `text`/`00000000-0000-0000-000000000000b201` field by field
  (entity_id `text.hallway_display_text`); `pending/text.txt` is gone and
  lists only shrink.
* **B.27 (value picker) and B.20**: the two open questions any text-adjacent
  UI must keep waiting on are `F#31` (does the block store exactly what was
  typed, volunteer needed) and library `LC-A.9-5` (the escape set) — the
  entity side stays raw either way.
* Anyone adding a `TextInput` sub-entity: the unique id `…b201` is frozen
  (`storage-layout.md` §3 via the oracle), so sub-entities must use a frozen
  suffix shape, not this one.

## Integrator fixes at merge (review MERGE-WITH-NITS)

| review finding | change |
|---|---|
| 1 | `test_a_text_input_builds_exactly_one_entity_and_no_sensor` sets up every platform and collects every entity on a TextInput's device or keyed on any of its uuids, suffixed or not. Witness: a sensor row for `TextInput` with unique id `<uuid>/answer` now fails it (`At index 0 diff: ('sensor', '00000000-0000-0000-000000000000b201/answer') != ('text', '00000000-0000-0000-000000000000b201')`); before, all 31 cases passed. §1/§7's claim holds only from this commit on. |
| 2 | `test_a_control_without_a_text_state_reads_the_control_address_and_logs_once` counts WARNING records after two values have landed. Witness: a warning logged on every value fails it (`assert 3 == 1`). |
| 3 | §2: the main suite runs HA 2026.11.0 from `uv.lock` (since `f404387`), not 2026.10.4; the floor row repeats that version. Out of scope: `docs/development.md` "Switch-over pending" (still says the lock resolves 2026.10.4) is stale. |
| 4 | `LIVE-CHECKS.md` F#31 Result now says the owner's house has no `TextInput` and needs a volunteer (§4's claim was untrue before this). |
| 5 | Deviation, for the owner: `text.py` reads the length from raw details, not the library's `typed_details`, because `text.md` §2 asks for a `max_length` key and "string → 255", which `typed_details` (`maxLength` only; its number reader accepts `"20"`, 0 and negatives) cannot express. Per the library spec (`aioloxone docs/spec/controls/inputs.md`), `maxLength` is the documented structure-file key and `max_length` only the model field name, so the `max_length` read rests on no evidence. Owner decision: keep it, or switch to `typed_details.max_length` plus a local `> 0` and cap. Follow-ups: library, a positive-only length reader on `TextInputDetails`; spec owner, `text.md` §2/§5 name `maxLength` as the documented key and point the sweep at `LC-B.19-1` instead of `LC-R.5a-11`. |
| 7 | LC-B.19-1 Fail line: `_LENGTH_DETAILS` is a spelling tuple, not a helper. |
| 8 | §3 mutation 2 replaced the builder with `quote`; the card's own variant, `command_set_text(quote(value, safe=""))`, is the double escape and fails all three write cases (review §4). |

Finding 6 (changed-only writes not pinned) is left as a nit.
