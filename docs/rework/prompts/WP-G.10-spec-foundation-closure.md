# WP-G.10: Spec team — foundation, identity, takeover closure

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (spec-team work: writes only `docs/spec/entities/{foundation,storage-layout,services-and-events,README}.md`) |
| Branch | `wp/G.10-spec-foundation-closure` off `main` |
| Depends on | – (reads aioloxone `main`; cite CG-F12 names "pending gate") |
| Must merge before | WP-G.13, WP-G.14, and the B.3 run |
| Runs in parallel with | G.11 (platform files), G.12 (process files) |
| Size | M (≈ 1.5 days) |
| Owner | O1, O2, O5, O8 (defaults below) |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-G.10 -b wp/G.10-spec-foundation-closure main
    cd ~/github/wt/ha-loxone-miniserver-G.10

Read first:
- `AGENTS.md`;
- `docs/spec/entities/README.md` (method, tags);
- `docs/rework/reports/WP-F.7.md`, `WP-F.8.md`, `WP-F.9.md` (hand-offs);
- `docs/rework/reports/REVIEW-2026-11-03-int-spec.md` (this review: K-ids);
- the library through `git -C ~/github/aioloxone show main:<path>`: `docs/contract.md`, `docs/spec/{transport,structure,auth,testing}.md`, `docs/rework/reports/WP-F.12.md` (CG-F12-1…11), `docs/provenance/interface/aioloxone/**/*.pyi`.

## Goal

The shared spec files are final: one id registry, a correct parity oracle, no rule that the library has retired, and no hand-off left to a prompt package.

## Deliverables

1. **storage-layout §3 (K-2, K-1).**
   - Register `<uuidAction>/confirm` (B.15), `<uuidAction>-scene` (B.7), `<uuidAction>-server_state` and `<uuidAction>-client_state` (B.21).
   - Delete `<uuidAction>-locked`.
   - Rewrite the arbitration paragraph: the list is final, and no package adds an id outside this file.
   - Note that `/mute` exists twice, kept apart by control type.
   - Fix the stale count and the "same platform" wording (K-50).
2. **storage-layout §3a (K-22, K-8).**
   - Replace the event row with: `<uuidAction>` NFC last-user sensor and tracker text sensor (domain `sensor`), and `<uuidAction>/bell` (event).
   - Delete `presence_to_occupancy`.
   - The intercom-output row becomes "not continued (domain change)".
   - Add `sensor.storage_level_model`, the TextInput sensor "not continued", and the never-pushed energy registers.
   - Add the −1 statistics note.
   - Rule: untagged [I] rows never reject an entity until the LC-F.7-2 dump.
3. **storage-layout §1 (K-53).** Give each carried option its new key and owning package. All form steps and fields are created by B.4, and other packages only add translations and handlers (resolves K-43).
4. **storage-layout §4.**
   - Collision rule: the legacy device wins (K-12).
   - The snapshot records each device's full identifier set.
   - The entity-move row gains the collision pre-check (K-50).
   - A complete list of serial-bearing ids for the replace or re-key decision, with one decision (K-46).
   - Stale cleanup skips moved entries until `takeover_review` is resolved (K-17).
   - Mention legacy token revocation (K-52).
5. **foundation.md.**
   - §1.2 hub (K-18):
     - correct the rationale (HA's DHCP only reads connections);
     - apply O1 [no MAC];
     - pin the serial and firmware sources and their spelling to the library probe (K-19), naming the missing public name as a library request.
   - §1.2 and §1.4 (K-16): no `suggested_area`. `area_id` is set under the `areas` option and the "last applied" record is written.
   - §1.1 and §1.2 (K-24): "device id, area, labels survive; `domain: loxone` device automations are scanner findings".
   - §3:
     - bootstrap order `connect()` → hub → forward → `start_updates()`, marked CG-F12-1, with the snapshot-seed fallback (K-3);
     - `PARALLEL_UPDATES` rationale corrected and O2 applied (K-25);
     - who owns the `sys_info` timer (K-51).
   - §5 (K-35): `LoxoneLockedError` → `ServiceValidationError`; the single device-name rule.
   - §6 (K-8): the generic analog decoder has no −1 marker (library `inputs.md`); retire LC-F.7-1 for library LC-F.10-4.
   - §8 (K-34): one sentence that the platform files cite.
   - New "Library dependencies" table (K-7): one row per CG-F12 item, stating which rule needs it.
   - One credential-state list citing SR-7.1 and CG-F12-8 (K-20).
6. **services-and-events.md.**
   - §1 (K-23): define the `reload`, `sync_areas` (honours `create_areas`) and `refresh_token` aliases [O5 default: no-op plus scanner finding].
   - §1 (K-48): command-list validation reads "until the library names a list: uuid exists + value validated" [O7].
   - §2:
     - `entry_id` is the legacy entry id while `legacy_compat` is on (K-14);
     - `loxone_send*` listeners are gated on `legacy_compat`, resolve to one entry and validate as §1 does (K-13);
     - credential list per foundation (K-20);
     - D11 timing in one sentence (K-49).
   - §4:
     - runtime auth → `async_start_reauth` (K-15);
     - `firmware_unsupported` with the 10.2 pre-connect check and CG-F12-6 (K-21);
     - `user_rights` gated on an LC (K-47);
     - the issue `config_entry_id` floor note (K-58).
7. **Clean room (K-40).** Remove the legacy-provenance wording at storage-layout.md:68, :336 and :394, and E/README.md:51. Interface strings stay.
8. **README.md (entities, K-1, K-36).** Restate the open [I] count and the LC list. Rename the integration LC ids to O8's prefix in these four files. List the drafts for the owner's `LIVE-CHECKS.md` patch in the report.

## Owner questions (defaults in brackets)

O1 hub MAC [none]; O2 PARALLEL_UPDATES [1, latency documented]; O5 `refresh_token` [no-op + scanner finding];
O7 command list [drop until the library names one]; O8 LC prefix [`LC-I.<pkg>-<n>`].

## Rules

- Write only the four files named above. No platform file (that is G.11's).
- Every rule keeps an evidence tag. Library names cited as at `main`, CG-F12 names marked "pending gate".
- No legacy file paths, commits, issue numbers or legacy wording. Facts in your own words.
- Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by`.

## Verification

    grep -n 'F\.10' docs/spec/entities/{foundation,storage-layout,services-and-events,README}.md   # nothing
    grep -n -- '-locked' docs/spec/entities/storage-layout.md                                       # nothing
    grep -n -- '-server_state\|/confirm\|-scene`' docs/spec/entities/storage-layout.md              # three rows
    grep -n 'LOXONE_ERROR_VALUE\|suggested_area' docs/spec/entities/foundation.md                   # only "not used"
    grep -niE 'f[o]rk|upstream' docs/spec/entities/{foundation,storage-layout,services-and-events,README}.md   # nothing
    uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/spec --report-only   # no new hits
    uv run prek run --all-files

## Report

Decisions with the defaults used, a table "K-id → section changed", the final id list, LC renames and drafts, and the list of prompt lines G.13/G.14 must follow.
