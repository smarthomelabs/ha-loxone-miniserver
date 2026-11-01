# image (WP-B.22)

One entity family: "the last person who rang the doorbell", from the pictures the
Miniserver stores for unanswered bell events. Sources: Structure File v17 `Intercom`
p. 81–83. The legacy fork had no image platform. Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Device | Default |
|---|---|---|---|---|
| `Intercom` with stored bell images | one image, name "Last visitor" | `<uuidAction>-last-visitor` | the intercom | enabled |

The entity exists only when the control's details say images are stored: the
`lastBellEventImages` detail is "true if the Miniserver does store images for the last
bell event entries. false or missing if it does not" [D] p. 81–82 (since Miniserver
8.3). A control without that flag gets no image entity, because there is nothing to
show.

An `IntercomV2` gets one only if its firmware reports the same detail; the documented
`lastBellEvents` state belongs to the door-controller block, and the v2 device's own
storage is not documented [I] — `LC-R.5a-7`.

## 2. Which picture, and when

* The list of unanswered bell activity is the `lastBellEvents` state: timestamps
  `YYYYMMDDHHMMSS`, separated by a pipe, oldest first [D] p. 82, e.g.
  `20151001074904|20151001075008|20151008171552`.
* The newest entry is the "last visitor". Where the state is absent, the `lastBellTimestamp`
  state (the timestamp of the current ring, same format, since 12.2.9.14 [D] p. 82) is
  the fallback.
* The picture for a timestamp is fetched at the documented path
  `camimage/<uuidAction>/<timestamp>` [D] p. 82 ("recorded images (if available) can be
  accessed via `camimage/{uuidAction}/{timestamp}`"), through the integration's
  authenticated session.
* The image entity's `image_last_updated` is derived from the timestamp, and that
  derivation is the one subtlety in this file: `YYYYMMDDHHMMSS` carries **no time zone**,
  and it is the Miniserver's *local* wall-clock time [D] ("Timestamp during ringing") as
  configured on the Miniserver. Interpreting it as UTC moves the card's "2 hours ago" by
  the owner's offset; interpreting it as the *Home Assistant* host's zone is wrong when
  the Miniserver is configured elsewhere. The rule: read the timestamp in the
  **Miniserver's** configured time zone — the same one its other Unix-stamp states use —
  and convert once, in one named helper. Which time zone that is on the owner's system
  is `LC-R.5a-7`.
* A missing picture (404) is *not* an error: the entity keeps the previous image and its
  previous timestamp, and says nothing. A doorbell press whose image was not stored is
  normal.

## 3. Content handling

* The image is fetched and served through the integration; the URL is not handed to the
  frontend, because the same path requires the Miniserver's credentials — the same rule
  as `camera.md` §3.
* The bytes are published as an image entity's content with the content type the server
  reports; no guessing the type from the path (the documented path has no extension
  [D]).
* Content is fetched on demand and cached for the lifetime of the current newest
  timestamp: a new visitor timestamp means a new fetch, a dashboard refresh does not.
  The picture for an old visitor does not change.
* Nothing about the visitor is put in an attribute. Timestamps and the count of
  unanswered rings are attributes; a face, a name or the raw image bytes are not.
* Retention: the integration does not store the image outside memory. The Miniserver
  already keeps a fixed number of them (`setnumberbellimages` [D] p. 85 is the
  configuration knob, and it is a configuration question, not an integration one).

## 4. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| `camimage/…` reachability, required auth, content type | [D] + confirm | `LC-R.5a-7` |
| Whose local time zone the `YYYYMMDDHHMMSS` stamps are in | [I] | `LC-R.5a-7` |
| Whether an `IntercomV2` reports `lastBellEventImages` and `lastBellEvents` | [I] | `LC-R.5a-7` |
| Intercom outputs, doorbell and mute | [O] | `F#17` |

## 5. Improvements

* **"Last visitor" exists as its own entity**, separate from the live camera: the
  doorbell press that woke somebody up is a historical fact, and a camera entity cannot
  show it after the moment has passed.
* **No phantom images**: an intercom that stores no pictures gets no entity, rather than
  an entity whose card is permanently broken.
* **One timestamp interpretation**, in one helper, documented here — the class of bug
  where "the picture is from the wrong visit" comes from a time-zone guess.
* **Credentials stay server-side**, identical to the camera rule; the image URL that
  reaches a dashboard card is the integration's proxy path.
* **A missing picture is silent.** The legacy pattern of logging an error per failed
  fetch (once per dashboard render) is replaced by "keep the last one, say nothing".
