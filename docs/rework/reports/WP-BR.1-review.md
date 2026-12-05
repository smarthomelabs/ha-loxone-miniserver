# WP-BR.1 review — brand artwork and documentation style guide

Reviewed: `git log main..HEAD` (builder commits `cde5a4f`, `0402681`) and
`git diff main...HEAD` on `wp/BR.1-brand-style-guide`, against the brief,
`AGENTS.md` and the builder report `WP-BR.1.md`. Owner input in
`../brand-input/` (read only, not modified).

## Verdict

The package does what the brief asks. The artwork is byte-identical. The
test was extended, not loosened, and its non-vacuity was reproduced. The
generator is gone, no protected path was touched, and the README header
follows the guide. Three low-severity defects were fixed in three commits.
Four deliberate deviations were reviewed and kept.

## Evidence per check

1. **Scope and claims.** 19 files changed. All of them are covered by brief
   items 1–7 or are the report. No library, workflow, `pyproject.toml`,
   `uv.lock`, `LICENSE` or `docs/spec` change. The report's claims match the
   diff and the reruns below. One exception: its item 4 cites `[STATUS]`,
   now corrected (finding 1).
2. **Brand files.** `cmp` of all six PNGs against `ha-brand/` and all three
   SVGs against `svg/`: every file reports OK. `file` headers: icon 256×256,
   icon@2x 512×512, logo and dark_logo 743×192, @2x 1485×384. Every value
   fits the `docs/brand.md` table (shortest side 192 ∈ [128, 256], 384 ∈
   [256, 512], landscape). `test_brand_png_sizes` adds the two dark logos to
   the existing loop with the same bounds; nothing removed. Non-vacuity
   reproduced: the `dark_logo.png` IHDR height was patched to 127 with `dd`,
   giving `AssertionError: dark_logo.png shortest side 127 outside [128, 256]`.
   The file was restored from input (`cmp` identical), and the test passed.
   Release zip: `out.zip: 77 entries, 630045 bytes`, all six `brand/*.png`
   present with the input byte sizes. No PNG metadata (tEXt/iTXt/XMP) and
   no private strings in the SVGs.
3. **Generator.** `scripts/make_placeholder_brand.py` is deleted. The only
   references left are the brand.md sentence recording the deletion and three
   archived WP-B.1 prompts and reports (kept as history). The diff touches no
   path in `scripts/guard/protected-paths.txt`.
4. **Style guide vs `STYLE_GUIDE.md`** (`diff` input vs committed), every
   difference:
   - line 6: the example placeholder changed (finding 1, now `[STATE BEFORE]`);
   - lines 12–13: `svg/` → `docs/assets/` (allowed);
   - line 14: `ha-brand/*.png` → `custom_components/loxone_miniserver/brand/*.png`
     (allowed), plus a reword of the Use cell (deviation A);
   - lines 73–74, 76: `[OWNER]/[REPO]` and `[MIN HA VERSION]` filled with
     `smarthomelabs/ha-loxone-miniserver` and `2026.11.0`. The version was
     checked against `hacs.json` `"homeassistant": "2026.11.0"` (allowed);
   - lines 79–87: the private-repo note plus two static badge lines in the
     same colours (allowed; deviation C).
   No rule, palette value or status word changed.
5. **README.** The header, `<picture>`, `<h1>` and description match guide
   §3 character for character. The badge order is version, Home Assistant,
   status, license (§4). Badge values: version `0.1.0-beta.1` from
   `manifest.json`, `2026.11.0+` from `hacs.json`, beta, and Apache-2.0 from
   `LICENSE`. Colours are 177A53, 5B6672, 9A5B0E and 5B6672 on label 1F2D3D.
   The independence line matches §7 verbatim. Every relative link resolves:
   `docs/assets/logo-{light,dark}.svg`, `LIVE-CHECKS.md`, `LICENSE`,
   `CONTRIBUTING.md`, `docs/development.md` and `docs/integration.md`.
   Below the new header, the README diff is empty. The only removed line is
   the old `#` title.
6. **brand.md and CHANGELOG.** Fixed the wording of the green line and the
   unresolved branding line (finding 2). The Rules table and the constraint
   lines are kept. The CHANGELOG has one entry, under `## Unreleased` →
   `### Added` only.
7. **Privacy and commits.** The text diff contains no owner name, address,
   serial, IP, room or `/Users` path. One `~/github/...` path in the report
   was fixed (finding 3). `git log --format=%B main..HEAD` has no
   `Co-Authored-By`, `Assisted-by` or `Signed-off-by`.

## Findings

