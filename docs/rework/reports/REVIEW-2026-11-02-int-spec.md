# Review: integration entity specs and work packages (B.3–B.30, C.1–C.10)

Reviewed 2026-11-02. Integration `ha-loxone-miniserver` at `main` = `504ca59`; library
`aioloxone` at `main` = `44b9a80` (read through `git show main:<path>`; the shared library
checkout is on a work-in-progress branch, see E-6). Read-only review: nothing in either
repository was changed.

Paths:

| Prefix | Location |
|---|---|
| `E/` | `docs/spec/entities/` (integration repository) |
| `P/` | `docs/rework/prompts/` (integration repository) |
| `Q/` | `docs/rework/queue/` (integration repository) |
| `SK/` | `.agents/skills/` (integration repository) |
| `LIB/` | the library's `docs/` at `44b9a80` |

Severity:

- **blocking**: an agent following the package builds something wrong or gets stuck;
- **major**: likely wrong behaviour, a failed quality-scale rule, takeover data at risk, or rework;
- **minor**: clarity or consistency.

"Fix in" names the package of this folder that carries the fix.

| Severity | Count |
|---|---|
| blocking | 18 |
| major | 68 |
| minor | 11 |
| total | 97 |

## A. Process, clean-room rules, queue

### E-1 · blocking · fix in F.6

**Where:** P/README.md:21-24, :173, :175, :177, :241-243, :298, :305-306.

**Problem:** the prompts README is required reading for every agent. Every RUN card points at its §4 (Q/RUN-B.6.md:38-39). It still says:

- the legacy project is the porting source and agents read it (:21-24);
- commit bodies cite legacy file:line, with an example (:241-243);
- [O] points at the legacy live-check document (:298);
- LIVE-CHECKS.md is "ported" from it (:305-306);
- parity lists are written from the legacy snapshot (:173);
- unique ids are the legacy formats (:175);
- `LoxAPP3.json` is "ported once by B.3" (:177), whereas P/WP-B.3:156-162 now has B.3 author it.

An agent obeying §4.2 must open forbidden code to write a commit message.

**Fix:** rewrite those paragraphs to clean-room wording. Commits cite spec sections and LC ids, and [O] means this repository's LIVE-CHECKS.md.

### E-2 · blocking · fix in F.6

**Where:** Q/RUN-B.*.md and Q/RUN-C.1–C.9.md (e.g. RUN-B.6.md:32-58).

**Problem:** no RUN card mentions the clean-room rule or `docs/spec/entities/`; a grep for either returns nothing. Their first instructions come from the stale README.

**Fix:** add a fixed clean-room paragraph to every card, and add "your spec: `docs/spec/entities/<file>`" to the read-first list.

### E-3 · major · fix in F.6

**Where:** Q/REVIEW-template.md:21-31.

**Problem:** the merge reviewer never runs the provenance citation lint (`aioloxone/scripts/provenance/citations.py`) and never checks that new behaviour traces to a spec row. CI runs the gate `--report-only`, so nothing blocks a derived or legacy-cited merge.

**Fix:** add a review step: any new citation hit means NOT MERGED, and behaviour must trace to a spec row or an LC id.

### E-4 · major · fix in F.6

**Where:** Q/QUEUE.md:15-16 and :69-73, against P/WP-C.2:8, P/WP-B.26:8, P/WP-B.28:8 and P/README.md:203.

**Problem:**

- Wave 9 starts B.26, B.27, B.28, C.2 and C.3 together ("parallel is fine").
- C.2 says it must not run with C.1, C.3, B.26 or B.27 (flow modules).
- C.3 depends on C.2.
- B.26 and B.28 claim they can run in parallel with C.2 and C.3.

**Fix:**

- Split the wave into 9a (B.26/B.27/B.28), 9b (C.2) and 9c (C.3).
- Correct the B.26 and B.28 headers.

### E-5 · major · fix in F.6

**Where:** Q/QUEUE.md:61, against Q/RUN-B.24.md:41, P/WP-B.24:10 and Q/RUN-B.30.md:21.

**Problem:**

- B.24 is post-1.0 and needs a library branch, yet it sits in wave 8 and the queue loop starts every card in a wave.
- RUN-B.24 says "run only if the queue says so", which is circular.
- RUN-B.30 requires B.24 merged, so it stops `BLOCKED` while B.24 is deferred.

**Fix:**

- Mark B.24 as deferred.
- Change RUN-B.30's prerequisite to "B.6–B.23, B.25–B.29 (B.24 optional)".

### E-6 · major · fix in F.6

**Where:** P/README.md:232-235; Q/RUN-B.*.md:21.

**Problem:** B worktrees use `~/github/aioloxone` editable, and that checkout is currently on `wp/A.2-day-wip`. "Merged on main" does not control what tests build against.

**Fix:** RUN cards point uv at a library worktree on `main` and assert it with `git rev-parse`.

### E-7 · major · fix in F.10

**Problem:** platform and core packages still cite or require legacy sources:

- upstream hashes or issues: B.6:141, B.8:35, B.11:38, B.12:140, B.13:125-126, B.3:27;
- legacy `file.py:NN`: B.7:35, B.10:47, B.10:55, B.14:185-187;
- "port test_…py": B.28:139;
- required reading of the legacy-code sections of the research audit ("R1 §3.2"): B.8:21-22, B.10:21-22, B.3:19-27;
- the private `~/github/loxone-mac/docs/pyloxone/` tree: B.18, B.20:109, B.23:25-27;
- a non-existent `docs/incidents/…`: B.3:27.

**Fix:** delete each, or replace it with the spec section that owns the fact.

### E-8 · blocking · fix in F.10

**Where:**

- P/WP-B.6:31-43, :123-131, :158-159;
- B.11:28, :121;
- B.12:116;
- B.15:41, :73-79;
- B.16:54;
- B.17:40;
- B.18:44;
- B.20:32;
- B.13:37-42;
- B.10:49;
- B.30:33, :196;
- C.7:103-104.

