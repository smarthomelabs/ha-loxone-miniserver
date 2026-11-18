# WP-B.22: camera + image platforms — report

Branch `wp/B.22-camera-image`. The camera half ships; the image half is
**reported blocked** (§5). One blocking library defect was found and, on the
owner's explicit go (§5), fixed in `aioloxone` — the owner merged it into
library `main` (`b7215eb`), so `scripts/check-aioloxone-ref.sh` passes with
no override. Review round 1 is answered by the seven commits listed in §1
and evidenced in §7.

## 1. What changed and the commits

`aioloxone` (defect found here, fixed on branch
`fix/secured-details-read-only-mapping` commit `05e6f45`, merged by the owner
into `main` as `b7215eb` with one extra section-reader test `e9896a5`,
4 files, +42/−2):

- `src/aioloxone/controls/intercom.py` — `parse_secured_details` (and the
  section reader it calls) accept any `Mapping`, not just a plain `dict`.
  `session.secured_details()` answers `MappingProxyType(dict(value))`
  (`session.py:731`), so the documented composition raised `not_an_object` on
  **every** real reply.
- `tests/controls/test_intercom.py` — unit test feeding the session's
  read-only mapping shape straight to the parser.
- `tests/transport/test_session.py` — end-to-end test composing
  `client.secured_details(uuid)` into `parse_secured_details` over the fake.
- `CHANGELOG.md` — Fixed entry.

ha-loxone-miniserver (`git log --oneline main..HEAD`):

```
ec18ce7 test(camera): scan every logger for credential-shaped leaks
c633893 docs(camera): tag the address-parts mapping as an assumption
b120847 test(camera): make the reason and 401 guards observable
12f82de fix(camera): use the trust address for trust-member intercoms
a273af3 fix(camera): read the whole still body up to the cap
2d951cc test(camera): give the camera fixture unused state uuids
4b7d0c8 docs(live-checks): fix the WP-B.22 entries against their real sources
4e706cc tests: cover the camera's no-image and unresolvable-source paths
99a9b52 docs: document the camera, block the image half, file WP-B.22 checks
257f20d tests: cover the intercom camera platform
86a8a8e camera: add intercom cameras for both generations
```

