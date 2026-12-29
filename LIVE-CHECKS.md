# LIVE-CHECKS

This file tracks hardware questions for the `loxone_miniserver` integration — every
behaviour that is inferred rather than proven on a real Miniserver, and that only the
owner can settle by observing real hardware. **Agents never run checks; the owner does**
(AGENTS.md rule 1: no agent ever contacts the Miniserver or Home Assistant). Entries
ported from the legacy project's own live-check log keep that log's number as `F#<n>`
(so two entries can carry the same number — the two `F#17` rows; cite the subject with
the number); new entries here are `LC-<WP>-<n>`. Protocol-level checks (`F#8`–`F#12`,
`F#15`, `F#20` in that log's numbering) are not ported — they belong to `aioloxone`.
Every ported row was restated in this repository's own words: the observation, the doubt
and the expected effect are kept, no pointer into another project's source is. Each open
row says what its answer settles here, under **Settles**; a row the owner has already
closed carries its dated result instead. Each entry names the work package (`WP-B.<n>`)
that will resolve it. Results hold only for the Miniserver
generation and firmware pair recorded with them.

42 of the 83 open checks are sorted into owner sessions in
[docs/live-checks/session-plan.md](docs/live-checks/session-plan.md); the other 41 are listed at
the end of that plan with the reason each is not planned.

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
sends a command). NFC reader credential states (`lastcode`, `lasttag`, `events`,
`lastid`, `nfcLearnResult` — the library's SR-7.1 table, five names) stay redacted
everywhere.

---

## Blocking — these send commands to hardware

### F#4. climate: legacy `IRoomController` mode table and commands (PC-26, upstream #530)

- **Owned by:** WP-B.9
- **Settles:** the legacy room-controller mode table and the climate platform's two
  command paths for it (set HVAC mode, set target temperature) —
  `docs/spec/entities/climate.md` §2.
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
  but see the `Code 200` caveat under F#27) → fix the command shape where the climate
  platform builds the mode command and the temperature command (one place each).
- **Why it matters:** wrong mode commands silently put heating/cooling into the wrong
  operating mode.
- **Where (WP-B.9):** `climate.LoxoneRoomController` — read through
  `climate.LEGACY_MODE_TO_HVAC` (service mode 1 wins, unknown codes off); the
  writes are the library's `command_service` / `command_for_mode` /
  `command_set_temperature` (index from `temperature_id_for`). Because this
  check is open, the family ships **read-only** behind the single flag
  `climate.LEGACY_ROOM_CONTROLLER_VERIFIED = False` (`climate.md` §2); the
  test `test_the_legacy_write_table_round_trips_once_f4_passes` pins the
  table the flag opens. Pass → flip the flag; the argument form itself is
  library `LC-A.11-4`.
- **Result:** open. Not testable on the 2026-09-10 installation (no legacy
  room-controller block there).

### F#5. media_player: audio zone on-off commands (WP-6.7, PC-43)

- **Owned by:** WP-B.21
- **Settles:** which stream carries an audio zone's power and which command turns it on
  and off — `docs/spec/entities/media_player.md` §2 and §3.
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
- **Settles:** the mute read and the `volume_mute` write, including whether the flag is
  inverted — `docs/spec/entities/media_player.md` §2 and §3.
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
- **Settles:** whether source selection and now-playing exist at all, and in which
  streams — `docs/spec/entities/media_player.md` §4; it decides whether a source list
  ships or stays out.
- **The doubt:** [I] `select_source` sent `source/<name>`; the `sourceList` /
  `favouriteList` streams are assumed to push JSON name lists; the `metadata` stream is
  assumed to be a JSON object with `title` / `artist` / `album`. Structure file (v16,
  2026-10): none of `mute`, `source`, `sourceList`, `favouriteList` or `metadata` is a
  documented state, and neither `mute`/`unmute` nor `source/<name>` is a documented
  command; `details` documents no `sources` or `favourites` either. The
  `LoxoneConfig.exe` serializer (2026-10 reverse-engineering pass) writes none of
  `favouriteList`, `favourites`, `fadeIn`, `fadeOut` or `metadata`, so those branches
  cannot fire on a Miniserver configured by it. The legacy project's audio-zone fixture
  encoded these keys, so its own tests passed against a shape no real Miniserver is
  known to send. Favourites are probably played with `playZoneFav/{id}`; track metadata comes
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
- **Settles:** whether `pickerType` is read as the documented strings only or also as
  the integers 0/1/2, and the cold-start Kelvin constant a picker with no prior
  temperature turns on with — `docs/spec/entities/light.md` §4.
- **The doubt:** the legacy integration also mapped integer `pickerType` values
  (`0 = RGB`, `1`/`2 = kelvin`), and a 4000 K constant is a chosen cold-start default
  for turning on a picker with no prior temperature. Half settled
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
- **WP-B.6 (2026-11-11):** pickers read `pickerType` through the library's `PickerType`
  (the three strings only); any other value — an integer included — builds a
  brightness-only light (`light.picker_color_modes`), the one place to change when this
  check names the integer mapping. The cold-start Kelvin is the library's
  `DEFAULT_TURN_ON_KELVIN` (4000), clamped into the picker's range.
- **Result:** open.

### F#14. media_player: stop uses `pause` (PC-43)

- **Owned by:** WP-B.21
- **Settles:** whether the stop feature keeps sending `pause` as its accepted
  substitute or is dropped from the feature list — `docs/spec/entities/media_player.md`
  §3.
- **The doubt:** [I] `MediaPlayerEntityFeature.STOP` is implemented by sending `pause`,
  because no distinct stop command is known for AudioZoneV2.
- **Test (owner runs it):** press stop on a media player entity.
- **Pass:** playback stops.
- **Fail:** only pauses where the user expects stop → drop STOP or find the real verb.
- **Result:** open.

### F#16. binary_sensor: `InfoOnlyDigital` device-class inference table (WP-6.4, #402)

- **Owned by:** WP-B.13
- **Settles:** the keyword tables that give an information-only digital control a device
  class — `docs/spec/entities/binary_sensor.md` §3.
- **The doubt:** [I] the keyword tables are a guess at the labels and category names
  LoxConfig authors actually use. Expected outcomes were pinned in the legacy project's
  own tests with hand-derived literals; coverage of the tables themselves is an
  assumption.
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
- **Settles:** how the tracker `entries` payload is parsed into the sensor's state and
  attributes — `docs/spec/entities/sensor.md` §4 (and the event entity's line diffing,
  `docs/spec/entities/event.md` §2).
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
  it in the one tracker-entries helper so the sensor reads the intended value.
- **WP-B.11 (2026-11-11):** the sensor reads the payload only through the library's
  `tracker_entries`; the state is the entries joined with `, ` (bounded at 255
  characters), `entries` and `count` are attributes, and an unreadable payload keeps the
  previous list (`sensor.LoxoneTrackerSensor`). No JSON branch of its own. Owner, after
  merge (read-only): push or wait for one tracker entry and compare the sensor's
  `entries` attribute with the app's list, line by line.
- **WP-B.16 (2026-11-16), event half; corrected 2026-11-16 after review round 1:**
  the `<uuidAction>/entries` event entity (new id, disabled by default) fires one
  `entry` event per line that was not in the *previous payload* — the diff is
  against the previous payload only, so a line that left the list can fire again
  when it comes back — and nothing at connect or reconnect (the first payload is
  a baseline). The emission keeps the delivered payload order; the code performs
  no sort (tracker lines carry no timestamp), so `event.md` §2's "oldest first"
  is the [I] expectation this check settles, not a rule the code enforces:
  whether a real firmware orders a multi-line push oldest first. Owner, after
  merge: with the entity enabled, let two entries land in one push (e.g. two
  sensors of one `Alarm` trigger together) and check the automation trace shows
  one event per line that was not in the payload before it, in the order the
  payload delivered them, and no re-fire of lines the tracker already listed
  before the connection dropped. This is `LC-A.10-5` of the event plan; see
  `WP-B.16` below for the alarm-level entry.
- **Result:** open.

### F#17. intercom: outputs, doorbell and mute (WP-6.3, #466)

- **Owned by:** WP-B.15 (outputs as buttons; the doorbell event half → WP-B.16, the
  mute switch half → WP-B.14). *That log numbers this entry `#17` a second time: cite
  it as the intercom `F#17`; the sensor `F#17` is the Tracker payload row.*
- **Settles:** the intercom output buttons, the doorbell event entity, the answer button
  and the mute switch — `docs/spec/entities/button.md` §2, `event.md` §2 and §4,
  `switch.md` §2.
- **The doubt:** [D] the shape comes from the structure file (v16, pp. 90–93), not from
  a real Miniserver. Outputs are documented as `Pushbutton` sub-controls (state `active`,
  commands `pulse` / `on` / `off`; `Intercom` handles `pulse` since 8.0); the doorbell
  reads `bell` (0/1); `answer` deactivates the bell; `IntercomV2` mutes with `mute/1` /
  `mute/0` and reports `muted`. Up to the legacy project's 0.10.9 the outputs were
  switches sending `on`, which held a door strike until a `turn_off`.
- **Observe first (read-only):** with debug logging on, compare the structure file's
  intercom `states`/`subControls` against the fixture entries.
- **Test (owner runs it):** (a) press the door-opener button once and watch the door:
  it must release once and re-lock on its own, and the debug log shows one `pulse` on
  the output's uuid; (b) ring the bell and check the `Doorbell` event entity gets a new
  timestamp with `event_type: ring` exactly once per ring, and that a Miniserver reboot
  or reconnect while the bell is idle fires nothing; (c) press `Answer` while it rings
  and check the bell stops; (d) on an `IntercomV2`, toggle `Mute` and check the block's
  Qb output follows and the switch reflects `muted`; (e) on an install upgraded from
  the legacy project's 0.10.x, check the old output switches are gone, the log has one WARNING per
  switch and the repair issue lists them.
- **Pass:** each of (a)–(e) as described, no `Message not handled`.
- **Fail:** an output ignores `pulse` (firmware before 8.0 on a legacy `Intercom`) →
  the press needs `on` followed by `off` after a short delay in the output button
  entity; `bell` stays at 1 between rings or replays differently → adjust the edge rule
  in the doorbell event entity (one place); other state or command names go into the
  intercom command helpers and the three entity classes.
- **Why it matters:** a stuck `on` holds the door strike; a missed doorbell event is
  invisible to the user.
- **WP-B.14 (2026-11-11):** the mute half of step (d) ships as the `Mute` switch
  (`<uuidAction>/mute`): `mute/1` / `mute/0` at the intercom's own address, the
  state read back from `muted` through the library's `IntercomV2.muted`; the
  switch never shows a state it was not sent.
- **WP-B.15 (2026-11-16):** the button half ships. Every `Pushbutton` sub-control
  of an `Intercom` or `IntercomV2` becomes a button on the intercom's device named
  after the output itself; the press sends the library's `command_pulse()`
  (`pulse`) to the **output's own** `uuidAction`, never the parent's, so step (a)
  is testable as built. Both generations get an `Answer` button
  (`<uuidAction>/answer`, frozen id) sending the library's `answer_command()`, so
  step (c) is testable too. The doorbell event half is WP-B.16. Step (e), the legacy
  output switches, is not this package: those records are the takeover's "not
  continued" case (`storage-layout.md` §3a, `takeover_review`, WP-C.3).
- **WP-B.16 (2026-11-16), doorbell half:** the `Doorbell` event entity ships on every
  `Intercom`/`IntercomV2` with a `bell` state (`<uuidAction>/bell`, frozen takeover id,
  `storage-layout.md` §3). It fires `ring` on the `0 → 1` edge of `bell` only — a level
  replay, a reconnect or a structure redeploy fires nothing — through the library's
  `bell_active` decode; `doorbell_rang()` does not exist upstream, so the edge lives in
  the entity. Step (b) above is therefore testable as built. Step (c) is unchanged.
- **Result:** open.

### F#18. button: `UpDownDigital` rocker on-press semantics (WP-6.6, PS-26)

- **Owned by:** WP-B.15
- **Settles:** what a rocker-side button sends on press, and whether it grows a state to
  release the latch — `docs/spec/entities/button.md` §2; the command words themselves are
  `LC-R.5a-9`.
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
- **WP-B.15 (2026-11-16):** the two buttons ship as `<uuidAction>/up` and
  `<uuidAction>/down` (frozen ids), each press sending the library's
  `updown_pulse_command()` (`PulseUp` / `PulseDown`) to the control's own
  `uuidAction`. They are momentary by design — the entity reads no state and holds
  no latch — so this entry and `LC-R.5a-9` decide whether that is what the wiring
  expects, and (if it does not) where the release command goes; the id shape is
  frozen either way, only the press behaviour would grow a state.
- **Result:** open.

### F#19. sensor: Meter-family register set (WP-6.5, PS-26)

- **Owned by:** WP-B.12
- **Settles:** which register states, format keys, device classes and units the
  meter-family sub-sensors use — `docs/spec/entities/sensor.md` §2.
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
  register table, its format keys and its class map (one place each); a control with no
  matching states simply yields no sub-registers today, so the failure mode is missing
  data, never a crash.
- **Narrowed by WP-B.12:** the four non-meter types have no meter registers
  ([D] v17 per-type state lists), so the register table does not run over them;
  what remains is the volunteer capture above and in `LC-A.12-3`, and the
  registry question `LC-I.F7-2` (`LIVE-CHECKS.md` §WP-B.12).
- **Result:** open; observation added (2026-11-20, owner's house, coordinator-run). The
  house's seven meters are all legacy `Meter` controls (`details.type` `legacy`) with
  `actual`/`total` and formats `%.3fkW` / `%.1fkWh`, none without a format — the legacy
  register table again confirmed on real hardware (`LC-B.12-1`). What the four non-meter
  types advertise is still unanswered — it needs a volunteer capture.

### F#21. event: NfcCodeTouch `codeDate` format and auth-event trigger (WP-6.10, PS-27)

- **Owned by:** WP-B.16
- **Settles:** the NFC code-date parser, what marks "an authentication happened", and how
  the raw `deviceState` value is surfaced — `docs/spec/entities/sensor.md` §6,
  `docs/spec/entities/event.md` §3.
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
  string) → correct the code-date parser (one place); if a *separate* `lastid`/`events`
  payload is the reliable authentication marker, change the trigger (one place) to
  that stream.
- **Confirmed meanwhile:** `lastcode`/`lasttag` are treated as credentials and are
  *not* published as state, attribute or event payload (the credential rule; no
  test exists yet — enforcement lands with `WP-B.16` and `WP-C.6`).
- **WP-B.11 (2026-11-11), date half:** `-code_date` (named "Codes last changed") and
  `-history_date` ("Last access") read Unix **milliseconds** through one named helper,
  `sensor.nfc_date` over the library's `nfc_timestamp`, which accepts a number and a
  date text; `lastuser` is the reader's unnamed main sensor. Owner, after merge
  (read-only): authenticate once at a reader and check that "Last access" shows that
  minute in 2026 (not 2065, not 1970) and "Codes last changed" does not move.
- **WP-B.16 (2026-11-16), event half:** the auth-event trigger as built is **not** a
  `codeDate` change — the `<uuidAction>/access` event entity (new id) watches
  `historyDate` and fetches the history once per change through the library's
  `history_command()`; a `codeDate` change (codes edited) fires nothing, and nothing
  is fetched or fired at connect (the first value is a baseline). Doubt (2) is
  therefore answered in the opposite direction: the initial push after (re)connecting
  fires no event. A refused or non-list reply degrades to one neutral `access` event
  with no user (a valid but empty `[]` reply fires nothing). Credential enforcement
  now has a test (`test_nfc_credentials_reach_no_channel`: it pushes `lastcode`,
  `lasttag`, `events`, `lastid` and `nfcLearnResult`, and every history reply's rows
  carry an obviously synthetic code in the `description` field a real reader fills
  with installer echo; what the test checks is that none of these appears in any
  entity's state or attributes, any bus event, any captured log record, or this
  module's checked-in `.ambr` snapshot artifact — `test_snapshot` pins every entity's
  registry entry, state and attributes against that artifact, so a leak could not
  survive `--snapshot-update` either. It does not exercise diagnostics.) Owner, after
  merge: tap a tag or
  enter a code once and check exactly one `access_granted`/`access_denied` event
  appears with at most a `user` attribute, `codeDate` edits in the app fire nothing,
  a Home Assistant restart produces no event, and the **first tap after that restart**
  fires exactly one event, never the reader's older history (`LC-A.10-4` of the event plan).
- **Result:** open.

### F#22. light: LightsceneRGB colour authority, write commands and scene shape (WP-6.10, PS-27)

- **Owned by:** WP-B.6
- **Settles:** which colour source is authoritative, the channel and power command shapes,
  and the scene-list/scene-select shape — `docs/spec/entities/light.md` §5 and
  `docs/spec/entities/select.md` §4; the numbering and colour authority are `LC-R.5a-6`.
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
- **WP-B.6 (2026-11-11):** the light is on/off only — `on` and `off`, no colour or
  channel write, no colour feature; on/off reads `color` first, then `activeScene`
  (0 = off) (`light.lightscene_is_on`). The doubt text above describes the legacy
  shape; this check still decides whether colour ships at all.
- **Result:** partly open (2026-11-20, owner's house, coordinator-run). On the RGB scene
  block: `on` → `activeScene` 1 with `color` `hsv(0,0,100)` while `red`/`green`/`blue`
  each read 10; `off` → `activeScene` 0 and all channels 0; before the first switch since
  connect, `activeScene` was `-1`. A `red/50` channel write changed nothing (a no-op) —
  colour writes stay unimplemented (`light.md` §5). `sceneList` is `{}` on both blocks,
  so the populated shape and the scene select stay open, and the channels-versus-`color`
  authority is unresolved: while on, the two sources disagree (`hsv(0,0,100)` vs 10 per
  channel). The 2026-09-10 attempt was INCONCLUSIVE, see Resolved below.

### F#23. sensor: `PresenceDetector` illuminance / noise sub-sensors (WP-6.1, #461)

- **Owned by:** WP-B.11
- **Settles:** whether a presence detector publishes illuminance and noise at all, and so
  whether those sub-sensors exist — `docs/spec/entities/sensor.md` §10.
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
- **WP-B.11 (2026-11-11):** the path is kept **guarded**: rows for `illuminance` and
  `noise` exist, and a sensor is built only for a detector whose `states` map advertises
  that state (lux → illuminance, dB → sound pressure, both measurement, keyed by the state
  uuid, on the detector's device). No test asserts that any real block has them; the
  docs do not present them as a feature.
- **Result:** open.

### F#24. binary_sensor: `WindowMonitor` decoding (#524)

- **Owned by:** WP-B.13
- **Settles:** the window-monitor state decoding and the three entities built from it —
  `docs/spec/entities/binary_sensor.md` §4.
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
- **Fail:** change the decoding in the position parse and the lock parse (one place
  each).
- **WP-B.11 (2026-11-11):** the position sensor `<contact uuid>-state` decodes through
  the library's `parse_window_states` / `window_position` only: 4 open, 2 tilted, any other
  set bit closed, 0 offline (the contact is unavailable, as is a contact beyond the end of
  the list). A contact is reported by the first monitor that lists it and skipped when its
  uuid is a `Jalousie`/`Gate`/`Window` control (`window_contacts.monitored_contacts`,
  shared with WP-B.13).
- **Result:** open.

### F#25. sensor: `TextState` icon payload (#529)

- **Owned by:** WP-B.11
- **Settles:** how the text-state icon payload is parsed into an icon and a colour —
  `docs/spec/entities/sensor.md` §3.
- **The doubt:** [D] `iconAndColor` is documented as a text state holding
  `{"icon": "Icons/xxxx.svg", "color": "#45864A"}` since 13.1; no real payload was
  held at the time of writing.
- **Test (owner runs it):** change the status of a "Status" block and watch the icon
  and color attributes.
- **Pass:** both follow the Loxone app.
- **Fail:** adjust the parser.
- **WP-B.11 (2026-11-11):** `loxone_icon` and `color` are attributes of the status
  sensor through the library's `text_state_icon_and_color`; never the entity icon.
- **Result:** open.

### F#26. climate: `IRoomControllerV2` override reasons 9–20 (upstream #530)

- **Owned by:** WP-B.9
- **Settles:** the override-reason code → label table for a room controller —
  `docs/spec/entities/sensor.md` §4.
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
- **WP-B.9 note (2026-11-11):** *Structure File* v17 p. 74 now documents the
  whole 0–20 `overrideEntries.reason` table (9 cooling forbidden … 20 different
  mode than central; 14 is "Low request"), so the codes are [D] in v17 and only
  the slug wording remains (library `LC-A.11-3`). The climate entity reads the
  reason only to decide "overridden" for the Schedule preset
  (`climate.is_overridden`); the reason sensor is WP-B.11's.
- **WP-B.11 (2026-11-11):** the override-reason sensor maps codes 0-20 through the
  library's `override_reason` slugs (hyphens as underscores) to translated states; any
  other code is Home Assistant's unknown, no option is named `unknown`
  (`sensor.OVERRIDE_REASONS`, the one table).
- **Result:** open.

### F#28. system: control locks (`jLocked`)

- **Owned by:** WP-B.29 (cross-platform: the lock refusal lives in the generic entity's
  send path, so it is a system-level check; every platform's commands are affected)
- **Settles:** the `jLocked` parse and the refusal in the generic entity's command path —
  `docs/spec/entities/foundation.md` §5; it affects every platform's commands.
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
- **Settles:** the off-mood id set, the all-on mood id, the light-controller is-on rule
  and what a plain `turn_on` sends — `docs/spec/entities/light.md` §2, §5 and §6.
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
  it came from); manual mode misread → the is-on rule (fallback chain is circuits →
  master → unknown); plain turn-on dark instead of bright, or jumps to a surprise mood
  → the plain-turn-on command and the all-on id are the one place to change.
- **WP-B.6 (2026-11-11):** on/off is the library's `lcv2_is_on`; the plain turn-on is
  `lcv2_plain_turn_on_command` (`changeTo/777`, else the first non-off mood, else
  `plus`). Run the check on one controller with and one without a master.
- **Result:** partly open (2026-11-20, owner's house, coordinator-run). Off is mood
  **778**: a plain turn-on sends `changeTo/777` and the controller reports 777; turn-off
  sends `changeTo/0` and the controller reports 778. (a) manual mode is **confirmed** —
  an empty `activeMoods` while circuits stay lit (also seen in `LC-I.F8-1`). (b) "lights
  the room bright" is **open** on one controller: its only switch circuit stayed off
  under 777, likely that mood's configuration rather than the command.

### F#30. light: colour temperature range from TWMin/TWMax and the TunableWhite plain turn-on (WP-7.2)

- **Owned by:** WP-B.6
- **Settles:** the colour-temperature span read from `TWMin`/`TWMax` and the plan a plain
  TunableWhite turn-on follows — `docs/spec/entities/light.md` §4.
- **The doubt:** two halves, only one checkable here. Confirmed in the Structure File
  text (v16/v17, ColorPickerV2): `TWMin`/`TWMax` are the block's colour-temperature
  limits with spec defaults 2700/6500 (v16 names the same details `minKelvin`/
  `maxKelvin`; the real device sends `TWMin`/`TWMax`), and the range helper reads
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
  the span accordingly. TunableWhite half: the plain turn-on must bring the light back
  at its previous level — not full brightness, not dark; if it stays dark, the picker
  wants `temp()` instead, and the turn-on plan is the one place to change the command.
- **WP-B.6 (2026-11-11):** the Kelvin span is the library's `color_temp_range`; every
  turn-on of a tunable-white picker is one `temp(level,kelvin)` from
  `plan_temp_turn_on` (not `setBrightness`), carrying the last level above 0 the
  Miniserver reported (100 only when the picker was never reported lit since setup), and
  the last Kelvin or 4000, clamped into the span.
- **Result:** open (RGB 2200 K half testable at the house; TunableWhite half needs
  another installation).

### F#31. text: TextInput value state and command encoding (WP-7.3, PS-03; encoding relaxed in WP-7.8)

- **Owned by:** WP-B.19 (the `text` platform picked this up when text entities
  were implemented)
- **Settles:** which characters a text write escapes on the way out —
  `docs/spec/entities/text.md` §3.
- **The doubt:** [D] the structure file (v16 p. 145) confirms the value comes as the
  `text` state and the command is the new text itself, as one path segment of
  `jdev/sps/io/<uuid>/<text>` — but nowhere says whether the Miniserver URL-decodes
  that segment. The legacy integration first encoded the *whole* value, then relaxed it to the
  characters that break the path (`%`, `/`, `?`, `#`): the structure file marks
  encoding explicitly where it wants it (`{uriEncodedReason}`), upstream `6911e14`
  does not encode at all, and the legacy project's own README recipe has for years sent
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
- **Where (WP-B.19):** `text.LoxoneTextEntity.async_set_value` passes the typed text
  raw to `TextInput.command_set_text` (the family's `text_input_command`), which is
  the only escaper — its escape set is library `LC-A.9-5`; the entity's value comes
  from the block's own `text` state, never the control address (`text.md` §2).
- **Result:** open. The owner's house has no `TextInput`: needs a volunteer.

### F#32. climate: "Schedule" preset during an override (WP-7.4, PC-20/PC-32)

- **Owned by:** WP-B.9
- **Settles:** which command the "Schedule" preset sends, during an override and outside
  one — `docs/spec/entities/climate.md` §1.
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
- **Where (WP-B.9):** `climate.is_overridden` (an `overrideEntries` entry or a
  non-zero `overrideReason`) feeds the library's `schedule_preset_commands`
  (library `LC-A.11-5`); the preset is `climate.PRESET_SCHEDULE`.
- **Result:** open.

### F#33. alarm: secured alarm with a letter in the visualisation password (WP-7.5, upstream d13ef23, #413)

- **Owned by:** WP-B.20
- **Settles:** the `alarm_code_format` option's default and what a secured alarm's code
  field accepts — `docs/spec/entities/alarm_control_panel.md` §4.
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
- **Settles:** the stop command a Gate cover sends — `docs/spec/entities/cover.md` §3.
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
- **WP-B.8 (2026-11-11):** the Gate cover's stop sends the library's
  `gate_stop_command()` (`stop`, documented for the Gate), never the opposite
  direction; that function is the one place to change. The Window cover's stop is the
  library's `window_stop_command()`, sent whatever the window reports about its motion
  — whether a chain drive halts mid-travel is the library's `LC-A.10-2`.
- **Result:** open.

### LC-I.B1-1. discovery: DHCP matcher for a Gen 1 Miniserver's OUI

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

## WP-R.5a — entity behaviour spec sweep

Rows raised while writing the entity behaviour spec (`docs/spec/entities/`, phase
R.5a). These are the places where the spec states behaviour that the Structure File
does not settle, so an implementer needs hardware truth before shipping it. Each row
names the spec file and section that cites it. **Blocking** rows change what a command
does or whether an entity can exist at all; the rest are correctness of detail. Rows
are grouped blocking-first, so the ids are deliberately **not** in numeric order —
grep for the id, do not assume a missing number means a missing row.

### LC-R.5a-1. event: intercom doorbell — one `ring` per press, including re-triggers

- **Blocking:** yes (it is the integration's headline event; a missed ring is invisible
  to the owner). Owned by: WP-B.16 (event) / WP-B.22 (camera, image)
- **Spec:** `docs/spec/entities/event.md` §doorbell; `intercom` state table
- **The doubt:** [I] the doorbell is detected as a rising edge on the intercom's
  `bell` output. The spec does not know whether a second press while `bell` is still
  1 re-triggers (a short drop to 0 between presses, or an `alertImage`/`doorbell`
  stream that pulses per press), nor how long `bell` stays 1. A single baseline edge
  per entity means: press, don't answer, press again → the second press is lost.
- **Observe first (read-only):** watch the intercom's output stream (and any
  `alertImage` push) while pressing the doorbell twice in a row and then three times
  quickly. Note the timestamps, not just the values.
- **Test (owner runs it):** subscribe to `loxone_event`/the event entity, press the
  doorbell once, wait, press twice quickly. Count the rings.
- **Pass:** one `ring` per press with the timestamps above.
- **Fail:** the second press produces nothing → drive the event off a per-press
  signal instead (the alert-image push, or a counter/timestamp state) and record the
  real signal here.
- **Why it matters:** doorbell notifications are the reason the intercom is in Home
  Assistant at all.
- **Result:** open.

### LC-R.5a-2. binary_sensor: presence detector — both presence bits and `presence/{on,off}`

- **Blocking:** yes (a wrong bit silently inverts an occupancy automation). Owned by:
  WP-B.13 (binary_sensor) / WP-B.11 (sensor)
- **Spec:** `docs/spec/entities/binary_sensor.md` §presence;
  `docs/spec/entities/sensor.md` §presence
- **The doubt:** the presence detector reports two presence bits in its status word
  (the Structure File documents the bits but not which one is the visible motion/
  presence flag) and a `presence/{on,off}` input that the docs describe as the manual
  override. Which bit is "someone is here right now", and whether the override turns
  the light or only the detection, is inferred.
- **Observe first (read-only):** watch all status-word bits of one detector while you
  walk past it, while the room stays empty, and while the Loxone app shows "presence".
- **Test (owner runs it):** call the integration's presence-on/off service (or the
  Loxone app's manual override) and observe whether the detector's presence state and
  the attached lighting follow.
- **Pass:** one named bit is 1 exactly while the app shows presence; `presence/on`
  does what the spec's `presence` control claims.
- **Fail:** the other bit is the live one, or `presence/{on,off}` is the *input* only
  (never readable) → drop the on/off control and derive occupancy from the observed
  bit; update both spec files.
- **Why it matters:** occupancy drives lighting, heating and the alarm delay.
- **Result:** open.

### LC-R.5a-3. fan: ventilation — is there a durable stop, and how does a stopped unit report?

- **Blocking:** yes for `TURN_ON`/`TURN_OFF` (the fan advertises neither until this is
  answered); not blocking for speed and presets, which ship. Owned by: WP-B.10 (fan).
- **Spec:** `docs/spec/entities/fan.md` §4 (on and off) and §6 (needs evidence);
  `docs/decisions/B.10-ventilation-model.md` §5.
- **Where:** `fan.LoxoneVentilationFan._attr_supported_features` (no `TURN_ON`/`TURN_OFF`),
  `fan.fan_is_on` (on above 0 %, off at exactly 0 %), `fan.async_set_percentage`
  (`setTimer/{fan_override_duration}/{speed}/{current mode}/-1`, 0 % included), the
  "Automatic" preset (`setTimer/0`).
- **The doubt:** [I] the only documented writers are the timed override
  `setTimer/{interval}/{speed}/{modeId}/{timerProfileIdx}` and `setTimer/0` ("stops any
  currently running timer, returns to automatic mode") [D SF17 p. 141]; `setMode` does
  nothing (`F#2`) and a speed always reverts (`F#3`). Unknown: whether a 0 % override
  physically stops the unit for its interval, whether the Loxone app has a stop of its
  own and what it sends or leaves in the states, and how a stopped unit reports. The
  states to watch are `speed`, `activeTimerProfile`, `overwriteUntil`, `ventReason` and
  `mode` [D SF17 p. 138-140]. `ventReason` 4 ("Stop") is the block's wired **St input**
  [D SF17 p. 138] — the app cannot set it, so no step below expects it.
- **Observe first (read-only) — the baseline:**
  1. Switch debug logging on (the `logger` block at the top of this file).
  2. With nobody using the app, write down `speed`, `mode`, `activeTimerProfile`,
     `overwriteUntil`, `ventReason`, and the entry's current **ventilation override
     duration** option. If `activeTimerProfile` is not −2 (a profile or a manual timer is
     running), also note its index and `overwriteUntil`, and either wait until it ends
     (−2) before starting or plan to re-select that profile in the restore step.
- **Test (owner runs it; these write):**
  3. Set the ventilation override duration option to 300 s.
  4. Call `fan.set_percentage` with 0 on the ventilation fan. The log shows
     `setTimer/300/0/<baseline mode>/-1`. Read back: `speed` 0, `activeTimerProfile` −1,
     `overwriteUntil` ≈ now + 300, `ventReason` 7 (manual). Note whether the fans
     physically stop and what the app shows.
  5. Wait 330 s without touching anything. Read back `activeTimerProfile` −2,
     `overwriteUntil` 0, `speed` and `mode` at their baseline values.
  6. Call `fan.set_percentage` with 40, then choose the preset "Automatic". The log
     shows `setTimer/0`; read back −2 and `overwriteUntil` 0 at once; note whether the
     unit keeps running (expected: yes — automatic is not off).
  7. *Only if the Loxone app offers an off/stop control for this block:* use it once and
     record the five states. **Undo it in the app the same way** (switch it back on /
     cancel the stop), then choose "Automatic" in Home Assistant, then check the five
     states against the baseline (below).
- **Restore (always, also after an aborted run):** choose "Automatic"; set the override
  duration option back to the **baseline value** written down in step 2 (not a literal);
  if a profile was running at the baseline, re-select it; check that `speed`, `mode`,
  `activeTimerProfile` and `overwriteUntil` match the baseline (a speed that follows the
  automatic may differ slightly — note it), and that `ventReason` is back at its baseline
  code. Switch debug logging off.
- **Pass:** step 4 stops the unit for the interval and the app agrees, *or* step 7
  shows a stop that holds and names its command or state.
- **Fail:** neither stops the unit → the fan keeps no on/off and "Automatic" stays the
  way back; record the result.
- **Settles:** a 0 % override that stops the unit → `TURN_OFF` may map to that override
  (still timed, `fan.md` §4); a stop observed from the app → its command (from a
  capture, never guessed) becomes `TURN_OFF`, and `TURN_ON` follows `fan.md` §4's
  written rule; neither → no change.
- **Why it matters:** an off button that the schedule silently undoes, or that never
  stops the unit, is worse than none (`F#2`).
- **Result:** partly open (2026-11-20, owner's house, coordinator-run). The write half
  behaves as specced: `setTimer/300/0/<mode>/-1` → `speed` 0, `activeTimerProfile` −1,
  `ventReason` 7 and `overwriteUntil` = now + 300 in **Unix seconds**; after the interval
  every state returned to its baseline; `setTimer/0` returned to automatic at once
  (−2, `overwriteUntil` 0) and the unit kept running. Whether the 0 % override
  **physically** stops the unit was not observed (nobody watched the unit), and step 7
  (an app stop) was not run — so `TURN_ON`/`TURN_OFF` stay closed.

### LC-R.5a-5. cover: Gate — `manualPosition` orientation and the self-close report

- **Blocking:** yes (an inverted position moves a gate the wrong way). Owned by:
  WP-B.8 (cover)
- **Spec:** `docs/spec/entities/cover.md` §gate; §position mapping
- **The doubt:** a Gate reports `actualPosition` and accepts `manualPosition/<value>`,
  but the spec does not know whether 0 is closed and 100 open (like the Jalousie,
  whose open-full value maps to HA 0) or the other way round, and whether a gate that
  self-closes reports the move through `actualPosition` or only through
  `doorState`/`positionIndicator`. A wrong orientation makes "open" command a closing
  gate.
- **Observe first (read-only):** with the Loxone app, open the gate halfway and record
  `actualPosition`; note the value at fully closed and fully open, and which state
  changes during a self-close.
- **Test (owner runs it):** command a partly-open gate to a position through HA and
  compare the physical result with the position HA asked for.
- **Pass:** 0 = closed / 100 = open and `actualPosition` tracks every move, including
  self-close.
- **Fail:** inverted → flip the mapping in the cover's position helper (one place)
  and record the formula here; if only `doorState` moves, drive open/closed from it
  and report the position as unknown during a self-close.
- **Why it matters:** a gate is the one cover where a wrong direction is a safety
  issue.
- **WP-B.8 (2026-11-11):** the Gate cover reads the documented `position` state
  (1 = open, Structure File v17 p. 68; the doubt text's `actualPosition` is not a Gate
  state there) and ships its position **read-only**: `SET_POSITION` is not advertised
  and a position write is refused with `gate_position_unverified`. When this check
  passes, `cover.GATE_POSITION_VERIFIED = True` opens the write through the library's
  `gate_position_command` (`manualPosition/{p}`, 100 = open); the word and its base
  ride on the library's `LC-A.10-1`. The test step therefore needs that flag flipped
  in a follow-up; the observe step does not.
- **Result:** open.

### LC-R.5a-6. light / scene: LightsceneRGB — scene numbering, `off`, colour authority

- **Blocking:** yes (it decides whether colour writes and scene entities ship at all).
  Owned by: WP-B.6 (light) / WP-B.7 (scene)
- **Spec:** `docs/spec/entities/light.md` §LightsceneRGB;
  `docs/spec/entities/scene.md` §LightsceneRGB scenes
- **The doubt:** the block reports `scene` (current scene number), `color` and
  `activeColor`, and the spec exposes read-only scene *selection* plus colour from the
  reported colour. Whether the scene numbers are 0-based (the `F#22` attempt could not
  conclude, `INCONCLUSIVE 2026-09-10`), whether writing the scene number is a real
  command, whether `off` is the right command word, and whether a colour write is
  honoured at all (the Loxone app writes scenes, not colours) is unresolved.
- **Observe first (read-only):** call up scenes 1..n from the Loxone app and record
  the exact value the `scene` state carries for each (is the first scene `0`?).
- **Test (owner runs it):** with a configured block, send the colour write the spec
  describes and a scene-number write; watch the lights and then `scene`/`color`.
- **Pass:** `scene` numbers start where the spec says, and the writes do what the spec
  claims.
- **Fail:** numbers start elsewhere → shift the reported number (one helper, and the
  scene entities' names); the colour write is ignored → drop colour entirely, ship the
  block as scene selection only, and say so in both spec files.
- **Why it matters:** it decides whether the entity offers colour that does nothing.
- **Result:** partly open (2026-11-20, owner's house, coordinator-run; same session as
  `F#22`). On the RGB scene block, `on` reports `activeScene` 1 — the first scene is 1,
  not 0 — `off` reports `activeScene` 0, and before any switch since connect the state
  was `-1`; `lightscene_is_on` reading `-1` as "on" is filed as a follow-up question in
  `docs/rework/reports/WP-LF.1.md`. `sceneList` is `{}` on both blocks, so the numbering
  question has no configured list to read against, the scene select stays closed, and
  the `red/50` colour write was a no-op (`F#22`).

### LC-R.5a-9. button / light: rocker inputs — `PulseUp`/`PulseDown` and the real type string

- **Blocking:** yes (an unknown command word makes the buttons dead, and a wrong type
  string means no entities at all). Owned by: WP-B.15 (button)
- **Spec:** `docs/spec/entities/button.md` §rockers;
  `docs/spec/entities/foundation.md` §control type strings
- **The doubt:** the spec offers up/down press buttons for the up/down-left/right
  digital input type, using `PulseUp` / `PulseDown` (mirroring the documented
  `Pulse`/`PulseUp`/`PulseDown` commands of the roller-shutter input types). Neither
  the exact `Type` string of that input block nor the command words are confirmed on
  hardware, and `F#18` (the rocker on-press semantics) is still open.
- **Observe first (read-only):** list **every distinct `Type` string** in a
  structure file (this also settles the `EIBDimmer` question in `light.md` and
  feeds `LC-R.5a-18`) and copy the exact string of the up/down input; watch
  which states change when the physical rocker is pressed up vs down.
- **Test (owner runs it):** press each button and confirm the attached blind/lamp
  moves in that direction and only while pressed.
- **Pass:** the type string matches and both buttons behave like the physical rocker.
- **Fail:** `Message not handled` or the wrong direction → use the state names seen in
  the observe step (they are pushed by the block) and correct the type string in the
  control table; if only one direction is supported, ship one button.
- **Why it matters:** the whole entity set for that input depends on the type string.
- **WP-B.15 (2026-11-16):** both buttons ship through the library's
  `updown_pulse_command()`, so the command words live in `aioloxone` and a wrong
  word is a library fix, not a platform change; the type filter matches the
  library's `UpDownDigital`, whose type string the observe step here (and library
  `LC-A.9-4`) still has to confirm on hardware.
- **WP-B.18 (2026-11-17):** the analog rocker's number row matches the library's
  `UpDownAnalog.loxone_type` as well, so the same observe step here — every distinct
  `Type` string in one structure file — settles the digital and the analog rocker
  together. The failure mode of a wrong spelling is silence: no block matches the row,
  so no number is built and nothing is logged as an error. A volunteer whose project
  has an analog rocker (`UpDownAnalog`) should run this observe step (the owner's house
  has none); the numbers' own range question is `LC-B.18-1`.
- **Result:** open. Bundle with `F#18`.

### LC-R.5a-17. valve: irrigation — which `select` argument opens which zone

- **Blocking:** yes (the open action sends a command; an off-by-one waters a zone
  the owner never named, and the wrong "close" can mean deactivate-all).
  Owned by: WP-B.24 (valve)
- **Spec:** `docs/spec/entities/valve.md` §zone numbering; §open, closed, opening
- **The doubt:** `zones[].id` and `currentZone` are zero-based (`0` is the first
  zone, `-1` off, `8` all), while the documented `select` argument list starts at
  `0 - Deactivate all` and ends at `9 - Activate all`. The spec sends
  `select/{id+1}` [I]: the document never puts a zone's id and its select
  argument side by side, and if the raw id were the argument, `select/0` would
  mean both "the first zone" and "deactivate everything" at once.
- **Observe first (read-only):** record the `zones` state (ids and names) and
  `currentZone` while running each zone once from the Loxone app.
- **Test (owner runs it):** from HA open each configured zone in turn (short
  durations), and confirm in the app that the zone which runs is the one whose
  valve was pressed; then "close" a zone that is not active (nothing may
  change), then close the active one (`stop`).
- **Pass:** every valve opens its own zone; `stop` only ever affects the running
  zone; after a close `currentZone` is `-1` (or the next scheduled zone).
- **Fail:** the neighbour of the pressed zone runs → correct the id→argument
  mapping in the one valve command helper and pin the true mapping here; a
  valve that deactivates everything → the id premise is wrong, re-open the
  unique-id scheme too.
- **Why it matters:** irrigation commands water physical zones; a systematic
  off-by-one is invisible until the lawn or the beds show it.
- **Result:** **retired** (2026-11-03, WP-G.11, owner default O3): this is the
  same hardware question the library ledger carries as **`LC-F.12-1`**
  ("Irrigation `select/{zone}`: which id base opens zone 1?"), and that is now
  the only open entry for it. Nothing cites `LC-R.5a-17` any more; the test
  plan above transfers unchanged to `LC-F.12-1`.

### LC-R.5a-18. climate: AC control — the real type string and what modes 1–5 mean

- **Blocking:** yes (if the filter string matches nothing, no AC entity can exist;
  and the mode ids drive `setMode` writes). Owned by: WP-B.9 (climate)
- **Spec:** `docs/spec/entities/climate.md` §type-name caution; §air-conditioning
  control
- **The doubt:** the Structure File heads its AC section `ACControl`; the older
  integrations filtered on `AcControl`, and no capture shows which spelling real
  structure files carry. The document numbers the modes "active mode (1-5)"
  without naming them; the spec's reading (1 automatic, 2 heating, 3 cooling,
  4 drying, 5 fan-only) is [I]. The document also only says `fanspeeds`/`airflows`
  are "JSON-array with configured … names"; whether the entries carry ids is
  unrecorded.
- **Observe first (read-only):** list every distinct `Type` string in the structure
  file (this also feeds the `EIBDimmer` question in `light.md`); on an AC control,
  set each mode from the Loxone app and record `mode`, `operatingmodes`,
  `fanspeeds` and `airflows` raw.
- **Test (owner runs it):** after implementation, switch modes from HA and confirm
  the app shows the same mode; confirm the fan/swing dropdowns match the app's
  lists.
- **Pass:** the filter string matches the structure file, each HA mode lands on the
  same app mode, and the lists parse with ids.
- **Fail:** wrong spelling → correct the one control-type constant; an id lands on
  the wrong mode → replace the [I] table with the observed mapping and pin it here;
  plain-name lists → the option ids come from position, and the mapping rule is
  recorded here.
- **Why it matters:** a mismatched type string silently drops a whole control
  family; a wrong mode table writes heating when the owner asked for cooling.
- **Where (WP-B.9):** the filter is the library's `AcControl.loxone_type`
  (`"AcControl"`), the one constant; modes map through the library's AC table
  (`climate.ac_hvac_modes` / `climate.ac_mode_code`, library `LC-A.11-2`). The
  lists are read with the library's `parse_named_modes`, which accepts only
  `{id, name}` records: a plain-name list currently yields **no** fan/swing
  feature (the "position ids" fail branch needs a library change first).
- **Type string (WP-B.9 review S5):** *Structure File* v17 heads the section
  `ACControl` (TOC and p. 150), while the library registers `AcControl` and the
  registry matches the type string **exactly**: on a real file that spells it
  `ACControl`, no AC entity is created at all. The fix point is the library's
  `AcControl.loxone_type` (one constant), not an alias list here; the parity row
  for the AC entity waits for this check.
- **Unreadable lists (WP-B.9 review F4 addendum):** a published
  `operatingmodes` text that does not parse (for example plain names) offers the
  documented 1-5 range **without** `dry` and `fan_only`
  (`climate.ac_hvac_modes(..., unreadable=True)`): those are the optional
  features a unit may lack, while automatic, heating and cooling keep it usable.
  An absent list still offers the whole 1-5 range. Pass with `{id, name}` lists
  makes this moot; plain names → the library parses them first.
- **Result:** open.

### LC-R.5a-4. media_player: audio zone — power stream, the `-1` sentinels, external volume, `tts`

- Owned by: WP-B.21 (media_player); answers part of `F#5`
- **Spec:** `docs/spec/entities/media_player.md` §playback state; §commands
- **The doubt:** the spec reads the zone's on/off from the documented `power` state and
  its reachability from `serverState`/`clientState`, and treats a negative `playState`
  or volume as "unknown". Three further points are unproven: whether a zone whose
  volume-mode bitmask says "external up/down pulses" rejects an absolute
  `volume/{value}` command (the document says the step commands are to be sent
  *instead*, so the entity wants to advertise only the step buttons there), whether
  `tts/{text}` is something the owner wants as an action at all, and whether
  `pause`/`Pause` differ in effect.
- **Observe first (read-only):** subscribe to one zone's stream with the player idle,
  playing and with the volume at its minimum; write down the keys that appear and the
  volume-mode bitmask of each zone.
- **Test (owner runs it):** turn the zone on/off from the Loxone app and check which
  key changes; on an external-volume zone set a volume from HA and see whether the app
  agrees; send one `tts` text and confirm the announcement is audible and wanted.
- **Pass:** `power` exists and tracks the app, `-1` is the only sentinel, an
  external-volume zone accepts nothing but the step commands, and `tts` works.
- **Fail:** no `power` state → read power from `playState`/`clientState` and drop the
  off button; an external-volume zone accepts absolute values anyway → keep absolute
  volume and record it here; `tts` unwanted or inaudible → drop the action. Re-sync the
  spec either way.
- **Why it matters:** it is the difference between a working player and one that shows
  the wrong volume and a dead power button.
- **Result:** open.

### LC-R.5a-7. camera: intercom — the snapshot URL and the doorbell alert image

- Owned by: WP-B.22 (camera/image)
- **Spec:** `docs/spec/entities/camera.md` §intercom; `docs/spec/entities/image.md`
  §doorbell image
- **The doubt:** the intercom's details carry a video/stream URL, which the spec turns
  into a stream camera, and the doorbell alert image arrives as a push whose URL the
  spec rebuilds as a snapshot request. Whether that rebuilt URL works unauthed, needs
  the visualisation credentials, or expires, and whether the alert image is
  JPEG/HEIC, is [I].
- **Observe first (read-only):** take the URL from the alert push and fetch it once in
  a browser on the LAN, with and without credentials; note the content type and any
  expiry.
- **Test (owner runs it):** press the doorbell, then open the camera and the image
  entity in the HA dashboard.
- **Pass:** the camera streams and the image entity shows the doorbell snapshot.
- **Fail:** 401 → authenticate the fetch with the visualisation credentials in the
  integration (never put them in the URL handed to the frontend); 404/expired →
  serve the image bytes captured from the push instead of re-fetching.
- **Why it matters:** a broken camera entity is a permanent error card in the
  dashboard.
- **Result:** open.

### LC-R.5a-8. scene: mood identifiers — the id spelling inside the unique id

- Owned by: WP-C.2 (takeover) and WP-B.7 (scene); blocks nothing new but the
  unique-id shape is frozen
- **Spec:** `docs/spec/entities/scene.md` §moods;
  `docs/spec/entities/storage-layout.md` §frozen unique ids
- **The doubt:** mood scenes get a unique id built from the mood's identifier. The
  captured structures list moods with keys that differ in case between firmware
  generations (`id` vs `uuid`, upper-case hex vs lower). The takeover must reproduce
  the legacy string character for character, so the spelling of the id inside the
  unique id has to be observed on the owner's firmware.
- **Observe first (read-only):** list the moods from the structure file and print the
  exact id each mood carries (never a serial or a name in a public file — mask them).
- **Test (owner runs it):** not needed beyond the observation; the migration test
  compares strings.
- **Pass:** ids are lower-case hex UUIDs as the spec assumes.
- **Fail:** ids are something else (or differ per firmware) → build the unique id from
  the observed raw string and pin that in the migration test, so a re-pair does not
  orphan the entities.
- **Why it matters:** a changed unique id drops history and statistics.
- **Result:** partly open (2026-11-25, coordinator live check, owner's house,
  Gen 1 firmware 17.3.11.10; **passed so far:** the takeover half on the house
  firmware). 46 mood scenes are present and activating a mood switches the
  attached circuits — the scene entities are served and the one command path
  works on the real box. The takeover dry run on a copy of the live config
  continued all of them (160/160 entities), so the unique ids this plan builds
  from the live structure reproduce the legacy strings on this firmware. The
  raw id spelling in the structure file (`id`/`uuid`, case) was not printed
  itself, so the check stays open for other firmwares; no serial or name was
  recorded.

### LC-R.5a-10. sensor / binary_sensor: classification — percent vs meter, severities, message centre

- Owned by: WP-B.11 / WP-B.13; the registry table's device classes and icons
- **Spec:** `docs/spec/entities/sensor.md` §classification;
  `docs/spec/entities/binary_sensor.md` §message centre
- **The doubt:** how a numeric state is classified (percent vs power vs energy meter,
  and which meter register is energy vs power) comes from the state's name and unit,
  not from a documented field; the message-centre severity mapping (which of the
  pushed severities are warnings vs errors vs alarms) and the request verb the spec
  uses to ask for the message list are [I]. Also settle here, in the same session:
  the raw value of the `changed` counter (the document calls it a "Unixtimestamp",
  the spec follows `F#21` in reading 2009-epoch milliseconds — one raw sample
  decides), and whether the section really holds one control per message category.
- **Observe first (read-only):** for each meter/percent control on the installation,
  record the state names, units and `details` the server pushes; trigger one warning
  and one error in the message centre and record the pushed payload keys, plus one
  raw `changed` value (before and after triggering).
- **Test (owner runs it):** after implementation, compare each entity's device class
  and unit with the Loxone app's own label for the same number, and confirm HA shows
  the warning and error at sensible severities.
- **Pass:** the classification table matches the app's labels; severities map 1:1.
- **Fail:** misclassified → move the affected entries into the named override list in
  the registry (one table, no code branches) and record the corrected rule here.
- **Why it matters:** a wrong device class breaks the energy dashboard and long-term
  statistics.
- **WP-B.11 (2026-11-11):** the word lists live in one module, `units.py`
  (`COUNTER_WORDS`, `HUMIDITY_WORDS`, `BATTERY_WORDS`, `CO2_WORDS`), matched on whole words
  of the control's name and category; the message centre's state is the library's
  `message_center_summary` bucket and the counts are attributes.
- **Result:** open.

### LC-R.5a-11. naming, model labels and enabled-by-default: the bundle

- Owned by: WP-B.5 (entity base) and every platform; WP-C.1 decides the outcome
- **Spec:** `docs/spec/entities/foundation.md` §naming, §enabled by default
- **The doubt:** the naming rules (prefer the room and the control name, no
  "Miniserver" prefix, main entity unnamed, sub-entities named after their state, no
  duplicated room in the name) and the enabled-by-default choices are the spec's
  judgement: they are free to improve over legacy (takeover does not pin names), but
  only the owner can say whether the resulting entity names and the set of entities
  that are on out of the box are what they want. Same for the model labels the
  devices carry.
- **Observe first (read-only):** not needed — this is a review of the generated name
  list, not a measurement.
- **Test (owner runs it):** after the first build, read the entity list of a few
  representative rooms (cover, climate, sensor) and the device cards' model fields,
  and note any name you would not write yourself.
- **Pass:** the owner recognises every entity in one read and the enabled-by-default
  set does not need disabling.
- **Fail:** any name the owner would not write → change the rule in the entity base
  (one place) and re-render the snapshot oracle; too many entities off/on → move the
  platform's default flag.
- **Why it matters:** names are the only part of the integration the owner reads every
  day, and the takeover cannot fix a name the owner dislikes later without work.
- **WP-B.11 (2026-11-11), sensors:** window counters `open`/`tilted` enabled,
  `closed`/`locked`/`unlocked` disabled, `offline` disabled and diagnostic; the ventilation
  limits, target and frost temperatures, override end, reason, airflow mode and service
  message disabled and diagnostic; the NFC device state and the hub keep-alive disabled.
  Names: "Codes last changed" (the `-code_date` sensor), "Comfort temperature (cool)".
- **Result:** open — the first build's entity list is the review artefact.

### LC-R.5a-15. climate: fallback temperature span when the structure file gives none

- Owned by: WP-B.9 (climate)
- **Spec:** `docs/spec/entities/climate.md` §temperature range
- **The doubt:** a room controller should take its minimum, maximum and step from the
  structure file; where a generation gives none, the spec falls back to a wide,
  deliberately permissive span (5–40 °C) rather than a pair copied out of a legacy
  table. Whether the owner's firmware reports the limits at all — and what the Loxone
  Config dialog allows when it does not — decides whether the fallback is ever used.
- **Observe first (read-only):** read one room controller's details and states and note
  whether any temperature limit or step appears; compare with the sliders Loxone Config
  and the app show for the same controller.
- **Test (owner runs it):** try to set 5 °C and 40 °C from Home Assistant and see
  whether the controller accepts, clamps or refuses.
- **Pass:** the limits come from the structure file, so the fallback never applies.
- **Fail:** no limits in the data → keep the permissive fallback (a refusal the device
  never asked for is worse) and record the values the app enforces here, so the fallback
  can be narrowed in one constant.
- **Why it matters:** the range is what the thermostat card's +/- buttons do; a range
  copied from another installation lets an owner request a temperature the hardware
  ignores.
- **Where (WP-B.9):** `climate.FALLBACK_SPAN` (5–40 °C / 41–104 °F, in the
  control's unit); an AC unit's reported `minTemp`/`maxTemp` (15.3+) replace it.
- **Result:** open.

### LC-R.5a-14. weather: condition mapping, wind direction and the forecast cadence

- Owned by: WP-B.23 (weather)
- **Spec:** `docs/spec/entities/weather.md` §units and condition
- **The doubt:** the weather entry layout and the 96-hour forecast are documented
  [D], but the numeric `weatherType` ids have no published meaning (the document only
  ships localised texts), `windDirection` may be degrees or a cardinal string, and the
  hourly entries may not be gapless on a free weather subscription. The condition table
  is therefore the spec's judgement.
- **Observe first (read-only):** with debug logging for the library, let one weather
  update arrive and note the `weatherType` value, the `windDirection` value and the
  timestamps of the forecast entries; compare with the sky outside and the Loxone app's
  weather page.
- **Test (owner runs it):** after implementation, watch the weather entity over a day
  and compare its condition, wind and precipitation with the app.
- **Pass:** each observed id maps to a condition the owner would have chosen, wind
  direction is a bearing the compass in HA renders correctly, entries are hourly.
- **Fail:** an id that means something else → correct the table entry (one table, no
  code branches); cardinal strings → convert in the mapping helper; gaps → keep the
  hourly forecast but let the entity publish the entries it got, do not interpolate.
- **Why it matters:** the weather entity feeds automations (shading, ventilation,
  watering); a wrong condition is a wrong decision later in the chain.
- **Result:** open.

### LC-R.5a-13. select: sun automation — what the automation state reports after `shade`

- Owned by: WP-B.17 (select) / WP-B.8 (cover)
- **Spec:** `docs/spec/entities/select.md` §sun automation;
  `docs/spec/entities/cover.md` §one-shot actions
- **The doubt:** the Structure File (v17, `Jalousie` p. 87–90) documents `NoAuto`,
  `auto` and `shade` as commands and an automation state that says whether the sun
  automation is on [D], but `shade` is a one-shot action with no documented reported
  state. The spec shows `Shade` only until the next automation-state push; what that
  push actually says (0? unchanged 1? a separate "shading" value?) decides whether the
  dropdown snaps back to `Off`/`Auto` immediately or looks stuck.
- **Observe first (read-only):** trigger the shade action from the Loxone app and
  watch the blind's automation state before, during and after the move.
- **Test (owner runs it):** choose `Shade` in HA, then read the entity once the blind
  has stopped moving.
- **Pass:** the reported value is one the spec can map, so the option settles on
  `Off` or `Auto` without a timer.
- **Fail:** the state stays at the automation value (so `Shade` would snap back at
  once, which is fine) or the control pushes nothing at all (then the select must
  re-read the state after the reply) → adjust the option mapping, no other change.
- **Why it matters:** cosmetic-only if it snaps back; a stuck dropdown is what users
  report as "the integration lies to me".
- **Result:** open.
- **Correction 2026-11-17 (WP-B.17, review round 1):** the shipped code never shows
  `Shade` at all — the current option follows **only** the reported off/auto value
  (the state `Jalousie.auto_state_uuid` resolves), so after a `shade` the dropdown
  keeps showing the last reported value; there is no optimistic option and no timer
  (`docs/spec/entities/select.md` §3). The "shows `Shade` only until the next push"
  line above predates that decision. What remains for the owner to observe and
  record: with the owner present and the blind actually moving, choose `shade` in
  HA and record the automation state before, during and after the move, alongside
  what the dropdown shows. **Pass:** the option equals the reported off/auto value
  whenever the control has reported one. **Fail** (the control pushes nothing after
  `shade`): the dropdown merely *looks* stuck until the next push — cosmetic only,
  and no code change follows; an optimistic fallback is exactly what §3 rules out.
  Related: the scene dropdown of `select.md` §4 ships **read-only** until `F#22` /
  `LC-R.5a-6` confirm the scene write path and the numbering.

### LC-R.5a-12. alarm: state before the first report, and the code prompt

- Owned by: WP-B.20 (alarm_control_panel)
- **Spec:** `docs/spec/entities/alarm_control_panel.md` §state; §code
- **The doubt:** the spec reports `unknown` until the Miniserver pushes the alarm's
  status (never an assumed "disarmed"), which is a behaviour change the owner will
  notice on every restart and during a reconnect; and whether a *non-secured* alarm
  should ask for a code at all is a choice, not a fact.
- **Observe first (read-only):** restart HA with debug logging for the integration and
  note how long the alarm entity stays `unknown` before the first status arrives.
- **Test (owner runs it):** watch the entity through a restart and a network blip; try
  to arm a non-secured alarm and see whether the prompt is acceptable. While that arm
  runs its exit delay, observe whether the panel shows `arming` while `armed_at`
  points at a moment in the future — the same observation is recorded by
  `LC-B.20-1` step 1.
- **Note (2026-11-18, WP-B.20 review round 1):** during that exit delay, also
  **Disarm** (from the panel or the Loxone app) and observe whether the block
  pushes anything on that disarm: does the panel leave `arming` on its own, or
  only after a push? The panel now re-derives its state at the `armedAt`
  instant on a one-shot timer precisely because this question is open [I] — a
  push on such a disarm (or its absence) is what this row still owes.
- **Pass:** the window is short enough to be honest, and the code prompt matches the
  installation.
- **Fail:** the window is long or the prompt is in the way → keep `unknown` (never a
  guessed state) but surface the reason in the entity's translation, and make the code
  prompt follow the entry option only.
- **Why it matters:** an alarm that shows "disarmed" while it is armed is a safety
  lie.
- **Result:** open.

### LC-R.5a-16. all platforms: the JSON types states actually arrive in

- Owned by: WP-B.5 (entity base); every platform reads through its decoder
- **Spec:** `docs/spec/entities/foundation.md` §shared decoder;
  `docs/spec/entities/binary_sensor.md` §on semantics
- **The doubt:** [I] the shared decoder answers *on* / *off* / *no information*
  for numbers, numeric strings and the words `on`/`off`, and treats everything
  else as no information. The mixed typing itself is recorded (`F#17`, `F#21`,
  the `F#27` note on a string `"0"`), but no document or capture lists which raw
  JSON types and literal texts a digital or flag state really pushes per
  firmware: does any block send the word `on`, a quoted boolean, a level state
  delivered as text? The accepted set is designed, not measured.
- **Observe first (read-only):** dump raw state messages with debug logging for a
  minute while the house runs, and record the JSON type and literal value of
  every boolean-ish state of a few representative blocks (`InfoOnlyDigital`,
  `PresenceDetector`, `SmokeAlarm`, jalousie flags, the NFC `deviceState`).
  NFC credential states stay redacted in the dump (`AGENTS.md` rule 2).
- **Test (owner runs it):** none beyond the observation — no command is sent.
- **Pass:** every observed value is one the shared helper decodes as intended,
  and the word set can be confirmed or shrunk here.
- **Fail:** a spelling or type the helper would silently treat as "no
  information" → extend the helper (one place) and pin the observed value here.
- **Why it matters:** one helper serves every platform; a value it misreads
  leaves entities stuck at `unknown` across the whole installation.
- **Result:** open.

---

## WP-F.8 — control-platform spec sweep

Three checks came out of aligning the control-platform specs with the library
specs (WP-F.8). They are marked **Blocking** here when the entity refuses to
send the command until the answer lands.

### LC-I.F8-1. light: controller `BRIGHTNESS` — does a `{pos}` write at `masterValue` dim the whole controller

- **Blocking:** yes (the controller light ships `ONOFF` only until this
  passes). Owned by: WP-B.6 (light).
- **Spec:** `docs/spec/entities/light.md` §1.1.
- **The doubt:** the document names `details.masterValue` as the uuid of the
  controller's master brightness sub-control but documents no brightness
  command at the controller address; the spec's reading is that the Dimmer
  command `{pos}` at the master's own address dims the whole controller.
  Writing "master" is a name reading, never observed.
- **Observe first (read-only):** pick a controller with a master, watch the
  circuit `position` states and `activeMoods` while you move the master in the
  Loxone app — note whether every lit circuit follows.
- **Test (owner runs it):** once B.6 offers the feature behind its flag: from
  Home Assistant set the controller light to 40 %, then to 90 %, and read the
  circuit positions and the room.
- **Pass:** every circuit the controller drives follows the requested level
  (each within its own limits), and the controller light's reported brightness
  follows the master position.
- **Fail:** only one output moves, or nothing moves (a `Code 200` proves
  nothing — `F#27`'s caveat) → the controller stays `ONOFF`-only and the
  brightness feature is dropped from `light.md` §1.1.
- **Why it matters:** a brightness slider that commands one lamp while the UI
  shows the whole room is the optimistic-state defect in feature clothing.
- **WP-B.6 (2026-11-11):** the flag is `light.CONTROLLER_BRIGHTNESS_VERIFIED`
  (`False`); setting it opens `BRIGHTNESS` on every controller whose `masterValue`
  names a dimmer, reads the master's `position` and writes `{pos}` at the master's own
  address (tested with the flag forced on).
- **Result:** PASS (2026-11-20, owner's house, coordinator-run). Writing `{pos}` at the
  controller's master address (`<uuidAction>/masterValue/40`, then `/90`) moved every lit
  circuit of one light controller (dimmer 80→40→90, colour pickers' brightness
  100→50→100); dark circuits stayed 0, and `activeMoods` became `[]` (manual mode) while
  the circuits stayed lit. `light.CONTROLLER_BRIGHTNESS_VERIFIED` is now `True`, so the
  controller light offers `BRIGHTNESS` wherever `masterValue` names a dimmer.

### LC-I.F8-2. light: `activeMoods` ordering when several moods are active

- **Blocking:** no (it decides which name the effect dropdown shows, not what
  the lamps do). Owned by: WP-B.6 (light).
- **Spec:** `docs/spec/entities/light.md` §6.
- **The doubt:** the spec renders the effect as the first `activeMoods` entry
  that names a listed, non-off mood. Whether the Miniserver pushes the list in
  activation order, mood-list order, or an order of its own is documented
  nowhere; with one active mood the question does not exist.
- **Observe first (read-only):** on a controller whose app mixes two moods at
  once, watch the `activeMoods` array across the two activations and note
  whether the later mood lands first or last.
- **Pass:** the array has a stable, describable order → state it in
  `light.md` §6; the effect then names whichever entry the spec's rule picks.
- **Fail:** the order is arbitrary → show the *lowest* matching mood id
  instead (a stable pick beats a flickering dropdown), and record the formula
  here.
- **Why it matters:** the effect dropdown is the only signal that a mixed
  state exists; a dropdown that alternates names teaches owners to ignore it.
- **WP-B.6 (2026-11-11):** the effect is the first `activeMoods` token that names a
  listed, non-off mood (`LoxoneControllerLight.effect`); the effect list is the
  non-off moods by name (`docs/decisions/B.6-lcv2-effects.md`).
- **Result:** PASS (2026-11-20, owner's house, coordinator-run). The list arrives in
  **activation order**: `changeTo/1` then `addMood/777` gave `[1, 777]`, the reverse
  sequence gave `[777, 1]`; while two moods are mixed `activeMoodsNum` is `-1`. The
  spec's "first entry" rule therefore names the mood switched on **first**; the sentence
  is in `docs/spec/entities/light.md` §6.

### LC-I.F8-3. switch: `TimedSwitch` turn-on per `isStairwayLs`, and the refusal when the detail is missing

- **Blocking:** yes (it decides which verb goes to a timer block; the wrong
  one turns a comfort switch off). Owned by: WP-B.14 (switch).
- **Spec:** `docs/spec/entities/switch.md` §2.
- **The doubt:** the document gives `pulse` the opposite meaning on the two
  block kinds (starts a stairwell countdown; turns a comfort/multifunction
  block off) and says the kind comes from `isStairwayLs`. The spec turns on
  with `pulse` for true, `on` for false, and *refuses* when the detail was
  never published. The refusal branch, and `on`'s behaviour on a comfort
  block, are not documented outcomes observed on hardware.
- **Observe first (read-only):** note `deactivationDelay`,
  `deactivationDelayTotal` and `isStairwayLs` on one block of each kind in
  the app.
- **Test (owner runs it):** with a B.14 build: turn on the stairwell block
  (expect the countdown to start or restart), turn on the comfort block
  (expect delay −1, permanently on), and — on a firmware that omits
  `isStairwayLs` — confirm HA refuses the turn-on with a named error and
  sends nothing.
- **Pass:** each block behaves as its branch promises; the refusal really
  sends nothing.
- **Fail:** `on` behaves differently from "permanently on" on a comfort block
  → correct the command table here and in `switch.md` §2; if `isStairwayLs`
  is missing on current firmware generally, the refusal needs a documented
  fallback decision, not a guessed verb.
- **Why it matters:** one guessed verb for every timed block was the legacy
  behaviour, and on a comfort block it silently means "off".
- **WP-B.14 (2026-11-11):** shipped as specified, behind
  `switch.timed_switch_turn_on`: `pulse` for `isStairwayLs` true, `on` for
  false, and a `ServiceValidationError` with `timed_switch_kind_unknown` (naming
  `isStairwayLs`) when the detail is missing — nothing is sent. Turn-off is
  `off` in every branch. The remaining time is the `deactivation_delay`
  attribute only while the countdown is above 0; the total is
  `deactivation_delay_total`.
- **Result:** open.

---

## WP-G.11 — platform specs realigned with the library (2026-11-03)

### LC-I.G11-1. climate: economy offsets — is the *streamed* sign of `absentMinOffset` / `absentMaxOffset` like the documented one?

- **Blocking:** no (no new command shape; the writers already exist and this
  read-back only pins their sign). Owned by: WP-B.9 (climate)
- **Spec:** `docs/spec/entities/climate.md` §1.3 ("the offset sign is defined
  once"), §Needs evidence
- **The doubt:** the spec reads the economy offsets as deviations from the
  comfort temperature (economy heats `comfort − absentMinOffset`, cools
  `comfort + absentMaxOffset`) and writes them back the same way. The
  document defines the parameters but never shows a streamed value beside the
  comfort temperature it deviates from, and a firmware that stored signed
  deviations instead of magnitudes would flip economy behaviour while every
  value still looks plausible. `F#32` cannot answer this: it is the
  schedule-preset check.
- **Observe first (read-only):** with an economy timer slot active, record
  `comfortTemperature`, `absentMinOffset`, `absentMaxOffset` and the reported
  target from the structure file and the pushed states — no command.
- **Test (owner runs it):** read-only pass above, then in the Loxone app set
  an economy offset to a clearly positive value and read back what the
  integration parses and re-renders.
- **Pass:** the deviation direction of the streamed states matches the
  spec's single definition, on both offsets.
- **Fail:** flip the reading sign in the one offset helper, pin the observed
  convention here, and re-check the write path against `number.md`.
- **Why it matters:** economy periods run on these offsets every day, and a
  flipped sign silently heats when it should cool while every value still
  looks plausible.
- **Where (WP-B.9):** read — `climate.economy_targets` (the one sign); write —
  refused while open (`economy_offset_unverified`, `climate.LoxoneRoomControllerV2._refuse_unverified`).
  Pass → drop the offset words from that refusal.
- **Result:** open.

### LC-I.G11-2. climate: heat/cool writes — does `setOperatingMode/4` / `5` (manual) do what the app does, and is 1/2 ever the right write?

- **Blocking:** yes (an HVAC mode write sends `setOperatingMode`; the wrong
  code leaves the controller on a schedule while Home Assistant believes it
  commanded heat). Owned by: WP-B.9 (climate)
- **Spec:** `docs/spec/entities/climate.md` §2 (the heat/cool write table)
- **The doubt:** the read path is settled (every automatic code reads as
  `auto`; the library decodes the mode from the instance category, never
  from a raw code). What remains is the **write target** for the HA modes
  `heat` and `cool`: the spec sends the manual codes `4` / `5` (the
  controller now holds a heating or cooling target), while the automatic
  heat-only / cool-only codes `1` / `2` keep following the schedule — a
  plausible write that silently does nothing until the next schedule event.
  No document puts both write candidates beside an observed result.
- **Observe first (read-only):** record `activeMode`/`currentMode` and the
  operating-mode state of one instance before, during and after setting heat
  once **from the Loxone app** (the app is the reference behaviour).
- **Test (owner runs it):** from HA select `heat` on one heating-capable
  instance, compare the reported operating mode and the controller behaviour
  against the app pass; repeat for `cool` on a cooling-capable instance;
  return to `auto` and confirm the schedule resumes.
- **Pass:** the HA write reproduces the app's observed code and behaviour;
  `auto` restores the schedule.
- **Fail:** if the app demonstrably writes `1`/`2` where the spec sends
  `4`/`5` (or vice versa), correct the one write table in `climate.md` §2,
  pin the observed codes here, and re-run the mode-matrix test.
- **Why it matters:** heat/cool are the only HVAC mode writes the entity
  offers, and a write that does nothing leaves Home Assistant believing it
  commanded heat while the controller keeps running the schedule.
- **Where (WP-B.9):** `climate.IRC_HVAC_TO_MODE` (heat → 4, cool → 5) is the
  one write table, and **the two writes are gated off** by
  `climate.IRC_HEAT_COOL_WRITES_VERIFIED = False` (review C3): `heat`/`cool`
  stay offered and read, a write is refused with `heat_cool_write_unverified`.
  The tests carrying `LC-I.G11-2` in their ids flip the flag and pin the rows
  (`test_hvac_mode_writes_the_one_table[heat-LC-I.G11-2]`, `[cool-LC-I.G11-2]`).
  Pass → set the flag to `True`.
  The read side is `climate.IRC_MODE_TO_HVAC` (every automatic code reads
  `auto`).
- **Result:** open.

---

## WP-I.1 — Home Assistant 2026.11 alignment (2026-11-05)

### LC-I.I1-1. devices: takeover — do a `LightControllerV2`'s circuits land on the controller's device, with its area?

- **Blocking:** no for the code (the spec already files a circuit on the
  controller's device, which is what the legacy domain did), **yes for owner
  trust** — it is the owner's own house that has to show the shape after a
  takeover. Owned by: WP-B.5 (device model), with B.6 for the circuits it shows
  and C.3 for the takeover that produces them.
- **Spec:** `docs/spec/entities/foundation.md` §1.2 (sub-entity rule, child
  devices and owner decision I-D1 as ruled 2026-11-05) and §1.4 (the area pass),
  `docs/spec/entities/light.md` §1 (the circuit rows),
  `docs/spec/entities/storage-layout.md` §2/§4 (what a takeover does with a circuit)
- **The doubt:** the specs now say a takeover produces **no device per circuit** —
  the circuit's entity moves onto the controller's device, because that is the
  device the legacy domain gave it and I-D1 was ruled to keep it that way. What
  has never been seen is whether the owner's install agrees, on the two things the
  owner actually looks at. First: after a takeover, does each circuit of a
  `LightControllerV2` appear on the controller's device page, and does the
  takeover create exactly one device for that controller rather than one per
  circuit? Second: does the area come from that device — does every circuit read
  as sitting in the controller's room, including a circuit the owner had placed in
  a different area from its controller in the legacy install, which under the
  riding shape has nowhere of its own to carry an area? A wrong answer is not
  visible as an error: the circuit just shows up in the wrong room, or on a device
  the owner did not expect.
- **No longer applies:** the child-device half of this entry — whether a child
  inherits the area of a taken-over parent device that was converted in place —
  died with the I-D1 ruling. No part this integration models is a child device
  today (`storage-layout.md` §2 lists no part device at all), so there is nothing
  left to observe there. The mechanism stays written up in `foundation.md` §1.2 for
  the one case that would qualify, and this entry is where the question is picked
  up again if the owner ever takes the child-device path.
- **Observe first (read-only):** after a takeover on this install, read the
  controller device and each circuit entity's `device_id`
  (`hass.helpers.device_registry` and the entity registry, read-only, or the
  device page in the UI), count how many devices the takeover created for that
  controller, and read the area each circuit reports. Then move the controller's
  area in the UI and read the circuits again. Nothing is sent to the Miniserver.
- **Test (owner runs it):** confirm what happens to a circuit that carried its own
  area in the legacy install — it either follows the controller or is reported as
  a lost placement, and the §1.4 pass must not try to place a circuit on its own;
  confirm a reload and a restart keep the same grouping.
- **Pass:** every circuit of the controller appears on the controller's device, no
  per-circuit device exists, each circuit's area reads as the controller's area,
  and moving the controller moves its circuits.
- **Fail:** any other shape — a circuit left on a device of its own, a circuit on
  no device, or an area that does not follow the controller — stops the takeover
  work on the device model, is recorded here with what was observed, and reopens
  the device-model ADR in B.5 and `foundation.md` §1.2. Do not paper over it with
  area writes in the entity layer, and do not create a per-circuit device as the
  fix: that is the device move I-D1 refused, and it needs its own owner decision,
  live check and tested migration.
- **Why it matters:** the takeover's device story is "devices are moved, not
  replaced" (`storage-layout.md` §4). If circuits do not land where the legacy
  identity puts them, either that promise or the riding shape is wrong, and the
  owner's rooms and device automations are what show it.
- **Result:** open.

### LC-I.I1-2. camera: intercom — can it receive audio back over a stream Home Assistant uses?

- **Blocking:** no (nothing in 1.0 declares the capability; the follow-up stays
  closed until this is answered). Owned by: WP-B.22 (intercom camera), as its
  optional two-way-audio follow-up.
- **Spec:** `docs/spec/entities/camera.md` §5 (capability stays at its default)
  and WP-B.22's "Optional follow-up"
- **The doubt:** Home Assistant 2026.11 lets a camera declare two-way audio,
  and the Loxone intercom family has a speaker, so declaring it is tempting. Two
  facts make it a hardware question: the frontend only offers the microphone
  when the camera "streams over WebRTC, natively or through a WebRTC provider
  like go2rtc. Two-way audio is not available over HLS", and this integration
  reaches the intercom through a proxied MJPEG view over the Miniserver, never
  through `CameraEntityFeature.STREAM` (`camera.md` §2/§4). Whether the
  intercom — or the Miniserver in front of it — accepts an inbound audio path at
  all, and over which transport (`audioInfo`/SIP is a separate, unexplored
  surface), is not documented here and has never been observed.
- **Observe first (read-only):** from the Loxone app (or Loxone Config) place a
  call to the intercom and confirm that two-way speech works there at all, and
  record which transport that call uses. No Home Assistant involvement.
- **Test (owner runs it):** only once a WebRTC path to the intercom exists in
  this integration: enable the **Two-way audio** Labs preview over an HTTPS
  instance, declare the capability on one intercom, and confirm the far end
  actually hears the owner — not merely that the UI showed a microphone.
- **Pass:** audio demonstrably reaches the intercom through the stream Home
  Assistant uses; declare the capability for that model only, and name the
  transport that made it work.
- **Fail:** leave `camera_entity_capabilities` at its default (as 1.0 ships),
  close the follow-up here so nobody reopens it from the release notes, and keep
  the two-way path out of the integration unless a real transport arrives.
- **Why it matters:** a declared capability opens a microphone in every card
  that shows the camera; if the audio has nowhere to go, the owner believes the
  door intercom heard them. The claim is also unfalsifiable from a capture — it
  is a speaker on real hardware.
- **Result:** open.

---

## Filed from other packages' reports — integration `LC-I.*` entries (WP-G.12)

The spec teams of WP-F.7, WP-F.8 and WP-F.9 drafted live checks into their run
reports and cited them in `docs/spec/entities/` as `LC-F.7-<n>` / `LC-F.8-<n>`
/ `LC-F.9-<n>` — but most never landed here, and **the library repository has
its own `LC-F.7-*`, `LC-F.8-1` and `LC-F.9-1` with different meanings**
(finding K-36). Owner decision O8: integration live checks are `LC-I.<pkg>-<n>`
("integration, drafted in <pkg>"). This patch files that set in one step:

* the WP-F.8 entries already filed above are **renamed** `LC-F.8-<n>` →
  `LC-I.F8-<n>`, and `LC-B.1-1` → `LC-I.B1-1` (headings only; the entries are
  unchanged);
* `LC-I.F7-1` is **retired** (see its row — superseded by library `LC-F.10-4`);
* `LC-I.F7-2`, `LC-I.F7-3` (drafts: `docs/rework/reports/WP-F.7.md` §7) and
  `LC-I.F9-1`…`LC-I.F9-6` (drafts: `docs/rework/reports/WP-F.9.md` §4) are
  filed below, text as drafted;
* `LC-I.G10-1` is the one new draft from `docs/rework/reports/WP-G.10.md` §4 —
  quoted as drafted on the WP-G.10 branch; **apply this patch after G.10
  merges** and keep G.10's final text if it differs.

Until the specs are fully rewritten to `LC-I.*` (G.10 does its four files;
G.11/G.13/G.14 the rest), a spec citation `LC-F.7-2` in **this** repository
means `LC-I.F7-2` here; a bare `LC-F.7-2` in a **library** file means the
library's own. Check the repository before reading an id.

### LC-I.F7-1. analog values: can a genuine −1 arrive on an analog stream? — RETIRED

- **Retired by** the 2026-11-03 review (finding K-8) in favour of library
  `LC-F.10-4`, which asks the same question where the decoder lives: the −1
  sentinel is leaving the library's public surface, so the integration-side
  duplicate would answer a question about a rule being removed. Do not run it;
  the library entry gates the decoder. The generic integration decoder keeps
  no −1 marker (foundation §6), and a real −1 entering statistics after the
  library change is a documented takeover consequence (storage-layout §3a).

### LC-I.F7-2. what does an installed legacy entity actually carry? (registry dump)

- Owned by: WP-C.1 (fixtures), WP-B.30 (parity data); rule written by WP-F.7
- **Spec:** `docs/spec/entities/storage-layout.md` §3a, `foundation.md` §1.4
- **The doubt:** [I] §3a is the parity oracle for taken-over entities, and
  almost none of it is recorded: per-format device class and state class, the
  metering-keyword behaviour as installed, the `totalNeg`/`storage` registers,
  sub-reading classes, display precision, enabled-by-default, whether
  intercom outputs exist as `switch` anywhere, and whether a taken-over
  house's area names really come from Loxone rooms.
- **Observe first (read-only):** on an install still running the legacy
  integration, export the entity and device registries (`.storage` snapshot
  or the registry API — read-only, nothing written), and for every frozen
  unique-id shape record: domain, `unit_of_measurement`, `device_class`,
  `state_class`, `suggested_display_precision`, enabled state, and for each
  device its area name and identifier set. **Mask before saving:** real
  serials, MACs, IPs, host and project names, user names and every NFC state;
  keep unique ids, domains, units and classes (unique ids are uuids — publish
  a hash or keep the file private, do not paste it into an issue).
- **Test:** not needed beyond the export.
- **Pass:** §3a's rows match the export, and `entity_contract.json` is
  generated from the export.
- **Fail:** any row differs → that row is corrected to the export, and the
  difference is a documented parity rule, not a bug the takeover introduces.
- **Why it matters:** a wrong state class or unit on a moved entity corrupts
  long-term statistics in every taken-over home, and nothing else catches it.
  **This entry gates the whole parity chain.**
- **Result:** open.

### LC-I.F7-3. one real `loxone_event` / `loxone_nfc_auth` payload

- Owned by: WP-C.6 (compatibility shims); rule written by WP-F.7
- **Spec:** `docs/spec/entities/services-and-events.md` §2
- **The doubt:** [I] §2 states the payload keys C.6 must reproduce (one uuid
  key + `entry_id`; `uuid`/`name`/`user`/`code_date`/`entry_id` for the auth
  event) and that the legacy payload's envelope contained more than values.
  Nobody has recorded what an install's automations actually receive — whether
  an envelope-level keepalive-ish key is present, and whether weather or
  daytimer table pushes appear there at all. While `legacy_compat` is on, the
  `entry_id` the shim fires must be the **legacy** entry id recorded in the
  takeover data (2026-11-03 review finding K-14), which these samples also
  settle.
- **Observe first (read-only):** on an install running the legacy integration,
  fire a state change and an NFC authentication while an automation traces the
  two event types, and save one sample of each payload. **Redact after
  capture:** every NFC credential state (`lastcode`, `lasttag`, `events`,
  `lastid`, `nfcLearnResult`), user names and any text-state content that is
  not a fixed label; keep the key names and value *types*.
- **Test:** not needed beyond the two samples.
- **Pass:** the samples match §2's tables, so the shim reproduces them key for
  key.
- **Fail:** the payload carries keys §2 does not list → either C.6 reproduces
  them or the difference goes into the takeover review text, and §2 is
  corrected; an automation scanner (C.5) says whether anything reads them.
- **Why it matters:** an automation that silently stops receiving a key is
  the failure users feel at takeover, and it is invisible in logs.
- **Result:** open.

### LC-I.F9-1. media_player: audio zone — the volume scale and `maxVolume`

- Owned by: WP-B.21 · **Settles:** the one volume mapping rule — `media_player.md` §4.
- **The doubt:** [I] the pushed `volume` state and the `volume/{v}` argument
  are assumed to share one 0–100 scale, and `maxVolume` (16.1+) is assumed
  *not* to be a ceiling that changes the mapping.
- **Observe first (read-only):** set a zone whose `maxVolume` is below 100 to
  full volume from the Loxone app and from Home Assistant; watch the `volume`
  stream and the outgoing command.
- **Pass:** the same number round-trips and the app agrees with the card.
- **Fail:** the zone caps, rescales or ignores → the one mapping helper changes
  and §4's `maxVolume` paragraph becomes a rule instead of a refusal.
- **Result:** open.

### LC-I.F9-2. sensor: NFC reader — the `deviceState` bitmap in practice

- Owned by: WP-B.11 · **Settles:** how the bitmap is worth surfacing — `sensor.md` §6.
- **The doubt:** [D] the bit meanings (0 offline, 1 dummy, 2 nfc unavailable);
  [I] which bits a real reader ever sets and how often the state is pushed.
- **Observe first (read-only):** watch the raw `deviceState` across a reader
  reboot and after disabling the NFC part in Config.
- **Pass:** only the offline bit moves in normal life → `online`/`offline`
  state plus a flags attribute is right.
- **Fail:** the other bits carry the useful signal → the state becomes the
  flag sensor instead.
- **WP-B.11 (2026-11-11):** `sensor.nfc_device_state` decodes bit 0 to `online`/
  `offline` and bits 1-2 to the translated `flags` attribute (`dummy`,
  `nfc_unavailable`); a negative, fractional or non-numeric value is no information. The
  sensor is disabled by default and diagnostic. Owner, after merge (read-only): enable it
  on one reader and note the raw values over a day (the `flags` attribute).
- **Result:** open.

### LC-I.F9-3. sensor: EnergyFlowMonitor — which nodes carry their own state

- Owned by: WP-B.12 · **Settles:** whether a per-node actual-power sensor is
  buildable at all — `sensor.md` §2.6.
- **The doubt:** [D] only root-level nodes carry `actualEfmState`; [I] which
  nodes a real project marks that way, and what unit their format carries.
- **Observe first (read-only):** dump one EFM block's `details.nodes` from a
  live structure file and list the nodes that have `actualEfmState`.
- **Pass:** root nodes carry it with a power format → §2.6's conditional row
  becomes a real row.
- **Fail:** nothing carries it → the per-node sensor stays out of 1.0 and only
  the (post-1.0) `get/{view}` path can show EFM data.
- **Result:** open.

### LC-I.F9-4. binary_sensor: smoke detector — when the cause bitmask arrives

- Owned by: WP-B.13 · **Settles:** whether cause sensors are created at setup
  or on the first bit — `binary_sensor.md` §3.
- **The doubt:** [D] the bitmask and its four bits; [I] whether a detector
  pushes `alarmCause` while idle, and whether two bits ever arrive together.
- **Observe first (read-only):** with debug logging, watch one detector block
  at idle, during a test alarm and after leaving service mode.
- **Pass:** pushed at idle → cause sensors exist from setup and start `unknown`.
- **Fail:** it only arrives with an alarm → the entity appears on the first
  bit (the window-contact lock rule) and §3 follows.
- **Result:** open.

### LC-I.F9-5. sensor / binary_sensor: ventilation — the states a Gen-2 block pushes

- Owned by: WP-B.11, WP-B.13 · **Settles:** which of §2.8's rows and the
  presence binary sensor get a real entity — `sensor.md` §2.8,
  `binary_sensor.md` §2.
- **The doubt:** [D] the block's documented state list; [I] which of
  `presence`, `airQualityIndoor`, `humidityIndoor` and the two limit states a
  real Gen-2 block pushes, and whether `airQualityIndoor` is a ppm value on
  every project.
- **Observe first (read-only):** dump one `Ventilation` block's `states` map
  and watch which uuids are pushed over an hour of normal operation.
- **Pass:** the documented uuids arrive → every §2.8 row is live and
  `presence` is a real binary sensor.
- **Fail:** only speed/mode arrive → the rows stay specced but create nothing,
  and `airQualityIndoor` loses its `carbon_dioxide` class if it is not ppm.
- **WP-B.11 (2026-11-11):** a state the block does not advertise builds no sensor, so a
  missing state is a missing card; `presence` stays a binary sensor (WP-B.13) and `speed`
  the fan's (WP-B.10).
- **Result:** partly open (2026-11-20, owner's house, coordinator-run). The one
  `Ventilation` block (`details.type` `Generic`) carries and streams the reading states,
  so every §2.8 row it lists gets an entity — but its details report the features absent:
  `hasPresence`, `hasIndoorHumidity` and `hasAirQuality` are all `false` (likewise
  `hasHumidityMax`, `hasAbsenceMin/Max`, `hasPresenceMin/Max` and `hasHeatExchanger`).
  The cards those rows build read as noise: the presence binary sensor is always off,
  indoor humidity reads 0 %, air quality 0 ppm, `temperatureIndoor` streams `-99` as a
  reading and `temperatureOutdoor` streams 0. Whether a `false` `has*` detail must
  suppress its row is **not specced**: `sensor.md` §2.8 and `binary_sensor.md` §2 gate
  only on the state being in the `states` map, and the library documents `has*` as
  structure-file details without any consumer rule. Filed as a spec owner question
  (`docs/rework/reports/WP-LF.1.md`); no rule invented, no code changed. `-99` as a
  no-reading sentinel is documented nowhere either → same owner question.
- **WP-LF.2 (2026-11-20, refined 2026-11-21):** the `has*` half shipped. Every §2.8 row whose
  feature the library's spec names a detail for is now dropped only when the block's `details`
  *name* that detail and answer `false`: the presence binary sensor on `hasPresence`, indoor
  humidity on `hasIndorHumidity` (the corrected spelling counts too), the humidity limit on
  `hasHumidityMax` and the four limit sensors on `hasPresenceMin/Max` and `hasAbsenceMin/Max`
  — the detail list of `LIB ventilation` §States; key presence read from `control.details`,
  the value through the library's `Ventilation.typed_details`. A detail the block does not
  name keeps its entity — owner decision 2026-11-21: silence is not a refusal, and hiding on
  a missing detail would drop working cards on installs the flag was never written for.
  `airQualityIndoor`, `airQualityMax` and the rest of §2.8 name no such detail, so they keep
  the state-only gate. The block observed here therefore loses the always-off presence card,
  the 0 % humidity card and the 0 % limit cards; at the next setup those refusals also remove the
  registry records an existing install holds for the refused rows (unplanned-row sweep, reason
  ``not_advertised``, this entry only, and never while the entry's ``takeover_review`` issue is
  open). `-99` on `temperatureIndoor` shipped
  in round 2 as the owner decision WP-LF.1 filed: the streamed `-99` is **this block's**
  observed value on that state (live observation, quoted above — not a spec rule), and only
  that exact number on that exact state publishes no reading; `-99` elsewhere stays a
  number. Whether the integration specs must *require* the `has*` gate is still open as the
  spec-owner question above; what shipped is the rule the library's detail list supports.
- **WP-H.1 re-check (2026-11-25, owner's house, Gen 1 firmware 17.3.11.10):** the
  shipped rule behaves exactly as the two rounds above filed it — **passed**:
  `temperatureIndoor` streaming `-99` shows no reading (the sensor reads unknown)
  and every row whose `has*` detail reads `false` is absent from the box
  (presence binary sensor, indoor humidity and the limit rows). No new rule, no
  code change; the earlier observation stands.
- **WP-I.3 (2026-11-26, owner's house, Gen 1 firmware 17.3):** the ventilation block's details
  name `hasAirQuality: false` (and `hasHeatExchanger: false`); the air-quality sensor shows
  0 ppm → hidden after WP-I.3 (re-checked live on the test HA the same day: both entities and their registry records gone): `airQualityIndoor` and `airQualityMax` now refuse a named
  `false` exactly like the humidity rows, and the next setup removes the registry records an
  existing install holds for them through the same `not_advertised` sweep; a block that does
  not name the detail keeps both. The library spec names no reading gated on
  `hasHeatExchanger`, and the integration exposes nothing from the observed `heatExchanger`
  state either, so that flag gates nothing here.

### LC-I.F9-6. sensor: energy prices — what a price format actually carries

- Owned by: WP-B.12 · **Settles:** whether any price sensor may carry
  `monetary` and a unit at all — `sensor.md` §2.5.
- **The doubt:** [I] whether real `details.format` strings for `pricePerkWh`,
  `pricePerHour` and a `SpotPriceOptimizer` carry a bare currency token or
  only a rate (`%.3f€/kWh`), and whether the detail is present at all.
- **Observe first (read-only):** dump the `details.format` of every
  price-bearing control in a live structure file.
- **Pass:** a bare currency token appears → those sensors get `monetary` +
  `total`, rate ones stay classless.
- **Fail:** only rates, or no format detail → §2.5 stands exactly as written.
- **Result:** open.

### LC-I.G10-1. repairs: token rights — is there a decodable user-rights source?

- **Blocking:** no (it gates one repair key; without it `user_rights` stays
  diagnostics-only). Owned by: WP-B.29 (repairs/diagnostics), after
  CG-F12-4 (`token_rights`) lands in the library.
- **Spec:** `docs/spec/entities/services-and-events.md` §4.
- **The doubt:** [I] a "your rights are too low" repair needs a source a
  human can decode. The structure file's `currentUser.userRights` field is
  contradictory on real captures (library `LC-R.2b-7`), and the library's
  `token_rights` is raw and undecoded (CG-F12-4, pending gate).
- **Observe first (read-only):** after CG-F12-4 lands, read
  `session.token_rights` on a visualisation user with deliberately limited
  rights and compare against what that user may operate in Loxone Config.
  Do not send commands that change anything.
- **Pass:** a named mapping from token-rights parts to user-facing rights
  exists → `user_rights` may become a repair using that mapping.
- **Fail:** raw text with no stable structure → the key is dropped from the
  plan, rights stay in diagnostics.
- **Why it matters:** a repair that mislabels sufficient rights as
  insufficient is worse than no repair; it sends owners to the wrong settings
  page.
- **Result:** open.

---

### LC-I.B4-1. config flow: do other Loxone devices answer the Miniserver probe?

- **Blocking:** no (a wrong guess shows a discovery card for a device that is
  not a Miniserver, or hides one that is). Owned by: WP-B.4 (config flow, DHCP
  step).
- **Spec:** `docs/spec/entities/foundation.md` §1.2 (identity from the probe);
  R2 §2.5; library `docs/spec/transport.md` §2.7.
- **Where:** `config_flow.py` `LoxoneConfigFlow.async_step_dhcp` — the
  `not_loxone_miniserver` abort after `HttpApi.probe_api_key()`.
- **The doubt:** [I] other Loxone devices share the OUI `50:4F:94` (Intercom,
  Audioserver, R2 §2.5) and so trigger the manifest's DHCP matcher
  `504F94*`. The flow assumes they do **not** answer `GET /jdev/cfg/apiKey`
  with an LL reply that carries `snr` and `version`, and aborts
  `not_loxone_miniserver` for them. If one does answer, it would be offered as
  a Miniserver.
- **Observe first (read-only):** for each Loxone device in the house other
  than the Miniserver (if any), from a LAN host run
  `curl -s http://<device-ip>/jdev/cfg/apiKey` — a read-only GET, no
  credentials. Note only the HTTP status and whether the body is an LL envelope
  with `snr` and `version` keys; do not copy the values (serial, key) anywhere.
- **Pass:** no non-Miniserver device answers with such an envelope → the abort
  stands as written.
- **Fail:** a device answers with `snr` and `version` → the DHCP step needs a
  second discriminator (for example the structure file's `msInfo`, which needs
  credentials) before it shows the confirm form; change `async_step_dhcp`.
- **Why it matters:** a discovery card that cannot be completed is noise, and
  completing it with Miniserver credentials against an Intercom fails in a
  confusing way.
- **Result:** open.

---

## Regression sweep

User-visible symptoms to confirm fixed before a release (the upstream issue numbers are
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
- **Settles:** whether command casing matters for the climate command words —
  `docs/spec/entities/foundation.md` §4 (every platform builds commands the same way).
- **The doubt (was):** [R] Loxone Config itself writes these command words in lower
  case (`setcomforttemperature/`, `setcomforttemperaturecool/`,
  `setabsentmintemperature/`, `setabsentmaxtemperature/`, `setmanualtemperature/`,
  `setoperatingmode/`, `setcomfortmodetemp/`; found in `LoxoneConfig.exe` 2026-10 by a
  reverse-engineering pass). The legacy integration sent the camel-case Structure-File spelling for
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
    The legacy integration's preset-mode command did nothing on this block.
  - It also read the wrong state for the current mode: it read `mode` (a static
    config value, 2 here). The live status is `activeMode`, an **override enum**
    (0 = automatic, 6 = manual override), *not* the airflow mode. Neither the read
    source nor the label map (`{2:Low,3:Medium,4:High,5:Auto,6:Away}`) is correct.
  - The real user-facing presets are the **`timerProfiles`** (e.g. Resting), which the
    legacy integration ignored entirely.
  - Not fixed in code at port time: the fan entity needs a redesign grounded in this
    data — presets from `timerProfiles`, `activeMode`/`ventReason` as diagnostics,
    modes read from `details.modes`. The exact command verbs to select a timer profile
    / set a mode are still unknown and must be determined (Loxone docs or an app-side
    capture) before WP-B.10 implements them — guessing them is how PC-31 went wrong
    the first time.
- **WP-B.10 (2026-11-11):** closed out in code. No `setMode` exists in the library or
  the integration; presets are `automatic` plus `details.timerProfiles`
  (`fan.preset_labels`, `command_preset`); the airflow mode is read from `mode` and
  only ever passed back as the override's `{modeId}`. A test asserts that no fan
  write is ever `setMode` (`tests/platforms/test_fan.py::test_no_write_is_ever_set_mode`).
  Decision record: `docs/decisions/B.10-ventilation-model.md`.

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
- **WP-B.10 (2026-11-11):** closed out in code. `percentage` is `speed`; a speed
  write is `Ventilation.command_timer(fan_override_duration, speed, <current
  mode>, -1)` and reverts at the interval end; the interval is the entry option
  (default 3600 s, the value observed here). The revert becomes visible with
  WP-B.11's override-end sensor (`sensor.md` §2.8). Decision record:
  `docs/decisions/B.10-ventilation-model.md`.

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
  did**; a later change in the legacy project (its WP-4.4) swapped the values on an unverified guess (home
  armed away) and was reverted. The read mapping (`armed and disabledMove ->
  ARMED_HOME`) was correct and unchanged; night (=home) and vacation (=away) follow.
- **Also observed:** `delayedon` starts a ~594 s (~10 min) exit-delay countdown on this
  block before `armed` flips; `on` arms immediately. The delay and the movement flag
  are independent axes. `off` disarms cleanly from either.
- **Lesson recorded honestly:** the legacy project's 707-test suite was green throughout because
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

      red/100                 (the shape the legacy channel command assumed)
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

---

## WP-B.5 — registry, generic entity, command path

### LC-I.B5-1. all write platforms: does any control in the house carry a read-only `restrictions` bit?

- **Owned by:** WP-B.5
- **Where:** `platform_setup.plan_entities` (the `writes` rule) and
  `commands.async_send`, both through the library's `is_writable`.
- **The doubt:** [D] Structure File v17 p. 15-16 documents `restrictions` bit 1
  (read-only, internal) and bit 5 (read-only, external); bits 0/4 only mark a
  control as referenced. The integration builds no write entity for a control
  with bit 1 or 5 set and refuses a write to one with `control_read_only`. No
  non-zero value has ever been observed on a real integration user (library
  `LC-A.8-1`), so whether the rule ever hides an entity on a real house is open.
- **Observe first (read-only):** the owner inspects the house structure file
  (the private copy, never committed) for any control or sub-control whose
  `restrictions` value is non-zero, and records only the **count** per bit and
  the control **types** — no names, no uuids.
- **Test (owner runs it):** read-only inspection only. No command is sent.
- **Pass:** no control carries bit 1 or 5 — the rule hides nothing on this house.
- **Fail:** some control carries bit 1 or 5 — note its type; if the Loxone app
  still lets that user switch it, the bit is not enforced for this user and the
  side question goes to the library's `LC-A.8-1`.
- **Why it matters:** a wrongly read bit would silently drop every write entity
  of a control at setup.
- **Result:** PASS (2026-11-20, owner's house, coordinator-run). 84 controls carry a
  `restrictions` value and all 84 read `0`: no control carries bit 1 or 5, so the
  read-only rule hides nothing on this house. Non-blocking as filed.

---

## WP-B.14 — switch

### LC-B.14-1. switch: audio zone presence simulation — what does the zone's `presence` state carry?

- **Owned by:** WP-B.14 (switch); the zone itself is WP-B.21 (media_player).
- **Where:** `switch.zone_presence_is_on`.
- **The doubt:** [I] `switch.md` §2 reads the presence-simulation switch from the
  zone's `presence` **state** (its uuid is also the frozen unique id), but the
  library documents no such state on `AudioZoneV2` — only the `details.presence`
  permission mask and the `presenceFrom`/`presenceTo` window (aioloxone
  `controls/audio.md`). The integration reads the state through the shared on/off
  decoder (`foundation.md` §7): above 0 on, 0 off. Whether the state is a 0/1 flag,
  a bitmask like the permission detail, or something else is not documented.
  The write half is [D] (`presence/on` / `presence/off`).
- **Observe first (read-only):** on a zone whose `details.presence` has both bits
  set (value 3 or 7), watch the zone's `presence` state while turning the presence
  simulation on and off in the Loxone app. Record only the values, no names.
- **Test (owner runs it):** with a B.14 build, turn the zone's `Presence` switch on
  and off in Home Assistant and watch the same state and the app.
- **Pass:** the state is 0 while the simulation is off and a positive value while
  it is on, and the switch follows it.
- **Fail:** the state carries something else (a mask, a time) → give it its own
  decoder in the library and read it there; the switch keeps its id and commands.
- **Why it matters:** a misread state shows presence simulation off while the
  house is pretending to be occupied, or the reverse.
- **Result:** open. Non-blocking.

---

## WP-B.10 — fan

No new `LC-B.10-<n>` entry: every write the fan platform sends is documented
(`setTimer/…`, `setTimer/0` [D SF17 p. 141]) or observed (`F#3`), and the open
hardware questions already have their rows — `LC-R.5a-3` above (a durable stop) and
the library's **`LC-A.11-6`** (profile selection; aioloxone `LIVE-CHECKS.md`). Also
gated elsewhere: whether real installs still hold a fan-domain ventilation presence
(`LC-I.F7-2`; `docs/decisions/B.10-ventilation-model.md` §8).

The integration side of `LC-A.11-6`, for the owner after merge (these **write**):

1. *Read-only — the baseline:* switch debug logging on. Write down `speed`, `mode`,
   `activeTimerProfile`, `overwriteUntil` and `ventReason`; if `activeTimerProfile` is
   not −2, note the running profile's index too. From the structure file note **counts
   and numbers only** — how many `timerProfiles`, and per index its `interval`,
   `speed.value`/`speed.enabled`, `modes` and `defaultMode` (no names into any
   repository). **Flag any profile with `interval` 0 or missing, no `defaultMode` or no
   `speed.value`: do not select it** (Home Assistant refuses it with
   `ventilation_profile_incomplete` and sends nothing; an interval of 0 would otherwise
   be the undocumented `setTimer/0/…`). In the app, note which `activeTimerProfile`
   index each profile shows while it runs.
2. Check that the fan's `preset_modes` are "Automatic" followed by the profiles in that
   index order, under the names given in Loxone Config.
3. Select the **index 0** profile (if it is not flagged) from Home Assistant. The log
   shows `setTimer/{interval}/{speed}/{defaultMode}/0`. Read back:
   `activeTimerProfile` 0 (the fan's preset shows that profile — index 0 is a
   profile, not "none"), `speed` = the profile's speed, `overwriteUntil` ≈ now +
   interval, and whether `mode` changed to the profile's `defaultMode`.
4. If an unflagged profile has `speed.enabled` false, select it and note whether `speed`
   moves to the profile's `speed.value` or stays.
5. **Restore:** choose "Automatic" (`setTimer/0`); read back `activeTimerProfile` −2 and
   `overwriteUntil` 0, and check that `speed` and `mode` are back at the step-1 values.
   If a profile was running at the baseline, re-select it and check its index reads
   back. Switch debug logging off.

**Settles:** a profile index behaves like the manual timer and the preset reads
back → no change; a non-changeable profile ignores the speed → no change (the
library sends it anyway, `command_preset`); it applies the speed → the library's
`command_preset` must send the device's own value instead; `defaultMode` is not
the mode the app uses → the library's preset builder changes, not this platform.
(The library's own `LC-A.11-6` step 5 — one timer per `modeId` — changes the airflow
mode and should end with the same restore; that row is the library's.)

---

## WP-B.12 — sensor: energy model

**F#19 is carried, not resolved.** What this package settled from documents is
the half that needed no hardware: the four non-meter energy blocks
(`EnergyManager`, `EnergyManager2`, `PowerUnit`, `Wallbox`/`Wallbox2`) have no
meter registers, so the register table no longer runs over them and their
phantom `Actual` / `Total` / `Total Neg` / `Level` ids are declared exceptions
(`sensor.md` §2.6, `tests/parity/declared_exceptions/sensor_energy.yaml`).
What F#19 still asks is the half only a volunteer install can answer: whether a
live structure file of those four types matches the per-type state lists of v17
(`EnergyManager` p. 60, `EnergyManager2` p. 61, `PowerUnit` p. 143, `Wallbox2`
p. 41) **exactly**, including the format keys — library `LC-A.12-3` asks the
same for the library's typed states, so one capture settles both.

Rows this package builds on, none of which it resolves:

| Row | What it gates here |
|---|---|
| `LC-I.F7-2` (registry dump) | whether an install really holds the phantom ids, and what the taken-over `Level` entity really carries (energy + `measurement`, `sensor.md` §2.2) — the owner's decision `sensor.storage_level_model` waits on it |
| `LC-I.F9-3` | the per-node `actualEfmState` sensor of an `EnergyFlowMonitor`: no EFM sensor at all until it is answered (`sensor.md` §2.7) |
| `LC-I.F9-6` | whether any price sensor may carry `monetary` and a unit: only a **bare currency** format does, a rate does not |
| library `LC-A.12-1` | whether the Loxone app renders the same storage percentage — the entity does not wait for it, the division is documented |
| library `LC-A.12-3` (volunteer) | the real `states`/`details` of `EnergyManager2`, `PowerUnit`, `Wallbox2` and an EFM |

### LC-B.12-1. sensor: does any meter register ship without a format detail?

- **Blocking:** no. Owned by: WP-B.12.
- **Settles:** whether the documented format fallback ever fires on real
  hardware, or whether every real meter ships every format key. The chain is
  per register, not one global chain (library `meter_format`, `sensor.md` §2.1):
  `actual` reads `actualFormat`, every `total` including the period totals reads
  `totalFormat`, `storage` reads `storageFormat`, and only `totalNeg*` tries
  `totalFormatNeg` first and falls back to `totalFormat`; each of those falls
  back to `"%.1f"` on its own, which carries **no unit**, so no device class
  either.
- **The doubt:** the fallback chain is [D] (SF17 p. 101 names the format keys
  and the default), but whether a real `Meter` control ever omits one is [I].
  A register that lands on the fallback publishes a unitless number on purpose
  — a sensor with no unit rather than a wrong one — so the failure mode of the
  doubt is a bare card, not a wrong unit.
- **Observe first (read-only):** on a Miniserver with meters, dump the
  structure file (diagnostics of the existing integration, or the structure
  file itself) and note **counts and keys only**: for each `Meter` control,
  which of `actualFormat`, `totalFormat`, `totalFormatNeg`, `storageFormat` are
  present, and how many of its state uuids are listed at all. No names, no
  values into any repository.
- **Pass:** every advertised register carries its format key → the fallback
  stays dead code that the tests keep honest (it is the documented last resort,
  not a guess), nothing changes.
- **Fail:** a real meter omits a format key for a register it pushes → the
  unitless number is the shipped behaviour and stays; if that card is useless
  in practice, the *spec* decides whether such a register is published at all
  (`sensor.md` §2.1 changes first, this platform follows).
- **Why it matters:** a unit invented here (assuming kW for a unitless `%.1f`)
  would land on the energy dashboard as a wrong energy figure; the honest
  reading is a number with no unit and Home Assistant's own derivation
  offered to the owner.
- **Result:** PASS (2026-11-20, owner's house, coordinator-run). Seven `Meter` controls
  (`details.type` `legacy`) carry the states `actual`/`total` with formats `%.3fkW` and
  `%.1fkWh`; none ships without a format, so the documented fallback never fires on this
  hardware and stays the tested last resort it is specced to be.

## WP-B.13 — binary_sensor

Nothing this package builds is gated on hardware it has not been told about, but
not everything it builds on carries the same tag (`binary_sensor.md` §2-§4 and its
§6 table):

* the shared on/off reading and the smoke cause bits are **[D]** (Structure File
  v17, `binary_sensor.md` §2-§3);
* the window bit table is **[D]** for the three-way position and the lock bits
  (p. 142), while the lock-bit-without-closed case rests on a reporter's sequence
  **[X]** and this repository's check of the whole decoding, **`F#24`, is open**;
* the ventilation `presence` state is documented **[D]** (p. 96), but whether a
  Gen-2 block really pushes it is **[I]** — `LC-I.F9-5`;
* whether a detector pushes cause bits while its level is 0, or several at once,
  is **[I]** — `LC-I.F9-4`.

The two places where the platform *infers* rather than reads are kept behind a
named helper and stay open:

* `inferred_device_class` (the on/off wording table) is the integration's side of
  **`F#16`** and library **`LC-A.9-6`** — an unknown phrase gives no device class,
  so the failure mode of a wrong table is a bare card, never a wrong class;
* `reported_causes` reads the static `details.availableAlarms` to decide which
  cause sensors exist at all, which is the [I] half of `F#16` and is asked again
  below, because here a missing detail silently means *no cause entities*.

Rows this package builds on, none of which it resolves:

| Row | What it gates here |
|---|---|
| `F#16` / library `LC-A.9-6` | the `InfoOnlyDigital` wording table (`infer_digital_kind`); an unmatched phrase publishes a sensor with no class |
| `F#23` | whether a presence detector ever advertises illuminance or noise sub-states (no sensor today, `sensor.md` §10) |
| `F#24` | the window-monitor bit meanings and the lock-bit-without-closed case, including a bare 8/16 that the library reads as closed (library `LC-A.10-3`) |
| `F#28` | `jLocked` shapes behind the shared `locked`/`locked_by`/`lock_reason` attributes this platform deliberately does not turn into a sensor |
| `LC-I.F9-4` | whether a real detector pushes `alarmCause` while its level is 0, and whether several bits arrive at once |
| `LC-I.F9-5` | whether a Gen-2 ventilation really pushes its `presence` state |
| `LC-I.F7-2` | whether a taken-over house still holds the dropped `<uuidAction>-locked` id or a `fan.*` ventilation presence id |

### LC-B.13-1. binary_sensor: does a detector's live cause mask ever name a cause its detail does not list?

- **Blocking:** no. Owned by: WP-B.13.
- **Settles:** whether the cause *sensors* (the new `<uuidAction>-cause_<name>`
  ids) are complete. They are created from the static
  `details.availableAlarms` bitmask, because a house of detectors does not need
  four cards each and an entity that appears and disappears with a live value is
  worse than one that is simply off. The live `alarmCause` mask is decoded with
  the same library helper and published as the `alarm_cause` attribute, so the
  attribute can name a cause that has no entity.
- **The doubt:** [D] gives both halves (v17 p. 120-121 names `availableAlarms`
  and the live mask with the same bit table) but never says the live mask is a
  subset of the detail. Whether an older firmware omits `availableAlarms`
  altogether is [I] too, and `F#16` already asks for one detector block's
  details for that reason.
- **Observe first (read-only):** on an install with a smoke detector, enable the
  detector's cause entities and compare, over one week of normal life plus one
  real or drilled alarm, the `alarm_cause` attribute of the main sensor with the
  cause entities that exist for that block. Record cause *names* only
  (`smoke`, `water`, `temperature`, `arc_fault`) — no timestamps, no rooms, no
  serial into any repository.
- **Pass:** every cause the attribute ever names has an entity, and a block with
  no `availableAlarms` detail names no cause at all → the static creation rule
  stands as built.
- **Fail:** a cause appears in the attribute with no entity (or such a block
  really exists) → the spec (`binary_sensor.md` §3) decides first whether the
  cause set is created from the union of detail and first live mask, which would
  make the entity set grow on the first push — a registry-visible change, so it
  goes through the takeover rules, not through this file.
- **Why it matters:** "what set it off" is the whole reason the cause entities
  exist. A cause that can only be read out of an attribute after the fact is a
  silent hole in the feature, and inventing all four entities on every block to
  close it would put four diagnostic cards on every detector in every house.
- **Result:** open.

### LC-B.13-2. binary_sensor: does a window monitor re-report its lock bits on connect?

- **Blocking:** no. Owned by: WP-B.13.
- **Settles:** whether a contact's `lock` sensor is present after every restart.
  The sensor appears on the first `windowStates` value whose field for that
  contact carries bit 8 or bit 16 (`binary_sensor.md` §4), because a contact with
  no lock information has nothing to show; an id the entity registry already
  holds (a takeover) is rebuilt up front so a taken-over house never loses it.
- **The doubt:** whether the Miniserver pushes the current `windowStates` value
  to a freshly connected client, or only the next change. [D] documents the state
  and the bit table, not the push-on-connect behaviour per state; the session's
  connect snapshot (aioloxone `session.snapshot()`: the structure plus the states
  confirmed since the first `CONNECTED`) is what makes a push on connect likely,
  and it is not evidence about any one state.
- **Observe first (read-only):** on an install with a lockable window contact,
  restart Home Assistant (or reload the entry) while nothing in the house moves,
  and note whether the contact's lock sensor exists a minute later and what its
  state is. Then open and close that window once and note the same. No captures
  of the structure file, no values beyond "present, on/off, unknown".
- **Pass:** the lock sensor is there after a quiet restart → the first push
  carries the bits, the rule is complete as built.
- **Fail:** the sensor is missing until the window is actually touched → the
  entity is built from the contact's *device* instead (a lockable contact is
  known from `details.windows`, so a device-level hint exists), which changes
  when entities appear and is a takeover-visible decision; until then the id is
  at least never lost, because the registry fallback keeps a taken-over sensor.
- **Why it matters:** an entity that exists only after the hardware happens to
  move is an automation that silently stops firing after a restart — the exact
  class of defect this rewrite exists to remove.
- **Result:** open.

### LC-B.13-3. binary_sensor: is the cause attribute better as one translated value?

- **Blocking:** no. Owned by: WP-B.13.
- **Settles:** the shape of the `alarm_cause` attribute, and with it whether
  `binary_sensor.md` §3 can call it *translated*. As built it is a **list** of the
  library's cause names (`smoke`, `water`, `temperature`, `arc_fault`). Home
  Assistant translates the value of one attribute — the lookup is
  `component.<platform>.entity.binary_sensor.<translation_key>.state_attributes.<attribute>.state.<value>`,
  and a value that is neither a string nor an Enum is handed back unchanged
  (`homeassistant/helpers/template/states.py`) — so a list shows the same words in
  every language, and this integration ships no per-value translations for it.
- **The doubt:** whether a real detector ever reports more than one cause at once.
  If it does, one value cannot carry the fact and the untranslated list is the
  honest shape. If it never does, one value with translated `state` entries serves
  the owner better and §3's wording becomes true rather than aspirational.
  `LC-I.F9-4` already asks whether several bits arrive together; this entry asks
  what to publish if they never do.
- **Observe first (read-only):** on an install with a smoke detector, enable the
  cause entities and read the main sensor's `alarm_cause` attribute over one week
  of normal life plus one drilled alarm, noting only **how many names it ever holds
  at once** and which names. No timestamps, rooms, serials or structure file into
  any repository.
- **Pass:** every reading holds at most one name → take the shape change to
  `binary_sensor.md` §3 first (one value, translated `state` entries, cause sensors
  unchanged), then ship it as its own change with its own snapshot review.
- **Fail:** two or more names appear together → the list stands as built, the
  library's spellings stay as written, and the word *translated* in §3 is what
  should be corrected instead.
- **Why it matters:** shipping a `state` translation table for a list would read as
  a translated attribute to the next reviewer and do nothing at all for the owner —
  the same class of claim this package was reviewed for elsewhere.
- **Result:** open.

## WP-B.15 — button

### LC-B.15-1. button: smoke detector mute and confirm — is `availableAlarms` the right gate?

- **Blocking:** no. Owned by: WP-B.15.
- **Settles:** whether the *Mute siren* and *Confirm alarm* buttons
  (`<uuidAction>/mute`, `<uuidAction>/confirm`, new ids) are created for exactly
  the detectors they work on. As built both exist only when the static
  `details.availableAlarms` bitmask decodes to at least one cause — the same
  library decode (`smoke_causes`) that builds `F#16`'s cause sensors in WP-B.13 —
  and a detector listing no causes gets neither button.
- **The doubt:** [D] documents the bit table (v17 p. 120-121) but never says what
  an *empty or absent* mask means: a detector with nothing to report, or a firmware
  that does not publish capabilities at all. [I] The alternative gate
  `hasAcousticAlarm` (the bit WP-B.13 reads for the acoustic-alarm binary sensor)
  was considered for the mute button and rejected: a detector that lists causes
  but no acoustic alarm would still get a mute button that does nothing, and the
  library has no per-command capability decode to check `mute` and `confirm`
  individually.
- **Observe first (read-only):** for every smoke detector in a real structure
  file, record only whether `availableAlarms` is present and how many of the four
  cause names it decodes to (`smoke`, `water`, `temperature`, `arc_fault`) — no
  serial, rooms or timestamps into any repository. If a block lacks the key, note
  its firmware generation.
- **Test (owner runs it):** on a detector that has the buttons, during a drilled
  alarm, press *Mute siren* — the siren falls silent — and press *Confirm alarm* —
  the alarm is confirmed. On a detector without the buttons, check from Loxone
  Config that the block really has no reportable cause.
- **Pass:** every button that exists works, and every detector without them has
  nothing to mute or confirm → the predicate stands as built.
- **Fail:** an old detector without `availableAlarms` does have a working siren →
  absent must mean *unknown*, not *none*: the buttons are then built whenever the
  key is missing (gate moves to `hasAcousticAlarm` or to default-allow). That is
  an entity-set change; the ids are new (no takeover contract yet), but
  `button.md` §2 decides the rule, not this file.
- **Why it matters:** a smoke alarm the owner cannot mute from Home Assistant for
  want of one capability bit nobody confirmed is the worst possible direction for
  this feature to fail; the reverse error is one dead button.
- **Result:** open.

## WP-B.16 — event

### LC-B.16-1. event: alarm level — does the `level` stream exist, and what values does it take?

- **Blocking:** no (nothing else carries the alarm's numeric signal today: B.15 ships
  only the *Acknowledge* button on an `Alarm` and arming itself is B.20; this entity
  adds the level events). Owned by: WP-B.16.
- **Settles:** whether the `<uuidAction>/level` event entity (new id) sees a real
  stream on the owner's firmware, and which numeric levels a real `Alarm` reports —
  `docs/spec/entities/event.md` §1 and §6.
- **The doubt:** [I] the library's typed `Alarm` control exposes no typed level
  property, so the entity reads the raw state *name* `level` behind the named
  `alarm_level` decode helper (numbers pass, anything else is no information). The
  event table fires `alarm` with the level as event attribute on `0 → n` and
  `cleared` on `n → 0`. Nothing observed proves a real firmware streams a state
  called `level` on an `Alarm`, nor which values it takes: `event.md` §2 lists the
  six documented level ids — "1 silent, 2 acoustic, 3 optical, 4 internal, 5
  external, 6 remote [D] p. 28" — with `0` the resting value that a rise from is
  the `alarm` edge (§2), and the library's table reads the same: "`level` /
  `nextLevel` — 1 Silent, 2 Acoustic, 3 Optical, 4 Internal, 5 External, 6 Remote"
  ([D §Alarm 1055-1062, 1078-1085], `docs/spec/controls/access-security.md`); if
  the state is absent the entity simply stays
  unknown and fires nothing — safe, but the events then do not exist.
- **Observe first (read-only):** on an `Alarm` block in the debug log, list the state
  names it actually pushes on arm and alarm transitions; compare with `level`.
- **Test (owner runs it):** enable the entity, arm the alarm to one level and
  trigger it: exactly one `alarm` event with that numeric level in its data, and one
  `cleared` when it is unarmed again — no events while nothing changes and none after
  a restart or reconnect.
- **Pass:** one `alarm` per arm/alarm transition with the level the app shows, and
  one `cleared` on unarmed → the raw-name read stands and the value table in the
  spec is confirmed.
- **Fail:** no `level` stream at all (entity forever unknown) → find the real state
  name or the status-word bit in the library's typed `Alarm` control and read the
  level through that typed property; another value range → fix the spec table, the
  entity only forwards numbers.
- **Why it matters:** level-based automations (only react above level 2) are the
  documented use; an entity that never fires is worse than none only if the owner
  trusts it to exist.
- **Result:** open.

### LC-B.16-2. event: pushbutton — is there ever a real `release`, and does a held press repeat?

- **Blocking:** no (a missing `release` is a missing nicety, never a wrong state).
  Owned by: WP-B.16.
- **Settles:** whether the `<uuidAction>/press` event entity (new id, disabled by
  default) should ever grow a `release` event type — `docs/spec/entities/event.md`
  §1 and §2.
- **The doubt:** [I] the entity fires `press` on the `active` `0 → 1` edge only. The
  spec leaves a `release` type (`1 → 0`) open; without hardware proof a `release`
  would fire for controls that never end their press visibly (self-reverting inputs),
  and a *held* pushbutton — one long `1` — must be one event, not a repeat. Related:
  whether a held or twice-pressed intercom bell re-triggers is `LC-R.5a-1` (still
  open), and a plain `Pushbutton` behaves the same way for all its consumers.
- **Observe first (read-only):** with the entity enabled, watch the debug stream of a
  wired pushbutton input while pressing briefly, holding for ~10 s, and pressing
  twice quickly.
- **Test (owner runs it):** count the `press` events in the entity's event history
  for those three actions.
- **Pass:** exactly one `press` for the short press, one for the hold, two for the
  double press → the edge rule stands as built and `release` stays out.
- **Fail:** a hold repeats events (firmware re-pushes with a changing value) → dedup
  the level in the edge helper; a hold that should be two actions gives one → the
  input hardware, not this entity, decides, and the automation must use
  `binary_sensor` state instead; owners wanting press-and-hold semantics ask for a
  `release` type here first.
- **Why it matters:** press events feed gesture automations; a phantom `release` or a
  firehose on a held input turns the chatty-entity-by-default guard off again.
- **Result:** open.


## WP-B.18 — number

### LC-B.18-1. number: an out-of-range `{value}` — error reply, silent clamp, or accepted?

- **Blocking:** no (Home Assistant refuses an out-of-range write before anything leaves
  the house, so the ordinary path never reaches the wire). Owned by: WP-B.18.
- **Settles:** what a `Slider`, `ValueSelector` or `UpDownAnalog` does with a bare
  `{value}` command that sits outside its own limits — `docs/spec/entities/number.md`
  §3 and §5.
- **Naming note:** `number.md` §5 cites `LC-R.5a-10` and `LC-R.5a-11` for the number's two
  open questions; both ids already belong to other entries here (`LC-R.5a-10` is the
  sensor/binary-sensor classification check, `LC-R.5a-11` the naming and model-label
  bundle). The number's live question is therefore filed as this entry, and the spec's
  citation is the only place that still points at the taken ids. The other §5 question —
  whether a `ValueSelector`'s `min`/`max`/`step` states can arrive *after* its value —
  needs no hardware at all: the entity is built for both orders and both are tested
  (`tests/platforms/test_number.py`: limits first, and value first).
- **The doubt:** [I] the range Home Assistant validates against is only as fresh as the
  last report. A `ValueSelector` whose limit states have not arrived carries the 0–100
  placeholder from its first reported value, and limits changed in Loxone Config reach the
  entity only when the state is pushed. A number written in that window can be outside the
  block's real limits. Whether the Miniserver then answers with an error code, clamps
  silently, or stores the value as given decides what this integration may claim when it
  says a rejected write "sends nothing".
- **Observe first (read-only):** with `aioloxone raw --uuid <control>` running, note the
  block's `min`/`max` (details for a slider, states for a selector) and its current
  `value`, and watch which states change for each step below.
- **Test (owner runs it):** on a volunteer's project with such a block (the owner's house
  has none), from a token-authenticated client of the owner's own choosing —
  the library's client, e.g. `Miniserver.command(Command(uuid=<slider uuid>, action="41"))`
  for a slider whose maximum is 40, never the Home Assistant card, which refuses first —
  send one value just above the maximum and one far above it, and read the reply code and
  then the block's reported `value` after each. The same on a `ValueSelector`, whose limits
  are states: send above the limit its `max` state shows while Home Assistant still carries
  the 0–100 placeholder, and on an `UpDownAnalog`, whose limits are details like the slider's.
- **Pass:** the Miniserver answers with a code `aioloxone` reports as a failed command, so
  the caller sees an error; or it answers `OK` and then reports the clamped limit as the
  value. Either way nothing outside the limits is ever reported as the block's value.
- **Fail:** the block reports a value outside its own limits with an `OK` reply, or it sets
  its `error` state on such a write → record which, and the number's documentation must stop
  implying an out-of-range write cannot happen: it cannot happen *through this integration*,
  which is a narrower claim.
- **Why it matters:** a silent clamp is a command that becomes a different command, the one
  thing `number.md` §3 forbids. If Loxone itself clamps, the integration has to say that
  plainly instead of only guarding its own user interface.
- **Result:** open. The owner's house has none of these blocks: needs a volunteer project
  with a `Slider`, `ValueSelector` or `UpDownAnalog`; an `UpDownAnalog` block also answers
  the analog-rocker type string of `LC-R.5a-9`.

### LC-B.19-1. text: which length detail real `TextInput` blocks carry — volunteer wanted

- **Helper:** `text.max_length_detail`, which reads the block's details under
  `max_length` first and `maxLength` second, and accepts only a positive whole
  number (`custom_components/loxone_miniserver/text.py`).
- **The doubt:** [O] the length detail is not listed in the v17 section; it is
  seen on real blocks and is the library's field (`aioloxone`
  `controls/inputs.md` §TextInput), but which of the two spellings real
  structure files carry, and whether the file writes it as a whole number
  (`20`) or a float (`20.0`), has never been swept. `text.md` §5 cites
  `LC-R.5a-11` for this sweep; that id in this repository is *"naming, model
  labels and enabled-by-default: the bundle"*, which does not carry it — the
  sweep had no row of its own until this one.
- **Observe first (read-only):** on a project with text inputs, list each
  `TextInput` block's details with only the length detail's name and value
  (everything else is user data — redact): the spelling, integer or float, and
  the limit the Loxone Config dialog shows for that block.
- **Test:** no command needed; the read-only sweep answers this row. The limits
  this integration's tests use (20, 30) are synthetic.
- **Pass:** a block spells the detail `max_length` or `maxLength` with a
  positive whole or integral-float number, and the number equals the limit
  Config shows → `text.max_length_detail` keeps the reading as it is.
- **Fail:** another spelling, a string, or a limit that does not match Config →
  fix the spelling tuple `text._LENGTH_DETAILS` or the helper `text._positive_whole_number`;
  no entity code moves.
- **Why it matters:** the limit is what Home Assistant validates a write
  against; a misread detail means the entity accepts longer text than the
  installer configured, or cuts text that should fit.
- **Result:** open. The owner's house has no `TextInput`: needs a volunteer.

## WP-B.20 — alarm_control_panel

### LC-B.20-1. alarm: does a real alarm drive the panel to `triggered`, and what do the level attributes show?

- **Helper:** `alarm_control_panel.alarm_panel_state` (level ≥ 1 outranks the
  armed flag and decides `triggered`) and `alarm_control_panel.alarm_attributes`
  (`level`, `next_level`, `armed_at`, `next_level_at`, `armed_delay`),
  `custom_components/loxone_miniserver/alarm_control_panel.py`.
- **The doubt:** the level ids (Structure File v17 p. 28 lists 1 Silent … 6
  Remote and the `nextLevel`/`nextLevelAt` schedule) are [D]; but "**`0` = no
  active alarm, and any level ≥ 1 is the alarm going off whatever the armed
  flag says**" is [I] over that enumeration — the file never defines `0` for
  this block, and whether real firmware streams `level` at all is still the
  open half of `LC-B.16-1`. And it has never been read back **through this
  panel on a real alarm going off**: the panel has only ever been exercised on
  a synthetic fake. The exit-delay reading behind `arming` is separately [I]
  and stays `LC-R.5a-12`'s; this row answers the level half, and its step 1
  records the `armedAt` observation `LC-R.5a-12` also asks for. (The card
  for this package
  spelled the id `LC-I.B20-1`; the README scheme is `LC-<WP>-<n>`, so it is
  filed here as `LC-B.20-1`.)
- **Where and by whom:** the owner's house alarm, **in person, owner present**
  — this run makes the siren go off. **Abort at any point: Disarm from the
  panel or the Loxone app.**
  **Before step 1:** have the Loxone app open and logged in on a phone in
  hand, plus any keypad or NFC reader the house has — that is the abort path
  at every step, prepared *before* anything is armed. Tell everyone in the
  house (and the neighbours) before starting.
  **Pre-flight before anything else:**
  confirm the block is actually wired in this house — at least one sensor on
  one of its alarm inputs, and an audible output. In Loxone Config, open this
  `Alarm` block and choose one door or window contact wired to one of its alarm
  inputs that is **not** the movement input: that is the step-2 contact. Arm
  home ignores the movement input, so if there is no such contact, end the run
  here (volunteer). Nothing in this repository shows which inputs Arm home
  leaves armed beyond "movement off" (`disabledMove` = 1, `F#1`), so this
  choice is the owner's, from the block's own wiring; an unwired demo block cannot
  answer this row, and the run then belongs to a volunteer with a real
  installation instead. Expect that outcome: `F#1`, the live arm-direction read
  this panel is built on, was itself taken on "a real, unwired `Alarm` block
  (unsecured)", so this very block is likely the demo one and the pre-flight
  may well end the run here — that is a clean end, not a fail. And if the
  installation dials an alarm-receiving
  centre or drives external sirens (levels 5–6 are documented to escalate to
  both), pre-notify or disconnect them first — nothing in this house stops a
  dial-out. The house alarm is **unsecured**: no code
  prompt appears at any step, and the secured path is *not* exercised here —
  it stays a volunteer check (`F#33`, open).
- **Observe first (read-only, no command):** note the panel entity in
  Developer Tools → States. If Home Assistant was just restarted or
  reconnected, note how long the state stays `unknown` before the block's
  first report arrives — that timing is `LC-R.5a-12`'s first question, record
  it here too.
- **Test (in this exact order):**
  1. Arm from the panel with **Arm home** (the block is unsecured; no code is
     asked). Arm home suppresses interior movement, so the owner stays inside
     and can move freely for the whole run. **Never use Arm away for this run:
     away leaves interior motion armed, and the owner's own movement would set
     the alarm off at an uncontrolled moment, before step 2.** Watch and
     record: does the state show `arming` during the configured exit delay,
     and does the `armed_at` attribute show a moment in the future? Then wait
     for `armed_home`. (Skip ahead and record "arming
     never shown" if it jumps straight to armed.) The `armed_at` observation
     is the step `LC-R.5a-12` was missing — record the same answer there.
     To abort during the exit delay: press **Disarm** on the panel (or disarm
     in the Loxone app) — and while you are there, record whether the panel
     leaves `arming` on its own after that disarm or waits for a push:
     `LC-R.5a-12` asks for that observation too. If you disarmed here, either
     stop, or **Arm home** again and wait for `armed_home` before step 2.
  2. After the exit delay has expired, set the alarm off the way the house is
     really set off: open **the contact chosen in the pre-flight**, once, on
     purpose, while the owner stands by. (Arm home ignores the block's movement
     input. If no door or window contact of this block sits on an input other
     than the movement one, stop here and record "no contact armed under Arm
     home": the row then goes to a volunteer. **Never arm away for this run.**)
  3. Do not try to read numbers off the screen while the siren runs: note
     the panel state and the `level`, `next_level`, `next_level_at` and
     `armed_delay` attributes in Developer Tools → States as soon as you
     safely can, then read the full sequence — whether `level` climbed
     through several values, and with what delays — afterwards from the
     entity's state history log. If the installation has no escalation
     configured (all escalation delays zero in the Loxone config), the
     `next_level` half of this row is **no answer**, not a fail.
  4. Stop the alarm with the alarm device's **Acknowledge** button (the
     `WP-B.15` button, not a panel action). If that does not clear it,
     disarm from the Loxone app instead and record that it did — firmware
     acceptance of `quit` is not confirmed on every generation; the command
     itself is documented (Structure File v17 `Alarm` p. 27-29, `button.md`
     §2) and no live-check row owns the acceptance question yet — report it
     as an owner item. Record the
     state and the `level` attribute immediately after: does `level` drop
     below 1, and what state does the panel end in (still armed, or
     disarmed)?
  5. Final step, before leaving the panel alone: **Disarm** from the panel.
     Confirm the state reads `disarmed` and the `level` attribute is 0, or
     absent if it never appeared (record which). If it
     does not, disarm from the Loxone app and record that it did. Never end
     the run with the block still armed while the owner is moving inside the
     house.
- **Pass:** at the moment the alarm is going off, the panel shows `triggered`
  while `level` ≥ 1 — whatever the armed flag says — and `next_level` /
  `next_level_at` / `armed_delay` show the scheduled escalation while it is
  scheduled. After Acknowledge, `level` returns below 1 and the panel leaves
  `triggered`. After the final Disarm the panel reads `disarmed` with `level`
  0, or no `level` attribute if it never appeared. A `level` attribute that never appears at all is not a wrong
  value but `LC-B.16-1`'s answer — real firmware sends no level stream —
  record it there too.
- **Fail:** the siren is off the hook while the panel shows anything but
  `triggered` with `level` ≥ 1 → the level reading in
  `alarm_panel_state` is wrong for the values real firmware pushes; record the
  raw `level` attribute values during the event, and the event platform's
  `LC-B.16-1` row gets the same values. `arming` never shown with
  `armed_at` never in the future → the exit-delay row of `alarm_panel_state`
  is the [I] it is tagged as: drop it per `LC-R.5a-12`'s answer.
- **Why it matters:** the panel state is what the owner and every automation
  act on during a real intrusion; showing "armed, quiet" while the siren
  screams is the one answer that must never be wrong.
- **Result:** open. Owner, after this branch is merged, at the house.

---

## WP-B.21 — media_player

The owner's house has **no Audioserver**, so none of these rows can be run
there: each is written for Dave's installation (`HW-Dave`) or a volunteer who
has an Audioserver and one configured Music Server zone. Before any row: in
Home Assistant, Developer Tools → States, find the zone's entity
`media_player.<room>_<zone>` and confirm it is not `unavailable`; keep that
tab open for every read-back, and save it (with the history graph) after the
run. Turn on debug logging for `aioloxone` once at the start (Settings →
System → Logs, or `logger:` in `configuration.yaml`) — but know what that log
holds: it records **outgoing commands only**, one `sent <command> (<form>)`
line per command (the library's `transport/session.py`); it logs no replies
and no pushed values, and the integration logs pushed values neither. The log
therefore proves what was **sent**, never what the zone did, and no step below
waits for a reply or a pushed value to appear in it. Everything else is read
back from what really exists: the entity's state and attributes in Developer
Tools → States and its history graph, the zone's two diagnostic sensors
(`sensor.<room>_<zone>_server_state` / `_client_state`, readable while the
player is grey), what the zone audibly does, and what the Loxone app shows.
Where a row needs a raw number the entity does not expose (the numeric
`playState`, a raw `volume`), the source is the Loxone Config live view of the
block's states [I: not yet confirmed to show these AudioZoneV2 states], or the
reading is explicitly left open. This integration has
no diagnostics download — no step here asks for a dump.

### LC-B.21-1. media: do the shipped commands do what their words say, and what does `playState` stream for each?

- **Helper:** the entity methods in `custom_components/loxone_miniserver/media_player.py`
  (`async_media_play`, `async_media_pause`, `async_media_stop`,
  `async_media_next_track`, `async_media_previous_track`, `async_set_volume_level`,
  `async_volume_up`/`async_volume_down`), all through the library's builders, and
  the state reading `media_player.audio_zone_state` (2 playing / 1 paused /
  0 idle / anything else unknown).
- **The doubt:** the command words (`play`, `pause`, `next`, `prev`,
  `volume/{v}`, `volUp`, `volDown`) and the `playState` table are [D] (Structure
  File v17 `Music Server Zone Gen. 2` p. 39-41 — the same section `F#5`, `F#6`
  and `F#7` had to read), but the **integration** has never put one of them on a
  real wire: whether `playState` really streams `2` while playing, `1` after a
  pause and `0` after the streamer stops, and whether `pause` is all "stop" ever
  gets (`F#14`, open), is measured nowhere yet. The `tts` half is the
  firmware-acceptance half of library `LC-A.12-4` and the "wanted at all" half
  of `LC-R.5a-4` (title: "media_player: audio zone — power stream, the `-1`
  sentinels, external volume, `tts`"): the library percent-encodes the text once
  (a space becomes `%20`, a `/` becomes `%2F`) and nobody has heard whether that
  survives the firmware. (The card for this package spelled the id
  `LC-I.B21-1`; the README scheme is `LC-<WP>-<n>`, so it is filed here as
  `LC-B.21-1`.)
- **Where and by whom:** Dave's installation or a volunteer — one Music Server
  zone with something playable loaded (a radio stream is enough; no tracks or
  favourites needed for this row).
- **Observe first (read-only, no commands):** with playback running, then
  paused **from the Loxone app**, then stopped in the app, record after each
  app action the entity's `state` in Developer Tools → States and what the
  app's own icon shows — the app is the reference, not the entity. The
  entity's reading *is* the raw value's translation: `playing` is `playState`
  2, `paused` is 1, `idle` is 0, and *unknown* is the documented `-1` or
  anything else — `idle` versus *unknown* is exactly the 0 versus `-1`
  distinction. If the volunteer has Loxone Config open anyway, note the
  live-view `playState` number at each step too; without that live view the
  raw numbers are **not** settled by this row and stay open.
- **Test (Dave or the volunteer runs it):** on the zone's entity, one service
  call at a time, reading Developer Tools → States after **each** call before
  the next:
  1. `media_player.media_play` — does playback start and does the state become
     `playing` within a few seconds (the state only follows the zone's push, so
     a state that stays `unknown` here means nothing streamed, not a hang)?
  2. `media_player.media_pause` — does playback pause and does the state become
     `paused`?
  3. `media_player.media_pause` again — does it stay paused (the player does
     not toggle)?
  4. `media_player.media_next_track` (and previous after that) — does the
     streamer change track, if the loaded stream has tracks at all? If the
     stream has no track list this step is **no answer**, not a fail.
  5. `media_player.volume_set` to `0.45` — does the zone's volume in the app
     become about 45 %, and does the entity's `volume_level` become `0.45`
     **only after** the zone pushes its volume back (it may lag a second; an
     echo of exactly 45 confirms the pushed value shares the command's 0-100
     scale, which is also `LC-I.F9-1`'s question — record it there)?
  6. `media_player.volume_up` three times — does the app's volume climb in
     steps, and does `volume_level` follow each step? Note the step size and
     the zone's `volume_step` attribute — if the step attribute is missing,
     say so.
  7. `media_player.media_stop` — what does the zone actually do (pause? stop?),
     and what does the entity show afterwards? The entity must show exactly
     what the zone pushed (`paused` if the zone only paused). Record whether a
     *distinct* stopped behaviour exists in the app at all — that answer
     belongs to `F#14` (title: "media_player: stop uses `pause`"), which this
     step feeds but does not close.
  8. TTS (after WP-B.28 ships the speak action; otherwise skip and note it):
     speak the exact text `Dinner: 50% / 60%`. Pass = the zone announces it
     with the percent sign and the slash intact. `%20` or `%2F` read out loud,
     or no announcement at all, is the encoding half of library `LC-A.12-4`
     failing — the `sent …` line is the record of what went out, copy it.
  9. Speak the same text **with a volume** (this step waits with step 8):
     set the zone to about 30 % in the app and note how loud that is, then
     speak at volume `0.3`. The speak seam takes Home Assistant's 0-1 scale
     and maps 0.3 to the wire's 30 through the same rule as `volume_set`;
     that the `tts/{text}/{volume}` argument shares that 0-100 scale is [I],
     unverified anywhere. Pass = the announcement is heard at about the
     loudness the zone just showed at 30 %; clearly louder or quieter is the
     `tts` volume-scale question failing — record the `sent …` line and what
     was heard, and file the answer beside `LC-I.F9-1`.
- **Pass:** every command moves the zone the way its word says (heard at the
  zone, confirmed in the app), each command's `sent …` line is findable in the
  debug log, and the entity only ever shows the pushed `playState`/`volume`
  reading — never a guess. Where the Config live view was read, its numbers
  match 2/1/0 at the steps above; without it the HA states settle which table
  row each step hit and the raw numbers stay open.
- **Fail:** any command the zone does not move although its `sent …` line is
  in the log (the log proves only that it went out — every command is
  answered, and the answer proves nothing), or an entity state contradicting
  what the zone audibly does and the app shows, or a `volume_level` that lands
  somewhere other than what was set → record the `sent …` line and the
  readings taken; a wrong word or table row goes in `aioloxone`, not a
  workaround here.
- **Why it matters:** this is the whole media player — if the words or the
  words' meanings are wrong, every card button and automation is theatre.
- **Result:** open. Dave or a volunteer, once an Audioserver zone is wired into
  Home Assistant.

### LC-B.21-2. media: does an external-pulse volume zone really refuse an absolute `volume/{v}`?

- **Helper:** the feature gate in `media_player.py` —
  `accepts_absolute_volume(self.control.volume_modes)` decides whether
  `VOLUME_SET` is advertised and whether `async_set_volume_level` sends at all;
  the zone then only gets `volume_up`/`volume_down` (`volUp`/`volDown`).
- **The doubt:** the document is normative that for the *External up/down
  pulses* mode "volup/voldown commands are to be sent instead of absolute values
  or volume step changes" [D p. 38], but the bitmask → mode mapping (bit 0
  Audioserver, bit 1 external absolute, bit 2 pulses) is the library's [I]
  reading (`LC-A.12-4`), and nobody has watched a pulse-wired zone *refuse* (or
  accept) `volume/{v}` on a real wire. The integration currently trusts the
  document enough to hide absolute volume on such a zone — hiding it from a zone
  that would have accepted it is a lost feature, offering it to one that silently
  ignores it is the exact defect the document's sentence warns about. Also open:
  a mask that mixes bits, or `volumeModes` 0 (no bit seen), which the library
  treats as "absolute allowed". (Card spelling `LC-I.B21-2`; README scheme.)
- **Where and by whom:** a volunteer whose zone is wired to an external amp via
  pulse up/down (volume mode shows "External up/down pulses" in Loxone Config),
  ideally plus a second zone configured for a different volume mode for
  contrast.
- **Observe first (read-only):** in Loxone Config open the zone, read its
  volume-mode setting, and read the raw `details.volumeModes` number from the
  Miniserver's structure file `/data/LoxAPP3.json` of *that* installation
  (find the zone by its uuid; the saved Config project does not carry this key,
  this integration has no diagnostics download, and never read it from a log
  with credentials). Write both down: this row is also the concrete
  instance library `LC-A.12-4`'s bit reading needs. In HA the pulse zone must
  show `supported_features` **without** the 4 bit (`volume_set`) while a
  normal zone shows it; Developer Tools → States settles this in ten seconds.
- **Test (the volunteer runs it):** on the pulse zone's entity:
  1. `media_player.volume_up` and `media_player.volume_down` — does the amp's
     volume audibly move, and does `volume_level` follow the pushes? Note how
     much one step moves.
  2. From the Loxone app, set the zone's volume to a specific value — does the
     `volume_level` attribute land near the same number (this is the
     pushed-scale question, shared with `LC-I.F9-1`)?
  3. Only if the zone's feature list *does* include volume_set (a mixed mask):
     set `volume_level` 0.45 via `media_player.volume_set` and watch the amp —
     absolute accepted or ignored?
- **Pass:** the pulse zone steps but never moves to an absolute value, the
  normal zone does both, and the recorded `volumeModes` numbers line up with
  the bit reading above.
- **Fail:** a pulse-zone `volumeModes` whose bits map differently → record the
  number and the Config setting — `accepts_absolute_volume`'s bit table is a
  library fix (`LC-A.12-4`), not a workaround here; a pulse zone that *does*
  obey `volume/{v}` → the document's rule is too strict, advertise `volume_set`
  there too and say so here.
- **Why it matters:** it decides whether HA shows a volume slider or two step
  buttons — and a silent absolute command on a pulse amp is a dead control that
  always "succeeds".
- **Result:** open. Volunteer with a pulse-wired Audioserver zone.

### LC-B.21-3. media: what favourite ids does a real project actually carry?

- **Helper:** `LoxoneAudioZone.async_play_media` in `media_player.py` — it
  accepts content type `favorite` with a plain numeric id only and sends the
  library's `playZoneFav/{id}`; everything else is refused with the translated
  `favorite_unknown`.
- **The doubt:** `playZoneFav/{id}` is [D] (p. 39, the page
  `media_player.md` §3 cites), but the id space is not: the
  structure file documents no favourite list state and no `details` list (that
  absence is `F#7`'s finding, title: "media_player: audio zone source selection
  and stream shapes"), so the integration bets that automations address
  favourites by **number** (the favourite id the zone uses, 0 included); how those
  ids line up with the favourites row the Loxone app shows is what this row measures. Whether ids are 0-based or 1-based, how many
  exist per zone, and whether a name ever works where a number is expected, is
  measured nowhere. (Card spelling `LC-I.B21-3`; README scheme.)
- **Where and by whom:** Dave or a volunteer — an Audioserver with at least a
  few favourites configured for one zone (that is the whole hardware ask).
- **Observe first (read-only):** in the Loxone app, open the zone and count its
  favourites; note their order and any numbers the app itself shows. That order
  is what step 1 walks.
- **Test (Dave or the volunteer runs it):** with the zone reachable:
  1. `media_player.play_media` with `media_content_type: favorite`, trying
     `media_content_id` `"0"`, then `"1"`, then each following number up to the
     count from the observation. After each call, check the entity's state
     reaches `playing` and — the real read-back — that what starts playing is
     the favourite at that position in the app's list. Write down the mapping
     (id → title).
  2. With a favourite playing, `media_player.media_stop` (pause) then replay
     the same id — does replay resume or restart? Record which.
  3. One refusal check: call `play_media` with `media_content_id` set to the
     favourite's **name** — the call must be refused before anything is sent
     (no `playZoneFav` `sent …` line appears in the debug log) and the shown
     error must name passing the number. Record what the call does.
- **Pass:** numeric ids play the expected favourites, id 0 is valid or
  demonstrably absent (record which), names are refused before the wire.
- **Fail:** the numbering is 1-based (or names work, or a zone has an id
  namespace of its own) → the helper's contract is right but the docs and
  `docs/integration.md` must say which base, and an id that maps to nothing
  needs the refusal message to say so; record the exact id → title mapping here.
- **Why it matters:** `play_media` is the only way into playback from
  automation; an off-by-one favourite list silently plays the wrong radio
  station in the morning.
- **Result:** open. Dave or a volunteer with favourites configured.

## WP-B.22 — camera and image

The owner's house has no intercom: all three entries below are for a volunteer
with a Miniserver and an intercom (v1 `Intercom`, v2 `IntercomV2`, ideally both,
plus a doorbell push). The card for this package spells these `LC-I.B22-<n>`;
the README §4.5 rule (`LC-<WP>-<n>`) wins, so they are filed as `LC-B.22-<n>`.
`LC-R.5a-7` ("camera: intercom — the snapshot URL and the doorbell alert
image", this file) stays open and is answered jointly by `LC-B.22-1` and
`LC-B.22-3`.

### LC-B.22-1. camera: v1 intercom — the `securedDetails` stream, the pair's transport, and `alertImage` resolution

- Owned by: WP-B.22 (camera/image)
- **Spec:** `docs/spec/entities/camera.md` §1–§4 [D] p. 82, [I] where marked
- **The doubt:** four beliefs feed the v1 camera. (a) `streamUrl` from
  `videoInfo` — with its `cloudDNS`/`remoteConnect` placeholders substituted
  from the *resolved* dial — is fetchable with the `videoInfo.user`/`pass` pair
  sent as an outbound `Authorization: Basic` header; the alternative is that a
  real viewer wants them embedded in the URL or wants no auth at all. (b) The
  URL answers `GET` as a jpg right now: document p. 82 says only that the v1
  URL is "either a mjpg stream or jpg images" (quoted verbatim from
  `camera.md` §2) and names no per-device answer; this check records the
  content type the device actually reports. (c) `alertImage` is a path
  relative to the same host — a relative value is joined onto the resolved
  stream URL [I]. (d) **Which connection kind feeds which placeholder is
  [I]:** the integration fills `cloudDNS` only from a local plain-HTTP connection
  dialled by IP address (an HTTPS dial at an IP is rewritten by the library to
  the DynDNS host and resolves nothing) and `remoteConnect` only from a cloud connection whose pass
  adopted the DynDNS host; a hostname dial or a Remote Connect target without
  an adopted domain resolves nothing, and the camera stays unavailable with
  the placeholder URL. Whether that mapping matches what real devices put in
  these URLs is the assumption recorded here for the owner.
- **Observe first (read-only, one volunteer session):** in the Loxone config
  software, open the intercom's detail page and note the `streamUrl` and
  `alertImage` spellings (redact any public hostname when pasting here). Then
  on the LAN: `curl -s -o /dev/null -w "%{http_code} %{content_type}"
  "<resolved streamUrl>"` and again with `-u <videoInfo user:pass>`; and
  fetch the `alertImage` **the way the integration resolves it** — a
  relative `alertImage` is joined onto the *stream URL's* scheme, host and
  port (not the Miniserver's address):
  `curl -s -o /dev/null -w "%{http_code} %{content_type}"
  "<stream-url-scheme>://<stream-url-host>[:<stream-url-port>]<alertImage path as configured>"`.
- **Test (volunteer runs it):** after setup with a v1 `Intercom` present,
  open `camera.<intercom> camera` in a dashboard card (live view) and watch
  its still image refresh. Then read back what the integration resolved —
  the resolved URL itself is never logged (by design), but the camera writes
  an English info line naming its state (info lines need
  `logger:` → `logs:` → `custom_components.loxone_miniserver: info` in
  `configuration.yaml`; the newest such line for the camera counts): `the intercom video source
  is resolved` versus `the camera is unavailable: the video address carries a
  placeholder this connection cannot resolve` (Settings → System → Logs; aioloxone's own debug
  lines are no read-back for this row). Finally
  record **which connection kind Home Assistant used** — a LAN IP address, a
  hostname (mDNS or DNS), CloudDNS, or Remote Connect — and whether it is HTTP
  or HTTPS, as configured in the integration's settings, next to whether that info line said *resolved* or
  *placeholder*.
- **Pass:** live view shows moving video; the card's still refreshes; the
  `alertImage` fetch's content type is `image/*`; the header-auth variant is
  the one that returns 200; and the connection kind the volunteer recorded
  is one of the two kinds the integration resolves today (plain-HTTP LAN IP
  dial, or a cloud pass on the adopted DynDNS host) with the info line saying
  *resolved* — or the device's `streamUrl` carries no placeholder at all, in
  which case any connection kind must say *resolved*.
- **Fail:** URL-embedded credentials needed → build the URL with the pair
  instead of the header (and keep it out of state and logs anyway); no auth
  wanted → drop the header for v1 too (record whether a wrong pair 401s or is
  ignored); `alertImage` absolute or under a different path → fix the join in
  `camera.py` per the captured value and re-file this entry settled;
  connection kind is a hostname dial or Remote Connect and the info line says
  *placeholder* while a working stream URL exists on that device → the
  session-target → parts mapping is wrong for that kind, record the kind and
  the observed `streamUrl` spelling so the mapping (or a library-side parts
  builder) can be fixed.
- **Why it matters:** the whole v1 camera — availability, stills and live
  view — rides on these guesses; a wrong one makes every intercom camera
  an error card.
- **Result:** open. Volunteer needed (owner has no intercom).

### LC-B.22-2. camera: v2 intercom — is the address-derived stream readable unsigned?

- Owned by: WP-B.22 (camera/image)
- **Spec:** `docs/spec/entities/camera.md` §2 [D] p. 84 (only `IntercomV2`
  carries the `address` stream); the reading of the stream is [I]
- **The doubt:** for v2 the integration builds
  `http://<address>/mjpg/video.mjpg` from the pushed `address` state and fetches
  it *without* credentials (a v2 `securedDetails` carries no `videoInfo` pair).
  Whether the intercom serves that path anonymously (permission 0) or wants a
  short-lived JWT query parameter (as the visualisation camera paths do) is
  [I] — the same question `LC-R.5a-7` asks from the image side.
- **Observe first (read-only):** on the LAN, `curl -s -o /dev/null -w
  "%{http_code}" "http://<address-state-value>/mjpg/video.mjpg"` while the HA
  integration is not connected (disable the config entry first so nothing
  else holds the stream — a restart reconnects it — and re-enable it
  afterwards).
- **Test (volunteer runs it):** open the v2 intercom camera's live view in the
  dashboard.
- **Pass:** curl answers 200 with the MJPEG content type, and live view shows
  video.
- **Fail:** 401/403 → the stream needs the JWT: resolve the signed path through
  the library's JWT lane (aioloxone owns it), never by embedding credentials;
  record the exact reply. An empty or `0`-valued `address` state is already
  treated as "no source" by the integration — confirm the value a *working*
  intercom reports (host, or host:port, with or without a path prefix) and
  record the spelling.
- **Why it matters:** this decides whether every v2 intercom camera works on
  day one or every one of them 401s once the stream actually matters.
- **Result:** open. Volunteer needed.

### LC-B.22-3. image: doorbell alert image — deferred with the library gate, not testable yet

- Owned by: WP-B.22 (camera/image) — **blocked, do not run yet**
- **Spec:** `docs/spec/entities/image.md` §2 (the newest `lastBellEvents`
  stamp is the last visitor; its picture is the documented path
  `camimage/<uuidAction>/<timestamp>` [D] p. 82) and §3 (the bytes come from
  the library's capped file fetch, with the content type the server reports;
  a 404 silently keeps the previous image). There is no push-bytes fallback:
  `image.md` knows only the fetch by stamp.
- **The doubt:** two beliefs feed the image half. (a) The documented
  `camimage/…` route answers the authenticated fetch on real firmware in the
  form the library dials — that is exactly the library's own, still-open
  `LC-F.12-5` ("Do device file routes answer an authenticated HTTP GET with
  the token form?"). (b) A press whose intercom stores pictures
  (`lastBellEventImages` detail) really leaves a stored image at that stamp,
  and the stored picture shows the visitor: the entity's
  `image_last_updated` is when the integration *saw* the stamp
  (`image.md` §2), so only the picture content itself proves the press was
  captured. The library gate (CG-F12-3, carried as CG-G10-11, and
  `LC-F.12-5`) is open, so there is nothing on this side to check against
  hardware yet.
- **Observe first (read-only):** none until CG-F12-3 lands: a volunteer
  would be testing a URL the integration cannot yet request.
- **Test (volunteer runs it):** — after the library ships the fetch: press
  the doorbell, confirm the `image` entity's `image_last_updated` advances
  and the picture shows the press.
- **Pass:** the image entity shows the doorbell snapshot within one press,
  with the content type the server reports.
- **Fail:** the fetch 401s → the token form is not what this firmware
  expects; record the exact reply (this answers `LC-F.12-5`). A 404 where an
  image should be exists *and* the bell event carries its stamp → recording
  is off for that intercom or the path shape differs; a 404 with nothing
  stored is normal and not a failure (`image.md` §3: keep the previous image,
  say nothing). Record which.
- **Why it matters:** "who rang?" history is the whole point of the image
  half; it ships the moment its library gate opens.
- **Result:** open — blocked on CG-F12-3 and `LC-F.12-5`.

### LC-B.23-1. weather: what the owner's weather service really delivers — condition words, bearing, forecast cadence and epoch, read through the entity

- Owned by: WP-B.23 (weather) — owner, read-only, **after merge**
- **Spec:** `docs/spec/entities/weather.md` §2/§3. The integration-side view of
  `LC-R.5a-14` ("weather: condition mapping, wind direction and the forecast
  cadence"), whose condition-id wording question the library asks as
  `LC-A.12-8` ("Weather condition ids 4-7: device texts vs the knowledge
  base") and whose per-entry epoch it asks as `LC-A.12-5` ("Weather forecast
  entry epoch — consumer side of LC-A.3-3"). The owner's Miniserver carries a
  `weatherServer` section with 22 typed fields [O capture 2026-10-18], so the
  owner can answer these without any volunteer.
- **The doubt:** three [I] beliefs feed the entity. (a) Each numeric
  `weatherType` id means the condition `CONDITIONS` in `weather.py` picks —
  the ids are the library's wire fact, the Home Assistant word is ours.
  (b) `windDirection` arrives as whole compass degrees 0-359 — the binary
  table types the field as an int32 [D CW16 p. 23], so the open doubt is only
  whether the number is degrees and not a 0-15 / 0-7 sector index (a sector
  index would show as a bearing stuck in the far north). (c) The forecast entries
  are one hour apart across the documented 96 hours [D Structure File v17
  p. 13], which is what lets an l/m²·h intensity be read as millimetres per
  entry, and the library's 2009-epoch conversion of the entry stamps puts the
  rows at the right wall clock.
- **Observe first (read-only):** nothing to start — with the integration
  loaded and a weather service configured, the weather entity appears and
  updates on its own; there is no weather command to send and the entity
  polls nothing.
- **Test (owner runs it, after merge):**
  1. Home Assistant → Developer Tools → States → the weather entity of the
     Miniserver device: over a day, does each reported condition match the sky
     and the Loxone app's weather page, and does `weather_type` sit next to it
     so the id can be recorded; is `wind_bearing` a compass value the weather
     card's compass points the right way; do temperature, wind speed and
     pressure match the app's numbers and units?
  2. Developer Tools → Actions → `weather.get_forecasts` with `type: hourly`
     on that entity: are the rows hourly (compare consecutive `datetime`
     values), roughly 96 of them, and is the first row close to *now*? That
     is the epoch answer, and the wrong answers are **about 39 years off in
     either direction, never 2009 or 1970**: the library counts the entry
     stamps from 2009-01-01T00:00:00Z, so Unix wire seconds read on that base
     land the rows about 39 years late (the stamp 1795000000, *now* on the
     Unix family, decodes to 2065-11-18), while 2009-based stamps read as
     Unix land them about 39 years early (the same wall clock, 564232000
     since 2009, decodes to 1987-11-18). A first row close to *now* settles
     it in the library's favour; a first row showing 2009 or 1970 cannot come
     from these two mistakes and would be a different fault. And do the
     next hours' temperatures and `precipitation` amounts match the app's
     hourly list?
  3. Optional, with debug logging for `aioloxone` on: the log shows only the
      integration's own outgoing `sent …` commands — weather tables arrive
      pushed and their values are never logged — so it proves nothing polls
      the weather service, and nothing else.
  4. Weather-service field units (read-only, answered from the Loxone project
      — nothing in Home Assistant shows this): in the project's weather
      service configuration, record for each `weatherFieldTypes` entry its id,
      whether it carries a `unit` and what that unit text says; include
      whether the field behind solar radiation declares `W/m²` (`weather.md`
      §4 spells the attribute's unit "when the field says so"). `WP-B.23`
      report §5 files the owner question this answers: `weather.md` §3 says an
      explicit field `unit` outranks the format string, but no document maps a
      field id to a table column, so the code reads only format tokens.
      Record the list (id → unit text) in this entry's Result; no structure
      file or capture leaves the house.
- **Pass:** every id seen maps to a word the owner would have chosen, the
  bearing is degrees, the rows are hourly and land on the right clock.
- **Fail:** a wrong condition word → correct the one `CONDITIONS` table entry
  (record the id); a bearing that never appears or appears nonsensical → the
  firmware sends something other than degrees, convert it in the one mapping
  helper; rows at the wrong clock → flip the library's
  `weather_entry_time` base (library `LC-A.12-5`) and nothing else here;
  gaps in the cadence → keep the hourly forecast publishing the entries it
  got and revisit the per-entry millimetre reading.
- **Why it matters:** shading, ventilation and watering automations read this
  entity; a wrong condition word or a wrong clock is a wrong automation much
  later.
- **Result:** the owner has no weather subscription (owner, 2026-11-20); section present
  without one → no entity until a table arrives. That closes the "most likely …
  (unconfirmed)" note of the coordinator run: the structure does carry the
  `weatherServer` section, and no table ever arrives because there is nothing behind it.
  Shipped the same day: the weather entity is created by the first `actual` or `forecast`
  table for the entry and never by the section alone, and an entity a table once created is
  never removed by that rule. Steps 1-4 (condition words, bearing, cadence and epoch, field
  units) stay **open** — they need an install that really has a weather service — and
  `weather.md` §1's "section present = subscription" is filed as a spec-owner question.

---

## WP-B.27 — value links (HA → Loxone virtual inputs)

### LC-B.27-1. value link: what a real virtual input does with a number outside its own limits

- **Helper:** none of the link's own code decides this — the raw command path sends the
  number. Send it the way the integration's raw-command action will (`loxone_miniserver.send_command`,
  `services-and-events.md` §1 — registered by its own WP, not yet in this tree), which means
  today a plain `GET jdev/sps/io/<uuidAction>/<value>` against the volunteer's device (curl
  or browser, the same route shape this file uses elsewhere for raw texts, F#31). Read the
  block back with `aioloxone raw --uuid <value-state-uuid>` or the app's status page. The
  link and its transform (`value_links._transform_numeric`) enter only in step 3, to compare:
  the link rounds before sending and the library clamps inside `command_set_value`, so a
  value sent *through* the link can never show what the block itself does with a raw number.
- **The doubt:** [I] that rounding to `step` and clamping to `min`/`max` is what Loxone
  itself does with an out-of-range value is read off *Communicating with the Miniserver* v16
  and *Structure File* v17's description of the Slider block's `min`/`max`/`step` details and
  what the Loxone visualisation sends (research R4 §3.7) — it has never been observed on a
  Miniserver. Two other answers are possible: the block stores the value as given (then the
  link's rounding sends the program a number the owner never sees in Home Assistant), or it
  refuses the command (then rounding before sending is the only thing keeping a link from
  firing refused commands every interval). The owner's house has linkable `Switch` blocks,
  so the boolean half of this check can be run at home — but no `Slider`, `TextInput` or
  `UpDownAnalog` (WP-A.9 lists the types it found, no counts), so the numeric half needs a
  volunteer project.
- **Observe first (read-only):** in the volunteer's Loxone project, note the virtual input's
  visualised type and its `min`, `max` and `step`, and while the steps below run, watch the
  block's `value` state with `aioloxone raw --uuid <value-state-uuid>`. Nothing here has to
  be sent to see the limits.
- **Test (owner runs it, after merge):** (1) send the raw numbers directly to the command
  path — (a) a value inside the range but between two steps, e.g. `21.37` on a step-0.5
  slider, (b) a value above `max`, (c) a value below `min` — and read the block's value
  after each; (2) then add one value link in the UI (an `input_number` helper as source,
  scale 1, offset 0, the smallest interval the form allows) pointing at the same block, set
  the helper to the same three values, and compare what the link's diagnostic sensor (enable
  it on the control's device) shows with what step 1 measured. Watch
  `custom_components.loxone_miniserver: debug` and `aioloxone: debug` while doing it: the
  log names the outgoing command text.
- **Pass:** step 1 shows the block itself answers (a) with the nearest step (21.5), (b) with
  `max` and (c) with `min` — the visualisation's own behaviour, and this integration's
  rounding matches it; step 2's link sends land on the same values and the sensor reads
  `confirmed`.
- **Fail:** step 1 shows (a) stored as `21.37` (the block keeps what it is given) → drop the
  rounding from `_transform_numeric` and say in `docs/integration.md` that a link sends the
  transformed value as computed; or step 1 shows the command refused / the `error` state
  lighting up on (b) or (c) → rounding before sending is *required*, not cosmetic, and the
  link can never hit it — which is worth a line in the decision doc; or step 1 matches but
  step 2's link reads `unconfirmed` on a block the program *does* use → the read-back's
  state choice is wrong for this block type (`verify_spec`), which is a bug report, not a
  documentation fix.
- **Why it matters:** every numeric link (an outdoor temperature into a slider, an
  electricity price into a rocker) rounds on the way out. If the Miniserver would have kept
  the raw value, the program gets a number the owner never set in Home Assistant and no
  screen says so.
- **Result:** open.

---

## WP-C.1 — takeover fixtures and legacy-entry reader

### LC-C.1-1. takeover: smartmacherei markers on a real install

- **Owned by:** WP-C.1 (classifier), consumed by C.2 (refusal flow)
- **The doubt:** [X] the classifier recognises a smartmacherei 1.8.x entry from the
  options keys `udp_port` / `auto_configure_udp` **or** entities whose unique id ends
  in `-udp_status` / `-ha_connected`, recognised at `version == 4` (R8 SS2.3
  "Detect and classify" table - that is the only source for the markers; whether a
  real install stores exactly these is what this entry asks). The
  `tests/fixtures/takeover/smartmacherei/` fixture is hand-built from those markers;
  no recording of a real smartmacherei install exists in this repository. If the real
  stored shape differs (different option spelling, markers only in a subdictionary,
  version not 4), the classifier misses the variant and the takeover offers a flow
  that would garble the install instead of refusing it.
- **Observe first (read-only):** not the owner's own installation - this needs a
  volunteer who runs the smartmacherei distribution. They copy
  `.storage/core.config_entries` and the two registry files, replace every host, IP,
  serial, MAC, user name and password with placeholders (keeping the option **keys**
  and the unique-id **suffixes** - those are the question), and attach the redaction
  to the issue. No `.storage` of the owner's house is involved.
- **Test (volunteer runs it):** read the files; no command is sent to any Miniserver.
- **Pass:** every real smartmacherei entry carries at least one marker the classifier
  recognises (option key or entity suffix), so `classify` returns `SMARTMACHEREI` and
  the flow aborts `smartmacherei_not_supported`.
- **Fail:** a real entry carries none of them or spells them differently - extend the
  marker lists in `takeover/legacy.py`, the fixture and this entry with the recorded
  spelling, and re-prove the classifier tests.
- **Why it matters:** the refusal is the whole 1.0 story for this population (R8
  SS7.2 R6); a missed detection means a best-effort takeover nobody approved.
- **Result:** open. Non-blocking (an entry that carries none of the markers is
  **not refused; it follows the v4 path** - classified by its version like any
  other v4 entry - so what happens to it there is C.2/C.3's decision, not this
  classifier's).

---

## WP-C.3 - adoption engine

### LC-C.3-1. adoption: does a legacy device name really open with its room's name?

- **Owned by:** WP-C.3 (area seeding rule), consumed by C.6 (rollback wording)
  and every later package that treats a taken-over device as machine-placed.
- **The doubt:** [I] `foundation.md` SS1.4 seeds a taken-over device as
  machine-placed when its area "equals the legacy integration's room-derived
  name", but the rooms of a legacy install are not on disk. The adoption's only
  signal is the device name: this package *assumes*, from the untagged
  `storage-layout.md` SS2 device-name row (clean room, so never read from the
  legacy source), that the legacy domain named each control device after
  the control plus its room, so this package infers
  `device name.lower() opens with area name.lower() + " "` - "Office Window" in
  area "Office" is seeded, "Dimmer 1" in "Attic" stays owner-placed. Whether a
  real taken-over house actually carries those area and device names has never
  been observed (`LC-I.F7-2` asks the same family of questions for ids), and a
  wrong yes would silently reclaim areas the owner placed by hand on every
  boot; the code chooses the safe direction - a device that does not match the
  rule is never seeded, worst case a room-derived device stays unplaced until
  the owner places it.
- **Observe first (read-only, owner runs it after a real takeover):** in the
  taken-over Home Assistant, Settings > Devices & Services > Loxone Miniserver:
  note whether devices named "<control> <room>" sit in the area named <room>,
  and open `.storage/loxone_miniserver_areas_<entry_id>` - those device ids
  should appear under `applied`, and none of the devices the owner placed
  themselves.
- **Pass:** the room-named taken-over devices are in their room's area and in
  the record; no owner-placed device appears in the record.
- **Fail:** taken-over devices that are room-placed in the old install arrive
  unplaced (rule too strict - loosen it with the observed spelling), or a
  device the owner placed shows up in `applied` and gets moved back to its
  room on the next restart (rule too loose - narrow it and re-prove
  `test_room_derived_areas_are_seeded`).
- **Settles:** the seeding rule in `takeover/adopt.py::_is_room_derived_placement`
  and the `[I]` marker on `docs/spec/entities/foundation.md` SS1.4's seeding row.
- **Result:** open.

### LC-C.3-2. adoption: which real moved records report `no_plan_row`, and are they generation gaps?

- **Owned by:** WP-C.3 (the not-continued reporting), consumed by C.5 (the
  review wording) and by every plan package that claims a legacy intercom or
  sub-state record.
- **The doubt:** [R] the engine reports a moved record it cannot attribute to
  a §3a row as `no_plan_row` instead of dressing it up as a named reason. On
  the fake house exactly two records do this, and both only because the plan
  models the intercom mute input for `IntercomV2` while the fixture's intercom
  is a V1 (`docs/spec/entities/switch.md` §1; the buttons build for both
  generations, `button.py`): `switch.intercom_mute` and, on the upstream v4
  variant, the `switch.intercom` status line. Whether a real house's taken-over
  intercom records hit the same rows, and whether other controls contribute
  further `no_plan_row` records (sub-states, older generations, registers the
  legacy integration generated but this plan does not), has never been
  observed - and `no_plan_row` on a real house means the plan or the §3a table
  has a gap, which is a bug report, not a finding to shrug at.
- **Test (owner runs it after a real takeover):** open the `takeover_review`
  repair (Settings > Repairs) and read the *not continued* list: every
  `<entity>: no_plan_row` entry. Cross-check one of them: was the entity
  offered by the legacy integration for a control whose new-domain counterpart
  the plan really does not build for that control's generation (compare the
  control type and generation in the structure file)?
- **Pass:** every `no_plan_row` record is a genuine plan/generation gap (or
  the list is empty), and each names a record the owner agrees should not have
  become a `loxone_miniserver` entity.
- **Fail:** a record the plan *should* build appears as `no_plan_row` (a §3a
  or plan gap - file it against the owning plan package, extend
  `_not_continued_reason` or the plan), or an entity the owner actively uses
  sits in the list (revisit the claim table before release).
- **Result:** partly open (2026-11-25, coordinator dry run on a **copy** of the
  live config, Gen 1 firmware 17.3.11.10; **passed so far:** the not-continued
  list is empty on the house config). The dry run continued 39/39 devices and
  160/160 entities, reported one accepted `domain_change` (named as such, not
  `no_plan_row`), and produced no review findings — no record needed a reason
  the §3a table does not carry, and no entity was left behind. No host, serial
  or name entered the run record. The real-takeover cross-check of the review
  issue (the check as specced) still awaits the actual takeover.

### LC-C.5-1. scanner: do the dropped auto-groups really sit in a room the review could name?

- **Owned by:** WP-C.5 (decision D8, the review's group lines), consumed by
  any later package that wants to *replace* a group rather than list it.
- **The doubt:** [I] `services-and-events.md` §5 promises the review lists
  "the affected group names **and the area that replaces each**", but no
  documented rule maps a legacy `group.loxone_<name>` to an area: the group
  name comes from the Loxone group's name, which may be a room, part of a
  room, or something the owner typed in Config. The owner decision for
  review round 1 is to name **no** area (§5 names none for any specific
  group, and a guessed room would send the owner to the wrong place), and
  the group lines therefore stop at "the Loxone room is the device's area".
  Whether a real install's group names really are its room names — which
  would make a name-equality mapping safe — has never been observed. The
  leftover half is [D→O]: core keeps service-built groups in no registry and
  persists none (report WP-C.5, checked in `components/group`), so the review
  can only list groups still served as *states* - the boot the legacy
  integration last ran - and whether a real taken-over house shows any there
  is unobserved.
- **Test (owner runs it, on the boot that ran the takeover, before removing
  the old entry):** (1) open the takeover review issue: do the group lines
  list every group the old integration created (compare with the old
  install's entity list or the Loxone Config group names)? (2) For each
  listed `group.loxone_<name>`, is `<name>` really one of the house's room
  names - yes for all, some, or none? (3) Restart Home Assistant once and
  re-open the review: the unreferenced group lines are expected to be gone
  (states are not restored); confirm the *referenced* lines (automations)
  survive. No Miniserver action needed; nothing is written.
- **Pass:** every created group is listed on the takeover boot (referenced
  ones with their automation, unreferenced ones named plainly), group names
  are recorded as room / partly-room / free-text, and the restart behaviour
  matches "states only".
- **Fail:** a created group is missing from the list (the state read misses
  the legacy naming scheme - widen it with the observed spelling), or every
  group name really is a room name and the owner wants the §5 wording back
  (then implement the name-equality mapping here, with the area on the
  line).
- **Settles:** whether the group lines can name an area (§5's promise), and
  whether `_leftover_group_findings` reads the right thing on real installs;
  recorded in `docs/decisions/C.5-scanner.md`.
- **Result:** closed without a hardware run (owner decision, WP-C.5 review
  round 2, 2026-11-22). The area half is settled by a rule that needs no
  observation: a dropped group names an area **only** when every member
  device already shares one area - the exact reading of §5's "the Loxone
  room becomes the device's **area**" - and none otherwise, so the group's
  own name is never consulted and the name-equality question (step 2) is
  moot. The leftover half is settled in code: the adoption snapshots the
  `group.loxone_*` states with their members into `data.takeover`
  (WP-C.5 review R2-L5), so step 1's completeness no longer depends on the
  review catching a live boot and step 3's restart behaviour is implemented
  and tested (`tests/takeover/test_scanner.py::test_dropped_groups_come_from_the_adoption_snapshot_and_submit_clears_them`,
  `test_a_dropped_group_names_the_area_its_members_all_share_and_only_then`).
  Nothing remains for hardware to answer: what groups an install had is
  owner data, and the review lists exactly the ones the adoption saw.

---

## WP-B.25 — dynamic devices, the stale sweep and the structure cache

### LC-B.25-1. deploy: does a real Config deploy announce itself, and does the 5 s window cover the burst?

- **Helper:** none of this is decided by our code — the library notices (the
  `modifications` global state moves, the `LoxAPPversion3` answer differs, the
  file is re-read; library `transport.md` §7.7). The suite fakes the whole
  chain; on hardware only the owner can close the loop. The Loxone Config
  deploy itself is the owner's normal workflow; Home Assistant only watches.
  Watch with `logger: custom_components.loxone_miniserver: debug` plus
  `aioloxone: debug`: the pass logs one info line per settled change
  ("The structure of entry … changed: N added, N removed, N changed");
  `aioloxone` names sent requests such as `LoxAPPversion3` in its debug log,
  and the file fetch itself is our debug line `structure cache saved for
  marker <token>` (the library does not log `data/LoxAPP3.json` fetches —
  review 4; `structure cache loaded for marker <token>` only says a usable
  record was read — a connect did not fetch when it logs `loaded` and then
  no `saved` line).
- **The doubt:** [D→O] that a deploy moves `modifications` and the version
  token at all is documented (Structure File v17 `globalStates`, Communicating
  v16) and library-observed against the fake [O], never against a Miniserver.
  And [I] the 5 s quiet period is our judgement: if a real deploy announces
  itself several times over more than 5 s, the pass runs mid-burst — worst
  case an entity is built and removed again once, best case nothing; if a
  deploy never announces itself until a reconnect, the change only lands on
  the next restart and every promise in `docs/integration.md` is wrong.
- **Test (owner runs it, after merge):** with the entry loaded, make a small
  edit in Loxone Config that adds one visualised switch, deploy, and start
  watching. (1) Does the debug log show a `LoxAPPversion3` answer within
  seconds and one `structure cache saved for marker …` line, and how many
  announce bursts pass before the info line? (2) Does the new block's device
  and its entities appear without a restart (the pass ends in one entry
  reload, so the log also shows the platforms being set up again)? (3) Remove
  the switch, deploy again, watch them go.
- **Pass:** the change lands within well under a minute of the deploy, one
  settled pass per deploy (or several harmless ones), no reload needed.
- **Fail:** no `modifications` move without a websocket reconnect → the whole
  dynamic path only works after reconnects and `docs/integration.md` must say
  so; or the announce storm outlives 5 s and devices visibly flicker → raise
  `DEBOUNCE_SECONDS` (one constant, one test).
- **Settles:** `DEBOUNCE_SECONDS` in `dynamic.py`, the seconds promised in
  `docs/integration.md` "Data updates", and whether `LC-B.25-2`'s marker check
  can be run in the same session.
- **Result:** open.

### LC-B.25-2. cache: is the version token stable across restarts while the program is unchanged?

- **Helper:** none — the entry's connect is the test. Debug logging as in
  `LC-B.25-1`; what matters is whether a `structure cache saved for
  marker <token>` line appears — that line is exactly a file fetch. The
  `structure cache loaded for marker <token>` line only says a usable record
  was read; `loaded` with no `saved` after it means the cache served the
  connect. (`load()` runs before the library compares markers, so a connect
  that does fetch can log `loaded` for the old marker and `saved` for the
  new — review r2-2.)
- **The doubt:** [D→O] the cache (library `contract.md` §StructureStore,
  CG-F12-7) skips the download exactly when `jdev/sps/LoxAPPversion3` answers
  the token we stored — R04 §2.4 (Structure File v17 p. 9, Communicating v16
  p. 25) says the token is the file's `lastModified`, i.e. it moves on every
  program change and never otherwise. [I] whether real firmware also moves it
  for things that are not program edits (a visualization re-render, a reboot,
  a firmware update) has never been observed: a token that moves on every boot
  makes the cache dead weight (harmless, one download per boot as before), and
  a token that does *not* move after a real deploy would strand Home Assistant
  on a stale structure until something else re-reads — the dangerous half.
- **Test (owner runs it, after merge):** (1) restart Home Assistant twice
  without touching the Miniserver: each connect logs `LoxAPPversion3` and a
  `structure cache loaded for marker …` line, and no `structure cache saved`
  line appears. (2) Deploy any program change (`LC-B.25-1`'s switch works),
  then restart Home Assistant: exactly one `structure cache saved for
  marker …` line, and a further restart loads again without saving. (3) Leave
  the house alone overnight, restart once next day: loaded, no saved line;
  note any saved line you see.
- **Pass:** (1)–(2) exactly as stated; (3) no saved line.
- **Fail:** no saved line in (2) → the token ignores program changes and
  the cache must go (the re-read on `modifications` still catches live deploys
  — `LC-B.25-1` decides that half); a saved line in (3) is informational only
  — a needless download is cheap, the wrong-token direction is the one that
  hurts.
- **Settles:** whether `structure_cache.py` keeps its `structure_store=` in
  `_build_session` (entry.py) or is removed as dead weight, and the sentence
  about restarts in `docs/integration.md` "Data updates".
- **Result:** PASS (2026-11-20, owner's house, coordinator-run) for the restart step: a
  restart with the program unchanged logged `structure cache loaded for marker …` and no
  `structure cache saved` line — the cache served the connect, so `structure_cache.py`
  keeps its `structure_store=`. Steps (2) (deploy) and (3) (overnight) were not run.

### LC-I.B29-1. health: does `/jdev/sys/info` agree with the health sensors?

- **Helper:** none — the browser is the test. Open
  `http://<miniserver>/jdev/sys/info` (or the HTTPS form) once; the
  integration's own comparison surface is the `health` section of the entry
  diagnostics download (Settings → Devices → Loxone Miniserver → Download
  diagnostics) and the sensors named "Watchdog warnings", "Reboot reason",
  "SD errors", "Maximum heap" and friends on the Miniserver device
  (diagnostic entities, most disabled by default — enable the ones the reply
  reports).
- **The doubt:** [O→R] the counter reading of `/jdev/sys/info` is documented
  only by observation: the library parser (R live run 2026-10-18 §13, `R4
  §2.12`) reads each child's `n` attribute as the counter, and `health.py`
  maps child tags to sensors through the frozen key set. Which children a
  given firmware actually reports, and whether `RebootReason`'s number means
  what its name suggests (a reboot-reason code, not a count), has not been
  compared against a real box. A wrong mapping shows a plausible number under
  the wrong name — worse than an unknown.
- **Test (owner runs it, after merge):** once, on the house box: fetch
  `/jdev/sys/info` in a browser and open the entry diagnostics download in
  the same minute. Compare `health.sys_info.known` child-by-child with the
  XML (same child tags, same `n` values), and read `RebootReason n` against
  the box's own record of why it last rebooted (the same page's own fields,
  Loxone Config's status, or your memory of the last power event). Note any
  child present in the XML that lands under `health.unknown_children` but
  that the firmware documents as a counter.
- **Pass:** every child tag matches its sensor/`known` row with the same `n`;
  `RebootReason` reads as the reason or count the box itself reports.
- **Fail:** a tag mapping to the wrong sensor, a differing `n`, or a
  documented counter stuck in `unknown_children` — name the child and its
  reading in the result.
- **Settles:** the `HEALTH_KEYS` table in `health.py` (a child that deserves
  a key gets one added, a misread mapping gets fixed), and whether
  `LC-A.12-6`'s unknown-children ruling keeps holding for the house firmware.
- **Result:** partly open (2026-11-25, coordinator live check, owner's house,
  Gen 1 on firmware 17.3.11.10; **passed half:** nothing — the comparison could
  not run for the integration on that box). The app token is **refused** the
  read: the `?autht=` token form (user permission 4) answers HTTP 200 carrying
  LL Code 403, the authenticated websocket answers `dev/sys/info` with LL 403,
  and the same user over a password login gets the XML — all recorded as [O] in
  library `LC-L.1-1` (WP-L.3). `health.sys_info.known` therefore ships empty on
  the house box and the child-tag/`n` comparison against the XML stays open
  there. WP-H.1 shipped the degradation for exactly this device: the sys_info
  sensors are unavailable (never unknown-with-a-repair-missing), one repair
  names the rights problem, the read is retried only after a reconnect, and
  nothing else in the integration is affected. Re-run this check's Pass criteria
  once the integration's user holds the right to read the system information,
  or on a box whose token form answers.

### LC-I.B29-2. repairs: is the house user's password flagged `unsecurePass`?

- **Helper:** none — one read of the diagnostics download says it. Open
  Settings → Devices → Loxone Miniserver → Download diagnostics and look at
  `connection.token.unsecure_password`; the matching repair is
  "The Miniserver password is considered unsecure".
- **The doubt:** [D→R] the flag itself is documented (`unsecurePass` in the
  token data, auth.md §4.1, TokenData, document v16 p. 30) and the fake
  raises the issue for it, but whether the house Miniserver ever sets it for
  the integration's user — and whether it also sets it *spuriously* for a
  password the owner considers strong — has not been read from the real
  device. A spurious flag would nag the owner with a repair for nothing; a
  never-set flag makes the issue dead code but harmless.
- **Test (owner runs it, after merge):** read `unsecure_password` once in the
  diagnostics download while the current password stays as it is — no change
  to the Miniserver, no password change. Judge the value against the password
  actually used for this user.
- **Pass:** the flag matches the real password — a password the owner
  considers strong reads quiet; if it does read unsecure, the owner agrees
  the password is weak and the repair is right to appear.
- **Fail:** the flag contradicts the real password (a password the owner
  considers strong is flagged, or an obviously weak one reads quiet) — name
  which side was wrong in the result.
- **Settles:** whether `weak_password` keeps its current trigger
  (`entry.data`'s `unsecure_password` verbatim) in `issues.py`, or needs the
  condition narrowed by what the real device sets it for.
- **Result:** open.

### LC-B.7-1. scene: scene pushbutton — does one `pulse` run the block's scene program?

- Owned by: WP-B.7 (scene); blocks nothing — the row is [D] (Structure File
  v17 §Pushbutton type table and §Pushbutton commands) and this entry is the
  observation half, for a volunteer whose project has a scene pushbutton.
- **Spec:** `docs/spec/entities/scene.md` §1/§3.
- **Helper:** `scene_pushbutton_command` (`scene.py`) — the one function this
  entry judges; nothing else about the entity depends on hardware behaviour.
- **The doubt:** [D→O] the structure file says a `Pushbutton` with
  `details.type` 511 is a scene whose work happens inside the Loxone program,
  and that a press is a `pulse` at the block's own action uuid. Neither has
  been read back through this integration on real firmware: whether one
  `pulse` runs the scene exactly as pressing it in the Loxone app — once,
  not twice, and not not at all — has never been observed, and no echo
  stream is trusted to confirm it (`Code 200` proves nothing).
- **Test (owner or a volunteer runs it, after merge):** on an installation
  with a scene pushbutton (the integration shows it as a scene whose unique
  id ends `-scene`), call `scene.turn_on` once and compare with pressing the
  same button in the Loxone app.
- **Pass:** the scene executes once, identical to an app press; the command
  is answered and nothing else moves.
- **Fail:** nothing runs, the effect differs from an app press, or the
  command is refused → `pulse` is not the 511 block's trigger; the fix goes
  into `aioloxone`'s pushbutton command and the pin is bumped (hard rule 3:
  no workaround here).
- **Settles:** the `type 511 only; activation sends pulse` note on the
  Pushbutton row of `docs/supported-controls.md` and the `live_checks`
  reference on the scene registry row.
- **Result:** open.

## WP-C.6 — compatibility shims

### LC-C.6-1. compat: does one real authentication move `historyDate` exactly once, and what did the legacy auth event's `code_date` look like?

- Owned by: WP-C.6 (compatibility shims) · **Complements:** `LC-I.F7-3`
  (that one captures the payload envelope; this one settles the *stream*
  semantics the compat `loxone_nfc_auth` rides).
- **Helper:** `LegacyEventBridge._history_handler` (`takeover/shims.py`) —
  the one function this entry judges: a `historyDate` change *is* the
  authentication, and `code_date` carries the stamp as ISO-8601 UTC.
- **The doubt:** [D→O] the trigger choice (`historyDate`, not `codeDate`)
  follows F#21 as settled by WP-B.16 for the new event entity, and the
  millisecond epoch follows `event.md` §2 — but nobody has read back on real
  firmware that one tap or code moves `historyDate` exactly once (double
  moves would double the compat events), nor what the legacy integration's
  `loxone_nfc_auth` payload put in `code_date` (raw milliseconds, a local-time
  string, or ISO). Automations that string-compare that field are exactly the
  compat window's problem.
- **Observe first (read-only):** on a taken-over install with
  `legacy_compat` on, watch `historyDate` (diagnostics or the NFC event
  entity) while tapping a tag once and entering a code once; with the legacy
  integration still installed side by side (a second box or before the
  move), capture one legacy `loxone_nfc_auth` payload. **Redact after
  capture:** the code, tag id and user name; keep the shape of `code_date`.
- **Pass:** one authentication moves `historyDate` once; one compat
  `loxone_nfc_auth` fires per tap with an ISO `code_date` whose instant
  matches the tap.
- **Fail:** a tap moves `historyDate` more than once, or not at all, or the
  legacy `code_date` carried another shape an automation parses → the shim's
  trigger or the `code_date` rendering changes in `shims.py` (§2 corrects
  itself with it), and the takeover review text names the difference.
- **Result:** open.
