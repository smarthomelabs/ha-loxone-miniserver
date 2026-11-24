# C.9 — Docs host (D12)

Status: **decision applied** (owner decision D12, `docs/rework/prompts/README.md` §5).

## Decision

**MkDocs Material, published as GitHub Pages of the organisation.**

- Site root: `mkdocs.yml` in this repository, `docs_dir: docs`.
- URL: `https://smarthomelabs.github.io/ha-loxone-miniserver/` (decision D3
  fixed the organisation to `smarthomelabs`; no separate domain is needed for
  1.0 — if one is registered later, it is a CNAME change, not a redesign).
- `manifest.json` `documentation` points at the site, which is what the
  Gold `docs-*` rules read for a custom integration (R7 §3: "for a custom
  integration they apply to whatever the `documentation` URL in the manifest
  points to").
- No external analytics. The search plugin is Material's built-in one.
- Build: `mkdocs build --strict` is the bar. The quality-scale docs checks
  (`tests/test_quality_scale.py::test_docs_sections`) guard the section order
  of `docs/integration.md`; `tests/test_docs.py` guards that the documented
  services, options and legacy patterns equal the code's.

## What is and is not a site page

The site is the user-facing pages in `docs/`: `index.md`, `integration.md`,
`migration.md`, `compatibility.md` (generated), `supported-controls.md`
(generated), `protocol.md`, `contributing.md`. The repository's internal
documents — `docs/spec/`, `docs/rework/`, `docs/decisions/`,
`docs/live-checks/`, `docs/provenance/`, `docs/development.md`,
`docs/quality-scale.md`, `docs/brand.md` — stay plain git documents:
`exclude_docs` keeps them out of the build, so their repository-relative
links keep working in git and `--strict` is not fought with rewrites.

## Publishing

A `pages` workflow (build artifact + deploy on release tags only, never from
branches) and a `docs` CI job (`mkdocs build --strict` on every pull request)
are specified in `docs/rework/reports/WP-C.9.md`: `.github/workflows/` is an
owner-only path in this repository (`scripts/guard/protected-paths.txt`), so
the agent package delivered the site and the owner adds the workflows. Until
the Pages deploy exists, the `documentation` URL is the documented future
location; the repository README also links `docs/integration.md` directly.

## Deps

`mkdocs-material` is the only docs dependency. It is deliberately **not** in
`pyproject.toml` yet: `uv.lock` is protected and a dependency group not in
the lock breaks every `uv sync --frozen` / `uv run --frozen` call (finding
J-3), so the site is built with `uvx --with mkdocs-material mkdocs …` until
the owner lands the lock refresh with the group — the exact patch is in the
WP-C.9 report.

## Consequences

- The docs double as the Integration Quality Scale evidence for `docs-*`
  (the homematicip_local / aiohomematic model, R2 §6): one set of pages,
  checked by the suite.
- Translations of the docs are out of scope for 1.0 (English only); the
  integration's own UI strings are translated separately.
- Screenshots live in `docs/img/` as placeholders until the owner takes them
  on a test install at Home Assistant ≥ 2026.11.1 (`docs/img/README.md`).
