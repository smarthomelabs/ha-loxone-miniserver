# LIVE-CHECKS

This file tracks hardware questions for the `loxone_miniserver` integration — every
behaviour that is inferred rather than proven on a real Miniserver, and that only the
owner can settle by observing real hardware. **Agents never run checks; the owner does**
(AGENTS.md rule 1: no agent ever contacts the Miniserver or Home Assistant). Entries
ported from the legacy fork (`PyLoxone`/HA fork, `docs/review/LIVE-MINISERVER-CHECKS.md`
at commit `d266d8e`) keep their fork number as `F#<n>`; new entries here are
`LC-<WP>-<n>`. Protocol-level fork checks (`F#8`–`F#12`, `F#15`, `F#20` in the fork's
numbering) are not ported — they belong to `aioloxone`. Each entry names the work
package (`WP-B.<n>`) that will resolve it. Results hold only for the Miniserver
generation and firmware pair recorded with them.

Debug logging while observing (never while guessing — observe first):

```yaml
# configuration.yaml
logger:
  default: warning
  logs:
    custom_components.loxone_miniserver: debug
    aioloxone: debug
```

Read-only watch idea: subscribe to the state feed and watch one control's states while
you act from the Loxone app (the `aioloxone` testing/monitor tooling, or any websocket
client on the status endpoint — it only prints what the Miniserver pushes, it never
sends a command). NFC reader credential states (`lastcode`, `lasttag`, `events`) stay
redacted everywhere.

---

## Blocking — these send commands to hardware

### F#4. climate: legacy `IRoomController` mode table and commands (PC-26, upstream #530)

- **Owned by:** WP-B.9
- **Fork code:** `LEGACY_ROOM_CONTROLLER_MODES`, `HVAC_TO_LEGACY_ROOM_CONTROLLER_MODE`,
  `legacy_mode_to_hvac`, `LoxoneRoomController.async_set_hvac_mode` /
  `async_set_temperature` in `custom_components/loxone/climate.py`
- **The doubt:** [I] per the Structure File (v16, "Intelligent Room Controller"):
  `mode` 0 = automatic, 1/2 = automatic currently heating/cooling (not selectable),
  3/4 = automatic heating/cooling, 5/6 = manual heating/cooling; `serviceMode` 1 =
  heating and cooling off. HA `off` sends `service/1`; `auto`/`heat`/`cool` send
  `mode/0`/`mode/3`/`mode/4` (preceded by `service/0` when the service mode is 1); a
  target temperature sends `settemp/<index>/<value>` with `currCoolTempIx` in modes
  2/4/6, else `currHeatTempIx`. The old guessed table sent `setMode/4` — automatic
  cooling — for `off`. The spec names the `mode`, `service` and `settemp` commands but
  not their argument syntax; `/`-separated like every other command is assumed.
- **Observe first (read-only):** only applicable if you have a legacy (non-V2)
  `IRoomController`. Watch `mode`, `serviceMode` and the comfort temperature index
  while driving the controller from the Loxone app.
- **Test (owner runs it):** set HVAC mode `off`, then `heat`, and a target temperature;
  confirm in the Loxone app that the controller goes to "heating and cooling off",
  back to automatic heating, and that the active comfort temperature changed.
