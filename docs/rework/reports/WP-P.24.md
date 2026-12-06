# WP-P.24 — Brands assets for Home Assistant core

Role: core-pr-preparer (skills: herdr-worker, core-pr-preparer, ha-quality-scale,
ha-integration-dev, ha-testing). Branch `wp/P.24-brands` from `main` @ `854245c`,
worktree clean at start (`git status --short` empty, `git log --oneline main..HEAD`
empty). Scope: plan row P.24 and core plan §2.2. No network, no contact with the
owner's systems; artwork read and copied only.

## What was done

1. **Assets copied byte for byte.**
   `custom_components/loxone_miniserver/brand/{icon,icon@2x,logo,logo@2x}.png` →
   `docs/core/brands/core_integrations/loxone_miniserver/`. Nothing edited, no
   dark variants (owner decision D10 and style guide §1). Byte identity proven
   by SHA-256, same hash for each source/destination pair:

   ```
   f7f07bcb…  brand/icon.png       ==  docs/core/brands/…/icon.png
   93518f2f…  brand/icon@2x.png    ==  docs/core/brands/…/icon@2x.png
   c6541d00…  brand/logo.png       ==  docs/core/brands/…/logo.png
   048d99af…  brand/logo@2x.png    ==  docs/core/brands/…/logo@2x.png
   ```

2. **`scripts/check_brands.py`** (stdlib + Pillow, executable, ruff/mypy-strict
   clean) checks the home-assistant/brands rules verifiable offline: PNG
   signature and format; exact icon sizes 256x256 and 512x512; logo landscape
   with shortest side 128–256 and logo@2x shortest side 256–512; alpha channel
   present and a transparent background; no large empty borders (alpha
   bounding box must come within max(2 % of the shorter side, 2 px) of every
   edge); sanity file-size limit 100 kB; and that the folder contains only the
   four asset names. Pillow is used for the pixel checks: it is already in the
   environment as a Home Assistant runtime dependency (pillow 13.0.0 in
   `uv.lock`, imported under `uv run --frozen`), so **no dependency was
   added**.

3. **Non-vacuity of the checker** (no repo test written for it — it is a gate
   script; proven by running it against deliberately defective PNGs generated
   in a scratch temp directory, nothing written into the repository):

   ```
   icon.png:     FAIL 250x250   — wrong size; no transparent background
   icon@2x.png:  FAIL 512x512   — completely empty image caught by the trim rule
   logo.png:     FAIL 743x192   — opaque, no alpha transparency
   logo@2x.png:  FAIL 1200x384  — not double the logo's size; untrimmed
   dark_icon.png FAIL 10x10     — unexpected file in the brands folder
   exit=1
   ```

   Every rule fires; the real assets then pass (output below).

4. **`docs/core/brands/README.md`** — the PR text the owner opens against
   `home-assistant/brands` (OS-8): what is added, that the custom build's
   `brand/` folder is deleted when the integration lands in core, no
   AI-generated claims about the artwork (the authorship wording is left
   bracketed for the owner to confirm), and the AI-help disclosure left to the
   owner's own sentence per `AI_POLICY.md` rule 3.

5. **CHANGELOG.md** — entry under `## Unreleased` / `### Added`.

## Check output (command of record)

`uv run --frozen python scripts/check_brands.py` on the folder of record:

```
icon.png: OK 256x256 7329 bytes
    transparent background (lowest alpha 0)
    empty margins l=0 t=0 r=0 b=0
icon@2x.png: OK 512x512 15801 bytes
    transparent background (lowest alpha 0)
    empty margins l=0 t=0 r=0 b=0
logo.png: OK 743x192 23990 bytes
    transparent background (lowest alpha 0)
    empty margins l=0 t=0 r=0 b=0
logo@2x.png: OK 1485x384 50730 bytes
    @2x sits 1x0 px off exact double 1486x384 (rasteriser rounding, within tolerance)
    transparent background (lowest alpha 0)
    empty margins l=0 t=0 r=0 b=0
Brands check passed for 4 files in docs/core/brands/core_integrations/loxone_miniserver.
```

