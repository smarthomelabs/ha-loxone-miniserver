# Documentation style guide

Visual and writing rules for the `loxone_miniserver` and `aioloxone` docs on GitHub.
Everything here works in plain GitHub markdown: no custom CSS, no custom fonts.

Placeholders in square brackets, such as `[STATE BEFORE]`, are yours to fill in.

## 1. Brand mark

| File | Use |
|---|---|
| `docs/assets/icon.svg` | Master for the square icon. One file for light and dark. |
| `docs/assets/logo.svg` | Master for the logo: icon plus "Loxone for Home Assistant" in Emerald. One file for light and dark. Text is outlined, so no font is needed. |
| `custom_components/loxone_miniserver/brand/*.png` | The PNGs Home Assistant loads (Home Assistant 2026.3 and later). |

Rules:

- The mark is a square and a ring joined by a short link, white on an Emerald tile. Do not redraw it with an X, a broken ring, or a house outline.
- Never recolour the tile to a lime green, and never place the mark next to a Loxone or Home Assistant logo.
- "Loxone" and "Home Assistant" appear as plain words only. No "official", "certified" or "works with".
- Minimum size 24 px. Keep clear space of a quarter of the icon width on all sides.
- There is one icon and one logo. Neither has a dark variant, so nothing depends on the viewer picking the right file.
- The logo text is Emerald `#1F9D6B`, the same colour as the tile. Its contrast is 3.45:1 on white, 5.49:1 on `#0d1117` and 6.09:1 on `#000000`. That passes 3:1 for a logo and large text on all three.
- Do not ship `dark_logo*.png` or `dark_icon*.png`. Do not set the logo text in Ink or white.
- Because 3.45:1 is below the 4.5:1 needed for small text, never show the logo below 32 px tall on a light background. Use the icon alone instead.

## 2. Palette

Contrast ratios are WCAG 2 ratios against GitHub's light (`#ffffff`) and dark (`#0d1117`) page backgrounds.
3:1 is the minimum for graphics and large text, 4.5:1 for body-size text.

| Role | Name | Hex | On white | On dark | Use |
|---|---|---|---|---|---|
| Primary | Emerald | `#1F9D6B` | 3.45 | 5.49 | Icon tile, diagram borders, graphics. Not for small text on white. |
| Primary, text-safe | Emerald deep | `#177A53` | 5.32 | 3.56 | Badge fills with white text, links in images on light. |
| Primary, tint | Mint | `#E3F4EC` | 1.14 | 16.60 | Diagram node fill. Ink text on Mint is 12.27. |
| Accent | Amber | `#C27518` | 3.59 | 5.27 | "Live", beta and warning accents in graphics. |
| Accent, text-safe | Amber deep | `#9A5B0E` | 5.42 | 3.49 | Beta badge fill, screenshot annotation markers (white text). |
| Neutral | Ink | `#1F2D3D` | 13.99 | 1.35 | Text in images on light, badge label fill. |
| Neutral | Slate | `#5B6672` | 5.85 | 3.23 | Diagram lines, secondary badge fill. Passes 3:1 on both backgrounds. |
| Neutral | Mist | `#D8DEE4` | 1.36 | 13.96 | Borders and screenshot frames on light. |
| Neutral | Cloud | `#E6EDF3` | 1.18 | 16.02 | Text in images on dark. |

Notes:

- No single colour reaches 4.5:1 on both white and `#0d1117`. Text that sits directly on the page must come from GitHub itself, not from an image or diagram.
- Emerald and Amber are told apart by lightness and hue. Never use colour alone to carry meaning: add a word ("Beta", "Unverified").

## 3. README header

```html
<p align="center">
  <img src="docs/assets/logo.svg" alt="Loxone for Home Assistant" height="72">
</p>

<h1 align="center">Loxone Miniserver</h1>

<p align="center">
  An independent, open-source Home Assistant integration for the Loxone Miniserver.
</p>
```

- One logo per page, at the top of `README.md` only. Other pages start with a plain `#` heading.
- Height 72 px in the README. Always give `alt` text.
- The logo is a single file that works on light and dark, so the header needs no `<picture>` element. Keep `<picture>` with `prefers-color-scheme` for screenshots (section 6).

## 4. Badges

