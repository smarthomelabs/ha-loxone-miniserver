# C.5: the scanner and the auto-created groups (open decision D8)

Status: implemented on `wp/C.5-automation-scanner` with the default reading of
D8; the owner has not answered D8 yet (prompts README §5), so this file records
what was built and what changes if the answer flips.

## The question

D8 (prompts README §5) asks what happens to the groups the old integration
auto-created (`group.loxone_<name>`, from the legacy `groups` option) when the
takeover moves the entities: recreate equivalent groups, or drop them. No card
owns it, so WP-C.5 must not silently decide it either.

## The default used

WP-C.5 implements the README default: **the auto-created groups are dropped.**
The takeover moves entities and leaves the legacy entry disabled; it creates no
`group.*` entities of its own, and B.11's text-sensor groups are a different,
deliberate feature (`storage-layout.md` §1 lists the legacy groups among the
options *not* carried).

Consequence for the scanner, and the reason C.5 cares at all: an automation
that still references `group.loxone_home` now targets a group that no longer
exists (the legacy entry is disabled and the group entity is gone with it), so
**every `group.loxone_*` reference is a finding** (`FindingKind.GROUP`), with
the shipped advice: the new integration creates no automatic groups, the
Loxone room is the device's area, and an area or a group the owner makes
themselves replaces the saved view (the wording of `advice.group`; B.11's
text-sensor groups are a different, unrelated feature, as below).
The advice line is one translation key; if D8 comes back
"recreate equivalent groups", the finding stays (the name is still worth
naming: the group is not recreated *yet*) and only `advice.group` in
`strings/en/takeover.json` changes. Nothing else in the scanner depends on the
decision.

## What was *not* decided here

Whether to recreate groups at all, in the takeover or as a config option, is
still the owner's call (D8). C.5 only guarantees the scan surfaces the
references either way, and that no code path silently creates or destroys a
group.
