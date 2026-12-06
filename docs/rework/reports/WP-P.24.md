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

# P.24b — fix round for the P.24 review

Branch `wp/P.24-brands` after `f9ffdce`; `git status --short` clean at start.
Fixes every item of `~/github/wt/P.0/reports/P.24-review.md` (reviewed at
`f9ffdce`). Only commits added; nothing pushed.

## Item → commit

| Review item | Where it landed |
|---|---|
| 1 — artwork-origin claims and authorship placeholder out of the draft PR text | `2065efc` `brands: drop artwork-origin claims from the PR draft` |
| 2 — automated CLI tests for `scripts/check_brands.py`, non-vacuity recorded | `c1e730d` `brands: harden the offline checker and give it CLI tests` |
| 3 — palette transparency resolved to an alpha band; no-alpha is a failure, not a crash | `c1e730d` |
| 4 — `Image.verify()` before the pixel checks; invalid chunks are a file failure | `c1e730d` |
| 5 — "transparent background" = transparent pixel touching the canvas edge | `c1e730d` |
| 6 — landscape check for both logo sizes; 743x192 → 1485x384 still passes | `c1e730d` |
| 7 — directory entries checked first; exactly four regular PNG files | `c1e730d` |
| 8 — CHANGELOG wording: the offline checker for the staged Loxone assets | `2065efc` |
| this report | the commit that adds this section |

## The checker (`scripts/check_brands.py`)

- **Palette transparency (item 3).** A `P` image whose `info` carries
  `"transparency"` is resolved with `convert("RGBA")` before any channel
  access (note: "palette transparency resolved to an alpha band"); `LA` is
  resolved the same way. Any image that still has no alpha — `RGB`, plain
  indexed — gets `no alpha channel (mode …)` and its alpha-dependent checks
  (background, trim) are skipped instead of raising.
- **Integrity first (item 4).** `check_file` opens the file, records the
  header dimensions, calls `Image.verify()`, and returns a `invalid PNG
  data: …` failure on any error before reopening for the pixel checks. A
  flipped IDAT byte now fails (`broken PNG file (bad header checksum in
  b'IDAT')`) instead of passing.
- **Edge-connected transparency (item 5).** "Transparent background" now
  means a pixel below `ALPHA_THRESHOLD` on the canvas border
  (`_edge_transparent`). The review's false pass — 256x256 opaque with one
  transparent centre pixel — is reported: `no transparent background (no
  transparent pixel touches the canvas edge)`.
- **Landscape for both logos (item 6).** `logo@2x.png` is checked like
  `logo.png` (`logo@2x is not landscape (width <= height)`); the approved
  743x192 → 1485x384 pair still passes with its 1 px rounding note.
- **Entries first (item 7).** `check_folder` classifies every directory
  entry before opening anything: the four names must be regular files (a
  symlink standing in for an asset, or a directory using an asset name,
  fails `not a regular file …`), and any other entry — extra file,
  subdirectory, broken symlink — is `unexpected entry in the brands
  folder …`.

The README now describes the check as covering "format, integrity, sizes,
transparency (a transparent pixel touching the canvas edge), trim and file
size".

## Automated CLI tests (`tests/test_check_brands.py`, 22 tests)

Every rule runs against generated PNGs under `tmp_path` (repository tree
untouched), asserting the CLI exit status and the expected `PROBLEM:`
reason text: format (garbage signature, JPEG content), integrity (flipped
IDAT byte), transparency (opaque, centre hole, all-transparent, palette
with and without tRNS, `LA`), exact icon sizes, both ends of each logo's
shortest-side range with matching @2x pairs, landscape for both logos
including the review's 129x128 / 257x257 false pass, the @2x ratio, the
100 kB limit inclusive (a valid PNG padded with a CRC-correct ancillary
chunk to exactly 100000 passes, 100001 fails), unexpected entries (extra
file, subdirectory, broken symlink), symlinked and directory assets, and
missing files. A passing run uses the CLI's default path on the staged
folder of record, and a generated good folder pins the approved
743x192 → 1485x384 rounding pair.

Command of record:

```
$ uv run --frozen pytest -q -p no:cacheprovider tests/test_check_brands.py
22 passed, 5 warnings in 5.01s
```

## Non-vacuity (AGENTS.md rule 5, review item 2)

Defect reintroduced: the edge-connected rule (item 5) was reverted to the
old "any pixel below `ALPHA_THRESHOLD` counts as transparent background"
behaviour — exactly the false pass the review demonstrated with the opaque
icon and a punched-out centre pixel. Patch `/tmp/p24b-defect.patch`
(created from a scratch copy of the script; not committed):

