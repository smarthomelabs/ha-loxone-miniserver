# Owner runbook — live checks on real hardware

Distilled from `LIVE-CHECKS.md` at commit `44e1899` (branch `main`). **Agents
never run any of this** (AGENTS.md rule 1); every step here is executed by the
owner on their own Miniserver and Home Assistant. Nothing in this runbook is a
new check: each section restates one open entry of `LIVE-CHECKS.md` and cites
its line number. **Line numbers shift when `LIVE-CHECKS.md` is edited — if a
cited line does not match, grep for the id** (`grep -n 'LC-R.5a-3' LIVE-CHECKS.md`).

## Ground rules

- **Read-only by default.** Most checks only *watch* what the Miniserver
  pushes. A check sends a command to hardware only when its section says
  **Writes: yes** — and then it sends exactly the commands listed there,
  nothing else.
- **How writes are marked.** Anything that moves or changes a device — a
  Home Assistant service call, a raw command, an action taken in the Loxone
  app, and a physical press at the doorbell or a reader — is a write: the
  step leads with **[WRITE ON HARDWARE — what it does]** and gives its exact
  revert, or states that it self-reverts. Pure observation keeps its
  *Read-only:* label; a *Writes:* line never downgrades a marked step.
- **Gated writes.** Some write checks additionally need a condition before
  they can run at all: an integration build that does not exist yet (marked
  *"needs a B.x build"*), a device the current installation does not have
  (marked *"needs hardware"*), or a library gate (marked *"gated on …"*).
  Skip those until the gate lifts.
- **Safety for write checks.** Never actuate HVAC, ventilation, valves or
  alarms unless the section explicitly asks. Alarm sections: work only on a
  zone you can reset/disarm immediately, and disarm before you finish. Gate
  and cover sections: the moving part must be in sight, and a stop must be
  reachable (Loxone app on your phone counts). Door-strike sections: one
  short pulse only — never hold a strike open. Climate writes: return every
  controller to `auto`/schedule when the section is done.
- **Secrets never leave the house.** No real serial, MAC, IP, house/project
  name, token, password, NFC `lastcode`/`lasttag`/`events`/`lastid`/
  `nfcLearnResult`, or user name goes into `LIVE-CHECKS.md`, a result paste,
  or this runbook. Use `<MINISERVER_IP>` as placeholder. For MACs record the
  three-octet OUI prefix only (see LC-I.B1-1). Registry or payload dumps stay
  private or are hashed (see LC-I.F7-2 / LC-I.F7-3).
- **Record firmware with every result.** Results hold only for the Miniserver
  generation and firmware pair recorded with them (`LIVE-CHECKS.md:15–16`).

### Debug logging while observing

Many steps need the debug log (observe first, never guess):

```yaml
# configuration.yaml
logger:
  default: warning
  logs:
    custom_components.loxone_miniserver: debug
    aioloxone: debug
```

Read-only watch idea (`LIVE-CHECKS.md:29–34`): subscribe to the state feed and
watch one control's states while you act from the Loxone app — the
`aioloxone` testing/monitor tooling or any websocket client on the status
endpoint only prints pushes; it never sends a command.

### How to record a result back into `LIVE-CHECKS.md`

1. Open the cited entry and replace its `- **Result:** open.` bullet with a
   dated result line, matching the existing style:

   ```markdown
   - **Result:** CONFIRMED 2026-11-XX (read-only, fw 17.2.8.28, run by the
     owner): <what was observed, with the exact values/names seen>
   ```

   Use `CONFIRMED` / `RESOLVED` when the entry's Pass (or Fail) branch is
   settled, `INCONCLUSIVE` when the run could not decide (say why and what
   would). Keep the entry's Pass/Fail wording out of the result — write what
   you *saw* (raw stream names, values, app wording), not a verdict.
2. When the entry is fully settled, move the whole entry under
   `## Resolved (newest first)` with a heading in the existing style:
   `## CONFIRMED <date>: <id>. <title>`. Leave inconclusive/partial entries
   where they are with the dated result.
3. If an entry is answered by a different entry (usually the library's own
   ledger), mark it **retired** instead of running it: `**retired**
   (<date>, <package that retired it>, owner decision <O#>): <the entry that
   now carries the question>`. "Retired" means: the row is superseded, cites
   what supersedes it, nothing cites it any more, and it must not be run —
   see the appendix for the two rows already retired.
4. A Fail is a result too: record the observed behaviour verbatim; each
   entry's Fail branch says which single place in the code the fix goes to.

### `Code 200` proves nothing

From the F#27 resolution (`LIVE-CHECKS.md:1495–1498`): an unknown command
answers `Code 200` with value `"0"` — identical to a real zero. Never accept
a reply as proof a command exists; always read the state back from the push
stream or the Loxone app. `Code 500` does show the name is known, and
`Message not handled` (where it appears) shows it is not.

## Summary

| Group | Sections |
|---|---|
| Part 1 — Blocking | 14 |
| Part 2 — Non-blocking | 42 |
| Part 3 — Regression sweep (observation-only) | 9 |
| **Total sections** | **65** |
| Closed / retired (do not run) | 2 retired + 5 resolved runs (appendix) |

Every open entry in `LIVE-CHECKS.md` appears exactly once below: 24 `F#` rows,
17 open rows of the WP-R.5a sweep (`LC-R.5a-1` … `LC-R.5a-18`, minus the
retired `LC-R.5a-17`), 15 open `LC-I.*` rows (16 minus the retired
`LC-I.F7-1`) — **56 open entries** — plus the 9 regression-sweep rows.

---

## Table of contents — Part 1: Blocking (run these first)

