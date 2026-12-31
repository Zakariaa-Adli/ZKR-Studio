'use strict';
// M5 UI interaction test on the real ZKR Studio desktop surface via Chrome CDP.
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
  page.on('response', r => { if (r.status() >= 400) errors.push(`HTTP ${r.status()}: ${r.request().method()} ${r.url()}`); });
  try {
    await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });
    await page.goto(URL, { waitUntil: 'networkidle0' });
    await page.waitForSelector('#projectList .list-row');

    // 1. Style workspace
    await page.click('[data-view="style"]');
    await page.waitForSelector('#presetList [data-style-id="cinematic-minimal"]');
    const styleCount = await page.evaluate(() => document.querySelectorAll('#presetList [data-style-id]').length);
    const dir = await page.evaluate(() => document.documentElement.dir);
    await page.click('[data-style-id="cinematic-minimal"]');
    await page.evaluate(() => { const el = document.querySelector('#stAccent'); el.value = '#2DD4BF'; el.dispatchEvent(new Event('input', { bubbles: true })); });
    const liveAccent = await page.evaluate(() => document.querySelector('#stylePreviewCaption').style.borderInlineStart);
    await page.screenshot({ path: path.join(OUT, '05-style-rtl.png') });
    const applyResp = page.waitForResponse(r => r.url().includes('/style') && r.request().method() === 'PATCH');
    await page.click('[data-action="style-apply"]');
    await applyResp;
    const saveResp = page.waitForResponse(r => r.url().includes('/presets') && r.request().method() === 'POST');
    await page.click('[data-action="preset-save"]');
    await saveResp;

    // 2. Reframe workspace (real portrait video already analysed by backend setup)
    await page.click('[data-view="reframe"]');
    await page.waitForSelector('#reframeStatus dd');
    const reframeText = await page.evaluate(() => document.querySelector('#reframeStatus').textContent);
    const segs = await page.evaluate(() => document.querySelectorAll('#cropTrack .crop-seg').length);
    await page.screenshot({ path: path.join(OUT, '06-reframe-rtl.png') });
    await page.evaluate(() => { document.querySelector('#rfX').value = '120'; document.querySelector('#rfY').value = '0'; });
    const ovResp = page.waitForResponse(r => r.url().includes('/reframe/override') && r.request().method() === 'POST');
    await page.click('[data-action="reframe-override"]');
    await ovResp;

    // 3. Motion workspace
    await page.click('[data-view="motion"]');
    await page.waitForSelector('#moPreset option[value="kinetic-accent"]');
    await page.select('#moPreset', 'kinetic-accent');
    await page.click('#moReduced');
    const moResp = page.waitForResponse(r => r.url().includes('/motion') && r.request().method() === 'PATCH');
    await page.click('[data-action="motion-save"]');
    await moResp;
    await page.screenshot({ path: path.join(OUT, '07-motion-rtl.png') });

    const audit = await page.evaluate(() => ({
      overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      unnamed: Array.from(document.querySelectorAll('button')).filter(b => !b.textContent.trim() && !b.getAttribute('aria-label')).length,
    }));
    process.stdout.write(JSON.stringify({ styleCount, dir, liveAccent, reframeText, segs, audit, errors,
                                          screenshots: fs.readdirSync(OUT).sort() }, null, 2) + '\n');
    if (errors.length) process.exitCode = 2;
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); console.error('ERRORS:', errors); process.exit(1); });
