# switch (WP-B.14)

Switches (`Switch`, `TimedSwitch`), an intercom's mute, and two configuration
toggles that belong to another control (a room controller's comfort override, a
lighting controller's presence detection). Sources: Structure File v17 `Switch`
p. 131, `TimedSwitch` p. 133, `IntercomV2` p. 83, `IRoomControllerV2` p. 72–78,
`LightControllerV2` p. 97–98.

## 1. Entity inventory

| Control / feature | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `Switch` | one switch | `<uuidAction>` | — | enabled |
| `TimedSwitch` | one switch | `<uuidAction>` | — | enabled |
| `IntercomV2` mute | one switch, name "Mute" | `<uuidAction>/mute` | — | enabled |
| Room controller comfort override | one switch | `<uuidAction>_override` | config | enabled |
| Lighting controller presence | one switch | the `presence` **state uuid** | config | enabled |
| Audio zone presence simulation | one switch, name "Presence" | the `presence` **state uuid** of the zone — no suffix on the zone's `<uuidAction>` (a frozen `<state uuid>` shape, `storage-layout.md` §3) | config | enabled |

## 2. On semantics and commands

| Control | On means | Turn on | Turn off |
|---|---|---|---|
| `Switch` | its `active` state is above 0 | `on` | `off` |
| `TimedSwitch` | its countdown state is **not zero**: `0` = off, `−1` = permanently on, any other value = counting down | per `isStairwayLs` (below) | `off` |
| `IntercomV2` mute | `muted` ≥ 0.5 | `mute/1` | `mute/0` |
| Comfort override | an override-entry list entry carries the **comfort reason code** (below) | `override/{comfortId}` | `stopOverride` |
| Presence detection | presence is allowed on the control (bitmask, see below) | `presence/on` | `presence/off` |

[D] for every command word and state: `Switch` p. 131 (the document's words
are lowercase `on`/`off`; `On`/`Off` is the Miniserver matching them
case-insensitively, not a second spelling), `TimedSwitch` p. 133, `IntercomV2`
p. 83, `IRoomControllerV2` p. 84–85, `LightControllerV2` p. 97–98.

* **TimedSwitch.** The block publishes `deactivationDelay` (remaining seconds)
  and `deactivationDelayTotal` [D] — there is no `active` state, and the
  countdown alone decides: `0` → off, `−1` → permanently on, any other value →
  running ([D] p. 133; aioloxone `controls/inputs.md` §TimedSwitch, decoder
  `timed_switch_is_on`). A reading of `−1` is on, **not** "no value": it is this
  state's own documented meaning. There is no generic "−1 means no reading" rule
  to keep apart from it either — the library's analog decoder carries no marker
  (aioloxone `controls/inputs.md` §Analog values: "−1 on an analog value is a
  reading, not 'no reading'"); whether some named
  state nevertheless carries a no-value marker stays open in the library's
  live-check ledger, and per-state markers never travel between families.
  Turn-on is decided by the `isStairwayLs` detail:
  * `isStairwayLs` **true** (stairwell light): `pulse` — the impulse that
    starts or restarts the countdown [D] p. 133 (while permanently on, a
    `pulse` has no effect, and that is the block's documented behaviour, not
    a lost command);
  * `isStairwayLs` **false** (comfort/multifunction): `on` — permanently on.
    `pulse` on such a block **turns it off** [D], so the impulse verb must
    never be sent here;
  * detail **missing/unknown**: refuse the turn-on with a translated error
    naming the missing detail. The library rule is absolute: an impulse must
    never be presented as "start the countdown" on a block whose type was
    never published.
  [I] the true/false branches are the documented commands; the refusal branch
  and the observed behaviour of `on` on a comfort block → `LC-F.8-3`.
  Turn-off is `off` in every branch [D] p. 133.
* **Comfort override.** The control publishes `overrideEntries` (a JSON list
  whose entries carry a `reason` code [D] p. 74–76); the switch reads on only
  when an entry names the **comfort override reason (3)**. A non-empty list is
  not enough: reasons 1 (presence), 2 (window) or 17 (load shedding) describe
  overrides the owner did not ask for with this switch, and showing it on for
  them is a lie about the owner's own action. [I] the reason filter is a
  reading of the code table; whether the comfort entry survives alongside
  other active reasons is answered by the library's open override checks →
  `LC-A.11-1` / `LC-A.11-5` (and `F#26`). Turn-on addresses the block's own
  comfort timer mode (its id from `details.timerModes`; the documented comfort
  id is `1`, so a control with no list gets `1`), turn-off sends
  `stopOverride` [D] p. 77.

* The lighting controller's presence bitmask [D] p. 97: bit 0 = allowed by the
  control's `DisP` input, bit 1 = allowed by the app setting, bit 2 = presence is
  used on the control, and "presence on the control is allowed when **both** bits
  are active" — so the switch reads on when bits 0 **and** 1 are set, not on bit
  1 alone (aioloxone `controls/lighting.md` §LightControllerV2 presence row).
* **Audio zone presence simulation** is the same shape on a music-server zone:
  `details.presence` is a bitmask and the library's
  `AudioZoneV2.presence_allowed` is true only when both bits are set [D]
  (`aioloxone controls/audio.md` §Presence permission); the write is
  `presence_command(enabled=…)` → `presence/on` / `presence/off`, the read is
  the zone's `presence` state, and **the switch is created only when the
  permission allows it** — offering `presence/on` to a zone whose permission says
  no is the command the block refuses. `media_player.md` §3 owns the decision
  that this is a switch and not a media feature; the entity lives here.
* The mute and presence switches write at the **control** address with the
  documented sub-command (`mute/1`, `presence/on`), not at a made-up child
  address.
* State is read back, never set locally: after a write the switch keeps its last
  reported state until the Miniserver pushes the new one. A switch whose state
  the integration invents will disagree with the wall switch the next second.
* A `TimedSwitch` shows the countdown: the remaining seconds and the configured
  total are attributes; the remaining-time attribute is only meaningful while
  running, so it is absent when the switch is off rather than a stale number.
* `0`, `0.0` and `"0"` are off (shared decoder). A text state that says `off` is
  off.

## 3. Attributes

`device_type` (frozen label `TimeSwitch` for a timed switch — see
`foundation.md` §9), `state_uuid`, and the delay attributes above. The control
lock state is merged in by the shared behaviour (`foundation.md` §5).

## 4. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Presence bitmask reading (both bits) and `presence/on`/`presence/off` on hardware | [D] + confirm | `LC-R.5a-2` |
| Whether a plain `Switch` ever reports on a stream other than `active` | [I] | `LC-R.5a-11` |
| TimedSwitch turn-on per `isStairwayLs`, and the refusal when the detail is missing | [I] | `LC-F.8-3` |
| Comfort override: the reason-3 filter next to other active reasons | [I] | `LC-A.11-1`, `LC-A.11-5`, `F#26` |

## 5. Improvements

* **No optimistic flips.** Every legacy switch path set the displayed state
  immediately; none of them is kept. `assumed_state` is not used on an entity
  that has a real state stream.
* **The right verb per block type.** A timed block is turned on with the verb
  its own configuration allows — impulse for a stairwell timer, permanent on
  for a comfort block, refusal when the configuration was never published —
  never with one guessed word for all.
* **Documented sub-commands only**, at the control address; no invented child
  addresses (`…/presence`) that the Miniserver silently ignores.
* **Config-category toggles**: an override or presence-detection toggle is a
  setting, not a light; it is categorised as such and does not clutter the
  dashboard.
* **Bitmask semantics read as documented** (both presence bits), instead of a
  single-bit test that reports "on" while presence is not actually allowed.
* **No switch for an intercom output.** An output that fires for a moment is a
  button (`button.md`); holding a door strike open with a switch that can be
  forgotten on is a defect the project already had to migrate away from
  (`services-and-events.md`).
