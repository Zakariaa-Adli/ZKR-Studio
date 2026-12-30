'use strict';
// ZKR Studio M3 UI interaction test via Chrome CDP (real DOM, real API).
const path = require('path');
const fs = require('fs');
const puppeteer = require(path.resolve(__dirname, '../../zkr/render/node_modules/puppeteer-core'));

const a = process.argv.slice(2);
const get = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 && a[i + 1] ? a[i + 1] : d; };
const URL = get('url');
const OUT = path.resolve(get('out'));
const CHROME = process.env.ZKR_CHROME_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
fs.mkdirSync(OUT, { recursive: true });

let page;
const errors = [];
(async () => {
  const browser = await puppeteer.launch({
    executablePath: CHROME, headless: true,
    args: ['--disable-gpu', '--disable-dev-shm-usage', '--force-color-profile=srgb', '--hide-scrollbars'],
  });
  page = await browser.newPage();
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  page.on('response', r => { if (r.status() >= 400) errors.push(`HTTP ${r.status()}: ${r.request().method()} ${r.url()}`); });
  page.on('requestfailed', r => {
    if (r.failure()?.errorText !== 'net::ERR_ABORTED') errors.push('requestfailed: ' + r.url());
  });

  try {
    await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });
    await page.goto(URL, { waitUntil: 'networkidle0' });
    await page.waitForSelector('#projectList .list-row');
    const dir0 = await page.evaluate(() => document.documentElement.dir);
    const name0 = await page.evaluate(() => document.querySelector('#toolbarProject').textContent.trim());
    await page.screenshot({ path: path.join(OUT, '01-projects-rtl.png') });

    // Navigate to Captions via real nav button
    await page.click('[data-view="captions"]');
    await page.waitForSelector('#capList .cap-item');
    const capText0 = await page.evaluate(() => document.querySelector('#stageCaption').textContent);
    await page.screenshot({ path: path.join(OUT, '02-captions-rtl.png') });

    // Live preview sync on textarea input
    await page.focus('#capText');
    await page.evaluate(() => { const t = document.querySelector('#capText'); t.value = 'تجربة تحرير مباشر'; t.dispatchEvent(new Event('input', { bubbles: true })); });
    const live = await page.evaluate(() => document.querySelector('#stageCaption').textContent);

    // Save via real button, then undo and redo via toolbar buttons
    const saveResp = page.waitForResponse(r => r.url().includes('/captions/') && r.request().method() === 'PATCH');
    await page.click('[data-action="cap-save"]');
    await saveResp;
    await page.waitForFunction(() => document.querySelector('#capText').value === 'تجربة تحرير مباشر');
    await page.click('#btnUndo');
    await page.waitForFunction(() => document.querySelector('#capText').value !== 'تجربة تحرير مباشر');
    const afterUndo = await page.evaluate(() => document.querySelector('#capText').value);
    await page.click('#btnRedo');
    await page.waitForFunction(() => document.querySelector('#capText').value === 'تجربة تحرير مباشر');

    // Exact compositor frame
    await page.click('#btnExact');
    try {
      await page.waitForFunction(() => {
        const img = document.querySelector('#exactFrame');
        return img && !img.hidden && img.complete && img.naturalWidth > 0;
      }, { timeout: 45000 });
    } catch (err) {
      const dbg = await page.evaluate(() => ({
        toast: document.querySelector('#toast')?.textContent,
        exactHidden: document.querySelector('#exactFrame')?.hidden,
        exactSrc: document.querySelector('#exactFrame')?.src?.slice(0, 80),
        exactComplete: document.querySelector('#exactFrame')?.complete,
        exactW: document.querySelector('#exactFrame')?.naturalWidth,
        btnExactHtml: document.querySelector('#btnExact')?.outerHTML,
      }));
      console.error('EXACT_DEBUG:', JSON.stringify(dbg));
      throw err;
    }
    await page.screenshot({ path: path.join(OUT, '03-exact-frame-rtl.png') });

    // Accessibility + layout checks
    const audit = await page.evaluate(() => {
      const btns = Array.from(document.querySelectorAll('button'));
      const unnamed = btns.filter(b => !b.textContent.trim() && !b.getAttribute('aria-label')).length;
      const overflow = document.documentElement.scrollWidth > document.documentElement.clientWidth + 1;
      const capDir = document.querySelector('#stageCaption').dir;
      return { buttons: btns.length, unnamed, overflow, capDir,
               focusRing: getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() };
    });

    // Settings view + LTR override
    await page.click('[data-view="settings"]');
    await page.waitForSelector('#dirSelect');
    await page.select('#dirSelect', 'ltr');
    const dir1 = await page.evaluate(() => document.documentElement.dir);
    await page.screenshot({ path: path.join(OUT, '04-settings-ltr.png') });

    const result = { dir0, dir1, name0, capText0, live, afterUndo, audit, errors,
                     screenshots: fs.readdirSync(OUT).sort() };
    process.stdout.write(JSON.stringify(result, null, 2) + '\n');
    if (errors.length) process.exitCode = 2;
  } finally {
    await browser.close();
  }
})().catch(async e => {
  console.error(e);
  console.error('DEBUG_ERRORS:', JSON.stringify(errors));
  try {
    const dbg = await page.evaluate(() => ({
      toast: document.querySelector('#toast')?.textContent,
      exactHidden: document.querySelector('#exactFrame')?.hidden,
      exactSrc: document.querySelector('#exactFrame')?.src,
      exactComplete: document.querySelector('#exactFrame')?.complete,
      exactW: document.querySelector('#exactFrame')?.naturalWidth,
    }));
    console.error('DEBUG_DOM:', JSON.stringify(dbg));
  } catch {}
  process.exit(1);
});
