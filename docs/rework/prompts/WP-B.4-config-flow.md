# WP-B.4: Config flow: user, DHCP, reauth, reconfigure, options (100 % coverage)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.4-config-flow` off `main` |
| Depends on | WP-B.3 (merged); WP-A.6 (`/jdev/cfg/apiKey` probe), WP-A.15 (`aioloxone.discovery` LoxLIVE) |
| Runs in parallel with | WP-B.5 only if B.5 does not touch `config_flow.py`, `options_flow.py`, `strings/*/config.json`, `strings/*/options.json` (it must not); platform WPs |
| Size | M (≈ 2 days) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.4 -b wp/B.4-config-flow main
cd ~/github/wt/ha-loxone-miniserver-B.4
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`docs/rework/research/02-ha-best-practices.md` §2.4 (central abort
reasons), §2.5, §3 ("Config flow, 100 %"); `docs/rework/research/07-platinum-gap-audit.md`
§2 rows `config-flow`, `config-flow-test-coverage`, `unique-config-entry`,
`reauthentication-flow`, `discovery`, `discovery-update-info`,
`reconfiguration-flow`, and §5.1, §8.1; `docs/rework/research/04-loxone-protocol-and-features.md`
§2.1 (TLS), §2.2 (discovery), §2.5 (unknown-user pitfall);
`docs/rework/research/08-domain-switch-workplan.md` §2.3 (the takeover
menu this WP prepares an extension point for).

## Goal

1. **user**: host, port, username, password, `verify_ssl` (and TLS when
   the Miniserver offers it), every field with `data` and
   `data_description`, selectors, `step_id` on every result. The form is
   prefilled from a LoxLIVE broadcast when one answers. Before creating the
   entry the flow connects and authenticates through `aioloxone`
   (test-before-configure), reads the serial and calls
   `async_set_unique_id(serial)` + `_abort_if_unique_id_configured()`. No
   serial → abort `no_serial` (a legacy entry could be created without a serial and
   got it stamped at setup — `storage-layout.md` §1 says a v4 entry may have none; a
   flow decides identity up front, R7 `unique-config-entry`).
2. **dhcp**: manifest matcher `504F94*`. Probe `/jdev/cfg/apiKey`
   (abort `not_loxone_miniserver` when it fails: Intercom and Audioserver
   share the OUI, R2 §2.5), set the unique id from the MAC,
   `_abort_if_unique_id_configured(updates={CONF_HOST: ip})`, then
   `discovery_confirm` asking only for credentials. `title_placeholders`
   with the Miniserver name.
3. **reauth**: `_get_reauth_entry()`, password-only form (username shown
   read-only as a placeholder), `_abort_if_unique_id_mismatch()`, then
   `async_update_reload_and_abort(entry, data_updates=…)` (safe: B.3 has
   no update listener).
4. **reconfigure**: host, port, TLS; `_get_reconfigure_entry()`,
   validation connect, `_abort_if_unique_id_mismatch(reason="wrong_miniserver")`,
   `async_update_reload_and_abort`. The "Miniserver replaced" path
   (serial changed on purpose) is C.4; leave a clear extension point.
5. **options**: `OptionsFlowWithReload` in `options_flow.py`. Keep options
   few (R2 §2.5): `generate_lightcontroller_subcontrols` (bool, default
   `False` — the per-case meaning in `storage-layout.md` §1), `generate_scenes`
   (bool, default True),
   `alarm_code_format` (`text`/`number`, default per D14 = `text`). Drop
   `generate_groups` and `generate_scenes_delay` (dead option, R1 §2.2
   item 9). Saving the form never flips a stored value the form did not show.
6. **Extension points** for later WPs (README §2):
   - `custom_components/loxone_miniserver/takeover/flow.py`:
     `class TakeoverFlowMixin` with `async def async_step_takeover_select(...)`
     raising `NotImplementedError` and `def _takeover_available(self) ->
     bool: return False`; `LoxoneConfigFlow` inherits it and turns
     `async_step_user` into a menu (`setup`, `takeover`) **only when**
     `_takeover_available()` is true. C.2 fills the mixin.
   - `options_flow.py`: `OPTION_STEPS: list[str]` (today `["init"]`) and a
     menu when more than one is registered, so B.26 (selective import)
     and C.6 (legacy events) add steps without editing `config_flow.py`.
   - `subentry_flow.py`: `async_get_supported_subentry_types` returns
     `{}` today; B.27 adds `value_link`.
