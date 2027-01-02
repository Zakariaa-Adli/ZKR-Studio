# ZKR Studio — M7 Premium Platform Design

| Field | Value |
| --- | --- |
| Mode | Operate (daily-use professional desktop creative tool) |
| Research | `m7/M7_RESEARCH.md` (findings F1–F10) |
| Decision record | `docs/decisions/ADR-011-m7-premium-platform.md` |
| Constraint | No backend/capability change; all existing selectors, `data-view` values and flows preserved |

## 1. Creative answers (DESIGN_INTELLIGENCE §3)

1. **Audience:** the same single creator as M3 — Arabic/Darija/French/English talking-head video, long focused sessions on a 16 GB laptop.
2. **Feeling:** quiet professional confidence — a calibrated instrument that disappears, leaving the 9:16 frame.
3. **Differentiator:** Arabic-first RTL precision instrument with tabular measurement everywhere; no other tool in its class shows verified loudness/RTF readouts inline.
4. **Concept:** "Obsidian instrument, ownable mark" — M3 cutting room, now with grouped architecture and a geometric Z monogram.
5. **Fonts:** unchanged (IBM Plex Sans Arabic + Inter Variable, OFL-1.1, pinned by render parity). Typography work is scale/weight discipline only.
6. **Palette:** unchanged named tokens; two supporting tokens added (`--border-strong` for focus/hover boundaries, `--surface-hover`).
7. **Composition:** grouped rail (Create / Creative / Audio / Deliver), 52px toolbar with pressable quick-nav, leakage-free 44px coarse-pointer targets.
8. **Signature:** the ZKR monogram (SVG: double-rule Z in a hairline square) beside the wordmark; accent start-bar on the active nav item.
9. **Motion:** 120 ms opacity-only view settle, 100 ms ease-out hover, `scale(0.98)` press, all inside `prefers-reduced-motion: no-preference`; palette opens instantly (keyboard-invoked).
10. **Anti-generic:** no gradients/glass/card trios/eyebrow labels/numbered decoration/preview-fake controls. Boldness budget is spent only on hierarchy and the mark.

## 2. Information architecture

| Group | Views (unchanged `data-view`) |
| --- | --- |
| Create | `projects` · `media` |
| Creative | `captions` · `style` · `reframe` · `motion` |
| Audio | `audio` (Denoise) · `tts` · `profiles` |
| Deliver | `pipeline` · `export` · `settings` |

Every nav button gains an `aria-label` (fixes F2 collapsed-rail naming). Group labels are visual structure (`<div class="rail-group">`), hidden in collapsed mode.

## 3. Interaction additions (all real, backend-backed)

- **Command palette** (`<dialog>`): Ctrl/Cmd+K or toolbar button opens; type-to-filter over the 12 workspaces; ↑/↓ + Enter navigates; Esc closes (native dialog). No animation on open.
- **Rail arrow keys**: ↑/↓ move between nav items (roving focus, standard toolbar pattern).
- **Empty-state component** (`.empty-state`): icon, title, one-line guidance, optional action — used for projects (no projects), TTS segments, denoise report, voice profiles.
- **First-run strip**: shown on Projects only when zero projects exist — three sequential actions (New project → Import media → Process) wired to real controls; disappears once a project exists.
- **Press feedback**: `:active { transform: scale(0.98) }` on `.btn`/`.nav-item` under `prefers-reduced-motion: no-preference`.

## 4. Token/motion additions (tokens.css)

`--border-strong`, `--surface-hover`, `--ease-out: cubic-bezier(0.23,1,0.32,1)`, `--dur-fast:100ms`, `--dur-med:160ms`, `--shadow-pop` (toast/dialog only), `--radius-pop:12px`. Touch targets: `@media (pointer:coarse)` → min-height 44px on controls/nav.

## 5. Verification contract

M7 browser test drives: grouped nav + `aria-label`s, palette open/filter/navigate, empty-state rendering with zero projects, rail arrow navigation, responsive overflow at 1440/1024/390, unnamed-control audit, console/network cleanliness — plus the full M1–M6 regression (67 tests) untouched.