The bottom four are round 1 (their round-1 subjects `camera:`/`tests:`/`docs:`
stand, per review NIT 15's own advice against history churn);
`4b7d0c8`…`ec18ce7` answer review round 1 — fix items, commits and proofs in
§7, and every round-2 commit follows `type(scope):` like `main`.

One line per file:

- `custom_components/loxone_miniserver/camera.py` — the platform: two
  `SCHEMAS` rows (`Intercom`, and `IntercomV2` behind the predicate
  `_advertises_video_source`), the helpers `stream_address_parts` /
  `trust_address` / `resolved_stream_url` / `_async_first_frame` /
  `intercom_camera_attributes`, the one entity class (proxied MJPEG, §4
  still order, details that live and die with the session, 401 surfaced
  once per connection, `device_state` attribute).
- `strings/en/camera.json` (+ regenerated `strings.json`, `translations/en.json`)
  — the `camera.camera` name "Camera"; no icon (`icons.json` untouched: no
  icon for cameras, per the no-icons rule).
- `tests/fixtures/controls/B.22.json` — v1 `Intercom`, v2 `IntercomV2`
  (address + deviceState), an address-less v2 with an empty `trustAddress`
  (§1: no camera), and two trust-member v2s (§2: details `trustAddress`,
  one with and one without an address stream).
- `tests/platforms/test_camera.py` + `tests/platforms/snapshots/test_camera.ambr`
  — 35 tests and the entity snapshots.
- `tests/registry/test_registry.py`, `tests/registry/dummy.py` — camera joined
  the production-schemas contract and the dummy house (media_player pattern).
- `docs/integration.md` — camera row written, image row states the block.
- `LIVE-CHECKS.md` — `## WP-B.22 — camera and image` with `LC-B.22-1..3`.
- `CHANGELOG.md` — Added (platform, blocked image) and Changed (library
  dependency) entries.

## 2. Verification

All commands on the final tree (`ec18ce7`, round 2); every line copied from
the run that produced it. Only this report was added afterwards. Round 1's
numbers stood on `4e706cc` and are superseded here; §7 maps what changed.

* `uv run --frozen pytest -q`:

  ```
  450 snapshots passed.
  1169 passed, 11 skipped, 7 warnings in 179.68s (0:02:59)
  ```

* Module alone: `uv run --frozen pytest tests/platforms/test_camera.py -q`
  — `35 passed, 5 warnings in 8.20s` (the 5 warnings are HA core's own, none
  from this platform).
* `uv run --frozen python scripts/check_coverage.py`:

  ```
     92.99    264/279  custom_components/loxone_miniserver/camera.py
  per-module gate: gated off (quality_scale rule test-coverage is not done; WP-B.30 flips it)
  Coverage gate passed for 46 modules.
  ```

  The 15 uncovered lines, stated exactly (round 1's paragraph claimed more
  than was true; the review was right): the stale-session drops in
  `_async_fetch_details` (461, 467: the fake cannot replace the session
  mid-flight or land a reply after the disconnect), the in-flight dedupe of
  `_schedule_fetch` (438: no second fetch races the first on the fake's
  synchronous reply), the empty-object branch (470: the session's own check
  rejects a no-object answer with `the securedDetails answer carries no
  object` before any `None` can reach the parser), the `LoxoneError`-from-
  `stream_address_parts` line (476-477: needs a session without a resolved
  target, which the fake never exposes), the still-body read error after
  headers (559-560: the fake app answers whole or refuses at request time;
  an aborted mid-body response is not produced), the first-frame loop's EOF
  break and no-SOI continue (252, 256: the stream routes either deliver a
  whole frame or hold open), the surviving-placeholder-word guard (205: the
  library substitutes an unfilled placeholder to the **empty string** — the
  URL comes back `http:///…` and the host check, not the word check, refuses
  it, so the belt stays unsprung by design), the relative-`alertImage`-with-
  no-host guard (577: unreachable through `async_camera_image`, because a v1
  without a stream URL has no source and returns earlier — defensive), and
  the alert-path 401 branch (589-590: one app, one pair — a device that
  accepts the pair for the stream cannot refuse it on its own alert path).
  Line 412 is an untested path, not a tracer artifact (corrected at merge,
  review round 2 N2): it is `self._schedule_fetch()` in `async_added_to_hass`,
  the details read for a camera added to an entry that is already connected,
  and no test adds a camera to a connected entry.
* `uv run --frozen python scripts/build_strings.py --check` —
  `generated translations and icons are up to date`;
  `uv run --frozen python scripts/gen_entity_names.py --check` —
  `entity_names.json is up to date` (no camera/image rules exist to add:
  `entity_names.json` carries no parity records for these domains and none
  must be invented).
* `uv run --frozen ruff check .` — `All checks passed!`;
  `uv run --frozen ruff format --check .` — `114 files already formatted`;
  `uv run --frozen mypy` — `Success: no issues found in 115 source files`.
* `uv run --frozen prek run --all-files` — all hooks `Passed` (fast pytest
  subset included; also passed inside every commit hook above).
* `bash scripts/check-aioloxone-ref.sh --path ../aioloxone` —
  `OK: aioloxone resolves to …/wt/B.22/aioloxone at b7215eb… ==
  …/aioloxone@main`. The override story is gone: the owner merged the
  library fix into `main`, so the gate is green with no
  `AIOLOXONE_EXPECTED_REF` (never set in this round).
* Floor row (`PYTHONPATH=../aioloxone/src:.
  ~/Library/Caches/pyloxone/pytest-ha202611 -q`, the pinned Home Assistant
  2026.11.0 — also the `hacs.json` floor; the 2026.9 row stays
  **skipped: below floor**, `hacs.json` requires 2026.11.0):

  ```
  450 snapshots passed.
  1169 passed, 11 skipped, 8 warnings in 182.79s (0:03:02)
  ```
* `uv sync --frozen` — `Checked 135 packages`, `uv.lock` untouched (J-3 rule:
  every `uv` call carries `--frozen`).
* aioloxone: **read-only this round** — not edited, not run from here. The
  owner merged the round-1 fix into library `main` (`b7215eb` + `e9896a5`);
  bumping the `aioloxone==0.0.1` pin to a release carrying it remains an
  owner action.
* Snapshot review (`tests/platforms/snapshots/test_camera.ambr`): eight
  snapshots — registry entry and state of all four cameras (v1, Gate v2,
  the two trust-member v2s). Registry: `domain: camera`, `unique_id:
  <uuidAction>-camera`, `translation_key: camera`, `has_entity_name: True`,
  `supported_features: 0`, devices are the intercoms' own. States: v1 `idle`
  with `locked/uuid/device_type/category/room`; Gate adds `device_state:
  ok` and the `state_uuid` of its address stream; the Trust camera shows
  `idle` from its details alone (Annex likewise, no `state_uuid` — it has no
  address stream). **No** URL, address, host, port or credential anywhere,
  the trust address included; HA's `access_token` is pinned to `'0'` (the
  token generator is HA core's `SystemRandom`; the test pins it to a
  constant — an early version used `Random(0)` and gitleaks correctly
  refused the high-entropy hex, which is why the constant exists).

