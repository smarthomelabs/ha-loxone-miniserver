# Round I (2026-11-05): Home Assistant 2026.11 (ha-loxone-miniserver)

Home Assistant 2026.11.0 shipped on 2026-11-04. It changes APIs the specs and B/C prompts were
written against (DeviceInfo as a dataclass, climate `native_*`, repairs tied to the config
entry, `step_id` in flows) and adds capabilities they should use (child devices, conditional
form fields, manifest categories, two-way camera audio, Marketplace instead of HACS). The test
plugin `pytest-homeassistant-custom-component` is discontinued in favour of core's
`pytest-homeassistant`, which is also what turns the CI `min` and `beta` rows green.

| Wave | WP | Title | Kind | Depends on | Before B.3? |
|---|---|---|---|---|---|
| 1 | I.1 | Align the specs and the B/C prompts with HA 2026.11 | spec team + prompts | – | **yes** |
| 1 | I.2 | Move the test toolchain to `pytest-homeassistant` | tests + docs + owner patches | `pytest-homeassistant` 2026.11.0 final on PyPI (prepare now, report BLOCKED until it exists) | **yes** |

New owner patches land under `docs/provenance/proposed-patches/` (the 2026-11-04 delivery
ruling); the owner moves each into `owner-patches/` when applying it.

## Owner decisions raised (defaults given in WP-I.1)

- **I-D1 child devices**: **answered by the owner on 2026-11-05 — no.** A part becomes a child
  device only where it already has its own legacy device, and no Loxone part is in that case; a
  `LightControllerV2` circuit and every other sub-control that rode its parent's device keeps
  riding it, which is what the legacy domain produced and what a takeover must not change.
  Extensions and controls stay `via_device` the Miniserver. Child devices cannot be turned back
  into main devices, so giving a riding part a device of its own is a device move needing an
  ADR, a live check and a tested migration. Ruling and evidence:
  `docs/rework/reports/WP-I.1.md` §12 and `docs/spec/entities/foundation.md` §1.2.
- **I-D2 manifest category**: the category a user would look under for a Loxone Miniserver.

## Run prompt (paste into a fresh agent; replace `<ID>`, e.g. `I.1`)

```
You are running work package WP-<ID> of the Loxone Miniserver rework in ~/github/ha-loxone-miniserver.
Read AGENTS.md, then docs/rework/queue/I-QUEUE.md, then docs/rework/prompts/WP-<ID>-*.md, and do
exactly what it says; its out-of-scope list is binding. If its "Depends on" is not met, prepare what
the package allows and report BLOCKED with the branch ready. Use the per-package worktree layout with a
detached aioloxone main worktree beside yours; never work in the shared checkout and never rewrite
pyproject.toml or uv.lock in a commit. Protected files only as patches under
docs/provenance/proposed-patches/; never apply them. Scrub GIT_* before scratch repositories. Never
contact a real Miniserver or Home Assistant, never use mcp__loxone__* tools, no secrets. Commits carry
no AI attribution trailers and no Signed-off-by from you; never push, tag or open PRs; never work around
a guard. Run the package's verification, write docs/rework/reports/WP-<ID>.md (commit it and print it),
and leave the branch for review with docs/rework/queue/REVIEW-template.md.
```
