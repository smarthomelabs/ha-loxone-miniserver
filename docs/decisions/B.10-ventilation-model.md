# B.10 — The ventilation fan: timed overrides, timer-profile presets, no on/off (`fan.md`)

Status: **decided** in WP-B.10 within the room `fan.md` §1-§5 leaves. Two
hardware questions stay open and are the owner's to run after merge:
`LC-R.5a-3` (a durable stop) and the library's `LC-A.11-6` (profile selection).

## Context

The legacy fan offered presets `Low`/`Medium`/`High`/`Auto`/`Away` mapped onto
`setMode/<n>`, and a speed it treated as permanent. Both were wrong on hardware:
`setMode` changes no state (`F#2`, confirmed 2026-09-13), and a speed is only
ever a self-reverting timed override (`F#3`, confirmed: `setTimer/3600/50/2/-1`
moved `speed` to 50, `activeTimerProfile` to −1, set `overwriteUntil` and
`ventReason` 7). `fan.md` §1-§4 is the corrected model; this record fixes the
choices it leaves open.

## Decision

1. **Percentage is a timed override, always.** `fan.set_percentage` (and
   `increase_speed`/`decrease_speed`, which Home Assistant routes through it)
   sends `Ventilation.command_timer(interval, speed, mode_id, -1)` =
   `setTimer/{interval}/{speed}/{modeId}/-1` [D SF17 p. 141]. `{interval}` is
   the entry option `fan_override_duration` (`storage-layout.md` §1, default
   3600 s, read on every write so an options change applies without a guess at
   a second key), clamped into the option's own bounds 60 … 86 400 s
   (`const.FAN_OVERRIDE_MIN`/`MAX`, shared with the options form): a stored 0
   would otherwise send `setTimer/0/…`, which is undocumented — only the bare
   `setTimer/0` is. A request for **0 %** is the same override with speed 0
   (`fan.md` §4): honest, and it reverts like any other.
2. **The mode id is the block's own current `mode` state.** Never a literal. The
   write is refused, before anything is sent, with a translated
   `ServiceValidationError`:
   * `ventilation_mode_unknown` — the `mode` state has not been reported (or is
     not a number);
   * `ventilation_mode_not_listed` (placeholder `mode`) — the reported id is not
     one of `details.modes`. The library would refuse it too
     (`argument_out_of_range` → the generic `command_argument_invalid`); the
     integration checks first so the user reads the real reason.
   Mode id **0** is a real id (the v17 example lists one); it is never read as
   "unknown".
3. **Presets are `automatic` plus the block's `timerProfiles`.**
   `preset_modes` = `["automatic", <profile labels in index order>]`.
   `automatic` is a translated preset id (`entity.fan.ventilation.state_attributes.preset_mode.state.automatic`)
   and sends `command_automatic()` = `setTimer/0` [D SF17 p. 141]. A profile's
   label is the installer's own name, verbatim and untranslated. Home Assistant
   addresses a preset by its text, so labels must be unique: the first profile
   with a name keeps it; a profile whose name is empty, repeats an earlier one,
   or is literally `automatic` is labelled `"<name> #<index>"` (`"#<index>"`
   when unnamed), and that fallback never takes a label already given **or any
   installer name of another profile** — it grows another `" #<index>"` until
   it is free (`["Resting", "Resting #2", "Resting"]` → `Resting`,
   `Resting #2`, `Resting #2 #2`). No profile is dropped or merged
   (`fan.preset_labels`). Selecting a profile sends `command_preset(preset)` —
   the profile's own interval, speed and `defaultMode` at its own index
   [D SF17 p. 136-138, p. 141]. Airflow modes (`details.modes`) are never
   presets (`F#2`).

   **A profile that cannot be sent is offered, but refused with a translated
   reason** (`fan.sendable_preset`, key `ventilation_profile_incomplete`,
   placeholders `profile` and `detail`): an `interval` that is absent (the
   file states none, the library reads `None`) or of 0 or less (0 would send
   the undocumented `setTimer/0/…`), no `defaultMode`, or no `speed.value`
   (the library would refuse those two with the generic
   `command_argument_invalid`). Nothing is sent. *Why refuse rather than hide:*
   the profile is the installer's and the app may run it, so the fan must still
   show it as the active preset when `activeTimerProfile` names its index; a
   hidden profile would make that reading "no preset" and the list would
   silently disagree with the app. The refusal names the profile and the missing
   Loxone Config detail, so the user knows what to fix.