| # | Severity | Finding | Action |
|---|---|---|---|
| 1 | Low | `docs/style-guide.md` line 6 named `[STATUS]` as the example placeholder. The guide never uses it; only the README sample does. | Fixed `0cc90b2`: `[STATE BEFORE]`, a placeholder the guide's §5 template carries. |
| 2 | Low | `docs/brand.md` stated an "Owner decision: Emerald is the project's own colour" in its own words. It also left "no Loxone branding, no Home Assistant branding" unreconciled with a logo whose text names both. | Fixed `55af872`: both points now cite style guide §1: never recolour the tile to lime green, and both names as plain words only, never either project's logo. No new rule. |
| 3 | Low | The builder report carried a home-directory path (`~/github/wt/BR.1/brand-input/`). | Fixed `f93d8f9`: `../brand-input/`. The floor-row command `~/Library/Caches/...` stays: it is the brief's verbatim command and contains no user name. |

## Deviations reviewed and kept

- **A.** Style guide line 14 Use cell: "Copy into `…/brand/`" became "The PNGs
  Home Assistant loads (Home Assistant 2026.3 and later)". After the
  mandated path change, the old text told the reader to copy a directory into
  itself. The new text is the minimal truthful wording.
- **B.** The README status badge links `LIVE-CHECKS.md`, not the guide's
  `#status`. The README has no Status section, and adding one is outside this
  package. Owner's call: keep it, or point it at a future `## Status`.
- **C.** The static version badge hard-codes `0.1.0-beta.1` in the README
  and the guide's private-repo note. Follow-up for the release process: bump
  it with each release until the repo is public and the dynamic badge
  returns.
- **D.** `docs/style-guide.md` is not in the `mkdocs.yml` nav, like the other
  contributor pages. The archived WP-B.1 reports still name the deleted
  generator.

## Final check results (after the fixes, rerun by the reviewer)

| Command | Last line |
|---|---|
| `uv run --frozen pytest -q -p no:cacheprovider` | `2119 passed, 7 skipped, 7 warnings in 379.04s (0:06:19)` (472 snapshots passed) |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q -p no:cacheprovider` | `2119 passed, 7 skipped, 8 warnings in 371.13s (0:06:11)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `192 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 193 source files` |
| `build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `gen_entity_names.py --check` | `entity_names.json is up to date` |
| `gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `gen_compat.py --check` | `docs/compatibility.md is current` |
| `check_coverage.py` | `Coverage gate passed for 62 modules.` |
| `build_release_zip.py --help`, then a zip into a temp dir | `out.zip: 77 entries, 630045 bytes`, six `brand/*.png` |
| `uv run --frozen prek run --all-files` | 18 hooks Passed, none failed |
| hassfest (local Docker image) | `Validating brand_images... done`, `Invalid integrations: 0` |
| `cmp` of 9 files against `../brand-input/` | all identical |

## README follow-up (owner-approved)

Commit `3bfdd0a`. The header, badges and independence line are
unchanged: lines 1–22 match the previous commit (`diff` empty).

1. **Trademarks.** The bottom section is gone. Its facts now sit in one
   paragraph under the independence line: Loxone and Miniserver are
   trademarks of Loxone Electronics GmbH. The paragraph is two sentences,
   not one. That keeps the old section's "not supported by Loxone" and
   "Open Home Foundation, only to describe compatibility" facts without
   breaking the 20-word limit. Dropping them would have weakened the wording.
2. **Beta notice.** It is now a `> [!NOTE]` of three sentences: the
   consequence first, then backup advice (certainly before a PyLoxone
   takeover), then `LIVE-CHECKS.md`. Two normal paragraphs (trademark,
   intro) separate it from the independence quote.
3. **Intro.** Three sentences from the sample's wording: one Miniserver over
   its websocket, devices and entities that update live, Home Assistant
   2026.11.0 or later, and the `aioloxone` link. The Quality Scale sentence
   is dropped.
4. **Install.** Seven numbered steps for the release zip, one action each,
   with **Settings** > **Devices & services** and **Add integration** as in
   the style guide. The `manifest.json`-at-the-top fact is kept. HACS moves
   to a "When the repository is public" sentence with the same URL and
   category integration.
5. **Coming from PyLoxone?** Three sentences, all from `docs/migration.md`:
   entity ids and history kept (§3), the old entry disabled rather than
   removed and the rollback available until you finish (§3, §5, §6), and a
   link to the guide, which lists the records that cannot move.
