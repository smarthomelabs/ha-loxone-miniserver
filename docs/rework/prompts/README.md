# Work-package prompts: Loxone Miniserver rework (aioloxone + ha-loxone-miniserver)

Prompts for coding agents, one per work package (WP). They turn the plan in
[`../00-rework-proposal.md`](../00-rework-proposal.md) and the research in
[`../research/`](../research/) into runs that one agent can finish in one
session (about 1–2 days of focused work each). Each prompt is
self-contained: goal, inputs with exact paths, files to create or change,
the facts that decide the semantics (with evidence tags), required tests
including the non-vacuity proof, docs, out-of-scope list, commit rules,
verification commands and the report format.

Three repositories are involved:

| Prefix | Repository | Local checkout (assumed) | Default branch |
|---|---|---|---|
| **A** | `aioloxone`: the protocol library (PyPI, Apache-2.0) | `~/github/aioloxone` | `main` |
| **B** | `ha-loxone-miniserver`: the integration, domain `loxone_miniserver` | `~/github/ha-loxone-miniserver` | `main` |
| **C** | migration, takeover and release; mostly in **B**, one WP in the legacy integration repository (the checkout and package listed in `AGENTS.md`) | the legacy checkout, path from the owner | its default branch |

These prompts are a **clean room** (WP-R §3). Implementers build from
`docs/spec/entities/*.md`, the library's `docs/contract.md` and `docs/spec/`
(read them from its `main`), this repository's `LIVE-CHECKS.md`, the Loxone
documents and `docs/rework/research/*` (the Home Assistant findings only).
The legacy checkout and package listed in `AGENTS.md`, and their web pages,
are never opened, grepped or read from history. Only WP-C.8 works in the legacy
repository; nothing moves from it into either new repository.

---

## 1. Index

Size: S ≤ 1 day, M 1–2 days. **Owner** marks a WP that needs the
maintainer: `D<n>` = a decision from §5 before or during the run, `HW` =
access to real hardware (the agent prepares, the owner runs), `HW-Dave` =
Dave's Audioserver, `post-1.0` = not needed for 1.0.

### A — `aioloxone` (library)

| WP | Prompt | Depends on | Size | Owner |
|---|---|---|---|---|
| A.1 | [Repository bootstrap](WP-A.1-repo-bootstrap.md) | – | M | D3, D5, D6 |
| A.2 | [Session contract and conformance-corpus format](WP-A.2-session-contract.md) | A.1 | M | review of the contract |
| A.3 | [Sans-I/O framing, LL envelope and event tables](WP-A.3-framing-and-tables.md) | A.2 | M | – |
| A.4 | [Crypto, command builders and the auth/token state machine](WP-A.4-crypto-and-auth.md) | A.3 | M | D6, D7 |
| A.5 | [Fake Miniserver test kit](WP-A.5-fake-miniserver.md) | A.3, A.4 | M | – |
| A.6 | [Transport on an injected aiohttp session, bootstrap, Remote Connect v17](WP-A.6-transport-and-bootstrap.md) | A.5 | M | HW (live check, non-blocking) |
| A.7 | [Supervisor, close-code policy, token persistence](WP-A.7-supervisor-and-close-codes.md) | A.6 | M | – |
| A.8 | [Typed structure model, units, locks, structure diff](WP-A.8-structure-model.md) | A.2 | M | – |
| A.9 | [Controls: lighting, switching and inputs](WP-A.9-controls-lighting-inputs.md) | A.8 | M | – |
| A.10 | [Controls: shading, access, security, intercom](WP-A.10-controls-shading-security.md) | A.8 | M | – |
| A.11 | [Controls: climate, ventilation, daytimers](WP-A.11-controls-climate.md) | A.8, A.3 | M | – |
| A.12 | [Controls: energy, audio zone, weather, system](WP-A.12-controls-energy-media-system.md) | A.8, A.3 | M (may split: AudioZoneV2 can move to a follow-up run) | – |
| A.13 | [Statistics API (StatisticV2 and v1)](WP-A.13-statistics.md) | A.7, A.8 | M | HW (live check), post-1.0 consumer |
| A.14 | [Audioserver module scaffold (listen-only, optional)](WP-A.14-audioserver-scaffold.md) | A.6 | S–M | HW-Dave, D15 |
| A.15 | [CLI, recorder with anonymiser, LoxLIVE discovery](WP-A.15-cli-recorder-discovery.md) | A.7, A.8 | M | HW (owner records the house corpus) |
| A.16 | [Conformance suite, soak tests, phase-1 acceptance](WP-A.16-conformance-and-acceptance.md) | A.7, A.9–A.12, A.15 | M | HW (phase-1 exit run) |

### B — `ha-loxone-miniserver` (integration)

