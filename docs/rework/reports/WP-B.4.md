# WP-B.4 report: config flow (user, DHCP, reauth, reconfigure, options)

Branch `wp/B.4-config-flow` off `main` `f413b1f` (WP-B.3 merged), worktree
`~/github/wt/B.4/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.4/aioloxone` at library `main` `ee37853` (step 0 green at the
start and the end). Not pushed, not merged.

**Orchestrator waiver.** WP-A.15 (`aioloxone.discovery`) is not on library
`main`. As agreed, the LoxLIVE prefill goes through a documented seam
(`loxlive.async_discover`) whose default answers "nothing found"; it is tested
through that seam. The one-line wiring for the follow-up is in section 6.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/config_flow.py` | rewritten: `LoxoneConfigFlow(TakeoverFlowMixin, ConfigFlow)`, steps `user`, `setup`, `dhcp`, `discovery_confirm`, `reauth`, `reauth_confirm`, `reconfigure`; `_async_validate`, `_async_claim_serial`, `_async_reconfigure_serial_changed` (C.4 seam); `async_get_options_flow`, `async_get_supported_subentry_types` |
| `custom_components/loxone_miniserver/options_flow.py` | new: `LoxoneOptionsFlow(OptionsFlowWithReload)`, `OPTION_STEPS = ["entities", "areas"]`, `OPTION_DEFAULTS` |
| `custom_components/loxone_miniserver/subentry_flow.py` | new: `async_get_supported_subentry_types` → `{}` (B.27) |
| `custom_components/loxone_miniserver/takeover/flow.py` | new: `TakeoverFlowMixin` (`_takeover_available()` → `False`, `async_step_takeover_select` → `NotImplementedError`) |
| `custom_components/loxone_miniserver/serial.py` | new: the one normaliser `normalise_serial` (lowercase, colons removed) and `same_serial` |
| `custom_components/loxone_miniserver/loxlive.py` | new: the LoxLIVE seam `async_discover(timeout)`, `DiscoveredMiniserver` protocol (ip, port, mac) |
| `custom_components/loxone_miniserver/const.py` | **append only**: `DEFAULT_PORT` and every option key and default (section 5) |
| `strings/en/config.json`, `strings/en/options.json` | the B.4 fragments; generated `strings.json` and `translations/en.json` |
| `custom_components/loxone_miniserver/quality_scale.yaml`, `tests/quality_scale/ownership.json` | eight rules flipped to `done`; evidence ids for the three without a gated check |
| `tests/config_flow/` | `conftest.py`, `test_user.py`, `test_dhcp.py`, `test_reauth.py`, `test_reconfigure.py`, `test_options.py`, `test_extension_points.py` (45 cases) |
| `tests/test_quality_scale.py` | `test_config_flow_fields_translated` points the DHCP probe at the fake (section 5, shared edits) |
| `tests/test_bootstrap.py`, `tests/test_entry.py` | the stub-flow and placeholder-reauth tests removed; the abort-reason lookup test now reads `no_serial` |
| `docs/integration.md` | Prerequisites, Configuration, Configuration options |
| `LIVE-CHECKS.md` | `LC-I.B4-1` |
| `CHANGELOG.md` | `## Unreleased` entry; the B.3 sentence about the placeholder dropped |

Commits (`git log --oneline main..`):

```
<this>  docs(report): WP-B.4 report
2abfe58 docs(config_flow): configuration, options, LC-I.B4-1 and the changelog
ec73cdc chore(quality): flip the eight WP-B.4 rules to done
13d5878 test(config_flow): real-hass suites for every step, error and extension point
2c13502 feat(config_flow): user, DHCP, reauth, reconfigure and options flows
```

No commit carries an AI attribution trailer or a `Signed-off-by`. No
protected file was touched; there is no owner patch.

### Behaviour, briefly

