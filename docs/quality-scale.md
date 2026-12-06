# The quality-scale self-check

Target tier: **Platinum**. For a custom integration that is a
self-assessment: the loader forces the tier to `custom` whatever the
manifest says, and **hassfest skips `quality_scale.yaml` for non-core
integrations** (`validate_iqs_file` returns early, [O] core code,
`script/hassfest/quality_scale.py`, R7 §1). The core pylint plugin
(`pylint-home-assistant`) targets core's repository layout and is not on
PyPI [D] its README. So Home Assistant's own checks never run here, and this
repository rebuilds them (research R7 §7.3).

## The parts

| Piece | What it is |
|---|---|
| `custom_components/loxone_miniserver/quality_scale.yaml` | The claim: all 54 rules, `done` / `todo` / `exempt` (+ `comment`), in core's scaffold format. Ready for a future core PR. |
| `tests/test_quality_scale.py` | The checks, gated on the rule's status (see below). Pure file/AST except the flow-manager test, so the fast `prek` subset runs them on every commit. |
| `tests/quality_scale/checks.py` | One function per rule, each returning problem lines (the hassfest/pylint substitutes themselves). |
| `tests/quality_scale/ast_helpers.py`, `rulefile.py` | Source-tree parsing and rule-file/JSON readers. |
| `tests/quality_scale/tiers.json` | The 54 rule ids with tier, vendored from `developers.home-assistant` @ `50b5188`; refresh when HA adds a rule (compare against core `script/hassfest/quality_scale.py::ALL_RULES`). |
| `tests/quality_scale/mdi_icons.txt` | Vendored Material Design Icons names (`@mdi/svg` 7.4.47 `meta.json`); refresh with each MDI major. Icons not in this list render as blanks (the fork shipped two, R7 §8.2). |
| `tests/quality_scale/ownership.json` | Which WP flips which rule — drives the skip reasons and the table below; rules without a gated check carry their `evidence` test node ids there. |
| `tests/quality_scale/test_selftest.py` | Proves every check on small synthetic defective trees, so a check is known to bite before any rule flips. |
| `scripts/check_coverage.py` | The coverage gate (below), run by the CI coverage job. |

## How the gating works

A check for a `todo` rule is skipped with the owning WP named
(`rule parallel-updates is todo, owned by WP-B.5`); a check for a `done`
rule is enforced and a red run blocks the flip. The suite therefore lands
once and tightens itself as WPs flip their rules.

**A rule may be `done` only while something enforces it** — and enforcement
comes in two kinds (WP-F.4, I-12):

1. a **gated check**: `tests/test_quality_scale.py` references the rule in a
   `require(...)`/`_skip_while_todo(...)` call, or the rule is a coverage rule
   (`scripts/check_coverage.py`) or a `docs-*` rule (the docs-section check);
2. **named evidence**: not every rule has a check that can be written as an
   AST or file rule (`log-when-unavailable`, `devices`, `repair-issues`, …).
   Those 15 `ownership.json` rows carry `"evidence": []`; the WP flipping the
   rule fills it with the node ids (`tests/<file>.py::<test>`) of the tests
   that prove the rule.

`test_every_done_rule_is_enforced` fails any `done` rule with neither — a
silent gap is now a red suite. A platform WP flips nothing; it must keep
every `done` check green.

To flip a rule `todo -> done`:

1. Read the rule text at `contributors.home-assistant.io/core/quality-scale/<id>/`
   and the tier checklist in the `ha-quality-scale` skill.
2. Run `uv run pytest tests/test_quality_scale.py -q` (no skips for your
   rule, no failures) and `uv run pytest` plus `uv run python
   scripts/check_coverage.py` if the rule is coverage-related.
3. For `docs-*` rules also drop the `TODO` marker from the section — the
   check fails while a done rule's section still carries one.
4. If the rule has no gated check (its `ownership.json` row says
   `"evidence": []` — today `action-exceptions`, `discovery-update-info`,
   `dynamic-devices`, `entity-category`, `entity-device-class`,
   `entity-disabled-by-default`, `reauthentication-flow`, `repair-issues`,
   `stale-devices`, `test-before-configure`), fill
   `evidence` with the `tests/<file>.py::<test>` ids that prove it — the
   enforcement test fails a `done` rule whose list is empty or names a test
   that does not exist. (WP-B.3 flips `async-dependency` and
   `log-when-unavailable` this way, WP-B.5 `devices`, `entity-event-setup`
   and `entity-unavailable`.)
5. Flip the one line in `quality_scale.yaml` (for `appropriate-polling`,
   list the allowed polling modules in the rule's `comment`), commit with
   the evidence in the body. Never lower a status without the owner.

## The coverage gate

`scripts/check_coverage.py` reads `coverage.json` (the pytest addopts write
it) and enforces R7 §5.1 exactly:

* **every module strictly above 95.0 %** — per module, not the average, and
  not rounded — fails only while `test-coverage` is `done` (WP-B.30 flips
  it); until then the table prints and the exit code stays 0.
* **100 % files**: `config_flow.py`, `options_flow.py`, `subentry_flow.py`,
  their core-bound copies `_core/config_flow.py` and `_core/options_flow.py`
  (WP-P.20) and `compat/takeover/flow.py` (owned by
  `config-flow-test-coverage`, WP-B.4) and
  `diagnostics.py` (owned by `diagnostics`, WP-B.29) — enforced as soon as
  the file exists in the report *and* its rule is done.
* an empty report always fails: the suite never imported the package.

CI runs it in the test job after pytest (`coverage-gate` step). Locally:
`uv run pytest && uv run python scripts/check_coverage.py`; `--report`
prints the table without failing.

## Real core validators, on demand

`.github/workflows/core-checks.yml` (manual `workflow_dispatch` only,
advisory) copies the integration into a core checkout and runs the real
`script.hassfest` plus pylint with the core plugin — R7 §7.3's optional
job. Run it before a core submission, not per push; it is allowed to go red
when core moves.

## Known limits

* The options-flow field check runs in WP-B.4's own tests (its flow manager
  needs a loaded entry); the pytest check covers the config flow, and the
  CI `translations` job cross-checks the strings side.
