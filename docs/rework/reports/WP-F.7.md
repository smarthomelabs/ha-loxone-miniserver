# WP-F.7 run report — foundation, identity, storage layout, services and events

Branch `wp/F.7-spec-foundation` (9 commits on `57901fd`, this report is the ninth), worktree
`~/github/wt/ha-loxone-miniserver-F.7`. Spec-team work only: the four files this
package owns under `docs/spec/entities/` changed, nothing under
`custom_components/` or `tests/`, no code, nothing pushed, tagged, merged or
published. `LIVE-CHECKS.md` was **not** edited (the package says to draft the
entries here — see §7 and §12). No `mcp__loxone__*` call; the Miniserver and the
owner's Home Assistant were never contacted. No legacy repository was read: no
`PyLoxone` checkout, no fork worktree, no `legacy/` tree — the legacy-domain
facts below are the interface strings themselves, written in this repository's
words. No password, token, hash, serial, MAC, IP, house name or NFC credential
appears in a file, a commit or this report; identities are placeholders
(`<serial>`, `<uuidAction>`, `<contact uuid>`).

## 1. This was a resume, not a clean run

The previous runner died (provider HTTP 502) with **zero commits** and four
dirty files. Handling:

1. recovered the uncommitted diff to a scratch copy and committed it in four
   per-file commits first, so a second crash could not lose it —
   `c5e1a31` foundation, `c6f9fb8` storage-layout, `59fd963`
   services-and-events, `28a52e8` README;
2. judged every deliverable against the package and against the library as it
   stands at `main`;
3. kept what held up, fixed what did not in four more commits (`baeb01d`,
   `5e1903a`, `fe79b3d`, `ab3fd1e`).

**Kept as written** (checked line by line against the package, the review and
the library at `main`): foundation §1.1/§1.2 device rules, hub decision,
circuit and window-monitor rows, §1.4 areas, §3 `PARALLEL_UPDATES`, §4
delegation to the library, §6 sentinel and epochs, §8 lock attributes, §11;
storage-layout §1 v4 shape and both options tables, §2 identifiers, §3
frozen/new-id table and the notifications decision, §4; services-and-events
§1 `areas` step, §2 per-value rule and D11 default, §4 repair keys; the
README counts.

**Redone** — three defects, all of the "sounds authoritative but has no
witness" kind:

- **storage-layout §3a presented the new platform specs as recorded legacy
  data.** Most of its rows restated `sensor.md` §1's unit table and keyword
  list while claiming to say what the *installed legacy integration* stored.
  B.30 and C.7 were then told to use it as the parity oracle — exactly the
  circularity E-22 reports, with a table that would have passed it. §3a now
  names its provenance per row class: one recorded row (meter registers,
  2026-09-10 sweep [O]), unit/precision from the documented printf format,
  and every other row an **[I]** claim settled by a new `LC-F.7-2` (the
  owner's read-only dump of a real legacy entity registry). When that dump
  lands, the dump wins and `entity_contract.json` is generated from it.
- **`services-and-events.md` contradicted itself.** §2 says the legacy event
  carried every state message "including text states"; the payload contract
  the previous runner added claimed text states "never fired". Fixed, with
  two other unsourced claims: the keepalive row conflated the transport
  keepalive frame with the keepalive *state* uuid (only the frame fires
  nothing), and the whole payload was presented as fact; it is now the
  interface strings C.6 reproduces, with `LC-F.7-3` recording a real payload
  sample as the thing that settles it.
- **Wrong or dangling specifics**: device class `co2` is not a Home Assistant
  class (both ppm rows now say `carbon_dioxide`); the keep-alive sensor was
  enabled in the install (disabling it is *our* choice, `sensor.md` §8); the
  occupancy and intercom-output rows of the takeover-visible table pointed at
  spec text that does not exist; a smoke-alarm `/confirm` button row had been
  frozen for an entity E-19 never named (dropped — an id frozen for a
  phantom is worse than no id).

## 2. Decisions taken, with the owner defaults used

| # | Question | Decision in the spec | Basis |
|---|---|---|---|
| Q1 | Device namespace | `loxone_miniserver` for everything the new integration registers; the takeover rewrites `(loxone, x)` → `(loxone_miniserver, x)` in place with `async_update_device(new_identifiers=…, new_config_entry_id=…)`. Frozen part is the **value**; foreign identifiers are kept (`foundation.md` §1.2, `storage-layout.md` §2/§4) | default, package Q1 |
| Q2 | Hub connections | **No MAC or IP connection.** Serial and configuration URL only. Reason: a LAN client behind a router sees the router's MAC, a wrong connection merges unrelated devices while a missing one merges nothing, and a DHCP-discovered entry already gets its MAC from Home Assistant's own discovery update. Reversing Q2 means the takeover-migration skill must change too | default, package Q2 |
| Q3 | Legacy events for taken-over entries | **On** — D11. Option `legacy_compat`, only on entries carrying takeover data, one minor release, then a deprecation issue and removal; fresh entries never see the option | default, package Q3 (D11) |
| Q4 | `PARALLEL_UPDATES` | 0 for read-only platforms, 1 for command platforms, with the reason (`foundation.md` §3); platform packages cite it instead of choosing their own | default, package Q4 |
| Q5 | Statistics-visible changes at takeover | Keep the legacy unit and state class for *moved* entities unless the owner approves a named `declared_exceptions` entry; new entities follow their platform spec freely (`storage-layout.md` §3a) | default, package Q5 |
| — | Notifications sensor (E-26) | **Continues.** B.11 builds the hub diagnostic sensor (`sensor.md` §7, state-uuid id, `sensor` platform); C.3 adopts it; the new notifications *event* entity is a different entity and the two are never re-paired | decision taken here |
| — | Repair keys (E-37) | `firmware_unsupported` (implementer's spelling) is the one; `unsupported_firmware` retired; `auth_failed` dropped because the reauth flow is Home Assistant's mechanism; `yaml_config_present` is raised by C.3 during adoption and never by this domain on its own; `unsupported_controls`, a per-control unconfirmed-command counter and a skipped stale cleanup are logs/diagnostics, not repairs | decision taken here |
| — | `sync_areas` (E-33) | Gone as a service; becomes the `areas` options step (create missing areas, default yes) owned by **B.4**, read by the area rule in `foundation.md` §1.4. C.6's alias runs that same sync and owns no logic | decision taken here |
| — | New options (E-65) | `climate_auto_mode` (0, B.9), `climate_override_duration` (3600 s, B.9), `fan_override_duration` (3600 s, B.10), `areas` (yes, B.4), `legacy_compat` (on for taken-over, C.6), `excluded` (none, B.26 — the key `WP-B.26` itself names). Dropped legacy keys keep their reason, `hvac_auto_mode` included | decision taken here |

## 3. Finding → section changed

| Finding | Where it is closed |
|---|---|
| E-10 | `foundation.md` §3 (0 read-only / 1 command, with reason) |
| E-14 | `foundation.md` §1.2; `storage-layout.md` §2 (table + the retired "tuple must not change" sentence) and §4 (device move row) |
| E-15 | `foundation.md` §1.2 (no MAC with reason; serial + configuration URL; model from the type-code table with a non-blank fallback) |
| E-16 | `foundation.md` §1.1 (contact-keyed row) and §1.2 (one device per contact); `storage-layout.md` §2 row |
| E-17 | `foundation.md` §1.1 (`<sub-control uuidAction>` row, state-uuid form gone); `storage-layout.md` §3 circuit row |
| E-18 | `storage-layout.md` §3 new ids (`-camera`, `-last-visitor`; `/last_bell` retired without a trace) |
| E-19 | `storage-layout.md` §3 new-id table (one row per entity + builder) + the arbitration paragraph; three candidates explicitly left unspecced |
| E-21 | `foundation.md` §8 (§5's `locked`, `locked_by`, `lock_reason` join the set; no platform may drop one) |
| E-22 | `storage-layout.md` §3a, with its provenance rules and the record-first ordering |
| E-23 | `storage-layout.md` §1 "Options a takeover carries over" + dropped keys |
| E-24 | `services-and-events.md` §2 item 3 (default on, D11) and §7 |
| E-25 | `services-and-events.md` §2 payload contract, per-value rule, inbound `loxone_send` / `loxone_send_secured` table |
| E-26 | `storage-layout.md` §3 notes (the sensor continues, B.11 builds it) |
| E-28 | `storage-layout.md` §1 "The v4 shape" (null vs absent `unique_id`, where the serial comes from) |
| E-31 | `foundation.md` §6 (−1 scoped to the library's analog value) + §11, `LC-F.7-1` |
| E-32 | `foundation.md` §4 (encoding belongs to the library's builders and transport) |
| E-33 | `services-and-events.md` §1 `sync_areas` row (options step, owner B.4, alias behaviour) |
| E-37 | `services-and-events.md` §4 (settled keys, log-line list, library `message_center_issue_id`) |
| E-40 | `foundation.md` §1.4; `storage-layout.md` §4 area-bookkeeping row |
| E-65 | `storage-layout.md` §1 new-options table (key, default, owner) |
| E-89 | `foundation.md` §6 (epochs retagged [I] on `LC-A.12-9` / `LC-A.10-4`, `F#21`'s date half open) and §11 |

Not in this file's scope but named above: `select.md`/`alarm_control_panel.md`
deferring to §8, the platform files' `PARALLEL_UPDATES` numbers, and the C/B
implementations — they belong to F.8/F.9 (spec) and F.10 (prompts).

## 4. Tag counts in the four owned files

Tag **occurrences** after this package (README's counts include its own tag
legend; `–` is a real zero):

| File | Lines | [D] | [O] | [R] | [X] | [I] |
|---|---:|---:|---:|---:|---:|---:|
| `README.md` | 110 | 1 | 2 | 1 | 1 | 8 |
| `foundation.md` | 360 | 10 | 1 | – | – | 13 |
| `storage-layout.md` | 395 | 1 | 2 | 1 | 1 | 10 |
| `services-and-events.md` | 239 | 2 | 1 | 1 | – | 3 |

Untagged rules are Home Assistant platform contract or a policy decision
recorded in this package (§2 above), per `README.md` §How to read.

## 5. Every [I] rule this package wrote or retouched, with its live check

| Rule (section) | Settled by |
|---|---|
| A genuine −1 can arrive on an analog value stream, so a real −1 °C reads as "no reading" (§6) | `LC-F.7-1` (new) |
| Message-centre `changed` timestamp base (§6) | library `LC-A.12-9`; `F#21` date half open; `LC-R.5a-10` records the raw value |
| NFC `codeDate`/`historyDate` raw wire format (§6) | library `LC-A.10-4` |
| Miniserver type-code → model table, and the §1.3 half-threshold (§1.2, §1.3) | `LC-R.5a-11` (existing bundle) |
| `locked` / `locked_by` / `lock_reason` spellings are the legacy user-visible ones (§5, cited by §8) | `F#28` (existing) |
| A taken-over house's areas carry the legacy room names, so adoption may seed the area record (§1.4) | `LC-F.7-2` (new) |
| §3a rows without a recorded source: per-format device class and state class, the metering-word list *as installed*, `totalNeg`/`storage` registers, presence/ventilation sub-readings, window counters, hub diagnostics, enabled-by-default (§3a) | `LC-F.7-2` (new) |
| Upstream installs stored intercom outputs as `switch` (§3a takeover-visible) | `LC-F.7-2` (new) |
| The payload keys of `loxone_event` / `loxone_nfc_auth` are the ones real automations read; table pushes do not appear (§2) | `LC-F.7-3` (new) |
| `loxone_nfc_auth`'s `code_date` epoch and format (§2) | library `LC-A.10-4` |

Existing [I] rows this package did not touch keep their own ids (`F#16`,
`F#27`, `LC-R.5a-8`, `LC-R.5a-16`, `LC-C.1-1`).

## 6. Library names used, and the aioloxone WP-F.12 dependency

WP-F.12 is **not merged**. Every library name in these four files was read
with `git show main:<path>` in `~/github/aioloxone` and exists at `main`
today:

| Name | Where it lives at `main` | Cited in |
|---|---|---|
| `analog_value`, `LOXONE_ERROR_VALUE` | `src/aioloxone/controls/inputs.py`; `docs/spec/controls/inputs.md` | `foundation.md` §6 |
| "Command construction", "Numbers on the wire" | `docs/spec/controls/README.md` §§ | `foundation.md` §4 |
| `LC-A.12-4` (text-as-path-segment encoder) | `LIVE-CHECKS.md`, `docs/controls/media.md` | `foundation.md` §4 |
| `LC-A.12-9` (message-centre timestamp base), `LC-A.10-4` (NFC payloads) | `LIVE-CHECKS.md` | `foundation.md` §6/§11, `services-and-events.md` §2/§7 |
| `subscribe(uuid, cb)`, contract v1, guarantee 5 | `src/aioloxone/contract.py`, `docs/contract.md` | `services-and-events.md` §2 |
| `CREDENTIAL_STATES` | `src/aioloxone/controls/security.py` | `services-and-events.md` §2 |
| binary identifiers 0/1/6 are transport-level | `docs/contract.md` | `services-and-events.md` §2 |
| `message_center_issue_id` | `docs/spec/controls/system.md` | `services-and-events.md` §4 |
| `LoxoneUnsupportedError`, `LoxoneAuthError`, `AUTH_REQUIRED` | `docs/contract.md` | `services-and-events.md` §4 |

Dependency on WP-F.12, stated for the queue:

- **Nothing in these four files is blocked on F.12.** F.12 is additive, so the
  names above stay valid.
- `message_center_issue_id` must remain a public name (F.12 is additive; if it
  moves, `services-and-events.md` §4 is a one-line change).
- `LC-A.12-9` must land before B.11 builds the message-centre resync: the epoch
  rule here is [I] until then, and B.11 may not "correct" the base on the
  strength of the document's wording.
- If F.12 renames `analog_value` / `LOXONE_ERROR_VALUE`, `foundation.md` §6 and
  §11 need the same rename (two lines).
- The names this package deliberately did **not** rely on: the CG-3 redaction
  helpers (`PERSONAL_FIELDS`, `redacted_payload`, `to_jsonable(redact=)`) and
  the E-91 harness/bootstrap split. Storage-layout §5's redaction guarantees
  and services §2's credential rule are written against the contract guarantee
  that credential states never leave the library, which exists at `main`.

## 7. New live checks — drafted entries for the owner (not filed)

The package says to draft these here and leave `LIVE-CHECKS.md` alone; the
owner (or the merge commit) pastes them under *Open — read-only observations*.
All three are read-only: nothing here sends a command or writes to HA.

### LC-F.7-1. analog values: can a genuine −1 arrive on an analog stream?

- Owned by: WP-B.11 (sensor); WP-F.7 wrote the rule
- **Spec:** `docs/spec/entities/foundation.md` §6
- **The doubt:** [I] the library's analog decoder reads the sentinel −1.0 as
  "no value", and the integration inherits that decoder. Every house has real
  numbers near zero — a cold morning is −4 °C, a PV export is −2 kW — so if a
  −1 reading ever occurs on an analog value stream, that reading silently
  becomes `unknown` for the whole life of the sensor.
- **Test (owner runs it):** with debug logging on, watch an analog state whose
  real value can pass through −1 (an outdoor temperature channel on a cold
  day, or a power channel going through export). Compare the raw pushed value
  with what the entity shows at the moment the real value is exactly −1.
- **Pass:** no analog stream in this house ever reports exactly −1.0 as a real
  reading, so the decoder's sentinel rule costs nothing here.
- **Fail:** a real −1 arrives → the sentinel needs a condition the library can
  apply (per-format or per-control), which becomes an `aioloxone` question, and
  `foundation.md` §6 is corrected. Until then such a sensor reads `unknown`.
- **Why it matters:** the whole "−1 is not a value" family of bugs is otherwise
  invisible: no error, no log, just a missing data point.
- **Result:** open.

### LC-F.7-2. what does an installed legacy entity actually carry? (registry dump)

- Owned by: WP-C.1 (fixtures), WP-B.30 (parity data); WP-F.7 wrote §3a
- **Spec:** `docs/spec/entities/storage-layout.md` §3a, `foundation.md` §1.4
- **The doubt:** [I] §3a is the parity oracle for taken-over entities, and
  almost none of it is recorded: per-format device class and state class, the
  metering-keyword behaviour as installed, the `totalNeg`/`storage` registers,
  sub-reading classes, display precision, enabled-by-default, whether
  intercom outputs exist as `switch` anywhere, and whether a taken-over house's
  area names really come from Loxone rooms. Read from the platform specs, the
  table would prove nothing (that is finding E-22).
- **Observe first (read-only):** on an install still running the legacy
  integration, export the entity and device registries (`.storage` snapshot or
  the registry API — read-only, nothing written), and for every frozen
  unique-id shape record: domain, `unit_of_measurement`, `device_class`,
  `state_class`, `suggested_display_precision`, enabled state, and for each
  device its area name and identifier set. **Mask before saving:** real
  serials, MACs, IPs, host and project names, user names and every NFC state;
  keep unique ids, domains, units and classes (unique ids are uuids — publish
  a hash or keep the file private, do not paste it into an issue).
- **Test:** not needed beyond the export.
- **Pass:** §3a's rows match the export, and `entity_contract.json` is
  generated from the export.
- **Fail:** any row differs → that row is corrected to the export, and the
  difference is a documented parity rule, not a bug the takeover introduces.
- **Why it matters:** a wrong state class or unit on a moved entity corrupts
  long-term statistics in every taken-over home, and nothing else catches it.
- **Result:** open.

### LC-F.7-3. one real `loxone_event` / `loxone_nfc_auth` payload

- Owned by: WP-C.6 (compatibility shims); WP-F.7 wrote §2
- **Spec:** `docs/spec/entities/services-and-events.md` §2
- **The doubt:** [I] §2 states the payload keys C.6 must reproduce
  (one uuid key + `entry_id`; `uuid`/`name`/`user`/`code_date`/`entry_id` for
  the auth event) and that the legacy payload's envelope contained more than
  values. The key names are interface strings, but nobody has recorded what an
  install's automations actually receive — whether an envelope-level
  keepalive-ish key is present, and whether weather or daytimer table pushes
  appear there at all.
- **Observe first (read-only):** on an install running the legacy integration,
  fire a state change and an NFC authentication while an automation traces the
  two event types, and save one sample of each payload. **Redact after
  capture:** every NFC `lastcode`/`lasttag`/`events` value, user names and any
  text-state content that is not a fixed label; keep the key names and value
  *types*.
- **Test:** not needed beyond the two samples.
- **Pass:** the samples match §2's tables, so the shim reproduces them key for
  key.
- **Fail:** the payload carries keys §2 does not list → either C.6 reproduces
  them or the difference goes into the takeover review text, and §2 is
  corrected; an automation scanner (C.5) says whether anything reads them.
- **Why it matters:** an automation that silently stops receiving a key is the
  failure users feel at takeover, and it is invisible in logs.
- **Result:** open.

## 8. Hand-offs

**To WP-F.8 (light, scene, …, lock) — spec files it owns:**

1. `scene.md` §2 line 29 still writes the device identifier as
   `(loxone, <uuidAction>)`. Must become the rewritten-namespace rule
   (`foundation.md` §1.2). It is also the only hit left for the package's
   `(loxone, <` grep, so this package's verification cannot go green repo-wide
   until F.8 changes it.
2. §8 of foundation is now the complete shared attribute set (five + three
   lock attributes); `select.md` and alarm/lock rows must defer to it rather
   than listing a smaller set (E-21).
3. `PARALLEL_UPDATES`: cite `foundation.md` §3 instead of stating a number (E-10).
4. New ids: `<uuidAction>/quit`, `/mute`, `/ack-filter-change` (B.15 buttons)
   are registered in `storage-layout.md` §3 — `button.md` needs the rows. A
   smoke-alarm `/confirm` button was **not** registered: no spec or finding
   asks for it; if F.8 wants it, register the id first.
5. Type-511 pushbutton scenes (B.7) and the intercom "play answer" select
   (B.17) have **no** id row and are therefore not specced; a package that
   wants either adds the row through the F.10 alignment.
6. `climate_auto_mode`, `climate_override_duration`, `fan_override_duration`
   are now defined options (`storage-layout.md` §1) — `climate.md` and
   `fan.md` should cite them instead of "an option".

**To WP-F.9 (sensor, binary_sensor, event, alarm, media_player, camera, image, weather):**

1. `binary_sensor.md` §1 line 16 still says `<uuidAction>-window`; the frozen
   shape is `<contact uuid>-window` and the device rule is one device per
   contact (E-16). §4 is already correct.
2. Notifications sensor continues (E-26): `sensor.md` §7 already describes it;
   `storage-layout.md` §3 now names B.11 as its builder and C.3 as its adopter,
   and says the two entities are never re-paired.
3. Ventilation **presence** needs no new suffix: its identity is the presence
   **state uuid** (`storage-layout.md` §3, `<state uuid>` row) with domain
   `binary_sensor`. That is a deliberate deviation from the package's literal
   wording ("add a new suffix"); see §12.
4. `-cause_<name>` and `-locked` are registered (B.13); the occupancy class
   move B.13 wants is **not** in `binary_sensor.md` yet — either F.9 marks it
   in §3 (and it becomes a takeover-visible `declared_exceptions` entry) or the
   move dies. `presence` is what the spec says today.
5. Value-link diagnostic sensor id is `<uuidAction>-link_<subentry-id>`
   (`storage-layout.md` §3); health diagnostics are `<serial>-health_<key>`.

**To WP-F.10 (prompt alignment)** — the list the package asks for:

| Prompt | Alignment |
|---|---|
| B.3, B.5, C.3, C.4 | device identifiers: register `(loxone_miniserver, …)`, rewrite `(loxone, x)` in place with `new_identifiers=` + `new_config_entry_id=`, keep foreign identifiers, rollback restores the snapshot's identifier set verbatim; hub has no MAC/IP; no-`via_device` self-links |
| B.4 | owns the `areas` options step and every option key in `storage-layout.md` §1; no `sync_areas` service anywhere |
| B.9, B.10 | cite the option keys/defaults from §1; B.10's ventilation presence entity uses the state-uuid id, `binary_sensor` domain |
| B.5, B.6–B.24 | `PARALLEL_UPDATES` per `foundation.md` §3 (Q4) |
| B.11 | builds and C.3 adopts the notifications sensor; message-centre resync waits on `LC-A.12-9` |
| B.13, B.15, B.16, B.22, B.23, B.24, B.26, B.27, B.29 | use only the ids registered in `storage-layout.md` §3; the unregistered ones (scene from a type-511 pushbutton, play-answer select, smoke `/confirm`) are cut unless F.8/F.9 add rows |
| B.25 | implements `foundation.md` §1.4 (last-applied area record) and the refuse-the-hub rule |
| B.28, C.6 | no `sync_areas` service; alias maps to the options-step sync; `loxone_event`/`loxone_nfc_auth` payloads and `loxone_send`/`loxone_send_secured` per §2; `legacy_compat` default on for taken-over entries |
| B.29 | repair keys per `services-and-events.md` §4 (`firmware_unsupported`, no `auth_failed`); message-centre ids from the library's `message_center_issue_id`; the three non-user-fixable issues are logs/diagnostics |
| B.30, C.7 | `entity_contract.json` comes from `storage-layout.md` §3a **as corrected by the `LC-F.7-2` export**, never from the platform specs; `declared_exceptions` entries are the ones named in §3a |
| C.1, C.2, C.3, C.4 | v4 shape and serial fallback per §1; C.2 copies exactly the carried-over options; C.3 raises `yaml_config_present` and adopts the notifications sensor; C.4 restores the snapshot identifier set |
| Skills / ADRs | the takeover-migration skill must match the Q2 "no MAC" decision (owner), and the `hvac_auto_mode` → `climate_auto_mode` decision belongs in the takeover review text |

## 9. Owner items

1. Q1–Q5 were taken at their defaults (§2); reversing Q2 (hub MAC) also changes
   the takeover-migration skill, reversing Q5 needs `declared_exceptions`
   entries in `storage-layout.md` §3a.
2. Three live checks to file and run when convenient: `LC-F.7-1`, `LC-F.7-2`
   (the registry export, §7), `LC-F.7-3` (two payload samples). `LC-F.7-2`
   unblocks the whole takeover-parity chain; until then §3a is a claim and B.30
   must not reject an entity on it.
3. The library's `LC-A.12-9` and `LC-A.10-4` gate the epoch rules; nothing in
   the integration may "fix" the message-centre timestamp base before them.
4. `docs/rework/queue/F-QUEUE.md` step 3 lists these decisions; F.10 should
   tick them off once this branch merges.

## 10. Verification

| Check | Result |
|---|---|
| `grep -n '(loxone, <' docs/spec/entities/*.md` | one hit, `scene.md:29` — a file F.8 owns (hand-off §8.1); **zero** in the four files this package owns |
| `grep -n 'last_bell\|/camera' docs/spec/entities/*.md` | no hits |
| `grep -n 'PARALLEL_UPDATES' docs/spec/entities/foundation.md` | present, §3, with the Q4 rule |
| citation lint (`citations.py --report-only`, docs/spec) | **11 hits in 6 files — identical to the base** (`57901fd`): no new hits. All are the pre-existing prose uses of "fork"/`PyLoxone` in files this package does not own (plus the stored-title row in `storage-layout.md` §1, which is interface data) |
| `prek run --all-files` | all 16 hooks pass (yaml/json/toml/symlinks/large-files/private-key/EOF/whitespace, ruff check + format, gitleaks, mypy --strict, protected files, agent-files sync + meta test, fast pytest) |

Two documented substitutions, because the environment denies changing the
shell's working directory into `~/github/wt`:

- the citation lint ran from `~/github/wt/aioloxone-main/scripts/provenance/`
  (the library's own checkout sits on a WIP branch that has no
  `scripts/provenance/`; the file is the one at `main`, run with
  `--root`/absolute paths, so `main`'s script and allowlist are what ran);
- `prek` ran with its own `--cd <worktree>` option (`prek --cd … run
  --all-files`). No guard was bypassed or edited; the same hooks also ran on
  every commit through the repository's pre-commit hook.

## 11. Commits

```
ab3fd1e docs(spec): the takeover's area seed is a claim, not a fact
fe79b3d docs(spec): README counts 21 open [I] rules
5e1903a docs(spec): payload contract stops contradicting its own section
baeb01d docs(spec): §3a earns its place as the takeover's oracle
28a52e8 docs(spec): README counts the open [I] rules after WP-F.7
59fd963 docs(spec): services and events fix payloads, the D11 default and repairs
c6f9fb8 docs(spec): storage layout states v4, carried options and the new ids
c5e1a31 docs(spec): foundation decides devices, areas, PARALLEL_UPDATES and −1
```

(`c5e1a31`…`28a52e8` are the recovered uncommitted work, one commit per file;
`baeb01d`…`ab3fd1e` are this runner's corrections.)

## 12. Deviations, conflicts and what to check in review

1. **`LIVE-CHECKS.md` untouched.** The package prompt says "do not edit
   `LIVE-CHECKS.md`" and to draft the entries in the report; the queue's
   run-prompt wording says spec teams may add entries. The specific prompt
   governs, so the three entries live in §7 for the owner to paste. Citing an
   unfiled id is precedented (`LC-B.22-2`, `LC-C.1-1`). If the owner prefers the
   entries filed, that is a one-file append on top of this branch.
2. **Ventilation presence got no new suffix** although the package listed it
   under "add a new suffix for every entity in E-19". Its identity is the
   presence **state uuid**, one of the frozen shapes; inventing a suffix would
   have created a second identity for one reading. Registered in
   `storage-layout.md` §3 instead, with a sentence saying why.
3. **`/confirm` dropped** from the new-id table (E-19 never named it). The
   arbitration paragraph claims the keep-list is exactly the package's, so
   keeping a phantom row would have made that sentence false.
4. Library citations are as at `main`, not as at F.12: F.12 is not merged. If
   F.12 renames anything in §6's table, those lines change.
5. `storage-layout.md` §3a still contains many [I] rows on purpose: they are
   the best current claim, explicitly demoted to "default the record
   overrides". A reviewer who wants them removed wholesale should note that
   B.30/C.7 then have nothing to build until the export lands.
6. No test exists that would catch a regression of these rules (this package
   writes no tests); B.2's quality-scale suite and B.5's snapshot script are
   where §1.1/§3 become machine-checked, and `tests/snapshots/entity_names.json`
   does not exist yet on this branch.
