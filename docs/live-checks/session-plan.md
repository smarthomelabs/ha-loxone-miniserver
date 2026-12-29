# Live-check session plan

This plan sorts the open checks of `LIVE-CHECKS.md` into sessions of about 20
minutes. You run every check in person, in the Loxone app and in Home
Assistant. No agent runs any of it. Each row cites its check id; the full
doubt, pass and fail text lives in that check's entry in `LIVE-CHECKS.md`.

## Ground rules

- Turn on debug logging first: the `logger:` block at the top of
  `LIVE-CHECKS.md`.
- A `Code 200` reply proves nothing. Read the state back, in the app or in
  the entity.
- Record the Miniserver generation and firmware with every result.
- No serial, MAC (except the three-octet prefix of LC-I.B1-1), IP, host name,
  user name, password or NFC credential (`lastcode`, `lasttag`, `events`,
  `lastid`, `nfcLearnResult`) goes into any record.
- Rows marked **skip if absent** need a control type or a configuration the
  house may not have. Skip them and note which you skipped.
- Safety for command rows: gates and covers stay in sight with a stop
  reachable (the Loxone app on your phone counts). A door strike gets one
  short pulse, never a held one. Alarm rows: work only on a zone you can
  disarm immediately, and disarm before you finish. Climate rows: return
  every controller to `auto` when done. Ventilation rows: restore the
  baseline states.

Kind: **OBSERVE** means you only look at states, attributes, logs or dumps.
**COMMAND** means a step changes hardware state — a Home Assistant action, a
Loxone app action, or a physical actuation such as pressing the bell or
opening a window.

## Session 1 — Observe: quick looks in Home Assistant (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| LC-I.B1-1 | Gen 1 DHCP matcher: the OUI prefix of the house Miniserver's MAC | OBSERVE | None — router client list | Read the MAC's first three octets in the router's client list; record the prefix only | Confirms: `50:4F:94` — the matcher stays. Refutes: `EE:E0:00` — add that matcher | DHCP discovery — core PR 2 |
| F#16 | `InfoOnlyDigital` device-class keyword tables | OBSERVE | InfoOnlyDigital — skip if absent | Inspect a few controls' `details.text` and category name; compare each binary sensor's `device_class` with what you would expect | Confirms: classes match, or stay classless where nothing fits. Refutes: a labelled control classless or wrongly classed | binary_sensor — core PR 4 |
| F#17 (sensor) | Tracker `entries` payload shape | OBSERVE | Tracker (e.g. an Alarm's sensors tracker) — skip if absent | With debug logging on, watch the raw `entries` message while tracked items change; compare it line by line with the sensor's `entries` attribute | Confirms: state and attributes match the raw payload. Refutes: another shape (objects, numeric codes) | sensor — core PR 5; event — core PR 17 |
| F#23 | Whether a PresenceDetector publishes illuminance and noise | OBSERVE | PresenceDetector — skip if absent | Look at a real detector's `states` in a diagnostics or structure dump | Confirms: neither key present — delete the sub-sensor path. Refutes: a firmware publishes them — record version and format | sensor — core PR 5 |
| LC-R.5a-16 | The JSON types boolean-ish states really arrive in | OBSERVE | InfoOnlyDigital, PresenceDetector, SmokeAlarm, jalousie flags, NFC `deviceState` | With debug logging on, dump raw state messages for one minute while the house runs; record the JSON type and literal value of each boolean-ish state (NFC credential states stay redacted) | Confirms: every value decodes as intended. Refutes: a spelling or type the decoder reads as no information | shared decoder — core PR 1 files |

## Session 2 — Observe: structure and naming review (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| LC-R.5a-8 | The mood id spelling inside the scene unique id | OBSERVE | LightControllerV2 moods (structure file) | List the moods from the structure file; note the id key and its case (mask names and serials; hash the ids or keep the file private) | Confirms: lower-case hex UUIDs as assumed. Refutes: another spelling — build the unique id from the observed string | scene unique ids — core PR 18; takeover migration |
| LC-R.5a-11 | Entity names, model labels, enabled-by-default set | OBSERVE | All — entity list review | Read the entity list of a few representative rooms and the device cards' model fields; note any name you would not write yourself | Confirms: every entity recognisable in one read. Refutes: names to change — one rule in the entity base | entity base naming — core PR 1 files |
| F#19 | Register set of the four non-meter energy controls | OBSERVE — skip if absent | EnergyManager, EnergyManager2, PowerUnit, Wallbox | Compare a live structure-file dump of any of the four controls' `states` and `details` against the Meter table; count the sub-entities that appear | Confirms: registers appear with the right units and classes. Refutes: different register names — missing data, never a crash | energy sensors — core PR 6 |
| LC-R.5a-14 | Weather condition ids, wind direction, forecast cadence | OBSERVE — skip if absent (no weather subscription) | Weather service | Let one weather update arrive; note `weatherType`, `windDirection` and the forecast timestamps; over a day compare condition, wind and precipitation with the app and the sky | Confirms: each id maps to a sensible condition, the bearing is degrees, entries are hourly. Refutes: a wrong id meaning, cardinal strings, gaps | weather — core PR 22 |

