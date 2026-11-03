# REVIEW-G.11 — platform specs realigned with the library — NOT MERGED

Branch `wp/G.11-spec-platforms-realign` (`894fd6c..96b8ea8`, single commit)
reviewed against its package `docs/rework/prompts/WP-G.11-spec-platforms-
library-realign.md`, the merged G.10 hand-offs (`WP-G.10.md` §7, `REVIEW-G.10.md`
§6), and the library at `main` (`df26724`; the branch report names `300e193` —
`main` moved during the wave, every claim below re-verified at current `main`).
Review worktree: approved temp dir (sandbox denies cwd under `~/github/wt`;
documented fallback of this wave).

**Two findings block the merge: the G.10 LC-rename hand-off was not carried
(finding 1) and the `presence_to_occupancy` hand-off was not carried and not
disclosed, leaving a dangling reference to a row G.10 deleted on `main`
(finding 2 — a semantic merge consequence).** Everything else is green; the
package's own verification numbers reproduce exactly. A follow-up commit on the
branch (renames + the one binary_sensor.md paragraph + two NIT lines) is the
whole repair.

## 1. Package conformance — deliverables verified against the diff

Write scope: `git diff 894fd6c...96b8ea8 --stat` = 19 platform files +
`LIVE-CHECKS.md` + report — **none** of the four G.10 files
(`foundation.md`, `storage-layout.md`, `services-and-events.md`, `README.md`)
touched. Pass.