* Finer docs completeness (`docs-actions` field tables, generated
  `docs-supported-functions`) needs `services.yaml` and the registry
  table; those checks arrive with WP-B.28/B.26/C.9 — the heading/TODO check
  here is the floor.
* The `ha-quality-scale` skill names the vendored lists
  `tests/fixtures/quality_scale/…`; this package ships them at
  `tests/quality_scale/` (the WP-B.2 package path). The skill text is the
  one thing that must catch up.

## Ownership (who flips each rule to `done`)

| Rule | Tier | Flipped by | Notes |
|---|---|---|---|
| `action-setup` | Bronze | WP-B.28 | services in async_setup, never removed |
| `appropriate-polling` | Bronze | WP-B.29 | push for all control state; /jdev/sys/info health sensors poll at a documented interval (decision D20) |
| `brands` | Bronze | WP-B.2 (done here) | placeholder art from WP-B.1; owner art (D10) before release |
| `common-modules` | Bronze | WP-B.5 | entity.py, runtime.py |
| `config-flow-test-coverage` | Bronze | WP-B.4 | 100 %, every error recovers |
| `config-flow` | Bronze | WP-B.4 | including data_description |
| `dependency-transparency` | Bronze | WP-C.10 | aioloxone on PyPI via trusted publishing, tag = version, exact pin |
| `docs-actions` | Bronze | WP-C.9 |  |
| `docs-triggers` | Bronze | exempt (WP-B.2) | event entities only |
| `docs-conditions` | Bronze | exempt (WP-B.2) | no conditions |
| `docs-high-level-description` | Bronze | WP-C.9 |  |
| `docs-installation-instructions` | Bronze | WP-C.9 |  |
| `docs-removal-instructions` | Bronze | WP-C.9 |  |
| `entity-event-setup` | Bronze | WP-B.5 |  |
| `entity-unique-id` | Bronze | WP-B.5 | verbatim fork formats (D16) |
| `has-entity-name` | Bronze | WP-B.5 |  |
| `runtime-data` | Bronze | WP-B.3 |  |
| `test-before-configure` | Bronze | WP-B.4 |  |
| `test-before-setup` | Bronze | WP-B.3 |  |
| `unique-config-entry` | Bronze | WP-B.4 | abort without a serial |
| `action-exceptions` | Silver | WP-B.28 | command decorator from WP-B.5 plus service handlers |
| `config-entry-unloading` | Silver | WP-B.3 |  |
| `docs-configuration-parameters` | Silver | WP-C.9 |  |
| `docs-installation-parameters` | Silver | WP-C.9 |  |
| `entity-unavailable` | Silver | WP-B.5 |  |
| `integration-owner` | Silver | WP-B.2 (done here) | codeowners from WP-B.1 |
| `log-when-unavailable` | Silver | WP-B.3 | info once on loss, once on recovery |
| `parallel-updates` | Silver | WP-B.5 | stubs define it; platform WPs keep it |
| `reauthentication-flow` | Silver | WP-B.4 |  |
| `test-coverage` | Silver | WP-B.30 | every module above 95 % |
| `devices` | Gold | WP-B.5 | hub device from WP-B.3 plus control devices |
| `diagnostics` | Gold | WP-B.29 | entry and device, redaction tests |
| `discovery-update-info` | Gold | WP-B.4 | host update on discovery |
| `discovery` | Gold | WP-B.4 | DHCP 504F94* |
| `docs-data-update` | Gold | WP-C.9 |  |
| `docs-examples` | Gold | WP-C.9 |  |
| `docs-known-limitations` | Gold | WP-C.9 |  |
| `docs-supported-devices` | Gold | WP-C.9 | with the compatibility matrix |
| `docs-supported-functions` | Gold | WP-C.9 | generated by WP-B.26 |
| `docs-troubleshooting` | Gold | WP-C.9 |  |
| `docs-use-cases` | Gold | WP-C.9 |  |
| `dynamic-devices` | Gold | WP-B.25 | structure-change pass: added/removed/changed, area follow |
| `entity-category` | Gold | WP-B.30 | after all platforms |
| `entity-device-class` | Gold | WP-B.30 |  |
| `entity-disabled-by-default` | Gold | WP-B.30 |  |
| `entity-translations` | Gold | WP-B.30 |  |
| `exception-translations` | Gold | WP-B.30 | check is live from WP-B.2 once flipped |
| `icon-translations` | Gold | WP-B.30 |  |
| `reconfiguration-flow` | Gold | WP-B.4 |  |
| `repair-issues` | Gold | WP-B.29 | config_entry_id= on every issue |
| `stale-devices` | Gold | WP-B.25 | uuid sweep over the whole file, share guard, takeover skip |
| `async-dependency` | Platinum | WP-B.3 |  |
| `inject-websession` | Platinum | WP-B.3 | HA session for HTTP and websocket |
| `strict-typing` | Platinum | WP-B.30 | mypy strict in CI, aioloxone ships py.typed |

A platform WP may flip none of these; it must keep every `done` check
green.
