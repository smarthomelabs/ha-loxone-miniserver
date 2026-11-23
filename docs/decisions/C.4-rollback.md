# C.4: finish, rollback, "Miniserver replaced", and the duplicate-uuid guard

Status: implemented on `wp/C.4-finish-rollback-rekey`. Every rule below
traces to `docs/spec/entities/storage-layout.md` §4 and §1,
`services-and-events.md` §4, the research copy R8 §2.5/§3 and R6 §6.5, the
owner decisions K-46/K-52 and Home Assistant core 2026.11.0; nothing here
was read from the legacy integration's code (clean room, WP-R §3).

## Finish: a repair that removes the legacy entry

`takeover_finish` exists while the takeover is `done`, the legacy entry
still exists and **nothing is linked to it** — removing a config entry
deletes everything still linked to it [D core, `config_entries.py`,
`_async_clean_up`, 2026.11.0 `:2421-2437`], so the card may only be
clickable once the adoption has emptied it. The fix flow re-checks that
same condition at submit (`still_linked` abort) because the owner can add
a record between the card and the click. Removing it sets
`phase = "finished"`, which closes every in-flight gate exactly like `done`
(`GATE_CLOSED_PHASES`). The snapshot is asked about a **second** time,
default keep; only a ticked box deletes it. The flow's last step is the
message Home Assistant cannot act on itself: uninstalling the old
integration is the owner's click in Marketplace, and the old session token
lives on the Miniserver, where Loxone Config removes it (K-52).

## Rollback: the exact pre-takeover registries, while it is still possible

`takeover_rollback` exists while the legacy entry exists **and**
`loader.async_get_integration(hass, "loxone")` answers — a rollback with
the old code uninstalled would hand the restored records to nobody
(R8 §2.5, R6 §6.5). After the legacy entry itself is gone there is no
rollback; the Home Assistant backup is the way back.

The algorithm (R8 §2.5) with the C.3 owner decision applied: release the
compatibility surface **first** (the old integration registers its services
behind a `has_service` guard, so a lingering alias of ours would keep its
own handlers from ever registering — R8 §2.5 step 1; the guard itself is
provenance from R8, the stub test reproduces it, so the *order* is what the
code and test enforce); then disable the new entry; then **entities before
devices** — the card's device-first ordering predates the owner decision of
`C.3-adoption-order-and-conflicts.md` §1, and a device-first rollback
deletes the very records it is restoring [D core, `entity_registry.py`,
`async_device_modified`, the `"config_entry_id" in changes` branch,
2026.11.0 `:1904-1913`]; the device identifiers come back as the
**snapshot's full set verbatim**, foreign identifiers included
(`storage-layout.md` §4); then the new entry says the exact string
`"rollback"` (the bridge-1.2.0 contract, R8 §2.6 row 3) and the legacy
entry is re-enabled **awaited**; finally `async_remove(new_id)` deletes
only what the takeover added. Each step is a function of current registry
state, so an interrupted rollback is simply run again.

**One documented exception to "registries equal the fixture":**
`object_id_base`. Core re-derives it whenever a platform re-registers an
existing record [D core, `entity_registry.py`, `async_get_or_create`,
2026.11.0 `:1651`, `:1726`], so our platform's first setup legitimately
sets it; the public `async_update_entity` (`:2246`) has no way to clear it
again, only the private `_async_update_entity` could, and the next platform
that registers the record sets it from its own registration anyway. The
round-trip test therefore compares every other field byte for byte
(including `created_at`, `options`, `labels`, identifiers, `name`,
`original_name`) and pins the exception with a comment on both sides.

## Issue lifecycle (three 2026.11 details, all from `services-and-events.md` §4)

* the refresh wraps **the check**, never the platform forward, and its
  `issue_id_pattern` matches only `takeover_finish_`/`takeover_rollback_`;
* a probe that cannot answer (anything but `IntegrationNotFound`) **keeps**
  the standing rollback card with `IssuesRefresh.async_keep` — and
  `async_keep` takes an *iterable* of ids: a bare string is iterated
  character by character and keeps nothing (caught by a test);
