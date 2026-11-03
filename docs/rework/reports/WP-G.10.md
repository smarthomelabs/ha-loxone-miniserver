# WP-G.10 run report — Spec team: foundation and takeover closure

Branch `wp/G.10-spec-foundation-closure`, 4 spec commits off `main` at
`894fd6c` plus this report. Spec-team package: the four shared files
`docs/spec/entities/{foundation,storage-layout,services-and-events,README}.md`
and nothing else. No code, no tests, no `LIVE-CHECKS.md` edit, no platform
file. Library facts read through `git -C ~/github/aioloxone show main:<path>`
(library `main` was `df26724` during this run; every cited name re-checked
there). Nothing pushed. Branch left for review
(`docs/rework/queue/REVIEW-template.md`).

## 1. Decisions — all taken at the package's defaults

| Q | Default used | Where it lands |
|---|---|---|
| O1 (K-18) | hub registers **no MAC**; rationale corrected — HA's DHCP matcher only *reads* registered connections, it never writes one | `foundation.md` §1.2 |
| O2 (K-25) | `PARALLEL_UPDATES` stays **1 for command platforms**, serialised-command latency stated as the accepted cost; 0 for read-only | `foundation.md` §3 |
| O5 (K-23) | `refresh_token` alias is a **no-op returning success** plus a C.5 scanner finding | `services-and-events.md` §1 |
| O7 (K-48) | command validation is **uuid-exists + value-validated** until the library names a command list; no integration-side allow-list | `services-and-events.md` §1, §2 |
| O8 (K-36) | integration live checks use **`LC-I.<pkg>-<n>`**; applied inside the four files | all four files, `README.md` list |

## 2. K-id → change