- **Pass:** the app agrees with each command's effect.
- **Fail:** a `Message not handled` reply (this one *does* show the name is unknown —
  but see the `Code 200` caveat under F#27) → fix the command shape in the two
  methods (one place each).
- **Why it matters:** wrong mode commands silently put heating/cooling into the wrong
  operating mode.
- **Result:** open. Not testable on the 2026-09-10 installation (no legacy
  room-controller block there).

### F#5. media_player: audio zone on-off commands (WP-6.7, PC-43)

- **Owned by:** WP-B.21
- **Fork code:** `audio_zone_power_command` in `custom_components/loxone/media_player.py`
- **The doubt:** [I] `turn_on`/`turn_off` on an AudioZoneV2 sent `on` / `off`
  (mirroring power sub-command naming seen in other LoxApp integrations), and the zone
  read `off` when its `active` stream reported 0. Structure file (v16, p. 41–44,
  checked 2026-10): the documented `AudioZoneV2` states include `serverState`,
  `playState`, `clientState`, `power`, `volume`, `volumeStep`, `bluetooth`, `isLocked`
  and the alarm/bell/buzzer/TTS volumes; the documented commands include
  `volume/{v}`, `play`, `pause`, `next`, `prev`, `bluetooth/{0,1}`,
  `playZoneFav/{id}`, `tts/{text}/{volume}` and `presence/{on,off}`. There is **no**
  `active` state and **no** `on`/`off` command. Expect this check to fail; the likely
  fix reads power from `power` and turns the zone on with `play`.
- **Test (owner runs it):** call `media_player.turn_on` / `media_player.turn_off` on a
  zone and watch the debug log for the outgoing command and the `power` / `playState`
  streams.
- **Pass:** the Loxone app agrees the zone is on/off; the entity reads `off` while
  powered off.
- **Fail:** the app does not change the zone → capture what the Loxone app sends for
  the same action and correct the helper.
- **Why it matters:** the power button is the first thing every user presses.
- **Result:** open.

### F#6. media_player: audio zone mute / unmute commands (WP-6.7, PC-43)

- **Owned by:** WP-B.21
- **Fork code:** `audio_zone_mute_command` in `custom_components/loxone/media_player.py`
- **The doubt:** [I] `volume_mute` sent `mute` / `unmute`, and the `mute` stream was
  read as a 0/1 mute flag. Per F#7's structure-file pass, `mute` is neither a
  documented state nor a documented command.
- **Test (owner runs it):** call `media_player.volume_mute` with and without
  `is_volume_muted` on a zone; mute/unmute the same zone in the Loxone app and watch
  the stream(s) that carry mute.
- **Pass:** the wire value changes exactly when the app mutes; the entity's mute flag
  follows both directions.
- **Fail:** the app ignores the command or the stream encodes mute differently (e.g.
  `1` means *un*muted) → correct the helper / the two-state mapping.
- **Why it matters:** an inverted mute flag shows the wrong state and the next
  unmute does nothing audible.
- **Result:** open.

### F#7. media_player: audio zone source selection and stream shapes (WP-6.7, PC-43)

- **Owned by:** WP-B.21
- **Fork code:** `audio_zone_source_command`, `audio_zone_stream_names_list`,
  `audio_zone_metadata` in `custom_components/loxone/media_player.py`
- **The doubt:** [I] `select_source` sent `source/<name>`; the `sourceList` /
  `favouriteList` streams are assumed to push JSON name lists; the `metadata` stream is
  assumed to be a JSON object with `title` / `artist` / `album`. Structure file (v16,
  2026-10): none of `mute`, `source`, `sourceList`, `favouriteList` or `metadata` is a
  documented state, and neither `mute`/`unmute` nor `source/<name>` is a documented
  command; `details` documents no `sources` or `favourites` either. The
  `LoxoneConfig.exe` serializer (2026-10 reverse-engineering pass) writes none of
  `favouriteList`, `favourites`, `fadeIn`, `fadeOut` or `metadata`, so those branches
  cannot fire on a Miniserver configured by it. The fork's audio-zone fixture entry
  encodes these keys, so its tests pass against a shape no real Miniserver is known to
  send. Favourites are probably played with `playZoneFav/{id}`; track metadata comes
  from the Audio Server, not the Miniserver.
- **Test (owner runs it):** play something from two different sources; switch the
  source in the Loxone app and in HA. Watch the debug log for the real payloads of
  `source`, `sourceList`, `favouriteList` and `metadata`.
- **Pass:** the command selects the source and `source` / the media attributes follow.
- **Fail:** the command is ignored, or the streams carry a different shape (e.g.
  `sourceList` is a dict, `metadata` is absent) → adjust the helpers to the observed
  wiring (drop the `metadata` stream entirely if the server does not push it). Record
  the real `states` / `details` keys of a live zone first.
- **Why it matters:** sources and now-playing are the whole media-player UI.
- **Result:** open.

---

## Non-blocking — correctness of detail

### F#13. light: colour picker type mapping and default Kelvin (WP-4.3)

- **Owned by:** WP-B.6
- **The doubt:** the fork's `PICKER_TYPE_TO_CLASS` also maps integer `pickerType`
  values (`0 = RGB`, `1`/`2 = kelvin`), and `DEFAULT_TURN_ON_KELVIN = 4000` is a chosen
  cold-start default for turning on a picker with no prior temperature. Half settled
  from the Structure File text (v16/v17, ColorPickerV2 Details): the documented
  `pickerType` values are the **strings** `Rgb` / `Lumitech` / `TunableWhite`, and the
  maintainer's real device (fw 17.2.8.28) sends the string `"Rgb"` on all three
  pickers — string handling is spec-backed. Still unverified [I]: the *integer*
  mapping (0/1/2 — in no spec version, seen in upstream issue reports) and whether
  4000 K is a sensible cold-start white.
- **Test (owner runs it):** on a Miniserver that reports integer picker types, confirm
  each is created as the right entity class; on any picker, a turn-on from cold should
  produce a sensible white inside the block's range.
- **Pass:** right class per integer type; a plausible warm-neutral cold start.
- **Fail:** a wrong class → correct the integer mapping; an unpleasant default → pick
  a better constant.
- **Result:** open.

### F#14. media_player: stop uses `pause` (PC-43)

- **Owned by:** WP-B.21
- **The doubt:** [I] `MediaPlayerEntityFeature.STOP` is implemented by sending `pause`,
  because no distinct stop command is known for AudioZoneV2.
- **Test (owner runs it):** press stop on a media player entity.
- **Pass:** playback stops.
- **Fail:** only pauses where the user expects stop → drop STOP or find the real verb.
- **Result:** open.

### F#16. binary_sensor: `InfoOnlyDigital` device-class inference table (WP-6.4, #402)

- **Owned by:** WP-B.13
- **Fork code:** `infer_digital_device_class` in `custom_components/loxone/binary_sensor.py`
- **The doubt:** [I] the keyword tables are a guess at the labels and category names
  LoxConfig authors actually use. Expected outcomes are pinned in fork tests with
  hand-derived literals; coverage of the tables themselves is an assumption.
- **Test (owner runs it):** on a real Miniserver, inspect a few `InfoOnlyDigital`
  controls (their `details.text` and category name) and check the `device_class` their
  binary sensors end up with.
- **Pass:** the class matches what a human would expect for the control, or it stays
  classless where nothing can reasonably be inferred.
- **Fail:** a labelled control ended up classless, or was classed wrongly → add or
  correct the phrase/keyword in the two tables (one place each).
- **Why it matters:** a wrong device class gives wrong icons/graphs on many entities
  at once.
- **Result:** open.

### F#17. sensor: `Tracker` entries payload shape (WP-6.6, PS-26)

- **Owned by:** WP-B.11
- **Fork code:** `tracker_entries` in `custom_components/loxone/sensor.py`
- **The doubt:** [I] the `entries` stream of a Tracker control is assumed to push a
  JSON array of name/id strings (e.g. the sensor names an `Alarm`'s `sensors` tracker
  holds), as a JSON string or an already-parsed list. If the Miniserver instead
  delivers object dictionaries, numeric codes, or another shape, `tracker_entries`
  discards the non-scalar payloads and the sensor keeps showing the last (possibly
  empty) list.
- **Observe first (read-only):** with debug logging on, watch a `Tracker` control (for
  example the `sensors` tracker an `Alarm` exposes) while its tracked items change;
  compare the raw `entries` message with the sensor's `entries` attribute.
- **Pass:** the sensor's comma-joined state and `entries`/`count` attributes match the
  raw payload for the same list.
- **Fail:** the payload is another shape (objects with names, device uuids, …) → parse
  it in `tracker_entries` (one place) so the sensor reads the intended value.
- **Result:** open.

### F#17. intercom: outputs, doorbell and mute (WP-6.3, #466)

- **Owned by:** WP-B.15 (outputs as buttons; the doorbell event half → WP-B.16, the
  mute switch half → WP-B.14). *The fork file numbers this entry `#17` a second time —
  duplicate number, ported as-is.*
- **Fork code:** `custom_components/loxone/intercom.py`, `LoxoneIntercomOutputButton` /
  `LoxoneIntercomAnswerButton` in `button.py`, `LoxoneIntercomDoorbell` in `event.py`,
  `LoxoneIntercomMuteSwitch` in `switch.py`. The fork fixture entries for `Intercom`
  and `IntercomV2` follow the structure file (v16, pp. 90–93).
- **The doubt:** [D] the shape comes from the structure file, not from a real
  Miniserver. Outputs are documented as `Pushbutton` sub-controls (state `active`,
  commands `pulse` / `on` / `off`; `Intercom` handles `pulse` since 8.0); the doorbell
  reads `bell` (0/1); `answer` deactivates the bell; `IntercomV2` mutes with `mute/1` /
  `mute/0` and reports `muted`. Up to fork 0.10.9 the outputs were switches sending
  `on`, which held a door strike until a `turn_off`.
- **Observe first (read-only):** with debug logging on, compare the structure file's
  intercom `states`/`subControls` against the fixture entries.
- **Test (owner runs it):** (a) press the door-opener button once and watch the door:
  it must release once and re-lock on its own, and the debug log shows one `pulse` on
  the output's uuid; (b) ring the bell and check the `Doorbell` event entity gets a new
  timestamp with `event_type: ring` exactly once per ring, and that a Miniserver reboot
  or reconnect while the bell is idle fires nothing; (c) press `Answer` while it rings
  and check the bell stops; (d) on an `IntercomV2`, toggle `Mute` and check the block's
  Qb output follows and the switch reflects `muted`; (e) on an install upgraded from
  fork 0.10.x, check the old output switches are gone, the log has one WARNING per
  switch and the repair issue lists them.
- **Pass:** each of (a)–(e) as described, no `Message not handled`.
- **Fail:** an output ignores `pulse` (firmware before 8.0 on a legacy `Intercom`) →
  the press needs `on` followed by `off` after a short delay in
  `LoxoneIntercomOutputButton`; `bell` stays at 1 between rings or replays differently
  → adjust the edge rule in `LoxoneIntercomDoorbell.event_handler` (one place); other
  state or command names go into the intercom helpers / the three entity classes.
- **Why it matters:** a stuck `on` holds the door strike; a missed doorbell event is
  invisible to the user.
- **Result:** open.

### F#18. button: `UpDownDigital` rocker on-press semantics (WP-6.6, PS-26)

- **Owned by:** WP-B.15
- **Fork code:** `LoxoneUpDownDigitalButton.async_press` in
  `custom_components/loxone/button.py` (sends `UpOn` / `DownOn`)
- **The doubt:** [X] the control has no state streams, so pressing an HA button only
  emits the `<side>On` command. The openHAB binding models the same control as *toggle
  switches* (`On` to latch, another `On` to unlatch), because the rocker side latches.
  If the intended wiring of the virtual up/down inputs wants a momentary pulse instead
  of a latch, a single press will leave the corresponding side stuck on.
- **Test (owner runs it):** with a real `UpDownDigital` control driving something
  observable (a scene output is fine), press the `Up` button once and watch the target;
  decide whether the LoxConfig expects a latch (the second press must then send
  `UpOff`, so the entity grows a state) or the current momentary behaviour is
  acceptable.
- **Pass:** the direction the LoxConfig author wired moves for the expected amount of
  time and returns to rest, or the latch can be released from HA.
- **Fail:** the side stays latched with no HA-visible way to release it → add a state
  to the button (one place) and send the matching `<side>Off` on toggle-off.
- **Result:** open.

### F#19. sensor: Meter-family register set (WP-6.5, PS-26)

- **Owned by:** WP-B.12
- **Fork code:** `METER_STATE_CLASSES` / `METER_FORMAT_KEYS` / `meter_sub_sensor_kwargs`
  in `custom_components/loxone/sensor.py`
- **The doubt:** [D] the generalised loop assumes `EnergyManager`, `EnergyManager2`,
  `PowerUnit` and `Wallbox` advertise the same register states as the legacy `Meter`
  (`actual`, `total`, `totalNeg`, `storage`, with
  `actualFormat`/`totalFormat`/`storageFormat`). The 2026-09 catalogue says so, but no
  structure file from a live Miniserver with these four controls was held at the time.
  (The legacy `Meter` itself is confirmed — see the 2026-09-10 baseline under
  Resolved.)
- **Observe first (read-only):** with debug logging on, find the structure-file dump of
  a Miniserver that has any of the four controls and compare its `states`/`details`
  against the `Meter` table; watch how many sub-entities appear.
- **Pass:** registers appear as "Actual" / "Total" / "Total Neg" / "Level" with the
  right units and classes.
- **Fail:** a real control uses different register names or format keys → extend the
  three tables (one place each); a control with no matching states simply yields no
  sub-registers today, so the failure mode is missing data, never a crash.
- **Result:** open.

### F#21. event: NfcCodeTouch `codeDate` format and auth-event trigger (WP-6.10, PS-27)

- **Owned by:** WP-B.16
- **Fork code:** `nfc_code_date`, `nfc_auth_event_payload` and
  `LoxoneNfcCodeTouchSensor.event_handler` in `custom_components/loxone/sensor.py`
- **The doubt:** (1) [I] nothing documents the wire format of the NFC reader's
  `codeDate` state; the parser assumes either a Loxone-epoch millisecond counter (the
  epoch family of the Message Center's `changed` state) or a
  `YYYY-MM-DD HH:MM:SS` / ISO-8601 string read as UTC; (2) [I] "an authentication
  happened" is inferred from a *change* of `codeDate` — the integration cannot tell a
  real authentication from the initial state push sent when the subscription is
  established, so the first `codeDate` after (re)connecting also fires one auth event,
  and an event is *not* fired if the reader re-authenticates with the same *code date*
  granularity (the `events` state was not consumed for this); (3) the `deviceState`
  register value is surfaced raw, its numeric meaning is undocumented.
- **Observe first (read-only):** with debug logging on, authenticate at the reader and
  watch the `codeDate` stream's raw value and the Code Date sensor; check the auth
  event payload in the log.
- **Pass:** the parse yields the actual authentication instant, and one event per
  authentication lands on the bus.
- **Fail:** a different format (Unix timestamp, ISO with local offset, LoxApp date
  string) → correct `nfc_code_date` (one place); if a *separate* `lastid`/`events`
  payload is the reliable authentication marker, change the trigger (one place) to
  that stream.
- **Confirmed meanwhile:** `lastcode`/`lasttag` are treated as credentials and are
  *not* published as state, attribute or event payload (PS-27 rule, fork-test-enforced).
- **Result:** open.

### F#22. light: LightsceneRGB colour authority, write commands and scene shape (WP-6.10, PS-27)

- **Owned by:** WP-B.6
- **Fork code:** `lightscene_channel_value`, `lightscene_channel_command`,
  `lightscene_on_command`, `lightscene_off_command` in
  `custom_components/loxone/light.py`; `lightscene_scene_lookup`,
  `lightscene_active_scene_option`, `lightscene_scene_command` in
  `custom_components/loxone/select.py`
- **The doubt:** (1) [I] authoritative colour source: the control advertises both a
  combined `color` state and separate `red`/`green`/`blue` channels; the light entity
  uses **the three channels** (they map 1:1 to `ColorMode.RGB`) and ignores `color` —
  if the channels turn out empty/stale, the entity reads (0,0,0) and `color` is the
  fallback (parsed the `hsv(...)`/`temp(...)` way); (2) [I] the outbound write path is
  undocumented: `turn_on(rgb_color=…)` sends `red/<0-100>` / `green/<0-100>` /
  `blue/<0-100>` one by one, `turn_off` sends `Off`, a plain power-on sends `On` — the
  bare words mirror `TunableWhiteLight` / `LoxoneSwitch`, the channel shape is a guess;
  (3) [I] `sceneList` is `{}` on the live installation, so its populated shape is
  assumed to be a list of names or a Radio-style `{number: name}` dict, and
  `activeScene` is assumed to report a scene name or a zero-based index.
- **Test (owner runs it):** turn on a scene light from HA with an rgb color and with a
  plain power on, turn it off, and watch the debug log for the outgoing commands and
  the Miniserver's reaction; if the installation gains scenes, select one from the
  `Scene` select (it appears only when `sceneList` is populated) and watch
  `activeScene`.
- **Pass:** the Miniserver executes the commands, the channels follow, and the scene
  select tracks the active scene.
- **Fail:** a command is a no-op → correct the command shape in the helper the failing
  direction uses (one place each); the `color` stream is the one that actually moves →
  consume it instead of/alongside the channels (one place).
- **Result:** open — the 2026-09-10 attempt was INCONCLUSIVE, see Resolved below.

### F#23. sensor: `PresenceDetector` illuminance / noise sub-sensors (WP-6.1, #461)

- **Owned by:** WP-B.11
- **Fork code:** `PRESENCE_SUB_SENSOR_SPECS` / `presence_sub_sensor_kwargs` in
  `custom_components/loxone/sensor.py`
- **The doubt:** [D] the structure file (v16, p. 124) lists only `activeSince`,
  `active`, `locked`, `infoText` and `time`, and the upstream discussion of #461 says
  the block does not publish brightness or noise. The `illuminance` / `noise` states
  exist only in the synthetic fixture.
- **Observe first (read-only):** look at the `states` of a real `PresenceDetector` in
  a diagnostics/structure dump.
- **Pass:** neither key is present, as expected → delete the sub-sensor path and its
  tests. Users get the values by ticking "Use" on the detector's outputs (they arrive
  as `InfoOnlyAnalog`).
- **Fail:** a firmware does publish them → keep the path and record the firmware
  version and the value format.
- **Result:** open.

### F#24. binary_sensor: `WindowMonitor` decoding (#524)

- **Owned by:** WP-B.13
- **Fork code:** `parse_window_states`, `window_position`, `window_unlocked`,
  `window_contacts` in `custom_components/loxone/window_monitor.py`
- **The doubt:** [D] (1) the order of `windowStates` matches `details.windows`
  (structure file and reporter agree); (2) a lockable door reports single values
  `8` / `16` / `4` (reporter-observed) rather than combinations such as `9` / `17`;
  both are decoded as closed; (3) a window entry whose uuid is a motorised `Window` /
  `Gate` is skipped in favour of the cover; (4) the lock entity only appears after a
  lock bit has been seen.
- **Test (owner runs it):** open, tilt and close a window and unlock / open / lock a
  lockable door while watching the `raw_state` attribute and the three entities of the
  contact; compare with the Loxone app.
- **Pass:** `State` follows closed / tilted / open, the window binary sensor is on for
  tilted and open, `Lock` is on while unlocked or open.
- **Fail:** change the decoding in the two helpers (one place each).
- **Result:** open.

### F#25. sensor: `TextState` icon payload (#529)

- **Owned by:** WP-B.11
- **Fork code:** `text_state_icon_and_color` / `LoxoneTextStateSensor` in
  `custom_components/loxone/sensor.py`
- **The doubt:** [D] `iconAndColor` is documented as a text state holding
  `{"icon": "Icons/xxxx.svg", "color": "#45864A"}` since 13.1; no real payload was
  held at the time of writing.
- **Test (owner runs it):** change the status of a "Status" block and watch the icon
  and color attributes.
- **Pass:** both follow the Loxone app.
- **Fail:** adjust the parser.
- **Result:** open.

### F#26. climate: `IRoomControllerV2` override reasons 9–20 (upstream #530)

- **Owned by:** WP-B.9
- **Fork code:** `OVERRIDE_REASON_SLUGS` in `custom_components/loxone/sensor.py`
- **The doubt:** [X] the Structure File (v16) lists `overrideEntries.reason` 0–8 only.
  Codes 9–20 (cooling/heating forbidden, manual, no cooling/heating available, low
  request = 14, pause timer, different mode, load shedding, locked, device offline,
  different mode than central) are taken from upstream PR #530 without a cited source;
  14 used to be read as "fixed".
- **Test (owner runs it):** watch the `Override Reason` sensor while forcing a reason
  the Loxone app names (e.g. start a pause timer, or take a room's device offline) and
  compare the app's wording with the sensor state.
- **Pass:** the slug matches the app's wording for the forced reason.
- **Fail:** remap the code in the one table.
- **Result:** open.

### F#28. system: control locks (`jLocked`)

- **Owned by:** WP-B.29 (cross-platform: the lock refusal lives in the generic entity's
  send path, so it is a system-level check; every platform's commands are affected)
- **Fork code:** `parse_control_lock` in `custom_components/loxone/helpers.py`,
  `LoxoneEntity._on_lock_state` / `_send` in `__init__.py`
- **The doubt:** [D] the structure file (v16) describes `jLocked` as a text state with
  JSON `{"locked": 0|1|2, "reason": ...}` (empty = not locked); no locked control has
  been observed live.
- **Test (owner runs it):** lock a switch in the Loxone app (long press > lock, with a
  reason), watch its `locked` / `locked_by` / `lock_reason` attributes, try to switch
  it from Home Assistant, then unlock.
- **Pass:** the attributes follow, the command fails with "locked by the Loxone
  visualisation: <reason>", and works again after unlocking.
- **Fail:** adjust the parser; if a lock blocks a control that the app can still
  switch, drop the refusal in the send path.
- **Result:** open.

### F#29. light: LightControllerV2 off moods, manual mode and plain turn-on (WP-7.1, amended by WP-7.1b)

- **Owned by:** WP-B.6
- **Fork code:** `OFF_MOOD_IDS`, `ALL_ON_MOOD_ID`, `lcv2_is_on` and
  `lcv2_plain_turn_on_command` in
  `custom_components/loxone/lights/lightcontroller.py`
- **The doubt:** the mood *ids* are no longer guessed: the maintainer installation's
  HA registry generates one scene per mood and reads mood **777** as "all on"
  (bright/on) and mood **778** as "off" on every controller (777/778 appear in no
  Structure File version; 0 is "always off" per the spec). Still unverified on the
  live device [I]: (a) that an **empty `activeMoods` list means manual mode**
  ("Stimmung Manuell": the master clears the list while circuits stay lit) — one
  upstream observation on one installation; and (b) that the commands do what the ids
  suggest — `changeTo/777` on plain turn-on (the old `changeTo/99` was documented
  nowhere) must be judged by what the lamps do, not by the reply (a 200 never proves a
  command exists, see F#27's caveat). The real device also streams an `activeMoodsNum`
  state the structure file does not document (ignored; if (a) fails, it may be the
  tiebreaker).
- **Observe first (read-only):** watch `activeMoods` and `activeMoodsNum` on one
  controller **with** a master and one **without** while: (a) selecting a mood in the
  Loxone app, (b) switching the controller off in the app, (c) changing one circuit
  directly, (d) moving the master. The HA light entity must match the real lamps at
  every step.
- **Test (owner runs it):** then the command step: from Home Assistant a **plain**
  `light.turn_on` (no brightness, no effect) on the controller with the master and on
  one without.
- **Pass:** off in the app reads `off` in HA (whatever id the app reports — if the
  app's off mood is an id other than 0 or 778, note it); manual mode after (c)/(d)
  follows the **circuits first**: on while any circuit is lit even with the master at
  0, off when every circuit is dark even with the master above 0, and the master
  position decides only until the first circuit level arrives; the plain turn-on plays
  mood **777** whenever the controller's mood list holds it and lights the room bright
  without changing an already-lit one — only a controller without a 777 falls back to
  the first non-off mood or `plus`.
- **Fail:** a wrong off id → add it to the off-mood set (with a comment naming where
  it came from); manual mode misread → the is-on helper (fallback chain is circuits →
  master → unknown); plain turn-on dark instead of bright, or jumps to a surprise mood
  → the plain-turn-on command and the all-on id are the one place to change.
- **Result:** open.

### F#30. light: colour temperature range from TWMin/TWMax and the TunableWhite plain turn-on (WP-7.2)

- **Owned by:** WP-B.6
- **Fork code:** `color_temp_range` and `plan_temp_turn_on` in
  `custom_components/loxone/lights/colorpickers.py`
- **The doubt:** two halves, only one checkable here. Confirmed in the Structure File
  text (v16/v17, ColorPickerV2): `TWMin`/`TWMax` are the block's colour-temperature
  limits with spec defaults 2700/6500 (v16 names the same details `minKelvin`/
  `maxKelvin`; the real device sends `TWMin`/`TWMax`), and `color_temp_range` reads
  `TWMin`/`TWMax` first with per-end fallback to the `minKelvin`/`maxKelvin` naming.
  The documented Commands list has `setBrightness`, `hsv()`, `temp()`, `daylight()`
  and the `setFav`/`setSequence` words — **no** `on` — so the plain TunableWhite
  turn-on that used to send `On` now sends `setBrightness/<last level>` (upstream
  `7cc7c77`/`5867889`). Not confirmed anywhere: (a) [I] that the Miniserver honours
  the reported 2200 K floor as HA asks for it, (b) [I] what the plain turn-on actually
  does on hardware (a 200 reply proves nothing about unknown commands), and (c) [I]
  that the fallback 4000 K (clamped into the picker's range) is a sensible cold-start
  white.
- **Test (owner runs it):** on the maintainer's house — needs sub-control lights
  enabled, all three pickers sit inside light controllers. From HA set one RGB picker
  to **2200 K** (`light.turn_on` with `color_temp_kelvin: 2200`; before the change the
  entity advertised 2700 K as its floor) and read the control's `color` state back.
  The TunableWhite half — plain turn-on level recall and the clamped 4000 K default —
  has **no TunableWhite picker in the house and stays open**; run it wherever one
  exists.
- **Pass:** the light visibly goes warm white and the `color` state reads back
  `temp(<b>,2200)`.
- **Fail:** the lamp stays at the warmest achievable 2700 or the state reads a clamped
  value → the block ignores its own `TWMin`; note the real floor and clamp
  `color_temp_range` accordingly. TunableWhite half: the plain turn-on must bring the
  light back at its previous level — not full brightness, not dark; if it stays dark,
  the picker wants `temp()` instead, and the plan helper is the one place to change
  the command.
- **Result:** open (RGB 2200 K half testable at the house; TunableWhite half needs
  another installation).

### F#31. text: TextInput value state and command encoding (WP-7.3, PS-03; encoding relaxed in WP-7.8)

- **Owned by:** WP-B.29 (no `text` platform in the WP-B plan; whoever implements text
  entities picks this up)
- **Fork code:** `text_input_command` and `LoxoneText._value_uuid` in
  `custom_components/loxone/text.py`
- **The doubt:** [D] the structure file (v16 p. 145) confirms the value comes as the
  `text` state and the command is the new text itself, as one path segment of
  `jdev/sps/io/<uuid>/<text>` — but nowhere says whether the Miniserver URL-decodes
  that segment. The fork first encoded the *whole* value, then relaxed it to the
  characters that break the path (`%`, `/`, `?`, `#`): the structure file marks
  encoding explicitly where it wants it (`{uriEncodedReason}`), upstream `6911e14`
  does not encode at all, and the fork README's own recipe has for years sent
  `SET(Ap;Fav;4)` — parentheses and semicolons raw — through the raw-command service on
  real hardware. Whether a percent sign *inside* the value survives is what remains
  open; there is no TextInput in the maintainer's house.
- **Test (owner runs it):** on a Miniserver with a virtual text input, set the `text`
  entity once to `SET(Ap;Fav;4)` and once to a value with a slash, question mark, hash
  and space (e.g. `a/b?c#d e`), and read the block's `text` state back (Loxone app or
  Visualizer). Then change the text in Loxone Config and watch the entity follow.
- **Pass:** the block holds both texts exactly as typed.
- **Fail:** the block stores `a%2Fb%3Fc%23d e` with the percent signs literally → the
  Miniserver does not URL-decode: send a raw `/` and `#` through the raw-command
  service instead; if the block then holds the text whole, drop the encoding entirely;
  if the raw text is cut at the first `/` or `#`, keep the encoding and note it here.
- **Result:** open.

### F#32. climate: "Schedule" preset during an override (WP-7.4, PC-20/PC-32)

- **Owned by:** WP-B.9
- **Fork code:** `schedule_preset_commands` in `custom_components/loxone/climate.py`,
  used by `LoxoneRoomControllerV2.async_set_preset_mode`
- **The doubt:** [D] the Structure File (v16 pp. 84–85) documents `stopOverride` as
  "Stops a currently running override timer" and `setOperatingMode/{opMode}` with
  0 = "Automatic, heating and cooling allowed", but `overrideReason` also counts
  reasons that are not override timers (1 = someone present, 2 = window open); what
  the Miniserver does with `stopOverride` for those is not in the text. The
  not-overridden case sends `setOperatingMode/0` even when the controller is already
  automatic heating-only (1) or cooling-only (2), which per the state table lifts that
  restriction — upstream's behaviour since 0.9.23 (`7561247`), kept deliberately, but
  never seen on hardware. No room controller in the maintainer's house.
- **Test (owner runs it):** on an `IRoomControllerV2`, start an override from the Loxone
  app, select "Schedule" in HA. Also worth a read of `operatingMode` before and after
  selecting "Schedule" while already automatic with heating only.
- **Pass:** the override ends and the operating mode is unchanged. For the
  not-overridden automatic case, note what `operatingMode` becomes (expected: 0,
  heating and cooling allowed); if lifting a heat-only restriction is unacceptable,
  change the helper to send nothing when an automatic mode already follows its schedule.
- **Fail:** if `stopOverride` does not end a non-timer override, the override case
  needs `override/{modeId}` semantics or nothing more than a docstring note — remap
  inside the helper.
- **Result:** open.

### F#33. alarm: secured alarm with a letter in the visualisation password (WP-7.5, upstream d13ef23, #413)

- **Owned by:** WP-B.20
- **Fork code:** `alarm_code_format` in
  `custom_components/loxone/alarm_control_panel.py`, the entry option `alarm_code_format`
- **The doubt:** [R] the code a secured `Alarm` demands is the user's `visupass`; the
  reverse-engineering note `secured-controls.md` §3 saw no digit restriction in
  Config's serializer, but that is an observation of the binary, not of a live
  Miniserver. The default text field must arm and disarm with a code that contains
  letters; the numeric keypad (`number`) cannot even enter one.
- **Test (owner runs it):** needs a *secured* alarm — the maintainer's house has none
  (`isSecured: false`), so this needs another Miniserver or one temporarily secured
  alarm. Set a visualisation password with letters, arm away from the card with the
  default option, switch the option to `number` and confirm the keypad appears and a
  digits-only password still works. The house can only confirm the negative half: the
  unsecured alarm keeps asking for no code.
- **Pass:** the text field arms with the letter code.
- **Fail:** revisit the option's default with the owner.
- **Result:** open.

### F#34. cover: Gate `stop` stops a moving gate (WP-7.7, PC-07, upstream a802e1b)

- **Owned by:** WP-B.8
- **Fork code:** `gate_stop_command` in `custom_components/loxone/cover.py`, used by
  `LoxoneGate.async_stop_cover`
- **The doubt:** [X] PC-07 replaced the opposite-direction heuristic (which parked the
  gate at the other end instead of stopping) with a plain `stop`, never checked on
  hardware. Upstream `a802e1b` cites the Structure File's Gate section: an unversioned
  `stop` command that "stops a moving gate" — the v16 text was not re-read for this
  entry, so the claim is upstream's. Jalousies have always sent `stop` with no
  complaint, which is suggestive but is a different control.
- **Observe first (read-only):** watch `position` and `active` on the gate (the house
  has one) from the state feed.
- **Test (owner runs it):** start opening from the Loxone app, press Stop in Home
  Assistant while it moves, watch `position` and `active`.
- **Pass:** the gate stops moving between the end positions; `active` clears and
  `position` settles where you stopped it.
- **Fail:** the gate reverses (an echo of the old heuristic) or runs on to the far end
  → `stop` does not work on a Gate with this firmware (a 200 reply proves nothing) and
  the stop command needs a verified command before release.
- **Why it matters:** a moving part in the physical world.
- **Result:** open.

### LC-B.1-1. discovery: DHCP matcher for a Gen 1 Miniserver's OUI

- **Owned by:** WP-B.1
- **The doubt:** [I] the DHCP matcher (and `manifest.json` `dhcp`) matches Loxone's
  `50:4F:94` OUI prefix. Gen 1 units may use OUI `EE:E0:00` besides `50:4F:94`; if so,
  a Gen 1 Miniserver is never offered DHCP discovery.
- **Observe first (read-only):** the owner reads the house Miniserver's MAC **prefix**
  (first three octets only) from the router's client list. Nothing else from the MAC
  enters the repo.
- **Test (owner runs it):** read the prefix once. No command is sent to the Miniserver.
- **Pass:** prefix seen is `50:4F:94` — the existing matcher stays as it is.
- **Fail:** prefix is `EE:E0:00` — add that matcher to `manifest.json` `dhcp` (and the
  flow's DHCP matcher) alongside `504F94*`.
- **Why it matters:** a missed DHCP discovery means the owner must add the entry by
  hand; nothing else breaks.
- **Result:** open. Non-blocking.

---

## Regression sweep

User-visible symptoms to confirm fixed before a release (fork upstream-issue numbers
kept; the connection-level rows depend on `aioloxone` transport behaviour):

| Upstream | Symptom to confirm fixed |
|---|---|
| #475 | after a Miniserver restart, entities go `unavailable` then return to their true state, never flicking through a wrong one |
| #491 | with two Miniservers, commands reach only the intended one, and reloading one leaves the other's entities alone |
| #514 | an expected token expiry produces no ERROR-level traceback |
| #486, #457, #487 | connection survives a Miniserver reboot without a Home Assistant restart |
| #413 | a secured alarm shows the code input the `alarm_code_format` option names — a text field (default) or the numeric PIN pad (`number`) — and arms with a lettered password through the field (see F#33) |
| #501 | a Window without `targetPosition` sets up and reports position |
| #512 | an RGB light can be turned on with brightness in one call |
| #402 | sensors carry sensible device classes (see F#16) |
| #466 | an intercom control of type `IntercomV2` creates its output buttons (e.g. a door lock), `Answer`, `Doorbell` and `Mute` on the intercom's device (see the F#17 intercom entry) |

A practical way to exercise #475 and #486 together: reboot the Miniserver from the
Loxone app and watch Home Assistant recover on its own.

---

## Resolved (newest first)

## CONFIRMED 2026-10-18: F#27. climate command casing is case-insensitive on hardware

- **Owned by:** WP-B.9
- **Fork code:** the `jdev/sps/io/<uuid>/<command>` words in
  `custom_components/loxone/climate.py` (`IRoomControllerV2`, `AcControl`)
- **The doubt (was):** [R] Loxone Config itself writes these command words in lower
  case (`setcomforttemperature/`, `setcomforttemperaturecool/`,
  `setabsentmintemperature/`, `setabsentmaxtemperature/`, `setmanualtemperature/`,
  `setoperatingmode/`, `setcomfortmodetemp/`; found in `LoxoneConfig.exe` 2026-10 by a
  reverse-engineering pass). The fork sent the camel-case Structure-File spelling for
  most of them and lower case for others. Harmless if the Miniserver matches
  case-insensitively.
- **Result (2026-10-18, read-only, fw 17.2.8.28, run by the owner):** the Miniserver
  matches routes and command words case-insensitively: `getPublicKey`, `getpublickey`
  and `GETPUBLICKEY`, and `getReadings` / `getreadings` / `GETREADINGS`, return
  byte-identical replies (handoff brief from the loxone-mac reverse-engineering
  project, §3). The camel-case spellings, which are the Structure File's, stay; a
  lower-case patch would only be cosmetic. **Not** case-insensitive: the user segment
  of `getvisusalt/<user>` / `getkey2/<user>` (an unknown or mis-cased user gets a
  fabricated SHA256 challenge, not an error).
- **Caveat for any future check of a command name:** a command the Miniserver does not
  know answers `Code 200` with value `"0"`, the same as a real zero. A reply never
  proves a command exists; read the state back. `Code 500` does show the name is known.
  (This caveat applies to `aioloxone` checks too.)

## CONFIRMED 2026-09-13: F#2. fan: ventilation mode command (PC-09) does nothing on hardware

- **Owned by:** WP-B.10
- **Tested against:** a real, unwired `Room Ventilation Controller` (`type:
  Ventilation`), reading every state off the websocket while sending commands and while
  the user drove the Loxone app.
- **Result (2026-09-13, run by the owner):**
  - `setMode/<id>` does nothing: `setMode/1` left `mode` (and `activeMode`) unchanged.
    The block's airflow modes come from `details.modes`:
    `0=Exhaust air, 1=Supply air, 2=Heat Exchanger Activated, 3=Heat exchanger
    deactivated` — they are not user-settable presets and `setMode` is not the command.
    The fork's `set_preset_mode` is non-functional on this block.
  - The fork also read the wrong state for the current mode: it read `mode` (a static
    config value, 2 here). The live status is `activeMode`, an **override enum**
    (0 = automatic, 6 = manual override), *not* the airflow mode. Neither the read
    source nor the label map (`{2:Low,3:Medium,4:High,5:Auto,6:Away}`) is correct.
  - The real user-facing presets are the **`timerProfiles`** (e.g. Resting), which the
    fork ignores entirely.
  - Not fixed in code at port time: the fan entity needs a redesign grounded in this
    data — presets from `timerProfiles`, `activeMode`/`ventReason` as diagnostics,
    modes read from `details.modes`. The exact command verbs to select a timer profile
    / set a mode are still unknown and must be determined (Loxone docs or an app-side
    capture) before WP-B.10 implements them — guessing them is how PC-31 went wrong
    the first time.

## CONFIRMED 2026-09-13: F#3. fan: ventilation speed is only a self-reverting timed override (PC-29)

- **Owned by:** WP-B.10
- **Result (2026-09-13, same Ventilation block as F#2):** speed is settable, but only
  as a self-reverting override: `setTimer/3600/50/2/-1` set `speed`=50 and started an
  override (`activeTimerProfile` −2→−1, `overwriteUntil` = Unix end-time,
  `ventReason`=7). Manual speed on this block is *always* a timed override that expires
  back to automatic; there is no persistent "set speed". The `speed` state itself is
  the right thing to read for `percentage`. Incidental: the app's percentage slider
  the user moved was bound to `absenceMin` (a config parameter), which is why an app
  "52 %" did not appear as `speed`. WP-B.10 must model percentage as an explicit
  temporary override (see also F#2's redesign note).

## RESOLVED 2026-09-13: F#1. alarm arm-home/away was inverted — and the earlier "fix" made it worse

- **Owned by:** WP-B.20
- **Tested against:** a real, unwired `Alarm` block (unsecured), with the raw
  `armed`/`disabledMove` states read straight off the websocket:

      on/1  ->  armed=1, disabledMove=0   (movement left ON)
      on/0  ->  armed=1, disabledMove=1   (movement suppressed)

- **Result (2026-09-13, run by the owner):** the `delayedon/<x>` / `on/<x>` argument is
  the movement flag, and **`/0` suppresses movement, `/1` leaves it on** — the opposite
  of what PC-31 assumed. Correct: ARMED_HOME (inside, interior motion off) =
  `delayedon/0`; ARMED_AWAY = `delayedon/1`. This is what **upstream 0.9.23 already
  did**; the fork's WP-4.4 change swapped the values on an unverified guess (home
  armed away) and was reverted. The read mapping (`armed and disabledMove ->
  ARMED_HOME`) was correct and unchanged; night (=home) and vacation (=away) follow.
- **Also observed:** `delayedon` starts a ~594 s (~10 min) exit-delay countdown on this
  block before `armed` flips; `on` arms immediately. The delay and the movement flag
  are independent axes. `off` disarms cleanly from either.
- **Lesson recorded honestly:** the fork's 707-test suite was green throughout because
  the tests encoded the same wrong assumption as the code. Only the live Miniserver
  settled it.

## CONFIRMED 2026-09-10: Gen 1 baseline sweep (fw 17.2.8.28) — entity-level rows

- **Owned by:** WP-B.12 / WP-B.8 / WP-B.6 / WP-B.29 (per row)
- **Run against:** a Gen 1 Miniserver, firmware 17.2.8.28. Settled; no further testing
  needed for these rows.

| Check | Result |
|---|---|
| Meter registers (PS-21) | 7 meters, all `actual`→power/measurement, `total`→energy/total_increasing |
| Meter format details (PS-08) | all present; the crash path cannot trigger on this structure |
| `softwareVersion` shape (CORE-16) | list `[17,2,8,28]`, joined correctly |
| Dimmer min/max brightness (PC-17) | **fixed and proven**: HA 128 → Loxone 75 on a `min=50,max=100` circuit, read back independently. The old path sent 50 (the floor), and HA 1 mapped to 0 = off |
| Jalousie position inversion | Loxone `position: 1.0` → HA position 0 = closed, `_closed = True` |

- The sweep's connection/auth/structure-download and log-noise (#514) rows are
  protocol/transport-level and live with `aioloxone` (plus our own diagnostics); they
  were confirmed too (works; no WARNING/ERROR records on a normal session) but are not
  entity checks, so they are noted here rather than ported as entries.
- Items F#1–F#4 (alarm arming, ventilation mode and timer, legacy `IRoomController`)
  could **not** be tested on that installation: it has no Alarm, Ventilation or legacy
  room-controller block. (F#1–F#3 were settled 2026-09-13 on other blocks, above;
  F#4 remains open.)

## INCONCLUSIVE 2026-09-10: F#22 attempt — LightsceneRGB write path

- **Owned by:** WP-B.6
- **Result (2026-09-10, run by the owner):** against two live `LightsceneRGB` blocks,
  four candidate commands were sent and **none produced any state change** on `red`,
  `green`, `blue`, `color` or `activeScene`:

      red/100                 (the shape the fork's channel command assumes)
      hsv(0,100,100)          (the ColorPickerV2 shape; `color` is reported as hsv(...))
      setColor/hsv(0,100,100)
      color/hsv(0,100,100)

  The subscription was confirmed live — the baseline was read from the state stream,
  not the structure file — so the Miniserver received the commands and ignored them.
- This does **not** prove the assumed command is wrong: both blocks have an empty
  `sceneList` and `activeScene: -1` (no scenes configured on the Loxone side), and the
  physical strips are driven by a third-party device whose wiring lives in Loxone
  Config and is invisible in the structure file. An unconfigured block would ignore
  every command regardless of shape.
- **To settle it:** someone needs a `LightsceneRGB` with a populated `sceneList`.
  Cheapest method: change the scene from the Loxone app while watching the control's
  state stream — that reveals both whether the block reacts and whether `color` or the
  `red`/`green`/`blue` channels is authoritative, without guessing a write command.
  Until then the channel write path and the channels-are-authoritative read path remain
  assumptions.
- Note for anyone driving RGB strips through a third-party device that Home Assistant
  supports natively: going via a Loxone `LightsceneRGB` is only worthwhile if the
  Loxone *scenes* need to be visible in Home Assistant.
