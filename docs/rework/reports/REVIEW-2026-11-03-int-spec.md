# Review 2026-11-03: specs and work plan after WP-F.6…F.9 (ha-loxone-miniserver)

Integration `main` = `e9f551c`; library `main` = `2ad4fd0` (read via `git -C ~/github/aioloxone show main:<path>`).
Prefixes: `E/` = `docs/spec/entities/`, `P/` = `docs/rework/prompts/`, `Q/` = `docs/rework/queue/`,
`SK/` = `.agents/skills/`, `LIB/` = library `docs/`. HA core checked in the 2026.10.4 venv.

| Severity | Count |
|---|---|
| blocking | 5 |
| major | 35 |
| minor | 18 |

## 0. Status of the E-findings assigned to F.6–F.9

Fixed in substance (verified at the cited lines): E-1, E-2, E-3, E-4, E-5, E-10 (decision), E-11, E-13, E-14, E-16, E-17,
E-18, E-21 (foundation), E-24, E-25, E-26, E-28, E-31 (as worded, but see K-8), E-33 (F.7 part), E-37, E-40, E-44,
E-45, E-48, E-49 (spec), E-50, E-51, E-53, E-54, E-56, E-57, E-58, E-59, E-60 (spec), E-61, E-64, E-65, E-66, E-67,
E-69, E-70, E-73, E-75…E-86, E-88, E-89, E-95 (README half).

Partial or reopened:

| E | Status | Residual → K |
|---|---|---|
| E-6 | partial | README §4.6 still points `L=` at the shared library checkout → K-39 |
| E-15 | partial | rationale false; skill contradicts; B.3 still builds the MAC → K-18 |
| E-19 | partial | id table not final → K-2 |
| E-21 | partial | drift in select/alarm/foundation → K-34 |
| E-22 | partial | §3a wrong row, missing F.9 rows → K-22 |
| E-23 | partial | carried keys unnamed; scene gating; skill → K-53, K-45 |
| E-32 | partial | text.md still specs its own escaper → K-28 |
| E-41 | partial | `activeMoods` missing-vs-empty contradicts library → K-11 |
| E-42 | **regressed** | mood ids int vs library text tokens → K-9 |
| E-52 | **regressed** | sun-automation `mode` vs library `autoActive` → K-4 |
| E-62 | partial | `activeMode` ≥112 split vs library 0x10 flag → K-10 |
| E-63 | partial | "documented 0.5 step"; F#32 mis-cited → K-37 |
| E-68 | partial | fan/sensor ownership loop → K-26 |
| E-72 | partial | irrigation LC and header stale → K-27 |
| E-74 | partial | locked-control error type not in foundation §5 → K-35 |
| E-87 | partial | timezone source and LC-F.12-5 not cited → K-32 |
| E-90 | partial | ARMING rule differs from B.20 → K-56 |

## 1. Findings

### K-1 · blocking · spec edits are delegated to a package that may not edit specs
- **Where:**
  - E/storage-layout.md:235 and :244 ("WP-F.10 merges the final list", "through the WP-F.10 alignment");
  - E/scene.md:52;
  - E/button.md:32;
  - E/climate.md:163;
  - E/fan.md:43;
  - E/binary_sensor.md:124-125;
  - E/README.md:79 ("WP-F.10 restates this line").
- **Evidence:** P/WP-F.10:178 says "Change prompts only; do not edit specs."
- **Problem:** nobody owns the id registry, option rows and counts that the platform packages are blocked on.
- **Fix:** a spec-team package (G.10) applies every hand-off. Every "F.10" reference in the specs is replaced by the decision itself.

### K-2 · blocking · the new-id table in storage-layout §3 is not final
- **Where:**
  - E/storage-layout.md:225 still registers `<uuidAction>-locked`, which E/binary_sensor.md:117-125 drops.
  - These ids are missing: `<uuidAction>/confirm` (E/button.md:21), `<uuidAction>-scene` (E/scene.md:52), `<uuidAction>-server_state` and `-client_state` (E/media_player.md:21, :73-74).
  - :238-239 says the type-511 scene "got **no** row and is therefore not specced", which contradicts scene.md.
- **Why it matters:** foundation.md:30-33 forbids building on an unregistered id, and B.5 must pre-register the full list (E-20). As written, B.5 registers a dropped id and B.7, B.15 and B.21 are blocked.
- **Fix (G.10):**
  - add the four rows;
  - delete `-locked`;
  - rewrite :232-244;
  - in the B.5 suffix test, key the frozen intercom `/mute` and the smoke-alarm `/mute` by (suffix, control type) (:171 vs :222).