| K | Where | What the spec now says |
|---|---|---|
| K-1, K-2 | storage-layout §3 | id registry **final**: `/confirm`, `-scene`, `-server_state`, `-client_state` added; the lock-state diagnostic row dropped; arbitration paragraph rewritten ("no package adds an id outside this file"); every WP-F.10 delegation replaced by the decision |
| K-50 | storage-layout §3/§3a/§4 | history follows the **entity id**; moves change the registry `platform`, keep the **domain**; separator note without a stale count; entity-move row gains the collision pre-check (HA validates the old platform only) with the legacy record winning |
| K-22, K-8 | storage-layout §3a | event row corrected (`/bell` event; NFC last-user and tracker are **sensors**); alarm-level/notification events named as new ids with no legacy row; `presence_to_occupancy` row deleted; intercom output becomes **not continued (domain change)** and its `declared_exceptions` entry retired; `sensor.storage_level_model` row added; TextInput sensor and never-pushed energy registers listed as not continued; **−1 now enters statistics** rule; governing rule "untagged [I] rows never reject a taken-over entity until the `LC-I.F7-2` dump" |
| K-53, K-43 | storage-layout §1 | each carried option gets new key + reader (B.6/B.7/B.20); `scene.md` §1 must gate on `generate_scenes`; **B.4 creates every option key and form step**, others read and translate only |
| K-12 | storage-layout §4 | **legacy device wins** on identifier collision: re-point fresh entities, remove the fresh device, then rewrite the legacy record |
| K-46 | storage-layout §4 | complete serial-bearing id list (4 frozen hub ids, notifications, weather, every `health_<key>`, hub identifier) with one decision: **replace the entry, never re-key an id**; mismatched embedded serial is a `takeover_review` finding |
| K-17 | foundation §1.3 + storage-layout §4 | stale cleanup skips takeover-moved entries until `takeover_review` resolves; order adopt → review → cleanup |
| K-52 | storage-layout §4 | `takeover_finish` **names the leftover legacy token** (never copied, so not revocable here; Loxone Config deletes it) |
| K-24 | foundation §1.2, storage-layout §2/§4 | device id, area and labels survive; `domain: loxone` device automations are explicit **scanner findings** (C.5) |
| K-18, O1 | foundation §1.2 | corrected MAC rationale; skill alignment named as owner patch (WP-G.12) |
| K-19 | foundation §1.2, storage-layout §1 | serial = probe `snr` verbatim, never `MsInfo.serial_nr`; `sw_version` = probe `version` through `software_version_string`; **library request**: name the typed probe result publicly |
| K-16 | foundation §1.2/§1.4 | `suggested_area` not used; `area_id` only via the §1.4 pass under `areas`, last-applied record written in the same step |
| K-3 | foundation §3 | setup order `connect()` → hub → platforms → `start_updates()` (**CG-F12-1, pending gate**); until the gate, every entity seeds on attach from `snapshot()` (`None` before the first `CONNECTED`) |
| K-25, O2 | foundation §3 | corrected PARALLEL_UPDATES rationale (platform semaphore wraps service calls) with the latency documented |
| K-51 | foundation §3, storage-layout §3 | `/jdev/sys/info` is caller-initiated; **B.29 owns the only poll timer**; health key set frozen in the integration's id module |
| K-35 | foundation §5, §1.2 | `LoxoneLockedError` → `ServiceValidationError`; other command errors → translated `HomeAssistantError`; specific classes before the parent; the one device-name rule |
| K-8 | foundation §6, §11; storage-layout §3a | generic decoder has **no −1 marker** (library `controls/inputs.md`); `LOXONE_ERROR_VALUE` **not used**; `LC-I.F7-1` retired to library `LC-F.10-4`; −1-statistics note |
| K-34 | foundation §8 | one citable sentence for the eight shared attributes |
| K-7 | foundation §11 (new) | Library dependencies table, one row per CG-F12-1…11 with the rule that needs it, all marked **pending gate** |
| K-20 | foundation §10, storage-layout §5, services §2 | the five-name credential list (`lastcode`, `lasttag`, `events`, `lastid`, `nfcLearnResult`) citing SR-7.1; `lastid` in the contract only with **CG-F12-8**; shim drops all five; diagnostics use the library redaction (CG-F12-9) |
| K-23, O5 | services §1 | `reload`, `sync_areas` (honours the call's `create_areas`) and `refresh_token` aliases defined |
| K-48, O7 | services §1, §2 | validation = uuid exists + value validated, until the library names a list |
| K-13 | services §2 | `loxone_send*` listeners gated on `legacy_compat`, resolve to one entry, validated as §1 |
| K-14 | services §2 | compat payloads carry the **legacy** entry id while `legacy_compat` is on |
| K-49 | services §2 | D11 timing in one sentence: one HA minor release after takeover, then deprecation and removal — no day-count variant |
| K-15 | services §4 | setup raises `ConfigEntryAuthFailed`; runtime calls `async_start_reauth` + marks unavailable |
| K-21 | services §4 | `firmware_unsupported` from a **local 10.2 pre-connect check** via `meets_minimum_firmware` until CG-F12-6 lands with a corrected constant |
| K-47 | services §4 | `user_rights` gated on new `LC-I.G10-1` |
| K-58 | services §4 | `config_entry_id=` requires HA 2026.11; issue tests run on the 2026.11 floor venv |
| K-40 | storage-layout §1/§3a/§6, README [O] row | clean-room wording gone from the four files (`PyLoxone` and `smartmacherei` kept verbatim as interface strings) |
| K-36, O8 | README + all files | open [I] list restated: **30** in five families with filing state; renames and drafts listed below |

## 3. Final new-id list (storage-layout §3, as closed)

`<serial>-loxone_notifications` · `<serial>-loxone_weather` ·
`<uuidAction>/access` · `/press` · `/entries` · `/level` · `-camera` ·
`-last-visitor` · `/zone<id>` · `/quit` · `/mute` (smoke button; the frozen
intercom `/mute` switch is the same suffix on a different control type) ·
`/ack-filter-change` · `/confirm` · `-scene` · `-cause_<name>` ·
`-server_state` · `-client_state` · `-unsupported` ·
`-link_<subentry-id>` · `-health_<key>` (key set frozen in the integration's
id module). **Removed:** the lock-state diagnostic sensor.

## 4. Live checks — owner's `LIVE-CHECKS.md` patch

Renames of already-filed entries: `LC-B.1-1` → `LC-I.B1-1`;
`LC-F.8-1`…`LC-F.8-3` → `LC-I.F8-1`…`LC-I.F8-3`. Retire (do not file):
`LC-I.F7-1` — superseded by the library's `LC-F.10-4`.

File under new names, from existing drafts: `LC-I.F7-2`, `LC-I.F7-3`
(text: `docs/rework/reports/WP-F.7.md` §7, renamed inline);
`LC-I.F9-1`…`LC-I.F9-6` (text: `docs/rework/reports/WP-F.9.md` §4,
renamed inline).

New draft, filed nowhere until the owner pastes it:

### LC-I.G10-1. repairs: token rights — is there a decodable user-rights source?

- **Blocking:** no (it gates one repair key; without it `user_rights` stays
  diagnostics-only). Owned by: WP-B.29 (repairs/diagnostics), after
  CG-F12-4 (`token_rights`) lands in the library.
- **Spec:** `docs/spec/entities/services-and-events.md` §4.
- **The doubt:** [I] a "your rights are too low" repair needs a source a
  human can decode. The structure file's `currentUser.userRights` field is
  contradictory on real captures (library `LC-R.2b-7`), and the library's
  `token_rights` is raw and undecoded (CG-F12-4, pending gate).
- **Observe first (read-only):** after CG-F12-4 lands, read
  `session.token_rights` on a visualisation user with deliberately limited
  rights and compare against what that user may operate in Loxone Config.
  Do not send commands that change anything.
- **Pass:** a named mapping from token-rights parts to user-facing rights
  exists → `user_rights` may become a repair using that mapping.
- **Fail:** raw text with no stable structure → the key is dropped from the
  plan, rights stay in diagnostics.
- **Why it matters:** a repair that mislabels sufficient rights as
  insufficient is worse than no repair; it sends owners to the wrong
  settings page.
- **Result:** open.

## 5. Verification

| Check | Result |
|---|---|
| `grep -n 'F\.10' docs/spec/entities/{foundation,storage-layout,services-and-events,README}.md` | **4 hits, all the literal library id `LC-F.10-4`**, which deliverable 5/K-8 requires as an exact citation (`grep 'F\.10' \| grep -v 'LC-F\.10-4'` → nothing). The package grep cannot go empty without renaming a library check id from the integration side — a spec-vs-prompt contradiction, reported, not worked around |
| `grep -n -- '-locked' storage-layout.md` | nothing ✔ |
| `grep -n -- '-server_state\|/confirm\|-scene\`' storage-layout.md` | three table rows present (+ the closed-arbitration paragraph naming them) ✔ |
| `grep -n 'LOXONE_ERROR_VALUE\|suggested_area' foundation.md` | 3 lines, each stating **not used** ✔ |
| `grep -niE 'f[o]rk\|upstream'` over the four files | nothing ✔ (repo-wide hits remain only in G.11's platform files and the stored-title interface row, out of this package) |
| citation lint (`citations.py --report-only docs/spec`, script from a detached **library `main`** worktree) | branch **5 hits in 3 files** vs base `main` **7 hits in 3 files** — **no new hits**; the two removed are this package's `fork` wording. Interpreter: the repo venv's Python 3.14.8 (system python3 is too old for the script) |
| `uv run prek run --all-files` | all 16 hooks **Passed**, run as `prek --cd <worktree>` (the sandbox denies `cd` into the scratch worktree; same substitution as WP-F.7, no guard bypassed) |
| commit hygiene | `git log main..HEAD --format=%B \| grep -iE 'co-authored-by\|assisted-by\|signed-off-by'` → empty; `uv.lock`/`pyproject.toml` untouched |
| new tests / non-vacuity | none: spec-only package, wrote no tests, so nothing to prove non-vacuous |
| `LIVE-CHECKS.md` | untouched, per the package's write-scope; drafts live in §4 for the owner's patch |

## 6. Deviations and substitutions

1. **Worktree location.** `~/github/wt/ha-loxone-miniserver-G.10` was
   created as the recipe says, then the branch was re-checked out in a
   scratch worktree under the approved temp dir because the sandbox denies
   command cwd under `~/github/wt` (documented fallback of this wave). The
   branch `wp/G.10-spec-foundation-closure` lives in the repository; the
   temp worktree is disposable.
2. **F.10 grep vs `LC-F.10-4`** — see the verification table; a reviewer
   running the literal grep should expect exactly those four hits.
3. Library `main` during this run was `df26724` (the orchestrator's context
   named `2ad4fd0`); every name cited was re-verified at `main` at run time.
4. `climate_override_duration` (review K-33 / owner Q6 default "drop") is
   **not touched** — it is not in this package's deliverables; the row still
   stands in §1 and the decision belongs to G.11 (climate.md) + G.13.

## 7. Hand-offs

**To WP-G.11 (platform specs):** rename `LC-F.7-2`/`LC-F.7-3` →
`LC-I.F7-2`/`LC-I.F7-3` and `LC-F.9-1…6` → `LC-I.F9-1…6` in the platform
files; delete `binary_sensor.presence_to_occupancy` and
`button.intercom_output_domain` references; `binary_sensor.md` must not
build the lock diagnostic (id dropped); `scene.md` §1 gates on
`generate_scenes` and cites the now-registered `-scene`; `button.md`
`/confirm` is registered; `sensor.md` gains the NFC last-user and tracker
sensor rows and the frozen `health_<key>` set; the shared-attribute set is
cited via the one sentence in `foundation.md` §8; `climate_override_duration`
gets its K-33/Q6 treatment.

**Prompt lines G.13 must carry (B.3–B.16):**
- B.3: setup order `connect()` → hub → platforms → `start_updates()`,
  marked pending CG-F12-1, plus the `snapshot()` seeding fallback until the
  gate; hub with **no MAC**, no `suggested_area`, serial/`sw_version` from
  the library probe.
- B.4: creates **every** option key and form step (three carried keys +
  the §1 new keys); no other package edits an options flow.
- B.5: the closed §3 list is the only id source; frozen-vs-new keyed by
  (suffix, control type); `PARALLEL_UPDATES` cites `foundation.md` §3.
- B.6/B.7: read `generate_lightcontroller_subcontrols` / `generate_scenes`;
  `-scene` registered.
- B.11/B.13/B.15/B.21: build only registered ids — `-locked` must **not**
  be built, `/confirm`, `-scene`, `-server_state`, `-client_state` now may
  be; −1 readings are data, not "no value"; no `presence`→`occupancy` move.
- All: live-check references use the `LC-I.<pkg>-<n>` names.

**Prompt lines G.14 must carry (B.17–B.30, C.1–C.10):**
- B.20: `alarm_code_format` read per §1.
- B.28/C.6: aliases `reload` (entry-id resolution incl. the legacy id),
  `sync_areas` (honours the call's `create_areas`), `refresh_token` (no-op
  + scanner finding); `loxone_send*` gated on `legacy_compat`, one-entry
  resolution, §1-grade validation; payloads carry the **legacy** entry id;
  five-name credential stripping; the one D11 timing rule — **delete the
  90-day wording in C.6**.
- B.29: owns the only poll timer (`/jdev/sys/info`); health key set frozen
  in the id module; `user_rights` gated on `LC-I.G10-1`; local 10.2
  pre-connect check until CG-F12-6; issue tests on the 2026.11 floor;
  `firmware_unsupported` is the one spelling.
- B.30/C.7: `entity_contract.json` from §3a **as corrected by the
  `LC-I.F7-2` dump**, untagged [I] rows never reject before the dump;
  `declared_exceptions` = `binary_sensor.info_only_inference`,
  `sensor.reset_counter_state_class`, `sensor.storage_level_model` —
  `presence_to_occupancy` and `button.intercom_output_domain` are deleted;
  "not continued" gains the intercom `switch` records, the TextInput
  sensor duplicate and the never-pushed energy registers.
- C.3/C.4: legacy device wins the collision; snapshot the full identifier
  set; collision pre-check before every entity move; adopt → review →
  cleanup; serial-bearing ids replace the entry, never re-key;
  `takeover_finish` names the leftover legacy token.
- B.17–B.24 platform fixes stay G.11's; prompts cite, not restate.
- Every C prompt: the LC ids it cites are renamed (`LC-I.F7-3`,
  `LC-I.F9-*`), and the CG-F12 gates are named per item per
  `foundation.md` §11, not "WP-F.12 merged".

## 8. Commits

```
5aaaf9c docs(spec): settle foundation rules for bootstrap, hub, locks and gates
b1f91e7 docs(spec): finalize the id registry and make §3a the parity oracle it claims
c2099bf docs(spec): define the compat aliases, runtime reauth and repair gates
572aeb9 docs(spec): restate the open checks and file them under the LC-I prefix
```

Branch `wp/G.10-spec-foundation-closure` left unmerged for review
(`docs/rework/queue/REVIEW-template.md`).