## Session 3 — Command: light pickers (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#13 | Integer `pickerType` mapping; cold-start Kelvin | COMMAND | ColorPickerV2 (integer-type half: skip if absent) | Turn a picker on from cold (no prior temperature) from Home Assistant; on a Miniserver that reports integer picker types, confirm each picker is created as the right entity class | Confirms: right class per type; a plausible warm-neutral cold start. Refutes: a wrong class or an unpleasant default | light — core PR 7 |
| F#30 | Colour-temperature span from TWMin/TWMax; plain TunableWhite turn-on | COMMAND | ColorPickerV2; TunableWhite picker — skip if absent | From Home Assistant set one RGB picker to 2200 K and read the `color` state back; where a TunableWhite picker exists, do a plain turn-on and check it returns at the previous level | Confirms: the light goes warm white and `color` reads `temp(<b>,2200)`; the TunableWhite turn-on restores the previous level. Refutes: it clamps at 2700 K — record the real floor; the TunableWhite stays dark | light — core PR 7 |

## Session 4 — Command: light controllers and scenes (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#29 | LightControllerV2 off moods, manual mode, plain turn-on | COMMAND | LightControllerV2 — one with a master, one without | Watch `activeMoods` and `activeMoodsNum` while you select a mood, switch the controller off, change one circuit and move the master in the app; then send a plain `light.turn_on` from Home Assistant on both controllers | Confirms: off in the app reads off in Home Assistant; manual mode follows the circuits first; the plain turn-on plays mood 777 bright. Refutes: a wrong off id, a misread manual mode, a dark or surprise mood | light — core PR 7 |
| F#22 | LightsceneRGB colour authority, write commands, scene shape | COMMAND — skip if absent (no populated `sceneList`) | LightsceneRGB with configured scenes | Turn the light on from Home Assistant with an rgb colour, with a plain power on, then off; watch the outgoing commands and the Miniserver's reaction; if scenes exist, select one from the Scene select and watch `activeScene` | Confirms: the commands execute and the channels or `color` follow. Refutes: a no-op command — correct the one helper; `color` is the stream that moves | light — core PR 7; select — core PR 15 |
| LC-R.5a-6 | LightsceneRGB scene numbering, `off`, colour writes | COMMAND — skip if absent (no populated `sceneList`) | LightsceneRGB with configured scenes | Call up scenes 1..n from the Loxone app and record the exact `scene` value for each; with a configured block send the colour write and a scene-number write and watch the lights, then `scene` and `color` | Confirms: numbering starts where the spec says and the writes execute. Refutes: numbers start elsewhere — shift the reported number; the colour write is ignored — drop colour | light — core PR 7; scene — core PR 18 |

F#22 and LC-R.5a-6 say they run in the same session; both rows sit here.

## Session 5 — Command: switches, status, text (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#28 | Control locks (`jLocked`) and the command refusal | COMMAND | Any switch control | Lock a switch in the Loxone app (long press, lock, with a reason); watch its `locked` / `locked_by` / `lock_reason` attributes; try to switch it from Home Assistant; then unlock | Confirms: the attributes follow, the command fails with the locked message, and it works again after unlocking. Refutes: a wrong parse, or a lock that blocks a control the app can still switch | every platform's command path |
| F#25 | TextState `iconAndColor` payload | COMMAND | TextState (a Status block) — skip if absent | Change the block's status and watch the sensor's icon and colour attributes | Confirms: both follow the Loxone app. Refutes: adjust the parser | sensor — core PR 5 |
| F#31 | TextInput value state and command encoding | COMMAND — skip if absent (no TextInput) | TextInput (virtual text input) | Set the text entity once to `SET(Ap;Fav;4)` and once to `a/b?c#d e`; read the block's `text` state back; then change the text in Loxone Config and watch the entity follow | Confirms: the block holds both texts exactly as typed. Refutes: the percent-encoded form is stored literally — the Miniserver does not URL-decode | text — core PR 16 |

