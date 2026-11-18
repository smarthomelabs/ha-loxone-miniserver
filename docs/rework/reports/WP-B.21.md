# WP-B.21: media_player platform — report

Branch `wp/B.21-media-player` (base `main@2c5a72c`), integration worktree
`~/github/wt/B.21/ha-loxone-miniserver`, library pinned to `main@6c0b771`
(`scripts/check-aioloxone-ref.sh --path ../aioloxone`: `OK: aioloxone resolves
to /Users/alexandergeeraerts/github/wt/B.21/aioloxone at
6c0b7712dc6eec09fcc1ad4f737c9811810260a5 ==
/Users/alexandergeeraerts/github/aioloxone@main`). Main carries everything up
to and including WP-B.20; `sensor.py` and `unique_ids.py` already carried the
media-diagnostic hooks and were **not touched**. Built from
`docs/spec/entities/media_player.md`, the foundation spec and `aioloxone`
only; the legacy projects were never opened. Nothing pushed, nothing merged;
left for review.

The owner's house has **no Audioserver**, so the hardware half of this
package is by design handed over as three ready-to-run live-check rows
(`LC-B.21-1`…`LC-B.21-3`) for Dave's installation or a volunteer.

## 1. What changed and the commits

```
8344485 docs(media_player): the changelog, the platform table and the decision record
942d874 docs(live-checks): LC-B.21-1..3 — the audio-zone rows need an Audioserver
27b578b test(media_player): the zone on the fake, every belief pinned and proven
2d2c5bd feat(media_player): one player per music-server zone, only the words it knows
```

| commit | files |
|---|---|
| `2d2c5bd` feat(media_player) | `custom_components/loxone_miniserver/media_player.py` (the WP-B.5 stub becomes the platform: `ha_volume`/`wire_volume`, `audio_zone_state`, `_zone_reachable`, `audio_zone_attributes`, `LoxoneAudioZone` with all command methods and `async_speak`, one `SCHEMAS` row), `custom_components/loxone_miniserver/media_diagnostics.py` (the two connection-word tables `server_state_word`/`client_state_word` and the two lazy diagnostic-sensor rows in `SCHEMAS`), `strings/en/media_player.json` (exceptions `volume_absolute_unsupported`, `favorite_unknown`; sensor names/states for *server state* / *client state*) + regenerated `strings.json`/`translations/en.json`, `tests/registry/test_registry.py` + `tests/registry/dummy.py` (the delivered-platform wiring), `tests/parity/pending/media_player.txt` + `tests/parity/pending/sensor.txt` (deleted — see §2) |
| `27b578b` test(media_player) | `tests/platforms/test_media_player.py` (60 rows), `tests/platforms/snapshots/test_media_player.ambr` (6 snapshots, reviewed line by line), `tests/fixtures/controls/B.21.json` (three zones: Study — full absolute zone with `jLocked`, Loft — pulse zone (`volumeModes` 4, `validOutputs` false), Cellar — `volumeModes` 0) |
| `942d874` docs(live-checks) | `LIVE-CHECKS.md` (new section `## WP-B.21 — media_player` with `LC-B.21-1` commands/`playState`/`tts`, `LC-B.21-2` the pulse-zone absolute-volume refusal, `LC-B.21-3` the favourite id space; `F#5`-`F#7`, `F#14`, `LC-R.5a-4` and `LC-I.F9-1` cross-referenced, **not** closed) |
| `8344485` docs(media_player) | `CHANGELOG.md` (one Added bullet + one Changed bullet), `docs/integration.md` (the `media_player` table row replaces the TODO), `docs/decisions/B.21-audiozone-from-spec.md` (new decision record) |

Behaviour implemented (spec citations in the code):

