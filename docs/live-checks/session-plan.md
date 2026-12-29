# Live-check session plan

This plan sorts **42 of the 83 open entries** of `LIVE-CHECKS.md` — the `F#`
rows, `LC-I.B1-1` and the `LC-R.5a` sweep — into sessions of about 20
minutes. The other 41 open entries are listed at the end under
"Not yet planned", each with the reason it is not planned here. You run every
check in person, in the Loxone app and in Home Assistant. No agent runs any of
it. Each row cites its check id; the full doubt, pass and fail text lives in
that check's entry in `LIVE-CHECKS.md`, where later notes and amendments
override the original "Test" text.

## Ground rules

- Turn on debug logging first: the `logger:` block at the top of
  `LIVE-CHECKS.md`. Know what that log holds: it records **outgoing commands
  only**, one `sent <command>` line per command — it logs no replies and no
  pushed values (`LIVE-CHECKS.md` §WP-B.21). To watch raw pushed states, run
  `aioloxone raw` (optionally `--uuid <control>`): it prints every state
  update and event, one per line, and only listens — it never sends a command.
- A `Code 200` reply proves nothing. Read the state back, in the app or in
  the entity.
- Record the Miniserver generation and firmware with every result.
- No serial, MAC (except the three-octet prefix of LC-I.B1-1), IP, host name,
  user name, password or NFC credential (`lastcode`, `lasttag`, `events`,
  `lastid`, `nfcLearnResult`) goes into any record.
- Rows marked **skip if absent** need a control type or a configuration the
  house may not have. Skip them and note which you skipped.
- Rows marked **gated on …** name the flag or check that opens the step; run
  only the part that ships today.
- Rows marked **ask before running** name a point where the check's entry text
  and the shipped integration disagree; the row says what ships instead. Do
  not run that half until the orchestrator answers.
- Safety for command rows: gates, blinds and covers stay in sight with a stop
  reachable (the Loxone app on your phone counts). A door strike gets one
  short pulse, never a held one. Alarm rows: work only on a zone you can
  disarm immediately, and disarm before you finish. Climate rows: return
  every controller to `auto` when done. Ventilation rows: restore the
  baseline states. Every row that moves a cover, blind or gate, or unlocks or
  arms a door, intercom, alarm or secured control, carries a **bold first
  line** saying what physically happens; those rows sit in the last sessions.

Kind: **OBSERVE** means you only look at states, attributes, logs or dumps.
**COMMAND** means a step changes hardware state — a Home Assistant action, a
Loxone app action, or a physical actuation such as pressing the bell or
opening a window.

## Session 1 — Observe: quick looks in Home Assistant (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| LC-I.B1-1 | Gen 1 DHCP matcher: the OUI prefix of the house Miniserver's MAC | OBSERVE | None — router client list | Read the MAC's first three octets in the router's client list; record the prefix only | Confirms: `50:4F:94` — the matcher stays. Refutes: `EE:E0:00` — add that matcher | DHCP discovery — core PR 2 |
| F#16 | `InfoOnlyDigital` device-class keyword tables | OBSERVE | InfoOnlyDigital — skip if absent | Inspect a few controls' `details.text` and category name; compare each binary sensor's `device_class` with what you would expect | Confirms: classes match, or stay classless where nothing fits. Refutes: a labelled control classless or wrongly classed | binary_sensor — core PR 4 |
| F#17 (sensor) | Tracker `entries` payload shape | OBSERVE | Tracker (e.g. an Alarm's sensors tracker) — skip if absent | With `aioloxone raw --uuid <tracker>` running, watch the raw `entries` message while tracked items change; compare it line by line with the sensor's `entries` attribute (the debug log never shows this payload — it holds outgoing commands only) | Confirms: state and attributes match the raw payload. Refutes: another shape (objects, numeric codes) | sensor — core PR 5; event — core PR 17 |
| F#23 | Whether a PresenceDetector publishes illuminance and noise | OBSERVE | PresenceDetector — skip if absent | Look at a real detector's `states` in a diagnostics or structure dump | Confirms: neither key present — delete the sub-sensor path. Refutes: a firmware publishes them — record version and format | sensor — core PR 5 |
| LC-R.5a-16 | The JSON types boolean-ish states really arrive in | OBSERVE | InfoOnlyDigital, PresenceDetector, SmokeAlarm, jalousie flags, NFC `deviceState` | With `aioloxone raw` running for one minute while the house runs, record the JSON type and literal value of each boolean-ish state (NFC credential states stay redacted) | Confirms: every value decodes as intended. Refutes: a spelling or type the decoder reads as no information | shared decoder — core PR 1 files |