## Session 6 — Command: presence and message centre (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| LC-R.5a-2 | Presence bits and `presence/{on,off}` | COMMAND | PresenceDetector — skip if absent | Watch all status-word bits while you walk past the detector, while the room stays empty, and while the app shows presence; then call the presence on/off service (or the app's manual override) and watch detection and the attached lighting | Confirms: one named bit is 1 exactly while the app shows presence. Refutes: the other bit is the live one, or the input is never readable | binary_sensor — core PR 4; sensor — core PR 5 |
| LC-R.5a-10 | Sensor classification, message-centre severities, the `changed` epoch | COMMAND | Meter and percent controls; Message Center | Record the state names, units and details of each meter/percent control; trigger one warning and one error in the message centre and record the pushed payload keys plus one raw `changed` value before and after; compare each entity's device class and unit with the app's label | Confirms: the classification matches the app's labels and severities map 1:1. Refutes: a misclassified entry — move it to the override list | sensor — core PR 5; binary_sensor — core PR 4; Message Center sensors — core PR 26 |

## Session 7 — Command: media player (~20 min, may need two; all rows skip if absent — no Audioserver)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#5 | Audio zone power stream and on/off commands | COMMAND — skip if absent | AudioZoneV2 | Call `media_player.turn_on` and `media_player.turn_off` on a zone; watch the debug log for the outgoing command and the `power` / `playState` streams; leave the zone in the power state you found it in | Confirms: the app agrees the zone is on/off and the entity reads off while powered off. Refutes: the app does not change the zone — capture what the app sends | media_player — core PR 19 |
| F#6 | Audio zone mute read/write and polarity | COMMAND — skip if absent | AudioZoneV2 | Call `media_player.volume_mute` with and without `is_volume_muted`; mute and unmute the same zone in the app; watch the streams that carry mute | Confirms: the wire value changes exactly when the app mutes and the entity follows both directions. Refutes: an ignored command or an inverted flag | media_player — core PR 19 |
| F#7 | Audio zone source selection and stream shapes | COMMAND — skip if absent | AudioZoneV2 | Play something from two different sources; switch the source in the app and in Home Assistant; watch the real payloads of `source`, `sourceList`, `favouriteList` and `metadata`; record the zone's real `states` / `details` keys first | Confirms: the command selects the source and the media attributes follow. Refutes: the command is ignored or the streams carry another shape | media_player — core PR 19 |
| F#14 | Whether stop keeps `pause` as its substitute | COMMAND — skip if absent | AudioZoneV2 | Press stop on a media player entity during playback | Confirms: playback stops. Refutes: it only pauses where you expect stop — drop STOP or find the real verb | media_player — core PR 19 |
| LC-R.5a-4 | Zone power stream, `-1` sentinels, external volume, `tts` | COMMAND — skip if absent | AudioZoneV2 | With the player idle, playing and at minimum volume, write down the keys that appear and each zone's volume-mode bitmask; turn the zone on/off from the app and check which key changes; on an external-volume zone set a volume from Home Assistant; send one harmless `tts` text | Confirms: `power` tracks the app, `-1` is the only sentinel, an external-volume zone accepts only the step commands, `tts` is audible. Refutes: no `power` state, absolute volume accepted anyway, `tts` unwanted | media_player — core PR 19 |

## Session 8 — Command: buttons and rockers (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#18 | UpDownDigital rocker on-press semantics | COMMAND — skip if absent | UpDownDigital | With the control driving something observable (a scene output is fine), press the Up button once and watch the target; decide whether the wiring expects a latch or the momentary behaviour is acceptable | Confirms: the direction moves for the expected time and returns to rest. Refutes: the side stays latched with no Home Assistant-visible release | button — core PR 13 |
| LC-R.5a-9 | Rocker `PulseUp`/`PulseDown` and the real type string | COMMAND — skip if absent | UpDownDigital (and UpDownAnalog) | List every distinct `Type` string in a structure-file dump and copy the up/down input's exact string; watch which states change when the physical rocker is pressed up vs down; press each Home Assistant button and confirm the attached blind or lamp moves in that direction and only while pressed | Confirms: the type string matches and both buttons behave like the physical rocker. Refutes: `Message not handled` or the wrong direction | button — core PR 13 |