- **Validation** (`_async_validate`): builds a `MiniserverClient` on
  `async_get_clientsession(hass, verify_ssl=…)`, `ssl=False` for plain and
  `None` for TLS (same as B.3's `_build_session`), `connect()`, reads the
  probe serial, `msInfo.msName` and the token, `close()`. Errors, specific
  class first: `LoxoneInvalidCredentialsError` → `invalid_auth`,
  `LoxoneUserBlockedError` → `user_blocked`, `LoxoneUserDisabledError` →
  `user_disabled`, other `LoxoneAuthError` → `invalid_auth`,
  `firmware-below-floor` → `firmware_unsupported`, any other `LoxoneError` →
  `cannot_connect`, an address yarl refuses → `invalid_host`, anything else →
  `unknown` (the only one logged, `_LOGGER.exception`). A
  `probe-reply-unparsable` refusal aborts `no_serial`.
- **Identity** (`_async_claim_serial`, the one place `async_set_unique_id`
  is called): unique id = probe `snr` verbatim; if a configured entry names
  the same serial in another spelling, the stored spelling is claimed, so
  `_abort_if_unique_id_configured` matches. Reauth/reconfigure claim with
  `raise_on_progress=False` and `_abort_if_unique_id_mismatch()` (standard
  `unique_id_mismatch`).
- **DHCP**: a MAC that names a configured entry → host update (only when the
  stored host is an IP) and `already_configured`, no probe. Otherwise
  `HttpApi(...).probe_api_key()` (one try) on port 80; failure →
  `not_loxone_miniserver`; the probe serial goes through the same claim
  (host update for a known entry); `title_placeholders` = host and serial;
  `discovery_confirm` asks username and password only.
- **Reauth**: password-only form, username as a placeholder; the entry's
  401 ledger is passed; success writes `data=` (not `data_updates=`) with the
  token keys replaced as a set, then `async_update_reload_and_abort`.
- **Reconfigure**: host, port, TLS, `verify_ssl` (conditional); ledger
  passed; a different serial first goes to `_async_reconfigure_serial_changed`
  (returns `None` today), then the mismatch abort; `verify_ssl` is dropped
  from `data` when TLS is turned off.
- **Options**: `init` is a menu of `OPTION_STEPS` (a single registered step
  opens directly); each step saves only its keys over the stored options.

## 2. Verification

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` (start and end) | OK, `ee37853` == library `main` |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **250 passed, 15 skipped** (was 204 passed, 18 skipped) |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean |
| `uv run --frozen mypy` | no issues in 48 files |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/check_coverage.py` (gate, not only `--report`) | pass; **100 %** `config_flow.py` (192/192), `options_flow.py` (34/34), `subentry_flow.py` (4/4), `takeover/flow.py` (7/7), all four now enforced; `serial.py`, `loxlive.py` 100 %; `entry.py` unchanged at 99.44 % |
| `uv run --frozen prek run --all-files` | all hooks pass |
| HA matrix: `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611` (2026.11.0) | 250 passed, 15 skipped |
| `pytest-ha2026.11b` | not applicable (no `pytest_homeassistant` module, as in B.3) |
| `pytest-ha2026.9` | skipped: below floor (`hacs.json` 2026.11.0) |
| flow suites, 3 repeats | 59 passed each time |
| `docker run … hassfest` | not run: Docker is not running |

## 3. Non-vacuity evidence

Each proof ran through `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`
on the committed tree: the defect made the test fail, the clean tree passed.
Proofs 1-4 are the four the prompt requires.

| # | Defect reintroduced | Test that failed |
|---|---|---|
| 1 | `_abort_if_unique_id_mismatch()` removed from the reauth/reconfigure claim | `test_reauth.py::test_reauth_against_another_miniserver_aborts` |
| 2 | `_abort_if_unique_id_configured()` without `updates=` (DHCP) | `test_dhcp.py::test_known_serial_with_a_new_ip_updates_the_host` |
| 3 | options save writes `OPTION_DEFAULTS` over the stored values | `test_options.py::test_saving_a_step_keeps_every_stored_value` |
| 4 | `config.step.user.data_description.host` deleted from `translations/en.json` | `test_quality_scale.py::test_config_flow_fields_translated` (B.2's check, live now that `config-flow` is done) |
| 5 | `verify_ssl` stored with TLS off | `test_user.py::test_plain_entry_stores_no_tls_only_key` |
| 6 | reauth with `data_updates={password}` (the stale token survives) | `test_reauth.py::test_reauth_replaces_password_and_token_and_reloads` |
| 7 | the advertised IP replaces a host name | `test_dhcp.py::test_dyndns_host_of_a_tls_entry_survives` |
| 8 | every library error logged with `_LOGGER.exception` | `test_user.py::test_each_error_shows_and_then_recovers` |
| 9 | serial comparison without the normaliser | `test_user.py::test_a_configured_serial_aborts` |
| 10 | `verify_ssl` marker without `visible=` | `test_user.py::test_verify_ssl_is_a_conditional_field` |

A first version of proof 6 (keeping the old keys but merging the fresh token
over them) passed the test: the fresh token overwrites every key the fake
issues, so that mutation is not a defect the test can see. Proof 6 was
rewritten to the defect that matters (reauth keeping the stale token).

## 4. Evidence and live checks

- Identity from the probe's `snr`, verbatim [D library `transport.md` §2.7,
  `foundation.md` §1.2]; serial = MAC in another spelling [O R4 §2.2].
- TLS never from the port [O R4 §2.1]; `verify_ssl` conditional field [D HA
  blog 2026-10-21]; `step_id` on every result [D HA blog 2026-10-23].
- Usernames case-sensitive, unknown user surfaces as a wrong password [O R4
  §2.1/§2.5]: in the username `data_description` and the `invalid_auth` text.
- Other Loxone devices on the OUI [I R2 §2.5] → **`LC-I.B4-1` added** (open).
- LoxLIVE: library `LC-A.15-1` (ported `F#20`), not this package's.
- Option defaults: `storage-layout.md` §1; `climate_auto_mode` choices 0/1/2
  are the three automatic codes [D p. 73-74, `climate.md` §1.1];
  `fan_override_duration` 3600 s (`F#3`); `alarm_code_format` default `text`
  (**D14**).

## 5. Deviations, decisions and items for the owner

1. **`already_configured` and `unique_id_mismatch` keep local strings.** The
   prompt lists both as central. In Home Assistant 2026.11.0 the central list
   (`components/homeassistant` `config.abort`) has `already_in_progress`,
   `reauth_successful`, `reconfigure_successful` and others, but **not**
   these two, and `_abort_if_unique_id_configured` /
   `_abort_if_unique_id_mismatch` raise them without a translation domain;
   core integrations keep local keys for both. Without local strings the UI
   would show raw keys. No local copy of a truly central reason was added and
   no `wrong_miniserver` string exists.
2. **The validation token is kept.** The prompt says reauth "drops the stored
   token keys". The flow's own login earns a fresh token (permission 4,
   weeks, D7) that could never be revoked if it were thrown away. So every
   flow stores the token it earned; reauth and reconfigure **replace the
   token keys as a set** — the old token never survives, and the entry's
   first setup re-uses the fresh one instead of logging in again. Owner:
   confirm, or ask for a `kill_token()` after validation instead.
