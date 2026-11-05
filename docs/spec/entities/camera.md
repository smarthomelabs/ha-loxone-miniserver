# camera (WP-B.22)

One control family: the door intercom's video. The previously installed
integration had **no** camera platform — this is the most-requested missing
feature. Sources: Structure File v17 `Intercom` p. 81–83 (incl. its *Secured
Details*), `IntercomV2` p. 83–85, `Controls` common fields p. 15–16
(`isSecured` / `securedDetails` p. 24–25). Library side: aioloxone
`docs/spec/controls/intercom.md` (`LIB intercom`: `SecuredDetails`,
`parse_secured_details`, `resolve_stream_url`, `stream_url_from_address`,
`IntercomDeviceState`) and `docs/contract.md` decision 1
(`secured_details(uuid)`, "never logged, serialised, or cached beyond the
session"), read at library `main`. Third-party behaviour from the proxy survey,
tagged [X]. Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Device | Default |
|---|---|---|---|---|
| `Intercom` (generation 1) | one camera, name "Camera" (`translation_key`) | `<uuidAction>-camera` (new id, `storage-layout.md` §3) | the intercom | enabled |
| `IntercomV2` | one camera, name "Camera" (`translation_key`) | `<uuidAction>-camera` | the intercom | enabled |

No camera for an intercom whose video source cannot be resolved (see §3) — an
entity that always errors is worse than no entity, and the reason is written to
the log once at setup.

* **No `CameraEntityFeature.STREAM` and no `stream_source`, ever** (E-86).
  `stream_source` hands a URL to Home Assistant's stream component and to the
  frontend, and a Loxone stream needs credentials: putting them in the URL puts
  them in a browser address bar, a stream proxy log and a recorder-adjacent
  state. The live view is therefore served the other way round, as a **camera
  view whose content the integration itself proxies** (§4).
* Features: still image (`async_camera_image`) and the proxied MJPEG view.
  Nothing else.

## 2. Where the stream address comes from

| Generation | Source | Rule |
|---|---|---|
| `Intercom` (v1) | the control's **secured details**, `videoInfo`: `streamUrl`, `alertImage`, `user`, `pass` | [D] p. 82: "The content of videoInfo and audioInfo have been moved to securedDetails in Version 8.1" — the plain `details.videoInfo` is "an empty object for legacy reasons" |
| `IntercomV2` | the `address` state (the device's resolved IP), or `details.trustAddress` when the device belongs to a trust member | [D] p. 84–85: `address` "The resolved IP address of the device"; `trustAddress` "must be used to connect to the intercom instead of the connected Miniserver" |

* The secured details are read through the contract's fourth operation,
  `secured_details(uuid)` [contract], whose action word the library builds
  (`secured_details_request`) and whose reply the library parses into
  `SecuredDetails` with `stream_url`, `alert_image`, `sip_host` and the
  credentials behind one `credential("video" | "audio")` accessor [D] p. 24–25
  (`LIB intercom`). Nothing about them is guessed: the whole point of that
  request is that the credentials never appear in the structure file. The exact
  reply *envelope* has never been captured here — the library's one documented
  guess is `LC-A.10-6`.
* **Host placeholders are resolved by the library, and this file keeps no host
  template.** `SecuredDetails.resolve_stream_url(parts)` (also
  `Intercom.resolve_stream_url(details, parts)`) takes the parsed details and a
  `StreamAddressParts` (`resolved_ip`, `remote_host`, `remote_port`, from the
  `address` state / `trustAddress` and the current connection) and returns the
  final URL — `cloudDNS` → the resolved IP, `remoteConnect` → the remote host
  **and** port with HTTPS mandatory [D] p. 82. The integration never assembles
  a cloud hostname itself: the data-centre domain of the CloudDNS reply (a
  `.cn` project gets `.cn`) belongs to the library's transport, whose
  `dyndns_hostname(..., cloud_domain=…)` already builds it — WP-F.12's §7.1
  records that the intercom family must take that adopted domain rather than a
  hard-coded one, and a template copied here would be a second place to get it
  wrong. The substitution happens in memory; the resulting URL is not published
  as an attribute, a log line or a diagnostic.
* The v1 URL is "either a mjpg stream or jpg images" [D] p. 82 — the entity
  handles both: the same URL is opened as a stream view or read once for a
  still, by content type, not by guessing an extension.
* For v2, the stream path on the device itself (`/mjpg/video.mjpg`) is
  **another client's knowledge, not Loxone documentation** [X]
  (`LIB intercom`, `stream_url_from_address`, `LC-A.10-6`); it sits behind that
  one named builder, so a confirmed negative deletes one constant. v2 has **no
  documented snapshot endpoint**, which is why its still image comes from the
  stream (§4) instead of a made-up path.
* A trust-member intercom uses `trustAddress`; connecting to the local
  Miniserver instead would show the wrong camera or none at all.
* `address` and `details.serialNo` are personal/redaction material [D]
  (`LIB intercom`): never an attribute, never a log line, never a diagnostic.

## 3. Availability, credentials, and their lifetime

* The camera is **unavailable** while the client is disconnected, while the
  secured details have not arrived, and when they could not be fetched — with
  one translated-info log line explaining which of the three it is. A camera
  that reports "on" while its intercom is rebooting (`deviceState`, [D] p. 84)
  is misleading.
* **The details live and die with the session** (E-86). They are held in memory
  on the entity, are **dropped when the connection drops**, and are re-fetched
  on the next `CONNECTED` (`foundation.md` §3). That is also the contract's
  rule for `secured_details`: never cached beyond the session [contract]. A
  stale URL/user/password surviving a reauthentication is a credential for an
  old session kept alive in a long-running process, and the entity does not do
  that: after a disconnect the camera is unavailable until the fresh read
  arrives.
* `user`/`pass` live **only** in memory on the entity. They never go into: an
  attribute, a state, a log line (including debug), an event, diagnostics (the
  URL itself is redacted there too), a repair-issue payload, or a test fixture
  (`foundation.md` §10, `storage-layout.md` §5).
* Credentials are attached to the outbound request by the integration (an
  authorisation header on the injected `aiohttp` session), never by putting
  `user:pass@host` into a URL Home Assistant hands to the frontend.
* A 401 from the intercom is surfaced once as "the intercom rejected the stored
  credentials", never as a stack trace per retry, and never with the credentials
  in the message.

## 4. Live view and still image

* **Live view**: one camera view whose content is the intercom's MJPEG stream,
  proxied through Home Assistant on the integration's own session
  (`async_aiohttp_proxy_web`-style proxying). The owner's dashboard needs no
  network path to the intercom and never sees a credential. No `STREAM`
  feature, no `stream_source`, no secondary URL (§1).
* **Still image** (`async_camera_image`), in this order and no further:
  1. the stream URL when it is documented as a jpg endpoint (v1, [D] p. 82) —
     read once, returned as-is with the content type the server reports;
  2. the `alertImage` path from the secured details (v1) — documented as "an
     (optional) path to a still image (jpg), used to save pictures for
     `lastBellEvents`" [D] p. 82;
  3. v2 and anything else: the **first frame of the MJPEG stream the entity can
     already open**, waited for with a bounded timeout and abandoned as
     "no image" when it does not arrive. [I] this is a rendering choice, not a
     Loxone claim; the check that would replace it with a documented endpoint is
     `LC-R.5a-7` (and library `LC-A.10-6`).
  * **There is no `/jpg/image.jpg` fallback** (E-86). It is another client's
    guess, it is not documented, and a silent fallback to an unproven path turns
    a "this camera has no still endpoint" answer into a request to a wrong host
    with real credentials. If a capture ever proves a snapshot path, it enters
    through the named builder in §2 with its live-check id — not as a second
    branch here.
  * A failed still is `None` from `async_camera_image` (Home Assistant shows
    "no image"); it is not an exception, not a repair issue, and not a log line
    per dashboard render.
* The doorbell snapshot for the *last visitor* picture is a separate entity
  (`image.md`); a camera's still image is "what does it show right now".

## 5. Attributes and features

Streaming and still-image capabilities are advertised as the platform's
features and views, not as attributes. Attributes are the eight shared ones
(`foundation.md` §8 — `uuid`, `device_type` with the frozen label
(`foundation.md` §9), `state_uuid`, `room`, `category`, and the lock trio),
plus `device_state`: the intercom's `deviceState` decoded through the library's
code table — 0 unknown, 1 ok, 2 rebooting, 3 initialising [D] p. 84, unknown
codes → `unknown`, never a guess (`LIB intercom`). This is a **code table**,
unlike the NFC reader's `deviceState`, which is a bitmap (`sensor.md` §6); the
two are not decoded by one helper. `deviceName` is a name, so it is not shown
as an identifier. Video settings (framerate/resolution pairs [D] p. 84–85) are
**not** attributes in 1.0: they change nothing about how this entity behaves,
and a lower-bandwidth mode is a Loxone Config question. **No URL, no host, no
user, no password, no serial, no IP.**

* **Two-way audio is not declared in 1.0.** Home Assistant 2026.11 lets a
  camera say it can receive audio — "Set the new `camera_entity_capabilities`
  property to a `CameraEntityCapabilities` instance with `two_way_audio` as
  `True`" — as a Labs preview feature, and the frontend only offers it when the
  entity declares it **and** "The camera streams over WebRTC, natively or
  through a WebRTC provider like go2rtc. Two-way audio is not available over
  HLS" (HTTPS required for the microphone) [D — HA
  contributors.home-assistant.io/blog/2026/10/24/camera-two-way-audio/]. This
  entity is a proxied MJPEG view with `STREAM` deliberately absent (§4), so
  declaring the capability today would advertise a path that does not exist and
  a microphone the browser will open against a stream that cannot carry audio
  back. `camera_entity_capabilities` therefore stays at its default
  (`two_way_audio` false). The optional follow-up in WP-B.22 may declare it,
  gated on `LC-I.I1-2` showing that the intercom actually receives audio over a
  stream Home Assistant uses — and only together with whatever WebRTC path that
  check proves; nothing is declared on the strength of "the intercom has a
  speaker", which is a Loxone claim this file does not have.

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| `securedDetails.videoInfo` shape and the placeholder substitution on real firmware | [D] + confirm | `LC-R.5a-7`, library `LC-A.10-6` (envelope) |
| v2 stream path on the device, and whether the request needs the intercom's own credentials | [X] | library `LC-A.10-6` (+ this repository's `LC-R.5a-7`) |
| Snapshot path for v2, and whether a first-MJPEG-frame still is acceptable bandwidth-wise | [I] | `LC-R.5a-7` |
| Whether the Miniserver forwards video on a `remoteConnect` URL (HTTPS mandatory) | [D] + confirm | `LC-R.5a-7` |
| Intercom outputs, doorbell and mute | [I]/[X] | `F#17` (**the intercom row**, open) |
| Whether an intercom can receive audio back over a stream Home Assistant uses (the gate for the two-way-audio capability, §5) | [I] | `LC-I.I1-2` |

## 7. Improvements

* **The feature exists.** Six upstream issues asked for an intercom camera; the
  previously installed integration shipped doorbell and buttons and stopped
  there.
* **Credentials are structurally invisible**, and their lifetime is the
  session's. There is no code path that puts `securedDetails` into an attribute,
  a log line, a stream URL or a cache that outlives a disconnect, rather than a
  redaction list that has to remember every place a URL could appear.
* **No stream credential leak**: no `stream_source`, so there is no surface
  where a credential-bearing URL could be handed onward.
* **Documented placeholders only.** `cloudDNS` and `remoteConnect` are replaced
  per the document; nothing is invented to make a URL "look right", and nothing
  undocumented is tried when a URL fails.
* **Trust-member devices work** (`trustAddress`), instead of silently pointing
  at the local Miniserver.
* **Honest availability**: no video source resolved → entity unavailable with a
  reason, not an entity that errors on every page load.