* **State from the two reports only** (`media_player.md` §2).
  `audio_zone_state(power=…, raw_play_state=…)`: `power` off → `off` whatever
  the play state says (the only power claim, [D SF17 p. 39]); otherwise `2` →
  `playing`, `1` → `paused`, `0` → `idle`, the documented `-1` and any junk →
  *unknown* (never `off`, never `idle`). Junk on the `power` stream is dropped
  with one debug line — the last readable power keeps show (`foundation.md`
  §7, the alarm panel's ruling). No command ever paints a state.
* **Reachability is the library's call, logged once per flip** (§2).
  `_zone_reachable` delegates to `AudioZoneV2.availability(client, server)`
  (available only when *both* are `online`; one alone is library
  `LC-A.12-4`'s question); each transition logs one info line — going grey
  names the two words, the return says so — and the entity seeds its
  reachability silently at add. The durable reason rides on the **two
  diagnostic sensors** (`<uuidAction>-server_state` / `-client_state`,
  enabled, fed by the same subscription, readable exactly when the player is
  not — Home Assistant hides attributes of unavailable entities, verified
  while writing the tests).
* **One volume mapping, one flip point** (§4): `ha_volume` (negative → *no
  volume*, not zero; clamped), `wire_volume` (`round`, not truncation — 0.5 →
  50; clamped). [I] that the pushed value shares the command's scale is
  `LC-I.F9-1`; both helpers cite it. Shown `volume_level` follows pushes only.
* **Pulse zones refused twice** (§4): `VOLUME_SET` unadvertised when the
  library's `accepts_absolute_volume(volume_modes)` says no, *and*
  `async_set_volume_level` re-checks and raises the translated
  `volume_absolute_unsupported` before the wire. Note: core calls
  `async_set_volume_level` — the method must carry exactly that name (found
  by the tests, pinned by them).
* **Stop is `pause`, never painted** (§3, `F#14` open): `async_media_stop`
  sends the library's `pause()` and afterwards the entity shows whatever the
  zone pushes (`paused` in practice) — `test_stop_never_paints_stopped_or_idle`
  pins the absence of the painting.
* **Favourites by number only** (§5): content type `favorite`,
  `[0-9]+` fullmatch (0 valid), else the translated `favorite_unknown` before
  the wire; no list, no browser, no default.
* **TTS as an entity method** (§5, B.28's seam): `async_speak(text,
  volume=None)` passes the text **raw** to the library (which owns the
  percent-encoding — double-encoding would corrupt it) and maps a given
  volume through the same §4 rule. Home Assistant 2026.11 has no media-player
  feature flag for speech, so nothing is advertised; WP-B.28's action calls
  this method.
* **Fiction stays gone** (§3): no `TURN_ON`/`TURN_OFF`, `VOLUME_MUTE`,
  `SELECT_SOURCE`, no source list, no metadata — `test_the_zone_offers_no_power_mute_or_source`
  and `test_the_now_playing_surface_stays_empty` pin the feature bitmask
  (22069 on an absolute zone) and the empty surface; core answers
  `ServiceNotSupported` for the removed services (pinned).
* **Device class `speaker`** (§1) on every zone including the output-less one
  (`valid_outputs: false` shown as a fact, §1).

## 2. Wiring and parity

* Registry row: `AudioZoneV2` → one media player, `primary=True` (main
  entity, `name=None`), unique id `unique_ids.primary` = `<uuidAction>`
  (frozen takeover shape), `writes=True`, `available_fn=_zone_reachable`,
  nine subscribed states, `attrs_fn` = the §6 extras. `PARALLEL_UPDATES = 1`
  (command platform, owner decision O2).
* `media_diagnostics.SCHEMAS` gained the two sensor rows; `sensor.py`
  imports that tuple already (untouched, as required) — the rows appear
  through it with unique ids `<uuidAction>-server_state` /
  `-client_state`, the pair `storage-layout.md` §3 lists as the new ids.
* `tests/registry/test_registry.py`: delivered-platform concatenation gains
  `media_player.SCHEMAS`; `dummy.py` blanks it for the dummy suites.
* Parity: `tests/parity/pending/media_player.txt` (`…ae01`) and
  `tests/parity/pending/sensor.txt` (the two sensor ids) deleted — the
  scaffold's rule is that the platform package deletes its pending lines as
  it delivers, and the parity suite then checks the delivered identities
  field by field (§3 run: green with the deletions).
* `scripts/gen_entity_names.py --check`: `entity_names.json is up to date` —
  the media rules were already frozen in the generator; nothing in the oracle
  changed.

## 3. Verification

All commands on the final code tree (`8344485`); every line copied from the
run that produced it. The only later additions are markdown documents (this
report), which no test consumes; the final `prek run --all-files` below ran
after them.

* `uv sync --frozen` — `Checked 135 packages in 3ms`.
* `uv run --frozen pytest`:

  ```
  442 snapshots passed.
  1132 passed, 11 skipped, 7 warnings in 175.53s (0:02:55)
  ```

* Module alone: `uv run --frozen pytest tests/platforms/test_media_player.py`
  — `6 snapshots passed`, `60 passed, 5 warnings in 9.40s`.
* `uv run --frozen python scripts/check_coverage.py`:

  ```
    100.00     48/48   custom_components/loxone_miniserver/media_diagnostics.py
     98.91    152/152  custom_components/loxone_miniserver/media_player.py
  Coverage gate passed for 46 modules.
  ```

  (Branch coverage on the module: every line and all but two arcs — the
  `audio_zone_attributes` paths where one connection word is still absent
  when the attributes are computed; the base only computes them after the
  zone's first reports, and the fake never delivers one word without the
  other, so those two arcs are unreachable on the fake.)
* `uv run --frozen python scripts/build_strings.py --check` —
  `generated translations and icons are up to date`;
  `uv run --frozen python scripts/gen_entity_names.py --check` —
  `entity_names.json is up to date`.
* `uv run --frozen mypy` — `Success: no issues found in 114 source files`.
* Snapshot: `--snapshot-update` run twice (initial generation, then the
  `device_class` addition); the `.ambr` diff was reviewed line by line —
  Study shows `playing` / `volume_level: 0.45` / features 22069 /
  `original_device_class: speaker` and Loft and Cellar `unavailable`; the
  `.ambr` holds the six `media_player` entity snapshots (three zones, registry
  entry plus state) and **no sensor** — the snapshot test sets up the media
  platform only, the sensors are pinned by the platform's own sensor tests in
  the same file.
* CI matrix, floor row (HA 2026.11.0 — the exact pin in `uv.lock`, confirmed
  `from homeassistant.const import __version__` → `2026.11.0`): the suite
  above *is* the floor run; `scripts/check-aioloxone-ref.sh --path
  ../aioloxone` — `OK: aioloxone resolves to …/wt/B.21/aioloxone at
  6c0b771… == ~/github/aioloxone@main`.
* CI matrix, 2026.9 row — **could not run and says so**, per
  `docs/development.md`: no runner venv exists at
  `~/Library/Caches/pyloxone/pytest-ha2026.9` (the install failed;
  `venv-ha20269.log`). The version is below the pinned 2026.11.0 floor
  anyway; nothing on this branch claims 2026.9.
* `uv run --frozen prek run --all-files` — exit 0, every hook Passed
  (check yaml/json/toml, broken symlinks, large files, private keys, end of
  files, trailing whitespace, ruff check, ruff format, gitleaks,
  mypy --strict, protected files, aioloxone-ref, guard parity, agent files,
  agent files meta test, fast pytest).

## 4. Non-vacuity evidence

Each defect was re-injected into the platform (or the diagnostics module),
the module run against it, the failure line captured, the file restored and
verified byte-clean (`git status` clean under `custom_components/` after
every row). The mutation scripts were removed after the last row; this table
is the record.

| # | defect re-injected | rows that failed | result line |
|---|---|---|---|
| 1 | legacy fiction re-added (read `active`, advertise power/mute/source features) | the fiction-absence rows (`test_the_zone_offers_no_power_mute_or_source`, `test_the_now_playing_surface_stays_empty`) | `2 failed` |
| 2 | pulse gate removed from the feature list | `test_a_pulse_zone_refuses_absolute_volume_at_both_guards` | fails on the feature half |
| 3 | availability keyed on `power` instead of the two connection states | `test_both_connection_states_must_be_online` + the inventory half | `2 failed` |
| 4 | entity escapes the TTS text itself (double-encoding) | `test_speak_sends_the_text_escaped_exactly_once` | fails |
| 5 | `stop` paints `stopped` after sending | `test_stop_never_paints_stopped_or_idle` | fails |
| 6 | negative pushed volume clamped to 0 instead of *no volume* | `test_a_negative_volume_is_no_volume_not_zero` | fails |
| 7 | favourite-id check loosened (accepts names) | 4 of the 5 rows of `test_anything_but_a_favourite_number_is_refused_before_the_wire` | `4 failed` |
| 8 | junk and the documented `-1` on `playState` decoded as *paused* (`.get(…, PAUSED)` default) | the three unknown-expecting param rows of `test_the_play_state_word_decides_the_state` (`minus-one-is-unknown`, `an-unmapped-code-is-unknown`, `text-is-unknown`) | `3 failed, 3 passed` — each row a `TimeoutError` at `wait_until(_zone_shows(hass, STUDY, STATE_UNKNOWN))` (re-run on the review-round-2 tree) |
| 9 | the `power` claim ignored entirely (`if False`) | `test_power_off_wins_over_the_play_state` + both `test_junk_on_the_power_stream_changes_nothing` rows | `3 failed, 5 warnings in 16.49s` |
| 10 | `wire_volume` truncates instead of rounds | `test_the_wire_volume_is_rounded_and_clamped` (0.995 → 99 ≠ 100) | `1 failed, 6 passed, 53 deselected` |
| 11 | word table gained a `-1: "unknown"` fallback | the sensor-option rows (exact option-set assertion) + state rows | `6 failed` |
| 12 | the sensors decoded the connection codes with their own `_code` helper, disagreeing with the library (2.5 read as no-code while the player read it as `online`) | `test_a_fractional_connection_code_is_read_as_the_library_reads_it` and `test_a_junk_client_value_is_read_as_the_library_reads_it` (run against the pre-ruling tree) | `AssertionError: assert 'unknown' == 'online'`; `TimeoutError` at `wait_until(_sensor_shows(hass, client, "not_reachable"))` |
| 13 | the unreachable reason logged on *every* report | `test_a_reachability_flip_is_logged_once_per_zone` (needs the second `-2` push) | fails |
| 14 | `stop` sends `play` instead of `pause` | the stop param row of `test_a_transport_call_sends_the_documented_word_once` | fails |
| 15 | `async_speak` drops the volume argument | `test_speak_with_a_volume_sends_it_on_the_wire_scale` | fails |
| 16 | `device_class=SPEAKER` removed from the row (§1) | `test_the_audio_zone_inventory` | `1 failed, 59 deselected` |

Proofs 9, 10 and 16 were re-run on the final tree; their result lines above
are from those runs verbatim (`-k` selection: the plain `file::test` id form
is not resolvable for these rows in this environment).

## 5. Decisions, deviations and owner items

* **`LC-B.21-1`…`LC-B.21-3` are the ids.** The run card spelled them
  `LC-I.B21-n`; the README scheme (`LC-<WP>-<n>`, as B.19/B.20 did) wins, and
  each entry records the card's spelling. All three are written for **Dave's
  installation or a volunteer** — the owner's house has no Audioserver —
  with exact, read-back-based steps; review round 2 rewrote the read-backs to
  what really exists — the debug log records outgoing `sent …` lines only, and
  raw values come from the Loxone Config live view or stay open. `F#5`, `F#6`, `F#7`, `F#14` are **not closed** (a live
  zone is exactly what they wait for); `LC-R.5a-4` and `LC-I.F9-1` are
  cross-referenced, not duplicated.
* **Assumptions the shipped code makes, all tagged and all owned by an open
  row**: the `playState` table is [D] (SF17 p. 39-41) but never yet heard on
  a wire (`LC-B.21-1`); the volume-modes bit reading is the library's [I]
  (`LC-A.12-4`, `LC-B.21-2` records a concrete instance); the pushed volume
  sharing the command's 0-100 scale is [I] (`LC-I.F9-1`); favourites being
  numeric and 0-valid is [I] (`LC-B.21-3`). None of them is a silently
  trusted hardware belief — each sits behind a named helper with its row.
* **`async_set_volume_level`, not `async_set_volume`.** Core's service layer
  calls `async_set_volume_level`; a platform named after the older word would
  silently never be called. Found by the tests, pinned by
  `test_volume_set_maps_the_level_onto_the_wire_scale`, recorded here because
  the card's wording follows the spec's prose, not core's dispatch table.
* **STOP is advertised while `F#14` is open** — deliberately, under §3's
  explicit condition: the resulting state is only ever what the zone reports
  (`paused` in practice), never a painted `stopped`. If a live check shows the
  difference matters to users, dropping the bit is a one-line change.
* **No TTS feature flag exists in Home Assistant 2026.11** (checked:
  `MediaPlayerEntityFeature` has no speech flag — `MEDIA_ANNOUNCE` is core's
  announce flag for `play_media(announce=True)`, unrelated to speech; the user
  surface is an action). The platform
  therefore ships `async_speak(text, volume=None)` as an entity method and
  **nothing else**; see §7 for B.28.
* **Device class `speaker` arrived late in the run**: §1 names it, the first
  implementation pass missed it; caught before commit by re-reading §1, added
  to the row, pinned in the inventory test and the snapshot (proof 16).
* **Shared-file edits kept small and additive** as the card requires:
  CHANGELOG one Added + one Changed bullet, LIVE-CHECKS one appended section,
  registry test/dummy one line each, the takeover scanner cited as "C.5's
  takeover scanner" (B.17's precedent). `sensor.py` and `unique_ids.py`
  untouched; no parity oracle or generated file changed.

## 6. Out-of-scope findings (report, not diff)

* **Core silently skips service calls to unavailable entities**
  (`helpers/service.py`: `if not entity.available: continue` — no error, no
  log at the call site). An automation calling `media_play` on a grey zone
  gets silence, not a failure. Not this platform's fix to make; it shaped the
  tests (delivery is proven with sentinels and `wait_until` after bringing
  zones online).
* **Core renders no state attributes while a media player is `off`**
  (`state_attributes` returns empty for `OFF`) and hides attributes of
  unavailable entities — both confirmed on 2026.11.0 while building the
  delivery witnesses. This *validates* §2's sensor choice (E-84) concretely:
  the server/client words are readable exactly when no attribute of the
  player is.
* **`ATTR_IS_VOLUME_MUTED` does not exist**; the field is
  `ATTR_MEDIA_VOLUME_MUTED` (`"is_volume_muted"`). Old third-party docs
  naming the former are wrong for current core. (Nothing here uses either for
  a mute — mute is fiction; the tests pass the real `ATTR_MEDIA_VOLUME_MUTED`
  to the refused `volume_mute` call.)
* `AudioZone` (first generation) still has no row anywhere, per §1; it lands
  in B.26's unmatched input as designed.
* No missing library builder was encountered: every command
  (`play`, `pause`, `next`, `prev`, `volume/{v}`, `volUp`/`volDown`,
  `playZoneFav/{id}`, `tts/{text}[/{v}]`) goes through
  `aioloxone`'s typed `AudioZoneV2` as required. The *read* claim first needed
  a review round: the two diagnostic sensors originally decoded the
  connection codes with a local `_code` helper that could disagree with the
  library; per the integrator ruling of 2026-11-18 that helper is gone and
  every read now goes through the library too (see "Review round 2").

## 7. Notes for dependent packages

* **WP-B.28 (services):** the speak seam is
  `LoxoneAudioZone.async_speak(text: str, volume: float | None)` — `volume`
  is **Home Assistant's 0-1 scale** (the method maps it to the wire's 0-100 —
  that the `tts` volume argument shares that scale is [I], `LC-B.21-1` step 9),
  `None` sends the bare `tts/<text>`. It is already `@loxone_command`-wrapped
  (translated errors, no optimistic state). Do not advertise a media feature
  for it and do not escape the text in the service handler — the library
  owns the encoding.
