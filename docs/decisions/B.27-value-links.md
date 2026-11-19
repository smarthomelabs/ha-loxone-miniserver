# B.27 — Value links live in config subentries (D17 unanswered: default applied)

Status: **default applied**, D17 still open for the owner. Decision D17 in
`docs/rework/prompts/README.md` §5 says "config subentries per link" and is
marked as the recommendation, not as a decision; WP-B.27 builds exactly that and
records here what the alternative would have cost, so the owner can still answer
D17 with the other shape before the first release. Nothing about the stored shape
is frozen by a takeover: the legacy `loxone` domain has no equivalent feature, so
no existing install carries value links and the shape can still change without a
migration (the takeover contract of `AGENTS.md` is not involved).

## What was chosen

One config **subentry** per link, `subentry_type = "value_link"`, hanging under the
Miniserver's config entry:

```
data            source_entity, source_attribute?, target_uuid,
                scale?, offset?, min_interval
subentry_type   "value_link"
title           "<source entity> → <control name>"
```

`target_uuid` is the target's `uuidAction` — the same address the entity of that
control is built on — because the link must survive the control's *name* changing
in Loxone Config, and a name is project text (`foundation.md` §2). The subentry id
is not the link's identity in the entity registry: the diagnostic sensor's unique
id is `<uuidAction>-link_<subentry-id>` (`storage-layout.md` §3, the suffix
WP-B.5 pre-registered in `unique_ids.NEW_SUFFIXES`), so a link and its control's
own entities share a device and a prefix while two links to one control stay apart.

## Why subentries and not one options entry holding a list

* **A link has its own identity, and Home Assistant manages it.** A subentry can
  be added, reconfigured and removed from the integration page on its own; the
  owner sees one row per link with its own *Configure* and *Delete* button
  (`research/02-ha-best-practices.md` §2.5). A list in `entry.options` would make
  the owner edit a list screen to change one link, and a reconfiguration would
  rewrite every other link's stored data with it.
* **The entity belongs to the link, and Home Assistant can then clean it up.**
  The sensor is added with `config_subentry_id=subentry.subentry_id`. Removing the
  subentry therefore removes the sensor, with its history left in place under the
  entity's own id — the same mechanism that keeps a stale entity from surviving a
  removed device. With an options list, the integration would have to run that
  sweep itself on every reload and get the orphan rules right by hand.
* **A removed link has to stop sending.** That is the correctness argument, not a
  convenience one: a link whose source is a presence sensor must not keep writing
  into the house after the owner deleted it. The subentry's lifecycle is Home
  Assistant's, so the reload that removal triggers is the one that rebuilds the
  listeners.
* **`min_interval`, `scale` and `offset` differ per link.** They are per-link
  settings, so they belong with the link; a global option would be a different
  feature.

## Why not the other shapes

* **One config entry per link** (a second Miniserver entry per link): refused.
  Every entry opens its own session, its own token and its own hub device; two
  entries for one Miniserver would fight over the unique id (the serial) and the
  owner would see N copies of the whole house.
* **`entry.options` with a list** (the shape above's rival): refused for the three
  reasons above; it also cannot express "this entity came from this link".
* **A dashboard/card-level template or an automation helper**: out of scope by the
  card ("templates as transforms" is out) and it is what users do today with
  `loxone.event_websocket_command`; the point of the feature is that they do not
  have to.

## Why only the five virtual-input types

A link's target must be a control that is *made* to be written from outside. *Structure
File* v17 lists a virtual input as visualised by exactly five blocks — **Pushbutton**
("Virtual Input (Pushbutton)", its `details.type` 71), **Slider** ("Virtual Input
(Slider)"), **Switch** ("Virtual Input (Switch)"), **TextInput** ("Virtual text input")
and **UpDownLeftRight** (digital and analog) — in the "Covered Config Items" of those
sections. The filter (`value_links.KIND_BY_TYPE` and `is_value_link_target`) is that list
and nothing else, so the feature cannot become a general "command anything" tool: that
would be a different product decision, one the rework proposal §5.3 keeps away from
anything that could surprise a customer's program.

Two consequences the owner should know, both accepted:

* The filter reads the block **type**, and a `Switch` block is a `Switch` whether it
  came from a virtual input or from a normal output. A link can therefore be pointed at
  a plain switch — which is a legitimate command (it is what the switch entity does),
  just not the intended one. The picker shows the control's name and room, and the
  Miniserver's own gates still apply: a control restricted read-only (`restrictions` bit
  1/5, library `is_writable`) or locked by logic (`jLocked`, `foundation.md` §5) is never
  offered, because the Miniserver ignores a command to a locked control and a link that
  silently did nothing is worse than one that is not offered.
* `UpDownLeftRight` **digital** is excluded even though it is on the documentation's
  list of the rocker family: it publishes no state at all, so a link to it could never
  be read back, and the whole design rests on the read-back. Its analog sibling is in.

## Why no program rewrite, and no UDP

The competitor that fills this need (smartmacherei-style tools) writes the values into
the customer's Loxone program through FTP/LL, which is a *change to the program*: it
invalidates the project's config state, needs the project's credentials and can break the
installer's work (`research/05-community-and-competitors.md` §5.2, differentiator 3;
`04-loxone-protocol-and-features.md` §6.1 for the user need). The rework proposal §5.3
forbids program writes for this integration. So a link uses the documented websocket
command API and nothing else — one `Command` per send through `commands.async_send`, the
same path every write entity uses. The same is true of the UDP push the same tools offer:
it bypasses authentication and the token, and it is out of scope by the card.

## Where the unconfirmed state is shown: diagnostics, not a repair issue

The card leaves this open and asks for the test, so here it is. `AGENTS.md` allows a
repair issue only for something the owner can fix, stated in one translated sentence. A
link whose sends the Miniserver accepts but never reports back has two causes with
opposite answers:

* the program does not use that control at all — the owner fixes it by retargeting or
  removing the link; and
* the program *does* use it and consumes the value without echoing it back onto the
  block's own state stream, which is a normal thing for an input that only feeds logic —
  nothing to fix, and a repair would be a permanent false alarm.

Because the second cause cannot be told apart from the first from the integration's side,
no one sentence is honest, so the state lives in **diagnostics**: the link's own sensor
(`sensor.<device>_value_link` — the
translation key `value_link` on the target control's device — disabled by default,
attributes `sent_at`, `result`, `unconfirmed_sends`) from the first accepted send whose
value the control never reports, with one warning line in the log from three in a row. It is deliberately **not** a repair issue and there is no
`repairs.py` entry for it. Note that this tree has no `diagnostics.py` yet (WP-B.29 owns
it), so the sensor is the only surface today; when diagnostics lands, the unconfirmed
counter belongs in it, and that is the seam to use.

## The one thing D17 does not decide

The minimum interval defaults to 5 s and the form allows 0–3600 s. 5 s is this
integration's own choice (nothing in the Loxone documents prescribes a rate), justified by
the sources: the price and presence sources that motivate the feature change often, and a
Miniserver that is pushed a command per state change is a Miniserver whose command replies
slow down for the Loxone app too. It is per-link and editable, so no live check is needed
for it — the risk of a wrong default is a link that feels laggy, and the owner can see and
change the number.
