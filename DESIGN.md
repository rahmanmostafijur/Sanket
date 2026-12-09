---
name: Sanket
description: A dark-first job-matching interface. Near-black navy surfaces, one lime accent, Geist type, calm and dense enough for scanning many listings.
colors:
  bg: "#090e17"
  sidebar: "#0a1019"
  surface: "#0f1722"
  surface-2: "#111925"
  elevated: "#172231"
  hover: "#1a2636"
  line: "#1b2636"
  line-strong: "#283649"
  fg: "#e7edf5"
  fg-2: "#c5cfdc"
  muted: "#94a3b8"
  subtle: "#66758a"
  accent: "#b8f36b"
  accent-strong: "#c9ff7f"
  accent-ink: "#0c1606"
  info: "#8aa8ff"
  violet: "#a98bff"
  amber: "#f5c451"
  danger: "#f87171"
typography:
  display:
    fontFamily: "Geist Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 32px
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: -0.03em
  display-mobile:
    fontFamily: "Geist Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: -0.03em
  title:
    fontFamily: "Geist Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: -0.01em
  body:
    fontFamily: "Geist Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.5
  lead:
    fontFamily: "Geist Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Geist Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 1.4
  caption:
    fontFamily: "Geist Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 1.4
  micro:
    fontFamily: "Geist Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 1.2
  mono:
    fontFamily: "Geist Mono Variable, ui-monospace, SFMono-Regular, monospace"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 1.5
rounded:
  chip: 6px
  button-sm: 8px
  button-md: 10px
  field: 10px
  button-lg: 12px
  card: 14px
  tile: 16px
  pill: 9999px
spacing:
  unit: 4px
  field-x: 14px
  card-pad: 16px
  header-bottom: 24px
  button-sm-x: 12px
  button-md-x: 16px
  button-lg-x: 20px
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.accent-ink}"
    typography: "{typography.body}"
    rounded: "{rounded.button-md}"
    padding: 0 16px
    height: 40px
  button-primary-hover:
    backgroundColor: "{colors.accent-strong}"
    textColor: "{colors.accent-ink}"
  button-secondary:
    backgroundColor: "{colors.elevated}"
    textColor: "{colors.fg}"
    typography: "{typography.body}"
    rounded: "{rounded.button-md}"
    padding: 0 16px
    height: 40px
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.bg}"
    typography: "{typography.body}"
    rounded: "{rounded.button-md}"
    padding: 0 16px
    height: 40px
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.fg}"
    rounded: "{rounded.card}"
    padding: 16px
  input:
    backgroundColor: "{colors.bg}"
    textColor: "{colors.fg}"
    typography: "{typography.body}"
    rounded: "{rounded.field}"
    padding: 0 14px
    height: 40px
  chip:
    backgroundColor: "#18222f"
    textColor: "{colors.fg-2}"
    typography: "{typography.caption}"
    rounded: "{rounded.chip}"
    padding: 0 10px
    height: 24px
  kbd:
    backgroundColor: "{colors.elevated}"
    textColor: "{colors.muted}"
    typography: "{typography.micro}"
    rounded: "{rounded.chip}"
    padding: 0 6px
    height: 24px
---

# Design System: Sanket

## 1. Overview

**Creative North Star: "The Night Desk"**

Sanket is a quiet working surface for people who read a lot of job listings. It behaves like a desk lamp in a dark room: everything is low and calm, and one lime light falls on the thing the user should act on. The interface is dark by decision, not as a theme option. There is one theme, no light variant, and nothing to keep in sync.

The system is dense but not busy. Listings are scanned in seconds, so the page is built from a small set of flat navy surfaces separated by hairline borders, with type doing most of the hierarchy work. Colour is rare and meaningful. Lime marks the primary action, the focus ring and positive match signals; blue, violet, amber and red are reserved for information and sources, secondary categories, caution and error.

It rejects three things: decoration that competes with a listing, urgency tricks (countdowns, pulsing badges on content, scarcity copy), and anything that looks like paid placement. Every job card looks the same regardless of who published it.