## Session 2 — Observe: structure and naming review (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| LC-R.5a-8 | The mood id spelling inside the scene unique id | OBSERVE | LightControllerV2 moods (structure file) | List the moods from the structure file; note the id key and its case (mask names and serials; hash the ids or keep the file private) | Confirms: lower-case hex UUIDs as assumed. Refutes: another spelling — build the unique id from the observed string | scene unique ids — core PR 18; takeover migration |
| LC-R.5a-11 | Entity names, model labels, enabled-by-default set | OBSERVE | All — entity list review | Read the entity list of a few representative rooms and the device cards' model fields; note any name you would not write yourself | Confirms: every entity recognisable in one read. Refutes: names to change — one rule in the entity base | entity base naming — core PR 1 files |
| F#19 | Whether the four non-meter energy controls' real `states`/`details` match the documented per-type lists | OBSERVE — volunteer-only (the house's meters are all legacy `Meter`) | EnergyManager, EnergyManager2, PowerUnit, Wallbox | From a volunteer's live structure file, dump any of the four controls' `states` and `details` and compare them against the v17 per-type state lists (EnergyManager p. 60, EnergyManager2 p. 61, PowerUnit p. 143, Wallbox2 p. 41) exactly, including the format keys; one capture settles library `LC-A.12-3` too | Confirms: an exact match — the per-type lists stand. Refutes: different state names or format keys — missing data, never a crash. Note: WP-B.12 settled that the four types have no meter registers; the old "registers appear" pass text is superseded | energy sensors — core PR 6 |
| LC-R.5a-14 | Weather condition ids, wind direction, forecast cadence | OBSERVE — skip if absent (no weather subscription) | Weather service | Let one weather update arrive and note `weatherType`, `windDirection` and the forecast timestamps — from the weather entity's attributes or `aioloxone raw`, not the debug log (it holds outgoing commands only); over a day compare condition, wind and precipitation with the app and the sky | Confirms: each id maps to a sensible condition, the bearing is degrees, entries are hourly. Refutes: a wrong id meaning, cardinal strings, gaps | weather — core PR 22 |

## Session 3 — Command: light pickers (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#13 | Integer `pickerType` mapping; cold-start Kelvin | COMMAND | ColorPickerV2 (integer-type half: skip if absent) | Turn a picker on from cold (no prior temperature) from Home Assistant; on a Miniserver that reports integer picker types, confirm each picker is created as the right entity class | Confirms: right class per type; a plausible warm-neutral cold start. Refutes: a wrong class or an unpleasant default | light — core PR 7 |
| F#30 | Colour-temperature span from TWMin/TWMax; plain TunableWhite turn-on | COMMAND | ColorPickerV2; TunableWhite picker — skip if absent | From Home Assistant set one RGB picker to 2200 K and read the `color` state back; where a TunableWhite picker exists, do a plain turn-on and check it returns at the previous level | Confirms: the light goes warm white and `color` reads `temp(<b>,2200)`; the TunableWhite turn-on restores the previous level. Refutes: it clamps at 2700 K — record the real floor; the TunableWhite stays dark | light — core PR 7 |