### K-3 · blocking · no defined way for an entity to receive its initial value; depends on CG-F12-1
- **Where:** E/foundation.md:145-153 ("subscribes … on attach", "Unknown until reported").
- **Evidence:**
  - LIB/contract.md §Lifecycle: `connect()` already sends `enablebinstatusupdate`, and the first CONNECTED comes only after the initial tables.
  - So entities that subscribe after `connect()` miss the initial table. Rarely-changing states stay `unknown`.
  - The split `connect()` → `start_updates()` is CG-F12-1 (LIB/spec/transport.md §3.7; WP-F.12.md:145, :168-174). It is not in contract.md or `contract.pyi` (no `start_updates`).
  - SK/ha-integration-dev/reference/patterns.md:23-29 has the single-phase order.
- **Fix:**
  - foundation §3 states the order: `connect()` → hub device → forward platforms → `start_updates()`, tagged "depends on CG-F12-1".
  - Fallback until the gate: seed each entity on attach from `snapshot()`.
  - Library question: does the caller still run `run()` after `start_updates()`?

### K-4 · blocking · sun-automation state read from `mode`, which the library forbids
- **Where:** E/select.md:80-87 ("State source: the control's `mode` state … `autoActive` … never this select's source"); E/cover.md:144.
- **Evidence:** LIB/spec/controls/shading.md:47-48: the sun-automation state is `autoActive`; `mode` is "**not decoded** … that reading is fiction and must not return".
- **Fix:** read the state behind `Jalousie.auto_state_uuid`, decoded with `jalousie_auto_mode` / `JalousieAutoMode`. Delete `mode` from both files. `autoActive` stops being a separate cover attribute, or is documented as the same value.

### K-5 · major · the gates disagree on when F.10 must merge
- **Where:** P/README.md:214-215 and Q/QUEUE.md:91 say "before wave 8: … WP-F.10". Q/F-QUEUE.md:7, :21 and P/WP-F.10:8 say before B.3.
- **Problem:** B.3–B.5 (waves 6 and 7) would run on unaligned prompts: MAC connection, old attributes, old `PARALLEL_UPDATES`, no `areas` step.
- **Fix (G.12):** gate wave 6 on G.13, and wave 8 on G.14.

### K-6 · blocking · B.3 is built on library names that do not exist
- **Where:** P/WP-B.3:7 (`aioloxone.MiniserverClient`, `aioloxone.testing.FakeMiniserver` as the harness), :98-101, :124-128, :167-197.
- **Evidence:**
  - No `MiniserverClient` exists in any `.pyi`; the contract type is `MiniserverSession` (`contract.pyi:152`).
  - No construction name is specified (contract §Lifecycle "defined by A.6").
  - `MiniserverHarness` / `run_harness` / `miniserver_harness` exist only in LIB/spec/testing.md:263-279, owned by the R.3 `testing` lane, and are not exported by `testing/__init__.pyi`.
  - testing.md also reserves `fake_miniserver*` and forbids the consumer names `feed` (as broadcast), `sent_commands`, `drop_connection` and `stall_connection`.
  - Those names are used in B.3–B.5, B.10, B.14, B.16, B.25, B.27, C.1–C.3 and C.7.
- **Fix:** G.13 and G.14 switch to the testing.md §8.4 names, marked "pending gate". B.3 depends on the testing lane and CG-F12-1. Library question: name the session constructor.

### K-7 · major · "aioloxone WP-F.12 merged" is not a sufficient gate
- **Where:** Q/QUEUE.md:91; P/WP-B.20:7, B.22:7, B.25:7, B.28:7, B.29:7, C.6:7.
- **Evidence:** WP-F.12.md:10 says 11 gate items, "**none applied**". There is no code for `start_updates`, `fetch_file`, `sys_info`, `https_status`, `token_rights`, `structure_store` or `aioloxone.redaction` at library main.
- **Fix:** each package names its CG-F12 items and their implementing lane in "Depends on":
  - B.3: CG-F12-1;
  - B.20 and B.28: CG-F12-2;
  - B.22: CG-F12-3 and LC-F.12-5;
  - B.29: CG-F12-3, -4, -5, -6 and -9;
  - B.25: CG-F12-7 and LC-F.12-4;
  - B.16/C.6: CG-F12-8.
  The QUEUE gate becomes "named CG items applied to contract.md and implemented on library main".

### K-8 · major · the −1 "no value" rule rests on a retired library rule
- **Where:** E/foundation.md:219-229; E/sensor.md:32-35, :123-124, :629; E/switch.md:38-39.
- **Evidence:**
  - LIB/spec/controls/inputs.md:26-38: "−1 on an analog value is a reading, not 'no reading'"; `LOXONE_ERROR_VALUE` leaves the public surface (WP-F.12.md:427).
  - The stubs still export it, so the integration's behaviour would flip when the pin moves.
  - LC-F.7-1 duplicates library LC-F.10-4.
