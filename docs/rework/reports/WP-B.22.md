# WP-B.22: camera + image platforms — report

Branch `wp/B.22-camera-image`. The camera half ships; the image half is
**reported blocked** (§5). One blocking library defect was found and — on the
owner's explicit go (§5) — fixed in `aioloxone` on branch
`fix/secured-details-read-only-mapping` (`05e6f45`, not merged, not pushed).

## 1. What changed and the commits

`aioloxone` (branch `fix/secured-details-read-only-mapping`, commit `05e6f45`,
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
4e706cc tests: cover the camera's no-image and unresolvable-source paths
99a9b52 docs: document the camera, block the image half, file WP-B.22 checks
257f20d tests: cover the intercom camera platform
86a8a8e camera: add intercom cameras for both generations
```

One line per file:

- `custom_components/loxone_miniserver/camera.py` — the platform: two
  `SCHEMAS` rows (`Intercom`, and `IntercomV2` behind the predicate
  `_advertises_address`), the helpers `stream_address_parts` /
  `resolved_stream_url` / `_async_first_frame` / `intercom_camera_attributes`,
  the one entity class (proxied MJPEG, §4 still order, details that live and
  die with the session, 401 surfaced once, `device_state` attribute).
- `strings/en/camera.json` (+ regenerated `strings.json`, `translations/en.json`)
  — the `camera.camera` name "Camera"; no icon (`icons.json` untouched: no
  icon for cameras, per the no-icons rule).
- `tests/fixtures/controls/B.22.json` — v1 `Intercom`, v2 `IntercomV2`
  (address + deviceState), and an address-less v2 (§1: no camera).
- `tests/platforms/test_camera.py` + `tests/platforms/snapshots/test_camera.ambr`
  — 27 tests and the entity snapshot.
- `tests/registry/test_registry.py`, `tests/registry/dummy.py` — camera joined
  the production-schemas contract and the dummy house (media_player pattern).
- `docs/integration.md` — camera row written, image row states the block.
- `LIVE-CHECKS.md` — `## WP-B.22 — camera and image` with `LC-B.22-1..3`.
- `CHANGELOG.md` — Added (platform, blocked image) and Changed (library
  dependency) entries.

## 2. Verification

All commands on the final tree (`4e706cc`); every line copied from the run
that produced it. Only this report was added afterwards.

* `uv run --frozen pytest -q`:

  ```
  446 snapshots passed.
  1161 passed, 11 skipped, 7 warnings in 178.15s (0:02:58)
  ```

* Module alone: `uv run --frozen pytest tests/platforms/test_camera.py -q`
  — `27 passed, 5 warnings in 5.78s` (the 5 warnings are HA core's own, none
  from this platform: the `BasicAuth`/`auth=` deprecations aiohttp 3.14.5
  raised during development were removed by switching to
  `aiohttp.encode_basic_auth` + an `Authorization` header, and the fake video
  app now raises its refusals instead of returning them).
* `uv run --frozen python scripts/check_coverage.py`:

  ```
     91.95    248/264  custom_components/loxone_miniserver/camera.py
  per-module gate: gated off (quality_scale rule test-coverage is not done; WP-B.30 flips it)
  Coverage gate passed for 46 modules.
  ```

  The 16 uncovered lines are all race guards the fake cannot drive: the
  stale-session drops in `_async_fetch_details` (session replaced mid-flight,
  reply arriving after disconnect), the in-flight dedupe in
  `_schedule_fetch`, the `details is None` empty-reply branch (the session
  itself raises `LoxoneProtocolError` before the parser ever sees an empty
  object on this transport, so on the fake that branch is defensive), the
  `LoxoneError`-from-`stream_address_parts` line (needs a session without a
  resolved target, which the fake never exposes), the stream-body read error
  after headers, the alert-401 branch (one app, one pair: a stream that
  answers cannot 401 on its own alert path), the pure-helper early returns
  whose inputs the five §2 unit tests cover at the function level, and the
  `not details.stream_url` guard.
* `uv run --frozen python scripts/build_strings.py --check` —
  `generated translations and icons are up to date`;
  `uv run --frozen python scripts/gen_entity_names.py --check` —
  `entity_names.json is up to date` (no camera/image rules exist to add:
  `entity_names.json` carries no parity records for these domains and none
  must be invented).
* `uv run --frozen mypy` — `Success: no issues found in 115 source files`.
* `uv run --frozen prek run --all-files` — all hooks `Passed` (fast pytest
  subset included; also passed inside every commit hook above).
* `bash scripts/check-aioloxone-ref.sh` — **fails by design until the owner
  merges the library fix**: `FAIL: aioloxone in use is
  .../wt/B.22/aioloxone at 05e6f45…, but .../aioloxone@main is 6c0b7712…`.
  Documented override (`AIOLOXONE_EXPECTED_REF=$(git -C ../aioloxone
  rev-parse HEAD)`) used for the runs that needed a green gate; note that
  exporting it leaks into `tests/test_check_aioloxone_ref.py` (those two
  meta-tests scrub `GIT_*` but not this variable), so the definitive
  `pytest` run above was done with the override **unset** — it passes
  without it (the gate script itself is not part of the pytest set).
* `uv sync --frozen` — packages audited, `uv.lock` untouched (J-3 rule: every
  `uv` call carries `--frozen`).
* CI matrix: the pinned HA in `uv.lock` is **2026.11.0**, which is also the
  `hacs.json` floor — the min/latest row ran (all numbers above). The 2026.9
  row is reported **skipped: below floor** (`hacs.json` requires 2026.11.0;
  a venv exists at `~/Library/Caches/pyloxone/venv-ha20269` but the platform
  claims no 2026.9 support).
* aioloxone: `uv run --frozen pytest -q` on the fix branch —

  ```
  3748 passed in 419.66s (0:06:59)
  ```

  (re-run after formatting: `3748 passed in 417.25s (0:06:57)`), and the
  commit hooks (`ruff`, `mypy --strict`, gitleaks, protected files,
  provenance gate, fast pytest subset) all `Passed`.

* Snapshot review (`tests/platforms/snapshots/test_camera.ambr`): four
  snapshots (two cameras × registry entry + state). Registry: `domain:
  camera`, `unique_id: <uuidAction>-camera`, `translation_key: camera`,
  `has_entity_name: True`, `supported_features: 0`, devices are the
  intercoms' own. States: v1 `idle` with `locked/uuid/device_type/category/
  room`; v2 adds `device_state: ok` and `state_uuid` of the address stream.
  **No** URL, address, host, port or credential anywhere; HA's `access_token`
  is pinned to `'0'` (the token generator is HA core's `SystemRandom`; the
  test pins it to a constant — an early version used `Random(0)` and gitleaks
  correctly refused the high-entropy hex, which is why the constant exists).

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
on aiohttp — `read(n)` returns available data too; the true defect (losing
the buffer) is d4b, and the split-delivery route now keeps the stream open
without an EOF, like a live feed. (c) d6 initially passed because the
assertions ran before the pushed state had crossed the socket; the test now
waits for delivery in the session snapshot before counting lines.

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
  credential-transport question and v2 unsigned readability. All tagged and
  gated behind live checks.
* Live checks filed (`LIVE-CHECKS.md`, `## WP-B.22 — camera and image`):
  `LC-B.22-1` (v1 stream fetch, credential transport, `alertImage` capture),
  `LC-B.22-2` (v2 address-derived stream unsigned), `LC-B.22-3` (doorbell
  snapshot — **filed blocked** on `CG-F12-3` and `LC-F.12-5`). The card's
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
  curl the stream URL with and without the pair, then watch the dashboard
  camera card; `LC-B.22-2` — with HA restarted, curl
  `http://<address>/mjpg/video.mjpg` once from the LAN and open the v2
  camera's live view; `LC-B.22-3` — do not run yet, it is blocked until the
  library ships the fetch.

## 5. Deviations, owner items and blocked halves

* **Image half: reported blocked, not built** (the card's rule for this
  case). `image.py` keeps B.5's stub. Verified at run time: the pinned
  library (main `6c0b771` + `05e6f45`) exposes no public capped fetch —
  `CG-F12-3` is carried open as `CG-G10-11` (`contract-pending.md`), the only
  fetch cap in the tree is `transport/tuning.py::MAX_FETCH_BYTES` (a
  transport knob, not a file API), and the library's `LC-F.12-5` is still
  `Result: open`. No hand-rolled Miniserver HTTP fetch was written.
* **Blocking library defect found and — with the owner's explicit go —
  fixed on a branch**: `parse_secured_details` refused the `MappingProxyType`
  that `session.secured_details()` returns (intercom.py `isinstance(payload,
  dict)` vs session.py:731), so no consumer could parse a real reply. This
  incompatibility was **not recorded anywhere in the library** (no gate item,
  no issue; grepped) — its own tests never composed the pair and the fake's
  default answer `"0"` parses to `None`. The owner chose "Orchestrator, go
  ahead and patch it" when asked, so the fix + two regression tests are
  committed on `fix/secured-details-read-only-mapping` (`05e6f45`); the
  integration carries **no cast or workaround**. **Owner actions:** merge
  that branch, release, bump the pin; until then
  `bash scripts/check-aioloxone-ref.sh` fails by design and the override in
  §2 is the way to run green locally.
* **Card's pending gate about the fake, resolved with a deviation**: the kit's
  `add_handler` answers are 200 LL-text values only — it cannot carry an
  MJPEG body, a 401, an image content type or an open stream. The video
  device is therefore a plain local `aiohttp` app inside the test module
  (its own port via the socket-guard-aware fixture), which also made the
  negative assertions provable (a request ledger for every path, routed or
  not). The Miniserver side stays the library fake throughout.
* **`camera.md` §1 vs §3 reconciled**: an `IntercomV2` **without** an
  `address` stream gets no camera at all (registry predicate
  `_advertises_address`) — §3's "unavailable until an address arrives" is
  read as governing v2 blocks that *have* the stream (a seeded numeric `0.0`
  = unavailable, proven); an address-less block has no source of any kind and
  building a never-usable entity would be a permanently grey card. Recorded
  here and in the row's docstring; the address-less fixture (`…e921`) proves
  the registry holds no `-camera` id for it.
* **Out-of-scope findings (reported, not diffed)**:
  (a) the library exposes no `trustAddress` accessor although camera.md names
  it — the integration did not need it (it reads the `address` state), noted
  for the library's docs sweep; (b) this repository has **no `diagnostics.py`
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
  breaks them — one-line fix left for whoever owns that test.

## 6. Notes for dependent packages

* **Image (when `CG-F12-3` lands)**: `LC-B.22-3` is written; the camera's
  ledger-app pattern and `camera.md` §4 order map 1:1 onto `image.md`.
* **B.26 (unmatched controls)**: an address-less `IntercomV2` builds no
  camera but is still *matched* by the registry (its doorbell/mute rows come
  from other platforms) — it must not surface as unmatched.
* **Takeover (C.x)**: new domain, no legacy `loxone` camera entities existed,
  so nothing to adopt; `<uuidAction>-camera` is pre-registered from B.5 and
  unchanged (rule 8 respected: no unique_id format was invented here).
* **Volunteers**: any house with an `Intercom` (v1) or an `IntercomV2` that
  reports `address` answers `LC-B.22-1`/`LC-B.22-2` in one sitting; the
  owner's house has no intercom, so the platform's §4 live behaviour is
  otherwise unproven on hardware — dashboard screenshots from a volunteer
  would close both entries.
