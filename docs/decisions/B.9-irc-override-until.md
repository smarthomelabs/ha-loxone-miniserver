# B.9 — How a room-controller override ends (`climate.md` §1.3/§1.4)

Status: **decided** (owner decision O6, carried out in WP-B.9). The `{until}`
fill itself stays an open protocol question under library `LC-A.11-1`.

## Context

An `IRoomControllerV2` override is `override/{modeId}/[{until}]/[{temp}]`
[D Structure File v17 p. 77]: `{modeId}` is a timer-mode id or a packed custom
temperature, `{until}` is an **absolute** time in seconds since 2009, `{temp}`
is only needed for a manual target. The legacy integration carried a
`climate_override_duration` entry option and put a duration where the document
wants a timestamp. Two slots are optional and positional, so dropping `{until}`
while sending `{temp}` would slide the temperature into the time slot.

## Decision

1. **A preset override carries no `{until}`.** Selecting a timer-mode preset
   sends the library's `override_command(mode_id)` — `override/{id}`, no end
   and no temperature. The override runs until it is stopped ("Schedule") or
   the schedule takes over (`climate.md` §1.4; the no-end reading is [I] →
   `LC-A.11-1`).
2. **A temperature override without an end time uses the library's open-end
   fill.** The set-temperature plan for a packed custom temperature is the
   library's `override_command(packed, until=None, temp=t)`, which fills
   `{until}` with `OVERRIDE_UNTIL_OPEN` (`-1`) so `{temp}` stays in its own slot
   (`climate.md` §1.3; [I] → `LC-A.11-1`).
3. **The integration never assembles an override segment.** No
   `override/…` string, packed number or `{until}` value is built in
   `climate.py`; both shapes come from `aioloxone.controls.climate`.
4. **No override-duration option exists.** `climate_override_duration` is not
   registered (`storage-layout.md` §1, owner decision O6), and `climate_auto_mode`
   is the only option this platform reads. If a duration is ever wanted, it is
   an **action parameter** converted at call time by the library's time-base
   helper into an absolute `{until}` — never an entry option, which would need
   a wall-clock conversion the integration does not own and would drift with the
   host clock. The ventilation's `fan_override_duration` is unaffected: its
   `setTimer` argument really is a duration (`F#3`).

## Consequences

- An override started from Home Assistant now ends the way one started from the
  Loxone app ends (at the next schedule change or "Schedule"); users who relied
  on the legacy duration option lose it, and nothing re-interprets its stored
  value.
- Whether firmware accepts `-1` in `{until}` is one constant in the library
  (`OVERRIDE_UNTIL_OPEN`); when `LC-A.11-1` answers, the integration changes
  nothing.
- Tests pin both shapes: `override/2` for a preset, `override/{packed}/-1/{t}`
  for a temperature on a packed active mode (`tests/platforms/test_climate.py`).