- **Fix:** the generic decoder has no marker; cite only `analog_value`. Per-state sentinels stay in their own tables. Retire LC-F.7-1 in favour of LC-F.10-4. Add a §3a takeover note: −1 now enters statistics.

### K-9 · major · mood ids typed as integers
- **Where:** E/light.md:88-99 ("reads the list as **integers** … `\"7\"` as 7", off set `{0, 778}`).
- **Evidence:** LIB/spec/controls/lighting.md:34-104: `lcv2_mood_id -> str`, `OFF_MOOD_IDS = {"0","778"}`, `ALL_ON_MOOD_ID = "777"`, LC-F.12-3. The breaking change has no CG item (WP-F.12.md:424).
- **Fix:** treat mood ids as opaque library tokens; build `<uuidAction>-<mood>` scene ids from the library's normalised text. Flag the pin dependency.

### K-10 · major · `activeMode` decode split
- **Where:** E/climate.md:79-86 ("at or above 112 it is a packed custom temperature").
- **Evidence:** LIB/spec/controls/climate.md:18, :43-52 decode on `raw & 0x10`, and the ≥112 split "is deleted".
- **Fix:** delegate to `active_state_from_raw` / `unpack_custom_temperature`; delete the threshold.

### K-11 · major · `activeMoods` missing vs empty
- **Where:** E/light.md:101-112.
- **Evidence:** LIB lighting.md:122-131 treats `[]` and missing alike, then falls through to circuits, then master, then unknown.
- **Fix:** use the library's `lcv2_is_on(...)` order and drop the "missing → unknown" rule.

### K-12 · major (data loss) · the device-collision branch deletes the legacy device
- **Where:** P/WP-C.3:182-184 ("a device identifier already claimed → entities re-pointed, legacy device removed"); SK/takeover-migration/reference/algorithm.md:50-52. E/storage-layout.md:362 covers only the clean rewrite.
- **Problem:** removing the legacy device loses its device id, area, `name_by_user`, labels and every device trigger or condition. This contradicts storage-layout §2/§4 ("device id, area, labels … survive") and the entity rule beside it ("the legacy record wins").
- **Fix (G.10, then C.3):** the legacy device wins. Move the fresh device's entities onto it, remove the fresh device, then rewrite the legacy one. The snapshot records each device's full identifier set.

### K-13 · major · `loxone_send` / `loxone_send_secured` listeners are not gated
- **Where:** E/services-and-events.md:136-142.
- **Evidence:**
  - The listener is registered "per entry while no `loxone` entry is loaded", with no `legacy_compat` gate.
  - That contradicts :67-68 ("fresh entries never see the shim").
  - It bypasses §1's admin-only rule and the command-list validation (:21-35).
  - With two entries, a uuid present in both is sent to both Miniservers.
- **Fix:** listen only while `legacy_compat` is on; resolve the uuid to one entry; apply the same validation.

### K-14 · major · compat events carry the new entry id
- **Where:** E/services-and-events.md:90 (`entry_id` "the config entry owning the connection (legacy automations filter on it)"), :121.
- **Problem:** the shim fires from the new entry, so every legacy `entry_id` filter silently stops matching.
- **Fix:** while `legacy_compat` is on, send the legacy entry id recorded in the takeover data. Add this to LC-F.7-3.

### K-15 · major · runtime auth failure raises from a callback
- **Where:** E/services-and-events.md:172-175.
- **Evidence:** HA acts on `ConfigEntryAuthFailed` only when it is raised from setup or a coordinator update. An `AuthRequired` / `ConnectionChanged(AUTH_REQUIRED)` arrives in a session callback (contract.md lifecycle).
- **Fix:** setup raises `ConfigEntryAuthFailed`; at runtime call `entry.async_start_reauth(hass)` and mark the entities unavailable.

### K-16 · major · `suggested_area` defeats the `areas` option and the area record
- **Where:** E/foundation.md:64-65 vs :90-114.
- **Evidence:** `DeviceRegistry.async_get_or_create` creates the area from `suggested_area` unconditionally (`helpers/device_registry.py` ≈2520-2530), so areas are created even when `areas` is off. The integration also never records that it applied the area, so §1.4 treats every fresh device as owner-placed.
- **Fix:** never pass `suggested_area`. Set `area_id` through `async_update_device` under the option, and write the "last applied" record.

