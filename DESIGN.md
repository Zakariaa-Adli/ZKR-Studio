# ZKR Studio — Design Direction (M3)

| Field | Value |
| --- | --- |
| Mode | Operate (professional desktop video editor) |
| Status | Signed off for M3 implementation |
| Brand source | ZAKARIAA brand guidelines (existing user tokens); no invented logo or restricted assets |

## 1. Inspection and answers

1. **Audience:** One creator editing talking-head footage (Arabic, Darija, French, English) on an HP EliteBook 845 G8, 16 GB RAM, Windows 11. Focused, long sessions, often in a dim room.
2. **What they should feel:** Calm control and precision — the confidence of a calibrated cutting room, not the fatigue of a dashboard.
3. **Visual differentiator:** The 9:16 preview canvas is the largest, brightest object in the room; every surrounding surface is a quiet, dark instrument panel with hairline rules. Safe-zone guides are visible at all times.
4. **Central creative concept:** "Light table / cutting room" — obsidian field, exact hairline measurement, a single sky-blue focus line, tabular timecodes, Arabic RTL typography treated as primary content.
5. **Why these fonts:** IBM Plex Sans Arabic (OFL-1.1, already verified in `m1/assets/fonts/`) carries Arabic UI and captions with clean, legible letterforms; Inter Variable (OFL-1.1, same verified source) carries Latin UI and tabular timecodes. Both are pinned by the M1 rendering stack, so preview and export match. Two families, explicit roles, no synthesis.
6. **Why this palette:** The existing ZAKARIAA tokens are already validated against the dark canvas: `#070A0F` obsidian, `#101622` surface, `#161F30` elevated, `#F8FAFC` ink, `#94A3B8` muted, `#38BDF8` sky accent, `#2DD4BF` verified teal, `#F59E0B` warning. One accent for primary action and playhead; teal only for verified/QA-pass; amber only for caution. No extra brand hues.
7. **Why this composition:** Fixed desktop shell — 220px navigation rail, 52px toolbar, central workspace with a timeline strip above, a 9:16 preview canvas at the centre of gravity, and a 380px caption editor on the trailing side. Spacing groups by 8px inside / 16–24px between; hairline borders only where space alone cannot carry structure. Logical properties throughout so RTL mirrors cleanly.
8. **Signature visual element:** The vertical 9:16 frame bordered by fine safe-zone hairlines with a single sky-blue playhead and tabular timecode rail; the Arabic caption inside mirrors the final compositor output.
9. **How motion supports the story:** Only functional transitions — 120 ms ease-out on view changes, 100 ms on control press/focus, linear playhead motion during playback. All movement wrapped in `prefers-reduced-motion: no-preference`. No decorative animation.
10. **What would make it generic, and how we avoid it:** No metric card trios, no nested cards, no gradients or glass, no rounded-square icon tiles, no ALL-CAPS eyebrows, no `01 / 02 / 03` markers, no emoji icons, no decorative motion, no fake editing controls. Icons are authored inline SVGs with one consistent 1.5px stroke.

## 2. Token system

| Role | Token | Value |
| --- | --- | --- |
| Canvas | `--bg` | `#070A0F` |
| Surface | `--surface` | `#101622` |
| Elevated surface | `--surface-elevated` | `#161F30` |
| Hairline | `--border` | `#253042` |
| Primary text | `--ink` | `#F8FAFC` |
| Secondary text | `--muted` | `#94A3B8` |
| Primary accent / playhead | `--accent` | `#38BDF8` |
| Verified / pass | `--teal` | `#2DD4BF` |
| Warning / fail | `--warm` | `#F59E0B` |

Type scale (semantic, `rem`): `--text-xs 0.75`, `--text-sm 0.8125`, `--text-body 0.875`, `--text-lg 1.125`, `--text-title 1.375`; line-height 1.4–1.5; tabular numerals on all timecodes and durations; `text-align: start` throughout. Radii: 6px controls, 10px panels; one 1px border for elevation, never a border plus large soft shadow.

