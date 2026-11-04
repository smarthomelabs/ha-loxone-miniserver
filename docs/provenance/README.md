# Provenance

This repository is a clean-room rewrite (WP-R §3). That is a claim about every
file in it, and a claim nobody can check is not evidence. Two scripts check it,
this page says how to run them and what they report today, and `owner-patches/`
holds the two policy changes the rule needs in files an agent may not edit.

Nothing here is a licence opinion: `LICENSE` and `NOTICE` carry that.

## The two scans

Both live in the library repository, in `aioloxone/scripts/provenance/`. This
repository vendors neither, so a scan runs from a checkout of the library — the
same side-by-side layout CI and `uv` already use.

**`citations.py` — the citation lint.** Shipped code, tests and `docs/spec/` may
not cite the reference project: not its name, not its author, not the commit WP-R
names, not a `file.py:120` pointer into its tree. A comment that says "ported from
`helpers.py:392`" documents derivation even when the similarity scan finds nothing,
and it keeps sending a reader to a file they are told not to open. Prose history
under `docs/` keeps its citations — that audit trail is why the rewrite exists — so
only `docs/spec/` is scanned there. A line carrying `provenance-allow` is skipped,
for a mention a reviewer agreed to keep.

**`similarity.py` — the similarity scan.** Winnowing over token streams (Schleimer
et al. 2003), two passes: *exact* (identical tokens) and *shape* (names, strings
and numbers normalised, so a renamed copy still matches while an independent
implementation of the same behaviour does not). The corpus is built at run time
from git refs with `git ls-tree` and `git show`, cached as **fingerprint sets only**
under the user cache directory, never as source. Threshold per file: 0 % exact, at
most 1 % shape, after the allow-list has masked the generic sequences it names with
a reason. Extraction is read-only over the reference repository and never talks to
a remote.

Exit codes: 0 clean, 1 a hit or a flagged file, 2 a usage error. With
`--report-only` a run always exits 0 — that is what makes the CI job information
rather than a wall.

## Run them locally

From the repository root, with a checkout of `aioloxone`:

```bash
uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py \
  custom_components tests docs/spec --report-only
```

The similarity scan needs the reference project as a corpus. The owner passes the
checkout they keep and the commit `aioloxone`'s WP-R §3 records, as a subpath of
that tree (the integration package directory):

```bash
uv run --no-sync python ~/github/aioloxone/scripts/provenance/similarity.py \
  --ref "reference=<the owner's reference checkout>@<the commit WP-R names>:custom_components/loxone" \
  custom_components tests docs/spec --report-only --json provenance/similarity.json
```

Add `--show-shapes` when a hit looks generic: it prints the token window and its
fingerprint, which is what an allow-list entry needs plus the reason line. A shape
hit that is only generic because our own boilerplate is generic belongs in the
allow-list; one that is generic because it was copied belongs in the file.

`provenance/` (where `--json` output goes) is git-ignored: reports are artefacts,
not sources.

## What the gate reports today

Baseline when the CI job was written (2026-11-01): **53 findings in 28 files**, all
in the five families below, none of them a derivation:

| family | count | what fixes it |
|---|---|---|
| self-reference to `custom_components.loxone_miniserver` in imports, `manifest.json` loggers, and test paths | 16 | the term subset below; these are self-references, and `provenance-allow` is the escape hatch for the few that must stay verbatim |
| path hits on `custom_components`, which is a citation term *and* this integration's own package directory | 12 | an integration-side term subset in the gate's config: the term exists to catch the *reference project's* package directory, not Home Assistant's required layout |
| `docs/spec/entities/*.md` prose about what the legacy integration did not have ("no camera platform", "discarded the weather table") | 11 | WP-R R.2's wording, not this gate's: the spec states what a takeover must reproduce and what it improves |
| `fork` inside `tests/quality_scale/mdi_icons.txt` (`forklift`, `pitchfork`, `silverware-fork`, `source-fork`) | 7 | that file is the generated Material Design Icons list: exclude it, do not edit it |
| remaining wording: the `LEGACY_DOMAIN` comment in `const.py`, one note in `tests/quality_scale/ownership.json`, and four test comments (plus one `config_flow.py:` assertion that reads like a line citation) | 7 | reword, or allow with a reason: naming the integration a user is taking over *from* is legitimate in prose, less so in a code comment |

So the job is `continue-on-error` and `--report-only`: a finding today is on this
list or it is news, and R.4 makes it a gate the moment the list is empty.

## CI

`.github/workflows/ci.yaml` has a `provenance` job: the citation lint always runs,
both reports are uploaded as an artefact (`provenance-reports`), and the similarity
scan runs **only** when the owner configures it:

