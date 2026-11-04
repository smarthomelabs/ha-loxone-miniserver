# WP-F.7: Spec team — foundation, identity, storage layout, services and events

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (spec-team work: writes only under `docs/spec/entities/`) |
| Branch | `wp/F.7-spec-foundation` off `main` |
| Depends on | – (aioloxone WP-F.12 in parallel; cite library names as aioloxone F.12 fixes them, or as they stand at `main`, and list the dependency) |
| Must merge before | B.3, B.4, B.5, C.1, C.2, C.3, C.4, C.6 runs, and before WP-F.10 |
| Runs in parallel with | F.6, F.8, F.9, aioloxone F.12 (F.8 and F.9 own the platform files; this WP owns `foundation.md`, `storage-layout.md`, `services-and-events.md`, `README.md` in `docs/spec/entities/`) |
| Size | M (≈ 1.5–2 days) |
| Owner | decisions listed under "Owner questions"; use the stated default when unanswered and say so |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.7 -b wp/F.7-spec-foundation main
    cd ~/github/wt/ha-loxone-miniserver-F.7

Read first: `docs/spec/entities/README.md` (method, tags); the library's
`docs/contract.md` and `docs/spec/structure.md` (`git show main:`); `AGENTS.md`;
`.agents/skills/ha-integration-dev/reference/deprecations.md`;
`.agents/skills/takeover-migration/` (as a statement of intent, not as spec);
this folder's `FINDINGS.md` E-10, E-14 to E-19, E-21 to E-26, E-28, E-31, E-32, E-37, E-40, E-65 and E-89.

You are the spec team (WP-R §3). You may consult interface data of the legacy
domain where storage-layout needs it (stored keys, payload keys, legacy units and
classes). Write facts in your own words, never code or identifiers beyond the
interface strings themselves.

## Deliverables (each closes the named finding)

1. `foundation.md` §1.1 and §1.2 (E-14, E-15, E-16, E-17):
   - **Device identifiers.** One explicit rule: `(loxone_miniserver, <uuidAction>)` and
     `(loxone_miniserver, <serial>)`. The takeover rewrites `(loxone, x)` in place
     with `async_update_device(new_identifiers=…)`, which keeps the device id,
     area and triggers. Foreign identifiers are kept. The frozen part is the value.
   - **Hub device.** MAC connection yes/no with the reason; model source.
   - **Unique-id rows.** Add the light-circuit row (the circuit sub-control's own
     `uuidAction`) and one window-monitor row (`<contact uuid>-window`,
     `-state`, `-lock`, a device rule per contact).
   - **Shared attributes (E-21).** §8 names the lock attributes of §5 as part of
     the shared set (`locked`, `locked_by`, `lock_reason`).
   - **PARALLEL_UPDATES (E-10).** §3 states it: default 0 for read-only platforms,
     1 for command platforms, with the reason.
   - **−1 sentinel (E-31).** §6 scopes it to the library's analog value only.
     Every other state uses its own documented sentinel table. Tag [I] with a new
     `LC-F.7-1` in "Needs evidence" ("how a genuine −1 arrives").
   - **Escaping (E-32).** §4: argument encoding belongs to the library's builders
     and transport; the integration passes raw values.
   - **Epochs (E-89).** §6: retag the `changed` and NFC epoch rules [I] with
     LC-A.12-9 and LC-A.10-4; F#21 is open.
   - **Areas (E-40).** New §1.4: the integration stores the area it last applied
     per device and moves the area on a room change only while the registry still
     holds that value. An owner-chosen area is never overwritten.
2. `storage-layout.md`:
   - **§2/§4 (E-14).** Consistent with 1: the identifier namespace is rewritten in
     place, never the value; delete "the tuple must not change".
   - **§1 v4 serial (E-28).** State the v4 shape and where the serial is found.
   - **§1 options carried over (E-23, E-65).** A table: `generate_lightcontroller_subcontrols`
     (absent → off; `true` kept), `generate_scenes`, `alarm_code_format`; dropped
     keys with the reason (`generate_groups`, `generate_scenes_delay`,
     `verify_ssl` in options, `hvac_auto_mode` with its decision). Also every
     *new* option the platforms need (climate auto mode, override duration, fan
     interval), each with key, default and owning package.
   - **New §3a "Legacy entity contract" (E-22).** Per frozen shape and control kind:
     entity domain, unit, device class, state class, display precision as the
     legacy integration stored them (interface data). Mark every row where a
     platform spec now differs as **takeover-visible**, with the owner decision
     and the `declared_exceptions` entry it needs.
   - **§3 new-id table (E-18, E-19).** Use `-camera` and `-last-visitor` and delete
     `/last_bell`. Add a new suffix for every entity in E-19 that F.8 or F.9 keep
     (alarm acknowledge button, smoke mute, ventilation filter acknowledge,
     ventilation presence, cause sensors, locked diagnostic, unsupported-control
     sensor `-unsupported`, value-link sensor, health sensors with the
     `<serial>-health_<key>` form). Coordinate the list with F.8 and F.9 through
     their reports; anything they drop is removed here.
   - **§3 notifications sensor (E-26).** Decide: continued as a sensor (which
     package builds it) or a declared exception (the reason).
3. `services-and-events.md`:
   - **§2 payloads (E-25).** Exact payload keys and types for `loxone_event`,
     `loxone_nfc_auth`, and the listened `loxone_send` and `loxone_send_secured`.
     Add the per-value rule (the library delivers single values, so one event per
     value with its uuid, value and entry id).
   - **§2 default (E-24).** The opt-in default for taken-over entries, per the owner
     question below.
   - **§1 sync_areas (E-33).** Name the options step (`areas`: create missing areas
     yes/no; owner package B.4) and what the legacy `sync_areas` alias does.
   - **§4 repair keys (E-37).** Settle the list: drop `auth_failed` (the reauth flow
     is HA's mechanism; say so), settle `unsupported_firmware` vs
     `firmware_unsupported`, and name who raises `yaml_config_present`. Repairs only
     for user-fixable problems; list what is a log line instead.
4. `README.md` (entities): the count of open [I] rules and the new LC ids.

## Owner questions (defaults in brackets)

- Q1 Device namespace [`loxone_miniserver` + in-place rewrite].
- Q2 Hub MAC connection [no MAC; serial number and configuration URL only].
- Q3 Legacy events default for taken-over entries [on, per D11].
- Q4 PARALLEL_UPDATES [0 read-only, 1 command].
- Q5 Each takeover-visible statistics change in §3a [keep the legacy unit and
  state class unless the owner approves a declared exception].

## Rules

- Write only under `docs/spec/entities/`. New LC ids are `LC-F.7-<n>`, listed in
  the file's "Needs evidence" table. Draft the matching `LIVE-CHECKS.md` entries
  in the report for the owner; do not edit `LIVE-CHECKS.md`.
- Evidence tags on every rule (README §How to read). No legacy file paths or commits.
- Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by`.

## Verification

    grep -n '(loxone, <' docs/spec/entities/*.md            # only inside the takeover rewrite rule
    grep -n 'last_bell\|/camera' docs/spec/entities/*.md     # nothing
    grep -n 'PARALLEL_UPDATES' docs/spec/entities/foundation.md
    uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/spec --report-only   # no new hits
    uv run --frozen prek run --all-files

## Report

The decisions taken (with the owner-question defaults used), a table "finding →
section changed", the new LC ids with draft entries, and the list of WP prompts
WP-F.10 must align.
