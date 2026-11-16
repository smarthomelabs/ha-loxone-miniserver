# WP-B.16 report: the event platform

Branch `wp/B.16-event` off `main` `48adc55` (the WP-B.15 merge), worktree
`~/github/wt/B.16/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.16/aioloxone`. Not pushed, not merged.

**Library ref.** `scripts/check-aioloxone-ref.sh` → `OK: aioloxone resolves to
~/github/wt/B.16/aioloxone at 6c0b7712dc6eec09fcc1ad4f737c9811810260a5 ==
~/github/aioloxone@main`. No library change was needed: `bell_active`,
`IntercomV2.device_state`, `digital_value_is_on`, `nfc_access_events` /
`NfcAccessEvent` / `NfcHistoryType` / `NfcCodeTouch.history_command`,
`tracker_entries`, `parse_notification` and `Alarm`'s raw state map are all
on `main`. The one helper the card names that does **not** exist upstream is
`doorbell_rang(prev, cur)`: the library decodes the level (`bell_active`) and
the edge is the platform's (`ring_edge`), which is where an edge belongs —
see Deviations. No command string is built by hand here; the history request
is the library's `history_command()` sent through `session.command()`.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/event.py` | the delivered platform: `PARALLEL_UPDATES = 0`, five `SCHEMAS` rows + `extra_entities()` for the hub notifications event; one `LoxoneEventEntity` whose description carries `edge_fn(previous, current) -> [(type, attrs)]`; baseline machinery (seed on add, unarm on connection loss, first value after a (re)connect baselines and fires nothing); named pure edge rules `ring_edge`, `press_edge`, `tracker_edges`, `alarm_level_edges`, and `nfc_access_event_type`; `LoxoneNfcAccessEvent` (one `history` fetch per `historyDate` change, supersede-and-refetch for a newer change, neutral `access` degradation, `_seen` survives reconnects); `LoxoneNotificationEvent` (uid dedup, first list is a baseline); credential states are never in any `state_keys`, so they are not even subscribed to |
| `strings/en/event.json`, `icons/event.json` (+ generated `strings.json`, `translations/en.json`, `icons.json`) | names *Doorbell*, *Access*, *Press*, *Entries*, *Alarm*, *Notifications*; `event_type` attribute-state translations for all ten event types plus the alarm `level` attribute states (1 *Silent* … 6 *Remote*, the documented table — unknown values render raw); icons for all six translation keys |
| `tests/platforms/test_event.py`, `tests/platforms/snapshots/test_event.ambr` | 34 tests on the real `hass` fixture + fake Miniserver (round 2); 16 snapshot records (enabled and disabled-by-default registry entries, states all `unknown`) |
| `tests/fixtures/controls/B.16.json` | synthetic overlay, `e0xx…e5xx` family: `IntercomV2` and `Intercom` with `bell`, `NfcCodeTouch` with `historyDate`/`codeDate`/`deviceState`/`lastuser`, plain `Pushbutton` plus a type-511 scene `Pushbutton`, one `Tracker`, `Alarm` with `level`; the reader's five credential states and the `notifications` global state are **not** in the fixture — the test code adds them in `_document` / pushes them (`test_event.py`) |
| `tests/parity/pending/event.txt` | deleted: the frozen `/bell` record is produced |
| `tests/registry/test_registry.py`, `tests/registry/dummy.py` | `event.SCHEMAS` joins the delivered-rows assertion and the dummy blanking |
| `scripts/gen_entity_names.py`, `tests/snapshots/entity_names.json` | five new-id generation rules (press and entries marked `enabled=False`, the hub record inside the notifications block) and five new oracle records |
| `tests/test_unique_ids.py` | five new-id `FROZEN_CASES`: `/access`, `/press`, `/entries`, `/level`, `<serial>-loxone_notifications` byte-for-byte |
| `tests/parity/README.md` | the event row leaves the pending table |
| `CHANGELOG.md`, `docs/integration.md`, `LIVE-CHECKS.md` | Unreleased entry; the `event` row of "Supported functionality"; `F#17` (both rows) and `F#21` carry what this package made testable; new `LC-B.16-1` and `LC-B.16-2` |