## Session 4 — Command: light controllers and scenes (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#29 | The one open half: a plain turn-on lights the room bright (mood 777) | COMMAND | LightControllerV2 — the one controller whose circuit stayed dark under 777 | On that one controller, send a plain `light.turn_on` from Home Assistant and watch whether the room lights bright; off (mood 778), `changeTo/777` and manual mode are already confirmed (2026-11-20) — do not re-run them | Confirms: the room lights bright. Refutes: it stays dark — likely that mood's configuration, not the command; record which | light — core PR 7 |
| F#22 | LightsceneRGB on/off authority: which colour source the entity reads | COMMAND — skip if absent (no LightsceneRGB) | LightsceneRGB | Turn the light on with a plain power on from Home Assistant, then off; record `color`, `activeScene` and `red`/`green`/`blue` at each step with `aioloxone raw --uuid <block>`; compare which source the entity's on/off follows (`color` first, then `activeScene`) with what the lamps do; if a populated `sceneList` exists, note its shape — the Scene select is read-only and refuses a choice until F#22 / LC-R.5a-6 confirm the write path | Confirms: on/off agrees with the lamps; record which of `color` / the channels is authoritative while on (on 2026-11-20 they disagreed: `hsv(0,0,100)` vs 10 per channel). Refutes: the entity reads a source that disagrees with the lamps. No step sends a colour write — the light ships on/off only and `red/50` was a no-op on 2026-11-20 | light — core PR 7; select — core PR 15 |
| LC-R.5a-6 | LightsceneRGB scene numbering and `off` | COMMAND — skip if absent (no populated `sceneList`) | LightsceneRGB with configured scenes | Call up scenes 1..n from the Loxone app and record the exact `scene` value for each (on 2026-11-20: on → 1, off → 0, −1 before the first switch since connect). **Ask before running** the write half — the entry's "send the colour write and a scene-number write" has no shipped sender: no entity sends either, and `red/50` was already a no-op | Confirms: numbering starts where the spec says. Refutes: numbers start elsewhere — shift the reported number; the colour write is ignored — drop colour | light — core PR 7; scene — core PR 18 |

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
| LC-R.5a-2 | Presence bits and the manual override | COMMAND | PresenceDetector — skip if absent | Watch all status-word bits while you walk past the detector, while the room stays empty, and while the app shows presence; then use the Loxone app's manual override and watch detection and the attached lighting. **Ask before running**: the entry's presence on/off action does not exist — no such action is registered and no PresenceDetector switch ships; the app override is the usable path today | Confirms: one named bit is 1 exactly while the app shows presence. Refutes: the other bit is the live one, or the input is never readable | binary_sensor — core PR 4; sensor — core PR 5 |
| LC-R.5a-10 | Sensor classification, message-centre severities, the `changed` epoch | COMMAND | Meter and percent controls; Message Center | Record the state names, units and details of each meter/percent control; trigger one warning and one error in the message centre and record the pushed payload keys plus one raw `changed` value before and after; compare each entity's device class and unit with the app's label | Confirms: the classification matches the app's labels and severities map 1:1. Refutes: a misclassified entry — move it to the override list | sensor — core PR 5; binary_sensor — core PR 4; Message Center sensors — core PR 26 |

## Session 7 — Command: media player (~20 min, may need two; all rows skip if absent — no Audioserver)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#5 | Audio zone power stream: which key tracks on/off | COMMAND — skip if absent | AudioZoneV2 | Turn the zone on and off from the Loxone app and watch `power` / `playState` with `aioloxone raw --uuid <zone>`; record which key changes. **Ask before running** the Home Assistant half — the entry says call `media_player.turn_on` / `turn_off`, but the entity advertises neither feature while F#5 is open (`media_player.py`); entry and shipped code disagree | Confirms: `power` tracks the app (the likely fix reads power from `power`). Refutes: no `power` state — read power from `playState`/`clientState` | media_player — core PR 19 |
| F#6 | Audio zone mute: which stream carries it | COMMAND — skip if absent | AudioZoneV2 | Mute and unmute the same zone in the Loxone app and watch the streams that carry mute with `aioloxone raw`. **Ask before running** the Home Assistant half — the entry says call `media_player.volume_mute`, but no mute feature is advertised (`media_player.py`); entry and shipped code disagree | Confirms: the wire value changes exactly when the app mutes. Refutes: the stream encodes mute differently (e.g. `1` means unmuted) | media_player — core PR 19 |
| F#7 | Audio zone source and now-playing streams | COMMAND — skip if absent | AudioZoneV2 | Record the zone's real `states` / `details` keys first; play something from two different sources and switch the source in the Loxone app; watch the real payloads of `source`, `sourceList`, `favouriteList` and `metadata` with `aioloxone raw`. **Ask before running** the Home Assistant half — the entry says switch the source in Home Assistant, but no source selection ships (the module docstring says sources and now-playing do not exist here); entry and shipped code disagree | Confirms: the app's source switch is visible in the streams. Refutes: the streams carry another shape or are absent — adjust or drop the helpers | media_player — core PR 19 |
| F#14 | Whether stop keeps `pause` as its substitute | COMMAND — skip if absent | AudioZoneV2 | Press stop on a media player entity during playback | Confirms: playback stops. Refutes: it only pauses where you expect stop — drop STOP or find the real verb | media_player — core PR 19 |
| LC-R.5a-4 | Zone power stream, `-1` sentinels, external volume, `tts` | COMMAND — skip if absent | AudioZoneV2 | With the player idle, playing and at minimum volume, write down the keys that appear and each zone's volume-mode bitmask (with `aioloxone raw`); turn the zone on/off from the app and check which key changes. **Ask before running** the two write halves — the `tts` action is not registered until this check passes, and `VOLUME_SET` is withheld from zones that do not accept absolute volume (`media_player.py`), so neither step can run as the entry writes it; whether the owner wants `tts` at all is a question, not a command | Confirms: `power` tracks the app, `-1` is the only sentinel. Refutes: no `power` state, another sentinel | media_player — core PR 19 |