| Deliverable (K-id) | Verdict |
|---|---|
| K-4 `autoActive`/`jalousie_auto_mode`, `mode` never read (`select.md` §3, `cover.md` §2) | pass — library `shading.md` line: "`mode` … **not decoded** … that reading is fiction"; stub `jalousie_auto_mode`, `Jalousie.auto_state_uuid` exist; both remaining "`mode` state" mentions are "never read" |
| K-8 no −1 sentinel (`sensor.md`, `switch.md`) | pass on the rule (per-state markers stay table-owned); wording NIT = finding 3 |
| K-9 mood tokens opaque text + stub/spec drift marked pending lane (`light.md`) | pass — `lighting.pyi` `int` vs `lighting.md` text tokens is real and disclosed honestly |
| K-10 `activeMode` via `active_state_from_raw`/`CUSTOM_TEMPERATURE_FLAG` `0x10`, "at or above 112" deleted (`climate.md`) | pass — both names in `climate.pyi`; flag `0x10` confirmed |
| K-11 `lcv2_is_on(active_moods, master_position, circuit_levels)`, `[]` ≡ missing (`light.md`) | pass — signature verbatim in `lighting.pyi:20` |
| K-19 half: firmware + serial from the probe, not `msInfo`; probe-result type pending lane (`sensor.md` §8) | pass — `transport.md` §2 names the fields, no public type in any interface file (library request real) |
| K-26 one ventilation table (`sensor.md` §2.8; `fan.md` points at it) | pass — rows for `overwriteUntil` (Unix s, 0 → unknown), `ventReason` (documented codes, static options), `mode` via `ventilation_mode_name`, `presenceMin/Max`, `absenceMin/Max`, `controlInfo` (level word state, title/desc/link attributes, `cmd` never attribute); `speed` explicitly row-less; stale `alarm/level` gone; `fan.md` keeps no parallel table |
| K-27 irrigation names pending lane, one LC `LC-F.12-1`, legacy wording gone (`valve.md`, `lock.md`) | pass — `controls/irrigation.md` exists, no `irrigation.pyi` at `main` (verified by `ls-tree`); `LC-F.12-1` filed in the library ledger; fork wording gone from both files |
| K-28 raw text, library `text_input_command` owns escaping (`text.md`) | pass — `text_input_command(value: str)` in `inputs.pyi:29`; escape-set question = library `LC-A.9-5` (exists) |
| K-29/K-30 `NfcAccessEvent.allowed`/`NfcHistoryType`, unknown → denied (`event.md`) | pass — `security.pyi` `NfcHistoryType` (incl. `ALLOWED_EXTERNAL`), `NfcAccessEvent.allowed`; `access-security.md` exists, `controls/security.md` path gone; `DENIED_NFC_TYPES`/`STREAM_NAMES` grep-clean |
| K-29 media names (`media_player.md`) | pass — every cited name shipped in `media.pyi` (`PLAY`, `PAUSE`, `volume_command`, `volume_step_command`, `accepts_absolute_volume`, `tts_command`, `favourite_command`, `bluetooth_command`, `presence_command`, `previous_command`, `next_command`, `RESET_BLUETOOTH_PAIRINGS`, `AudioZoneV2`, `ZoneAvailability`); old spelled verbs gone; the `audio.md` §Commands disagreement (still `command_play()` etc. — verified) is honestly handed to the library's audio lane |
| K-31 `resolve_stream_url`, no host template (`camera.md`) | pass — `SecuredDetails.resolve_stream_url(parts)` `intercom.pyi:32`, `Intercom.resolve_stream_url` `:66`; `dyndns.loxonecloud.com` literal gone |
| K-32 `globalStates.miniserverTime` timezone source (`image.md`) | pass — `structure.md:278` lists `miniserverTime` in `globalStates`; `LC-F.12-5` exists in the library ledger |
| K-33 no climate override-duration option (`climate.md` §1.4) | pass — `override_command(mode_id, until=None, …)` is an absolute-deadline slot; `fan_override_duration` kept with the `setTimer` duration argument (`F#3`); the `storage-layout.md` §1 row removal is correctly a G.10 need |
| K-34 shared attributes cited via `foundation.md` §8 (`select.md`, `alarm_control_panel.md`) | pass |
| K-37 0.5 step = library [P], `F#32` re-scoped to the schedule-preset check, "below" → "above", own LC for the streamed offset sign (`climate.md`) | pass — `LC-I.G11-1` minted for exactly that |
| K-38 static enum options, no option named `unknown`, dB → `sound_pressure`/measurement, `TURN_ON` resolved (not advertised), library **clamps** (`sensor.md`, `media_player.md`, `fan.md`, `number.md`, `light.md` `[I] LC-A.9-2`) | pass — all five sub-items verified in the files; `LC-A.9-2` exists in the library ledger; `homeassistant.components.sensor.const` compatibility-table pointer kept honest |
| K-51 health keys frozen in the integration id module, seeded once from `SysInfo.known_children`, `sys_info` never polled by the library, B.29 owns the timer (`sensor.md` §8.1) | pass — matches `system.pyi:104-109`, `system.md` §known-children names (watchdog, reboot reason, carrier/SD/socket/DNS/NTP/mail counters, `MaxHeap`, …) and `transport.md` §5.7; the merged `storage-layout.md` §3 `health_<key>` row cites this very section — consistent |
| K-53 scene half: mood scenes gated on `generate_scenes`; `-scene` cites §3 (`scene.md`) | pass — gate present; registration note now satisfied by `main` (see notes) |
| K-55 `manualPosition` (Jalousie) vs `moveToPosition` (Window), no awning invention, both `lamelle_command` shapes named (`cover.md`) | pass — `shading.pyi`: module `lamelle_command(position, jitter=None)` `:36` vs method `Jalousie.lamelle_command(open_tilt_percent)` `:95`, verbatim |
| K-1 every "F.10" hand-off replaced by the decision itself (all platform files) | pass — `F\.10` grep hits **zero** platform files on the branch |

## 2. G.10 hand-off audit (merged `WP-G.10.md` §7 + `REVIEW-G.10.md` §6)

