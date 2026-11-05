# WP-B.22: camera and image platforms (intercom video and last bell picture)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.22-camera-image` off `main` |
| Depends on | WP-B.5, WP-A.10 (intercom model), WP-A.6 (encrypted `securedDetails` request, HTTP on the injected session) (merged), and library item **CG-F12-3** (`fetch_file(path)`, `MAX_FETCH_BYTES`, `file_fetch_url`) applied to `contract.md` and implemented on library `main`, plus library live check **`LC-F.12-5`** — until both land, the **image goal is blocked** (see below) |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5 |
| Size | M (≈ 2 days) |
| Owner | hardware: no intercom in the owner's house; live checks need a volunteer with an Intercom (v1) and an IntercomV2 |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.22 -b wp/B.22-camera-image main
cd ~/github/wt/ha-loxone-miniserver-B.22
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository:
`docs/rework/research/04-loxone-protocol-and-features.md` §2.6 (secured
details), §2.13 (Intercom, IntercomV2), §3.6, §5 M10, §6.1 (homebridge-loxone-proxy);
the *Structure File* v17 Intercom and IntercomV2 sections, cited **by page**
(WP-R §3).

## Goal

The most-requested missing feature (`camera.md` §1):

1. **camera** per `Intercom` / `IntercomV2` (`camera.md`):
   - v1: the URL comes from the encrypted `securedDetails.videoInfo`
     (`streamUrl`, `alertImage`, `user`, `pass`) fetched through the session;
     parsing is `parse_secured_details` and placeholder substitution is the
     library's `SecuredDetails.resolve_stream_url(parts)` (also
     `Intercom.resolve_stream_url(details, parts)`) fed with the session's
     parts — **no host template and no data-centre domain literal in the
     integration** (`camera.md` §2; `LC-F.12-5` records the adoption check).
   - v2: `stream_url_from_address` built from the `address` state (or
     `details.trustAddress` when set) — path and auth still `[X]`
     (library `LC-A.10-6`, `LC-R.5a-7`).
   - **No `CameraEntityFeature.STREAM` and no `stream_source`, ever**
     (`camera.md` §2/§4): the live view is a proxied MJPEG camera view
     (`async_aiohttp_proxy_web` on the injected session), so no
     credential-bearing URL ever leaves the integration. Still image in the
     documented order only, **no `/jpg/image.jpg` fallback** — an
     unresolvable source means no camera or `None`, never a guessed path
     requested with real credentials.
2. **image** per Intercom with stored bell images — existence decided by
   `Intercom.stores_bell_images` (the `lastBellEventImages` detail), entries
   parsed by `parse_last_bell_events`, newest stamp wins, bytes fetched
   through the library file read. **This goal is blocked**: the fetch needs
   library **CG-F12-3** (`fetch_file`, `MAX_FETCH_BYTES`, `file_fetch_url`)
   applied and implemented on library `main`, **and** library live check
   **`LC-F.12-5`**. Until both land, no hand-rolled `aiohttp` call against a
   Miniserver route (`AGENTS.md` rule 3) and no half-entity returning
   nothing: build and ship the camera half, report the image half as blocked
   with the gate references. When it unblocks: `image_last_updated` is the
   **observation time** (when this integration first saw the stamp — reload
   restarts freshness, and that is honest) and the raw `YYYYMMDDHHMMSS` stamp
   ships verbatim as the `last_bell_stamp` attribute; **no time zone is
   guessed** (`image.md` §2/§2a, `LC-R.5a-7`).
3. Credentials per `camera.md` §3: the parsed details **live and die with the
   session** — dropped on disconnect, re-fetched on the next `CONNECTED`,
   never cached beyond it; `user`/`pass` live only in memory on the entity —
   never an attribute, state, log line (including debug), event, diagnostics
   payload (the URL is redacted there too) or fixture; the outbound
   authorisation header carries them, never `user:pass@host` in a URL handed
   to the frontend; a 401 is surfaced once as a translated message.