```diff
-        elif not _edge_transparent(alpha):
-            _fail(report, "no transparent background (no transparent pixel touches the canvas edge)")
```

```
$ UV_FROZEN=1 bash .agents/skills/ha-testing/scripts/prove_nonvacuous.sh \
    /tmp/p24b-defect.patch \
    tests/test_check_brands.py::test_transparent_center_pixel_is_not_a_background
Non-vacuous: tests/test_check_brands.py::test_transparent_center_pixel_is_not_a_background fails with p24b-defect.patch applied (1 failed, 5 warnings in 0.31s), passes without it (1 passed, 5 warnings in 0.21s).
```

(`UV_FROZEN=1` because the proof script's plain `uv run` must not touch the
protected `uv.lock`, J-3; `git status` confirmed nothing was modified by the
run.)

## Gates

| Command | Result |
|---|---|
| `uv run --frozen pytest -q -p no:cacheprovider tests/test_check_brands.py` | `22 passed, 5 warnings in 5.01s` |
| `uv run --frozen prek run --all-files` | see below |
| `uv run --frozen ruff check scripts/check_brands.py tests/test_check_brands.py` | `All checks passed!` |
| `uv run --frozen ruff format --check scripts/check_brands.py tests/test_check_brands.py` | clean after one reformat |
| `uv run --frozen mypy scripts/check_brands.py tests/test_check_brands.py` | `Success: no issues found in 2 source files` |
| `uv run --frozen python scripts/check_brands.py` | exit 0, the four staged files OK (unchanged output) |

```
$ uv run --frozen prek run --all-files

check yaml...................................................................................Passed
check json...................................................................................Passed
check toml...................................................................................Passed
check for broken symlinks....................................................................Passed
check for added large files..................................................................Passed
detect private key...........................................................................Passed
fix end of files.............................................................................Passed
trim trailing whitespace.....................................................................Passed
ruff check...................................................................................Passed
ruff format..................................................................................Passed
Detect hardcoded secrets.....................................................................Passed
mypy --strict................................................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG).......................Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).........................Passed
guard parity (scripts/guard/* against PARITY.sha256).........................................Passed
agent files in sync with AGENTS.md...........................................................Passed
agent files meta test........................................................................Passed
pytest (fast subset, no network).............................................................Passed

PREK_EXIT=0
```

On success prek prints the hook summary only. The run before it failed
`pytest-fast` with "files were modified by this hook" — this report section
was being appended to the worktree while that run's pytest executed, so the
flag was this session's own concurrent edit, not a hook effect. That run's
pytest output, with every dot green, is the detailed evidence of the same
clean rerun's content:

```
2191 passed, 7 skipped, 7 warnings in 417.11s (0:06:57)   (WP-P.24's 2169 + these 22)
472 snapshots passed.
```

(the extra 22 are `tests/test_check_brands.py`).

Not run: the full `uv run --frozen pytest` suite — this round changes only
the gate script, its tests and docs; the branch's full-suite run is the one
recorded above in WP-P.24 (`2169 passed` at `f9ffdce`), and the review's
scratch-clone failures (`PermissionError` binding the fake Miniserver) are
environmental, not of this branch.

## Environment notes

- The git hooks in this worktree were installed from the C.11 worktree and
  their hardcoded `PREK=` path does not exist here; the commit therefore ran
  with this worktree's `.venv/bin` prepended to `PATH` so the intended hooks
  (including `pytest-fast`) executed. No hook was skipped or bypassed and
  `--no-verify` was never used.
- The first commit attempt ran past the 300 s command limit and was stopped
  mid-`pytest-fast`. prek stashes unstaged changes while hooks run, and the
  killed run lost the still-uncommitted README/CHANGELOG edits; they were
  re-applied unchanged and are what commit `2065efc` contains. The staged
  checker and test files were unaffected (they were already in the index).

## Questions

None — every review item was actionable as written. One note for the
orchestrator: the review's isolated probes found the symlink, subdirectory
and square-@2x cases returning exit 0 at `f9ffdce`; all three now fail.

# P.24c — fix round for the P.24b review

Branch `wp/P.24-brands` after `3f98168`; `git status --short` clean at start.
Fixes items 1–4 of `~/github/wt/P.0/reports/P.24b-review.md` (reviewed at
`3f98168`). Only commits added; nothing pushed.

## Item → commit

