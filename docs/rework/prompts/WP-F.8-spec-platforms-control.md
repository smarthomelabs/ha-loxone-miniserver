# WP-F.8: Spec team — light, scene, switch, button, select, number, text, cover, climate, fan, valve, lock

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (spec-team work: writes only under `docs/spec/entities/`) |
| Branch | `wp/F.8-spec-platforms-control` off `main` |
| Depends on | – (coordinate ids with WP-F.7; library names as of aioloxone WP-F.12 or `main`) |
| Must merge before | B.6, B.7, B.8, B.9, B.10, B.14, B.15, B.17, B.18, B.19, B.24 runs, and WP-F.10 |
| Runs in parallel with | F.6, F.7, F.9, aioloxone F.12 (this WP owns exactly the twelve platform files named in the title) |
| Size | M (≈ 2 days) |
| Owner | decisions under "Owner questions" |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.8 -b wp/F.8-spec-platforms-control main
    cd ~/github/wt/ha-loxone-miniserver-F.8

Read first: `docs/spec/entities/README.md` and `foundation.md`; from the library
(`git -C ~/github/aioloxone show main:<path>`): `docs/spec/controls/README.md`,
`lighting.md`, `inputs.md`, `shading.md`, `climate.md`, `ventilation.md`,
`daytimer.md`, `intercom.md`, `access-security.md`; `LIVE-CHECKS.md`; this folder's
`FINDINGS.md` E-19, E-41 to E-74 and E-83.

## Goal

Each of the twelve platform files agrees with the library's control specs (names,
states, commands, ranges, sentinels, evidence tags), with foundation, and with
HA 2026 platform rules. Every entity the queued packages build has a row and an
id here, or is explicitly out.

## Deliverables

Per file, the findings to close:

### Light, scene, switch, select

- `light.md`:
  - E-41: one rule for an empty `activeMoods`, citing F#29 / LC-A.9-1.
  - E-42: the mood-id type as the library decides (aioloxone F.12).
  - E-44: drop `addMood`/`removeMood`; say what `effect` reports with several active moods.
  - E-45: the controller's brightness write (through the master sub-control) or drop BRIGHTNESS.
  - E-48: drop the standalone ColorPickerV2 row, or cite evidence; model = `ColorPickerV2`.
  - E-50: the scene light's scene choice is a select.
  - E-58: RGB range per the library.
- `scene.md` E-49: decide mood 0 (kept: frozen `<uuid>-0`), mood 778, and
  whether scenes are added and removed live on a mood-list change; add the
  type-511 pushbutton scene row with a new suffix, or exclude it (E-19).
- `switch.md`:
  - E-51: TimedSwitch on = countdown ≠ 0 (−1 = permanently on); turn-on per
    `isStairwayLs` (`on` or refuse when false or unknown) with `LC-F.8-<n>`.
  - E-58: commands `on`/`off`; comfort override filtered to its reason code, or [I] with LC-A.11-1/-5.
- `select.md`:
  - E-52: sun-automation state through the library helper names.
  - E-53: no optimistic `Shade`; the current option follows only off/auto.
  - E-54: translated lower-case keys, with the user-visible change noted for C.5.
  - Fix the stale cross-references (E-50). Shared attributes defer to foundation §8 (E-21).

### Button, number, text

- `button.md` E-19 and E-83: rows (or explicit exclusion) for alarm acknowledge
  (`quit`), smoke-alarm mute/confirm, ventilation filter acknowledge, and the
  type-511 pushbutton. The new-id suffixes go to F.7. E-58: drop "frozen label".
- `number.md` E-56: UpDownAnalog in or out, and "out of range is rejected".
- `text.md` E-57: `max_length` (`maxLength` accepted) [O]; decide the TextInput
  sensor together with F.9 (one of text.md or sensor.md states it, the other links).

### Cover, climate, fan, valve, lock

- `cover.md`:
  - E-59: `moveToPosition/{p}`.
  - E-60: jitter decision (owner question).
  - E-69: Gate position [I], one LC id.
  - E-70: animation 6 per aioloxone F.12, or dropped.
  - E-52: sun-automation names.
  - E-74: formatting by the library; the `target_position` scale; F#34 status.
- `climate.md`:
  - E-61: override argument order `override/{packed}/{until or -1}/{temp}` through
    the library builder, plus a duration rule for preset overrides.
  - E-62: decode `activeMode` through the library helpers, drop 14, one preset list
    (timer modes + schedule + read-only custom).
  - E-63: offset sign; Eco+ writers [R] LC-A.11-7, read-only until then.
  - E-64: no `precooling`; the action from `currentMode`/`prepareState`/`openWindow`.
  - E-65: the auto-mode option key comes from F.7's options table.
  - E-66: HA 2026.11 `native_*` properties and TURN_ON/TURN_OFF.
  - E-74: the daytimer sub-control creates no entity; °F span; type-string fix point in the library.
- `fan.md`:
  - E-67: `mode` as the mode id; −2 automatic, −3 no preset, index 0 is a real profile.
  - E-68: attributes vs sensors decided (sensor rows go to F.9); `controlInfo` name.
  - Add 0 % behaviour when TURN_OFF is not offered.
- `valve.md` E-72: one open command and LC id; zones capped at 0-7; "close"
  while all zones run; actions specified (B.28) or deferred; remove the
  `foundation.md §11` reference. Depend on aioloxone F.12's irrigation spec.
- `lock.md` E-73: point to the cover safety attributes.

Every changed rule keeps or gains its evidence tag. New LC ids are
`LC-F.8-<n>` in each file's "Needs evidence" table.

## Owner questions (defaults in brackets)

- Q1 Slat jitter [banned; builder called with jitter 0; LC-A.10-1 decides].
- Q2 Live add/remove of scenes [yes, with the frozen id kept for a returning mood].
- Q3 Alarm acknowledge as a button [yes].

## Rules

- Write only the twelve platform files. Ids go to F.7: list every new suffix in
  the report, and F.7 or F.10 registers them.
- Clean room as in WP-R §3. You are the spec team, but you add no legacy
  identifiers or file references.
- Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by`.

## Verification

    grep -n 'p/100\|precooling\|addMood\|autoState' docs/spec/entities/*.md   # nothing
    uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/spec --report-only
    uv run --frozen prek run --all-files

## Report

A table "finding → file:section", the new ids for F.7, the new LC ids with draft
entries, the owner-question defaults used, and the WP prompts F.10 must align.