4. Unavailable while the client is disconnected, the secured details have not
   arrived, or they could not be fetched — one translated-info log line
   naming which of the three (`camera.md` §3). Attribute: `device_state` (the
   intercom's `deviceState` through the library decode) on top of the shared
   set (`camera.md` §5).
5. No parity records (the previously installed integration had no camera or
   image platform); no pending file.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/camera.md` and `docs/spec/entities/image.md` — where the stream
  address comes from, availability and credentials, the still image, content handling.
- `docs/spec/entities/event.md` §4 for the doorbell alert that carries the image.
- `docs/spec/entities/foundation.md` — what every entity shares: identity and the hub
  device (§1), naming (§2), state fan-out and availability (§3), the command path (§4),
  locked controls (§5), units and formats (§6), the shared on/off decoder (§7),
  attributes (§8), the frozen `device_type` labels (§9).
- The library, read-only: `git -C ~/github/aioloxone show main:<path>` for
  `docs/contract.md` and the library's `docs/spec/` — what `aioloxone` exposes and
  promises, so the platform stays thin.
- `LIVE-CHECKS.md` — recorded results (`F#<n>`, `LC-<WP>-<n>`). A result is a fact; an
  `[I]` rule waits for its row.
- Home Assistant's own developer documentation, and `AGENTS.md`'s deprecation calendar
  for which API is current.
- The Loxone documents — *Structure File* v17 and *Communicating with the Miniserver*
  v16, cited by page — and the research copies in this repository
  (`docs/rework/research/01…09`) for the Home Assistant findings. Where a research copy
  cites another project's files, read that as provenance only: the spec owns the
  behaviour.
- Test cases come from the spec's rules, its "Needs evidence" rows and the live-check
  rows this package owns — never from another project's test suite.

Where the spec marks a shape **frozen (takeover)** — unique ids, device identifiers,
legacy names — reproduce it byte for byte. Where it leaves naming, icons or
enabled-by-default free, improve it and say so in the report.
### Code from earlier WPs

`aioloxone.controls.intercom` (`Intercom`, `IntercomV2`,
`Intercom.stores_bell_images`, `parse_secured_details` / `SecuredDetails`
with `resolve_stream_url`, `stream_url_from_address`,
`parse_last_bell_events`, A.10); the session's encrypted
`jdev/sps/io/{uuid}/securedDetails` request and (once CG-F12-3 lands)
`fetch_file` (A.6); B.5's registry, entity and devices.

## Deliverables

- `custom_components/loxone_miniserver/camera.py`: `SCHEMAS`,
  `LoxoneIntercomCamera(LoxoneEntity, Camera)`; `PARALLEL_UPDATES = 0`
  (read-only platform value — `foundation.md` §3).
- `custom_components/loxone_miniserver/image.py`: `SCHEMAS`,
  `LoxoneLastBellImage(LoxoneEntity, ImageEntity)`; `PARALLEL_UPDATES = 0`
  (`foundation.md` §3) — built only when the CG-F12-3/`LC-F.12-5` gate has
  landed; otherwise the module keeps B.5's stub and the report says so.
- Unique ids `<uuidAction>-camera` and `<uuidAction>-last-visitor`
  (`storage-layout.md` §3) — **pre-registered by B.5; no `unique_ids.py`
  edit**.
- `strings/en/camera.json`, `strings/en/image.json` (`last_visitor`),
  `icons/image.json` if needed.
- Test transport: serve the MJPEG frames and the `camimage/...` route with
  **`harness.fake.add_handler`** (library testing.md §8.4, "pending gate")
  in your test module — do not duplicate a second fake, and never contact a real
  camera.
- `tests/platforms/test_camera.py`, `tests/platforms/test_image.py` + snapshots.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `securedDetails` must be requested encrypted; carries `videoInfo.streamUrl/alertImage/user/pass` | D | `camera.md` §2 | `parse_secured_details` (A.10) / session (A.6) | – |
| `cloudDNS` / `remoteConnect` placeholder substitution — library-side, session parts in | D | `camera.md` §2 | `SecuredDetails.resolve_stream_url(parts)` | `LC-I.B22-1` (volunteer, v1: stream plays, snapshot loads) |
| v1 stream auth: Miniserver basic auth vs `videoInfo.user/pass` | I / X | `camera.md` §3/§6 | authorisation header on the injected session | part of `LC-I.B22-1` |
| v2 stream path and its auth | X | `camera.md` §2 | `stream_url_from_address(address)` | `LC-I.B22-2` (volunteer, IntercomV2; also whether JWT permission 0 is needed) |
| `camimage/<uuidAction>/<timestamp>` for bell pictures; existence via `Intercom.stores_bell_images` | D | `image.md` §2 | `parse_last_bell_events`; `fetch_file` (CG-F12-3) | `LC-I.B22-3`, `LC-F.12-5` |
| `lastBellEvents` `YYYYMMDDHHMMSS|…`; the stamp names no zone → observation-time `image_last_updated` + verbatim `last_bell_stamp` attribute | D (format) / I (zone) | `image.md` §2/§2a | `parse_last_bell_events` (A.10) | `LC-R.5a-7` |

## Tests (real `hass` + fake Miniserver)

- v1 overlay control (`tests/fixtures/controls/B.22.json`) with
  `securedDetails` served by the fake: camera created on the intercom's
  device; the library substitution applied; the MJPEG proxy
  returns the fake's frames through `hass_client` on
  `/api/camera_proxy_stream/<entity_id>`; `camera.async_get_image`
  returns a JPEG; `stream_source` stays `None` and `STREAM` is not in the
  features.
- v2: camera unavailable until `address` arrives, then streams from
  `stream_url_from_address(address)`.
- Credentials dropped on a disconnect (the entity goes unavailable and the
  re-fetch on reconnect is observed); nothing credential-shaped in states,
  attributes, caplog (DEBUG) or the diagnostics output of the entry; an
  unknown still path is never requested (no fallback).
- Image (once the gate has landed; else the blocked note): push
  `lastBellEvents` → `image_last_updated` becomes the observation time,
  `last_bell_stamp` carries the raw stamp verbatim, the image is fetched
  through the file read; a reconnect does not refetch an unchanged image;
  a 404 keeps the previous image silently.
- `snapshot_platform` for each platform.
- **Non-vacuity proof:** advertise `STREAM` with a credential-bearing
  `stream_source`; fall back to `/jpg/image.jpg`; keep credentials past a
  disconnect; convert the bell stamp with a guessed zone instead of the
  observation time. Each must fail a named test.

## Documentation

`CHANGELOG.md` (intercom camera and last-visitor image); `LIVE-CHECKS.md`
`LC-I.B22-1`…`3`; `docs/integration.md` intercom section (append rule: your
own section only — what works, what needs a volunteer to confirm).

## Out of scope

Two-way audio and SIP (`audioInfo`), WebRTC/go2rtc, video settings
commands, IntercomV2 answers (`playTts`, B.17), the doorbell event (B.16),
buttons (B.15), mute switch (B.14), non-intercom cameras.

**Optional follow-up (never required scope for this WP):** since 2026.11 a
camera may declare two-way audio —
"`_attr_camera_entity_capabilities = CameraEntityCapabilities(two_way_audio=…)"
— and the frontend offers it only when the entity declares it **and** the
stream is WebRTC and the user enabled the Labs preview, over HTTPS
[D — HA contributors.home-assistant.io/blog/2026/10/24/camera-two-way-audio/].
This WP ships the default (`two_way_audio` false) and says nothing more.
Open the follow-up **only** if `LC-I.I1-2` (filed, `LIVE-CHECKS.md`) shows the
intercom receiving audio back over a stream Home Assistant actually uses, and
only together with that WebRTC path — declaring the capability on a proxied
MJPEG view is a false advertisement of a microphone (`camera.md` §5). If you do
open it, it is its own commit series with its own live-check id in the subject
line of the report section, not a side effect of the camera work.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish, open PRs or issues, or comment on GitHub.
  Never contact the Miniserver or the owner's Home Assistant; never call
  `mcp__loxone__*` tools. Do not contact any real camera.
- Use HA's shared aiohttp session (inject-websession); no new dependency.
- Conventional commits (`feat(camera): …`, `feat(image): …`); no AI attribution trailers
  (`AGENTS.md` rule 11).
  No `Signed-off-by`.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

## Report

README §4.8, plus: whether the image goal was built or reported blocked
(and the CG-F12-3 / `LC-F.12-5` state when you ran), the volunteer
checklist for `LC-I.B22-1`…`3` written so a non-developer can run it, and
which v1 auth variant you implemented.
