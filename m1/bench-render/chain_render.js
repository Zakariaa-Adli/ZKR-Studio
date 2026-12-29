'use strict';
// ZKR Studio M1 offline chain: capture timeline-driven frames with Chrome CDP.
const http = require('http');
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const ROOT = path.resolve(__dirname, '../..');
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const a = process.argv.slice(2);
const get = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 && a[i + 1] ? a[i + 1] : d; };
const W = Number(get('width', '1080'));
const H = Number(get('height', '1920'));
const FPS = Number(get('fps', '30'));
const DURATION = Number(get('duration', '20'));
const OUT = path.resolve(get('out', path.join(ROOT, 'm1', 'results', 'chain', 'frames')));
const TIMELINE = JSON.parse(fs.readFileSync(path.resolve(get('timeline')), 'utf8'));
fs.mkdirSync(OUT, { recursive: true });

const MIME = { '.html': 'text/html; charset=utf-8', '.ttf': 'font/ttf' };
const server = http.createServer((req, res) => {
  const rel = decodeURIComponent(req.url.split('?')[0]);
  const file = rel.startsWith('/fonts/')
    ? path.join(ROOT, 'm1', 'assets', 'fonts', path.basename(rel))
    : path.join(__dirname, rel === '/' ? 'scene.html' : rel.replace(/^\/+/, ''));
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
    res.end(data);
  });
});

async function main() {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${server.address().port}/scene.html`;
  const browser = await puppeteer.launch({
    executablePath: CHROME, headless: true,
    args: ['--disable-gpu', '--disable-dev-shm-usage', '--force-color-profile=srgb', '--hide-scrollbars'],
  });
  const t0 = Date.now();
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate((cards) => { window.setTimeline(cards); return window.zkrFontsReady(); }, TIMELINE);
    const client = await page.createCDPSession();
    const frames = Math.ceil(DURATION * FPS);
    for (let i = 0; i < frames; i++) {
      await page.evaluate((t) => window.drawZkrFrame(t), i / FPS);
      const shot = await client.send('Page.captureScreenshot', { format: 'jpeg', quality: 85 });
      fs.writeFileSync(path.join(OUT, String(i + 1).padStart(6, '0') + '.jpg'), Buffer.from(shot.data, 'base64'));
    }
    process.stdout.write(JSON.stringify({ frames, width: W, height: H, fps: FPS,
      elapsed_s: Number(((Date.now() - t0) / 1000).toFixed(3)) }) + '\n');
  } finally {
    await browser.close();
    server.close();
  }
}
main().catch(e => { console.error(e); server.close(); process.exit(1); });
