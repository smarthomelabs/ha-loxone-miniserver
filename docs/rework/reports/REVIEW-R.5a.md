# WP-R.5a review — entity behaviour specification

Branch `wp/R.5a-entity-spec` (`ab01904..c84f794`, 13 commits, 29 files, +3742,
docs-only), reviewed against the package — `WP-R-clean-room-rewrite.md` §3, §4
R.2 review gate, §4 R.5, §5.1 — plus `AGENTS.md` and `docs/rework/prompts/README.md`
§4, not against `docs/rework/reports/WP-R.5a.md`.

Review worktree `~/github/wt/ha-loxone-miniserver-review-R.5a` (detached at
`c84f794`; the branch ref itself is still held by the runner's worktree and was
not touched). No live Miniserver, no owner HA, no `mcp__loxone__*`; `aioloxone`
and `PyLoxone` read only through `git show`/`git grep` on refs. Nothing pushed.
No secret, no AI attribution or DCO trailer, no rewritten agent commit found.

## Decision: **NOT MERGED**

The package's shape is right — platform by platform prose, an evidence tag on
almost every rule, honest "read-only until proven" decisions, and interface
tables that were near-exact under verification. But five rows of frozen takeover
data are wrong, two files give implementers opposite instructions, one shared
section restates a legacy docstring (including its coined name) with no evidence
tag, and one spec leaves a zone numbering ambiguous in a way that maps onto a
hardware command. 18 findings: 5 blocking (1-5), 7 to fix (6-12), 6 nits
(13-18). All of it is prose; one focused docs commit plus a wording pass closes
it.

## Findings (ranked)

1. **[BLOCKING] `docs/spec/entities/foundation.md:169-190` (§7) restates the legacy
   decoder docstring and carries no evidence tag.** The bullet order, several
   phrases and the coined name are the legacy implementation's: the fork's
   `binary_sensor.py` decoder docstring (`d266d8e`, the block at lines 99-110) reads
   *"string that parses as a number: the number rule — `"0"` and `"0.0"` are off …
   `"on"` / `"off"` in any case: as they say … empty string or anything else: no
   information"*. `foundation.md:178` and `:179` carry both *"the number rule"* and
   *"as they say"*, and `binary_sensor.md:30` repeats *"as they say"*. Those two
   phrases occur exactly once in the whole fork corpus — in that docstring — and
   nowhere on `main` in this repository. The section also has no tag at all, and
   `docs/spec/entities/README.md:56-57` says an untagged rule is a Home Assistant
   platform contract; a Loxone state-typing rule is not one.
   *WP-R §3*: the spec team "must not … copy identifiers, docstrings or structure
   from the fork"; *§4 R.2 gate*: every rule needs a non-code source, and a
   rule whose only witness is the old code is `[I]` with a live-check id.
   **Fix**: re-derive the section in this spec's own words and order, name the rule
   something that is not the legacy coinage (e.g. "the shared decoder"), and tag
   it — the typing facts are observable (`F#29`, `F#31` and the 2026-09-10 baseline
   sweep already record states arriving as `"0"`/`"on"` text and as numbers; if that
   is not enough, open one `LC-R.5a-16`).

