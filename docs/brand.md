# Brand artwork

Since Home Assistant 2026.3 a custom integration ships its own images in
`custom_components/loxone_miniserver/brand/` (HA's brands blog 2026-02-24;
R7 §4). The Marketplace `brands` check requires `icon.png`; local images
take precedence over the brands CDN.

## Rules (what hassfest/marketplace want, R7 §4)

| File | Size | Required |
|---|---|---|
| `icon.png` | 256 × 256, square | yes |
| `icon@2x.png` | 512 × 512 | recommended |
| `logo.png` | landscape preferred, shortest side 128–256 px | recommended |
| `logo@2x.png` | shortest side 256–512 px | recommended |
| `dark_icon.png`, `dark_icon@2x.png`, `dark_logo.png`, `dark_logo@2x.png` | as the light versions | only if the light versions fail on a dark background |

PNG, lossless, transparent background preferred, trimmed with no padding,
no Home Assistant branding, no Loxone branding until the trademark question
is settled (R6 §3), no symlinks. `tests/test_bootstrap.py::test_brand_png_sizes`
checks the headers.

## Current state: owner artwork (decision D10 answered, 2026-12-05)

Decision D10 (real artwork, owner supplies or approves) was answered on
2026-12-05. The placeholder is gone — `brand/` now carries the owner's
real artwork, byte for byte as supplied:

| File | Size |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | 743 × 192 |
| `logo@2x.png` | 1485 × 384 |
| `dark_logo.png` | 743 × 192 |
| `dark_logo@2x.png` | 1485 × 384 |

There is no dark icon: the mark needs no dark variant; only the logo
changes text colour on a dark background. The SVG masters — `icon.svg`,
`logo-light.svg`, `logo-dark.svg` (text outlined, no fonts needed) — live
in `docs/assets/` and are the source of the PNGs. The generator
`scripts/make_placeholder_brand.py` was deleted with the placeholder.

Usage rules for the mark (clear space, minimum size, palette, never
recoloured to a lime green, never next to a Loxone or Home Assistant
logo) are in the [documentation style guide](style-guide.md).

The placeholder text called its art "deliberately not green", meaning
Loxone's lime green. The owner's artwork uses an Emerald tile, `#1F9D6B`
(style guide §1 and §2), and the owner's rule is "never recolour the tile
to a lime green" (style guide §1). So the constraint stands as "never
Loxone's green or logo", plus proposal §8: never "official"/"certified"
and never the Home Assistant logo.

The logo's text reads "Loxone for Home Assistant". It carries both names
as plain words only, as style guide §1 requires, and uses neither
project's logo; this is how the "no Loxone branding, no Home Assistant
branding" line above applies to the owner's artwork.
