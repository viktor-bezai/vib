# Previews: the concept pick

The second check-in. Viktor picks from pictures, never from text, in **two rounds** (2026-12-10):

1. **Sketches**: grey boxes, all concepts on one sheet. He picks a direction.
2. **Detailed variations** of that one direction, built in our real components. He picks the one to build.

Why: a full concept costs an hour and a sketch costs minutes, so a wrong direction stays cheap.

Rules for both rounds:

- **Pictures before any question.** Send the sheet into the chat with `SendUserFile` (`display: 'render'`) when that tool exists. Without it he cannot see a path you name: run `open <png>` so it shows in Preview. Never offer options he has not seen.
- **Your recommendation comes first**, with the reason. If he mixes two ("C, with E's header"), that is the brief.
- **No real code before the round-2 pick.**

## Round 1: sketches

- **Six to ten concepts** (three for a small fix), from safe to bold to unexpected. **A** is always the page as it is now, drawn the same way.
- **The first screen only**, at desktop and phone width side by side, in grey boxes. No real text except headings and button labels, no colour except the primary action, and a hatched box for a picture, saying what it shows.
- **Each one differs in a named way**: structure, container or what leads. Under it, one line: what it changes and what it costs (height, a new component, content Viktor must send).
- **Build it fast**, about 15 minutes for the round:
  1. Copy `reference/sketch-sheet.html` to `$SCRATCH/sketch/index.html` (`$SCRATCH` is the session's scratchpad) and fill one `.concept` block per concept.
  2. Playwright refuses `file://` pages, so serve the folder: `python3 -m http.server 8765 --bind 127.0.0.1 --directory "$SCRATCH/sketch"`. Stop it after.
  3. `browser_resize` to 1600x900, `browser_navigate` to `http://127.0.0.1:8765/`, then a full-page `browser_take_screenshot` to `.playwright-mcp/sketch.png` (git-ignored).
  4. Open the shot yourself before sending it. If a label is unreadable, fix the sheet.

## Round 2: detailed variations

- **Four to six variations** of the picked direction, each a real choice inside it, not a colour change.
- **Real components, tokens and constants**, first screen only. Good enough to judge layout and hierarchy, not polished.
- Put them in throwaway files (`frontend/src/components/concepts/`), each marked `// DESIGN-CONCEPT: remove before commit`, behind a dev-only switch in the page:

  ```tsx
  // DESIGN-CONCEPT: remove before commit
  const concept = process.env.NODE_ENV === 'development' ? router.query.concept : undefined;
  ```

  Open `http://localhost:3200/<page>?concept=b`. The pages are static, so the query arrives just after the first paint: wait for it before a screenshot.

### The sheet

Wait until images load and entrance motion settles. Take each variation at 1440x780 and at 390 wide, cropped to the part that changes, at full scale (2026-12-07: six full-page shots in one row could not be read). Then join them:

```bash
uv run scripts/dev/concept_sheet.py --out "$SCRATCH/sheet.png" "C1 Projects lead=c1.png" "C2 Resume leads=c2.png" "C1 phone=c1-390.png"
```

Open the sheet yourself before sending it.

## The question

Send the sheet, then ask in the reply (a table: letter, name, one line, and in round 2 the live link), or with `AskUserQuestion` when there are four options or fewer.

## After the round-2 pick

- The winner moves into the real component. Delete the concept files and the switch: `git grep -n DESIGN-CONCEPT -- frontend` must be empty.
- Write the pick and his words at the top of the thesis.