Flat shields.io badges. Label fill Ink, message fill from the palette, white text throughout.
On GitHub dark the Ink label blends into the page; the white text stays readable.

```markdown
[![Version](https://img.shields.io/github/v/release/smarthomelabs/ha-loxone-miniserver?include_prereleases&label=version&labelColor=1F2D3D&color=177A53)](https://github.com/smarthomelabs/ha-loxone-miniserver/releases)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.11.0%2B-5B6672?labelColor=1F2D3D)](https://www.home-assistant.io/)
[![Status: beta](https://img.shields.io/badge/status-beta-9A5B0E?labelColor=1F2D3D)](#status)
[![License](https://img.shields.io/github/license/smarthomelabs/ha-loxone-miniserver?labelColor=1F2D3D&color=5B6672)](LICENSE)
```

The repository is private today, and shields.io's `github/v/release` and
`github/license` badges render "repo not found" for a private repository. Keep
the dynamic lines above for the day it goes public; until then use static
`img.shields.io/badge/...` badges with the same colours:

```markdown
[![Version](https://img.shields.io/badge/version-0.1.0--beta.1-177A53?labelColor=1F2D3D)](https://github.com/smarthomelabs/ha-loxone-miniserver/releases)
[![License](https://img.shields.io/badge/license-Apache--2.0-5B6672?labelColor=1F2D3D)](LICENSE)
```

For the library:

```markdown
[![PyPI](https://img.shields.io/pypi/v/aioloxone?label=aioloxone&labelColor=1F2D3D&color=177A53)](https://pypi.org/project/aioloxone/)
```

- Order: version, Home Assistant minimum, status, license. At most five badges.
- Emerald deep means "release". Amber deep means "beta". Slate means "information".
- Remove the status badge at 1.0. Do not swap it for "stable".

## 5. Diagrams (Mermaid)

Put this block at the top of every flowchart. GitHub does not let a diagram follow the reader's colour scheme once a theme is set, so all text sits on a light node, label or group fill and reads the same on both backgrounds.

```mermaid
%%{init: {"theme": "base", "themeVariables": {
  "primaryColor": "#E3F4EC", "primaryTextColor": "#1F2D3D", "primaryBorderColor": "#1F9D6B",
  "secondaryColor": "#F6F8FA", "secondaryTextColor": "#1F2D3D", "secondaryBorderColor": "#5B6672",
  "tertiaryColor": "#FBEBD3", "tertiaryTextColor": "#1F2D3D", "tertiaryBorderColor": "#C27518",
  "lineColor": "#5B6672", "textColor": "#1F2D3D",
  "edgeLabelBackground": "#F6F8FA",
  "clusterBkg": "#F6F8FA", "clusterBorder": "#D8DEE4", "titleColor": "#1F2D3D"
}, "flowchart": {"curve": "linear"}}}%%
flowchart LR
  classDef ours fill:#E3F4EC,stroke:#1F9D6B,color:#1F2D3D
  classDef external fill:#F6F8FA,stroke:#5B6672,color:#1F2D3D
  classDef caution fill:#FBEBD3,stroke:#C27518,color:#1F2D3D

  MS[Miniserver]:::external
  LIB[aioloxone]:::ours
  INT[loxone_miniserver]:::ours
  HA[Home Assistant]:::external

  MS <-->|websocket| LIB
  LIB --> INT
  INT --> HA
```

Conventions:

- Three node classes only. `ours`: this project. `external`: Miniserver, Home Assistant, anything we do not ship. `caution`: a step that changes or removes something.
- Lines: solid for the normal path, dashed (`-.->`) for optional or fallback paths, thick (`==>`) for the step where control changes hands in a takeover flow.
- Direction: `LR` for architecture, `TD` for flows.
- Node labels are nouns, one to three words. Edge labels are one or two words.
- At most nine nodes. Split larger diagrams.
- Every piece of text must sit on a node, an edge label or a group. For sequence diagrams, whose message text sits on the page, leave the init block out and let GitHub theme them.

Takeover-flow template:

```mermaid
%%{init: {"theme": "base", "themeVariables": {
  "primaryColor": "#E3F4EC", "primaryTextColor": "#1F2D3D", "primaryBorderColor": "#1F9D6B",
  "lineColor": "#5B6672", "textColor": "#1F2D3D", "edgeLabelBackground": "#F6F8FA"
}, "flowchart": {"curve": "linear"}}}%%
flowchart TD
  classDef ours fill:#E3F4EC,stroke:#1F9D6B,color:#1F2D3D
  classDef external fill:#F6F8FA,stroke:#5B6672,color:#1F2D3D
  classDef caution fill:#FBEBD3,stroke:#C27518,color:#1F2D3D

  A["[STATE BEFORE]"]:::external
  B["[CHECK]"]:::ours
  C["[TAKEOVER STEP]"]:::caution
  D["[STATE AFTER]"]:::ours
  E["[FALLBACK]"]:::external

  A --> B
  B ==>|ok| C
  B -.->|not ok| E
  C --> D
```

## 6. Screenshots

- **Source:** default Home Assistant theme, English UI, browser zoom 100 %, captured at 2x. Use demo names. Hide real names, addresses, IP addresses and serial numbers.
- **Crop:** the card or dialog in question plus 16 px of surrounding UI. No browser chrome, no sidebar unless the step is about the sidebar.
- **Size:** at most 1600 px wide. Set `width` in the `<img>` tag to half the pixel width.
- **Frame:** a 1 px border baked into the image, Mist `#D8DEE4` for light and `#30363D` for dark. No drop shadow, no rounded mask, no device frame.
- **Light and dark:** the first screenshot on a page comes as a pair, shown with `<picture>` and two `<source media="(prefers-color-scheme: ...)">` entries. Step-by-step screenshots are light only.
- **Annotation:** numbered markers, Amber deep `#9A5B0E` circle with a white digit, 48 px diameter at 2x. A 4 px Amber deep outline for a region. At most three per image. No arrows and no text in the image: explain each number in a list under it.
- **Alt text:** say what the reader should see, for example "Add integration dialog with Loxone Miniserver selected".
- **Files:** PNG, in `docs/images/`, named `<page>-<subject>-light.png` or `-dark.png`.

## 7. Writing and voice

Tone: calm, exact, modest. Say what the integration does and what it does not do yet.

- Short sentences, 20 words at most. One idea each.
- Plain English. Present tense. Address the reader as "you". Refer to the project as "the integration" or "the library", not "we".
- Steps are numbered. One action per step, starting with a verb.
- Write UI labels in bold exactly as shown: **Settings**, **Devices & services**, **Add integration**.
- Write anything the reader types or sees in code in backticks: `loxone_miniserver`, `light.living_room_ceiling`.
- No exclamation marks, no "simply", "just" or "easy".

Naming:

| Write | Not |
|---|---|
| Miniserver | miniserver, the Loxone, Loxone server |
| the integration, `loxone_miniserver` | the plugin, the add-on, the official integration |
| the library, `aioloxone` | the SDK |
| control, room, category (things in Loxone Config) | entity, area (for Loxone-side things) |
| entity, device, area (things in Home Assistant) | control, block (for Home Assistant-side things) |
| action (Home Assistant) | service |
| Loxone Config | the Loxone software |

Use Loxone's word for a thing on the Loxone side and Home Assistant's word for a thing on the Home Assistant side. Never mix them in one sentence without saying which side you mean.

Status words, always as a word and never as colour or emoji alone:

| Word | Meaning |
|---|---|
| **Verified** | Tested on real hardware. State which Miniserver generation and firmware. |
| **Beta** | Works in testing, behaviour may still change. |
| **Unverified** | Implemented from documentation, not yet tested on real hardware. |
| **Planned** | Not implemented. |

Put the status in a table column or in bold at the start of the paragraph. Do not describe an Unverified feature as working.

Every README carries this line near the top:

> This project is independent. It is not affiliated with or endorsed by Loxone or Home Assistant. Loxone and Home Assistant are trademarks of their respective owners.

## 8. Admonitions

| Type | Use it for |
|---|---|
| `> [!NOTE]` | Context the reader should know, including beta status. |
| `> [!TIP]` | An optional shortcut. |
| `> [!IMPORTANT]` | A step the setup fails without. |
| `> [!WARNING]` | Something that can break the setup or lose configuration. |
| `> [!CAUTION]` | Something that acts on the real house: doors, gates, heating, alarms. |

- At most one admonition per section. Never two in a row.
- First sentence states the consequence. Second sentence says what to do.
- Three sentences at most. Longer explanations go in normal text.
