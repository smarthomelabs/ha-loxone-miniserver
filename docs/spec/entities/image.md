# image (WP-B.22)

One entity family: "the last person who rang the doorbell", from the pictures
the Miniserver stores for bell events. Sources: Structure File v17 `Intercom`
p. 81–83. Library side: aioloxone `docs/spec/controls/intercom.md` (`LIB
intercom`: `parse_last_bell_events`, the raw-stamp rule, `LC-A.10-6`), read at
library `main`. The previously installed integration had no image platform.
Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Device | Default |
|---|---|---|---|---|
| `Intercom` with stored bell images | one image, name "Last visitor" (`translation_key`) | `<uuidAction>-last-visitor` (new id, `storage-layout.md` §3) | the intercom | enabled |

The entity exists only when the control's details say images are stored: the
`lastBellEventImages` detail is "true if the Miniserver does store images for
the last bell event entries. false or missing if it does not" [D] p. 81–82
(since Miniserver 8.3). A control without that flag gets no image entity,
because there is nothing to show.

An `IntercomV2` gets one only if its firmware reports the same detail; the
documented `lastBellEvents` state belongs to the door-controller block, and the
v2 device's own storage is not documented [I] — `LC-R.5a-7`.

There is no event entity for the picture and no second id spelling for it: the
doorbell event keeps `<uuidAction>/bell` (`event.md` §1) and the picture is
`<uuidAction>-last-visitor` — one entity, one id (E-18).

## 2. Which picture, and when

* The list of unanswered bell activity is the `lastBellEvents` state:
  `YYYYMMDDHHMMSS` stamps separated by a pipe [D] p. 82, e.g.
  `20151001074904|20151001075008|20151008171552`. The library's
  `parse_last_bell_events` preserves the raw order, drops malformed members and
  yields the empty list for an unusable payload [D + I]; an empty list means
  "nothing unanswered", while the *state being absent* is unknown (`LIB
  intercom`).
* **The newest entry is the last visitor**, chosen by comparing the stamps
  themselves (a `YYYYMMDDHHMMSS` stamp ordered numerically *is* chronological),
  **not** by trusting the list's order: "oldest first" rests on the document's
  ascending example alone and is open on `LC-A.10-6` (`LIB intercom`). Where the
  state is absent, the `lastBellTimestamp` state (the stamp of the current ring,
  same format, since 12.2.9.14 [D] p. 82) is the fallback.
