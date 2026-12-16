# WP P.23c — Home Assistant core PR 1 polish

Base `24211eb` on `wp/P.23c-core-polish`. Brief `wt/opencode/P.23c-codex-prompt.md`.

## Step 1 — Export prose

Rewrote the comments and docstrings for PR 1 in the component source and
core-layout tests. The setup and config-flow module docstrings now describe
their own responsibilities. The entity description and recorder comments
describe their fields without referring to later export rows. Shortened the
exported quality-scale reasons and regenerated the custom integration.

The executable syntax trees match the baseline in all 20 Python source
files. The exported syntax trees also match after accounting for the
exporter's removal of four imports previously kept by prose references.
Those are `DialTarget` and `HttpApi` in config flow, `StructureChanged` in
the entity, and `callback` in platform setup.

All 45 markers embedded in the old docstrings marked prose deleted by
this rewrite. The remaining feature markers are on code or comments.
The hub identity docstring now describes the identity and firmware source.
Readiness minor 4 accepts the existing debug messages for token fallback
and session shutdown.

### PR 1 line counts

Physical counts use `wc -l` semantics. Code lines carry a code token outside
a docstring. Inline comments on code lines are counted separately.

| Export files | Measure | Base | Step 1 |
|---|---|---:|---:|
| Component Python | Physical lines | 2,635 | 1,800 |
| Component Python | Code lines | 1,278 | 1,276 |
| Component Python | Comment and docstring lines | 981 | 164 |
| Component Python | Inline comments | 16 | 16 |
| Test Python | Physical lines | 2,653 | 2,235 |
| Test Python | Code lines | 1,726 | 1,720 |
| Test Python | Comment and docstring lines | 509 | 131 |
| Test Python | Inline comments | 37 | 31 |
| Component JSON and YAML | Physical lines | 195 | 195 |
| Component JSON and YAML | Data lines | 188 | 188 |
| Component JSON and YAML | Comment lines | 4 | 4 |
| **Entire export** | **Physical lines** | **5,483** | **4,230** |

### Step 1 verification

Local pins are Home Assistant and pytest-homeassistant 2026.11.0.
The core-layout suite reported `86 passed, 5 warnings`. The isolated
PR 1 export reported `76 passed, 5 warnings`.

The existing exporter assertion now compares the exported module
docstring with the source docstring and still checks the DHCP cut.
Its focused rerun reported `1 passed, 5 warnings`.

The exporter and smoke-test suite reported `1 failed, 163 passed,
5 warnings` after the assertion update. The subprocess smoke test reached
its fake server and failed with
`PermissionError: [Errno 1] operation not permitted` when binding to
TCP loopback in the sandbox. The core-layout tests above use the in-memory
fake client.

| Frozen check | Output |
|---|---|
| `mypy` | Success: no issues found in 236 source files |
| `ruff check` | All checks passed! |
| `ruff format --check` | 306 files already formatted |
| `scripts/build_custom.py --check` | Custom component is current with the source and overlay |
| `scripts/build_strings.py --check --require-complete` | Generated translations and icons are up to date |
| `scripts/gen_supported.py --check` | docs/supported-controls.md is up to date |
| `scripts/gen_entity_names.py --check` | entity_names.json is up to date |
| `scripts/gen_compat.py --check` | docs/compatibility.md is current |
| `scripts/check-aioloxone-ref.sh` | The resolved library matches its main ref at `4bd565f` |
| Full `pytest -q -p no:cacheprovider` | 67 failed, 1,141 passed, 5 skipped, 1,279 errors |
| `scripts/check_coverage.py` | Fails on the incomplete coverage from the full run |
| `prek run --all-files` | Could not open its cache log in the sandbox. Hook execution did not start. |

The full suite began before the exporter assertion repair. A representative
value-link setup error reproduced the same loopback bind denial as the
subprocess smoke test.

STEP 1 READY: core: rewrite PR 1 comments and docstrings

WP P.23c STATUS: BLOCKED | head 24211eb | Sandbox denies loopback binds and prek log access. Step 1 awaits the integrator's commit.
