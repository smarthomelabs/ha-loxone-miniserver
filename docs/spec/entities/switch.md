# switch (WP-B.14)

Switches (`Switch`, `TimedSwitch`), an intercom's mute, and two configuration
toggles that belong to another control (a room controller's comfort override, a
lighting controller's presence detection). Sources: Structure File v17 `Switch`
p. 131, `TimedSwitch` p. 133, `IntercomV2` p. 83, `IRoomControllerV2` p. 84–85,
`LightControllerV2` p. 97–98.

## 1. Entity inventory

| Control / feature | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `Switch` | one switch | `<uuidAction>` | — | enabled |
| `TimedSwitch` | one switch | `<uuidAction>` | — | enabled |
| `IntercomV2` mute | one switch, name "Mute" | `<uuidAction>/mute` | — | enabled |
| Room controller comfort override | one switch | `<uuidAction>_override` | config | enabled |
| Lighting controller presence | one switch | the `presence` **state uuid** | config | enabled |

## 2. On semantics and commands

| Control | On means | Turn on | Turn off |
|---|---|---|---|
| `Switch` | its `active` state is above 0 | `On` | `Off` |
| `TimedSwitch` | its deactivation-delay countdown is running (delay remaining above 0) | `pulse` | `off` |
| `IntercomV2` mute | `muted` ≥ 0.5 | `mute/1` | `mute/0` |
| Comfort override | the override-entry list state is a non-empty list | `override/1` | `stopOverride` |
| Presence detection | presence is allowed on the control (bitmask, see below) | `presence/on` | `presence/off` |

[D] for every command word and state: `Switch` p. 131, `TimedSwitch` p. 133,
`IntercomV2` p. 83, `IRoomControllerV2` p. 84–85, `LightControllerV2` p. 97–98.

* The presence bitmask [D] p. 97: bit 0 = allowed by the control's `DisP` input,
  bit 1 = allowed by the app setting, bit 2 = presence is used on the control,
  and "presence on the control is allowed when **both** bits are active" — so the
  switch reads on when bits 0 **and** 1 are set, not on bit 1 alone.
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

## 5. Improvements

* **No optimistic flips.** Every legacy switch path set the displayed state
  immediately; none of them is kept. `assumed_state` is not used on an entity
  that has a real state stream.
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
