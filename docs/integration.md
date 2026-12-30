# Loxone Miniserver

User documentation for the Home Assistant custom integration **Loxone Miniserver** (domain `loxone_miniserver`).

This integration connects Home Assistant to a [Loxone](https://www.loxone.com) Miniserver, exposing its controls (lights, shades, climate, audio, alarms and more) as native Home Assistant entities over the Miniserver's WebSocket API. Nothing is polled: the Miniserver pushes, Home Assistant follows, and no entity shows a state the Miniserver has not reported.

**Use cases:**

- **Control the house from both worlds.** Loxone keeps doing what Loxone does best — the building logic runs on the Miniserver even when Home Assistant is down — while Home Assistant adds the ecosystem Loxone does not speak natively: Zigbee and Matter devices, dashboards, automations, voice.
- **Doorbells into notifications and announcements.** An intercom ring is an event entity: fire a notification, show a camera snapshot on a dashboard, announce it through the house speakers.
- **Energy dashboards from Loxone meters.** Meters, the energy manager and wallboxes come in as power and energy sensors ready for Home Assistant's Energy dashboard (see [Examples](#examples)).
- **Moods as scenes, in Assist.** Every lighting-controller mood is a real scene entity, so "Hey Home Assistant, movie night" works out of the box.
- **Presence and security together.** Phone presence in Home Assistant arms and disarms the Loxone alarm; the alarm's own state stays the authority the Miniserver reports.
- **Feed Home Assistant values into the Loxone program** — a Zigbee temperature, an electricity price — through [value links](#sending-values-to-loxone), without touching the Loxone program.

## Supported devices

Miniserver generations this integration is written for, and what is actually
verified on hardware, lives in the **[compatibility matrix](compatibility.md)**
— generated from one data file that live checks fill in. In short:

| Generation | Notes |
|---|---|
| Miniserver (Gen 1) | *Observed* on hardware — closed live checks recorded its behaviour (end-to-end run pending, see the matrix): a reference Gen 1 at firmware 17.2.8.28 (plain HTTP with an encrypted login — HTTPS is not offered). |
| Miniserver Gen 2 | HTTPS and an encrypted websocket are offered; not yet verified on hardware — the matrix says which cells are evidence and which are not. |
| Miniserver Go | Not yet verified on hardware, and its HTTPS support is **unknown** (the connection form's wording names only the Miniserver Gen 2 and Compact); the matrix renders the unknown openly. |
| Miniserver Compact | HTTPS and an encrypted websocket are offered; not yet verified on hardware. |

Any of them needs **firmware 10.2 or newer**: adding a Miniserver below 10.2
fails on the form, and an existing entry that meets such firmware raises the
repair issue "*The Miniserver firmware is too old*" — update it
with Loxone Config, then reload the entry. Home Assistant 2026.11 is the
floor (see [`hacs.json`](https://github.com/smarthomelabs/ha-loxone-miniserver/blob/main/hacs.json));
the suite pins exactly that version today, so newer Home Assistant releases
are exercised through CI's matrix rows, not by this document.

## Unsupported devices

The full list of control types this integration knows is generated straight from
the code, so it never drifts: see **[Supported controls](supported-controls.md)**
for every Loxone control type, the platforms and entities it builds, and which
types are still unsupported.

A control whose type is not yet modelled is not dropped silently. Each one gets
a single diagnostic sensor, **disabled by default**, on its own device: its
state is the Loxone type name, its attributes list the control's state names,
and its entity name reads "Unsupported `<Type>`". Nothing is enabled or
subscribed until you turn the sensor on, and an unknown type never raises a
repair issue; for now the only trace is one debug log line per type in the Home
Assistant log, naming the type and how many controls have it.

A control that is *not shown in Loxone Config* (an empty type, the "do not
visualise" flag) is ignored entirely: no sensor, no device.

## Prerequisites

1. In Loxone Config, create a user for Home Assistant (for example `homeassistant`) and give it access to the controls Home Assistant should see and operate. Usernames are case-sensitive.
2. Make sure Home Assistant reaches the Miniserver over the network on its web port (80 for HTTP, or 443 for HTTPS on a Miniserver Gen 2 or Compact).
3. Optional: give the Miniserver a fixed address or a DHCP reservation. The integration follows a Miniserver whose IP address changes (see DHCP discovery below), but only while the entry stores an IP address.

## Configuration

Go to **Settings → Devices & services → Add integration** and search for "Loxone Miniserver". The integration connects and logs in before it saves anything, so a wrong address or password is reported on the form, not later.

After a failed attempt, the form retains the connection settings and username you entered. Enter the password again when you retry.

| Field | Meaning |
|---|---|
| Host | Enter the Miniserver's host or IP address. For HTTPS, use its dynamic DNS name. The certificate is issued for the name. |
| Port | Web server port, 80 by default. The port never decides encryption: port 443 can be plain HTTP. |
| Use HTTPS | Connect over HTTPS and an encrypted WebSocket on a Miniserver Gen 2 or Compact. |
| Verify the certificate | Shown only with HTTPS on. Turn it off only for a certificate Home Assistant does not trust. |
| Username | The case-sensitive username of the Miniserver user from the prerequisites. |
| Password | That user's password. |

The Miniserver's serial number identifies the entry, so the same Miniserver cannot be added twice. The entry is named after the Miniserver's name in Loxone Config.

**DHCP discovery.** Home Assistant offers a new Miniserver under *Discovered* after a probe. Confirm it with your username and password. Other devices with the same vendor prefix can also trigger a probe. An existing entry follows a new IP address only if the device reports the expected serial using the entry's port and HTTPS settings. If the check fails, the old address stays in place. Host names are always preserved.

**Checking the connection.** Setup checks the serial before starting a login. If the probe finishes on another host, scheme or port, use the direct address in *Reconfigure*. A serial check catches accidental device swaps. A device can claim someone else's serial, so use HTTPS with certificate verification to authenticate the endpoint. The connection library makes its own probe when it logs in or reconnects. If the responder changes between checks, the library can attempt login before Home Assistant detects the change. When a reconnect reports a different serial, the integration closes the session and leaves the entities unavailable.

**Reauthentication.** When the Miniserver refuses the stored credentials (for example after a password change), Home Assistant asks for the user's password again; the entry then reconnects with a fresh login.

**Reconfigure.** Use *Reconfigure* to change the host, port or HTTPS settings. If a different Miniserver answers the initial probe, the flow stops before login and preserves the entry. If you replaced the hardware at the stored address, reload the entry to open the **Miniserver replaced** repair. Check the displayed serial before entering the password. If another new serial appears, check it again and resubmit only if you recognize it. A Miniserver already configured elsewhere cannot be adopted. The repair preserves the entry and its entity history. Controls with the same UUIDs return under the same entity IDs.

**Taking over the legacy `loxone` integration.** When an old `loxone` configuration exists on this Home Assistant, the first step of *Add integration* becomes a menu offering "Set up a Miniserver" and "Take over an existing Loxone configuration"; a bridge-released old integration also offers the takeover as a discovery card. When the old entry has a recorded serial, the integration checks it before login or offering a merge. Correct the address if a different device answers. The takeover disables the old entry (never removes it), moves its entities and devices instead of recreating them, and never copies the old session token. The whole procedure, the review repair that lists what to update, and the rollback are in the **[migration guide](migration.md)**.

## Configuration options

Open the entry's **Configure** button. The options are split into pages; saving one page never changes the other, and a change reloads the integration. The key of each option (the name it is stored under) is given in code font.

**Entities**

| Option | Key | Default | Meaning |
|---|---|---|---|
| One light per lighting-controller circuit | `generate_lightcontroller_subcontrols` | off | Also create a light for every circuit of a lighting controller. Turning it off again removes those lights. A configuration taken over from the old integration keeps whatever it had: an entry migrated from the old version 1 stored `true` and keeps its circuit lights. |
| Show NFC user names | `show_nfc_user_names` | off for new entries, on after upgrading an existing entry | Show the last user's name on the reader sensor and include names in access and legacy events. See [NFC access and privacy](#nfc-access-and-privacy). |
| Scenes for lighting moods | `generate_scenes` | on | Create a scene for every mood of a lighting controller. Carried over by a takeover: you do not wake up with scenes you never asked for. |
| Code format of secured alarms | `alarm_code_format` | `text` (any text) | What a secured alarm asks for: any text, or digits only. Carried over by a takeover: a stored `number` keeps asking for digits. |
| Operating mode for "auto" | `climate_auto_mode` | `0` (Automatic, heating and cooling) | The automatic mode a room controller switches to when set to *auto* in Home Assistant. The old `hvac_auto_mode` is **not** re-interpreted: a takeover drops it and only names the old key on its review issue — set this option once yourself. |
| Ventilation override duration | `fan_override_duration` | 3600 s | How long a ventilation speed set from Home Assistant holds before the ventilation returns to automatic. |

**Areas**

| Option | Key | Default | Meaning |
|---|---|---|---|
| Create missing areas | `create_areas` | on | Create a Home Assistant area for a Loxone room that has none. Devices follow their room until you move them yourself. |

**Selective import**

| Field | Key | Default | Meaning |
|---|---|---|---|
| *Rooms to exclude*, *Control types to exclude*, then *Controls to exclude* | `excluded` | nothing excluded | Selective import. Nothing is excluded by default: every control the integration can model is imported. These pages let you narrow that. |

Every line shows how many controls it covers and how many entities it is worth,
so you can see what you are switching off before you switch it off. A control you
exclude builds no entities, and a device left without any entity is removed when
the integration reloads. Clear all the lists to import everything again. Rooms
are remembered by identity, so renaming a room in Loxone does not quietly import
it again.

**Legacy compatibility**

| Option | Key | Default | Which entries see it |
|---|---|---|---|
| Keep the old Loxone actions and events | `legacy_compat` | on for taken-over entries | Only entries that carry takeover data — a fresh installation never sees this step or its key. What the switch does and when it ends is in [Legacy compatibility](#legacy-compatibility). |

Two settings are deliberately **not options**: the room
controller's comfort override (`climate_override_duration`) has no
configurable duration — an override is sent without an end time and lasts
until it is stopped or the schedule takes over — and the
old *generate groups* behaviour is gone — Home Assistant deprecates
auto-created groups and the Loxone room is the area now. The old
"scene delay" option is dead weight in the new design and was dropped; the
takeover's review issue lists what was not carried over.

## Supported functionality

| Platform | Supported |
|---|---|
| light | Lighting controllers (`LightControllerV2`: on/off, brightness through the controller's master when it has one, moods as effects), dimmers (`Dimmer`, `EIBDimmer`: brightness), the circuits of a lighting controller when the circuit option is on (dimmers, switches, colour pickers with colour and colour temperature), and scene lights (`LightsceneRGB`: on/off). |
| scene | Lighting moods (`LightControllerV2`: one scene for every mood the controller's mood list names — the off moods and the all-on mood are entries like any other), shown exactly as the project names them, created the moment the controller sends its list and followed live while moods are added, renamed or removed; a mood that leaves and comes back finds its scene under the same name and id again. A push button configured as a scene in the project (`Pushbutton` of type 511) is a scene whose work happens inside the Loxone program. Activating any of these sends the command and waits for the reply — no bus traffic, no delay — and a scene shows no state the Miniserver has not reported; a refused activation says so. The *Scenes for lighting moods* option (on by default) gates them all: switching it off removes every scene, switching it back restores them under their old ids. |
| cover | Blinds, shutters and curtains (`Jalousie`: position, slats on blinds only, open/close/stop), gates and garage doors (`Gate`: open/close/stop; the position is shown but cannot be set until a live check confirms the gate's position command), and motorised windows (`Window`: position, open/close/stop). |
| climate | Room controllers (`IRoomControllerV2`: the modes its configuration allows, *heat* and *cool* shown but not yet settable, the controller's timer modes and *Schedule* as presets, target temperature and the comfort range; the economy and building-protection temperatures are shown but not yet settable), the legacy room controller (`IRoomController`: shown read-only until a live check confirms its commands) and air-conditioning units (`AcControl`: power, the modes it publishes, target temperature, fan speed and airflow when the unit publishes those lists). *Auto* switches to the automatic mode chosen in the options. |
| fan | Ventilation (`Ventilation`): the reported speed; setting a speed starts a timed override in the current airflow mode that returns to automatic after the ventilation override duration (options); presets "Automatic" plus the ventilation's own timer profiles from Loxone Config. No on/off until a live check confirms a durable stop; the presence input is a binary sensor and the readings are sensors, each dropped only when the block's own details name that feature and answer `false`. |
| sensor | Virtual analog and text values (`InfoOnlyAnalog`, `InfoOnlyText`) with unit and class from the Loxone format, status blocks (`TextState`), room-controller comfort temperatures and override reason (`IRoomControllerV2`), the climate controller's demand (`ClimateController`), window positions and window-monitor counters (`WindowMonitor`), tracker entries (`Tracker`), ventilation readings (`Ventilation` — indoor/outdoor/target temperature (an indoor reading of exactly `-99` is a block with no indoor sensor and publishes nothing, confirmed by a live observation; the indoor temperature sensor itself appears only once the block reports a real reading, so a block without an indoor sensor gets no card that stays *unknown*; once it exists, or an earlier version created it, it keeps its entity id and history and a `-99` shows *unknown*), the frost protection, override end, ventilation reason, airflow mode and service message always, and the air-quality reading and its limit, indoor humidity, the humidity limit and the presence/absence limits dropped only when the block's own details name that feature and answer `false`: a card for a feature the block denies would read 0 rather than nothing, and a block that names no detail keeps its cards), the NFC reader's optional last user, code date, last access and device state (`NfcCodeTouch`), and the Miniserver's notification text, message-centre status, firmware and traffic. Energy blocks: meters (`Meter`: current power, total and export energy, a storage meter's level as a percentage of its configured capacity, plus the day, week, month and year totals, which start disabled), energy managers (`EnergyManager2`: grid, provided and consumed power, state of charge, and its minimum charge level and maximum power as disabled configuration readings), backup power units (`PowerUnit`: output power, one charge-power sensor per output the unit reports, battery level, and the moment the backup supply ends, with the fuse and device-state bits as attributes), and wallboxes (`Wallbox2` and its older spelling `Wallbox`: power, energy, the charge-power limit, the price per hour and per kWh, and the current charging session as an attribute). Where Loxone reports only power the sensor stays a power sensor and Home Assistant derives the energy figure itself — since 2026.11, adding such a device to the Energy dashboard offers to derive an energy sensor from it — because a total this integration computed would be a claim about metered energy that only the Miniserver may make. The first-generation energy manager (`EnergyManager`) and the energy flow monitor (`EnergyFlowMonitor`) add no sensors in 1.0: the flow monitor's per-node readings wait for a live check. Finally, every control whose *type* this integration does not model yet adds one diagnostic sensor, disabled by default (its Loxone type as the state, its state names as an attribute) — see *Unsupported devices* above and the generated [Supported controls](supported-controls.md) page. |
| binary_sensor | Digital status values (`InfoOnlyDigital`: on/off through the shared decoder, so `"0"` is off, its device class taken from the block's own on/off texts or its category and no class at all when the wording is unknown), presence detectors (`PresenceDetector`: class *presence*), smoke detectors (`SmokeAlarm`: the level, a pre-alarm included as on, classed by the causes the block can report — *smoke*, *moisture*, *heat* or *problem* for one cause, *smoke* again for several or none — with the causes it reports now as an attribute, its own alarm states beside it (pre-alarm or main alarm as the raw level, plus acoustic alarm, test alarm, service mode and whether its alarm signals are off, each absent until the detector reports it), and one diagnostic sensor per cause it can report, off by default), a ventilation's presence input (`Ventilation`, when the block reports that state, dropped only when its `hasPresence` detail is named and `false`), and the contacts of a window monitor (`WindowMonitor`: on when tilted or open, unavailable when the monitor reports that contact offline, plus a *lock* sensor per contact once that contact has reported a lock bit). Every one of them is *unknown* until the Miniserver reports a value, and a lockable control's lock state stays an attribute of its own entities instead of becoming a sensor. |
| switch | Switches (`Switch`), timed switches (`TimedSwitch`: a stairwell timer turns on with its impulse, a comfort timer permanently, the remaining and configured time as attributes), an intercom's mute (`IntercomV2`), and three configuration toggles: a room controller's comfort override (`IRoomControllerV2`), a lighting controller's presence detection (`LightControllerV2`) and an audio zone's presence simulation (`AudioZoneV2`, only when the zone allows presence). |
| button | Plain push buttons (`Pushbutton`: a press sends the input's impulse; one of type 511 is delivered as a scene instead), a push button sitting under an intercom (`Intercom`, `IntercomV2`) — a door lock or similar output, pressed through its own uuid — beside an *Answer* button on the intercom that stops the bell, rocker inputs (`UpDownDigital`: *Up* and *Down*), a smoke detector's *Mute siren* and *Confirm alarm* buttons (`SmokeAlarm`, only when the block lists causes it can report), an alarm block's *Acknowledge* button (`Alarm`, only when the block asks for no code — a press cannot carry one), and a ventilation's *Acknowledge filter change* button. Buttons carry no state (always *unknown*), and a locked control refuses a press with a translated error. |
| event | Events are edges, never levels: starting Home Assistant, a reconnect that replays the state tables and a structure redeploy all set a baseline and fire nothing. An intercom doorbell (`Intercom`, `IntercomV2`: `ring` on a new ringing edge of the bell; what a second press while the bell is still ringing does is still an open hardware check), NFC access (`NfcCodeTouch`: one history request per change of the access date, classified into `access_granted`, `access_denied` or `access_first_factor`, with one neutral `access` event when the keypad refuses the request; the user name is optional — codes, tags and the raw event list reach no state, attribute or event, and editing the codes fires nothing), an alarm block's level (`Alarm`: `alarm` carrying the level and `cleared` on unarmed; whether real firmware streams a level at all, and which values, is still an open hardware check), and the Miniserver's notifications on the hub device (one `notification` event per new notification with its title, message and level, the first list after a connect being a baseline). Two entities ship disabled because they are chatty: a tracker's entries (`Tracker`: one `entry` event per new line) and a push button's presses (`Pushbutton`, every one that is not a scene — intercom outputs included, beside their button: `press` on the press edge only — there is no `release` type until a hardware check settles one). |
| select | Dropdowns that say what the Miniserver chose. A radio-button block offers the outputs named in the project, ordered by output number, and the "all off" choice only when the block names it; picking one shows what the Miniserver reports active now, while no output is active the block's all-off choice, or *unknown* when it names none. A blind offers Off, Auto and Shade to switch its sun automation — Shade is an action, so the dropdown shows Off or Auto afterwards and follows what the Miniserver reports. A scene light's scene list is shown read-only: picking a scene is refused until a live check confirms which scene command the block accepts. A locked block refuses and sends nothing, a refused command says so, and no dropdown ever shows what was asked for instead of what was reported. |
| number | Sliders (`Slider`) and analog rockers (`UpDownAnalog`) with their limits and step from the block's configuration, and value selectors (`ValueSelector`) whose limits live in states that Loxone can change while the house runs: such a selector is unavailable until its value has been reported, and a limit state that has not arrived yet keeps the 0-100 / step 1 placeholder, so until every limit arrives the range on offer can differ from the block's own. The unit comes from the block's format, with the sensors' rules, and the number shows the value as the Miniserver reported it, without rounding. A slider shows a slider in the UI; a value selector and an analog rocker show a number box. A value outside the number's current limits is refused by Home Assistant before anything is sent, and nothing is rewritten into a legal number; a block that reports its value as invalid (`error`) makes its number unavailable until it clears; a value selector that only accepts a `+` says so with an `increase_only` attribute. A block whose configuration carries no minimum and maximum pair is skipped with one log line rather than given a range nobody configured, and no number shows a value before the Miniserver has reported one. |
| text | Texts you can read and write: one entity per virtual text input (`TextInput`) whose value is the text the block itself last reported, on the block's own text state — the block's address only takes writes, so a text that listened there stays empty (a trap seen in real projects). The length limit is the block's `max_length` detail (a configuration file spelling it `maxLength` is accepted); only a positive whole number is a limit and it is capped at the text domain's 255, everything else is the 255, and a value the Miniserver pushes longer than the entity's own limit is shown cut to it rather than left stale. What you type goes out verbatim through the library's command builder — the one place anything is escaped — the reply proves nothing, and the shown text follows the next report from the Miniserver, never the write. A block that publishes no text state is unexpected: it reads its control address and says so once in the log. Information-only texts (`InfoOnlyText`, `TextState`) are sensors, never text entities. |
| alarm_control_panel | One alarm panel per burglar alarm block (`Alarm`), the device's main entity. Its state is only ever what the Miniserver reported: *unknown* until the block first speaks (never an assumed disarmed), *triggered* while the alarm level is 1 or above whatever the armed flag says, *arming* while the exit-delay countdown runs (not armed yet, arm instant in the future: when that instant arrives the panel re-checks on its own, so it never sits *arming* if the Miniserver pushes nothing), *armed_home* when armed with movement disabled and *armed_away* when armed with movement left on — the movement flag the block reports about itself, not the last command sent. A level report the panel cannot read is ignored and the last readable level keeps showing, so a junk value can never clear a real trigger. Arm home and arm night send the armed-without-movement command (you stay inside), arm away and arm vacation the armed-with-movement one, and disarm sends off: the direction was read back from a real Miniserver on 2026-09-13 and is the opposite of what an earlier revision of the legacy integration did. `level`, `next_level`, `armed_at`, `next_level_at` and `armed_delay` ride along as attributes; `armed_delay` is the whole window between the two timestamps (arm instant to scheduled next level — the library's `alarm_delay`: `nextLevelAt − armedAt`), not a seconds-remaining countdown. A block marked secured asks for the visualisation password on arm *and* disarm — in the format of the *Code format of secured alarms* option, text by default so a password containing a letter is not rejected before it reaches the Miniserver; an unsecured block asks for nothing regardless of the option. This integration writes the code to no log, attribute or diagnostic, but Home Assistant itself does handle it: see *The code of a secured alarm* below. The panel cannot raise the alarm (no documented command does that) and never silences it: stopping the siren is the *Acknowledge* **button** on the alarm device, not a panel action. |
| media_player | One music player per music-server zone (`AudioZoneV2`), the device's main entity. Its state is only ever what the zone reported: *unknown* until the zone first speaks, *playing*, *paused* or *idle* from its play-state word (an unreadable play state shows *unknown*), *off* only when the zone's own power state says so — never an assumed state and never a state painted from a command that was merely sent. The zone is reachable only while its music server **and** its client both report online; while it is not, two diagnostic sensors beside it — *server state* and *client state*, words from the documented code table, the client knowing *updating* too — stay readable and say why, which is the moment the player's own attributes are hidden. Volume moves on one mapping (the zone's 0-100, Home Assistant's 0-1); a negative pushed volume is *no volume*, not zero, and `max_volume`, `volume_step`, `bluetooth` and the zone's own `is_locked` ride along as attributes once reported, while the group name and whether the zone has a usable output come from the block's own details and are there from the start. A zone whose volume is wired to external up/down pulses gets no slider at all — the documented rule says it takes steps instead of values — only *volume up* and *volume down*, with an absolute request refused by a translated error rather than sent silently dead; whether such a zone would have taken an absolute request anyway is still an open hardware check. *Stop* sends *pause* and then shows what the zone pushed, never a painted *stopped*. `play_media` plays a favourite by number only (content type `favorite`, the favourite id the zone uses, 0 included; a name is refused with an error that says what to pass; which numbers real projects carry is still an open hardware check). The power button, mute, source selection, the source and favourites lists and now-playing metadata are **not** offered: Loxone documents none of these, and open hardware checks have not shown them working; text-to-speech exists on the wire, but its Home Assistant action waits for a live check; presence is a switch on the zone's device and a Bluetooth switch is not offered yet — neither is a media control. |
| camera | One camera per intercom that can deliver video: every `Intercom` (v1) and every `IntercomV2` that reports an `address` or belongs to a trust member through `details.trustAddress` (v2). The video source is read, not assembled: v1 reads it through an encrypted `securedDetails` request at connect time and substitutes the `cloudDNS`/`remoteConnect` placeholders with what this very connection resolved — today that is a local plain-HTTP connection dialled by IP address (an HTTPS dial at an IP is rewritten to the DynDNS host by the library and resolves nothing) or a cloud connection that adopted the DynDNS host, and every other connection kind leaves the placeholders standing and the camera without a source, a mapping recorded by live checks — v2 builds it from the address the intercom itself pushed — or, for a trust member, from the trust address in its details, which outranks it (the local address would reach the wrong device) — an address of `0` or empty is *no source*, and no host name is ever invented. The view is proxied by Home Assistant (MJPEG), so the URL and the video credentials stay inside: no stream feature, no `stream_source`, no URL or credential in any state, attribute, log line or diagnostic, and the credentials are dropped on every disconnect and re-read when the connection returns. A v1 stream can include its own login. A v2 address can end in a single slash. The camera skips alert images outside the stream’s scheme, host and effective port. Camera requests do not follow redirects. The still shown in a card follows the documented order — the stream URL read once when it answers as an image content type, then the alert image from the secured details, then the first complete frame of the stream, waited for with a bound — and an unreachable device is simply *no image*: the integration never requests a path no document names. The camera is *unavailable* with one log line naming which condition holds (disconnected, details not arrived, details could not be fetched, no address reported yet, source unresolvable), a rejected credential is surfaced once per connection, not per retry, and the only extra attribute is the v2 device state (*ok*, *rebooting*, …). Two-way audio is not offered. Whether the v1 credential pair rides as a header, whether the v2 stream is readable unsigned, and the exact still spellings are open live checks for volunteers with intercoms. |
| weather | One weather entity on the Miniserver itself — the (cloud) weather service you configure in Loxone Config — and none at all until the service delivers its **first weather table**. The configuration carrying a weather service is not that evidence: a Miniserver can carry the weather-service section with no weather subscription, so no table ever arrives, and an entity built from the section alone would sit *unknown* forever (recorded on hardware 2026-11-20). That holds after every restart and reload too: the entity comes back with the first table of the new connection, under the same entity id, with its history and your name, area and enabled setting, never as a duplicate. Until that table arrives Home Assistant lists the entity as no longer provided (*unavailable*), never as *unknown*; on a Miniserver that never sends weather data, such as one where an earlier version created the entity from the section alone, delete it from its settings. A Miniserver whose configuration carries no weather service at all never gets one, and a weather entity an earlier setup left is removed once the weather service is gone from the Loxone program. Its current conditions are the **first entry of the pushed `actual` table** and its forecast is the pushed `forecast` table, the documented 96 hours: nothing is polled and nothing is commanded (the service is configured in Loxone Config), every table replaces the previous one wholesale, and a new forecast is pushed to Home Assistant's forecast listeners so a forecast card refreshes without polling. The condition follows the **numeric weather-type id**, never the localized texts the Miniserver also ships — those are in the project's language, so a German or French project reports the same conditions here; an id the library does not know publishes no condition and keeps the raw `weather_type` attribute. Units are read from the weather service's own formats with the shared unit rules (a bare `°` follows the Miniserver's temperature unit); a quantity whose format carries no unit the integration can name is left unpublished rather than shown with a guessed one. The forecast reads its l/m²·h intensity as **millimetres for the entry's hour**, and the current conditions carry **no precipitation**: the entry value is a rate, and precipitation on a weather entity is an amount. `last_update`, `weather_type` and `solar_radiation` ride as attributes; the entity is *unknown* until the first table arrives and *unavailable* while the connection is down; a drop forgets both tables, so after a reconnect it is *unknown* (and the forecast empty) until a table arrives on the new connection. Which condition word each id means, whether the hourly entries are gapless, and whether the wind direction arrives in degrees are still open hardware checks, as is the forecast's wall clock. |

## Sending values to Loxone

Getting a Home Assistant value into a Loxone program — a temperature from a Zigbee
sensor, an electricity price, presence from a phone — without writing an automation
and without touching the Loxone program. This is a **value link**: it reads one Home
Assistant entity, reshapes the value and writes it into a Loxone **virtual input**
through the same documented command API every other part of this integration uses.
Nothing is uploaded to the Miniserver's program, no project file is touched and no
extra credentials are needed.

Add one on the integration's page: **Settings → Devices & Services → Loxone
Miniserver → Add a value link**, under the Miniserver's entry. It asks three
questions and can be edited or removed again on its own afterwards.

1. **The source** (*Source entity*, plus an optional *Attribute*). Any Home
   Assistant entity; the attribute name makes the link read that attribute instead
   of the state (for example `temperature` on a weather entity). An entity that is
   *unknown* or *unavailable*, and an attribute that is not there, send nothing: a
   link never invents a value.
2. **The target** (*Loxone input*). A virtual input of this Miniserver, listed by
   name with its room beside it. Only the block types a virtual input is visualised
   as can be chosen — slider, switch, push button, text input and the analog rocker —
   and a control the project marks read-only, or that logic has locked in the
   meantime, is not offered: the Miniserver ignores a command to a locked control, so
   such a link would only look broken.
3. **The transform** (*Scale*, *Offset*, *Minimum interval*). For a number, a
   multiplication and an addition, and the shortest gap between two sends in seconds
   (5 by default). For a switch or a push button, only the interval: *on* sends the
   switch's on command, *off* its off command, and a push button takes one impulse on
   *on* and nothing on *off*. For a text input, only the interval; the text is cut to
   the input's own length limit.

A value that has not changed is not sent again, and a burst of changes is held to the
interval with only its newest value kept — a price sensor that updates ten times a
minute sends once every interval, not ten times. An impulse to a push button is the
exception: an impulse is an edge, not a level, so a real *off → on* transition of the
source sends one, still held to the interval — while a source that is merely *already
on* never presses: not when the link is set up, not after a restart or reconnect, and
not when only the source's attributes update. Nothing is sent while the Miniserver
is unreachable, and when the connection comes back the current value is sent once
more, so a dropped socket or a Miniserver reboot cannot leave a virtual input holding
a value Home Assistant no longer has.

**Example — an outdoor temperature into the program.** The Miniserver's program has a
"Virtual input (Slider)" called `Outside OA`, range 0-40, step 0.5. Add a value link
with source `sensor.outside_temperature`, no attribute, that target, scale 1, offset
0, interval 300 seconds. When the sensor reports 21.37 the link rounds it to
the input's step and sends 21.5, which the block then reports back. Set the
offset to 1 and every value
goes out one degree higher. To feed a Loxone logic input instead, target a *Virtual
input (Switch)* from a binary sensor: *on* closes it, *off* opens it.

**Did it arrive?** Every send is checked against what the Miniserver reports for that
control afterwards, because an accepted command on its own proves nothing. Each link
carries a diagnostic sensor on its target control's device, *off* by default: enable
it to see the last value the link sent, when it sent it, and whether the Miniserver
confirmed it (the `result` attribute). Each send answers for itself: one accepted send
whose value the control never reports reads *unconfirmed* right there, and
`unconfirmed_sends` counts how many in a row that has been — from three in a row the log
says so, once. A later send the control does answer starts that record over. A push
button is the one exception: its
reported state is a momentary press echo, so an impulse to one is never checked and
its link shows *no read back* instead.
That is not necessarily a fault — a program that reads the input and never writes it
back looks exactly the same from here — so it is shown as a reading rather than
reported as a problem to fix. Retarget the link or remove it if it was meant to do
something.

Two things a value link does not do: it never rewrites the Loxone program (that is
what other tools do, and it is out of scope here), and it takes no template — the
transform is a multiplication and an addition, nothing more. Build what you need in
Home Assistant — a template sensor is a fine source — and link *that*.

## Triggers, conditions and actions

**Triggers.** This integration ships no standalone triggers of its own; the automation building block is the **event entity**. In the automation editor pick the entity and choose *Event received*, then the event type (in YAML, a `trigger: event.received` that targets the entity). The event entities and the event types each one fires:

| Event entity | Event types | Entity state |
|---|---|---|
| Doorbell (intercom) | `ring` | enabled |
| NFC access (keypad/reader) | `access_granted`, `access_denied`, `access_first_factor`, `access` | enabled |
| Alarm level | `alarm`, `cleared` | enabled |
| Notifications (on the Miniserver hub device) | `notification` | enabled |
| Tracker entries | `entry` | **disabled by default** (chatty — enable it if you use it) |
| Push button presses | `press` | **disabled by default** (chatty — enable it if you use it) |

Events are edges, never levels: after a start, a reconnect or a redeploy the integration baselines the current state and fires nothing, so an automation does not ring for a doorbell that rang while Home Assistant was down. NFC codes, tags and history lists never reach a state, attribute or event. No device triggers: automations use the entities.

**The code of a secured alarm.** The code you type, or that an automation passes to an `alarm_control_panel` action, is the visualisation password of your Miniserver user. Home Assistant puts the data of every action call it accepts on its event bus as a `call_service` event *before* this integration receives the call, so this integration cannot remove the code there. With the default settings the recorder then stores that event, code included, in your database. To keep the code out of the database, exclude action calls from the recorder:

```yaml
recorder:
  exclude:
    event_types:
      - call_service
```

This leaves every action call out of the recorded events, not only the alarm's; entity history is not affected. Calls recorded earlier stay in the database until the recorder purges them. A backup that contains the database keeps them longer: purging does not change a backup, so they stay in it until that backup is deleted, by you or by your backup retention setting, at every location it was copied to. The exclusion covers the database only: automation and script traces keep the data of the calls they made, anything that listens to the event bus sees the code, and Home Assistant's own debug log can show the data of a call it rejects. Reference the code with `!secret` in YAML automations, and remove traces and debug logs that contain it before you share them. If the code may have been shared, change the visualisation password in Loxone Config.

**Conditions.** None of its own: state and numeric-state conditions read the entities directly.

### NFC access and privacy

Open **Settings → Devices & services → Loxone Miniserver → Configure → Entities**
and turn **Show NFC user names** on or off for that Miniserver. New entries,
including new takeovers, start with names off. Entries you already had keep
names on after the update so existing automations continue to work.

With names off, the last-user sensor keeps its entity ID and shows *unknown*.
The last access time, code change date and device status still work. Access
events keep their type and omit the `user` attribute, including when Home
Assistant restores the last event after a reload.

With names on, anyone who can read the sensor can see the latest name,
which may appear as soon as the entry reloads. The access event entity stores
the time and type of the last access and the name from that access, if
available. Home Assistant can restore this event after a restart. Recorder
can keep a history of who accessed the reader and when. Turning names off
does not erase existing history.

To keep these entities out of Recorder, replace the example entity IDs with
your own and merge this into `configuration.yaml`. Restart Home Assistant
after editing. If you use [legacy compatibility](#legacy-compatibility),
also exclude the bus events listed there.

```yaml
recorder:
  exclude:
    entities:
      - sensor.garage_keypad
      - event.garage_keypad_access
```

### Actions

Five actions. They belong to the integration as a whole, not to one Miniserver:
they stay registered after the last Miniserver is unloaded and then answer that
the entry is not loaded, so an automation never calls an action that vanished.

Every raw command **awaits the Miniserver's reply** and fails with a readable
error when the Miniserver refuses. A reply of `Code 200` is a receipt, not
proof: an unknown command answers `Code 200` too, so the entity's *state* stays
whatever the Miniserver pushes and the raw actions make no claim about it.

#### `loxone_miniserver.send_command`

Sends one command to one control — the escape hatch for a control the
integration does not model. Admin-only. Give it **exactly one target** and a
value (a single id; the one-element list a YAML `target:` block produces is
accepted too, several ids are refused — one call commands one control):

| Field | Meaning |
| --- | --- |
| `uuid` | The uuid of a control of one of this integration's entries. Given alone, it must be found on exactly one connected Miniserver; on two, it is ambiguous and refused. |
| `device_id` | A device of this integration (a control device names its control). |
| `entity_id` | An entity of this integration; its device names the control. |
| `config_entry_id` | Optional with `uuid`: names *which* Miniserver to address. |
| `device` | Deprecated spelling accepted during the compatibility window: it holds an **entity id**; a call using it works and leaves a repair issue asking you to rename it to `entity_id`. |
| `value` | The command, as Loxone documents it: `On`, `off`, `12.5`, `Stop`. A value that is not a well-formed command is refused before anything is sent. |

The call returns the reply's LL `Code` as a response (`code: 200`) — a receipt,
not proof, as above. Refused without a request being sent: a uuid that is on no
connected Miniserver, a control the project marks read-only, a control logic has
locked, a device of another integration, a uuid two Miniservers both claim.

```yaml
actions:
  - action: loxone_miniserver.send_command
    data:
      device_id: 4b2f4a24e5a24f06a88f8e1e12b443c1
      value: Pulse
```

#### `loxone_miniserver.send_secured_command`

The same fields as `send_command` — `config_entry_id`, `uuid`, `device_id`,
`entity_id`, the deprecated `device` spelling it accepts during the
compatibility window, and the required `value` — for a control the project
marks *secured*, plus the visualisation password as `code`, sent over the
secured path.
Admin-only. This integration never logs, echoes or stores the password — it is
used for that one command and appears in nothing this integration writes; a
wrong password fails with its own readable error. Home Assistant itself is
less quiet: a call that fails validation is debug-logged with its data, and
every accepted call is fired on the event bus with its data (traces and
`event_log`-style recorders keep what the bus sees). Put the password in
`secrets.yaml` and reference it with `!secret`. The recorder cannot leave out
one action: it can only exclude every action call
(`recorder: exclude: event_types: [call_service]`), and automation traces keep
the call data either way.
A secured control *refuses* the plain `send_command`; it has to be
driven through this action.

```yaml
actions:
  - action: loxone_miniserver.send_secured_command
    data:
      uuid: 00000000-00000000-000000000000d5a1
      value: Arm
      code: !secret loxone_visualisation_code
```

#### `loxone_miniserver.enable_sun_automation`, `loxone_miniserver.disable_sun_automation`, `loxone_miniserver.quick_shade`

Switch the Jalousie sun automation back on or off, or start a one-shot shade
move, on **cover** entities of this integration. No fields beyond the target.

The sun-automation **select entity** (entity name *Sun automation*, offering Off, Auto and Shade)
is the primary control, because it shows what the blind reports; these actions
stay for the automations that were written against the old integration and ride
the same command path. `shade` there is a one-shot too: after the move the
dropdown shows the mode the blind reports back, not a stuck `shade`. A `Gate`
or motorised `Window` is not a Jalousie and answers Home Assistant's own *"does
not support this action"*; a Jalousie whose sun automation is not configured in
Loxone Config, or without slats for a shade, answers with its own refusal —
never a silent success. Covers the action cannot do are refused **only when
you name them**: an automation over `all`, an area, a device or a label skips
them silently and commands the Jalousies it did reach, exactly like Home
Assistant's own cover actions skip a feature an entity does not have.

```yaml
actions:
  - action: loxone_miniserver.quick_shade
    target:
      entity_id: cover.living_blind
```

Only administrators can run `loxone.sync_areas`, which can create areas and move devices across all loaded entries.

The legacy `loxone.reload`, `loxone.sync_areas` and `loxone.refresh_token`
services have **no** new-domain equivalent: reload is Home Assistant's own
`homeassistant.reload_config_entry` action (the *Reload* on the integration
page), area creation happens at setup and is an
option, and the access token refreshes itself. For an entry that took over
the old integration, compatibility aliases keep those old names answering
while the entry's *legacy compatibility* option is on; a fresh installation
never has them. The integration never switches the aliases off by itself: one
Home Assistant minor release after the takeover a repair issue asks you to
rename the calls, and only a later integration release removes the aliases.
The old `loxone_event` and `loxone_nfc_auth` events replay under the same
option.

## Examples

### Doorbell → notification

**In the UI:** New automation → *Trigger* → **Entity** → the doorbell event entity → *Event received* → event type *Ring*. Add an *Action* → **Notifications: Send a notification** → pick your notify service, message "Doorbell at the front door".

??? example "YAML (click to expand)"

    ```yaml
    triggers:
      - trigger: event.received
        target:
          entity_id: event.front_door_doorbell
        options:
          event_type: [ring]
    actions:
      - action: notify.mobile_phone
        data:
          message: Doorbell at the front door
    ```

### Energy dashboard from your Loxone meters

No automation needed. Each `Meter` provides a current-power sensor and total
energy sensors (the day/week/month/year totals ship disabled — enable the ones
you want). Then go to **Settings → Dashboards → Energy → ⚡ Electricity grid**,
and pick the meter's power sensor for *grid* and its energy totals for the
consumption/production entries. Home Assistant graphs and prices what the
Miniserver already measured; the values arrive by push, so the dashboard needs
no polling integration.

### A Loxone mood as a scene, callable by voice

Every mood of a lighting controller is a scene entity, named exactly as Loxone
Config names the mood. Nothing to configure: expose the scene to **Home
Assistant Voice** (default unless you opted out) and say *"turn on Movie
night"*, or call **`scene.turn_on`** in any automation. Activating a mood sends
the command and waits for the Miniserver's reply — if the Miniserver refuses,
the scene activation says so instead of pretending.

??? example "YAML — run the mood when the media starts (click to expand)"

    ```yaml
    triggers:
      - trigger: state
        entity_id: media_player.tv
        to: "playing"
    actions:
      - action: scene.turn_on
        target:
          entity_id: scene.living_room_movie_night
    ```

### A one-shot shade move from any trigger

The *Quick shade* action starts one shaded move and leaves the sun
automation in charge afterwards — handy when the trigger is something Loxone
does not see, like an electricity price peak.

??? example "YAML — shade when the price peaks (click to expand)"

    ```yaml
    triggers:
      - trigger: numeric_state
        entity_id: sensor.electricity_price
        above: 0.40
    actions:
      - action: loxone_miniserver.quick_shade
        target:
          entity_id: cover.living_blind
    ```

### Feeding a Home Assistant value into the Loxone program

Use the **value link** (the value picker): *Settings → Devices & Services →
Loxone Miniserver → Add a value link*. Example — a Zigbee outdoor temperature
into a virtual slider input, so the Loxone program shades the blinds by real
outside temperature:

- **Source entity:** `sensor.outside_temperature`
- **Loxone input:** *Virtual input (Slider)* "Outside OA"
- **Scale** 1, **Offset** 0, **Minimum interval** 300

No automation and no YAML: the link sends on change, holds bursts to the
interval, and a diagnostic sensor shows whether the Miniserver read the value
back. See [Sending values to Loxone](#sending-values-to-loxone) for the whole
feature.

## Data updates

- **Push, not polling.** After logging in, the integration subscribes to each entity's own state uuid and receives every change the Miniserver sends. There is no update coordinator and no polling timer for control state; the only request the integration makes on a timer is a 15-minute health pass reading `/jdev/sys/info` for the health sensors (the traffic sensors' 1-minute sampler only reads the counters the push stream already delivered — no device request). On a Miniserver whose user rights refuse that read — seen on a Gen 1 — the health sensors show *unavailable*, one repair issue names the missing right, and the pass asks again only after each reconnect; nothing else changes (Troubleshooting). The only `PARALLEL_UPDATES` effect is command serialisation per platform, the accepted cost of not racing one Miniserver.
- **Keepalive and the watchdog.** The connection is kept alive every 30 seconds; when nothing at all arrives for 90 seconds the library treats the connection as dead and reconnects. Reconnects back off from one second up to a five-minute cap, each wait scaled by a random factor between 0.5 and 1, and recovery needs no action: entities become unavailable while the connection is down and come back on their own. Losing and restoring the connection is each logged once, at info.
- **Tokens renew themselves.** The session refreshes its own access token and stores the new validity without reloading the entry; refusing credentials (a changed password, a blocked or disabled user) opens the reauthentication flow instead of retrying blindly.
- **The structure follows the Miniserver, in seconds and without a restart** — see the paragraph below for exactly how far it follows. The structure file itself is fetched only when the Miniserver answers a new version token, so restarting Home Assistant with an unchanged project downloads nothing.
- **States are reports, never guesses.** An entity stays *unknown* until the Miniserver reports a value, and a sent command never paints a state.

A deployed change to the Loxone program is followed within seconds, without a restart: new blocks appear as devices with their entities — when blocks arrive the integration quietly reloads itself once, so what appears is exactly what a restart would build — and removed blocks and their entities go away within the same rules the automatic cleanup sets below. Renamed or re-roomed blocks are followed — your own device name and your own area placement always win over the structure. An entity stays unknown until the Miniserver reports a value; the integration never assumes one from a command. Registry leftovers of blocks that the structure file no longer mentions anywhere are cleaned up automatically, and so is a device of this Miniserver that carries no entity at all, from any integration (for example one an earlier version made for a block whose entities now sit on another device) — the Miniserver's own device, a device another one (of any integration) is listed under, a device with child devices, and this Miniserver's part of a device Home Assistant split from one shared with another integration stay; such an empty device can also be deleted by hand from its device page, a device that still carries an entity or a listed device never, and nothing while a takeover review is open; if such leftovers would be more than half of everything the check judged, nothing is removed and a single warning is logged instead — a structure caught mid-upload is not a reason to empty the registry. The structure file is downloaded only when the Miniserver answers a new version token, so restarting Home Assistant with an unchanged program does not fetch it again.

## Known limitations

- **A ventilation cannot be turned off from Home Assistant yet.** Setting a speed starts the timed override; a durable stop is not offered until a live check confirms how a stopped unit reports. Presets cover *Automatic* and the project's own timer profiles.
- **A gate's position is shown but cannot be set** until a live check confirms the position command; open, close and stop work.
- **Room controllers:** *heat* and *cool* are shown but not yet settable (their writes wait for live checks), as do the economy temperatures and the building-protection target — a write to any of them refuses with a clear error instead of guessing. The legacy (non-V2) room controller is read-only until its live check closes.
- **Audio zones are players, not a media system.** Power, mute, source lists and now-playing metadata are **not** offered (Loxone documents no command for them; open hardware checks have not shown them working); text-to-speech waits for a live check. `play_media` plays a favourite by number only. A zone whose volume is wired to external pulses gets up/down commands instead of a slider.
- **A scene light's scene list is read-only:** picking a scene is refused until a live check confirms which scene command the block accepts.
- **The alarm panel cannot raise the alarm** (no documented command does it) and never silences a siren — stopping the siren is the *Acknowledge* button on the alarm device.
- **No image, lock or valve platforms in 1.0:** they are not set up at all —
  the doorbell snapshot needs a library file fetch that is not exposed yet
  and whose live behaviour is still open, and the lock and valve
  support is parked. Controls of those kinds follow the unsupported-control
  rules above.
- **Weather appears only when the Loxone weather service delivers its first table** — a configured weather section alone is not evidence. Nothing about the weather service is polled or commanded from Home Assistant; configure it in Loxone Config.
- **Intercom cameras are proxied MJPEG.** The v1 video source depends on how Home Assistant reaches the Miniserver — some connection kinds leave the source unresolvable, and then the camera is simply unavailable (the mapping is recorded by live checks).
- **Value links take no templates.** The transform is one multiplication and one addition; build anything cleverer as a template sensor in Home Assistant and link that.
- **Firmware below 10.2 is refused**: adding such a Miniserver fails on the form, an existing entry raises the repair issue, and the [compatibility matrix](compatibility.md) states which generations have real evidence and which are untested.
- **No YAML configuration mode.** The integration is configured in the UI only; leftover `platform: loxone` YAML belongs to the old integration and is listed for removal after a takeover.

## Legacy compatibility

What keeps working for an installation that was taken over from the old `loxone`
integration, and for how long.

A taken-over entry starts with the compatibility switch **on** (configuration →
Miniserver → Configure → *Legacy compatibility*). While it is on:

* The old `loxone.*` actions still answer, one by one forwarding to the new
  equivalents; they exist so existing YAML and automations keep running while
  you rename them.

  | Old action | Use instead |
  |---|---|
  | `loxone.event_websocket_command` | `loxone_miniserver.send_command` |
  | `loxone.event_secured_websocket_command` | `loxone_miniserver.send_secured_command` |
  | `loxone.enable_sun_automation` / `loxone.disable_sun_automation` / `loxone.quick_shade` | the same-named `loxone_miniserver` actions, or the sun-automation select entity |
  | `loxone.reload` | Home Assistant's `homeassistant.reload_config_entry` action (or the **Reload** button on the integration page); the alias itself is callable too and resolves the old entry id while the switch is on |
  | `loxone.sync_areas` | the *create areas* option — areas already follow the Loxone rooms on every setup and reload |
  | `loxone.refresh_token` | nothing: the session renews its own token, the alias just answers |

* The `loxone_event` bus event fires again per pushed value (payload: that one
  value's uuid plus the old entry id) and `loxone_nfc_auth` fires per reader
  authentication. NFC codes, tags and history states are never in any payload.
  With **Show NFC user names** off, the bridge skips the reader's last-user
  value in `loxone_event` and sets `user` to `null` in `loxone_nfc_auth`.
  Move automations that trigger on these events to the named event entities.
* Events you fire yourself — `loxone_send` and `loxone_send_secured` — are
  honoured again, with the new validation: an unknown uuid, an ambiguous uuid
  (present on two Miniservers) or a malformed value sends nothing and says so.
* The entities of this entry carry the fixed attributes the old integration
  put on every state — `uuid`, `device_type`, `state_uuid`, `room`, `category`
  — so automations that read them keep working. A fresh installation does not
  show them on the state: they never change and belong to the device. The
  three technical ones (`uuid`, `device_type`, `state_uuid`) travel in the
  device's **diagnostics download** instead; `room` and `category` are names
  from your Loxone project and are left out of diagnostics (the device's area
  and the entity's name already show them). The states carry
  the lock attributes (`locked`, and `locked_by` and `lock_reason` while
  locked) and each platform's own. None of these names is ever recorded in
  the history.

**Event privacy.** Both `loxone_event` and `loxone_nfc_auth` reach the Home
Assistant event bus and can be stored by Recorder. Even with NFC names off,
other text values and reader names can be personal. Your own `loxone_send`
and `loxone_send_secured` events also reach the bus and Recorder, even if
the integration ignores them. The secured event contains the visualisation
password. Disabling compatibility cannot remove events your automations fire.

Replace `loxone_send_secured` with the admin action
`loxone_miniserver.send_secured_command`. A repair appears for the receiving
entry when the event is used and clears on unload. The action also puts its
data on the bus as `call_service`. Excluding that event affects **all** action
calls. Recorder exclusions do not hide data from bus listeners or traces.

Merge the following with any existing Recorder exclusions in
`configuration.yaml` and restart Home Assistant. The entity exclusions in
[NFC access and privacy](#nfc-access-and-privacy) can go under the same
`exclude` key.

```yaml
recorder:
  exclude:
    event_types:
      - loxone_event
      - loxone_nfc_auth
      - loxone_send
      - loxone_send_secured
      - call_service
```

While an old `loxone` entry is loaded or enabled, it keeps its
own name space: the aliases do not register beside it, and the compat events
stay silent. Turn the switch off as soon as your automations are renamed:
switching it off removes the aliases and the compat events at once. One Home
Assistant minor release after the takeover a repair issue reminds you; the
integration never switches the shim off by itself, and only a later integration
release removes it. Fresh installations never see any of this.

While the switch is on the entry also carries a standing repair card that
names the end of all of this: the `loxone.*` actions, the `loxone_event` and
`loxone_nfc_auth` events, the `loxone_send` and `loxone_send_secured` events
your automations fire and the static attributes belong to this custom
integration alone, and they stop the moment its folder is removed and the
built-in Loxone Miniserver integration takes the same entries over. Before
that removal, follow the table above: some old actions have a
`loxone_miniserver` replacement, `loxone.reload` becomes Home Assistant's
reload of the entry, `loxone.sync_areas` the *create areas* option and
`loxone.refresh_token` nothing; update the automations that listen for or
fire the legacy events or read the static attributes. Doing that before the
removal is what makes the move silent; switching the option off closes the
card with everything else.

## Troubleshooting

| Symptom | Description | Resolution |
|---|---|---|
| **Failed to connect** during setup | Home Assistant could not connect to the Miniserver. | Make sure the Miniserver is running and check the host, port and HTTPS setting. |
| **Invalid authentication** during setup | The Miniserver refused the credentials. | Check the username and password. The username is case-sensitive. |
| **Unexpected error** during setup | Home Assistant encountered an unexpected error. | Check the Home Assistant logs for details. |
| A Miniserver says "firmware too old" on setup | Adding a Miniserver below 10.2 fails on the form; an already configured entry that meets such firmware raises the repair issue "*The Miniserver firmware is too old*" | Update the Miniserver with Loxone Config, then reload the entry; the issue clears itself on the next connection |
| A Miniserver starts asking you to log in again and a password you are sure of keeps failing | The Miniserver **blocked the user** after repeated failed logins (websocket close 4003). Retrying now makes the block longer, not shorter | Stop retrying; let the block expire (or re-enable the user in Loxone Config), then reauthenticate with the correct password once — user names are case-sensitive |
| Reauthentication answers that the user is disabled | The **user is disabled** in the Miniserver (websocket close 4006) | Enable the user in Loxone Config, then reauthenticate |
| "No event slot free" repair, states stop updating | All of the Miniserver's 31 visualisation event slots are in use (websocket close 4008) | Close visualisation clients you do not need; the integration reconnects by itself and clears the issue |
| "The Miniserver password is considered unsecure" repair | The token was issued for a password the Miniserver flags as unsecure (`unsecurePass`) | Choose **Submit** on the repair: set a better password for the user in Loxone Config first, then reauthenticate in the form that opens |
| "HTTPS certificate is expired" repair | The Miniserver reports its HTTPS certificate expired (`httpsStatus` 2) | Renew the certificate in Loxone Config; the repair clears after the next connection that sees a valid certificate |
| "A different Miniserver answered than this entry belongs to" repair on a failing entry | The device answering at the entry's address reports another serial — usually because the hardware was replaced, sometimes because the address points at a different box | If it is the new hardware: choose **Submit** on the repair and verify the serial before entering your password — the entry moves to the new Miniserver and the entity ids and history stay. If it is not: fix the address (the entry's *Reconfigure*) and the repair goes away as soon as the entry's own Miniserver answers again. The initial setup probe can identify a replacement without using the stored credentials |
| "The Miniserver refuses the system-information read for this user" repair, and the health sensors on the Miniserver device are *unavailable* | Older boxes (observed: a Gen 1 on firmware 17.3.11.10) refuse `/jdev/sys/info` to the app token of the integration's user — LL Code 403; the same user with a password reads it fine, so the **user's rights**, not the password, are the problem and reauthenticating changes nothing. Only the sensors built on that read are affected; entities, actions, the Message Center and diagnostics keep working, and the integration stops re-asking until the next reconnect | In Loxone Config, give the user Home Assistant signs in with the right to read the system information (or add a user that has it and reauthenticate with it), then reload the entry; the repair clears and the sensors report the counters on the next successful read — or leave it: those diagnostic counters are the only casualty |
| A Message Center entry shows as a repair issue | The Miniserver's Message Center holds an open error or critical entry (the per-block sensor shows the counts) | Resolve it in the Message Center (Loxone Config or the Loxone app); the issue disappears once the entry no longer shows as open |
| A "takeover review" repair lists automations and scripts | After a takeover, automations still call old `loxone.*` actions, trigger on the old `loxone_*` events, reference the old auto-created groups or read event data keys the compatibility bridge does not replay; each line links to the editor that fixes it. Automations and scripts belong to the install, not to one Miniserver: a house with two taken-over entries lists the same automation on both reviews, and fixing it once clears it from both. The old service names keep answering through the compatibility window - one Home Assistant minor release after the takeover - and are never switched off by the integration itself: the end of the window brings a repair issue, and only a later integration release removes them; the old events replay only while the entry's legacy compatibility option is on | Fix the items in the automation and script editors (reloads rebuild the list automatically), then choose **Submit** on the repair: Submit accepts the "not continued" records and the dropped groups while the scan list is empty, and the report closes once every list on it runs empty |
| Want to report a problem or check the box | Entry diagnostics (Settings → Devices & services → Loxone Miniserver → the entry's ⋮ menu → Download diagnostics) carry versions, connection counters, the token's remaining validity as a relative time, a structure summary and the last `/jdev/sys/info` health pass — serial, names, rooms, credentials and NFC codes are redacted or left out | Prepare the file as the next row says, then attach it to the report; System Health shows per-entry reachable/connected/firmware without any personal data |
| Want to share a diagnostics download in public | Home Assistant adds two things this integration cannot redact. The **file name** of a *device* download contains the device's name, which is the control's name or the Miniserver's name from your project. The `issues` part lists the id of **every** open or ignored repair of this integration, of all its entries; the id of a *Message Center entry on the Miniserver* repair ends in the uuid of that message, which can contain the serial number of a Miniserver | Before you share it: rename the file of a device download, then open the file and remove the whole `issues` part, or read every id in it first. Searching for one serial number is not enough: an id can be of another entry, contain the serial of a Miniserver you replaced, or spell it in other letter case |
| Need to see what the Miniserver and the integration are doing | Two loggers carry everything: the integration and the library | Set them in `configuration.yaml` and restart — passwords and tokens are never logged by either: `logger: logs: custom_components.loxone_miniserver: debug aioloxone: debug` (turn it off again afterwards; attach the log *and* the diagnostics file, prepared as the row above says, to a report) |

## Removing the integration

**Token cleanup.** The integration tries to revoke unused tokens from takeover previews and cancelled replacement checks while the session is open. It never signs in with a password to clean up old tokens. With the current connection library, tokens from a previous login or a deleted entry can stay valid until they expire. Review and remove unwanted visualisation tokens in Loxone Config. Takeover never copies or revokes the old integration’s token.

**To remove one Miniserver:** Settings → Devices & Services → the entry → three-dot menu → **Delete**. Home Assistant removes the entry's entities and devices — including the diagnostic leftovers of unsupported controls — and the repair issues raised for the entry, which are bound to it. A routine reload keeps the token. Control *history* stays in your recorder under the removed entities' old ids, and Home Assistant keeps the identity of removed entities for 30 days, so a reinstall within that window can be less work.

**What stays behind, on purpose** (everything the integration itself created,
including the **value links**, goes with the entry: links stop sending as soon
as the entry is unloaded):

- the **Loxone user** you created for Home Assistant (see Prerequisites) — it is part of your Loxone project; delete or disable it in Loxone Config if you do not want it any more;
- after a takeover, the **old integration's session token**, which this integration never copied and therefore cannot delete — Loxone Config lists stored visualisation tokens, and tokens expire by themselves;

**A taken-over legacy `loxone` entry:** use the rollback repair while the old entry exists ([migration guide, section 6](migration.md#6-roll-back)). And when you leave the integration for good, remove the old `loxone` entry via the finish repair first and uninstall the old integration afterwards ([migration guide, section 5](migration.md#5-watch-then-finish)). **Do not delete the new entry to undo a takeover:** the takeover moved every entity onto it, so deleting it while the takeover is not finished deletes the taken-over entities together with your customisations of them — the old entry gets nothing back. Roll back instead.

**All Miniservers gone, integration unused?** Uninstall it in the Marketplace (Settings → Devices & Services → Marketplace → Loxone Miniserver → Uninstall) after deleting its entries. Remove the two `logger:` keys and any `recorder:` exclusions you added for it.