Commits (`git log --oneline main..`):

```
<report>    docs(report): WP-B.16 report
953c4c6     docs(event): changelog, user docs and the live checks the event package leaves open
10ac9ed     feat(event): doorbell, NFC access, press, tracker entries, alarm level and notification events
```

No AI attribution trailer, no `Signed-off-by`. `unique_ids.py` untouched — all
five suffixes and the hub suffix were already registered there (B.2/B.5). One
inline `# gitleaks:allow` marks the neutral `access` translation key, the only
secret-scanner noise (see Deviations). Nothing contacted the Miniserver or the
owner's Home Assistant.

## 2. What the platform builds

| Entity | Control | Unique id | Event types (attributes) |
|---|---|---|---|
| *Doorbell* | `Intercom`, `IntercomV2` with a `bell` state | `<uuidAction>/bell` (frozen, parity) | `ring` — on the `0 → 1` edge of `bell` only (`bell_active` decode); the entity carries a `device_state` attribute on `IntercomV2` (`event.md` §4, "rebooting explains a silent bell"); `lastBellEvents` stays out (B.22 owns its interpretation) |
| *Access* | `NfcCodeTouch` advertising `historyDate` | `<uuidAction>/access` (new) | `access_granted`, `access_denied`, `access_first_factor`, `access` — one `history` request per `historyDate` change; entry type decides (output `0` → first factor, output `-1` or a not-allowed entry → denied, undocumented type id → neutral `access`, never granted); attribute `user` only, and only when the entry names a user; refused or non-list reply → exactly one neutral `access`, no user |
| *Press* | `Pushbutton` (every one that is not a type-511 scene — intercom outputs included, which already carry their B.15 button) | `<uuidAction>/press` (new), **disabled by default** | `press` — on the `active` `0 → 1` edge; no `release` type (`LC-B.16-2`) |
| *Entries* | `Tracker` | `<uuidAction>/entries` (new), **disabled by default** | `entry` — one per line not in the previous payload, delivered order kept, attribute `entry` = the line; a re-sent list fires nothing |
| *Alarm* | `Alarm` advertising `level` | `<uuidAction>/level` (new) | `alarm` (attribute `level`, the integer where integral) on `0 → n`, `cleared` on `n → 0`; level-to-level changes fire nothing |
| *Notifications* | hub device, `globalStates.notifications` | `<serial>-loxone_notifications` (new) | `notification` — one per payload with an unseen `uid`, attributes `title`/`message`/`level`/`uuid` when present; plain-text payloads are the sensor's, not events |

Events are edges, never levels. `async_added_to_hass` seeds the current value
as baseline without firing; a lost connection unarms every event entity, so
the first value after a reconnect is a baseline too (the fake replays full
state tables on each connect, which is what the reconnect tests exploit); a
structure reload re-seeds the baseline from the value the entity holds — the
library re-checks the structure on the same socket without replaying the
tables, so the held value **is** the current one (round 2; the round 1 unarm
swallowed the next real edge). `Code 200` and pushes never
set a state: the entity's state is Home Assistant's own last-fired-event
timestamp, `unknown` before the first event. Firing calls the core
`_trigger_event` **and** `async_write_ha_state` (`_fire()`): in 2026.11 the
core helper only records the event (with a strictly-increasing timestamp) and
does not write state, so a fire without the write is invisible to automation
triggers — two tracker lines in one push must be two observable changes.
`translation_key` names, `icons.json`, no `entity_id` or `_attr_icon`
anywhere; `nfc_access_event_type` is the single mapping point and its safety
half is absolute (unknown type id is never `access_granted`).

## 3. Parity and the new ids

`tests/parity/pending/event.txt` is gone; the frozen intercom record is
produced —

| Record | Shape |
|---|---|
| `…a001/bell` → `event.hallway_front_door_intercom_doorbell` | frozen takeover id, "Doorbell" (`IntercomV2`) |
| `…b501/bell` → `event.hallway_old_intercom_doorbell` | frozen takeover id, "Doorbell" (`Intercom`) |

