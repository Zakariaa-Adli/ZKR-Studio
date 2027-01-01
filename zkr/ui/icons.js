// Authored inline SVG icons, one consistent 1.5px stroke (DESIGN.md). No emoji or glyph icons.
const PATHS = {
  folder: '<path d="M3 6.5A1.5 1.5 0 0 1 4.5 5h4l1.5 2h5.5A1.5 1.5 0 0 1 17 8.5v8A1.5 1.5 0 0 1 15.5 18h-11A1.5 1.5 0 0 1 3 16.5z"/>',
  film: '<rect x="3" y="4" width="14" height="12" rx="1.5"/><path d="M7 4v12M13 4v12M3 8h4M3 12h4M13 8h4M13 12h4"/>',
  caption: '<rect x="3" y="5" width="14" height="10" rx="1.5"/><path d="M6.5 10h3M10.5 10h3"/>',
  steps: '<path d="M4 6h12M4 10h8M4 14h10"/><circle cx="15" cy="10" r="1.5"/>',
  export: '<path d="M10 3v9M6.5 8.5 10 12l3.5-3.5M4 14v2.5A1.5 1.5 0 0 0 5.5 18h9a1.5 1.5 0 0 0 1.5-1.5V14"/>',
  settings: '<circle cx="10" cy="10" r="2.5"/><path d="M10 3v2M10 15v2M3 10h2M15 10h2M5 5l1.5 1.5M13.5 13.5 15 15M15 5l-1.5 1.5M6.5 13.5 5 15"/>',
  undo: '<path d="M7 7 4 10l3 3M4 10h7a4 4 0 0 1 0 8H9"/>',
  redo: '<path d="M13 7l3 3-3 3M16 10H9a4 4 0 0 0 0 8h2"/>',
  play: '<path d="M6 4.5 15 10l-9 5.5z"/>',
  pause: '<path d="M7 5v10M13 5v10"/>',
  frame: '<rect x="4" y="3" width="12" height="14" rx="1.5"/><path d="M7 14h6"/>',
  plus: '<path d="M10 4v12M4 10h12"/>',
  style: '<path d="M4 5h12M4 10h8M4 15h10"/><circle cx="15" cy="10" r="2"/>',
  reframe: '<path d="M6 3H3v3M14 3h3v3M3 14v3h3M17 14v3h-3"/><rect x="7" y="7" width="6" height="6" rx="1"/>',
  motion: '<path d="M3 10h3l2-5 3 10 2-5h4"/>',
  wave: '<path d="M2 10h2l2-5 3 10 3-7 2 4 2-2h2"/>',
  mic: '<rect x="7" y="3" width="6" height="9" rx="3"/><path d="M4 10a6 6 0 0 0 12 0M10 16v2M7 18h6"/>',
  profile: '<circle cx="10" cy="7" r="3"/><path d="M4 17a6 6 0 0 1 12 0"/>',
};

export function icon(name) {
  const body = PATHS[name] || '';
  return `<svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
}

export function hydrateIcons(root = document) {
  root.querySelectorAll('.icon[data-icon]').forEach(el => {
    if (!el.dataset.done) { el.innerHTML = icon(el.dataset.icon); el.dataset.done = '1'; }
  });
}