F#18 and LC-R.5a-9 say they bundle; both rows sit here.

## Session 9 — Command: climate (~20 min; most rows skip if absent — no room controller)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#4 | Legacy IRoomController mode table and commands | COMMAND — skip if absent (no legacy room controller) | IRoomController (legacy, non-V2) | Watch `mode`, `serviceMode` and the comfort temperature index while driving the controller from the app; then from Home Assistant set HVAC mode `off`, then `heat`, and a target temperature; confirm each effect in the app; return the controller to automatic | Confirms: the app agrees with each command's effect. Refutes: a `Message not handled` reply — fix the command shape | climate — core PR 10 |
| F#26 | Override-reason codes 9–20 wording | COMMAND — skip if absent | IRoomControllerV2 | Watch the Override Reason sensor while forcing a reason the app names (start a pause timer, or take a room's device offline); compare the app's wording with the sensor state; cancel the timer or bring the device back online | Confirms: the slug matches the app's wording for each forced reason. Refutes: remap the code in the one table | climate — core PR 10; sensor — core PR 5 |
| F#32 | The Schedule preset during and outside an override | COMMAND — skip if absent | IRoomControllerV2 | Start an override from the Loxone app and select Schedule in Home Assistant; also read `operatingMode` before and after selecting Schedule while already automatic with heating only; restore the controller afterwards | Confirms: the override ends and the operating mode is unchanged — note what it becomes. Refutes: `stopOverride` does not end a non-timer override | climate — core PR 10 |
| LC-R.5a-15 | Fallback temperature span when the structure file gives none | COMMAND — skip if absent | Room controller (IRoomControllerV2 or AC control) | Read one controller's details and states and note whether any temperature limit or step appears; compare with the app's sliders; from Home Assistant try to set 5 °C and 40 °C and see whether it accepts, clamps or refuses; restore the setpoint | Confirms: the limits come from the structure file, so the fallback never applies. Refutes: no limits in the data — record the values the app enforces | climate — core PR 10 |
| LC-R.5a-18 | AC control type string and what modes 1–5 mean | COMMAND — skip if absent; the Home Assistant half needs a climate build | AC control | List every distinct `Type` string in the structure file; on an AC control set each mode from the app and record `mode`, `operatingmodes`, `fanspeeds` and `airflows` raw; after implementation switch modes from Home Assistant and confirm the app shows the same mode | Confirms: the filter string matches and each mode lands on the same app mode. Refutes: a wrong spelling — one constant; a wrong mode table | climate — core PR 10 |

## Session 10 — Command: ventilation (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| LC-R.5a-3 | Ventilation: a durable stop and how a stopped unit reports | COMMAND | Ventilation (fan) | Write down the baseline states and the override duration; set the override duration to 300 s; call `fan.set_percentage` with 0 and read back `speed`, `activeTimerProfile`, `overwriteUntil`, `ventReason`; wait 330 s; set 40 % and choose the Automatic preset; if the app offers a stop, use it once and undo it the same way; restore the baseline | Confirms: the 0 % override stops the unit for the interval and the app agrees, or the app stop holds and names its command. Refutes: neither stops the unit — the fan keeps no on/off | fan — core PR 11 |

## Session 11 — Command: intercom (~20 min; all rows skip if absent — no intercom; door strike: one short pulse only)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#17 (intercom) | Intercom outputs, doorbell, answer and mute | COMMAND — skip if absent | Intercom / IntercomV2 | (a) Press the door-opener button once: the door releases once and re-locks on its own, the log shows one `pulse`. (b) Ring the bell: the Doorbell event gets one `ring` per ring, and a reboot while idle fires nothing. (c) Press Answer while it rings: the bell stops. (d) On an IntercomV2 toggle Mute: the block's output follows and the switch reflects `muted` | Confirms: each of (a)–(d) as described, no `Message not handled`. Refutes: an output ignores `pulse`, the bell edge is wrong, other state or command names | button — core PR 13; event — core PR 17; switch — core PR 1 and 9 |
| LC-R.5a-1 | One `ring` per doorbell press, including re-triggers | COMMAND — skip if absent | Intercom doorbell | Watch the intercom's output stream while pressing the bell twice in a row and then three times quickly — note the timestamps; with the event entity subscribed, press once, wait, press twice quickly, and count the rings | Confirms: one `ring` per press with matching timestamps. Refutes: the second press produces nothing — drive the event off a per-press signal | event — core PR 17; camera — core PR 23 |
| LC-R.5a-7 | Intercom snapshot URL and the doorbell alert image | COMMAND — skip if absent | Intercom / IntercomV2 camera | Fetch the URL from the alert push once in a browser on the LAN, with and without credentials — note the content type and any expiry, never paste a live URL into any record; press the doorbell and open the camera and the image entity in the dashboard | Confirms: the camera streams and the image entity shows the snapshot. Refutes: 401 — authenticate the fetch; 404 or expired — serve the pushed bytes | camera — core PR 23 |

