# Changelog

All notable changes to **Loxone Miniserver for Home Assistant** are documented
here. The format follows [Keep a Changelog](https://keepachangelog.com/); the
versioning follows SemVer with the git tag equal to the manifest `version`
(decision D9, `docs/decisions/B.1-versioning.md`). Entries may cite finding
ids (`F#<n>`), live-check ids (`LC-<WP>-<n>`) and short commit hashes.

## Unreleased

### Security

- A different Miniserver at a saved address now stops setup before login. A
  mismatched reconnect leaves entities unavailable. A repair asks again if
  the proposed replacement changes.
- DHCP checks the serial at the configured port and TLS settings before
  changing an address. Connection checks reject a probe that ends on a
  different host, scheme or port.
- Takeover checks a known legacy serial before login or a merge offer and
  rechecks the target when you confirm.
- The integration tries to revoke unused validation tokens before closing
  the session. Cleanup never retries a password. With the current library,
  old tokens can remain valid after reauthentication, reconfiguration or
  removal. Review unwanted visualisation tokens in Loxone Config.
- Intercom snapshots skip alert images outside the video stream's origin.
  Camera requests no longer follow redirects. V1 streams still accept
  embedded credentials and v2 addresses accept one trailing slash.
- Only administrators can use the legacy `loxone.sync_areas` action to change areas and device assignments.
- The entry diagnostics no longer show the entity ids of a taken-over
  configuration. They listed every entity and group the takeover could not
  continue, and those ids usually contain room and device names. The download
  now carries only how far the takeover got and how many records are on each
  list. If you attached entry diagnostics of a taken-over entry to a public
  report, consider removing the file. The install's client id is gone from the
  download too.
- Both diagnostics downloads replace the hardware address of *any* Miniserver
  inside a uuid, not only this one's. A project copied from another Miniserver
  carries that box's address in its uuids, and a taken-over configuration can
  keep the serial of a Miniserver that was replaced earlier.
- Both diagnostics downloads list only the options this integration knows. The
  excluded rooms, types and controls are counts now, and of an entity's options
  only their number is shown: any integration can store its own there.
- Device diagnostics leave out identifiers that other integrations attached to a
  taken-over device.
- The repair for a control that another Miniserver entry already serves no longer
  has the control's uuid in its id. Home Assistant adds every repair id to every
  diagnostics download, and the uuid can end in a Miniserver's hardware address.
  Old ids are removed at the first start, also those of an entry that is disabled
  or cannot connect; a repair you ignored stays ignored.
- That same repair names the control and the other entry only in its form, which
  needs an administrator. The listing that every signed-in user can read carried
  both, and an entry can be titled with its host. The form also has the option to
  ignore the repair.
- The serial numbers in the "A different Miniserver answered" repair are shown
  only in its repair form, which needs an administrator. Home Assistant lets
  every signed-in user list repairs, and the listing carried both serials. The
  other repair texts now hide the hardware address inside a uuid.
- The "Review the taken-over Loxone configuration" repair shows its lists of
  automations, scripts, entities, groups and areas only in its repair form. The
  listing that every signed-in user can read carried all of them.
- The documentation promised more than this integration can keep for the code of
  a secured alarm. Home Assistant puts the code on its event bus and, by
  default, in the recorder database. The guide now says so and shows how to
  exclude action calls from the recorder. It also says what to remove from a
  diagnostics download before you share it: the file name of a device download
  contains the device's name.

### Changed

- New Miniserver entries hide NFC user names by default, including new
  takeovers. Existing entries keep showing names after the update. Change
  **Configure → Entities → Show NFC user names** to control the reader sensor,
  access events and legacy events together. When names are hidden, the sensor
  stays *unknown* and your automations can still use the access event type.
- If an automation uses `loxone_send_secured`, Home Assistant now shows a
  repair explaining how to switch to the admin action
  `loxone_miniserver.send_secured_command`. The old event puts the
  visualisation password on the event bus, where Recorder can store it.

## 0.3.0 - 2026-12-29

Home Assistant now shows a repair card when a different Miniserver answers at
the saved address, instead of silently adopting the new box. This release also
ships the new brand artwork, so Home Assistant shows a new icon and logo after
the update, and it requires aioloxone 0.3.0 from PyPI. Message Center warnings
no longer open repair issues, and a weather entity no longer stays *unknown*
for good on a Miniserver that sends no weather data.

### Added

- Reject internal references in component and test files exported for the
  first Home Assistant core pull request.

- Core export tooling for the Home Assistant core submission (WP-P.21, core
  plan §2.1, §2.4, §2.7, §3), no change to the shipped integration:
  `scripts/export_core.py --pr <n> --dest <core checkout>` writes one core
  pull request's file subset from `docs/core/export-map.yaml`, the core
  manifest variant, a `strings.json` reduced to the keys those files use
  (every `translation_key` checked), a reduced `icons.json` and that PR's
  `quality_scale.yaml`, and fails on any custom-only import or on a module
  of a later PR (`--with-closure` adds those and lists them);
  `scripts/sync_from_core.py` pulls merged files back from core and refuses
  to overwrite a local edit; `scripts/core_test.sh` builds the core venv and
  runs hassfest, an import check, the pylint plugin and core's pytest in the
  checkout. The rewired `core-checks.yml` is an owner patch
  (`docs/provenance/proposed-patches/P.21-core-checks.patch`). Fix round
  WP-P.21b: a quality-scale rule is written `done` only when the code and
  tests it names are in the export, and an action exemption only while no
  action is exported; the map schedules Silver at PR 20, Gold at PR 25 and
  Platinum with strict typing at PR 29 (the exporter adds the domain to
  core's `.strict-typing`); the strings check resolves every translation key
  the exported code uses (helper call sites, `Literal` aliases, local
  variables, declared computed key sets) and fails on any it cannot; exported
  tests pass the custom-only import guard; `--init-base` never moves a
  recorded base over a local edit without `--force-base`; `core_test.sh`
  exits 2 on a manifest or option error and 3 only for a package missing
  offline; the workflow defaults to the pinned core release and a strict
  export. Fix round WP-P.21c: an export of a partial file set carries only
  that pull request's registrations (`const.PLATFORMS` and `const.FEATURES`
  cut to the modules it ships), its `runtime.py` fields and type-only imports
  (a `# feature:` marker) and its own config-flow steps (the map schedules the
  DHCP, reauth and reconfigure members), and `sync_from_core.py` compares
  those files against what the exporter writes instead of byte for byte; a
  quality-scale test claim needs a test case, not a test file; the action
  rules follow the actions the exported Python registers and fail when
  `services.yaml` disagrees; and a constant or a `Literal` alias binds in the
  module that defines it or through an explicit import. Fix round WP-P.21d:
  every Python file the export writes is formatted to core's own ruff style
  (core's isort sections, then the formatter) while the export is built. Fix
  round WP-P.21e: a `# feature:` marker makes its file the exporter's wherever
  it sits in the file, `sync_from_core.py` compares every file the exporter
  rewrites against the export instead of byte for byte and never writes one
  back, the export uses core's real ruff settings (no invented line length),
  and PR 1's config flow carries none of the later pull requests' steps or
  state.

- Entries that keep `legacy_compat` on now carry a standing repair card
  ("*Legacy Loxone compatibility ends when the built-in integration takes
  over*"): the `loxone.*` actions, the `loxone_event` and `loxone_nfc_auth`
  events, the `loxone_send` and `loxone_send_secured` events your automations
  fire and the static entity attributes end when this custom folder is
  removed and the built-in Loxone Miniserver integration takes the entries
  over (bridge constraint, core plan §1.4 item 4). Informational only, one
  card per entry, linked to the existing migration guide — which says per
  action what it becomes, not only a rename; switching the option off or
  removing the entry closes it, even when the Miniserver is unreachable
  during the reload, and entries without `legacy_compat` never see it. Texts
  ship in en, nl, de and cs (WP-P.20b, P.20b2).

- The brands assets for the future Home Assistant core integration are staged
  in `docs/core/brands/core_integrations/loxone_miniserver/` — the four
  owner-approved PNGs, byte for byte as in the custom build's `brand/`
  folder — together with the owner's pull-request text for the
  `home-assistant/brands` PR (core plan §2.2) and an offline checker,
  `scripts/check_brands.py`, for the staged Loxone assets: PNG format and
  integrity, sizes, transparency, trim and file size.

- The integration now ships the owner's brand artwork (decision D10
  answered, 2026-12-05): Home Assistant shows the new icon and the single
  logo for light and dark from `custom_components/loxone_miniserver/brand/`; the
  SVG masters live in `docs/assets/`. The documentation style guide
  (`docs/style-guide.md`) fixes the mark's usage rules, the palette, the
  badge row and the writing voice; `README.md` shows the new header.

- A replaced Miniserver is now repaired, not silently adopted: when a *different*
  Miniserver answers at an entry's stored address — also when it refuses the
  stored login, as the serial is checked first — the entry fails to load
  (Home Assistant logs that setup error at error level) and a fixable
  `miniserver_replaced` card appears; the card goes away by itself once the
  entry's own Miniserver answers again. The card's fix
  asks for the new box's password, moves the hub device and every entity of the
  entry onto the new serial in place (entity ids, history and statistics stay),
  stores a fresh token and reloads; if another entry already claims the new
  serial the fix aborts without logging in (owner decision D-2, audit M1).

- The user config-flow suite now ships with the core PR 1 export (WP-P.22a,
  core plan §2.2, fix round P.22a2); no user-visible change, it only moves
  tests into what is offered to Home Assistant core.
  `tests_core/loxone_miniserver/test_config_flow.py` is
  `tests/config_flow/test_user.py` ported to the in-memory `FakeClient` at
  the flow's own seams instead of the wire fake: the success path still
  asserts the token the login earned, answered with a synthetic
  `TokenData` (the library fake issues none), and only the two issued-token
  guards become login-attempt counts; the DHCP race test travels with PR 2
  in `test_dhcp.py` because PR 1's export cuts the DHCP step.
  `tests_core/conftest.py` (local only, never exported) aliases the
  `homeassistant` spellings onto the custom build's running modules so the
  files run in both trees.

- The plain-`Switch` switch tests now ship with the core PR 1 export
  (WP-P.22b, core plan §2.2); no user-visible change, tests only.
  `tests_core/loxone_miniserver/test_switch.py` ports the plain-row tests of
  `tests/platforms/test_switch.py` to the in-memory `FakeClient` patched at
  `_build_session` (the I.7 seam): a three-control synthetic house (a plain
  switch, a lockable one and a read-only one) drives inventory, read-back
  without optimism, the lock refusal, the refused write and the entity
  snapshot; the rows of other control types stay with their later pull
  requests.

- The core PR 1 export is covered to Home Assistant's flow bar (WP P.22e);
  no user-visible change, tests and export metadata only. Six tests in
  `tests_core/loxone_miniserver/test_config_flow.py` drive the three
  flow-class hooks the export keeps (options support, the options-flow
  factory and refusal, the subentry-type table) through Home Assistant's
  public entry properties and options manager, bringing the exported
  `config_flow.py` to 100 % line and branch coverage, and the map now
  claims `config-flow` and `config-flow-test-coverage` on PR 1's row;
  `_without_token` rides PR 3 with its only callers.
  Fix round P.22e2: PR 2 and PR 3's rows override `config-flow-test-coverage`
  back to `todo` (claims are cumulative, and those exports sit below 100 %
  until the DHCP, reauth and reconfigure flow tests are ported), and the
  core-layout flow tests import the flow module before reading
  `config_entries.HANDLERS`, so every hook test passes on its own.

- The flow-hook tests ship with the pull request that ships the hooks
  (WP-P.23a, core review B1); no user-visible change, tests and export
  metadata only. The six `FeatureHooks` tests left
  `tests_core/loxone_miniserver/test_config_flow.py` for their own
  `test_feature_hooks.py`, listed on row 27 of `docs/core/export-map.yaml`
  (the row that exports the last hook they steer): PR 1's exported
  `config_flow.py` carries neither the hook methods nor the `features`
  binding they patch — proven by running the file against the PR 1 export
  (5 failed) and against the row 27 export (6 passed). PR 1's own flow
  tests keep the exported `config_flow.py` at 100 % coverage (19 tests).
  Fix round P.23a2 (review M1): the custom build's two takeover setup steps
  run inside the core hook's error mapping again — the extension seam gained
  `after_platforms` / `after_start`, and the overlay registers their bodies —
  so the "not continued" report stays ahead of the first push update and a
  failing step maps to a translated setup error, as before the seam moved.
  Fix round P.23a2 (review M2, Minor 1, Minor 2): three seam timings moved
  into `docs/core/export-map.yaml` where a reviewer can see them —
  `const.FEATURES` ships with row 8 (its first reader) instead of an emptied
  tuple in row 1, the structure store is the caller's decision passed into
  `build_session` (the kill-token pass simply builds without one), and the
  five static state attributes and `STATIC_ATTRIBUTES` ship with row 21, so
  PR 1's `SHARED_ATTRIBUTES` is an empty floor (the lock attributes joined
  them there with WP P.23b); the subentry
  flow-hook tests split so the options-hook tests ship with row 20 (they
  failed 4/4 on the row 19 export and pass 4/4 on row 20's; the subentry
  file passes 2/2 on row 28's).

### Changed

- The integration now requires **aioloxone 0.3.0** (on PyPI): Home Assistant
  installs that library version with this release, and `manifest.json` pins
  `aioloxone==0.3.0`.

- Use aioloxone’s `ErrorReason` for library error mappings (requires aioloxone 0.3.0).

- Core pull request 1 answers reauthentication (WP P.23b, core review B3,
  owner decision): `docs/core/export-map.yaml` schedules `async_step_reauth`,
  `async_step_reauth_confirm` and `_without_token` on row 1, because setup and
  the runtime close-4003 path already start a reauth flow there. The four flow
  tests are ported to `tests_core/loxone_miniserver/test_reauth.py` (56 core
  tests, was 52), the `reauthentication-flow` claim moves to row 1, and the
  exported `config_flow.py` stays at 100 % coverage from the exported tests
  alone (49 tests in a core checkout, was 41). Two new map mechanisms carry
  the rest: the `_async_claim_serial` branch marks itself
  `# feature: async_step_reauth` so the row-1 schedule cuts the reconfigure
  branch cleanly, and a top-level `strings_overrides` block rewrites one text
  per PR range — PRs 1 to 24 ship a `miniserver_replaced` message without the
  dangling pointer to the row-25 repair. `reauth_successful` and
  `reconfigure_successful` join the abort strings in all four languages. No
  behaviour change for the custom integration.

- Core pull request 1 suggests the room as the area (WP P.23b, core review
  M3): the §1.4 area pass is not in PR 1, and a device that carries no area
  at all is one of the things a core reviewer flags. `control_device_info`
  now sets `suggested_area` from the control's room through a module flag,
  `USE_ROOM_AREA`, whose `False` override marks itself
  `# feature: async_apply_room_areas`; `export-map.yaml` schedules the pass
  (`async_apply_room_areas`, `async_seed_room_areas`, `_async_apply_area_pass`,
  `_apply_room_area`, `area_store_key`, `AREA_STORE_VERSION`) and the
  `create_areas` parameter on row 24, `CONF_CREATE_AREAS` and
  `DEFAULT_CREATE_AREAS` on row 20 (the options flow is their first reader
  outside devices.py) and the entry-removal store delete on row 24, so PR 1
  lets Home Assistant place the device at creation and later rows restore
  the pass-owned rule verbatim. No behaviour change for the custom
  integration: the flag runs `False` there, as before.

- Core pull request 1 ships the two plain switch rows only (WP P.23b, core
  review M2 #4, M4, M5): the mute, comfort-override, LCV2-presence and
  zone-presence rows move out of the base `SCHEMAS` tuple into a builder
  function each — `_mute_schemas`, `_comfort_override_schemas`,
  `_lcv2_presence_schemas`, `_zone_presence_schemas` — whose
  `SCHEMAS += …()` line marks itself, so each row arrives with its platform
  (7, 10, 19, 23) with the same strings, icons and write commands; the
  timed-switch countdown pair and the lock state attributes ride the
  diagnostics row (21) through the `_COUNTDOWN`, `_TIMED_ATTRS` and
  `SHARED_ATTRIBUTES` floors and the `LOCK_ATTRIBUTES` member schedule; and
  the stairwell kind guess in `timed_switch_turn_on` now carries the one
  plain comment a core reviewer asked for (M5, owner decision).
  `tests_core/loxone_miniserver/test_switch.py` drops the snapshot test —
  it asserts the `locked` attribute and the four late rows, which PR 1 does
  not ship — and row 21 gains `test_switch_attributes.py`, which snapshots
  the attributes when they arrive. No behaviour change for the custom
  integration: every floor runs its full value there. PR 1 export: 3671
  component lines before, 3443 after.

- Core pull request 1 keeps the later rows' machinery out of its files (WP
  P.23b, core review M2 #5-12): the planner's why-not-built reasons
  (`_unplanned_reason`, the `NOT_WANTED`/`NOT_ADVERTISED` members and the
  stale `async_remove_unplanned` sweep) schedule on row 20 behind
  `_plan`'s read-only floor, the duplicate-uuid guard (`claim_unique_id`,
  `duplicate_issue_id`) on the repairs row (25), every unique-id builder but
  `primary` with its first caller (binary_sensor 4, sensor 5, light 7, scene
  18), the registry sweeps on 6/20/26, the device model behind a `_model_of`
  floor the sensor row (5) overrides, the visualisation-password path
  (`secured_code`, `wrong_code_key`, `SECURED_CONTROL`) on the alarm row (12)
  behind a plain-send floor, the unverified-write signal on the coordinator
  row (26) and the structure subscription on the dynamic row (24); the
  option keys and their bounds each ride the row that reads them.
  `async_migrate_entry` moves to row 24 and its two tests with it
  (`tests_core/loxone_miniserver/test_entry_migration.py`); the dead
  `ALREADY_CONFIGURED` constant is gone (the flows use the literal). PR 1's
  export runs its 46 tests green in a core checkout and drops from 3443 to
  2752 component lines. No behaviour change for the custom integration:
  every floor there runs its marked override.
  Non-vacuity: stripping the entity subscription marker, or the map row
  `claim_unique_id: 25`, each fails a named export test.

- Core pull request 1 exports only the strings its own flows reach (WP
  P.23b, core review Minor 3, Minor 6): the exporter now keys
  `config.flow_title` and every nested `issues.<key>.fix_flow` child
  (`abort`, `error`, `step`) against the identifiers the exported code
  spells, so the DHCP-only `flow_title` and the unreached repair-flow
  strings drop from the PR 1 export and return with their row; a flow that
  sets `context["title_placeholders"]` implies `flow_title` even though no
  string reference names it. The firmware message now fills its
  `{minimum_firmware}` placeholder from the library floor at the raise, so
  a user turned away for old firmware reads the floor's version where the
  text used to show the bare `{minimum_firmware}` token; the quality-scale
  raise check recognises an exception whose `__init__` carries the
  translation (the `exceptions.py` pattern) instead of calling its
  constructor arguments a positional message; and the action-setup note in
  the export map states plainly that PR 1 registers no actions. The PR 1
  export's `strings.json` drops from 144 to 131 lines and its `icons.json`
  is empty; the component's `.py` stays at 2752 plus four lines for the
  floor join, still 46 tests green in a core checkout. The custom build
  keeps every string. Non-vacuity: emptying the keyed-plain set and
  flattening the issues branch each fail a named export test
  (`test_real_pr1_drops_the_strings_no_exported_step_reaches`,
  `test_strings_subset_keeps_exactly_what_pr1_uses`,
  `test_title_placeholders_imply_flow_title`).

- Core pull request 1's synthetic options flow now finishes with a created
  entry instead of an invented `options.abort.synthetic` abort (WP P.23b,
  core dry-run finding): Home Assistant's options-flow test harness refuses
  an abort reason the integration's strings do not define, and a created
  entry is the honest shape of the hooks being exercised — the row-20 hooks
  run inside `async_update_entry`, then the flow ends. The test's docstring
  records why the abort was dropped (dry-run `P.23-core-dryrun.md`).

- The exported tests of core pull request 1 now meet Home Assistant's
  coverage bar on their own (WP P.23b, core review: every exported file at
  least 95 % from the exported tests alone, measured in a stub core tree):
  `test_switch.py` gains the timed-switch rows (countdown-only read, the
  per-kind turn-on verbs, the unknown-kind refusal), the confirmed-snapshot
  seed and the command-error translations (`control_locked`,
  `control_read_only`, `command_argument_invalid`, `not_connected`,
  `command_failed`, `command_timeout`) through a device that fails every
  command; `test_init.py` gains the replaced-card and firmware-floor setup
  failures, the three removal paths (no token builds no session, a stored
  token gets its kill-token session, a refusing device only logs at debug),
  the unreadable token store, the `TokenChanged` and `StructureChanged`
  persistence paths, the quiet session end and direct tests of the plan and
  identity primitives (`primary`, `PlannedEntity`, `plan_entities`,
  `plan_entry`, `ControlSchema`, `is_unmatched`, `device_control`,
  `strip_device_prefix`, `same_serial`, the empty runtime plan). The
  exported tree measures 98.5 % (787 statements) with every file at or
  above 95 %; the twelve lines still open are listed with their reason in
  `docs/rework/reports/WP-P.23b.md`. Non-vacuity: disabling the serial check
  in `_check_identity`, the no-token early return in `async_remove_entry`
  or the unknown-kind refusal in `timed_switch_turn_on` each fails its named
  test.

- The integration builds against **aioloxone 0.2.0** (WP-I.6): the client, its
  probe result, the auth ledger, one `Structure` type and the raw-command gate
  come from the library's package root, and the ~90 lines of command-path rules
  the `loxone_miniserver.send_command` / `send_secured_command` actions used to
  carry are the library's `validate_command_path` now. What those actions
  accept and the order in which they refuse a call (the value before the
  target) are unchanged; the manifest requires `aioloxone==0.2.0`, and the same
  bump in `pyproject.toml` is the owner patch
  `docs/provenance/proposed-patches/I.6-aioloxone-0.2.0-pin.patch` (0.2.0 is
  not on PyPI yet, so the lock still names 0.1.0 and the path source resolves
  the candidate). A host that stops answering now costs the library's
  documented three-try budget in the configuration, reauth, reconfigure and
  replacement flows; DHCP discovery keeps a single attempt.
- Internal structure only, no change in behaviour: the registry reads its
  platform modules from `const.PLATFORMS`, and the actions, repair cards,
  structure cache and watch, value links, unsupported controls, health pass,
  stale devices, selective import and the options and subentry flows join the
  entry setup through one feature list (`features.py`, `const.FEATURES`) instead
  of being called by name. The first Home Assistant core pull request's files
  now import none of the later modules (WP-P.21r).

- The source moved: core-bound files live in `integration/loxone_miniserver/`,
  custom-only files (takeover, translations, brand artwork, the custom manifest
  keys) in `custom/overlay/`, and `scripts/build_custom.py` generates the shipped
  `custom_components/loxone_miniserver/` from both (WP-P.19, core plan §1.1).
  Nothing changes for users: the release zip built before and after the move is
  byte for byte the same. Running `scripts/build_strings.py` now always
  regenerates that tree and `--check` verifies it too, so shipped translations
  cannot drift silently (WP-P.19b).
- The takeover, the `loxone.*` shims and the legacy state attributes moved to
  `custom/overlay/compat/`, the config and options flows' takeover parts to
  overlay `config_flow.py`/`options_flow.py` that subclass the core-bound flows,
  and the takeover and compat texts out of the core-bound `strings.json` into
  `custom/strings/` (WP-P.20a, core plan §1.3). The flows, the translations
  and every stored key are the same. Two things changed: the takeover's
  loggers are now named after their new modules
  (`custom_components.loxone_miniserver.compat.takeover.<module>` instead of
  `….takeover.<module>`), so a `logger:` filter that names an old takeover
  logger no longer matches - a filter on
  `custom_components.loxone_miniserver` still covers them all; and the event
  bridge of a taken-over entry is tracked per entry instead of on the entry's
  runtime object (no visible effect).
- A taken-over entry moves its legacy devices and entities at the start of
  its setup, before the Miniserver is contacted (WP-P.20a, core plan §1.4):
  a Miniserver that is unreachable at that boot, or a different Miniserver
  answering at the stored address, no longer leaves the records under the
  old `loxone` entry until a later setup gets through. Entity ids, unique ids,
  history and statistics are kept as before; the review card appears with
  the move, and the "not continued" part of it follows once a setup has
  checked the Miniserver's identity and forwarded the platforms.
- The `lock`, `valve` and `image` platforms are gone: they forwarded a Home
  Assistant component and built no entities, so controls of those kinds simply
  follow the unsupported-control rules, as the docs already said (audit M9).
- A Miniserver registered in Home Assistant is now followed to a new address even
  when its MAC sits outside the advertised `504F94*` prefix: the manifest also
  accepts `registered_devices` advertisements, and the hub device registers the
  MAC its serial is as a network connection (owner decision D-2, audit M7).
- The manifest's `loggers` lists only the `aioloxone` library; the
  integration's own logger is configured under its module name as before.
- A structure change that only adds controls no longer reloads the entry: the
  arrived controls' devices and entities are built live, including the
  diagnostic sensor for a control type this integration does not know; a
  reload happens only when a kept control's type changes or a structure
  section the platforms read moves (audit M4).
- The taken-over compatibility aliases under the old `loxone` name now react
  to every config-entry signal — a legacy entry added or disabled re-decides
  them at once, not only at start and entry setup — and their whole lifecycle
  lives in one function of `takeover/shims.py`, the seam the custom overlay
  will take over (audit M2).
- The health pass now runs as one coordinator (`coordinator.py`); the refusal
  of the `/jdev/sys/info` read raises one repair issue and is logged once
  instead of every pass, and the health pass keeps reporting the failure until
  the read succeeds again instead of logging a false "recovered" line (audit M6).
- Entity states no longer carry the five attributes that never change
  (`uuid`, `device_type`, `state_uuid`, `room`, `category`): the three
  technical ones travel in the device's diagnostics download now, `room` and
  `category` (project names) stay out of diagnostics, and states keep only the
  lock attributes
  and each platform's own. An entry taken over from the old integration keeps
  all eight on its states while *Legacy compatibility* is on, so automations
  written against the old attributes are unaffected until it is switched off
  (owner decision D-4, audit M3).
- Reconfigure only moves an entry to another address of the *same* Miniserver:
  when another serial answers at the typed address the flow aborts
  `unique_id_mismatch` before any login, and the replace path added in P.18
  (a nested second flow that disabled the old entry and handed the new box to
  the user flow) is gone; the hardware swap is the `miniserver_replaced`
  repair's job (owner decision D-3, audit M1).
- The user-facing documentation names no internal check or work-package ids
  any more; each limitation says in plain words which hardware evidence it
  waits for.
- The core-layout tests patch one plain place per seam (WP-P.23a, core
  review M6 and minor 2); no user-visible change. The session seam is
  `entry.MiniserverClient` — the one constructor call `build_session`
  makes — so the real session builder (identity, 401 ledger, TLS choice)
  still runs under test and only the client is the library's in-memory
  fake; that spelling resolves to the same module object in a core
  checkout and in the local alias run, so `conftest.py`'s
  `flow_module`/`init_module`/`runtime_module` probing, the `_core`
  fallback and the custom-build logger spelling are gone. The four
  helpers `__init__.py` imports from `entry.py` (`build_session`,
  `auth_failure_key`, `async_run_session`, `SessionEvents`) are public
  now.

- PR 1's core export is cut to what PR 1 actually runs (WP-P.23a, core
  review B2, M6-adjacent minors 1 and the page metadata); no
  user-visible change, source structure and export metadata only.
  `features.py` and `extension.py` are retimed to rows 8 and 18 (their
  call sites carry `# feature:` markers, the later modules import them
  so the overlay could not take them), the domain hooks
  (`CONFIG_SCHEMA`, `async_setup`, `async_get_options_flow`,
  `async_remove_config_entry_device`, `async_get_supported_subentry_types`)
  are member-timed to their rows, the entity's legacy-compat members ride
  row 21, and `registry.py`'s runtime rows lose the `live_checks`,
  `evidence` and `notes` columns — the supported-types page reads that
  metadata from a generator-side table instead, byte for byte. The
  module-level contract assert in `switch.py` became a test. PR 1's
  export went 4332 to 3768 lines.

### Fixed

- A Message Center warning with raw severity 2 no longer opens a repair issue:
  repair issues now follow aioloxone's severity class, so only errors and
  critical entries mirror.

- Use Home Assistant's suggested values to refill connection forms.

- A ventilation without an indoor sensor no longer gets an indoor temperature
  sensor that stays *unknown*: the sensor appears once the block reports a real
  reading. Once it exists (or an earlier version created it) it stays, with its
  entity id and history: a `-99` from the block shows *unknown* instead of
  removing it. A block removed from the Loxone program before its first reading
  gets no indoor sensor afterwards.

- A device that has no entities can now be deleted from its device page even
  while its block is still in the Loxone program, instead of Home Assistant
  answering that the integration rejected it; such devices are also removed
  automatically at startup. Neither path removes a device that still carries an
  entity, that another device (of any integration) is listed under, that has
  a child device, or that
  Home Assistant split from a device shared with another integration, and
  neither removes anything while a takeover review is open. The automatic
  cleanup of a device whose block left the Loxone program follows the same
  rule: it keeps a device that an entity or another device still uses.

- Device cleanup no longer uses a Home Assistant device-registry option that is
  deprecated for 2027.8, so Home Assistant 2026.12 logs no warning for it.

- A weather entity no longer stays *unknown* for good on a Miniserver that
  sends no weather data. After a restart or reload it appears with the first
  weather table, under the same entity id and with its history; until then
  Home Assistant lists it as no longer provided, and you can delete it on a
  Miniserver that never sends weather data. A weather entity is removed
  automatically once the Loxone program no longer has a weather service.
  A weather table that arrives before the weather platform is ready is no
  longer dropped: the entity appears with it instead of waiting for the next.

- The **Miniserver replaced** repair shows **Failed to connect** and stays open
  when the Miniserver reports no serial, instead of ending with an
  untranslated error.

- The English setup form now uses Home Assistant's **Failed to connect**,
  **Invalid authentication**, and **Unexpected error** messages. The
  troubleshooting hints are in the integration guide.

- Shorten the host and HTTPS field descriptions for setup and reconfiguration.

- Align the staged Home Assistant Core exports with the platform and planner
  features, translations, and quality claims that each pull request ships.

- Simplify the Core setup planner and session event dispatch.

- Remove unreachable fallbacks from Core exports and the custom build.

- Home Assistant no longer logs the warning
  `The deprecated alias UNDEFINED was used from loxone_miniserver …` at startup.

- Explain the Miniserver's MAC connection in the first Core export, use the
  device registry's default for unset area suggestions, and simplify the Core
  connection form and setup logic.

- A ventilation timer profile that states no interval is no longer an internal
  error: the fan still offers it as a preset, and selecting it is refused with
  the profile's name and the missing interval, sending nothing. The library
  reports an interval the project does not state as empty rather than as zero,
  and the fan now reads it that way (WP-I.4).

- The *Miniserver replaced* repair card, its form and errors, the matching
  setup error and the "a different Miniserver answered" abort of the
  reconfigure step are now in Dutch, German and Czech instead of English; the
  reconfigure description in those languages points to the repair the entry
  offers.

- The takeover review now shows an empty list as "none" in your language
  (Dutch "geen", German "keine", Czech "žádné") instead of the English word,
  also for a takeover done with an earlier release. The Dutch texts now call a
  Home Assistant area a "ruimte" throughout, and the replaced-Miniserver
  texts say plainly that you enter the password of the account on the new
  Miniserver.

- Every word of a finding line in the takeover review is now in your language
  too: the action path ("bij ..." in Dutch, "unter ..." in German, "na cestě
  ..." in Czech), the store a leftover record lives in (the entity registry, or
  the old Loxone groups), the sentence that names a `sensor:`-style leftover
  of the old YAML platform, the field list that an old token refresh passed,
  the option or state a sun-automation select still carries, and the sentence
  that names a read of the legacy `platform` attribute. English is unchanged.

- The *Miniserver replaced* repair form now shows a readable text for every
  error it can raise (a blocked or disabled user and too old firmware
  included), and its "already configured" message names the serial; the
  reconfigure step no longer promises a question it does not ask.
- Adding or removing a value link no longer writes the linked value into the
  house twice: the structure-change watcher no longer schedules a second
  entry reload while an unload driven by the same change is in flight (found
  while landing M6; the double reload and the second physical write were
  present since value links landed).
- A config entry unload no longer races itself into a double reload through
  the same path.
- Mistyped legacy compatibility events and a self-healing structure cache
  read log at info instead of warning; the service error table returns its
  translated error on every branch, so the failing command is in the
  exception chain; the config flow validates through one broad catch that
  keeps aborts and the replacement seam on their control flow (audit m2, m4,
  m6).
- A writable switch, button or scene row without its command builder, or a
  generic event row without an edge rule, now fails at import instead of
  raising at the first command (audit m9).

## 0.1.0-beta.1 - 2026-12-03

The first beta. The integration connects to a Loxone Miniserver over the
Miniserver's own websocket (through `aioloxone` 0.1.0), builds entities for 41
control types, and can take over an existing `loxone` (PyLoxone) setup: every
moved entity keeps its entity id and its history, and the old entry stays as
the way back until you finish the takeover. It needs Home Assistant 2026.11.0
or later. Install it from the release zip and keep a backup; not every control
type has been checked on real hardware yet (`LIVE-CHECKS.md` lists which have).

### Added

- Requires `aioloxone` 0.1.0, the library's first release on PyPI
  (`manifest.json` and `pyproject.toml` pin `aioloxone==0.1.0`). CI checks
  the library out at the `v0.1.0` tag instead of `main`, so tests run
  against the code Home Assistant installs, and
  `scripts/check-aioloxone-ref.sh` now resolves an annotated tag such as
  `v0.1.0` to its commit instead of failing.

- Connects to the Miniserver; the Miniserver appears as a device (WP-B.3).
  A config entry now logs in through `aioloxone` on Home Assistant's own
  aiohttp session, registers the Miniserver as a hub device named after the
  house, with its serial, model and firmware and no MAC or IP connection
  (owner decision O1), and starts the push stream only once the platforms are
  set up. An unreachable Miniserver is retried quietly, refused credentials
  start the reauthentication flow, and firmware older than 10.2 stops with a
  clear error instead of a reauthentication loop. A lost connection is logged
  once at info, and so is its return. A refreshed token is saved into the
  entry without reloading it; the token is revoked on the Miniserver only
  when the integration is removed, never on a reload.
- Setup, discovery, reauthentication, reconfiguration and options (WP-B.4).
  The Miniserver is added from a form that logs in before it saves anything
  and names each problem it meets: a wrong password, a blocked or disabled
  user, an unreachable or invalid address, firmware older than 10.2. The
  certificate check is asked for only when HTTPS is chosen. The Miniserver's
  serial identifies the entry, in whichever spelling it is stored, so the same
  Miniserver cannot be added twice. A Miniserver that appears on the network
  is offered as a discovery and asks only for its credentials; a configured
  one whose IP address changes has its entry follow it, but a host name is
  never replaced by an address. Refused credentials are fixed by entering the
  password again, and host, port and HTTPS can be changed without removing
  the entry, as long as the same Miniserver answers. The options cover circuit
  lights, mood scenes, the secured-alarm code format, the room controller's
  automatic mode, the ventilation override duration and area creation; the
  legacy "generate groups" and "scene delay" options are gone.
- The machinery every platform builds on (WP-B.5, developer-facing). A
  declarative control registry (`registry.py`) turns Loxone controls into
  entities from each platform module's `SCHEMAS`; one generic entity
  (`entity.py`) subscribes per state uuid, writes a state only when a value
  changed, stays unknown until the Miniserver reports a value, goes
  unavailable with the connection or when its control leaves the structure,
  and carries the eight shared attributes, including who holds a lock. Every
  command goes through one awaited path (`commands.py`) that refuses a locked
  or read-only control before sending and raises a translated error on any
  failure. Every unique id comes from one module (`unique_ids.py`) in the
  frozen shapes a takeover needs, without a serial prefix. Each control gets
  one device linked to the Miniserver; a lighting-controller circuit rides its
  controller's device. Rooms become areas only through the integration's own
  area rule, never through `suggested_area`. Twenty platform modules ship
  empty, and `tests/snapshots/entity_names.json` with
  `tests/parity/` holds the frozen identity list each platform package
  delivers against ("Adding a control type" in `docs/development.md`).
- Lights (WP-B.6). A lighting controller is a light whose on/off follows
  its active moods, then its circuits, then its master brightness, and reads
  *unknown* rather than *off* until the Miniserver reports any of them. Its
  moods are the light's effects, under the names given in Loxone Config;
  choosing one plays that mood, turning the light off plays the off mood, and
  a plain turn-on plays the "all on" mood when the controller has one. A
  controller with a master brightness is a brightness light: the live check
  showed that a write at the controller's master dims the whole room
  (`LC-I.F8-1`, 2026-11-20), so it reads its brightness from the master and
  sends a brightness to the master's own address; a controller without one
  stays on/off. Dimmers, EIB dimmers and the
  circuits of a controller (only when the circuit option is on, on the
  controller's own device) follow the dimmer's own minimum and maximum, so a
  low brightness never turns the light off; colour circuits offer colour and
  colour temperature, or colour temperature only for tunable white, within
  the picker's own Kelvin range; a scene light (`LightsceneRGB`) switches on
  and off only until its colour command is known (`F#22`). A light shows what
  the Miniserver reports, never what it was asked for.
- Options that switch entities off now clean up after themselves (WP-B.5
  follow-up F1/F4). Turning the circuit-light option off removes the circuit
  lights on the reload instead of leaving them behind as unavailable entries,
  and a device is only created for a Loxone block that actually gets an
  entity, so an intercom no longer appears as an empty device. For platform
  authors: a registry row can now carry a parent-aware test and an
  entry-option gate, and every entry is planned once, so its devices, its
  entities and its list of unsupported blocks always agree ("Adding a
  control type" in `docs/development.md`).
- Scenes (WP-B.7). Every mood of a lighting controller (`LightControllerV2`)
  is a scene — the *Off* and *All off* moods included — shown exactly as the
  project names them, created as soon as the controller sends its mood list
  and followed live while moods are added, renamed or removed; a mood that
  leaves and comes back finds its scene under the same id and entity id
  again. A push button configured as a scene in the project (`Pushbutton`
  type 511) becomes a scene whose work happens inside the Loxone program.
  Scenes are commands, not bus traffic: activation sends `changeTo/<mood>`
  or `pulse`, awaits the reply, publishes nothing of its own, reproduces
  none of the legacy integration's scene delay, and shows no state the
  Miniserver has not reported; a refused activation is reported to the
  caller. The "Generate scenes" option (on by default) gates them all: off
  removes every scene, on again restores them under their old ids.
- Covers (WP-B.8). Blinds, shutters and curtains (`Jalousie`), gates and
  garage doors (`Gate`) and motorised windows (`Window`) are covers. A
  blind's position and slats are shown the Home Assistant way round (100 is
  fully open) and sent in the Miniserver's own orientation; slats exist only
  on a blind, and a slat command is sent exactly as asked, never nudged by a
  fraction to defeat a repeat. Stop always stops, on every cover, and never
  turns into the opposite direction. A gate shows its position, but cannot
  be moved to one until a live check confirms the gate's position command
  (`LC-R.5a-5`); open, close and stop work. The device class follows the
  drive type configured in Loxone Config, and a type the documentation does
  not name gets no class rather than a guessed one (no "awning"). A blind
  configured as automatic shading can switch its sun automation on and off
  and start a one-shot shade move, ready for the cover actions to come
  (WP-B.28), and shows whether the automation is on, its text, its target,
  the safety shutdown and the movement lock as attributes. Position,
  motion and closed stay unknown until the Miniserver reports them.
- Climate (WP-B.9). Room controllers (`IRoomControllerV2`), the legacy room
  controller (`IRoomController`) and air-conditioning units (`AcControl`) are
  thermostats. Temperatures are reported in the Miniserver's own unit through
  Home Assistant 2026.11's native temperature properties, so a Fahrenheit
  Miniserver is converted by Home Assistant, and a label with an "F" in it no
  longer flips a Celsius controller. A room controller offers only the modes
  its configuration allows; every automatic operating mode shows as *auto*,
  and what it is doing right now (preheating, cooling, idle, off) is the
  action. Setting *auto* uses the automatic mode chosen in the options;
  *heat* and *cool* are shown but cannot be set from Home Assistant until a
  live check confirms which operating mode they should send (`LC-I.G11-2`). A
  target sent together with a mode is planned for that mode, and a refused
  request sends nothing at all. The
  presets are the controller's own timer modes by their own names, plus
  *Schedule*, and a read-only *Custom* while the schedule or the app sets a
  temperature. An override started from a preset now ends on its own, when
  it is stopped or the schedule takes over: the override-duration option is
  gone (`docs/decisions/B.9-irc-override-until.md`). The economy and the
  building-protection temperatures are shown but cannot yet be changed from
  Home Assistant, and say why (`LC-I.G11-1`, `LC-A.11-7`). The legacy room
  controller is read-only until its commands are confirmed on hardware
  (`F#4`). An air-conditioning unit offers the modes, fan speeds and airflow
  directions it publishes, and no fan or swing control when it publishes
  none. Mode, preset and targets show what the Miniserver reports, never what
  was asked for, and stay unknown until reported.
- Ventilation works again (WP-B.10). A Loxone ventilation is a fan whose
  speed is the speed the Miniserver reports, *unknown* until it does. Setting
  a speed starts a timed override in the ventilation's current airflow mode
  that returns to automatic after the ventilation override duration from the
  options (one hour by default), exactly as the Loxone app's manual timer
  does; 0 % is such an override too, not a permanent stop. When the current
  airflow mode is not known yet, the speed change is refused with the reason
  instead of guessing a mode. The presets are "Automatic", which ends any
  override, and the ventilation's own timer profiles under the names given
  in Loxone Config; the active preset follows what the Miniserver reports.
  The legacy presets (Low, Medium, High, Auto, Away) are gone: their mode
  command does nothing on a real ventilation (`F#2`). The fan cannot be
  switched on or off until a live check shows a command that stops the unit
  for good (`LC-R.5a-3`). Its presence input is a binary sensor (WP-B.13)
  and its readings are sensors (WP-B.11); an old `fan.…` presence entity id,
  where one survives from a very old version, is not continued.
- Switches (WP-B.14). Loxone switches, timed switches, an intercom's mute,
  a room controller's comfort override, a lighting controller's presence
  detection and an audio zone's presence simulation are switches; the
  override and presence toggles are settings, filed under the device's
  configuration. A switch reads *unknown* until the Miniserver reports it
  and never shows what it was asked for. A stairwell timer is turned on with
  its impulse, a comfort timer with permanent on, and a timer that does not
  say which kind it is refuses to turn on rather than guess (`LC-I.F8-3`);
  its remaining and configured time are attributes. The comfort override
  reads on only for the owner's own comfort override, not for an override
  caused by presence, a window or load shedding; the presence toggles follow
  both permission bits, and an audio zone gets one only when its permission
  allows presence.
- Sensors (WP-B.11; the energy blocks are WP-B.12). Virtual analog
  values get their unit, device class, state class and display precision
  from the format written in Loxone Config, through one table: a whole unit
  token is matched, never a letter inside a label, a bare `°` follows the
  Miniserver's temperature unit, an energy or volume value is a running total
  only when its name says it is a meter or counter, and a text format carries
  no numeric state class; -1 is a reading like any other. Text and status
  blocks show their text, the status icon and colour as attributes. Room
  controllers add comfort temperature, the new comfort temperature for
  cooling and a translated override reason; a climate controller counts the
  rooms asking for heat or cold; the window monitor shows each window's
  position on the window's own device and its counters on the monitor; a
  tracker shows its entries, also when it sits inside an alarm; a
  ventilation unit shows its readings (temperatures, humidity, air quality,
  limits, override end, reason, airflow mode, service message) as sensors
  of its own, the less used ones disabled. The NFC reader shows who
  authenticated last, when its codes were last changed, when it was last
  used and, disabled by default, its device state decoded as a bitmap
  (online/offline plus flags such as "NFC unavailable"); codes, tags and the
  reader's event text never reach a state, attribute, event or log line.
  The Miniserver itself shows its notification text, the message centre's
  most severe open entry (fetched once each time the Miniserver says the
  entries changed, never on a timer), its firmware, messages in and out per
  minute and, disabled by default, the last keep-alive reply. A presence
  detector's illuminance or noise sensor is created only when the block
  actually advertises such a state, which no known block does (`F#23`): the
  path is kept guarded so a taken-over sensor survives, it is not a feature.
- The energy blocks read their own states (WP-B.12). A meter (`Meter`) now
  shows what it actually reports, register by register, each
  with the unit, display precision and format detail written for that register
  in Loxone Config: current power, total energy, export energy (its own
  `totalFormatNeg`, falling back to the total's format and then to a bare
  number with no unit rather than a guessed one), and a storage meter's level as
  a percentage of its configured capacity — `battery`, never an energy counter,
  and reported unclamped when the storage is over full. The day, week, month and
  year totals appear disabled by default, because they restate energy the
  running total already carries. A storage register becomes that percentage
  only on a block that says it is storage (`details.type` storage) and carries a
  positive capacity: the same register on a one- or two-direction meter, on a
  meter with any other type text, or on one whose capacity is zero or negative,
  is the plain number it reports. An energy manager (`EnergyManager2`) shows grid,
  provided and consumed power and its state of charge, with its minimum charge
  level and maximum power as disabled configuration readings, and no maximum
  power card at all when the block says it will not accept one. A backup power
  unit (`PowerUnit`) shows output power, one charge-power sensor per output it
  reports, its battery level, and the moment the backup supply is expected to
  end (no reading is a 1970 card); its fuse and device-state bitmasks are
  attributes, never numbers. A wallbox (`Wallbox2`, and the older spelling
  `Wallbox`) shows power, energy, the charge-power limit, and the price per hour
  and per kWh — a price carries no unit and no device class unless the whole
  unit text of its format is one bare currency (a rate such as `%.2f € / kWh`
  stays a plain number), the documented "no price" value −1337 shows as unknown, and
  the current charging session is an attribute on the power sensor, not an
  entity. No energy sensor starts at zero: they are unknown until the Miniserver
  reports a value, and a meter that only reports power stays a power sensor for
  Home Assistant's own Energy-dashboard derivation. A meter whose type text is
  the label old meter objects carry, or any free-form text, shows that text on
  its device card (`Legacy Meter`); the other meters show `Meter`.
- Binary sensors (WP-B.13). A digital status (`InfoOnlyDigital`) becomes a binary
  sensor that is *unknown* until the Miniserver reports it, keeps what it last
  knew when a value carries no information, and takes its device class from the
  block's own on/off texts or its category — "Open"/"Closed" is an opening, "Door
  open" a door — while a block whose wording this integration does not know gets
  no class at all rather than a guessed one (`F#16`). A presence detector
  (`PresenceDetector`) is a *presence* sensor, never *occupancy*. A smoke
  detector (`SmokeAlarm`) follows its level, so a pre-alarm reads as on, and is
  classed by the causes its block can report: `smoke`, `moisture`, `heat` or
  `problem` for a block that reports only smoke, water, over-temperature or an
  arc fault, and `smoke` — the class a taken-over install already carries for it
  — when it reports several or none; the causes it reports
  right now are an attribute on the detector, and each cause it *can* report gets
  its own diagnostic sensor, off by default, that answers "what set it off"
  afterwards. A ventilation's presence input is a binary sensor beside its fan,
  keyed on the presence state's own uuid: a very old install that carries that
  reading as a `fan.*` entity keeps it — this integration neither moves nor renames
  it (the domain difference is a parity exception in the takeover work), it simply
  publishes the reading where it belongs, next to the fan entity.
  The contacts of a window monitor are sensors on a device of their own — one per
  contact, whichever monitor reports it, on when tilted or open, unavailable when
  the monitor says that sensor is offline — and a contact grows its *lock* sensor
  (on when unlocked) only once its hardware has reported a lock bit. A lockable
  control grows no sensor of its own: `locked`, `locked_by` and `lock_reason`
  stay attributes of the entities it already has. An install that still holds an
  old `-locked` binary sensor keeps it as it is: this integration never builds that
  id (it is unregistered in `storage-layout.md` §3), renames nothing, and reports
  the same fact as attributes instead — which houses still hold one is `LC-I.F7-2`.
- Buttons (WP-B.15). A plain push button (`Pushbutton`) is a button whose press
  sends the same impulse the Loxone input itself sends; a push button of type 511
  is delivered as a scene instead, not as a button. The outputs of an
  intercom (`Intercom`, `IntercomV2`) — a door lock is the usual one — are buttons
  on the intercom's device, pressed through the output's own uuid, and both
  intercom generations get an *Answer* button whose press stops the bell (`F#17`). A rocker input (`UpDownDigital`) gets an *Up* and a
  *Down* button that send the rocker's up and down pulse (`F#18`, `LC-R.5a-9`).
  A smoke detector (`SmokeAlarm`) gets a *Mute siren* and a *Confirm alarm* button
  when its block lists causes it can report, and none when it lists none
  (`LC-B.15-1`). An
  alarm block (`Alarm`) gets an *Acknowledge* button only when it does not ask for
  a code: a press cannot carry one, so a secured alarm stays acknowledged where it
  is acknowledged today, not here. A ventilation gets an *Acknowledge filter
  change* button. No button guesses a state: every one of them stays *unknown*,
  and availability follows the connection alone; a locked control refuses the
  press with its usual translated error, and a read-only control gets no button.
- Event entities (WP-B.16). Events are edges, never levels: an entity created while
  the value is already on, a reconnect that replays the state tables, and a
  structure redeploy all set a baseline and fire nothing. An intercom
  (`Intercom`, `IntercomV2`) grows a *Doorbell* event that fires `ring` on a new
  ringing edge of `bell` (`F#17`, re-triggers are `LC-R.5a-1`). An NFC keypad
  (`NfcCodeTouch`) grows an *Access* event: one history request
  per `historyDate` change — `codeDate` changes fire nothing — classified into
  `access_granted`, `access_denied` or `access_first_factor` through the library's
  history decode, with one neutral `access` event when the reader refuses the
  request; the user name is the only person-bearing attribute, and `lastcode`,
  `lasttag`, `lastid` and the raw `events` state reach no state, attribute, event
  or snapshot (`F#21`, `LC-A.10-4`). This access event replaces the legacy domain's
  `loxone_nfc_auth` bus event; the opt-in legacy shim is WP-C.6. A `Tracker` grows
  an *Entries* event with one `entry` event per new line (`F#17`, `LC-A.10-5`) and
  a `Pushbutton` — every one that is not a scene, intercom outputs included — a *Press* event; both are disabled by default because they
  are chatty. An `Alarm` grows an *Alarm* event (`alarm` with the level, and
  `cleared`; `LC-B.16-1`), and the connection itself a hub *Notifications* event
  that fires once per new notification with its title, message and level and treats
  the first list after a connect as a baseline. No event entity assumes a state
  from a command or a push it did not see: the entity state stays the honest last
  known value.
- The test harness for every later package: `tests/conftest.py` binds the
  library's Miniserver harness to the synthetic fixture house
  `tests/fixtures/LoxAPP3.json` (documented in `docs/development.md`, "Test
  harness").

- The test-toolchain switch-over to Home Assistant's own
  `pytest-homeassistant` plugin (WP-I.2), delivered as five owner patches
  under `docs/provenance/proposed-patches/`, **unapplied only because every
  file they touch is owner-only** (`.github/`, `pyproject.toml`, `uv.lock`,
  `requirements/`, `AGENTS.md`): `pytest-homeassistant==2026.11.0` final has
  been on PyPI since 2026-11-05 (the 2020 `0.1.0`-`0.1.3` squat on that name
  is still there and still unrelated, which is why the pin is always exact):
  `I.2-imports.patch` (the five test imports, and
  `test_toolchain_meets_floor` loses its skip-with-switch-over branch and the
  `HA_REQUIRE_FLOOR` opt-in, so a below-floor toolchain fails everywhere
  instead of skipping), `I.2-uv-lock-switch.patch` (dependency swap, the
  plugin's `pytest_homeassistant.*` mypy override, `-p no:respx`,
  `requirements/ha-min.txt` and the `uv.lock` hunk — Home Assistant
  2026.10.4 → 2026.11.0, phcc and its 32 exclusive dependencies gone, the
  2026.11 `httpx2` chain in, locked against library `main` `fd545dd`; re-cut
  2026-11-06 for the final, so the owner no longer runs `uv lock`),
  `I.2-ci-matrix.patch` (`min` installs the floor and
  every matrix row refuses a leftover phcc; `beta` installs the newest matching
  `homeassistant`+`pytest-homeassistant` **pair** because the plugin pins its
  Home Assistant; the `HA_REQUIRE_FLOOR` env and the beta import-order wrapper
  are retired) and `I.2-agents-md.patch` (the "Never" rule: never phcc at all,
  never beside the plugin, always an exact pin). Until they are applied the
  committed lock still resolves Home Assistant 2026.10.4, the CI `min` row is
  red by design and the floor test still skips — `docs/development.md`
  "Test toolchain" says which of those sentences is today and which is after
  the apply. Measured on a scratch copy of this branch with the four patches
  applied and `uv sync --frozen` run (the patched tree, not the branch as
  committed): 135 passed / 24 skipped on `homeassistant` 2026.11.0 with plugin
  2026.11.0, and `pytest -p respx` reproduces the
  `httpx2.alias_httpx()` `RuntimeError` that `-p no:respx` prevents.

- `I.3-ci-beta-newer-than-latest.patch` (WP-I.3) fixes finding 8 of the
  WP-I.2 report: with the 2026.11.0 final locked, the `beta` row's "newest
  pre-release of the pair" selector still answers `2026.11.0b6`, so CI
  installed and reported a Home Assistant **older** than the `latest` row. The
  row now runs only when that pre-release is newer than the newest final
  release of the pair - the decision lives in `scripts/beta_pair.py`
  (`packaging.version`, PEP 440, unit-tested in `tests/test_beta_pair.py` on
  this branch), while the `.github/workflows/ci.yaml` hunk is the patch. It
  applies after `I.2-ci-matrix.patch`; the shas and the one apply order are in
  `docs/provenance/proposed-patches/README.md`.

- The guard-and-skills close of WP-G.4: the push/tag hole (J-8) is closed by
  one parser — `docs/provenance/owner-patches/G.4-guard-push-global-options.patch`
  and its byte-identical library twin
  `docs/provenance/owner-patches/aioloxone/19-guard-push-global-options.patch`
  move publishing into a `publish` mode of `_policy.py` built on the same
  `git_command` the read and write rules ask, so any run of git global
  options (`git --no-pager push`, `git -P push`,
  `git --git-dir=.git --no-replace-objects push`, `git -C . tag v1`) is
  caught and listing tags stays allowed, and
  `aioloxone/19-guard-push-cases.patch` adds the eight I-15 cases to the
  library's own case script; the five vendored skills are re-vendored from
  `aioloxone` main verbatim (J-10, eleven files) and
  `test_vendored_skills_match_the_library` keeps them byte-identical to the
  sibling checkout forever. `README-G.4.md` carries the one apply order
  across both repositories and the pending `.gitleaks.toml` decision (J-15).
- The guard-parity owner patches of WP-G.5 (library findings G-13, G-17):
  `07i-agent-config-read-denies.patch` (the library patch 07's read denies
  written against this repository's agent config, its guard and plugin hunks
  verbatim) and `08i-protected-files.patch` (patch 08 with CODEOWNERS
  *appended to* the file `F.2-codeowners.patch` creates instead of created
  over it — G-13 measured that rejection), byte-identical copies of the
  library's guard patches `05`, `06`, `15` and `16`, and
  `18i-guard-parity.patch` (`scripts/guard/parity.sh` + `PARITY.sha256`, the
  same bytes the library ships, plus a `guard-parity` prek hook that hashes
  the guard directory on every commit, so drift from the content both
  repositories agreed on fails the next commit wherever it was caused).
  `docs/provenance/owner-patches/README-G.5.md` carries the one full apply
  order — F.2/F.3/G.3 then G.2/G.12, then `05 06 07i 08i 15 16 18i` —
  measured end to end on a throw-away worktree of `5722f35`: with both
  repositories' documented lists applied, the two `scripts/guard/`
  directories are byte-identical (empty `diff -rq`), and
  `NOTICE-clean-room.patch` is recorded as landed. Nothing in the shipped
  integration changes: these are pending owner patches and their docs.
- The CI follow-through of WP-G.3: `scripts/gitleaks_history.sh` (with
  `tests/test_gitleaks_history_script.py`) makes the `gitleaks-history` hook
  fail when a history scan read no commits instead of logging "0 commits
  scanned." and passing on the exit code alone (J-12), and
  `docs/provenance/owner-patches/G.3-ci-beta-row.patch` corrects the CI
  beta row — `homeassistant>=<floor>b0`, because a bare `>= <floor>` can
  never match a beta under PEP 440 (`2026.11.0b4 < 2026.11.0`), so the row
  skipped while 2026.11.0b4 sat on PyPI and would have run the final under
  the name "beta" (J-7); every row now prints
  `Home Assistant <version> (pre-release: yes|no)` and both skip notices
  name the floor, the locked version and what PyPI offers.
  `G.3-gitleaks-history-floor.patch` re-points the hook at the script;
  `docs/provenance/owner-patches/README-G.3.md` carries the full apply order
  and the owner step to refresh the 2026.11.0b0 floor venv (J-14), and
  `docs/development.md` gains the one-page phcc switch-over checklist.
- The test harness wiring of WP-G.1 (findings J-1, J-2, J-6): the library's
  `fake_miniserver` fixtures now reach the suite from one registration
  (`tests/conftest.py` plus `-p no:aioloxone` in the pytest addopts), so the
  same tests run on the uv venv and on the PYTHONPATH floor runner;
  pytest-socket's `socket_enabled` is spliced in ahead of the fake fixtures and
  for tests that request one, which lets the fake listen on loopback while a
  `connect` anywhere else is still refused; and the `config-entry-unloading`
  quality-scale check resolves the entry unload the way the entry setup is
  resolved, so a thin `__init__.py` that delegates is no longer reported as a
  defect. `docs/development.md` ("Fake Miniserver in tests") documents both.
- The honest Home Assistant test toolchain gates of WP-F.3:
  `tests/test_bootstrap.py::test_toolchain_meets_floor` gates the test
  toolchain against the `hacs.json` floor (never warns) — a green suite on
  2026.10.4 says nothing about the 2026.11 APIs the integration targets
  (I-3) — and `scripts/check-aioloxone-ref.sh` fails when
  the `aioloxone` a run imports is not the tip of the library's `main` (I-5).
  `docs/provenance/owner-patches/README-F.3.md` carries the owner patches that
  make each CI matrix row run the version its name claims: `min` fails hard
  below the floor instead of warning, `beta` installs the newest Home
  Assistant pre-release at or above the floor or skips loudly, and every row
  prints its version (I-4). Below the floor the in-suite gate skips with the
  switch-over reason by default — bare `uv run pytest` and the hooks stay
  green on a fresh clone (rule 12) — and fails on the opt-in
  `HA_REQUIRE_FLOOR=1` that only the CI `min` row sets, keeping that row red
  by design until a pytest-homeassistant-custom-component release tracks
  2026.11. WP-B.3 is gated on that switch-over; its prompt now names `ConnectionChanged` and the
  aioloxone transport spec §7.5 instead of things that do not exist (I-16).
- The CI and release gates of WP-F.2: `scripts/build_release_zip.py`
  builds the HACS zip with the integration's files at the archive root
  (deterministic, tag checked against the manifest version; I-7), tested by
  loading the HACS-extracted copy on the real `hass` fixture, and
  `docs/provenance/owner-patches/` gains patches that give CI a library
  checkout that runs (I-1), a secret scan that really reads history (I-8),
  an honest skip for HACS validation while the repository is private (I-9),
  a `CODEOWNERS`, a DCO workflow and the honest statement of which gates
  bind today (I-10) — setup and apply order in
  `docs/provenance/owner-patches/README-F.2.md`.
- The entity behaviour specification (`docs/spec/entities/`): prose, platform by
  platform, for what the integration must do — the identity and naming a takeover has
  to reproduce, the Loxone state and command names behind every entity, and an evidence
  tag on every rule (documented page, recorded live check, or an open `LC-R.5a-<n>`
  question in `LIVE-CHECKS.md`). Implementers of the platform and takeover packages work
  from these files instead of reading the legacy implementation, and each file ends with
  the behaviour the rewrite intends rather than a list of old defects.
- The Integration Quality Scale self-check: `quality_scale.yaml` now states
  the Platinum ambition rule by rule, `tests/test_quality_scale.py` re-runs
  the quality checks Home Assistant's own tooling skips for custom
  integrations (hassfest does not read a custom `quality_scale.yaml`), and
  `scripts/check_coverage.py` gates coverage per module. Each check enforces
  itself the moment its rule is flipped to `done`; two rules are `done` from
  day one (`brands`, `integration-owner`) and `docs/quality-scale.md` names
  the work package that flips every other.
- Repository created. This is the first skeleton of the rebuilt Loxone
  Miniserver integration: the domain `loxone_miniserver` loads in Home
  Assistant, and every config entry parks in "retry" with a translated
  message instead of half-working — the connection and entities arrive with
  WP-B.3 and later, so install nothing yet. The protocol library `aioloxone`
  (0.0.1, pinned) is a separate repository. The live-hardware questions the
  old PyLoxone integration collected are ported to `LIVE-CHECKS.md` as
  `F#<n>` entries; one new open question (`LC-B.1-1`, the Gen 1 DHCP OUI)
  waits on a read-only look at your router.
- The provenance gate runs in CI, report-only: `citations.py` (no citations of the
  reference project in shipped code, tests or `docs/spec/`) and `similarity.py`
  (winnowing fingerprints against a corpus built from git refs, kept as fingerprints
  only) come from the `aioloxone` repository and scan this tree on every pull
  request, uploading both reports as one artefact. `docs/provenance/README.md` says
  what each scan hunts, lists the 53 findings the first run counts and what retires
  each, and names the two changes that make the job blocking. The same page holds
  two patches for files an agent may not edit and a human applies: NOTICE, whose
  "used as the porting source" line reads as a build instruction, and a `git push`
  pattern in the agent guard that today misses `/usr/bin/git push` and
  `git -C <worktree> push` — with the 25 command lines that show the patch closes
  those seven misses while leaving `git checkout -b wip push-notes` alone.

- Dropdowns that say what the Miniserver chose (WP-B.17). A radio-button block
  offers the outputs named in the project, ordered by output number, and the
  "all off" choice only when the block itself names it; picking one sends the
  request, and the dropdown then shows only what the Miniserver reports — an
  output without a text name is skipped, and while no output is active the
  block's all-off choice is shown, or *unknown* when the block names none.
  A blind offers Off, Auto and Shade
  to switch its sun automation:
  Shade is an action, so the dropdown shows Off or Auto afterwards and updates
  when the Miniserver reports a change. A scene light's list of scenes is shown
  read-only: picking one is refused until a live check confirms which scene command
  the block accepts (`LC-R.5a-6`), and whether a scene is honoured at all is
  `F#22`. A block that is locked refuses the choice and sends nothing; a refused
  command says so. Nothing here is optimistic — a select shows only what the
  Miniserver reports, and stays unknown until it does.
- The select's frozen ids for a takeover (WP-B.17): a blind's sun automation keeps
  `<uuidAction>/sun-auto` and a scene light's scene list keeps `<uuidAction>/scene`,
  byte for byte (`storage-layout.md` §3), so an entity the old integration created
  keeps its history when that entry is taken over. A block that names no scenes
  freezes no id: the scene select exists only for a block whose details carry a
  scene list, and one that carries none gets the light and nothing else
  (`select.md` §1).
- Numbers you can set, within the limits Loxone itself defines (WP-B.18). A slider
  (`Slider`) and an analog rocker (`UpDownAnalog`) take their minimum, maximum and step
  from the block's configuration, where a step the block does not set defaults to 1; a
  value selector (`ValueSelector`) takes them from the `min`, `max` and `step` *states*,
  which Loxone can change while the house runs. Such a selector is unavailable until its
  value has been reported; a limit state that has not arrived yet keeps the 0-100 with
  step 1 placeholder, so until every limit arrives the range on offer can differ from
  the block's own, and a step is never taken from the maximum. The unit comes from the
  block's `format` detail with the sensors' rules, and the number shows the value as the
  Miniserver reported it: Home Assistant's number domain has no display precision to
  round with. Setting a number sends the bare value at the block's address, waits for the
  Miniserver's reply and changes the shown value only when the Miniserver reports one; a
  value outside the entity's own limits is refused by Home Assistant's own validation and
  nothing is sent, never rewritten into a legal number. A block that reports its value as
  invalid (`error`) makes its number unavailable until it clears, and a value selector
  that only accepts a `+` carries an `increase_only` attribute. A block whose
  configuration carries no minimum and maximum pair is skipped with one log line rather
  than given a range nobody configured. Whether such a block answers an out-of-range
  command with an error or accepts and clamps it is `LC-B.18-1`.
- Text you can read and write, one entity per virtual text input (`TextInput`,
  WP-B.19). The value is the text the block itself reports, on the block's own
  `text` state; the block's address is only the write target, and a text entity
  that listened there would stay empty (`F#31`). The length limit is the block's
  `max_length` detail — the `maxLength` spelling a configuration file may carry is
  accepted — where only a positive whole number is a limit and everything else is
  the text domain's maximum of 255; a value the Miniserver pushes longer than the
  entity's own limit is shown cut to it rather than left stale. What you type goes
  out verbatim to the library's command builder, which is the only place anything
  is escaped (library `LC-A.9-5`): a second escaper here would send `%252F` for a
  typed slash. The entity starts unknown and shows only the next text the
  Miniserver reports, never the text just written, and Home Assistant's own
  validation refuses a write longer than the block allows before anything is
  sent. A block that publishes no `text` state is unexpected: it reads its control
  address and says so once in the log. Which length spelling real files carry is
  `LC-B.19-1`, and whether the escapes the library applies are needed at all is
  the open half of `F#31` and `LC-A.9-5`: the owner's house has no text input, so
  both wait for a volunteer.
- The alarm panel, honest before it is ever sure (WP-B.20). A burglar alarm
  block becomes one alarm panel, the device's main entity, and it shows only
  what the Miniserver has reported: `unknown` after every restart until the
  block speaks — never an assumed `disarmed` — `triggered` while the alarm
  level is 1 or above whatever the armed flag says, `arming` while the exit
  delay runs (not armed yet, arm instant in the future), and `armed_home` or
  `armed_away` from the block's own movement-disabled state, not from the last
  command sent. The four arm modes collapse onto the two commands live
  hardware confirmed on 2026-09-13 (`F#1`): arm home and arm night arm *with
  movement suppressed* — you stay inside — and arm away and arm vacation leave
  movement armed; an earlier revision of the legacy integration had this the
  other way round, and its tests agreed with it. A secured alarm — the block's
  own `isSecured`, not the
  unrelated `securedDetails` flag — asks for the visualisation password on arm
  and on disarm; the code's format is the entry option, defaulting to text so
  a password with a letter is never rejected before it reaches the Miniserver
  (the check that settles it, `F#33`, stays open and needs a volunteer with a
  secured block), and an unsecured alarm asks for nothing whatever the option
  says. The code rides only the secured request: it appears in no log,
  attribute or error. There is no trigger the panel can offer (no documented
  "raise the alarm now" command exists), silencing stays the *Acknowledge*
  button rather than a panel action that would quietly answer a real
  intrusion, and whether the firing alarm drives a real panel to `triggered`
  is checked on the owner's hardware after the merge (`LC-B.20-1`). A level
  report the panel cannot read is ignored with one debug line and the last
  readable level keeps showing, so a junk value can never clear a real
  trigger; and the `arming` countdown is re-checked at the arm instant by
  Home Assistant itself, so the panel does not sit stuck in `arming` if the
  Miniserver pushes nothing when the delay ends (`LC-R.5a-12`). The
  `armed_delay` attribute is the whole window between the two timestamps
  (`nextLevelAt - armedAt`), not a seconds-remaining countdown.
- A music-server zone, with only the buttons a zone can actually press
  (WP-B.21). An `AudioZoneV2` block becomes one media player, the device's
  main entity. Its state is only ever what the zone reported: *unknown* until
  the zone first speaks, *playing*, *paused* or *idle* from its play-state
  word, *off* only when the zone's own `power` state says so (that state is
  the only power claim the zone has), and a report the player cannot read on
  that stream is ignored with one debug line, the last readable power keeps
  showing. The zone is reachable only while its music server **and** its client
  both report online, and the *reason* it is grey rides on two diagnostic
  sensors beside it — *server state* and *client state*, words straight from
  the documented code table, readable exactly when the player itself is not;
  each time a zone becomes reachable or unreachable is logged once at info.
  Volume follows one mapping (0-100 on the wire, Home Assistant's 0-1 in the
  UI, the outgoing value rounded, the pushed one divided back) and a negative
  pushed volume is *no volume*, not
  zero — that is what an externally driven zone pushes. A zone whose volume is
  wired to external up/down pulses gets a volume slider nowhere: the
  documented rule says such a zone takes steps instead of values, so it offers
  *volume up* and *volume down* only, and a direct absolute request is refused
  with a translated error rather than put silently on the wire (whether the
  zone would have taken one anyway is `LC-B.21-2`). *Stop* sends *pause* —
  no stop word exists — and afterwards the player shows what the zone pushed,
  never a painted *stopped* (`F#14` stays open until a live zone answers).
  Favourites are playable by the favourite id the zone uses but not
  enumerable (no documented list state exists; which numbers real projects
  carry is `LC-B.21-3`): `play_media` accepts content
  type `favorite` with a plain number — 0 included — and refuses a name with a
  translated error that says what to pass instead (`LC-B.21-3`). Text to
  speech rides the library's command with the text passed raw (the library
  owns the escaping); the Home Assistant action around it waits for the
  owner's `LC-R.5a-4` check and returns in a later package.
  The power button, mute, source selection, the favourites and source lists
  and now-playing metadata the legacy integration showed are **not** offered:
  Loxone documents none of these, and the open checks `F#5`-`F#7` have not
  shown them working; presence is a switch on the zone's device where the
  zone allows presence, a Bluetooth
  switch is a B.14 follow-up this integration does not offer yet, and neither
  is a media control.
  Whether the play-state words and the commands mean what the document says
  on real hardware is `LC-B.21-1`, and it needs an Audioserver — Dave's or a
  volunteer's, not the owner's house, which has none.

- Intercom cameras (WP-B.22). Every `Intercom` (v1) and every `IntercomV2`
  that reports an `address` or belongs to a trust member through
  `details.trustAddress` (v2) gets one camera, the intercom device's video
  view: `unique_id` `<uuidAction>-camera`, the name *Camera* (the device's
  camera entities share the device name per `has_entity_name`). The video
  source is read, not assembled — v1 reads `securedDetails` encrypted at every
  `CONNECTED` and substitutes the `cloudDNS`/`remoteConnect` placeholders with
  the target *this session* dialled: today only a local plain-HTTP connection
  dialled by IP address (filling the resolved IP; an HTTPS dial at an IP is
  rewritten to the DynDNS host by the library and resolves nothing) and a cloud connection that adopted the
  DynDNS host (filling the remote pair) resolve the placeholders; any other
  connection kind — a hostname dial, a Remote Connect target without an
  adopted domain — leaves the URL a placeholder and the camera without a
  source rather than a guessed one, and which kind feeds which part is an
  assumption [I] that `LC-B.22-1` asks a volunteer to record. v2 builds
  the library's stream path from the `address` state the intercom itself
  pushed, or — for a device that belongs to a trust member — from its
  `details.trustAddress`, which the local address would misroute (§2); `0`
  or empty is *no source*. The live view is proxied MJPEG
  through Home Assistant: the camera advertises no stream feature and no
  `stream_source`, so no URL and no credential ever leaves to the frontend;
  the v1 `videoInfo` pair rides the outbound request as an authorisation
  header only, the details are dropped on every disconnect and re-read when
  the connection returns, and a 401 is surfaced once, never as a stack trace
  per retry. The still follows the documented order and no further: the
  stream URL read once when it answers as `image/*`, then the `alertImage`
  from the secured details (a relative path joined onto the resolved stream
  URL — [I], settled by `LC-B.22-1`), then the first complete JPEG frame of
  the stream, waited for under a size cap and a time bound; a failure is *no
  image*, and there is **no** `/jpg/image.jpg` fallback because no document
  names that path. Availability names its reason in one info line, re-named
  only when the reason changes, and the only attribute is the v2 `device_state`
  through the library's code table. The image half of the package does not
  ship: the doorbell snapshot needs the library's capped file fetch
  (`CG-F12-3`, open) and its live behaviour (`LC-F.12-5`, open); `LC-B.22-3`
  is filed blocked with them. Which credential transport and stream
  permissions real intercoms want is `LC-B.22-1` and `LC-B.22-2` — the
  owner's house has no intercom, so both wait for a volunteer.

- The Miniserver's weather (WP-B.23). When the Miniserver's configuration
  carries a (cloud) weather service, its hub device gets one weather entity:
  the current conditions are the first entry of the pushed `actual` table
  (`weather.md` §2), and the hourly forecast is the pushed `forecast` table,
  the documented 96 hours [D Structure File v17 p. 13]. The library decodes
  the table and converts every timestamp — the platform decodes nothing and
  converts nothing a second time (the open per-entry epoch is library
  `LC-A.12-5`) — and a replaced forecast is pushed to Home Assistant's
  forecast listeners, because nothing polls this platform. The condition
  comes from the numeric weather-type id through the library's table, never
  from the localized `weatherTypeTexts`, which are in the *project's*
  language and would mislabel the entity on any non-English Loxone project;
  an id the library does not know publishes no condition and keeps the raw
  id as the `weather_type` attribute, so the wording table can be completed
  from a real capture (`LC-R.5a-14`, with library `LC-A.12-8` for the texts
  of ids 4-7). Units are read off the section's own formats through the
  shared unit rules (a bare `°` follows the Miniserver's temperature unit);
  a quantity whose format carries no unit token the integration can name is
  left unpublished rather than shown in the dashboard's default unit. The
  forecast reads its l/m²·h intensity as millimetres for the entry's hour
  (E-85), and the current conditions deliberately carry no precipitation —
  precipitation on a weather entity is an amount of water in mm, not a rate,
  and the Home Assistant weather entity has no current-conditions precipitation
  field: it spells precipitation only on the forecast entries.
  `last_update`, `weather_type` and `solar_radiation` ride as attributes,
  the entity is *unknown* until the first table arrives and *unavailable*
  while the connection is down (a drop forgets both tables, so after a
  reconnect it is *unknown* until a table arrives again), and no command is
  offered: the weather
  service is configured in Loxone Config and the Miniserver pushes. The
  previously installed integration received the weather table and threw it
  away, so there is nothing to port and no legacy entity to take over.

- Send Home Assistant values to Loxone virtual inputs without changing the
  Loxone program (WP-B.27). A **value link** is added on the integration page
  like any other option: pick a Home Assistant entity (or one of its
  attributes), pick the Loxone virtual input it should feed, and say how the
  value is reshaped on the way — multiplied and shifted for a number, `on`/`off`
  or a single `pulse` for a switch or push button, truncated to the block's own
  limit for a text input. Each link is a config subentry of its own, so it can
  be edited or removed on its own and its removal stops it dead
  (`docs/decisions/B.27-value-links.md`, D17 default — D17 is open). Only the five
  block types a virtual input is visualised as are offered as a target
  [D Structure File v17], and a control the project marks read-only or that
  logic has locked is never offered, because the Miniserver ignores a command to
  a locked control and a link that quietly did nothing would be a trap
  (`foundation.md` §5). Everything goes out through the documented websocket
  command API — never FTP, never a change to the customer's program, which is
  what the tools that fill this need today do (rework proposal §5.3, research R6
  §5.2). An unknown or unavailable source sends nothing, a value that did not
  change is not sent again, a burst is held to the link's minimum interval
  (5 s by default) with only its newest value kept, nothing is sent while the
  Miniserver is unreachable, and the current value goes out once more after
  every reconnect so a dropped socket cannot leave a virtual input on a value
  Home Assistant no longer holds. Every send is read back — a reply of `Code
  200` proves nothing (`foundation.md` §4) — and a send the Miniserver accepts
  without ever showing the value back reads `unconfirmed` on the link's own
  diagnostic sensor from the first such send (three in a row also warn the log
  once), disabled by default, on the target control's device,
  rather than as a repair issue, because a program that consumes a value
  without echoing it produces the same picture and has nothing to fix.
- The integration can now recognise existing Loxone installations (WP-C.1);
  the takeover itself follows. Stored entries of the old `loxone` domain are
  read and classified without loading that integration - upstream v1-v3 and
  v4, the stamped v5 shape, and the smartmacherei distribution, which is
  refused with a clear reason for now - and their credentials and serial are
  handed to the flow without ever copying the old session token.
- The takeover itself now has its flow steps (WP-C.2); moving the entities
  and devices follows. Adding the integration offers a second path beside the
  plain setup: pick a stored legacy entry by its title, address and writer,
  and confirm on a summary that says what the takeover will do. The copied
  password is tried against the Miniserver before anything changes, and a
  refused one lands on a credentials form rather than an error: it pre-fills
  the user name but never the password, and leaving that field empty keeps
  the password in use so far - as long as the address is the stored one,
  after a corrected address the password must be typed again. A Miniserver
  that answers with another serial than the legacy entry's is refused as a
  different Miniserver, nothing taken over. On a connection error the form
  also offers the address, so a moved Miniserver is correctable right there.
  The new entry is created from the credentials alone - the old session token
  is never copied - and the useful legacy options (circuit lights, mood
  scenes, the alarm code format) carry over with their stored values. The
  smartmacherei distribution and legacy shapes this takeover does not know
  are refused with their reason named. When an entry already covers this
  Miniserver the flow offers to merge into it instead of creating a
  duplicate - also when that entry appears while the confirm form stands
  open, such as its own discovery card confirmed first: the takeover is
  recorded on the existing entry, the legacy entry is disabled and Home
  Assistant is asked to reload the existing one. The legacy entry is only
  disabled once the last check has passed, anything failing after that
  restores it - one the user had disabled themselves stays disabled - and a
  form whose stored entry was deleted while it stood open aborts with
  nothing done.
- The takeover now moves the old records instead of recreating them
  (WP-C.3). On the first start of a taken-over entry every entity and device
  of the legacy entry moves under the new one: the entity id, the history,
  the statistics, the owner's renames, aliases, areas, labels and overrides
  all ride the same registry record and survive verbatim, and unique ids
  - in every stored format, separators included - are kept byte for byte
  (owner decision D16), because on the fixtures and captures this takeover
  was designed against the ids carry no serial prefix and can therefore
  never collide across two Miniservers; an install that proves otherwise - a
  second Miniserver running a copy of the same project - stops at the
  takeover's conflict repair, which names the id and moves nothing at all,
  not at a rewritten id. Before
  anything moves the whole legacy house is snapshotted into `.storage`,
  never overwritten, so the rollback C.6 builds on has the pre-takeover
  state. Records the new integration does not continue (a text sensor whose
  block is now a text entity, a control generation the plan models
  differently) are kept, not deleted - entity id and history intact - and
  each is named, with its reason, on a review issue the takeover leaves
  behind; so is a v4
  entry's option set, which lost four keys the old writer never stored. If
  an install had already added the new integration before taking over, the
  duplicate it created loses to the moved original - entity and device -
  never the other way round, and each such removal is named on the same
  review. Devices that cannot move (a device with child devices, an identity
  a child device of the new entry holds) are named there too, not forced -
  and the entities riding such a device stay on it rather than be re-homed
  onto a fresh device and orphan the owner's device placement; each refusal
  is named on the review as well. Records of rows the entry's own options
  switched off - light sub-circuits with the sub-control option off, and
  every install that kept its options at their old defaults - survive the
  adopting boot: like the sweep for controls gone from the structure, the
  option sweep waits for the review to close, and the review names these
  records as option-disabled, so the owner decides between the option and
  the history. A
  leftover `platform: loxone` in configuration.yaml raises its own repair.
  And while the old entry is still enabled the takeover refuses to run
  rather than race it for the same Miniserver: setup aborts with a named
  reason, nothing is half-moved, and the next start retries.
- The takeover review is now the automation and script scanner (WP-C.5). The
  review issue a finished takeover leaves behind no longer says "unknown":
  once Home Assistant has started, again on every automation reload and a
  short moment after every `script.reload`, the install is scanned -
  read-only, from the configs Home Assistant has already
  loaded, never from the YAML files - and the issue lists what still depends
  on the old integration, each item a link to the editor that fixes it: calls
  of the old service names (with the new action named on the line), triggers
  on the four old events, events fired for the old listener, templates that
  read facts of the old interface, the old auto-created groups - referenced
  from a config or dropped by the takeover (the new integration makes none:
  the room is the area, and a dropped group names that area on its line only
  when all its member devices share one), triggers reading
  event data keys the compatibility bridge does not replay, sun-automation
  selects still carrying the stored `Off`/`Auto`/`Shade` values (renamed to
  `off`/`auto`/`shade`, taken-over selects only), leftover `platform: loxone`
  YAML entities, and the records the takeover did not continue. Automations
  that fail validation are scanned too, blueprint instances keep their edit
  link through the substitution, and items without an id are named by alias
  and file. The issue now has a Submit button: it re-scans, and closes when
  the list, the "could not move" refusals and the accepted notices - the
  "not continued" records and the dropped groups, listed from a snapshot the
  adoption takes - are all empty; the notices alone hold it open until the
  owner has read them once, and that read survives reloads and restarts;
  only a newly found "not continued" record brings the review back. Nothing is ever renamed or rewritten: the scanner only
  reads, and the bytes of `automations.yaml`, `scripts.yaml` and
  `configuration.yaml` are proven untouched.
- The takeover can now be finished, rolled back, and it survives swapped
  hardware and copied projects (WP-C.4). Once the takeover review is closed,
  the integration raises a "takeover is finished" repair whose Fix flow
  removes the old, now-empty
  Loxone entry, asks separately - keep is the default - whether the
  pre-takeover snapshot may go with it, and then says the one thing Home
  Assistant cannot do itself: uninstall the old integration in Marketplace.
  As long as the old entry exists and its code is installed, a second
  repair offers the way back: Fix lists the counts, and confirming moves
  every entity and device back under the old entry exactly as the snapshot
  recorded them - ids, settings and identifiers verbatim - re-enables it
  and removes the new entry; the registries are then what they were, field
  for field (one core-owned field excepted: `object_id_base`, which core
  re-derives on every platform re-registration and the public registry API
  cannot clear). A takeover that ran onto an entry that already existed
  before it rolls back differently: that entry stays - as a plain one, with
  its takeover record cleared and the cards retired - and an old entry the
  owner had disabled before the takeover is handed back disabled, never
  switched on against the owner's choice. Reconfiguring an entry to an address where a *different*
  Miniserver answers no longer dead-ends: a confirmation explains that the
  entry is replaced - the new Miniserver gets a fresh entry with the same
  title and options, and the entry of the old one is removed *before* the
  new one sets up, so the controls of a copied project come back under the
  same entity ids and their history continues - and nothing is
  re-keyed anywhere, because ids that embed a serial belong to the hardware
  that wrote them (decision K-46); declining changes nothing. And when two
  Miniservers share one copied Loxone project, the second entry skips the
  controls whose ids the first one already serves, says so once in the log
  and in a repair naming the control and the other entry, instead of
  quietly stealing the first Miniserver's entities.

 - Takeover follow-ups (WP-C.4b, WP-C.4 review r2 and WP-C.9 review). Once
   the old entry is gone, the takeover review no longer keeps naming the
   fresh records the adoption had removed for the taken-over ones to
   continue: that removal refers to the old entry and dies with it, so
   Submit closes the review the way the report's own text promises and a
   takeover that hit a collision is no longer left with a review that can
   never close. When Home Assistant restarts while a rollback is running,
   enabling the takeover's entry again - not the old one - now recovers:
   once every snapshot record is back under the old entry the rollback
   finishes at that point (the new entry is removed, or a merged takeover's
   entry continues as a plain one); while records still sit under it the
   entry blocks instead of deleting them, and with the old entry disabled
   again it returns to the taken-over state and offers the rollback repair
   again; the rollback wordings say so. Replacing a
   Miniserver now carries the room-area bookkeeping over with the title and
   options, so the taken devices keep following Loxone room changes after a
   hardware swap instead of reading as owner-placed from then on; the
   the owner's value links ride over to the replacement entry with their
   ids, so their link sensors continue, and the "Miniserver replaced?"
   confirmation says what becomes of a link whose virtual input the new box no
   longer reports: it sends nothing and stays on the entry for its
   reconfigure. A replacement
   no longer dead-ends on the new box's own discovery card - the confirmed
   replacement wins over it and the card ends - and it aborts before the
   confirmation screen when the new serial belongs to another entry, and
   submitting that screen re-checks the serial before its login, so an
   aborted replacement never leaves a token valid for weeks behind on the
   new box - not even when the box was only claimed while the page stood.

 - The domain's own actions, for what no entity models (WP-B.28). Five actions
   are registered once when the integration loads and stay registered even
   after the last Miniserver is unloaded, so an automation is never left
   calling an action that has vanished — it answers that the entry is not
   loaded instead. Two are the raw escape hatch for a control this integration
   does not model: `send_command` (was `loxone.event_websocket_command`) sends
   one validated command to one control and returns the reply's LL `Code` as an
   optional response, and `send_secured_command` (was
   `loxone.event_secured_websocket_command`) rides the library's secured path
   and this integration never logs, echoes or stores the visualisation
   password — Home Assistant's own debug log and `call_service` event still
   carry call data, so the docs point the password into `secrets.yaml`. Both
   are admin-only, take exactly one target
   (a uuid, a device, an entity, or the legacy `device` field, whose old
   spelling now raises a rename repair), and refuse — without sending anything
   the Miniserver might silently ignore — an unknown uuid, a control that is
   read-only or currently locked, a device of another integration, a uuid two
   Miniservers both claim, and a malformed command value. A `Code 200` is a
   receipt, not proof the command existed: the state is still whatever the
   Miniserver pushes. Three keep the Jalousie sun-automation actions that
   existing automations call — the stateful dropdown stays the primary control,
   and these ride the same command path under the legacy names:
   `enable_sun_automation`, `disable_sun_automation` and `quick_shade` (names
   and targets kept from the legacy domain); a named gate or window gets Home
   Assistant's own "does not support this action", a named blind without the
   automation or without slats gets the cover platform's translated refusal,
   and covers that only came along with an area, a device or `all` are skipped
   silently, as Home Assistant's own feature-gated cover actions do.
   The legacy `loxone.reload`, `loxone.sync_areas`
   and `loxone.refresh_token` are deliberately **not** new actions — reload is
   Home Assistant's own entry reload, area creation is a setup pass and an
   option, and a token refreshes itself — so C.6's aliases map them elsewhere;
   that mapping is recorded in `services.py` for C.6 to register, with no logic
   of its own there.
- Structure edits follow the running integration (WP-B.25). Editing the Loxone
  program in Loxone Config and deploying it now reaches Home Assistant without a
  restart: a few seconds after the deploy settles, a new block gets its device
  and the entities this integration builds for it — the integration quietly
  reloads itself once, so it is exactly what a restart would have built — and
  a removed block loses both, within the same rules the automatic cleanup
  below sets.
  A renamed block renames its device — unless the owner renamed the device,
  which always wins — and a block whose room changed moves with it when the
  integration placed that area, never when the owner placed another. Entities
  keep working through a block whose state uuids were replaced, and stay
  unknown until the Miniserver reports a value again; nothing is assumed from
  the command that changed it. Registry objects whose Loxone uuid appears
  nowhere in the current structure file — leftovers of blocks long deleted —
  are removed at startup and after each change, compared case-insensitively
  and counting a uuid that appears only as data (a window monitor's contact)
  as present; an entry whose takeover review is still open is left alone until
  the review is resolved, and when such objects would be more than half of
  everything judged, nothing is removed at all: one warning line is logged and
  the registry waits for the next change, because a structure caught
  mid-upload says nothing about the house. A device can be deleted by hand only
  when the Miniserver no longer reports it, and the Miniserver's own device
  never. The structure file itself is downloaded only when the Miniserver
  answers a new version: a restart of an unchanged program — and the removal
  of an entry, which deletes the cached file with it — costs no download.

- Unsupported controls become visible, a selective import, and a generated
  support page (WP-B.26). A control whose **type** this integration has no
  schema for is no longer dropped in silence: each one gets one **diagnostic
  sensor, disabled by default**, on its own device, whose state is the Loxone
  type and whose attributes list the control's state *names* and never its
  values, under the frozen unique id `<uuidAction>-unsupported`. An unknown type
  raises no repair issue: for now it leaves **one debug log line per type**
  naming the type and how many controls have it, so it surfaces in the log and a
  precise "new control type" request can be filed.
  A control of a *known* type whose own
  instance builds nothing — an empty `Radio`, a `WindowMonitor` whose entity is
  its contact list — is a supported control and grows no such sensor: the
  listing is by type, not by instance. A new **Controls to import** step in the
  integration's options lists the Miniserver's rooms, control types and single
  controls with the entity count each is worth, and lets the owner exclude a
  whole room, a whole type or a single control; an excluded control builds no
  entities and its emptied devices leave on reload, and nothing is excluded by
  default (owner decision D18). `docs/supported-controls.md` is generated from
  the registry — of the 56 control types the library registers, 41 build
  entities, 6 are known but build none in 1.0 and 9 are unsupported — and a test fails when the committed page no
  longer matches the code.

- Diagnostics, system health and repairs (WP-B.29). Both diagnostics
  downloads — the whole entry and a single device — go through the one library
  redaction hook: the serial, the Miniserver and project names, room and
  control names, user names, credentials and the token never appear, NFC
  credential states (`lastcode` and friends) are not even collected, state
  values ship only as numbers — any text state (a Tracker delivery log, an
  intercom address, a text input, an NFC user) appears as a plain marker —
  and a test proves the leaks against the library's own personal-field table
  rather than a hand list, after planting names, an address and a URL, and
  screening the entry payload and **every** device of the entry. The entry
  download carries versions, firmware and Miniserver
  type, connection state and the public session counters, the token's validity
  as a relative time, a structure summary with the unsupported-type section,
  and the last health pass — close code, event-slot exhaustion, unverified
  writes, the last few health-read error kinds and the numeric `/jdev/sys/info`
  counters with the names of the children this firmware reports that the
  library does not know.
  System Health shows per entry: reachable, connected, firmware, reconnects and
  the last connect moment — keyed by entry id, never by serial or house name.
- Miniserver health sensors and the one poll (WP-B.29). `/jdev/sys/info` is a
  read the library never makes itself, so the integration owns the only timer:
  one pass every 15 minutes and one after each reconnect. Each child the box
  reports grows an integer diagnostic sensor under a **frozen** key
  (`<serial>-health_reboot_reason` …) — the set is seeded once from the
  library's known children, so neither a firmware nor a library rename can
  move a shipped id — all **disabled by default except "Reboot reason"**;
  children the library does not know stay in diagnostics without an entity.
- Repair issues (WP-B.29). Five keys, each bound to its entry (the entry id
  is part of the issue id, and Home Assistant removes them with the entry):
  **firmware too old** when the connection is refused below the 10.2 floor;
  **no event slot free** on the library's slot-exhaustion signal (close 4008),
  cleared by the next connection; **password considered unsecure** from the
  token's `unsecurePass`, with a fix button that opens the entry's
  reauthentication; **HTTPS certificate expired** from the probe; and the
  Miniserver's open Message Center entries of error or critical severity,
  mirrored with the library's own issue-id format from the entries the sensor
  already fetched — the pass itself never requests them. Checks re-validate
  through Home Assistant's issue refresh: an issue that could not be
  re-checked this round (box offline, entries never fetched) is kept instead
  of blinking, and a repair is never raised for an unconfirmed command
  write-back — that counter lives in the health pass and the log — nor for
  user rights until `LC-I.G10-1` records a decodable rights source.

 - The takeover's compatibility shims (WP-C.6). A taken-over entry starts with
   the new *Legacy compatibility* option **on** (owner decision D11; the option
   is offered on taken-over entries only) and while it is on: the eight
   `loxone.*` actions of the compatibility table answer under their old names,
   each
   one a guarded forwarder to the new equivalent — the caller's context rides
   the forwarded call, the legacy field names keep working, `loxone.reload`
   resolves a passed **legacy** entry id to the entry that took it over,
   `loxone.sync_areas` runs the room-to-area pass once honouring the call's own
   `create_areas`, and `loxone.refresh_token` is the documented no-op that
   answers success. They never register while a legacy `loxone` entry is loaded
   (that integration owns its namespace while it runs) and never over a name
   somebody else registered. The `loxone_event` bus event fires again per
   pushed value — payload exactly that one uuid's value plus the legacy entry id
   — with the five NFC credential states dropped **before** any payload is
   built, and `loxone_nfc_auth` fires on a `historyDate` edge (the same stream
   the new NFC event entity rides, F#21), carrying `uuid`, `name`, the latest
   `user`, `code_date` as ISO-8601 and the legacy `entry_id`. Events the owner
   fires — `loxone_send` and `loxone_send_secured` — are honoured again, with
   the new validation: unknown uuid, a uuid living on two Miniservers at once
   (sent to neither), or a malformed value sends nothing and logs why, and the
   visualisation password appears in no log line. Fresh entries never see any
   of it. The window is timed in releases, not days (K-49): the adoption
   records its Home Assistant release beside the takeover data (C.6 backfills
   it for entries adopted by a build that did not), and the first boot past
   that minor raises the `takeover_shims_deprecated` repair and the migration
   section of the docs — the integration never switches the shims off itself
   and names no Home Assistant version as the break: only a later
   integration release removes them, and switching the option off closes the
   repair.
   Alias registration, timing and wording decisions: `docs/decisions/C.6-shims.md`;
   the payload samples still owed by `LC-I.F7-3` and `LC-C.6-1` may correct the
   envelope before the window ever runs on a real house.
- German, Dutch and Czech (WP-B.30). Everything Home Assistant shows — the
  config, reconfiguration and repair flows, the refused-login errors, entity
  names and states, the services — now reads in German, Dutch and Czech as
  well as English. The words are this project's own: machine-assisted where a
  phrasing was plain, read through here everywhere, nothing lifted from
  another project's translation files. The string build now refuses a language
  with a missing key, so a new English string becomes a build failure rather
  than English text on a German card. All three languages are offered for
  native-speaker review.
- The takeover's attribute promise, frozen as a contract (WP-B.30,
  developer-facing). Every entity this integration builds carries a
  contract row — domain, entity id, unique id, name shape and
  disabled-by-default state from the frozen identity list, plus the
  unit, device class, state class, display precision, entity category
  and default-on state claimed for it by `storage-layout.md` §3a, the
  same oracle the takeover trusts; the energy rows of the earlier
  partial file are folded into it. The claims carry the table's own
  evidence tags: 39 of the 136 rows hold at least one claim that
  rejects on drift (5 of those also carry an inferred field that only
  warns), 27 hold only inferred [I] claims, which warn until
  `LC-I.F7-2` records what an installed registry really holds (the
  dump outranks the table — that is §3a's own rule), and 70 claim
  nothing because their §3a row has no attribute columns. A claimed
  unit, class or state class that drifts is a red test in this
  repository, never a "units changed" surprise in an owner's
  statistics after a takeover.
- The documentation site (WP-C.9, decision D12: MkDocs Material, to be
  published on GitHub Pages of the organisation once the owner enables it —
  until then it builds locally only and `manifest.json` keeps pointing at
  `docs/integration.md` on GitHub). `mkdocs.yml` builds the user pages under
  `docs/`.
  `docs/integration.md` is complete: every config-flow field and every option
  key of the storage spec, the triggers and the five actions with their
  fields, UI-first examples, the push/keepalive/reconnect data model, the
  known limitations, close-code troubleshooting and removal notes, in the
  Home Assistant template order the quality-scale test guards.
  `docs/migration.md` is the guide a legacy user follows - before, takeover,
  what stays, what to update (everything the C.5 scanner scans for, and the
  compatibility window with its end), watch and finish, roll back, the
  "not found" trap - with screenshot placeholders for the owner.
  `docs/compatibility.md` is generated by the new `scripts/gen_compat.py`
  from `docs/compat.yaml`: generation × firmware × Home Assistant, where an
  *observed* cell cites closed live checks of the protocol, a *verified* cell
  needs an end-to-end run as well, and every other cell says *untested*
  rather than hope (start: Gen 1 at 17.2.8.28, observed).
  Tests (`tests/test_docs.py`) keep docs, services.yaml, the options flow,
  the scanner's pattern list and the live-check ids in one agreement.
- The takeover end-to-end release gate and its rehearsal script (WP-C.7,
  developer-facing). The whole migration chain — a frozen legacy boot, the
  real flow, adoption, imported statistics, a registry reload with the stores'
  saved payloads read back, rollback and
  re-takeover — now runs as one suite over every fixture variant and the
  frozen identity oracle, and `scripts/takeover_dry_run.py` rehearses a
  takeover against a **copy** of a real install's `.storage` before the
  upgrade (`docs/release/takeover-dry-run.md`). No user-visible change.

### Changed

- The takeover YAML repair fires on real installs (WP-C.7, user-visible — but
  only to say the old `platform: loxone` YAML is still there). The scan of
  `configuration.yaml` now parses with Home Assistant's own YAML loader, so a
  file using `!include`, `!secret` or `!include_dir_*` — which is nearly every
  real one — is read instead of rejected.
- The takeover YAML repair also sees packages (WP-C.7 review r3, R3-L1,
  user-visible for packaged installs only). A `platform: loxone` block inside
  `homeassistant: packages:` — including one behind `!include_dir_named` —
  now raises `yaml_config_present` too: each package is a configuration
  document of its own and its domain blocks are scanned the same way, in the
  real takeover and in the dry run alike.
- The dry-run rehearsal deletes its half-built temp copy on a copy failure
  (WP-C.7 review r3, R3-L2, developer-facing). An unreadable file under
  `packages/` used to abort the script before its cleanup took ownership of
  the temp directory, leaving a copy holding the backup's secrets in `$TMPDIR`;
  the copy now runs inside its own guard and removes the directory again.
- The dry run's kept copy scrubs credential fields by shape, not by four
  names (WP-C.7 review r3, R3-L3, developer-facing). `access_token`,
  `refresh_token`, `client_secret`, PINs and nested passwords are stripped
  too now: every `.storage` document is walked recursively and every field
  whose name contains a credential part is removed. The docs and a printed
  note also say what no scrub covers: the owner's own YAML is kept verbatim.
- The loopback guard's refusal now arrives with `EACCES` set, so aiohttp
  prints its reason (`takeover dry run: DNS lookup of … refused (loopback
  only)`) instead of a bare `[None]` in connector errors (WP-C.7 review r3,
  R3-L5, developer-facing).
- The dry-run rehearsal hardened after its second review (WP-C.7,
  developer-facing). It refuses a symlinked `.storage` and runs every check on
  the resolved path, closes the guard's DNS and send holes (`gethostbyname*`,
  `getnameinfo`, `sendmsg`, the `sendto` argument) and routes aiohttp's
  lookups through the guarded resolver, merges `homeassistant: packages:` so
  packaged automations are scanned, sets `http` up on loopback so
  `camera`/`image`/`media_player` rehearse as in the real takeover, prints
  every repair the takeover raised (above all `yaml_config_present`) and the
  abort's reason, and a kept or crashed-before-done temp copy no longer
  carries secrets.
- The release gate pinned refusals and recovery (WP-B.30, developer-facing).
  Every setup and service refusal carries its translation key at the raise
  site — the AST rule watches raises that name an exception class, and the
  two helpers that take the key as an argument are typed to a `Literal`
  key set whose every member a test demands from the exception catalog,
  so no error path can surface an untranslated or dynamic key. The
  takeover's finish and rollback dialogs re-check phase, legacy entry and
  snapshot when submitted, not only when opened, and the intercom camera
  drops a video reply whose login session was replaced mid-flight and
  serves no half image, no flooded stream and no credential-bearing
  request to an unresolved address; both behaviours predate this release,
  and what WP-B.30 adds is the guard tests that hold them, each proven to
  fail against the defect it guards. Coverage stands above 95 % in every
  module (100 % for the flows and diagnostics).
- The package names its place in the catalog (WP-B.30): the manifest carries
  the integration categories `hubs_protocols.building_automation` first and
  `hubs_protocols.smart_home_hubs` second, the pair the spec's owner decision
  I-D2 chose.
- The ventilation cards follow the block's own features (WP-LF.2, `LC-I.F9-5`).
  A `Ventilation` block whose details answer a feature as `false` no longer gets
  the card for it: the presence input, the indoor humidity reading, the humidity
  limit and the four presence/absence limit readings are dropped only when the
  block's `details` name `hasPresence`, `hasIndorHumidity` (the corrected spelling
  counts as well), `hasHumidityMax`, `hasPresenceMin/Max` or `hasAbsenceMin/Max`
  and answer it `false` — the detail list the library's ventilation spec gives,
  the value its parser answers. A block that does not name the detail keeps the
  card: silence is not a refusal, and that is what the legacy integration and
  main ship. On a block that reports them absent, as in the live check, the
  always-off presence card, the 0 % humidity card and the 0 % limit cards are
  gone, and an existing install's registry records for those refused rows are
  removed at the next setup — this entry's records only, and never while the
  entry's takeover review is open. The air-quality reading and its limit kept the old
  rule here until WP-I.3 named their flag, one entry below.
  `-99` on `temperatureIndoor` — the value the live check saw from a block
  with no indoor sensor — publishes no reading; that exact number on any other state
  stays the number the block streams.

- The ventilation air-quality readings follow `hasAirQuality` (WP-I.3, `LC-I.F9-5`).
  The owner's live check of 2026-11-26 showed what the block means: its `details` name
  `hasAirQuality` `false` on a block with no air-quality sensor, while the
  `airQualityIndoor` state is still carried and the card reads 0 ppm forever. The two
  air-quality readings — the reading and its limit — are now hidden by the same rule as
  the humidity readings: only when the block *names* `hasAirQuality` and answers it
  `false`, kept when it names nothing, and an existing install's registry records for
  the refused rows go at the next setup through the same sweep. `hasHeatExchanger`
  arrives with the same details, but the library's spec names no reading for it and this
  integration exposes nothing from it, so it hides nothing.

- The weather entity waits for the first weather table (WP-LF.2, `LC-B.23-1`).
  A Miniserver can carry the weather-service setting with no weather
  subscription behind it, and the entity built from that setting alone sat
  *unknown* forever with no way to tell "no subscription" from "broken
  integration". The entity now appears when the Miniserver's first
  current-conditions or forecast table arrives, already carrying that table. An install
  whose entity a table once created gets it back at setup after a restart or reload —
  *unknown* until the first table on the new connection, never *unavailable* and never
  a duplicate; only an install that has never seen a table waits for one. A Miniserver
  whose configuration has no weather service at all still gets no weather entity.

- The intercom camera needs the `aioloxone` parser fix merged on library
  `main` at b7215eb: `parse_secured_details` refused the read-only mapping
  `secured_details()` returns, so no consumer could ever parse a real reply;
  the integration calls the pair directly and carries no workaround. The pin
  stays `aioloxone==0.0.1` until a library release carries the fix (WP-B.22).

- The audio-zone media player has no buttons the zone cannot press
  (WP-B.21). The legacy entity offered power on/off, mute, source selection,
  favourites and now-playing on an audio zone; Loxone documents none of those
  states or commands and the open checks `F#5`-`F#7` have not shown them
  working, so this integration does not advertise
  `turn_on`/`turn_off`, `volume_mute` or `select_source` on a Loxone zone and
  shows no source list or now-playing (metadata needs the Audioserver API,
  post-1.0, with Dave). An automation calling one of those
  services gets Home Assistant's own "does not support this action", and
  which automations used them is a hand-off note to C.5's takeover scan, not
  a promise this platform ships. Power is still
  *shown* (the zone reports it) and `play` turns the zone on as a side
  effect, so the common case — "start the music" — keeps working as
  `media_player.media_play`.
- The sun-automation dropdown says what the blind reports (WP-B.17). Its option
  values are now the translated keys `off`, `auto` and `shade` where the legacy
  entity stored `Off`, `Auto` and `Shade`: an automation that sets the option by
  value must change, and C.5's takeover scanner is to list those automations.
  `shade` is a one-shot action, so the dropdown shows the reported `off` or `auto`
  afterwards instead of the action that was just chosen, and the mode comes from
  the automation marker the field reports (`autoActive`, or the `autoState` a field
  delivery carries), never from a configuration field the protocol library does not
  decode (`select.md` §3). A scene light's list, which the legacy entity let you
  pick from, is now read-only and says so, until a live check confirms which scene
  command the block accepts (`LC-R.5a-6`; whether a scene is honoured at all is
  `F#22`).
- Energy cards that could never show a value are gone (WP-B.12). The old
  integration ran the meter register table over every energy block, so an
  `EnergyManager`, `EnergyManager2`, `PowerUnit` or `Wallbox` device could carry
  `Actual`, `Total`, `Total Neg` or `Level` sensors whose state uuid belongs to a
  stream that block does not report: permanently unknown cards, with no value to
  replace them. Every such identity of the test house is recorded with its
  evidence in `tests/parity/not_continued.yaml` (the release gate lists these
  as removals, not exceptions: owner decision Q2); the real ids
  of an installed home are the owner's registry question `LC-I.F7-2`, and C.7's
  "not continued" list is built from that file. A meter's own registers keep their
  ids, units and classes unchanged; the one deliberate identity change is a
  storage meter's `Level`, which becomes a battery percentage (`energy` +
  `measurement` is a combination Home Assistant refuses) and needs the owner's
  `sensor.storage_level_model` entry before a takeover applies it.
- The documentation matches the repository again: the platform table names the
  work packages that build each platform, the install steps describe the release
  zip as it will be, the prek hook list is the real one, and the guard case
  script records the `git` global-option spellings it does not yet catch
  (WP-F.5; I-14, I-15, I-17, I-18).
- The quality-scale self-check no longer misreports or stays silent: the
  `runtime-data` and `test-before-setup` rules resolve the integration's own
  `async_setup_entry` instead of any module's, so a thin `__init__.py` that delegates
  to `entry.py` and the platform modules' setups no longer trip them (`I-6`), the
  config-flow translation check now reaches the reauth, reconfigure and DHCP forms
  (`I-11`), a rule may be `done` only while a gated check or the evidence tests named
  in `ownership.json` enforce it (`I-12`), and the vendored MDI list loads all 7447
  names instead of 7370, so a legal `mdi:fan` is accepted (`I-13`).

- The work-package prompts and dispatch cards for the platform and takeover waves
  no longer tell a worker to port from the legacy implementation. Each names what it
  is built from — `docs/spec/entities/` and the platform identity sections, the
  Loxone documents, `LIVE-CHECKS.md`, the plan — and carries the clean-room rule
  as its first rule in every prompt but `WP-B.10`, which leads with the rule to
  use the names the library ships. Two hand-offs the R.5a review flagged are
  fixed at the source: the fake Miniserver is imported from `aioloxone.testing`
  and never copied into this repository, and the fan keeps the timer command
  names the library actually ships.
  The takeover packages build their fixtures from
  `docs/spec/entities/storage-layout.md`, or from a recording the owner makes on a
  test installation and anonymises — never by installing and running the old
  integration, whose behaviour is not an oracle.
- `LIVE-CHECKS.md`: the ported `F#` rows are restated in this repository's own words,
  each with a **Settles** line naming what its answer decides here (which spec
  section, which platform, which option default). The doubts, the owner's test steps
  and the pass/fail wording are unchanged; the pointers into another project's source
  are gone.
- The dispatch cards tell the truth about remotes — both repositories have a private
  `origin` on `smarthomelabs` that only the owner pushes, and agents never open
  issues or pull requests — and point the Home Assistant matrix at
  `docs/rework/prompts/README.md` §4.6 instead of hard-coding shared virtualenvs that
  silently no-op when absent.
- The skeleton is hassfest-clean (finding I-2). `manifest.json` now lists `domain`,
  `name` and then its remaining keys alphabetically; the abort reason in
  `strings/en/config.json` is a plain string instead of an object with a `reason`
  key; the `config` block carries the `step` mapping hassfest requires; and the
  domain declares `CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)`,
  because an integration with `async_setup` must declare a schema and this one
  takes no YAML. Someone who tries to add a Miniserver now reads a translated
  abort instead of the raw key
  `component.loxone_miniserver.config.abort.not_implemented`. Bootstrap tests hold
  all three shapes: manifest key order, the strings shape mirrored from hassfest's
  `translations.py`, and the abort key resolving through `async_get_translations`.
- Translations: nl, de and cs reviewed and corrected (WP-T.1): the stale
  takeover review texts retranslated from the current English, one term per
  concept in each language, and the security reading of the de password
  texts fixed.

### Fixed

- The shipped `issues` translations now satisfy hassfest (WP-CI.3, CI
  hassfest runs on `wp/CI.3-issues-schema`). Two rules were violated in all
  four languages. First, the takeover review kept its report pieces (the
  finding-kind headers, per-finding advice, the service replacement table,
  "and N more" and the group-area line) as free-form keys under
  `issues.takeover_review`, which the issues schema rejects; they moved
  verbatim, leaf for leaf, into the `common` category as flat
  `takeover_review_*` slugs — the category Home Assistant itself reads at
  runtime (`media_source/models.py`) — and the scanner reads them there.
  Second, `takeover_finish`, `takeover_review`, `takeover_rollback` and
  `weak_password` carried both a top-level `description` and a `fix_flow`,
  which the schema excludes (group `fixable`); for a fixable issue the
  frontend shows the fix-flow step body, not that `description`. The
  review's step body now carries everything its dead description carried,
  verbatim (owner approved, WP-CI.3 review M2; the opening paragraph about
  kept entity ids and continuing history followed in review round 2): it
  opens as the description did, and besides the scan list it shows the
  dropped-options, not-continued, not-moved and dropped-groups lists, that
  refused records are not retried automatically, the
  legacy-compatibility warning period, and that nothing outside the lists
  was removed — all readable in the review step. Only the description's
  closing "choose Submit" sentence did not move: the step's own first
  paragraph already makes that point, as a paraphrase.
  The rollback card's restart-recovery sentence (WP-C.4b M1) moved
  verbatim into its fix flow's confirm step; the finish and weak-password
  paragraphs repeated what those flows already show and were removed.
  Finishing also now waits for the review (owner decision Q2, WP-CI.3
  review M1): the adoption creates no finish card of its own, and the
  finish flow itself refuses to remove the legacy entry while the review
  stands. The review card `takeover/adopt.py` creates is fixable with the
  `data` its fix flow needs, like the scanner creates it.
  When a scheduled scan closes a review on its own - the last finding
  fixed, the notices accepted earlier - the finish card now appears at the
  same moment as it does after the fix flow's Submit: the rebuild runs the
  same refresh, so no entry reload is needed first (WP-CI.3 review round 2,
  item 2).
  `tests/test_issues_schema.py` pins both schema rules without hassfest,
  and hassfest now reports `Invalid integrations: 0`.

- The value-link subentry's "Reconfigure" menu entry is named in all four
  languages (WP-CI.3). Home Assistant offers a subentry reconfigure because
  the flow implements `async_step_reconfigure`, and the subentry row
  localizes `config_subentries.value_link.initiate_flow.reconfigure`
  (falling back to a bare "Configure"); the texts now say what it does:
  "Reconfigure value link" and its de, nl and cs equivalents.

- The value-link subentry texts were not where Home Assistant reads them
  (WP-CI.1, CI hassfest run 46692982163). The generator nested
  `config_subentries` under `config` in `strings.json` and the shipped
  `translations/<lang>.json`, but Home Assistant reads subentry texts from a
  top-level `config_subentries` category, so hassfest rejected both files and
  the entry type, the "Add a value link" menu entry and the flow texts were
  looked up where they did not exist. The fragments under `strings/<lang>/`
  now declare `config_subentries` at the top level; every text is unchanged,
  only its place in the tree moved, and a test asks Home Assistant's own
  translation helper to resolve them.
- The health pass degrades cleanly on a Miniserver that refuses the read
  (WP-H.1, `LC-L.1-1`). An older box — the live case was a Gen 1 on firmware
  17.3.11.10 — refuses the system-information read (`/jdev/sys/info`) to the
  integration user's app token: an LL Code 403 inside an HTTP 200, while the
  same user with a password reads it just fine, so it is the token's rights
  refusing, not a wrong password. Such a box logged a failed health read on
  every pass and left the health sensors *unknown*. Now it says so once, where
  you can act on it: the sensors built on that read show *unavailable*, one
  repair issue names that this user's app token lacks the right to read the
  system information and that nothing else is affected, and the integration
  stops asking until the next reconnect — no reauthentication is started, and
  the Message Center, the firmware facts, the system status and the
  diagnostics keep working. Grant that right to the user in Loxone Config (or
  add a user that has it and reauthenticate), reload the entry, and the repair
  clears and the sensors report the counters again.
- Diagnostics redact the serial in every spelling (WP-H.1, live finding
  2026-11-25). A Message Center entry uuid can end in the serial as the
  device spells it inside the uuid (`…-ffff<serial>`), and when the case
  inside the uuid differs from the case the entry itself uses, the old
  replacement missed it and the download leaked the serial. The one walk now
  rewrites the serial in every string of the payload — keys and values, any
  case — so no spelling of it ever ships.
