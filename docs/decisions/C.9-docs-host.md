# C.9 — Docs host (D12)

Status: **decision applied, publishing deferred** (owner decision D12,
`docs/rework/prompts/README.md` §5; publishing and matrix decisions from the
WP-C.9 review round 1, 2026-11-24).

## Decision

**MkDocs Material, to be published as GitHub Pages of the organisation —
not published yet.**

- Site root: `mkdocs.yml` in this repository, `docs_dir: docs`.
- Future URL: `https://smarthomelabs.github.io/ha-loxone-miniserver/`
  (decision D3 fixed the organisation to `smarthomelabs`; no separate domain
  is needed for 1.0 — if one is registered later, it is a CNAME change, not
  a redesign). Until the Pages deploy exists the URL is deliberately **not**
  linked from `manifest.json` or the README: a "Documentation" link that
  404s in the Home Assistant UI is worse than the GitHub page it replaces
  (review W1). `manifest.json` `documentation` stays
  `https://github.com/smarthomelabs/ha-loxone-miniserver/blob/main/docs/integration.md`
  and flips to the site URL **together with** the deploy workflow, not
  before.
- **Publishing is NOT YET.** The repository is private; the site is
  buildable locally only. Nothing on any branch deploys or publishes. The
  site's edit links and `LIVE-CHECKS.md` links resolve for readers only once
  the repository itself is public — a visibility decision the owner makes
  with the beta.
- No external analytics. The search plugin is Material's built-in one.
- Build: `mkdocs build --strict` is the bar. The quality-scale docs checks
  (`tests/test_quality_scale.py::test_docs_sections`) guard the section order
  of `docs/integration.md`; `tests/test_docs.py` guards that the documented
  services, options and legacy patterns equal the code's, that the matrix
  data renders honestly, and that every user claim content-checks.

## What is and is not a site page

The site is the user-facing pages in `docs/`: `index.md`, `integration.md`,
`migration.md`, `compatibility.md` (generated), `supported-controls.md`
(generated), `protocol.md`, `contributing.md`. The repository's internal
documents — `docs/spec/`, `docs/rework/`, `docs/decisions/`,
`docs/live-checks/`, `docs/provenance/`, `docs/development.md`,
`docs/quality-scale.md`, `docs/brand.md` — stay plain git documents:
`exclude_docs` keeps them out of the build, so their repository-relative
links keep working in git and `--strict` is not fought with rewrites.
User pages therefore never link into `docs/decisions/` or cite "the owner";
they state the fact (review LOW).

## Publishing: the ready-to-use workflows (owner-only path)

`.github/workflows/` is owner-only (`scripts/guard/protected-paths.txt`), so
these are snippets, not files. When the owner decides to publish, land them
**together with** the `manifest.json` URL flip:

```yaml
# ci.yaml — one job, build only, never deploys:
  docs:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: ha-loxone-miniserver
    steps:
      - uses: actions/checkout@v7
        with:
          path: ha-loxone-miniserver
      - uses: astral-sh/setup-uv@v7
        with:
          python-version: "3.12"
      - name: mkdocs build --strict
        run: uvx --with 'mkdocs<2' --with 'mkdocs-material~=9.2' mkdocs build --strict
```

```yaml
# .github/workflows/pages.yml — trigger: released GitHub releases only.
# No workflow_dispatch (it can be run from any branch, which would
# contradict "no deploy from branches"; review W2).
name: Pages
on:
  release:
    types: [published]
permissions:
  contents: read
  pages: write
  id-token: write
concurrency:
  group: pages
  cancel-in-progress: false
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
      - run: uvx --with 'mkdocs<2' --with 'mkdocs-material~=9.2' mkdocs build --strict
      - uses: actions/upload-pages-artifact@v4
        with:
          path: site
  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@v4
```

Two owner gates before the first deploy:

1. the `github-pages` environment allows only the default branch by default —
   a release-tag deploy is refused until a tag rule `v*` is added;
2. `docs/img/` still holds 1×1 placeholder PNGs (`docs/img/README.md`): the
   owner's real screenshots replace them **before** any deploy.

## Deps

`mkdocs-material` is the only docs dependency. It is deliberately **not** in
`pyproject.toml` yet: `uv.lock` is protected and a dependency group not in
the lock breaks every `uv sync --frozen` / `uv run --frozen` call (finding
J-3), so the site is built with
`uvx --with 'mkdocs<2' --with 'mkdocs-material~=9.2' mkdocs …` until the
owner lands the lock refresh with the group — the exact patch is in the
WP-C.9 report §7.1. The `mkdocs<2` pin is not decoration: MkDocs 2.0 prints
an incompatibility warning against Material 9.x on every build.

## Consequences

- The docs double as the Integration Quality Scale evidence for `docs-*`
  (the homematicip_local / aiohomematic model, R2 §6): one set of pages,
  checked by the suite.
- Translations of the docs are out of scope for 1.0 (English only); the
  integration's own UI strings are translated separately.
- Screenshots live in `docs/img/` as placeholders until the owner takes them
  on a test install at Home Assistant ≥ 2026.11.1 (`docs/img/README.md`).
- Review round 1 also fixed two content decisions recorded here because they
  shape the site's honesty rules:
  - the compatibility matrix distinguishes **observed** (live checks
    recorded this Miniserver's behaviour; the integration was never run
    end to end on this pair) from **verified** (an end-to-end run on this
    pair, citing closed live checks and a firmware). The generator refuses
    anything else (§ `scripts/gen_compat.py` docstring).
  - Miniserver Go HTTPS support is **unknown** — the matrix renders the
    field and shows "unknown" rather than guessing from the config flow's
    wording.