| name | kind | meaning |
|---|---|---|
| `PROVENANCE_REFERENCE_URL` | repository variable | clone URL of the reference project's repository |
| `PROVENANCE_REFERENCE_REV` | repository variable | the commit WP-R §3 names |
| `PROVENANCE_REFERENCE_KEY` | repository secret | read-only deploy key for that repository |

Without them the step prints a notice and exits 0, because a CI run that cannot
reach the corpus must not look greener than a local run that can. Neither
`smarthomelabs` repository is public yet (decision D3), so until they are, the same
limitation applies to the `../aioloxone` checkout the other jobs already do.

The clone goes to `/tmp`, the fingerprint cache to the user cache directory, and
the step deletes the clone. Nothing of the corpus is ever written into this
repository or into the artefact.

## Patches for protected files (`owner-patches/`)

`scripts/guard/check_protected.sh` refuses an agent commit that touches licence and
policy files, and the agent adapters refuse the guard directory. When the clean-room
rule needs one of them changed, the change is recorded here as a patch with its
reason and its evidence, and a human applies it:

```bash
git apply docs/provenance/owner-patches/<name>.patch
git diff                     # read it
ALLOW_PROTECTED_EDIT=1 git commit -a -m "…"   # the owner only; agents are denied the variable
```

- **`NOTICE-clean-room.patch`** — **landed** in amended form at `af9192f`
  ("NOTICE credits what is credited and says how the rest is built"); kept
  here as provenance only. `git apply --check` now fails forward *and*
  reverse — the shipped text differs from the drafted hunk, and that is the
  point of keeping the draft: it records what was proposed, not what
  shipped. The bullet used to read as pending, implying NOTICE still called
  a commit "the porting source" (finding J-13).
- **`guard-bash-push-policy.patch`** — the push pattern in `scripts/guard/guard_bash.sh`
  misses `git` behind a path, `command `, `env `, a backslash and the global options
  that point at another repository. WP-R §7.2 records one such push reaching `main`.
  The patch keeps AGENTS.md rule 10 (no agent push) and ships the opposite policy
  it floats, commented. **Landed** at `0a729d0`, so the guard on `main` is the patched
  one and those spellings pass; kept here as provenance.
- **`guard-push-cases.sh`** — the evidence for that patch and for what is still
  open: 33 command lines fed to the guard as a hook would. Five fail against
  today's guard — a git global option that does not point at another repository
  in front of `push`, `-C` or `--no-pager` in front of a tag creation (finding
  I-15) — and they stay failing, because WP-F.5 ships no guard patch on purpose:
  `scripts/guard/guard_bash.sh` is byte-identical in `aioloxone` and that file
  owns the fix (its WP-F.2). Why, and the regeneration recipe, in
  `README-F.5.md`. Run it before and after any guard change; it needs no
  arguments and changes nothing.
- **`G.2-agents-md.patch`** (`AGENTS.md`, plus the generated
  `.github/copilot-instructions.md`) — supersedes `F.5-agents-md.patch`
  (deleted): the repository map, the coverage command and the CI sentence of
  finding I-17, plus `--frozen` on every uv command (finding J-3).
  `README-G.2.md` is its note; `README-F.5.md` records the retirement.
- **`G.2-prek-uv-sources.patch`** (`.pre-commit-config.yaml`) — the
  `uv-sources` hook refusing a staged `[tool.uv.sources] aioloxone` path
  other than `../aioloxone` (finding J-4), on top of
  `scripts/check_uv_sources.py`. Base: plain `main`; see `README-G.2.md`.

Every patch here is cut so it survives the hooks that rewrite files on commit
(`git apply --check` passes before and after `trailing-whitespace` and
`end-of-file-fixer` have run). `scripts/guard/` as a whole is byte-identical
in `aioloxone`, which carries its own version of the push fix — see the header
note about keeping one canonical pattern, and `README-F.5.md` §2 for why a
guard pattern is never written in one repository only.

## Flipping to blocking (WP-R R.4)

1. Land the integration-side allow-list and term subset, so the baseline above is
   empty for the right reason.
2. Citation lint: drop `--report-only`; similarity scan: same, and add
   `--allowlist docs/provenance/allowlist.toml` when this repository carries its own
   allow-list file.
3. Remove `continue-on-error: true` from the `provenance` job, so a finding fails CI.
4. Optionally wire the same call into `.pre-commit-config.yaml` as an `always_run`
   hook once it is quiet enough not to block every commit.
5. Keep the artefact upload: it is what a reviewer reads to sign off the last
   finding, and what makes "no derivation" a claim with a date attached.
