# C.5: the scanner and the auto-created groups (decision D8, answered)

Status: implemented on `wp/C.5-automation-scanner`; the owner answered D8 and
the three review-round questions on 2026-11-22 (report `WP-C.5.md`, "Review
round 2"), and answered the round-2 review's owner-facing points the same day
("Review round 3"). Where round 3 changed what is written below, the
round-3 section states the current rule.

## The question

D8 (prompts README §5) asks what happens to the groups the old integration
auto-created (`group.loxone_<name>`, from the legacy `groups` option) when the
takeover moves the entities: recreate equivalent groups, or drop them. No card
owns it, so WP-C.5 must not silently decide it either.

## The decision: drop, and list

The owner confirmed the README default: **the auto-created groups are dropped**
and **every `group.loxone_*` reference in an automation or script is a
finding** (`FindingKind.GROUP`). The review also names the groups nobody
references (`LC-C.5-1` asks whether real installs still show them): §5 lists
"the affected group names", and an unreferenced group is owner data the
takeover drops just the same. The takeover still creates no `group.*` of its
own, and B.11's text-sensor groups are a different, deliberate feature
(`storage-layout.md` §1 lists the legacy groups among the options *not*
carried).

The advice the owner sees: the new integration creates no automatic groups,
the Loxone room is the device's area, and an area or a group the owner makes
themselves replaces the saved view (the wording of `advice.group` in
`strings/en/takeover.json`).

**No area is named for any group.** §5's sentence continues "and the area
that replaces each", but §5 names no area for any specific group and no
documented rule maps `group.loxone_<name>` to an area; guessing one would be
worse than naming none (owner decision on review question Q1: "name no area §5
does not give"). `LC-C.5-1` records what a real install would have to show
before the §5 wording could come back.

## The other review-round decisions (2026-11-22)

1. **Submit holds.** Choosing **Submit** on the review closes it - and the
   K-17 cleanup gate opens - even while the accepted "not continued" lines are
   still listed on it: the owner has read them, so reloads and restarts never
   bring the issue back (the `review_closed` marker is read by every rebuild).
2. **Script edits are followed via the service call.** Home Assistant 2026.11
   fires no `script_reloaded` event, so the scanner listens for the
   `call_service` bus event filtered to `script.reload` and rebuilds one
   second later - core fires `call_service` *before* the handler runs, and the
   debounce both waits for the reloaded configs and folds a burst of reloads
   into one rebuild (review question Q3, owner chose this mechanism over
   weakening the issue's wording).
3. **A late line reopens the review.** A "not continued" line the platforms
   report after the owner already accepted (WP-B.7's late path) is news the
   accept never covered: the writer clears the marker and the scanner reopens
   the review with the line on it (review question Q4).

## What was *not* decided here

Whether to recreate groups at all, in the takeover or as a config option, is
not on the table for this release; D8 settled the takeover's behaviour only.
C.5 guarantees the scan surfaces the references and the leftovers either way,
and that no code path silently creates or destroys a group.

## Review-round-3 decisions (2026-11-22)

1. **The first mood list after the takeover is always judged (R2-H1, option
   a).** "A late B.7 line after Submit reopens the review" must not depend on
   the review still existing when the controller's first mood list arrives -
   Submit can beat the list (unreachable Miniserver on the takeover boot, a
   quick Submit), and the old order then deleted the adopted row unseen.
   Until a controller's lower-cased `uuidAction` stands in the new
   `data.takeover` key `mood_lists_judged`, the scene sweep reports its
   unbacked adopted rows whatever the K-17 gate says; the marker is persisted
   (survives restarts), and once set the plain rule - open review reports,
   resolved review retires - stands again. The rule only ever applies to a
   `done` takeover; a plain entry's first-list sweep retires as always.
2. **The dropped groups are snapshotted at adoption, and Submit accepts them
   (R2-L5).** Service-built `group.loxone_*` states survive no restart, so
   reading live states made the review's group list appear and vanish by
   accident. The adoption stores `group -> members` in `data.takeover`
   (`dropped_groups`, next to `dropped_options`); the review lists from the
   snapshot (live states still add any spelling it missed) and the lines are
   an accepted notice like the "not continued" records: one Submit clears
   them and the review closes deterministically.
3. **A group names its replacing area only when the members agree (R2-L8).**
   This *replaces* round 2's "no area is named for any group" for the
   review's dropped-group lines: §5 gives one rule - "the Loxone room becomes
   the device's **area**" - and when every member device of a group already
   shares one area, that area is named without guessing; every weaker shape
   (a member without a registry row or area, several areas) names none. The
   group's own name is never consulted, so `LC-C.5-1` closed without a
   hardware run.
4. **Submit's window is described, not widened (R2-L4).** Submit still marks
   accepted only while the scan list is empty (an unread finding must not be
   accepted by a click meant for the notices); the issue text and
   `docs/integration.md` now say exactly that instead of promising a close
   that the scan can refuse.
5. **Compatibility wording aligned with WP-C.6.** The old service names are
   never switched off by the integration: one Home Assistant minor release
   after the takeover the end of the window brings a repair issue, and only
   a later integration release removes the aliases; the old names answer
   and the old events replay only while the entry's *legacy compatibility*
   option is on (WP-C.6 review round 1, H2). C.6's own
   `takeover_shims_deprecated` text should name the same deadline (noted for
   its fix round in the report).
