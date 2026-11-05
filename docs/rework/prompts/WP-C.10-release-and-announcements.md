# WP-C.10: Beta, 1.0, Marketplace submission, announcements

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
`02-ha-best-practices.md` §6 (distribution). **§5's checklist predates Home
Assistant 2026.11, where HACS became the built-in Marketplace** — where the two
disagree, follow
[`home-assistant.io/integrations/marketplace`](https://www.home-assistant.io/integrations/marketplace/)
and the 2026.11 release notes
[`www.home-assistant.io/blog/2026/11/04/release-202611/`](https://www.home-assistant.io/blog/2026/11/04/release-202611/),
and say which one a checkbox came from.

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
   only for users who opt in, R2 §6). **A custom repository needs a public
   repository on GitHub**: "To add a custom repository, connect GitHub", and the
   connection "can read only the public information available without signing
   in", so a private repository cannot be installed by a beta tester at all —
   check the visibility before naming testers. The Marketplace "creates an
   update entity" per installed repository and "After you update an integration,
   restart Home Assistant to apply the update", so the beta steps say
   *install → restart → take over*, and the tester note names the update entity
   as where the next pre-release appears, the owner's house install order: full HA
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
   same day (C.8; never before), (4) docs deployed, (5) Marketplace catalog
   submission (§6),
   (6) announcements in the §7 order below. Release after HA 2026.11.1
   (D15, R6 §6.6).
6. `marketplace-submission.md` — the catalog submission, replacing the old
   `hacs-default-submission.md`: the `hacs/default` PR is gone with HACS
   itself ("The HACS installer stops at Home Assistant 2026.11, so a separate
   HACS installation is no longer possible on this version"), and the catalog is
   now Home Assistant's own. Keep every R8 §5 checkbox that still means
   something — hassfest green with no ignores, full release (not just a tag),
   `brand/icon.png`, no core domain conflict, valid manifest, not archived,
   OSI licence detected, description/topics/issues enabled, owner submits — and
   add the three the Marketplace docs state as requirements: **"It is a public
   repository on GitHub"**, **"It includes a hacs.json file that describes it"**
   (so `hacs.json` stays: the file is how the Marketplace reads the name, the
   Home Assistant floor and the zip asset — do not delete it because the store
   changed its name), and "It holds an integration, dashboard, theme, or
   template and uses the folder structure required for its content type". Add
   the manifest `categories` row pointing at owner decision **I-D2**
   (`docs/spec/entities/README.md`; the manifest edit is B.30's, not this
   package's) and note that a user can already add the project today with
   **Add from link** in Settings > Marketplace, which is what the beta and the
   meantime both use — "Not every project is in the catalog. To add one that is
   missing, select Add from link and enter its repository URL." Carry R8 §5's
   "review takes months" warning as the reason the guide documents Add from
   link first.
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
   - `09-install-text.md`: the one install blurb every other surface copies —
     `README.md`, `docs/integration.md`, the forum thread and the LoxForum post.
     It says **Settings → Marketplace → search "Loxone"** (or **Add from link**
     with the repository URL while the catalog submission is in review), notes
     that installing lands "straight in its setup flow, without a restart" but
     an **update** still needs one, and never tells anyone to install HACS:
     "The HACS installer stops at Home Assistant 2026.11, so a separate HACS
     installation is no longer possible on this version" [D — HA
     www.home-assistant.io/integrations/marketplace and
     www.home-assistant.io/blog/2026/11/04/release-202611/]. Draft the text here;
     the `README.md` edit itself is a docs-package change, not this file's —
     C.10 hands the text over and names where it goes.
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

Publishing, tagging, pushing, posting, emailing, opening the Marketplace
catalog submission (or the `hacs/default` PR of the pre-2026.11 plan),
contacting the legacy integration's original author, the second-house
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
