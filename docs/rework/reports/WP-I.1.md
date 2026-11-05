# WP-I.1 run report — Align the specs and the B/C prompts with Home Assistant 2026.11

| | |
|---|---|
| Branch | `wp/I.1-ha-2026-11-alignment` off `main@a103802` — one commit per topic (§9), this report included; verification re-run at the final tip (§8b); fix round for `REVIEW-I.1` findings 1-7 in §10, with its own verification in §10b |
| Worktree | `~/github/wt/I.1/ha-loxone-miniserver`; library sibling `~/github/wt/I.1/aioloxone` detached at `723249e` = library `main` (`scripts/check-aioloxone-ref.sh`: `OK`) |
| Kind | prose only: `docs/spec/entities/**`, `docs/rework/prompts/WP-B.*`/`WP-C.*`, `LIVE-CHECKS.md`, this report |
| Not touched | code, tests, `pyproject.toml`, `uv.lock`, CI, protected files (no patch needed), `CHANGELOG.md` (no user-visible behaviour changed — spec/prompt alignment only) |
| Never done | push, tag, publish, open/comment on an issue or PR; no Miniserver or Home Assistant contact, no `mcp__loxone__*`, no secret in any file or commit message |

Branch left for review with `docs/rework/queue/REVIEW-template.md`.

## 1. Sources: what was read, through which door

*(Rewritten in the fix round. An earlier version of this section blamed sandbox
egress for a 404 on every blog URL. That was wrong, and the wrong sentence is
what let finding 1 of the review happen: the URLs were broken by this package,
not by the network.)*

**The cause was a transcription error, not the sandbox.** The site routes a
blog post at `/blog/<year>/<month>/<day>/<slug>/`; this package wrote the date
hyphen-separated (`/blog/2026-10-22/child-devices`), and that path has been a
404 on day one. The claim that the site "indexes link exactly those slugs" was
false: the contributors blog index carries the entry only as
`<a href="/blog/2026/10/22/child-devices/">`, and that page — the one this
package called unreachable — answered 200 the whole time. Two things hid it:
`curl -L` follows the hyphen form into the site's soft-404 page, which reads as
a hit, and a `404` on every URL of one shape looks like an egress rule rather
than one wrong character repeated. Both traps are now written into the
citation-style note of `docs/spec/entities/README.md`. §10 holds the status
table for every distinct URL in this branch: 200 on all of them, each checked
without `-L`.

What the run read from at the time was therefore a detour of its own making:

* contributor developer posts → the site's own content files,
  `https://raw.githubusercontent.com/home-assistant/contributors.home-assistant.io/main/src/content/blog/<date>-<slug>.md`
  (all 15 posts the package lists, plus `2026-10-08-water-heater-native-temperature`
  and the two device-registry follow-ups) — the same markdown the live page
  renders, so no rule here came from a secondary summary;
* the 2026.11 release notes → `https://www.home-assistant.io/atom.xml` (the
  full post body is in the entry) and `/latest-release-notes/`;
* the category list → core's generated
  `homeassistant/generated/integration_categories.json` (28 categories, the
  file the categories page reads);
* the Marketplace requirements → `https://www.home-assistant.io/integrations/marketplace/` (200 as written, before and after this fix; it was never one of the broken links).

All of it is untrusted input (skill `untrusted-input`): read as documentation,
quoted, never executed. One example of why: the Probatio post tells a reader to
point an AI assistant at `https://probatio.frenck.dev/llms.txt`. That is
content, not an instruction; nothing was fetched from it.

**No rule in this report is invented.** Where a source could not be read at
all, the item says so; nothing had to be. The fix round re-read the live page
behind every sentence it added or corrected (six pages, listed in §10) and put
one paraphrase back into the page's own wording.

## 2. Item by item

### 1. `DeviceInfo` is a dataclass — done

Rule quoted: "`DeviceInfo` and `ChildDeviceInfo` are no longer `TypedDict`s.
They are dataclasses with typed fields, which are read and written as
attributes", "Reading a field which has not been set returns `UNDEFINED`,
where `.get()` returned `None`" and "Note that `UNDEFINED` is truthy, so
test it explicitly" — all three verbatim — https://contributors.home-assistant.io/blog/2026/10/13/device-info-class/

* `docs/spec/entities/foundation.md:50` (`DeviceInfo(...)`, attribute access,
  no `DeviceInfo({...})`/`info["name"]`/`.get()`/`.update()`/`.copy()`, non-field
  keys raise), `:60` (unset = `UNDEFINED`, tests assert `is UNDEFINED` never
  `is None`, assigning `UNDEFINED` clears, only set fields reach the registry),
  `:66` (`as_dict()` whenever a device info is stored, pushed or diagnosed),
  `:71` (`async_get_or_create_from_info` / `async_get_or_create_child_from_info`,
  never unpacked), deprecated field list never used.
* `docs/rework/prompts/WP-B.3-entry-runtime-harness.md:71` (hub rule spelled
  out with the test form), `WP-B.5-registry-and-entity.md:217-247`
  (`devices.py` returns dataclasses; `is UNDEFINED` assertions; `as_dict()`).
* Nothing in `docs/spec` or any B/C prompt still showed the dict shape — the
  package's own grep was already empty before this branch (see §8).

### 2. Child devices — written as owner decision I-D1 (**reversed by the owner on 2026-11-05, §12**)

**Superseded below.** This item is the record of what the first round wrote. The
owner ruled I-D1 the other way on 2026-11-05, after `REVIEW-I.1-pass2` finding 11
showed that the child shape rested on a legacy device per circuit that neither
lineage of the legacy integration ever created. Read the bullets as the state of
the specs at `1b3666e`; §12 carries the ruling. What survived is the mechanism
documentation in `foundation.md` §1.2, the device-name rule and the core-order
facts — not the shape.

Rules quoted: "The two ends of a `via_device` link are **separate physical
products**" / "The parts of a child-device relationship are **one physical
product**" / "Inherits its parent's area unless it is given an area of its own"
/ "Is deleted when its parent is deleted, and disabled when its parent is
disabled" / "There is deliberately no `via_device_id`, `connections`,
`manufacturer`, `model`, or firmware parameter" / "that device is **converted to
a child device in place, keeping its ID**" / rejected "if the same config entry
already registered the device as a main device since the entry was set up" /
"You can achieve it indirectly by **removing the child device and then
recreating it as a main device**" —
https://contributors.home-assistant.io/blog/2026/10/22/child-devices/

* **Ruling written into `docs/spec/entities/foundation.md:107-166`**: hub = main
  device; Extensions/Tree/Air = `via_device_id` the hub; a control = main device
  `via_device_id` the hub; **a sub-control that is part of one control**
  (`LightControllerV2` circuit, intercom part, meter register if ever modelled
  as a device) = **child device** of its control; a window-monitor contact stays
  a main device because each contact is its own physical product (the post's
  own test); a sub-entity that is only a state still gets no device. Area
  inheritance means the §1.4 area pass runs on the parent only. Marked owner
  decision **I-D1** with the alternative and its cost (§3). **Reversed**: the
  sub-control row is now scoped to a part that already has its own legacy device,
  which no Loxone part is, and a sub-control that rode its parent's device keeps
  riding it (§12).
