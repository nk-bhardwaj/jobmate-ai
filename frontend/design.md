---
name: "Northline"
description: "A Swiss-editorial, research-grade design system built on warm ivory paper surfaces, deep charcoal typography, and restrained forest green accents."
---

## Overview

Northline is an AI-powered job intelligence and career research platform designed for ambitious professionals. The visual identity combines **Swiss editorial typography and grid discipline** with the **information density of institutional financial research software**.

Rather than feeling like a consumer job board or a glossy SaaS dashboard, the interface reads like an authoritative, calm research dossier. Hierarchy is established through typographic contrast (an editorial serif paired with a clean sans-serif and tabular monospace), hairline horizontal rules, and generous negative space rather than nested rounded cards, heavy shadows, or decorative color.

## Colors

The palette is warm, understated, and paper-inspired. Deep forest green is reserved strictly for primary actions, active navigation states, and strong match indicators. Bright blues, purples, gradients, and neon hues are strictly forbidden.

- **Backgrounds & Surfaces:** Warm ivory (`#F5F2EB`) serves as the primary canvas, paired with `#EBE7DE` for secondary structural rails and `#FCFBF8` for elevated paper surfaces and detail sheets.
- **Typography:** Deep charcoal (`#24241F`) provides crisp editorial contrast for primary content, while muted grey (`#686860`, adjusted from `#77766E` for 4.5:1 WCAG AA contrast) handles secondary labels and metadata.
- **Accents & Borders:** Deep forest green (`#344B3C`) anchors meaningful actions and active states; muted olive (`#8A9275`) provides secondary tonal emphasis. Warm grey (`#DAD6CC`) forms all 1px structural rules.

```yaml
colors:
  background: "#F5F2EB"
  background-secondary: "#EBE7DE"
  surface: "#FCFBF8"
  surface-hover: "#E5E2DB"
  on-surface: "#24241F"
  on-surface-muted: "#686860"
  primary: "#344B3C"
  on-primary: "#FCFBF8"
  primary-container: "#CEE9D5"
  on-primary-container: "#092013"
  secondary: "#8A9275"
  on-secondary: "#171E09"
  secondary-container: "#DEE6C5"
  on-secondary-container: "#171E09"
  border: "#DAD6CC"
  error: "#BA1A1A"
  on-error: "#FFFFFF"
  error-container: "#FFDAD6"
  on-error-container: "#410002"
```

## Typography

Typography carries the primary burden of hierarchy. Large page headings and selected editorial section titles use **STIX Two Text** for authority and gravitas without oversized SaaS display scaling. Interface controls, table cells, and body copy use **PT Sans** for high legibility at compact sizes. Technical metadata, timestamps, IDs, and numerical indicators use **PT Mono** with tabular numerals (`tabular-nums`).

```yaml
typography:
  headline-lg:
    fontFamily: "STIX Two Text"
    fontSize: 36px
    fontWeight: 500
    lineHeight: 44px
    letterSpacing: -0.5px
  headline-lg-mobile:
    fontFamily: "STIX Two Text"
    fontSize: 28px
    fontWeight: 500
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "STIX Two Text"
    fontSize: 24px
    fontWeight: 500
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-sm:
    fontFamily: "STIX Two Text"
    fontSize: 20px
    fontWeight: 500
    lineHeight: 26px
    letterSpacing: 0px
  title-md:
    fontFamily: "PT Sans"
    fontSize: 16px
    fontWeight: 700
    lineHeight: 22px
    letterSpacing: 0px
  title-sm:
    fontFamily: "PT Sans"
    fontSize: 14px
    fontWeight: 700
    lineHeight: 20px
    letterSpacing: 0px
  body-md:
    fontFamily: "PT Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-sm:
    fontFamily: "PT Sans"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  label-lg:
    fontFamily: "PT Sans"
    fontSize: 13px
    fontWeight: 700
    lineHeight: 18px
    letterSpacing: 0.25px
  label-md:
    fontFamily: "PT Sans"
    fontSize: 12px
    fontWeight: 700
    lineHeight: 16px
    letterSpacing: 0.4px
  label-sm:
    fontFamily: "PT Sans"
    fontSize: 11px
    fontWeight: 700
    lineHeight: 14px
    letterSpacing: 0.8px
  mono-lg:
    fontFamily: "PT Mono"
    fontSize: 28px
    fontWeight: 400
    lineHeight: 34px
    letterSpacing: -0.5px
  mono-md:
    fontFamily: "PT Mono"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "PT Mono"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0px
  mono-xs:
    fontFamily: "PT Mono"
    fontSize: 11px
    fontWeight: 400
    lineHeight: 14px
    letterSpacing: 0.2px
```

## Layout & Spacing

The application uses a desktop-first persistent shell with a compact 232px left navigation rail (`background-secondary`) and a fluid main workspace (`background`) constrained to a maximum reading/grid width of `1280px`.

- **Grid & Alignment:** A 12-column CSS Grid governs major page splits and asymmetric two-column editorial layouts (such as pairing recent discovery activity with resume status).
- **Open Structure:** Sections are separated by generous vertical whitespace (`32px`–`48px`) and thin `1px` horizontal rules (`border`) rather than wrapping every block in a bordered card.
- **Responsive Adaptation:** Below `1024px`, the persistent left rail collapses into a top mobile navigation bar with a slide-over drawer, multi-column grids stack to single columns, and data tables adapt into compact structured rows.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 32px
```

## Elevation & Depth

Northline rejects drop shadows, glassmorphism, and floating cards. Depth is communicated purely through **tonal paper layering** and **hairline rules**:

- **Layer 0 (Navigation Rail & Top Chrome):** `#EBE7DE` (`background-secondary`)
- **Layer 1 (Primary Canvas):** `#F5F2EB` (`background`)
- **Layer 2 (Elevated Workspaces, Active Rows & Detail Sheets):** `#FCFBF8` (`surface`) framed by `1px` `#DAD6CC` (`border`) rules.

## Shapes

The shape language is crisp, architectural, and understated. Corners are sharp or minimally softened (`2px`–`4px`) to reinforce precision. Oversized rounded cards and pill-heavy chrome are avoided.

```yaml
rounded:
  none: 0px
  sm: 2px
  DEFAULT: 4px
  md: 6px
  full: 9999px
```

## Motion & Micro-interaction

Motion is restrained, functional, and quiet. Hover and focus transitions settle within `120ms` using color and opacity shifts only. There are no decorative animations, bouncing indicators, or pulsing dots.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 140ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of Voice:** Objective, evidence-based, and concise. Copy reads like an institutional research brief—never conversational, breathless, or promotional.
- **Capitalisation:** Sentence case for headings, table cells, and descriptions; restrained uppercase with `0.08em` tracking (`label-sm`) for category eyebrows and table column headers.
- **Action Labels:** Specific verb-noun phrases (`Upload resume`, `Run discovery`, `Inspect match`, `Save opportunity`) rather than generic `Submit` or `OK`.
- **Numerical & Date Formatting:** All metrics, relevance scores (e.g., `94 / 100` or `94%`), and timestamps (`2026-12-08 04:15 UTC` or `Dec 8, 2026`) use `tabular-nums` in `PT Mono`.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
