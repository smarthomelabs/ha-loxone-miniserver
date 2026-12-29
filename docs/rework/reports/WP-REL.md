# WP-REL-030 — integration 0.3.0 release preparation (release engineer)

Branch `wp/REL-030` (base `03a6424`). Owner-approved brief of 2026-12-29:
prepare the 0.3.0 CHANGELOG section, repair the WP-P.20 docs test helper, run
the release gates, and hand over the release notes text and the owner's
commands. The version is already 0.3.0 everywhere (manifest, pyproject,
uv.lock, README; commit `64f22d7`) and aioloxone 0.3.0 is on PyPI.

**Status: BLOCKED.** The CHANGELOG rename (brief step 1) cannot be committed
by an agent: the repo's `protected-files` hook refuses it (verdict below). Per
the brief's hard rules I did not set `ALLOW_PROTECTED_EDIT`, did not retry or
work around the guard, and deliver the exact change as an owner patch instead.
Everything else in the brief is done and committed.

## Commits this session

- `9907c8e` tests: read the changelog section that carries the compat-move
  entry (brief step 3).
- this report, the owner patch and its README row (commit subject:
  `docs: WP-REL report, 0.3.0 release notes and changelog owner patch`).
- The brief's `changelog: release 0.3.0` commit is **not** on the branch —
  blocked, see the next section.

Head at report assembly: `9907c8e`.

## BLOCKED: the CHANGELOG rename (brief step 1)

What I prepared, exactly as briefed: rename `## Unreleased` to
`## 0.3.0 - 2026-12-29`, leave a fresh empty `## Unreleased` above it, and
open the section with two sentences on what a user notices. No existing entry
text changes; the diff is a pure insertion of 9 lines.

Guard verdict, measured with the change staged on head `9907c8e`:

```
$ bash scripts/guard/check_protected.sh
protected-files: CHANGELOG.md: released sections changed; only '## Unreleased' may change.
GUARD_EXIT=1
```

`scripts/guard/check_protected.sh` is the prek `protected-files` hook
(`always_run: true` in `.pre-commit-config.yaml`). It compares the released
portion of CHANGELOG.md — everything from the first versioned heading down —
between HEAD and the staged tree, and exits 0 only under
`ALLOW_PROTECTED_EDIT=1`, the owner's switch (documented in the script's own
header). Creating the `## 0.3.0` heading above `## 0.1.0-beta.1` changes that
portion, so the rename is an owner commit, not an agent commit.