**Problem:** the parity targets are record counts and uuids from the legacy snapshot: "18 light records", "9 circuit records", `1d8f0a20-…`, `7375623a-…`, circuit names, "38 of 53 sensor", "7 buttons", "110 records". One uuid, `2d646464-7265-9c005-…`, is not even a valid shape. B.3 authors a new synthetic fixture with `00000000-…` uuids, and B.5 generates `entity_names.json` from spec shapes (B.5:193-197). No spec contains a record inventory. Agents will fail the goal or fabricate records.

**Fix:** "every record of your domain in `tests/snapshots/entity_names.json`", with no counts and no ids.

### E-9 · major · fix in F.10

**Where:** P/WP-C.7:67-68, :103.

**Problem:** C.7 reads `tests/parity/entity_names.json`, while B.5 (:193) and storage-layout (:167) use `tests/snapshots/entity_names.json`.

**Fix:** use one path.

### E-10 · major · fix in F.7 (decide) and F.10 (align)

**Where:** E/foundation.md:86, against P/WP-B.5:181-182 and B.6, B.7, B.8, B.9, B.14, B.15, B.17, B.18, B.19, B.20, B.21, B.24.

**Problem:** foundation says "PARALLEL_UPDATES = 0 in every platform". B.5 and the platform packages say 1 for command platforms.

**Fix:** foundation §3 decides; the packages cite it.

### E-11 · minor · fix in F.6

**Where:** P/README.md:345; P/WP-B.2:256.

**Problem:** the HA 2026.8 run uses an interpreter inside the legacy checkout. That version is below the 2026.11 floor, and guarded paths may deny the call.

**Fix:** delete the line.

### E-12 · minor · fix in F.10

**Where:** all B/C verification blocks.

**Problem:**

- Every block has a dangling `L=~/github/aioloxone/src` line.
- The RUN cards omit `uv sync --locked` and `build_strings.py --check`.

**Fix:** remove the dangling line and align the RUN cards' verification with the package.

### E-13 · minor · fix in F.6

**Where:** RUN-B.11:3 vs WP-B.11:7; RUN-B.23:3 vs WP-B.23:7; RUN-B.22; RUN-B.6:41 vs WP-B.6:10; RUN-B.1.

**Problem:** the RUN headers drift from their packages:

- missing dependencies (RUN-B.11, RUN-B.23);
- no hardware step (RUN-B.22);
- a hardware stop where the package says "after merge" (RUN-B.6);
- "no remote" is stale (RUN-B.1).

**Fix:** regenerate the cards.

## B. Identity, devices, takeover

### E-14 · blocking · fix in F.7

**Where:**

- E/foundation.md:35-38 and E/storage-layout.md:76-79, :96-99, against storage-layout:160;
- P/WP-B.3:139-141; B.5:55-56; C.3:126-131; C.4:96-103;
- SK/takeover-migration/reference/algorithm.md:48-52 and unique-id-map.md:20-22.

**Problem:** the spec freezes device identifiers as `(loxone, <uuidAction>)` / `(loxone, <serial>)` and says the tuple must not change. The same file's §4 says the takeover updates identifiers in place. B.3, B.5, C.3, C.4 and both skills use `(loxone_miniserver, …)`, and C.3 rewrites `(loxone, x)` to `(loxone_miniserver, x)`. Whichever an agent follows, devices duplicate and the owner's areas and device ids are lost.

**Fix:** foundation §1.2 and storage-layout §2/§4 state one rule:

- the new integration always uses `(loxone_miniserver, …)`;
- the takeover rewrites in place with `async_update_device(new_identifiers=…)`, which keeps the device id and area;
- foreign identifiers are kept;
- the frozen part is the value, not the namespace.

### E-15 · major · fix in F.7

**Where:** E/foundation.md:45-51, against P/WP-B.3:139-146, :208, :215, SK/ha-integration-dev/SKILL.md:74 and E/storage-layout.md:78.

**Problem:**

- Foundation says "no MAC/IP connection ever" on the hub.
- B.3 and the skill register a MAC connection, `serial_number` and `configuration_url`, and test them.
- The hub model comes from a type-code table in foundation, but is `Miniserver` in storage-layout.

**Fix:** foundation decides with reasons, and B.3 follows. If the decision is "no MAC", the owner updates the skill.

### E-16 · blocking · fix in F.7

**Where:** E/foundation.md:23 and E/binary_sensor.md:16, against E/storage-layout.md:80, :122, E/binary_sensor.md:83, :90-98 and P/WP-B.5:57-58.

**Problem:**

- The window-monitor unique id is `<uuidAction>-window/-state/-lock` in one place and `<contact uuid>-window…` in another. The ids are frozen, so the wrong choice loses history.
- The device is "attached to parent" in one place and "own device per contact" in another.

**Fix:** one rule in foundation §1.1/§1.2 (the contact-uuid form). Correct the other places.

### E-17 · blocking · fix in F.7

**Where:** E/light.md:22, :27, :35-38; E/storage-layout.md:110 ("`<uuidAction>/<circuit>` … circuit state uuid"); P/WP-B.6:38, :128-129; foundation §1.1 has no row.

**Problem:** three shapes for the light-circuit unique id.

**Fix:** one row in foundation §1.1: the circuit sub-control's own `uuidAction` (real form `<controller>/AI<n>`). Drop "state uuid".

### E-18 · blocking · fix in F.7

**Where:** P/WP-B.22:100-101 and B.5:161-165 (`/camera`, `/last_bell`), against E/camera.md:13-14 and image.md:11 (`-camera`, `-last-visitor`) and storage-layout.md:149-151, which lists both image spellings.

**Problem:** these ids freeze at first release.

**Fix:** keep `-camera` and `-last-visitor`; remove `/last_bell`.

### E-19 · major · fix in F.7 (ids), F.8 and F.9 (rows)

**Problem:** packages create entities that no spec has, or that have no new-id entry:

