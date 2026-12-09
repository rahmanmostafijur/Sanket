# Product

## Platform

web

A responsive single-page web application (React, served as static files behind an API). It is used on desktop browsers and on phones. There is no native app and no browser extension.

## Users

Job seekers who look for work in the international remote technology market, and a smaller group who look for roles in Bangladesh. They are usually experienced enough to know what they want, are often applying to many listings at once, and are tired of boards that bury relevant roles under paid placements and duplicates. They read English. They use the product in short, repeated sessions: check what is new, judge a few listings quickly, save the promising ones, and go to the original listing to apply.

Two states of the same person matter:

- A visitor with no account, who only wants to browse and search listings.
- A signed-in user with a matching profile (skills, preferences, optionally a career history), who wants the list ordered by how well each job fits them.

## Product Purpose

Sanket collects job listings from public sources, normalises them, and ranks them against what a person tells it about themselves. It exists to answer one question well: which of today's listings are worth this person's time, and why.

Success looks like a user who reaches a short, trustworthy list, understands why each job is on it, and clicks through to the employer's own listing with confidence.

## Positioning

Sanket is a search and matching tool, not a job board and not a recruiter. It does not host applications, take fees from employers, or sell visibility. It sends people to the original listing and gets out of the way.

What makes it different from a general board:

- The order of results is an honest estimate of relevance. Nothing is ranked higher because someone paid.
- Every job links to its original listing at the source.
- It asks for little personal data and says plainly what it keeps.

## Operating Context

- The interface is English only.
- Dark first: one dark theme with a lime accent. There is no light theme to keep in sync.
- The audience is spread across time zones and often on mid-range phones and variable connections, so pages must stay light and readable at 390 px width.
- Listings come from several public feeds and boards. Their quality, freshness and completeness vary, and the product must show that variation honestly instead of hiding it.
- Some matching features depend on an external language model and may be unavailable at times. The interface must degrade to plain search and say so.
- Visitors can browse without signing in. An account adds saved jobs, a matching profile, a career profile, live matches and settings.

## Capabilities and Constraints

Capabilities visible in the interface:

- Overview of the market and of the user's matches.
- Discover: keyword search and filtering across all listings.
- Job detail with the match explanation and a link to the original listing.
- Matching profile: skills, preferences and constraints used for ranking.
- Career profile: summary, experience, education, skills and similar sections, filled by hand or by importing a CV.
- Saved jobs.
- Live matches: newly arrived listings that fit the profile.
- Settings, including account and data controls (export, delete account).
- Public pages: About, Contact, Privacy Policy, Terms. There is no FAQ page.
- Email and password accounts, with password reset by email.

Constraints:

- The text of an imported CV is never stored. It is read to fill the profile form and then discarded.
- Personal data is kept to the minimum the features need.
- No paid placement, sponsored listings or advertising.
- The product never applies on the user's behalf.

## Brand Commitments

- Language: English only.
- Theme: dark first, near-black navy surfaces with a single lime accent (`#b8f36b`). Colour carries meaning; the accent marks primary actions, the focus ring and positive match signals.
- Typeface: Geist for text and Geist Mono for numbers and code, both loaded as variable fonts.
- Component style: shadcn-style components built on Radix primitives, restyled with the product's own tokens.
- Voice: plain, specific and calm. It states what happened and what the user can do next. It does not oversell matches or use urgency.
- Names: the product is "Sanket" in prose. The wordmark is the name followed by a lime full stop beside a concentric-rings mark.

## Evidence on Hand

- Design tokens and base styles: `frontend/src/index.css`.
- Component source: `frontend/src/components/` (layout, ui) and `frontend/src/pages/`.
- Navigation and route structure: `frontend/src/components/layout/nav.ts`, `publicLinks.ts`, `frontend/src/App.tsx`.
- Design system description: `DESIGN.md`.
- Backend behaviour and data handling: `README.md`, `docs/`, `backend/`.
- No usability research, analytics, or user interviews are recorded in the repository.

Open decisions (not settled in the repository):

- Legal owner and contact details on the Terms and Privacy pages are still placeholders.
- Whether to add a FAQ page.
- Whether a light theme will ever be offered.
- Whether Bangladeshi listings get their own filter or section, or stay mixed with the rest.

## Product Principles

1. **Honest relevance.** Ranking reflects fit, never payment. If a score or an explanation is uncertain, say so.
2. **Always the original listing.** Every job links to where it was published. Sanket never replaces the source.
3. **Minimal personal data.** Ask only for what a feature needs, show what is stored, and let people export or delete it.
4. **The CV text is never stored.** Importing a CV fills a form the user reviews. The document text does not persist.
5. **Explain, don't decorate.** Every match shows why it matched. Visual weight goes to the decision (read, save, open the original), not to ornament.
6. **Degrade honestly.** When a source, a feature or the service is unavailable, say what is missing and what still works.

## Accessibility & Inclusion

- Target: WCAG 2.2 level AA for text contrast, focus visibility, keyboard operation and labelled controls.
- All interactive elements must be reachable and operable by keyboard, with a visible focus ring (2 px lime outline, 2 px offset).
- Motion is optional: the interface respects the system reduced-motion setting and offers its own motion preference in Settings.
- Touch targets on phones should be at least 40 px; small text links are a known gap to close.
- The audience reads English as a first or second language, so copy uses short sentences and avoids idiom and jargon.
- Colour is never the only carrier of meaning: statuses also use text or icons.
- Phones at 390 px wide are a first-class layout, not a fallback.