### K-17 · major (data loss) · stale cleanup runs before takeover review
- **Where:** E/foundation.md:81-87 (remove on setup when the uuid appears nowhere) vs SK/takeover-migration/reference/algorithm.md:63-64 ("not continued … not deleted; the user decides").
- **Problem:** the first setup after adoption deletes moved entities of controls already removed in Loxone Config, with their aliases, labels and voice exposure.
- **Fix:** skip registry entries moved by the takeover until `takeover_review` is resolved, and state the order of adoption and cleanup.

### K-18 · major · the hub MAC decision rests on a false premise and is contradicted
- **Where:** E/foundation.md:49-56.
- **Evidence:**
  - Line 54 says "a DHCP-discovered entry gets its MAC connection from Home Assistant's own discovery update". HA's dhcp component only reads device connections (`components/dhcp/__init__.py` ≈237-246); nothing writes one.
  - The serial is the MAC, so the "router MAC" risk does not apply to a serial-derived MAC.
  - :56 names the wrong skill. SK/ha-integration-dev/SKILL.md:74 says "MAC `connections`".
  - P/WP-B.3:143-144 and :218 build and test the MAC.
- **Fix:** correct the rationale and re-ask owner question Q2 (default: still no MAC, or a serial-derived MAC). Align the skill (owner patch) and B.3.

### K-19 · major · serial and firmware sources are not pinned
- **Where:** E/foundation.md:73 (`sw_version` "normalised firmware string", no source); E/sensor.md:561-565 (`softwareVersion` from msInfo [D]); E/storage-layout.md:18 (unique id = `snr`).
- **Evidence:**
  - LIB/spec/structure.md:150-158: msInfo "contains no version".
  - LIB/spec/transport.md:245-248: firmware comes from the probe. The typed probe result is "public" but unnamed in any `.pyi`, and no CG item covers it.
  - There are two serial sources: probe `snr` and `MsInfo.serial_nr`.
- **Fix:** pin the source and the exact spelling (normalised form) of both the serial and the firmware version. Correct sensor.md §8. Add a library gate request for the probe-result name.

### K-20 · major · the credential state lists disagree
- **Where:**
  - E/services-and-events.md:94-96 lists three names;
  - E/storage-layout.md:381 lists four;
  - SK/takeover-migration/SKILL.md:102 lists three;
  - SK/ha-integration-dev/reference/patterns.md:173-174 `TO_REDACT` omits `lastid` and `nfcLearnResult`.
- **Evidence:** LIB/spec/structure.md:796-800 SR-7.1 has five names; contract guarantee 5 lists three until CG-F12-8 lands; `nfcLearnResult` is redacted element by element (:819-833).
- **Fix:** one list in foundation, citing SR-7.1 and flagging CG-F12-8. The shim drops all five. Diagnostics use the library redaction (CG-F12-9), never a hand list.

### K-21 · major · the firmware floor contradicts itself
- **Where:** E/services-and-events.md:169 (`firmware_unsupported` from the library signal).
- **Evidence:** `MINIMUM_SUPPORTED_FIRMWARE` is `(7,0,0)` at main against the `auth.md` §4.9 floor of 10.2 (WP-F.12.md:361, :428), and the contract does not name the check (CG-F12-6). Firmware 7.0–10.1 would end in a reauth loop instead of the repair.
- **Fix:** flag CG-F12-6. Require a 10.2 pre-connect check in the flow and in setup until the library fixes its value.

### K-22 · major · the §3a parity oracle is wrong in places
- **Where:**
  - E/storage-layout.md:338 says doorbell/NFC/tracker/alarm-level/notification are `event`. The doorbell is `/bell`; NFC, tracker and level are new ids; the legacy NFC and tracker `<uuidAction>` entities are **sensors** (E/sensor.md:400-415, :455).
  - :345 `binary_sensor.presence_to_occupancy` should be deleted (E/binary_sensor.md:76-77 refuses the move).
  - :336 and :348 imply a declared exception can move a `switch` to a `button`; a domain change cannot be moved.
  - F.9's requested rows are missing: the storage `Level` model (`sensor.storage_level_model`), the TextInput sensor "not continued", and the never-pushed energy registers. E/sensor.md:283-286 points at a list that does not exist.
- **Fix (G.10):** correct the rows, add the missing ones, and state "untagged [I] rows never reject until the LC-F.7-2 dump".

### K-23 · major · three legacy service names have no defined target
- **Where:**
  - E/services-and-events.md:17-18 (`sync_areas` "owns no service", `reload` "no service");
  - P/WP-B.28:57-58 and :102-105, and P/WP-C.6:95-102 alias `reload` to `homeassistant.reload_config_entry`;
  - SK/takeover-migration/reference/algorithm.md:93-98 forwards to `loxone_miniserver.<svc>`, which does not exist;
  - `refresh_token` is handled in P/WP-C.5:99 and P/WP-C.6:81 but is absent from the spec (C.5:39-40 says the spec list is exhaustive).