- B.7:36-40, a type-511 pushbutton scene;
- B.15:34-37: alarm `quit`, smoke mute, ventilation filter acknowledge;
- B.17:33-35, an intercom "play answer" select;
- B.13:37-48: ventilation presence, `-cause_<name>`, `-locked`;
- B.26:100-106, an unsupported sensor that reuses the bare `<uuidAction>`, the frozen shape;
- B.27:125-126, value-link sensors;
- B.29:58-62, health sensors.

foundation:29-31 requires a new suffix in the new-id table.

**Fix:** add the entity row and suffix to storage-layout §3, or drop the entity from the package.

### E-20 · major · fix in F.10

**Problem:** eight wave-8 packages each edit `unique_ids.py` `NEW_SUFFIXES` (B.6, B.7, B.13, B.14, B.15, B.16:105-106, B.22, B.23). Merge conflicts are certain.

**Fix:** B.5 pre-registers every suffix in storage-layout §3.

### E-21 · major · fix in F.7 and F.10

**Where:** P/WP-B.5:136-138, against E/foundation.md:140-142, :215-234, E/select.md:97-102 and E/alarm_control_panel.md:108-109.

**Problem:**

- B.5 keeps only `uuid`, `room` and `category`, and drops `device_type`.
- Foundation keeps five attributes and freezes the `device_type` labels.
- select.md and alarm.md each drop some of the five.
- Lock attributes: B.5 omits `locked_by`, and foundation §8 calls its five "the complete shared set", ignoring the §5 lock attributes.

**Fix:** foundation §8 lists the lock attributes or points to §5. select.md and alarm.md defer to §8. B.5 follows.

### E-22 · major · fix in F.7