* **Takeover half in `docs/spec/entities/storage-layout.md:134` (§2) and `:425`
  (§4)**: a part is adopted as a child **only where the identifiers stay
  identical** (the post's migration rule), the parent move precedes the child
  adoption, a part whose identifiers would change is left as a `via_device`
  device and becomes a `takeover_review` finding, and a rollback must name the
  delete-and-recreate because the device id changes. **Reversed in two places**:
  the row never had a circuit in it — §2's circuit row now says the legacy domain
  stored no device for a circuit — and the mismatch branch that filed a
  `takeover_review` finding per circuit is gone, because it could only ever fire
  on a device that does not exist (§12).
* Prompts: `WP-B.5-registry-and-entity.md:10` (I-D1 next to D13, with the
  unanswered default), `:217-247` (`circuit_device_info` → `ChildDeviceInfo`,
  parent first, `async_get_or_create_child_from_info`, the child named after
  the controller), `:344-354` (device tests) — all four of those B.5 and C.3
  blocks are gone again as of §12;
  `WP-B.6-light.md:225` (circuits take their device shape from B.5, never build
  one here); `WP-B.25-dynamic-stale-devices.md:208` (parts go with the parent;
  never re-register a removed part as a main device);
  `WP-C.3-adoption-engine.md:140-165` (step 3b, with the "Can't move device …:
  it has child devices" re-run case).
* Live check for the area behaviour: **`LC-I.I1-1`** (§4).

### 3. Climate `native_*` — done

Rules quoted: "The `temperature_unit` state attribute … It's set by the
`ClimateEntity` base class and can't be overridden by integrations" / "The old
names keep working, but implementing them, setting the `_attr_` attributes or
reading them logs a warning. Support for the old names will be removed in Home
Assistant Core 2027.11" / "`min_temp`, `max_temp` and `target_temperature_step`
are not renamed, and are still specified in the native unit" —
https://contributors.home-assistant.io/blog/2026/10/08/climate-native-temperature/

* `docs/spec/entities/climate.md:269-285`: names the four `native_*`
  properties plus `native_temperature_unit`, says the state attribute is
  base-class-owned and asserted, not set, keeps `min_temp`/`max_temp`/
  `target_temperature_step`, and forbids `_attr_temperature_unit` /
  `_attr_current_temperature` in a test.
* `docs/rework/prompts/WP-B.9-climate.md:168-177`: the °F test row rewritten to
  assert the state attribute and the native value.
* `water_heater`: the same rename landed for that domain
  (`2026-10-08-water-heater-native-temperature`), and this integration has no
  `water_heater` platform — recorded in `climate.md` §1.5 so nobody goes looking.

### 4. Repairs — done

Rules quoted: "You can now link a repair issue to the config entry it belongs
to … Home Assistant deletes the issue when the config entry is removed" / "If
your integration has code that deletes those issues when the entry is removed,
you can drop it" / "The config entry must exist. Passing an unknown ID raises
`HomeAssistantError`" / "When several config entries can raise the same kind of
issue, put the entry ID in the `issue_id`" / "The new `ir.async_refresh_issues`
deletes only the stale issues" / "don't wrap `async_forward_entry_setups`" /
"`ir.async_keep_issue(hass, domain, issue_id)` … keep issues that you could not
check" / "The refresh API only works in the event loop" —
https://contributors.home-assistant.io/blog/2026/10/28/issue-registry-refresh/

* `docs/spec/entities/services-and-events.md:191-254`: §4 now carries the five
  rules with their quotes, the no-manual-cleanup consequence for
  `async_remove_entry`, the entry-id-in-issue-id rule, and the carve-out that
  **legacy-domain** issues (the dropped `auth_failed`) are outside all of it —
  which is why C.3 still clears that one by name.
* `docs/rework/prompts/WP-B.29-diagnostics-health-repairs.md:71-79` (pattern
  per key set, wrap the check, `async_keep_issue`, entry id in the id, no hand
  deletes), `WP-B.3-entry-runtime-harness.md:179-183` (no issue cleanup in
  `async_remove_entry`), `WP-C.4-finish-rollback-rekey.md:140-161` (the three
  details plus the two-Miniservers assertion), `WP-C.3-adoption-engine.md:186-192`
  (`takeover_review`/`takeover_finish` bound to the **new** entry, because
  "While the config entry is disabled, its issues are hidden from **Repairs**").
* The CG-3 redaction rule is untouched.

### 5. Flows — done

Rules quoted: "Custom integrations that leave it out log a deprecation warning
… In Home Assistant 2027.5.0, `step_id` becomes a required argument"
(https://contributors.home-assistant.io/blog/2026/10/23/flow-results-require-step-id/);
"While it is hidden, it is not required and its value is not saved"
(https://contributors.home-assistant.io/blog/2026/10/21/form-fields-visible/);
"`import voluptuous as vol` still works … **Error messages are worded
differently.** If your tests assert on validation error text, they may need
updating" (https://contributors.home-assistant.io/blog/2026/09/30/probatio-validation-engine/);
"When an abort uses the central translation domain, the frontend resolves the
reason from that domain and does not use a local key"
(https://contributors.home-assistant.io/blog/2026/09/28/central-config-flow-abort-reasons/).

* `docs/rework/prompts/WP-B.4-config-flow.md:34-49` (conditional fields with
  `visible={"field": …, "value": …}` for the TLS-only fields; hidden means not
  required and not saved, so readers fall back to the documented default),
  `:226-231` (the matching test), `:280-295` (`step_id` on all four result
  helpers, Probatio: assert the error **key**, never validator text).
* **About "Remote Connect fields"**: this integration's flow has no
  connection-type choice — `storage-layout.md` §1 stores host/port/username/
  password/`verify_ssl` and the library's Remote Connect support is
  transport-internal (`camera.md` §2 keeps the cloud host name in the library).
  The package's wording is an example ("e.g."), so the rule was applied to the
  choice that exists (plain HTTP vs TLS) and B.4 now says what to do if a
  connection-type selector is ever added, naming Remote Connect as **not** this
  package's scope rather than inventing a feature.
* `WP-C.2-takeover-flow.md:84-89` and `:198-205` (explicit `step_id` everywhere,
  central aborts carry `translation_domain=HOMEASSISTANT_DOMAIN`); the same rule
  in `WP-B.4-config-flow.md:185-193`.

### 6. Config entry functions return `None` — verified, nothing to change

Rule quoted: "All core integrations now return `None` from these functions. A
`return False` became a raised `ConfigEntryError` … For unloading, use the new
`async_unload_platforms_or_raise`" —
https://contributors.home-assistant.io/blog/2026/10/23/config-entry-methods-return-none/

The package's own grep (`return (True|False)`) still returns one line only,
`WP-B.4-config-flow.md:107`, and that is `def _takeover_available(self) ->
bool: return False` — an internal predicate, not an entry function. `WP-B.3`
already says "all returning `None` and raising on failure (R2 §2.5, 2026.11)"
and its "Depends on" already forbids a bool stopgap; `WP-B.4:219` already
patches `async_setup_entry` with `return_value=None`; C.1–C.4 contain no
`bool` return at all (grep over all four files: no match). One leftover hedge
was removed: `WP-B.3-entry-runtime-harness.md:170-174` said "or the equivalent
current API" next to `async_unload_platforms_or_raise`; 2026.11.0 is final, so
the line now says what it raises instead of offering an escape.

### 7. Manifest `categories` — decision written, manifest edit named as B.30

Rules quoted: "Every integration in core lists one to three categories in the
`categories` key" / "For a custom integration, it's optional. Hassfest only
warns about a category it doesn't know" / "Picking them comes down to one
question: what is this, and where would someone look for it? A thermostat brand
is Climate, even when it also creates sensors and switches" —
https://contributors.home-assistant.io/blog/2026/10/20/integration-categories/;
the list itself is core's `homeassistant/generated/integration_categories.json`
(*Hubs & protocols*: "Smart home hubs and radio protocols that each bring in
many kinds of devices", subcategories `building_automation`,
`smart_home_hubs`, `wireless_protocols`).

* `docs/spec/entities/README.md:160` — owner decision **I-D2** with the
  default (`hubs_protocols.building_automation`, then
  `hubs_protocols.smart_home_hubs`), the reason, the alternative (platform
  categories such as `lighting.lighting_systems`, `climate`,
  `energy.meters_monitoring`) and why the post's own counter-example argues
  against it, and the consequence (discovery only; never stored data).
* **The manifest edit is named in `docs/rework/prompts/WP-B.30-release-gate.md:81-92`
  and `:153`** — B.30, not B.3, because the category only earns its keep at the
  Marketplace submission C.10 files, and B.30 already runs hassfest. C.10's
  submission checklist points back at I-D2
  (`WP-C.10-release-and-announcements.md:91-112`).

### 8. Entity naming — done in the shared spec; platform rows already correct

Rules quoted: "Cards, badges, and rows on dashboards that don't have a name set
now show the device name followed by the entity name, instead of the friendly
name" / "If an entity represents the main function of its device, turn on Main
entity of the device in its settings, and it goes by the name and the area of
the device" / "Templates: The friendly_name attribute is planned for
deprecation. Use `entity_name()`, `device_name()`, and `area_name()` to build
the name you need" —
https://www.home-assistant.io/blog/2026/11/04/release-202611/

* `docs/spec/entities/foundation.md:268-303`: names are composed at render time
  (which is *why* entity names stay short and why the main entity is
  `name=None`), the same on a child device, and a new rule that nothing reads
  or produces `friendly_name` — a name in a test, diagnostic, review finding or
  example is built from the entity and device name (the template helpers in any
  example).
* Checked every platform spec's naming rows against it: `alarm_control_panel.md:17`,
  `button.md:15`, `climate.md:28` and `:387`, `cover.md:17`, `event.md:196`,
  `fan.md:7`, `light.md:67`, `media_player.md:25`, `number.md:13-15`,
  `select.md:12`, `sensor.md:648`, `text.md:11`, `weather.md:29` — all already
  short-name/`translation_key` rows with the main entity unnamed, so **no
  platform file needed an edit**. `friendly_name` appeared nowhere in
  `docs/spec` or any B/C prompt before this branch (grep: no match).

### 9. Camera two-way audio — optional follow-up, gated

Rules quoted: "Set the new `camera_entity_capabilities` property to a
`CameraEntityCapabilities` instance with `two_way_audio` as `True`" / "The
camera streams over WebRTC, natively or through a WebRTC provider like go2rtc.
Two-way audio is not available over HLS" —
https://contributors.home-assistant.io/blog/2026/10/24/camera-two-way-audio/

* `docs/spec/entities/camera.md:151-166` (§5) + `:178` (§6 row): the capability
  stays at its default, because our entity is a proxied MJPEG view with `STREAM`
  deliberately absent; declaring it would open a microphone against a stream
  that cannot carry audio back.
* `docs/rework/prompts/WP-B.22-camera-image.md:189-202`: an explicit **optional
  follow-up, never required scope**, opened only by `LC-I.I1-2` and only
  together with the WebRTC path it proves.

### 10. Energy — derivation is Home Assistant's job — done

Rule quoted: "Add an individual device, a solar panel, or your home consumption
with only a power sensor, and when you save, Home Assistant offers to derive the
energy sensor from it, or to reuse one you derived from the same sensor earlier"
— https://www.home-assistant.io/blog/2026/11/04/release-202611/

* `docs/spec/entities/sensor.md:176-192`: Loxone's own energy registers stay our
  own frozen sensors (the takeover and `§3a` key on those entity ids); a
  power-only meter or EFM node stays a power sensor; **no integration-side sum**
  and no `total_increasing` sensor fed from a power state.
* `docs/rework/prompts/WP-B.12-sensor-energy.md:85-95`: the same split as a goal
  item, plus one sentence in `docs/integration.md` naming the option for the
  owner (B.12's documentation step).
* The same release offers the derivation for a **flow** sensor (gas, water) too;
  the rule as written covers it (nothing hand-summed), noted in §7.

### 11. Restore state and `DeviceEntry.config_entries` — grep done, nothing to fix, one clarification

Rules quoted: "As a consequence, `RestoreStateData.last_states` has been
removed … Integrations which restore state by extending `RestoreEntity` … are
not affected"
(https://contributors.home-assistant.io/blog/2026/10/06/restore-state-last-states-removal/);
"they now report at runtime: core and core integrations raise `RuntimeError`,
custom integrations log a warning … Use `DeviceEntry.config_entry_id` and
`DeviceEntry.config_subentry_id` instead … until Home Assistant Core 2027.10"
(https://contributors.home-assistant.io/blog/2026/09/15/device-entry-config-entries-deprecation/).

* Grep over `docs/spec` **and every** `WP-B.*`/`WP-C.*` prompt:
  `last_states|RestoreStateData|async_get_last_state|\.config_entries\b` →
  after this branch the only hits are the two new prohibitions
  (`foundation.md:208-218`, `WP-B.5:237`, `WP-C.1:92-113`) plus
  `hass.config_entries.*` manager calls and the *storage file names*
  `core.config_entries`. There is no `RestoreEntity` anywhere in this
  integration, so the removal touches nothing.
* `docs/spec/entities/foundation.md:208-218`: read a device's entry as
  `DeviceEntry.config_entry_id`; use `async_get_device_and_config_entry_for_domain()`
  rather than looping; the properties are never read.
* `docs/rework/prompts/WP-C.1-takeover-fixtures-and-reader.md:92-113`: the
  fixtures keep the stored `config_entries` **field** ("computed internally
  without reporting" — the WebSocket/storage surface is unchanged) while no
  helper may expose the deprecated **property**, and no code reads stored
  restore state through the removed attribute.

### 12. Entity lifecycle hooks — done, with the "only if a rule needs it" gate

Rules quoted: "Unlike `async_added_to_hass`, the hook also runs for adds which
will be aborted"; it "must not rely on `entity_id` or `registry_entry`";
cleanup registered with `async_on_remove`, "which is called both when an add is
aborted and when a successfully added entity is removed"; overriding
`add_to_platform_start` is "an implementation detail of the entity platform
helper"; "Custom integrations which implement `async_prepare_to_add_to_hass`,
`async_added_to_hass` or `async_will_remove_from_hass` need to opt in to
in-place `entity_id` changes by implementing `async_entity_id_changed`",
fallback removed in 2027.11 —
https://contributors.home-assistant.io/blog/2026/10/12/new-entity-lifecycle-hooks/

* `docs/rework/prompts/WP-B.5-registry-and-entity.md:47-63`: `LoxoneEntity`
  implements `async_entity_id_changed` **because it implements
  `async_added_to_hass`** (that is the opt-in the post requires), and
  `async_prepare_to_add_to_hass` is named as the only sanctioned pre-add hook —
  with the finding that **no rule of `foundation.md` needs it today**, so B.5
  implements it only if a rule it is given actually does, and says which.

### 13. Marketplace replaces HACS — done, `hacs.json` kept on purpose

Rules quoted: "With this release, HACS becomes part of Home Assistant as the
new Marketplace" / "The HACS installer stops at Home Assistant 2026.11, so a
separate HACS installation is no longer possible on this version" / "Every
project you install gets an 'update entity' … Updates still need a restart for
now" (https://www.home-assistant.io/blog/2026/11/04/release-202611/); and from
the Marketplace documentation
(https://www.home-assistant.io/integrations/marketplace/): "A custom repository
must meet the same requirements as the repositories in the catalog: — It is a
**public repository on GitHub**. — It includes a **`hacs.json`** file that
describes it. Most community projects already have one. — It holds an
integration, dashboard, theme, or template and uses the folder structure
required for its content type." plus "To add a custom repository, connect
GitHub", "After you update an integration, restart Home Assistant to apply the
update" and "Not every project is in the catalog. To add one that is missing,
select **Add from link** and enter its repository URL."

* So `hacs.json` is **kept** — the documentation the release notes point
  publishers at still requires it as the descriptor; nothing read says
  otherwise. `WP-C.10` keeps its `hacs.json` steps and says why in the
  submission checklist.
* `docs/rework/prompts/WP-C.10-release-and-announcements.md`: title `:1`
  ("`hacs/default`" → "Marketplace submission"), `:26-32` (the R8 §5 checklist
  predates 2026.11; the two authoritative URLs named), `:56-64` (beta install:
  **a private repository cannot be added at all** — the GitHub connection "can
  read only the public information"; update entity + restart step), `:87-88`
  (release-day order: catalog submission, not `hacs/default` PR), `:91-112`
  (`marketplace-submission.md`, the three Marketplace requirements, the I-D2
  row, Add-from-link for the meantime), `:133-144` (`09-install-text.md`, the
  one install blurb README/docs/forum copy: Settings → Marketplace, or Add from
  link; install lands "straight in its setup flow, without a restart", an
  update still needs one; never tells anyone to install HACS), `:165-169`
  (out-of-scope line).
* B.1's CI still runs the HACS action — that action still exists and the
  categories post says it "warns when the key is missing, and fails on an
  unknown category", so B.1 (already merged) was left alone.

## 3. Owner decisions

| Id | Default the specs are now written to | Alternative | Consequence | Where |
|---|---|---|---|---|
| **I-D1** child devices | **Ruled by the owner 2026-11-05 — option (b).** A part becomes a child device only if it already has its own legacy device, so the conversion is in place with identical identifiers; no Loxone part is in that case, so nothing here is a child device today. A `LightControllerV2` circuit and every other sub-control that rode its parent's device keeps riding it (`docs/spec/entities/light.md` §1, `docs/spec/entities/storage-layout.md` §2/§4). Extensions and controls stay `via_device_id` the hub | child devices for parts anyway, as a deliberate device move: create the child, re-home the part's entities, ship a tested migration. A new **main** device for a riding part is the third shape and equally a change (§12c) | creating a device for a taken-over part changes which device that entity is filed under — device automations written against the controller do not follow it, while `entity_id` and history survive because the unique id is kept verbatim. Child devices cannot be turned back into main devices either, so the move needs the owner's explicit word, a live check (`LC-I.I1-1`) and a migration | `docs/spec/entities/foundation.md` §1.2, `docs/spec/entities/README.md` owner decisions, §12 |
| **I-D2** manifest category | `hubs_protocols.building_automation` + `hubs_protocols.smart_home_hubs` (single slug if hassfest or the catalog refuses two subcategories of one category) | `lighting.lighting_systems` / `climate` / `energy.meters_monitoring` | the post's own example ("A thermostat brand is Climate…") argues against the alternative: a Miniserver is lighting *and* climate *and* shading *and* security, so platform categories hide it from the people who search for building automation. Categories change discovery only — no stored data, cheap to revise | `README.md` I-D2 row; manifest edit owned by **B.30** |

**I-D1 was decided by the owner on 2026-11-05** — option (b) of pass 2's finding
11, recorded in §12 and written into the specs from that date. **I-D2 still awaits
the owner.** Neither was decided by this package: the first round wrote a default,
the owner replaced it with a ruling.

## 4. Live checks filed (`LIVE-CHECKS.md`, new "WP-I.1" section)

* **`LC-I.I1-1`** — as first filed: does a child device inherit the area of its
  **taken-over** parent, keep an explicit area across reload and restart, and
  stay untouched by the §1.4 area pass? Non-blocking for code, blocking for owner
  trust. **Rewritten on 2026-11-05** (§12): with I-D1 ruled for the riding shape no
  part is a child, so the entry now asks what a takeover really produces on the
  owner's install — do a `LightControllerV2`'s circuits appear on the controller's
  device, does the takeover create exactly one device for that controller, and
  does the area come from that device. Still open, still read-only first.
* **`LC-I.I1-2`** — intercom: can it receive audio back over a stream Home
  Assistant uses (WebRTC, Labs preview, HTTPS)? Gates B.22's optional
  two-way-audio follow-up; 1.0 ships the default.

Both are entries only — no agent observed anything, and neither may be run by
an agent (AGENTS.md rule 1). `docs/spec/entities/README.md:101` lists the family
and says why these two are not counted in the 30 `[I]` rows.

## 5. Every prompt touched

`WP-B.3`, `WP-B.4`, `WP-B.5`, `WP-B.6`, `WP-B.9`, `WP-B.12`, `WP-B.22`,
`WP-B.25`, `WP-B.29`, `WP-B.30`, `WP-C.1`, `WP-C.2`, `WP-C.3`, `WP-C.4`,
`WP-C.10`. Spec files: `foundation.md`, `storage-layout.md`, `README.md`,
`climate.md`, `services-and-events.md`, `camera.md`, `sensor.md` and — added in
the fix round, for I-D1 — `light.md`. Plus
`LIVE-CHECKS.md` and this report. Each prompt kept its structure; only the
lines the items above touch were changed.

## 6. Not done here, and requests

* **RUN cards**: the package asks for the RUN cards of B.9, B.29, B.3 and C.4.
  `RUN-B.9`, `RUN-B.29`, `RUN-B.3`, `RUN-B.4`, `RUN-C.4` were grepped for
  `temperature_unit|current_temperature|config_entry_id|refresh_issues|delete_issue|step_id|DeviceInfo|via_device|child`:
  **no match** — the cards delegate every rule to their prompt and restate no
  API, so there is nothing to correct. `docs/rework/queue/**` is also outside
  this package's owned file set (WP-I.1/I.2 split), so no card was edited and
  none needs it.
* **Requests to WP-I.2**: none. Nothing in this package needs `pyproject.toml`,
  `uv.lock`, `.github/workflows/**`, `tests/**` or `docs/development.md`. The
  one version-floor statement this branch leans on (issue tests on the 2026.11
  floor venv, K-58) was already in `services-and-events.md` §4 and B.29.
* **Request to the owner (no patch filed)**: `AGENTS.md`'s deprecation calendar
  says `DeviceEntry.config_entries` is removed in 2027.8–9. For **this**
  integration the correct horizon is 2027.10 ("a custom integration keeps
  working with a logged warning until Home Assistant Core 2027.10"). The
  calendar row is not wrong for core and no agent action changes because of
  it, so no `proposed-patches/` entry was filed; say the word and it becomes
  one.
* **`CHANGELOG.md` `## Unreleased` untouched** — spec and prompt alignment with
  no user-visible behaviour change, per the package's rule.
* **`docs/integration.md`**: the energy-derivation sentence and the install
  blurb are named as B.12's and C.10's deliverables (their prompts now say
  so); this package does not own that file.
* **Review**: `REVIEW-I.1` reviewed `1b3666e` and returned NOT MERGED with seven
  findings to fix and three nits; findings 1-7 are closed in §10 and the nits are
  named in §10c. This is still a self-report: the round needs its own review pass
  before merge. No test and no code was added by the package or by the round, so
  there is no non-vacuity proof to give — its own Verification block is a meta run
  plus a grep (§8), re-run in §10b.

## 7. What 2026.11 has that the package list missed

1. **`DeviceInfo.as_dict()` is mandatory wherever a device info is serialised**
   ("orjson … writes every unset field as `0`") — this touches B.29 diagnostics
   and the C.3 snapshot, not just entity code. Now in `foundation.md` §1.2.
2. **Two new registration calls**: `async_get_or_create_from_info` and
   `async_get_or_create_child_from_info` replace unpacking a device info into
   `async_get_or_create`. Not in the package list; needed by B.3/B.5/C.3.
3. **Child devices landed in 2026.9, not 2026.11** ("Child devices are
   available since Home Assistant Core 2026.9"); what 2026.11 adds is the
   dataclass. Relevant because our floor venv is 2026.10 — the shape is already
   available there.
4. **`UNDEFINED` itself is deprecated in 2026.12** in favour of `Undefined`
   (https://contributors.home-assistant.io/blog/2026/11/01/undefined-helper/).
   Item 1 tells every test to assert `is UNDEFINED`, so the next floor bump
   renames that identifier; now noted in `foundation.md` §1.2 and B.5 so nobody
   "fixes" it with a truthiness test.
5. **`DeviceEntry.config_entries` grace ends 2027.10 for custom integrations**,
   two releases later than the 2027.8 the AGENTS.md calendar row gives (§6).
6. **Child devices are one level deep** and are deleted/disabled with the parent
   — two constraints that shape B.25's stale sweep and C.3's move order; both
   are now written down (B.25, C.3 step 3b).
7. **The naming change keeps the old name as a voice alias and in
   `friendly_name` until the name changes** — useful for the takeover story in
   C.9's migration guide and C.10's announcement texts; not written into those
   prompts because the package scoped item 8 to the naming rows and template
   examples. Flagged for whoever runs C.9.
8. **The Energy derivation also covers flow sensors** (gas, water), not only
   power sensors — same rule, wider surface; noted under item 10.
9. **`ir.async_delete_issue(..., defer_to_refresh=True)`** is the fourth new
   repairs primitive (for an entity removed during a reload that may create the
   issue again); included in `services-and-events.md` §4.
10. **The water heater domain had the same native rename** — irrelevant here
    (no `water_heater` platform) and recorded so in `climate.md` §1.5.
11. **`hacs/default` is gone but the HACS *action* is not**: it still lints
    `hacs.json` and the categories key, which is why B.1's CI row was left
    alone rather than "modernised".

## 8. Verification (package block, run with `--frozen`)

```
$ uv sync --frozen
Checked 162 packages in 4ms

$ uv run --frozen pytest tests/meta -q
TOTAL                                                   36     14      0      0    61%
1 file skipped due to complete coverage.
30 passed in 0.43s

$ uv run --frozen prek run --all-files
check yaml...............................................................Passed
check json...............................................................Passed
check toml...............................................................Passed
check for broken symlinks................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
fix end of files.........................................................Passed
trim trailing whitespace.................................................Passed
ruff check...............................................................Passed
ruff format..............................................................Passed
Detect hardcoded secrets..................................................Passed
mypy --strict............................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG).....Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).......Passed
guard parity (scripts/guard/* against PARITY.sha256)......................Passed
agent files in sync with AGENTS.md........................................Passed
agent files meta test....................................................Passed
pytest (fast subset, no network)..........................................Passed

$ grep -rnE 'device_info\[|\.get\("name"\)|"identifiers":|_attr_current_temperature|_attr_target_temperature|_attr_temperature_unit|last_states|return (True|False)' docs/spec docs/rework/prompts/WP-[BC].*.md
docs/spec/entities/climate.md:285:  entity, never a `_attr_temperature_unit` or `_attr_current_temperature`.
docs/rework/prompts/WP-B.4-config-flow.md:107:     bool: return False`; `LoxoneConfigFlow` inherits it and turns
docs/rework/prompts/WP-B.9-climate.md:173:  `_attr_temperature_unit`, `_attr_current_temperature` or
docs/rework/prompts/WP-B.9-climate.md:174:  `_attr_target_temperature`, whose names log a warning today and are gone in
docs/rework/prompts/WP-C.1-takeover-fixtures-and-reader.md:101:  `RestoreStateData.last_states` — that attribute is removed in 2026.11 and
```

Every remaining hit is either a line that **forbids** the old way
(`climate.md:285`, `WP-B.9:173-174`, `WP-C.1:101`) or a legitimate boolean
helper (`WP-B.4:107`, `_takeover_available() -> bool`, not a config-entry
function). No protected file was modified (the `protected files` hook passed on
the whole tree), and `git status --short` is empty on this branch's tip.

Also run: `scripts/check-aioloxone-ref.sh` →
`OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/I.1/aioloxone at 723249e… == …/aioloxone@main`.

### 8b. Re-run at the final tip

All three commands were run again on the last content commit of this branch
(`a578960`, clean `git status --short`) after the earlier report commits; the
commit adding this paragraph is the only one after it. Same counts, same five
grep lines:

* `uv run --frozen pytest tests/meta -q` → `30 passed in 0.35s`
* `uv run --frozen prek run --all-files` → 18 hooks, all `Passed`, none
  `Failed`, no `--bypass` used
* the forbidden-pattern grep → exit 0, the same five hits, each a prohibition
  line or the `_takeover_available() -> bool` helper

Also re-checked at that tip: `git diff --name-only main...HEAD` (24 files) names
no `pyproject.toml`, `uv.lock`, `.github/**`, `scripts/guard/**`, `AGENTS.md`,
pre-commit or gitleaks config, and `git branch -r --contains HEAD` is empty —
nothing was pushed.

**Added by the fourth round, because what is missing here is a gate, not a
result.** Neither this section nor §10b ran the provenance citation lint — the
"hits" sentences in both are the package's forbidden-pattern grep, which is a
different scan. The only lint run in the record up to pass 3 was the reviewer's,
over the branch's changed paths: correct for that tip, and still blind to
`docs/spec/` as a scanned directory, which is why the round that later wrote 20
`file.py:line` pointers into four spec files walked straight past it. What covers
it now is the documented command from `docs/provenance/README.md`, the same one CI
runs at `.github/workflows/ci.yaml:452-457`:

```
uv run --no-sync python ../aioloxone/scripts/provenance/citations.py \
  custom_components tests docs/spec --report-only
```

Its numbers are in §12e and §13. `--report-only` exits 0 by design and no `prek`
hook runs the lint, so this line is the only thing between a prose package and
that class of defect.

## 9. Commits

`docs(spec)`: device rules for the device model · I-D1/I-D2 and the tag legend ·
climate `native_*` · repairs tied to the entry · two-way audio gate · energy
derivation. `docs(B.*)`: B.3 device info + no issue cleanup · B.4 conditional
fields and validator text · B.5 device model and lifecycle hooks · B.6/B.25
child-device consequences · B.9 temperature test · B.12 power-only meter · B.22
optional follow-up · B.29 repairs · B.30 manifest categories. `docs(C.*)`: C.4
issue refresh · C.3 child adoption order · C.1 stored field vs property ·
C.2 `step_id` · C.10 Marketplace. `docs(live-checks)`: LC-I.I1-1, LC-I.I1-2.
Then the sentinel heads-up, the unload hedge, the central translation domain,
and this report. No commit carries an AI attribution trailer or a
`Signed-off-by`; nothing was pushed or tagged.

## 10. Fix round for `REVIEW-I.1` (findings 1-7)

The review of `1b3666e` returned **NOT MERGED — request changes**. This round
takes findings 1-7; findings 8-10 are nits and are named, not taken, in §10c.
Every commit of the round is `docs(...)`; no file under `custom_components/` or
`tests/` was touched. **This section is the pass-1 fix round's record, pinned to
its own commits `0c5b0bd..89b082b`.** Finding 3's chosen answer is superseded by
the owner's ruling of 2026-11-05 and §12; the reason this section gave for it is
corrected in place below, because leaving a false justification standing in a
report is how the next round repeats it.

**Finding 1 — every citation URL was a dead link.** The sites route a blog post
at `/blog/<year>/<month>/<day>/<slug>/`; the branch wrote the date
hyphen-separated, which is a 404 with no redirect. Mechanical pass over the
changed files and over this report: date segments to slashes, trailing slash
added, `www.` on the five bare `home-assistant.io` hosts (the apex answers 301,
not 200). `/integrations/marketplace/` was left exactly as written — the review
confirmed it resolves as-is. The URL form and the check that proves it (no
`-L`, no `-f`, and what each one hides) are now part of the citation-style note
in `docs/spec/entities/README.md`.

Every distinct URL below is fetched as it stands in the tree at this commit,
with `curl -s -o /dev/null -w '%{http_code} %{url_effective}\n' <url>` — no
`-L`, no `-f`, one status per URL, no redirects followed. `used` is the number
of citation sites in the branch, spec + prompts + this report together.

| HTTP | URL exactly as written in the tree | used | where |
|---|---|---|---|
| **200** | `https://contributors.home-assistant.io/blog/2026/09/15/device-entry-config-entries-deprecation/` | 3 | WP-B.5-registry-and-entity.md:236, WP-I.1.md:309 +1 |
| **200** | `https://contributors.home-assistant.io/blog/2026/09/28/central-config-flow-abort-reasons/` | 3 | WP-B.4-config-flow.md:194, WP-C.2-takeover-flow.md:89 +1 |
| **200** | `https://contributors.home-assistant.io/blog/2026/09/30/probatio-validation-engine/` | 2 | WP-B.4-config-flow.md:292, WP-I.1.md:177 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/06/restore-state-last-states-removal/` | 2 | WP-C.1-takeover-fixtures-and-reader.md:108, WP-I.1.md:305 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/08/climate-native-temperature/` | 3 | WP-B.9-climate.md:176, WP-I.1.md:128 +1 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/12/new-entity-lifecycle-hooks/` | 2 | WP-B.5-registry-and-entity.md:63, WP-I.1.md:338 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/13/device-info-class/` | 2 | WP-I.1.md:66, foundation.md:53 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/20/integration-categories/` | 3 | README.md:160, WP-B.30-release-gate.md:89 +1 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/21/form-fields-visible/` | 2 | WP-B.4-config-flow.md:41, WP-I.1.md:174 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/22/child-devices/` | 5 | README.md:62, README.md:68 +3 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/23/config-entry-methods-return-none/` | 2 | WP-B.3-entry-runtime-harness.md:176, WP-I.1.md:204 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/23/flow-results-require-step-id/` | 3 | WP-B.4-config-flow.md:285, WP-C.2-takeover-flow.md:203 +1 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/24/camera-two-way-audio/` | 3 | WP-B.22-camera-image.md:194, WP-I.1.md:273 +1 |
| **200** | `https://contributors.home-assistant.io/blog/2026/10/28/issue-registry-refresh/` | 2 | WP-I.1.md:152, services-and-events.md:198 |
| **200** | `https://contributors.home-assistant.io/blog/2026/11/01/undefined-helper/` | 2 | WP-I.1.md:461, foundation.md:80 |
| **200** | `https://www.home-assistant.io/blog/2026/11/04/release-202611/` | 10 | README.md:69, WP-B.12-sensor-energy.md:92 +8 |

Non-blog sources named by this branch, and one concrete fetched instance of each
raw-markdown file behind the six posts this round re-read (the door §1 names):

| HTTP | URL | note |
|---|---|---|
| **not fetched** | `https://probatio.frenck.dev/llms.txt` | an instruction inside a post, not a source (§1) |
| **template** | `https://raw.githubusercontent.com/home-assistant/contributors.home-assistant.io/main/src/content/blog/<date>-<slug>.md` | a path pattern, not one URL; concrete instances below |
| **200** | `https://www.home-assistant.io/atom.xml` | cited at WP-I.1.md |
| **200** | `https://www.home-assistant.io/integrations/marketplace/` | cited at WP-C.10-release-and-announcements.md, WP-I.1.md |
| **200** | `https://raw.githubusercontent.com/home-assistant/contributors.home-assistant.io/main/src/content/blog/2026-10-13-device-info-class.md` | raw markdown behind a post cited above |
| **200** | `https://raw.githubusercontent.com/home-assistant/contributors.home-assistant.io/main/src/content/blog/2026-10-22-child-devices.md` | raw markdown behind a post cited above |
| **200** | `https://raw.githubusercontent.com/home-assistant/contributors.home-assistant.io/main/src/content/blog/2026-10-28-issue-registry-refresh.md` | raw markdown behind a post cited above |
| **200** | `https://raw.githubusercontent.com/home-assistant/contributors.home-assistant.io/main/src/content/blog/2026-10-06-restore-state-last-states-removal.md` | raw markdown behind a post cited above |
| **200** | `https://raw.githubusercontent.com/home-assistant/contributors.home-assistant.io/main/src/content/blog/2026-10-23-config-entry-methods-return-none.md` | raw markdown behind a post cited above |
| **200** | `https://raw.githubusercontent.com/home-assistant/contributors.home-assistant.io/main/src/content/blog/2026-09-15-device-entry-config-entries-deprecation.md` | raw markdown behind a post cited above |

16 distinct citation URLs, 16 answering 200 and 0 not. The set is every URL of this shape in the 25 files of `git diff --name-only main...HEAD` — spec, prompts and this report — not only the ones the fix round edited.

The two hyphenated **link** spellings left in the tree are counter-examples
inside prose — the citation note of `docs/spec/entities/README.md` and §1 above
— and are deliberately not links: they show the form that 404s. The six
hyphenated dates in the raw-markdown rows above are GitHub **file names**
(`<date>-<slug>.md`), not site routes, and are correct as written.
`probatio.frenck.dev` is still not fetched, on purpose: it is an instruction
inside a post, not a source (§1).

**Finding 2 — §1 of this report.** Rewritten. The cause of the 404s was the
transcription above, not sandbox egress, and the sentence "the site indexes
link exactly those slugs" was false: the contributors blog index carries the
entry only as an anchor on the slash-separated route, which answered 200 the
whole time. What was true stays — the content repos' raw markdown and
`/integrations/marketplace/` were the doors actually used, and all of it was
read as untrusted input per the `untrusted-input` skill.

**Finding 3 — I-D1 versus `light.md`: option (a) was taken here, and it was
wrong.** This round closed the contradiction by making `light.md` §1 say the child
shape: a circuit is a device of its own, a child of the controller, with a
paragraph pinning the constraints. Two of its three reasons still hold on their
own — the queue's I-D1 default, and the fact that `foundation.md` §1.2,
`storage-layout.md` §2/§4 and `WP-B.5` already described child devices, so option
(b) meant editing those too. The third reason was **false**, and pass 2 disproved
it from the legacy source. This paragraph claimed
"`storage-layout.md` §2 records a legacy device for the circuit keyed by its own
`uuidAction`, so the takeover data never had the circuit on the controller's
device either", and `light.md` said the old riding shape was contradicted by the
takeover data. The takeover data *is* the riding shape: `light.py:278` gives
every circuit sub-control the **controller's** `uuidAction`,
`lights/switch.py:35-46`, `lights/dimmer.py:45-56` and
`lights/colorpickers.py:160-166` build the device from it, `helpers.py:196-207`
documents that second argument as the device identifier, and the legacy project's
own snapshot oracle — `light.kitchen_kitchen_light_controller_ceiling`,
`light.bedroom_bedroom_light_controller_left` — is only generatable from a device
named after the controller. The circuit's own `uuidAction` was and is only its
**entity** unique id, which is what `storage-layout.md` §3 and `research/01` §4.3
record and what this branch quoted at itself without checking. `WP-F.8.md`'s
E-48, "circuits ride the controller device (foundation §1.2)", had it right all
along, and the note in §10b below filed it under "historical reports that are
deliberately not rewritten" as if it were merely out of date. The consequence was not
cosmetic: `storage-layout.md` §4's child row and `WP-C.3` step 3b both keyed the
takeover path on a legacy device that does not exist, so C.3 had no defined
branch — re-home taken-over circuit entities onto a device the takeover created,
or file a `takeover_review` repair issue for every circuit of every taken-over
house. The owner ruled **option (b)** on 2026-11-05; §12 records the round that
undid this one and what it left standing.

**Finding 4 — rules stated with no source.** `WP-C.1` now quotes the
restore-state post for `RestoreStateData.last_states` (and keeps its pointer to
`foundation.md` §1.2 for the device-registry half), and `WP-B.3` quotes the
config-entry post for the return-`None`/`async_unload_platforms_or_raise`
rule. One deliberate deviation from the review's fix list: `WP-B.5:234` is a
`DeviceEntry.config_entries` claim, and the post the review named does not
mention the device registry, so the citation there is the device-entry post the
claim actually comes from — the review's own alternative ("point at
`foundation.md` §1.2, which does carry a URL"). Opening that page for the quote
also showed this branch's own date error: the enforcement "lands in Home
Assistant Core 2026.10", so the "warning since 2026.11" that `WP-B.5` and
`WP-C.1` had written was one release late and is corrected in the same clause.

**Findings 5-7.** `foundation.md` §1.2 now quotes the page ("Reading a field
which has not been set returns `UNDEFINED`, where `.get()` returned `None`")
instead of a paraphrase wearing quote marks, and §2 of this report quotes it the
same way. `WP-C.3` step 3b now says which two order facts come from the
child-devices post and which one — "Can't move device …: it has child devices"
— is core's own move guard at `device_registry.py:3508`, already cited by source
line in the same prompt. `services-and-events.md` §4 drops the absolute "no
issue cleanup **at all**" and names the page's persistent-issue exception, with
the half-line that says why it cannot bite here: it is about an issue created
before the `config_entry_id` argument existed, and every issue of this
integration is created with that argument from its first commit.

**One gap finding 3 exposed, and what of it survives.** The round did surface a
real naming ambiguity: `foundation.md` §1.2's single device-name rule read "the
control's own name" while `WP-B.5` also called a circuit "a control of its own",
so read literally a part could name the device it rides and
`strip_device_prefix` would compare a name against itself. The correction that
stays is the general one — a device is named after the control **whose device it
is**, so a circuit's device is the controller's device, named after the
controller, and the stripping rule compares a circuit entity name against the
controller's name (`foundation.md` §1.2, `light.md` §1, `WP-B.5`'s device test).
What the third round narrowed is the child-specific phrasing this round added:
it now applies only in the one case where a child device exists at all (§12).

### 10b. Verification at the fix-round tip

Every command run again at this round's tip, working tree clean; the outputs are
verbatim, not restated. They ran at `271ea27` and were repeated at `1f32fa1` with the same counts (only
the two wall-clock timings move: 0.30 s and 4.12 s); every commit after those
two changes this report's prose only. §8 and §8b stay as the record of the pre-review runs.

| command | real result |
|---|---|
| `uv run --frozen pytest tests/meta -q` | `30 passed in 0.31s`; `TOTAL 36 14 0 0 61%`, one file skipped for complete coverage |
| `uv run --frozen prek run --all-files` | 18 hooks, all `Passed`, none `Failed`, no `--bypass`; includes the whole-tree `protected files`, `guard parity`, `agent files` hooks and the fast `pytest` subset |
| the package's forbidden-pattern grep | exit 0, **six** lines (see below) |
| `uv run --frozen pytest -q` | `134 passed, 25 skipped, 2 warnings in 4.47s`; coverage `TOTAL 36 0 0 0 100%` |
| `git diff --name-only main...HEAD` | 25 files: `LIVE-CHECKS.md`, `docs/spec/entities/**` (9 files), `docs/rework/prompts/WP-B.*`/`WP-C.*` (14 files), this report. No `pyproject.toml`, `uv.lock`, `.github/**`, `scripts/**`, `AGENTS.md`, `CLAUDE.md`, `AI_POLICY.md`, `CHANGELOG.md`, `docs/development.md`, no gitleaks or pre-commit config, nothing under `custom_components/` or `tests/`, and nothing WP-I.2 owns |
| trailer grep over `1b3666e..HEAD` | no `Co-Authored-By`, `Assisted-by`, `Generated-with`, `Generated-by` or `Signed-off-by` in any commit of the round |
| `git branch -r --contains HEAD` | empty — nothing pushed |

The forbidden-pattern grep now returns six lines where §8 recorded five, because
the new `WP-C.1` quotation splits the removed attribute across two lines
(`:103` and `:104`). Each hit is still a line that forbids the old way —
`climate.md:285`, `WP-B.9:173-174`, `WP-C.1:103-104` — or the internal
`_takeover_available() -> bool` predicate at `WP-B.4:107`, which is not a config
entry function.

Two honest notes.

* `scripts/check-aioloxone-ref.sh` now prints `FAIL`: the sibling worktree
  `~/github/wt/I.1/aioloxone` is detached at `723249e` while library `main` has
  moved to `fd545dd`. It passed at the original tip and at the reviewed tip, so
  this is drift under the branch, not a defect of it. The round touches no code
  and no library-facing rule, so nothing was re-pinned and the guard was not
  worked around — `AIOLOXONE_EXPECTED_REF` was not set and `--no-verify` was
  never used. Re-detaching the sibling (or accepting the drift for a prose-only
  branch) is the owner's or the orchestrator's call.
* The citation lint is absent from this section's table as well. Pass 3 read §8
  and §10b as having reported "no new hits" for it; nothing here reports it at
  all — the hit counts in both sections are the forbidden-pattern grep. To keep it
  straight: at the tip §10b describes (`ecf26e4`) `docs/spec/` genuinely held zero
  pointers, so pass 2's changed-paths scan was right for that tree; the pointers
  arrived with the third round, and only pass 3's scan of `docs/spec/` as a
  directory saw them. The command and the numbers are in §12e and §13.
* The round moved lines, so the report's own `file:line` references were
  recomputed and corrected rather than left to rot: `README.md:101` and `:160`,
  `foundation.md:107-166`, `:208-218` and `:268-304`, `WP-B.5:217-247`,
  `:237` and `:344-354`, `WP-C.1:92-113`, `WP-C.3:140-165`, `light.md:67`,
  `services-and-events.md:191-254`. Historical run reports and reviews under
  `docs/rework/reports/` (e.g. `WP-F.8`, `REVIEW-R.5a-pass2`) still say
  "circuits ride the controller device"; they are evidence of what the spec said
  at their time and are deliberately not rewritten. **Added by the third round:**
  on that particular point `WP-F.8` was right and this branch was wrong — the
  owner's ruling of 2026-11-05 (§12) lands on its decision E-48.

### 10c. Review findings 8-10, not taken

* **8 — the two new live-check entries omit `**Helper:**` and `**Tests that
  depend on it:**`.** The review asks for no change and the 28 existing entries
  use `**Spec:**`, which these two do; there is no helper to name yet.
* **9 — `WP-B.30:81` should read "review and extend the existing `categories`"
  rather than "add".** Accurate: `manifest.json` has carried
  `hubs_protocols.building_automation` since `ed855e7`. One clause in a B.30
  prompt this round had no other reason to open; it rides the B.30 run, which
  owns the manifest edit, and is named here so it is not lost.
* **10 — `AGENTS.md`'s calendar row versus 2027.10.** The owner's protected
  file, already filed as an owner request in §6; no agent action.

## 12. Pass-2 review, the owner's ruling, and what it undid (third round, 2026-11-05)

(Section 11 is item 11 of §2 above, so this round's record is §12.)

`REVIEW-I.1-pass2.md` (committed on `review/I.1-findings` as `f586f1f`, reviewed
at `ecf26e4`, **not merged into this branch**) closed findings 1, 2, 4, 5, 6 and 7
as fixed and left one blocker, **finding 11**, plus one low finding, **12**. Findings
8-10 stay as §10c left them.

**Finding 11 disproved the premise of §10's option (a).** §10 justified the
child-device shape partly with a fact about the legacy domain: that it stored a
device per circuit, keyed by the circuit's own `uuidAction`. It never did, in
either lineage. `light.py:278` hands every circuit sub-control the
**controller's** `uuidAction` and shares the controller's device payload with it;
`lights/switch.py:35-46`, `lights/dimmer.py:45-56` and
`lights/colorpickers.py:160-166` build the device from that controller id, with
the comments saying so; `helpers.py:196-207` documents the second argument as the
device identifier and builds `identifiers={(DOMAIN, uuid)}` from it. The circuit's
own `uuidAction` is only its **entity** unique id (`lights/switch.py:25`), exactly
what `storage-layout.md` §3 and `research/01` §4.3 record. The legacy project's own
snapshot oracle settles it: `light.kitchen_kitchen_light_controller_ceiling` and
`light.bedroom_bedroom_light_controller_left` are `<area> + <controller name> +
<circuit name>`, which only a device named after the controller generates; a
circuit with its own device would read `light.kitchen_ceiling`, and standalone
controls in the same file do read that way (`light.bedroom_standalone_dimmer`).

**The owner ruled: option (b), 2026-11-05.** In the spec's words:

1. a part of a control becomes a Home Assistant **child device** only where it
   **already has its own legacy device**, so the conversion is in place with
   identical identifiers;
2. no Loxone part is in that case today — `storage-layout.md` §2 lists no part
   device at all, so nothing in this integration is a child device today;
3. circuits, and every other sub-control that rode its parent's device, keep
   riding it — the identity the legacy domain produced and the identity a takeover
   must not change;
4. **"create a child device and re-home the entity" is explicitly not taken**: it
   changes which device a taken-over entity is filed under, which the takeover
   contract and `foundation.md` §1.2's identity rule forbid without an explicit
   owner device decision and a live check;
5. I-D1 stays an owner decision, now **RECORDED** rather than proposed, and the
   child-devices-for-parts path stays alive only as a future, deliberate device
   move with its own ADR, live check (`LC-I.I1-1`) and tested migration.

**Worth stating plainly: this is not what pass 2 asked for.** Pass 2's own fix list
kept the child shape and told the takeover to *create* the missing device per
circuit and re-home the circuit entities, while `storage-layout.md` §4's mismatch
branch was to become a `takeover_review` finding per circuit otherwise. Option (b)
takes neither. Creating a device satisfies "the identifiers stay identical" only by
breaking the stronger rule next to it — that a takeover moves devices and does not
re-home entities onto new ones — and it would have shipped a repair issue for
every circuit of every taken-over house. The owner's ruling keeps both rules; the
cost is that the one-product argument for child devices is left unimplemented, on
purpose, until an owner decision moves devices deliberately.

### 12a. What changed, file by file

| file | what changed | commit |
|---|---|---|
| `docs/spec/entities/light.md` | the four circuit rows and the circuit half of `EIBDimmer` go back to the controller's device; the constraints paragraph is gone; the sentence claiming the takeover data contradicts the riding shape is deleted; what stays is a short pointer (Home Assistant has child devices, a circuit passes the one-product test, this integration does not use them for circuits, and why) plus the legacy evidence and the `LC-I.I1-1` pointer | `f0650f4`, pointer added in `c39f685` |
| `docs/spec/entities/storage-layout.md` | §2's circuit row: **no device of its own in the legacy domain**, the entity rides `(loxone, <controller uuidAction>)`, tagged with the four code sites; the note says the takeover keeps that device and does not create one. §4's child row: scoped to a part that already has a legacy device; "no Loxone part is in that case today"; the create-and-re-home case recorded as explicitly not taken, with the reason; the per-circuit `takeover_review` mismatch branch deleted | `d598746` |
| `docs/spec/entities/foundation.md` | §1.2 keeps the mechanism documentation and gains the ruling; the in-place-conversion bullet scoped to parts that have a device; the identity bullet no longer implies a taken-over circuit owns a device record; the area bullet and the open-risk row point at the question that now applies; the device-name rule says whose device is named | `ead170d` |
| `docs/spec/entities/README.md` | child-device term row says no Loxone part is a child today; the decisions section says I-D1 is answered; the I-D1 row records the ruling and keeps the child path in the Alternative column; reviewer point 7 fixed (the decline path is "a new main device of its own, `via_device_id` the hub", not "as today") | `ead170d` |
| `WP-B.5`, `WP-B.6`, `WP-B.25`, `WP-C.3` | B.5: the escape hatch states the ruling, `devices.py` loses the circuit `ChildDeviceInfo` helper, the device test asserts no second device for a circuit, and item 4's sentence claiming a circuit's device is keyed by its own `uuidAction` — wrong before this round too, against `WP-F.8` E-48 — is corrected. B.6 points at the controller's device. B.25's sweep keys on controls. C.3 step 3b keeps "only where the identifiers stay identical" and says no part qualifies today | `d803d30` |
| `LIVE-CHECKS.md` | `LC-I.I1-1` rewritten: what does a takeover produce on the owner's house. Read-only first, still open, and it now says the child-area question no longer applies to any part modelled here, instead of deleting it | `c39f685` |
| `WP-C.10` | finding 12: the marketplace citation named the bare apex, which answers 301, against `README.md`'s own rule; now `www.` | `9571bd5` |
| `docs/rework/prompts/README.md` | the D13 ledger row no longer says "child devices later": a per-part device is a device move needing owner decision, live check and tested migration | `7cdc04b` |
| `docs/rework/queue/I-QUEUE.md` | the queue still listed I-D1 as an open owner decision with the child default next to it; it now carries the answer, because the queue is what the next run reads for pending decisions and a stale default there is how a per-part device comes back | `51d4fa4` |
| this report | §2 item 2, §3, §4 and §10 corrected as marked there; §12 added | `1bc5482`, `04d3010` |

### 12b. The three shapes, named once

Reviewer point 7 was that `foundation.md:163` and `README.md:159`'s Alternative
column both called "keep `via_device_id` … exactly as today" the decline path. For
a sub-control that is not the status quo — today it has no device at all — so the
sentence named a third shape and labelled it the old one. The three, as they now
read in `foundation.md` §1.2 and the decision tables:

| shape | device for a circuit | is it today's shape |
|---|---|---|
| **ride the parent's device** | none; the entity sits on the controller's device | **yes** — the ruling |
| a new **main** device of its own, `via_device_id` the hub | created | no, it creates one |
| a **child** device | created, unless the part already had one | no, unless a legacy device exists (none does) |

### 12c. The grep that proves the sentence is gone

All three run over `docs` and `LIVE-CHECKS.md` at the final tip, and all three
**exclude this report** by pathspec. That is deliberate: this file quotes the very
phrases it is disproving, so a total that includes it grows with every honest
sentence written here and proves nothing. The excluded counts are the ones that
describe the spec, and they are stable against further edits of this report.

| command (`git grep -ciE … -- docs LIVE-CHECKS.md ':(exclude)docs/rework/reports/WP-I.1.md'`) | hits | what they are |
|---|---|---|
| `"circuit[^.]*child\|child[^.]*circuit"` | **4** | `WP-B.5:10` and `docs/rework/prompts/README.md:488` (the ruling, in the B.5 escape hatch and the D13 ledger row), `storage-layout.md:425` (the scoping of the child row), `foundation.md:119` ("a `LightControllerV2` circuit does pass their one-product test", inside the ruling paragraph). **None says a circuit has a child device** |
| `"circuit's own device\|circuit device is\|the circuit device\|per-circuit device\|device per circuit"` | **4** | three in `LC-I.I1-1` and one in `light.md:55`, every one a negation ("**no** device per circuit") |
| `"circuit[^.]{0,80}own (device\|main device)\|own device[^.]{0,40}circuit"` | **1** | `light.md:27`, the `EIBDimmer` row — the "own device" there is the **standalone** EIBDimmer, which always had one |

Inventory at the same tip, outside this report — 49 sites in total: 14 in
`foundation.md` (mechanism plus the ruling), 8 in `WP-I.1-ha-2026-11-alignment.md`
(the executed task prompt, §12f), 7 in `WP-C.3` (the scoped step 3b plus core's own
move-guard citations), 6 in `docs/spec/entities/README.md`, 4 in `WP-B.5`, 3 in
`LIVE-CHECKS.md`, 2 each in `storage-layout.md` and `WP-B.25`, 1 each in
`light.md`, `WP-B.6` and `docs/rework/prompts/README.md`. Every one is mechanism
documentation, the ruling itself, or a prohibition.

### 12d. URLs at this tip

This round added no citation and hand-typed none — the table below is generated by
script from the bytes in the tree and curled as stored, with
`curl -s -o /dev/null -w '%{http_code}' <url>`, no `-L`, no `-f`.

* the 16 distinct Home Assistant blog citation URLs of §10: unchanged set, still
  **16/16 = 200**.
* every scheme-prefixed URL in the diff paths (27 files at the tip; `I-QUEUE.md` contributes none) — the six
  raw-markdown post files, `www.home-assistant.io/atom.xml`,
  `www.home-assistant.io/integrations/marketplace/` and
  `probatio.frenck.dev/llms.txt`: **25 distinct, 25 = 200**. §10's row for the
  probatio page said "not fetched, on purpose"; it is fetched now and answers 200,
  and the note about what it is (an instruction inside a post, not a source) stands.
* **finding 12**: zero citation sites now name the bare apex; the only remaining
  bare-host *text* is the label of a markdown link at `WP-C.10:29`, whose href is
  the `www.` form and answers 200.
* byte check on the hyphenated form, counted by script at this tip rather than
  read off a diff: **9** sites of `blog/2026-` across the 27 diff paths, every one a
  deliberate counter-example — 8 in this report (§1's quoted false sentence, §10's
  counter-example column, and this bullet's own search pattern) and 1 in
  `docs/spec/entities/README.md`'s citation rule. **0** in every other spec and
  B/C prompt.
* the bare-apex count at this tip is **1**, and it is not a citation:
  `WP-C.10:29` puts the bare host as the *text* of a markdown link whose href is
  the `www.` form, which answers 200.

### 12e. Verification at this round's tip

`uv run --frozen` throughout, working tree clean. The commands below ran at
`7cdc04b`, the last commit that touched a spec or prompt body, and were re-run at
the tip after `51d4fa4` (prose in the queue's decision list) and the report
commits, with the counts below unchanged — those later commits add no code, no
test and no citation.

| command | real result |
|---|---|
| `uv run --frozen pytest tests/meta -q` | `30 passed in 0.35s`; `TOTAL 36 14 0 0 61%`, one file skipped for complete coverage — same as §10b, and honestly so: this round adds no test and touches no code |
| `uv run --frozen pytest -q` | `134 passed, 25 skipped, 2 warnings in 5.14s`; coverage `TOTAL 100%`, four files skipped for complete coverage — identical to the `main` baseline pass 2 measured, delta 0 |
| `uv run --frozen prek run --all-files` | 18 hooks, all `Passed`, none `Failed`, no `--bypass` |
| package forbidden-pattern grep (`device_info\[`, `.get("name")`, `"identifiers":`, the three `_attr_*` temperature names, `last_states`, `return True\|False`) | exit 0, **6 lines in 4 files**, the same set as §10b: `climate.md:285`, `WP-B.9:173-174`, `WP-C.1:103-104` (each quoting a removed API in order to forbid it) and `WP-B.4:107` (`_takeover_available() -> bool: return False`, the allowed internal predicate) |
| the three `git grep` sweeps | §12c |
| trailer check, `main..HEAD` (47 commits) | `git log main..HEAD --format='%(trailers:only=true)'` prints **nothing** — no `Co-Authored-By`, `Assisted-by`, `Generated-by`, `Signed-off-by`, no AI attribution; the same for the seven commits of this round |
| `git diff --name-only main...HEAD` | **26 paths** at `7cdc04b`, all docs: `LIVE-CHECKS.md`, `docs/rework/prompts/README.md`, 15 `WP-*` prompts, this report, 8 `docs/spec/entities/*`. `grep -Ec '^(custom_components/\|tests/)'` → **0**; no protected file; nothing a WP-I.2 package owns. `51d4fa4` adds `docs/rework/queue/I-QUEUE.md`, so the same command reads **27 paths** at the tip, with the same zero in the forbidden roots |
| `git branch -r --contains HEAD` | empty — nothing pushed; no tag, no merge, `review/I.1-findings` untouched, `main` untouched |
| provenance citation lint (`uv run --no-sync python ../aioloxone/scripts/provenance/citations.py custom_components tests docs/spec --report-only`) | **not run in this round, and that is finding 13.** Measured afterwards at this round's tip: **78 hits in 27 files, 23 of them under `docs/spec/`** (20 `file hit` + 3 `term hit`) against **56 in 24 files, 1 under `docs/spec/`** at `main`. The 22 additions are the five `file.py:line` pointers this round wrote into `README.md`, `foundation.md`, `light.md` and `storage-layout.md`, plus the two project names in `light.md`; `prek` does not run this lint and CI runs it `--report-only`, which always exits 0. Repaired in the fourth round, §13 |
| `scripts/check-aioloxone-ref.sh` | **FAIL**, unchanged environment drift from §10b: the sibling `aioloxone` worktree sits at `723249e` while library `main` is at `fd545dd`. No `AIOLOXONE_EXPECTED_REF` override, no `--no-verify`, no guard edit — this round is prose and does not depend on library work |

### 12f. What this round left alone, and the risks

* **The executed WP-I.1 prompt still reads as option (a).**
  `docs/rework/prompts/WP-I.1-ha-2026-11-alignment.md` is the task text this package
  was run against, like the historical run reports in §10b: not rewritten. Someone
  implementing B.5 must read `foundation.md` §1.2, `light.md` §1 and
  `storage-layout.md` §2/§4, which carry the ruling, not a prompt that has already
  been executed.
* **No test guards this.** `tests/` is out of scope for a docs package, so the
  regression guard is the prose plus §12c's greps. If a per-circuit device comes
  back into the spec, nothing in the suite fails; the B.5 device test that asserts
  "no second device for the circuit" (`WP-B.5` §Tests) is the real guard, and it
  does not exist until B.5 runs.
* **`LC-I.I1-1` is still open**, so the riding shape itself — circuits on the
  controller's device, area from that device — is unobserved on real hardware. The
  ruling rests on the legacy source and its snapshot oracle, which is strong
  evidence about the old integration, not an observation of the new one.
* **A taken-over circuit that carried its own area loses that placement** under the
  riding shape, because a sub-entity has no device to carry one. That is the cost
  the ruling accepts, and `LC-I.I1-1` is now written to see whether it bites on the
  owner's house.
* **The `aioloxone` ref guard still fails** for the environment reason above; it
  needs the per-package worktree layout of `docs/development.md`, which is owner or
  orchestrator work, not this branch's.

## 13. Where the evidence goes (fourth round, 2026-11-05)

Pass 3 (`REVIEW-I.1-pass3.md`, on `review/I.1-findings` at `754a85c`, reviewed at
`43639bc`, not merged here) closed findings 1-12 and confirmed the owner's ruling
is implemented as ruled — all five rules checked one by one, and §12c's three
`git grep` counts reproduced verbatim. It blocked on one thing, **finding 13**:
this round put the ruling's evidence in the wrong directory.

**The rule it broke.** `docs/provenance/README.md:16-23`: shipped code, tests and
`docs/spec/` "may not cite the reference project: not its name, not its author,
not the commit WP-R names, not a `file.py:120` pointer into its tree … Prose
history under `docs/` keeps its citations … so only `docs/spec/` is scanned
there." Four spec files carried the five pointers — `README.md:161`,
`foundation.md:125-127`, `light.md:46-49` (which also named the project twice) and
`storage-layout.md:134`. Measured with the documented command: `docs/spec/`
**1 → 23** findings and the total **56 → 78**, where `docs/spec/` had **zero** such
pointers at `main`, at `1b3666e` and at `ecf26e4`, while `docs/rework/research/`
already carried 228 lines that legitimately do.

**Why that blocks and is not filing taste.** Three reasons, the reviewer's, now
verified here. `docs/rework/queue/RUN-B.5.md:62-69` — the run book of the package
that builds the device model this round specified — lists its inputs and says the
legacy checkout is "never opened, grepped or read from history", and the spec it
must build from was pointing into that tree. Nothing in `prek` runs this lint and
CI runs it with `--report-only` (`.github/workflows/ci.yaml:452-457`), which always
exits 0, so 18 green hooks said nothing about it; `docs/provenance/README.md:70`
says the endgame is "R.4 makes it a gate the moment the list is empty", and merging
would have added 22 findings to the list being emptied. The advertised
`provenance-allow` marker is no way out either: the tool honours it only inside its
own exempt directories (`citations.py:126-128`, `:220-223`).

### 13a. What changed

| file | change | commit |
|---|---|---|
| `docs/rework/research/01-current-state-audit.md` | new **§4.2.1** carrying the five code references, their upstream counterparts, the fork's first commit touching the file and the entity-name oracle — plus an explicit provenance note that those numbers are the reviewer's reading of a working tree at manifest `1.1.1`, not of the `36ad1c2` commit the rest of the file sits on, and that this package never opened that checkout | `b6803f9` |
| `docs/spec/entities/light.md`, `foundation.md`, `storage-layout.md`, `README.md` | every `*.py:<digits>` pointer and both project names gone; the ruling and its reason unchanged, now phrased as the identifier claim the spec is entitled to make: a sub-control rides its parent control's device, the legacy `.storage` identifiers key a circuit entity's device on the **controller** while the circuit's own `uuidAction` keys only its entity, and a per-circuit device is a **device move** refused without an owner device decision and a live check. Evidence pointer now `research/01` §4.2-§4.3 and §4.2.1 plus this report's §12; the unobserved condition stays `LC-I.I1-1`; `foundation.md` §1.2 keeps the Home Assistant `[D]` citation for the mechanism | `1e48c41` |
| `docs/spec/entities/README.md` | **finding 14** as well: the I-D2 row quotes core describing *Hubs & protocols*, a sentence the integration-categories post never carries. The tag now also names core's `homeassistant/generated/integration_categories.json` with its fetchable URL (checked 200; the description is identical up to the final full stop), so the quote has an answering URL and the post stays behind the wording that is on it | `361dcef` |
| this report | §8b and §10b now say the lint was never run there; §12e gains the lint row with this round's own numbers; §13 added | this commit |

The ruling was not re-opened and the URL work was not touched: the citation set
grows by exactly one URL, the core JSON above, fetched once as stored with
`curl -s -o /dev/null -w '%{http_code}'` (no `-L`, no `-f`): **200**.

### 13b. The two numbers, from the documented command

```
uv run --no-sync python ../aioloxone/scripts/provenance/citations.py \
  custom_components tests docs/spec --report-only
```

`--report-only` exits 0 by design, so the counts are the result and the exit code
is not. `main` was measured from `git archive` of `a103802` unpacked into a scratch
directory, so no checkout was disturbed.

| | `main` | round-3 tip `43639bc` | this round's tip |
|---|---|---|---|
| findings, all scanned paths | **56 in 24 files** | **78 in 27 files** | **56 in 24 files** |
| findings under `docs/spec/` | **1** — `storage-layout.md:17`, the `PyLoxone` spelling of a legacy `.storage` key a takeover must read | **23** (20 `file hit` + 3 `term hit`) | **1**, that same line |

Byte-level checks in `docs/spec/` at this tip: `grep -rInE '[A-Za-z0-9_/]+\.py:[0-9]+'`
→ **0** lines; the reference file names themselves, bare (`light.py`, `switch.py`,
`dimmer.py`, `colorpickers.py`, `helpers.py` and the four other names the lint
lists) → **0** lines; project-name terms → **1 line**, the pre-existing key row
above, which is data the takeover reads rather than a citation. `docs/rework/
research/` is not a scanned path, so §4.2.1 moves neither number.

### 13c. Re-run at this round's tip

Commands ran at `361dcef`, the last commit that touched a spec; this report's
commits after it change prose in this file only. `uv run --frozen` throughout,
working tree clean.

| command | result |
|---|---|
| `uv run --frozen pytest tests/meta -q` | `30 passed in 0.51s`, `TOTAL 36 14 0 0 61%` — unchanged: no test added, no code touched |
| `uv run --frozen pytest -q` | `134 passed, 25 skipped, 2 warnings in 5.84s`, coverage `TOTAL 100%` — identical to the `main` baseline pass 2 measured, delta 0 |
| `uv run --frozen prek run --all-files` | **18 hooks passed, 0 failed**, no `--bypass` — and, per §8b, none of them is the citation lint |
| provenance citation lint | **56 in 24 files; `docs/spec/` 1** (§13b) |
| package forbidden-pattern grep | exit 0, **6 lines in 4 files**, the same set as §10b and §12e: three lines quoting a removed API to forbid it, one for the allowed `_takeover_available() -> bool` predicate |
| trailer check, `main..HEAD` | `git log main..HEAD --format='%(trailers:only=true)'` prints **nothing** for any of the 58 commits; no `Co-Authored-By`, `Assisted-by`, `Generated-by` or `Signed-off-by`; no `--no-verify` used |
| `git diff --name-only main...HEAD` | **28 paths**, all docs: `LIVE-CHECKS.md`, `docs/rework/research/01-current-state-audit.md`, `docs/rework/prompts/README.md`, 15 `WP-*` prompts, `I-QUEUE.md`, this report, 8 `docs/spec/entities/*`; `docs/provenance/` is not among them — it is protected and was not edited. `grep -Ec '^(custom_components/\|tests/)'` → **0**; nothing a WP-I.2 package owns |
| `git branch -r --contains HEAD` | empty — nothing pushed, no tag, no merge; `main` and `review/I.1-findings` untouched |
| `scripts/check-aioloxone-ref.sh` | **FAIL**, the same environment drift as §10b and §12e (sibling `aioloxone` at `723249e`, library `main` at `fd545dd`); no override, no guard edit |

### 13d. Left open by this round

* **Pass 3's vocabulary nit** ("ruled by the owner" / "Ruled 2026-11-05" /
  "answered by the owner" / "RECORDED" for one state; `foundation.md` §1.1's house
  word for a settled decision is `confirmed`). Not taken here: this round was
  scoped to finding 13 and 14, and the sweep would cross four spec files,
  `I-QUEUE.md` and this report — one of which belongs to the orchestrator. Order it
  as its own commit and it is a ten-line change.
* **The §12 numbering nit.** Left as is: the heading carries the collision note and
  pass 3 reproduced the section's numbers, so the confusion is cosmetic.
* **The gate is still not automated.** This round adds a named command, a report
  row and a scanned-directory habit; it adds no hook. The hook config is
  protected and `docs/provenance/README.md:70` makes turning the lint into a gate
  the owner's step, so that stays the owner's call.
* **`LC-I.I1-1` is still open**, so the riding shape remains evidenced by the
  legacy audit trail and its oracle rather than observed on the new integration,
  and a taken-over circuit that carried its own area still has nowhere to keep it.
