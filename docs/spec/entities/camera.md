# camera (WP-B.22)

One control family: the door intercom's video. The legacy fork had **no** camera
platform — this is the most-requested missing feature. Sources: Structure File v17
`Intercom` p. 81–83 (incl. its *Secured Details*), `IntercomV2` p. 83–85, `Controls`
common fields p. 15–16 (`securedDetails` flag p. 24–25); third-party behaviour from the
research file's proxy survey. Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Device | Default |
|---|---|---|---|---|
| `Intercom` (generation 1) | one camera, name "Camera" | `<uuidAction>-camera` | the intercom | enabled |
| `IntercomV2` | one camera, name "Camera" | `<uuidAction>-camera` | the intercom | enabled |

No camera for an intercom whose video source cannot be resolved (see §3) — an entity
that always errors is worse than no entity, and the reason is written to the log once
at setup.

## 2. Where the stream address comes from

| Generation | Source | Rule |
|---|---|---|
| `Intercom` (v1) | the control's **secured details**, `videoInfo`: `streamUrl`, `alertImage`, `user`, `pass` | [D] p. 82: "The content of videoInfo and audioInfo have been moved to securedDetails in Version 8.1" — the plain `details.videoInfo` is "an empty object for legacy reasons" |
| `IntercomV2` | the `address` state (the device's resolved IP), or `details.trustAddress` when the device belongs to a trust member | [D] p. 84–85: `address` "The resolved IP address of the device"; `trustAddress` "must be used to connect to the intercom instead of the connected Miniserver" |

* The secured details are fetched with the documented secured-details request on the
  **control** address [D] p. 24–25. Nothing about them is guessed: the whole point of
  that request is that the credentials never appear in the structure file.
* **Host placeholders** in `streamUrl` are replaced exactly as documented [D] p. 82:
  `cloudDNS` → the resolved IP of the Miniserver; `remoteConnect` → the host **and**
  port of the current Miniserver connection, as
  `https://{adoptedip}.{snr}.dyndns.loxonecloud.com:{port}`, and HTTPS is mandatory in
  that case. The substitution happens in memory; the resulting URL is not published as
  an attribute.
* The v1 URL is "either a mjpg stream or jpg images" [D] p. 82 — the entity has to
  handle both: a stream for the live view, a still-image request when the URL answers a
  single image.
* For v2, the stream and snapshot paths on the device itself are **third-party
  knowledge, not Loxone documentation** [X] (`/mjpg/video.mjpg` for the stream; v2 has
  no documented snapshot endpoint). They sit behind one named helper and are exactly
  what `LC-R.5a-7` and WP-B.22's own checks are for.
* A trust-member intercom uses `trustAddress`; connecting to the local Miniserver
  instead would show the wrong camera or none at all.

## 3. Availability and credentials

* The camera is **unavailable** while the client is disconnected, while the secured
  details have not arrived, and when they could not be fetched — with one
  translated-info log line explaining which of the three it is. A camera that reports
  "on" while its intercom is rebooting (`deviceState`, [D] p. 84) is misleading.
* `user`/`pass` from the secured details live **only** in memory on the entity. They
  never go into: an attribute, a state, a log line (including debug), an event,
  diagnostics (the URL itself is redacted there, too), the repair-issue payload, or a
  test fixture (`foundation.md` §10).
* Credentials are attached to the outbound request by the integration (an
  authorisation header), not by putting `user:pass@host` into a URL that Home Assistant
  hands to the frontend — the URL in a browser address bar is a credential leak.
* A 401 from the intercom is surfaced once as "the intercom rejected the stored
  credentials", never as a stack trace per retry, and never with the credentials in
  the message.
* The stream is proxied through Home Assistant (the platform's standard proxy path on
  the integration's own session) so the owner's dashboard does not need direct network
  access to the intercom, and so the credentials stay on the server side.

## 4. Still image

Order of preference for the still-image request:

1. the stream URL when it is documented as a jpg endpoint (v1, [D] p. 82),
2. the `alertImage` path from the secured details (v1) — documented as "an (optional)
   path to a still image (jpg), used to save pictures for `lastBellEvents`" [D] p. 82,
3. the device's own snapshot path [X], which WP-B.22 must prove before shipping it.

The doorbell snapshot for the *last visitor* picture is a separate entity
(`image.md`); a camera's still image is "what does it show right now".

## 5. Attributes and features

Streaming and still-image capabilities are advertised as the platform's features, not
as attributes. Attributes are limited to the non-sensitive device facts: `device_type`
(frozen label, `foundation.md` §9), `device_state`, `serial`-free device name
(`deviceName` is a name, so it is not shown as an identifier), and the video settings
the platform can read [D] p. 84–85 (framerate/resolution pairs) only when they help
the owner pick a lower-bandwidth mode. **No URL, no host, no user, no password.**

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| `securedDetails.videoInfo` shape and the placeholder substitution on real firmware | [D] + confirm | `LC-R.5a-7` |
| v2 stream path on the device, and whether the request needs the intercom's own credentials | [X] | `LC-R.5a-7` (WP-B.22's own `LC-B.22-2` is not yet filed) |
| Snapshot path for v2 | [X] | `LC-R.5a-7` |
| Whether the Miniserver forwards video on a `remoteConnect` URL (HTTPS mandatory) | [D] + confirm | `LC-R.5a-7` |
| Intercom outputs, doorbell and mute | [O] | `F#17` |

## 7. Improvements

* **The feature exists.** Six upstream issues asked for an intercom camera; the legacy
  fork shipped doorbell and buttons and stopped there.
* **Credentials are structurally invisible.** There is no code path that puts
  `securedDetails` into an attribute or a log line, rather than a redaction list that
  has to remember every place a URL could appear.
* **Documented placeholders only.** `cloudDNS` and `remoteConnect` are replaced per the
  document; nothing is invented to make a URL "look right".
* **Trust-member devices work** (`trustAddress`), instead of silently pointing at the
  local Miniserver.
* **Honest availability**: no video source resolved → entity unavailable with a reason,
  not an entity that errors on every page load.
