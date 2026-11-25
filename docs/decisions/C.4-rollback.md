# C.4: finish, rollback, "Miniserver replaced", and the duplicate-uuid guard

Status: implemented on `wp/C.4-finish-rollback-rekey`; the round-2 follow-ups
(N2 recovery, N3 area carry-over, N4 confirm wording, N5 flow races) landed on
`wp/C.4b-takeover-followups`. Every rule below
traces to `docs/spec/entities/storage-layout.md` §4 and §1,
`services-and-events.md` §4, the research copy R8 §2.5/§3 and R6 §6.5, the
owner decisions K-46/K-52 and Home Assistant core 2026.11.0; nothing here
was read from the legacy integration's code (clean room, WP-R §3).

## Finish: a repair that removes the legacy entry

`takeover_finish` exists while the takeover is `done`, the legacy entry
still exists, **nothing is linked to it** and the takeover **review is
closed** — Q2: no `takeover_review` issue may stand, and the review's Submit
re-runs the C.4 refresh so the finish card appears the moment the last review
closes. Removing a config entry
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
state, so an interrupted rollback is simply run again. Recovery from a
restart mid-rollback (WP-C.4b, finding N2; gate from WP-C.4b review r1,
finding H1): in phase `rollback`, setup looks at the legacy entry — while it
is disabled the entry re-adopts forward and the repair returns; when it
answers enabled **and** the snapshot vouches every record back under the
legacy entry (`async_rollback_moves_back_complete`), setup **finishes step
6** (plain) or clears the record and refreshes the cards (merged,
`async_finish_interrupted_rollback`) instead of pushing the takeover forward.
The snapshot check is load-bearing: an enabled old entry is **not** proof
step 5 ran — after a cut at steps 2 to 4 both entries stand disabled with no
card and enabling the old one first is the owner's natural move; finishing on
that weaker evidence deleted the records still under the new entry (P17) or
stranded a merged rollback without its anchor (P18). Re-running steps 3–4
from setup was rejected: the rollback is the owner's confirmed act, not a
side effect of enabling an entry. Anything else keeps the ordinary block,
touching nothing. `migration.md` §6 says the same to the owner: restart
during a rollback means re-enabling the takeover's entry, never the old
one.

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
answers at the stored address). K-46 (`storage-layout.md` §4) rules on the
**serial-bearing** ids only — the four frozen hub diagnostics, notifications,
weather, every `<serial>-health_<key>`, the hub device identifier — and none
of those is carried to a new serial: the entry is *replaced*, a fresh entry
keyed by the new serial, **no `async_update_entity(new_unique_id=…)`
re-keying and no hub-identifier rewrite anywhere**. What the new box runs is
a separate question: a copied project (R8 §3) is the same project on other
hardware, and per owner decision **Q5** its uuid-keyed entities continue —
same entity ids, history continues — which only holds when the old entry is
**removed before the new one sets up**. Core schedules a created entry's
setup immediately [D core, `config_entries.py`, `async_add` →
`_async_schedule_setup`, 2026.11.0], so a remove-after-create would let the
new setup plan its entities while the old entry still held every uuid of the
same project: each control hitting the duplicate guard, being skipped, and
posting a card naming an entry about to be gone (finding M1, probe P7).
`async_step_replace` therefore claims the serial, reads the old entry's area
bookkeeping (it is carried to the new entry id — finding N3; a room change
pending at replacement time applies from the next structure-change or reload
pass, which is the observable contract the round-1 finding L2 asked to pin —
no ordering against the new setup's area pass is claimed: that pass persists
its record only when it moved a device, and it moves none), removes the old
entry, and only then creates. `async_on_create_entry` stays as an idempotent
safety net that asks the registry. The order accepts a tiny window: a power
cut between the removal and the create leaves the house with **neither**
entry; adding the Miniserver again restores the entity ids and
customisations from core's deleted lists (kept 30 days,
`ORPHANED_ENTITY_KEEP_SECONDS`/`ORPHANED_DEVICE_KEEP_SECONDS`), title and
options re-entered — judged acceptable by review round 2 and documented
here (the round-2 answer was the reviewer's, not an owner decision). The create runs as a nested `replace`
flow (core forbids `async_create_entry` in a reconfigure flow [D core,
`config_entries.py`, 2026.11.0 `:3656-3660`]).
Before any of this the serial is checked with no login at all: another
configured entry already owning it aborts `already_configured` **before** the
confirm screen (finding N5b — the old shape logged in first and left a token
valid for weeks on a box the owner did not adopt), and the nested create
claims with a source that wins over the new box's own pending discovery card
(finding N5a — right after a hardware swap that card is usually standing, and
the confirmed replacement is the deliberate act for that box; creating the
entry ends the card). The confirm re-checks the serial before its login —
a box claimed while the page stood aborts `already_configured` with **no**
token issued (WP-C.4b review r1, finding L5) — and the create's serial claim
stays the backstop for the moment between that check and the create. The confirm step re-validates
(identity before login, one fresh token — D7), and the create carries
title, options and — owner decision on WP-C.4b review finding N4, which
overturned the round-1 wording fix — the owner's config subentries verbatim,
`subentry_id` included: core keeps a passed id [D core, `config_entries.py`,
`ConfigEntry.__init__`, 2026.11.0 `:527-531`], so a link's sensor identity
`<uuidAction>-link_<subentry-id>` continues and the link keeps running where
the new box reports its virtual input; a link whose target is gone is skipped
by `value_links` with one debug line and stays visible for its reconfigure.
`replaced_confirm` says exactly that. Declining
is not submitting: up to that click nothing has changed.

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
re-plan once the id stops being held elsewhere. The adoption path needs no
such guard: C.3's step 1b (`_conflicting_unique_ids`) already refuses an
adoption whose ids another `loxone_miniserver` entry holds (round-1 L7.6
withdrew the earlier "seam" note).

## Owner decisions (Q1–Q5, review round 1)

* **Q1** — the `object_id_base` churn a rollback leaves is **accepted** (core
  re-derives it, see the exception above); the round-trip test compares every
  other field.
* **Q2** — the finish card is offered **only once the takeover review is
  closed** (no `takeover_review` issue open); the review's Submit re-runs the
  C.4 refresh so the card appears the moment the last review closes.
* **Q3** — the duplicate-uuid card's `{other_entry}` names the other entry's
  **title**, falling back to its id (`devices.py`).
* **Q4** — a rollback of a **merged** takeover keeps the entry that existed
  before the takeover (the takeover record is cleared instead of the entry
  removed) and returns the legacy entry in the disabled state the owner left
  it in (`legacy_disabled_by` recorded and restored).
* **Q5** — a replacement serving the **same (copied) project** removes the
  old entry **before** the new one sets up, so the uuid-keyed entities
  continue under the same ids with their history and no false duplicate
  cards (§Replace above).

## Open edges (handed on)

* Q2's one hard consequence: a **merged** takeover's review keeps listing its
  merge-collision lines as long as the legacy entry exists, so its finish
  card never appears and removing the old entry by hand stays the finish
  route (the collision lines drop out once the legacy entry is gone —
  WP-C.4b). Whether the finish card should ignore collision lines is an open
  question for the owner (`WP-C.4.md` §7).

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
  old entry is deleted, a Home Assistant backup is the only way back. If
  Home Assistant restarted mid-rollback, enabling the takeover's entry
  again — not the old one — finishes the rollback once every record is back
  (the merged case keeps its entry), otherwise it returns the entry to the
  taken-over state with the repair standing. The restart recovery is carried
  by the rollback card's own **description** (finding M1): after a restart the
  card is gone and the entry never sets up, so no fix-flow abort can reach the
  owner — only text read before starting the rollback can.
* **Miniserver replaced** — reconfiguring an entry to an address where a
  *different* Miniserver answers opens a confirmation: on confirm the
  entry is replaced — a new entry for the new Miniserver with the same
  title and options, and the old entry and its data are removed; controls
  of a copied project come back under the same entity ids, and the text
  says outright that value links are not carried over and must be added
  again. Nothing is asked when the new serial already belongs to another
  configured entry (the flow aborts before any login). Declining
  changes nothing.
* **Duplicate uuid** — a repair "The same unique id is served by another
  Miniserver": the named control was skipped on the second entry because a
  copied Loxone project repeats every id; the first entry keeps serving it.