- **Fix:** specify each alias. `reload` → reload the entry; `sync_areas` → run the area pass, honouring the legacy `create_areas` field; `refresh_token` → no-op plus scanner finding, or listed as "replaced".

### K-24 · major · "triggers survive" overclaims
- **Where:** E/foundation.md:43-44; E/storage-layout.md:362.
- **Problem:** device automations with `domain: loxone` resolve the legacy integration's trigger module and break even though the device id survives. Only entity-domain device automations survive (the scanner already looks for `domain: loxone`, algorithm.md:118).
- **Fix:** reword, and make `domain: loxone` device automations explicit scanner findings.

### K-25 · major · `PARALLEL_UPDATES` rationale is wrong
- **Where:** E/foundation.md:137-143.
- **Evidence:** the platform semaphore also wraps entity service calls (`helpers/service.py` → `entity.async_request_call`). `PARALLEL_UPDATES = 1` serialises commands, so a 30-light scene off runs 30 × (reply + read-back) one after another. §4 never mentions read-back.
- **Fix:** correct the text and decide deliberately (keep 1 and document the latency, or 0 and rely on the library queue). Owner question.

### K-26 · major · ventilation readings: ownership loop
- **Where:** E/fan.md:104-123 vs E/sensor.md:332-352.
- **Problem:**
  - fan.md makes every reading (`controlInfo`, `overwriteUntil`, `ventReason`, mode, limits) a diagnostic sensor "owned by sensor.md".
  - sensor.md §2.8 lacks those rows and keeps `speed` ("one of the two must go").
  - sensor.md says `controlInfo` belongs to fan.md, and still says fan.md uses `alarm/level`.
  - fan.md:8-9 calls presence a sensor; it is a binary_sensor.
- **Fix (G.11):** one table in sensor.md §2.8 (B.11) with flags; drop `speed` or the attribute; delete the stale text.

### K-27 · major · valve spec stale against the library irrigation spec
- **Where:** E/valve.md:7-12 ("does not exist at library main yet"), :57-62, :128 (LC-R.5a-17 "the one id"), `select/{z+1}` written as a fixed rule.
- **Evidence:** LIB/spec/controls/irrigation.md:58, :77-99: LC-F.12-1 is "the one id"; the segment comes from `irrigation_select_segment` / `command_select` [I].
- **Fix:** cite the library names, choose one LC id (owner), delete the stale header.

### K-28 · major · text.md specifies its own escaper
- **Where:** E/text.md:43-68 ("this encoder"); :61-62 cites "the older project".
- **Evidence:** E/foundation.md:176-183 says argument encoding is the library's; the library builder is `text_input_command` (LIB inputs.md §TextInput). B.19 would double-encode.
- **Fix:** "the entity passes raw text; the library escapes (LC-A.9-5)". Remove the legacy reference.

### K-29 · major · spec cites library names that do not exist
- **Where and fix:**
  - E/event.md:110 `DENIED_NFC_TYPES` (exists nowhere) → `NfcAccessEvent.allowed` / `NfcHistoryType`.
  - E/media_player.md:92-101 `command_play`/`command_pause`/`command_volume`/… → the `media.pyi` names: `PLAY`, `PAUSE`, `volume_command`, `volume_step_command`, `accepts_absolute_volume`, `tts_command`, `favourite_command`, `previous_command`, `next_command`, `bluetooth_command`, `AudioZoneV2.*`.
  - E/weather.md `STREAM_NAMES` (not in `__all__`) → `WeatherServer.state_name` / `actual_uuid` / `forecast_uuid`.
  - E/binary_sensor.md:7 `controls/security.md` → `controls/access-security.md`.

### K-30 · minor · unknown NFC type
- **Where:** E/event.md:120-127 maps an unknown type to a neutral `access` event.
- **Evidence:** LIB access-security.md:132 says an unknown type "counts as denied".
- **Fix:** align, or state the deliberate difference.

### K-31 · minor · camera host template
- **Where:** E/camera.md:51-55 hard-codes `dyndns.loxonecloud.com`.
- **Evidence:** WP-F.12.md §7.1 adopts the data-centre domain.
- **Fix:** "built by `resolve_stream_url`", with no template.

### K-32 · minor · image timezone source
- **Where:** E/image.md:54-58 says the zone is not in the structure file.
- **Evidence:** WP-F.12.md §7.2 names `globalStates.miniserverTime`; LC-F.12-5 (camimage auth) is not cited.
- **Fix:** cite both.

