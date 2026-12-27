// Takes the three pictures on /stats from the real page: node tools/stats/pictures.mjs  ->  public/stats/<sport>.webp
// Needs playwright, and the preview server running (node scripts/serve.mjs). Run it again when the robot or a set changes.
import { writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const { chromium } = createRequire(process.env.PLAYWRIGHT_DIR || import.meta.url)('playwright');
const out = fileURLToPath(new URL('../../public/stats/', import.meta.url));
const TALL = 640; // pixels from the floor to the top of my head, the same in all three

// Plays each sport up to its best moment.
const MOMENT = {
  gym: () => { for (let i = 0; i < 3; i++) __t.use('bar'); for (let i = 0; i < 500 && !(__t.gy.on && __t.gy.t > 1.35); i++) advance(1); },
  pitch: () => { __t.touchBall(); for (let i = 0; i < 900 && __t.sb.n < 4; i++) { advance(1); if (__t.sb.s === 'up' && __t.sb.T - __t.sb.t < 0.15) __t.touchBall(); } advance(5); },
  court: () => { advance(90); __t.aimShot(); while (__t.hp.u < 0.7) advance(1); __t.letFly(); for (let i = 0; i < 99 && __t.hp.s !== 'fly'; i++) advance(1); advance(2); },
};

async function take(browser, sport) {
  const page = await browser.newPage({ viewport: { width: 1700, height: 1000 } });
  // The page's clock is stepped by hand, and nothing is drawn until the end.
  await page.addInitScript(() => {
    let queue = [], ms = 0;
    window.requestAnimationFrame = (f) => queue.push(f);
    window.advance = (n) => { while (n--) { ms += 33; const now = queue; queue = []; now.forEach((f) => f(ms)); } };
    window.IntersectionObserver = class { observe() {} disconnect() {} unobserve() {} };
  });
  await page.goto('http://localhost:4321/?sharp=2');
  await page.evaluate(() => { const { r } = __t; window.realRender = r.render.bind(r); r.render = () => {}; document.getElementById('sport').scrollIntoView({ behavior: 'instant' }); });
  for (let i = 0; i < 30; i++) { await page.evaluate(() => advance(10)); await page.waitForTimeout(150); }
  for (let i = 0; i < 3 && (await page.evaluate(() => __t.mode)) !== sport; i++) await page.evaluate(() => { __t.turn(1); advance(150); });
  await page.evaluate(MOMENT[sport]);
  const picture = await page.evaluate(([tall]) => {
    __t.r.render = realRender; __t.draw();
    const from = document.getElementById('stage'), V = (y) => { const p = new THREE.Vector3(0, y, 0).project(__t.cam); return ((1 - p.y) / 2) * innerHeight * 2; };
    const k = tall / (V(0) - V(1.86)), w = Math.round(from.width * k), h = Math.round(from.height * k);
    const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d', { willReadFrequently: true }); g.imageSmoothingQuality = 'high'; g.drawImage(from, 0, 0, w, h);
    const px = g.getImageData(0, 0, w, h).data; let l = w, r = 0, t = h, b = 0;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (px[(y * w + x) * 4 + 3] > 6) { l = Math.min(l, x); r = Math.max(r, x); t = Math.min(t, y); b = Math.max(b, y); }
    const o = document.createElement('canvas'); o.width = r - l + 1; o.height = b - t + 1; o.getContext('2d').drawImage(c, -l, -t);
    const box = from.getBoundingClientRect(), me = new THREE.Vector3(0, 0, 0).project(__t.cam);
    return { url: o.toDataURL('image/webp', 0.88), size: [o.width, o.height], floor: Math.round((V(0) - box.top * 2) * k - t), me: Math.round((((me.x + 1) / 2) * innerWidth - box.left) * 2 * k - l) };
  }, [TALL]);
  writeFileSync(`${out}${sport}.webp`, Buffer.from(picture.url.split(',')[1], 'base64'));
  console.log(sport, picture.size.join(' x '), 'floor at', picture.floor, 'me at', picture.me);
  await page.close();
}

const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
await Promise.all(Object.keys(MOMENT).map((sport) => take(browser, sport)));
await browser.close();
