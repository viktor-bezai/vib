# States

A component missing a state is not finished. List the states in the thesis (step 2), build each one, and look at each one (step 4).

## Control states (every interactive element)

| State | Rule |
|---|---|
| Default | Looks clickable: a button looks like a button, a card that goes somewhere is one whole link. What is not clickable (a tag, a fact card) does not react to the mouse. |
| Hover | A visible change of colour or shadow. A small move may join it, inside `prefers-reduced-motion: no-preference`. |
| Focus-visible | The 2px accent ring from `globals.css`. Never removed, unless the parent shows it (the header's terminal does). |
| Active | A press response, at least a darker step. |
| Current | The page you are on has `aria-current='page'` and a mark that is not only colour (the nav's underline). |
| Disabled | Rare. Say why near it, or keep it enabled and explain on click. |
| Loading | A button that starts work keeps its label and width and shows progress. No double submit. |
| Error | Next to the field, in words. On submit, focus moves to the first error. |
| Announce | A change that appears without navigation sits in `role='status'`, so a screen reader hears it. |

## Content states

Today's pages are built from `constants/`, so nothing loads. Check the **extremes** instead: one project and ten, a job with one highlight and with eight, the longest title at 390px, a stack of twenty tags.

A view that does load data also needs:

| State | What it shows |
|---|---|
| **Loading** | A placeholder in the final shape and size, so nothing jumps. |
| **Empty** | One line on what will be here, plus one action. |
| **Error** | What happened in plain words and a retry. No raw error text. |
| **Done** | The real content. |

**The resume download** leaves the page, so its failure is a bare API error. When you touch that button, check what a visitor sees if the file is missing.

## Forms (none yet)

- A visible label for every field; a placeholder is an example, never the label.
- The right input type and `autoComplete`, so phones show the right keyboard. Text at least 16px on phones.
- Validate on blur or submit, not on every key. Keep what the visitor typed after an error.

## Colour scheme

Every state exists in light and dark. Hover states are the ones that get forgotten: check the text on a filled hover in both.