| Hand-off to G.11 | Verdict |
|---|---|
| Rename `LC-F.7-2`/`LC-F.7-3` → `LC-I.F7-2`/`LC-I.F7-3`, `LC-F.9-1…6` → `LC-I.F9-1…6` in the platform files | **fail — finding 1** |
| Delete `binary_sensor.presence_to_occupancy` reference | **fail, undisclosed — finding 2** |
| Delete `button.intercom_output_domain` reference | pass — grep-clean in every platform file (only the G.10 file carried it, and G.10 retired it) |
| `binary_sensor.md` must not build the lock diagnostic (`-locked` dropped) | pass — §3 keeps the *arbitration* (dropped, unregistered, must not gain a row) and matches merged `main`: `storage-layout.md` §3 carries no `-locked` row |
| `scene.md` gates on `generate_scenes`, cites the registered `-scene` | pass |
| `button.md` `/confirm` registered | pass — branch says "pending registration … ids owner registers"; `main` registers `<uuidAction>/confirm` at `storage-layout.md` §3 — satisfied by the merge |
| `sensor.md` NFC last-user + tracker sensor rows, frozen `health_<key>` set | pass |
| Shared-attribute set via `foundation.md` §8 | pass |
| `climate_override_duration` K-33 treatment | pass (platform half; row removal is G.10's) |

Timing is considered and does not excuse findings 1–2: the branch is off
`894fd6c` (17:27), which predates G.10's merge (`5f4dacc`, 22:40), but the tip
`96b8ea8` is 23:03 — after — and the report shows the package reading G.10's
output (its §4 is a two-way hand-off). The package prompt itself says "ids from
G.10 by report", and `REVIEW-G.10.md` §6 records the allocation: "G.11 **must
carry** the platform-file renames and the `presence_to_occupancy` /
`button.intercom_output_domain` deletions". Report hand-off #8 declines the LC
renames as "the owner patch's" citing K-36 — that was overridable before the
merge, but the merged review already allocated them here, and the owner LC
patch cannot reach into platform files that G.11 owns in this very merge.

## 3. Findings (ranked)

1. **[MAJOR] The K-36 LC-id rename was not carried in the platform files.**
   22 live citations of colliding, unfiled integration ids remain in the four
   files G.11 owns: `binary_sensor.md:85,118,205,206,207`, `sensor.md:209,273,
   302,327,395,407,522,722,726,729,730,731,733`, `media_player.md:155,221`,
   `alarm_control_panel.md:188`. `LC-F.7-2`/`LC-F.9-1/4/5/6` collide with the
   **library's** own `LC-F.7-x`/`LC-F.8-1`/`LC-F.9-1` (different questions), and
   none is filed in this repo's `LIVE-CHECKS.md` — the README:16 promise ("an
   entry for every [I]") stays broken by G.11's files even after the merge.
   **Fix:** rename every platform-file citation `LC-F.7-2` → `LC-I.F7-2`,
   `LC-F.9-1…6` → `LC-I.F9-1…6` (the owner LC patch files those ids from the
   `WP-F.7.md` §7 / `WP-F.9.md` §4 drafts per `REVIEW-G.10.md` §6); update the
   report §4 hand-off #8 to say the platform side is done and only the filing
   remains. `LC-F.7-3` appears only in `services-and-events.md` (G.10's file) —
   nothing to do in platform files for it.
2. **[MAJOR] `binary_sensor.md:76-86` still cites the deleted
   `presence_to_occupancy` exception — a dangling reference after the merge,
   and it was not disclosed.** The paragraph says the
   `declared_exceptions.binary_sensor.presence_to_occupancy` exception "is
   refused here, so **that row of `storage-layout.md` §3a** has no spec behind
   it and the move dies" — but merged `main` (G.10, `5f4dacc`) **deleted that
   §3a row and retired the exception entry**; there is no row left to "have no
   spec behind it". The hand-off said delete this reference; this package
   edited `binary_sensor.md` (the `-locked` paragraph two bullets away) and left
   it, and the report §4 never mentions it. A B.13 implementer reading the
   merged file looks for a row that no longer exists.
   **Fix:** rewrite the sentence to the decision itself — no occupancy move;
   the requested class change and its `declared_exceptions` row were refused and
   removed from `storage-layout.md` §3a by the ids owner — and carry the
   `LC-F.7-2` at `:85` to `LC-I.F7-2` per finding 1.
3. **[NIT] `sensor.md:36-37`: "the old error sentinel is out of the library's
   public surface" is not true at library `main`.** `inputs.pyi` `__all__` still
   exports `LOXONE_ERROR_VALUE` and `inputs.py::analog_value` still maps −1 →
   `None`; `inputs.md` §Analog values states the no-marker rule normatively and
   explicitly defers the interface regeneration to whoever implements the flip
   (the WP-F.12 public-API row). This is the same wording class
   `REVIEW-G.10.md` §3 flagged for `foundation.md` (SUGGESTION there);
   `foundation.md` §6 — cited in the same bullet — carries the disclosure, so
   the rule itself is divergence-proof.
   **Fix:** tag the clause "pending the WP-F.12 public-API row" (or say "is
   retired by `controls/inputs.md`; the shipped interface file still exports it
   until the WP-F.12 row lands"), matching the package's own pending-lane style.
4. **[NIT] `LC-I.G11-1` and `LC-I.G11-2` omit the `**Why it matters:**` line**
   every sibling entry carries (`LC-R.5a-*`, `LC-F.8-*`) and that the file's
   preamble promises each open row states. The Blocking/Fail lines carry most of
   the content; add the labelled line so the owner's filing pass can copy the
   entry verbatim.

## 4. LIVE-CHECKS.md diff audit

Exactly three changes, nothing else: `LC-R.5a-17` → dated **retired** result
transferring the test plan unchanged to library `LC-F.12-1` (filed — verified in
the library ledger), new `LC-I.G11-1` (**Blocking: no**, read-only observation
first, exact test, pass/fail, owned by WP-B.9, economy-offset sign — the K-37
own-LC exactly as specified), new `LC-I.G11-2` (**Blocking: yes** — correctly
marked: the test sends `setOperatingMode` from HA; app-reference pass first;
gated, owner-run, "never send the command until the answer lands" discipline
kept). O8 prefix used. No serials, MACs, IPs, tokens or NFC values anywhere in
the diff (pattern grep + gitleaks hook both clean). Finding 4 above is the only
structural gap.

## 5. Library spot-check results (all at `aioloxone` main = `df26724`, read
`git show main:<path>` — shared checkout never switched)

| Spec claim | Library fact | Verdict |
|---|---|---|
| `jalousie_auto_mode`/`JalousieAutoMode`/`Jalousie.auto_state_uuid`; `autoActive` is the state; `mode` state "not decoded … fiction" | `shading.pyi:29,73,98`; `shading.md` §Jalousie rows 47–48 | pass |
| `lamelle_command(position, jitter=None)` module fn vs `Jalousie.lamelle_command(open_tilt_percent)` method | `shading.pyi:36` vs `:95` | pass |
| ventilation: `overwriteUntil` Unix s with 0 = no timer; `ventReason` 0–10 code table; `ventilation_mode_name`; `command_timer/preset/automatic/presence_min…`; `speed` is the fan property | `ventilation.md:27,29`; `climate.pyi:188,505-511` | pass |
| `active_state_from_raw`, `CUSTOM_TEMPERATURE_FLAG` = `0x10`, `unpack_custom_temperature`, `override_command(…, until=None, …)` | `climate.pyi:11,112,121,136`; `climate.py:399` | pass |
| `analog_value` "no marker" per `inputs.md` — but shipped code still maps −1 → `None` via `LOXONE_ERROR_VALUE`, which is still in `inputs.pyi.__all__` | `inputs.md` §Analog values (normative, defers regen); `inputs.py:256-267,93` | **finding 3** (doc-vs-doc pass, wording overclaim) |
| mood tokens: stub `int` vs `lighting.md` text tokens | `lighting.pyi:11,18` vs `lighting.md` §Mood ids | pass — drift real, disclosed, marked pending lane |
| `lcv2_is_on(active_moods, master_position, circuit_levels) -> bool \| None` | `lighting.pyi:20` | pass |
| media names `PLAY`/`PAUSE`/`volume_command`/… / `ZoneAvailability`; `audio.md` still spells `command_play()` etc. (disagreement handed upstream) | `media.pyi:9-48`; `audio.md:88-92` | pass — upstream note accurate |
| `SysInfo.known_children` seed names; `parse_sys_info`; `sys_info` caller-initiated, never polled | `system.pyi:104-109`; `system.md:96-98`; `transport.md` §5.7 | pass |
| `SecuredDetails.resolve_stream_url(parts)`, `Intercom.resolve_stream_url`, `stream_url_from_address`, `parse_secured_details` | `intercom.pyi:32,34,66,86` | pass |
| `NfcHistoryType` (incl. `allowed_external`), `NfcAccessEvent.allowed`; `access-security.md` | `security.pyi:80,89,91,100,106` | pass |
| `WeatherServer.actual_uuid/forecast_uuid/state_name` | `weather.pyi:59-62` | pass |
| `globalStates.miniserverTime` | `structure.md:278` | pass |
| `text_input_command(value: str)`; `timed_switch_is_on` | `inputs.pyi:29,44` | pass |
| irrigation names spec-only: `controls/irrigation.md` exists, **no** `controls/irrigation.pyi` | `ls-tree main` (0 irrigation entries in interface dir) | pass — pending-lane marking honest |
| library LC ids cited: `LC-F.12-1`, `LC-F.12-5`, `LC-A.9-2`, `LC-A.9-5`, `LC-A.10-5`, `LC-A.12-6`, `LC-F.10-4` | all filed in library `LIVE-CHECKS.md` | pass |

D/O/[I] honesty: every [I] in the touched lines names its LC; the two invented
write/read guesses are newly gated (`LC-I.G11-1/2`), not asserted. No fabricated
names found in 16 spot-check groups.

## 6. Re-runs (reviewer, on `96b8ea8` in the approved temp worktree)

| Check | Result |
|---|---|
| Write scope (`--stat`) | 19 platform files + `LIVE-CHECKS.md` + report; none of G.10's four |
| `grep 'F\.10' docs/spec/entities/*.md` | 3 hits, all G.10 base-tree files (`README.md:79`, `storage-layout.md:235/:244`) — zero platform hits. **Note:** already fixed on `main` by G.10's own final pass — the merged tree's `F.10` grep is exactly the four accepted `LC-F.10-4` library-id hits (`REVIEW-G.10.md` §2) |
| sentinel grep (`DENIED_NFC_TYPES\|STREAM_NAMES\|command_play\|LOXONE_ERROR_VALUE`) | 1 hit, `foundation.md:221` (branch base; `:302` on merged `main`) — G.10's file, disclosed, correctly not touched |
| `` grep "`mode` state" select.md cover.md `` | 2 hits, both "never read" — met |
| `grep -niE 'f[o]rk|older project'` | 2 hits, `storage-layout.md:68/:394` (G.10, K-40) — platform files clean |
| citation lint (library-`main` `citations.py` copy, repo venv python, `--report-only`, run with the tree as root) | branch **3 hits / 1 file**, all `storage-layout.md` (17 `pyloxone` verbatim-string row, 68/394 `fork`); baseline `894fd6c` **7 / 3**; strict subset — no new hits |
| `uv run --frozen prek run --all-files` (via `--directory`/`--cd` fallback) | **all 16 hooks Passed** (incl. gitleaks, protected files, fast pytest subset) |
| `uv run pytest` | not run — package changes no code/tests; the prek fast subset passed (same as the package) |
| Trailers `git log 894fd6c..96b8ea8 --format=%B` | none |
| Secrets grep over the diff | clean (all matches are prose: mood-token wording, "no password … ever an attribute") |
| Test-merge onto current `main` (`5a8c84c`) | **automatic merge clean** (zero file overlap `894fd6c..main` × branch; `LIVE-CHECKS.md` unmoved on `main` since the base) — but see findings 1–2 for the **semantic** conflict carried by the merge |

## 7. Notes for the orchestrator (not G.11 findings)

- **Report hand-off #4 is stale** (harmlessly): `-scene`, `-server_state`,
  `-client_state`, `-unsupported`, `-link_<subentry-id>` and
  `<serial>-health_<key>` are **already registered** in merged
  `storage-layout.md` §3 (`main` lines 240-246, 258-259), and `/confirm` at
  :240. `scene.md`'s "must be registered before B.7 builds" and `button.md`'s
  "pending registration" both resolve at merge. The hand-off to G.10 can be
  closed.
- **Post-merge census drift in G.10's file:** `README.md` "30 open [I] in five
  families" (`REVIEW-G.10.md` §1 recount) becomes **31 in six families** after
  G.11 (+`LC-I.G11-1/2`, −`LC-R.5a-17` retired; Blocking `LC-R.5a` count 8 → 7).
  Fold this into the owner LC patch along with the `LC-I.F7-2/3`, `LC-I.F9-1…6`
  and `LC-I.G10-1` filings — the README census, not G.11's file, needs the line.
- **Library-lane hand-offs** (from report §4, all verified real here):
  1. `controls/audio.md` §Commands verbs vs shipped `media.pyi` names — rename
     or annotate in the audio lane.
  2. `lighting.md` mood-token `int → str` with no CG item, contradicting
     `lighting.pyi` — a pin-breaking change without a gate entry.
  3. Name the typed connection-probe result publicly (`transport.md` §2 calls
     it public; no stub names it) — gate request before B.29.
  4. `controls/irrigation.md` has a full lane spec with no `irrigation.pyi` —
     every valve name is pending lane until the stub ships.

## 8. Verdict

**NOT MERGED.** Repair is one small commit on the branch: finding 1 (22 id
renames + report §4 #8 line), finding 2 (one paragraph, `binary_sensor.md:76-86`),
NITs 3–4 at the reviewer's discretion. On re-review this merges without
re-running the library table (all 16 groups above stand).