3. **Options steps.** `storage-layout.md` §1 calls `areas` an options step,
   so `OPTION_STEPS` is `["entities", "areas"]` and `init` is their menu (the
   prompt's "today `["init"]`" would have put `areas` inside one form). Step
   names are now frozen: `init` (menu), `entities`, `areas`. The areas key is
   `create_areas` (the legacy service's field name). B.26 and C.6 append
   their step names to `OPTION_STEPS` and add an `async_step_<name>`.
4. **User menu options are `setup` and `takeover_select`** (the prompt says
   `setup`, `takeover`): the menu option is the step id, and C.2 fills
   `async_step_takeover_select`; no extra hop step was added.
5. **`no_serial`.** The library refuses a probe answer without `snr` itself
   (`probe-reply-unparsable`, which also covers a missing `version`), so the
   flow maps that reason to the `no_serial` abort. Library follow-up: a
   distinct reason word for a missing serial.
6. **`firmware_unsupported`** is an extra form error (the contract suggests
   answering "firmware too old" in a flow); additive string.
7. **DHCP probe**: through the exported `aioloxone.transport.HttpApi(...).probe_api_key()`
   with `DialTarget(http, ip, 80)` and one try (no back-off in a discovery).
   There is no standalone probe function in `contract.md`; a library
   follow-up could name one.
8. **The test plugin refuses a colon-separated DHCP MAC** (`DhcpServiceInfo`
   format check), and Home Assistant itself delivers lowercase without
   separators. The "lowercase, colon-separated" case is therefore pinned on
   the stored unique id (three spellings), with the normaliser unit-tested
   directly as well.
9. **TLS in the user form is always offered** (no probe has run yet);
   `discovery_confirm` asks credentials only, so a discovered Miniserver is
   added over plain HTTP on port 80 and can be moved to HTTPS with
   reconfigure.
10. **Fan override bounds** 60-86 400 s are a policy choice, not a Loxone
    limit.
11. **Validation does not use the library's `url-*` refusal**: the address
    is built with yarl first (`devices.miniserver_url`), which refuses every
    bad host the library would; that refusal is `invalid_host`.

**Shared-file edits** (all additive or local to this package's own tests):
`const.py` (appended block, section "config flow and options (WP-B.4)");
`strings/en/config.json` and `strings/en/options.json` (B.4's own fragments)
with the regenerated `strings.json` / `translations/en.json`;
`quality_scale.yaml` (eight lines); `tests/quality_scale/ownership.json`
(three evidence lists); `tests/test_quality_scale.py`
(`test_config_flow_fields_translated` takes `loxone_harness` and patches
`config_flow.DHCP_PROBE_PORT`, because the DHCP source now probes before it
shows a form); `tests/test_bootstrap.py` and `tests/test_entry.py` (tests of
the replaced stub/placeholder removed); `CHANGELOG.md`, `LIVE-CHECKS.md`,
`docs/integration.md` (B.4's sections only). No entity or registry file was
touched (WP-B.5).

**Owner patches:** none. **BLOCKED:** nothing.

**Owner live-check steps:**
- `LC-I.B4-1` (read-only `curl` of `/jdev/cfg/apiKey` against any other
  Loxone device in the house; see `LIVE-CHECKS.md`).
- Optional smoke test on a non-production Home Assistant: add the
  integration with a wrong password (expect "refused"), then the right one;
  open Configure, change one option and confirm one reload; use Reconfigure
  with the same address. The DHCP card appears only when the Miniserver
  renews its lease.

## 6. Notes for dependent packages

- **A.15 follow-up (one line):** in `custom_components/loxone_miniserver/loxlive.py`
  replace the body of `async_discover` with
  `return await aioloxone.discovery.discover(timeout)` (plus the import) once
  `aioloxone.discovery` is on the pinned library `main`; the
  `DiscoveredMiniserver` protocol already matches its `ip`/`port`/`mac`.
- **B.5 and every platform**: option keys and defaults are in `const.py`
  (`CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS`, `CONF_GENERATE_SCENES`,
  `CONF_ALARM_CODE_FORMAT`, `CONF_CLIMATE_AUTO_MODE` (int 0/1/2),
  `CONF_FAN_OVERRIDE_DURATION` (int seconds), `CONF_CREATE_AREAS`,
  `CONF_LEGACY_COMPAT`, `CONF_EXCLUDED`); read `entry.options.get(KEY, DEFAULT_…)`
  — a fresh entry has no options until the user saves a page.
- **C.2**: override `_takeover_available()` and implement
  `async_step_takeover_select` in `takeover/flow.py`; compare serials with
  `serial.same_serial`. The `setup` menu option already exists.
- **C.4**: override `_async_reconfigure_serial_changed(entry, validated)` and
  return a step; `None` keeps the standard mismatch abort.
- **B.26 / C.6**: append to `options_flow.OPTION_STEPS` and add the step
  method; save with `self._save({...})` so other pages' keys survive.
- **B.27**: return `{"value_link": …}` from `subentry_flow.async_get_supported_subentry_types`.
- **B.20 / B.9**: the selector translations for `alarm_code_format` and
  `climate_auto_mode` live in `strings/en/options.json` (`selector.*`).

## Round 2 (review `B.4-review.md`, verdict CHANGES)

The review accepted decisions 1-7 and asked for two fixes and four smaller
items. The const.py / quality_scale.yaml overlap with WP-B.5 is left to the
orchestrator's merge, as instructed.

### Commits

```
68237df fix(config_flow): identify the Miniserver before logging in
62eaa08 test(config_flow): no orphan token on an abort, reconfigure ledger, review nits
<this>  docs(report): WP-B.4 round 2
```

### Findings

| # | Status | What changed |
|---|---|---|
| 1 orphan tokens (required) | fixed | `_async_validate` now **identifies before it logs in**. It probes `/jdev/cfg/apiKey` with `HttpApi(..., tries=1).probe_api_key()` on the same dial the library's own probe uses (`parse_url` of the entry URL; `ssl` = the session default with TLS, `False` without), then runs `_async_accept_serial` (the C.4 seam for reconfigure, then the claim: `already_configured`, `unique_id_mismatch`), and only then `connect()`. The serial of the login's own probe is checked again, against a device answering in between. Every abort the review listed now happens before any token exists. The C.4 seam `_async_reconfigure_serial_changed(entry, serial)` now gets the probe serial (no `ValidatedMiniserver` exists yet) and leaves the step through a private carrier (`_StepTaken`). |
| 2 reconfigure ledger (required) | fixed | `test_reconfigure_login_uses_the_entry_401_ledger`, the twin of the reauth test (mutation R1 now fails it). |
| 3a firmware string | fixed | `firmware_unsupported` reads `{minimum_firmware}`, filled from `aioloxone.structure.MINIMUM_SUPPORTED_FIRMWARE` on every form (`10.2.0` today). B.3's `exceptions.json` text still says "10.2"; it is not this package's string. |
| 3b redundant cast | **kept, with a comment** | Not redundant under mypy strict: `MiniserverClient.structure` is typed as the contract's `Structure` protocol, which declares no `ms_info` (`"Structure" has no attribute "ms_info"` without the cast). B.3's `entry.py` casts the same way. |
| 3c survivors R4, R9 | fixed | `test_an_ignored_miniserver_stays_ignored`, `test_host_is_stored_without_surrounding_spaces`. |
| 3d `raise_on_progress` | changed | The user source claims with `raise_on_progress=False`; discovery keeps `True` (no duplicate cards). Why: the user has typed the address and password; ending that with `already_in_progress` because a DHCP card for the same Miniserver happens to be pending throws the work away, and creating the entry already ends the card (Home Assistant aborts the other flows of a unique id when an entry is created). Pinned by `test_a_pending_discovery_does_not_end_a_manual_add`. |
| 4 report | done | this section, and the items below |

### Known limit (decision 2)

Reconfigure (and reauth) replace the entry's token keys as a set. The token
the entry held before stays valid on the Miniserver until it expires: the
library's kill policy allows `killtoken` only when the entry is removed
(aioloxone `auth.md` §4.8), so the integration cannot revoke it. Reauth is
usually entered because that token is already dead; reconfigure abandons a
live one. `docs/integration.md` (Reconfigure) says so and points to Loxone
Config, where stored tokens are listed and deleted. A remaining narrow case:
a different device answering between the identity probe and the login's own
probe still aborts after the login (the second check); that token is
orphaned, but only in that race.

### Library follow-ups (for the owner to file)

1. A distinct reason word for a probe answer **without a serial** (today it
   is folded into `probe-reply-unparsable` with a missing `version`).
2. A **contract-level probe function** in `docs/contract.md` (the flow uses
   the exported `aioloxone.transport.HttpApi(...).probe_api_key()` with
   `DialTarget` and `parse_url`, none of which the contract names).
3. When WP-A.15 lands, wire `loxlive.async_discover` to the name it actually
   exports: its prompt says `aioloxone.discovery.discover(timeout)`, the
   WP-B.4 prompt says `async_discover`. The module docstring says to check
   `aioloxone.discovery.__all__` at the pin.

Also for the owner (from the review): the B.26 and C.6 prompts still say B.4
creates their option step/field; with this package they append a name to
`OPTION_STEPS` and add `async_step_<name>` instead.

### Non-vacuity (round 2)

Each proof ran through `prove_nonvacuous.sh` on the committed tree: the defect
failed the test, the clean tree passed.

| Mutation | Tests that failed |
|---|---|
| A: login before the identity check (pre-login `_async_accept_serial` removed) | `test_user.py::test_a_configured_serial_aborts`, `test_dhcp.py::test_confirm_for_a_meanwhile_configured_serial_leaves_no_token`, `test_reauth.py::test_reauth_against_another_miniserver_aborts`, `test_reconfigure.py::test_reconfigure_to_another_miniserver_aborts`, `test_extension_points.py::test_reconfigure_hands_a_new_serial_to_the_replaced_seam` (each asserts `fake.issued_tokens == ()`) |
| B: reconfigure without the entry ledger (R1) | `test_reconfigure.py::test_reconfigure_login_uses_the_entry_401_ledger` |
| C: ignored entries not matched (R4) | `test_dhcp.py::test_an_ignored_miniserver_stays_ignored` |
| D: host not stripped (R9) | `test_user.py::test_host_is_stored_without_surrounding_spaces` |
| E: `raise_on_progress=True` for the user source | `test_user.py::test_a_pending_discovery_does_not_end_a_manual_add` |
| F: no second check after the login | `test_user.py::test_a_different_serial_at_login_is_checked_again` |

### Verification (round 2)

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK, `ee37853` == library `main` |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **256 passed, 15 skipped** |
| `ruff check .` / `ruff format --check .` | clean |
| `mypy` | no issues in 48 files |
| `build_strings.py --check` | up to date |
| `check_coverage.py` (gate) | pass; `config_flow.py` 213/213, `options_flow.py`, `subentry_flow.py`, `takeover/flow.py` at 100 %, enforced |
| `prek run --all-files` | all hooks pass |
| `pytest-ha202611` (HA 2026.11.0, no install) | 256 passed, 15 skipped |
| hassfest | not run: Docker is not running |
