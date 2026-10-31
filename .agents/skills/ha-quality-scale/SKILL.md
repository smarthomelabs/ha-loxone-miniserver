---
name: ha-quality-scale
description: "Verifies one Integration Quality Scale rule (or a whole tier) for the custom integration custom_components/loxone_miniserver and keeps quality_scale.yaml honest, with per-tier checklists for all 54 rules (Bronze 20, Silver 10, Gold 21, Platinum 3) and the custom-integration substitutes for checks only core runs. Use when asked whether a rule or tier is met, when quality_scale.yaml changes, or when a diff touches flows, entities, devices, diagnostics, repairs, services, translations, docs or typing."
license: Apache-2.0
metadata:
  version: "1"
  owner: ha-loxone-miniserver maintainers
  upstream: "home-assistant/core@e352a161d42f8c5eaddba73610763d049fe2e6fb .claude/skills/ha-quality-scale-verify (Apache-2.0)"
---

# Verify a quality-scale rule

Target tier: **Platinum**. Verify **one rule at a time**. For a full tier, verify each of its rules
separately, in parallel subagents when your tool supports them (one rule per subagent, read-only).

## Why this differs from core

- The loader forces `"custom"` for every custom integration, whatever `manifest.json` says. A tier here
  is a self-assessment until the integration is in core (R7 §1).
- **hassfest skips `quality_scale.yaml` for custom integrations** (`validate_iqs_file` returns early when
  `not integration.core`), so none of its rule validators run in our CI.
- The core pylint plugin (`pylint-home-assistant`) targets core's layout and is not on PyPI.
- Therefore the proof is: `tests/test_quality_scale.py` (re-implemented checks, see
  [reference/custom-substitutes.md](reference/custom-substitutes.md)) plus the measured commands below.
  Reading the code is not enough when a rule has a threshold or a test.

## 1. Read the rule

Fetch the current text from `https://contributors.home-assistant.io/core/quality-scale/<rule-id>/`
(source repo `home-assistant/contributors.home-assistant.io`, `docs/core/quality-scale/`). The wording
matters: `test-coverage` is "above 95 % for **every** module", not the average. Note the tier, the
required pattern and the exemption criteria. If the page cannot be reached, use the checklist entry in
the tier file and mark the rule's verdict "checked against cached text".

## 2. Inspect the current tree

Verify the working tree (or PR head), not the base branch:

- `custom_components/loxone_miniserver/manifest.json`, `quality_scale.yaml` (every rule is `done`,
  `todo`, or `exempt` with a `comment`).
- The modules and `tests/` the rule touches; `docs/integration.md` for `docs-*` rules;
  `brand/` for `brands`.
- The pinned library: `aioloxone==x.y.z` in `manifest.json`, `https://pypi.org/pypi/aioloxone/json`.

## 3. Which rules to verify

| Change | Verify |
|---|---|
| Tier claim changes | every rule from Bronze to the target tier, from scratch; ignore existing marks |
| A status flips in `quality_scale.yaml` | every flipped rule, both directions |
| Code change only | the rules the diff implicates (flows, entities, devices, services, diagnostics, translations, typing, docs); the bar is no regression |
| One requested rule | that rule |

## 4. How to prove

Run in the project venv with the pinned versions (`uv sync --frozen`). A missing dependency is an
environment gap, not a rule failure.

```bash
uv run pytest tests/test_quality_scale.py -q          # custom substitutes for hassfest/pylint
uv run pytest --cov=custom_components/loxone_miniserver --cov-report=json:coverage.json -q
uv run mypy                                            # strict, both packages wired in pyproject.toml
uv run prek run --all-files
```

- **test-coverage**: per module, strictly above 95 %; report each module at or below 95 % with exact
  covered/total and the missing lines. `config_flow.py` and `diagnostics.py` must be 100 %.
- **config-flow-test-coverage**: 100 % of `config_flow.py` **and** every error path recovers in the same
  test to `CREATE_ENTRY` (user, dhcp, takeover) or `ABORT` with `reauth_successful` /
  `reconfigure_successful`, plus a duplicate-entry abort and the asserted unique id. Line coverage
  without these scenarios fails the rule.
- **strict-typing**: `uv run mypy` clean with `strict = true`, and `aioloxone` ships `py.typed`.
- **hassfest / HACS**: the CI jobs `hassfest` and `hacs` (manifest, translations, services, icons).
- **docs-\***: the section exists in `docs/integration.md` (template order in
  [reference/gold.md](reference/gold.md)); `tests/test_quality_scale.py::test_docs_sections` pins the
  headings.
- **brands**: `brand/icon.png` exists and is 256 × 256 PNG (`test_brand_icon`).
- Everything else: read the code against the rule text and say it is a judgment.

Rules are cumulative and enforced at their own tier. A `done` whose check fails is a finding; so is an
`exempt` comment that hides an implementation gap.

## 5. Report

For each rule with an issue: rule id, problem (non-compliant / over-claimed `done` / invalid `exempt`),
evidence (measured number, test node, `file:line`), fix. For each rule you could not check: **unverified**
and what is needed. List the commands you ran. If everything checked passes, say so in one line.
Update `quality_scale.yaml` only to match measured reality, never to make a claim pass.

## Checklists

- [reference/bronze.md](reference/bronze.md) (20 rules)
- [reference/silver.md](reference/silver.md) (10 rules)
- [reference/gold.md](reference/gold.md) (21 rules)
- [reference/platinum.md](reference/platinum.md) (3 rules)
- [reference/custom-substitutes.md](reference/custom-substitutes.md): the tests in
  `tests/test_quality_scale.py` and the coverage gate

---
Adapted from Home Assistant core `.claude/skills/ha-quality-scale-verify` (commit e352a161), Apache License 2.0; changes: paths, custom-integration substitutes, Loxone rules.
