# REVIEW-F.9 — reading-platform specs: approve, merged

| | |
|---|---|
| Branch | `wp/F.9-spec-platforms-readings`, `1a02973`…`b40f40f` (11 commits) |
| Merged | `--no-ff` onto `main` `17d97fc` → **`5388b9e`**, landed by CAS ref update (`update-ref refs/heads/main 5388b9e 17d97fc`) |
| Merge conflicts | none — `git merge-tree` and the real merge are both clean against current `main` (F.1/F.2/F.4/F.5/F.6/F.7/F.8 in). `main` touched none of the eight owned files (`docs/spec/entities/` changes on main since the branch point are F.8's control-platform files plus `storage-layout.md`/`foundation.md`/`services-and-events.md`, untouched by F.9). |
| Verdict | **MERGED** |

## 1. Scope and package compliance

- `git diff --stat 1a02973...b40f40f` names **exactly** the eight owned files
  plus `docs/rework/reports/WP-F.9.md`. No code, no `LIVE-CHECKS.md`
  (`git diff 1a02973 b40f40f -- LIVE-CHECKS.md` empty), no F.7 file
  (`storage-layout.md` untouched — the hand-offs in report §9 are requests,
  verified), no `fan.md`/`text.md`/`foundation.md`.
- Trailers: `git log 1a02973..b40f40f --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'` → nothing.
- Report §4 drafts **six** `LC-F.9-<n>` entries (1–6) in the file's own shape,
  explicitly *not* written to `LIVE-CHECKS.md`. Verified.

## 2. Deliverables vs the package (reviewed against the prompt, not the report)

| Item | Where | Verdict |
|---|---|---|
| E-75 Meter-only registers, per-type tables, declared exceptions | `sensor.md` §2 preamble, §2.1–§2.6 | ✓ Meter table alone; [O] field-run emptiness cited; `sensor_energy.yaml` exception list; `F#19` stays open and is explicitly *not* evidence for the shared table |
| E-76 one storage model, takeover-visible | §2.2 | ✓ percent of `storageMax`, `battery`+`measurement`, unclamped; raw fallback without class; `sensor.storage_level_model` exception |
| E-77 NFC historyDate-only | §6, `event.md` §2–§3 | ✓ codeDate = "codes last changed", name/translation say so |
| E-78 state classes + unit table | §1, §1.1, §1.2, §2.1 | ✓ HA veto table; period totals `total_increasing` disabled; `l`→`L`, `m3`→`m³`, …; unknown token → no unit **and** no class |
| E-79 EM2/PowerUnit/Wallbox2/EFM rows, `supplyTimeRemaining` timestamp, prices | §2.3–§2.6 | ✓ 0 → unknown for supplyTimeRemaining; `monetary` only with bare currency; EFM totals + B.12's `Pre`/`Pri`/`CO2` **not in 1.0** [D absence] |
| E-80 tracker pipe form | §4, `event.md` §2 | ✓ `\x14`; JSON array tolerated [X]; unreadable ≠ empty |
| E-89 message centre via `command()`/`CommandResult.value` | `sensor.md` §7 | ✓ no unsolicited whole-message assumption; epoch [I] `LC-A.12-9`; `F#21` cited open |
| E-90 deviceState bitmap | §6 vs `camera.md` §5/`event.md` §4 | ✓ NFC bitmap (offline + flags) vs intercom code table, "no shared decoder" both directions |
| E-68 ventilation readings | §2.8 | ✓ state-uuid ids on parent device; `alarm/level`→`controlInfo` hand-off to F.8/F.10 |
| E-81 event types / no description / user from entry / one history per historyDate | `event.md` §1–§3 | ✓ all five sub-rules, aligned with `LIB access` "never assume permission" |
| E-82 code from `isSecured` | `alarm_control_panel.md` §4 | ✓ `securedDetails` named as the wrong flag with its failure mode |
| E-83 quit as button, panel never sends it | §3 | ✓ `<uuidAction>/quit`, B.15 builds; `alarm_trigger` unadvertised with reason |
| E-90 ARMING rule, no pending, attributes | §2, §5 | ✓ `armedAt`-future → arming ([I] `LC-R.5a-12`); `pending` refused with documented reason |
| E-84 reason sensors + one volume rule + `LC-F.9-1` | `media_player.md` §2, §4 | ✓ two diagnostic sensors (new ids, §3 below); `round(ha×100)`/`raw÷100`, `maxVolume` not a ceiling |
| E-90 media command table trimmed, idle for 0 | §2–§3 | ✓ fiction list as negative pin; reported `0` → `idle`; `F#5–F#7`/`F#14` cited open |
| E-86 camera: no STREAM, proxied MJPEG, details die with session, no fallback | `camera.md` §1, §3, §4 | ✓ all four |
| E-87 image blocked on library `fetch_file`; time zone named as open | `image.md` §3, §2a | ✓ blocked, not hand-rolled; observation-time `image_last_updated` + raw stamp attribute, [I] `LC-R.5a-7` |
| E-85 weather: mm/entry, first `actual` entry, `last_update` as given, `translation_key` name, cross-refs | `weather.md` §1–§4 | ✓ all five; phantom solar-radiation sensor removed |
| E-19 (this half): ventilation presence row, occupancy refused | `binary_sensor.md` §1, §3 | ✓ presence on state-uuid, no suffix; refusal argued and kills `presence_to_occupancy` |
| E-90 duplicate `F#17` noted | `event.md` §2/§6, report §6.1 | ✓ |
| TextInput sensor settled | `sensor.md` §3 | ✓ no sensor; takeover "not continued" via `LC-F.7-2` |

## 3. F.7 alignment claims — independently verified on `main` (`17d97fc`, F.7 at `edb5ff2`)

- `<uuidAction>-locked` row present at `storage-layout.md:225` — exactly the row
  F.9 asks F.10 to delete (request, not edit). ✓
- `-server_state` / `-client_state` genuinely absent from the new-id table —
  genuinely new. ✓
- `binary_sensor.presence_to_occupancy` (§3a, line 345) already says "or the
  move dies"; `binary_sensor.md` §3 says `presence`, so the move dies as the
  §3a row's own text anticipates. ✓

**Hand-off requests to the F.7 owner / F.10** (from report §2/§9, confirmed
legitimate): add `<uuidAction>-server_state` and `<uuidAction>-client_state`
rows to `storage-layout.md` §3; delete the `<uuidAction>-locked` row (§3,
line 225); §3a: add `sensor.storage_level_model`, delete
`binary_sensor.presence_to_occupancy`; the §3a takeover table in report §3.

## 4. Re-runs (on the test-merged tree at `5388b9e`)

- `grep -n 'measurement' docs/spec/entities/sensor.md` → 43 mentions; **no
  energy/water/gas/volume-class row assigns `measurement`** — every hit is the
  negative rule ("never `measurement`"), a power/battery/flow-rate row, or the
  explicit classless row. Pass.
- `grep -n 'secured-details flag\|whole-message signal' docs/spec/entities/*.md`
  → nothing. Pass.
- Citations lint (`citations.py` from `aioloxone main 9a9955c`, run under the
  pinned venv): **baseline `main` = 11 hits / 6 files; merged tree = 7 hits /
  3 files** (`lock.md`, `valve.md` — F.8's; `storage-layout.md` — F.7's). The
  4 removed hits are exactly the old "legacy fork" wording in F.9's own
  `camera.md` (×2), `image.md`, `weather.md` (commit `4742ec9`). **Zero hits in
  all eight owned files, zero new hits anywhere.** Matches the report.
- `uv run prek run --all-files` → 16 hooks, all Passed. (`uv sync --frozen`
  needed the usual `../aioloxone` symlink in the scratch worktree; nothing in
  the repo changed.)
- Trailers: none (see §1).
- Library symbols: all 21 `LIB` names found at library `main` `9a9955c`
  (`git grep main` across `docs/spec`, `docs/contract.md`, `src`);
  `SmokeCause`/`NfcAccessEvent` in `src/aioloxone/controls/security.py` as the
  report says; `fetch_file` and `secured_command` genuinely absent from the
  library API (named as unmerged WP-F.12 proposals only). ✓
- Live-check citations: `F#5`,`F#6`,`F#7`,`F#14`,`F#16`,`F#17`(both rows),
  `F#19`,`F#21`,`F#23`,`F#24`,`F#25`,`F#26`,`F#33` are all `Result: open` in
  `LIVE-CHECKS.md` and cited as open; `F#1` (RESOLVED 2026-09-13) and `F#27`
  (CONFIRMED 2026-10-18) cited as confirmed. No open check cited as settled. ✓
- Secrets sweep: no IP/MAC/serial literals in the eight files (the two regex
  hits are the firmware version `12.2.9.14`). ✓

## 5. Findings

1. **Minor — undefined evidence tag `[S]`** (`weather.md:127`, introduced by
   this branch's `84f47c7`). Neither tag table (`docs/spec/entities/README.md`
   "How to read the evidence tags", `docs/rework/prompts/README.md` §4.4)
   defines `[S]`. It mirrors a pre-existing deviation in F.8's `climate.md:191`
   (merged at `9fb9df4`). Fix: F.10 either retags both to `[D]`+named
   library-rule reference or adds `[S]` ("shared library rule") to the README
   table. Not blocking: the sentence's live-check anchor (`LC-A.12-8`/
   `LC-R.5a-14`) is correct.
