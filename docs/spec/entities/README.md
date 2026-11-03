# Entity behaviour specification (WP-R phase R.5a)

Prose behaviour specification for the entity layer of the `loxone_miniserver`
integration. It replaces the legacy implementation as the source implementers
of packages B.6–B.30 and C.1–C.9 are allowed to read: an implementer works from
these files, `docs/contract.md`, the Loxone documents and the live-check
results — never from the legacy code.

Nothing here is code, and nothing here quotes or paraphrases the expression of
another implementation. Interface facts are stated plainly, because a rewrite
that must interoperate with existing user data has to reproduce them exactly:
unique-id strings, attribute names, Loxone state/type/command names, service
and event names, config-entry keys. Behaviour rules are written as the
*intended* behaviour. Where the only source for a rule was "the old code did
it", the rule is tagged **[I]** and has a live-check entry in
[`../../../LIVE-CHECKS.md`](../../../LIVE-CHECKS.md) with id `LC-R.5a-<n>`.

## Files

| File | Covers | Platforms / packages |
|---|---|---|
| [`foundation.md`](foundation.md) | Everything every platform shares: identity, areas, naming, devices, state fan-out, commands, locks, units | B.5, all platforms |
| [`light.md`](light.md) | Lights: light controller and its circuits, dimmers, colour pickers, RGB scenes | B.6 |
| [`scene.md`](scene.md) | Light moods as scenes | B.7 |
| [`cover.md`](cover.md) | Blinds/shutters/curtains/awnings, gates, motorised windows, window contacts | B.8 |
| [`climate.md`](climate.md) | Room controllers (V2 and legacy), air-conditioning controls | B.9 |
| [`fan.md`](fan.md) | Ventilation controllers | B.10 |
| [`sensor.md`](sensor.md) | Numeric, text, enum and diagnostic sensors, meters and energy | B.11, B.12 |
| [`binary_sensor.md`](binary_sensor.md) | Presence, smoke, contact and status inputs, window contacts and locks | B.13 |
| [`switch.md`](switch.md) | Switches, timed switches, intercom mute, room-controller and presence overrides | B.14 |
| [`button.md`](button.md) | Pushbuttons, rocker sides, intercom outputs, answer | B.15 |
| [`event.md`](event.md) | Doorbell rings, NFC accesses, button presses, tracker lines, notifications, alarm level | B.16 |
| [`select.md`](select.md) | Radio selectors, sun-automation modes, RGB scene choice | B.17 |
| [`number.md`](number.md) | Sliders, up/down value selectors | B.18 |
| [`text.md`](text.md) | Text inputs | B.19 |
| [`alarm_control_panel.md`](alarm_control_panel.md) | Alarm blocks | B.20 |
| [`media_player.md`](media_player.md) | Audio zones | B.21 |
| [`camera.md`](camera.md) · [`image.md`](image.md) | Intercom video and bell pictures | B.22 |
| [`weather.md`](weather.md) | Cloud weather feed | B.23 |
| [`lock.md`](lock.md) · [`valve.md`](valve.md) | Why there is no lock entity; one valve per irrigation zone | B.24 |
| [`storage-layout.md`](storage-layout.md) | The legacy `loxone` domain's stored data: entry keys, versions, unique ids, device identifiers, the legacy entity contract (§3a) | C.1, C.3, C.4, B.30, C.7 |
| [`services-and-events.md`](services-and-events.md) | Legacy services and event types the compatibility shims must honour | C.6, B.28 |

## How to read the evidence tags

Same tags as `docs/rework/prompts/README.md` §4.4.

| Tag | Meaning | Source |
|---|---|---|
| **[D]** | Documented by Loxone | *Structure File* v17 (cited as `SF17 p. n`) and *Communicating with the Miniserver* v16 (cited as `CW16 p. n`) |
| **[O]** | Observed on real hardware | A recorded live check: `F#<n>` (ported from the legacy project's live-check log) or `LC-<WP>-<n>` (ours), in [`LIVE-CHECKS.md`](../../../LIVE-CHECKS.md) |
| **[R]** | Read out of Loxone Config | Reverse-engineering notes for Loxone Config 17.x |
| **[X]** | Another implementation does it this way | Loxone's own client, ioBroker, openHAB, and similar — a hint, never proof |
| **[I]** | Inferred | The behaviour has no documented or observed source. It needs a live check before it may be relied on, and it must sit behind one named helper |

A rule with no tag is a Home Assistant platform contract (from Home Assistant's
own developer documentation), not a Loxone claim.

Rules the legacy code was the only witness for are **[I]** and carry their
live-check id in the same line. Older entries already in `LIVE-CHECKS.md`
(`F#13`–`F#34`, `LC-B.1-1`) are referred to by id rather than duplicated.

**Open [I] rules added by this specification: 21** — `LC-R.5a-1` …
`LC-R.5a-18` (8 filed under *Blocking*: they decide what a command sends to
hardware or whether an entity can exist at all; inside that group the ids are
not in numeric order, as the live-check section's intro explains) plus
WP-F.7's three: `LC-F.7-1` (whether a genuine −1 can arrive on an analog
value stream, `foundation.md` §6), `LC-F.7-2` (what an installed legacy
entity really carries per frozen shape — the record that makes the §3a
parity oracle independent of the platform specs, `storage-layout.md` §3a)
and `LC-F.7-3` (the payload keys of a real `loxone_event` / `loxone_nfc_auth`
sample, `services-and-events.md` §2). Roughly half of the [I] rules in these files
instead point at an existing entry (`F#13`, `F#16`–`F#26`,
`F#28`–`F#34`) or at an open **library** entry: the message-centre
`changed` timestamp base is `LC-A.12-9` and the NFC raw timestamp format is
`LC-A.10-4` (`F#21`'s date half is open, so the epoch rules in
`foundation.md` §6 are [I], not [O]); those are listed per file in "Needs
evidence". Counts here cover WP-F.7's state of these files; F.8/F.9 report any
ids they add or drop and WP-F.10 restates this line.

## What the legacy implementation did not have

`weather`, `valve`, `camera`, `image` and `lock` did not exist as platforms.
Their files specify the behaviour the controls already feed, plus what the
Home Assistant platform requires; every rule that cannot be sourced from a
Loxone document or a live check is tagged **[I]**.

## Method

1. Read the legacy behaviour and the Loxone documents; keep the facts, drop the
   expression.
2. For every rule, find a document page or a recorded observation. Facts with
   neither are stated as intent, tagged [I], and get a live check.
3. Write the *intended* behaviour, never "the old code did X". Defects found
   are written up in each file's **Improvements** section as the behaviour the
   rewrite must have — a defect is never a requirement (WP-R §5.1 in the
   library repository).
4. Naming and identity that a takeover must reproduce are frozen and marked
   **frozen (takeover)**: changing them is only allowed inside a tested
   migration.

## Terminology

* **control** — a block in the Miniserver's structure file, identified by its
  `uuidAction` (the address commands are sent to).
* **state** — a value the Miniserver pushes, always keyed by its own uuid. A
  control's `states` map names each state (`position`, `armed`, `lastuser`, …).
* **detail** — a static configuration value of a control (`details.min`,
  `details.animation`); it does not change at run time.
* **hub device** — the Miniserver itself, device identifier `(loxone_miniserver, <serial>)` (the takeover rewrites the legacy-domain identifier's domain, never its value — `storage-layout.md` §2).
