# C.6 — How the compatibility shims are gated, timed and worded

Status: **decisions applied** (D11 verbatim; three readings made by this
package and recorded here; review round 1 added the owner's three calls, §5,
which replaced one invented spec quote this doc used to carry).

## 1. The D11 window (owner decision, applied verbatim)

Taken-over entries get `legacy_compat` **on** by default; the option is offered
only on entries that carry takeover data; the shim lives for **one Home
Assistant minor release after the takeover** and then goes away (spec §2,
K-49). Timing is by release, never by days — a taken-over install that never
restarts for four months gets no shorter window than one that restarts daily.

Implementation reading, corrected by the review round 1 owner decision (see
§5): timing is by release, never by days — a taken-over install that never
restarts for four months gets no shorter window than one that restarts
daily. The deprecation **issue** is the window's end: it appears as soon as
the running minor is past the takeover's release `R` (`running > R`) and
nothing more happens by itself. The integration never switches the shims
off and ties no removal to a Home Assistant version — no
`breaks_in_ha_version`, no break claim in the text; the issue says a
**future release of this integration** will remove the names. Switching
`legacy_compat` off deletes the issue. A missing or unreadable recorded
version raises **no** issue: an issue claiming a window that may already
have passed is worse than no issue. Patch bumps do not count; only the
minor does, and the comparison follows Home Assistant's calendar
(`2027.1` is past `2026.12`).

The recorded release is the takeover record's `ha_version` key. The adoption
writes it itself since review round 1 (L4, `adopt.py` beside `adopted_at`);
the compat boot backfills the key for records adopted by an older build, and
such a start counts as the takeover release — slightly generous, never
hostile.

## 2. Alias registration (owner decision, review round 1)

The spec states **no** alias-registration condition: an earlier version of
this section quoted §1 as saying the aliases register "when the takeover
record exists **or** a config entry of the `loxone` domain is loaded" — no
such sentence exists in `services-and-events.md` (review L7), and the
"contradiction" reconciled from it was invented. That invented branch was the
origin of the round-1 startup-race bug (review H1). What the sources really
say: spec §2 keeps the shim "for taken-over entries only … available only on
entries that carry takeover data … Fresh entries never see the option"; the
R8 §4.1 sketch and the takeover skill only require skipping a name that is
already taken. The implemented rule is the owner's decision:

* registered only while a **taken-over** entry keeps its `legacy_compat`
  option on — a fresh entry beside a disabled legacy entry gets none;
* never while a `loxone` entry could claim its own namespace: **loaded now,
  or enabled and about to load** (the startup race: a not-yet-loaded
  enabled entry's integration registers these very names moments later, and
  a forwarder of ours parked there would hijack its interface);
* per name, skipped when something else already registered it
  (`has_service`); the reclaim removes a name only while its registered
  handler is still ours.

Every non-qualifying state *removes* what we registered. Re-check points:
our `async_setup`, each of our entry setups **and unloads** (the last
taken-over entry leaving ends the window, review L5), and
`homeassistant_started` — a foreign domain's entry states cannot be
watched.

`reload` resolves a passed **legacy** entry id to the entry that took it over
while that entry's compat is on (K-14/K-23; the takeover skill's older line
"never rewrite ids" is about stored ids, not about resolving a call — the spec
wins). An id that matches nothing is passed through to Home Assistant's own
reload, which reports it.

## 3. Where the alias descriptions live

The aliases are services of the **foreign** domain `loxone`. Its description
namespace belongs to the legacy integration's translations, which are not
ours; adding `strings.json`/`services.yaml` sections for a foreign domain
breaks hassfest for this integration. The one-line descriptions therefore live
in `shims.py` (`_ALIAS_DESCRIPTIONS`) and are attached with
`async_set_service_schema` — English source text, exactly like a
`services.yaml` is. This deviates from the deliverable's "in strings" wording
deliberately.

## 4. NFC auth-event trigger

`loxone_nfc_auth` rides the `historyDate` stream, not `codeDate`: a
`historyDate` change *is* the authentication, a `codeDate` change marks edited
codes and fires nothing (F#21 as settled by WP-B.16 for the new event entity;
the compat event and the event entity must not disagree). `code_date` is the
stamp as ISO-8601 UTC, falling back to the raw string when unparseable
(`LC-A.10-4` keeps the epoch question open). What a real tap moves, and what
the legacy payload's `code_date` string looked like, is `LC-C.6-1` (and the
still-open `LC-I.F7-3`).

## 5. Owner decisions, review round 1 (recorded verbatim)

1. **The legacy `device` field holds an entity id** (spec §1: "`device` (an
   entity of integration `loxone`)"). The alias renames it to `entity_id`,
   and there is **one** rename table: `LEGACY_SERVICE_MAP`'s rename column
   references `_LEGACY_FIELD_RENAMES` in `services.py` instead of restating
   the row (round 1's two tables said `entity_id` and `device_id` at once).
2. **The K-49 window's end is the issue** (§1 above): reaching the release
   after the takeover only **raises** the repair issue; the integration
   never switches the shims off itself, removal comes later in an
   integration release, the issue names no `breaks_in_ha_version` and its
   text claims no break in a Home Assistant version. Switching
   `legacy_compat` off deletes the issue.
3. **The aliases exist only for a taken-over entry whose `legacy_compat`
   option is on** (§2 above); a fresh entry beside a disabled legacy entry
   gets none.
