# Craft: layout, type, colour, motion

Named rules, so a finding can cite one ("breaks `one-accent`"). Read right before editing.

## Hierarchy and layout

- **one-accent**: one primary action per view, the only filled button. Every other action is the outlined `secondary`, a text link, or a card that is one whole link.
- **who-proof-action**: a visitor should learn who this is, see something that proves it, and find the next step, in that order.
- **squint**: blur your eyes at the screenshot. The page should reduce to two or three masses of clearly different weight, in the order of the thesis. Many similar medium masses means nothing leads.
- **group-by-space**: group by meaning with spacing first. Add a border or container only when spacing cannot do it. Never a card inside a card.
- **spacing-rhythm**: space comes from `--space-*`. Tight inside a group, clearly more between groups, more above a heading than below it.
- **few-edges**: text blocks share two or three left edges.
- **no-holes** (2026-12-07: "a lot of empty spaces"): an empty region is a decision (a rest) or a bug (a hole). `audit.js` reports every empty block of 160x160px or more. The usual causes:
  - A grid built for more items than there are, such as three cards in two columns. Design for the real count.
  - A short column next to a tall one. Re-split by content height, stack them, or move a real block into the short one.
  - A wide row with its label and action far apart. Bring them together, or make the whole row one link.
  - Two sections whose paddings add up. Count the space between their contents, not each padding.

  Fix a hole with structure or real content, never with filler copy or decoration. If it is a deliberate rest, name it in the report with its reason.
- **content-same-shape**: repeat a layout only for content of the same kind.
- **near-action**: an action sits next to the thing it acts on.
- **width**: running text is 60 to 75 characters wide (`--reading-width`).
- **min-width-zero**: flex and grid children that hold text get `min-width: 0`, so long text wraps instead of pushing the layout.

## Density by mode

| Mode | First screen | Spacing | Limits |
|---|---|---|---|
| **Persuade** (home, projects) | Who or what this is, its proof, its action | Up to 64-96px between the contents of two sections | No hole inside a section; no empty band over 160px between the hero and the fold |
| **Read** (about, a project page) | The title and the start of the content | A reading column; space is for reading rhythm | Side space beside the column is a margin, not a hole |

**Both sides**: removing a hole must not make a wall. Read the audit's `screens` output: a screen whose word count jumps well above its neighbours, with no picture and no heading, needs a break, not smaller text.

## Containers

How parts are held is a choice for each surface, not a habit. A card costs padding and gap on every row, and turns every part into a box of equal weight.

| Content | Container | Why |
|---|---|---|
| Items of one kind to compare or pick (projects) | **Cards** | Each is a separate thing; the edge says "one of many". |
| Parts of one thing (a skill set, a career) | **One panel split by lines**, or a plain list | One subject, one surface; a line costs 1px. |
| One fact that leads the page | **A band**: wide, short, its parts side by side | It leads, so it is set apart. |
| Reading text, or a few loose parts | **Plain sections on the canvas** | Space already groups them. |

- **container-fits-content**: say which row of the table the surface is and why.
- **lines-dont-pin**: in a panel split by lines, a part ends with its content: nothing pinned to the bottom.

## Scrolling and the first screen

- **first-screen-holds-the-job**: at 1440x780 and 1920x930 the first screen shows what the page is for and its main action.
- **sections-not-screens**: section height follows its content, never the viewport. No snapping, no scroll-jacking.
- **expand-keeps-neighbours**: content that opens in place never stretches the block beside it (`align-items: start`).

## Alignment

- **shared-tracks**: repeated rows share one set of column lines, so the same part starts and ends on the same x in every row. Use one grid with `grid-template-columns: subgrid`, or fixed columns ([MDN subgrid](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Grid_layout/Subgrid)).
- **numbers-right**: compared numbers are right-aligned with `font-variant-numeric: tabular-nums`.
- **level-bottoms**: side-by-side columns end on one line. Balance the content first; then let the shorter card stretch. A stretched card with an empty bottom is still a hole.
- **field-beside-button**: a field and its button share one centre line and one height; an error goes under the whole row.
- **same-edges**: sections share outer margins, and a block never touches the edge of the band that holds it.

## Emphasis and space budget

- **fade-labels-only**: only labels and details get smaller or lighter. What helps someone decide stays at body size and colour ([Refactoring UI](https://www.refactoringui.com/previews/labels-are-a-last-resort)).
- **label-in-value**: merge a label into its value where you can ("Coding since 2018").
- **space-follows-need**: a section's height follows how many visitors need it. What most came for gets the space; the rest gets a compact form.
- **disclose-one-thing**: extra detail few need goes behind a toggle. Never collapse what most need, or something that is only a line or two ([NN/g accordions](https://www.nngroup.com/articles/accordions-on-desktop/)).

## Type

- **type-scale**: the `--text-*` roles only.
- **five-sizes**: one surface shows about five sizes at most, with clear steps between them.
- **balance**: headings use `text-wrap: balance`; no single word alone on the last line.
- **input-16**: text inputs are at least 16px on phones, or iOS zooms in.

## Colour

- **contrast**: text 4.5:1 (large text, 24px or 18.66px bold: 3:1); field borders and focus rings 3:1. On a gradient, the worst end counts.
- **accent-means-here**: blue marks the action, the current page and a key fact. In more than three or four places on one screen it no longer guides.
- **both-schemes**: check dark as its own design, not as an afterthought. Shadows barely show there, so the surface steps carry the depth.
- **not-colour-alone**: every colour signal has a second one: an icon, a word, a shape.
- **contrast-rises**: hover, active and focus make contrast stronger, never weaker.

## Motion

First ask whether it should move at all.

- **motion-shows-change**: an animation shows cause and effect. One deliberate moment per view at most.
- **loops-rest**: a loop is small, slow and inside a picture, never behind text. One that moves for more than 5 seconds beside other content needs a way to pause it ([WCAG 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html)).
- **transform-opacity**: animate only `transform` and `opacity`; colour and shadow may change on hover. Never `transition: all`.
- **reduced-motion**: movement sits inside `@media (prefers-reduced-motion: no-preference)`. Without it, content simply shows.
- **no-layout-shift** (2026-11-07: "the main page is jumping"): nothing that changes on its own may move the page. Stack the states of a changing box in one grid cell so it keeps the tallest one's size; a hidden state gets `visibility: hidden`, `opacity: 0` and `inert`.
- **hover-only-on-hover**: an effect that reveals content sits under `@media (hover: hover)`, so touch does not get stuck states.

## Responsive

- **phone-composed**: at 390px the layout is designed, not squeezed: the primary action comes early, columns collapse to one, related things stay together. Hiding a part on the phone needs a reason.
- **no-sideways**: no sideways scroll at 390px. `globals.css` hides the scrollbar, so too-wide content is **cut off** instead: trust the audit's `overflow`, not the missing scrollbar.
- **zoom-200**: the layout survives 200% browser zoom without overlapping or clipping text.