| WP | Prompt | Depends on | Size | Owner |
|---|---|---|---|---|
| B.1 | [Repository bootstrap, manifest, CI matrix, translation build](WP-B.1-repo-bootstrap.md) | A.1 | M | D2, D3, D9, D10 |
| B.2 | [Quality-scale file and self-check suite](WP-B.2-quality-scale-suite.md) | B.1 | M | – |
| B.3 | [entry.py, typed runtime_data, hub device, availability, test harness](WP-B.3-entry-runtime-harness.md) | B.1, A.7, A.8 | M | – |
| B.4 | [Config flow: user, DHCP, reauth, reconfigure, options (100 %)](WP-B.4-config-flow.md) | B.3, A.6, A.15 | M | – |
| B.5 | [Control registry, generic entity, command path, parity scaffold](WP-B.5-registry-and-entity.md) | B.3 | M | D13, D16 |
| B.6 | [light](WP-B.6-light.md) | B.5, A.9 | M | HW (live checks) |
| B.7 | [scene](WP-B.7-scene.md) | B.5, A.9 | S | – |
| B.8 | [cover](WP-B.8-cover.md) | B.5, A.10 | M | HW (live check) |
| B.9 | [climate](WP-B.9-climate.md) | B.5, A.11 | M | – (no room controller in the house) |
| B.10 | [fan (Ventilation)](WP-B.10-fan.md) | B.5, A.11 | M | HW (live check, write) |
| B.11 | [sensor: core](WP-B.11-sensor-core.md) | B.5, A.9, A.12 | M | – |
| B.12 | [sensor: energy model](WP-B.12-sensor-energy.md) | B.5, A.12 | M | HW (live check, read-only) |
| B.13 | [binary_sensor](WP-B.13-binary-sensor.md) | B.5, A.9, A.10 | M | – |
| B.14 | [switch](WP-B.14-switch.md) | B.5, A.9–A.11 | S | – |
| B.15 | [button](WP-B.15-button.md) | B.5, A.9–A.11 | S | – |
| B.16 | [event](WP-B.16-event.md) | B.5, A.9, A.10, A.12 | M | HW (NFC, read-only) |
| B.17 | [select](WP-B.17-select.md) | B.5, A.9, A.10 | S | – |
| B.18 | [number](WP-B.18-number.md) | B.5, A.9, A.11 | S | – |
| B.19 | [text](WP-B.19-text.md) | B.5, A.9 | S | – |
| B.20 | [alarm_control_panel](WP-B.20-alarm-control-panel.md) | B.5, A.10, B.4 | S–M | D14 |
| B.21 | [media_player (AudioZoneV2)](WP-B.21-media-player.md) | B.5, A.12 | M | HW-Dave / volunteer |
| B.22 | [camera and image (intercom)](WP-B.22-camera-image.md) | B.5, A.10, A.6 | M | volunteer hardware |
| B.23 | [weather](WP-B.23-weather.md) | B.5, A.12 | S–M | HW (read-only) |
| B.24 | [lock and valve](WP-B.24-lock-valve.md) | B.5, A.10, A.12 | S | post-1.0; also adds `aioloxone.controls.irrigation` on a second branch in the library |
| B.25 | [Dynamic and stale devices, structure caching](WP-B.25-dynamic-stale-devices.md) | B.5, A.6, A.7, A.8 | M | – |
| B.26 | [Unsupported controls, selective import, supported-blocks page](WP-B.26-unsupported-selective-import.md) | B.4, B.5, A.15 | M | D18 |
| B.27 | [HA → Loxone value picker](WP-B.27-value-picker.md) | B.4, B.5, A.9 | M | D17 |
| B.28 | [Services](WP-B.28-services.md) | B.5, B.8, B.21 | S–M | – |
| B.29 | [Diagnostics, system health, repairs, `/jdev/sys/info` health sensors](WP-B.29-diagnostics-health-repairs.md) | B.3, B.5, A.12, A.15 | M | – |
| B.30 | [Release gate: parity, translations, coverage](WP-B.30-release-gate.md) | B.6–B.29 | M | – |

### C — migration, takeover and release

| WP | Prompt | Repo | Depends on | Size | Owner |
|---|---|---|---|---|---|
| C.1 | [Takeover fixtures and legacy-entry reader](WP-C.1-takeover-fixtures-and-reader.md) | B | B.3, A.5 | M | – |
| C.2 | [Takeover config-flow steps](WP-C.2-takeover-flow.md) | B | C.1, B.4 | M | – |
| C.3 | [Adoption engine](WP-C.3-adoption-engine.md) | B | C.2 | M | – |
| C.4 | [Finish, rollback, "Miniserver replaced", duplicate-uuid guard](WP-C.4-finish-rollback-rekey.md) | B | C.3, B.29 | M | – |
| C.5 | [Automation and script scanner, `takeover_review`](WP-C.5-automation-scanner.md) | B | C.3 | M | D8 |
| C.6 | [Compatibility shims: service aliases and legacy events](WP-C.6-compat-shims.md) | B | C.3, B.28 | M | D11 |
| C.7 | [Takeover end-to-end suite](WP-C.7-takeover-e2e.md) | B | C.4–C.6, B.30 | M | – |
| C.8 | [Legacy bridge release 1.2.0](WP-C.8-legacy-bridge-1.2.0.md) | **legacy repo** | C.2 | M | ships with 1.0 |
| C.9 | [Docs site, migration guide, compatibility matrix](WP-C.9-docs-site-migration-guide.md) | B | B.26, C.3 | M | D12 |
| C.10 | [Beta, 1.0, `hacs/default`, announcements](WP-C.10-release-and-announcements.md) | A + B + legacy repo | everything | M | HW, D15 (owner executes) |

