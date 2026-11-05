# WP-B.25: Dynamic and stale devices, structure caching

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.25-dynamic-stale-devices` off `main` |
| Depends on | WP-B.5 (merged); WP-A.7 (`StructureChanged`), WP-A.8 (`structure.diff`), WP-A.6 (`LoxAPPversion3` check and cache hooks); library item **CG-F12-7** (`session.structure` re-read path + `structure_store` seam) applied to `contract.md` and implemented on library `main`; library live check **`LC-F.12-4`** (whether a Config deploy pushes the structure — it gates any refresh interval, never this package's push path) |
| Runs in parallel with | platform WPs B.6–B.24, B.29, C.1 (file-disjoint: this WP owns `dynamic.py`, `stale.py`, `structure_cache.py`, the area record store, `tests/dynamic/`, plus its documented one-line touches to `__init__.py` and `entity.py`) |
| Size | M (≈ 2 days) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.25 -b wp/B.25-dynamic-stale-devices main
cd ~/github/wt/ha-loxone-miniserver-B.25
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`docs/rework/research/07-platinum-gap-audit.md` §2.3 rows `dynamic-devices`
and `stale-devices`; `docs/rework/research/02-ha-best-practices.md` §1
(Gold rows), §2.6, §2.7 (esphome/hue patterns), §3 ("Init");
`docs/rework/research/04-loxone-protocol-and-features.md` §2.4 step 5,
§2.9 (`globalStates.modifications`), §5 S13;
`docs/rework/research/08-domain-switch-workplan.md` §3 guard 1.

## Goal

New, changed and removed Loxone controls appear in Home Assistant without
a restart or reload (proposal §5.1 item 4):

1. When `aioloxone` reports `StructureChanged` (which carries only
   `last_modified`; the structure itself is re-read through
   `session.structure` — CG-F12-7's re-read path), the integration diffs
   the old and new structure (`aioloxone.structure.diff` →
   `StructureDiff(added, removed, changed, last_modified_changed)`) and
   **adds** entities for new controls
   through the stored platform callbacks, **updates** changed controls
   (name, room → device name/area unless the user changed them; states map
   → re-subscription), and **removes** devices and entities of controls that
   are gone.
2. Stale-object cleanup also runs at setup against the loaded structure,
   exactly per `foundation.md` §1.3: an entry is judged by whether a Loxone
   uuid appears **anywhere** in the structure file, ids compared
   **case-insensitively**; if **more than half** of the judged entries would
   go, remove nothing and **log** the suspicion — no repair issue (a
   mid-upload structure is not something the owner can fix, and a
   user-fixable problem is the bar for repairs).
   **Takeover skip (G.10/K-17):** registry entries relocated by a takeover
   are exempt until that entry's `takeover_review` issue resolves — order
   adopt → review → cleanup.
3. `async_remove_config_entry_device` lets the user delete a device that
   is no longer in the structure, refuses one that is — and **always
   refuses the hub device** (the hub is identity, not a control).
4. The structure file is cached per entry in `.storage` through the
   library's cache seam (CG-F12-7: `structure_store=` injected as a
   `StructureStore`, re-reads through `session.structure`), so a restart
   with an unchanged `LoxAPPversion3` skips the download; the same store
   is what the C-packages use at first setup.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/foundation.md` §1 (identity, devices) and §3 (state fan-out,
  availability) — the entity side of a structure that changes under your feet.
- `docs/spec/entities/storage-layout.md` §2 and §4 — the device identifiers that must
  not change, and what a takeover writes, so dynamic add/remove never collides with
  adoption.
- `docs/spec/entities/foundation.md` — what every entity shares: identity and the hub
  device (§1), naming (§2), state fan-out and availability (§3), the command path (§4),
  locked controls (§5), units and formats (§6), the shared on/off decoder (§7),
  attributes (§8), the frozen `device_type` labels (§9).
- The library, read-only: `git -C ~/github/aioloxone show main:<path>` for
  `docs/contract.md` and the library's `docs/spec/` — what `aioloxone` exposes and
  promises, so the platform stays thin.
- `LIVE-CHECKS.md` — recorded results (`F#<n>`, `LC-<WP>-<n>`). A result is a fact; an
  `[I]` rule waits for its row.
