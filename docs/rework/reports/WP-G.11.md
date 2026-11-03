# WP-G.11 — platform specs realigned with the library

Date: 2026-11-03. Branch: `wp/G.11-spec-platforms-realign` off `main` (`894fd6c`).
Scope honoured: **only** the platform files under `docs/spec/entities/` (19
files), `LIVE-CHECKS.md` (three entries), and this report. `foundation.md`,
`storage-layout.md`, `services-and-events.md` and `entities/README.md` were not
touched — everything owed there is a hand-off below.

Library baseline: `aioloxone` at `main` (300e193), read with
`git -C ~/github/aioloxone show main:<path>` for `docs/spec/controls/*.md`,
`docs/spec/transport.md`, `docs/spec/structure.md`, the stubs under
`docs/provenance/interface/aioloxone/`, `LIVE-CHECKS.md`, and `WP-F.12.md` §6/§7.

## 1. Findings fixed — K-id → file §

| K-id | File § | What the spec says now |
|---|---|---|
| K-1 | `sensor.md` §2.8, §3; `switch.md` §1 | every "hand-off to F.10" is replaced by the decision itself (the `controlInfo` rule, the `text.md`/B.19 ownership, the no-generic-sentinel rule); `grep 'F\.10'` is clean in all platform files |
| K-4 | `select.md` §3; `cover.md` §2 (automatic row) | the sun-automation state is `autoActive` (`Jalousie.auto_state_uuid`), decoded by `jalousie_auto_mode`; the control's `mode` **state** is never read anywhere (verification grep shows the two `mode` state mentions are both "never read") |
| K-8 | `sensor.md` §1, §1.1, §2.3, §12; `switch.md` §1 | the generic analog decoder carries **no marker** — "−1 on an analog value is a reading, not 'no reading'" (aioloxone `controls/inputs.md` §Analog values, §InfoOnlyAnalog); the −1→`unknown` sentinel rule is gone from the platform specs; per-state markers stay only in the table that names the state (TimedSwitch `−1` = permanently on, unchanged); the statistics consequence (a −1 now reaches history) is flagged as a `storage-layout.md` §3a note → hand-off G.10. `switch.md` keeps `LC-F.10-4`-free wording (the open hardware question is described, not id-cited, per deliverable 16) |
| K-9 | `light.md` §2 | mood ids are **opaque library text tokens** (`lcv2_mood_id`), scene ids built from the normalised token; the integer reading ("`"7"` as 7", off set as numbers) is gone; the stub-vs-spec typing drift (`lighting.pyi` still `int`, `lighting.md` `str`) is **flagged as pending lane with the pin dependency** (no CG item, WP-F.12 §6) |
| K-10 | `climate.md` §2 (`activeMode`) | decode delegated to `active_state_from_raw` / `unpack_custom_temperature` with the `0x10` (`CUSTOM_TEMPERATURE_FLAG`) rule; the "at or above 112" split is **deleted**, with the reason written down |
| K-11 | `light.md` §2 (on/off) | the library's `lcv2_is_on(active_moods, master_position, circuit_levels)` order; **`[]` and "never arrived" are the same thing**, then circuits, then master, then unknown; the "missing → unknown" rule dropped |
| K-19 (platform half) | `sensor.md` §8 | firmware comes from the **connection probe** (`version`), never `msInfo` (whose v17 payload has no version — aioloxone `spec/transport.md` §2, `spec/structure.md` §MsInfo); the typed probe result is **pending lane** (unnamed in stubs), so the rule names the source, not a class; the serial for the frozen hub ids is pinned to the probe `snr`, `msInfo` is not a second source |
| K-26 | `sensor.md` §2.8 (rebuilt); `fan.md` header + §5 | one ventilation table in `sensor.md` §2.8: rows added for `overwriteUntil` (Unix seconds, 0 → no timer → `unknown`), `ventReason` (documented codes, static options), `mode` (named via `ventilation_mode_name`), `presenceMin/Max`, `absenceMin/Max`, `controlInfo` (level word as state, title/desc/link as attributes, action `cmd` never an attribute, clear = the `ackFilterChange` button); `speed` dropped (the fan's domain property); `presence` is a binary_sensor; `temperatureSupport` is a capability for diagnostics; the stale `alarm/level` paragraph is deleted; `fan.md` keeps no parallel table or shadow attributes |
| K-27 | `valve.md` §all; `lock.md` header | library irrigation names cited (`command_select`, `irrigation_select_segment`, `irrigation_active_zone`, `IRRIGATION_ALL_ZONES`, `IRRIGATION_IDLE_ZONE`, …) marked **pending lane** (no `controls/irrigation.pyi` at `main`); **one LC id: `LC-F.12-1`** (owner default O3); the stale "does not exist at library main yet" header rewritten; legacy/fork wording gone from both files (grep clean) |
| K-28 | `text.md` §3 | the entity passes raw text; escaping is the library's `text_input_command` (aioloxone `controls/inputs.md` §TextInput, escape-set question `LC-A.9-5`); the "this encoder" section and the "older project" reference are gone |
| K-29 | `event.md` §2; `media_player.md` header/§3; `weather.md` §1; `binary_sensor.md` header | `DENIED_NFC_TYPES` → `NfcAccessEvent.allowed` / `NfcHistoryType` members; the media command table uses the **shipped `media.pyi` names** (`PLAY`, `PAUSE`, `volume_command`, `volume_step_command`, `accepts_absolute_volume`, `tts_command`, `favourite_command`, `bluetooth_command`, `presence_command`, `previous_command`, `next_command`, `RESET_BLUETOOTH_PAIRINGS`, `AudioZoneV2.*`) — the `controls/audio.md` §Commands verbs are described as "a `command_` verb prefix" without spelling the old names, and the disagreement is handed to the library's audio lane (library notes); `STREAM_NAMES` → `WeatherServer.state_name` / `actual_uuid` / `forecast_uuid`; `controls/security.md` → `controls/access-security.md` |
| K-30 | `event.md` §2 | an NFC history type outside the list has `allowed == False` — an unknown type is **never** reported as an allowed/denied guess; aligned with `access-security.md` ("unknown counts as denied") instead of the old neutral-event mapping |
| K-31 | `camera.md` §2 | stream URLs are built by `resolve_stream_url` (`SecuredDetails.resolve_stream_url(parts)` / `Intercom.resolve_stream_url`) — **no host template, no `dyndns.loxonecloud.com` literal**; the data-centre-domain adoption is cited to WP-F.12 §7.1 as a lane note |
| K-32 | `image.md` §3/§5 | the timezone source is `globalStates.miniserverTime` (the structure file *does* carry an offset source); `LC-F.12-5` (camera/image authorisation, library-owned) is cited where B.22 blocks on it |
| K-33 (O6) | `climate.md` §1.4 | **no override-duration option exists** — preset overrides take no `{until}` (the slot is an absolute 2009-epoch deadline, library `override_command(..., until=None)`); `fan_override_duration` stays and is *checked*: `setTimer`'s first argument is a plain duration in seconds (`F#3`), not a deadline. The `storage-layout.md` §1 row removal is G.10's |
| K-34 | `select.md` §Attributes; `alarm_control_panel.md` §5 | both cite `foundation.md` §8 as the whole shared-attribute answer ("all five attributes" and the `state_uuid` "not reproduced" carve-out are gone); the alarm platform drops only the legacy `platform` attribute, with the reason |
| K-37 | `climate.md` §1.3, §Needs evidence | the 0.5 step is the library's **[P] choice**, not "the documented step"; `F#32` is no longer cited for the offset sign (it is the schedule-preset check — the sentence says so); "below" → "above"; the offset sign of the *streamed* states got **its own LC: `LC-I.G11-1`** |
| K-38 | `sensor.md` §1/§10 (dB → `sound_pressure`/measurement); `sensor.md` §4 and `media_player.md` §2 (enum options are static, no option literally named `unknown`, unseen code → state `unknown`); `fan.md` §2/§4 (TURN_ON resolved one way: not advertised, no parallel turn_on rule — if `LC-R.5a-3` adds it, its rule is already written); `number.md` §2 (the library **clamps** continuous scales and sends unclamped when bounds are unknown; refusals are for enumerations — aioloxone `controls/inputs.md`, README §Arguments out of range); `climate.md` §2 (each HVAC mode's write mode named — see K-57 row); `light.md` §2.6 (`setBrightness/0` for off is [I] → library `LC-A.9-2`) |
| K-51 | `sensor.md` §8.1 | the health key set is **frozen in the integration's id module** (seeded once from `SysInfo.known_children`; `<key>` is the frozen module name, so no library or firmware rename can move a frozen id); `sys_info` is caller-initiated and the library never polls it (`spec/transport.md` §5.7) — **B.29 owns the poll timer** and its interval |
| K-53 (scene half) | `scene.md` §1, §2 | mood scenes are created only when the entry's `generate_scenes` option is on (users who had scenes off do not get them after takeover); the type-511 `-scene` id is a **new id** and cites `storage-layout.md` §3 — it must be registered there by the ids owner (G.10) before B.7 builds it |
| K-55 | `cover.md` §2/§4 | "`manualPosition` is the **Jalousie's** word; `moveToPosition` is the **Window's**" written down with the orientation rules; the awning wording is gone (no device class for kind 6, no invented "awning" word); the jitter call names both shapes: the module function `lamelle_command(position, jitter=None)` vs the method `Jalousie.lamelle_command(open_tilt_percent)` (no jitter parameter) — exactly as in `shading.pyi` |
| (K-57 context) | `climate.md` §2 | the heat/cool **write** targets are named per HVAC mode: `off` = −1, `heat` = `setOperatingMode/4`, `cool` = `5` (manual — the automatic codes keep following the schedule), `heat_cool` = 3, `auto` = the registered `climate_auto_mode` option; the choice is [I] → **`LC-I.G11-2`**; the read side never reads an instance's `mode` (library decodes from `OperationInstance.category`) |

## 2. Library name check (stub or spec line, at `aioloxone` `main`)

Shipped in the stubs (`docs/provenance/interface/aioloxone/…`, line at `main`):
`jalousie_auto_mode` / `jalousie_auto_command` / `JalousieAutoMode` /
`Jalousie.auto_state_uuid` / `auto_text_uuid` (`controls/shading.pyi:97-98`,
`:73-75`); `lcv2_mood_id` / `lcv2_is_on` / `OFF_MOOD_IDS` / `ALL_ON_MOOD_ID` /
`lcv2_mood_is_off` (`controls/lighting.pyi:11-20` — **typed `int` there while
`controls/lighting.md` §Mood ids says `str`: the specs follow the spec and mark
the rule pending lane**, K-9); `active_state_from_raw` / `ActiveState` /
`ActiveMode` / `CUSTOM_TEMPERATURE_FLAG` / `unpack_custom_temperature` /
`override_command` (`controls/climate.pyi:11,50,112-121`); `Ventilation.command_timer`
`:505`, `command_preset` `:506`, `command_automatic` `:507`,
`command_absence_min/max`/`command_presence_min/max` `:508-511`,
`ventilation_modes` / `ventilation_mode_name` / `ventilation_presets` /
`ventilation_timer_command` / `ventilation_auto_command` / `ventilation_speed` /
`VENTILATION_MANUAL_PROFILE` / `VentilationTimerState` (`__all__`,
`controls/climate.pyi:9`); `analog_value` `inputs.pyi:27`, `timed_switch_is_on`
`:44`, `text_input_command` `:29`; `NfcAccessEvent` (`:100`, `allowed :106`) and
`NfcHistoryType` (`:80`, incl. `allowed_external`), `nfc_access_events` `:108`
(`controls/security.pyi`); `PLAY` `:9`, `PAUSE` `:10`, `RESET_BLUETOOTH_PAIRINGS`
`:11`, `volume_command` `:38`, `volume_step_command` `:39`,
`accepts_absolute_volume` `:40`, `tts_command` `:41`, `favourite_command` `:42`,
`bluetooth_command` `:43`, `presence_command` `:44`, `previous_command` `:45`,
`next_command` `:46`, `AudioZoneV2` `:48`, `ZoneAvailability` (`controls/media.pyi`);
`WeatherServer` / `actual_uuid` / `forecast_uuid` / `state_name`
(`controls/weather.pyi:51-62`); `SecuredDetails.resolve_stream_url`
`intercom.pyi:32`, `Intercom.resolve_stream_url` `:66`,
`IntercomDeviceState.stream_url_from_address` `:86`, `parse_secured_details`
`:34`; `lamelle_command(position, jitter=None)` `shading.pyi:36` vs
`Jalousie.lamelle_command(open_tilt_percent)` `:95`; `SysInfo` / `SysInfoNode` /
`known_children` / `unknown_children` / `parse_sys_info`
(`controls/system.pyi:87-109`); `cover_kind`, `jalousie_position_command`,
`gate_position_command`, `window_open_command` (`shading.pyi:8`).

Spec-only, **pending lane** (rule in a library control spec, no stub member at
`main`): all irrigation names in `valve.md` (`controls/irrigation.md` §The
`select` base — no `controls/irrigation.pyi` exists); the mood-token *typing*
(`lcv2_mood_id → str`, `OFF_MOOD_IDS: frozenset[str]` — the stubs are still
`int`, no CG item, WP-F.12 §6); the typed connection-probe result type
(`spec/transport.md` §2 calls it public but no stub names it); `set_mood_token`
/ `LoxoneMoodPresetOption` members as cited by `select.md`/`scene.md`/
`binary_sensor.md`.

Names **deleted from the platform specs** (grep-clean): `DENIED_NFC_TYPES`,
`STREAM_NAMES`, the spelled media verbs (`command_play` …), `LOXONE_ERROR_VALUE`
(only `foundation.md` still carries it — G.10's), `SysInfo` as the *source of
frozen ids* (kept as the seed, now via the frozen module), the 112 threshold,
the integer-mood reading, `alarm/level`, the "this encoder" escaper,
`dyndns.loxonecloud.com`, `msInfo` as firmware source, the F.10 hand-offs.

## 3. LC changes (`LIVE-CHECKS.md`)

- **`LC-I.G11-1`** (new, non-blocking): economy offsets — is the *streamed*
  sign of `absentMinOffset`/`absentMaxOffset` like the documented deviation?
  Own LC for K-37 (`F#32` cannot answer it). Prefix per owner default O8.
- **`LC-I.G11-2`** (new, blocking for the write pass): do `setOperatingMode/4`
  and `/5` reproduce the app's heat/cool behaviour, and is 1/2 ever right?
- **`LC-R.5a-17` retired** into library `LC-F.12-1` (owner default O3): the
  entry's result line records the retirement and transfers the test plan;
  `valve.md` cites `LC-F.12-1` as the one id.
- No live check was run; nothing was observed; no hardware was contacted.

## 4. Hand-offs

### G.10 (foundation files — not editable here)

1. **`foundation.md` §6 (≈219-229, K-8):** the −1 error-sentinel rule and the
   `LOXONE_ERROR_VALUE` citation must go the same way the platform files did.
   **Until this lands, the package's own verification grep
   `DENIED_NFC_TYPES\|STREAM_NAMES\|command_play\|LOXONE_ERROR_VALUE` still hits
   `foundation.md:221`** — it is clean in every platform file; the hit is
   inside G.10's file, which this package is forbidden to edit.
2. `foundation.md` (K-19 foundation half): pin serial + `sw_version` sources —
   the platform half now says "probe `version` / probe `snr`" and the
   foundation line should cite the same single source.
3. `storage-layout.md` §1: drop the `climate_override_duration` row (O6);
   keep `fan_override_duration` (duration, not deadline).
4. `storage-layout.md` §3 "New ids": register the `-server_state` /
   `-client_state` pair (`media_player.md` §2) and confirm the `-scene`,
   `health_<key>`, `-link_`, `-unsupported` rows K-53/K-51 rely on
   (`scene.md` §2 and `sensor.md` §8.1 cite §3 for them).
5. `storage-layout.md` §3a: add the K-8 note (a taken-over −1 now reaches
   history and statistics where the legacy decoder hid it) — `sensor.md` §12
   points at it; and the F.9 rows K-22 lists (storage `Level` model, the
   TextInput "not continued" row, the never-pushed energy registers) that
   `sensor.md` §2.6's pointer needs.
6. `storage-layout.md` §1 `generate_scenes` description: covers **all** scene
   entities (moods and type 511) per `scene.md` §1.
7. Remaining verification greps inside G.10's files (deliberately untouched
   here): `WP-F.10` citations at `storage-layout.md:235/:244` and
   `README.md:79` (K-1: replace with the decision), and the fork/older-project
   wording at `storage-layout.md:68/:394` (K-40, owner-patch territory — the
   citation lint flags exactly these three lines).
8. K-36 (LC id collision, owner patch): **the platform side is done** (re-run
   commit below) — every `LC-F.7-2` and `LC-F.9-1…6` citation in the platform
   files now reads `LC-I.F7-2` / `LC-I.F9-1…6` (`LC-F.7-3` never appeared in a
   platform file; `LC-R.5a-*` citations do not collide and stand). Grep-clean:
   `LC-F.7`/`LC-F.9` hit zero platform files. Only the **filing** remains for
   the owner patch: `LC-I.F7-2/3` and `LC-I.F9-1…6` entries in
   `LIVE-CHECKS.md` from the `WP-F.7.md` §7 / `WP-F.9.md` §4 drafts, per
   `REVIEW-G.10.md` §6.

### B-lanes (from the platform side)

- B.9 (climate): `LC-I.G11-1`/`LC-I.G11-2` before shipping economy offsets /
  heat-cool writes.
- B.11 (ventilation): `sensor.md` §2.8 is the single reading inventory; build
  no parallel fan attributes.
- B.19 (text): pass raw text, no entity-side escaper (`text.md` §3).
- B.21 (media): the shipped `media.pyi` names only (`media_player.md` §3).
- B.22 (irrigation): blocked on `LC-F.12-1` + `LC-F.12-5`; irrigation names
  are pending lane.
- B.24/B.7 (valve/scene): one id `LC-F.12-1`; `-scene` needs §3 registration.
- B.29 (health): frozen health-key module + poll timer (`sensor.md` §8.1).

### Library notes (for the orchestrator; nothing edited upstream)

1. `controls/audio.md` §Commands still spells the media builders with a
   `command_` prefix where `controls/media.pyi` ships `PLAY`/`volume_command`/…
   — rename or annotate in the audio lane.
2. `controls/lighting.md`'s mood-token change (`lcv2_mood_id → str`,
   `OFF_MOOD_IDS: frozenset[str]`) has **no CG item** and contradicts
   `lighting.pyi` (`int`): a pin-breaking change without a gate entry
   (WP-F.12 §6 lists it as a change, K-9).
3. The typed connection-probe result is "public" in `transport.md` §2 but
   unnamed in any stub — the sensor §8 rule needs the name before B.29
   (gate request, K-19).
4. `controls/irrigation.md` carries a full lane spec while no
   `controls/irrigation.pyi` exists — every valve name is pending lane.

## 5. Verification

- `grep -n 'F\.10' docs/spec/entities/*.md` → only `README.md:79`,
  `storage-layout.md:235`, `storage-layout.md:244` — all G.10 files
  ("nothing outside G.10's files": **met**).
- sentinel grep → only `foundation.md:221` (G.10's file, hand-off 1; every
  platform file clean).
- `` grep -n "\`mode\` state" select.md cover.md `` → two hits, both "never
  read" — **met**.
- `grep -niE 'f[o]rk|older project' docs/spec/entities/*.md` → only
  `storage-layout.md:68/:394` (G.10; K-40) — platform files **met**.
- `citations.py docs/spec --report-only` (script at library `main`, run with
  `uv run --no-sync python`): **3 hits, all in `storage-layout.md`** (17
  `pyloxone`, 68/394 `fork` — the K-40 lines above). Baseline was 7 hits with
  4 in `lock.md`/`valve.md`, now gone.
- `uv run prek run --all-files` → **all 16 hooks passed** (ruff, format,
  mypy --strict, gitleaks, protected files, agent files, fast pytest subset).
- `uv run pytest` was **not** run: this package changes no code and no tests
  (the prompt's verification list does not include it; the prek fast subset,
  which collects and runs the unit tests, passed).

## 6. Re-run (2026-11-03, `REVIEW-G.11.md` pass-1 repair)

Findings 1–4 fixed on top of `96b8ea8`; nothing else touched (the library
spot-check table stands per the review):

1. **LC-rename hand-off carried (finding 1).** All live citations of the
   colliding, unfiled integration ids renamed in the four platform files that
   carry them: `LC-F.7-2` → `LC-I.F7-2`, `LC-F.9-1…6` → `LC-I.F9-1…6`
   (`LC-F.7-3` appears only in `services-and-events.md`, G.10's — untouched).
   Per-file counts (occurrences, `grep -o`): `sensor.md` 13, `binary_sensor.md`
   5, `media_player.md` 2, `alarm_control_panel.md` 1 — **21 total** (the
   review's census said 22; a `grep -ow` census over the four files counts 21
   and its line list is exactly these 21). The four G.10-owned files still
   carry the old ids — hand-off #8 now says the platform side is done and only
   the owner-patch filing remains. Post-rename grep:
   `grep -rn 'LC-F\.7\|LC-F\.9' docs/spec/entities/*.md` hits only
   `foundation.md` (4 lines), `README.md` (3), `services-and-events.md` (3),
   `storage-layout.md` (6) — zero in the 19 platform files.
2. **`presence_to_occupancy` dangling reference removed (finding 2).**
   `binary_sensor.md` §3 now states the refusal as the decision: under the
   sticky-columns rule of the merged `storage-layout.md` §3a (owner decision
   Q5) the move was refused, the `binary_sensor.presence_to_occupancy` row was
   removed and the exception retired by the ids owner — no citation of a row
   that no longer exists. The `LC-F.7-2` at the end of the paragraph went to
   `LC-I.F7-2` with the rename.
3. **Sentinel wording softened (finding 3).** `sensor.md` §1 now says the old
   error sentinel *is retired by* `controls/inputs.md` with the interface
   regeneration pending the library's WP-F.12 public-API row — the shipped
   interface file still exports the sentinel and `analog_value` still maps −1
   to "no reading" until that row lands (same wording class as
   `REVIEW-G.10.md` §3.1). The constant's name stays out of platform files, so
   the package's sentinel grep still passes.
4. **`**Why it matters:**` lines added (finding 4)** to `LC-I.G11-1` and
   `LC-I.G11-2` in `LIVE-CHECKS.md`, sibling style, so the owner's filing pass
   can copy the entries verbatim.

Verification re-run: `grep 'F\.10'` unchanged (G.10's three lines only);
sentinel grep unchanged (`foundation.md` only); `` "`mode` state" `` two
"never read" hits; fork grep unchanged (G.10's two lines);
`LC-F\.7|LC-F\.9` zero in platform files (above);
`uv run --frozen prek run --all-files` all hooks green. `citations.py` not
re-run: the script lives in `~/github/aioloxone` and this session's sandbox
denies that path; the re-run touched no cited path (library-doc citations
unchanged).