### K-33 · major · `climate_override_duration` has no coherent consumer
- **Where:** E/storage-layout.md:113 (consumed by the comfort-override switch); E/switch.md:64-66 (`override/{id}` without until); E/climate.md:155-163 (presets take no until).
- **Evidence:** LIB climate.md:26-28: `{until}` is an absolute 2009-epoch time, not a duration.
- **Fix:** name the one consumer and the conversion, or drop the option. Same check for `fan_override_duration` (that one is a duration, F#3).

### K-34 · minor · shared-attribute drift
- **Where:** E/select.md:129 ("all five attributes"); E/alarm_control_panel.md:168-170 (`state_uuid` "not reproduced"); E/foundation.md:199 ("only `locked: false`") vs :299 ("no platform may drop one of the eight").
- **Fix:** one statement of the set, cited everywhere.

### K-35 · minor · locked-control error type missing from foundation §5
- **Where:** E/foundation.md:185-201.
- **Evidence:** LIB/contract.md:171 maps `LoxoneLockedError` to `ServiceValidationError`; patterns.md:100-102 catches the parent `LoxoneCommandError` first.
- **Fix:** state the type and the `except` order; also add the single device-name rule E-74 handed over.

### K-36 · major · integration LC ids are unfiled and collide with library ids
- **Where:** LC-F.7-1/2/3 (cited 25× across E/), LC-F.9-1…6 (E/media_player.md:139, E/sensor.md:265/:319/:355/:481, E/binary_sensor.md:116).
- **Problem:**
  - None of these is in `$R/LIVE-CHECKS.md` (README:16 promises an entry for every [I]).
  - The library has LC-F.7-1/2/3, LC-F.8-1 and LC-F.9-1 with other meanings.
  - LC-F.7-2 gates the whole parity chain.
- **Fix:** an owner patch files them with an unambiguous prefix (e.g. `LC-I.F7-1`), and the specs are rewritten to match.

### K-37 · minor · climate step and offset wording
- **Where:** E/climate.md:111-112 ("floored at the documented 0.5 step") contradicts LIB climate.md:113 (a library [P] choice); :113 and :269 cite F#32 for the offset sign, but F#32 is the Schedule-preset check; :200 says "below" for a mapping that is above.
- **Fix:** correct the wording and give the offset sign its own LC.

### K-38 · minor · HA nits in the platform specs
- E/sensor.md:53: "dB, no class" → `SOUND_PRESSURE` accepts dB with `measurement`.
- E/media_player.md:68-69 and E/sensor.md:395-396: an enum option literally named `unknown` → use None and keep the option list static.
- E/fan.md:85-86 vs :97-100: TURN_ON is not advertised, yet turn_on behaviour is specified.
- E/number.md:66-68: "the library refuses out-of-range" → the library clamps (LIB inputs.md:142-146).
- E/climate.md:37-46, :55: say which operating mode each heat/cool write sends.
- E/light.md:159-161: `setBrightness/0` tagged [D] → library [I] LC-A.9-2.

### K-39 · major · library pin drift (E-6 residual)
- **Where:**
  - P/README.md:359 `L=~/github/aioloxone/src` with `PYTHONPATH=$L:.` (the WIP checkout);
  - every RUN card's HA-matrix line uses it (Q/RUN-B.6.md:95);
  - Q/RUN-C.10.md:69 has no pin and uses a below-floor venv with a legacy-named cache path;
  - the RUN cards' `git worktree add … || true` silently keeps a stale `~/github/wt/aioloxone-main` (currently cdcfdce ≠ main). The rev-parse assert then fails, with no recovery step.
  - Q/RUN-B.6 also runs `uv lock && uv sync` before `uv sync --locked`, so the check validates the rewritten lock, not the committed one.
- **Fix:**
  - README §4.6 uses `~/github/wt/aioloxone-main/src`;
  - the cards run `git -C ~/github/wt/aioloxone-main checkout --detach main`;
  - RUN-C.10 gets a pin;
  - the lock check runs `uv sync --locked` before any relock.

### K-40 · major · clean-room wording still in specs, README, prompts
- **Specs:** E/storage-layout.md:68 and :394 (the forked-from phrasing), :336 ("upstream install"); E/lock.md:5 and :64; E/valve.md:4 and :134 ("legacy f…"); E/README.md:51 ("ported from the legacy project's live-check log").
- **README:** P/README.md:10-11 links a review tree that exists only in the legacy project; P/README.md:317 globs the private notes folder, which contains analyses of the legacy code. Name the allowed files instead.
- **Prompts:**
  - The standard clean-room paragraph names the legacy checkout path and package glob in nearly every B and C prompt (`grep -liE 'f[o]rk|py[l]oxone|jo[d]ehli|d26[6]d8e'` hits all B.1–B.30 and C.1–C.10 except C.8, plus RUN-C.8/C.10).
  - The C.8 prompt's file name carries a forbidden word (also Q/QUEUE.md:81, Q/RUN-C.8.md:51, P/README.md:105).
  - C.10:5, 19, 67, 75, 80-98 and 127 carry forbidden words throughout.
- **Fix:**
  - clean-room paragraph → "the legacy checkout listed in AGENTS.md (guarded)";
  - rename C.8's file to `WP-C.8-legacy-bridge-1.2.0.md`;
  - the owner decides whether C.10 (announcements to named people) is excepted;
  - otherwise use the wording "the legacy integration" / "its original author".

### K-41 · major · README §2 contradicts E-20 and the pre-wire plan
- **Where:**
  - P/README.md:179 tells WPs to "add one line each to `NEW_SUFFIXES`";
  - :176 says "no `scene.txt`" although the oracle now has mood scenes;
  - README promises B.5 pre-wires `unsupported.SCHEMAS` and `value_links.SCHEMAS`, but P/WP-B.5:177 pre-wires only energy and health;
  - the names differ: `SCHEMAS` (B.5:177, README:178) vs `SENSOR_SCHEMAS` (P/WP-B.11:8, B.12:98/102).
  - B.21's two diagnostic sensors have no `sensor.py` hook.
- **Fix:** B.5 is the sole `NEW_SUFFIXES` owner and pre-wires every module (energy, health, unsupported, value_links, media diagnostics) under one name.

### K-42 · major · queue order: same-wave dependencies and contradictory parallel lines
- **Same-wave dependencies:**
  - C.7 (wave 11) depends on B.30 (wave 11) (P/WP-C.7:7);
  - C.10 depends on C.8, both wave 12;
  - C.9 (wave 10) reads C.4–C.6 (wave 10);
  - B.13 depends on B.12, both wave 8.
- **"Runs in parallel with" lines that contradict QUEUE:** B.30:8, C.2:8, C.3:8, C.7:8, C.8:8, C.9:8, B.27:8, and B.4:8 vs B.5:8 (both write `const.py`).
- **No cycles:** none exist, before or after the recommended edges.
- **Fix (G.12 and G.13/G.14):** split waves 11 and 12 (11a B.30, 11b C.7; 12a C.8, 12b C.10); C.9 moves to 11 or makes its input soft; sync the headers.

### K-43 · major · file-ownership clashes
- `const.py`: B.4 ∥ B.5.
- `takeover/shims.py`: C.4 (stubs) and C.6 (implementation), both wave 10.
- `takeover/adopt.py`: C.4:134 and C.6:127-128 edit C.3's module.
- `strings/en/takeover.json`: C.4:146 and C.5:133.
- `options_flow.py`: B.26 (9a) and C.6 (10) add steps, while E/storage-layout.md:106-108 says "each form step belongs to B.4".
- `sensor.py`: B.21 vs B.11 in wave 8.
- `docs/integration.md`: nine packages across waves 8 and 9a, with no append rule.
- **Fix:** B.4 creates every option key and step up front; C.6 owns `shims.py`; C.4 uses `takeover/issues.py`; strings go in per-package fragments; add an append rule for `docs/integration.md`.

### K-44 · minor · F.10's verification greps are wrong
- **Where:** P/WP-F.10:184-185.
- **Problem:**
  - `\.py:[0-9]+` matches the allowed HA core citations (C.1–C.7);
  - the count grep misses "(2 records)", "(1 record)", "15 energy records", "domain `cover`: 4";
  - no pattern covers "upstream" or `#NNN` issue numbers (B.3:44, :207; B.13:126; B.22:30; B.27:24-25; C.5:99).
- **Fix:** use the patterns in G.13/G.14.

### K-45 · major · agent skills contradict the specs (agents read them first)
- **takeover-migration:** SKILL.md:25-26 and :57 copy credentials only (no options carry-over); algorithm.md:50-52 has the collision branch of K-12; algorithm.md:93-98 has the aliases of K-23.
- **ha-integration-dev:** SKILL.md:74 has the MAC; reference/patterns.md:11-21, :45 and :177 use `aioloxone.Miniserver`, top-level `aioloxone.Control` and `client.diagnostics()` (none exist); :78 has the callback `(uuid, value)` where the contract passes one `StateValue` (`contract.pyi:162`); :108 claims a timeout is a `LoxoneCommandError`, but `LoxoneTimeoutError` is a `LoxoneConnectionError` (`errors.pyi:12`); :173-174 `TO_REDACT` (K-20).
- **Fix:** owner patches (G.12).

### K-46 · major · re-key lists are incomplete
- **Where:** P/WP-C.4:97-102 ("the three diagnostic unique ids", four listed); SK/takeover-migration/SKILL.md:74-76; SK/ha-integration-dev/SKILL.md:59 (mismatch-abort instead).
- **Problem:** the serial-bearing ids are the four frozen hub ids plus `<serial>-loxone_notifications`, `<serial>-loxone_weather` and every `<serial>-health_<key>` (E/foundation.md:26-28; E/storage-layout.md:212-213, :228), plus the hub identifier.
- **Fix:** list them once in storage-layout §4, and decide replace versus abort in one place.

### K-47 · minor · `user_rights` repair has no decodable source
- **Where:** P/WP-B.29:49-51; E/services-and-events.md:186.
- **Evidence:** `token_rights` is raw (CG-F12-4); `currentUser.userRights` is contradictory (LC-R.2b-7).
- **Fix:** gate it on an LC or drop it.

### K-48 · major · "the control's documented command list" has no library API
- **Where:** E/services-and-events.md:21-27 (B.28 validation).
- **Evidence:** nothing in `contract.pyi`, `controls/*.pyi` or `controls/README.md` provides such a list.
- **Fix:** library name request, or drop the rule (keep the uuid-exists check and value validation).

### K-49 · minor · D11 deprecation timing
- **Where:** E/services-and-events.md §2 ("one minor release, then a deprecation issue") vs P/WP-C.6:37 and :126-129 (90 days).
- **Fix:** one rule.

### K-50 · minor · storage-layout §3 and §4 wording
- :160: "history and statistics follow them" → they follow the entity_id.
- :161-162: "same `platform` name" → the registry platform changes; the entity domain stays.
- :187: stale count "Three shapes use a hyphen".
- :364: the entity-move row lacks the collision pre-check (HA checks only the old platform, `entity_registry.py` ≈1948) and the "legacy wins" rule.

### K-51 · minor · health ids and polling
- **Where:** E/sensor.md:575 (`<serial>-health_<key>` from "the library's field name").
- **Problem:** a library rename changes a frozen id. `sys_info` is caller-initiated (LIB transport.md §5.7), but foundation:136 says push-only and names no timer owner.
- **Fix:** freeze the key set in the integration's id module; B.29 owns the poll timer.

### K-52 · minor · the legacy token is never revoked
- **Where:** E/storage-layout.md:39-41.
- **Problem:** `takeover_finish` removes the legacy entry, but its token stays on the Miniserver (LIB auth.md:450).
- **Fix:** mention it in the finish text, or revoke it.

### K-53 · major · option carry-over incomplete
- **Where:** E/storage-layout.md:84-104.
- **Problem:** the carried keys get no new key name or owner, except `generate_scenes`. E/scene.md:21 creates scenes regardless of `generate_scenes` (REVIEW-F.8 #2). Users who had scenes off get them after takeover.
- **Fix:** give each carried key its new name and owning package, and gate scene.md §1 on `generate_scenes`.

### K-55 · minor · cover spec nits
- E/cover.md:63-64: `manualPosition` is the Jalousie's word; the Window uses `moveToPosition` (LIB shading.md:151-152).
- :38 still says "awnings".
- jitter: the stub `Jalousie.lamelle_command(open_tilt_percent)` has no jitter parameter; name the module function `lamelle_command(position, jitter=None)`.

### K-56 · minor · alarm ARMING mismatch
- **Where:** E/alarm_control_panel.md:39 ("**not** armed + future `armedAt`") vs P/WP-B.20:38 ("armed with a future `armedAt`").
- **Evidence:** WP-F.9.md claims they match; they do not.
- **Fix:** G.14 aligns B.20 to the spec.

### K-57 · minor · WP-B.1:264 still runs the legacy checkout's venv
- E-11 residual in a merged package's prompt. Fix the text so a re-run does not touch the legacy tree.

### K-58 · minor · issue `config_entry_id=` is untestable locally
- **Where:** E/services-and-events.md:163-164.
- **Evidence:** the 2026.10.4 `ir.async_create_issue` has no such parameter.
- **Fix:** note that B.29's tests need the 2026.11 floor (F.3 switch-over).

(K-54 merged into K-26.)

## 2. Owner questions raised (defaults in brackets)

- O1 (K-18): hub MAC [no MAC; correct the rationale].
- O2 (K-25): `PARALLEL_UPDATES` for command platforms [1, latency documented].
- O3 (K-27): irrigation LC id [LC-F.12-1].
- O4 (K-40): C.10 exception for named people [no exception; neutral wording, names in NOTICE].
- O5 (K-23): `refresh_token` alias [no-op plus scanner finding].
- O6 (K-33): `climate_override_duration` [drop the option; preset overrides take no until].
- O7 (K-48): command-list validation [drop until the library names a list].
- O8 (K-36): integration LC prefix [`LC-I.<pkg>-<n>`].
