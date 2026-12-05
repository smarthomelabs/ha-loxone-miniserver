# WP-BR.1 — brand artwork and documentation style guide

Branch `wp/BR.1-brand-style-guide` (from main `2b1f6cf`). Owner artwork from
`../brand-input/`, next to the worktree (read-only input, untouched).

## Items

1. **Brand files.** `custom_components/loxone_miniserver/brand/` now carries
   the six PNGs from `ha-brand/` byte for byte (`cmp` clean, §Verification).
   PNG-header sizes vs the `docs/brand.md` table: `icon.png` 256×256,
   `icon@2x.png` 512×512, `logo.png` 743×192 (shortest 192 ∈ [128, 256],
   landscape), `logo@2x.png` 1485×384 (384 ∈ [256, 512], landscape), and
   `dark_logo.png`/`dark_logo@2x.png` identical dimensions to their light
   counterparts — all satisfy the table. There is no dark icon (the mark
   needs none; style guide §1). `test_brand_png_sizes` now checks the two
   dark logos in the same loop, with the same landscape + shortest-side
   rule (additive, nothing loosened). Release zip: `build_release_zip.py`
   walks the integration dir with `rglob`, so all six ship — the built zip
   lists `brand/dark_logo.png` … `brand/logo@2x.png` with the input byte
   sizes. hassfest ran locally in Docker
   (`docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest`):
   `Validating brand_images... done`, `Invalid integrations: 0`.
2. **Placeholder generator.** `scripts/make_placeholder_brand.py` deleted.
   Live references removed: the command line in `docs/development.md` and
   the whole reference section in `docs/brand.md` (rewritten, item 5).
   `scripts/guard/protected-paths.txt`, prek config, scripts and tests never
   referenced it. *Deliberate leftovers:* `docs/rework/prompts/WP-B.1-repo-bootstrap.md`,
   `docs/rework/reports/WP-B.1.md` and `docs/rework/reports/REVIEW-B.1.md`
   mention it as the historical record of WP-B.1; editing those would falsify
   archived reports, so they stand. No protected path references the
   generator, so no owner patch is needed.
3. **SVG masters.** `icon.svg`, `logo-light.svg`, `logo-dark.svg` copied
   byte for byte to `docs/assets/` (`cmp` clean). Light and dark logo SVGs
   differ from char 459 (the text colour) — both are real variants.
4. **Style guide.** Added as `docs/style-guide.md`, content as supplied with
   only the approved changes: `[OWNER]/[REPO]` → `smarthomelabs/ha-loxone-miniserver`;
   `[MIN HA VERSION]` → `2026.11.0` (verified from root `hacs.json`
   `"homeassistant": "2026.11.0"`, matching `docs/compatibility.md` D2 and
   `docs/integration.md`; the badge text is `2026.11.0+`); paths `svg/...` →
   `docs/assets/...` and `ha-brand/*.png` →
   `custom_components/loxone_miniserver/brand/`; and a private-repo note in
   §4 keeping the dynamic `github/v/release`/`github/license` lines and
   giving static `img.shields.io/badge/...` equivalents in the same colours.
   Two wording touches beyond that, each forced by a fill: line 6's example
   placeholder became `[STATUS]` (the old example, `[OWNER]/[REPO]`, is now
   filled in), and the brand-files table row that said "Copy into
   `custom_components/loxone_miniserver/brand/`" became "The PNGs Home
   Assistant loads (Home Assistant 2026.3 and later)" — after the path
   substitution the old text would have told the reader to copy a file into
   itself. No rule, palette value or status word changed. Linked from
   `docs/index.md` (Start here table), `docs/brand.md` and
   `docs/contributing.md` §Documentation (the repo's docs list; `CONTRIBUTING.md`
   itself has none).
5. **docs/brand.md.** "Current state" now records D10 answered 2026-12-05,
   lists the six files and sizes, names `docs/assets/` as the SVG masters'
   home and points to `docs/style-guide.md` for usage rules. The Rules table
   and the still-valid constraint lines (PNG/lossless/no padding/no HA or
   Loxone branding/no symlinks/test checks headers) are kept. The old
   "deliberately not green" line is resolved with the owner's decision
   spelled out: the tile is Emerald `#1F9D6B`, not Loxone's lime green; the
   constraint stands as "never Loxone's green or logo". No new rules.
6. **README header.** Style-guide §3 header (logo `<picture>` from
   `docs/assets/logo-*.svg` at height 72, centred `<h1>`, one-line
   description), §4 badge row as **static** badges (repo is private):
   version `0.1.0-beta.1` (manifest, Emerald deep), Home Assistant
   `2026.11.0+` (hacs.json, Slate), status beta (Amber deep), license
   Apache-2.0 (LICENSE, Slate), and the §7 independence line verbatim. The
   status badge links to `LIVE-CHECKS.md`, not the sample's `#status` — this
   README has no Status section and a dead anchor is not a fact. All other
   README content (beta notice, intro, Install, Trademarks, Credits,
   Development) kept as-is.
7. **CHANGELOG.** One `## Unreleased` → Added entry: new icon and logos in
   Home Assistant, style guide added.

## Deviations worth a reviewer's eye

- Copies were `chmod u+w`'d: the input arrived mode 444 and an inherited
  read-only mode blocked even the tamper proof; content untouched.
- `docs/style-guide.md` is not in the MkDocs `nav`, same as `docs/brand.md`,
  `docs/development.md` and the other contributor pages; `mkdocs.yml` not
  touched.

## Non-vacuity proof (item 1)

`dark_logo.png` header tampered to 499×127 →
`AssertionError: dark_logo.png shortest side 127 outside [128, 256]` — test
failed; file restored byte-identical (`cmp`), test passed again. The pre-existing
icon case keeps its WP-B.1 run-3 proof.

## Verification (last line of each)

| Command | Result |
|---|---|
| `uv run --frozen pytest -q -p no:cacheprovider` | `2119 passed, 7 skipped, 7 warnings in 386.98s (0:06:26)` |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `2119 passed, 7 skipped, 8 warnings in 386.04s (0:06:26)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `192 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 193 source files` |
| `build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `gen_entity_names.py --check` | `entity_names.json is up to date` |
| `gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `gen_compat.py --check` | `docs/compatibility.md is current` |
| `check_coverage.py` | `Coverage gate passed for 62 modules.` |
| `build_release_zip.py --help` then zip into temp dir | `…/out.zip: 77 entries, 630045 bytes`, six `brand/` entries listed |
| `docker run … ghcr.io/home-assistant/hassfest` | `Validating brand_images... done`, `Invalid integrations: 0` |
| `uv run --frozen prek run --all-files` | all 18 hooks Passed |

`cmp` against `brand-input/` (all nine files, no output = identical):
`brand/icon.png`, `brand/icon@2x.png`, `brand/logo.png`, `brand/logo@2x.png`,
`brand/dark_logo.png`, `brand/dark_logo@2x.png`, `docs/assets/icon.svg`,
`docs/assets/logo-light.svg`, `docs/assets/logo-dark.svg` — every one OK.
