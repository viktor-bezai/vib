# Critique

Run on screenshots, one pass at a time. Score each pass 0 to 4:

- **4**: nothing a designer would change.
- **3**: solid; one small soft spot.
- **2**: works, with one real problem a visitor would feel.
- **1**: a problem that hurts the job.
- **0**: broken or missing.

The bar is **3 or more on every pass, and no cap**. Score as the reviewer who did not build it; if your first score for your own work is all 4s, score again.

## Passes

1. **One second.** Glance and look away. There should be one answer to "what did you see?", and it should be the key fact or the primary action. Then five seconds as a hiring manager: who is this, and what do I do next?
2. **Squint.** Two or three masses of clearly different weight, in the thesis order.
3. **Action.** `one-accent` and `near-action`: the primary action is named for what it does and is on the phone's first screen.
4. **Space.** Groups are clear, no holes, two or three left edges.
5. **Type.** About five sizes at most, clear steps, no word alone on a last line, readable line length.
6. **Colour.** Tokens only, blue in few places, contrast passes in light and dark, no signal by colour alone.
7. **States.** Every state from the thesis exists and looks designed.
8. **Access.** Keyboard path in visual order, visible focus, 44px targets, native elements, names for icon links.
9. **Phone.** Composed for 390, not squeezed; nothing cut off at the edge.
10. **Words.** Plain English, labels say what happens, no tells from `tells.md` "Copy".
11. **Truth.** Every claim has a source, and the page proves more than it says. "Strong analytical skills" with nothing behind it scores 1.
12. **Coherence.** One family: one card style, one heading style, one way to mark the action, no tell without a reason.
13. **Character.** Would a visitor remember this page tomorrow, or know it is Viktor's without the name? A page that is only tidy scores 2.

## Caps

Caps override the scores. Any cap fails the round.

- Any Floor rule broken (`SKILL.md`): the round fails. Name the rule and set its pass to 0. A "Known gap" in `system.md` that Viktor has not decided on is named, not capped.
- A `fail` in `audit.js` `holes`: pass 4 cannot exceed 1. A `warn` hole not fixed or explained: pass 4 cannot exceed 2.
- Three or more tells visible in one screenshot: pass 12 cannot exceed 2.
- Any unexplained finding from `audit.js`: the round fails.
- A first screen that does not show what the page is about: pass 1 cannot exceed 2.
- A container that does not fit the content (`craft.md` "Containers"): pass 12 cannot exceed 2.

## The ROUND block

Write it in the reply, in exactly this shape, so rounds compare:

```
ROUND n
Verdict: recapture | rebuild | fix | ship
Seen in one second: ...
Primary action: ... (filled buttons: n)
Scores: one-second _ / squint _ / action _ / space _ / type _ / colour _ / states _ / access _ / phone _ / words _ / truth _ / coherence _ / character _
Caps: none | ...
Three worst problems (most visible first), each with the screenshot it shows in and the fix:
1. ...
2. ...
3. ...
```

**recapture**: a screenshot is not valid (images loading, motion mid-way), so take it again. **rebuild**: the structure fails and fixes will not save it; go back to step 2. **fix**: fix those three, and only those, then look again. **ship**: the bar is met.

Name problems as a designer would to a colleague, with a place and a size: "the third card sits alone, with 630px empty beside it". "Could be more polished" is not a finding.

## Fix order

Later fixes cannot rescue earlier ones: hierarchy, layout, type, colour, states and detail, motion. When removing something leaves a gap, close it or let real content take it; do not refill it with an ornament.

## Stop

At most three rounds. Stop early when a round meets the bar. If round three still fails, say so in the report with what is left; do not round up.

## Independent review

The builder grades their own work too kindly. For a redesign, after your last round spawn two agents in parallel, each isolated from your reasoning. Their verdict is the one that counts:

- **Design judge**: gets the screenshots (saved paths) at every width in light and dark, the brief, this file, and the reference picked in the intake. It does **not** get the audit output or your ROUND. It scores our build and the reference on the same passes and reports the gap. It also says whether ours could be mistaken for the reference site (a clone is a fail: take one idea, never the look). It is told that "looks fine" is not an answer: it names at least three concrete problems, or says why there are none.
- **Mechanical checker**: gets the changed files, `SKILL.md` (the Floor), `system.md`, `states.md` and `craft.md`. Returns violations with `file:line`: raw colours, a second primary button, an inline `<svg>` in a page, a fact written into a page, missing states or focus styles, non-native interactive elements, `transition: all`, movement outside `prefers-reduced-motion`, copy tells. Also what a screenshot cannot show:
  - `next/image` has a width and height; only the first-screen picture is `priority`.
  - A link to another site that opens a new tab carries `rel="noopener noreferrer"`.
  - The page has its `SEOHead`, structured data and sitemap entry; one h1; heading levels do not skip.
  - Forms: a visible label, the right `type`, `autoComplete` and `name`; paste never blocked; focus moves to the first error.

Triage as Blocker / High / Medium / Nit. Fix Blockers and Highs; list the rest in the report. If either check ran in your own context instead of an isolated agent, say so at the top of the report.
