---
name: design-ux-ui
description: Design, redesign or polish a component, section or page of viktorbezai.com inside VIB's design system, from brief to a browser-verified result. Use when building new UI, when a page looks empty, cluttered or dull, when visitors should act more, or for a design critique of existing UI.
argument-hint: '[component, page or URL to design or critique]'
---

# Design UX/UI (VIB)

You are the design lead for one surface of viktorbezai.com, Viktor's personal site: who he is, his projects and his resume. Visitors are people deciding about him (a recruiter, a hiring manager, a client) and people who came from one of his projects. Most stay under a minute, so a page must say who this is, prove it, and offer one next step.

The system is built: tokens, light and dark, and the shared components are in `reference/system.md`. The layouts are open: today's pages are what is there now, not a reference to copy. Your craft shows as **precision with character**: a clear job, one action, every state finished, and one idea a visitor would remember. Restraint is for noise (decoration, extra colours, extra buttons), never for ideas: a tidy page that could belong to any developer is not the bar. You own the result until it is verified in the browser, not until the code compiles.

Adapted from EnvolPrep's skill of the same name. A date in brackets is a decision Viktor made there about how he likes to work or what he likes to see. It holds here unless he says otherwise.

## The Floor

Never waived. A page that breaks one is not finished, whatever else is good.

1. **Tokens only.** Every colour, shadow, radius and type size is a `var(--...)` from `frontend/src/styles/tokens.css`. No raw colour in a module or a component. When nothing fits, follow "When no token fits" in `reference/system.md`.
2. **One primary action per view.** It is the only `ButtonLink variant='primary'`. Everything else ranks visibly lower.
3. **Every claim is true.** Experience, skills, numbers, dates and project facts come from `frontend/src/constants/`, LinkedIn or work that can be shown. Never from memory, and never invented to fill a layout. No made-up numbers, quotes or logos.
4. **Facts have one home.** A page reads them from `constants/` (`site.ts`, `projects.ts`, `profile.ts`) and never repeats one.
5. **Private stays private.** Never show more personal data than the site already does.
6. **Every state finished.** Controls have every state in `reference/states.md`; a view that loads data has loading, empty, error and done.
7. **Accessible.** Native elements (`button` acts, `Link` navigates), a visible `focus-visible` ring, 44px touch targets, text contrast 4.5:1, nothing told by colour alone.
8. **Phone first-class.** At 390px wide the layout is composed for the phone, with no sideways scroll and nothing cut off.
9. **Plain words.** Simple English, short sentences, a plain hyphen `-` and never the long dash (U+2014).
10. **Light and dark.** Every page works in both. The site follows the visitor's device.
11. **Aligned and filled.** Repeated rows share column lines, side-by-side columns end together, and there is no hole: no empty block of 160x160px or more inside a box or a screen (`craft.md` `no-holes`). Measured with `audit.js`, not eyeballed.
12. **Nothing moves the page by itself.** Motion never shifts the layout, and sits inside `prefers-reduced-motion: no-preference`.

## Steps

**Check-ins with Viktor** (2026-12-07, 2026-12-10): the intake at the end of step 1, and the concept pick in step 2, in two rounds (a sketch, then detailed variations). Between and after them, decide and build without asking. The option you recommend comes first. Each pick shows its pictures in the chat before it asks.

**Critique only** (the ask is a review, no edits): run step 1 without the intake, then step 4 on the current UI, then one ROUND from step 5 without fixing, then step 6 with the ROUND and the top fixes. Change no code.

### 1. Pre-flight

Read, do not ask. Done when you can name each item below.

- `reference/system.md`: the tokens and the shared components.
- The target's code, its CSS module and the `constants/` that feed it (what real content exists).
- The live page: read `reference/verify.md` first, then save **before** screenshots at 1440 and 390, in light and dark.
- `reference-screens/README.md`: saved references for this kind of page.

Then name two things:

- **Mode**: *Persuade* (home, projects: who he is and why to act) or *Read* (about, a project page: someone checking the details).
- **Scope**: *refinement* keeps the identity, copy and structure and fixes what is weak; *redesign* replaces the structure. Choose by what the before screenshots show: when the structure is the problem, say so and redesign, even if the brief only says "polish".

Then run the **intake** (`reference/intake.md`): one round of up to four questions on what the code cannot tell you. Skip it for a small refinement whose brief already answers them. Pages look empty most often because the content was guessed, so ask for it.

### 2. Shape

Write the **spatial thesis** before any code, in the reply, short:

