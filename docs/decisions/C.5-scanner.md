# C.5: the scanner and the auto-created groups (decision D8, answered)

Status: implemented on `wp/C.5-automation-scanner`; the owner answered D8 and
the three review-round questions on 2026-11-22 (report `WP-C.5.md`, "Review
round 2"). What was built under the default, and what the answers changed, are
below.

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
