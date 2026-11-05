# WP-I.1: Align the specs and the B/C prompts with Home Assistant 2026.11

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/I.1-ha-2026-11-alignment` off `main` |
| Depends on | – (the WP-G round is merged; the WP-H round runs in the library only) |
| Runs in parallel with | WP-I.2 (file-disjoint: I.2 owns `pyproject.toml`, `uv.lock` patches, `tests/**`, CI patches, `docs/development.md`; this package owns `docs/spec/entities/**` and `docs/rework/prompts/WP-[BC].*`) |
| Size | M (≈ 1–1.5 days; reading plus targeted edits across ~25 files) |
| Must merge before | WP-B.3 (device model, flows, repairs) and every B/C run after it |
| Role | spec team + prompt work: prose and prompt text only, no code |

## Goal

Home Assistant 2026.11.0 (released 2026-11-04) changed several APIs this integration's
specs and prompts were written against, and added capabilities they should use. After this
package every spec and B/C prompt describes the 2026.11 way, so no B/C runner builds against
an API that is already deprecated or rejected.

Sources (read each; quote the rule you apply, with the URL):
- Release notes: <https://www.home-assistant.io/blog/2026/11/04/release-202611>
- Developer posts (all at `https://contributors.home-assistant.io/blog/…`):
  `2026/10/13/device-info-class`, `2026/10/22/child-devices`,
  `2026/10/08/climate-native-temperature`, `2026/10/28/issue-registry-refresh`,
  `2026/10/23/flow-results-require-step-id`, `2026/10/23/config-entry-methods-return-none`,
  `2026/10/21/form-fields-visible`, `2026/10/20/integration-categories`,
  `2026/10/24/camera-two-way-audio`, `2026/10/12/new-entity-lifecycle-hooks`,
  `2026/10/06/restore-state-last-states-removal`, `2026/11/01/undefined-helper`,
  `2026/09/30/probatio-validation-engine`, `2026/09/28/central-config-flow-abort-reasons`,
  `2026/09/15/device-entry-config-entries-deprecation`.

## Changes to make

1. **`DeviceInfo` is a dataclass** (dict literals raise `TypeError`; dict-style reads are a
   compatibility layer to be removed; unset fields are `UNDEFINED`, not `None`). Every spec
   and prompt that shows or implies a dict (`{"identifiers": …}`, `device_info["name"]`,
   `.get(...)`) uses `DeviceInfo(...)` and attribute access; tests check `is UNDEFINED`.
2. **Child devices — owner decision first, default given.** 2026.11 adds child devices
   (`ChildDeviceInfo`, `parent_device_id`, `async_get_or_create_child`): parts of one
   product, sharing its config entry, area and lifecycle; `via_device` stays for separate
   physical products. A child device cannot later become a main device (delete and recreate).
   - Write the ruling into `docs/spec/entities/foundation.md` (device model) and
     `storage-layout.md` (takeover):
     - **Miniserver** = the hub device;
     - **Extensions / Tree / Air devices** = separate physical products → `via_device` to
       the Miniserver;
     - **Loxone controls** = devices `via_device` the Miniserver (one control = one device,
       as today);
     - **sub-controls that are parts of one control** (LightControllerV2 circuits, intercom
       parts, meter registers if modelled as devices) = **child devices** of their control.
   - That is the default. Mark it **owner decision I-D1** with the alternative (keep
     `via_device` everywhere) and its consequence (child devices cannot be undone).
   - The takeover (C.1–C.4) maps old `via_device` sub-devices to child devices **only where
     identifiers stay identical** (the post's migration rule). Add a live-check for the
     area-inheritance behaviour on the owner's house.
3. **Climate uses the `native_*` names**: `native_current_temperature`,
   `native_target_temperature`, `_high`/`_low`, and `native_temperature_unit` (old names warn
   now and are removed in 2027.11). The `temperature_unit` state attribute is set by the base
   class. Update `climate.md`, `water_heater` mentions if any, WP-B.9 and its RUN card.
4. **Repairs** (`ir`): every entry-scoped issue is created with `config_entry_id=entry.entry_id`
   (HA deletes it with the entry). Periodic re-checks use `ir.async_refresh_issues` with an
   `issue_id_pattern` instead of delete-and-recreate; issues that could not be checked use
   `ir.async_keep_issue`. Drop any manual issue cleanup from `async_remove_entry`. Update the
   repairs parts of `foundation.md`/`services-and-events.md`, WP-B.29, WP-B.3 (auth/reauth
   issue), C.4 and their RUN cards. The CG-3 redaction rule is unchanged.
5. **Flows**: every `async_show_form`/`menu`/`progress`/`external_step` passes `step_id`
   (deprecated without it; required from 2027.5). WP-B.4 uses **conditional fields**
   (`visible={"field": …, "value": …}` on `Required`/`Optional`) for the connection choices,
   e.g. local host/port fields only for a local connection, Remote Connect fields only for
   Remote Connect. Hidden fields are not required and not saved. Shared abort reasons use the
   central translations. Probatio replaced voluptuous behind an alias: `import voluptuous as
   vol` keeps working, but tests must not assert validator *message text*.
6. **Config entry functions return `None`** and raise `ConfigEntry*` exceptions; unload uses
   `async_unload_platforms_or_raise`. B.3 already says so — check every other prompt and spec
   that still shows `return True`/`False` (C.1–C.4 migration code, B.25).
7. **Manifest `categories`**: add the field (optional for custom integrations; hassfest only
   warns on unknown values). Fetch the allowed list from the categories post, choose the
   category a user would look under for a Loxone Miniserver, and write the choice and its
   reason into `docs/spec/entities/README.md` or `foundation.md` as owner decision **I-D2**.
   The manifest edit itself belongs to a later code package (B.3 or B.30): name it there.
8. **Entity naming** (release headline): `has_entity_name` with short entity names and
   translation keys, the device's primary entity with `name=None` (shown as "main entity of
   the device"); cards now show device name + entity name. Check every platform spec's naming
   rows against that; nothing that relies on `friendly_name` (planned for deprecation; use
   the new `entity_name()`/`device_name()`/`area_name()` template functions in any example).
9. **Camera two-way audio** (Labs preview): WP-B.22 (intercom camera) gets an optional
   follow-up item to declare two-way audio when the intercom supports it, gated by a
   live-check; not in B.22's required scope.
10. **Energy**: HA can now derive an energy sensor from a power sensor when the user adds it
    to the energy dashboard. WP-B.12 keeps its own energy sensors where Loxone reports
    energy; note the derivation option for power-only meters instead of inventing an
    integration-side Riemann sum.
11. **Restore state / registry**: `RestoreStateData.last_states` is gone (use
    `async_get_stored_state`); `DeviceEntry.config_entries` reads raise. Grep every spec and
    prompt for either and fix them; `RestoreEntity.async_get_last_state` is unaffected.
12. **New lifecycle hooks** `async_prepare_to_add_to_hass` and `async_entity_id_changed`:
    mention in WP-B.5 (entity base) as the place for per-entity setup that needs the
    registry entry, only if a spec rule needs it.
13. **Marketplace replaces HACS**: the repository must be **public** for the Marketplace to
    see it; every installed project gets an update entity; updates still need a restart. Update
    C.10 (release, "HACS default" → Marketplace) and the README install text in its prompt.
    Keep `hacs.json` (the Marketplace still reads it) unless the release notes or the
    Marketplace docs say otherwise — cite what you found.

## Out of scope

Code, tests, `pyproject.toml`, `uv.lock`, CI (WP-I.2); the library; protected files (any
change to one is a patch under `docs/provenance/owner-patches/` — none expected).

## Rules

- Spec-team rules of `docs/rework/queue/G-QUEUE.md` / WP-R §3: prose only, no code, no
  old-project identifiers, every rule with a source (here mostly an HA URL, tagged [D]).
- Keep each B/C prompt's structure; change only the lines the items above touch, and list
  every prompt touched in the report.
- Never contact a real Miniserver or Home Assistant, never use `mcp__loxone__*` tools, no
  secrets. Commits carry no AI attribution trailers and no agent `Signed-off-by`. Never push.

## Verification

```bash
uv sync --frozen
uv run pytest tests/meta -q
uv run prek run --all-files
grep -rnE 'device_info\[|\.get\("name"\)|"identifiers":|_attr_current_temperature|_attr_target_temperature|_attr_temperature_unit|last_states|return (True|False)' docs/spec docs/rework/prompts/WP-[BC].*.md   # only lines that describe the old way as forbidden
```

## Report

`docs/rework/reports/WP-I.1.md`: per item above, the files and lines changed with the source
URL; owner decisions I-D1 (child devices) and I-D2 (category) with their defaults; the new
live-check ids; and anything in 2026.11 you found that this list missed.