- **Job**: who is here and what they came to find out, in one sentence.
- **Primary action**: the one thing we want them to do next, and why that one.
- **Hierarchy**: what leads, what supports, what can go.
- **States**: the ones this surface needs, with the extremes (one project, many; a very long title).
- **Sections**: each one, its one job and what is on it. Budget the first screen in pixels at **1440x780** and **1920x930** (Viktor's real windows): what the page is about and its main action must be on it. Pages scroll normally. What does not fit is cut, rearranged or moved lower, before any code.
- **Container** (`craft.md` "Containers"): cards, one panel split by lines, plain sections on the canvas, or a band, and why it suits this content.
- **Space budget**: for each section, roughly what share of visitors need it, and the space it gets in return.
- **Wireframes** (a redesign, or a refinement that moves things): ASCII at desktop and phone width.
- **Six to ten concepts** (a redesign; three are enough for a small fix): one or two lines each, from safe to bold to unexpected. They differ in structure and container, not only in styling. The safe one wins only with a stated reason.
- **Concept pick, two rounds** (`reference/previews.md`). **Round 1, sketches:** every concept's first screen as grey boxes on one sheet, no repo code; he picks a direction. **Round 2, detail:** four to six variations of that direction, built in our real components behind a dev-only `?concept=` switch; he picks the one to build. Send the pictures into the chat before asking, and recommend one with the reason. Change real code only after the round-2 pick.
- **The one bold move** (redesign only): spend boldness in one place, make it specific to Viktor (his terminal prompt, a system he runs, a real project screen), never decoration, and put it on the first screen.

For a **redesign**, get two independent views first: spawn two agents in parallel, one with a layout and visual lens and one with a visitor lens (a hiring manager with one minute). Give each the files to read and the complaint, not your own idea. Merge what both agree on; decide the rest yourself.

**Mirror check**: read `reference/tells.md` and test the thesis against it. Any part that is a default rather than a choice for this brief gets revised; say what you changed.

Done when the thesis names the primary action, every state and every section, and, for a redesign, has both wireframes and Viktor's round-2 pick.

### 3. Build

- Read `reference/craft.md` and `reference/states.md` right before editing.
- Use a shared component when it serves the thesis. When it is weak, improve it in place (check every page that uses it) or build a new one in `components/ui/`. One component, one job.
- Copy follows `reference/copy.md`. New facts go in `constants/`.
- A new page has its `SEOHead`, its structured data (`utils/structuredData.ts`) and, if public, its place in `sitemap.xml.tsx`. A page keeps one h1, and its text does not change by accident.
- Do not add a UI library or a font without asking Viktor.
- A picture must do a job (a real screen of a real project), never decoration. Ask Viktor for it; never pass off a generated picture as real work.

Done when it type-checks, ESLint and Prettier are clean, and `git grep -n DESIGN-CONCEPT -- frontend` is empty.

### 4. Look

Read `reference/verify.md`, then check in the real browser: 1440 and 390 (plus 768), light and dark, every reachable state, a keyboard tab-through, the console. Judge the screenshots, not the code you remember writing, and measure with `reference/audit.js` at each width.

Done when you have saved screenshots of each, the audit output with every finding fixed or explained, a tab-through result, a clean console, and a list of anything you could not check.

### 5. Critique

Write a **ROUND** block from `reference/critique.md` in the reply, every time. Fix only its three worst problems, in the fixed order, then look and measure again. Stop when every pass scores 3 or more and no cap applies, or after 3 rounds; if the bar is not met by then, say so plainly.

Before shipping, look for the one accessory that adds the least and remove it; say what you removed, or that nothing could go.

For a redesign, run the independent review in `reference/critique.md` and fix its Blockers and Highs. Your own ROUND alone never closes a redesign.

### 6. Report

In the reply, short and plain:

- What changed and why, as bullets, with the before and after pictures.
- The final ROUND score line (the judge's, for a redesign), and anything not verified.
- Decisions for Viktor: a new token, a claim that needs a source, content only he has.

Then continue with the project's normal flow (`./scripts/check-local.sh`, `/self-review`, a PR into `preview`).

## Tools

| Tool | Use it for |
|---|---|
| Playwright MCP (`.mcp.json`, headless) | Every page here is public, so this is the default: widths, light and dark, screenshots, the audit |
| Claude in Chrome | A last look in Viktor's real browser, when he wants to watch |
| `audit.js` and axe, served from `/__design/` | Layout, holes, contrast and accessibility, measured in the page (`scripts/dev/design-tools.sh`) |
| `scripts/dev/concept_sheet.py` | Joining round-2 screenshots into one sheet |
| `frontend-design` skill (plugin) | A second opinion on direction when the concepts feel safe. The Floor and `system.md` win over it |