## Session 8 — Command: climate (~20 min; most rows skip if absent — no room controller)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#4 | Legacy IRoomController mode table (read side) | COMMAND — skip if absent (no legacy room controller) | IRoomController (legacy, non-V2) | Watch `mode`, `serviceMode` and the comfort temperature index while driving the controller from the Loxone app; compare the reported codes with the app's modes. **Gated on F#4 passing**: the Home Assistant write half (HVAC mode, target temperature) stays refused — the legacy family ships read-only behind `LEGACY_ROOM_CONTROLLER_VERIFIED = False` (`climate.py`) | Confirms: the reported codes match the app's modes (the read table). Refutes: a code the read table maps wrongly | climate — core PR 10 |
| F#26 | Override-reason codes 9–20 wording | COMMAND — skip if absent | IRoomControllerV2 | Watch the Override Reason sensor while forcing a reason the app names (start a pause timer, or take a room's device offline); compare the app's wording with the sensor state; cancel the timer or bring the device back online | Confirms: the slug matches the app's wording for each forced reason. Refutes: remap the code in the one table | climate — core PR 10; sensor — core PR 5 |
| F#32 | The Schedule preset during and outside an override | COMMAND — skip if absent | IRoomControllerV2 | Start an override from the Loxone app and select Schedule in Home Assistant; also read `operatingMode` before and after selecting Schedule while already automatic with heating only; restore the controller afterwards | Confirms: the override ends and the operating mode is unchanged — note what it becomes. Refutes: `stopOverride` does not end a non-timer override | climate — core PR 10 |
| LC-R.5a-15 | Fallback temperature span when the structure file gives none | COMMAND — skip if absent | Room controller (IRoomControllerV2 or AC control) | Read one controller's details and states and note whether any temperature limit or step appears; compare with the app's sliders; from Home Assistant try to set 5 °C and 40 °C and see whether it accepts, clamps or refuses; restore the setpoint | Confirms: the limits come from the structure file, so the fallback never applies. Refutes: no limits in the data — record the values the app enforces | climate — core PR 10 |
| LC-R.5a-18 | AC control type string and what modes 1–5 mean | COMMAND — skip if absent | AC control | List every distinct `Type` string in the structure file; on an AC control set each mode from the app and record `mode`, `operatingmodes`, `fanspeeds` and `airflows` raw (with `aioloxone raw`); then switch modes from Home Assistant — the AC entity ships with mode writes (`climate.py`) — and confirm the app shows the same mode; if no AC entity appears although an AC control exists, the type-string spelling is the answer (the library registers `AcControl`; a file spelling `ACControl` matches nothing) — record it | Confirms: the filter string matches and each mode lands on the same app mode. Refutes: a wrong spelling — one constant; a wrong mode table | climate — core PR 10 |

## Session 9 — Command: ventilation (~20 min)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| LC-R.5a-3 | Ventilation: does a 0 % override physically stop the unit, and does the app offer a stop | COMMAND | Ventilation (fan) | Write down the baseline states (`speed`, `mode`, `activeTimerProfile`, `overwriteUntil`, `ventReason`) and the override duration option; precondition: `activeTimerProfile` is −2, or note the running profile's index and `overwriteUntil` for the restore; set the override duration to 300 s; call `fan.set_percentage` with 0 — **stand at the unit and note whether the fans physically stop** (the 2026-11-20 run settled the state read-backs; nobody watched the unit); read back the five states; wait 330 s and read back; set 40 % and choose the Automatic preset; if the app offers a stop, use it once, record the five states and undo it the same way; restore the baseline (Automatic, the duration back to its baseline value, the running profile re-selected if one was noted) | Confirms: the 0 % override physically stops the unit for the interval and the app agrees, or the app stop holds and names its command. Refutes: neither stops the unit — the fan keeps no on/off | fan — core PR 11 |

