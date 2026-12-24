// Local preview of the new site: node preview/serve.mjs, then open http://localhost:4321
// Loading the page first pulls the latest version of this branch, so a refresh is always current.
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { execFile } from 'node:child_process';
import { dirname, extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, 'standin');
const port = Number(process.env.PORT) || 4321;
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css', '.jpg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml' };

const pull = () => new Promise(done => {
  if (process.env.NO_PULL) return done();
  execFile('git', ['pull', '--ff-only', '--quiet'], { cwd: here, timeout: 6000 }, err => {
    if (err) console.log('Could not pull, showing the copy on disk.', err.message.split('\n')[0]);
    done();
  });
});

createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
  const file = normalize(join(root, path === '/' ? 'index.html' : path));
  if (!file.startsWith(root + sep)) { res.writeHead(403).end(); return; }
  if (path === '/') await pull();
  try {
    const body = await readFile(file);
    res.writeHead(200, { 'content-type': types[extname(file)] || 'application/octet-stream', 'cache-control': 'no-store' }).end(body);
  } catch { res.writeHead(404).end('Not found'); }
}).listen(port, '127.0.0.1', () => console.log(`Preview running at http://localhost:${port}`));
