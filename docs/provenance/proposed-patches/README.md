# Proposed patches (owner-only files, authored on a WP branch)

Patches here change files an agent may not edit (AGENTS.md: `.github/`,
`pyproject.toml`, `uv.lock`, `requirements/`, `AGENTS.md`, `.claude/`,
`opencode.json`, `scripts/guard/`, the protected list in
`scripts/guard/guard_paths.sh`). They are **unapplied** as committed: the
owner applies them, and the WP report is the evidence behind each one.

## Apply order

`I.2-*` is one switch-over (WP-I.2, `docs/rework/reports/WP-I.2.md` §3) and
`I.3-*` sits on top of it. The one sequence that never conflicts:

```bash
git apply docs/provenance/proposed-patches/I.2-imports.patch          # 1 - tests only
git apply docs/provenance/proposed-patches/I.2-uv-lock-switch.patch   # 2 - pyproject.toml, uv.lock, requirements/ha-min.txt
git apply docs/provenance/proposed-patches/I.2-ci-matrix.patch        # 3 - .github/workflows/ci.yaml
git apply docs/provenance/proposed-patches/I.2-agents-md.patch        # 4 - AGENTS.md (+ generated agent files)
git apply docs/provenance/proposed-patches/I.3-ci-beta-newer-than-latest.patch  # 5 - .github/workflows/ci.yaml, after I.2-ci-matrix
```

1+2 must land in one commit (either alone leaves the tree red) and 5 needs the
branch commit that adds `scripts/beta_pair.py` - the `beta` row calls it.
Applied in another order, `git apply` fails on context, which is the point:
the order is recorded here so a half-applied switch-over cannot pass as
complete.

The `I.6-*` pair is a release landing rather than a chain: main must not be
pushed with I.6 until aioloxone `v0.2.0` is tagged and both are applied, because
every CI job loads `tests/conftest.py`, which imports `MiniserverClient` from
the `aioloxone` root - a 0.2.0 name the `v0.1.0` checkout does not have.

## sha256

`git apply` checks content but not which file was handed to it, so the
fingerprints are recorded here (recompute with
`shasum -a 256 docs/provenance/proposed-patches/*.patch` after any re-cut; a
re-cut patch must also re-measure the verification its header claims).

| patch | base | apply after | sha256 |
|---|---|---|---|
| `I.2-imports.patch` | `main@a103802`, re-cut on `wp/I.2-pytest-homeassistant@19cbb4d` | - (first) | `3bae551e123b414216f320e12f9628a70164a1ee95ca017896155d84dbc476f5` |
| `I.2-uv-lock-switch.patch` | same | `I.2-imports` | `78ead38b6319254b3b3cc8b7e204e14ce19c04706915bc991ee0c7716509ebc6` |
| `I.2-ci-matrix.patch` | same | `I.2-uv-lock-switch` | `dd5912cad0823f0a75136a6dd112378e0809dd30c5f7ecdfacdf268072642ede` |
| `I.2-agents-md.patch` | same | `I.2-ci-matrix` | `6661258cd7215e4f279b4d46fdb21c9807fa3fc5331b80f5fede8caaafba3013` |
| `I.3-ci-beta-newer-than-latest.patch` | the I.2-applied tree (`ci.yaml` = `main@19cbb4d` + `I.2-imports` + `I.2-uv-lock-switch` + `I.2-ci-matrix`, each applied with `git apply` and no other edit) | `I.2-ci-matrix` | `2fb6fd35d49a160c8ccff590e04e7e5067e8acbae917520cf1b8f3adac58239a` |
| `B.9-aioloxone-automatic-modes-read-auto.patch` | **library** `aioloxone` `main@4c2478b` (apply in `~/github/aioloxone`, not here) | - (independent) | `47390ab9453b38fca6f7d31ba657d3d01311aec1db58a791d926466289659455` |
| `P.21-core-checks.patch` | `main@a224590` (`.github/workflows/core-checks.yml` only) | - (independent; needs `scripts/export_core.py` and `scripts/core_test.sh` from WP-P.21) | `8722fcc5b35d7aaeb873257a47b5c065344753c41bcfa9af4c59d7e5d392d569` |
| `I.6-aioloxone-0.2.0-pin.patch` | `wp/I.6-adopt-0.2.0@c68f32a` (the branch's last code commit; `pyproject.toml` there is `main@3c45804`'s) | - (independent: one line of `pyproject.toml`, and no other patch here touches that file) | `f0313d8b4db2977af334e088d435c32e30dcb20ad0e2c18a7f9b12d3e88e2a05` |
| `I.6-ci-aioloxone-ref-0.2.0.patch` | `wp/I.6-adopt-0.2.0` (`ci.yaml` there is `main@3c45804`'s) | `I.6-aioloxone-0.2.0-pin.patch`, both in the landing that pushes I.6 to main, once aioloxone `v0.2.0` is tagged | `4106f3a9af3837d5e7a89ee6dea4488b5c7bceaf0f6b0578ae666b3f671031eb` |
| `REL-030-changelog-0.3.0.patch` | `wp/REL-030` (CHANGELOG.md blob `f274241`, unchanged since `a0a6e8f`; re-cut in round 1 after review WP-REL-r1) | - (independent; the owner commits it with `ALLOW_PROTECTED_EDIT=1`, see `docs/rework/reports/WP-REL.md`) | `8327f2999f970a7351ba2240d6c4c5a6ea2e1ef8a3313d19265f6534efde71e4` |

The four `I.2-*` shas are the ones `docs/rework/reports/WP-I.2.md` §0.1
records for the final-release re-cut; `I.3-ci-beta-newer-than-latest.patch`
is WP-I.3's fix of finding 8 in that report (§8). `docs/development.md`
"Test toolchain" and "CI matrix" say which sentences describe the tree before
the apply and which after.

`B.9-aioloxone-automatic-modes-read-auto.patch` is a **library** change, not an
owner-only file of this repository: WP-B.9 may not edit `aioloxone`, so the
alignment of `OperatingMode.climate_mode` and `IRoomController.MODE_TO_CLIMATE`
with `climate.md` §1.1/§2 (every automatic code reads `auto`) is proposed here;
its header and `docs/rework/reports/WP-B.9.md` carry the why.