- Home Assistant's own developer documentation, and `AGENTS.md`'s deprecation calendar
  for which API is current.
- The Loxone documents — *Structure File* v17 and *Communicating with the Miniserver*
  v16, cited by page — and the research copies in this repository
  (`docs/rework/research/01…09`) for the Home Assistant findings. Where a research copy
  cites another project's files, read that as provenance only: the spec owns the
  behaviour.
- Test cases come from the spec's rules, its "Needs evidence" rows and the live-check
  rows this package owns — never from another project's test suite.

Where the spec marks a shape **frozen (takeover)** — unique ids, device identifiers,
legacy names — reproduce it byte for byte. Where it leaves naming, icons or
enabled-by-default free, improve it and say so in the report.
### Code from earlier WPs

B.3 `dynamic.py` stubs (`async_watch_structure`,
`async_handle_structure_changed`) and `runtime.add_entities`; B.5
`platform_setup` (entity construction per control), `registry`,
`devices.control_device_info`, `claim_unique_id`; A.8
`aioloxone.structure.diff(old, new) -> StructureDiff(added, removed,
changed, last_modified_changed)`; A.7
`StructureChanged(last_modified)` + `session.structure` (CG-F12-7); A.6
`structure_store=` / `StructureStore` cache seam (CG-F12-7).

## Deliverables

