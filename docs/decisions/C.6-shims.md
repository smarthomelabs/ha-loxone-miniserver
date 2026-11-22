# C.6 — How the compatibility shims are gated, timed and worded

Status: **decisions applied** (D11 verbatim; three readings made by this
package, recorded here because each resolves a real ambiguity in
`docs/spec/entities/services-and-events.md` §1/§2).

## 1. The D11 window (owner decision, applied verbatim)

Taken-over entries get `legacy_compat` **on** by default; the option is offered
only on entries that carry takeover data; the shim lives for **one Home
Assistant minor release after the takeover** and then goes away (spec §2,
K-49). Timing is by release, never by days — a taken-over install that never
restarts for four months gets no shorter window than one that restarts daily.

Implementation reading: the recorded release `R` is the takeover's release.
The deprecation **issue** appears as soon as the running minor is past `R`
(`running > R`), with `breaks_in_ha_version = R + 1`: the shims still run
through the grace release `R + 1`, and the issue names exactly that release as
the one they break in — the owner sees the repair while the shims still work.
December rolls the year (`2026.12` + 1 is `2027.1`). A missing or unreadable
recorded version raises **no** issue: an issue claiming a window that may
already have passed is worse than no issue. Patch bumps do not count; only the
minor does.

The recorded release comes from the takeover record's `ha_version` key. **C.3
as merged does not write it** (the WP-C.6 card's claim that it does is false —
verified against `adopt.py`). Until C.3's write side is patched, the compat
boot writes the running version into the record the first time it sees a
version-less record (`shims.async_setup_legacy_event_bridge`). That start
counts as the takeover release for such installs — slightly generous, never
hostile. Proposed one-line write-side patch for C.3 (owner call):

```python
# adopt.py, where the record is first written (async_adopt_if_needed):
TAKEOVER_KEY_HA_VERSION: ha_version,  # beside TAKEOVER_KEY_ADOPTED_AT
```

## 2. Alias registration: reading §1's two clauses together

Spec §1 says the aliases register "when the takeover record exists **or** a
config entry of the `loxone` domain is loaded", and the same section says they
are "not registered while a `loxone` config entry is loaded". Read literally
the clauses contradict; read together they describe a live legacy integration
owning its own namespace. The implemented rule:

* never while a `loxone` entry is **loaded** (that integration registers these
  very names itself — a running one always wins);
* otherwise when a reason exists: a takeover record on one of our entries
  (the taken-over state, where the legacy entry is disabled), **or** a
  `loxone` entry exists without running (a user mid-migration);
* per name, skipped when something else already registered it
  (`has_service`), and never removed unless we registered it.

Re-check points: our `async_setup`, each of our entry setups, and
`homeassistant_started` — a foreign domain's entry states cannot be watched.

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