* **Takeover (C.5):** the player's unique id is the plain `<uuidAction>`
  (frozen) and matches the deleted pending record; the two sensor ids are the
  *new* pair from `storage-layout.md` §3. Automations calling
  `media_player.turn_on`/`turn_off`/`volume_mute`/`select_source` on taken-over
  zones will now get `ServiceNotSupported` — which automations used them is a
  hand-off note to C.5's takeover scan, not a promise this platform ships (the
  CHANGELOG Changed bullet says so since round 2).
* **WP-B.14 (switches):** presence on the zone's device stays B.14's switch
  gated on the zone's own permission bits, and the Bluetooth switch is B.14's
  follow-up (not offered yet); the media player only shows the `bluetooth`
  *state* as an attribute. Nothing here reserves those ids.
* **B.26:** `AudioZoneV2` is matched now; the media player plus its two
  sensors are the only entities this package adds on it.

## Review round 2 (review `B.21-review.md`, 2026-11-18)

FIX-FIRST verdict; every finding fixed on top of `dc37c0d` in the commits
below. Item numbers follow the fix prompt; the review-finding number is in
brackets.

| Item | Change | Commit | Real failing line |
|---|---|---|---|
| 1 [finding 1] | LC-B.21-1…3 rewritten to runnable read-backs: entity state/attributes and history graph, the two `-server_state`/`-client_state` sensors, what the zone audibly does and what the Loxone app shows; the `aioloxone` debug log kept only as proof of what was **sent** (`sent <command> (<form>)`, `transport/session.py`); raw `playState`/`volume` numbers read in the Loxone Config live view or the row says they stay open; "diagnostics dump" gone; F#5-F#7 and F#14 untouched | `844ff65` | docs only |
| 2 [finding 2] | decision doc: "`is_on` is the decoded `power` state alone"; whole doc re-read against the code — the `-1`/grey sentence re-ruled around the play state, the pulse rule quoted verbatim from `media_player.md` §4, `playZoneFav` cited p. 39, the tts scale tagged [I], attribute provenance split, the real-zone `Code 200` sentence dropped (no F# entry records it) | `99e8700` | docs only |
| 3 [finding 3] | `test_the_connection_states_are_diagnostic_sensors` asserts `entity_category is EntityCategory.DIAGNOSTIC` and `disabled_by is None` for both ids | `bb41cd3` | `AssertionError: assert None is <EntityCategory.DIAGNOSTIC: 'diagnostic'>` with both `entity_category=` lines removed (`prove_nonvacuous.sh`: "Non-vacuous … fails with diagcat.patch applied … passes without it") |
| 4 [finding 8, ruling] | `_code` dropped; sensor values, §6 attributes and the flip log line all read through `AudioZoneV2.availability(...)`'s `server_state`/`client_state` and map to the option word; a missing value keeps the sensor `None`, a code with no word is `None`; `test_a_fractional_connection_code_is_no_code` re-ruled and renamed to `test_a_fractional_connection_code_is_read_as_the_library_reads_it` (2.5 → `online` on sensor, attribute and player alike); `test_a_junk_client_value_is_read_as_the_library_reads_it` added; the junk/unseen-code rows kept unchanged | `a551463` | pre-fix: `AssertionError: assert 'unknown' == 'online'` and `TimeoutError` at `wait_until(_sensor_shows(hass, client, "not_reachable"))` |
| 5 [finding 9] | `async_speak` docstring, §7 note and the decision doc tag the 0-1 → 0-100 speak scale [I]; LC-B.21-1 step 9 compares a TTS at volume `0.3` with the zone at 30 %; behaviour unchanged | `844ff65`, `99e8700`, `588b155` | docs only |
| 6 [findings 4-6] | CHANGELOG and `docs/integration.md`: rounding named on the outgoing side only; unreadable play state shows *unknown*; group name and valid outputs from the structure from the start; favourite = the id the zone uses, `LC-B.21-3` open on real numbers; F#5-F#7 quoted as the open checks; the "answered `Code 200`" sentences dropped; Bluetooth stated as a B.14 follow-up not offered (presence is the zone's only switch — verified in `switch.py`, AudioZoneV2 rows only build presence); the C.5 scanner promise turned into a hand-off note; code docstrings in `588b155` | `15c6de3` (+ `99e8700`, `588b155`) | docs only |
| 7 [finding 7] | this report: §3 says the `.ambr` holds the six media_player snapshots and no sensor; §4 row 8 re-described (the injected defect decoded junk/`-1` **playState** as paused) and re-run on the round-2 tree; §4 row 12 re-described for the ruling with its pre-fix failures; `MEDIA_ANNOUNCE` described as core's announce flag for `play_media(announce=True)`; the claim that the card cites `ATTR_IS_VOLUME_MUTED` removed; "every read went through `aioloxone`" corrected — it holds since item 4 | this commit | docs only |
| 8 [finding 10] | duplicated docstring removed and the client-online-alone branch really tested (`bb41cd3`); garbled `F#14` sentence rewritten (`588b155`); decision-doc log example prints the key the log really prints, `not_reachable` (`99e8700`); the card's "metadata needs the Audioserver API (post-1.0, with Dave)" added to the CHANGELOG Changed bullet (`15c6de3`) | see cells | docs only |

Round-2 verification (final tree, after the last commit; the only
unconsumed additions are this report's markdown):

```
uv sync --frozen
    Checked 135 packages in 3ms
uv run --frozen pytest -q
    442 snapshots passed.
    1133 passed, 11 skipped, 7 warnings in 172.74s (0:02:52)
uv run --frozen ruff check .
    All checks passed!
uv run --frozen ruff format --check .
    113 files already formatted
uv run --frozen mypy
    Success: no issues found in 114 source files
uv run --frozen python scripts/build_strings.py --check
    generated translations and icons are up to date
uv run --frozen python scripts/gen_entity_names.py --check
    entity_names.json is up to date
uv run --frozen python scripts/check_coverage.py
    Coverage gate passed for 46 modules.
uv run --frozen prek run --all-files
    exit 0 — 18 hooks Passed, none Failed
scripts/check-aioloxone-ref.sh --path ../aioloxone
    OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/B.21/aioloxone at 6c0b7712dc6eec09fcc1ad4f737c9811810260a5 == /Users/alexandergeeraerts/github/aioloxone@main
PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q   (floor row, HA 2026.11.0)
    442 snapshots passed.
    1133 passed, 11 skipped, 8 warnings in 171.91s (0:02:51)
```

The 2026.9 matrix row says so rather than pretending: no runner venv exists
at `~/Library/Caches/pyloxone/pytest-ha2026.9` and the version is below the
pinned 2026.11.0 floor — unchanged from the first round. The round-2 commits
touch `media_player.py`, `media_diagnostics.py`, the platform test file,
`LIVE-CHECKS.md`, `CHANGELOG.md`, `docs/integration.md`, the decision doc and
this report; `sensor.py`, `unique_ids.py`, the spec and the parity oracle stay
untouched.

## Integrator fixes at merge (review round 2, ~/github/wt/B.21/B.21-review-r2.md)

| Finding | Change | Proof |
|---|---|---|
| N2 (missing → None untested) | `test_a_never_reported_client_reads_unknown_not_its_offline_code`: only `serverState` pushed (delivery witness: the server sensor reads `online`), the client sensor must read `unknown` | with `if client is None: return None` removed: `AssertionError: assert 'not_reachable' == 'unknown'` |
| N1 (wrong file in LC-B.21-2) | `details.volumeModes` is read from the installation's `/data/LoxAPP3.json`, zone found by uuid; the saved Config project does not carry the key | docs only |
| N3 | docstrings: "can never disagree" → a reported value gives both the same reading; `_zone_reachable` says the library reads a missing value as a not-online code | docs only |
| N4 | LC-B.21-3: favourites by id, how ids line up with the app's row is what the row measures; "would be news" dropped | docs only |
| N5 | the Config live view as a raw-state source is tagged [I] | docs only |
| N6 | CHANGELOG: presence switch only where the zone allows presence; dash asides split; "keeping show" typo | docs only |