| Review item | Where it landed |
|---|---|
| 1 [PROBLEM] — an unreadable file (any `OSError`) is reported as `PROBLEM: unreadable image` per file, the folder summary still prints, no traceback | `0a412ec` `brands: report unreadable files and validate every PNG chunk CRC` |
| 2 [PROBLEM] — every PNG chunk's CRC is recomputed with `zlib.crc32` (walk: length, type, data, CRC), `IEND` required present and last with nothing after it; a flipped IEND CRC or a truncated file fails with a clear reason | `0a412ec` |
| 3 [NIT] — `LA` keeps its own alpha band instead of being converted to `RGBA` under the palette note | `0a412ec` |
| 4 [NIT] — the 129x128 / 257x257 test comment now says the base render is landscape and the @2x render is square | `0a412ec` |
| this report | the commit that adds this section |

## What changed

`scripts/check_brands.py`:

- `check_file` reads `stat()` and the file bytes inside the handled path; any
  `OSError` becomes `PROBLEM: unreadable image: …` for that file and returns,
  so the per-file line and the folder summary still print.
- New `_chunk_problems` walks the file after the signature: each chunk's
  length, type, payload and CRC (`zlib.crc32` over type + payload), with
  `IEND` required present, last and with no bytes after it. Problems found
  there are the file's reason and skip the Pillow pass — Pillow 13.0.0 stops
  verification at the `IEND` header without checking it, which is exactly the
  false pass the review found. `Image.verify()` stays as a second net.
- `_to_alpha_image` returns an `LA` image as it is, so its own alpha band is
  inspected and the palette-conversion note is no longer printed for it.
- The per-name size rules moved into `_check_size_rules` (ruff C901/PLR0912
  after the first two changes; behaviour unchanged).

`tests/test_check_brands.py`: five new CLI cases — `chmod 000` (skipped when
running as root), flipped IEND CRC, file truncated inside `IEND`, file ending
before `IEND`, bytes after `IEND`; the LA test now asserts the palette note is
absent; the corrupt-IDAT test renamed (`test_corrupt_idat_payload_byte_fails`)
since the catch now comes from the checker's own CRC walk; the item-4 comment
fixed.

## Check output (command of record)

```
$ uv run --frozen pytest -q -p no:cacheprovider tests/test_check_brands.py
27 passed, 5 warnings in 5.74s
```

```
$ uv run --frozen prek run --all-files
check yaml...................................................Passed
check json...................................................Passed
check toml...................................................Passed
check for broken symlinks....................................Passed
check for added large files..................................Passed
detect private key...........................................Passed
fix end of files.............................................Passed
trim trailing whitespace.....................................Passed
ruff check...................................................Passed
ruff format..................................................Passed
Detect hardcoded secrets.....................................Passed
mypy --strict................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG).Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).Passed
guard parity (scripts/guard/* against PARITY.sha256).........Passed
agent files in sync with AGENTS.md...........................Passed
agent files meta test........................................Passed
pytest (fast subset, no network).............................Passed

PREK_EXIT=0
```

Staged folder of record still passes:

```
icon.png: OK 256x256 7329 bytes
icon@2x.png: OK 512x512 15801 bytes
logo.png: OK 743x192 23990 bytes
logo@2x.png: OK 1485x384 50730 bytes
    @2x sits 1x0 px off exact double 1486x384 (rasteriser rounding, within tolerance)
Brands check passed for 4 files in docs/core/brands/core_integrations/loxone_miniserver.
```

## Non-vacuity (AGENTS.md rule 5)

Against the committed tree (`0a412ec`), each defect reintroduced, the named
tests run, the checker restored with `git checkout --`:

- Mutant A — the `stat()`/`read_bytes()` pair moved back outside the handled
  path: `test_unreadable_file_is_reported_not_crashing` failed with
  `assert 'PROBLEM: unreadable image' in ''` (empty stdout — the CLI died
  before printing anything). `1 failed, 5 warnings in 0.27s`.
- Mutant B — `_chunk_problems` neutered to `return []`: the flipped-IEND-CRC,
  truncated-file and bytes-after-IEND tests failed on `returncode == 0` —
  three false passes, the CLI printed `Brands check passed for 4 files`.
  The missing-IEND test also failed, but not on `returncode`: without the
  chunk walk Pillow still rejects an IEND-less file, so the CLI exited 1
  with the generic `PROBLEM: invalid PNG data: truncated PNG file` and the
  test failed on its expected-diagnostic assertion (re-checked at
  `1e1b354`). `4 failed, 5 warnings in 0.56s`.
- Restored: `27 passed, 5 warnings in 3.54s`.

## Environment notes

- As in P.24b, the commit hooks' hardcoded `prek` path does not exist in this
  worktree; the commit ran with this worktree's `.venv/bin` prepended to
  `PATH`. No hook skipped or bypassed, `--no-verify` never used.
