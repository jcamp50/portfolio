// Local preview of the new site: node scripts/serve.mjs, then open http://localhost:4321
// Refresh the page to see the latest files.
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { dirname, extname, join, normalize, sep } from 'node:path';
import { Readable } from 'node:stream';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '../public');
const port = Number(process.env.PORT) || 4321;
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css', '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml' };

// Real songs and photo emails need the keys in .env.local. Without them the page keeps its sample songs and says email is off.
const keys = await readFile(join(here, '../.env.local'), 'utf8').catch(() => '');
for (const [, key, value] of keys.matchAll(/^\s*((?:SPOTIFY|RESEND|KV)_\w+|TO_EMAIL)\s*=\s*(.*?)\s*$/gm)) process.env[key] ??= value.replace(/^(["'])(.*)\1$/, '$2');
const { handleSongs } = await import('../lib/songs-api.mjs').catch(() => ({}));
const { handleFit } = await import('../lib/fit-api.mjs').catch(() => ({}));
const { handleStats } = await import('../lib/stats-api.mjs').catch(() => ({}));

createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
  const handle = path.startsWith('/api/songs') ? handleSongs : path === '/api/fit' ? handleFit : path.startsWith('/api/stats') ? handleStats : null;
  if (handle) {
    const post = req.method === 'POST';
    const answer = await handle(new Request(`http://${req.headers.host}${req.url}`, { method: req.method, headers: req.headers, ...(post && { body: Readable.toWeb(req), duplex: 'half' }) }));
    res.writeHead(answer.status, { ...Object.fromEntries(answer.headers), 'cache-control': 'no-store' }).end(await answer.text());
    return;
  }
  const file = normalize(join(root, path === '/' ? 'index.html' : path === '/stats' ? 'stats/index.html' : path));
  if (!file.startsWith(root + sep)) { res.writeHead(403).end(); return; }
  try {
    const body = await readFile(file);
    res.writeHead(200, { 'content-type': types[extname(file)] || 'application/octet-stream', 'cache-control': 'no-store' }).end(body);
  } catch { res.writeHead(404).end('Not found'); }
}).listen(port, '127.0.0.1', () => console.log(`Preview running at http://localhost:${port}`));