**Count:** 16 (A) + 30 (B) + 10 (C) = **56 WPs**. That is above the
expected 25–40 because the brief asks for one WP per platform. The small
platform WPs can be run back to back in one agent session (see §3, "run
bundles"), which brings the number of agent runs to about 42.

---

## 2. Dependency graph

```mermaid
flowchart LR
  A1[A.1 bootstrap] --> A2[A.2 contract]
  A2 --> A3[A.3 framing]
  A3 --> A4[A.4 crypto+auth]
  A3 & A4 --> A5[A.5 fake MS]
  A5 --> A6[A.6 transport] --> A7[A.7 supervisor]
  A2 --> A8[A.8 structure]
  A8 --> A9[A.9 lighting] & A10[A.10 shading/security] & A11[A.11 climate] & A12[A.12 energy/media/system]
  A7 & A8 --> A13[A.13 statistics] & A15[A.15 CLI/recorder]
  A6 --> A14[A.14 audioserver]
  A7 & A9 & A10 & A11 & A12 & A15 --> A16[A.16 conformance+acceptance]

  A1 --> B1[B.1 bootstrap] --> B2[B.2 QS suite]
  B1 & A7 & A8 --> B3[B.3 entry+harness]
  B3 --> B4[B.4 config flow] & B5[B.5 registry+entity]
  B5 --> P[B.6–B.24 platforms]
  A9 & A10 & A11 & A12 --> P
  B5 --> B25[B.25 dynamic] & B29[B.29 diag/health]
  B4 & B5 --> B26[B.26 unsupported/selective] & B27[B.27 value picker]
  P --> B28[B.28 services]
  P & B25 & B26 & B27 & B28 & B29 --> B30[B.30 release gate]

  B3 & A5 --> C1[C.1 fixtures+reader] --> C2[C.2 flow]
  B4 --> C2 --> C3[C.3 adoption]
  C3 & B29 --> C4[C.4 finish/rollback]
  C3 --> C5[C.5 scanner]
  C3 & B28 --> C6[C.6 shims]
  C4 & C5 & C6 & B30 --> C7[C.7 e2e]
  C2 --> C8[C.8 legacy bridge]
  B26 & C3 --> C9[C.9 docs]
  C7 & C8 & C9 & A16 --> C10[C.10 release]
```

**Critical path** (longest chain, about 22–28 agent-days):
A.1 → A.2 → A.3 → A.4 → A.5 → A.6 → A.7 → B.3 → B.5 → (the slowest
platform: B.6 light or B.9 climate) → B.30 → C.7 → C.10.
The takeover chain C.1 → C.2 → C.3 → C.4/C.5/C.6 runs beside the
platform work and must be done before C.7. A.8 and A.9–A.12 run beside
A.3–A.7 and are off the critical path as long as they finish before B.5's
dependants start.

### What runs in parallel without file conflicts

File ownership is designed so that WPs in the same wave touch disjoint
files. The shared files and the rule for each:

| Shared file | Rule |
|---|---|
| `CHANGELOG.md` `## Unreleased` (both repos) | Append only; merge conflicts are trivial (keep both). |
| `LIVE-CHECKS.md` (both repos) | Append only; IDs are scoped by WP (§4.5), so they never collide. |
| `quality_scale.yaml` (B) | A WP flips only the rules the README of B.2 assigns to it; one line per rule. |
| `src/aioloxone/controls/__init__.py` (A) | Written by A.8 with one import per area module; A.9–A.12 only edit their own `controls/<area>.py`. |
| `src/aioloxone/testing/` (A) | A.5 owns the server core and a handler registry; later WPs add their own module (`testing/statistics.py`, `testing/audioserver.py`) and register handlers. |
| `src/aioloxone/__init__.py` exports (A) | Written by A.2; only A.7 and A.16 edit it. Other WPs export through their submodule. |
| `.github/workflows/ci.yml` (A) | A.1 owns it; A.16 adds the weekly soak job. |
| Platform modules (B) | B.5 creates every platform module as a stub (`PARALLEL_UPDATES`, empty schema tuple). Each platform WP owns exactly its module(s) and its test file and snapshot. |
| `translations/*.json`, `icons.json` (B) | Generated by `scripts/build_strings.py` (B.1) from fragments `strings/<lang>/<wp>.json` and `icons/<wp>.json` — **one fragment per package** (for example `b29_diagnostics.json`, `c4_finish.json`), never a fragment shared between two WPs; that is what keeps wave-10 `takeover` strings out of each other's way (K-43). A WP edits only its own fragment and re-runs the script; a conflict in the generated file is resolved by re-running it. |
| `tests/parity/pending/<platform>.txt` (B) | Written by B.5 from `tests/snapshots/entity_names.json`, the parity list B.5 generates from the specs (sensor records split into `sensor.txt` for B.11 and `energy.txt` for B.12). A platform WP empties and deletes its own file. Records it deliberately does not reproduce (outside the spec, domain changes) go to `tests/parity/declared_exceptions/<platform>.yaml`, which C.7's "not continued" list must equal. |
| `sensor.py` (B) | Owned by B.11. B.5 pre-wires one import line each for `energy.SCHEMAS` (B.12), `health.SCHEMAS` (B.29), `unsupported.SCHEMAS` (B.26), `value_links.SCHEMAS` (B.27) and `media_diagnostics.SCHEMAS` (B.21's two diagnostic sensors) — every module exports the hook under the **one name `SCHEMAS`**, and no package but B.11 edits `sensor.py`. |
| `binary_sensor.py` (B) | Owned by B.13. B.5 pre-wires one import line for `health.SCHEMAS`, so B.29's health binary sensors do not edit B.13's module while wave 8 runs. |
| `unique_ids.py` (B) | Owned by B.5; the formats are those of `docs/spec/entities/storage-layout.md` §3, frozen. **B.5 is the sole `NEW_SUFFIXES` owner** and pre-registers the complete final new-id table (storage-layout §3 — the list G.10 closes); no other WP edits `NEW_SUFFIXES`. A WP that needs a suffix the table lacks stops and files a spec finding — it does not add a line. |
| Small cross-module edits (B) | B.25 adds `async_structure_updated` to `entity.py` and `async_remove_config_entry_device` to `__init__.py`, B.26 adds fields to `ControlSchema`, B.27 adds a post-start call in `entry.py`, B.28 calls `async_setup_services` from `async_setup` in `__init__.py` and drops the leftover per-platform registration lines in `cover.py`; each says so in its commit. |
| `tests/fixtures/LoxAPP3.json` (B) | Authored once by B.3 (synthetic: types, states and details from the Structure File v17 sections and the `docs/spec/entities/` inventories, `00000000-` uuid family) and then frozen. A WP that needs more controls adds `tests/fixtures/controls/<WP>.json` and loads it through the overlay helper from B.3. |
| `config_flow.py` (B) | B.4 creates **every option step and every option key up front** (`options_flow.py`, `OPTION_STEPS`, the keys fixed in storage-layout §1): after B.4 the step names and key names are frozen, and B.20, B.26 and C.6 only pre-fill or default their own steps' data — they never add a step or key. Extension points: `subentry_flow.py` (B.27), `TakeoverFlowMixin` in `takeover/flow.py` (C.2); C.4 extends B.4's reconfigure step. |
| `takeover/shims.py`, `takeover/scanner.py` (B) | **C.6 owns `takeover/shims.py`** — C.4 creates the no-op `async_remove_legacy_aliases` stub and never edits the file again. **C.4 owns `takeover/issues.py`** — takeover issues and the re-key record live there, not in C.3's `adopt.py` (C.4:134 and C.6:127 both pointed at it: neither may). C.2 creates a stub `scanner.async_count_findings` that C.5 replaces. |
| `const.py` (B) | B.4 and B.5 share wave 7 but not this file: B.4 adds only option/step keys, B.5 only registry constants, ordered B.4 first inside the wave (also on the pairs list below). Later WPs add nothing to `const.py`; new strings belong in a fragment, new ids in `unique_ids.py`. |
| `docs/integration.md` (B) | **Append rule:** each WP adds or edits only its own platform/feature section and its own supported-blocks rows; it never reflows, reorders or renames another WP's section (nine packages touch this file across waves 8 and 9a). |
| `entry.py` (B) | B.3 calls stub hooks `takeover.async_adopt_if_needed()` (filled by C.3) and `dynamic.async_watch_structure()` (filled by B.25). |
| `repairs.py` (B) | B.29 owns it and a fix-flow registry keyed by issue-id prefix; C.4 registers `takeover/repairs.py`. |
| `services.py`, `services.yaml` (B) | B.28 owns them; platform WPs implement the entity methods the services call. |

Pairs that must **not** run at the same time: A.3/A.4 (A.4 uses A.3's LL
types), A.6/A.7, B.3/B.4/B.5 (all edit the harness), C.2/C.3, and any
two WPs that both name the same platform module.

---

## 3. Suggested order (waves)

| Wave | WPs (parallel inside a wave) | Gate before the next wave |
|---|---|---|
| 0 | Owner: phase-0 actions and decisions in §5 | names reserved, D1–D6 answered |
| 1 | A.1 → A.2; then B.1 (parallel to A.2) | contract reviewed by the owner |
| 2 | A.3, A.8, B.2 | – |
| 3 | A.4, A.9, A.10, A.11, A.12 | – |
| 4 | A.5 | fake Miniserver passes key exchange and replay |
| 5 | A.6 → A.7 | library connects to the fake end to end |
| 6 | B.3, A.13, A.14, A.15 | owner records the house corpus with A.15 (read-only) |
| 7 | B.4, B.5 | parity scaffold green (pending lists in place) |
| 8 | B.6–B.23, B.25, B.29, C.1, A.16 (B.24 deferred post-1.0, no wave; inside the wave B.12 **merges before B.13 starts** — B.13 reads energy helpers) | owner runs the phase-1 acceptance (A.16) |
| 9a | B.26, B.27, B.28 | – |
| 9b | C.2 (not with 9a: the flow modules) | – |
| 9c | C.3 (needs C.2) | – |
| 10 | C.4, C.5, C.6 | – |
| 11a | B.30 | every unique id reproduced on min/latest/beta HA |
| 11b | C.7 (needs B.30) and C.9 (its C.4–C.6 inputs are then merged — its old wave-10 slot made it read its own wave) | takeover e2e suite green |
| 12a | C.8 (needs only C.2; may run while 11b finishes) | bridge 1.2.0 staged — the owner tags it on 1.0's day, never before |
| 12b | C.10 (after C.8, C.9 and 11b) | beta soak on both houses |

The 2026-11 reviews add gates: **before wave 6**, WP-G.1, WP-G.10, WP-G.12
and WP-G.13 are merged (the G-QUEUE before-B.3 set); **before wave 8**,
WP-G.11 and WP-G.14. **A library gate is never "aioloxone WP-F.12 merged"**
(K-7): each gated package names its CG-F12 items in "Depends on", and the gate
is that those items are **applied to `contract.md` and implemented on library
`main`**. Items per package (G.10's library-dependency table is the canonical
list; G.13/G.14 write each "Depends on" line from it): B.3 → CG-F12-1 (plus
the R.3 `testing` lane: the testing.md §8.4 harness names exist on `main`,
K-6); B.20 and B.28 → CG-F12-2; B.22 → CG-F12-3; B.25 → CG-F12-7; B.29 →
CG-F12-3, -4, -5, -6 and -9; B.16 and C.6 → CG-F12-8; B.22 also library `LC-F.12-5` · B.25 also library `LC-F.12-4`.

**Run bundles** (one agent session may run these back to back, in this
order, committing each WP separately): B.14 + B.15 + B.19; B.17 + B.18;
B.7 + B.23; A.13 + A.14 if Dave is ready; C.5 + C.6 only if the agent
stays under two days.

---

## 4. Shared conventions (every prompt repeats the essentials)

### 4.1 Worktree and branch

One parent directory per WP, holding the worktrees it needs, each cut from
the default branch:

```
P=~/github/wt/<WP>                              # e.g. ~/github/wt/B.6
R=~/github/aioloxone                            # or ~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add "$P/<repo>" -b wp/<WP>-<slug> main
```

Branch names: `wp/A.3-framing-and-tables`, `wp/B.6-light`,
`wp/C.3-adoption-engine`; the legacy bridge uses `release/1.2.0-bridge`
off that repository's default branch. The owner merges; agents never merge into `main`.

A library WP needs only that worktree. An integration WP cuts the library
**as a detached worktree beside it**, so `[tool.uv.sources]`'s
`aioloxone = { path = "../aioloxone" }` (the B.1 pin, until `aioloxone` is
on PyPI) resolves to a fresh checkout of the library's `main` — the shared
`~/github/aioloxone` checkout may sit on a work-in-progress branch (I-5),
and the old link-and-relock recipe left two uncommittable files in every
worktree (J-3, J-4):

```
P=~/github/wt/<WP>
git -C ~/github/ha-loxone-miniserver worktree add "$P/ha-loxone-miniserver" -b wp/<WP>-<slug> main
git -C ~/github/aioloxone worktree add --detach "$P/aioloxone" main
cd "$P/ha-loxone-miniserver"
uv sync --frozen && scripts/check-aioloxone-ref.sh   # step 0: the imported aioloxone is the tip of library main
```

Nothing in this layout is rewritten, so `uv sync --frozen` works — and
`uv` commands here always carry `--frozen`: the committed lockfile records
the library's dev-group metadata and library `main` carries more than when
the lock was cut, so plain `uv sync` **silently rewrites the protected
`uv.lock`** and plain `uv run <cmd>` re-locks the same way (J-3; the lock
refresh is gated on the phcc switch-over, `docs/development.md`).
`uv sync --locked` fails for exactly that drift and is not the fix. If a
bare `uv` command slipped through, `git restore uv.lock` before anything
commits. A `PYTHONPATH` floor run ref-checks the same sibling worktree:
`scripts/check-aioloxone-ref.sh --path ../aioloxone` (§4.6).

Teardown after the owner merges:

```
git -C ~/github/ha-loxone-miniserver worktree remove "$P/ha-loxone-miniserver"
git -C ~/github/aioloxone worktree remove "$P/aioloxone"
rmdir "$P"
```

`scripts/link-aioloxone.sh` stays for layouts that cannot carry a sibling
library worktree; its retarget must never be committed (see the script's
own message). The library WPs a B WP depends on must be **merged** on that
`main` first, and the package's named CG-F12 items applied to `contract.md`
and implemented there (§3 gate wording).

### 4.2 Commits

- Small commits with Conventional Commit subjects (`feat(transport): …`,
  `fix(light): …`, `test(parity): …`, `docs: …`).
- Bodies cite what decides the behaviour: the `docs/spec/` section, the
  `LC-<n>` live-check id, the research section (`R4 §2.8`) and the Home
  Assistant core path — never another project's file, line or commit.
  Finding ids (`API-06`, `PC-31`) and Home Assistant core hashes and issue
  numbers stay citable.
- Bodies carry the non-vacuity evidence: the command run with the defect
  reintroduced and the names of the tests that failed.
- Commits carry no AI attribution trailers (no `Co-Authored-By`, no
  `Assisted-by`); AI help is disclosed in the PR description (`AGENTS.md`
  rule 11).
- Agents never add `Signed-off-by` (the human signs off under the DCO;
  R9 §6.1).

### 4.3 Hard rules

1. Do not push, tag, publish to PyPI, open PRs or issues, or comment on
   GitHub. Prepare branches and texts; a human sends them.
2. Never contact the live Miniserver or
   the owner's Home Assistant. Never call the `mcp__loxone__*`
   tools. Never use the loxone-mcp server. Real-hardware steps are written
   as live-check entries for the owner (§4.5).
3. Never copy content from the owner's private structure file
   (`~/github/loxone-mac/Tests/LoxoneKitTests/Fixtures/LoxAPP3.device.json`)
   or the `live/` captures inside the [R] notes folder of §4.4, into a
   repository. Quote shapes (keys, types, counts) only. Fixtures are
   synthetic or produced by the A.15 anonymiser.
4. Secrets (tokens, password hashes, keys, salts, visualisation codes,
   NFC `lastcode`/`lasttag`, the Miniserver serial in logs) never reach
   logs, the event bus, diagnostics or fixtures.
5. Tests for the integration use the real `hass` fixture
   (`pytest-homeassistant-custom-component`) and real service calls
   (`hass.services.async_call(..., blocking=True)`) against the fake
   Miniserver from `aioloxone.testing`; never patch HA APIs, never build
   entities with `__new__` or `SimpleNamespace`. Library tests use the fake
   Miniserver, not mocks of the transport.
6. Every new test is proved non-vacuous: reintroduce the defect (or remove
   the behaviour), run the test, see it fail, restore. Record command and
   failing test names in the commit body.
7. Anything inferred rather than documented or observed goes behind a
   named helper with a docstring that states the evidence tag, plus a
   `LIVE-CHECKS.md` entry.
8. No new runtime dependency beyond those named in the prompt without the
   owner's approval (D6 lists the approved set).
9. Ruff: `aioloxone` targets **py313** (decision D5; ruff 0.15 rewrites
   `except (A, B):` to PEP 758 under py314). The integration targets
   **py314** like HA core. Do not "fix" either.
10. Read the repository's `AGENTS.md` and the skills a prompt names before
    coding. If a file a prompt names does not exist yet (the agent files
    are being written in parallel, see §4.7), follow the rules repeated in
    the prompt and say so in the report.

### 4.4 Evidence tags

Every protocol or semantics claim in code, tests, docs and commit bodies
carries a tag, as in R4:

| Tag | Meaning | Where to look |
|---|---|---|
| **[D]** documented | Loxone *Structure File* v17 (`StructureFile-v17.txt` in the Loxone documents cache folder that `docs/development.md` names, v16 alongside) and *Communicating with the Miniserver* v17 (URL in R4 Appendix A; download into that cache folder if missing, never commit it) |
| **[O]** observed | this repository's `LIVE-CHECKS.md` (resolved entries; each names its dated capture) |
| **[R]** reverse-engineered | the reverse-engineering notes folder of `~/github/loxone-mac/docs/` (LoxoneConfig 17.2.8.28 analysis) — **only these files**: `ccf-and-format-tools.md`, `control-classes.md`, `control-types.json`, `detail-keys-by-function.md`, `device-file-paths.md`, `discovery.md`, `endpoints-and-hosts.md`, `extensions-and-services.md`, `file-formats.md`, `format-macros.md`, `infrastructure-classes.md`, `protocol-constants.json`, `secured-controls.md`, `statistics-weather-visibility.md`, `ui-string-glossary.md`, `ui-string-table.json`, `units-and-formats.md`, `version-history.md`. Everything else in that folder — the `live/` captures, the handoff note, the gap and upstream analyses — is legacy-project material and stays closed (§4.3 rule 3). |
| **[X]** other implementation | R4 §6 (lxcommunicator, ioBroker, openHAB, homebridge-loxone-proxy) |
| **[I]** inferred | Must sit behind a named helper and have a live-check entry |

### 4.5 Live checks

Each repo has a `LIVE-CHECKS.md` (created by A.1 / B.1). Its historical
entries keep their `F#` numbering as historical ids (`F#29`); they restate
facts in this repository's own words. New entries are numbered **`LC-<WP>-<n>`**
(`LC-A.6-1`, `LC-B.10-2`), so parallel WPs never collide. Format: Where
(helper), The doubt (with tag), Test (read-only observation first, then
the exact command, the expected read-back), Pass, Fail (which helper to
change). The owner's house (Gen 1, firmware 17.2.8.28, no TLS) has:
LightControllerV2 ×20 (Dimmer ×36, Switch ×8, ColorPickerV2 Rgb ×3 inside),
Meter (legacy) ×7, Switch ×2, LightsceneRGB ×2, and one each of Alarm
(unsecured), Gate, Jalousie, NfcCodeTouch, Ventilation, Tracker. Everything
else needs a volunteer.

### 4.6 Verification commands

**Library (`aioloxone`)**, from the worktree root:

```
uv sync --locked --all-extras
uv run pytest -q                                 # includes the fake-Miniserver tests
uv run ruff check . && uv run ruff format --check .
uv run mypy                                      # strict, configured in pyproject (A.1)
uv run python scripts/check_coverage.py          # every module > 95 % (A.1)
uv run prek run --all-files                      # once A.1 has configured prek
```

**Integration (`ha-loxone-miniserver`)**, from the worktree root (§4.1 layout):

```
uv sync --frozen                                 # never rewrites the protected uv.lock (J-3); phcc pins HA 2026.10.4 today - docs/development.md
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check   # generated translations/icons up to date (B.1)
uv run --frozen python scripts/check_coverage.py          # every module > 95 %, config_flow/diagnostics 100 % (B.2)

# Local Home Assistant floor venv (HA and phcc preinstalled; aioloxone from
# source, nothing installed). The venv's exact path, its phcc patch note and
# its refresh are owned by docs/development.md - take the path from there.
# The ref check is not optional: with nothing installed, PYTHONPATH imports
# whatever src it names (J-4):
scripts/check-aioloxone-ref.sh --path ../aioloxone \
  && PYTHONPATH=../aioloxone/src:. <floor venv, per docs/development.md> -q
                                                 # Run an additional HA version only at or above the
                                                 # hacs.json floor; below it report "skipped: below floor".

# hassfest and the HACS action locally, if Docker (Rancher Desktop) is running; otherwise rely on CI:
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest
```

Every `uv` command carries `--frozen`: plain `uv sync` and plain `uv run`
silently rewrite the protected `uv.lock` while the library's dev-group
metadata drifts ahead of the committed lock (J-3; §4.1).

What CI actually runs (`docs/development.md` "CI matrix"): the `min` row
installs `requirements/ha-min.txt` and *asserts* the `hacs.json` floor -
**red by design** until the phcc switch-over, because no phcc release
supports HA 2026.11 yet (I-4); `latest` uses the lock as committed; the
`beta` row installs the newest `homeassistant >= <floor>b0` pre-release
(WP-G.3 - a bare `>= <floor>` matches no beta under PEP 440); plus
hassfest, `hacs/action`, ruff, mypy and the coverage gate. The previous
sentence here - "minimum and beta are both 2026.11.0b*" - was untrue in
both halves (J-13): the pinned phcc never installed any 2026.11 at all,
so neither the floor nor a beta was ever exercised.

**Legacy repository (WP-C.8 only)**: that repository's own commands, run
with the virtualenv the owner supplies — see `RUN-C.8.md`. Never a venv from
any other checkout.

### 4.7 Agent files

Each repository carries its own rule files, installed verbatim by WP-A.1 and
WP-B.1 from the staged copies described in `docs/rework/agent-files-README.md`.
Read them from the repository you are working in and from nowhere else. All
prompts refer to them by their in-repo paths: `AGENTS.md`, `CLAUDE.md`,
`.agents/skills/<name>/SKILL.md` (`loxone-protocol`, `aioloxone-lib`,
`live-check`, `release`, `review`, `untrusted-input` in the library;
`ha-integration-dev`, `ha-quality-scale`, `ha-testing`,
`takeover-migration` plus the vendored shared ones in the integration).

### 4.8 Report format (end of every run)

1. What changed (files, one line each) and the commits (`git log --oneline main..`).
2. Verification output: each command, pass/fail, coverage numbers.
3. Non-vacuity evidence: defect reintroduced → failing tests.
4. Evidence: which facts were confirmed in the Structure File / PDFs ([D]),
   which stay [I], and the live-check IDs added.
5. Deviations from the prompt and why; anything left for the owner
   (decisions, hardware steps), with the exact question.

---

## 5. Owner actions and decisions

### Before wave 1 (phase 0, owner only; not an agent WP)

- Reserve the GitHub organisation and the repositories `aioloxone` and
  `ha-loxone-miniserver` (fresh repositories, **not** copies of the legacy
  repository), the PyPI
  name `aioloxone` (a real 0.0.1 built by A.1, uploaded by the owner
  through trusted publishing; a pending publisher does not reserve a name),
  and the docs domain if any, on the same day (R6 §8, R8 §5).
- Trademark search (EUIPO TMview "LOX*", classes 9/38/42).
- Private note to the legacy integration's original author (draft in C.10) before anything public.
- Enable branch protection, the DCO app and private vulnerability
  reporting on both repositories (R9 §4.2).
- Clone both empty repositories to `~/github/aioloxone` and
  `~/github/ha-loxone-miniserver`.

### Decisions the prompts depend on

| ID | Decision | Recommended | Needed by |
|---|---|---|---|
| D1 | Go / no-go; Python plan (proposal §10.1/1b) | Python, hybrid H1 (contract first) | all |
| D2 | Minimum HA version | 2026.11.0 | B.1 |
| D3 | GitHub organisation name (placeholder `<org>` in prompts) | **Decided 2026-11-01: `smarthomelabs`** (github.com/smarthomelabs; domains smarthomelabs.be/.eu/.dev/.io/.org to register) | A.1, B.1 |
| D4 | Two repositories vs monorepo | two | A.1, B.1 |
| D5 | Python floor: library 3.13 (ruff py313), integration 3.14 | as stated | A.1 |
| D6 | Runtime dependencies of `aioloxone`: `aiohttp` + `cryptography` only (drop `websockets`, `pycryptodome`) | yes | A.1, A.4 |
| D7 | JWT permission: 2 (web, hours) as today, or 4 (app, weeks) with kill on removal | **Decided 2026-11-01: 4 (app)**, token killed on entry removal, kept across reloads; persistence via `TokenChanged` | A.4, A.7 |
| D8 | Legacy auto-groups `group.loxone_*`: drop and list them in `takeover_review` | drop | C.5 |
| D9 | Integration versioning | SemVer, tag = manifest version | B.1, C.10 |
| D10 | Brand icon: original artwork (no Loxone green, no HA logo) | owner supplies or approves | B.1 |
| D11 | Legacy shims default for taken-over entries | on, one minor release, then deprecation issue | C.6 |
| D12 | Docs host | MkDocs Material on GitHub Pages of the org | C.9 |
| D13 | Device model | one device per control with `via_device_id` (`docs/spec/entities/foundation.md` §1). **I-D1 ruled by the owner 2026-11-05**: a sub-control rides its parent control's device, so a `LightControllerV2` circuit gets no device of its own; child devices are reserved for a part that already has its own legacy device and `docs/spec/entities/storage-layout.md` §2 lists none. Giving a riding part a device of its own is a device **move** — owner decision, live check and tested migration, in that order | B.5 |
| D14 | Secured alarm code format default | `text` (`docs/spec/entities/storage-layout.md` §1) | B.20 |
| D15 | Collaborators (Dave, the legacy integration's original author) and release timing | invite Dave before beta; release after HA 2026.11.1 | A.14, C.10 |
| D16 | Unique ids | the frozen shapes of `docs/spec/entities/storage-layout.md` §3, no serial prefix | B.5 |
| D17 | Value-picker storage | config subentries per link | B.27 |
| D18 | Selective import default | import everything; preview offers exclusion | B.26 |
| D19 | May the loxstudio captures (real frames from the house, private repo) be converted by the A.15 anonymiser into the public corpus? | **Decided 2026-11-01: yes**; the owner reviews the anonymised diff once per batch, `meta.redaction` names the anonymiser version | A.2, A.15 |
| D20 | `appropriate-polling`: B.29 polls `/jdev/sys/info` every 15 min for health sensors, so the rule becomes `done` with a comment instead of R2's `exempt` | accept | B.2, B.29 |

---

## 6. What the proposal contains that is not a WP here

- Phase 0 itself (names, trademark search, GitHub settings): owner actions above.
- The Go kill gate (proposal §1, R3c §5): only relevant if D1 picks Go.
- Writing the agent files (`AGENTS.md`, skills, hooks): a parallel workstream; A.1/B.1 only install them.
- Post-1.0 features (proposal §5.2) beyond the library hooks: LTS
  statistics backfill in the integration (A.13 provides the API),
  daytimer calendar, central objects as groups, SpotPrice/PV forecast,
  Wallbox2 control, `checkuservisupwd` per-entry codes, control history,
  niche control types, Audioserver control/metadata (phase 2), the
  `loxone2mqtt` and Matter adapters, HA core submission.
- Adoption of the conformance corpus by loxstudio (Go) and the migration
  of loxone-mcp to `aioloxone`: other repositories.
- The six-month security-fix period and archival of the legacy bridge repository after 1.0.