* nothing deletes these two issues by hand: they carry
  `config_entry_id=` and Home Assistant removes them with the entry. The
  only delete C.4 keeps anywhere is C.3's last-resort removal of the
  legacy-domain `auth_failed`, which no `config_entry_id` can reach.

Ids embed the entry id, so a house with two Miniservers gets two
independent finish/rollback cards (pinned by a test).

## Miniserver replaced: replace the entry, never re-key an id

Reconfigure that probes a different serial shows `replaced_confirm`
instead of aborting `unique_id_mismatch` (reauth keeps that abort — it
answers at the stored address). K-46 (`storage-layout.md` §4): every
serial-bearing id — the four frozen hub diagnostics, notifications,
weather, every `<serial>-health_<key>`, the hub device identifier — moves
verbatim or not at all, so a serial that disagrees means different
hardware and a *different project*: the registries of the old box are not
the new box's to keep. On confirm the flow re-validates (identity before
login, one fresh token), creates the new entry through a nested `replace`
flow (core forbids `async_create_entry` in a reconfigure flow [D core,
`config_entries.py`, 2026.11.0 `:3656-3660`]) with the new serial as unique
id, the owner's title and options, and no takeover record, and removes the
old entry in `async_on_create_entry` — core runs that hook after the add,
so at no moment does the house have neither entry. **No
`async_update_entity(new_unique_id=…)` re-keying and no hub-identifier
rewrite happens anywhere.** Declining is not submitting: up to that click
nothing has changed.

## Duplicate uuid across Miniservers

Guard 1 of R8 §3 (copied projects): the plan asks `claim_unique_id` for
every entity, so when `(domain, loxone_miniserver, uid)` is registered to
another config entry, the late entry skips the entity **and its device**,
logs one warning per pair and raises
`duplicate_uuid_across_miniservers` naming the control, the id and the
other entry. Registering it anyway would not create a second entity —
core's `async_get_or_create` reuses the existing record and re-points it at
the requesting entry [D core, `entity_registry.py:1640-1656`
(2026.11.0)] — so it would *steal* the other Miniserver's entity and
history on every boot. Ids stay verbatim (decision A, D16), so renaming to
escape the clash is not an option. The card retires itself on the next
re-plan once the id stops being held elsewhere.

## Open edges (handed on)

* The adoption move (C.3) does **not** consult the duplicate-uuid guard:
  taking over *two* legacy entries of one copied project would move both
  records with the same `(domain, platform, unique id)` without a repair
  (core's platform-move check only looks at the old platform). C.4's guard
  covers the entity-creation path the card assigns it; the adoption-path
  question is filed as an out-of-scope finding in `WP-C.4.md`.
* Whether the finish's rollback card should also require the review to be
  closed: today finish only requires "nothing linked"; a house that never
  pressed Submit still finishes when its review issue is closed by other
  means. Not a rule any input gives; noted for the owner.

## User-facing wording (for WP-C.9, docs/integration.md)

Exact strings are in `strings/en/c4_finish.json` (both issues incl. fix-flow
steps and aborts) and `strings/en/config_reconfigure.json`
(`replaced_confirm`, `replaced`, `already_configured`); the duplicate-uuid
issue text is in `strings/en/c4_finish.json` too. The shape C.9 needs:

* **Finish** — a repair "The Loxone takeover is finished" with **Fix**: it
  removes the old, now-empty Loxone entry (a second step asks about the
  backup snapshot, keep is the default), then tells the owner to uninstall
  the old Loxone integration in Settings → Marketplace; the old session
  token stays on the Miniserver until removed in Loxone Config.
* **Rollback** — a repair "The old Loxone entry is still there: you can
  roll the takeover back", only while that entry and the old code exist:
  Fix lists the counts, and confirming moves everything back exactly as it
  was, loads the old integration again and removes the new entry. Once the
  old entry is deleted, a Home Assistant backup is the only way back.
* **Miniserver replaced** — reconfiguring an entry to an address where a
  *different* Miniserver answers opens a confirmation: on confirm the
  entry is replaced — a new entry for the new Miniserver with the same
  title and options, and the old entry and its data are removed. Declining
  changes nothing.
* **Duplicate uuid** — a repair "The same unique id is served by another
  Miniserver": the named control was skipped on the second entry because a
  copied Loxone project repeats every id; the first entry keeps serving it.