| Id | Goal | Device area | Writes? | Unblocks |
|---|---|---|---|---|
| [F#4](#f4) | Legacy `IRoomController` mode table and command paths | climate | yes (HVAC) | WP-B.9 legacy-controller commands |
| [F#5](#f5) | Which stream is audio-zone power, which command toggles it | media_player | yes | WP-B.21 power button |
| [F#6](#f6) | Audio-zone mute read/write and possible inversion | media_player | yes | WP-B.21 mute |
| [F#7](#f7) | Audio-zone sources: do they exist, in which streams | media_player | yes | WP-B.21 source list ships or not |
| [LC-R.5a-1](#lc-r5a-1) | One `ring` event per doorbell press, incl. re-triggers | event / intercom | no (press the bell) | WP-B.16 / WP-B.22 doorbell event |
| [LC-R.5a-2](#lc-r5a-2) | Which presence bit is live; what `presence/{on,off}` does | binary_sensor / sensor | yes (presence service) | WP-B.13 / WP-B.11 occupancy |
| [LC-R.5a-3](#lc-r5a-3) | Ventilation: real `stop`, `setTimer/0`, off-level reading | fan | yes | WP-B.10 fan off/stop design |
| [LC-R.5a-5](#lc-r5a-5) | Gate `manualPosition` orientation (0 = closed?) and self-close report | cover | yes (gate) | WP-B.8 gate position mapping |
| [LC-R.5a-6](#lc-r5a-6) | LightsceneRGB scene numbering, `off`, colour authority | light / scene | yes | WP-B.6 / WP-B.7 ship colour+scenes or not |
| [LC-R.5a-9](#lc-r5a-9) | Rocker inputs: real `Type` string and `PulseUp`/`PulseDown` | button / light | yes | WP-B.15 rocker entities |
| [LC-R.5a-18](#lc-r5a-18) | AC control: real type-string spelling, mode ids 1–5 | climate | yes (needs a B.9 build) | WP-B.9 AC entity existence + modes |
| [LC-I.F8-1](#lc-if8-1) | Does `{pos}` at `masterValue` dim the whole controller | light | yes (needs a B.6 build) | WP-B.6 controller brightness feature |
| [LC-I.F8-3](#lc-if8-3) | `TimedSwitch` turn-on verb per `isStairwayLs`, refusal branch | switch | yes (needs a B.14 build) | WP-B.14 switch command table |
| [LC-I.G11-2](#lc-ig11-2) | HVAC heat/cool write: `setOperatingMode/4`/`5` vs `1`/`2` | climate | yes (HVAC) | WP-B.9 climate write table `climate.md` §2 |

## Table of contents — Part 2: Non-blocking

| Id | Goal | Device area | Writes? | Unblocks |
|---|---|---|---|---|
| [F#13](#f13) | Integer `pickerType` mapping; cold-start Kelvin default | light | yes (light) | WP-B.6 ColorPickerV2 |
| [F#14](#f14) | Does `pause` satisfy the stop button | media_player | yes | WP-B.21 STOP feature |
| [F#16](#f16) | `InfoOnlyDigital` device-class keyword tables | binary_sensor | no | WP-B.13 + sweep #402 |
| [F#17s](#f17-sensor) | Tracker `entries` payload shape | sensor / event | no | WP-B.11 tracker sensor |
| [F#17i](#f17-intercom) | Intercom outputs, doorbell, answer, mute | button/event/switch | yes (door strike!) | WP-B.15 / B.16 / B.14 + sweep #466 |
| [F#18](#f18) | Rocker on-press: latch or momentary | button | yes | WP-B.15 (bundle with LC-R.5a-9) |
| [F#19](#f19) | Meter-family register set for the four meter controls | sensor | no | WP-B.12 meter table |
| [F#21](#f21) | NFC `codeDate` format; auth-event trigger | event / sensor | no (authenticate) | WP-B.16 NFC parser + trigger |
| [F#22](#f22) | LightsceneRGB colour authority, write commands, scene shape | light / select | yes | WP-B.6 (same session as LC-R.5a-6) |
| [F#23](#f23) | Does a PresenceDetector publish illuminance/noise | sensor | no | WP-B.11 sub-sensor path |
| [F#24](#f24) | WindowMonitor decoding (positions, lock bits) | binary_sensor | yes (windows/door via app) | WP-B.13 window entities |
| [F#25](#f25) | TextState `iconAndColor` payload parse | sensor | yes (status change) | WP-B.11 icon parser |
| [F#26](#f26) | Override-reason codes 9–20 wording | climate sensor | no (force reasons in app) | WP-B.9 reason table |
| [F#28](#f28) | `jLocked` parse and command refusal | system | yes (switch) | WP-B.29 lock refusal, all platforms |
| [F#29](#f29) | LightControllerV2 off moods, manual mode, plain turn-on | light | yes | WP-B.6 mood ids + is-on rule |
| [F#30](#f30) | TWMin/TWMax span; TunableWhite plain turn-on | light | yes | WP-B.6 range + turn-on plan |
| [F#31](#f31) | TextInput command encoding (`%` survival) | text | yes (needs a TextInput) | whoever ships the text platform |
| [F#32](#f32) | "Schedule" preset during / outside an override | climate | yes (needs an IRoomControllerV2) | WP-B.9 Schedule preset |
| [F#33](#f33) | Secured alarm with a lettered visualisation password | alarm | yes (alarm!) | WP-B.20 `alarm_code_format` default + sweep #413 |
| [F#34](#f34) | Gate `stop` actually stops a moving gate | cover | yes (gate) | WP-B.8 stop command |
| [LC-I.B1-1](#lc-ib1-1) | Gen 1 DHCP: read the MAC OUI prefix | config flow | no | WP-B.1 manifest `dhcp` matcher |
| [LC-R.5a-4](#lc-r5a-4) | Zone power stream, `-1` sentinels, external volume, `tts` | media_player | yes | WP-B.21 (answers part of F#5) |
| [LC-R.5a-7](#lc-r5a-7) | Intercom snapshot URL: auth, expiry, image type | camera / image | no | WP-B.22 camera/image |
| [LC-R.5a-8](#lc-r5a-8) | Mood id spelling inside the scene unique id | scene / takeover | no | WP-C.2 migration, WP-B.7 |
| [LC-R.5a-10](#lc-r5a-10) | Sensor classification, message-centre severities, `changed` epoch | sensor / binary_sensor | no (trigger a message) | WP-B.11 / B.13 registry table |
| [LC-R.5a-11](#lc-r5a-11) | Entity names, model labels, enabled-by-default review | all | no | WP-B.5 naming rules, WP-C.1 |
| [LC-R.5a-12](#lc-r5a-12) | `unknown` window before first alarm report; code prompt | alarm | yes (arm test) | WP-B.20 state policy + prompt |
| [LC-R.5a-13](#lc-r5a-13) | What the sun-automation state reports after `shade` | select / cover | yes (one-shot action) | WP-B.17 shade option mapping |
| [LC-R.5a-14](#lc-r5a-14) | Weather ids, wind direction, forecast cadence | weather | no | WP-B.23 condition table |
| [LC-R.5a-15](#lc-r5a-15) | Are temperature limits in the structure file (fallback 5–40 °C) | climate | yes (setpoint attempt) | WP-B.9 fallback-span constant |
| [LC-R.5a-16](#lc-r5a-16) | Which raw JSON types boolean-ish states really push | all | no | WP-B.5 shared decoder |
| [LC-I.F8-2](#lc-if8-2) | `activeMoods` order with two moods active | light | no | WP-B.6 effect-dropdown rule |
| [LC-I.G11-1](#lc-ig11-1) | Sign convention of the streamed economy offsets | climate | yes (app-side set) | WP-B.9 offset helper sign |
| [LC-I.F7-2](#lc-if7-2) | Legacy registry export — the parity oracle | takeover | no | **gates the whole parity chain (WP-C.1 fixtures, WP-B.30)** |
| [LC-I.F7-3](#lc-if7-3) | One real legacy `loxone_event` / `loxone_nfc_auth` payload | takeover compat | no (fire events) | WP-C.6 compatibility shims |
| [LC-I.F9-1](#lc-if9-1) | Volume scale and `maxVolume` ceiling behaviour | media_player | yes | WP-B.21 volume mapping `media_player.md` §4 |
| [LC-I.F9-2](#lc-if9-2) | NFC `deviceState` bitmap in practice | sensor | no | WP-B.11 sensor shape `sensor.md` §6 |
| [LC-I.F9-3](#lc-if9-3) | Which EFM nodes carry `actualEfmState` | sensor | no | WP-B.12 per-node sensor `sensor.md` §2.6 |
| [LC-I.F9-4](#lc-if9-4) | When the smoke-detector cause bitmask arrives | binary_sensor | no (detector test) | WP-B.13 cause-sensor creation rule |
| [LC-I.F9-5](#lc-if9-5) | Which states a Gen-2 ventilation block pushes | sensor / binary_sensor | no | WP-B.11 / B.13 rows `sensor.md` §2.8 |
| [LC-I.F9-6](#lc-if9-6) | What a price `details.format` actually carries | sensor | no | WP-B.12 `monetary` class `sensor.md` §2.5 |
| [LC-I.G10-1](#lc-ig10-1) | Decodable user-rights source for a repair | repairs | no (gated on CG-F12-4) | WP-B.29 `user_rights` repair key |

## Table of contents — Part 3: Regression sweep (observation-only)

Confirm fixed before a release; run against a release candidate. Details in
`LIVE-CHECKS.md:1451–1469`.

| Row | Symptom to confirm fixed | Related entry |
|---|---|---|
| [#475](#s475) | After a Miniserver restart, entities go `unavailable`, then their true state — never a wrong one | — |
| [#491](#s491) | Two Miniservers: commands reach only the intended one; reloading one leaves the other alone | — |
| [#514](#s514) | An expected token expiry produces no ERROR-level traceback | — |
| [#486/#457/#487](#s486) | Connection survives a Miniserver reboot without a HA restart | — |
| [#413](#s413) | Secured alarm shows the code input the option names and arms with a lettered password | F#33 |
| [#501](#s501) | A `Window` without `targetPosition` sets up and reports position | — |
| [#512](#s512) | An RGB light turns on with brightness in one call | — |
| [#402](#s402) | Sensors carry sensible device classes | F#16 |
| [#466](#s466) | `IntercomV2` creates output buttons, `Answer`, `Doorbell`, `Mute` | F#17 intercom |

---

# Part 1 — Blocking checks

## F#4

<a id="f4"></a>**Legacy `IRoomController` mode table and commands.**
Entry: `LIVE-CHECKS.md:40`. Owned by WP-B.9. **Writes: yes (HVAC).**
Needs hardware: a legacy (non-V2) `IRoomController` — the 2026-09-10
installation had none, so this stays open until one is reachable.

- **Goal:** settle the mode table (`mode` 0–6, `serviceMode`) and the two
  command paths — set HVAC mode and set target temperature — for the legacy
  room controller (`climate.md` §2). The old guessed table sent `setMode/4`
  (automatic cooling) for `off`.
- **Steps:**
  1. Turn on debug logging.
  2. First — **[WRITE ON HARDWARE — the app drives the room controller
     (HVAC); revert: put it back to automatic, as step 3 asks]** — watch
     `mode`, `serviceMode` and the comfort temperature
     index while driving the controller from the Loxone app.
  3. **[WRITE ON HARDWARE — HVAC mode and target-temperature writes from
     HA]** Then, from HA: set HVAC mode `off`, then `heat`, then a target
     temperature. Put the controller back the way you found it
     (automatic) afterwards — that is the revert.
- **Observe:** in the Loxone app — does `off` put the controller into
  "heating and cooling off", does `heat` return it to automatic heating, did
  the active comfort temperature change? In the log — any `Message not
  handled` reply (that one does show an unknown name).
- **Record:** F#4's `**Result:**` bullet (`LIVE-CHECKS.md:67`), dated, with
  firmware. A `Message not handled` names the command shape to fix.
- **Unblocks:** WP-B.9's two climate command paths for legacy controllers;
  closes the "wrong mode commands silently put heating/cooling into the wrong
  operating mode" risk.

## F#5

<a id="f5"></a>**Audio zone on/off commands.** Entry: `LIVE-CHECKS.md:70`.
Owned by WP-B.21. **Writes: yes (audio zone power).**

- **Goal:** find which stream carries an audio zone's power and which
  command turns it on and off (`media_player.md` §2–3). The structure file
  lists `power` but no `on`/`off` command — expect this check to fail; the
  likely fix reads `power` and turns on with `play`.
- **Steps:** **[WRITE ON HARDWARE — the audio zone powers on/off; revert:
  leave the zone in the power state you found it in]** from HA dev-tools call
  `media_player.turn_on` and
  `media_player.turn_off` on a zone; watch the debug log for the outgoing
  command and the `power` / `playState` streams.
- **Observe:** does the Loxone app agree the zone is on/off? Does the entity
  read `off` while powered off? Which key actually moves?
- **Record:** F#5's `**Result:**` bullet (`LIVE-CHECKS.md:93`) — name the key
  that changes and the command that worked (or that nothing did).
- **Unblocks:** WP-B.21's power button — "the first thing every user
  presses".

## F#6

<a id="f6"></a>**Audio zone mute / unmute commands.**
Entry: `LIVE-CHECKS.md:95`. Owned by WP-B.21. **Writes: yes (audio).**

- **Goal:** settle the mute read and the `volume_mute` write, including
  whether the flag is inverted (`media_player.md` §2–3). Per F#7's structure
  pass, `mute` is neither a documented state nor command.
- **Steps:** **[WRITE ON HARDWARE — the zone mutes and unmutes; revert: leave
  the zone unmuted (the app pass mutes and unmutes, so it self-reverts)]** call
  `media_player.volume_mute` with and without
  `is_volume_muted` on a zone; mute and unmute the same zone in the Loxone
  app; watch the debug log for the stream(s) that carry mute.
- **Observe:** which wire value changes exactly when the app mutes, and in
  which direction (`1` may mean *un*muted); does the entity's mute flag
  follow both directions.
- **Record:** F#6's `**Result:**` bullet (`LIVE-CHECKS.md:112`) with the
  stream name and polarity.
- **Unblocks:** WP-B.21 mute (helper and the two-state mapping).

## F#7

<a id="f7"></a>**Audio zone source selection and stream shapes.**
Entry: `LIVE-CHECKS.md:114`. Owned by WP-B.21. **Writes: yes (audio).**

- **Goal:** decide whether source selection and now-playing exist at all,
  and in which streams (`media_player.md` §4) — it decides whether a source
  list ships. Favourites are probably `playZoneFav/{id}`; track metadata
  probably comes from the Audio Server, not the Miniserver.
- **Steps:** **[WRITE ON HARDWARE — playback starts and the source changes;
  revert: switch back to the first source in the app and leave the zone as
  you found it]** play something from two different sources; switch the source in
  the Loxone app and in HA; watch the debug log for the real payloads of
  `source`, `sourceList`, `favouriteList` and `metadata`. Record the real
  `states` / `details` keys of a live zone first.
- **Observe:** whether the command selects the source and the media
  attributes follow; whether those streams exist, are absent, or carry a
  different shape (e.g. `sourceList` a dict).
- **Record:** F#7's `**Result:**` bullet (`LIVE-CHECKS.md:141`) — paste the
  observed key list and payload shapes (values are fine as long as no
  credentials or personal track data beyond what is unavoidable; prefer
  structure over content).
- **Unblocks:** WP-B.21's source-list decision and the metadata branches.

## LC-R.5a-1

<a id="lc-r5a-1"></a>**Intercom doorbell — one `ring` per press, including
re-triggers.** Entry: `LIVE-CHECKS.md:648`. Owned by WP-B.16 (event) /
WP-B.22 (camera, image). **Writes: no** (you press the physical doorbell; no
command is sent from HA in the observation phase).

- **Goal:** settle whether a second press while `bell` is still 1 re-triggers
  the event, and how long `bell` stays 1 (`event.md` §doorbell). A single
  baseline edge means: press, don't answer, press again → the second press is
  lost.
- **Steps:**
  1. Debug logging on; subscribe to the intercom's output stream (and any
     `alertImage` push) — read-only.
  2. **[WRITE ON HARDWARE — it rings the real bell; self-reverting: the bell
     stops; answer or let it time out]** Press the doorbell twice in a row, then three times quickly. Note the
     timestamps, not just the values.
  3. **[WRITE ON HARDWARE — it rings the real bell; self-reverting as in
     step 2]** Subscribe to the event entity / `loxone_event`, press once, wait, press
     twice quickly. Count the rings that arrive.
- **Observe:** one `ring` per press with matching timestamps? Does `bell`
  drop to 0 briefly between presses, or is there a per-press pulse
  (`alertImage` / `doorbell` stream)?
- **Record:** LC-R.5a-1's `**Result:**` bullet (`LIVE-CHECKS.md:669`) with
  the observed timing behaviour; if re-triggers are missed, the per-press
  signal you saw instead.
- **Unblocks:** WP-B.16's doorbell event entity — the integration's headline
  event.

## LC-R.5a-2

<a id="lc-r5a-2"></a>**Presence detector — both presence bits and
`presence/{on,off}`.** Entry: `LIVE-CHECKS.md:671`. Owned by WP-B.13
(binary_sensor) / WP-B.11 (sensor). **Writes: yes** (the presence-on/off
override — a manual override of detection, not an HVAC/alarm actuation).

- **Goal:** which status-word bit is "someone is here right now", and
  whether the `presence/{on,off}` input turns the light or only the
  detection (`binary_sensor.md` §presence, `sensor.md` §presence).
- **Steps:**
  1. Debug logging on; watch all status-word bits of one detector while you
     walk past it, while the room stays empty, and while the Loxone app shows
     "presence".
  2. **[WRITE ON HARDWARE — the presence override input turns detection
     and/or lighting (which one is the very question); revert: send the
     opposite value (`presence/off` after `presence/on`, or release the app
     override)]** Then call the integration's presence-on/off service (or use the Loxone
     app's manual override) and observe.
- **Observe:** one named bit is 1 exactly while the app shows presence; does
  `presence/on` do what the spec's `presence` control claims (detection or
  lighting)?
- **Record:** LC-R.5a-2's `**Result:**` bullet (`LIVE-CHECKS.md:693`) — the
  bit position/word that is the live one, and the override's true effect.
- **Unblocks:** WP-B.13 / WP-B.11 occupancy entities; occupancy drives
  lighting, heating and the alarm delay.

## LC-R.5a-3

<a id="lc-r5a-3"></a>**Ventilation — `stop`, the zero-speed reading and the
level sentinels.** Entry: `LIVE-CHECKS.md:695`. Owned by WP-B.10 (fan).
**Writes: yes (ventilation unit — the entry explicitly asks for level and off
commands).**

- **Goal:** whether `stop` is a real command word, whether `setTimer/0` is
  what the app's "off" means, and how an off unit reports its level (0? `-1`?
  stale speed with expired timer?) (`fan.md` §stop/off, §levels).
- **Steps:**
  1. **[WRITE ON HARDWARE — the app changes the ventilation unit's
     speed/off; revert: put it back to automatic in the app]** Debug logging on; watch `level`, `levelStat`, `boostLevelStat` and any
     running timer while you switch the unit off, to level 1, and to boost
     from the Loxone app.
  2. **[WRITE ON HARDWARE — level and off writes from HA]** From HA: set level 1, then "off"; confirm in the app that the unit stops
     and returns to automatic afterwards — that is the revert.
- **Observe:** the app's agreement at each step; what level an off unit
  reports; whether a `Message not handled` appears (see the `Code 200`
  caveat — the state read-back decides).
- **Record:** LC-R.5a-3's `**Result:**` bullet (`LIVE-CHECKS.md:717`) with
  the off-reporting value and which command the app uses.
- **Unblocks:** WP-B.10's fan off/stop and preset design — the spec refuses
  to invent commands until this lands.

## LC-R.5a-5

<a id="lc-r5a-5"></a>**Gate — `manualPosition` orientation and the
self-close report.** Entry: `LIVE-CHECKS.md:719`. Owned by WP-B.8 (cover).
**Writes: yes (gate — moving part; keep the gate in sight, app-stop
reachable).**

- **Goal:** whether `manualPosition/<value>` counts 0 = closed / 100 = open
  (like the Jalousie's inverted mapping) or the other way round, and whether
  a self-close is reported through `actualPosition` or only
  `doorState`/`positionIndicator` (`cover.md` §gate, §position mapping).
- **Steps:**
  1. **[WRITE ON HARDWARE — a heavy moving part: the app opens the gate;
     only with the gate's path clear and an app-stop reachable; revert: close
     it again from the app]** With the Loxone app open the gate halfway and record
     `actualPosition`; note the value at fully closed and fully open, and
     which state changes during a self-close.
  2. **[WRITE ON HARDWARE — a HA position command moves the gate; revert:
     close it (or restore the position it was at)]** From HA: command a partly-open gate to a position and compare the
     physical result with the position asked for.
- **Observe:** direction agreement; whether `actualPosition` tracks every
  move including self-close.
- **Record:** LC-R.5a-5's `**Result:**` bullet (`LIVE-CHECKS.md:742`) with
  the observed endpoints and, if inverted, the formula.
- **Unblocks:** WP-B.8's position helper — a wrong direction on a gate is a
  safety issue.

## LC-R.5a-6

<a id="lc-r5a-6"></a>**LightsceneRGB — scene numbering, `off`, colour
authority.** Entry: `LIVE-CHECKS.md:744`. Owned by WP-B.6 (light) / WP-B.7
(scene). **Writes: yes.** Needs a `LightsceneRGB` block with a populated
`sceneList` — the 2026-09-10 attempt hit two unconfigured blocks and is
INCONCLUSIVE (`LIVE-CHECKS.md:1584`). Run this **in the same session as
F#22**.

- **Goal:** whether scene numbers are 0-based, whether writing the scene
  number is a real command, whether `off` is the right command word, and
  whether colour writes are honoured at all (`light.md` §LightsceneRGB,
  `scene.md` §LightsceneRGB scenes).
- **Steps:**
  1. **[WRITE ON HARDWARE — calling up scenes changes the lights; revert:
     recall the previous scene]** Call up scenes 1..n from the Loxone app and record the exact
     value the `scene` state carries for each (is the first scene `0`?).
  2. **[WRITE ON HARDWARE — colour and scene-number writes to real
     lights; revert: recall the previous scene / restore the previous
     colours]** With a configured block: send the colour write the spec describes and a
     scene-number write; watch the lights, then `scene` / `color`.
- **Observe:** where numbering starts; whether the writes execute or are
  silently ignored (a 200 proves nothing — read the lights and the state).
- **Record:** LC-R.5a-6's `**Result:**` bullet (`LIVE-CHECKS.md:767`); the
  same session answers F#22 (`LIVE-CHECKS.md:361`).
- **Unblocks:** WP-B.6/WP-B.7's decision whether colour and scene entities
  ship at all.

## LC-R.5a-9

<a id="lc-r5a-9"></a>**Rocker inputs — `PulseUp`/`PulseDown` and the real
type string.** Entry: `LIVE-CHECKS.md:769`. Owned by WP-B.15 (button).
**Writes: yes (button presses on a wired input).** Bundle with **F#18**.

- **Goal:** the exact `Type` string of the up/down-left/right digital input
  block and whether `PulseUp`/`PulseDown` are real commands
  (`button.md` §rockers, `foundation.md` §control type strings). A wrong type
  string means no entities at all; an unknown word makes buttons dead.
- **Steps:**
  1. Read-only: list **every distinct `Type` string** in a structure-file
     dump (this also settles the `EIBDimmer` question in `light.md` and
     feeds LC-R.5a-18) and copy the exact string of the up/down input.
  2. **[WRITE ON HARDWARE — whatever the physical rocker drives
     (blinds/lamps) moves; self-reverting on release; nothing to undo]** Watch which states change when the physical rocker is pressed up vs
     down.
  3. **[WRITE ON HARDWARE — the HA button pulses the wired output; revert:
     stop/reverse from the app if something stays engaged]** Press each HA button and confirm the attached blind/lamp moves in that
     direction and only while pressed.
- **Observe:** type-string match; direction match; `Message not handled` or
  wrong direction means the observed state names drive the fix.
- **Record:** LC-R.5a-9's `**Result:**` bullet (`LIVE-CHECKS.md:791`) with
  the exact type string and observed state names.
- **Unblocks:** WP-B.15's whole rocker entity set.

## LC-R.5a-18

<a id="lc-r5a-18"></a>**AC control — the real type string and what modes 1–5
mean.** Entry: `LIVE-CHECKS.md:825`. Owned by WP-B.9 (climate). **Writes:
yes (mode sets — HVAC; restore the original mode).** The HA-side half needs
a B.9 build; the observation half runs today.

- **Goal:** whether real structure files spell the type `ACControl` or
  `AcControl` (a mismatch silently drops the whole control family), and what
  modes 1–5 mean (`climate.md` §type-name caution, §air-conditioning
  control).
- **Steps:**
  1. Read-only: list every distinct `Type` string in the structure file
     (same dump as LC-R.5a-9).
  2. **[WRITE ON HARDWARE — the AC unit changes mode; revert: set the mode
     back / set automatic]** On an AC control, set each mode from the Loxone app and record `mode`,
     `operatingmodes`, `fanspeeds` and `airflows` raw.
  3. **[WRITE ON HARDWARE — HA mode writes to the AC unit; revert: back to
     automatic]** After implementation: switch modes from HA and confirm the app shows
     the same mode; confirm the fan/swing dropdowns match the app's lists.
- **Observe:** spelling; each mode id vs the app's wording; whether the
  lists carry ids or plain names.
- **Record:** LC-R.5a-18's `**Result:**` bullet (`LIVE-CHECKS.md:853`) — the
  observed spelling and the id→mode mapping.
- **Unblocks:** WP-B.9's AC filter constant and mode table.

## LC-I.F8-1

<a id="lc-if8-1"></a>**Light controller `BRIGHTNESS` — does a `{pos}` write
at `masterValue` dim the whole controller.** Entry: `LIVE-CHECKS.md:1106`.
Owned by WP-B.6 (light). **Writes: yes (brightness — needs a B.6 build
behind its flag).** Until it passes the controller light ships `ONOFF` only.

- **Goal:** whether the Dimmer command `{pos}` at the master
  sub-control's address dims the whole controller (`light.md` §1.1) — a name
  reading, never observed.
- **Steps:**
  1. **[WRITE ON HARDWARE — moving the master dims every lit circuit; revert:
     restore the previous master level]** Pick a controller with a master; watch the circuit
     `position` states and `activeMoods` while you move the master in the
     Loxone app — note whether every lit circuit follows.
  2. **[WRITE ON HARDWARE — controller brightness writes from HA; revert:
     restore the level the controller was at]** Once B.6 offers the feature: from HA set the controller light to 40 %,
     then to 90 %, and read the circuit positions and the room.
- **Observe:** every circuit follows the requested level (each within its own
  limits); the controller light's reported brightness follows the master.
  Nothing moving while the reply is 200 = fail (`F#27`'s caveat).
- **Record:** LC-I.F8-1's `**Result:**` bullet (`LIVE-CHECKS.md:1130`).
- **Unblocks:** WP-B.6's brightness feature for controller lights.

## LC-I.F8-3

<a id="lc-if8-3"></a>**`TimedSwitch` turn-on per `isStairwayLs`, and the
refusal when the detail is missing.** Entry: `LIVE-CHECKS.md:1153`. Owned by
WP-B.14 (switch). **Writes: yes (timer blocks — needs a B.14 build).**

- **Goal:** which verb turns a timer block on (`pulse` for stairway, `on`
  for comfort — the document gives `pulse` the opposite meaning on the two
  kinds), and whether the refusal-without-`isStairwayLs` really sends
  nothing (`switch.md` §2).
- **Steps:**
  1. Read-only: note `deactivationDelay`, `deactivationDelayTotal` and
     `isStairwayLs` on one block of each kind in the app.
  2. **[WRITE ON HARDWARE — timer blocks turn on; revert: the stairwell
     countdown ends on its own; switch the comfort block off again (it stays
     permanently on until you do)]** With a B.14 build: turn on the stairwell block (expect the countdown to
     start or restart); turn on the comfort block (expect delay −1,
     permanently on); on a firmware that omits `isStairwayLs`, confirm HA
     refuses the turn-on with a named error and sends nothing.
- **Observe:** each branch behaves as promised; the refusal sends nothing
  (check the debug log for an empty command path).
- **Record:** LC-I.F8-3's `**Result:**` bullet (`LIVE-CHECKS.md:1180`).
- **Unblocks:** WP-B.14's switch command table — the legacy one-guessed-verb
  behaviour meant "off" on comfort blocks.

## LC-I.G11-2

<a id="lc-ig11-2"></a>**Climate heat/cool writes — `setOperatingMode/4`/`5`
vs `1`/`2`.** Entry: `LIVE-CHECKS.md:1215`. Owned by WP-B.9 (climate).
**Writes: yes (HVAC mode writes; return every controller to `auto` when
done).**

- **Goal:** the HA `heat`/`cool` write target: the spec sends manual codes
  `4`/`5`; the automatic heat-only/cool-only codes `1`/`2` would keep
  following the schedule — a write that silently does nothing until the next
  schedule event (`climate.md` §2).
- **Steps:**
  1. **[WRITE ON HARDWARE — setting heat from the app drives the real
     controller; revert: return it to `auto` afterwards]** Record `activeMode`/`currentMode` and the operating-mode
     state of one instance before, during and after setting heat once **from
     the Loxone app** (the app is the reference behaviour).
  2. **[WRITE ON HARDWARE — `heat` write from HA; revert: back to `auto`,
     which step 3 does]** From HA select `heat` on one heating-capable instance; compare reported
     operating mode and controller behaviour against the app pass.
  3. **[WRITE ON HARDWARE — `cool` write from HA; revert: return to `auto`,
     which the step itself does]** Repeat for `cool` on a cooling-capable instance; return to `auto` and
     confirm the schedule resumes.
- **Observe:** whether the HA write reproduces the app's observed code and
  behaviour; `auto` restores the schedule.
- **Record:** LC-I.G11-2's `**Result:**` bullet (`LIVE-CHECKS.md:1244`) with
  the codes the app and HA each produced.
- **Unblocks:** WP-B.9's one write table in `climate.md` §2.

---

# Part 2 — Non-blocking checks

## F#13

<a id="f13"></a>**Colour picker type mapping and default Kelvin.**
Entry: `LIVE-CHECKS.md:147`. Owned by WP-B.6. **Writes: yes (a light
turn-on).**

- **Goal:** whether integer `pickerType` values (0/1/2) must be mapped as
  well as the documented strings `Rgb`/`Lumitech`/`TunableWhite`, and whether
  4000 K is a sensible cold-start white (`light.md` §4).
- **Steps:** on a Miniserver that reports integer picker types, confirm each
  is created as the right entity class; on any picker — **[WRITE ON HARDWARE
  — a lamp turns on from cold; revert: turn it off / back to its previous
  state]** — turn it on from cold (no prior temperature).
- **Observe:** entity class per integer type; the resulting white — plausible
  warm-neutral, inside the block's range?
- **Record:** F#13's `**Result:**` bullet (`LIVE-CHECKS.md:168`).
- **Unblocks:** WP-B.6's ColorPickerV2 mapping and cold-start constant.

## F#14

<a id="f14"></a>**Media-player stop uses `pause`.** Entry:
`LIVE-CHECKS.md:170`. Owned by WP-B.21. **Writes: yes (audio).**

- **Goal:** whether the STOP feature keeps `pause` as its substitute or is
  dropped from the feature list (`media_player.md` §3).
- **Steps:** **[WRITE ON HARDWARE — playback pauses; revert: press play]**
  press stop on a media player entity during playback.
- **Observe:** playback stops, or only pauses where the user expects stop.
- **Record:** F#14's `**Result:**` bullet (`LIVE-CHECKS.md:181`).
- **Unblocks:** WP-B.21's STOP feature decision.

## F#16

<a id="f16"></a>**`InfoOnlyDigital` device-class inference table.** Entry:
`LIVE-CHECKS.md:183`. Owned by WP-B.13. **Writes: no** (inspection only).
Can also be done after implementation (sweep row #402).

- **Goal:** whether the keyword tables that class information-only digital
  controls match the labels LoxConfig authors actually use
  (`binary_sensor.md` §3).
- **Steps:** on a real Miniserver, inspect a few `InfoOnlyDigital` controls
  (their `details.text` and category name) and check the `device_class`
  their binary sensors end up with.
- **Observe:** class matches what a human would expect, or stays classless
  where nothing can reasonably be inferred. A labelled control classless —
  or classed wrongly — is a Fail.
- **Record:** F#16's `**Result:**` bullet (`LIVE-CHECKS.md:201`) with the
  offending label→class pairs.
- **Unblocks:** WP-B.13's two keyword tables; feeds regression row #402.

## F#17 sensor

<a id="f17-sensor"></a>**`Tracker` entries payload shape.** Entry:
`LIVE-CHECKS.md:203`. Owned by WP-B.11. **Writes: no.** Cite as the sensor
`F#17` (there are two `F#17` rows).

- **Goal:** how the tracker `entries` payload parses into the sensor's state
  and attributes (`sensor.md` §4, `event.md` §2). Non-scalar payloads are
  currently discarded.
- **Steps:** debug logging on; watch a `Tracker` control (e.g. the `sensors`
  tracker an `Alarm` exposes) while its tracked items change (drive them if
  they do not change on their own — **[WRITE ON HARDWARE — only in that it
  arms/unarms whatever feeds the tracker; revert: restore the previous
  state]**); compare the raw
  `entries` message with the sensor's `entries` attribute.
- **Observe:** whether the comma-joined state and `entries`/`count`
  attributes match the raw payload; note the payload's actual shape (array
  of strings vs objects vs numeric codes).
- **Record:** the sensor F#17's `**Result:**` bullet (`LIVE-CHECKS.md:222`)
  with one raw (masked) payload sample.
- **Unblocks:** WP-B.11's tracker-entries helper (and the event entity's
  line diffing).

## F#17 intercom

<a id="f17-intercom"></a>**Intercom outputs, doorbell and mute.** Entry:
`LIVE-CHECKS.md:224`. Owned by WP-B.15 (buttons) / WP-B.16 (doorbell event)
/ WP-B.14 (mute switch). **Writes: yes — includes a door strike: use one
short `pulse` on a door you can watch and re-lock; never hold a strike.**

- **Goal:** the intercom output buttons (`pulse`), the doorbell event
  (`bell` 0/1 edge, `event_type: ring`), the `Answer` button and the
  `IntercomV2` mute (`mute/1`/`mute/0`, state `muted`) — `button.md` §2,
  `event.md` §2/§4, `switch.md` §2.
- **Steps:**
  1. Read-only: debug logging on; compare the structure file's intercom
     `states`/`subControls` against the fixture entries.
  2. (a) **[WRITE ON HARDWARE — a door strike energises; self-reverting: one
     `pulse` releases and the strike re-locks on its own — never hold it
     on]** Press the door-opener button once and watch the door: it must
     release once and re-lock on its own; the log shows one `pulse` on the
     output's uuid.
  3. (b) **[WRITE ON HARDWARE — the bell rings; self-reverting; the reboot
     in this step is an owner-operated Miniserver restart that recovers by
     itself]** Ring the bell; check the `Doorbell` event entity gets a new
     timestamp with `event_type: ring` exactly once per ring, and that a
     Miniserver reboot or reconnect while the bell is idle fires nothing.
  4. (c) **[WRITE ON HARDWARE — rings the bell, then answers the call from
     HA; self-reverting: the call ends]** Press `Answer` while it rings; the bell stops.
  5. (d) **[WRITE ON HARDWARE — the intercom mutes; revert: toggle back]** On an `IntercomV2`, toggle `Mute`; the block's Qb output follows
     and the switch reflects `muted`.
  6. (e) On an install upgraded from the legacy 0.10.x: the old output
     switches are gone, the log has one WARNING per switch, the repair issue
     lists them.
- **Observe:** each of (a)–(e) as described; no `Message not handled`.
- **Record:** the intercom F#17's `**Result:**` bullet
  (`LIVE-CHECKS.md:257`), noting (a)–(e) individually.
- **Unblocks:** WP-B.15 / B.16 / B.14 intercom entities and regression row
  #466. A stuck `on` holds the door strike; a missed doorbell is invisible.

## F#18

<a id="f18"></a>**`UpDownDigital` rocker on-press semantics.** Entry:
`LIVE-CHECKS.md:259`. Owned by WP-B.15. **Writes: yes (rocker command on a
wired input).** Bundle with **LC-R.5a-9** (they say so themselves).

- **Goal:** whether a rocker-side button press latches (`<side>On`, needing a
  state and `<side>Off` to release) or is momentary and acceptable as-is
  (`button.md` §2; the command words themselves are LC-R.5a-9).
- **Steps:** **[WRITE ON HARDWARE — the rocker command drives whatever the
  input is wired to; revert: press the opposite button / release the latched
  side (`UpOff`) from the app if it stays engaged]** with a real `UpDownDigital` control driving something
  observable (a scene output is fine), press the `Up` button once and watch
  the target; decide whether the LoxConfig expects a latch (second press
  must then send `UpOff`) or momentary is fine.
- **Observe:** the wired direction moves for the expected amount of time and
  returns to rest; or the side stays latched with no HA-visible way to
  release it (Fail).
- **Record:** F#18's `**Result:**` bullet (`LIVE-CHECKS.md:279`).
- **Unblocks:** WP-B.15's button-entity state decision for rockers.

## F#19

<a id="f19"></a>**Meter-family register set.** Entry: `LIVE-CHECKS.md:281`.
Owned by WP-B.12. **Writes: no.**

- **Goal:** whether `EnergyManager`, `EnergyManager2`, `PowerUnit` and
  `Wallbox` advertise the same register states as the legacy `Meter`
  (`actual`/`total`/`totalNeg`/`storage` + format keys) (`sensor.md` §2).
  The legacy `Meter` itself is confirmed (Gen 1 baseline, Resolved).
- **Steps:** debug logging on; find a structure-file dump from a Miniserver
  that has any of the four controls and compare its `states`/`details`
  against the `Meter` table; watch how many sub-entities appear.
- **Observe:** registers appear as "Actual" / "Total" / "Total Neg" /
  "Level" with the right units and classes; missing registers (the failure
  mode is missing data, never a crash) mean different register names.
- **Record:** F#19's `**Result:**` bullet (`LIVE-CHECKS.md:302`) with the
  observed state names per control type.
- **Unblocks:** WP-B.12's register table, format keys and class map.

## F#21

<a id="f21"></a>**NfcCodeTouch `codeDate` format and auth-event trigger.**
Entry: `LIVE-CHECKS.md:304`. Owned by WP-B.16. **Writes: no** (you
authenticate at the reader with your usual tag/code — record nothing of the
credential itself).

- **Goal:** the `codeDate` wire format; what marks "an authentication
  happened" (currently a *change* of `codeDate`, which also fires once on
  (re)connect and misses same-granularity re-auths); the raw `deviceState`
  meaning (`sensor.md` §6, `event.md` §3).
- **Steps:** debug logging on; authenticate at the reader — **[WRITE ON
  HARDWARE — access is granted at the real reader; self-reverting: the auth
  event is momentary, nothing to undo; record nothing of the
  credential]** — watch the
  `codeDate` stream's raw value and the Code Date sensor; check the auth
  event payload in the log. Also note what happens on a reconnect's initial
  push.
- **Observe:** the parse yields the actual authentication instant; one event
  per authentication lands on the bus. Note the raw format exactly (epoch
  ms? ISO string?) — **do not record `lastcode`/`lasttag`/`events`/`lastid`
  values**.
- **Record:** F#21's `**Result:**` bullet (`LIVE-CHECKS.md:332`) with the
  format and the (re)connect behaviour.
- **Unblocks:** WP-B.16's code-date parser and event trigger.

## F#22

<a id="f22"></a>**LightsceneRGB colour authority, write commands and scene
shape.** Entry: `LIVE-CHECKS.md:334`. Owned by WP-B.6. **Writes: yes.** Run
**in the same session as LC-R.5a-6**; the 2026-09-10 attempt was
INCONCLUSIVE (two blocks had no scenes configured — see `LIVE-CHECKS.md:1584`).

- **Goal:** which colour source is authoritative (`red`/`green`/`blue`
  channels vs combined `color`), the channel/power command shapes
  (`red/<0-100>` …, `On`, `Off`), and the `sceneList`/`activeScene` shape
  (`light.md` §5, `select.md` §4).
- **Steps:** on a **configured** block: **[WRITE ON HARDWARE — the light
  turns on with an rgb colour and a scene is selected; revert: the step's own
  turn-off, plus recall the previously active scene afterwards]** turn on from HA with an rgb color,
  with a plain power on, then turn off; watch the debug log for outgoing
  commands and the Miniserver's reaction; if the installation has scenes,
  select one from the `Scene` select (appears only when `sceneList` is
  populated) and watch `activeScene`.
- **Observe:** the Miniserver executes; the channels (or `color` — whichever
  actually moves) follow; the scene select tracks the active scene.
- **Record:** F#22's `**Result:**` bullet (`LIVE-CHECKS.md:361`).
- **Unblocks:** WP-B.6's light/select helpers and the colour-authority
  choice.

## F#23

<a id="f23"></a>**`PresenceDetector` illuminance / noise sub-sensors.**
Entry: `LIVE-CHECKS.md:363`. Owned by WP-B.11. **Writes: no.**

- **Goal:** whether a presence detector publishes illuminance and noise at
  all (`sensor.md` §10) — the structure file says no; the keys exist only in
  a synthetic fixture.
- **Steps:** look at the `states` of a real `PresenceDetector` in a
  diagnostics/structure dump.
- **Observe:** neither `illuminance` nor `noise` key present (Pass → delete
  the sub-sensor path), or a firmware that does publish them (record the
  firmware version and the value format).
- **Record:** F#23's `**Result:**` bullet (`LIVE-CHECKS.md:379`).
- **Unblocks:** WP-B.11's presence-detector sub-sensor path.

## F#24

<a id="f24"></a>**`WindowMonitor` decoding.** Entry: `LIVE-CHECKS.md:381`.
Owned by WP-B.13. **Writes: yes (you operate windows/doors — use the Loxone
app, watch the physical result).**

- **Goal:** `windowStates` order vs `details.windows`, the single lock values
  `8`/`16`/`4`, skipping motorised entries in favour of the cover, and the
  lock entity appearing only after a lock bit is seen (`binary_sensor.md`
  §4).
- **Steps:** **[WRITE ON HARDWARE — windows and a door move; revert: the
  step ends with the window closed and the door locked — leave them
  that way]** open, tilt and close a window; unlock / open / lock a lockable
  door; while doing so watch the `raw_state` attribute and the three
  entities of the contact; compare with the Loxone app.
- **Observe:** `State` follows closed / tilted / open; the window binary
  sensor is on for tilted and open; `Lock` is on while unlocked or open.
- **Record:** F#24's `**Result:**` bullet (`LIVE-CHECKS.md:399`) with the raw
  values seen per physical state.
- **Unblocks:** WP-B.13's position parse and lock parse.

## F#25

<a id="f25"></a>**`TextState` icon payload.** Entry: `LIVE-CHECKS.md:401`.
Owned by WP-B.11. **Writes: yes (change a "Status" block's status).**

- **Goal:** how `iconAndColor` parses into an icon and a colour
  (`sensor.md` §3) — documented since 13.1, never observed live.
- **Steps:** **[WRITE ON HARDWARE — a status display changes; revert: set
  the status back]** change the status of a "Status" block and watch the icon and
  color attributes.
- **Observe:** both follow the Loxone app.
- **Record:** F#25's `**Result:**` bullet (`LIVE-CHECKS.md:413`) with one raw
  payload (icon path + colour string only).
- **Unblocks:** WP-B.11's icon parser.

## F#26

<a id="f26"></a>**`IRoomControllerV2` override reasons 9–20.** Entry:
`LIVE-CHECKS.md:415`. Owned by WP-B.9. **Writes: no from HA** — you force
reasons from the Loxone app.

- **Goal:** the override-reason code → label table for codes 9–20 (taken
  from upstream #530 without a cited source) (`sensor.md` §4).
- **Steps:** **[WRITE ON HARDWARE — room comfort is changed deliberately,
  from the app; revert: cancel the pause timer / bring the device back
  online]** watch the `Override Reason` sensor while forcing a reason the
  Loxone app names — e.g. start a pause timer, or take a room's device
  offline — and compare the app's wording with the sensor state.
- **Observe:** the slug matches the app's wording for each forced reason;
  note the code the sensor reported for each.
- **Record:** F#26's `**Result:**` bullet (`LIVE-CHECKS.md:430`) as a code →
  app-wording list.
- **Unblocks:** WP-B.9's one reason table.

## F#28

<a id="f28"></a>**Control locks (`jLocked`).** Entry: `LIVE-CHECKS.md:432`.
Owned by WP-B.29 (cross-platform). **Writes: yes (one switch).**

- **Goal:** the `jLocked` JSON parse and the generic entity's refusal for
  locked controls (`foundation.md` §5) — affects every platform's commands.
- **Steps:** **[WRITE ON HARDWARE — the switch is locked in the
  visualisation and an HA command is attempted (refusal is the expected
  outcome); revert: the step's own unlock, then switch the control back to
  its intended position if it moved]** lock a switch in the Loxone app (long press > lock, with a
  reason); watch its `locked` / `locked_by` / `lock_reason` attributes; try
  to switch it from Home Assistant; then unlock.
- **Observe:** attributes follow; the HA command fails with "locked by the
  Loxone visualisation: <reason>"; works again after unlocking. If the lock
  blocks a control the app can still switch, that is a Fail.
- **Record:** F#28's `**Result:**` bullet (`LIVE-CHECKS.md:448`).
- **Unblocks:** WP-B.29's lock refusal in the generic send path.

## F#29

<a id="f29"></a>**LightControllerV2 off moods, manual mode and plain
turn-on.** Entry: `LIVE-CHECKS.md:450`. Owned by WP-B.6. **Writes: yes (one
plain turn-on per controller).**

- **Goal:** the off-mood id set (777 = all on, 778 = off at the maintainer
  installation, but unverified as *commands*), that an empty `activeMoods`
  means manual mode, and what a plain `turn_on` does (`light.md` §2, §5, §6).
- **Steps:**
  1. **[WRITE ON HARDWARE — the app actions below (mood, off, circuit,
     master) move real lights; revert: restore the previous mood/positions,
     or let the moods stand]** Watch `activeMoods` and `activeMoodsNum` on one controller
     **with** a master and one **without** while: (a) selecting a mood in the
     Loxone app, (b) switching the controller off in the app, (c) changing
     one circuit directly, (d) moving the master. The HA light entity must
     match the real lamps at every step.
  2. Command step: **[WRITE ON HARDWARE — the plain turn-on plays a mood on
     the real lamps; revert: turn off / recall the previous mood]** from HA a **plain** `light.turn_on` (no brightness, no effect) on both controllers.
- **Observe:** off in the app reads `off` in HA (note the off id the app
  reports — if not 0 or 778, record it); manual mode follows circuits first;
  the plain turn-on plays mood 777 (bright) — judged by what the lamps do,
  never by the reply.
- **Record:** F#29's `**Result:**` bullet (`LIVE-CHECKS.md:487`) with the
  observed off id and the turn-on behaviour.
- **Unblocks:** WP-B.6's off-mood set, is-on rule and plain-turn-on command.

## F#30

<a id="f30"></a>**Colour temperature range from TWMin/TWMax and the
TunableWhite plain turn-on.** Entry: `LIVE-CHECKS.md:489`. Owned by WP-B.6.
**Writes: yes (a colour-temp set).**

- **Goal:** (a) whether the Miniserver honours a 2200 K ask when `TWMin`
  says so, (b) what a plain TunableWhite turn-on does (`setBrightness/<last
  level>`), (c) whether the clamped 4000 K fallback is a sensible cold-start
  (`light.md` §4).
- **Steps:** on the maintainer's house (sub-control lights enabled): **[WRITE
  ON HARDWARE — a lamp changes colour; revert: return it to its previous
  colour/scene]** from HA
  set one RGB picker to **2200 K** (`light.turn_on` with
  `color_temp_kelvin: 2200`) and read the control's `color` state back. The
  TunableWhite half **needs another installation** — the house has no
  TunableWhite picker.
- **Observe:** the light visibly goes warm white and `color` reads back
  `temp(<b>,2200)`; or it clamps to 2700 (record the real floor).
  TunableWhite half (elsewhere): plain turn-on restores the previous level —
  not full brightness, not dark.
- **Record:** F#30's `**Result:**` bullet (`LIVE-CHECKS.md:521`); keep the
  TunableWhite half marked open if not runnable.
- **Unblocks:** WP-B.6's range helper and TunableWhite turn-on plan.

## F#31

<a id="f31"></a>**TextInput value state and command encoding.** Entry:
`LIVE-CHECKS.md:524`. Owned by WP-B.29 (whoever ships text entities).
**Writes: yes (text writes to a virtual input).** Needs hardware: a
Miniserver with a virtual text input — the maintainer's house has none.

- **Goal:** whether the Miniserver URL-decodes the command path segment —
  i.e. whether a percent sign inside the value survives (`text.md` §3).
- **Steps:** **[WRITE ON HARDWARE — text writes to a virtual input, then a
  Loxone Config edit of the same block; revert: write the block's original
  text back (read it first)]** set the `text` entity once to `SET(Ap;Fav;4)` and once to
  `a/b?c#d e`; read the block's `text` state back (Loxone app or
  Visualizer). Then change the text in Loxone Config and watch the entity
  follow.
- **Observe:** the block holds both texts exactly as typed; or stores the
  percent-encoded form literally (the Fail branch here has a second step —
  **[WRITE ON HARDWARE — overwrites the same virtual input with a raw
  command; revert: leave the original text in it at the end]** — send a raw `/` and `#` through the raw-command service and read back —
  owner judgment which tool to use, the entry names the raw-command
  service).
- **Record:** F#31's `**Result:**` bullet (`LIVE-CHECKS.md:549`) with both
  stored values verbatim.
- **Unblocks:** the text platform's encoding rule.

## F#32

<a id="f32"></a>**Climate "Schedule" preset during an override.** Entry:
`LIVE-CHECKS.md:551`. Owned by WP-B.9. **Writes: yes (climate preset).**
Needs hardware: an `IRoomControllerV2` — none in the maintainer's house.

- **Goal:** which command the "Schedule" preset sends during an override
  (`stopOverride`) and outside one (`setOperatingMode/0`, which lifts a
  heat-only/cool-only restriction — never seen on hardware) (`climate.md` §1).
- **Steps:** **[WRITE ON HARDWARE — an override is started from the app and
  "Schedule" in HA ends it (room comfort changes); revert: re-apply the
  override if you want it]** start an override from the Loxone app, select "Schedule" in HA.
  **[WRITE ON HARDWARE — selecting "Schedule" while already automatic sends
  `setOperatingMode/0`, which lifts the heating-only restriction; revert: set
  the controller back to automatic heating only in the Loxone app]** Also read `operatingMode` before and after selecting "Schedule" while
  already automatic with heating only.
- **Observe:** the override ends and the operating mode is unchanged; note
  what `operatingMode` becomes in the already-automatic case (expected 0).
  If lifting a heat-only restriction is unacceptable in practice, say so —
  that changes the helper.
- **Record:** F#32's `**Result:**` bullet (`LIVE-CHECKS.md:575`).
- **Unblocks:** WP-B.9's Schedule-preset helper.

## F#33

<a id="f33"></a>**Secured alarm with a letter in the visualisation
password.** Entry: `LIVE-CHECKS.md:577`. Owned by WP-B.20. **Writes: yes
(alarm arm/disarm — use only a zone you can reset immediately; disarm
before you finish).** Needs hardware: a *secured* alarm — the maintainer's
house has none (`isSecured: false`), so this needs another Miniserver or one
temporarily secured alarm.

- **Goal:** the `alarm_code_format` option's default and what a secured
  alarm's code field accepts — the default text field must arm with a code
  containing letters; the numeric keypad cannot even enter one
  (`alarm_control_panel.md` §4).
- **Steps:** **[WRITE ON HARDWARE — project security settings change and a
  real alarm arms/disarms; revert: restore the original password and option,
  and disarm immediately after arming (section safety note)]** set a visualisation password with letters (on the test user);
  arm away from the card with the default option; switch the option to
  `number` and confirm the keypad appears and a digits-only password still
  works. On the house, only the negative half: the unsecured alarm keeps
  asking for no code.
- **Observe:** the text field arms with the letter code; disarm again
  immediately after.
- **Record:** F#33's `**Result:**` bullet (`LIVE-CHECKS.md:595`). Never
  record the password itself.
- **Unblocks:** WP-B.20's option default and regression row #413.

## F#34

<a id="f34"></a>**Gate `stop` stops a moving gate.** Entry:
`LIVE-CHECKS.md:597`. Owned by WP-B.8. **Writes: yes (gate — moving part;
keep it in sight).**

- **Goal:** whether a plain `stop` stops a moving Gate (it replaced an
  opposite-direction heuristic; never checked on hardware) (`cover.md` §3).
- **Steps:** First watch `position` and `active` on the gate from
  the state feed. **[WRITE ON HARDWARE — a gate starts moving and is stopped
  mid-run; clear the path, keep it in sight; revert: none needed — the gate
  stands where it stopped; open or close it fully afterwards]** Then start opening from the Loxone app, press Stop in Home
  Assistant while it moves, watch `position` and `active`.
- **Observe:** the gate stops between the end positions; `active` clears and
  `position` settles where you stopped it. A reversal or a run-on to the far
  end is a Fail (a 200 reply proves nothing).
- **Record:** F#34's `**Result:**` bullet (`LIVE-CHECKS.md:617`).
- **Unblocks:** WP-B.8's Gate stop command — needed before release for a
  moving part.

## LC-I.B1-1

<a id="lc-ib1-1"></a>**DHCP matcher for a Gen 1 Miniserver's OUI.** Entry:
`LIVE-CHECKS.md:619`. Owned by WP-B.1. **Writes: no.**

- **Goal:** whether Gen 1 units use OUI `EE:E0:00` besides `50:4F:94`; if
  so, DHCP discovery must match both (`manifest.json` `dhcp`).
- **Steps:** read the house Miniserver's MAC **prefix** (first three octets
  only) from the router's client list. Nothing else from the MAC enters the
  repo. No command is sent to the Miniserver.
- **Observe:** the prefix is `50:4F:94` (existing matcher stays) or
  `EE:E0:00` (add that matcher alongside `504F94*`).
- **Record:** LC-I.B1-1's `**Result:**` bullet (`LIVE-CHECKS.md:634`) with
  the three-octet prefix only.
- **Unblocks:** WP-B.1's DHCP matcher (missed discovery = hand-added entry,
  nothing else breaks).

## LC-R.5a-4

<a id="lc-r5a-4"></a>**Audio zone — power stream, `-1` sentinels, external
volume, `tts`.** Entry: `LIVE-CHECKS.md:855`. Owned by WP-B.21; answers part
of F#5 — bundle sessions. **Writes: yes (volume, one `tts`).**

- **Goal:** whether an external-volume zone rejects absolute
  `volume/{value}`, whether `tts/{text}` is wanted as an action, whether
  `pause`/`Pause` differ, and confirmation of `power` + the `-1` sentinel
  (`media_player.md` §playback state, §commands).
- **Steps:**
  1. Read-only: subscribe to one zone's stream with the player idle, playing
     and at minimum volume; write down the keys that appear and the
     volume-mode bitmask of each zone.
  2. **[WRITE ON HARDWARE — the zone powers on/off from the app; revert:
     leave it in its original power state]** Turn the zone on/off from the Loxone app and check which key changes.
  3. **[WRITE ON HARDWARE — an absolute volume write to an external-volume
     zone; revert: fix the volume from the app's stepper]** On an external-volume zone, set a volume from HA and see whether the
     app agrees.
  4. **[WRITE ON HARDWARE — one audible `tts` announcement; self-reverting:
     it ends; use a harmless sentence]** Send one `tts` text; confirm the announcement is audible and wanted.
- **Observe:** `power` exists and tracks the app; `-1` is the only sentinel;
  external-volume behaviour; `tts` effect.
- **Record:** LC-R.5a-4's `**Result:**` bullet (`LIVE-CHECKS.md:881`).
- **Unblocks:** WP-B.21's spec re-sync (volume mode, power source, actions).

## LC-R.5a-7

<a id="lc-r5a-7"></a>**Intercom snapshot URL and the doorbell alert image.**
Entry: `LIVE-CHECKS.md:883`. Owned by WP-B.22 (camera/image). **Writes: no**
(press the physical bell; fetch URLs in a browser).

- **Goal:** whether the rebuilt snapshot URL works unauthed or needs the
  visualisation credentials, whether it expires, and whether the alert
  image is JPEG/HEIC (`camera.md` §intercom, `image.md` §doorbell image).
- **Steps:**
  1. Take the URL from the alert push (no fresh push in the log? press the
     bell once — **[WRITE ON HARDWARE — it rings the real bell;
     self-reverting: the bell stops; answer or let it time out]**) and fetch it once in a browser on the
     LAN, with and without credentials; note the content type and any
     expiry.
  2. **[WRITE ON HARDWARE — it rings the real bell; self-reverting as in
     step 1]** Press the doorbell, then open the camera and the image entity in the HA
     dashboard.
- **Observe:** the camera streams; the image entity shows the snapshot;
  401 (needs auth) / 404 / expiry. **URLs may embed credentials — never
  paste a live URL into the repo; describe the auth behaviour instead.**
- **Record:** LC-R.5a-7's `**Result:**` bullet (`LIVE-CHECKS.md:904`) with
  auth/expiry/content-type findings only.
- **Unblocks:** WP-B.22's camera/image fetch strategy.

## LC-R.5a-8

<a id="lc-r5a-8"></a>**Mood identifiers — the id spelling inside the unique
id.** Entry: `LIVE-CHECKS.md:906`. Owned by WP-C.2 (takeover) / WP-B.7
(scene). **Writes: no.** The unique-id shape is frozen — this is a
measure-once observation.

- **Goal:** the exact spelling of a mood's identifier (`id` vs `uuid`,
  upper-case vs lower-case hex) on the owner's firmware, because the
  takeover must reproduce the legacy unique-id string character for
  character (`scene.md` §moods, `storage-layout.md` §frozen unique ids).
- **Steps:** list the moods from the structure file and print the exact id
  each mood carries. **Mask serials and names; keep/mask ids per the
  privacy rule — unique ids are uuids: hash them or keep the file private.**
- **Observe:** lower-case hex UUIDs as the spec assumes, or something else /
  firmware-dependent.
- **Record:** LC-R.5a-8's `**Result:**` bullet (`LIVE-CHECKS.md:926`) with
  the spelling pattern (e.g. "lower-case hex UUID, key `uuid`") rather than
  raw ids.
- **Unblocks:** WP-C.2's migration test pinning and WP-B.7's unique-id
  builder.

## LC-R.5a-10

<a id="lc-r5a-10"></a>**Classification — percent vs meter, severities,
message centre.** Entry: `LIVE-CHECKS.md:928`. Owned by WP-B.11 / WP-B.13.
**Writes: no from HA** (you trigger message-centre entries yourself).

- **Goal:** the numeric-classification rules (percent vs power vs energy;
  which register is which), the message-centre severity mapping and request
  verb, the raw `changed` counter format (Unix vs 2009-epoch milliseconds —
  one raw sample decides, following F#21), and whether the section holds one
  control per message category (`sensor.md` §classification,
  `binary_sensor.md` §message centre).
- **Steps:**
  1. Read-only: for each meter/percent control, record the state names,
     units and `details` the server pushes.
  2. **[WRITE ON HARDWARE — message injection; revert: resolve/clear the
     message in the app]** Trigger one warning and one error in the message centre; record the
     pushed payload keys, plus one raw `changed` value (before and after
     triggering).
  3. After implementation: compare each entity's device class and unit with
     the Loxone app's own label; confirm HA shows the warning and error at
     sensible severities.
- **Observe:** classification vs app labels; severity mapping 1:1; the
  `changed` value with the wall-clock time it was written (that pins the
  epoch).
- **Record:** LC-R.5a-10's `**Result:**` bullet (`LIVE-CHECKS.md:953`).
- **Unblocks:** WP-B.11/B.13's registry device-class/icon table; a wrong
  class breaks the energy dashboard.

## LC-R.5a-11

<a id="lc-r5a-11"></a>**Naming, model labels and enabled-by-default: the
bundle.** Entry: `LIVE-CHECKS.md:955`. Owned by WP-B.5 (every platform);
WP-C.1 decides the outcome. **Writes: no** — a review, not a measurement.
Needs a B.x build (the first entity list is the review artefact).

- **Goal:** whether the generated entity names, device model labels and the
  enabled-by-default set are what the owner would want (`foundation.md`
  §naming, §enabled by default).
- **Steps:** after the first build, read the entity list of a few
  representative rooms (cover, climate, sensor) and the device cards' model
  fields; note any name you would not write yourself.
- **Observe:** every entity recognisable in one read; the default-enabled
  set needs no disabling.
- **Record:** LC-R.5a-11's `**Result:**` bullet (`LIVE-CHECKS.md:978`) with
  the offending names list.
- **Unblocks:** WP-B.5's naming rule(s) and per-platform default flags;
  names are the part the owner reads daily.

## LC-R.5a-12

<a id="lc-r5a-12"></a>**Alarm state before the first report, and the code
prompt.** Entry: `LIVE-CHECKS.md:1051`. Owned by WP-B.20. **Writes: yes (arm
an alarm — only a zone you can disarm immediately; disarm when done).**

- **Goal:** the owner's tolerance for `unknown` on every restart/reconnect
  (never an assumed "disarmed"), and whether a non-secured alarm should ask
  for a code at all (`alarm_control_panel.md` §state, §code).
- **Steps:**
  1. Restart HA with debug logging; note how long the alarm entity stays
     `unknown` before the first status arrives.
  2. Watch the entity through a restart and a network blip.
  3. **[WRITE ON HARDWARE — security state: an alarm zone arms; revert: the
     step's own immediate disarm — use only a zone you can reset
     immediately]** Try to arm a non-secured alarm; is the prompt acceptable? Disarm
     immediately after.
- **Observe:** the `unknown` window's length; the prompt behaviour.
- **Record:** LC-R.5a-12's `**Result:**` bullet (`LIVE-CHECKS.md:1070`) with
  the measured window (seconds).
- **Unblocks:** WP-B.20's state policy and code-prompt rule.

## LC-R.5a-13

<a id="lc-r5a-13"></a>**Sun automation — what the state reports after
`shade`.** Entry: `LIVE-CHECKS.md:1027`. Owned by WP-B.17 (select) / WP-B.8
(cover). **Writes: yes (the `shade` one-shot moves a blind).**

- **Goal:** what the automation-state push actually says after a `shade`
  action (0? unchanged 1? a separate value?) — it decides whether the
  dropdown snaps back or looks stuck (`select.md` §sun automation,
  `cover.md` §one-shot actions).
- **Steps:** **[WRITE ON HARDWARE — the blind moves to the shade position;
  revert: move the blind back where it was from the app]** trigger the shade action from the Loxone app and watch the
  blind's automation state before, during and after the move. **[WRITE ON
  HARDWARE — the HA `Shade` one-shot moves the blind again; revert: choose
  your normal option (`Auto`/`Off`; restore the position if you want it
  back)]** Then choose
  `Shade` in HA and read the entity once the blind has stopped.
- **Observe:** the reported value; whether the option settles on `Off`/`Auto`
  without a timer.
- **Record:** LC-R.5a-13's `**Result:**` bullet (`LIVE-CHECKS.md:1049`).
- **Unblocks:** WP-B.17's option mapping (a cosmetic-vs-stuck call).

## LC-R.5a-14

<a id="lc-r5a-14"></a>**Weather — condition mapping, wind direction,
forecast cadence.** Entry: `LIVE-CHECKS.md:1003`. Owned by WP-B.23. **Writes:
no.**

- **Goal:** what the numeric `weatherType` ids mean, whether `windDirection`
  is degrees or a cardinal string, and whether hourly forecast entries are
  gapless (`weather.md` §units and condition).
- **Steps:**
  1. With debug logging for the library, let one weather update arrive;
     note the `weatherType` value, the `windDirection` value and the
     forecast timestamps; compare with the sky outside and the Loxone app's
     weather page.
  2. After implementation, watch the weather entity over a day; compare its
     condition, wind and precipitation with the app.
- **Observe:** each id → a condition the owner would have chosen; the wind
  value's form; entry gaps.
- **Record:** LC-R.5a-14's `**Result:**` bullet (`LIVE-CHECKS.md:1024`) as
  id → observed-condition pairs (id plus sky description, not screenshots).
- **Unblocks:** WP-B.23's condition table.

## LC-R.5a-15

<a id="lc-r5a-15"></a>**Climate fallback temperature span when the structure
file gives none.** Entry: `LIVE-CHECKS.md:980`. Owned by WP-B.9. **Writes:
yes (two setpoint attempts — the device is expected to clamp or refuse;
restore the setpoint after).**

- **Goal:** whether the owner's firmware reports temperature limits at all —
  if it does, the permissive 5–40 °C fallback never applies (`climate.md`
  §temperature range).
- **Steps:**
  1. Read-only: read one room controller's details and states; note whether
     any temperature limit or step appears; compare with the sliders Loxone
     Config and the app show for the same controller.
  2. **[WRITE ON HARDWARE — two setpoint attempts; the device is expected to
     clamp or refuse; revert: set the setpoint back to its previous
     value]** From HA try to set 5 °C and 40 °C; see whether the controller accepts,
     clamps or refuses.
- **Observe:** limits present in the structure file? What the app enforces
  when they are absent.
- **Record:** LC-R.5a-15's `**Result:**` bullet (`LIVE-CHECKS.md:1001`) with
  the enforced values.
- **Unblocks:** WP-B.9's fallback constant (narrow in one place or keep).

## LC-R.5a-16

<a id="lc-r5a-16"></a>**The JSON types states actually arrive in.** Entry:
`LIVE-CHECKS.md:1072`. Owned by WP-B.5 (entity base); every platform reads
through its decoder. **Writes: no** — pure observation.

- **Goal:** which raw JSON types and literal texts a digital or flag state
  really pushes per firmware (numbers? numeric strings? the words `on`/`off`?
  quoted booleans?) — the shared decoder's accepted set is designed, not
  measured (`foundation.md` §shared decoder, `binary_sensor.md` §on
  semantics).
- **Steps:** dump raw state messages with debug logging for a minute while
  the house runs; record the JSON type and literal value of every
  boolean-ish state of a few representative blocks: `InfoOnlyDigital`,
  `PresenceDetector`, `SmokeAlarm`, jalousie flags, the NFC `deviceState`.
  **NFC credential states stay redacted in the dump (AGENTS.md rule 2).**
- **Observe:** every observed value decodes as intended by the shared
  helper; anything it would silently treat as "no information" is a Fail.
- **Record:** LC-R.5a-16's `**Result:**` bullet (`LIVE-CHECKS.md:1096`) as a
  block → JSON type → literal table.
- **Unblocks:** WP-B.5's decoder word set (confirm or shrink) — one helper
  serves every platform.

## LC-I.F8-2

<a id="lc-if8-2"></a>**`activeMoods` ordering when several moods are
active.** Entry: `LIVE-CHECKS.md:1132`. Owned by WP-B.6. **Writes: no**
(you mix moods in the app).

- **Goal:** whether `activeMoods` has a stable order (activation order,
  mood-list order, or arbitrary) — it decides which name the effect dropdown
  shows (`light.md` §6).
- **Steps:** **[WRITE ON HARDWARE — activating the two moods in the app
  changes the lights; revert: recall the previously active mood]** on a controller whose app mixes two moods at once, watch the
  `activeMoods` array across the two activations and note whether the later
  mood lands first or last.
- **Observe:** stable, describable order (state it) or arbitrary (then the
  rule becomes lowest matching mood id).
- **Record:** LC-I.F8-2's `**Result:**` bullet (`LIVE-CHECKS.md:1150`).
- **Unblocks:** WP-B.6's effect-dropdown rule.

## LC-I.G11-1

<a id="lc-ig11-1"></a>**Economy offsets — the streamed sign.** Entry:
`LIVE-CHECKS.md:1186`. Owned by WP-B.9. **Writes: yes (an app-side offset
set — not an HVAC command from HA).**

- **Goal:** whether the *streamed* `absentMinOffset` / `absentMaxOffset`
  signs match the spec's deviation convention (`climate.md` §1.3). A
  firmware storing signed deviations would silently flip economy behaviour.
- **Steps:**
  1. Read-only: with an economy timer slot active, record
     `comfortTemperature`, `absentMinOffset`, `absentMaxOffset` and the
     reported target from the structure file and the pushed states.
  2. **[WRITE ON HARDWARE — an economy offset is set in the app (a project
     setting, not an HVAC command from HA); revert: restore the original
     offset value]** In the Loxone app set an economy offset to a clearly positive value and
     read back what the integration parses and re-renders.
- **Observe:** deviation direction matches on both offsets.
- **Record:** LC-I.G11-1's `**Result:**` bullet (`LIVE-CHECKS.md:1213`) with
  the observed triple (comfort, offset, target).
- **Unblocks:** WP-B.9's offset helper sign (and re-checks the write path
  against `number.md`).

## LC-I.F7-2

<a id="lc-if7-2"></a>**What does an installed legacy entity actually carry?
(registry dump).** Entry: `LIVE-CHECKS.md:1283`. Owned by WP-C.1 (fixtures)
/ WP-B.30 (parity data). **Writes: no** — a read-only export. **This entry
gates the whole parity chain — run it first among the takeover checks.**

- **Goal:** the parity oracle (`storage-layout.md` §3a, `foundation.md`
  §1.4): per-format device class, state class, units, display precision,
  enabled-by-default, the metering-keyword behaviour as installed,
  `totalNeg`/`storage` registers, sub-reading classes, whether intercom
  outputs exist as `switch` anywhere, and whether area names come from
  Loxone rooms.
- **Steps:**
  1. On an install still running the legacy integration, export the entity
     and device registries (`.storage` snapshot or the registry API —
     read-only, nothing written).
  2. For every frozen unique-id shape record: domain,
     `unit_of_measurement`, `device_class`, `state_class`,
     `suggested_display_precision`, enabled state, and per device the area
     name and identifier set.
  3. **Mask before saving:** real serials, MACs, IPs, host and project
     names, user names and every NFC state; keep unique ids, domains, units
     and classes. Unique ids are uuids — publish a hash or keep the file
     private; never paste it into an issue or the repo.
- **Observe:** §3a's rows vs the export; each difference is a documented
  parity rule.
- **Record:** LC-I.F7-2's `**Result:**` bullet (`LIVE-CHECKS.md:1310`)
  summarising the differences; the export itself feeds
  `entity_contract.json` (keep it private/hashed).
- **Unblocks:** WP-C.1 fixtures and WP-B.30 parity data — the 1.0 parity
  gate.

## LC-I.F7-3

<a id="lc-if7-3"></a>**One real `loxone_event` / `loxone_nfc_auth`
payload.** Entry: `LIVE-CHECKS.md:1312`. Owned by WP-C.6 (compatibility
shims). **Writes: no** (fire a state change and authenticate at a reader —
physically/legacy-side, no HA command).

- **Goal:** the payload keys C.6 must reproduce (`services-and-events.md`
  §2), whether an envelope-level keepalive-ish key is present, whether
  weather/daytimer pushes appear there, and (K-14) whether the shim's
  `entry_id` is the legacy entry id.
- **Steps:** on an install running the legacy integration, **[WRITE ON
  HARDWARE — a state change is fired physically/legacy-side and an NFC
  authentication grants access at a real reader — no HA command; the auth
  event is self-reverting; switch the state change back]** fire a state
  change and an NFC authentication while an automation traces the two event
  types; save one sample of each payload. **Redact after capture:** every
  NFC credential state, user names and non-label text-state content; keep
  key names and value *types*.
- **Observe:** samples vs §2's tables, key for key.
- **Record:** LC-I.F7-3's `**Result:**` bullet (`LIVE-CHECKS.md:1339`) with
  the key/type list only.
- **Unblocks:** WP-C.6's shims — an automation that silently stops receiving
  a key is the takeover failure users feel.

## LC-I.F9-1

<a id="lc-if9-1"></a>**Audio zone volume scale and `maxVolume`.** Entry:
`LIVE-CHECKS.md:1341`. Owned by WP-B.21. **Writes: yes (volume).**

- **Goal:** whether pushed `volume` and `volume/{v}` share one 0–100 scale
  and `maxVolume` (16.1+) is *not* a rescaling ceiling (`media_player.md`
  §4).
- **Steps:** **[WRITE ON HARDWARE — full-volume writes to a real zone, from
  the app and from HA; revert: restore the zone's previous volume]** set a zone whose `maxVolume` is below 100 to full volume from
  the Loxone app and from Home Assistant; watch the `volume` stream and the
  outgoing command.
- **Observe:** the same number round-trips and the app agrees with the card;
  or the zone caps/rescales/ignores.
- **Record:** LC-I.F9-1's `**Result:**` bullet (`LIVE-CHECKS.md:1353`).
- **Unblocks:** WP-B.21's one volume-mapping helper.

## LC-I.F9-2

<a id="lc-if9-2"></a>**NFC reader `deviceState` bitmap in practice.** Entry:
`LIVE-CHECKS.md:1355`. Owned by WP-B.11. **Writes: no from HA** (a reader
reboot and a Config change are yours to do).

- **Goal:** which bits a real reader ever sets and how often the state is
  pushed — decides `sensor.md` §6's shape (`sensor.md` §6).
- **Steps:** **[WRITE ON HARDWARE — a reader reboot and disabling the NFC
  part in Config; revert: re-enable the NFC part and leave the reader
  online]** watch the raw `deviceState` across a reader reboot and after
  disabling the NFC part in Config.
- **Observe:** only the offline bit moves in normal life (→ online/offline +
  flags attribute), or other bits carry the useful signal (→ flag sensor).
- **Record:** LC-I.F9-2's `**Result:**` bullet (`LIVE-CHECKS.md:1366`) with
  the values seen per situation.
- **Unblocks:** WP-B.11's NFC device-state sensor shape.

## LC-I.F9-3

<a id="lc-if9-3"></a>**EnergyFlowMonitor — which nodes carry their own
state.** Entry: `LIVE-CHECKS.md:1369`. Owned by WP-B.12. **Writes: no.**

- **Goal:** whether a per-node actual-power sensor is buildable at all
  (`sensor.md` §2.6).
- **Steps:** dump one EFM block's `details.nodes` from a live structure
  file and list the nodes that have `actualEfmState`.
- **Observe:** root nodes carry it with a power format (row becomes real),
  or nothing does (per-node sensor stays out of 1.0).
- **Record:** LC-I.F9-3's `**Result:**` bullet (`LIVE-CHECKS.md:1380`).
- **Unblocks:** WP-B.12's EFM row decision.

## LC-I.F9-4

<a id="lc-if9-4"></a>**Smoke detector — when the cause bitmask arrives.**
Entry: `LIVE-CHECKS.md:1382`. Owned by WP-B.13. **Writes: no from HA** (a
detector self-test is your judgment call; never test real smoke).

- **Goal:** whether `alarmCause` is pushed while idle (cause sensors from
  setup) or only with an alarm (entity appears on the first bit)
  (`binary_sensor.md` §3).
- **Steps:** with debug logging, watch one detector block at idle, during a
  test alarm (**[WRITE ON HARDWARE — the self-test sounds a real detector;
  your judgment call; self-reverting: leave the test/service mode and it goes
  silent; never test real smoke]**) and after leaving service mode.
- **Observe:** arrival timing of `alarmCause`; whether two bits ever arrive
  together.
- **Record:** LC-I.F9-4's `**Result:**` bullet (`LIVE-CHECKS.md:1393`).
- **Unblocks:** WP-B.13's cause-sensor creation rule.

## LC-I.F9-5

<a id="lc-if9-5"></a>**Ventilation — the states a Gen-2 block pushes.**
Entry: `LIVE-CHECKS.md:1395`. Owned by WP-B.11 / WP-B.13. **Writes: no.**

- **Goal:** which of `presence`, `airQualityIndoor`, `humidityIndoor` and
  the two limit states a real Gen-2 block pushes, and whether
  `airQualityIndoor` is ppm on every project (`sensor.md` §2.8,
  `binary_sensor.md` §2).
- **Steps:** dump one `Ventilation` block's `states` map and watch which
  uuids are pushed over an hour of normal operation.
- **Observe:** documented uuids arrive (rows live) or only speed/mode
  (rows stay specced, `airQualityIndoor` loses its class if not ppm).
- **Record:** LC-I.F9-5's `**Result:**` bullet (`LIVE-CHECKS.md:1410`).
- **Unblocks:** WP-B.11/B.13's ventilation rows.

## LC-I.F9-6

<a id="lc-if9-6"></a>**Energy prices — what a price format carries.**
Entry: `LIVE-CHECKS.md:1412`. Owned by WP-B.12. **Writes: no.**

- **Goal:** whether real `details.format` strings for `pricePerkWh`,
  `pricePerHour` and a `SpotPriceOptimizer` carry a bare currency token or
  only a rate, and whether the detail is present at all (`sensor.md` §2.5).
- **Steps:** dump the `details.format` of every price-bearing control in a
  live structure file.
- **Observe:** a bare currency token appears (`monetary` + `total` for
  those), or only rates / no format detail (§2.5 stands).
- **Record:** LC-I.F9-6's `**Result:**` bullet (`LIVE-CHECKS.md:1424`) with
  the format strings seen.
- **Unblocks:** WP-B.12's price-sensor class decision.

## LC-I.G10-1

<a id="lc-ig10-1"></a>**Repairs token rights — a decodable
user-rights source?** Entry: `LIVE-CHECKS.md:1426`. Owned by WP-B.29,
**gated: run only after CG-F12-4 (`token_rights`) lands in the library.**
**Writes: no** (the entry says explicitly: do not send commands that change
anything).

- **Goal:** whether a named mapping from token-rights parts to user-facing
  rights exists — decides if the `user_rights` repair key ships
  (`services-and-events.md` §4).
- **Steps:** after the gate lifts, read `session.token_rights` on a
  visualisation user with deliberately limited rights and compare against
  what that user may operate in Loxone Config.
- **Observe:** a stable structure a mapping can sit on, or raw text (then
  the key is dropped and rights stay in diagnostics).
- **Record:** LC-I.G10-1's `**Result:**` bullet (`LIVE-CHECKS.md:1447`)
  describing the structure — never paste a token or rights string.
- **Unblocks:** WP-B.29's `user_rights` repair key (after CG-F12-4).

---

# Part 3 — Regression sweep (observation-only)

Run against a release candidate; each row confirms a user-visible symptom is
fixed (`LIVE-CHECKS.md:1451–1469`). No new commands beyond the named
scenarios; the connection rows depend on `aioloxone` transport behaviour.

## #475

<a id="s475"></a>**Miniserver restart — honest recovery.** Entry row:
`LIVE-CHECKS.md:1458`.

- **Goal:** after a Miniserver restart, entities go `unavailable` then
  return to their true state, never flicking through a wrong one.
- **Steps:** **[WRITE ON HARDWARE — the Miniserver restarts and everything
  on it drops; self-reverting: it finishes booting]** reboot the Miniserver (the Loxone app can do it,
  `LIVE-CHECKS.md:1468–1469`); watch the entity states through the outage.
- **Observe:** `unavailable` → true state; no intermediate wrong value.
- **Record:** one dated line under the Regression sweep table (or the
  release notes) naming the observed recovery.
- **Unblocks:** release confidence for #475; pairs with #486 below.

## #491

<a id="s491"></a>**Two Miniservers stay isolated.** Entry row:
`LIVE-CHECKS.md:1459`. Needs two Miniservers configured.

- **Goal:** commands reach only the intended one; reloading one entry leaves
  the other's entities alone.
- **Steps:** **[WRITE ON HARDWARE — one command to a device on each
  Miniserver, plus a config-entry reload in HA; revert: return each device to
  its previous state afterwards]** with both entries loaded, send one command to a device on each
  and confirm only the target reacts; reload one config entry; check the
  other's entities are untouched (states, availability).
- **Observe:** no cross-talk, no reload-side churn.
- **Record:** dated line under the sweep table.
- **Unblocks:** release confidence for #491.

## #514

<a id="s514"></a>**Token expiry without a traceback.** Entry row:
`LIVE-CHECKS.md:1460`.

- **Goal:** an expected token expiry produces no ERROR-level traceback.
- **Steps:** let a token expire as it normally would; read the HA log
  around the expiry. (Owner judgment on how to stage the expiry — whatever
  path normally triggers it; do not delete other integrations' storage.)
- **Observe:** reauth/repair surfaces instead; no ERROR traceback.
- **Record:** dated line under the sweep table.
- **Unblocks:** release confidence for #514.

## #486 / #457 / #487

<a id="s486"></a>**Connection survives a Miniserver reboot.** Entry row:
`LIVE-CHECKS.md:1461`.

- **Goal:** the connection survives a Miniserver reboot without a Home
  Assistant restart.
- **Steps:** **[WRITE ON HARDWARE — the Miniserver restarts; self-reverting:
  it finishes booting]** reboot the Miniserver from the Loxone app and watch Home
  Assistant recover on its own (the same run exercises #475).
- **Observe:** entities become available again without touching HA; note one
  availability-loss/recovery log pair at info, nothing spammier.
- **Record:** dated line under the sweep table.
- **Unblocks:** release confidence for #486/#457/#487.

## #413

<a id="s413"></a>**Secured alarm code input.** Entry row:
`LIVE-CHECKS.md:1462`. Tied to F#33 (run that first if its gate has lifted).

- **Goal:** a secured alarm shows the code input the `alarm_code_format`
  option names — text field (default) or numeric PIN pad (`number`) — and
  arms with a lettered password through the field.
- **Steps:** per F#33's safety note (a zone you can reset; disarm after):
  **[WRITE ON HARDWARE — the alarm arms with each password form; revert: the
  step's own disarm after each arm, plus restore the option afterwards]** flip the option, check the card's input, arm with each password form.
- **Observe:** input matches the option; lettered password arms through the
  text field.
- **Record:** dated line under the sweep table + F#33's result.
- **Unblocks:** release confidence for #413.

## #501

<a id="s501"></a>**`Window` without `targetPosition`.** Entry row:
`LIVE-CHECKS.md:1463`.

- **Goal:** a Window control without `targetPosition` sets up and reports
  position.
- **Steps:** on an install that has such a Window: confirm the entity is
  created and its position/state reads sensibly.
- **Observe:** setup without errors; position reported.
- **Record:** dated line under the sweep table.
- **Unblocks:** release confidence for #501.

## #512

<a id="s512"></a>**RGB light on with brightness in one call.** Entry row:
`LIVE-CHECKS.md:1464`.

- **Goal:** an RGB light can be turned on with brightness in one call.
- **Steps:** **[WRITE ON HARDWARE — a light turns on with colour and
  brightness; revert: turn it off / back to its previous state]** from HA dev-tools call `light.turn_on` with an rgb color and a
  brightness in a single call; watch the light.
- **Observe:** the light comes on at the asked brightness (read the state
  back — `Code 200` caveat).
- **Record:** dated line under the sweep table.
- **Unblocks:** release confidence for #512.

## #402

<a id="s402"></a>**Sensible sensor device classes.** Entry row:
`LIVE-CHECKS.md:1465`. Tied to F#16.

- **Goal:** sensors carry sensible device classes.
- **Steps:** the F#16 inspection, done against the new build: spot-check a
  representative set of `InfoOnlyDigital` sensors' classes vs their labels.
- **Observe:** sensible classes or deliberate classlessness.
- **Record:** dated line under the sweep table + F#16's result.
- **Unblocks:** release confidence for #402.

## #466

<a id="s466"></a>**`IntercomV2` entity set.** Entry row:
`LIVE-CHECKS.md:1466`. Tied to the F#17 intercom check.

- **Goal:** an `IntercomV2` creates its output buttons (e.g. a door lock),
  `Answer`, `Doorbell` and `Mute` on the intercom's device.
- **Steps:** the F#17 intercom (a)–(e) pass against the new build; here just
  confirm the full entity set exists on the right device.
- **Observe:** all four entity groups present; behaviour per F#17.
- **Record:** dated line under the sweep table + F#17 intercom's result.
- **Unblocks:** release confidence for #466.

---

# Appendix — closed: do not run

- **LC-R.5a-17** (valve irrigation zone numbering, `LIVE-CHECKS.md:793`) —
  **retired** (2026-11-03, WP-G.11, owner default O3). The question lives
  only in the library ledger as `LC-F.12-1`; the test plan transfers
  unchanged — run it there, not here.
- **LC-I.F7-1** (analog −1 sentinel, `LIVE-CHECKS.md:1273`) — **retired**
  (2026-11-03, finding K-8) in favour of library `LC-F.10-4`; the integration
  decoder keeps no −1 marker. Do not run it.
- Settled hardware runs, kept for their evidence — nothing to re-run:
  **F#1** alarm arm-home/away (CONFIRMED 2026-09-13,
  `LIVE-CHECKS.md:1538`), **F#2** ventilation `setMode` does nothing
  (CONFIRMED 2026-09-13, `LIVE-CHECKS.md:1500`), **F#3** ventilation speed
  is a timed override (CONFIRMED 2026-09-13, `LIVE-CHECKS.md:1525`),
  **F#27** command casing case-insensitive + the `Code 200` caveat
  (CONFIRMED 2026-10-18, `LIVE-CHECKS.md:1475`), **Gen 1 baseline sweep**
  fw 17.2.8.28 (CONFIRMED 2026-09-10, `LIVE-CHECKS.md:1561`).
- **F#22** is *not* closed — its 2026-09-10 INCONCLUSIVE attempt
  (`LIVE-CHECKS.md:1584`) is evidence for the open section above, which is
  where it is re-attempted (with LC-R.5a-6).
- Not ported by design (belong to `aioloxone`'s own ledger): protocol checks
  `F#8`–`F#12`, `F#15`, `F#20`, and the library's own `LC-F.7-*` / `LC-F.8-1`
  / `LC-F.9-1` entries (different meanings than this repository's `LC-I.*`).
