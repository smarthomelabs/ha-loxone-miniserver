# WP-F.10: Align the B/C work packages with the corrected specs

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (prompt work: writes only `docs/rework/prompts/WP-B.*.md`, `WP-C.*.md`, and the matching `docs/rework/queue/RUN-*.md` header lines) |
| Branch | `wp/F.10-align-packages` off `main` |
| Depends on | WP-F.6, F.7, F.8, F.9 merged on `main`; aioloxone WP-F.12 merged in `aioloxone` (or its report available, with names marked "pending gate") |
| Must merge before | the RUN of every package it edits (B.3 first) |
| Runs in parallel with | nothing that edits `docs/rework/prompts/` |
| Size | M (≈ 2 days; mechanical but wide) |
| Owner | none |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.10 -b wp/F.10-align-packages main
    cd ~/github/wt/ha-loxone-miniserver-F.10

Read first: `AGENTS.md`; the merged `docs/spec/entities/*.md`; the F.7, F.8, F.9
and aioloxone F.12 reports (decisions, new ids, names); the library's `docs/contract.md`
and `docs/spec/` (`git -C ~/github/aioloxone show main:<path>`); this folder's `FINDINGS.md`.

## Goal

Every package says what its spec says, uses the library's real public names, and
contains no legacy reference. An agent can run it as written.

## Deliverables (per package; finding ids in brackets)

### All packages

- (E-7) Delete every legacy commit hash, issue number, `file.py:NN`, "port …",
  legacy-code research section and `loxone-mac` path. Replace each with the spec section.
- (E-8) Remove record counts and legacy uuids or names from every parity goal and
  test. Replace with "every record of your domain in `tests/snapshots/entity_names.json`".
- (E-10) Set `PARALLEL_UPDATES` per foundation §3.
- (E-12) Remove the dangling `L=…` line.
- (E-20) B.5 pre-registers every new suffix from storage-layout §3, and platform
  packages stop editing `NEW_SUFFIXES`.

### B.3, B.4, B.5

- **B.3** (E-91, E-96, E-15):
  - harness and bootstrap names from aioloxone F.12; no own `fake_miniserver`;
  - depends on the aioloxone F.12 harness lane;
  - contract names `ConnectionChanged` and `token_store`;
  - `TokenData.to_mapping()`;
  - all `entry.data` keys fixed in `const.py`, including TLS;
  - hub device per foundation §1.2.
- **B.4** (E-93, E-96, E-33):
  - one serial normaliser, with a DHCP lowercase-MAC test;
  - title placeholders without the name;
  - the `unique_id_mismatch` string;
  - reauth drops the token;
  - the dyndns host under TLS is kept;
  - the `areas` options step.
- **B.5** (E-21, E-14, E-16, E-17, E-95):
  - attributes per foundation §8 (keep `device_type`, `state_uuid`, the lock attributes);
  - identifiers `(loxone_miniserver, …)`;
  - the window-contact and circuit id rules;
  - `health.SCHEMAS` pre-wired in `binary_sensor.py`;
  - the full `NEW_SUFFIXES`.

### Platform packages

- **B.6** (E-43, E-46, E-47, E-41):
  - scene light on/off only;
  - plain turn-on per light.md §6;
  - `Rgb` → COLOR_TEMP + HS;
  - library names `EIBDimmer` and `LightsceneRGB` (and `Switch` from `controls.inputs`);
  - circuit id rule.
- **B.7** (E-49):
  - mood 0 kept;
  - live add/remove per scene.md;
  - the type-511 scene per scene.md.
- **B.8** (E-60, E-69, E-70):
  - jitter per the decision;
  - frozen helper names (`jalousie_open_percent`, `lamelle_command`, `gate_position_command`);
  - no "legacy device class".
- **B.9** (E-61, E-62, E-65):
  - override builder order;
  - one preset list;
  - library names `IRoomControllerV2`, `IRoomController`, `capability_modes`;
  - option keys from storage-layout.
- **B.10** (E-67, E-68):
  - `mode`, −2 and −3;
  - sensors vs attributes as decided.
- **B.11, B.12, B.13** (E-75 to E-80, E-88):
  - per spec tables;
  - library names (`credential_state_uuids` via the index, `infer_digital_kind`, `nfc_access_events`);
  - the Wallbox2/PowerUnit binary states owned by one package;
  - B.12 reuses LC-A.12-1 and LC-A.12-3.
