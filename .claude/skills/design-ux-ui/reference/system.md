# Our system

A small design system in plain CSS: one tokens file, CSS modules that read it, and a few shared components. No UI library. The look: near-white or near-black canvas, one blue, system fonts, soft cards, and a terminal prompt as the brand.

## Where it lives

| What | Where |
|---|---|
| Every value: colour (light and dark), type, space, radius, shadow, motion, page width | `frontend/src/styles/tokens.css`, each with a comment on its use |
| Page defaults: body text, the focus ring | `frontend/src/styles/globals.css` |
| Shared components | `frontend/src/components/ui/`, styles in `frontend/src/styles/ui/` |
| The frame of every page | `frontend/src/components/PageLayout.tsx` |
| A page's own styles | `frontend/src/styles/<Page>.module.css` |
| Facts | `frontend/src/constants/` (`site.ts`, `projects.ts`, `profile.ts`) |

## When no token fits

If the system lacks a role (not a one-off), add it to `tokens.css` with a comment saying what it is for, in **both** schemes, check the pages it touches, and list it in the report as a decision for Viktor. A one-off that only one component needs is a sign the design should use an existing step.

Space may use a plain rem value between two steps when a layout needs it. Colours, shadows, radii and type sizes may not.

## Roles

**Backgrounds**, from the page up: `--gradient-canvas` (the page) > `--color-band` (a full section set apart) > `--color-surface` (a card on the canvas) or `--color-surface-muted` (a block on a band) > `--color-surface-inset` (a block inside a card) > `--color-surface-raised` (a tag, or a muted block on hover).

**Text**: `--color-text` for headings, `--color-text-muted` for running text, `--color-text-subtle` for labels, dates and places. Nothing paler: `subtle` is the lightest grey that passes 4.5:1.

**Blue** comes in two roles:
- `--color-accent` marks links, the current page and key facts. It is lighter in dark. Text on it is `--color-on-accent`.
- `--gradient-action` fills the primary button and icon tiles, the same in both schemes. Text on it is `--color-on-action`.

**Type** goes by role, and each size steps down on its own at 768px and 480px, so a module never sets a font size in a media query: `title` (a page's h1), `heading` (a section), `subheading` (a card, a job), `lead`, `md`, `base`, `sm`, `xs` (13px, the smallest). `--font-mono` is for the terminal and a browser window's address only.

**Depth**: `--shadow-sm` at rest, `--shadow-lg` on hover and under a browser window. A block inside a card is flat.

**Radius**: `md` buttons, `lg` cards, `xl` the page's lead card, `pill` tags. A child's radius is never larger than its parent's.

**Breakpoints**: 768px and 480px, written as numbers, since CSS cannot read a variable in a media query.

## Shared components

Use these before building anything new. Improve one in place (check every page that uses it) rather than making a second version.

| Need | Use |
|---|---|
| The page frame: canvas, header, centred column, back-to-top | `PageLayout` |
| The way back up, first thing on every page but home | `ui/Breadcrumbs` (`trail`, from `constants/breadcrumbs.ts`) |
| A link that looks like a button | `ui/ButtonLink` (`variant`, `icon`, `newTab`), side by side in `ui/ButtonRow` |
| A section's centred h2, with an optional line under it | `ui/SectionTitle` |
| A set of points, with or without an icon | `ui/FeatureCard` in `FeatureGrid` |
| Skills, languages, a stack | `ui/TagList` |
| LinkedIn, GitHub, email, phone as round icons | `ui/SocialLinks` |
| A real screen of a live project, in a browser window or a phone | `ui/ProjectScreen` (`project`, `sizes`, `preload`). `device` in `projects.ts` picks the frame |
| Any icon | `ui/Icon`: add the path there, never an inline `<svg>` in a page |
| Entrance motion | `composes: fadeInUp from './ui/Motion.module.css'` |

## What makes it ours

The header's live terminal prompt (`viktor@bezai :~$`, type and press Enter) and the framed screens of his live projects on the home page are the only parts that could not sit on any other site. Keep that thread. Removing or replacing it is Viktor's decision.

## Known gaps

The audit finds these on every page. They came from before the system and need a decision from Viktor, not a silent fix. Take a line out when it is solved.

- **Header.** It is meant to stick, but `overflow-x: hidden` on `main` stops it.