## Session 10 — Command: intercom (~20 min; all rows skip if absent — no intercom; the doorbell rings at the door; the door-opener step sits in session 14)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#17 (intercom) | Intercom doorbell, answer and mute (steps b–d) | COMMAND — skip if absent | Intercom / IntercomV2 | **The doorbell rings at the door; no strike is driven in this session.** (b) Ring the bell: the Doorbell event gets one `ring` per ring, and a reconnect while idle fires nothing — prefer a reconnect (reload the entry); a Miniserver reboot interrupts the whole house, so flag it if you choose one. (c) Press Answer while it rings: the bell stops. (d) On an IntercomV2 toggle Mute: the block's output follows and the switch reflects `muted`. Step (a), the door opener, sits in session 14; step (e), the legacy output switches, is takeover work (the takeover's "not continued" case) and is not run in this plan | Confirms: each of (b)–(d) as described, no `Message not handled`. Refutes: the bell edge is wrong, an output ignores its command, other state or command names | button — core PR 13; event — core PR 17; switch — core PR 1 and 9 |
| LC-R.5a-1 | One `ring` per doorbell press, including re-triggers | COMMAND — skip if absent | Intercom doorbell | **The doorbell rings at the door.** Watch the intercom's output stream while pressing the bell twice in a row and then three times quickly — note the timestamps; with the event entity subscribed, press once, wait, press twice quickly, and count the rings | Confirms: one `ring` per press with matching timestamps. Refutes: the second press produces nothing — drive the event off a per-press signal | event — core PR 17; camera — core PR 23 |
| LC-R.5a-7 | Intercom snapshot URL and the doorbell alert image | COMMAND — skip if absent | Intercom / IntercomV2 camera | **The doorbell rings at the door.** Fetch the URL from the alert push once in a browser on the LAN, with and without credentials — note the content type and any expiry, never paste a live URL into any record; press the doorbell and open the camera entity in the dashboard. **Gated on LC-B.22-3** the image-entity half — no image platform ships and LC-B.22-3 says "blocked, do not run yet", so the entry's "open the image entity" cannot run today (**ask before running**) | Confirms: the camera streams. Refutes: 401 — authenticate the fetch; 404 or expired — serve the pushed bytes | camera — core PR 23 |

## Session 11 — Command: buttons and rockers (~20 min; moved next to windows and blinds; moving parts stay in sight with a stop reachable — the Loxone app on your phone counts; prefer a lamp or scene output over a blind)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#18 | UpDownDigital rocker on-press semantics | COMMAND — skip if absent | UpDownDigital | **This can move the attached blind or load: watch the target, and if it keeps moving after the press, stop it from the Loxone app or press the opposite direction.** With the control driving something observable (a lamp or scene output is fine — prefer those over a blind), press the Up button once and watch the target — note whether it keeps moving after the press (the latch doubt); decide whether the wiring expects a latch or the momentary behaviour is acceptable | Confirms: the direction moves for the expected time and returns to rest. Refutes: the side stays latched with no Home Assistant-visible release | button — core PR 13 |
| LC-R.5a-9 | Rocker `PulseUp`/`PulseDown` and the real type string | COMMAND — skip if absent | UpDownDigital (and UpDownAnalog) | **This can move the attached blind or lamp: watch it, and if it keeps moving, stop it from the Loxone app.** List every distinct `Type` string in a structure-file dump and copy the up/down input's exact string; watch which states change when the physical rocker is pressed up vs down; press each Home Assistant button and confirm the attached blind or lamp moves in that direction and only while pressed | Confirms: the type string matches and both buttons behave like the physical rocker. Refutes: `Message not handled` or the wrong direction | button — core PR 13 |

F#18 and LC-R.5a-9 say they bundle; both rows sit here.