* The picture for a stamp is the documented path
  `camimage/<uuidAction>/<timestamp>` [D] p. 82 ("recorded images (if available)
  can be accessed via `camimage/{uuidAction}/{timestamp}`").
* `image_last_updated` is **when this integration first saw that stamp**, in
  aware UTC — a fact the integration owns exactly. It is **not** derived from
  the stamp (§2a).

### 2a. The stamp carries no time zone

`YYYYMMDDHHMMSS` names no zone. It is the Miniserver's own wall-clock reading
[D] ("Timestamp during ringing"), and the structure file itself does not name
the zone in the bell-event field. **The offset does exist elsewhere in the
document, though**: the `globalStates` section carries `miniserverTime` — "the
current date, time & UTC-offset of the Miniserver", updating only when the time
is changed (a DST shift among them) [D] v17 §globalStates, and aioloxone's
WP-F.12 §7.2 names it as the offset source for exactly this question. It is a
*state*, not a field of the stamp, so reading it is a subscription and an
interpretation of its own. The library's rule for the stamps themselves stays:
**no conversion is guessed and the raw strings stay authoritative**
(`LIB intercom`). So this file does not invent a zone until the check answers:

* interpreting the stamp as UTC moves the card's "2 hours ago" by the owner's
  offset; interpreting it in the Home Assistant host's zone is wrong whenever
  the Miniserver is configured elsewhere;
* therefore `image_last_updated` is the observation time (§2), and the raw stamp
  is published verbatim as the `last_bell_stamp` attribute (a string, no
  interpretation) so an owner who knows their Miniserver's zone can read the
  real time off it;
* `LC-R.5a-7` asks whose zone the stamps are in, and its answer is expected to
  name `globalStates.miniserverTime`'s offset (or a reason it cannot be used).
  Only when that answer lands may a **named helper** convert the stamp once —
  the one place the offset is applied — and take `image_last_updated` from it;
  the change is that one helper plus this paragraph, and the raw attribute
  stays. A consequence of the
  current rule is stated plainly: after a reload the card's freshness restarts,
  because the integration genuinely re-observes the picture then.

## 3. Fetching and content handling

* **The bytes come from a library operation, not from an integration-side
  HTTP call.** `camimage/…` is a Miniserver file behind the session's
  authentication, so it is fetched through the contract-level file read
  `fetch_file(path) -> (bytes, content_type)` — the operation aioloxone's
  contract gate lists as **CG-F12-3** (with `MAX_FETCH_BYTES` and the single
  `file_fetch_url` helper), **not yet applied** at library `main`; the same gate
  item records that the result is never logged. Until it lands, **this goal is
  blocked**: no hand-rolled `aiohttp` call against a Miniserver route in the
  integration (`AGENTS.md` rule 3), and no half-entity that returns nothing.
  `WP-B.22` also waits on **`LC-F.12-5`** (library-owned: whether the device
  file routes answer an authenticated HTTP GET in the token form — flip helper
  `file_fetch_url`), because a `camimage/…` fetch that is not authenticated the
  way the device expects is a silent 401, not a missing picture.
* The bytes are published as the image entity's content with the **content type
  the server reports**; no guessing a type from the path (the documented path
  has no extension [D]).
* The URL is never handed to the frontend: the same path needs the Miniserver's
  credentials, so the card loads the integration's own proxy path — the same
  rule as `camera.md` §3–§4.
* Content is fetched on demand and cached for the lifetime of the current
  newest stamp: a new visitor stamp means a new fetch, a dashboard refresh does
  not. The picture for an old visitor does not change.
* A missing picture (404) is *not* an error: the entity keeps the previous image
  and its previous stamp, and says nothing. A doorbell press whose image was
  not stored is normal.
* Nothing about the visitor goes into an attribute. The stamp (§2a) and the
  count of unanswered rings are attributes; a face, a name, the raw bytes and
  any URL are not.
* Retention: the integration does not store the image outside memory. The
  Miniserver already keeps a fixed number of them (`setnumberbellimages`
  [D] p. 85 is the configuration knob, and it is a configuration question, not
  an integration one).

## 4. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| `camimage/…` reachability, required auth, content type | [D] + confirm | `LC-R.5a-7` |
| Whose time zone the `YYYYMMDDHHMMSS` stamps are in, and whether the structure file names a zone | [I] | `LC-R.5a-7` |
| Bell-stamp list order (moot for this file's "newest" rule, live for anything that lists them) | [I] | library `LC-A.10-6` |
| Whether an `IntercomV2` reports `lastBellEventImages` and `lastBellEvents` | [I] | `LC-R.5a-7` |
| Intercom outputs, doorbell and mute | [I]/[X] | `F#17` (**the intercom row**, open) |

## 5. Improvements

* **"Last visitor" exists as its own entity**, separate from the live camera:
  the doorbell press that woke somebody up is a historical fact, and a camera
  entity cannot show it after the moment has passed.
* **No phantom images**: an intercom that stores no pictures gets no entity,
  rather than an entity whose card is permanently broken; a missing picture is
  silent, not a log line per render.
* **No invented time zone.** The card's freshness is a fact the integration
  owns; the Loxone stamp is shown verbatim until a live check names the zone.
* **One fetch path, through the library.** No integration-side Miniserver HTTP,
  so authentication, redaction and the contract's rules apply to picture bytes
  like they do to every other byte.
* **Credentials stay server-side**, identical to the camera rule; the image URL
  that reaches a dashboard card is the integration's proxy path.