Spacing scale: 4 / 8 / 12 / 16 / 24 / 32 px. Grouping: 8px inside a group, ≥16px between groups.

## 3. Component architecture (vanilla ES modules, no build step)

- `zkr/ui/index.html` — semantic shell (`header`, `nav`, `main`, `aside`), RTL/LTR switch, one visible `<h1>`, skip link.
- `zkr/ui/tokens.css` — the single token source, browser surfaces (selection, caret, scrollbar, focus ring), reduced-motion guard.
- `zkr/ui/app.css` — desktop shell layout, logical properties, responsive collapse below 1180px, RTL mirror.
- `zkr/ui/app.js` — state store (single source of truth synced from `/api/projects/{id}/state`), view router, API client with bearer token, job polling, error/status announcements (`role="status"`, `role="alert"`).
- `zkr/ui/views/*.js` — projects, media/timeline, preview, caption editor, pipeline, export, settings. Each view renders into `<main>`; no component duplicates tokens.

## 4. Accessibility contract

- WCAG 2.2 AA: body/secondary text ≥4.5:1 (measured on rendered surfaces), UI boundaries/states ≥3:1, visible `:focus-visible` ring using `--accent`.
- Native elements only (`button`, `input`, `textarea`, `select`, `label`, `dialog`); every icon-only button has `aria-label`; every input has `<label for>`.
- Full keyboard operation: Tab/Shift+Tab, Space/Enter activation, Escape closes dialogs, arrow keys step playhead/caption selection; no positive `tabindex`.
- RTL verification: Arabic UI in `dir="rtl"`, logical properties, `<bdi>` on mixed-direction filenames/timecodes; keyboard and layout checked in both directions.
- Reduced motion: `@media (prefers-reduced-motion: no-preference)` wraps all transitions.

## 5. Anti-pattern register (reject in review)

Generic dashboard card grids; gradient text/backgrounds; glassmorphism; neon accents; emoji or random glyph icons; side-stripe borders; eyebrow labels; numbered section markers; decorative fade-and-slide on every view; hardcoded pixel font sizes; disabled submit buttons without validation feedback; fake timeline drag that has no backend effect.

## 6. Signed-off direction

Obsidian cutting room, 9:16 canvas as hero, hairline precision, Arabic-first typography, functional motion only. Every control maps to a real `zkr` backend operation.

## 7. M7 premium platform addendum (2027-01-02, ADR-011)

Refinement of the signed-off direction, not a replacement. Audience, fonts, palette and composition above stand; M7 adds:

- **Grouped rail:** Create (`projects`, `media`) · Creative (`captions`, `style`, `reframe`, `motion`) · Audio (`audio`, `tts`, `profiles`) · Deliver (`pipeline`, `export`, `settings`). Active item carries a 2px accent start-bar (`box-shadow: inset` with logical inline-start).
- **Brand mark:** geometric Z monogram (inline SVG, hairline square + double-rule Z) beside the wordmark; `aria-hidden`, wordmark text remains the accessible name.
- **Tokens:** `--border-strong: #3B4C66`, `--surface-hover: #1A2438`, `--ease-out: cubic-bezier(0.23,1,0.32,1)`, `--dur-fast: 100ms`, `--dur-med: 160ms`, `--shadow-pop`, `--radius-pop: 12px`. Motion values per Emil Kowalski framework; press feedback `scale(0.98)`; palette/view switches instant or ≤120 ms opacity; everything under `prefers-reduced-motion: no-preference`.
- **Targets:** 34px desktop default retained for density; `@media (pointer: coarse)` raises controls/nav/inputs to ≥44px.
- **Keyboard:** Ctrl/Cmd+K command palette (`<dialog>`, type-to-filter workspaces); rail ↑/↓ roving focus; Esc native close.
- **States:** `.empty-state` (icon + line + optional action) replaces bare muted paragraphs; first-run strip on Projects when zero projects exist.
- **Anti-patterns unchanged**, plus: no palette entrance animation (keyboard-invoked), no icon-only nav without `aria-label`. Full rationale: `m7/M7_RESEARCH.md`, `m7/M7_DESIGN.md`.