## 3. Non-vacuity evidence

Library (`aioloxone`): both new tests were run against the **unfixed** parser
first and failed with `LoxoneProtocolError: secured details reply is not a
JSON object`; after the one-line fix: `115 passed` across the two touched
files, full suite green (numbers in §2).

Integration — `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`, each
defect patch a production-code diff re-introducing the card's or a discovered
defect, run against the committed tree (`ALLOW_DIRTY=1` not needed). Every
line is script output:

```
Non-vacuous: test_no_stream_feature_and_no_stream_source_ever fails with d1-stream-and-source.patch applied (1 failed, 5 warnings in 0.29s), passes without it (1 passed, 5 warnings in 0.22s).
Non-vacuous: test_an_unreachable_still_never_invents_a_path fails with d2-image-jpg-fallback.patch applied (1 failed, 5 warnings in 0.30s), passes without it (1 passed, 5 warnings in 0.21s).
Non-vacuous: test_the_details_are_dropped_on_a_disconnect_and_refetched fails with d3-credentials-kept.patch applied (1 failed, 5 warnings in 0.50s), passes without it (1 passed, 5 warnings in 0.88s).
Non-vacuous: test_the_first_frame_is_reassembled_across_reads fails with d4b-no-buffer.patch applied (1 failed, 5 warnings in 0.80s), passes without it (1 passed, 5 warnings in 0.35s).
Non-vacuous: test_a_rejected_credential_is_surfaced_once fails with d5-warn-per-retry.patch applied (1 failed, 5 warnings in 0.30s), passes without it (1 passed, 5 warnings in 0.27s).
Non-vacuous: test_the_availability_reason_is_named_once fails with d6-reason-every-time.patch applied (1 failed, 5 warnings in 0.41s), passes without it (1 passed, 5 warnings in 0.24s).
Non-vacuous: test_a_dropped_alert_falls_back_to_the_first_frame fails with d7-alert-keeps-error-body.patch applied (1 failed, 5 warnings in 0.28s), passes without it (1 passed, 5 warnings in 0.27s).
Non-vacuous: test_a_camera_without_a_source_serves_nothing fails with d8-numeric-address-is-a-source.patch applied (1 failed, 5 warnings in 0.25s), passes without it (1 passed, 5 warnings in 0.22s).
Non-vacuous: test_an_unresolved_placeholder_names_the_camera_unavailable fails with d9-placeholder-url-accepted.patch applied (1 failed, 5 warnings in 5.48s), passes without it (1 passed, 5 warnings in 0.29s).
Non-vacuous: test_an_unreachable_video_device_is_simply_no_image fails with d10-unreachable-raises.patch applied (1 failed, 5 warnings in 0.48s), passes without it (1 passed, 5 warnings in 0.22s).
Non-vacuous: test_a_placeholder_alert_image_is_never_requested fails with d11-alert-failure-fatal.patch applied (1 failed, 5 warnings in 0.33s), passes without it (1 passed, 5 warnings in 0.50s).
Non-vacuous: test_an_unreachable_alert_image_falls_back_like_a_refusal fails with d11-alert-failure-fatal.patch applied (1 failed, 5 warnings in 0.32s), passes without it (1 passed, 5 warnings in 0.20s).
```