## The one finding: `logo@2x.png` is 1 px narrower than exact double

`logo.png` is 743 px wide (odd), so exact double is 1486; the owner-supplied
`logo@2x.png` is 1485. Both PNGs are rasterised independently from the same
SVG master `docs/assets/logo.svg` (master ratio 1485/384; at height 192 that
is 742.5 → 743). The artwork is owner-approved and must not be edited
(brief and `docs/brand.md`), so the checker encodes the @2x ratio with a
1 px-per-side rounding tolerance (`DOUBLE_TOLERANCE_PX`, explained in the
script) and prints a note. This is recorded as Q1 below; nothing was committed
that fails a rule — the shipped pair passes.

## Gates run in this session

| Command | Result |
|---|---|
| `uv run --frozen python scripts/check_brands.py` | exit 0, output above |
| `uv run --frozen ruff check scripts/check_brands.py` | "All checks passed!" |
| `uv run --frozen ruff format --check scripts/check_brands.py` | clean after one reformat |
| `uv run --frozen mypy scripts/check_brands.py` | "Success: no issues found in 1 source file" |
| non-vacuity run against defective PNGs | exit 1, every rule fired |
| `uv run --frozen prek run --all-files` | 18 hooks, all `Passed`, `PREK_EXIT=0` |
| `uv run --frozen pytest -p no:cacheprovider -q` | `2169 passed, 7 skipped, 7 warnings in 421.57s`, `PYTEST_EXIT=0`; coverage `TOTAL 8637 56 2280 83 99 %`, `472 snapshots passed` |
| `uv run --frozen python scripts/check_coverage.py` | "Coverage gate passed for 60 modules." |

Not run: core-checkout steps (hassfest, pylint plugin, core pytest) — this WP
adds no integration code; the brands repo's own CI (offline). The quality-scale
`brands` rule stays governed by `tests/test_bootstrap.py::test_brand_png_sizes`,
which reads `brand/` and is untouched.

## Environment note

The per-package layout expects a detached `aioloxone` worktree next to the
integration worktree (`../aioloxone`, README §4.1 recipe); the orchestrator
had not created one for P.24, so `uv sync --frozen` failed with
"Distribution not found at: file:///Users/…/wt/P.24/aioloxone". I created the
standard sibling with
`git -C ~/github/aioloxone worktree add --detach ~/github/wt/P.24/aioloxone v0.1.0`
(the manifest pin `aioloxone==0.1.0` = `e4ecd1f`, same commit as the P.0/P.19
siblings) and then `uv sync --frozen` succeeded. This writes outside the
integration worktree (a new checkout directory plus worktree metadata in
`~/github/aioloxone`); it changes no code and is recorded here for the
orchestrator. `pyproject.toml` and `uv.lock` were never modified.

## Questions

**Q1 — logo@2x 1485 vs exact double 1486.** The shipped owner artwork has a
1 px rounding deviation from "@2x double". Options:
(a) accept the tolerance (implemented; no asset changes; brands' own CI is
the final arbiter — I could not verify its exact rule offline);
(b) the owner regenerates the PNG pair from `docs/assets/logo.svg` at heights
that make both widths even (edits owner-approved artwork, which the brief
forbids me to do). Recommendation: (a) — the deviation is a rounding artifact
of one SVG master, invisible at any size, and the brands repo validates
shortest-side ranges, not the ratio, as far as the offline record shows.

**Q2 — sanity file-size limit.** `MAX_BYTES = 100 kB` is my choice; no
brands-repo size rule was verifiable offline. The shipped files sit at 7–51 kB.
No action needed unless the owner knows a hard limit.

## Not verified

- The brands repository's actual validation rules (offline): the sizes and
  ranges implemented here come from `docs/brand.md` (which cites the brands
  rules, R7 §4) and core plan §2.2. The owner sees the authoritative result
  in the brands PR's CI.
- How the artwork looks; whether a dark variant is ever wanted (style guide §1
  says no — encoded as a rule, so a stray `dark_*` file fails the checker).
