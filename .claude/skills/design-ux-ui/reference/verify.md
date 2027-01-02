# Verify in the browser

Judge screenshots, not code. You wrote the code, so you read your intentions into it; the picture shows only what is there.

## Setup

- Start the site: `cd docker && docker compose up -d vib-frontend`, then open `http://localhost:3200` (hot reload). The resume download also needs `vib-backend`.
- Run `./scripts/dev/design-tools.sh` once per session, and after editing `audit.js` (shared, so change it in EnvolPrep first) or `audit.project.js` (our limits). It serves `audit.js` and axe at `http://localhost:3200/__design/` (git-ignored), so a browser tool loads them with one fetch.
- Use the **Playwright MCP** (headless): `browser_resize` for the width, `browser_emulate_media` for `colorScheme` and `reducedMotion`, `browser_evaluate` for the snippets below, `browser_take_screenshot` into `.playwright-mcp/` (git-ignored). Session without it: Claude in Chrome does the same for widths, and an iframe at 390px works when the window will not shrink.
- Next.js compiles a page on its first visit; if the shot is blank, wait and take it again.
- If an edit does not show, restart the dev server before changing more: `cd docker && docker compose restart vib-frontend`.
- Close the tabs you opened. Stop the container if you started it.

## What to check

| | |
|---|---|
| **Widths** | 1440, 768 and 390. For the first screen also 1440x780 and 1920x930. 200% zoom looks like 720px wide. |
| **Scheme** | Light and dark, at every width. |
| **States** | `states.md`: hover, focus and the content extremes. For an extreme, change `constants/` for a moment and put it back; never edit the markup to fake it. |
| **Keyboard** | Tab through the page: visual order, a visible ring each time. |
| **Reduced motion** | Emulate it: all content shows at once and nothing moves. |
| **Console** | No errors or React warnings after the page settles (`browser_console_messages`). |
| **Pages you did not mean to change** | After a change to a token or a shared component, compare before and after on every page: `/`, `/about`, `/projects`, `/projects/envolprep`. |

## Raw colours

Must print nothing:

```bash
grep -rnE '#[0-9a-fA-F]{3,8}\b|rgba?\(' frontend/src/styles --include='*.css' --exclude=tokens.css
```

## Measure: the layout audit

Screenshots hide a drift of a few pixels or a cut-off edge. At **every width, in light and dark**, after images load and motion ends, run:

```js
async () => JSON.stringify((0, eval)(await (await fetch('/__design/audit.js', { cache: 'no-store' })).text()))
```

| Key | Means | Rule in `craft.md` |
|---|---|---|
| `misaligned` | Repeated rows whose actions or numbers sit on different x | `shared-tracks`, `numbers-right` |
| `ragged` | Side-by-side columns whose bottoms differ by more than 16px | `level-bottoms` |
| `emptyInside` | A card or section whose content stops over 40px short of its bottom | `no-holes` |
| `headings` | A heading on three or more lines, or with one word alone on the last | `balance` |
| `smallText`, `smallTargets` | Text under 13px; tap targets under 44px tall | `type-scale`, the Floor |
| `lowContrast` | Text under 4.5:1 (3:1 for large). On a gradient, its worst end | `contrast` |
| `textOnPicture` | How many texts lie over a picture, so their contrast was not measured: judge them by eye | `contrast` |
| `overflow` | Content wider than the screen, so it is cut off | `no-sideways` |
| `sections` | Each section's height in screens, for reading only | `sections-not-screens` |
| `loose` | Over 96px between two sections' contents, a gap over 32px, a field over 44px tall | "Density by mode" |
| `offCentre` | A field and its button whose centres differ by more than 2px | `field-beside-button` |
| `holes` | Empty blocks of 160x160px or more. `fail` when one takes a quarter of its box or screen | `no-holes` |
| `screens` | Per screen: largest empty block, pictures, words, for reading only | "Density by mode" |

It cannot judge gradient text or text on a picture: do that by eye. It counts a CSS background picture as empty, so look at what is really there before calling a hole real.

**Done** when each finding is fixed, or named in the report with the reason it is right.

**Accessibility (axe)**, at 1440 and 390. Fix every `serious` and `critical` finding; name the rest in the report.

```js
async () => {
  if (!window.axe) (0, eval)(await (await fetch('/__design/axe.min.js')).text());
  const { violations } = await axe.run(document, { resultTypes: ['violations'] });
  return JSON.stringify(violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, first: v.nodes[0].target.join(' ') })));
}
```

**Layout shift**, on anything that changes by itself. Run it before the change plays, then read `window.__shifts` after a full cycle: it must be empty.

```js
() => {
  window.__shifts = [];
  new PerformanceObserver((list) => list.getEntries().forEach((e) => !e.hadRecentInput && window.__shifts.push(+e.value.toFixed(4)))).observe({ type: 'layout-shift', buffered: true });
}
```

## Honesty

If a width, a state or a check could not be done, say so in the report with the reason. Never imply a check you did not make.
