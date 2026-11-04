# WP-C.9: Docs site, migration guide, compatibility matrix

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/C.9-docs-site-migration-guide` off `main` |
| Depends on | WP-B.26 (`scripts/gen_supported.py`, `docs/supported-controls.md`), WP-C.3 (takeover behaviour fixed), both merged; reads C.4–C.6 prompts/code for user-facing wording |
| Runs in parallel with | C.7 only (both wave 11b, file-disjoint; C.4–C.6 merged before 11b). This WP owns `docs/`, `mkdocs.yml`, the docs CI job |
| Size | M (≈ 2 days) |
| Owner | decision **D12** (docs host). If unanswered: MkDocs Material on GitHub Pages of the org, built from `docs/` in this repository; say so |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-C.9 -b wp/C.9-docs-site-migration-guide main
cd ~/github/wt/ha-loxone-miniserver-C.9
```

Read first: `AGENTS.md`, `.agents/skills/release/SKILL.md` (voice), and in
this repository: `docs/rework/research/07-platinum-gap-audit.md` §3 (template
order and the `docs-*` rules), §4; `02-ha-best-practices.md` §6
("Documentation site"); `08-domain-switch-workplan.md` §7.3 (migration guide
outline, authoritative); `06-naming-governance-migration.md` §6.3 "User
steps", §6.5, §7 (positioning); the proposal §4 (compatibility matrix), §8
(trademark wording). Do **not** mine another project's README for wording — that
is expression, not facts, and the clean-room rule in WP-R §3 forbids it. Take the
content from this repository instead: the service and event names and what they do
from `docs/spec/entities/services-and-events.md` §1–§2, the feature list from the
platform inventories in `docs/spec/entities/`, the known limitations and
documentation troubleshooting from `LIVE-CHECKS.md`'s results and
`docs/spec/entities/*/Needs evidence` rows, and the migration steps, the
`logger:` keys and the `recorder: exclude: event_types:` advice from
`docs/spec/entities/services-and-events.md` §1, §2 and §5, rewritten for the
new integration, never copied blindly.

## Goal

User documentation that satisfies every Gold `docs-*` rule (R7 §3), is the
`documentation` URL in `manifest.json`, and carries the migration guide that
users follow from a legacy install. A headings test (B.2) keeps
`docs/integration.md` in the template order.

## Inputs
### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/storage-layout.md` §1 — what users actually have installed
  today, which is what the migration guide has to explain.
- `docs/spec/entities/services-and-events.md` §1, §2 and §5 — the names an owner's
  automations use, and what replaces each.
- The inventories in the platform files for the supported-functions page.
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

## Deliverables