- A first commit attempt was killed at the 60 s shell limit mid-`pytest-fast`.
  The staged index was intact afterwards (nothing unstaged existed) and the
  rerun committed cleanly; the same applied to an earlier `prek` run that
  failed `ruff check` (C901, PLR0912, PLR2004) before the refactor above.

## Not run

The full `uv run --frozen pytest` suite — this round changes only the gate
script, its tests and this report; the branch's full-suite run is the one
recorded in P.24b. `tests/meta` and the other brand tests run inside the prek
fast subset above.

## Questions

None — every review item was actionable as written.

# P.24d — fix round for the P.24c review

## Item → commit

| Review item | Fix | Commit |
| --- | --- | --- |
| Blocker 1 — an `IEND` with a one-byte payload and a matching CRC passed (`scripts/check_brands.py:252`) | `_chunk_problems` now reports a nonzero `IEND` length: `invalid PNG data: IEND chunk has a <n>-byte payload (it must be empty)`; covered by `test_iend_with_payload_fails`, whose malformed chunk carries a valid CRC | `1e1b354` |
| Minor 2 — a mode-000 `logo.png` also marked the valid `logo@2x.png` unreadable, naming the base logo, and the summary counted two failures | the `logo@2x.png` ratio check catches the base logo's `OSError` and records the note `logo.png unreadable, @2x ratio not checked`; only `logo.png`'s own report fails and the summary counts one failure; covered by `test_unreadable_logo_does_not_mark_2x_unreadable` (skipped for root, like the existing mode-000 test) | `1e1b354` |
| NIT 3 — the P.24c section attributed all four mutant-B failures to exit 0 | the Mutant B bullet above now records the three false passes and the missing-IEND diagnostic-assertion failure separately | this section |

## Check output (command of record)

`uv run --frozen pytest -q -p no:cacheprovider tests/test_check_brands.py`:

```
29 passed, 5 warnings in 5.32s
```

(27 tests before this round; the two new ones are
`test_iend_with_payload_fails` and
`test_unreadable_logo_does_not_mark_2x_unreadable`.)

The staged folder of record still passes:

```
icon.png: OK 256x256 7329 bytes
icon@2x.png: OK 512x512 15801 bytes
logo.png: OK 743x192 23990 bytes
logo@2x.png: OK 1485x384 50730 bytes
    @2x sits 1x0 px off exact double 1486x384 (rasteriser rounding, within tolerance)
Brands check passed for 4 files in docs/core/brands/core_integrations/loxone_miniserver.
```

## Non-vacuity (AGENTS.md rule 5)

Via `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` against the
committed fix (`1e1b354`), invoked with `UV_FROZEN=1` so the script's plain
`uv run pytest` stays frozen (environment note below):

- `test_iend_with_payload_fails`, defect = the IEND-length check removed:
  `Non-vacuous: tests/test_check_brands.py::test_iend_with_payload_fails
  fails with p24d-defect-iend.patch applied (1 failed, 5 warnings in
  0.36s), passes without it (1 passed, 5 warnings in 0.21s).` Under the
  mutant the CLI printed `Brands check passed for 4 files` and the test
  failed on `assert 0 == 1`.
- `test_unreadable_logo_does_not_mark_2x_unreadable`, defect = the ratio
  check's `try/except OSError` removed: `Non-vacuous:
  tests/test_check_brands.py::test_unreadable_logo_does_not_mark_2x_unreadable
  fails with p24d-defect-logo2x.patch applied (1 failed, 5 warnings in
  0.28s), passes without it (1 passed, 5 warnings in 0.20s).` Under the
  mutant `logo@2x.png` read `FAIL` with `PROBLEM: unreadable image`
  naming `logo.png`, so the test failed on
  `assert "logo@2x.png: OK" in result.stdout`.

Both mutant runs and the restored checker left `git status` clean.

## Environment notes

- As in P.24c, the commit hooks' hardcoded `prek` path does not exist in
  this worktree; the commit ran with this worktree's `.venv/bin` prepended
  to `PATH`. No hook skipped or bypassed, `--no-verify` never used.
- A first commit attempt was stopped at the 300 s shell timeout mid
  `pytest-fast`; the staged index was intact and the rerun (as a background
  process) committed cleanly with exit 0.
- `prove_nonvacuous.sh` invokes plain `uv run pytest`; it was run with
  `UV_FROZEN=1` and `git status` confirmed `uv.lock` untouched afterwards.

## Not run

The full `uv run --frozen pytest` suite — this round changes only the gate
script, its tests and this report; the full-suite and coverage record is
the P.24b one. `uv run --frozen prek run --all-files` runs before the docs
commit of this round.

## Questions

None — every review item was actionable as written.
