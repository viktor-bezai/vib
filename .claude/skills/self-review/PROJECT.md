# VIB review rules

This repo's own part of `/self-review`. `SKILL.md` is shared word for word with EnvolPrep and Egypt
(EnvolPrep's `scripts/sync-shared.sh`); everything only VIB needs lives here, each rule once. Each
section below is named in `SKILL.md`: pass it to the agent or step that names it.

## Stack

**Django 5.2 + DRF + PostgreSQL** in `backend/` (one app, `accounts`) and **Next.js 16 (pages router) + React 19 + TypeScript + CSS modules** in `frontend/`. A small personal site: who Viktor is, his projects and his resume.

## Triage areas

A false or unsourced claim on the site, personal data shown or logged.

## Focused mode

The claims rule in "Design".

## Correctness

- The resume download (`ResumeDownloadView`): a user with no resume, an unknown email, a file missing from `media/`.
- A fact changed in `constants/`: check every page, the sitemap and `utils/structuredData.ts` still read it.

## Security and privacy

PROJECT PRIVACY RULE (always [Must Fix] when violated):
- No page, API response, log line or analytics event shows personal data the site does not already show.

## Design

- Every claim on the site must be true. A new claim (experience, skill, number, date, project fact) with no source in LinkedIn or shown work: [Must Fix].
- One home for site facts: the domain, name and role in `frontend/src/constants/site.ts`, the projects in `projects.ts`, career, skills, education and languages in `profile.ts`. A fact written into a page instead: [Should Fix].
- Styles are CSS modules in `frontend/src/styles/`. A raw colour, shadow, radius or type size outside `styles/tokens.css`, or a second version of a part in `components/ui/`: [Should Fix]. The design rules live in the `/design-ux-ui` skill.
- Site text is simple English in short sentences, with "-" and never an em-dash.

## Local CI

`./scripts/check-local.sh` takes about 15 seconds. It runs Ruff, Prettier, the version check, the backend system checks, migrations check, OpenAPI schema and tests, and the frontend typecheck and ESLint. VIB has no frontend tests.

## Coverage

For frontend changes: a new page reads its facts from `constants/`, has its SEO head (`components/SEOHead.tsx`), and is in the sitemap if it is public.

## Gotchas

### Testing

- VIB keeps only necessary tests. Ask for a test only when it guards a real risk: a bug that happened, or a change to what visitors rely on (the resume download). Never ask for tests of code the PR does not change.
