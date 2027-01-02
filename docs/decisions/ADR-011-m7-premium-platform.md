# ADR-011 — M7 premium platform, UI/UX and presentation

| Field | Value |
| --- | --- |
| Status | Accepted (M7) |
| Date | 2027-01-02 |
| Baseline | `origin/main` @ `76e4d3b` (M6 merged as PR #7 by owner); M1–M6, 67/67 tests |
| Git rule | Local commits on `m7/premium-platform` only; no push/PR/merge without owner authorization (explicit M7 instruction) |

## Context

M3–M6 added twelve workspaces to a single flat navigation rail, 34px controls, bare empty states and a 340-line report-style README. The product functionally exceeds its presentation: architecture is sound (57-capability contract, RTL-first shell, deterministic rendering), but findability, keyboard operation and first-run guidance lag behind the capability set. Audit evidence: `m7/M7_RESEARCH.md` findings F1–F10.

## Decision

1. **Refine, don't replace.** The M3 obsidian cutting-room direction (tokens, fonts, hairlines, RTL logical properties) is retained and extended; no new fonts, colours, dependencies or build step. Per Impeccable doctrine this is Operate-mode refinement, not a replacement world.
2. **Grouped information architecture.** Rail groups Create / Creative / Audio / Deliver over the unchanged `data-view` set; every nav item gets an `aria-label` so collapsed-rail naming survives (WCAG name requirement).
3. **Keyboard-first fast path.** Native `<dialog>` command palette (Ctrl/Cmd+K, type-to-filter workspaces, arrow keys + Enter, Esc) and rail roving arrow-key focus. Keyboard-invoked UI gets no entrance animation (Emil framework).
4. **State completeness.** Named `.empty-state` component for zero-project / no-segment / no-report / no-profile conditions, plus a first-run action strip visible only with zero projects. All actions call existing endpoints.
5. **Target and motion discipline.** 44px targets under `pointer:coarse`; press feedback `scale(0.98)`; hover gated to fine pointers; all transitions inside `prefers-reduced-motion: no-preference`; durations 100–160 ms with `--ease-out: cubic-bezier(0.23,1,0.32,1)`.
6. **Presentation.** README rewritten short (wordmark, real screenshots from `docs/assets/`, features, stack, quick-start, status, founder/contact); detailed material stays in `docs/` and milestone reports.
7. **Zero backend change.** No capability, schema, service or model changes; M1–M6 regression must remain 67/67.

## Consequences

- Positive: discoverable IA, keyboard parity, accessible collapsed rail, ownable brand mark, honest first-run path, presentation-grade README.
- Negative: palette duplicates the view list (accepted: single source is the nav DOM, filtered live).
- Follow-up: owner-authorized push/PR for M7; later milestones (packaging/installer, OTIO export) unchanged.
