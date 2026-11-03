# WP-F.9 — spec: sensor, binary_sensor, event, alarm, media_player, camera, image, weather

Branch `wp/F.9-spec-platforms-readings`, off `main` at `1a02973` (the WP-F.4
review commit). Spec-team package: **only** the eight files named in the title
were written. No code, no `LIVE-CHECKS.md`, no prompt card, no protected file,
no owner patch. Nothing was pushed, tagged or published; no Miniserver or Home
Assistant was contacted; nothing here carries a secret, serial, host or house
name.

| | |
|---|---|
| Branch | `wp/F.9-spec-platforms-readings`, 10 commits `7ba5535`…`e118af1` (2026-11-03) |
| Files | `docs/spec/entities/{sensor,binary_sensor,event,alarm_control_panel,media_player,camera,image,weather}.md` — 8, exactly the scoped set |
| Diff | 1688 insertions, 771 deletions; `git diff --stat main...HEAD` (three-dot, from the `1a02973` branch point) names nothing else |
| Read, not written | F.7's four files (`foundation.md`, `storage-layout.md` §3/§3a, `services-and-events.md`) and `WP-F.7.md` — read off `wp/F.7-spec-foundation`, **since merged into `main` at `edb5ff2`**, so the ids below are checked against `main`; library `main` = `cdcfdce` when read, `9a9955c` at re-verification (every `LIB …` name re-checked there, §11.3); `F.8`'s files untouched |
| Verification | all four commands green, re-run end-to-end in this worktree on 2026-11-03 — see §10 |

## 1. Finding → section

