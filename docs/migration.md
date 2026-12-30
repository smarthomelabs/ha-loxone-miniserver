# Migrating from the old `loxone` integration

How to move from the legacy **Loxone** integration (domain `loxone`, the
PyLoxone community integration and its maintained continuation) to **Loxone
Miniserver** (domain `loxone_miniserver`) without losing your entity ids,
history or dashboards. The takeover is a Home Assistant-side operation: it
never writes anything to the Miniserver.

## 1. Before you start

1. **Make a full Home Assistant backup.** It is also the documented way back
   after the old entry is gone (§6), so take it even if you expect no trouble.
2. **Run Home Assistant 2026.11 or newer** — the floor this integration
   declares. Release 2026.11.1 or newer is recommended: the install steps
   below show **Settings → Devices & Services → Marketplace**, which is what
   that release and later show.
3. **Find out which integration you run today.** Start the takeover (§3)
   and look at its choice list — each configuration on it shows its title,
   the address and the distribution that wrote it (you can back out of the
   flow at that point; nothing is changed):
   - the **PyLoxone upstream** or its **maintained continuation**: the
     takeover supports these;
   - the **smartmacherei** distribution: the takeover refuses it with its own
     message — “*This Loxone configuration comes from the smartmacherei
     distribution, which groups its entities by hardware instead of by
     control. Taking it over is not supported yet.*” — set the Miniserver up
     as a new entry instead; a later version may support the takeover;
   - **neither** (the Miniserver is not in Home Assistant yet): you do not
     need this guide, just [install](integration.md#prerequisites) normally.
4. **Do not uninstall the old integration yet.** The takeover needs its
   stored configuration — address, user and password — and while the old
   entry exists you can roll back (§6). Uninstalling first turns a reversible
   takeover into a restore-from-backup.

![The old integration in Devices & Services](img/migration-00-old-entry.png)

## 2. Install the new integration

Add **Loxone Miniserver** from the Marketplace — during the beta period, from
this repository as a custom repository instead — and restart Home Assistant.
Installing both integrations side by side is intended: they have different
domains, and the takeover is what hands your entities from one to the other.
Do not add the Miniserver as a new entry yourself yet unless step 3 told you
the takeover is not supported for your installation.

![Loxone Miniserver in the Marketplace](img/migration-01-marketplace.png)

## 3. Take over — once per Miniserver

- Once the old integration ships its bridge release (1.2.0, **not published
  yet**), it offers a **“Discovered: Loxone Miniserver”** card for this
  integration: accept it. Until then: **Settings → Devices & Services → Add
  integration → Loxone
  Miniserver**. When an old configuration exists, the first step is a menu;
  choose **“Take over an existing Loxone configuration”**.

![The takeover choice on the first step](img/migration-02-menu.png)

Pick the configuration to take over when several Miniservers are installed.
The next step logs in with the stored credentials to confirm them, then shows
a summary: “*The old configuration (…) is disabled, not removed; its *N*
entities on *M* devices stay registered in the meantime. The old session token
is never copied.*” The new entry is created with the carried title and options.
Confirm. If a Loxone Miniserver entry for that Miniserver already exists, the
takeover **merges into it** instead of creating a second entry.

![The takeover summary before you confirm](img/migration-03-confirm.png)

Repeat for every Miniserver you own — the takeover runs once per device.

What happened when you confirmed:

- the old entry was **disabled, not removed** (the rollback needs it);
- every entity and device was **moved, not recreated** — except the records
  the review issue lists (§4): unique ids kept
  verbatim, entity ids unchanged — history, statistics, the energy dashboard,
  areas, your names and labels, voice exposure, dashboards and device ids
  stay exactly where they are;
- an entity whose Home Assistant **type had to change** (a switch that is a
  button now, and the reverse) could not keep its entity id; each one is
  listed on the review issue below, with what serves the control now.

## 4. What you must update

A repair issue titled **“Review the taken-over Loxone configuration”** lists
what still depends on the old integration, rebuilt whenever your automations
or scripts reload. Each line names the automation or script and links to its
editor. The scan finds:

| It finds | What to do |
|---|---|
| calls to `loxone.*` services (also inside templates) <!-- kind:service --> | replace the call with the new action named on the line — see [the action map](integration.md#actions) |
| `loxone_event` or `loxone_nfc_auth` event triggers <!-- kind:event_trigger --> | replayed by the compatibility bridge only while the switch below is on, and only with the documented payload — move to the new event entities or state triggers |
| `loxone_send` and `loxone_send_secured` events you fire yourself <!-- kind:event_fire --> | call `loxone_miniserver.send_command` or `loxone_miniserver.send_secured_command` instead |
| device triggers of the old devices <!-- kind:device_automation --> | re-pick the device in the automation editor; the new devices carry the same controls, rooms and names |
| `integration_entities('loxone')` in templates <!-- kind:template --> | name the new integration (`loxone_miniserver`) |
| templates reading the old `platform` state attribute <!-- kind:template --> | read the entity's own domain instead |
| `group.loxone_…` automatic groups <!-- kind:group --> | the new integration creates none: the Loxone room is the device's area; make an area or your own group if you want the saved view back |
| `platform: loxone` blocks in `configuration.yaml` <!-- kind:yaml_sensor --> | remove the block (a repair issue, “*Old Loxone YAML configuration is still present*”, is raised once at the takeover; the review issue keeps listing the leftover YAML entities until you remove them) |
| automations triggering on `loxone_event` payloads **per value** <!-- kind:data_key --> | the bridge replays exactly one value per event, keyed by its state uuid, plus `entry_id` (the old entry's id); NFC credential states (`lastcode`, `lasttag`, `events`, `lastid`, `nfcLearnResult`) are **never** in any payload. An automation reading a key outside that list never sees it arrive — rework the trigger |
| sun-automation select values `Off`, `Auto`, `Shade` <!-- kind:select_option --> | the new select uses `off`, `auto` and `shade` |
| records the takeover could not continue (a text duplicate, a disabled option, a control with no plan row) <!-- kind:not_continued --> | each one is listed on the review issue with what serves the control now; **Submit** on the repair accepts them once you have read what each means |

![The takeover review repair listing the automations to fix](img/migration-04-review.png)

### Also check yourself (the review issue does not list these)

The scan does not read these parts of your configuration:

| Check for | What to do |
|---|---|
| a `logger:` key for `custom_components.loxone` | the new keys are `custom_components.loxone_miniserver` and `aioloxone` |
| a `recorder:` exclusion for the `loxone_event` event type | the compatibility event only exists while the switch below is on, and never carries NFC credential states; once you turn the switch off the exclusion matches nothing — drop it. (The one exclusion still worth knowing: `recorder: exclude: event_types: [call_service]` hides every action call's data, which is where a visualisation password could otherwise land — it cannot single out one action.) |

### Options the takeover carried and dropped

The takeover copies the credentials only and the three options it knows
matter to your entities — everything else it drops, and **the review issue
names each dropped key**:

| Old option | Fate |
|---|---|
| `generate_lightcontroller_subcontrols` | carried — circuit lights stay exactly as they were |
| `generate_scenes` | carried — moods stay scenes, or stay absent, as you had it |
| `alarm_code_format` | carried — a `number` code format keeps asking for digits |
| `generate_groups` | dropped — the new integration creates no automatic groups; the review issue lists the affected group names |
| `generate_scenes_delay` | dropped — scene creation is no longer delayed; nothing to do |
| `hvac_auto_mode` | dropped — the new *Operating mode for “auto”* option replaces it with its own default; set it yourself once (the review issue only lists the old key) |
| `verify_ssl` in options | not an option any more — it is part of the connection settings |

### Rooms and areas

You do not need to sync anything: devices follow their Loxone room into the
matching Home Assistant area at every setup and reload (the *Create missing
areas* option decides whether a missing area is created). Your own area
placement always wins over the structure — moving a device manually sticks.

![The legacy compatibility option](img/migration-05-compat-option.png)

### The temporary `legacy_compat` switch

A taken-over entry starts with **“Keep the old Loxone actions and events”**
(*Legacy compatibility*, under Configure) **on**. While it is on: the old
`loxone.*` actions answer as forwarding aliases, `loxone_event` and
`loxone_nfc_auth` fire with the payload contract above, and `loxone_send` /
`loxone_send_secured` events are honoured. What it buys is time, and the time
is fixed: **one Home Assistant minor release after the takeover**, a repair
issue titled **“The legacy Loxone compatibility window has ended”** asks you
to rename your calls. The integration never switches the option off by
itself, and a later release of the integration removes the names. Turn the
switch off as soon as your automations use the new entities and actions —
everything compatibility-related disappears with it. While an old `loxone`
entry is loaded or enabled, it keeps its own name space: the aliases do not
register beside it.

New takeovers start with **Show NFC user names** off. If an automation
depends on the reader's last-user sensor, its `loxone_event` value or the
`user` field in `loxone_nfc_auth`, review the
[Recorder exclusions](integration.md#legacy-compatibility) before enabling
names under **Configure → Entities**. Access event types work with names off.

## 5. Watch, then finish

Run like this for a few days. The repair **“The takeover is done: finish it
by removing the old entry”** appears by itself once two conditions hold: the
review issue is closed (Submit closes it once its lists run empty) and
nothing is still linked to the old entry. Its Fix button removes the old
entry — which by then holds no entities and no devices — and marks the
takeover as finished. Now you can uninstall the old
integration in the Marketplace. If the review lists records the takeover
could not move, those stay linked to the old entry: the review stays open and
the finish repair does not appear until they are gone. Delete them (or roll
back) first.

One thing stays behind on purpose: the old integration's **session token is
still on the Miniserver**. This integration never copied it and cannot delete
it; Loxone Config is where stored visualisation tokens are listed and
removed, and tokens expire by themselves.

![The finish-the-takeover repair](img/migration-06-finish.png)

## 6. Roll back

While the old entry still exists, a repair titled **“The old Loxone entry is
still there: you can roll the takeover back”** undoes the takeover completely:
every entity and device goes back under the old entry with its ids and
settings, the takeover's own entry is removed (a takeover merged into an
entry you had set up yourself keeps that entry), and the old integration
serves your Miniserver again as before. Anything you changed on the new side
since the takeover is lost. If Home Assistant restarted while a rollback was
running, enable the takeover's entry again — not the old one. With every
record already back under the old entry the rollback finishes right there;
otherwise the entry returns to the taken-over state and this repair appears
again. If this entry instead answers that the old integration is still
enabled, disable the old entry and enable this one again — that path deletes
nothing.

![The rollback repair](img/migration-07-rollback.png)

After the old entry was removed there is no rollback — restore the backup
from step 1. (The takeover never writes to the Miniserver, so there is never
anything to undo on the device.)

## 7. Troubleshooting

| Situation | What this means | What to do |
|---|---|---|
| A repair says “*A control of this Miniserver is already served by another entry*”, or a takeover stops with “*Another Miniserver entry already owns a taken-over entity*” | Two Miniservers report the same control uuids (open the repair to see which control and which entry; it needs an administrator) — the classic look of a **project copied to a second Miniserver**. Entity ids are shared identity, so one entry serves each control and the other creates nothing for it | Give the second Miniserver its own project (upload it from Loxone Config), or remove/reconfigure the other entry; the takeover retries on the next start |
| You replaced the Miniserver hardware and reconfigure now points at a different box | The flow asks: “*Miniserver replaced?*” | Confirm to let Home Assistant remove the old entry and set the new Miniserver up fresh; controls of the same project come back under the same entity ids and their history continues, controls the new box does not report are removed with the old entry, and value links carry over to the new entry — a link whose virtual input the new box does not report sends nothing and stays visible so you can point it at another input |
| The entry says “*The old Loxone integration is still enabled*” (`takeover_blocked`) | The old entry is still **enabled**, so a second integration must not serve the same Miniserver | Disable (do not delete) the old entry, then reload this one |
| The takeover refuses with the smartmacherei message | That distribution groups its entities by hardware, not by control — unsupported today | Set the Miniserver up as a new entry; watch for a later release |
| After uninstalling the old integration, Home Assistant shows “**Integration loxone not found**” with a repair offering to **“Remove previous configurations”** | This is Home Assistant core offering to delete the leftover configuration **including the entity-registry customisations** the takeover or a rollback still needs (the documented way this migration loses data) | **Do not click it.** Finish the takeover (or roll back) first, and only then remove the leftovers — and only when you are certain nothing is linked any more |
| You re-enabled the old entry by hand after the takeover | Two sessions on one Miniserver and duplicate records | Disable it again. Records the old integration created in the meantime stay linked to the old entry; the finish repair appears only once nothing is linked any more, so remove those duplicates or roll back |

## 8. Credits

This integration interoperates with, and takes over from, **PyLoxone** — the
older Home Assistant Loxone integration by **Joachim Dehli** and contributors
(Apache-2.0). As its `NOTICE` says: *That project is why this one exists: its
users, its issue tracker and its recorded hardware findings shaped the
specification in docs/spec/.* The hardware live-check entries restated in
this repository's
`LIVE-CHECKS.md` (the `F#` entries) are credited material under that licence.
No PyLoxone source code is copied: everything else is implemented from the
specification, Loxone's own documents and live checks.

## 9. Trademark

Loxone and Miniserver are trademarks of Loxone Electronics GmbH. This project
is not affiliated with, endorsed by or supported by Loxone.
