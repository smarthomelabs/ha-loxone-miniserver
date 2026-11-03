# REVIEW-G.10 — spec foundation and takeover closure — MERGED

Branch `wp/G.10-spec-foundation-closure` (`5aaaf9c..6f8cebe`, 4 spec commits +
report) reviewed against its package `docs/rework/prompts/WP-G.10-*.md` and
merged into `main` at `5f4dacc` (observed main `683b13f`, ancestry-checked,
landed by CAS `update-ref`). Review worktree: approved temp dir (the sandbox
denies command cwd under `~/github/wt`; documented fallback of this wave).

## 1. Package conformance

| Deliverable | Verdict |
|---|---|
| §3 registry: `/confirm`, `-scene`, `-server_state`, `-client_state` rows; `-locked` row gone; arbitration closed ("no package adds an id outside this file"); `/mute`-twice-by-control-type note; K-50 separator-count and "same platform" wording fixed | pass (grep re-run: three rows present, `-locked` → nothing) |
| §3a: NFC last-user + tracker rows as **sensors**, `/bell` as the event; `presence_to_occupancy` deleted; intercom → **not continued** (domain change, exception entry retired); `sensor.storage_level_model` added; TextInput sensor + never-pushed energy registers listed; −1-statistics rule; untagged-[I] rows never reject before the `LC-I.F7-2` dump — stated once as the governing rule | pass |
| §1 options: new key + reader (B.6/B.7/B.20) per carried key; B.4 creates every key and step (K-43); `scene.md` gates on `generate_scenes` (K-53) | pass |
| §4: legacy device wins collisions (K-12); snapshot records the full identifier set; collision pre-check (K-50); complete serial-bearing id list with the one decision *replace the entry, never re-key* (K-46); stale cleanup skips moved entries until `takeover_review` (K-17); leftover legacy token named at finish (K-52) | pass |
| foundation §1.2/§1.4 (O1 no MAC + corrected DHCP rationale, K-19 probe pinning + library request, K-16 no `suggested_area`, K-24 automations-as-scanner-findings), §3 (setup order + seeding fallback K-3, O2 rationale K-25, B.29 owns the only timer K-51), §5 (`LoxoneLockedError` → `ServiceValidationError`, specific-before-parent K-35), §6 (no generic −1 marker, `LOXONE_ERROR_VALUE` not used, `LC-F.7-1` retired), §8 citable sentence (K-34), §10 five-name credential list (K-20), §11 CG-F12 table (K-7) | pass |
| services-and-events: alias contracts `reload` (legacy-entry-id resolution) / `sync_areas` (honours the call's `create_areas`) / `refresh_token` (O5 no-op + C.5 finding); O7 validation rule (K-48); K-13 gate/routing/validation; K-14 legacy `entry_id`; K-49 one D11 timing rule; §4 runtime `async_start_reauth` (K-15), 10.2 local pre-connect check (K-21), `user_rights` gated on `LC-I.G10-1` (K-47), 2026.11 `config_entry_id` floor (K-58) | pass |
| Clean room (K-40): `fork`/`upstream` wording gone from all four files (`PyLoxone`, `smartmacherei` kept verbatim as interface strings) | pass |
| README: open-[I] line restated — **30 in five families**; O8 prefix applied in the four files; `LIVE-CHECKS.md` untouched, drafts in report §4 | pass |

Evidence tags: every `[I]` in the four files carries its live-check id on the
same or immediately following line (mechanical sweep; the ten flagged lines
are continuations or meta-prose). No `[D]` found where the source is
inference — the one doc-cited [D] with a live code divergence is §6's analog
rule and it is disclosed there (finding 1).

**Open-[I] census (recounted, not taken on trust):** `LC-R.5a-1…18` = 18
filed in `LIVE-CHECKS.md`, **8 under Blocking** (parsed and counted: ids
1, 2, 3, 5, 6, 9, 17, 18); `LC-I.F7-2/3` drafted in `WP-F.7.md` §7, not
filed; `LC-I.F8-1…3` filed under pre-rename ids (`LC-F.8-…` present in
`LIVE-CHECKS.md`); `LC-I.F9-1…6` drafted in `WP-F.9.md` §4;
`LC-I.G10-1` drafted in this report §4. 18+2+3+6+1 = **30** as claimed.

## 2. The disclosed `F.10` contradiction — adjudicated: accepted

The package grep `F\.10` cannot go empty: **4 hits, all exactly the literal
library id `LC-F.10-4`** (foundation.md:311, :479; README.md:84, :89;
`grep 'F\.10' | grep -v 'LC-F\.10-4'` → nothing). `LC-F.10-4` is filed in the
**library's** `LIVE-CHECKS.md` and deliverable 5 (K-8) requires retiring
`LC-F.7-1` *to it* — the citation is the deliverable. Renaming a library
check id from the integration side would violate the library/integration
separation and break the library's own references; the package's own rule
("library names cited as at `main`") controls. Accepted and recorded here so
the literal grep is not re-litigated: expect exactly these four hits.

## 3. Findings

1. `[SUGGESTION]` `foundation.md` §6 (~line 296): "the library's
   `analog_value` passes every number, negatives included" is present tense
   for the pinned library, but the **merged** `analog_value` at library main
   still maps −1.0 → `None` (`src/aioloxone/controls/inputs.py:256-267`, via
   the still-exported `LOXONE_ERROR_VALUE`); inputs.md §"Analog values"
   states the no-marker rule as normative and lists the constant's removal
   as the WP-F.12 public-API row. The spec discloses the divergence ("the
   published interface files still export it … behaviour flips silently when
   the pin moves") and the integration rule is divergence-proof, so this is
   wording only: a later touch should tag the sentence "pending the WP-F.12
   public-API row", matching the package's own pending-gate style. Same
   tense sits in `storage-layout.md` §3a's −1-statistics bullet.
2. `[NIT]` `foundation.md` §3: "neither method exists at the pinned library"
   — `connect()` exists there (single-phase, arming the push stream); what
   does not exist is the *split* and `start_updates()`. The next sentence
   resolves it ("the pinned single-phase `connect()`"); tighten on a later
   touch.
3. `[NIT][PRE-EXISTING]` out of scope, disclosed: `presence_to_occupancy`
   and `LC-F.7-*/LC-F.9-*` names remain in the platform files
   (e.g. `binary_sensor.md:77`) — G.11's rename list in the report §7
   hand-offs covers them; not this package's write scope.

None blocking.

## 4. Re-runs (reviewer, on the branch tree at `6f8cebe`)

| Check | Result |
|---|---|
| Write scope | 4 spec files + report only; `LIVE-CHECKS.md` diff = 0 lines |
| Package greps (`F.10`, `-locked`, three rows, `LOXONE_ERROR_VALUE`/`suggested_area`, fork/upstream) | all pass, §1/§2 above |
| Trailers `git log 894fd6c..6f8cebe` | none (no `Co-authored-by`/`Assisted-by`/`Signed-off-by`) |
| Secrets grep on the five files | two false positives only (the phrase "the visualisation password: never logged…"; pre-existing firmware string `17.2.8.28`, on base at `894fd6c`) |
| Citation lint (citations.py from library main `df26724`, repo venv python, `--report-only docs/spec`) | branch **5 hits / 3 files**; baselines `894fd6c` **and** current `main` both **7 / 3**; branch set is a strict subset (the two removed hits are the K-40 wording) — **no new hits** |
| `uv run prek --cd <worktree> run --all-files` (sandbox cwd fallback for `cd`) | all **16 hooks Passed**, incl. gitleaks and protected-files |
| Library spot-checks (10 groups, all at library main = `df26724`, unchanged from the run) | see §5 |
| Test-merge onto current `main` `683b13f` (G.3 landed meanwhile; no file overlap) | automatic merge clean, 0 conflicts, no semantic conflict in the four owned files |

## 5. Library spot-check results (against `git -C ~/github/aioloxone show main:<path>`)

| Spec claim | Library fact | Verdict |
|---|---|---|
| probe `snr` forwarded verbatim, `version` required; typed probe result "public: serial, version, https status, local, trust" with **no named public type** in any interface file | `transport.md` §2.7 (verbatim-forward + field table + that exact sentence); `grep Probe` over `docs/provenance/interface/` → empty | pass (the K-19 library request is real) |
| `software_version_string`, `meets_minimum_firmware` public in `aioloxone.structure` | `structure/__init__.py` exports both | pass |
| merged `MINIMUM_SUPPORTED_FIRMWARE == (7, 0, 0)` vs documented floor **10.2** | `firmware.py:36`; `auth.md` §4.9 "Supported firmware floor: 10.2 … before the socket opens"; WP-F.12 §6 names the divergence | pass |
| `LoxoneLockedError` exists; contract maps it to `ServiceValidationError`; `LoxoneCommandRejected`/`LoxoneSecuredCodeError` children of `LoxoneCommandError` → `HomeAssistantError` | `errors.py:189-247`; contract §Errors table verbatim | pass |
| CG-F12-1…11 ids, names and gates (split, `secured_command` table, `fetch_file`/`sys_info`/`MAX_FETCH_BYTES`, `token_rights` raw, `https_status`, pre-connect firmware check, structure re-read + `structure_store`, `lastid` in guarantee 5, redaction hook, guarantee-1 reword vs §3.5, opt-in `structure_check_interval` + `LC-F.12-4`) | `WP-F.12.md` table + per-item sections, item-for-item | pass |
| `start_updates()` absent at pinned library; `snapshot() -> Snapshot \| None`; guarantee 1 "snapshot() returns None" before first `CONNECTED`; guarantee 5 withholds exactly `lastcode`/`lasttag`/`events` | `contract.pyi:159-161`; `contract.md` ordering guarantees 1 and 5 verbatim | pass |
| SR-7.1 five-name credential list incl. `lastid` + `nfcLearnResult`, element-wise redaction (SR-7.2) | `structure.md` SR-7.1/7.2 verbatim | pass |
| `/jdev/sys/info` caller-initiated, "Nothing in the library polls it"; `killtoken` only on integration removal (auth §4.8); supervisor owns token refresh (contract §Lifecycle) | `transport.md` §5 operations table; `auth.md` §4.8; contract §Lifecycle | pass |
| generic analog decoder has no −1 marker; `UpDownLeftRight` analog carries `error` beside `value`; per-state −1 tables (timed switch, direction) | `controls/inputs.md` §"Analog values — no generic −1 marker" (doc) — but merged code still maps −1.0 → None: finding 1 | pass with the disclosed pending state |
| cited library LC ids exist: `LC-F.10-4` (filed in library `LIVE-CHECKS.md`), `LC-A.12-9`, `LC-A.10-4`, `LC-R.2b-7`, `LC-F.12-4`; `message_center_issue_id`, `CREDENTIAL_STATES` public; `MsInfo.serial_nr` exists and `MsInfo` carries no firmware field | all found at main | pass |

## 6. OWNER DECISIONS raised (defaults used; reverse = owner patch)

- **O1** — hub registers **no MAC/IP connection**; rationale corrected (HA's
  DHCP matcher only reads registered connections). Reversal needs both agent
  skills' connection rules updated (WP-G.12).
- **O2** — `PARALLEL_UPDATES` = **1 for command platforms** (serialised
  command latency documented as the accepted cost), 0 for read-only.
- **O5** — `refresh_token` compat alias = **no-op returning success** + C.5
  scanner finding.
- **O7** — raw-command validation = **uuid exists + value validated** until
  the library names a command list; no integration-side allow-list.
- **O8** — integration live-check ids use the **`LC-I.<pkg>-<n>`** prefix.

**Owner `LIVE-CHECKS.md` patch items (report §4, nothing filed by this
package):**

- rename filed entries: `LC-B.1-1` → `LC-I.B1-1`;
  `LC-F.8-1…3` → `LC-I.F8-1…3`;
- retire (do not file): `LC-I.F7-1` — superseded by library `LC-F.10-4`;
- file under the O8 names from existing drafts: `LC-I.F7-2`, `LC-I.F7-3`
  (`WP-F.7.md` §7), `LC-I.F9-1…6` (`WP-F.9.md` §4);
- file the new draft `LC-I.G10-1` (rights-source decodability, report §4),
  gated on CG-F12-4 before it can run.

**Also for the owner queue:** the K-19 library request (name the typed probe
result publicly) belongs in the next library prompt (G.12/G.14 lane), and
G.11 must carry the platform-file renames and the `presence_to_occupancy` /
`button.intercom_output_domain` deletions listed in the report §7 hand-offs.

## 7. Merge

- Merge commit: **`5f4dacc`** (`--no-ff`, message per the run plan).
- Landed via `update-ref refs/heads/main <tip> 683b13f` after the
  ancestry check (CAS); `<tip>` is this report's own commit — `main` is
  `5f4dacc` plus exactly this file.
- Branch `wp/G.10-spec-foundation-closure` left in place; nothing pushed.

**MERGED**