4. **The current preset follows `activeTimerProfile` exactly** (library
   `VentilationTimerState`): −2 → `automatic`; −1 (a manual timer, the app's or
   this entity's speed write) → none, the percentage tells the level; −3
   (someone else is changing settings) → none; an index → that profile's label,
   **index 0 included** (no truthiness test); an index the block does not list
   → none. Unknown before the first report.
5. **No `TURN_ON`/`TURN_OFF`.** On/off is the reported speed alone (above 0 on,
   exactly 0 off, `"0"` too; unknown before a report). Home Assistant's default
   `FanEntity.is_on` would also call the fan *on* whenever a preset is active;
   the entity overrides it, because `automatic` at speed 0 is not "on"
   (pinned by `test_automatic_at_zero_percent_is_off`).
   `turn_on`/`turn_off`/`toggle` are refused by Home Assistant itself
   (`ServiceNotSupported`) because the features are not advertised; the entity
   does not implement them. `LC-R.5a-3` decides what is added and how
   (`fan.md` §4 already writes down the `turn_on` rule for that day).
6. **No shadow attributes.** The fan carries the eight shared attributes and
   Home Assistant's fan attributes only. The override end (`overwriteUntil`),
   the reason (`ventReason`), the airflow-mode name and every reading are
   `sensor.md` §2.8 rows (WP-B.11); the presence input is WP-B.13's
   `binary_sensor`. The fan subscribes to `speed`, `mode` and
   `activeTimerProfile` only; `mode` is read for writes and never shown.
7. **ClimateController / ClimateControllerUS ship nothing on the fan platform.**
   They are HVAC summaries: the parity row is the `sensor.md` §5 summary sensor
   (WP-B.11). A `select` for `autoMode` is post-1.0 (S14). The B.10 fixture
   carries one `ClimateController` and the inventory test asserts no fan for it.
8. **Parity exception: a leftover fan-domain ventilation presence.** The
   presence input is frozen only as a `binary_sensor` under the `presence`
   state uuid (`storage-layout.md` §3 frozen-id table and §3a; built by
   WP-B.13). `storage-layout.md` §3 says of the fan side only: "Where a very old
   version left a `fan.*` entity id behind without registry data, that is a
   parity exception in B.10's report, not a registry move." So it is recorded
   **here and in the B.10 report, not in the identity oracle**:
   `tests/snapshots/entity_names.json` gets no `fan` record for it and
   `tests/parity/declared_exceptions/` gets no `fan.yaml` — nobody has recorded
   such a registry entry (its name, flags or entity id), and the oracle must not
   carry invented legacy fields. The exception is **gated on `LC-I.F7-2`**
   (the owner's read-only dump of a running legacy registry): if a real install
   shows a `fan.*` record with the presence state uuid, the takeover lists it as
   "not continued" in `takeover_review` (a move cannot change the domain), and
   only then — after a reviewed amendment of `storage-layout.md` §3 adding that
   legacy row — may a declared-exception entry carry the recorded values.

## Consequences

* A speed set from Home Assistant reverts after `fan_override_duration`. The
  revert is visible once WP-B.11 ships the override-end sensor; until then the
  fan's preset reads "none" and its percentage moves back when the Miniserver
  reports it.
* Nothing in this platform sends a command that has not been documented or
  observed: `setTimer/…` [D, O `F#3`] and `setTimer/0` [D]. `setMode` has no
  builder in the library and none here.
* If `LC-A.11-6` shows that a profile with `speed.enabled` false must not
  receive a speed, or that `defaultMode` is the wrong argument, the change is in
  the library's `command_preset`; this platform passes the profile through.