6. **Development.** Three short sentences linking `docs/integration.md`,
   `docs/development.md`, `CONTRIBUTING.md`, `LICENSE` and `NOTICE`.
   `docs/development.md` had no MkDocs or Pages text (`grep`). It gains a
   "User documentation site" section with the build command and the Pages
   note.

Checks: `pytest -q -p no:cacheprovider tests/test_bootstrap.py` gave
`10 passed`, and `ruff check` gave `All checks passed!`. `prek run
--all-files` result: all 18 hooks passed. All nine relative README links
resolve (`CONTRIBUTING.md`, `LICENSE`, `LIVE-CHECKS.md`, `NOTICE`,
`docs/assets/logo-{light,dark}.svg`, `docs/development.md`,
`docs/integration.md`, `docs/migration.md`). There are no
"simply/just/easy", exclamation marks or "we". Every new sentence is 20
words or fewer. The only longer sentence is in Credits, which the brief
keeps unchanged.

## Logo v2 (owner-approved)

Commit `0100551`. The owner replaced the light and dark logo pair with one
Emerald logo for both backgrounds. Input: `../brand-input-v2/` (read only).
A `diff` of v1 against v2 came first. The icon PNGs and `svg/icon.svg` are
byte-identical to v1. The logo PNGs and `svg/logo.svg` are new.
`STYLE_GUIDE.md` and `README-sample.md` changed only in the logo lines.

What changed:

1. **Brand.** `logo.png` (743×192) and `logo@2x.png` (1485×384) are byte
   copies of v2. `dark_logo.png` and `dark_logo@2x.png` are deleted.
   `test_brand_png_sizes` lost only the two dark entries. Its docstring now
   says there are no dark variants and names the new proof. Every other
   check is unchanged.
2. **SVG masters.** `docs/assets/logo.svg` was added as a byte copy, and
   `logo-light.svg` and `logo-dark.svg` were deleted. `docs/assets/` now
   holds `icon.svg` and `logo.svg`.
3. **Style guide.** It applies exactly the five v1→v2 hunks: the §1 table
   row, the §1 single-logo rules (four bullets), the §3 header `<img>`, the
   §3 "no `<picture>`" bullet and the §6 screenshot wording. The only
   remaining differences from v2 are the earlier repo-specific ones: the
   line 6 placeholder example `[STATE BEFORE]`; the paths `docs/assets/...`
   and `custom_components/loxone_miniserver/brand/*.png` (with that row's
   Use cell); the filled `smarthomelabs/ha-loxone-miniserver` and
   `2026.11.0`; and the private-repo badge note.
4. **README.** The header `<picture>` became the single
   `<img src="docs/assets/logo.svg" alt="Loxone for Home Assistant" height="72">`.
   Nothing else changed.
5. **brand.md and CHANGELOG.** The file list is down to four PNGs. The
   light and dark paragraph now cites style guide §1: one icon and one logo,
   no dark variant, and no `dark_` files shipped. The Rules table row for
   the optional `dark_` variants is kept as Home Assistant's rule, with
   "not shipped here". The CHANGELOG entry now says "the single logo for
   light and dark" instead of "the light and dark logos".

Non-vacuity: `logo.png` was patched with `dd` to 743×127. The test failed
with `AssertionError: logo.png shortest side 127 outside [128, 256]`. The
file was restored from v2 (`cmp` identical) and the test passed.

Results:

| Check | Result |
|---|---|
| `cmp` against `../brand-input-v2/` | `icon.png`, `icon@2x.png`, `logo.png`, `logo@2x.png`, `icon.svg`, `logo.svg`: all OK |
| `grep -rn "dark_logo\|logo-light\|logo-dark" .` (outside `.git`, `.venv`, `__pycache__`, `htmlcov`, `docs/rework/`) | one hit, `docs/style-guide.md:24`. It is the owner's v2 rule, quoted verbatim: "Do not ship `dark_logo*.png` or `dark_icon*.png`." Expected, and kept. |
| `pytest -q -p no:cacheprovider tests/test_bootstrap.py` | `10 passed` |
| `uv run --frozen pytest -q -p no:cacheprovider` | `2119 passed, 7 skipped, 7 warnings in 377.15s (0:06:17)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen prek run --all-files` | all 18 hooks passed. An earlier run reported the fast pytest hook as Failed although every test passed. The report was being edited during that run; the next two runs on an unchanged tree passed all 18 hooks. |
| release zip into a temp dir, `brand/` entries | `out.zip: 75 entries, 558151 bytes`; `brand/` holds only `icon.png` (7329), `icon@2x.png` (15801), `logo.png` (23990) and `logo@2x.png` (50730) |
