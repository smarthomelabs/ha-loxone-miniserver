# Brands PR package (OS-8) — `core_integrations/loxone_miniserver`

This directory holds the assets the owner submits to `home-assistant/brands`
so the integration ships its icon and logo once it is in Home Assistant core
(core plan §2.2, PR table row "brands"). Open the PR **before or with** core
PR 1; `quality_scale.yaml` keeps `brands: todo` until this PR merges.

## What is submitted

```
core_integrations/loxone_miniserver/
  icon.png      256 x 256
  icon@2x.png   512 x 512
  logo.png      743 x 192
  logo@2x.png   1485 x 384
```

No `dark_` variants: the mark has one icon and one logo that work on light
and dark backgrounds (style guide §1, owner decision recorded in
`docs/brand.md`). The files are byte for byte the approved artwork from
`custom_components/loxone_miniserver/brand/` (owner decision D10,
2026-12-05); nothing was redrawn, recoloured or resized for this PR.

The offline check `uv run --frozen python scripts/check_brands.py` verifies
format, sizes, transparency, trim and file size; its output is recorded in
`docs/rework/reports/WP-P.24.md`. What it cannot check — how the artwork
actually looks, and the brands repo's own CI — the owner judges before
opening the PR.

## PR text for the owner

Title: `Add loxone_miniserver`

> Adds `core_integrations/loxone_miniserver/` for the upcoming core
> integration of the Loxone Miniserver (domain `loxone_miniserver`, config
> flow, local push). Files: `icon.png` 256x256, `icon@2x.png` 512x512,
> `logo.png` 743x192, `logo@2x.png` 1485x384. All four are PNG with an
> alpha channel and a transparent background, trimmed to the artwork.
> There are no `dark_` variants: the single logo is designed for light and
> dark backgrounds.
>
> The artwork was created for this integration <owner to confirm and adjust
> the authorship wording before submitting: docs/brand.md records it as the
> owner's own artwork>. "Loxone" and "Home Assistant" appear as plain words in
> the logo, with neither project's logo. The integration is independent and
> not affiliated with or endorsed by Loxone or Home Assistant.
>
> The core PR for the integration itself: <link to core PR 1, filled in
> when opened>. The integration's custom distribution ships the same files
> in its own `brand/` folder today; that folder is deleted from the custom
> distribution when the integration lands in core, so the brands repository
> is the only source of the assets afterwards.
>
> <AI disclosure sentence, in the owner's own words — see AI_POLICY.md rule 3:>
> one sentence saying which assistant helped with what. Nothing in the
> artwork or the artwork claims is AI-generated; the assistant only copied
> the approved files and wrote the offline size/transparency check.

## Owner steps (OS-8)

1. Skim the four PNGs by eye against `docs/style-guide.md` §1 (no dark
   variants, no Loxone or Home Assistant logo in the mark).
2. Create the branch, copy
   `docs/core/brands/core_integrations/loxone_miniserver/` into
   `core_integrations/loxone_miniserver/` of a `home-assistant/brands`
   checkout, and open the PR with the text above.
3. Fill in the core PR 1 link when it exists (open the brands PR first if
   core PR 1 is not ready — the plan allows either order).
4. After the PR merges: flip `brands` to `done` in `quality_scale.yaml`
   (that is a core PR 1 concern, not this worktree's).