Defects: **d1** advertise `CameraEntityFeature.STREAM` + a `stream_source`
returning the private URL (the card's defect); **d2** `/jpg/image.jpg`
fallback after a refused still; **d3** keep the details/credentials across a
disconnect (the card's defect); **d4b** first-frame reader that overwrites
its buffer instead of accumulating (a frame split across reads is lost);
**d5** 401 warning per retry instead of once; **d6** re-log the availability
reason on every state change; **d7** a failed `alertImage` fetch served as if
it were the image (error body becomes the still); **d8** a numeric/empty v2
address treated as a source; **d9** an unresolved-placeholder stream URL
accepted as a source; **d10** an unreachable device raising instead of silent
*no image*; **d11** a failed alert aborting the whole still (no step 3).

Three of the first-pass proofs came back **VACUOUS and the tests were
strengthened, not the excuses**: (a) d2 initially passed — the fake app's
ledger only recorded *routed* requests, so the guessed `/jpg/image.jpg`
404'd invisibly; the app gained a middleware that records every request,
routed or not, which is what makes the "never requested" assertions real.
(b) d4 as first written (`read(n)` instead of `readany`) is a **non-defect**
for the *first-frame* reader: `read(n)` returns available data too, and that
reader accumulates — the true defect there (losing the buffer) is d4b. The
same non-defect reasoning did **not** hold for `_read_capped`, which read
`read(n)` once and served the first chunk of a large JPEG as the whole still:
that is review finding 1, fixed in round 2 (§7 item 1). (c) d6 initially
passed because the assertions ran before the pushed state had crossed the
socket. The round-1 fix (waiting on the session snapshot) was **itself
vacuous** — the fixture seeds `deviceState`, so "is not None" held before the
push (review finding 6); round 2 waits for each pushed sentinel value on the
entity's own stored values, so the count is ordered by delivery
(`b120847`), and d6 still fails the test (§7 item 4).

## 4. Evidence and live checks

* [D] — `IntercomV2` carries the `address`/`deviceState` streams and only it
  does (Structure File p. 84); `videoInfo.streamUrl/alertImage/user/pass` via
  `securedDetails` (p. 82, "moved to securedDetails in Version 8.1", plain
  `details.videoInfo` an empty object for legacy reasons); the still order and
  the stream-as-jpg v1 answer per `camera.md` §4; the library builds both URL
  shapes (`resolve_stream_url`, `stream_url_from_address`) — no URL is
  assembled in this repository.
* [I] — the `alertImage` relative path resolved onto the resolved stream URL;
  the first-frame still as the v1 fallback rendering; the whole v1
  credential-transport question and v2 unsigned readability; and the
  session-target → `StreamAddressParts` mapping — per the integrator's
  ruling of 2026-11-18 the mapping stays as implemented (a local dial by IP
  address feeds `cloudDNS`, a cloud pass that adopted the DynDNS host feeds
  `remoteConnect`, anything else feeds nothing) but it is an assumption, not
  [D], and `LC-B.22-1` now asks the volunteer to record the connection kind
  Home Assistant used against whether the stream resolved. All tagged and
  gated behind live checks.
* Live checks filed (`LIVE-CHECKS.md`, `## WP-B.22 — camera and image`):
  `LC-B.22-1` (v1 stream fetch, credential transport, `alertImage` capture —
  rewritten in round 2: p. 82 quoted verbatim, the `alertImage` fetched the
  way `camera.py` joins it — onto the resolved stream URL's host — and the
  connection-kind read-back), `LC-B.22-2` (v2 address-derived stream
  unsigned; round 2: disable the config entry, not restart HA),
  `LC-B.22-3` (doorbell snapshot — **filed blocked** on `CG-F12-3` and
  `LC-F.12-5`; round 2 rewrote it from `image.md` §2–§3 and quoted
  `LC-F.12-5`'s real title, "Do device file routes answer an authenticated
  HTTP GET with the token form?" — the round-1 entry's push-bytes fallback
  and `§doorbell image` citation do not exist in `image.md`). The card's
  spelling `LC-I.B22-<n>` is replaced per README §4.5 (`LC-<WP>-<n>`); the
  section says so, and pre-existing `LC-R.5a-7` ("camera: intercom — the
  snapshot URL and the doorbell alert image", open) is cited there as answered
  jointly by `LC-B.22-1` and `LC-B.22-3`.
* **v1 auth variant implemented**: the `videoInfo.user`/`pass` pair is sent
  as an outbound `Authorization: Basic` header on the camera's own requests
  (`aiohttp.encode_basic_auth`, built per request — never Miniserver
  credentials, never embedded in a URL, never stored, never logged). Which
  variant a real intercom wants is exactly `LC-B.22-1`.
* **Volunteer checklists** (non-developer wording lives in the LIVE-CHECKS
  entries themselves): `LC-B.22-1` — open the Loxone config software, note
  the intercom's `streamUrl`/`alertImage` spellings (redact public hosts),
  curl the stream URL with and without the pair, fetch the `alertImage`
  joined onto the stream URL's host as the code does, watch the dashboard
  camera card and the camera's one info line, and record which connection
  kind Home Assistant used; `LC-B.22-2` — with the config entry disabled,
  curl `http://<address>/mjpg/video.mjpg` once from the LAN and open the v2
  camera's live view; `LC-B.22-3` — do not run yet, it is blocked until the
  library ships the fetch.

## 5. Deviations, owner items and blocked halves

* **Image half: reported blocked, not built** (the card's rule for this
  case). `image.py` keeps B.5's stub. The gate is now half open on the
  pinned library (main `b7215eb`): `docs/contract.md` *documents*
  `fetch_file(path)` (the CG-F12-3 text landed with the CG-G10-11 ruling),
  but the tree ships no public `fetch_file` and no `file_fetch_url` — only
  the private `_fetch_file` for the structure file and the transport knob
  `transport/tuning.py::MAX_FETCH_BYTES` — and the library's `LC-F.12-5`
  ("Do device file routes answer an authenticated HTTP GET with the token
  form?") is still `Result: open`. Both halves must land before the image
  half ships; no hand-rolled Miniserver HTTP fetch was written.
* **Blocking library defect found, fixed on a branch and merged by the
  owner**: `parse_secured_details` refused the `MappingProxyType` that
  `session.secured_details()` returns (intercom.py `isinstance(payload,
  dict)` vs session.py:731), so no consumer could parse a real reply. This
  incompatibility was **not recorded anywhere in the library** (no gate
  item, no issue; grepped) — its own tests never composed the pair and the
  fake's default answer `"0"` parses to `None`. The owner chose "Orchestrator,
  go ahead and patch it" when asked; the fix and its regression tests are on
  library `main` (`b7215eb`, with `e9896a5`), the integration carries **no
  cast or workaround**, and `bash scripts/check-aioloxone-ref.sh` passes
  with **no override** (round 1's `AIOLOXONE_EXPECTED_REF` story is
  retired; the pin bump to a released version stays an owner action).
* **Card's pending gate about the fake, resolved with a deviation**: the kit's
  `add_handler` answers are 200 LL-text values only — it cannot carry an
  MJPEG body, a 401, an image content type or an open stream. The video
  device is therefore a plain local `aiohttp` app inside the test module
  (its own port via the socket-guard-aware fixture), which also made the
  negative assertions provable (a request ledger for every path, routed or
  not). The Miniserver side stays the library fake throughout.
* **`camera.md` §1 vs §3 reconciled** (updated in round 2 for `trustAddress`):
  an `IntercomV2` with **neither** the `address` stream **nor** a
  non-empty `details.trustAddress` gets no camera at all (registry predicate
  `_advertises_video_source`) — §3's "unavailable until an address arrives"
  is read as governing v2 blocks that *have* a source of their own (a seeded
  numeric `0.0` = unavailable, proven); a block with neither has no source of
  any kind and building a never-usable entity would be a permanently grey
  card. §1's "the reason is written to the log once at setup" ("No camera
  for an intercom whose video source cannot be resolved (see §3) — an entity
  that always errors is worse than no entity, and the reason is written to
  the log once at setup") is implemented for every camera that **is** built:
  its availability line names the reason at setup and on every change of it
  (`test_the_availability_reason_is_named_once`). For a block that builds no
  entity the camera module has no once-at-setup hook: the predicate is
  evaluated by the generic planning (which asks it more than once per setup,
  the plan pass and the unmatched pass), so a predicate that logged would
  name the skip several times over; the skip is therefore recorded here and
  in the row's docstring instead, and the address-less fixture (`…e921`,
  whose only `trustAddress` is empty) proves the registry holds no
  `-camera` id for it. A trust-member v2 gets its camera from the details
  alone — even with no `address` stream (fixtures `…e927`/`…e938`).
* **Out-of-scope findings (reported, not diffed)**:
  (a) the library exposes no `trustAddress` accessor although camera.md names
  it — round 2 reads the detail through the integration's named
  `trust_address()` helper, and the accessor itself remains the library's
  (filed for its docs sweep); (b) this repository has **no `diagnostics.py`
  module** yet (diagnostics live elsewhere pending their WP), so the card's
  "camera adds nothing to diagnostics" check was not applicable — verified
  instead that no camera attribute, event or log line carries a URL, host,
  port or credential (`test_nothing_credential_shaped_leaves_the_entity`);
  (c) `entity_names.json` and `gen_entity_names.py` have no camera/image
  rules and **no** parity records were added (nothing to keep verbatim: these
  entities never existed under this domain); (d) aiohttp 3.14.5 deprecates
  `BasicAuth`/`auth=` — the platform already uses the prescribed header form
  (`aiohttp.encode_basic_auth`), a finding worth passing to the library's
  http lanes; (e) the ref-gate meta-tests
  (`tests/test_check_aioloxone_ref.py`) do not scrub `AIOLOXONE_EXPECTED_REF`
  from the environment although they scrub `GIT_*`, so an exported override
  breaks them — one-line fix left for whoever owns that test (moot now: the
  override is retired, nothing sets it);
  (f) `transport.cloud.dyndns_hostname(ip, serial, cloud_domain)` is
  uncallable from any consumer: `MiniserverSession.target.serial` is always
  `None` (`session.py:777` builds `Target(..., serial=None, ...)`), so the
  library's own `remoteConnect` rule (`spec/controls/intercom.md`:
  `dyndns_hostname(ip, serial, cloud_domain)`) cannot be honoured from
  outside. That is why the connection-kind → parts mapping — an [I] — lives
  in `camera.py` at all; **the right home is a library-provided parts
  builder** (AGENTS.md rule 3), so the integration stops owning transport
  assumptions. Filed, library untouched this round.
* **Log lines are English** (against camera.md §3's "translated-info log
  line" and the card's "surfaced once as a translated message"): Home
  Assistant has no translated log text, so the availability reasons and the
  401 surfacing are English info/warning lines. A repair issue or a
  translated exception would be the literal reading; the entity has no
  user-triggered failure path to translate, and the docs say "one log line
  naming which condition holds" — not a translated one.
* **The stream and still URLs are the intercom's own endpoints, not
  Miniserver routes**: `streamUrl`/`alertImage`/`address` name the video
  device's HTTP server (its MJPEG path, its jpg answer, its alert path),
  fetched with the `videoInfo` pair over Home Assistant's shared session.
  The one case whose host *is* the Miniserver's is the `remoteConnect`
  placeholder, which by the document (p. 82) names the Miniserver's cloud
  entry point — and even that request goes to the video path the details
  carry, never to a Miniserver file route. No hand-rolled Miniserver HTTP
  fetch exists anywhere in this package (rule 3).
* **Known limits recorded, not fixed** (review NITs 12–13): the entity's
  `content_type` stays the base's `image/jpeg` although §4 step 1 speaks of
  "the content type the server reports" — harmless for the only documented
  still (jpg) and the bytes are served exactly as fetched; and the MJPEG
  connection stays open while `alertImage` is fetched (some intercoms limit
  concurrent viewers) with the step-3 frame possibly coming from a stream
  that buffered up to the frame timeout — closing and reopening would
  change the documented order's wire shape and waits on `LC-B.22-1` first.

## 6. Notes for dependent packages

* **Image (when `CG-F12-3` lands)**: `LC-B.22-3` is written; the camera's
  ledger-app pattern and `camera.md` §4 order map 1:1 onto `image.md`.
* **B.26 (unmatched controls)**: an `IntercomV2` with neither an `address`
  stream nor a non-empty `details.trustAddress` builds no camera but is
  still *matched* by the registry (its doorbell/mute rows come from other
  platforms) — it must not surface as unmatched. Every trust-member v2
  builds its camera from the details alone, address stream or not.
* **Takeover (C.x)**: new domain, no legacy `loxone` camera entities existed,
  so nothing to adopt; `<uuidAction>-camera` is pre-registered from B.5 and
  unchanged (rule 8 respected: no unique_id format was invented here).
* **Volunteers**: any house with an `Intercom` (v1) or an `IntercomV2` that
  reports `address` answers `LC-B.22-1`/`LC-B.22-2` in one sitting; the
  owner's house has no intercom, so the platform's §4 live behaviour is
  otherwise unproven on hardware — dashboard screenshots from a volunteer
  would close both entries. `LC-B.22-1` now also asks which connection kind
  Home Assistant used (LAN IP, hostname, CloudDNS, Remote Connect), which is
  the answer finding 2 of the review needs before the parts mapping can
  become [O] or move into the library.

## 7. Review round 2

Round-1 findings answered one by one. Every code/test item first had its
test run against the unfixed tree; the real failing line is pasted below,
and `prove_nonvacuous.sh` lines are verbatim script output.

| Item (review) | Change | Commit | Failing line |
|---|---|---|---|
| 1 HIGH `_read_capped` truncated stills | loop `readany` to EOF, refuse the moment the cap is crossed; whole-body, cap and empty guards tested | `a273af3` | `E AssertionError: assert b'\xff\xd8xxx...xxxxxxxxxxxxx' == b'\xff\xd8xxx...xxxxx\xff\xd9'` (2 MB chunk-served still, pre-fix) |
| 2 HIGH mapping guessed but tagged [D] | docstring retagged [I] with the ruling's mapping and the intercom-URL statement; CHANGELOG/docs drop "never guessed", name the two resolvable kinds, match the five reasons, say `image/*`; LC-B.22-1 read-back in `4b7d0c8` | `c633893` | docs only |
| 3 MEDIUM `trustAddress` ignored | named helper `trust_address()` (non-empty string only), outranks the `address` state, predicate admits a trust-only v2; fixtures `…e927`/`…e938`, snapshot gains both cameras | `12f82de` | `E AttributeError: module 'custom_components.loxone_miniserver.camera' has no attribute 'trust_address'` and `E AssertionError: assert None is not None` (`…e938-camera`), pre-fix |
| 4 MEDIUM vacuous wait, untested guards | sentinel waits on each pushed value (sleep dropped); refused-details read names the fetch-failure reason (m4); 401 re-arms per connection (m5) | `b120847` | proofs below |
| 5 MEDIUM LC-B.22-3 misdescribed | rewritten from `image.md` §2–§3; LC-F.12-5's real title quoted; push-bytes fallback and `§doorbell image` citation removed (neither exists); LC-B.22-2 now disables the entry, not restarts HA | `4b7d0c8` | docs only |
| 6 MEDIUM LC-B.22-1 wrong join, misquote | `alertImage` fetched as the code joins it (onto the resolved stream URL's host); p. 82 verbatim "either a mjpg stream or jpg images"; read-back via the camera's own info line and the connection-kind record | `4b7d0c8` | docs only |
| 7 LOW list | fixture uuid collision fixed (`2d951cc`); credential scan widened to every logger (`ec18ce7`); reason list and `image/*` in the docs (`c633893`); English-log-line statement, §1 reading, intercom-URL claim and known limits recorded in §5 | `2d951cc` `ec18ce7` | proofs below |

Non-vacuity proofs (final tree, script output):

```
Non-vacuous: tests/platforms/test_camera.py::test_a_still_past_the_cap_gives_no_image fails with m6-cap-removed.patch applied (1 failed, 5 warnings in 0.42s), passes without it (1 passed, 5 warnings in 0.34s).
Non-vacuous: tests/platforms/test_camera.py::test_a_refused_details_read_names_the_fetch_failure fails with m4-fetch-failed-off.patch applied (1 failed, 5 warnings in 5.46s), passes without it (1 passed, 5 warnings in 0.26s).
Non-vacuous: tests/platforms/test_camera.py::test_the_rejected_credential_is_surfaced_again_after_a_reconnect fails with m5-no-rearm.patch applied (1 failed, 5 warnings in 1.27s), passes without it (1 passed, 5 warnings in 1.15s).
Non-vacuous: tests/platforms/test_camera.py::test_the_availability_reason_is_named_once fails with d6-reason-every-time.patch applied (1 failed, 5 warnings in 0.34s), passes without it (1 passed, 5 warnings in 0.23s).
```

The credential scan bites too: a probe that logged the encoded pair made
`test_nothing_credential_shaped_leaves_the_entity` fail with
`E AssertionError: Basic <the synthetic pair, base64>`; the probe was reverted.
Round 1's §3(b) "non-defect" note about `read(n)` was scoped honestly in
§3(c): it holds for the accumulating first-frame reader, not for the
single `read` of `_read_capped` that finding 1 hit.

## Integrator fixes at merge (review round 2, ~/github/wt/B.22/B.22-review-r2.md)

| Finding | Change | Proof |
|---|---|---|
| N1 (trust-precedence test vacuous) | the test waits for the pushed `address` to land on the entity before it reads the still | with the precedence swapped (address before trustAddress): `AssertionError: assert None == b'\xff\xd8synthetic-intercom-frame-one\xff\xd9'` |
| N2 | §2's "tracer artifact" corrected: line 412 is `_schedule_fetch()` for a camera added to a connected entry, untested | docs only |
| N3 | CHANGELOG, docs/integration.md and LC-B.22-1 say *plain-HTTP* IP dial (an HTTPS IP dial is rewritten to the DynDNS host by the library); the volunteer records HTTP vs HTTPS; Pass covers a `streamUrl` without placeholders | docs only |
| N4 | LC-B.22-1: how to enable the info lines; "the newest line" instead of "exactly one"; the aioloxone sentence no longer claims what it logs | docs only |
| N5 | not changed: B.22.json still shares eight uuids with B.9.json beyond e913/e914; fixtures load per test, so no collision today — a follow-up for whoever merges fixtures | recorded |
| N6 | CHANGELOG: the library fix is on library main (b7215eb); the pin waits for a release | docs only |
| N7 | §3(c) cites `b120847` | docs only |
| N8 | `trust_address` docstring: p. 84-85 quote and camera.md §2's own sentence attributed separately | docs only |
| N9 | §3 no longer prints the encoded synthetic pair | docs only |