The five new ids, each byte-tested in `tests/test_unique_ids.py` and each with
its `storage-layout.md` §3 New-ids row already registered in `unique_ids.py`
(`NEW_SUFFIXES`, "B.16"):

| Builder call | Result | §3 row |
|---|---|---|
| `new_id(uuidAction, "/access", "NfcCodeTouch")` | `<uuidAction>/access` | NFC access event |
| `new_id(uuidAction, "/press", "Pushbutton")` | `<uuidAction>/press` | pushbutton-press event |
| `new_id(uuidAction, "/entries", "Tracker")` | `<uuidAction>/entries` | tracker event |
| `new_id(uuidAction, "/level", "Alarm")` | `<uuidAction>/level` | alarm-level event |
| `new_id(serial, "-loxone_notifications", HUB)` | `<serial>-loxone_notifications` | system-notification event, hub device |

The hub id is serial-bearing exactly as §3 registers it (the notifications
*event*, distinct from the legacy notifications *sensor* which keeps its
plain state-uuid id in the `sensor` platform — no collision: unique ids are
per-platform, and this package does not touch the sensor's id).
`gen_entity_names.py` grows the five rules and `entity_names.json` five
records (press/entries recorded `enabled=False`, the hub record inside the
notifications block); `--check` is green.

## 4. Verification

All from the final tree after the non-vacuity runs had reverted, with this
report present as the only untracked file.

| Command | Result |
|---|---|
| `bash scripts/check-aioloxone-ref.sh` | `OK: aioloxone resolves to …/wt/B.16/aioloxone at 6c0b7712dc6eec09fcc1ad4f737c9811810260a5 == …/github/aioloxone@main` |
| `uv sync --frozen` | `Checked 135 packages in 3ms`, `uv.lock` untouched (`git diff HEAD -- uv.lock` empty) |
| `uv run --frozen pytest -q` | **935 passed, 11 skipped**, 7 warnings, `394 snapshots passed` in 141.97s |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 46 modules.` — **`event.py` 96 %** (259/265 statements, 61/68 branches); the six uncovered lines are the defensive seeds and degradation legs (`_as_is`, the seeded-on-add body, the mid-flight supersede `continue`, the notification snapshot seed), all guarded by tested siblings |
| `uv run --frozen mypy` | `Success: no issues found in 108 source files` |
| `uv run --frozen ruff check .` / `ruff format --check .` | `All checks passed!` / `107 files already formatted` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen prek run --all-files` | **all hooks pass** (ruff, format, mypy --strict, gitleaks, protected files, aioloxone ref, guard parity, agent files, fast pytest) |
| hassfest, the `.github` matrix | not run here (CI's) |

The only working-tree entry after the whole chain was this untracked report.

## 5. Non-vacuity

`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` **was** used, with
`ALLOW_DIRTY=1`; after every run `git status` confirmed nothing else moved —
in particular the protected `uv.lock` (the script's internal plain `uv run`
did not rewrite it in this environment, unlike the observation in the B.15
report; the tree was re-checked after each run regardless). Every proof below
was re-run against the committed tree — an earlier session batch had used
wrong patch filenames and had to be redone; the lesson (verify the patch
applies, run serially, never two proofs on one file in parallel) is recorded
here so the next package does not repeat it.

The card's five defects are rows 1, 2, 3, 4 and 6 ("fetch history at connect"
was split out into its own patch, `defect6`, from the remove-baseline patch so
each card item names its own failing witness); row 5 additionally proves the
reconnect half of the baseline rule. Note the patch-file numbering differs
from the row numbering (`defect3` = row 4, `defect4` = row 5, `defect5` =
row 6).

| # | Defect reintroduced | Test that fails | Observed (final serial re-run) |
|---|---|---|---|
| 1 | fire on every `bell` value instead of the rising edge (`ring_edge` ignores `previous`; the hunk also drops the baseline return, so any value fires) | `test_doorbell_rings_on_the_rising_edge_only` | `Non-vacuous: … fails with defect1_ring_is_a_level.patch applied (1 failed in 0.50s), passes without it (1 passed in 0.65s)` |
| 2 | trigger NFC on `codeDate` (`state_keys=("codeDate",)`) | `test_history_date_triggers_exactly_one_request_and_the_code_date_does_not` | `Non-vacuous: … (1 failed in 5.37s), passes without it (1 passed in 0.41s)` |
| 3 | fetch history at connect (drop the `not self._armed` seed branch) | same test | `Non-vacuous: … fails with defect6_history_fetched_at_connect.patch applied (1 failed in 0.28s), passes without it (1 passed in 0.50s)` |
| 4 | remove the baseline (no seed on add: first push treated as a change) | same test | `Non-vacuous: … fails with defect3_no_baseline_at_start.patch applied (1 failed in 0.45s), passes without it (1 passed in 0.51s)` |
| 5 | remove the reconnect unarm (`_on_connection` keeps the old baseline) | `test_start_reconnect_and_structure_reload_baseline_and_fire_nothing` | `Non-vacuous: … fails with defect4_no_rebaseline_on_connection_loss.patch applied (1 failed in 1.08s), passes without it (1 passed in 1.36s)` |
| 6 | let `lastcode` into the attributes (`state_keys` + `attrs_fn`) | `test_nfc_credentials_reach_no_channel` | `Non-vacuous: … fails with defect5_lastcode_reaches_attributes.patch applied (1 failed in 0.32s), passes without it (1 passed in 0.33s)` |

Two vacuity lessons from the first pass, recorded honestly:

- A **single-hunk** ring-is-a-level defect (only `if ring:` removed) is
  *masked* in the doorbell test because its first injected value equals the
  seeded baseline — the test stayed green. The shipped defect 1 is the
  two-hunk version and fails the test. A future ring proof must fire on a
  value *change*, not merely on a level.
- The **alarm-level** test is the wrong witness for the baseline defect: with
  no seed, `previous` is `None` and the level arithmetic path never reaches a
  second fire, so `test_alarm_level_fires_number_and_cleared_on_transitions`
  passes with defect 4 applied. The NFC history-date test is the witness (row
  4); every edge test individually staying green under one defect is exactly
  why the named witness matters more than the defect name.

After every revert the touched test passed and `git status` was clean.

## 6. Evidence

- [D] Structure File v17, cited per rule in the code docstrings: `Intercom`
  `bell` 0/1 while ringing (p. 82, the ring-is-an-edge reading),
  `NfcCodeTouch` `historyDate`/`codeDate` streams and the `history` command
  (p. 90-92), the history entry type table (p. 91-92, allowed set behind
  `NfcAccessEvent.allowed`), output `-1` = "not routed to an output" = denied
  (p. 91), `Pushbutton` `active` (p. 110), `Tracker` `entries` payload shape
  (`|`-separated, `\x14` line separator, `maxEntries`; p. 134), `Alarm`
  `level` 0 = unarmed (p. 28); the notification push object per `event.md` §1
  (A.12's `parse_notification`).
- [O] nothing new: no packet from a real device was read for this package;
  the fake echoes what the tests push.
- [I], each behind a named helper: the NFC granted/denied/first-factor
  *mapping* per type-and-output combination (`nfc_access_event_type`) →
  `F#21` + library `LC-A.10-4`; the tracker multi-line push *order*
  (`tracker_edges` keeps the delivered order) → `F#17` (tracker row) + library
  `LC-A.10-5`; the alarm `level` stream existing on real firmware and its
  value range (`alarm_level` reads the raw state name; the library has no
  typed property) → `LC-B.16-1`; a real `release` event and held-press
  behaviour (`press_edge` fires once per `0 → 1`) → `LC-B.16-2`; whether a
  second doorbell press while `bell` is still 1 re-triggers is untouched and
  stays `LC-R.5a-1`.
- **New live-check ids** (drafted, not run): `LC-B.16-1` (does the `Alarm`
  really stream `level`, and which values?) and `LC-B.16-2` (is there ever a
  real `release`, does a held press repeat?). Neither blocks; both move entity
  behaviour, not ids.

## 7. Exact owner steps (the two house observations)

`LC-A.10-4` / `F#21`, NFC, after merge — reader: the house `NfcCodeTouch`:

1. Enable nothing: the *Access* event ships enabled. Note the entity's state
   right after a Home Assistant restart: `unknown` (baseline; nothing fires at
   connect).
2. Tap one tag (or enter one code) at the reader.
   **Exactly one** `event: …_access` appears with `event_type`
   `access_granted` (or `access_denied` for a rejected tag), at most one
   attribute `user` — check the event's full data in the developer tools:
   no `lastcode`, no `lasttag`, no `lastid`, no raw list.
3. Wait ≥ one minute without authenticating: no new event.
4. In Loxone Config edit a code (so `codeDate` moves) and push: **no** event
   and no `history` request (debug log shows none for that push).
5. Restart Home Assistant again: still no event at startup.
   Pass: steps 2–5 exactly. Fail: a startup event, an event on the `codeDate`
   edit, two events for one tap, or any credential-looking value in the event
   data → answer in the `F#21` row (trigger or mapping is wrong, one place
   each).

`LC-A.10-5` / `F#17` (tracker row), Tracker, after merge — enable the
(disabled-by-default) *Entries* event of one real `Tracker` (e.g. an `Alarm`'s
`sensors` tracker):

1. After enabling and after any reconnect the state is `unknown` — nothing
   fires for lines the tracker already held.
2. Let exactly one entry land: one `entry` event, attribute `entry` = that
   line.
3. Let two entries land as close together as possible (e.g. trigger two
   sensors of one alarm at once): check the automation trace — either one
   push with two events or two pushes with one event each, but every line
   that was not in the payload before it fires exactly once, **in the order
   the payload delivered it** (`tracker_edges` keeps the delivered order and
   diffs against the previous payload only — whether that order is
   oldest-first is what this step answers); re-sent lines never repeat.
4. Reload the integration entry and repeat step 2: no re-fire of the old
   lines.
   Pass: one event per line not in the previous payload, in the delivered
   order, no duplicates across the reload. Fail: lines split differently than
   the app shows them, a duplicate within one payload, or an order that is
   never oldest-first when you know the landing order → record the raw payload
   in the `F#17` tracker row; the fix is the order rule in `tracker_edges`
   (one place).

## 8. Deviations and notes for later packages

Deviations from the card (all deliberate, each argued in code):

- **`doorbell_rang()` does not exist** in `aioloxone` and was not added here
  (rule 3: protocol semantics live upstream). The library provides the level
  (`bell_active`); `ring_edge(previous, current)` is the platform's edge,
  which matches the card's own deliverable (`edge_fn` in the description) —
  the card's helper list simply predates the registry-shaped design. If the
  owner wants the name upstream, it is an `aioloxone` change for later.
- The card's spec reference "standard value is `press`" is stale for this HA:
  `DoorbellEventType.RING == "ring"` in 2026.11 and the doorbell row uses the
  enum, so `ring` is both the spec's word and Home Assistant's standard value.
- `press_edge` / `ring_edge` are the code names where the card said
  `pushbutton_edges` / `doorbell_rang(prev, cur)`; the pure-function contract
  is exactly the card's.
- **Alarm `level` is read as the raw state name** (`state_keys=("level",)`)
  behind the named `alarm_level` decode: the library exposes no typed
  property, and building one is an upstream change. This is the [I] behind
  `LC-B.16-1`; the row's `advertises("level")` predicate means a firmware
  without the stream simply gets no entity.
- **Naming was free and was taken**: *Doorbell*, *Access*, *Press*, *Entries*,
  *Alarm*, *Notifications*; `press` and `entries` disabled by default (the
  card allows the choice; a chatty default on a `Tracker` in every alarm house
  is the wrong default), everything translated via `translation_key`.
- **No `release` event type** — the card makes it conditional on `event.md` §2
  justifying it; it does not, so the type is absent and the question is
  `LC-B.16-2`.
- **`docs/integration.md` automation examples** (one per event entity, UI
  first) cannot land in the Examples section — that section is owned by
  WP-C.9 and still a placeholder; the B.15 precedent (feature row now,
  examples later) is followed: only the "Supported functionality" `event` row
  was filled.
- **One inline `# gitleaks:allow`** on `key="access",` in `event.py` (a
  translation key, not a secret). The alternative — an allowlist entry in
  `.gitleaks.toml` — is an owner-only file (rule: protected files), so the
  inline annotation was used and is disclosed here.
- **gitleaks aside:** none of the other new literals drew a finding; the hook
  is green with the single annotation above.

Out-of-scope findings (reported, not built):

- **B.22 (camera/image):** `lastBellEvents` stamps stay unsurfaced; the
  doorbell deliberately carries no image/timestamp attribute so B.22 owns the
  one interpretation rule (`image.md` §2). B.22 should read the same stream
  through `IntercomV2.device_state`-style library decoders, not re-parse.
- **C.6 (legacy shims):** this platform replaces the legacy
  `loxone_nfc_auth` bus event with the *Access* event entity; C.6's opt-in
  shim must listen to this entity's events (types above) rather than
  re-implement the history fetch.
- **B.20 (alarm panel):** the *Alarm* level events exist now; the panel must
  not re-express `alarm`/`cleared` as duplicate state events.
- **`lastid`:** the credential rule lists it; the library's ordering guarantee
  5 half (CG-F12-8) is still open upstream, but the event platform never reads
  it at all, so nothing here blocks on it.
- **LC-R.5a-1** (doorbell re-trigger while `bell` is still 1) is untouched by
  this package and stays open — the edge rule as built is exactly what that
  check exercises.

## 9. Review round 2

Round-1 review findings fixed one commit per item, each with its witness.
Every "fails" line below was produced on this branch: pre-fix rows by running
the committed test against `event.py` checked out at the fix's parent commit,
test-only rows by a temporary mutation of the guard the test pins (restored
immediately; `git status` clean and `34 passed in 12.06s` after the last
revert).

| # | Finding → change | Commit | Witness that fails |
|---|---|---|---|
| 1 | One tap burst after a start: the whole first `history` reply was announced → seed the seen set from the baseline `historyDate` the reader already covers | `ee8784f` | `test_the_first_reply_after_a_start_fires_only_the_new_entry` vs `event.py@655464c`: `test_event.py:545: AssertionError: assert ['access_deni...cess_granted'] == ['access_granted']` (four events instead of one; corrected at merge) |
| 2 | A structure reload unarmed, so the next real edge was swallowed → re-seed the baseline from the held value; unarm only when it does not decode | `dc1d69f` | `test_start_reconnect_and_structure_reload_baseline_and_fire_nothing` vs `event.py@ee8784f`: `TimeoutError` in `_answered` at `test_event.py:383` (1 failed) — the ring after the reload never arrives |
| 3 | A valid empty `[]` history answer fired the neutral event → `_reply_is_history_list` separates shape from content (shape check only; `nfc_access_events` stays the one row reader) | `669be51` | `test_an_empty_history_reply_fires_nothing` vs `event.py@dc1d69f`: `test_event.py:683: AssertionError: assert ['access'] == []` |
| 4 | Credential channels under-pinned: the row `description` (may echo a code), `nfcLearnResult` and the raw key names had no witnesses | `23d2390` | `test_nfc_credentials_reach_no_channel` with a temporary `_LOGGER.debug("NFC history reply: %s", result.value)` at the fetch site: `test_event.py:734: AssertionError: SYNTHETIC-CODE-0000 — assert not ['NFC history reply: [{"user": "Alice", …, "description": "code SYNTHETIC-CODE-0000"}]']` |
| 5 | The reconnect test was vacuous: its first post-reconnect push was not new | `792a88a` | same test with the notification `_on_connection` unarm removed: `test_event.py:985: AssertionError: assert 2 == 1 where 2 = len(['notification', 'notification'])` |
| 6 | No per-entity start-up baseline witnesses for press, tracker, alarm | `62023bf` | all three baseline tests with a mutation judging the first value against a default `0`/`""` instead of baselining it: press `test_event.py:786: assert '2026-11-16T2…+00:00' == 'unknown'`, tracker timeout at `:855`, alarm `:912` |
| 7 | Docs claims not backed by evidence: invented *Alarm* level table, `F#17`/`F#21` wordings, CHANGELOG entity name | `7e71be9` | docs only; the level table moved to `LC-B.16-1` as a question, the tracker row now describes what `tracker_edges` actually does (delivered order, diff vs the previous payload) |
| — | Round-1 coverage note: the reload leg that unarms had no witness | `96d2081` | `test_a_structure_reload_without_a_usable_held_value_baselines_the_next_value` with a mutation making the reload always arm: `test_event.py:422: assert ['ring'] == []` |

Notes, disclosed:

- **Snapshot channel pinning (item 4).** An in-test `snapshot_platform` run
  with the synthetic secrets was attempted and **abandoned**: freezegun freezes
  `time.monotonic`, so the asyncio loop's timers never expire and the
  real-socket tests hang. The channel is pinned two ways instead:
  `test_snapshot` compares every entity against the checked-in `.ambr`, and
  `test_nfc_credentials_reach_no_channel` re-scans that artifact itself, so no
  run with a leak survives `--snapshot-update`.
- **Item 1 decided round-1 NIT 8** in the baseline direction: entries that
  arrived while Home Assistant was offline are seeded as seen, never announced
  after a restart. **NIT 9** (precedence of an unknown `type` against the
  output rule) is deliberately left for round 3 — the current
  "unknown type is a denial" reading is unchanged. **NIT 10** is partly
  addressed: the item-1 test rows carry Unix-seconds `ts` like a real reader.
- The seeded-on-add body (`event.py:303-304`) and the NFC reload seed
  (`:431`) still show as uncovered: in these tests the state table arrives
  after entity add, so arming goes through the behaviourally identical
  first-value branch. Removing these two seed spots fails no test (review round 2, M3; the earlier
  sentence here claimed otherwise and was corrected at merge); the lines stay as
  defensive residue for a start where the state table arrives before the entity.

Verification on the final tree (`ee8784f..96d2081`), each line copied from the
run:

| Command | Result line |
|---|---|
| `uv sync --frozen` | `Checked 135 packages in 3ms` |
| `uv run --frozen pytest -q` | `941 passed, 11 skipped, 7 warnings in 143.87s (0:02:23)` + `394 snapshots passed` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 46 modules.` (`event.py` 96 %: 293/299 stmts, 72/82 branches; missing 303, 304, 431, 476, 544, 580) |
| `uv run --frozen ruff check .` / `ruff format --check .` | `All checks passed!` / `107 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 108 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen prek run --all-files` | all hooks `Passed` (last: `pytest (fast subset, no network) … Passed`) |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/wt/B.16/aioloxone at 6c0b7712dc6eec09fcc1ad4f737c9811810260a5 == …/github/aioloxone@main` |
| floor row `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `941 passed, 11 skipped, 8 warnings in 144.28s (0:02:24)` |

Nothing was pushed; the branch `wp/B.16-event` stays local for the owner.

## 10. Integrator changes at merge (review round 2)

- M1: history rows whose `ts` the library cannot read are seeded with the first
  reply after a start when the baseline `historyDate` is readable, so an unread stamp
  format loses at most one event instead of replaying the history.
  Test `test_unreadable_stamps_in_the_first_reply_are_seeded_not_fired`; without the
  fix it fails with `AssertionError: assert ['access_deni...cess_granted'] == ['access_granted']`.
- LIVE-CHECKS `F#21`: the owner step now includes "the first tap after a restart
  fires exactly one event".
- Left open, as reviewed: M2 (an unreadable value held at a reload forgets the last
  good baseline: it can lose an event, never invent one), N3 (a non-empty history
  with no readable row is silent).