7. **100 % coverage** of `config_flow.py`, `options_flow.py`,
   `subentry_flow.py`, `takeover/flow.py`, with every error recovering to
   `CREATE_ENTRY` / `reauth_successful` / `reconfigure_successful` in the
   same test.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/storage-layout.md` §1 (what a stored config entry looks like,
  which keys are integration-owned, why a token is never copied) and §3 (the identity
  a flow must not accidentally change) — the flow writes *our* keys; the legacy layout
  is what C.* reads, not what this flow produces.
- `docs/spec/entities/foundation.md` §1 (serial, hub identity) and §2 (naming).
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

B.3 harness (`fake_miniserver`, `mock_config_entry`), `entry.py`,
`devices.py`; A.6 `aioloxone` probe function (name as exported, e.g.
`async_probe_api_key(session, host, port)`), A.15
`aioloxone.discovery.async_discover(timeout)`; A.4/A.7 error classes
(`LoxoneAuthError`, `LoxoneConnectionError`, `LoxoneUserBlockedError`).

## Deliverables

- `config_flow.py`: `LoxoneConfigFlow(TakeoverFlowMixin, ConfigFlow,
  domain=DOMAIN)`, `VERSION = 1`, `MINOR_VERSION = 1`; steps `user`,
  `dhcp`, `discovery_confirm`, `reauth`, `reauth_confirm`, `reconfigure`;
  `async_get_options_flow`; `async_get_supported_subentry_types`
  delegating to `subentry_flow.py`. One private
  `async def _async_validate(self, data) -> tuple[ValidatedMiniserver | None, dict[str, str]]`
  that maps library errors to `cannot_connect`, `invalid_auth`,
  `user_blocked`, `invalid_host`, `unknown` (with `_LOGGER.exception` only
  for `unknown`).
- `options_flow.py`, `subentry_flow.py`, `takeover/flow.py` as above.
- `const.py`: option keys and defaults (append-only).
- `strings/en/config.json`, `strings/en/options.json` (and de/nl/cs
  stubs if you can translate confidently; otherwise leave them to B.30):
  every field with `data` and `data_description`; errors; aborts
  `no_serial`, `not_loxone_miniserver`, `wrong_miniserver`. Do **not**
  add local copies of the central abort reasons (`already_configured`,
  `already_in_progress`, `reauth_successful`, `reconfigure_successful`;
  central since 2026.10, R2 §2.4).
- `tests/config_flow/test_user.py`, `test_dhcp.py`, `test_reauth.py`,
  `test_reconfigure.py`, `test_options.py`, `test_extension_points.py`.
- `quality_scale.yaml`: flip `config-flow`, `config-flow-test-coverage`,
  `test-before-configure`, `unique-config-entry`, `reauthentication-flow`,
  `discovery`, `discovery-update-info`, `reconfiguration-flow`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `getkey2`/`getvisusalt` never reject an unknown or mis-cased user; the failure shows as a wrong-password 401 | [O] | R4 §2.5 pitfall | the library's unknown-user discriminator (A.4) → error `invalid_auth` with a description hint "usernames are case-sensitive" | covered by A.4's LC |
| Usernames are case-sensitive path arguments | [O] | R4 §2.1 | none (form description) | – |
| Credentials: latin-1 vs UTF-8 | [I] open F#8 | R1 §3.2 last row | `credential_encoding_error()` | F#8 stays open (ported in B.1) |
| Port 443 may be plain HTTP; never infer TLS from the port | [O] | R4 §2.1 | TLS option driven by `httpsStatus` from the probe | – |
| Some non-Miniserver Loxone devices share OUI `50:4F:94` | [I] | R2 §2.5 | `not_loxone_miniserver` abort after the probe | `LC-B.4-1`: owner checks whether the house's other Loxone devices (if any) answer `/jdev/cfg/apiKey` (read-only GET) |
| Serial in msInfo is the MAC without colons; `cfg/api` `snr` has colons | [O] | R4 §2.2 | `normalise_serial()` | – |

## Tests (real `hass`, the fake Miniserver from B.3; no patching of HA)

- user: success creates the entry with the right `data`, `unique_id`,
  title; each of `cannot_connect`, `invalid_auth`, `user_blocked`,
  `invalid_host`, `unknown` shows the error **and then recovers to
  `CREATE_ENTRY` in the same test**; duplicate serial aborts
  `already_configured`; fake server without serial aborts `no_serial`;
  LoxLIVE prefill (use the fake discovery responder from A.15's test kit;
  if A.15 has none, inject `async_discover` through the flow's documented
  seam, not through HA internals).
- dhcp: new Miniserver → `discovery_confirm` → entry; known serial with a
  new IP → abort and `entry.data["host"]` updated; probe failure → abort
  `not_loxone_miniserver`.
- reauth: success updates the password and reloads; wrong password shows
  `invalid_auth` then succeeds; different serial aborts
  `unique_id_mismatch`.
- reconfigure: success; mismatch aborts `wrong_miniserver`; connection
  error recovers.
- options: defaults on a fresh entry; stored values survive a save
  without changes; the entry reloads (count setups) on change.
- extension points: `_takeover_available()` false → `user` is a form, not
  a menu; a test subclass returning true → menu.
- Patch `async_setup_entry` with `return_value=None` only in flow tests
  that do not need the platforms (2026.11 style, R2 §3).
- **Non-vacuity proof:** remove the `_abort_if_unique_id_mismatch` call
  in reauth; drop `updates={CONF_HOST: …}` from the DHCP abort; make the
  options save write defaults over stored values; delete one
  `data_description`. Each must fail a named test (the last one fails
  B.2's check once `config-flow` is `done`). Record in commit bodies.
- Coverage: `scripts/check_coverage.py` shows 100 % for the four flow
  modules.

## Documentation

- `CHANGELOG.md` `## Unreleased`: setup, discovery, reauth, reconfigure and
  options in prose voice; mention the removed options.
- `docs/integration.md`: fill "Configuration" and "Configuration options"
  with the field tables (C.9 polishes).
- `LIVE-CHECKS.md`: `LC-B.4-1`.

## Out of scope

The takeover steps (C.2), the "Miniserver replaced" re-key (C.4),
selective import (B.26), value links (B.27), legacy-event option (C.6).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- `step_id` on every result; selectors for every field; no advanced mode.
- Small commits (`feat(config_flow): …`, `test(config_flow): …`), no
  `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run python scripts/build_strings.py --check
uv run python scripts/check_coverage.py --report
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
L=~/github/aioloxone/src
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: coverage of the four flow modules, the option keys
kept and dropped, the extension-point names, and the D14 default used.
