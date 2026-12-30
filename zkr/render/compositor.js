'use strict';
// ZKR Studio M2: deterministic Chrome CDP frame capture (original code).
const http = require('http');
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const a = process.argv.slice(2);
const get = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 && a[i + 1] ? a[i + 1] : d; };
const SCENE = path.resolve(get('scene'));
const FONTS = path.resolve(get('fonts'));
const OUT = path.resolve(get('out'));
const W = Number(get('width', '1080'));
const H = Number(get('height', '1920'));
const FPS = Number(get('fps', '30'));
const DURATION = Number(get('duration', '10'));
const QUALITY = Number(get('quality', '85'));
const FORMAT = get('format', 'jpeg');
const OMIT_BG = a.includes('--omit-background');
const CLIP_Y = Number(get('clip-y', '-1'));
const CLIP_H = Number(get('clip-h', '0'));
const TIMES = get('times', null); // comma-separated seconds for preview mode
const CHROME = process.env.ZKR_CHROME_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
fs.mkdirSync(OUT, { recursive: true });

const MIME = { '.html': 'text/html; charset=utf-8', '.ttf': 'font/ttf' };
const server = http.createServer((req, res) => {
  const rel = decodeURIComponent(req.url.split('?')[0]);
  let file;
  if (rel === '/' || rel === '/scene') file = SCENE;
  else if (rel.startsWith('/fonts/')) file = path.join(FONTS, path.basename(rel));
  else { res.writeHead(403); return res.end('forbidden'); }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
    res.end(data);
  });
});

async function main() {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${server.address().port}/scene`;
  const browser = await puppeteer.launch({
    executablePath: CHROME, headless: true,
    args: ['--disable-gpu', '--disable-dev-shm-usage', '--force-color-profile=srgb', '--hide-scrollbars'],
  });
  const t0 = Date.now();
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => window.zkrFontsReady());
    const client = await page.createCDPSession();
    if (OMIT_BG) await client.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
    const stamps = TIMES ? TIMES.split(',').map(Number) : Array.from(
      { length: Math.ceil(DURATION * FPS) }, (_, i) => i / FPS);
    for (let i = 0; i < stamps.length; i++) {
      await page.evaluate(([t, total]) => window.drawZkrFrame(t, total), [stamps[i], DURATION]);
      const opts = FORMAT === 'png'
        ? { format: 'png', omitBackground: OMIT_BG }
        : { format: 'jpeg', quality: QUALITY };
      if (CLIP_Y >= 0) opts.clip = { x: 0, y: CLIP_Y, width: W, height: CLIP_H, scale: 1 };
      const shot = await client.send('Page.captureScreenshot', opts);
      fs.writeFileSync(path.join(OUT, String(i + 1).padStart(6, '0') + '.' + (FORMAT === 'png' ? 'png' : 'jpg')),
        Buffer.from(shot.data, 'base64'));
    }
    process.stdout.write(JSON.stringify({ frames: stamps.length, width: W, height: H, fps: FPS,
      duration_s: DURATION, elapsed_s: Number(((Date.now() - t0) / 1000).toFixed(3)) }) + '\n');
  } finally {
    await browser.close();
    server.close();
  }
}
main().catch(e => { console.error(e); server.close(); process.exit(1); });