| Finding | Fixed in | What the rule now says |
|---|---|---|
| E-75 blocking | `sensor.md` §2 preamble, §2.1–§2.6 | The register table belongs to `Meter` alone (the library's register loop finds nothing on the other four, [O] field-run). One table per type: `Meter` (with period totals), `EnergyManager`/`EnergyManager2`, `PowerUnit`, `Wallbox2`, `EnergyFlowMonitor`. §2.6 lists the ids the shared loop invented as takeover **declared exceptions** (`tests/parity/declared_exceptions/sensor_energy.yaml`). |
| E-76 blocking | `sensor.md` §2.2 | One storage model: `storage_percent(raw, storageMax)` → percent, `battery` + `measurement`, unit `%`, unclamped; no `storageMax` → raw value, no class; never `energy`, never a total. Marked **takeover-visible** (owner Q1). |
| E-77 blocking | `sensor.md` §6, `event.md` §2–§3 | The access event follows `historyDate` only; `codeDate` = "codes last changed", and its name/translation says so. |
| E-78 major | `sensor.md` §1 (class table + HA veto), §1.1, §1.2, §2.1 | No energy/water row with `measurement` (HA's `DEVICE_CLASS_STATE_CLASSES` allows only `total`/`total_increasing` for energy, water, gas, volume); period-total rows added (`total_increasing`, disabled by default); unit-normalisation table `l`→`L`, `m3`→`m³`, `l/h`→`L/h`, `m3/h`→`m³/h`, … ; an unknown token gets no unit **and** no device class. |
| E-79 major | `sensor.md` §2.3–§2.5, §2.6 | Rows for every EM2 / PowerUnit / Wallbox2 state B.12 builds (class, unit, state class, sign, sentinel); `supplyTimeRemaining` is a **timestamp** whose 0 means unknown; prices get no `monetary` class (HA allows only `total` there, and a Loxone price unit is a rate); EFM per-node actual is conditional, EFM totals and B.12's `Pre`/`Pri`/`CO2` list are **not in 1.0** [D absence]. |
| E-80 major | `sensor.md` §4, `event.md` §2 | The tracker payload is the library's pipe form, `\x14` marking a newline inside an entry [D]; the JSON-array reading is labelled tolerated [X], not the shape; an unreadable payload is *no information*, an empty one is the empty list. |
| E-81 major | `event.md` §1 (`event_types` column), §3 | Types enumerated per row; **no `description` field anywhere** (the library drops it: it can echo a code, PS-27); unknown type id → generic `access` and never granted, aligned with `LIB access` ("never assume permission"); the user comes from the **history entry**, `lastuser` is explicitly not a substitute; **one `history` request per `historyDate` change** through `command()` → `CommandResult.value`. |
| E-82 major | `alarm_control_panel.md` §4 | `code_arm_required`/`code_format` come from `isSecured` (library `requires_code`); reading the `securedDetails` flag instead is named as the failure it is. |
| E-83 major | `alarm_control_panel.md` §3 | `quit` is an **acknowledge button** on the alarm device (`<uuidAction>/quit`, F.7-registered, B.15 builds it); the panel never sends `quit` and advertises no acknowledge capability; `alarm_trigger` stays unadvertised with the reason. |
| E-84 major | `media_player.md` §2, §4 | The unavailable-time reason moves to two diagnostic enum sensors (HA does not show attributes of a greyed entity); one volume rule — `round(ha × 100)` out, `raw ÷ 100` in, `maxVolume` not a ceiling — with `LC-F.9-1`. |
| E-85 major | `weather.md` §2–§4 | Forecast precipitation is **mm per entry** (`UnitOfPrecipitationDepth`, 1 l/m² = 1 mm over the entry's hour) and current conditions carry none (HA's weather precipitation is an amount, not a rate); forecast `datetime` from the library's one helper, epoch open under `LC-A.12-5`; `WeatherEvent.last_update` used as given; current conditions = first `actual` entry; the entity has a `translation_key` name; cross-references fixed (`foundation.md` §6 / `sensor.md` §1.1, and no phantom solar-radiation sensor). |
| E-86 major | `camera.md` §1, §3, §4 | No `CameraEntityFeature.STREAM`, no `stream_source`; MJPEG through a proxied camera view, stills through `async_camera_image` in a documented two-step order plus one bounded first-frame case; secured details **dropped at disconnect, re-fetched on reconnect** (the contract's own `secured_details` rule); the `/jpg/image.jpg` fallback is removed with the reason. |
| E-87 major | `image.md` §3, §2a | The bytes come from the contract file read aioloxone `WP-F.12` adds (`fetch_file(path) -> (bytes, content_type)`); **until it merges the goal is blocked** rather than hand-rolled (`AGENTS.md` rule 3); the stamp's time-zone source is named as open ([I] `LC-R.5a-7`, the library keeps raw stamps) so `image_last_updated` is the observation time and the raw stamp is an attribute. |
| E-88 major | `binary_sensor.md` §3 | Cause sensors specified: `<uuidAction>-cause_<name>`, one per reported bit, classes `smoke` / `moisture` / `heat` / **`problem`** (arc fault is `problem`, not `power`, in both tables), diagnostic and disabled by default; `<name>` frozen to the library's `SmokeCause` values; the `-locked` diagnostic sensor is **dropped** with its reason. |
| E-89 major | `sensor.md` §7, `event.md` §3 | Entries come from `command()` and `CommandResult.value` (library `MESSAGE_CENTER_GET_ENTRIES_COMMAND`); the "whole message" wording is gone; `changed`'s base, the entry fields and the severity buckets are retagged [X]/[I] onto library `LC-A.12-9`, and `F#21` is cited as the **open** check it is. |
| E-90 minor | `media_player.md` §2–§3; `alarm_control_panel.md` §2, §4, §5; `event.md` §4, §6; `camera.md` §5; `sensor.md` §6; `weather.md` §1, §3; every file's evidence table | `F#5`–`F#7`, `F#14`, `F#17`, `F#33` cited as open; the media command table trimmed to the library's builders with the fiction list pinned as a negative rule; reported `0` renders as `idle`; `ARMING` matches B.20's `armedAt` reading and `pending` is refused with the documented reason; NFC `deviceState` is a **bitmap** (offline + flags) while the intercom's stays a **code table**, and the two are explicitly not one decoder; the weather entity is named; the duplicated `F#17` is flagged (§6). |
| E-19 (this package's half) | `binary_sensor.md` §1, §3; `sensor.md` §8.1 | Rows added for the ventilation presence sensor (state-uuid id, no suffix), `-cause_<name>`, the value-link and the health diagnostics; `-locked` **dropped**; the occupancy move **refused**. |
| E-68 | `sensor.md` §2.8, §5 | Ventilation readings get their own rows on state-uuid ids, on the parent's device; the `alarm/level` name in `fan.md` is named as not a library state (documented: `controlInfo`) and handed to F.8/F.10. |
| E-18, E-26 (cross-check) | `image.md` §1, `event.md` §1, `sensor.md` §7, §8 | One id per entity (`-last-visitor`, `/bell`), no third spelling; the notifications **sensor continues**, is built by B.11, adopted by C.3 and never re-paired with the event entity. |

## 2. Ids for F.7 (confirmed, added, dropped)

**Confirmed** — registered by F.7, now with a spec row behind each, no new
spelling: `<uuidAction>-cause_<name>` (with `<name>` frozen to `smoke`, `water`,
`temperature`, `arc_fault`); `<uuidAction>-link_<subentry-id>`; `<serial>-health_<key>`
(only the library's **known** `SysInfo` keys get an entity — unknown children
stay in diagnostics, `LC-A.12-6`); `<uuidAction>-unsupported`;
`<uuidAction>/quit`; `<uuidAction>-camera`, `<uuidAction>-last-visitor`;
`<uuidAction>/access`, `/press`, `/entries`, `/level`;
`<serial>-loxone_notifications`, `<serial>-loxone_weather`.

**Added by this package** (F.7's new-id table must gain these two rows; both are
marked as new ids in `media_player.md` §2):

| Id | Entity | Built by |
|---|---|---|
| `<uuidAction>-server_state` | audio-zone server-connection diagnostic sensor (enum, enabled) | B.21 |
| `<uuidAction>-client_state` | audio-zone client-connection diagnostic sensor (enum, enabled) | B.21 |

**Dropped** (F.7's row deleted at the F.10 alignment; the entity must not be
built): `<uuidAction>-locked`. `foundation.md` §5 already carries `locked`,
`locked_by` and `lock_reason` on every entity — including *who* holds the lock —
and a second lock-flavoured binary sensor in this platform would sit beside the
window contact's `-lock` sensor (on = unlocked) with the opposite polarity
convention. The decision, the alternative and the path back are in
`binary_sensor.md` §3.

No frozen (takeover) shape was touched. `binary_sensor.md` §1's inventory now
spells the contact ids as `<contact uuid>-window` / `-state` / `-lock`
(F.7's hand-off item 1, E-16), and `sensor.md` §4's position sensor with it.

## 3. Takeover-visible changes for `storage-layout.md` §3a

Owner decision Q5 stands: a moved entity keeps its legacy unit/class/state class
unless its `declared_exceptions` entry exists.

| Change | Shape | Legacy value | Wanted | Exception entry |
|---|---|---|---|---|
| Storage `Level` model (E-76, Q1) | `<state uuid>` register `storage` | `energy` + `measurement` (a combination HA refuses) | `battery` + `measurement`, `%`, `raw / storageMax` | **new**: `sensor.storage_level_model` |
| `sensor.md` §1.2 keyword list | `<uuidAction>` analog, energy/volume formats | whatever the install stored | same intent, this list | `sensor.reset_counter_state_class` (already listed) |
| `binary_sensor.md` §3 wording table | `<uuidAction>` digital status input | legacy keyword list | this table | `binary_sensor.info_only_inference` (already listed) |
| Presence → occupancy | `<uuidAction>` presence detector | `presence` | **refused** — `binary_sensor.md` §3 says so, so §3a's row has no spec behind it and dies | `binary_sensor.presence_to_occupancy` → delete |
| `TextInput` loses its duplicate sensor | `<uuidAction>` text input | possibly a `sensor` + `text` pair (unrecorded) | `text` only | "not continued" list, decided by `LC-F.7-2` |
| Energy-family phantom registers | `<state uuid>` `actual`/`total`/`totalNeg`/`storage` on EM/EM2/PowerUnit/Wallbox | entities whose streams never exist | not adopted, listed as not continued | `sensor_energy.yaml` under `tests/parity/declared_exceptions/`, ids written by B.12 with the v17 section per id |

`LC-F.7-2` (F.7's registry dump) decides the last two rows and the current value
of the first. §3a is corrected from the dump, never from these files — that is
what keeps the parity oracle independent of the specs the code follows.

## 4. New live checks — drafted here, **not** written to `LIVE-CHECKS.md`

The package's rule is "write only the eight files", so this package did not
touch `LIVE-CHECKS.md`. These are the entries in that file's own shape, for
whichever package next edits it (F.11 owns its clean-room state). All are
read-only; none sends a command.

### LC-F.9-1. media_player: audio zone — the volume scale and `maxVolume`

- **Owned by:** WP-B.21
- **Settles:** the one volume mapping rule — `docs/spec/entities/media_player.md` §4.
- **The doubt:** [I] the pushed `volume` state and the `volume/{v}` argument are
  assumed to share one 0–100 scale, and `maxVolume` (16.1+) is assumed *not* to
  be a ceiling that changes the mapping.
- **Observe first (read-only):** set a zone whose `maxVolume` is below 100 to full
  volume from the Loxone app and from Home Assistant; watch the `volume` stream
  and the outgoing command.
- **Pass:** the same number round-trips and the app agrees with the card.
- **Fail:** the zone caps, rescales or ignores → the one mapping helper changes and
  §4's `maxVolume` paragraph becomes a rule instead of a refusal.
- **Result:** open.

### LC-F.9-2. sensor: NFC reader — the `deviceState` bitmap in practice

- **Owned by:** WP-B.11
- **Settles:** how the bitmap is worth surfacing — `docs/spec/entities/sensor.md` §6.
- **The doubt:** [D] the bit meanings (0 offline, 1 dummy, 2 nfc unavailable);
  [I] which bits a real reader ever sets and how often the state is pushed.
- **Observe first (read-only):** watch the raw `deviceState` across a reader
  reboot and after disabling the NFC part in Config.
- **Pass:** only the offline bit moves in normal life → `online`/`offline` state
  plus a flags attribute is right.
- **Fail:** the other bits carry the useful signal → the state becomes the flag
  list (one helper, one attribute set).
- **Result:** open.

### LC-F.9-3. sensor: EnergyFlowMonitor — which nodes carry their own state

- **Owned by:** WP-B.12
- **Settles:** whether a per-node actual-power sensor is buildable at all —
  `docs/spec/entities/sensor.md` §2.6.
- **The doubt:** [D] only root-level nodes carry `actualEfmState`; [I] which
  nodes a real project marks that way, and what unit their format carries.
- **Observe first (read-only):** dump one EFM block's `details.nodes` from a live
  structure file and list the nodes that have `actualEfmState`.
- **Pass:** root nodes carry it with a power format → §2.6's conditional row
  becomes a real row.
- **Fail:** nothing carries it → the per-node sensor stays out of 1.0 and only
  the (post-1.0) `get/{view}` path can show EFM data.
- **Result:** open.

### LC-F.9-4. binary_sensor: smoke detector — when the cause bitmask arrives

- **Owned by:** WP-B.13
- **Settles:** whether cause sensors are created at setup or on the first bit —
  `docs/spec/entities/binary_sensor.md` §3.
- **The doubt:** [D] the bitmask and its four bits; [I] whether a detector pushes
  `alarmCause` while idle, and whether two bits ever arrive together.
- **Observe first (read-only):** with debug logging, watch one detector block at
  idle, during a test alarm and after leaving service mode.
- **Pass:** pushed at idle → cause sensors exist from setup and start `unknown`.
- **Fail:** it only arrives with an alarm → the entity appears on the first bit
  (the window-contact lock rule) and §3 follows.
- **Result:** open.

### LC-F.9-5. sensor / binary_sensor: ventilation — the states a Gen-2 block pushes

- **Owned by:** WP-B.11, WP-B.13
- **Settles:** which of §2.8's rows and the presence binary sensor get a real
  entity — `docs/spec/entities/sensor.md` §2.8, `docs/spec/entities/binary_sensor.md` §2.
- **The doubt:** [D] the block's documented state list; [I] which of `presence`,
  `airQualityIndoor`, `humidityIndoor` and the two limit states a real Gen-2
  block pushes, and whether `airQualityIndoor` is a ppm value on every project.
- **Observe first (read-only):** dump one `Ventilation` block's `states` map and
  watch which uuids are pushed over an hour of normal operation.
- **Pass:** the documented uuids arrive → every §2.8 row is live and `presence`
  is a real binary sensor.
- **Fail:** only speed/mode arrive → the rows stay specced but create nothing, and
  `airQualityIndoor` loses its `carbon_dioxide` class if it is not ppm.
- **Result:** open.

### LC-F.9-6. sensor: energy prices — what a price format actually carries

- **Owned by:** WP-B.12
- **Settles:** whether any price sensor may carry `monetary` and a unit at all —
  `docs/spec/entities/sensor.md` §2.5.
- **The doubt:** [I] whether real `details.format` strings for `pricePerkWh`,
  `pricePerHour` and a `SpotPriceOptimizer` carry a bare currency token or only a
  rate (`%.3f€/kWh`), and whether the detail is present at all.
- **Observe first (read-only):** dump the `details.format` of every
  price-bearing control in a live structure file.
- **Pass:** a bare currency token appears → those sensors get `monetary` +
  `total`, rate ones stay classless.
- **Fail:** only rates, or no format detail → §2.5 stands exactly as written.
- **Result:** open.

Existing ids were **reused** rather than duplicated (E-69's lesson):
`LC-A.12-9` (message centre), `LC-A.12-1` (storage percent), `LC-A.12-2`
(bitmasks), `LC-A.12-4` (audio), `LC-A.12-5` + `LC-A.3-3` (weather epoch),
`LC-A.12-6` (sys/info children), `LC-A.12-8` (condition wording),
`LC-A.10-4` + `F#21` (NFC stamps), `LC-A.10-5` + `F#17` (tracker), `LC-A.10-6`
(intercom shapes), `LC-A.9-6` + `F#16`, `LC-A.9-7` + `F#25`, `LC-R.5a-7`
(camera/image/time zone), `LC-R.2b-3` (unit spellings), `LC-R.5a-4`,
`LC-R.5a-10`, `LC-R.5a-11`, `LC-R.5a-12`, `LC-R.5a-14`, `LC-R.2c-1`,
`LC-F.7-1`, `LC-F.7-2`.

## 5. Defaults taken (owner questions)

| Q | Default taken | Why | What changes if the owner reverses it |
|---|---|---|---|
| **Q1** storage sensor model | percent of `storageMax`, `battery` + `measurement`, unit `%`, unclamped; no `storageMax` → the raw value with no class (`sensor.md` §2.2) | HA's own table refuses `energy` + `measurement`; `battery` is the one percent class whose only state class is `measurement`; the division is documented [D] p. 101 | one section plus one `declared_exceptions` row (`sensor.storage_level_model`) |
| **Q2** daily/period totals' state class | `total_increasing` (with `total` + `last_reset` allowed wherever a reset moment is known), disabled by default (`sensor.md` §2.1) | `total_increasing` *is* the "grows then resets" reading for the statistics engine; `measurement` with an energy class is refused outright | §2.1's two rows and the parity table |
| **Q3** (extra, found here) doorbell event type | keep `ring`, declared in `event_types` (`event.md` §1) | `ring` is the word an owner reads on a doorbell; the entity declares its own list, so the picker works | one literal — HA's standard doorbell value is `press`, and `event.md` records that argument on purpose |
| **Q4** (extra, found here) tracker sensor's state | keep the readable joined list, truncated, plus `entries`/`count` attributes (`sensor.md` §4) | that is what a taken-over card shows, and the level (sensor) and the edge (event) are different things | §4's tracker bullet; the event side does not change |

## 6. Notes for the owner

1. **`F#17` is used twice** in `LIVE-CHECKS.md` (the tracker payload row and the
   intercom outputs/doorbell/mute row). The file's intro already warns about it;
   E-90 asks that it be noted, so: it is noted, and every citation in these eight
   files says which row it means. Renumbering is F.11's call, not this package's.
2. **`F#5`, `F#6`, `F#7`, `F#14`, `F#33` are still open here**, while
   `WP-B.21`'s card plans to "close F#5–F#7 as superseded" and the library
   restates their structure-file result as fact for its own negative pins. The
   owner should decide: closed as *superseded by the documented-absence list*, or
   open until actually run. The specs read the same either way now, because they
   cite the documented absence as the source and the checks as open.
3. **`image.md` is blocked on a library operation** (`fetch_file`). If `WP-F.12`
   does not land it, the "last visitor" goal slips — that is the honest cost of
   E-87, the alternative being protocol-ish HTTP inside the integration, which
   `AGENTS.md` rule 3 forbids.
4. **The occupancy move is refused** (`binary_sensor.md` §3). Reversing it is a
   `declared_exceptions` entry plus the registry record, not a code change; the
   paragraph says so on purpose so nobody has to re-derive the argument.
5. **`fan.md` and `text.md` need one line each** from F.8/F.10 (`controlInfo`,
   not `alarm/level`; no `TextInput` sensor). Both are F.8's files — this package
   did not touch them.

## 7. Evidence tags, per file

Counted over the eight files as they stand on this branch (combined tags such as
`[X]/[I]` or `[D + policy]` count once for each letter):

| File | [D] | [O] | [R] | [X] | [I] | tags |
|---|---|---|---|---|---|---|
| `sensor` | 62 | 11 | 4 | 6 | 36 | 119 |
| `binary_sensor` | 15 | 1 | 0 | 2 | 9 | 27 |
| `event` | 21 | 2 | 0 | 1 | 9 | 33 |
| `alarm_control_panel` | 26 | 7 | 2 | 0 | 4 | 39 |
| `media_player` | 32 | 2 | 0 | 0 | 9 | 43 |
| `camera` | 13 | 0 | 0 | 4 | 3 | 20 |
| `image` | 9 | 0 | 0 | 1 | 7 | 17 |
| `weather` | 14 | 4 | 0 | 0 | 7 | 25 |
| **total** | 192 | 27 | 6 | 14 | 84 | 323 |

Untagged statements are Home Assistant platform contract (HA's device-class and
state-class tables, the camera/weather/event entity contracts, the session
contract) or pure editorial, per `README.md` "How to read the evidence tags".
The counts include each file's Needs-evidence index, which deliberately repeats
the tag of the rule it indexes; the rule count is therefore the higher number and
the distinct question count is §8's.

## 8. Every [I] and the id that settles it

Library ids are aioloxone's own (that repository owns the check); `F#…` rows are
this repository's live-check log; `LC-F.7-…` is F.7's. Six new ids are drafted in
§4.

| Id | What it carries in these files |
|---|---|
| `LC-F.9-1` | media: the pushed `volume` and the `volume/{v}` argument share one 0–100 scale; `maxVolume` is not a mapping ceiling (`media_player.md` §4) |
| `LC-F.9-2` | NFC: which `deviceState` bits a real reader sets, and how often it is pushed (`sensor.md` §6) |
| `LC-F.9-3` | EFM: which root nodes carry `actualEfmState`, and their unit (`sensor.md` §2.6) |
| `LC-F.9-4` | smoke: whether `alarmCause` arrives while idle, and whether bits combine (`binary_sensor.md` §3) |
| `LC-F.9-5` | ventilation: which of `presence`, `humidityIndoor`, `airQualityIndoor` and the limit states a Gen-2 block pushes; whether `airQualityIndoor` is ppm (`sensor.md` §2.8, `binary_sensor.md` §2) |
| `LC-F.9-6` | prices: does a real price `details.format` carry a bare currency or only a rate, and is the detail present (`sensor.md` §2.5) |
| `LC-F.7-1` | the analog −1 sentinel: a genuine −1 on an analog stream would read as "no reading" (`sensor.md` §1) |
| `LC-F.7-2` | everything that is a **registry** question, not a hardware one: the §2.6 phantom energy entities, presence `illuminance`/`noise` entities in the field, whether a `TextInput` ever had a sensor, the stored class of `Level`, the stored `alarm_code_format` (`sensor.md` §2.6/§10, `binary_sensor.md` §3/§6, `alarm_control_panel.md` §6) |
| `LC-R.5a-1` | one `ring` per press, re-trigger behaviour (`event.md` §4) |
| `LC-R.5a-4` | audio: power stream, `-1` sentinels, external volume, `tts` acceptance (`media_player.md` §7) |
| `LC-R.5a-7` | camera/image: the v2 first-frame still choice, `camimage` reachability and auth, the stamp's time zone, whether `IntercomV2` reports `lastBellEventImages` (`camera.md` §4, `image.md` §1/§2a) |
| `LC-R.5a-10` | the classification word lists (percent vs counter, ppm/CO₂), the message-centre classification side, which NFC history type ids a firmware emits, the notification payload shape, whether `quit` is accepted on every generation (`sensor.md` §1.2, `event.md` §3/§6, `alarm_control_panel.md` §6) |
| `LC-R.5a-11` | our own enabled-by-default and model-label choices: period totals off, keep-alive off, window counters split, ventilation limit rows diagnostic, the `Meter` model spelling (`sensor.md` §2.1/§8/§9, `binary_sensor.md` §1) |
| `LC-R.5a-12` | alarm: the `unknown` window after a restart, and whether a future `armedAt` really is the exit delay (the `arming` row) (`alarm_control_panel.md` §2) |
| `LC-R.5a-14` | weather: id→condition wording, `windDirection` spelling, forecast cadence — which is also the mm-per-entry multiplier (`weather.md` §3) |
| `LC-R.2b-3` | unit spellings no document enumerates: `MWh`, `l/min`, `l/s`, `s`/`min`/`h`/`d`, an irradiance format (`sensor.md` §1.1, `weather.md` §5) |
| `LC-R.2b-6` | nested placements of credential blocks (`sensor.md` §6, library-side) |
| `LC-R.2c-1` | `dismv` polarity, if the movement switch is ever built (`alarm_control_panel.md` §3) |
| `LC-A.9-6` | the digital on/off-text → kind table (`binary_sensor.md` §3) |
| `LC-A.9-7` | `iconAndColor` contents (`sensor.md` §3) |
| `LC-A.10-4` | the NFC stamps' raw wire spelling (number vs date string) (`sensor.md` §6, `event.md` §2) |
| `LC-A.10-5` | tracker payload shapes and separator (`sensor.md` §4, `event.md` §2) |
| `LC-A.10-6` | intercom: secured-details envelope, v2 stream path, bell-stamp order, ringing threshold (`camera.md` §2, `image.md` §2, `event.md` §2) |
| `LC-A.12-1` | whether the Loxone app renders the same storage percentage (`sensor.md` §2.2) |
| `LC-A.12-2` | the "Bit n" base for `fuse` / `deviceInfo` (`sensor.md` §2.4) |
| `LC-A.12-4` | audio: volume-mode bit mapping, absolute volume with a mixed/empty mask, `tts` encoding, presence bit order, one-state-alone availability (`media_player.md` §2/§4) |
| `LC-A.12-5` + `LC-A.3-3` | the per-entry weather epoch, which is every forecast `datetime` (`weather.md` §2) |
| `LC-A.12-6` | `/jdev/sys/info` child-name completeness — why unknown children get no entity (`sensor.md` §8.1) |
| `LC-A.12-8` | the wording conflict on weather ids 4–7 (`weather.md` §3) |
| `LC-A.12-9` | message centre: the `getEntries/2` argument, the entry fields, the severity classes, the `changed` base (`sensor.md` §7) |
| `F#16` | the `InfoOnlyDigital` device-class wording table; whether `availableAlarms` exists on older firmware (`binary_sensor.md` §3) — **open** |
| `F#17` | two rows: the tracker payload (sensor/event) and the intercom outputs/doorbell/mute (event/camera) — both **open** |
| `F#19` | whether Loxone resets a meter register in place; the four energy blocks as installed (`sensor.md` §2.1/§2.6) — **open** |
| `F#21` | the NFC stamps' format and what marks one authentication; date half **open** (`sensor.md` §6, `event.md` §2) |
| `F#23` | whether a presence block ever publishes lux/noise (`sensor.md` §10) — **open** |
| `F#24` | the window-contact decoding, incl. the lock-bit-without-closed sequence (`binary_sensor.md` §4) — **open** |
| `F#25` | the `TextState` icon payload (`sensor.md` §3) — **open** |
| `F#5` / `F#6` / `F#7` / `F#14` | audio power, mute, sources, stop (`media_player.md` §3/§7) — all **open** |
| `F#33` | secured alarm with a letter in the password (`alarm_control_panel.md` §4) — **open** |

Nothing in the eight files rests on "another implementation does it" as its only
source without an id: every `[X]` row (the tracker JSON-array tolerance, the v2
stream path, the message-centre `getEntries/2` literal and severity boundaries,
the reporter's window-bit sequence, the presence lux report) is either paired
with an open check or explicitly refused, as in `camera.md` §4's removed
`/jpg/image.jpg` branch.

## 9. Hand-offs to WP-F.10 (prompt alignment)

| Card | What to change |
|---|---|
| **B.11** | builds the notifications sensor and C.3 adopts it; message-centre resync waits on `LC-A.12-9`; no `TextInput` sensor; tracker sensor keeps a readable state on the **pipe** payload; period totals and limit counters are disabled by default; health/value-link/unsupported diagnostic rows per `sensor.md` §8.1 |
| **B.12** | one register table per control type; period totals exist with `total_increasing`; **drop** the EFM `Pre`/`Pri`/`CO2` state list and the "prices use `msInfo.currency`" line (currency is redaction material; the unit comes from the control's format or nowhere); write `declared_exceptions/sensor_energy.yaml` for §2.6's ids |
| **B.13** | cause sensors with `<name>` from the library's cause names; **no** `-locked` sensor; **`presence`, not `occupancy`**; ventilation presence on the state-uuid id; `-window` keyed on the **contact** uuid |
| **B.16** | the `event_types` column is the entity's declaration; allow **one `history` command per `historyDate` change** (its current out-of-scope line forbids the request the spec needs); `user` from the history entry, never `lastuser`, never `description`; unknown type is not granted |
| **B.20** | code from `isSecured`; **no** `quit` on the panel (it is B.15's button); no `pending`; attribute names per `alarm_control_panel.md` §5; blocked on the library's `secured_command(cmd, code)` (F.12) |
| **B.21** | two diagnostic connection sensors with the new ids; one volume rule (`maxVolume` is not a ceiling until `LC-F.9-1`); `idle` for reported 0; "close F#5–F#7 as superseded" reworded to match the owner's decision (§6.2) |
| **B.22** | no `STREAM`/`stream_source`; **remove the `/jpg/image.jpg` fallback** from the goal text; secured details die with the session; stills per `camera.md` §4; image fetch depends on `fetch_file` (F.12) and is otherwise blocked |
| **B.23** | current conditions from the **first `actual` entry**, not the newest; forecast precipitation in **mm per entry**; no current-conditions precipitation; forecast `datetime` via the library helper; `last_update` as delivered; `translation_key` name |
| **B.25, B.26, B.27, B.29** | the new-id rows they build are confirmed in `sensor.md` §8.1 / `binary_sensor.md` §3 (health keys limited to the library's known set) |
| **B.30, C.3, C.7** | `storage-layout.md` §3a is corrected from the `LC-F.7-2` dump only; the §3 table above names the `declared_exceptions` rows this package adds or kills; C.3's "not continued" list gains §2.6's phantom energy registers and (if the dump shows them) the `TextInput` sensors |
| **F.8 (parallel)** | `fan.md`: the ventilation info state is `controlInfo`, not `alarm/level`, and one of fan-attribute/sensor must own it; `text.md`: confirm that a `TextInput` gets no sensor |
| **F.7 (merged at `edb5ff2`)** | the rows to change are on `main` now: add `<uuidAction>-server_state` / `-client_state` to `storage-layout.md` §3; delete the `<uuidAction>-locked` row (§3, line 225); §3a: add `sensor.storage_level_model`, delete `binary_sensor.presence_to_occupancy` (its own text already says "or the move dies" — this package killed it, §5 and `binary_sensor.md` §3) |

## 10. Verification

```
$ grep -n 'measurement' docs/spec/entities/sensor.md
```
43 lines mention `measurement`; **no energy, water, gas or volume row carries
it** — the energy row reads "see §1.2 — never `measurement`", the volume rows
point at §1.2, and §1 spells out Home Assistant's own veto
(`energy`/`water`/`gas`/`volume` → `total` or `total_increasing`;
`monetary` → `total`; `timestamp` → none). Pass.

```
$ grep -n 'secured-details flag\|whole-message signal' docs/spec/entities/*.md
$
```
No output (the alarm section states the rule against the flag's real name
`securedDetails`, and the message-centre/NFC rules name `command()` and
`CommandResult.value` instead). Pass.

```
$ uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/spec --report-only
citations: 7 hit(s) in 3 file(s)
```
Down from 11 at `main`: **zero hits in all eight of this package's files**
(`camera.md`, `image.md`, `weather.md` lost their old wording in this pass). The
remaining seven are `lock.md` and `valve.md` (WP-F.8's files) and
`storage-layout.md` (WP-F.7's), left untouched on purpose. Note the shared
library checkout is on another branch, so the script was run from a copy of
`main:scripts/provenance/citations.py` — same code, same result.

```
$ uv run prek run --all-files
… 16 hooks, all Passed (trailing whitespace, end-of-file, gitleaks, mypy --strict,
protected files, agent files, pytest fast subset)
```
Pass. `uv.lock` was not touched and is not in the diff; `uv sync --frozen` only.

**Re-verification (2026-11-03, resumed runner).** The four commands above were
re-run end-to-end from this worktree after the package was cancelled
near-done: the two greps, the citations script (`main`'s copy — the shared
library checkout is on `wp/A.2-day-wip`, same reason as above) and
`uv run prek run --all-files` (16 hooks, all Passed). Same results as claimed.
`git diff --stat main...HEAD` names exactly the eight files at
`7ba5535`…`e118af1`; `git log main..HEAD --format=%B` carries no trailers;
the 21 `LIB …` names of review point 3 were re-checked against library `main`
`9a9955c`; and F.7's registered ids (§2) were re-checked against the merged
`storage-layout.md` §3 on `main` — the two new ids of §2 are absent there
(genuinely new) and `<uuidAction>-locked` is present at line 225 (the row to
delete). Only this report changed since the predecessor's last commit.

Not run: `uv run pytest` in full. Nothing in this package is code and no test
reads `docs/spec/` (the only script that mentions that path is
`scripts/guard/guard_bash.sh`); the fast subset inside `prek` is green.
LIVE-CHECKS.md was not edited (§4 says why), so no `LC-F.9-*` entry exists in
that file yet — a reviewer looking for them should read §4 of this report.

## 11. Review hand-off

Per `docs/rework/queue/REVIEW-template.md`: reviewer works in a fresh worktree
of `wp/F.9-spec-platforms-readings`, never in the shared checkout.

Things to check that a diff does not show:

1. **Scope**: `git diff --stat main..HEAD` names exactly the eight files.
   Anything else is a violation — in particular `LIVE-CHECKS.md`,
   `storage-layout.md`, `fan.md`, `text.md`.
2. **Trailers**: `git log main..HEAD --format=%B | grep -iE
   'co-authored-by|assisted-by|signed-off-by'` prints nothing.
3. **§4 claims vs. library `main`**: every `LIB …` name
   (`meter_registers`, `storage_percent`, `parse_wallbox_session`,
   `device_info_flags`, `smoke_causes`, `SmokeCause`, `NfcAccessEvent`,
   `NfcHistoryType`, `requires_code`, `alarm_mode_from_states`,
   `tracker_entries`, `nfc_access_events`, `parse_notification`,
   `message_center_summary`, `SysInfo`, `WeatherCondition`, `ForecastEntry`,
   `resolve_stream_url`, `stream_url_from_address`, `IntercomDeviceState`,
   `accepts_absolute_volume`) exists in library `main` — in
   `docs/spec/controls/*.md`, `docs/contract.md`, or the recorded interface
   `docs/provenance/interface/aioloxone/…` (`SmokeCause` lives in
   `controls/security.py` and its `.pyi`, not in the controls doc). All 21
   were re-checked at library `main` `9a9955c` on 2026-11-03. The two that do
   **not** are named as unmerged on purpose: `fetch_file` (image §3) and
   `secured_command` (alarm §4), both from `WP-F.12` — neither appears in the
   library's `docs/spec/controls/` at `main` today.
4. **Home Assistant claims**: the device-class/state-class veto in `sensor.md` §1
   and the weather `Forecast` field list in `weather.md` §3 come from
   `homeassistant/components/sensor/const.py`
   (`DEVICE_CLASS_STATE_CLASSES`) and `homeassistant/components/weather`
   (`Forecast`) in the pinned venv — worth re-reading once, because those two
   tables drive Q1 and Q2.
5. **Open checks**: `F#5`–`F#7`, `F#14`, `F#17`, `F#19`, `F#21`, `F#23`, `F#24`,
   `F#16`, `F#25`, `F#33` are all `Result: open` in `LIVE-CHECKS.md`; if this
   package cites any of them as confirmed, that is a finding.
6. **The judgement calls a reviewer may overturn**: dropping `<uuidAction>-locked`
   (§2), refusing the occupancy move (§5/Q1 table and `binary_sensor.md` §3),
   `idle` for reported `0` (`media_player.md` §2), the first-frame still for v2
   (`camera.md` §4), and observation-time `image_last_updated` (`image.md` §2a).
   Each is argued in place, not just asserted.