- **B.14** (E-51): on-state and `isStairwayLs` turn-on.
- **B.15** (E-19, E-83):
  - buttons per button.md;
  - helper `updown_pulse_command`.
- **B.16** (E-81):
  - `event_types`;
  - a history request per change through `command()`;
  - user from the history entry.
- **B.17** (E-52 to E-55):
  - helper names;
  - no optimistic `Shade`;
  - translated options;
  - no fallback;
  - numeric-id order;
  - scene select read-only.
- **B.18** (E-56): scope and "rejected".
- **B.19** (E-57): `max_length`.
- **B.20** (E-82, E-83):
  - `isSecured` and `requires_code`;
  - acknowledge as a button;
  - attribute names;
  - depends on A.6/A.7 for `secured_command`.
- **B.21** (E-84):
  - volume rule;
  - reason sensor;
  - library names `accepts_absolute_volume`, `PAUSE`.
- **B.22** (E-18, E-86, E-87):
  - ids `-camera` and `-last-visitor`;
  - no STREAM;
  - fetch via the aioloxone F.12 operation;
  - no fallback;
  - library names `resolve_stream_url`, `parse_last_bell_events`.
- **B.23** (E-85): precipitation, datetime and current-entry rules.
- **B.24** (E-71, E-72):
  - depends on aioloxone F.12's irrigation spec;
  - one open command and LC id;
  - deferred status consistent with F.6.

### Cross-cutting B packages

- **B.25** (E-39, E-40, E-92):
  - stale rule restated from foundation §1.3;
  - hub refused;
  - area rule;
  - real `StructureChanged` and diff names;
  - structure-store seam from aioloxone F.12;
  - ownership line lists `stale.py` and `__init__.py`.
- **B.26** (E-19, E-38): `-unsupported` suffix; no non-fixable repair.
- **B.27** (E-19): value-link suffix.
- **B.28** (E-33 to E-36):
  - no `sync_areas` action;
  - `send_command` admin-only;
  - legacy `device` = entity id;
  - field aliases + rename repair;
  - command-list validation;
  - no `play_favorite`;
  - `say` gated on LC-R.5a-4;
  - no "port test".
- **B.29** (E-37, E-38, E-92):
  - the CG-3 names exactly as aioloxone F.12 states them, one redaction path, leak test
    against them, `redact=False` in the non-vacuity list;
  - repair keys per services-and-events §4;
  - `message_center_issue_id`;
  - depends on the aioloxone F.12 operations.
- **B.30** (E-8, E-22, E-94, E-97):
  - `entity_contract.json` from storage-layout §3a;
  - re-verify `repair-issues`;
  - add the missing quality-scale checks or list the judgment rules;
  - local-venv verification;
  - header aligned with the queue.

### C packages

- **C.1** (E-27): hand-built fixtures; HA only normalises them; no [O] tags.
- **C.2** (E-23, E-29):
  - copy the options per storage-layout §1;
  - abort-safe disable ordering;
  - merge path disables the legacy entry.
- **C.3** (E-14, E-26): identifier rewrite per storage-layout §2/§4; notifications-sensor step.
- **C.4** (E-30): restore the snapshot identifier set; "four" diagnostic ids; repair the garbled sentences.
- **C.6** (E-24, E-25, E-33): default per services-and-events §2; payload keys from the spec; `sync_areas` alias per the spec.
- **C.7** (E-8, E-9, E-22): oracle path `tests/snapshots/entity_names.json`; no "110"; contract from §3a.
- **C.10** (E-97): add `"quality_scale": "platinum"` to the manifest after the full B.2 suite passes.
- **RUN cards:** re-sync the header and dependency lines of every edited package.

## Rules

- Change prompts only; do not edit specs. A spec gap you find is reported, not filled.
- Clean room: when removing a legacy reference, never restate it.
- Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by`.

## Verification

    grep -n -E '[0-9a-f]{7} \(|upstream `|\.py:[0-9]+|port `' docs/rework/prompts/WP-[BC].*.md   # nothing (C.8 excepted)
    grep -n -E '\b(110|18|38|53) (records|`light`|`sensor`)' docs/rework/prompts/WP-[BC].*.md   # nothing
    grep -n 'PARALLEL_UPDATES' docs/rework/prompts/WP-B.*.md          # matches foundation §3
    uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/rework/prompts --report-only
    uv run --frozen prek run --all-files

## Report

A table "package → findings closed", any finding not closable without a spec or
library change (with the owner question), and the citation-lint counts before and after.
