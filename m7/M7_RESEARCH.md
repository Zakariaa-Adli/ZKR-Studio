# ZKR Studio — M7 Research: Premium Platform Design

| Field | Value |
| --- | --- |
| Date | 2027-01-02 |
| Baseline | `origin/main` @ `76e4d3b` (M6 merged by owner as PR #7; brief was written while PR #7 was still open) |
| Branch | `m7/premium-platform` (local commits only; no push/PR without owner authorization) |
| Mode | Operate (professional desktop creative tool) |

## 1. Repository inspection (evidence before design)

Inspected: `DESIGN.md` (M3 direction), `zkr/ui/{index.html, app.js (800 lines), app.css (225), tokens.css, icons.js, api.js}`, all M3/M5/M6 UI browser tests and screenshots, `README.md` (340+ lines), milestone reports M1–M6, licence registry (42 entries).

| # | Finding (with location) | Severity |
| --- | --- | --- |
| F1 | Flat 12-item rail, one label (`index.html:27-39`): Create, Creative, Audio and Deliver workflows are indistinguishable; discoverability is poor for a 12-workspace product. | MEDIUM |
| F2 | Collapsed rail ≤860px hides `.label` with `display:none` (`app.css:217`) and nav buttons carry no `aria-label` → accessible name disappears on narrow widths. | HIGH (a11y trigger) |
| F3 | Controls are 34px tall (`tokens.css:69`, `app.css:85`); below the 44px touch-target floor required by the permanent design system. | MEDIUM |
| F4 | Rail footer contains stray non-Arabic glyphs `离线 · OFFLINE FIRST` (`index.html:40`) — copy defect. | LOW |
| F5 | Empty states are bare muted paragraphs (projects `app.js:153`, profiles, TTS, denoise panels) with no icon, explanation or next action. | MEDIUM |
| F6 | No keyboard path beyond Tab: no rail arrow-key navigation, no quick-nav palette, though the product is a daily-use desktop tool (Raycast/Linear pattern). | MEDIUM |
| F7 | No press feedback and only hover transitions; view changes are abrupt despite the 120 ms functional-motion budget already declared in `DESIGN.md:19`. | LOW |
| F8 | Brand is plain text (`index.html:15`); no ownable ZKR mark — screenshot recognition is weak. | LOW |
| F9 | `README.md` is a 340-line technical report; first-screen value proposition, screenshot and quick-start are buried. | MEDIUM |
| F10 | No `docs/assets/` screenshot set; per-milestone screenshots are scattered across `m3/`, `m5/`, `m6/` results. | LOW |

Preserved strengths (not to regress): logical properties/RTL mirroring, hairline borders, tabular timecodes, single accent, reduced-motion guard, skip link, `role=status/alert`, native elements only, focus moved to `<main>` on navigate (`app.js:132`).

## 2. Contemporary pattern research

Live web search was unavailable in this environment (HTTP 402 from the search provider), so patterns below are drawn from the installed design-skill collections (`C:\Users\admin\Documents\My skills\`: Impeccable, Emil Kowalski, Jakub Krehel specialists) and established product knowledge of the named references. No screenshots or brand assets were copied; patterns only.

| Reference | Pattern adopted for ZKR | Pattern deliberately not copied |
| --- | --- | --- |
| Linear | Grouped, quiet navigation; keyboard-first operation; dense but calm lists; visible focus | Marketing-page hero patterns (wrong surface) |
| Raycast | Command palette as the fast path for frequent destinations; instant open, no entrance animation on keyboard-invoked UI | Gamified streaks/confetti |
| Figma | Tool-grouped panels, hairline separators, precise numeric readouts | Infinite-canvas chrome (not an editor canvas here) |
| Framer | Near-zero motion budget; 120–200 ms ease-out transitions only where state changes | Scroll-jacking / parallax |
| Runway | Media-first workspace: preview is the hero, chrome recedes | Generous marketing whitespace in an operate surface |

Cross-cutting rules applied (Emil Kowalski framework): never animate keyboard-initiated actions beyond instant feedback; ease-out for entrances, never ease-in; UI transitions < 300 ms; `transform`/`opacity` only; `:active` press feedback `scale(0.98)`; hover gated behind `@media (hover: hover)`; all motion inside `prefers-reduced-motion: no-preference`.

## 3. Skills discovered and used

| Skill | Role in M7 |
| --- | --- |
| `impeccable` (Apache-2.0) | Core direction: Operate mode, anti-template rules, audit-before-polish |
| `emil-design-eng` (MIT) | Motion values: durations, easing curves, press feedback, reduced-motion handling |
| `better-interface` (MIT) | Cross-discipline review order (a11y → layout → writing → typography → colors → ui → motion) and severity triggers |
| `better-accessibility`, `better-layout`, `better-typography`, `better-colors`, `better-ui`, `better-writing`, `better-motion` | Referenced as domain owners for the audit checks in M7 tests (no separate runtime dependency added) |

No new product dependencies are introduced; the UI remains vanilla ES modules with no build step.

## 4. Proposed direction (detail in `m7/M7_DESIGN.md` and `DESIGN.md` §M7)

"Calibrated instrument, ownable mark" — keep the M3 obsidian cutting room (it is already distinctive and RTL-first), and spend the M7 budget on: grouped information architecture, a geometric ZKR brand mark, 44px targets, named empty/onboarding states, a keyboard command palette, and consistent press/focus feedback. Restraint stays the differentiator; no gradients, no glass, no card tessellation.