Delivery (the repo's owner-patch mechanism):

- `docs/provenance/proposed-patches/REL-030-changelog-0.3.0.patch` — the exact
  diff with a header explaining the why.
- sha256 `599215960c37386e0738c8a78b974e3e7dc56089c734d68ea51afd2a2a994e18`,
  base `wp/REL-030@9907c8e`, verified with `git apply --check` against the
  clean head (`APPLY-CHECK-OK`); touches CHANGELOG.md only.
- Row added to `docs/provenance/proposed-patches/README.md`'s sha256 table.

Incident note: my first commit attempt was killed by the 300 s command
timeout while prek held the unstaged CHANGELOG.md edit aside for the hook
run; the edit was lost from the working tree (file back at HEAD content, no
`refs/stash` entry and no dangling git object contains it). I re-applied the
identical edit afterwards; the working tree is clean and the patch carries
the exact diff. No other file was affected.

## Brief step 2 — git log scan (`v0.1.0-beta.1..HEAD`, 327 commits)

Every user-visible commit in the range maps to an entry in the section,
except the pin question (Q1 below). Internal-only commits (core export
tooling, test ports, guard and provenance patches) are covered by the entries
that state "no user-visible change". Spot checks: `a6f26cc` (secured-control
refusal marker) is an export-marker rename (`feature: SECURED_CONTROL` →
`feature: secured_code`), no user-visible change; `8eacbd1` added its own
CHANGELOG entry (deprecated `UNDEFINED` alias), later reworded into the
startup-warning Fixed entry; `c4184d6` removes a dead branch in the config
flow. The release commit `64f22d7` (version 0.1.0-beta.1 → 0.3.0, pin
`aioloxone==0.3.0`) is carried by the section heading plus Q1.

## Brief step 3 — tests/docs/test_p20_docs.py

The helper `_unreleased()` now returns the most recent CHANGELOG section that
carries entries: `## Unreleased` while it holds them, otherwise the newest
release section (where the WP-P.20a compat-move entry now sits). Every
assertion is unchanged; only the helper changed. Committed as `9907c8e`.

Runs (real output):

```
$ uv run --frozen pytest tests/docs/test_p20_docs.py -q -p no:cacheprovider
7 passed, 5 warnings in 1.70s        # rename applied in the working tree
$ uv run --frozen pytest tests/docs/test_p20_docs.py -q -p no:cacheprovider --no-cov
7 passed, 5 warnings in 0.27s        # current head state (rename unapplied)
```

Both states pass: with the rename applied the helper reads the 0.3.0 section;
without it, it reads `## Unreleased`. `ruff check` and `ruff format --check`
are clean on the file. (First version of the helper raised
`AssertionError("...")`; ruff TRY003/EM101 rejected the string literal, so the
helper now returns `""` and the test's own assertion reports.)

## Brief step 4 — gates (real output)

All gates ran on head `9907c8e`, clean working tree, changelog patch
**unapplied** (an agent cannot commit it). After the owner commits the
rename, re-run `uv run --frozen prek run --all-files`: the `protected-files`
hook is the only gate that reads the staged CHANGELOG, and it exits 0 under
`ALLOW_PROTECTED_EDIT=1`.

### Full test suite

```
$ uv run --frozen pytest -q -p no:cacheprovider
custom_components/loxone_miniserver/unsupported.py                  116      2     32      2    97%   331, 337
custom_components/loxone_miniserver/value_links.py                  341      3     88      3    99%   495->497, 579-580, 650
custom_components/loxone_miniserver/weather.py                      204      2     62      4    98%   369->exit, 421->423, 560, 615
-------------------------------------------------------------------------------------------------------------
TOTAL                                                              8855     66   2368     92    99%

47 files skipped due to complete coverage.
Coverage JSON written to file coverage.json
----------------------------------------------- snapshot report summary ------------------------------------------------
472 snapshots passed.
2594 passed, 5 skipped, 7 warnings in 901.19s (0:15:01)
EXIT=0
```

### Coverage gate

```
$ uv run --frozen python scripts/check_coverage.py
 percent    covered  path
  100.00     26/26   custom_components/loxone_miniserver/__init__.py
   99.17     99/99   custom_components/loxone_miniserver/_core/__init__.py
...
  100.00     26/26   custom_components/loxone_miniserver/window_contacts.py
100 % file config_flow.py: enforced
100 % file options_flow.py: enforced
100 % file subentry_flow.py: enforced
100 % file _core/config_flow.py: enforced
100 % file _core/options_flow.py: enforced
100 % file compat/takeover/flow.py: enforced
100 % file diagnostics.py: enforced
Coverage gate passed for 71 modules.
```

### Release zip

```
$ uv run --frozen python scripts/build_release_zip.py /tmp/rel-check.zip --check-version 0.3.0
tag 0.3.0 equals manifest version 0.3.0
/tmp/rel-check.zip: 84 entries, 568940 bytes
```

Exit 0; the zip was removed with plain `rm` afterwards.

### prek (all files)

```
$ uv run --frozen prek run --all-files
check yaml...................................................................................Passed
check json...................................................................................Passed
check toml...................................................................................Passed
check for broken symlinks....................................................................Passed
check for added large files..................................................................Passed
detect private key...........................................................................Passed
fix end of files.............................................................................Passed
trim trailing whitespace.....................................................................Passed
ruff check...................................................................................Passed
ruff format..................................................................................Passed
Detect hardcoded secrets.....................................................................Passed
mypy --strict................................................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG).......................Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).........................Passed
guard parity (scripts/guard/* against PARITY.sha256).........................................Passed
agent files in sync with AGENTS.md...........................................................Passed
agent files meta test........................................................................Passed
custom build generated from integration/ + custom/overlay/...................................Passed
pytest (fast subset, no network).............................................................Passed
PREK_EXIT=0
```

Exit 0; every hook passed.

## Release notes text — the new `## 0.3.0 - 2026-12-29` section, verbatim

This is the exact section the owner pastes as the GitHub release notes. It is
the current `## Unreleased` content byte for byte, under the new heading with
the two opening sentences; the owner patch above produces exactly this text in
CHANGELOG.md.

````markdown
## 0.3.0 - 2026-12-29

This release ships the new brand artwork, so Home Assistant shows a new icon
and logo after the update, and it runs on aioloxone 0.3.0. It also fixes what
you notice day to day: Message Center warnings no longer open repair issues,
weather and ventilation entities no longer stay unknown when the Miniserver
sends no data, and a replaced Miniserver now gets a repair card instead of
being silently adopted.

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
````

## Owner commands (release skill steps 5 and 6, plus the unblock)

1. Commit the changelog rename (the guard's documented owner flow; an agent
   must not run it):

   ```bash
   git apply docs/provenance/proposed-patches/REL-030-changelog-0.3.0.patch
   git add CHANGELOG.md
   ALLOW_PROTECTED_EDIT=1 git commit -m "changelog: release 0.3.0"
   ```

2. Before tagging a non-beta release, run the pre-release smoke test on your
   own Home Assistant (release skill step 6; the agent never runs it, and no
   live check was run for this WP).
3. Tag and push: `git tag -s v0.3.0` on the release commit, then
   `git push origin v0.3.0` (and push or merge `wp/REL-030` per your flow).
4. Create a **full GitHub release** for `v0.3.0` — not only a tag — with the
   section above as the notes. 0.3.0 is a final release, not a pre-release.
5. CI then does: the release workflow checks the tag equals `manifest.json`
   `version` (0.3.0) and attaches the release zip; the Marketplace/HACS picks
   up the GitHub release.

Owner checks I cannot see and did not claim: aioloxone 0.3.0 on PyPI (the
brief states it is published; a human confirms), and the CI matrix
(minimum / latest / beta per `docs/development.md`) green on the release
branch.

## Questions

**Q1 — the aioloxone pin entry is stale.** The Changed entry "The integration
builds against **aioloxone 0.2.0** (WP-I.6)" still says the manifest requires
`aioloxone==0.2.0` and that "0.2.0 is not on PyPI yet, so the lock still names
0.1.0". Commit `64f22d7` pins `aioloxone==0.3.0` in manifest, pyproject,
uv.lock and the CI ref, and 0.3.0 is on PyPI; only the ErrorReason entry
mentions "(requires aioloxone 0.3.0)". No entry states the shipped pin. The
brief forbade me to edit entry text or invent text. Options: (a) you correct
the version numbers inside that entry when committing the rename; (b) you add
one new Changed line naming the 0.3.0 pin, user impact first. Recommendation:
(b). Cost of leaving it: the release notes name the wrong library version.

**Q2 — group structure.** The section carries two `### Fixed` groups (one at
the top, one after Changed) and opens with Fixed before Added/Changed; Keep a
Changelog uses one group per type. Example of a possibly mis-grouped entry:
"Use Home Assistant's suggested values to refill connection forms." sits under
Fixed but reads as a Changed. The brief forbade moving entries. Recommendation:
merge the two Fixed groups and reorder when you commit the rename, or leave as
is — no functional impact either way.

## Notes for the record

- Commits were made with this worktree's `.venv/bin` on `PATH` because the
  shared `.git/hooks/pre-commit` hardcodes another worktree's prek path and
  falls back to bare `prek`; the hook ran in full every time. No
  `--no-verify`, no `SKIP=`, no `ALLOW_PROTECTED_EDIT`, no push, tag, merge,
  rebase or stash.
- One hook run flaked under machine load: the fast-pytest hook failed once on
  `tests/diagnostics/test_diagnostics.py::test_the_serial_never_survives_in_any_spelling`
  (TimeoutError) while other workers' pytest runs were active on this machine.
  The test passes in isolation (`1 passed in 1.33s`) and on re-run; the full
  suite above is green.
- No network was used, no Miniserver or Home Assistant was contacted, no MCP
  write tool was called, and no live check was run or drafted (no new hardware
  assumption was introduced).