2. **[BLOCKING] `foundation.md:27` states two frozen unique ids that do not exist.**
   `<serial>-loxone_traffic_in` / `<serial>-loxone_traffic_out`. Both legacy
   variants build `f"{serial}-loxone_traffic_{suffix}"` with `suffix` in
   `inbound`/`outbound` (fork `sensor.py:1330` and `:1333`). `storage-layout.md:126` gets
   this right, so the two files inside this package disagree. If B.5 codes the
   foundation table, the takeover breaks history for both hub diagnostics
   (`AGENTS.md` rule 8, and `storage-layout.md` §4's "unique id kept verbatim").
   **Fix**: `foundation.md:27` → `-loxone_traffic_inbound`, `-loxone_traffic_outbound`.

3. **[BLOCKING] `storage-layout.md:127-128` lists two ids as "frozen (takeover)" that
   are new.** `<serial>-loxone_notifications`: the legacy notifications sensor uses
   the `globalStates.notifications` **state uuid** as its unique id (fork
   `sensor.py:1919-1922`) — this package's own `sensor.md:177-179` says exactly
   that. `<serial>-loxone_weather`: neither legacy variant has a weather entity
   (no weather platform; the package's `weather.md:4-5` says "no legacy behaviour to
   port … everything below is new"), and `event.md:19` / `weather.md:13` create both
   ids as new. **Fix**: move both rows into §3's "New ids" list
   (`storage-layout.md:139-145`) and add a line for C.3: the legacy *sensor* whose
   id is the notifications state uuid must be adopted or removed explicitly, not
   assumed to be the new event entity.

4. **[BLOCKING] `storage-layout.md:50` default for `generate_lightcontroller_subcontrols`
   is wrong and contradicts `light.md`.** It says *on*; `light.md:26-28` says
   circuits are "disabled by default". The legacy reality is: new entries get
   `False` (fork `config_flow.py:401`), the options form suggests `False`
   (`:477-478`), the code default when the key is absent is `False` (fork
   `light.py:246`, upstream `light.py:59`) — only entries migrated from version 1
   are stamped `True` (fork `__init__.py:436-437`). **Fix**: state it per case
   ("off for new entries and when the key is absent; entries migrated from v1 carry
   `true`") and keep `light.md` consistent.

5. **[BLOCKING] `valve.md:11,24-33` leaves the irrigation zone numbering ambiguous.**
   The document (`SF17` p. 86) says `currentZone` is `-1` off, **`0` = Zone 1**,
   `1` = Zone 2, …, `8` all active; `zones[].id` is "starting at zero"; and
   `select/{zone ID}` documents `0` = *Deactivate all* and `9` = *Activate all*.
   `valve.md:30` asks "Is zone *n* open? `currentZone` equals *n*" while the table
   two lines above says `0` = zone 1, and §1 registers `<uuidAction>/zone<id>` from
   the zero-based `id`. So *n* reads 1-based in one row and 0-based in another, and
   the first zone's id collides with the documented "deactivate all" argument —
   the exact class of mistake `LC-R.5a-6` exists for on scenes.
   **Fix**: declare one numbering (recommend the structure file's `zones[].id`,
   zero-based) in §1 and use it in every row; say what the integration sends for the
   first zone and why `select/0` is never "close zone 1"; put the confirmation on a
   live check.

6. **[FIX] `valve.md:84` cross-references the wrong live check.** It sends irrigation
   `select`/`stop` semantics to `LC-R.5a-3`, but that entry
   (`LIVE-CHECKS.md:675-698`) is the ventilation `stop`/level check and names only
   `fan.md` plus `valve.md` §levels — it cannot answer the irrigation question.
   **Fix**: its own row (or fold into `LC-R.5a-10` and widen that row's title).

7. **[FIX] `services-and-events.md:80-84` invents a legacy bus event.** It says the
   legacy climate path "published a room-demand event" and would keep it under the
   opt-in switch. In both legacy variants the room demand is an internal dispatcher
   signal (fork `const.py:110-121`, per-room `…_demand`; no bus fire in either
   `climate.py`), and §3 of the same file (`:86-95`) correctly lists it as internal.
   **Fix**: delete the paragraph or rewrite it as "internal signal, see §3 — nothing
   to shim".

8. **[FIX] Direct contradiction about shared state attributes.** `foundation.md:192-207`
   says *every* entity carries `uuid`, `device_type`, `state_uuid`, `room`,
   `category` and that `device_type` is frozen "because users filter on them",
   while `services-and-events.md:122-128` says "`platform`, `state_uuid` and a
   `device_type` label … are not reproduced on new entities" and `media_player.md:121`
   repeats that. B.5, C.5 and C.6 would act on opposite instructions.
   **Fix**: one rule in `foundation.md` §8 (keep the five, drop `platform`), and the
   other two files point at it and list only their extras.

9. **[FIX] `number.md:78-82` asserts a legacy defect that the reference implementations
   do not have.** It claims the legacy path "read the selector's limits from its
   details" and "used the maximum as the step for a selector, which made every write
   land on a multiple of the maximum". The fork reads `min`/`max`/`step` **states**,
   starts from a 0-100 placeholder and ignores a non-positive step
   (`number.py:182-225`); upstream `master` (`number.py:63-69`) likewise. Nothing I
   could read used the maximum as the step. **Fix**: keep the intended rules ("never
   derive the step from the maximum", "range from the control"), drop the defect
   claim or cite where it actually was (version/PR + evidence). A spec that will be
   used for parity checks must not assert defects the reference does not have.

10. **[FIX] `SF17` page citations point at the wrong sections in `climate.md` and
    `sensor.md`.** Machine-checked against `StructureFile-v17.txt` page markers
    (the 57-citation audit below):
    - `climate.md:5,18,37,51,70,76,99` and `sensor.md:8` cite `IRoomControllerV2`
      p. 84-86: that section is pp. **72-78** (`activeMode` p. 72,
      `possibleCapabilities` p. 73, `setComfortTemperature` p. 77,
      `setOperatingMode` p. 78); pp. 84-86 are `Irrigation`.
    - `climate.md:5,160,161,166` cite `AcControl` p. 45-46: `ACControl` is pp.
      **150-153** (`airflows` p. 151, `setTarget` p. 153); pp. 45-48 are
      `ClimateController`.
    - `sensor.md:6` cites `Wallbox` p. 66: `Wallbox` is p. **41**; p. 66 is
      `Fronius`. `sensor.md:8` cites `ClimateController` p. 50-51: that section is
      pp. **45-48**.
    - `climate.md:5` writes the type as `AcControl` while the document spells it
      `ACControl` and both legacy variants filter `AcControl`. That spelling decides
      whether any entity is created at all: flag it the way `button.md:28-32` flags
      the rocker type string, and cover it with a live-check row (it currently has
      none).

11. **[FIX] `sensor.md:8`/`:166-174` message-centre citation and epoch tag.** "one control
    per key … `[D] p. 20-22`": the `messageCenter` section is pp. **14-15** (it
    documents `changed` and the per-key controls); pp. 20-22 are `StatisticV2`.
    Related: `foundation.md:164-167` and `sensor.md:173-174` tag the message-centre
    `changed` counter "[D]/[O] … milliseconds since 2009" while `SF17` p. 14 calls it
    a "Unixtimestamp". If the observation says 2009-epoch milliseconds (`F#21`), tag
    it `[O]` and quote the document's contradicting wording, so a later reader does
    not "correct" it back to Unix seconds.

12. **[FIX] Wording still too close to the legacy expression in about ten places.**
    A 6-word shingle scan of the 24 spec files against the fork at `d266d8e`
    (docstrings and comments included) returns **16 runs of 9-15 identical words**, no
    verbatim paragraph. Beyond finding 1 they are: `binary_sensor.md:82-83` and `:90`
    (window-monitor module docstring: "deduplicated by the contact's uuid … a central
    monitor repeats every room monitor's contacts", "created only once the contact
    has reported a lock bit"), `light.md:52-53` ("a master above 0 with every circuit
    at 0"), `light.md:99` ("a missing, null, non-numeric or non-positive"),
    `sensor.md:67`, `:93` ("a `Status` block is an output: it takes no value"),
    `:136-137` ("not as a sensor state, not as an attribute, not in …"), `:173`,
    `:196` ("an idle link decays to 0 instead of freezing at the last"), `:200`,
    `:107`, `climate.md:144`, and — structurally, not verbatim — **`text.md:34-60`**,
    which follows the legacy `TextInput` command docstring's argument order step by
    step (`%` first so an existing `%2F` cannot masquerade as an escape; the
    `{uriEncodedReason}` contrast; the `Küche 21°C` and `SET(Ap;Fav;4)` example
    strings) and lands on the same conclusion. The *facts* here are correct and are
    the point of a clean-room spec; the sentences and the order are the part to
    rewrite in this project's own words, keeping the `[D]`/`F#` sources.

13. **[NIT] `cover.md:122`** lists the jalousie attribute as `sun_automation_enabled`;
    the legacy spelling the sentence claims to freeze is `is_sun_automation_enabled`
    (fork `cover.py:677`). §6 also omits `current_position`, `current_shade_mode` and
    `auto_state`, which legacy jalousies did publish (`cover.py:665-679`). C.5's
    automation scanner needs the complete legacy set, so list the drops explicitly.
14. **[NIT] Citation form**: `README.md:50` defines `CW16 p. n`, `weather.md:6,28,34,85`
    writes `CwM p. n`.
15. **[NIT] `text.md:51`** — "the project's own README": the recipe is in the *legacy
    project's* README, not this repository's; the sentence's real evidence is `F#31`,
    which the section cites three lines later anyway.
16. **[NIT] `button.md:73-75`** cross-refers `services-and-events.md` for a
    "superseded switch entities are cleaned up with a repair issue" precedent that file
    does not contain.
17. **[NIT] Mixed list markers inside one list** (`climate.md:154`, `sensor.md:41`, `:95`,
    `:159`; every other list in the package uses `*`). No markdown hook in prek, so
    nothing catches it.
18. **[NIT] `light.md:4,:20` use `EIBDimmer` as a control type without saying where it
    comes from**: the string appears nowhere in *Structure File* v16 or v17 (checked by
    grep). It is almost certainly what real structure files carry — the legacy code
    filters `["Dimmer", "EIBDimmer"]` — but it is the one type string in the package with
    no page and no observation behind it, so mark it `[R]`/`[O]` or add it to the
    structure-file sweep `LC-R.5a-9` already asks for.

## The out-of-scope trim — ruling: **accept**

`c8f5521` also trimmed trailing whitespace in `docs/rework/prompts/WP-A.1-repo-bootstrap.md`
(2 lines) and `WP-B.15-button.md` (1 line). I verified it is whitespace-only: `git diff
main...HEAD -w -- docs/rework/prompts/` is empty, and no trailing whitespace remains in
either file on the branch. I then restored `main`'s copies inside my own worktree and ran
`prek run trailing-whitespace --all-files`: exit 1, "Fixing …" both files — so the
runner's claim that a docs-only branch could not honestly report a green `prek
run --all-files` is true, and `REVIEW-B.2` finding 5 had already flagged these two owner
files as pre-existing prek failures that packages were told to leave alone. `WP-A.*` is in
no integration scope, `WP-B.15` is rewritten by R.5b anyway, and the runner disclosed it
in its own report §6. Not a scope violation; no action needed.
*Process note*: fold the next such trim into its own commit with the prek output in the
body, so the owner sees it as one line rather than inside a spec commit.

## What I verified and it held up

- **Interface exactness** (the point of `storage-layout.md` / `services-and-events.md`),
  checked against the fork at `d266d8e` and current upstream, all correct except
  findings 2-4: the seven legacy service names with their fields, defaults and entity
  targets (`services.yaml` verbatim); `loxone_event` payload = whole message +
  `entry_id`; `loxone_nfc_auth` payload = control identity, `lastuser`, code date;
  entry `version 5`/`minor 1`, title `PyLoxone (<host>)`, the nine `data` keys, the
  four token-owned keys (identical to the fork's `TOKEN_DATA_KEYS`), the 1→5 migration
  chain including the port coercion; unique-id shapes `/mute`, `/bell`, `/answer`,
  `/up`, `/down`, `/scene`, `/sun-auto`, `_override`, `-code_date`, `-history_date`,
  `-device_state`, `-window`, `-state`, `-lock`, `<controller uuid>-<mood id>`,
  `<serial>-loxone_keep_alive_sensor_uuid`, `<serial>-loxone_software_version_uuid`;
  device identifiers `(loxone, <serial>)` / `(loxone, <uuidAction>)`; the frozen
  `device_type` labels (`Sensor analog`, `digital_sensor`, `TimeSwitch`, `analog`,
  `RoomController`, `presence`, `smoke`, `WindowMonitor`, `UpDownDigital`);
  `alarm_code_format`, `hvac_auto_mode`.
- **Clean-room line**: no fenced blocks, no Python statement, no fork class or function
  name (I intersected all 469 fork `class`/`def` names with the spec text — what survives
  is Home Assistant's own property names (`assumed_state`, `is_closed`, `hvac_action`, …)
  plus Loxone control-type strings; `EIBDimmer` at `light.md:4,:20` is the type string a
  structure file carries (the legacy code filters on it), not the fork's class of the same
  name), no fork
  project ids (`CORE-`/`PS-`/`PC-`/`do-not-copy`/`WP-7.x`) anywhere in the 24 files. The
  two prose mentions of the banned idioms (`value or default`, `if value:`) are the same
  kind of reference `WP-R` §5.1 itself makes — keep.
- **Evidence plumbing**: 15 `LC-R.5a-*` ids exist in `LIVE-CHECKS.md` and every one is
  referenced from the spec — 15/15 in both directions, no orphans; every `[I]` in the
  spec resolves to an `F#`/`LC-` id inside its own paragraph or table row; every `F#`
  cited exists; the 6 rows marked *Blocking* are exactly the report's 6.
- **[D] content**: 57 header citations resolved mechanically against the document's own
  page markers — 55 agree; two are wrong (`sensor.md` `Wallbox` p. 66 → p. 41,
  `ClimateController` p. 50-51 → pp. 45-48) and a third row (`switch.md`
  `LightControllerV2` p. 97-98) is inside its section (pp. 95-98) and fine. Three more
  citations use names the document does not use as section titles (`IRoomControllerV2`,
  `AcControl`, "the message centre section") and were checked by hand — see findings
  10-11. Quoted strings verified verbatim in `StructureFile-v17.txt`: "The moodID 0 is always 'off'", "Irrigation is
  running when currentZone is not -1", the `historyDate`/`codeDate` wording ("is 0 if no
  history exists", "reload the history if this updates"), `12 = keycode disabled`,
  `13 = nfc disabled`, `PulseUp`/`PulseDown` under `UpDownLeftRight digital` (p. 134),
  `jLocked` "2 -> locked by logic", the videoInfo→securedDetails move. The `CW16`
  weather-table pages could not be machine-checked here (no text extraction for that
  PDF) — worth two minutes of a human eye on pp. 22-23.
- **Secrets/PII**: one uuid-shaped string in the whole diff, the documented
  `00000000-…-000000000001` placeholder; no IP, MAC, serial, host or house name;
  `lastcode`/`lasttag`/`lastid` appear only as the names that must never be exposed;
  the only URL is the documented `{adoptedip}.{snr}.dyndns.loxonecloud.com` template.
  gitleaks green.
- **Trailers**: `git log main..HEAD --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'` → empty.
- **No tests shipped**, so the non-vacuity rule does not apply — confirmed: no path under
  `custom_components/` or `tests/` in the diff.

## Re-ran myself (branch tip `c84f794`, review worktree; shared checkout untouched)

`uv sync --frozen` ✓ · `pytest -q` **78 passed, 24 skipped**, coverage 100 % (33
statements) ✓ · `ruff check .` ✓ · `ruff format --check .` (18 files) ✓ · `mypy`
(18 files, strict) ✓ · `python scripts/build_strings.py --check` ✓ ·
`prek run --all-files` **16/16 Passed** ✓ — which is exactly what the trim in the
disclosed finding buys, and it fails on `trim trailing whitespace` with `main`'s
copies of those two prompt files. Working tree clean afterwards, `uv.lock` unchanged.
I could not run these in a *merged* result because I did not merge; the diff is
docs-only, so the numbers do not depend on the merge.

## Follow-ups for the orchestrator (not defects of this branch)

- `LIVE-CHECKS.md`'s 23 ported `F#` rows still carry "**Fork code:**" lines naming fork
  file paths and function names (`lcv2_is_on`, `legacy_mode_to_hvac`,
  `audio_zone_power_command`, …). Pre-existing and untouched here (23 → 23), but
  `WP-R` §4 R.5 lists "F# entries restated as facts in the repo's own words" as R.5
  work, and this spec sends implementers straight to those ids
  (`docs/spec/entities/README.md:60-61`). Until they are restated, the spec's own
  allow-list is a path back to fork code. Schedule that restatement before B.5/B.6
  start.
- `docs/rework/prompts/WP-B.5-registry-and-entity.md:157` carries the two wrongly
  frozen ids of finding 3 — fix it in the R.5b prompt rewrite so the prompt and the
  spec cannot drift back apart.
- The `LC-R.5a-*` rows are ordered blocking-first rather than numerically
  (…3, 5, 6, 9, 4, 7, 8, 10, 11, 15, 14, 13, 12). Fine, but say so in the section
  intro so a reader grepping for `-4` does not think it is missing.

## Second pass

One docs commit closes 1-11 (all are localised edits, no restructuring); 12 is a
careful rewording pass of about ten spots plus `text.md` §3; 13-18 optional. Re-request
review after the fix commit — the merge then needs no re-review of the parts above, only
a diff over the touched lines.

**NOT MERGED.** This review file is committed on `review/R.5a-findings` (one commit on
top of `c84f794`, the branch tip), because the branch ref itself is checked out in the
runner's worktree; merge or cherry-pick it into `wp/R.5a-entity-spec`. Nothing was
pushed.
