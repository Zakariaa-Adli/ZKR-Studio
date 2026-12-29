'use strict';
// ZKR Studio M1: pure-frame(t) Chrome capture benchmark. Original benchmark code.
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const puppeteer = require('puppeteer-core');

const ROOT = path.resolve(__dirname, '../..');
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const args = process.argv.slice(2);
const FRAMES = Number(args[args.indexOf('--frames') + 1] || 300);
const OUT = args[args.indexOf('--out') + 1]
  ? path.resolve(args[args.indexOf('--out') + 1])
  : path.join(ROOT, 'm1', 'results', 'frames');
fs.mkdirSync(OUT, { recursive: true });

const MIME = { '.html': 'text/html; charset=utf-8', '.ttf': 'font/ttf', '.txt': 'text/plain; charset=utf-8' };
const server = http.createServer((req, res) => {
  let rel = decodeURIComponent(req.url.split('?')[0]);
  let file;
  if (rel.startsWith('/fonts/')) file = path.join(ROOT, 'm1', 'assets', 'fonts', path.basename(rel));
  else file = path.join(__dirname, rel === '/' ? 'scene.html' : rel.replace(/^\/+/, ''));
  if (!file.startsWith(__dirname) && !file.startsWith(path.join(ROOT, 'm1', 'assets', 'fonts'))) {
    res.writeHead(403); return res.end('forbidden');
  }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
    res.end(data);
  });
});

const sha = (buf) => crypto.createHash('sha256').update(buf).digest('hex');

async function main() {
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;
  const url = `http://127.0.0.1:${port}/scene.html`;
  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: true,
    args: ['--disable-gpu', '--disable-dev-shm-usage', '--force-color-profile=srgb', '--hide-scrollbars'],
  });
  const profiles = [
    { name: 'proxy_360x640', w: 360, h: 640 },
    { name: 'draft_720x1280', w: 720, h: 1280 },
    { name: 'final_1080x1920', w: 1080, h: 1920 },
  ];
  const results = { frames_per_profile: FRAMES, fps: 30, profiles: {}, determinism: {}, chrome: await browser.version() };
  try {
    for (const p of profiles) {
      const page = await browser.newPage();
      await page.setViewport({ width: p.w, height: p.h, deviceScaleFactor: 1 });
      await page.goto(url, { waitUntil: 'networkidle0' });
      await page.evaluate(() => window.zkrFontsReady());
      const client = await page.createCDPSession();
      const t0 = Date.now();
      let totalBytes = 0;
      const sampleIdx = new Set([0, Math.floor(FRAMES / 2), FRAMES - 1]);
      const samples = {};
      for (let i = 0; i < FRAMES; i++) {
        const t = i / 30;
        await page.evaluate((time) => window.drawZkrFrame(time), t);
        const shot = await client.send('Page.captureScreenshot', { format: 'jpeg', quality: 85 });
        const buf = Buffer.from(shot.data, 'base64');
        totalBytes += buf.length;
        if (sampleIdx.has(i)) {
          const fn = path.join(OUT, `${p.name}_f${i}.jpg`);
          fs.writeFileSync(fn, buf);
          samples[i] = sha(buf);
        }
      }
      const elapsed = (Date.now() - t0) / 1000;
      results.profiles[p.name] = {
        resolution: `${p.w}x${p.h}`,
        frames: FRAMES,
        elapsed_s: Number(elapsed.toFixed(3)),
        fps: Number((FRAMES / elapsed).toFixed(2)),
        seconds_of_video: Number((FRAMES / 30).toFixed(2)),
        predicted_60s_render_min: Number(((60 / (FRAMES / 30)) * elapsed / 60).toFixed(2)),
        avg_frame_bytes: Math.round(totalBytes / FRAMES),
        sample_sha256: samples,
      };
      await page.close();
    }
    // Determinism: re-render the three sample timestamps in a fresh page at final resolution
    const p = profiles[2];
    const page = await browser.newPage();
    await page.setViewport({ width: p.w, height: p.h, deviceScaleFactor: 1 });
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => window.zkrFontsReady());
    const client = await page.createCDPSession();
    const checks = {};
    for (const i of [0, Math.floor(FRAMES / 2), FRAMES - 1]) {
      if (i >= FRAMES) continue;
      await page.evaluate((time) => window.drawZkrFrame(time), i / 30);
      const shot = await client.send('Page.captureScreenshot', { format: 'jpeg', quality: 85 });
      const buf = Buffer.from(shot.data, 'base64');
      const fn = path.join(OUT, `repeat_final_f${i}.jpg`);
      fs.writeFileSync(fn, buf);
      checks[i] = { first_sha256: results.profiles[p.name].sample_sha256[i],
                    repeat_sha256: sha(buf), repeat_file: fn };
    }
    results.determinism = { final_profile_repeat: checks };
    await page.close();
  } finally {
    await browser.close();
    server.close();
  }
  process.stdout.write(JSON.stringify(results, null, 2) + '\n');
}

main().catch((e) => { console.error(e); server.close(); process.exit(1); });
