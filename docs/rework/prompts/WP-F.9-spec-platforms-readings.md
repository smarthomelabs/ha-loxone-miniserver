# WP-F.9: Spec team — sensor, binary_sensor, event, alarm_control_panel, media_player, camera, image, weather

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (spec-team work: writes only under `docs/spec/entities/`) |
| Branch | `wp/F.9-spec-platforms-readings` off `main` |
| Depends on | – (ids coordinated with WP-F.7; library names as of aioloxone WP-F.12 or `main`) |
| Must merge before | B.11, B.12, B.13, B.16, B.20, B.21, B.22, B.23 runs, and WP-F.10 |
| Runs in parallel with | F.6, F.7, F.8, aioloxone F.12 (owns exactly the eight files in the title) |
| Size | M (≈ 2 days) |
| Owner | decisions under "Owner questions" |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.9 -b wp/F.9-spec-platforms-readings main
    cd ~/github/wt/ha-loxone-miniserver-F.9

Read first: `docs/spec/entities/README.md`, `foundation.md`; from the library
(`git show main:`): `docs/contract.md`, `docs/spec/structure.md` (§5.4 units,
SR-3.6, SR-3.7, SR-7), `docs/spec/controls/energy.md`, `inputs.md`,
`access-security.md`, `intercom.md`, `audio.md`, `weather.md`, `system.md`;
HA's sensor, event, alarm_control_panel, media_player, camera, image and weather
developer pages; `LIVE-CHECKS.md`; this folder's `FINDINGS.md` E-19, E-68 and E-75 to E-90.

## Deliverables

### `sensor.md`

- **E-75.** Per-type state tables: the Meter register set for `Meter` only;
  Wallbox, Wallbox2, EM2, PowerUnit and EnergyFlowMonitor get their own tables.
  The legacy ids no longer produced are declared exceptions (listed for F.7 §3a).
- **E-76.** One storage model: unit, device class and state class, plus the
  takeover-visible note for F.7 §3a.
- **E-78.** Resetting energy and water counters are `total_increasing` (or `total`
  with `last_reset`), never `measurement` with an energy class. Add rows for the
  period totals (state class, disabled by default). Add a unit-normalisation table
  from Loxone token to HA `UnitOf*` (`l`→L, `m3`→m³, `l/h`→L/h, …); an unknown
  token gets no device class.
- **E-79.** Rows for every EM2, PowerUnit, Wallbox2 and EFM state B.12 builds
  (class, unit, state class, sign, sentinel), or explicit "not in 1.0".
  `supplyTimeRemaining` is a timestamp. Prices have no `monetary` class unless the
  unit is a plain currency.
- **E-80.** Tracker payload in the library's pipe form.
- **E-77.** NFC: the event follows `historyDate` only. The code-date sensor means
  "codes last changed".
- **E-89.** Message-centre entries come from a `command()` reply
  (`CommandResult.value`) or a named library extra; retag the epoch [I] LC-A.12-9.
- **E-68.** Ventilation reading rows, as decided with F.8.
- **E-90.** `deviceState` is a bitmap: an enum, or a binary "offline" plus flags.
- Settle with F.8 whether a TextInput also gets a sensor.

### Other platform files

- **`binary_sensor.md`, E-88.** Cause sensors and the locked diagnostic specified
  (arc fault → `problem`), or removed. Ventilation presence row (E-19).
  Window-monitor rows follow F.7.
- **`event.md`, E-81.**
  - An `event_types` column per row (e.g. `access_granted`, `access_denied`,
    `access_first_factor`, `access`; `entry`; `notification`; `ring`;
    `pressed`; alarm levels).
  - The unknown-type rule aligned with the library.
  - No `description` field.
  - The user comes from the history entry.
  - One `history` request per `historyDate` change, through `command()`.
- **`alarm_control_panel.md`.**
  - E-82: code required from `isSecured`.
  - E-83: acknowledge is a button (F.8 row).
  - E-90: ARMING rule; attribute names; shared attributes per foundation §8.
- **`media_player.md`, E-84.** Reason exposed through a diagnostic sensor (or the
  entity stays available); one volume mapping rule with `LC-F.9-<n>`.
- **`media_player.md`, E-90.** The command table trimmed to the library;
  `IDLE` instead of `stopped`; open F# checks tagged as open.
- **`camera.md`, E-86.**
  - No STREAM feature and no `stream_source`.
  - MJPEG through the proxy; stills through `async_camera_image`.
  - Secured details dropped on disconnect, re-fetched on reconnect.
  - No `/jpg/image.jpg` fallback.
- **`image.md`, E-87.** Fetched through the library operation aioloxone F.12 adds. The
  timestamp's time-zone source is named ([I] + LC), or fetch time is used.
- **`weather.md`, E-85.**
  - Forecast precipitation in mm per entry (`UnitOfPrecipitationDepth`); none in
    the current conditions.
  - Forecast `datetime` from the library helper [I] LC-A.12-5.
  - `WeatherEvent.last_update` used as given.
  - Current conditions are the first entry of the `actual` table.
  - The entity has a `translation_key` name.
  - Cross-references fixed.
- **E-90 (all files).** Open checks (F#5–F#7, F#14, F#17, F#33) are tagged open;
  the duplicate F#17 is noted for the owner.

## Owner questions (defaults in brackets)

- Q1 Storage sensor model [% of `storageMax`, `battery`, measurement — a takeover-visible change recorded in F.7 §3a].
- Q2 Daily totals' state class [`total_increasing`].

## Rules

- Write only the eight files. New ids go to F.7 (list them in the report).
  New LC ids are `LC-F.9-<n>`.
- Clean room; no legacy identifiers, paths or commits.
- Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by`.

## Verification

    grep -n 'measurement' docs/spec/entities/sensor.md   # no energy/water row with measurement
    grep -n 'secured-details flag\|whole-message signal' docs/spec/entities/*.md   # nothing
    uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/spec --report-only
    uv run --frozen prek run --all-files

## Report

Finding → section table, new ids for F.7, takeover-visible changes for F.7 §3a,
new LC ids with draft entries, the defaults used, and the prompts F.10 must align.