- `dynamic.py`: implement both hooks.
  - `async_handle_structure_changed`: compute the diff; for `added`, call
    `platform_setup.build_entities(control, platform)` per platform and
    the stored `add_entities` callback; for `removed`, remove the device
    with `dr.async_update_device(device_id, remove_config_entry_id=…)`
    replaced by the 2026.11 API (`async_remove_device` for a device owned
    by this entry only; never deprecated calls), entities go with it; for
    `changed`, update `runtime.structure`, refresh device name/area via
    `async_update_device(name=…)` only if `name_by_user` / `area_id` were
    not set by the user, and ask affected entities to re-subscribe
    (`LoxoneEntity.async_structure_updated(control)`; add the method in
    `entity.py` with a default implementation, the only change outside
    this WP's files, documented in the commit).
  - A debounce (structure pushes can arrive in bursts after a Config
    deploy): 5 s, owned task, cancelled on unload.
- `stale.py`: `async_remove_stale(hass, entry, structure)` used at setup
  (called from `async_watch_structure`) and after a diff; the safety share
  constant `STALE_REMOVAL_MAX_SHARE = 0.5` and the reason in its comment
  ([I] judgement call per `foundation.md` §1.3; `LC-R.5a-11` covers
  confirming it on a rebuilt house); **over-threshold is one log line, not
  a repair** — no issue is raised and no issue strings exist for it; and
  the takeover exemption (entries of a takeover whose `takeover_review`
  issue is unresolved are skipped).
- `__init__.py`: `async_remove_config_entry_device(hass, entry, device:
  dr.AnyDeviceEntry) -> bool` delegating to `stale.py` (true only when no
  identifier of the device is in the current structure; the **hub device is
  always refused**).
- The **area record store** (`foundation.md` §1.4): the per-device
  last-applied room name, persisted, entry-scoped, written in the same step
  that sets `area_id`; plus a **seeding API for C.3** — a named function
  C.3 calls to seed the record for taken-over devices whose area equals the
  legacy room-derived name (adopt → seed → review → cleanup).
- `structure_cache.py`: the `StructureStore` implementation over
  `Store(hass, 1, f"{DOMAIN}.structure.{entry_id}")`
  holding `{"last_modified": …, "structure": <raw dict>}`; injected as the
  session's `structure_store=`; saved after a download; removed in
  `async_remove_entry`. The raw structure holds no secrets but holds the
  project; never log it.
- `strings/en/dynamic.json`: texts this WP still shows (none for stale
  removal — that is a log line); `strings/en/entry.json`
  untouched.
- `quality_scale.yaml`: flip `dynamic-devices`, `stale-devices`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `jdev/sps/LoxAPPversion3` returns the `lastModified` of the current structure; download only on change | [D] | `foundation.md` §3 (structure watch) | library (A.6) + `structure_cache.py` | `LC-I.B25-1` (read-only): owner compares `LoxAPPversion3` before and after a Loxone Config "save to Miniserver" without changes |
| `globalStates.modifications` changes when the program changes | [D] Structure File §globalStates | `foundation.md` §3 | library event → `async_handle_structure_changed` | `LC-I.B25-2`: owner adds a virtual input in Config, deploys, and watches the HA entity appear within 30 s (no HA restart) |
| The structure file is the complete list of controls, so automatic removal is safe | [D] rule page | `foundation.md` §1.3 | `stale.py` | – |
| Remove nothing when > 50 % would go, and **log** the suspicion (no repair) | [I] safety choice | `foundation.md` §1.3 | `STALE_REMOVAL_MAX_SHARE` | – |
| Takeover-moved entries exempt until `takeover_review` resolves | D | `foundation.md` §1.3, `storage-layout.md` §4 | `stale.py` exemption | – |

## Tests (real `hass`, fake Miniserver)

- Setup with the fixture, then push a structure with
  one added control (`loxapp3_with("dynamic_added")`) and a new
  `lastModified` through the harness fake (`harness.fake.add_handler`) and
  fire `StructureChanged`: within the
  debounce the new entity exists, with its device, without a reload (count
  `async_setup_entry` calls).
- A removed control: its device and entities are gone; the registry has
  no orphans.
- A renamed control: device name follows; a user-renamed device keeps
  `name_by_user`; a user-set area is kept.
- Changed states map (new state uuid): the entity follows the new uuid
  after `harness.push`.
- Setup with 60 % of devices missing: nothing removed, **one log line**, no
  repair issue created.
- Stale sweep skips entries recorded as takeover-moved while the entry's
  `takeover_review` issue is unresolved (order adopt → review → cleanup).
- A uuid appearing only as data in the structure (e.g. a window-contact
  list) counts as present; comparison is case-insensitive.
- `async_remove_config_entry_device`: refused for a present control,
  refused for the hub, allowed for a missing one.
- Cache: second setup with an unchanged `lastModified` does not request
  `data/LoxAPP3.json` (assert on `harness.sent`); changed
  `lastModified` downloads again and `session.structure` re-reads.
- **Non-vacuity proof:** skip the `added` branch; remove anyway above the
  safety share; raise a repair instead of logging; ignore `name_by_user`;
  delete takeover-moved entries while `takeover_review` is open;
  case-sensitive id comparison;
  always download the structure. Each must fail a
  named test; record in commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: new Loxone blocks appear without a
  restart; removed ones disappear; prose voice.
- `docs/integration.md` "Data updates": one paragraph on structure changes
  (append rule: your own section only; C.9 polishes).
- `LIVE-CHECKS.md`: `LC-I.B25-1`, `LC-I.B25-2`.

## Out of scope

Selective import exclusions (B.26 consumes the same machinery and must be
respected: an excluded control is never added; the option key is
**`excluded`** — declared by B.4 per `storage-layout.md` §1, read, never
created here), the duplicate-uuid
guard (C.4), child devices (D13; the shape itself is B.5). **No Loxone part has
a device of its own today**: owner decision I-D1, ruled 2026-11-05, leaves a
part riding its parent control's device (`foundation.md` §1.2,
`storage-layout.md` §2), so the stale sweep keys on **controls** — it must not
read a circuit, register or sub-sensor as an orphaned device, and
`async_remove_config_entry_device` has no part device to refuse. Should a part
ever arrive that already has its own legacy device and is therefore registered as
a child, what is **not** out of scope here is that a child device is removed and
disabled with its parent ("Is deleted when its parent is deleted, and disabled
when its parent is disabled", `foundation.md` §1.2): the sweep must never treat a
control's parts as independently removable, and never try to re-register a
removed part as a main device — converting a child back is unsupported and needs
remove + recreate with the same identifiers).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- Only non-deprecated device-registry APIs (`async_get_device_by_identifier`,
  `new_*` arguments; R8 §2.1).
- Small commits (`feat(dynamic): …`, `feat(stale): …`), no
  `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py --report
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: the device-registry calls used (and that none is
deprecated on the floor), the debounce value, cache behaviour observed.
