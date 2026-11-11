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
   a second key). A request for **0 %** is the same override with speed 0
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
   addresses a preset by its text, so labels must be unique: a profile whose
   name is empty, repeats an earlier label, or is literally `automatic` is
   labelled `"<name> #<index>"` (`"#<index>"` when unnamed) — no profile is
   dropped or merged (`fan.preset_labels`). Selecting a profile sends
   `command_preset(preset)` — the profile's own interval, speed and
   `defaultMode` at its own index [D SF17 p. 136-138, p. 141]. The library
   refuses a profile that records no speed or no default mode rather than invent
   one; that reaches the user as `command_argument_invalid`. Airflow modes
   (`details.modes`) are never presets (`F#2`).
4. **The current preset follows `activeTimerProfile` exactly** (library
   `VentilationTimerState`): −2 → `automatic`; −1 (a manual timer, the app's or
   this entity's speed write) → none, the percentage tells the level; −3
   (someone else is changing settings) → none; an index → that profile's label,
   **index 0 included** (no truthiness test); an index the block does not list
   → none. Unknown before the first report.
5. **No `TURN_ON`/`TURN_OFF`.** On/off is the reported speed alone (above 0 on,
   exactly 0 off, `"0"` too; unknown before a report). Home Assistant's default
   `FanEntity.is_on` would also call the fan *on* whenever a preset is active;
   the entity overrides it, because `automatic` at speed 0 is not "on".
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
8. **Parity break: the ventilation presence leaves the fan domain.** The legacy
   integration put the presence input on the fan platform, so a takeover may
   find a `fan.*_ventilation_presence` registry record whose unique id is the
   `presence` state uuid. It is rebuilt as a `binary_sensor` under the same
   unique id (WP-B.13, `binary_sensor.md` §1/§3); the domain change means the
   entity id cannot be kept (`storage-layout.md` §3, ventilation presence
   paragraph). The generated `tests/snapshots/entity_names.json` therefore
   carries that legacy record as a `fan` row (its rule cites the same
   paragraph), and `tests/parity/declared_exceptions/fan.yaml` declares it —
   `test_parity.py` checks it is never produced, and C.3/C.7's "not continued"
   list consumes the file. Whether real installs still hold it is
   `LC-I.F7-2`.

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