## Session 12 — Command: windows and blinds (~20 min; moving parts stay in sight)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#24 | WindowMonitor decoding | COMMAND | WindowMonitor (window contacts, a lockable door) — skip if absent | **Hand-operated: you open the window and unlock the door yourself; no motor or strike is driven.** Open, tilt and close a window; unlock, open and lock a lockable door; watch the `raw_state` attribute and the contact's three entities; compare with the app; leave the window closed and the door locked | Confirms: State follows closed / tilted / open, the window sensor is on for tilted and open, Lock is on while unlocked or open. Refutes: change the position parse and the lock parse | binary_sensor — core PR 4 |
| LC-R.5a-13 | What the sun automation reports after `shade` | COMMAND | Jalousie (blind) | **This moves the blind.** Trigger the shade action from the app and watch the blind's automation state before, during and after the move; then choose Shade in Home Assistant and read the entity once the blind has stopped; move the blind back | Confirms: the option equals the reported off/auto value whenever the control reported one. Refutes: the control pushes nothing after shade — cosmetic only, no code change | select — core PR 15; cover — core PR 8 |

## Session 13 — Command: gate (~20 min; heavy moving part: path clear, in sight, app stop reachable)

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#34 | Gate `stop` stops a moving gate | COMMAND | Gate | **This moves the gate.** Watch `position` and `active` on the gate from the state feed; start opening from the Loxone app; press Stop in Home Assistant while it moves; watch `position` and `active`; open or close the gate fully afterwards | Confirms: the gate stops between the end positions, `active` clears and `position` settles where you stopped it. Refutes: the gate reverses or runs on to the far end | cover — core PR 8 |
| LC-R.5a-5 | Gate `position` orientation and the self-close report | COMMAND | Gate | **This moves the gate; end with it closed.** With the app, open the gate halfway and record `position` — the Gate's documented state, 0 = closed and 1 = open (`actualPosition` is not a Gate state, per the entry's WP-B.8 note); note the value at fully closed and fully open and which state changes during a self-close; **gated on LC-R.5a-5 passing** the Home Assistant position write — it stays refused until `GATE_POSITION_VERIFIED` flips, so the observation runs today; end with the gate closed | Confirms: 0 = closed / 1 = open and `position` tracks every move including self-close. Refutes: inverted — flip the mapping; only `doorState` moves — drive open/closed from it | cover — core PR 8 |

## Session 14 — Command: alarm and access (~20 min; highest safety)

Before anything is armed: have the Loxone app open and logged in on a phone in
hand — that is the abort path at every step, prepared *before* anything is
armed. Tell everyone in the house (and the neighbours) before starting. If the
installation dials an alarm-receiving centre or drives external sirens,
pre-notify or disconnect them first. Work only on a zone you can disarm
immediately, disarm before you finish, and never end with the block armed
while you move inside the house. Arm **home** only in this session — never
Arm away — except the F#33 row, which needs Arm away and carries its own
warning.

| Id | What it verifies | Kind | Hardware (control type) | Steps | Confirms / refutes | Unblocks |
|---|---|---|---|---|---|---|
| F#17 (intercom), step (a) | The door opener releases the strike once | COMMAND — skip if absent | Intercom / IntercomV2 door output | **This unlocks the door: the strike releases once.** Stand at the door; press the door-opener button once; the door releases once and re-locks on its own — check that it re-locks; the debug log shows one `pulse` on the output's uuid (outgoing commands are what the log holds). One short pulse, never a held one | Confirms: the door releases once and re-locks; one `pulse` in the log. Refutes: an output ignores `pulse` (firmware before 8.0 on a legacy `Intercom`) — the press needs `on` followed by `off` | button — core PR 13 |
| LC-R.5a-12 | Alarm state before the first report, and the code prompt | COMMAND | Alarm (unsecured) | **This arms the house alarm: the siren can sound.** Restart Home Assistant with debug logging and note how long the alarm entity stays `unknown`; watch it through a restart and a network blip; arm the non-secured alarm once with **Arm home** — never Arm away (away leaves interior motion armed and your own movement sets off the siren) — and disarm immediately; note whether the code prompt is acceptable; during the exit delay note whether the panel shows `arming` while `armed_at` points at a moment in the future, then disarm once during the exit delay and note whether the panel leaves `arming` on its own or waits for a push | Confirms: the `unknown` window is short enough to be honest and the prompt matches the installation. Refutes: a long window or an in-the-way prompt | alarm_control_panel — core PR 12 |
| F#33 | Secured alarm with a letter in the visualisation password | COMMAND — skip if absent (the house alarm is unsecured) | Alarm (secured) | **This arms a secured alarm with Arm away: interior motion stays armed and your own movement can set off the siren.** Set a visualisation password with letters; arm away from the card with the default option; switch the option to `number` and confirm the keypad appears and a digits-only password still works; disarm immediately after each arm; never record the password | Confirms: the text field arms with the letter code. Refutes: revisit the option's default with the owner | alarm_control_panel — core PR 12 |
| F#21 | NFC `historyDate`/`codeDate` formats and the auth-event trigger | COMMAND — skip if absent | NfcCodeTouch reader | **You authenticate at the reader (tap or code); if this reader drives a door strike, that unlocks the door — stand at the door.** With `aioloxone raw --uuid <reader>` running, tap a tag or enter a code once — record nothing of the credential; check the "Last access" sensor shows that minute in 2026 (not 2065, not 1970) and "Codes last changed" does not move; check exactly one `access_granted`/`access_denied` event appears with at most a `user` attribute; edit codes in the app — "Codes last changed" moves and fires nothing; restart Home Assistant — no event; the first tap after the restart fires exactly one event, never the reader's older history. No sensor is called "Code Date": the sensors are "Codes last changed" (`codeDate`) and "Last access" (`historyDate`), and the auth event watches `historyDate`, not `codeDate` | Confirms: the parse yields the actual authentication instant and one event per authentication lands; the first value after connecting fires nothing. Refutes: another date format — correct the parser; a separate stream is the reliable marker | event — core PR 17; sensor — core PR 5 |