2. **Note — `LC-F.9-1`…`LC-F.9-6` are cited by the eight files but do not yet
   exist in `LIVE-CHECKS.md`** (grep count 0). Intended: the package owns only
   the eight files and report §4 holds the six drafted entries. Whoever next
   edits `LIVE-CHECKS.md` (F.11 owns it per the report) must file them, or the
   rule 6 "named helper with an LC entry" chain is incomplete at first build.
3. **Note for the owner** (report §6.2, confirmed reasonable): `F#5–F#7`
   status wording — B.21's card says "close as superseded" while the specs
   cite them open; the owner decides, the specs read the same either way.

Judgement calls reviewed and accepted as argued in place: dropping
`-locked` (`binary_sensor.md` §3), refusing the occupancy move (§3), `idle`
for reported `0` (`media_player.md` §2), the bounded first-frame still for v2
(`camera.md` §4), observation-time `image_last_updated` (`image.md` §2a),
`ring` over `press` (`event.md` §1).

## 6. Landing

- Merge commit `5388b9e` (two parents `17d97fc` + `b40f40f`), message
  `Merge branch 'wp/F.9-spec-platforms-readings': reading-platform specs (E-75..E-90)`.
- Landed with `update-ref refs/heads/main 5388b9e 17d97fc` after
  `merge-base --is-ancestor` confirmed; branch and its worktree left in place.
