# WP-C.10: Beta, 1.0, `hacs/default`, announcements

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (files under `docs/release/`); reads `aioloxone` and the legacy integration's public pages |
| Branch | `wp/C.10-release-and-announcements` off `main` |
| Depends on | WP-C.7, C.8, C.9, A.16 merged; B.30 green |
| Runs in parallel with | none (wave 12b, after C.8 merged in 12a; nothing else edits `docs/release/`) |
| Size | M (≈ 1.5 days of agent work; the owner executes over 2+ weeks) |
| Owner | **executes every publishing step**; hardware (beta soak on the owner's house and the second beta house); decision **D15** (release timing, collaborators); D9 (versioning) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-C.10 -b wp/C.10-release-and-announcements main
cd ~/github/wt/ha-loxone-miniserver-C.10
```

Read first: `AGENTS.md`, `.agents/skills/release/SKILL.md`; **in this
repository**: `docs/rework/00-rework-proposal.md` §6 (phase 5 exit: two
weeks without regressions on both houses), §7 (communication order,
sunset), §8 (trademark wording);
`docs/rework/research/06-naming-governance-migration.md` §5.2 (releases),
§6.3 phases 1–3, §6.6, §7 (order and positioning); `08-domain-switch-workplan.md`
§5 (Marketplace, `hacs/default` checklist, PyPI), §7.1 steps 12–13, §7.2;
`02-ha-best-practices.md` §6 (distribution).

## Goal

The agent prepares, the owner executes. Produce runbooks with exact
commands and checkboxes, and every text the owner will send, so the release
from beta to 1.0 and the announcements happen in the right order without
improvisation. Nothing is published, tagged, pushed, posted or emailed by the
agent.

## Deliverables (all under `docs/release/` unless stated)

1. `runbook-aioloxone.md`: version bump points (`pyproject.toml`),
   CHANGELOG section, `uv build`, `uvx twine check dist/*`, GitHub release
   (full release, not just a tag) which triggers the trusted-publishing
   workflow from A.1 (`pypa/gh-action-pypi-publish`, `id-token: write`,
   environment `pypi` with required reviewers), verifying the PyPI page and
   attestations, then bumping the integration's `manifest.json`
   `requirements` to `aioloxone==x.y.z` and removing the
   `[tool.uv.sources]` path override for the release branch. 0.x pre-releases
   for the beta; 1.0.0 with the integration 1.0.
2. `runbook-integration-beta.md`: version `1.0.0b1` (SemVer per D9; tag =
   manifest version), GitHub **pre-release** with `zip_release` asset per
   `hacs.json`, install as a custom repository in the Marketplace (pre-releases
   only for users who opt in, R2 §6), the owner's house install order: full HA
   backup → install → take over (never uninstall the old one first, R8 §7.2
   R2) → watch.
3. `takeover-dry-run.md` (extend C.7's page if it exists): run
   `scripts/takeover_dry_run.py` on a **copy** of the owner's `.storage` in a
   throwaway HA container or temp dir, never the house HA, with
   the redacted house structure file from A.15; what to look for in the
   report (collisions, not continued, scanner findings, unit/state-class
   drift).
4. `soak-checklist.md`: two weeks on the owner's house and on the second
   beta house's (Audioserver) setup: daily checks (reconnects in the log, entities
   `unknown` after restarts, energy statistics continuity, token refreshes,
   event slots, CPU/RAM of HA), the planned disruptions (HA restart ×20,
   Miniserver reboot ×5 with the owner's explicit go, R3c §5 item 5), the
   live checks from `LIVE-CHECKS.md` (both repos) that must be closed before
   1.0, with their IDs — **`LC-I.F7-2` and `LC-I.F7-3` are 1.0 blockers** —
   and the exit criterion "no regressions for 14 days on both houses".
5. `runbook-1.0.md`: before the release commit, flip the quality scale:
   set `"quality_scale": "platinum"` in `manifest.json` (and
   `quality_scale.yaml` to match) — only once the **full B.2 quality-scale
   suite passes** on the release commit; this is the package that adds the
   key, not B.30. Release day order: (1) `aioloxone` 1.0.0 published,
   (2) integration 1.0.0 full release, (3) the legacy bridge 1.2.0 tagged the
   same day (C.8; never before), (4) docs deployed, (5) `hacs/default` PR,
   (6) announcements in the §7 order below. Release after HA 2026.11.1
   (D15, R6 §6.6).
6. `hacs-default-submission.md`: the R8 §5 checklist with a checkbox each
   (HACS action and hassfest green with no ignores, full release, `brand/icon.png`,
   no core domain conflict, valid manifest, `hacs.json` name, not archived,
   owner submits, OSI licence detected, description/topics/issues enabled,
   **PR from the owner's personal account, not the org** so it is
    editable, no `country`),
   the exact PR body draft, and a note that review takes months, so the
   guide documents the custom-repository path meanwhile.
7. Texts (`texts/`), each ready to paste, in the project voice, with the
   trademark disclaimer where public:
   - `01-author-private-note.md` (first, before anything public; R6 §7.1:
     addressed to the legacy integration's original author — **name no
     person anywhere in these files** (owner decision O4): neutral wording,
     names live only in the private thread the owner keeps; explain the
     rework and the name, offer co-maintainership or an advisory role, ask
     about a link from the legacy project's README, credit in NOTICE/README/
     docs, keep the author's existing donation link);
   - `02-second-tester-invite.md` (the second beta house, Audioserver area,
     early tester, D15 — no person named);
   - `03-legacy-readme-banner.md` and `04-legacy-release-note-1.2.0.md`
     (match C.8's wording);
   - `05-release-notes-template.md` with a "Breaking / Migration" section;
   - `06-ha-forum-thread.md` (Custom Integrations category; what's new,
     migration steps, links; short pointer text for existing threads about
     the legacy integration, no hijacking);
   - `07-loxforum-post.de.md` (German) and a request text for the LoxWiki
     maintainers (ask, don't edit, R6 §7.5);
   - `08-loxone-courtesy-note.md` (optional, no endorsement request).
   Positioning from R6 §7, names per proposal §8 ("Loxone Miniserver",
   `aioloxone`, tagline "Loxone Miniserver for Home Assistant").
8. `sunset-legacy.md`: six months of security fixes for the legacy
   integration, then archive with a pointer README; do not delete; do not
   create a new legacy-named repository in the same account later (R8 §5).
9. `scripts/check_release.py` (or extend the `release` skill's script if it
   exists): checks version consistency (tag/manifest/pyproject/CHANGELOG
   heading), `aioloxone==` pin equals the latest library tag, `hacs.json`
   floor equals D2, `brand/icon.png` size, no `[tool.uv.sources]` path
   override on a release commit. Tested.

## Semantics and evidence

No protocol claims. Every factual claim in the texts (what is verified,
which hardware) must point to `LIVE-CHECKS.md` or the compatibility matrix
(C.9); otherwise phrase it as untested.

## Tests

- `tests/test_release_docs.py`: every runbook step that names a command is
  in a code block; the texts contain the trademark disclaimer where public;
  no text contains "official" or "certified"; `check_release.py` passes on a
  synthetic release commit and fails on each mismatch (non-vacuity: change
  the manifest version, the pin, the hacs floor).

## Documentation

These files are the documentation; add one CHANGELOG line.

## Out of scope

Publishing, tagging, pushing, posting, emailing, opening the `hacs/default`
PR, contacting the legacy integration's original author, the second-house
volunteer or Loxone, touching the owner's HA or Miniserver: all owner
actions.

## Rules

- The agent writes files only. Do not push, tag, publish, open PRs or
  issues, post or send anything. Never contact the live Miniserver or the
  owner's Home Assistant.
- Commits `docs(release): …`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/check_release.py --help
```

## Report

README §4.8, plus: the release-day timeline as a numbered list with who
does each step (always the owner for publishing), the open live checks that
block 1.0, and the decisions (D9, D15) still unanswered.
