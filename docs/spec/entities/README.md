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
[`../../../LIVE-CHECKS.md`](../../../LIVE-CHECKS.md), under this
specification's families: `LC-R.5a-<n>` or `LC-I.<pkg>-<n>` (owner decision
O8).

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
| **[O]** | Observed on real hardware | A recorded live check: `F#<n>` (the older recorded sweep) or a `LC-I.<pkg>-<n>` check of this integration (owner decision O8's prefix), in [`LIVE-CHECKS.md`](../../../LIVE-CHECKS.md) |
| **[R]** | Read out of Loxone Config | Reverse-engineering notes for Loxone Config 17.x |
| **[X]** | Another implementation does it this way | Loxone's own client, ioBroker, openHAB, and similar — a hint, never proof |
| **[I]** | Inferred | The behaviour has no documented or observed source. It needs a live check before it may be relied on, and it must sit behind one named helper |

A rule with no tag is a Home Assistant platform contract (from Home Assistant's
own developer documentation), not a Loxone claim. Where such a rule needs its
source named, the existing `[D — <source>]` form is used and the source is a
Home Assistant page cited by URL (`[D — HA
contributors.home-assistant.io/blog/2026/10/22/child-devices/]`) or a library
file (`[D — library `auth.md` §4.8]`); the dash always names who documents it,
so `[D]` alone never means Home Assistant.

**Citation URL form (learned the hard way in WP-I.1).** A Home Assistant blog
post is addressed with the date as **slash-separated** segments and a trailing
slash — `contributors.home-assistant.io/blog/2026/10/22/child-devices/`,
`www.home-assistant.io/blog/2026/11/04/release-202611/`. The hyphen-separated
spelling (`blog/2026-10-22/child-devices`) is not a route on either site: it
returns **404 with no redirect**, with and without a trailing slash, and a bare
`home-assistant.io` host returns **301**, not 200. Verify a citation once,
exactly as it is written, with
`curl -s -o /dev/null -w '%{http_code} %{url_effective}\n' <url>` and require
`200` on that line alone: **no `-L`** (the sites serve a soft-404 page, so
following redirects reports a `200` for a URL that 404s), **no `-f`** (it hides
the body that tells you which page you actually got). A URL that only looks
reachable with `-L` is a broken link; do not write a report claiming the site
was unreachable before checking the URL byte for byte.

Rules the legacy code was the only witness for are **[I]** and carry their
live-check id in the same line. Older entries already in `LIVE-CHECKS.md`
(`F#13`–`F#34`, and the discovery check filed as `LC-B.1-1` — the owner's
O8-prefix patch renames it to `LC-I.B1-1`, and every reference to it in these
files follows the patch) are referred to by id rather than duplicated.

**Open [I] live checks added by this specification: 30**, restated
2026-11-03, replacing the delegation of this line to a later package (K-1).
Integration live checks carry the owner-decision **O8 prefix
`LC-I.<pkg>-<n>`**, so they cannot collide with the **library's** own
`LC-F.7-*`, `LC-F.8-1` and `LC-F.9-1`, which mean entirely different things
there (the review's K-36):

| Family | Count | State |
|---|---|---|
| `LC-R.5a-1` … `LC-R.5a-18` | 18 | filed; 8 of them under *Blocking* (they decide what a command sends to hardware or whether an entity can exist at all; inside that group the ids are not in numeric order, as the live-check section's intro explains) |
| `LC-I.F7-2`, `LC-I.F7-3` | 2 | drafted in `docs/rework/reports/WP-F.7.md`, **not yet filed** — the owner's `LIVE-CHECKS.md` patch files them under these names; `LC-I.F7-2` (the registry dump) gates the whole takeover-parity chain |
| `LC-I.F8-1` … `LC-I.F8-3` | 3 | filed, under their pre-rename ids (`LC-F.8-…`); the owner's patch renames them to the O8 prefix |
| `LC-I.F9-1` … `LC-I.F9-6` | 6 | drafted in `docs/rework/reports/WP-F.9.md`, **not yet filed** — the owner's patch files them under these names |
| `LC-I.G10-1` | 1 | drafted in `docs/rework/reports/WP-G.10.md`, **not yet filed** — the decodable user-rights source (`services-and-events.md` §4) |
| `LC-I.I1-1`, `LC-I.I1-2` | 2 | filed by WP-I.1 in `LIVE-CHECKS.md` — what a takeover produces for a `LightControllerV2` circuit on the owner's install, device and area (`foundation.md` §1.2, `light.md` §1) and whether an intercom can carry two-way audio (`camera.md` §4). Not counted in the 30 above: both check Home Assistant behaviour on real hardware, not a Loxone claim |

The earlier `LC-F.7-1` (whether a genuine −1 can arrive on an analog value
stream) is **retired** at this review, not counted: the library's
`LC-F.10-4` owns that question now and `foundation.md` §6 no longer asks it
here. Roughly half of the [I] rules in these files
instead point at an existing entry (`F#13`, `F#16`–`F#26`,
`F#28`–`F#34`) or at an open **library** entry: the message-centre
`changed` timestamp base is `LC-A.12-9`, the NFC raw timestamp format is
`LC-A.10-4`, and the analog no-value-marker question is `LC-F.10-4`
(`F#21`'s date half is open, so the epoch rules in
`foundation.md` §6 are [I], not [O]); those are listed per file in "Needs
evidence".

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
* **child device** — a Home Assistant device registered with
  `ChildDeviceInfo` and a `parent_device_id`: the parts of one product
  (`foundation.md` §1.2). I-D1 ruled on 2026-11-05 that this integration uses
  that shape only where the part already has its own legacy device, so today no
  Loxone part is one; circuits are **sub-entities** on the controller's device.
  Not the same thing as this file's "sub-entity" (a state on the parent control's
  device) or a "sub-control" in Loxone's tree (`storage-layout.md` §3).

## Owner decisions carried by these specs (round I, 2026-11-05)

**I-D1 was answered on 2026-11-05** and the specs now say what was ruled. I-D2
is still open; its row is written to the default so implementers have one
target, and every row states what changes if the owner changes its mind.

| Id | Question | Default written into the specs | Alternative | Consequence of the alternative | Where it lands |
|---|---|---|---|---|---|
| **I-D1** | Do sub-controls that are parts of one Loxone control become Home Assistant **child devices**? | **Ruled 2026-11-05: no.** A part is a child only if it already has its own legacy device, so the conversion is in place with identical identifiers; no Loxone part is in that case today. A `LightControllerV2` circuit and every other sub-control that rode its parent's device keep riding it (`light.md` §1, `storage-layout.md` §2/§4). Both lineages of the legacy domain gave a circuit the controller's device, so the legacy `.storage` identifiers key a circuit entity's device on the **controller** while the circuit's own `uuidAction` keys only its entity — code evidence in `docs/rework/research/01-current-state-audit.md` §4.2-§4.3 and §4.2.1, ruling recorded in `docs/rework/reports/WP-I.1.md` §12. | Child devices for parts anyway — a **deliberate device move**, never a default: create the child, re-home the part's entities, ship a tested migration. The other candidate, a new **main** device of its own with `via_device_id` the hub, is a third shape and equally a change, because a part that rides today has no device at all. | Creating a device for a taken-over part changes which device that entity is filed under: device automations written against the controller device do not follow it, while `entity_id` and history survive because the unique id is kept verbatim. Child devices also cannot be turned back into main devices — undoing one deletes and recreates it, dropping its device id, area placement and automations — so the move needs the owner's explicit word plus a live check (`LC-I.I1-1`) before any code registers it | `foundation.md` §1.2 (device model + ruling), `light.md` §1 (the circuit rows), `storage-layout.md` §2/§4 (takeover), `LC-I.I1-1` |
| **I-D2** | Which manifest `categories` does a user look under for a Loxone Miniserver? | `hubs_protocols.building_automation` first, `hubs_protocols.smart_home_hubs` second. The categories post's one question — "what is this, and where would someone look for it?" — answered for a whole-building controller: core describes *Hubs & protocols* as "Smart home hubs and radio protocols that each bring in many kinds of devices", and *Building automation* is the subcategory a Miniserver owner types. Custom integrations may carry the key and "Hassfest only warns about a category it doesn't know", so an unknown value cannot fail a build [D — HA contributors.home-assistant.io/blog/2026/10/20/integration-categories/; the list itself, and the *Hubs & protocols* description quoted above, are core's `homeassistant/generated/integration_categories.json`, fetchable at https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/generated/integration_categories.json] | Name what it drives instead: `lighting.lighting_systems`, `climate`, `energy.meters_monitoring` | The post's own counter-example cuts against this ("A thermostat brand is Climate, even when it also creates sensors and switches"): a Miniserver is not one of those, it is all of them plus shading, security and intercom, so the platform categories hide it from the people looking for a building-automation hub. Categories are cheap to change later — they affect discovery in the Marketplace catalog, never stored data | decided here; the **manifest edit is B.30's** (release gate, before the Marketplace submission in C.10), not this specification's — B.30 adds `categories` to `manifest.json` and lets hassfest and the catalog judge the two-slug form (core allows "one to three categories"; if two subcategories of one category are refused, keep `hubs_protocols.building_automation` alone and record that here) |