**Where:** P/WP-B.30:44-51; P/WP-C.7:68, :89-94, :113; SK/takeover-migration/SKILL.md:21-24; against E/*.md, where no legacy unit, device class or state class is recorded, and E/sensor.md:243-247, which deliberately changes state classes.

**Problem:** B.30 derives "the values the takeover replaces" from the specs, and C.7 tests that there are no statistics issues. The oracle comes from the same spec the code follows, so a statistics break for every taken-over user passes.

**Fix:**

- storage-layout gets a §3a legacy entity contract per frozen shape and kind: domain, unit, device class, state class, precision.
- Each differing platform rule is marked takeover-visible, needs an owner decision, and goes to `declared_exceptions`.
- B.30 builds `entity_contract.json` from §3a.

### E-23 · major · fix in F.7 and F.10

**Where:** E/storage-layout.md:43-53; P/WP-C.2:117-118; C.3 has no options step.

**Problem:** the new entry gets credentials only. `generate_lightcontroller_subcontrols`, `generate_scenes` and `alarm_code_format` are dropped. An entry migrated from v1 with circuits on loses its circuit lights ("not continued", history orphaned), and a numeric alarm code reverts to text.

**Fix:**

- storage-layout §1 adds an "options carried over" table: the key, how an absent value maps, and which keys are dropped and why.
- C.2 copies the options.

### E-24 · major · fix in F.7 (owner question)

**Where:** E/services-and-events.md:62-66 and :153, against P/README.md:416 (D11), P/WP-C.6:9, :30, :115 and SK/…/algorithm.md:100.

**Problem:** the legacy compatibility events are default off in the spec but default on in D11, C.6 and the skill.

**Fix:** record the owner's choice in the spec (D11 unless overruled) and align.

### E-25 · major · fix in F.7

**Where:** E/services-and-events.md:39-42, :68-84, against P/WP-C.6:51-52, :106-111.

**Problem:**

- C.6 must reproduce `loxone_event` and `loxone_nfc_auth` "with the same fields" and honour `loxone_send` / `loxone_send_secured`.
- The spec gives no payload keys for any of the four, and says "Other bus events: None".
- The library delivers per-uuid values, so the legacy "whole map per message" shape needs an explicit rule.

**Fix:** state the exact keys and types, plus the per-value rule.

### E-26 · major · fix in F.7 and F.10

**Where:** E/storage-layout.md:136-141, against P/WP-C.3:104-152.

**Problem:** the spec says C.3 "adopts or removes deliberately" the legacy notifications sensor, but C.3 has no step, so the sensor defaults to "not continued".

**Fix:** the spec decides, and C.3 implements and tests it.

### E-27 · major · fix in F.10

**Where:** P/WP-C.1:32-34, :123-139, :167-170.

**Problem:** the goal says "recorded fixtures of real installs", tagged [O], but the deliverable says "build by hand" and "create the entry through the config-flow REST API", which would create `loxone_miniserver` entries, not legacy ones.

**Fix:**

- Fixtures are hand-built from storage-layout §1–§3, tagged as spec.
- The throwaway HA only loads and re-saves them to normalise the storage versions.
- Drop the [O] tags.

### E-28 · minor · fix in F.7

**Where:** P/WP-C.1:168 vs E/storage-layout.md:18, :70.

**Problem:** the v4 `unique_id` is "null" in C.1 but "may be missing" in storage-layout.

**Fix:** storage-layout states the v4 shape and where the serial is found.

### E-29 · minor · fix in F.10

**Where:** P/WP-C.2:111-124.

**Problem:**

- C.2 disables the legacy entry before `async_create_entry`. If the create aborts, the user is left with nothing working.
- The merge path never disables the legacy entry.

**Fix:**

- Re-check the abort conditions immediately before disabling.
- Re-enable the legacy entry on failure.
- Disable it in the merge path too.

### E-30 · minor · fix in F.10

**Where:** P/WP-C.4:84-85, :96-103; SK/takeover-migration/SKILL.md:75.

**Problem:**

- Rollback restores only `{(loxone, x)}` and loses the foreign identifiers C.3 kept.
- "three" diagnostic ids are named, but four are listed.
- C.4:8 and the rollback-test sentence are garbled.

**Fix:**

- Restore the snapshot identifier set verbatim.
- Say four diagnostic ids.
- Repair the two sentences.

## C. Shared rules and services

### E-31 · major · fix in F.7 (+ aioloxone F.12)

**Where:** E/foundation.md:161-163 (also sensor.md:47, :241), against climate.md:28, cover.md:44-45, LIB/spec/controls/energy.md:127-129, LIB/spec/controls/inputs.md:45-46, and the LIVE-CHECKS 2026-09-10 rows.

**Problem:** −1 = "no reading" is applied to every numeric state. A real −1 °C, a −1 kW export, cover direction −1 and TimedSwitch −1 ("permanently on") all become unknown. The cited [O] does not contain the rule. The library applies it only to its analog value.

**Fix:**

- Scope the rule to the library's `analog_value`.
- Every other state uses its own documented sentinel table.
- Retag [I] with a new LC.

### E-32 · major · fix in F.7

**Where:** E/foundation.md:119-122, against LIB/spec/controls/audio.md:94 and LIB/spec/controls/README.md:35-37.

**Problem:** the integration escapes `%`, `/`, `?` and `#` itself, while the library builders and transport already encode. That double-encodes, and it breaks AGENTS rule 3.

**Fix:** encoding is the library's job; the integration passes raw values.

### E-33 · blocking · fix in F.10 (+ F.7 for the step)

**Where:** P/WP-B.28:53, :137-138 and P/WP-C.6:97, against E/services-and-events.md:17, :140-141.

**Problem:**

- B.28 creates a `sync_areas` action, but the spec replaces it with an options-flow step.
- No package delivers that step (B.4:56-62 has three options; B.26 adds only `import`).
- C.6 forwards to the action that should not exist.

**Fix:**

- Drop the action.
- Assign the step to B.4 or B.25.
- Map the alias per the spec.

### E-34 · major · fix in F.10

**Where:** P/WP-B.28:51, against E/services-and-events.md:24-25 and AGENTS.md:68.

**Problem:** `send_command` is not registered as an admin action.

**Fix:** use `async_register_admin_service`, and add a test that a non-admin user is refused.

### E-35 · major · fix in F.10

**Where:** P/WP-B.28:102-105, against E/services-and-events.md:15, :32-35.

**Problem:**

- The legacy `device` field is an entity id, but B.28 maps it to `device_id`.
- B.28 does not accept the old field names as aliases with a rename repair.
- B.28 does not validate the value against the control's command list.

**Fix:** add the entity-id mapping, the alias-plus-repair rule and the command-list validation, each with a test.

### E-36 · major · fix in F.10

**Where:** P/WP-B.28:55, against E/media_player.md:110-112, :135.

**Problem:** `play_favorite` has no spec, and `say` depends on LC-R.5a-4.

**Fix:** drop `play_favorite` and gate `say` on LC-R.5a-4.

### E-37 · major · fix in F.7 and F.10

**Where:** P/WP-B.29:49, :125-126, :143, against E/services-and-events.md:100-106 and LIB/spec/controls/system.md:141.

**Problem:** the spec and B.29 disagree on the repair keys:

| Repair key | Spec (services-and-events §4) | B.29 |
|---|---|---|
| firmware | `unsupported_firmware` | `firmware_unsupported` |
| `auth_failed` | kept | refused ("reauth covers it", the better practice) |
| `yaml_config_present` | kept | raised by no package |

B.29 also cites a message-centre issue-id format the spec does not have.

**Fix:**

- Amend the spec's key list.
- B.29 uses the library's `message_center_issue_id`.

### E-38 · major · fix in F.10

**Where:** P/WP-B.26:37-42, B.29:53-55, B.25:113, against E/services-and-events.md:99 and SK/ha-integration-dev/SKILL.md:51.

**Problem:** three issues are not user-fixable but are raised as repairs: `unsupported_controls`, a per-control `command_unconfirmed`, and `stale_removal_skipped`. B.29 also flips `repair-issues` in wave 8, before the wave-9 issue sources exist.

**Fix:**

- Turn the three into logs or diagnostics content.
- B.30 re-verifies `repair-issues`.

### E-39 · major · fix in F.10

**Where:** P/WP-B.25:41-42, :110-116, :133 vs E/foundation.md:57-64.

**Problem:** the stale-device rule in B.25 differs from foundation §1.3:

- it judges devices only;
- it raises a repair instead of logging;
- it lacks the case-insensitive whole-document search and contact uuids;
- it does not refuse the hub device in `async_remove_config_entry_device`.

**Fix:** restate §1.3 and add tests.

### E-40 · major · fix in F.7 and F.10

**Where:** P/WP-B.25:36-38, :102-104, :144-145 vs E/storage-layout.md:98-99.

**Problem:** "room → area unless the user changed it" cannot be built, because the registry has no "user-set" flag for `area_id`.

**Fix:** a rule in foundation: remember the area the integration last applied, and move only while the registry still holds it. B.25 implements and tests it.

## D. Platform specs against the library, HA and their packages

### Light, scene, switch, button, select, number, text

#### E-41 · major · fix in F.8

**Where:** E/light.md:58-62 vs LIB/spec/controls/lighting.md:194-195 vs P/WP-B.6:141.

**Problem:** an empty `activeMoods` means "circuits decide" in light.md, "all off" in the library, and "master first" in B.6.

**Fix:** one rule (F#29 / LC-A.9-1).

#### E-42 · major · fix in F.8 and aioloxone F.12

**Where:** E/light.md:69-71 vs LIB lighting.md:18, :198.

**Problem:** mood ids are opaque strings (`ID1`) in light.md, but the library decodes them to ints, so the light stays unknown for ever.

**Fix:** settle the type in the library spec and cite it.

#### E-43 · blocking · fix in F.10

**Where:** P/WP-B.6:49-50, :147, :170-171 vs E/light.md:139-146, :208-209.

**Problem:** B.6 writes scene-light RGB channels "behind the existing (legacy) helpers". The spec forbids colour writes until F#22.

**Fix:** on/off only, ONOFF colour mode, F#22 carried.

#### E-44 · major · fix in F.8

**Where:** E/light.md:156-158 vs LIB lighting.md:63-66 and P/WP-B.6:194-195.

**Problem:** `addMood`/`removeMood` are out of scope in the library and in B.6. The multi-mood `effect` is undefined.

**Fix:** remove them and add the multi-mood rule.

#### E-45 · major · fix in F.8

**Where:** E/light.md:21, :40-43, :73-92.

**Problem:** the controller BRIGHTNESS colour mode has no write command, and the master sub-control is excluded.

**Fix:** add the rule, or drop BRIGHTNESS and add an LC.

#### E-46 · major · fix in F.10

**Where:** P/WP-B.6:142, :162-163 vs E/light.md:160-165 and LIB lighting.md:45-50.

**Problem:** B.6's plain turn-on omits the "all on" mood and invents "nothing when on".

**Fix:** copy light.md §6.

#### E-47 · major · fix in F.10

**Where:** P/WP-B.6:46-48 vs E/light.md:25 and LIB lighting.md:108, :119-120.

**Problem:** B.6 maps `Rgb` to HS only; the specs give it COLOR_TEMP and HS.

**Fix:** make B.6 say COLOR_TEMP + HS.

#### E-48 · major · fix in F.8

**Where:** E/light.md:4-7, :25-26 vs LIB lighting.md:100-101; foundation.md:40.

**Problem:** light.md has a standalone ColorPickerV2 with model `Lumitech`/`TunableWhite`. The library has only the sub-control, and the model must be the control type.

**Fix:** drop the standalone row (or cite evidence), and set the model to `ColorPickerV2`.

#### E-49 · major · fix in F.8 and F.10

**Where:** P/WP-B.7:32-35, :108-110, :118 vs E/scene.md:17-18, :44-45, :54-55.

**Problem:** B.7 drops mood 0, which is a real scene with a frozen id. B.7 adds and removes scenes live, while the spec parses once.

**Fix:** decide in scene.md, then align B.7.

#### E-50 · major · fix in F.8

**Where:** E/light.md:146-148 vs scene.md:19-21; select.md:19, :86, :89.

**Problem:** scene-light activation is a "scene entity" in light.md but a "select" in scene.md. The cross-references are stale.

**Fix:** correct the clause and the references.

#### E-51 · major · fix in F.8

**Where:** E/switch.md:24 vs LIB/spec/controls/inputs.md:45-51 and P/WP-B.14:105.

**Problem:**

- The TimedSwitch on-state reads ">0", "−1 = permanently on" and "!=0" in the three sources.
- Turn-on sends `pulse`, which turns off a comfort switch (`isStairwayLs` false).

**Fix:**

- On means countdown ≠ 0.
- Turn-on is decided per `isStairwayLs`, with an LC.

#### E-52 · major · fix in F.8

**Where:** E/select.md:67, E/cover.md:122, :151 vs LIB/spec/controls/shading.md:47-49 and P/WP-B.17:96.

**Problem:** the sun-automation state is named three ways: `autoState`, `autoActive`, and `mode` plus `autoActive`.

**Fix:** use the library helper names.

#### E-53 · major · fix in F.8

**Where:** E/select.md:69-73 vs E/foundation.md:94-96, :259-260.

**Problem:** the select shows `Shade` until the next push, which is an optimistic state.

**Fix:** the current option follows only reported values; `Shade` is an action only.

#### E-54 · major · fix in F.8

**Where:** E/select.md:60-64, :75 vs foundation.md:79-82 and P/WP-B.17:36-37, :85-86.

**Problem:** the options are hard-coded English words.

**Fix:** translated keys, and record the change for C.5.

#### E-55 · major · fix in F.10

**Where:** P/WP-B.17:37, :102-103 vs E/select.md:26-30 and LIB inputs.md:106-108.

**Problem:** B.17 adds a Radio "all off" fallback, which is forbidden, and orders options by fixture order instead of numeric id.

**Fix:** remove the fallback and test numeric-id order.

#### E-56 · major · fix in F.8 or F.10

**Where:** P/WP-B.18:31-36, :42 vs E/number.md:63-67.

**Problem:** B.18 creates UpDownAnalog numbers, but the spec says "Slider and ValueSelector only". The package also says "clamped and rejected".

**Fix:** decide whether UpDownAnalog is in, and say "rejected".

#### E-57 · major · fix in F.8

**Where:** E/text.md:19, :30-32, :88-90 and P/WP-B.19:33, :90 vs LIB inputs.md:112-115 and E/sensor.md:86-87.

**Problem:**

- The spec reads `maxLength` [D]; the library has `max_length` [O].
- text.md says "text entity only", but sensor.md adds a sensor.

**Fix:** use `max_length` (with `maxLength` as an alias), and decide on the sensor.

#### E-58 · minor · fix in F.8

**Where:** E/switch.md:23, :26, :29-30; E/button.md:54-55; E/light.md:136-137.

**Problem:**

- `On`/`Off` instead of `on`/`off`.
- The comfort override catches every override reason.
- A "frozen label" with no §9 row.
- RGB is given as a percentage, but the library uses 0-255.

**Fix:** align with the library.

### Cover, climate, fan, valve, lock

#### E-59 · blocking · fix in F.8

**Where:** E/cover.md:54, :59-60 vs LIB shading.md:35, :87-88.

**Problem:** the window position command is `moveToPosition/{p/100}` (0..1); the library and the same section use 0-100.

**Fix:** `moveToPosition/{p}`.

#### E-60 · blocking · fix in F.8 and F.10

**Where:** E/cover.md:76-78, :164-168; P/WP-B.8:31, :107; LIB shading.md:67-73.

**Problem:** slat jitter is banned in the spec, required in B.8 (tagged [O]), and a default +0.005 in the library builder ([I], LC-A.10-1).

**Fix:** decide once. If it stays banned, B.8 passes jitter 0 and the tag becomes [I].

#### E-61 · blocking · fix in F.8

**Where:** E/climate.md:88, :104 vs P/WP-B.9:112-113 and LIB climate.md:71, :91.

**Problem:**

- The override is written `override/{packed}/{temperature}`, the order the library calls wrong (the temperature slides into `{until}`).
- The §1.4 preset override has no `{until}`.

**Fix:** `override/{packed}/{until or -1}/{temp}` via the library builder, plus a duration rule.

#### E-62 · blocking · fix in F.8 and F.10

**Where:** E/climate.md:53-59, :111-113 vs LIB climate.md:40-49 and P/WP-B.9:34.

**Problem:**

- The spec decodes `activeMode` 14 as "fixed" and ≥112 as (v−112)/2560.
- The library says ≥112 is a packed flags-plus-temperature value, and 14/112 are not codes.
- There are three preset lists.

**Fix:**

- Decode with the library helpers.
- Keep one preset list: timer modes, schedule, and a read-only custom preset that refuses `set_preset_mode`.

#### E-63 · major · fix in F.8

**Where:** E/climate.md:72, :82-85 vs LIB climate.md:75, :83, :94-95.

**Problem:**

- The economy offset is read as negative and written as positive.
- The building-protection writers are tagged [D] but are [R], LC-A.11-7.

**Fix:**

- Define the offset sign once.
- Retag the writers.
- Make the building-protection target read-only until LC-A.11-7.

#### E-64 · major · fix in F.8

**Where:** E/climate.md:123-129.

**Problem:** the spec uses `precooling`, which is not an HA `HVACAction`, and reads demand and valve states the library does not have.

**Fix:** use `cooling`/`idle`, based on `currentMode`, `prepareState` and `openWindow`.

#### E-65 · major · fix in F.7 and F.8

**Where:** E/climate.md:43-45 vs storage-layout.md:53; P/WP-B.9:98-99; P/WP-B.10:34.

**Problem:** the auto mode and the override and interval durations come "from an option" no spec defines. Wave-8 packages would invent options and edit B.4's `options_flow.py`.

**Fix:** specify each option (key, default, owner), or use constants plus an ADR.

#### E-66 · major · fix in F.8

**Where:** E/climate.md (whole file).

**Problem:** the spec never mentions HA 2026.11 `native_*` temperature properties or TURN_ON/TURN_OFF.

**Fix:** add one rule covering both.

#### E-67 · major · fix in F.8

**Where:** E/fan.md:21-27, :43, :57-58 vs LIB ventilation.md:22-32, :27.

**Problem:** the spec reads an `activeMode` state that does not exist (the library has `mode`), and the preset mapping ignores −2 ("no timer") and −3.

**Fix:**

- Read the mode id from `mode`.
- Map −2 to automatic.
- Map −3 to no preset.

#### E-68 · major · fix in F.8 and F.9

**Where:** E/fan.md:8-9, :79-88 vs E/sensor.md (no rows) and P/WP-B.10:37-38.

**Problem:** the ventilation readings are sent to sensor.md, which has no such rows. B.10 says "attributes, or B.11", so in a parallel wave either nobody or both build them. The state is named `alarm/level` here, but `controlInfo` in the library.

**Fix:** add the rows to sensor.md and decide in fan.md.

#### E-69 · major · fix in F.8

**Where:** E/cover.md:54, :59, :150 vs LIB shading.md:103-110 and P/WP-B.8:109.

**Problem:** the Gate position command is tagged [D], but the library says it is undocumented ([I], LC-A.10-1). The same question has three LC ids.

**Fix:** retag and keep one id.

#### E-70 · major · fix in F.8 and aioloxone F.12

**Where:** E/cover.md:105 vs LIB shading.md:75-80 and P/WP-B.8:98-100.

**Problem:** animation 6 maps to awning, but the library lists only 0-5. B.8 says to "keep the legacy device class".

**Fix:** add 6 with a page reference, or drop it; remove the legacy instruction.

#### E-71 · blocking · fix in aioloxone F.12

**Where:** P/WP-B.24:42-48, :98; the library has no irrigation spec.

**Problem:** B.24 writes `aioloxone.controls.irrigation` with no spec, while the library is being rebuilt clean-room, and collides with the rebuild's `controls/__init__.py`.

**Fix:** a library spec `controls/irrigation.md` first, with B.24 depending on it.

#### E-72 · major · fix in F.8 and F.10

**Where:** P/WP-B.24:45, :50, :111, :134-135 vs E/valve.md:20, :35-53, :66-67, :84-85.

**Problem:**

- `select/{zone}` vs `select/{z+1}`, under two LC ids.
- Zone 8 collides with "all".
- The actions point at a services file that has no irrigation entries.
- valve.md cites foundation §11, which does not exist.

**Fix:**

- Use one command and one LC id.
- Cap zones at 0-7.
- Specify or defer the actions.

#### E-73 · major · fix in F.8

**Where:** E/lock.md:39 vs binary_sensor.md, cover.md:123-124 and P/WP-B.13:155.

**Problem:** lock.md promises gate safety binary sensors that nobody builds.

**Fix:** point lock.md to the cover attributes.

#### E-74 · minor · fix in F.8

**Where:** E/cover.md:64, :76, :121-125, :149; E/climate.md:10-14, :78-81; P/WP-B.9:106, :118; E/foundation.md:40, :113-114.

**Problem:**

- F#34 is described as both confirmed and open.
- The "three decimals" rule conflicts with the library's shortest form.
- The `target_position` scale is not stated.
- The daytimer sub-control rule is missing.
- The fallback is Celsius-only.
- The device-name rule differs between files.
- A locked control should raise `ServiceValidationError`.

**Fix:** align each point.

### Sensor, binary_sensor, event, alarm, media_player, camera, image, weather

#### E-75 · blocking · fix in F.9

**Where:** E/sensor.md:51-54 vs LIB energy.md:51-53 and P/WP-B.12:36-43.

**Problem:** EM, EM2, PowerUnit and Wallbox are given the Meter register set. The library says the set is Meter-only; B.12 calls it "fiction" and then derives its contract from sensor.md.

**Fix:**

- Use per-type tables.
- Turn the affected legacy ids into declared exceptions.

#### E-76 · blocking · fix in F.9

**Where:** E/sensor.md:61, :76-77 vs P/WP-B.12:31-32, :51-57 and LIB energy.md:37, :45-49.

**Problem:** the storage ("Level") sensor has three models:

- energy + measurement, a combination HA rejects;
- a percent of `storageMax`;
- "battery %".

**Fix:** one model, recorded as takeover-visible (E-22).

#### E-77 · blocking · fix in F.9

**Where:** E/sensor.md:158-162 vs E/event.md:36-40, :117-119 and LIB access-security.md:108-109.

**Problem:** sensor.md fires the NFC access event on a code-date change, which means codes were edited.

**Fix:** fire on `historyDate` only.

#### E-78 · major · fix in F.9

**Where:** E/sensor.md:25-31, :41-45, :245-247; LIB/spec/structure.md §5.4.

**Problem:**

- Resetting energy counters are `measurement` with an energy device class, which is invalid.
- The period totals are missing.
- The units `l`, `m3` and `l/h` are not normalised, and HA rejects them.

**Fix:**

- Use `total_increasing`, or `total` with `last_reset`.
- Add rows for the period totals.
- Add a unit-normalisation table.

#### E-79 · major · fix in F.9

**Where:** P/WP-B.12:44-50 vs sensor.md.

**Problem:** B.12 builds unspecified sensors for EM2, PowerUnit, Wallbox2, EFM and prices. `supplyTimeRemaining` is a timestamp, and currency per kWh is not a valid monetary unit.

**Fix:** add a spec table, or cut the goal.

#### E-80 · major · fix in F.9

**Where:** E/sensor.md:117-121 vs LIB access-security.md:145-152 and E/event.md:41.

**Problem:** the Tracker payload is a JSON list in sensor.md, but pipe-separated with `\x14` line breaks in the library and event.md.

**Fix:** use the library form.

#### E-81 · major · fix in F.9 and F.10

**Where:** E/event.md:12-19, :54-74, :94 vs LIB access-security.md:127-139 and P/WP-B.16:132, :155.

**Problem:**

- `event_types` are not enumerated.
- The `description` field is exposed; the library treats it as credential-adjacent.
- The unknown-type rule differs between event.md and the library.
- B.16 forbids the history request event.md needs, and takes the user from `lastuser`.

**Fix:**

- Add an `event_types` column.
- Drop `description`.
- Align the unknown-type rule.
- Allow one history request per change.
- Take the user from the history entry.

#### E-82 · major · fix in F.9

**Where:** E/alarm_control_panel.md:91-92, :99-100 vs LIB access-security.md:56-58.

**Problem:** "code required" is keyed on the secured-details flag instead of `isSecured`, so a secured alarm never asks for a code.

**Fix:** use `isSecured` (the library's `requires_code`).

#### E-83 · major · fix in F.9 and F.8

**Where:** E/alarm_control_panel.md:79-80, :125-126 vs button.md, P/WP-B.20:138 and B.15:34.

**Problem:** `quit` (acknowledge) is described as a panel capability HA lacks, and the button that replaces it has no spec row.

**Fix:** add a button row with a new id.

#### E-84 · major · fix in F.9

**Where:** E/media_player.md:44-47, :84-88; P/WP-B.21:44-45.

**Problem:**

- The reason attributes sit on an unavailable entity, where HA does not show them.
- The 0..1 volume mapping is undefined.

**Fix:**

- Use a diagnostic sensor for the reason.
- Define one volume rule, with an LC.

#### E-85 · major · fix in F.9 and F.10

**Where:** E/weather.md:30-45, :57-69 vs HA WeatherEntity and P/WP-B.23:36-40, :108-110.

**Problem:**

- Precipitation is `l/m²/h` mapped to "mm/h" (invalid) and listed among current conditions.
- The forecast `datetime` source is unspecified.
- `last_update` is converted twice.
- B.23 takes current conditions from "the newest entry".

**Fix:**

- Forecast precipitation in mm.
- Take the datetime from the library ([I], LC-A.12-5).
- Current conditions = the first `actual` entry.

#### E-86 · major · fix in F.9

**Where:** E/camera.md:46-55, :62-64, :80-85 vs P/WP-B.22:40-42, :147 and LIB/contract.md:207-211.

**Problem:**

- STREAM / `stream_source` would leak credentials.
- The secured details outlive the session.
- The still-image fallback contradicts the spec.

**Fix:**

- MJPEG proxy only, with no STREAM feature.
- Drop the details on disconnect.
- Remove the fallback.

#### E-87 · major · fix in aioloxone F.12 and F.9

**Where:** E/image.md:31-43 and P/WP-B.22:7, :44 vs LIB/contract.md:19-27.

**Problem:** the authenticated HTTP fetch is not in the contract, and the time-zone source is undefined.

**Fix:**

- Add a library fetch operation, or block the goal.
- State the time-zone source as [I] with an LC.

#### E-88 · major · fix in F.9

**Where:** E/binary_sensor.md:51-60 vs P/WP-B.13:43-48, :53-56.

**Problem:** the per-cause smoke sensors and the `-locked` sensor are unspecified, and arc fault maps to `power`.

**Fix:** specify them, with arc fault → `problem`, or drop them.

#### E-89 · major · fix in F.7 and F.9

**Where:** E/sensor.md:181-186 vs LIB/contract.md:119-134; E/foundation.md:164-172 and sensor.md:154-157 vs LIVE-CHECKS F#21.

**Problem:**

- The message-centre reply goes over a "whole-message signal" that does not exist.
- F#21 is cited as [O], but it is open.

**Fix:**

- Use `command()` and `CommandResult.value`.
- Retag [I] with LC-A.12-9 and LC-A.10-4.

#### E-90 · minor · fix in F.9

**Where:** E/media_player.md:5-6, :57-69; E/alarm_control_panel.md:4-5, :28, :94, :116; E/event.md:105-107; E/camera.md:95; E/image.md:72; E/sensor.md:152; E/weather.md:13; LIVE-CHECKS.md:202, :223.

**Problem:**

- Open checks (F#5–F#7, F#14, F#17, F#33) are cited as confirmed.
- The media table keeps rows the library dropped.
- The ARMING rule differs from B.20.
- `deviceState` is a bitmap.
- The weather entity has no name.
- F#17 is duplicated.

**Fix:** align each point.

## E. Library-side gaps (repository `aioloxone`) and remaining core items

### E-91 · blocking · fix in aioloxone F.12 (+ F.10)

**Where:** P/WP-B.3:35-41, :121-125, :164-194 vs LIB/spec/testing.md:140-146, §8; LIB/spec/transport.md:166-188; LIB/contract.md:65-66.

**Problem, harness:**

- B.3 imports a harness from `aioloxone.testing` with these names: `feed` meaning broadcast, `sent_commands`, `drop_connection`, `stall_connection`, and its own `fake_miniserver` fixture.
- The library has `push` for broadcast, `feed` as set-without-broadcast, `sent`, `inject(Fault…)`, and a plugin fixture with the same name.
- No harness API is named in the library spec, and no queued package delivers it.

**Problem, bootstrap:**

- B.3 needs HTTP bootstrap with the structure first, then platforms, then the websocket.
- transport §3.1 fetches the structure after websocket auth; §3.2 says the opposite.
- The contract has only `connect()`.

**Fix:**

- The library names the harness API and a bootstrap split with public names: connect, auth and structure first; the caller sets up platforms; then `enablebinstatusupdate`. It schedules the deliverable.
- B.3 uses those names and depends on that work.

### E-92 · major · fix in aioloxone F.12 (+ F.10)

**Where:** P/WP-B.29:31-43, :58-66, :104-108; B.25:33-34, :89, :117-141; B.20:43; LIB/spec/structure.md:627-633, :699-703, SR-7.1; LIB/contract.md:21-27, :119-147, :182-187; LIB/spec/controls/README.md:113.

**Problem:**

- **CG-3 names.** The library spec does not name the CG-3 hook ("pending"). The accepted names are `aioloxone.redaction`, `PERSONAL_FIELDS`, `redacted_payload(...)` and `to_jsonable(obj, *, redact=...)`. B.29 cites only the module, keeps the anonymiser and an old helper name, and so has three redaction paths.
- **Undocumented operations.** `secured_command` is missing from contract.md.
- **Missing session data.** There is no sys-info call, no token rights, no public minimum firmware and no runtime `httpsStatus`.
- **`StructureChanged`.** It carries only `last_modified`; there is no cache seam, and the diff field is `last_modified_changed`.
- **`lastid`.** It is missing from SR-7.1 and from contract guarantee 5.
- **Test vector.** ctl-in-005 nulls a real −1.

**Fix:**

- An additive spec and contract package that names all of these, through the contract gate.
- B.29, B.25 and B.20 use the real names.

### E-93 · major · fix in F.10

**Where:** P/WP-B.4:37-46, :157.

**Problem:** the DHCP unique id comes from a lowercase MAC while the serial is uppercase hex, so `_abort_if_unique_id_configured(updates=…)` never matches. That breaks discovery-update-info.

**Fix:** one normaliser (uppercase, no separators) for every unique-id source, plus a test.

### E-94 · major · fix in F.10

**Where:** P/WP-B.2:99-118 vs B.30:58-61 and B.2:46-50.

**Problem:** B.2's suite has no check for these rules, so their flips are unguarded:

- `entity-category`;
- `entity-device-class`;
- `entity-disabled-by-default`;
- `repair-issues` (`config_entry_id=`);
- `diagnostics`;
- `stale-devices`;
- `dynamic-devices`;
- `discovery-update-info`;
- `reauthentication-flow`;
- `async-dependency`;
- `entity-unavailable`;
- `log-when-unavailable`;
- `action-exceptions`.

**Fix:** each flipping package adds its check, or B.30 lists which rules are judgment calls.

### E-95 · major · fix in F.10 (+ F.6 for README §2)

**Where:** P/WP-B.29:58-62 vs B.5:177-178 and README:174.

**Problem:** B.29's health binary sensors need a `binary_sensor.py` import, which B.13 owns in the same wave 8.

**Fix:** B.5 pre-wires `health.SCHEMAS` in `binary_sensor.py` too.

### E-96 · minor · fix in F.10

**Where:** P/WP-B.3:93-97, :117, :126-131, :146; P/WP-B.4:45-46, :173-174.

**Problem:**

- `ConnectionEvent` should be `ConnectionChanged`; `token_callback` should be `token_store`.
- B.3 invents token keys and drops `unsecure_password`. It should use `TokenData.to_mapping()`.
- The TLS key is unnamed.
- The DHCP title has no name before auth.
- The `unique_id_mismatch` string is missing.
- Reauth keeps the old token.
- A DHCP update overwrites a dyndns host under TLS.

**Fix:** use the contract names and fix each point.

### E-97 · minor · fix in F.10

**Where:** P/WP-B.30:6, :8, :60-65; P/WP-C.10.

**Problem:**

- "CI green" cannot be met without a push.
- The B.30 header says it runs in parallel with wave-10 packages.
- No package writes `"quality_scale": "platinum"` after C.9 and C.10.

**Fix:**

- Use local venvs, and leave the CI links to the owner.
- Align the header with the queue.
- C.10 adds the key after the full B.2 suite passes.

## Checked and consistent (not findings)

- B.2's ownership table covers all 54 rules (Bronze 20, Silver 10, Gold 21, Platinum 3).
- `inject-websession` and `async-dependency` have a library basis.
- B.4 uses `OptionsFlowWithReload` and the mismatch aborts; it does not duplicate the central abort reasons.
- B.28 registers its actions in `async_setup` and never removes them.
- B.29 has entry and device diagnostics and a CG-3 leak test; only the names are wrong (E-92).
- B.10 already uses the library's shipped ventilation names (`command_timer`, `command_automatic`).
- C.8 and C.4 agree on the `"rollback"` phase string.
