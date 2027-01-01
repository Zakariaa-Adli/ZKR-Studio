'use strict';
// M6 UI interaction test: Denoise, TTS and Voice Profiles workspaces.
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

    // Denoise workspace
    await page.click('[data-view="audio"]');
    await page.waitForSelector('#dnPreset option[value="balanced"]');
    const dnResp = page.waitForResponse(r => r.url().includes('/jobs/denoise') && r.request().method() === 'POST');
    await page.click('[data-job="denoise"]');
    await dnResp;
    await page.waitForFunction(() => document.querySelector('#denoiseReport')?.textContent.includes('LUFS'), { timeout: 120000 });
    const denoiseText = await page.evaluate(() => document.querySelector('#denoiseReport').textContent);
    await page.screenshot({ path: path.join(OUT, '08-denoise-rtl.png') });

    // TTS workspace
    await page.click('[data-view="tts"]');
    await page.waitForSelector('#ttsLang option[value="ar"]');
    await page.evaluate(() => { const t = document.querySelector('#ttsText'); t.value = 'مرحباً بكم في استوديو ZKR'; t.dispatchEvent(new Event('input', { bubbles: true })); });
    const ttsResp = page.waitForResponse(r => r.url().includes('/jobs/tts') && r.request().method() === 'POST');
    await page.click('[data-job="tts"]');
    await ttsResp;
    await page.waitForFunction(() => document.querySelector('#ttsPanel')?.textContent.includes('AI-generated'), { timeout: 120000 });
    const ttsText = await page.evaluate(() => document.querySelector('#ttsPanel').textContent);
    const insResp = page.waitForResponse(r => r.url().includes('/tts/insert') && r.request().method() === 'POST');
    await page.click('[data-action="tts-insert"]');
    await insResp;
    await page.screenshot({ path: path.join(OUT, '09-tts-rtl.png') });

    // Voice Profiles workspace (consent-gated)
    await page.click('[data-view="profiles"]');
    await page.waitForSelector('#vpConsent');
    await page.type('#vpName', 'صوتي الشخصي');
    await page.type('#vpPurpose', 'تعليق صوتي لمشاريعي');
    await page.type('#vpStatement', 'أؤكد أن هذا صوتي وأوافق على حفظ ملف الموافقة محلياً.');
    await page.click('#vpConsent');
    const profResp = page.waitForResponse(r => r.url().includes('/voice-profiles') && r.request().method() === 'POST');
    await page.click('[data-action="profile-create"]');
    await profResp;
    await page.waitForFunction(() => document.querySelector('#profilesPanel')?.textContent.includes('صوتي الشخصي'));
    const profilesText = await page.evaluate(() => document.querySelector('#profilesPanel').textContent);
    await page.screenshot({ path: path.join(OUT, '10-profiles-rtl.png') });

    const audit = await page.evaluate(() => ({
      dir: document.documentElement.dir,
      overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      unnamed: Array.from(document.querySelectorAll('button')).filter(b => !b.textContent.trim() && !b.getAttribute('aria-label')).length,
    }));
    process.stdout.write(JSON.stringify({ denoiseText, ttsText, profilesText, audit, errors,
                                          screenshots: fs.readdirSync(OUT).sort() }, null, 2) + '\n');
    if (errors.length) process.exitCode = 2;
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); console.error('ERRORS:', errors); process.exit(1); });