1. `mkdocs.yml` (Material theme, no external analytics, search, edit links to
   the repo), `docs/index.md` (tagline "Loxone Miniserver for Home
   Assistant", positioning, the trademark disclaimer from the proposal §8
   verbatim: "Loxone and Miniserver are trademarks of Loxone Electronics
   GmbH. This project is not affiliated with, endorsed by or supported by
   Loxone.").
2. `docs/integration.md` in the R7 §3 order: introduction with loxone.com
   link and use cases (`docs-use-cases`); supported devices (generations
   Gen 1, Gen 2, Go, Compact; firmware tested) and unsupported devices;
   prerequisites as numbered steps (creating the Loxone user, rights; why a
   dedicated user); configuration (every setup field, `docs-installation-parameters`);
   configuration options (`docs-configuration-parameters`) documenting **every
   option key of `storage-layout.md` §1** — the carried
   `generate_lightcontroller_subcontrols`, `generate_scenes`,
   `alarm_code_format`, the new `climate_auto_mode`,
   `climate_override_duration`, `fan_override_duration`, `areas`,
   `legacy_compat`, `excluded` — each with its default and which entries
   may see it; supported functionality per platform (link to the generated
   `supported-controls.md`); actions (each B.28 service with fields,
   `docs-actions`); triggers/conditions (state exempt or event entities, as
   `quality_scale.yaml` says); examples, UI first with YAML collapsed (3–4
   automations: doorbell event → notification, energy dashboard setup from
   Meters, LCV2 mood as scene in Assist, value picker link); data updates
   (push, keepalive 30 s, watchdog 90 s, reconnect backoff, token refresh,
   structure reload; `docs-data-update`); known limitations; troubleshooting
   as symptom → cause → resolution (diagnostics download, debug logging with
   `logger: custom_components.loxone_miniserver` and `aioloxone`, close codes
   4003/4006/4008 explained); removal (`docs-removal-instructions`: what stays
   behind: the Loxone user, the token on the Miniserver until expiry).
3. `docs/compatibility.md`: the matrix Miniserver generation × firmware × HA
   version, each cell `verified` (with the LIVE-CHECKS id and date),
   `reported` (volunteer) or `untested`; generated by `scripts/gen_compat.py`
   from a YAML data file `docs/compat.yaml` that live checks update (owner
   fills real cells; start with the owner's Gen 1 17.2.8.28 row from the
   resolved rows in `LIVE-CHECKS.md`).
4. `docs/migration.md` following R8 §7.3 items 1–9 exactly: before you start
   (backup, HA ≥ floor, which integration you run, **do not uninstall the old
   one yet**); install (Marketplace, or custom repository during the beta);
   take over (card for bridge-1.2.0 users, or Add integration → menu; once per
   Miniserver); what stays; what you must update (the `takeover_review`
   repair; `loxone.*` services, events, `integration_entities('loxone')`,
   YAML sensors, logger keys; the **options** that were carried and the ones
   that were dropped with their consequence (`storage-layout.md` §1); the
   sun-automation select values `Off`/`Auto`/`Shade` → `off`/`auto`/`shade`
   (B.17); room areas versus the `areas` option (`foundation.md` §1.4);
   automations that read per-value `loxone_event` payloads versus the §2
   key list; and the temporary `legacy_compat` switch from C.6 with its end
   — one Home Assistant minor release after the takeover, the single rule
   of `services-and-events.md` §2, no day count); watch, then remove old
   entry, then uninstall;
   roll back; troubleshooting (copied projects / duplicate uuid issue,
   Miniserver replaced → reconfigure, smartmacherei refusal, "Integration
   loxone not found": what **not** to click, R8 §7.2 R2); credits for the legacy
   project and its original author, with the wording taken from `NOTICE` (the only
   place those names belong). Screenshot placeholders as
   `![…](img/migration-<step>.png)` with a `docs/img/README.md` listing each
   screenshot the owner must take on a test HA after 2026.11.1 (R6 §6.6).
5. `docs/supported-controls.md` stays generated by B.26; link it from the nav.
6. `docs/contributing.md` (setup, `prek`, real-`hass` tests, live-check
   process, DCO, AI policy pointer) and `docs/protocol.md` (short, links to
   `aioloxone` docs).
7. CI job `docs` in `.github/workflows/ci.yml`: `mkdocs build --strict`; and a
   `pages.yml` workflow (build + deploy on release; no deploy from branches).
   Docs dependencies in a `docs` dependency group in `pyproject.toml`
   (`mkdocs-material` only; ask nothing else).
8. `manifest.json` `documentation` points to the site URL (D12; placeholder
   with `<org>` if D3 is open).

## Semantics and evidence

Docs make no protocol claims beyond what the code and `LIVE-CHECKS.md` say.
Every "verified" statement links its LIVE-CHECKS id; anything inferred is
written as "not yet verified on hardware".

## Tests

- B.2's headings test passes for `docs/integration.md` (if the test is not
  strict about order yet, make it so here).
- `tests/test_docs.py`: every service in `services.yaml` appears in
  `integration.md` with all its fields; every option key in the options flow
  is documented, and the documented option keys equal the key list of
  `storage-layout.md` §1; `compat.yaml` renders and every `verified` cell cites an
  existing LIVE-CHECKS id; `gen_compat.py --check` is clean; the migration
  guide mentions every legacy pattern C.5 scans for (import the pattern list).
- `mkdocs build --strict` runs in the test suite only if `mkdocs` is
  installed (skip with a reason otherwise; CI installs it).
- **Non-vacuity proof:** remove one service field from the docs, one option,
  and one scanner pattern from the guide; each fails a named test.

## Documentation

This WP is documentation; also add a CHANGELOG line and an ADR
`docs/decisions/C.9-docs-host.md` with D12.

## Out of scope

Screenshots (owner), translations of the docs (English only for 1.0), the
release notes and announcements (C.10), the legacy bridge’s readme banner (C.8).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- No push, tag, PR, Pages deploy or posting. No live Miniserver or owner HA.
- No Loxone logo or green, no HA logo; never "official" or "certified"
  (proposal §8).
- Commits `docs: …`, `ci(docs): …`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen --group docs
uv run --frozen mkdocs build --strict
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/gen_compat.py --check
uv run --frozen python scripts/check_coverage.py
```

## Report

README §4.8, plus: the docs-* rule → section map, the screenshot list for
the owner, D12 as used, and every statement you had to soften to "not yet
verified".
