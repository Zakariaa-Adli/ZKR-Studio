'use strict';
// M7 UI interaction test: grouped rail, command palette, empty states, first-run, responsive.
const path = require('path');
const fs = require('fs');
const puppeteer = require(path.resolve(__dirname, '../../zkr/render/node_modules/puppeteer-core'));
const a = process.argv.slice(2);
const get = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 && a[i + 1] ? a[i + 1] : d; };
const URL = get('url');
const OUT = path.resolve(get('out'));
const CHROME = process.env.ZKR_CHROME_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
fs.mkdirSync(OUT, { recursive: true });
const errors = [];

(async () => {
  const browser = await puppeteer.launch({
    executablePath: CHROME, headless: true,
    args: ['--disable-gpu', '--disable-dev-shm-usage', '--force-color-profile=srgb', '--hide-scrollbars'],
  });
  const page = await browser.newPage();
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  page.on('response', r => { if (r.status() >= 400) errors.push(`HTTP ${r.status()} ${r.request().method()} ${r.url()}`); });
  try {
    await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });
    await page.goto(URL, { waitUntil: 'networkidle0' });

    // First-run + empty states with zero projects
    await page.waitForSelector('.first-run');
    await page.waitForSelector('.empty-state');
    await page.screenshot({ path: path.join(OUT, 'projects-first-run-rtl.png') });
    await page.click('[data-action="firstrun-focus"]');
    const focusedId = await page.evaluate(() => document.activeElement?.id);
    await page.type('#newName', 'M7 Verification');
    await page.click('#newProjectForm button[type="submit"]');
    await page.waitForSelector('#projectList .list-row');

    // Grouped rail: 4 groups, every item named (survives collapsed mode)
    const rail = await page.evaluate(() => ({
      groups: [...document.querySelectorAll('.rail-group')].map(g => g.textContent.trim()),
      items: [...document.querySelectorAll('.nav-item')].map(b => ({
        view: b.dataset.view, aria: b.getAttribute('aria-label'),
        name: (b.getAttribute('aria-label') || b.textContent).trim(),
      })),
    }));
    await page.screenshot({ path: path.join(OUT, 'projects-rtl.png') });

    // Rail arrow-key navigation (roving focus)
    await page.focus('[data-view="projects"]');
    await page.keyboard.press('ArrowDown');
    const afterArrow = await page.evaluate(() => document.activeElement?.dataset.view);

    // Denoise + TTS + Profiles empty states are named components, not bare text
    await page.click('[data-view="audio"]');
    await page.waitForFunction(() => document.querySelector('#denoiseReport .empty-state'));
    await page.click('[data-view="tts"]');
    await page.waitForFunction(() => document.querySelector('#ttsPanel .empty-state'));
    await page.screenshot({ path: path.join(OUT, 'tts-empty-rtl.png') });
    await page.click('[data-view="profiles"]');
    await page.waitForFunction(() => document.querySelector('#profilesPanel .empty-state'));
    await page.screenshot({ path: path.join(OUT, 'profiles-empty-rtl.png') });

    // Command palette: Ctrl+K, filter, Enter navigates (instant open)
    await page.keyboard.down('Control');
    await page.keyboard.press('k');
    await page.keyboard.up('Control');
    await page.waitForSelector('#paletteDialog[open]');
    await page.type('#paletteInput', 'tts');
    await page.waitForSelector('.palette-item[data-palette-view="tts"]');
    await page.screenshot({ path: path.join(OUT, 'palette-rtl.png') });
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => document.querySelector('#view-tts')?.classList.contains('active'));
    const paletteView = await page.evaluate(() => document.querySelector('.view.active')?.id);

    // Responsive: tablet + mobile overflow and naming audits
    const audits = {};
    for (const [name, w, h] of [['tablet', 1024, 768], ['mobile', 390, 844]]) {
      await page.setViewport({ width: w, height: h, deviceScaleFactor: 1 });
      await new Promise(r => setTimeout(r, 350));
      audits[name] = await page.evaluate(() => ({
        overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
        unnamed: [...document.querySelectorAll('button')].filter(b => !(b.getAttribute('aria-label') || '').trim() && !b.textContent.trim()).length,
        navCollapsed: getComputedStyle(document.querySelector('.rail-group')).display === 'none',
      }));
      if (name === 'mobile') {
        await page.click('[data-view="projects"]');
        await page.waitForFunction(() => document.querySelector('#view-projects')?.classList.contains('active'));
        await page.screenshot({ path: path.join(OUT, 'projects-mobile.png') });
      }
    }
    await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });

    const audit = await page.evaluate(() => ({
      dir: document.documentElement.dir,
      overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      unnamed: [...document.querySelectorAll('button')].filter(b => !(b.getAttribute('aria-label') || '').trim() && !b.textContent.trim()).length,
      brandMark: !!document.querySelector('.brand-mark'),
    }));
    process.stdout.write(JSON.stringify({ focusedId, rail, afterArrow, paletteView, audits, audit, errors,
                                          screenshots: fs.readdirSync(OUT).sort() }, null, 2) + '\n');
    if (errors.length) process.exitCode = 2;
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); console.error('ERRORS:', errors); process.exit(1); });
