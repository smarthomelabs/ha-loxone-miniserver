# WP-R.5a second-pass review — entity behaviour specification

Branch `wp/R.5a-entity-spec` at `a153fb7`, second and final pass over
`docs/rework/reports/REVIEW-R.5a.md` (18 findings: 5 blocking, 7 to-fix, 6 nits).
Reviewed against the package — `WP-R-clean-room-rewrite.md` §3, §4 R.2 review
gate, §4 R.5, §5.1 — plus `AGENTS.md` and `docs/rework/prompts/README.md` §4.

Review worktree `~/github/wt/ha-loxone-miniserver-review-R.5a2` (detached at
`a153fb7`; the branch ref stays in the runner's worktree and was not touched).
No live Miniserver, no owner Home Assistant, no `mcp__loxone__*`. `aioloxone`
and `PyLoxone` read only through `git show`/`git grep` on refs
(fork `d266d8e`, upstream `refs/remotes/upstream/master`). Nothing pushed.

## Decision: **MERGED** — merge commit `c01660c`

All 5 blocking findings are genuinely fixed and I re-derived each one from the
reference implementations and the Loxone documents rather than from the re-run's
report. All 7 to-fix items and all 6 nits are fixed. The re-run's three extras
hold. I re-ran the clean-room gate myself on the final tree and every part of it
passes, including the *Communicating with the Miniserver* weather pages the first
pass could not extract — they check out (see §4).

What I found new is a short list of citation and quote defects (§5), concentrated
in the three files the first pass's *header-level* `[D]` audit did not open
(`switch.md`, `sensor.md`'s inline `Status` row, `alarm_control_panel.md`) plus
one over-strong universal negative the finding-7 fix introduced. None reaches the
first pass's blocking bar — nothing here breaks a frozen unique id or device
identifier, no two files give opposite instructions, and no rule sends a new
command shape to hardware on a wrong numbering — so they are follow-ups with
exact corrections, not a park. Ranked F1–F10; **F1 should be corrected before
C.6 starts**, F2–F5 before the package that reads the file.

## 1. First-pass findings, one by one

| # | Verdict | What I checked myself |
|---|---|---|
| 1 blocking | **fixed** | `foundation.md` §7 is rewritten in this spec's own order: three answers (*on* / *off* / *no information*), explicit zero at every step, no coined rule name. "number rule" and "as they say" occur **zero** times in the package (`grep`). Mixed-typing premise is `[O]` against `F#17` (list parsed or string), `F#21` (numeric or date string) and the `F#27` note (`"0"` in a reply) — all three rows exist and say that; the accepted word set is `[I]` → `LC-R.5a-16`, which exists and is a proper read-only observation row. `binary_sensor.md` §2 matches it. |
| 2 blocking | **fixed** | `foundation.md:27` now `-loxone_traffic_inbound` / `-loxone_traffic_outbound`, and the same wrong pair in `sensor.md:197-198` is fixed too. Fork `sensor.py:1329,1333` builds `f"{serial}-loxone_traffic_{suffix}"` with `suffix = "inbound" if direction == "in" else "outbound"` — matches all three spec mentions. |
| 3 blocking | **fixed** | `storage-layout.md` §3's frozen table no longer lists `<serial>-loxone_notifications` or `<serial>-loxone_weather`; both moved to "New ids" with the reason, and the new §3 note states the C.3 rule (legacy notifications *sensor* = the `globalStates.notifications` **state uuid**, adopt or remove deliberately, never re-pair with the event entity). Verified in the fork: `sensor.py:1922` sets `unique_id = notifications_uuid`; `git ls-tree` shows no weather platform in either variant. `sensor.md:188-190` (`globalStates` [D] p. 11, id = that state uuid), `event.md:19` and `weather.md:13` are consistent with it. |
| 4 blocking | **fixed** | `storage-layout.md` §1 states the three cases; `light.md` §1 says the same and points at the table. Fork: `config_flow.py:401` `False` for new entries, `:477-478` default `False`, `light.py:246` reads a missing key as `False`, `__init__.py:437` stamps `True` on the 1→2 migration. |
| 5 blocking | **fixed** | `valve.md` §1 declares *z* = zero-based `zones[].id` once, warns about the three numberings, and every row uses *z*; §2 derives `select/{z+1}` as the `[I]` inference it is, states that `select/0` is never a valve command, and points at `LC-R.5a-17`. Document: `Irrigation` p. 85–87, `currentZone`/`zones`/argument list on p. 86 ✓, and "Irrigation is running when currentZone is not -1" is verbatim on p. 86 ✓. |
| 6 | **fixed** | `valve.md` §5 now cites `LC-R.5a-17` (blocking, irrigation select/stop) and names why `LC-R.5a-3` (ventilation) cannot answer it. |
| 7 | **fixed, but see F1** | The invented room-demand bus event is gone; §2 now says the demand was internal and §3 keeps it as an implementation detail. Fork `climate.py` has no bus use and `const.py:110-121` documents the per-room `_demand` dispatcher signal. The new sentence overreaches for the *upstream* variant — F1. |
| 8 | **fixed** | One rule in `foundation.md` §8 (five shared attributes, `platform` the only drop, recorder exclusion ≠ drop, `services-and-events.md` §5 points here); `services-and-events.md:122-130` and `media_player.md` §5 now defer to §8 and list only extras. No contradiction left. |
| 9 | **fixed** | `number.md` §6 states the intended rules positively ("a maximum is never repurposed as a step") and no longer attributes the defect to the references; §2 cross-references `sensor.md` §1 for the analog format rules. |
| 10 | **fixed** | Re-checked every corrected page against `StructureFile-v17.txt`: Intelligent Room Controller v2 = 72–78 (`timerModes` 72, `activeMode` 73, states 75, `setComfortTemperature` 77, `setOperatingMode` 78), legacy controller 79–81, `ACControl` 150–153, `ClimateController` 45–48 (`demand` 46), `Wallbox` (Gen 1) 41–42 (p. 66 = `Fronius`). `ACControl` vs `AcControl` is flagged like `button.md`'s rocker string and covered by blocking row `LC-R.5a-18`. Same defect still lives in `switch.md` — F2. |
| 11 | **fixed** | `messageCenter` pp. 14–15 (heading p. 14, "Unixtimestamp" verbatim p. 15); "one control per key" and the entry fields re-tagged `[I]` → `LC-R.5a-10`; the `changed` counter is `[O] F#21` with the document's contradicting word quoted in both `foundation.md` §6 and `sensor.md` §7, "Seconds since 2009" verified on p. 74 and NFC `codeDate`/`historyDate` on p. 90. |
| 12 | **fixed** | Every named spot is reworded, including `text.md` §3 (now purpose-first: four characters, then why nothing else is encoded, sourced `SF17` p. 133 + `F#31`; the `Küche 21°C` example is gone). My own shingle scan: **0 runs ≥ 9 words** against the fork corpus (first pass measured 16); 5 runs of exactly 8 remain — F8. |
| 13 nit | **fixed** | `cover.md` §6 gives the complete legacy jalousie set — `device_type`, `current_position`, `current_shade_mode`, `current_position_loxone_style`, plus `automatic_text`, `auto_state`, `is_sun_automation_enabled`, `target_position` on an automatic block — matching fork `cover.py:665-680` exactly (it even lists `current_position_loxone_style`, which the finding missed), names the three drops with reasons, and notes the leading `is_` is part of the frozen spelling. |
| 14 nit | **fixed** | `CwM` is gone; the package uses `CW16 p. n` (README §evidence-tags defines it). |
| 15 nit | **fixed** | "the project's own README" is gone; the escaping recipe cites `F#31`. |
| 16 nit | **fixed** | `button.md` now points at `services-and-events.md` §5 and names the legacy repair key instead of a precedent that file does not carry. |
| 17 nit | **fixed** | No `- ` list markers anywhere in the 24 files (`grep -rn '^- '` → empty). |
| 18 nit | **fixed** | `light.md:11-13` marks `EIBDimmer` as the one type string with no page, `[I]`, folded into `LC-R.5a-9`'s full `Type`-string sweep (the sweep text is in the row). |

Re-run's own extras: `is_sun_automation_enabled` is used **only** as the frozen
state-attribute name (`cover.md` ×3) and that is exactly what it is in the fork —
`cover.py:677` puts it in `extra_state_attributes` (it is also the fork's own
property name at `:647`, which is why it appears in the identifier intersection);
the `CwM` → `CW16` rename is complete; 18 rows / 8 blocking are consistent across
`docs/spec/entities/README.md`, `LIVE-CHECKS.md` and report §§8–9 (verified
mechanically, §4 below). The 12 fix commits are additive on top of the findings
commit (`8425b93` is an ancestor; `58d4f72`'s parent is `8425b93`), touch only
`docs/`, and no runner commit was rewritten.

## 2. Clean-room gate, re-run by me on the final tree

| Check | Result |
|---|---|
| Fork `class`/`def` names (589 at `d266d8e`) ∩ spec words (3137) | 34 survivors, **no fork-invented identifier**: interface data (`is_sun_automation_enabled`, `enable_sun_automation`, `disable_sun_automation`, `quick_shade`, `alarm_code_format`, `EIBDimmer`) plus Home Assistant's own property names and ordinary English words. All interface survivors verified as frozen strings (fork `services.yaml`, `cover.py:677`, `const.py:131`). |
| Shared-wording shingle scan vs fork corpus at `d266d8e` (`.py` + `.yaml` + `.json` + `.md`, docstrings and comments included, 92 314 tokens) | **0 runs ≥ 9 words**; 5 runs of exactly 8 (F8). No verbatim paragraph. |
| No code, no Python | no fences, no Python statement (only prose lines starting "for …"/"if …") |
| Fork project ids (`CORE-`, `PS-`, `PC-`, `do-not-copy`, `WP-7.x`) | none in the spec; the only hits are in the review file itself |
| Fork file:line citations in the spec | none (the single `.py` mention is this repo's own future `lock.py`) |
| `LC-R.5a-*` rows | 18 rows, ids 1–18 complete, **8 marked Blocking** (1, 2, 3, 5, 6, 9, 17, 18); resolve **18/18 in both directions**, no orphans; non-blocking rows carry no `Blocking:` line, consistent with the section's existing rows |
| Other `LC-` ids cited | `LC-B.1-1` exists; `LC-B.22-2` and `LC-C.1-1` are explicitly labelled as not yet filed by B.22/C.1 |
| `F#` ids cited | 27 cited, all 27 have rows (incl. the CONFIRMED/RESOLVED rows `F#1`, `F#2`, `F#3`, `F#27`) |
| `[I]` tags | 87 occurrences; the 84 substantive ones all resolve to an `F#`/`LC-` id (or an explicit C-package answer) in their own paragraph; the other 3 are `README.md` describing the tag |
| Cross-references | 1 dangling: `valve.md:20` → `foundation.md §11` (does not exist; the rule is §1.3) — F7 |
| `[D]` header citations (control name + page) | 69 parsed against the document's own TOC/headings; every one inside its section (only `switch.md` `LightControllerV2` p. 97 for a 95–98 section, which the first pass accepted). Per-item audit: F2–F6 |
| `[D]` quoted strings (27) | all present except two quote attributions — F5 |
| `CW16` v16 pp. 22–23 (weather) | extracted with `/opt/homebrew/bin/pdf2txt.py` (the first pass had no extractor) and **verified**: p. 22 = uuid, `lastUpdate` unsigned 32-bit "Seconds since 2009, UTC", entry count, entries; p. 23 = `timestamp`/`weatherType`/`windDirection`/`solarRadiation`/`relativeHumidity` as 32-bit ints and `temperature`/`perceivedTemperature`/`dewPoint`/`precipitation`/`windSpeed`/pressure as 64-bit floats. Two precision notes in F6 |
| Secrets/PII | one uuid-shaped string in the whole diff — the documented `00000000-…-000000000001` placeholder; no IP/MAC/serial/host/house name (regex hits are firmware version numbers); `lastcode`/`lasttag` appear only as what must never be exposed; gitleaks ("Detect hardcoded secrets") Passed |
| Trailers | `git log main..HEAD --format=%B \| grep -iE 'co-authored-by\|assisted-by\|signed-off-by'` → empty |
| Diff scope | 30 files, no `custom_components/` or `tests/` path; the only non-new-file edits are the two disclosed trailing-whitespace trims (whitespace-only, accepted by the first pass's out-of-scope ruling). The merge preserves `main`'s `NIGHT-integration-2026-11-02.md` untouched |

## 3. Verification in the merged result (`c01660c`, shared checkout)

`uv sync --frozen` ✓ (162 packages checked) · `uv run pytest -q` **78 passed,
24 skipped**, coverage **100 %** (33 statements) ✓ · `uv run ruff check .` ✓ ·
`uv run ruff format --check .` (18 files) ✓ · `uv run mypy` (18 files, strict) ✓ ·
`uv run python scripts/build_strings.py --check` ✓ · `uv run prek run --all-files`
**16/16 Passed** ✓. Working tree clean afterwards; `uv.lock` unchanged.
Docs-only diff, no tests shipped, so the non-vacuity rule does not apply.

## 4. What I confirmed and it held up

Beyond the table above: `foundation.md` §1.1/§9's frozen shapes re-checked against
the fork (`<uuidAction>/mute|bell|answer|scene|sun-auto|up|down`, `_override`,
`-code_date`/`-history_date`/`-device_state`, `-window`/`-state`/`-lock`,
`<controller uuid>-<mood id>`, `-keep_alive_sensor_uuid`, `-software_version_uuid`,
`(loxone, <serial>)`/`(loxone, <uuidAction>)`, the nine `data` keys, the four
token-owned keys, `alarm_code_format`, the `device_type` labels); the seven legacy
service names match `services.yaml` exactly; `foundation.md` §4's command shape and
the `F#27` caveats; §5's `jLocked` semantics and `F#28`; the `2009`-vs-Unix epoch
split against p. 74/p. 15/p. 90; the `Radio` `next`/`prev` and `12.2.9.14` /
`13.3.1.10` firmware claims are version strings, not identifiers.
`LIVE-CHECKS.md`'s ported `Fork code:` lines are still 23 → 23 (unchanged, R.5b).

## 5. New findings (ranked; none blocking)

1. **`services-and-events.md` §2 "Other bus events: None" is wrong for the
   upstream variant.** The section now states the room demand "was **never** a bus
   event in the legacy domain — it was an internal dispatcher signal (§3)". In the
   fork that is true (`const.py:110-121`, PS-18 replaced "the global `CLIMATE_EVENT`
   bus event"). Upstream `refs/remotes/upstream/master` still has it: `const.py:54`
   `CLIMATE_EVENT = "loxone_climate"`, fired per linked room from
   `sensor.py:665` (`{"uuid": …, "value": demand}`) and listened to at
   `climate.py:413`. This file's own §6 rule is "every legacy name has a migration
   story … never silently dropped", and C.6 builds its shim list from exactly this
   section. *Correction (three lines):* "In the fork the demand is an internal
   dispatcher signal (§3); the older upstream project fired an undocumented
   integration-internal bus event `loxone_climate` (`{uuid, value}`) instead.
   Neither is a documented interface, no upstream documentation points an owner at
   it, and the rewrite reproduces neither; C.5's scanner should treat a `listen`
   on `loxone_climate` as a report, like the `platform`-attribute case in §5."
   **Do this before C.6 starts.** Not blocking: the mirror-image error (an invented
   event) was itself classified `[FIX]` by the first pass, and the consequence is a
   missing shim for an undocumented event, not a broken identity or a wrong command.
2. **`switch.md:6` and `:30` cite `IRoomControllerV2` p. 84–85.** That is the
   `IntercomV2`/`Irrigation` region; the room-controller section is pp. 72–78
   (`override/{modeId}` 77, `stopOverride` 77). This is finding 10's exact defect,
   in the one file the first pass's per-file `[D]` list did not open (it named
   `climate.md` and `sensor.md`) and the re-run therefore did not re-check. Fix in
   both lines (B.14 reads this for the `_override` switch).
3. **`sensor.md` (header line 5 and §7 line 89) cite `Status` p. 125.** The
   document's section is `TextState` ("Covered Config Items: Status") on **p. 132**,
   where `iconAndColor` and the 13.1 note actually are; p. 125–126 is
   `StatusMonitor` (`numState0`–`numState9`). The prose itself is right — the fork
   filters `TextState` and reads `iconAndColor` (`sensor.py:1019-1020,1451`).
4. **`alarm_control_panel.md:16` mis-describes the smart alarm with a `[D] p. 26`
   tag.** It says the smart-alarm block's "documented input is `DisMv`" and "its
   only command is `disable/0`/`disable/1`". Document: `AalSmartAlarm` starts on
   p. 26 with states `alarmLevel`, `alarmCause`, `isLocked`, `isLeaveActive`,
   `disableEndTime` and commands `confirm`, `disable/{seconds}`, `startDrill`
   (p. 27) — `disable` takes **seconds** (0 = re-enable), so `disable/1` means
   "one second", and `DisMv` is not an input of this block: p. 27 mentions DisMv
   inside the *Alarm* control (`presenceConnected` — "a presence detector is
   connected to DisMv"). The fork has neither `AalSmartAlarm` nor `DisMv`, so this
   is not ported wording — it is the spec's own over-compression. The "no alarm
   panel entity" decision stands; correct the input/command sentence and move the
   citation to p. 26–27 (B.14/B.20).
5. **Two quote attributions in `button.md` that the document does not carry.**
   `:19` attributes `"impulse on the output"` to `SF17` p. 110 — p. 110 says
   "if the button was only tapped for a very short time, use pulse instead of on
   and off". `:23` quotes `"impulse on up/right / down/left output"` (pp. 134–135)
   — the document has two separate bullets, "impuls on up/right output" and
   "impuls on down/left output" (its spelling is `impuls`). Meanings are right;
   quote marks plus a page imply a verbatim document string. Either quote the real
   strings or drop the quotes (B.15).
6. **One-page-off item citations** (each inside the right section, so accepted by
   the first pass's own standard — worth a sweep in the same follow-up commit):
   `alarm_control_panel.md:56,58` "delayed arm with/out movement" p. 29 → p. 28;
   `fan.md:33` `setTimer/…` p. 141 → p. 140 (p. 141 is the `Window` section);
   `event.md:81` and `image.md:26,32` (`lastBellTimestamp`, `camimage/…`) p. 82 →
   p. 83; `camera.md:51`, `event.md:88` (`deviceState`) p. 84 → p. 85;
   `media_player.md:64,68` (`volUp`/`volDown`, `playZoneFav`) p. 39 → 38/40;
   `sensor.md:60` (`totalNeg`) p. 101 → p. 102. For `CW16`: **identifier 7** for the
   weather state-event table is on **p. 20** (the identifier byte table), not
   pp. 22–23; and the document spells the pressure field `barometicPressure`
   (its typo) where the spec writes `barometricPressure` — which matches
   `SF17` p. 13's `format` list, so keep the spec's spelling and say so in half a
   line, because this is the same trap as `ACControl` vs `AcControl`.
7. **`valve.md:20` cites `foundation.md` §11**, which does not exist (the
   stale-object/removal rule is §1.3). Pre-existing (`95c4eb0`), not introduced by
   the re-run.
8. **Five shared-wording runs of exactly 8 words remain** — one word under the
   first pass's own ≥ 9 threshold, so not a broken claim, but they are the same
   class as finding 12 and cost nothing to remove: `climate.md:108`
   "Accepted trade-off: from automatic-heating-only or …" against the fork's
   `climate.py:381` docstring; `foundation.md:138-139` "the Miniserver ignores
   commands to a locked control" (identical to the fork's `__init__.py:1470`
   comment); `foundation.md:157` "`%.1f°F` and a bare `F` are Fahrenheit" (fork
   `climate.py:85-86`); `light.md:22` "the controller's device, named after the
   controller" (a fork comment idiom); `climate.md` "…2 heating 3 cooling 4 drying
   5 fan …" (documented mode names in a numbered list — leave it).
   Suggested: "Known side effect: …", "a locked control does not act on commands",
   reword the unit examples, "the controller's device" in the table cell.
9. **`WP-R.5a.md` §4 items 9 and 10 point at `foundation.md` §7** for the naming /
   enabled-by-default freedom; that section is now the decoder — they mean §2 and
   §10. §3's heading still reads "all 15" (it is the first run's record, superseded
   by §8; a one-word "(now 18, see §8)" avoids a reader trusting it).
10. **`WP-R.5a.md` §9's wording** — "the fork class/def-name intersection adds
    only `is_sun_automation_enabled`" — is true in substance but not literally:
    34 names survive the intersection (5 of them frozen interface strings, the
    rest Home Assistant's own property names and common words). Restate it as
    "no fork-invented identifier survives; the fork-specific survivors are all
    frozen interface strings" so the next reviewer does not read it as a bug.

Pre-existing, not this branch: `LIVE-CHECKS.md` carries two rows numbered
`F#17` (`:187` Tracker payload, `:206` intercom outputs) — worth renumbering the
intercom one during the R.5b restatement so `F#17` citations cannot be ambiguous;
and `F#8`, `F#12`, `F#15`, `F#20` are mentioned in prose but have no rows (the spec
cites none of them).

## 6. Human follow-ups

- **Owner/live steps**: the 8 blocking rows — `LC-R.5a-1`, `-2`, `-3`, `-5`, `-6`,
  `-9`, `-17`, `-18` (doorbell re-triggers; both presence bits; ventilation
  `stop`/level sentinels; gate `manualPosition`; LightsceneRGB numbering and colour
  authority; rocker `PulseUp`/`PulseDown` and the real type string; the irrigation
  `select/{z+1}` mapping and `stop`; the AC type-string spelling and modes 1–5).
  The other 10 rows are correctness-of-detail, all read-only-observable first.
- **Owner decisions**: the 10 choices in `docs/rework/reports/WP-R.5a.md` §4
  (no `lock` entity; no media sources/now-playing; no auto-created groups; colour
  writes gated on `F#22`; legacy room controller read-only if `F#4` cannot run;
  `setMode` fan presets abandoned; alarm `unknown` before first status;
  `loxone_event` opt-in and stripped; names/icons/enabled-by-default free to
  improve; room-name renaming dropped in favour of areas).
- **Citation corrections F1–F6** in one small docs commit: **F1 before C.6**, F2
  before B.14, F3 before B.11, F4 before B.14/B.20, F5 before B.15.
- **CW16 eye-check**: no longer needed as a *verification* step — I extracted the
  PDF and pp. 22–23 support every claim `weather.md` makes from them (F6's two
  precision notes aside). An owner skimming pp. 20–23 can close it out in a minute.
- **R.5b carry-overs** (unchanged, still open): restate the 23 `F#` rows'
  "**Fork code:**" lines in this repo's own words (`LIVE-CHECKS.md` count 23 → 23),
  and fix the two wrongly frozen ids in
  `docs/rework/prompts/WP-B.5-registry-and-entity.md:157` so the prompt cannot drag
  `notifications`/`weather` back into the frozen table.
- Nothing was pushed. The runner's `ha-loxone-miniserver-R.5a` worktree is left in
  place; my review worktree is removed.