**Key Characteristics:**

- One dark theme, near-black navy base, one lime accent.
- Geist and Geist Mono as variable fonts; tight negative tracking on large headings.
- Flat surfaces with hairline borders; shadows are soft and used for lift, not decoration.
- Tailwind v4 theme tokens in `frontend/src/index.css` are the single source of colour; shadcn semantic names are mapped onto them.
- Phones at 390 px wide are a first-class layout.

See `PRODUCT.md` for who the interface is for and the principles it serves.

## 2. Colors

All colours are defined once in `@theme` in `frontend/src/index.css` and used through Tailwind utilities (`bg-surface`, `text-fg-2`, `border-line`). shadcn names (`background`, `card`, `primary`, `destructive`, `ring`, `input`, `border`) are aliases that resolve to the tokens below. In the shadcn aliasing, `accent`, `muted` and `sidebar` keep their Sanket meaning, so shadcn components that assume `bg-accent` or `bg-muted` are adapted to `bg-hover` and `bg-elevated` when they are added.

### Surfaces (darkest to lightest)

- **Page (`bg`, #090e17):** the page background and the fill of text inputs (at 60% opacity).
- **Sidebar (`sidebar`, #0a1019):** the navigation rail, one step off the page.
- **Surface (`surface`, #0f1722):** cards and panels.
- **Surface 2 (`surface-2`, #111925):** footers inside cards, nested panels.
- **Elevated (`elevated`, #172231):** secondary buttons, icon tiles, popovers, skeleton base, key caps.
- **Hover (`hover`, #1a2636):** hover and selected fill on rows and ghost buttons.
- **Line (`line`, #1b2636):** default hairline border and dividers.
- **Line strong (`line-strong`, #283649):** input borders, tile borders, popover rings.

### Text

- **Foreground (`fg`, #e7edf5):** headings and primary content.
- **Foreground 2 (`fg-2`, #c5cfdc):** body copy and chip text.
- **Muted (`muted`, #94a3b8):** descriptions, secondary content, icon colour.
- **Subtle (`subtle`, #66758a):** placeholders, footer links, separators. At 13 px on the page background it measures 4.12:1, below the 4.5:1 AA threshold for normal text, so do not use it for text the user must read.

### Accent and signal

- **Accent (`accent`, #b8f36b):** primary buttons, links on dark, focus ring (at 70%), selection tint (28%), live-status dot, saved bookmark, positive match signals.
- **Accent strong (`accent-strong`, #c9ff7f):** primary button hover.
- **Accent ink (`accent-ink`, #0c1606):** text and icons placed on the accent fill.
- **Info (`info`, #8aa8ff):** the source name that links to the original listing, neutral information, informational dots.
- **Violet (`violet`, #a98bff):** secondary category marker.
- **Amber (`amber`, #f5c451):** caution, salary icon, incomplete or stale data.
- **Danger (`danger`, #f87171):** errors, destructive actions, invalid fields (border at 60%).

### Named Rules

**The One Lime Rule.** Lime means "act here" or "this is good". Never use it as decoration, and keep to one lime-filled button per view.

**The Text-Tier Rule.** Use `fg` for what to read first, `fg-2` for body copy, `muted` for supporting text. Reserve `subtle` for placeholders and non-essential metadata; it does not meet AA for small text.

**The Token Rule.** Colour comes from a token. The current code still contains a few hard-coded values (the chip fill `#18222f`, the job-card hover fill `#111a26`, and `rgb(184 243 107 / …)` in the focus and glow styles). Treat them as debts to fold into tokens, not as patterns to copy.

## 3. Typography

**Text font:** Geist Variable, falling back to `ui-sans-serif, system-ui, sans-serif`.
**Mono font:** Geist Mono Variable, falling back to `ui-monospace, SFMono-Regular, monospace`.

Both load from `@fontsource-variable` packages. Body text is antialiased. Numbers that line up in columns or change in place use the `.tabular` helper (`font-variant-numeric: tabular-nums`).

### Scale in use

| Role | Size / weight | Where |
|---|---|---|
| Page title | 32 px (28 px below the `sm` breakpoint), 600, tracking -0.03em | `PageHeader` h1 |
| Job title (list card) | 18 px (17 px on phones), 600, tracking -0.01em | `JobCard` |
| Job title (grid card) | 15.5 px, 600 | `JobCard` grid |
| Card or section title | 15 px, 600, tracking -0.01em | `CardHeader` h2, empty-state title |
| Lead text | 15 px, 400, `muted` | page description, large button label |
| Body | 14 px, 400 | inputs, descriptions, default text |
| Label | 13 px, 500, `fg-2` | field labels (`SectionLabel`), small buttons, footer links, company line |
| Caption | 12 px, 500 | chips, badges, helper text |
| Micro | 11 px, 500 | key caps, "Match" caption under the ring |

The code uses about 28 distinct arbitrary pixel font sizes across pages (`text-[11px]` to `text-[32px]`, including half-pixel sizes such as 11.5, 12.5, 13.5 and 15.5). The table above is the intended scale; sizes outside it are drift and should be consolidated into named steps.

### Named Rules

**The Tight Heading Rule.** Headings 15 px and up carry negative tracking (-0.01em to -0.03em); body text carries none.

**The One H1 Rule.** Every page has exactly one `h1`. The page title lives in `PageHeader`; public and auth screens provide their own. At the time of writing, Sign in, Sign up, Forgot password and the 404 page have no `h1`.

## 4. Layout

**Spacing.** Tailwind's 4 px base unit. Common steps: 8, 10, 12, 16, 20, 24, 32. Cards pad 16 px (`--card-spacing`, 12 px for the small shadcn card) and job cards pad 20 px (24 px from `sm` up). Page headers sit 24 px above their content (`pb-6 pt-2`). Inputs pad 14 px horizontally. Button padding is 12, 16 and 20 px for small, medium and large.

**Shell.** Signed-in screens use `AppShell`: a fixed `Sidebar` on desktop, a `Topbar` with a menu button and the search field on phones, and a scrolling content column. Public pages use `PublicLayout` (top bar with search and Sign in, content, `Footer` with About, Contact, Privacy Policy, Terms). Auth screens use a centred card in a minimal shell with the footer links below.

**Page rhythm.** `PageHeader` (eyebrow, title, description, actions) then stacked `Card` sections separated by consistent gaps. Headers wrap, with actions dropping below the title on narrow screens.

**Responsive behaviour.** The app is designed for 390 px wide phones up to wide desktops. `body` has `overflow-x: hidden`, so any overflow is clipped silently rather than scrolled; check wide content (tables, long tokens, tag rows) by eye.

### Named Rules

**The Hairline Rule.** Separate regions with a 1 px `line` border before reaching for a shadow or a background change.

**The Wrap Rule.** Rows of chips, actions and filters wrap (`flex-wrap`); nothing scrolls sideways.

## 5. Elevation & Depth

Depth is mostly tonal: page, surface, elevated, hover. Three shadows exist.

- **Card (`--shadow-card`):** `0 1px 0 0 rgb(255 255 255 / 0.02) inset, 0 10px 30px -18px rgb(0 0 0 / 0.8)`. A faint top highlight and a soft drop. Used on `Card`.
- **Pop (`--shadow-pop`):** `0 18px 50px -12px rgb(0 0 0 / 0.75), 0 0 0 1px var(--color-line-strong)`. Menus, popovers, dialogs.
- **Glow (`--shadow-glow`):** a 1 px lime ring plus a 24 px lime halo at 35%. Used only to highlight the primary action or a focused feature, never on content.

Primary buttons also carry a soft lime halo beneath them.

### Named Rules

**The Flat Content Rule.** Job cards and list rows are flat. They change border and fill on hover and show a focus ring; lift and glow belong to controls and overlays.

## 6. Shapes

| Token | Radius | Use |
|---|---|---|
| chip | 6 px | chips, key caps |
| button-sm | 8 px | small buttons, the save bookmark button |
| button-md / field | 10 px | default buttons, text inputs |
| button-lg | 12 px | large buttons, company avatar tile |
| card | 14 px (`--radius-card`) | `Card`, job cards |
| tile | 16 px | empty-state icon tile |
| pill | fully round | badges, status dots, the 404 label |

Shape is consistent within a size: bigger controls get bigger radii. The shadcn `Card` in `components/ui/card.tsx` uses `rounded-xl` (12 px) with a ring instead of a border; the product `Card` in `primitives.tsx` is the one used by pages.

## 7. Components

### Buttons

`Button` (`components/ui/Button.tsx`), variants `primary`, `secondary`, `outline`, `ghost`, `danger`; sizes:

| Size | Height | Padding | Font | Radius |
|---|---|---|---|---|
| sm | 32 px | 12 px | 13 px | 8 px |
| md | 40 px | 16 px | 14 px | 10 px |
| lg | 48 px | 20 px | 15 px | 12 px |
| icon | 40 px square | | | |
| icon-sm | 32 px square | | | |

- **Primary:** lime fill, `accent-ink` text, lime halo; hover to `accent-strong`.
- **Secondary:** `elevated` fill, `fg` text.
- **Outline / ghost:** transparent; ghost gains the `hover` fill.
- **Danger:** `danger` fill; used for destructive confirmation only.
- **Press:** scales to 0.97 with a spring (stiffness 600, damping 30).
- **Focus:** the global 2 px lime outline at 70% with 2 px offset.
- **Disabled:** reduced opacity and no pointer cursor.

### Cards

`Card` (`components/ui/primitives.tsx`): `surface` fill, 1 px `line` border, 14 px radius, `--shadow-card`. `CardHeader` pairs a 15 px semibold `h2` (with optional leading icon) with a right-aligned action. A second, stock shadcn `Card` family (`components/ui/card.tsx`: `CardHeader`, `CardTitle`, `CardContent`, `CardFooter`) exists with a different radius and a ring instead of a border; the two should be reconciled into one.

### Inputs and fields

`Field` (`components/ui/Field.tsx`) wraps a label, control, hint and error. The shared control style: full width, 10 px radius, 1 px `line-strong` border, `bg` at 60% fill, 14 px text, 14 px horizontal padding. Focus: border becomes accent at 45% with a 3 px accent halo at 8%. Invalid (`aria-invalid="true"`): border `danger` at 60%. Placeholders use `subtle`. Related controls: password field with a show/hide toggle, month input (`MonthInput`), textarea, tag input, toggle chips and switches for preferences.

### Chips, badges and key caps

- **Chip:** 24 px high, 6 px radius, fill `#18222f`, `fg-2` text, 12 px, faint inset ring. Used for work mode, employment type, seniority, skills and locations.
- **Badge:** shadcn badge, 20 px high, fully rounded, variants default (lime), secondary, destructive, outline, ghost, link.
- **Kbd:** 24 px high, `elevated` fill, `line-strong` border, 11 px text, for keyboard hints.

### Navigation

- **Sidebar:** `sidebar` fill, product mark and wordmark at the top, links from `nav.ts` with icon and label, account block at the bottom.
- **Topbar (phones and public pages):** menu button, search field ("Search jobs with keywords"), and either the account menu or a lime Sign in button.
- **Footer:** wordmark on the left; About, Contact, Privacy Policy, Terms on the right, 13 px `subtle` text.
- **Wordmark:** concentric-rings mark in lime beside "Sanket" with a lime full stop.

### Job cards and match visuals

`JobCard` (`components/jobs/JobCard.tsx`) has two variants, `list` (default) and `grid`. Both are an `article` with a company avatar, a title that is the single link to the job detail page (its link stretches over the whole card), the source name in `info` colour linking to the original listing in a new tab with a tooltip and an external-link icon, relative posted time, chips for work mode, employment type and seniority, and salary (amber banknote icon in the grid variant). When the signed-in user's profile matched, the card also shows a coverage label and the match: a bar and percentage in the list variant, a ring and percentage in the grid variant, plus a badge from `sm` up. When there is no score, the card says how it was found: Keyword, Semantic, or Keyword + semantic. Scores appear only from a real match, never invented.

- **Save button:** 32 px square, 8 px radius, bookmark icon; saved state is lime with a faint fill; press scales to 0.85. It has an accessible name that includes the job title and `aria-pressed`. For guests it opens sign in and says "Sign in to save jobs".
- **Hover and focus:** border moves to `line-strong` and the fill lightens; keyboard focus on the title link shows a 2 px lime ring around the whole card.
- **Entrance:** 10 px rise and fade over 350 ms, staggered by 40 ms for the first eight cards.
- **Skeleton:** `JobCardSkeleton` mirrors both variants with shimmer blocks.

### States

- **Empty (`EmptyState`):** centred, 48 px icon tile (16 px radius, `line-strong` border, `elevated` fill), 15 px semibold title, 14 px `muted` description up to `max-w-sm`, optional actions. Default icon is an inbox.
- **Error (`ErrorState`):** built on `EmptyState` and tells three cases apart: authentication required (key icon, Sign in button), unreachable (unplug icon, Try again), other (circle-x icon, the server message, Try again). Development builds show credential hints; production builds do not.
- **Loading (`Skeleton`):** `elevated` to `hover` shimmer gradient at 200% width, 1.6 s linear loop; disabled under `prefers-reduced-motion`.
- **Status dot:** 8 px circle in accent, amber, danger, muted or info; the `pulse` variant (2 s ring pulse) marks live activity. The pulse animation is not currently disabled by the CSS reduced-motion query.
- **Toasts:** a small toast store with a `Toaster`, tones `success` and `error`, a title and an optional description, used for save, remove and delete confirmations and for recoverable errors.
- **404:** a card with a "404" pill, a compass tile, "This page does not exist", a hint, and a primary "Back to Overview" button.

### Motion

`motion` (Framer Motion) drives button press, card entrance and match-bar fill through a `MotionConfig` that honours either the system reduced-motion setting or the in-app motion preference. CSS keyframes: `pulse-dot` (2 s ease-in-out infinite) and `shimmer` (1.6 s linear infinite). Keep motion short, functional and subordinate to content.

## 8. Do's and Don'ts

### Do

- **Do** take colour from tokens (`bg-surface`, `text-fg-2`, `border-line`), never from raw hex.
- **Do** keep one lime-filled primary action per view.
- **Do** pair every colour signal with text or an icon (match strength, status, error).
- **Do** give every screen one `h1` and a logical heading order.
- **Do** keep touch targets at least 40 px on phones; extend the hit area of small text links and of the 32 px save button with padding.
- **Do** show empty, error and loading states with `EmptyState`, `ErrorState` and `Skeleton` instead of blank space.
- **Do** keep copy short, specific and in the user's terms: what happened, what they can do next.
- **Do** give every control a name, including icon-only buttons (`aria-label`).
- **Do** link every job to its original listing and show where it came from.

### Don't

- **Don't** use `subtle` for text the user must read; it fails AA at small sizes.
- **Don't** add a new font size or radius when an existing step fits.
- **Don't** put glow, pulse or gradient effects on job content; they would read as paid placement.
- **Don't** hide overflow with `overflow-x: hidden` and assume it fits; test at 390 px.
- **Don't** remove the focus outline; if a component needs a different ring, replace it, never delete it.
- **Don't** introduce a second card, input or chip implementation; extend the existing ones.
- **Don't** use urgency or scarcity language ("hurry", "only today") anywhere in the interface.
- **Don't** show a match score unless it came from a real match.