## Not yet planned

This plan covers **42 of the 83 open entries** in `LIVE-CHECKS.md`. The other
**41 open entries** are listed here with the reason each is not planned; they
are deliberately not planned in this document. Two further items are noted at
the end.

- **Owner-runnable at the house, left for a follow-up plan** (several need a
  drilled alarm, a Config deploy or a week of watching, which does not fit a
  20-minute session): `LC-B.20-1` (needs its own siren session with the
  pre-flight its entry demands), `LC-B.16-1`, `LC-B.16-2`, `LC-B.25-1`,
  `LC-I.B29-2`, `LC-I.B4-1`, `LC-I.F8-3`, `LC-B.7-1`, `LC-B.13-1`,
  `LC-B.13-2`, `LC-B.13-3`, `LC-B.15-1`, `LC-I.F9-2`, `LC-I.F9-3`,
  `LC-I.F9-4`, `LC-I.F9-6`, `LC-I.F9-5` (partly open; its remaining half is a
  filed spec-owner question, not a hardware run).
- **Volunteer-only — the house lacks the hardware or service:** `LC-I.F9-1`,
  `LC-B.14-1`, `LC-B.21-1`, `LC-B.21-2`, `LC-B.21-3` (no Audioserver),
  `LC-I.I1-2`, `LC-B.22-1`, `LC-B.22-2` (no intercom), `LC-I.G11-1`,
  `LC-I.G11-2` (no room controller V2), `LC-B.18-1` (no Slider, ValueSelector
  or UpDownAnalog), `LC-B.19-1` (no TextInput), `LC-B.23-1` (no weather
  subscription; its steps 1–4 stay open), `LC-C.1-1` (needs a smartmacherei
  install), `LC-B.27-1` (numeric half; the boolean half can run at home).
- **Post-takeover — needs a real takeover or a legacy install side by
  side:** `LC-I.F7-2`, `LC-I.F7-3`, `LC-I.I1-1`, `LC-C.3-1`, `LC-C.3-2`
  (partly open; the dry run passed, the real-takeover cross-check awaits),
  `LC-C.6-1`.
- **Gated on library work:** `LC-I.G10-1` (library CG-F12-4 `token_rights`),
  `LC-B.22-3` (library CG-F12-3 / `LC-F.12-5` — blocked, do not run yet).
- **Blocked on this house's Miniserver:** `LC-I.B29-1` (partly open; the app
  token is refused the `/jdev/sys/info` read — re-run once the integration's
  user holds the right).

Notes:

- `LC-B.25-2` is **partly run**, not open: its restart step passed on
  2026-11-20; the deploy and overnight steps were not run. It is not counted
  among the 83.
- The integration-side steps of the library's `LC-A.11-6` (`LIVE-CHECKS.md`
  §WP-B.10) send commands and are not planned here either; they would fit the
  ventilation session.