## Session 12 — Command: windows and blinds (~20 min; moving parts stay in sight)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#24 | WindowMonitor decoding | COMMAND | WindowMonitor (window contacts, a lockable door) — skip if absent | Open, tilt and close a window; unlock, open and lock a lockable door; watch the `raw_state` attribute and the contact's three entities; compare with the app; leave the window closed and the door locked | Confirms: State follows closed / tilted / open, the window sensor is on for tilted and open, Lock is on while unlocked or open. Refutes: change the position parse and the lock parse | binary_sensor — core PR 4 |
| LC-R.5a-13 | What the sun automation reports after `shade` | COMMAND | Jalousie (blind) | Trigger the shade action from the app and watch the blind's automation state before, during and after the move; then choose Shade in Home Assistant and read the entity once the blind has stopped; move the blind back | Confirms: the option equals the reported off/auto value whenever the control reported one. Refutes: the control pushes nothing after shade — cosmetic only, no code change | select — core PR 15; cover — core PR 8 |

## Session 13 — Command: gate (~20 min; heavy moving part: path clear, in sight, app stop reachable)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#34 | Gate `stop` stops a moving gate | COMMAND | Gate | Watch `position` and `active` on the gate from the state feed; start opening from the Loxone app; press Stop in Home Assistant while it moves; watch `position` and `active`; open or close the gate fully afterwards | Confirms: the gate stops between the end positions, `active` clears and `position` settles where you stopped it. Refutes: the gate reverses or runs on to the far end | cover — core PR 8 |
| LC-R.5a-5 | Gate `manualPosition` orientation and the self-close report | COMMAND | Gate | With the app, open the gate halfway and record `actualPosition`; note the value at fully closed and fully open and which state changes during a self-close; the Home Assistant position write stays refused until the verified flag flips — the observation runs today | Confirms: 0 = closed / 100 = open and `actualPosition` tracks every move including self-close. Refutes: inverted — flip the mapping; only `doorState` moves — drive open/closed from it | cover — core PR 8 |

## Session 14 — Command: alarm and access (~20 min; highest safety: only a zone you can reset, disarm before you finish)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| LC-R.5a-12 | Alarm state before the first report, and the code prompt | COMMAND | Alarm (unsecured) | Restart Home Assistant with debug logging and note how long the alarm entity stays `unknown`; watch it through a restart and a network blip; arm the non-secured alarm once and disarm immediately — note whether the prompt is acceptable; during the exit delay, disarm once and note whether the panel leaves `arming` on its own | Confirms: the `unknown` window is short enough to be honest and the prompt matches the installation. Refutes: a long window or an in-the-way prompt | alarm_control_panel — core PR 12 |
| F#33 | Secured alarm with a letter in the visualisation password | COMMAND — skip if absent (the house alarm is unsecured) | Alarm (secured) | Set a visualisation password with letters; arm away from the card with the default option; switch the option to `number` and confirm the keypad appears and a digits-only password still works; disarm immediately after each arm; never record the password | Confirms: the text field arms with the letter code. Refutes: revisit the option's default with the owner | alarm_control_panel — core PR 12 |
| F#21 | NFC `codeDate` format and the auth-event trigger | COMMAND — skip if absent | NfcCodeTouch reader | With debug logging on, authenticate once at the reader — record nothing of the credential; watch the `codeDate` raw value, the Code Date sensor and the auth event payload; note what a reconnect's initial push does; after a restart, check that the first tap fires exactly one event | Confirms: the parse yields the actual authentication instant and one event per authentication lands. Refutes: another date format — correct the parser; a separate stream is the reliable marker | event — core PR 17; sensor — core PR 5 |
