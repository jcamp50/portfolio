// One-time Spotify sign-in: node scripts/spotify-connect.mjs
// Needs SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in .env.local, and adds SPOTIFY_REFRESH_TOKEN to it.
// SPOTIFY_PLAYLIST, the link to the playlist for visitors' picks, can be added before or after.
// Spotify ends each sign-in after 6 months. Run this again then.
import { execFile } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { playlistId, playlistInfo, topSongs } from '../lib/spotify.mjs';

const FILE = new URL('../.env.local', import.meta.url);
const REDIRECT = 'http://127.0.0.1:8888/callback'; // must match the redirect URI in the Spotify dashboard exactly

const text = await readFile(FILE, 'utf8').catch(() => '');
const env = Object.fromEntries(
  [...text.matchAll(/^\s*(SPOTIFY_\w+)\s*=\s*(.*?)\s*$/gm)].map(([, key, value]) => [key, value.replace(/^(["'])(.*)\1$/, '$2')]),
);
if (!env.SPOTIFY_CLIENT_ID || !env.SPOTIFY_CLIENT_SECRET) {
  console.error('Add SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET to .env.local first, then run this again.');
  process.exit(1);
}

const state = randomBytes(16).toString('hex');
const login = `https://accounts.spotify.com/authorize?${new URLSearchParams({
  client_id: env.SPOTIFY_CLIENT_ID,
  response_type: 'code',
  redirect_uri: REDIRECT,
  scope: 'user-top-read playlist-read-private playlist-modify-public playlist-modify-private',
  state,
})}`;

async function finish(code) {
  const res = await fetch('https://accounts.spotify.com/api/token', {
    method: 'POST',
    headers: {
      authorization: `Basic ${Buffer.from(`${env.SPOTIFY_CLIENT_ID}:${env.SPOTIFY_CLIENT_SECRET}`).toString('base64')}`,
      'content-type': 'application/x-www-form-urlencoded',
    },
    body: new URLSearchParams({ grant_type: 'authorization_code', code, redirect_uri: REDIRECT }).toString(),
  });
  const body = await res.json().catch(() => ({}));
  if (!body.refresh_token) throw new Error(body.error_description || body.error || `Spotify answered ${res.status}`);
  const kept = text.split('\n').filter((line) => !/^\s*SPOTIFY_REFRESH_TOKEN\s*=/.test(line)).join('\n').trimEnd();
  await writeFile(FILE, `${kept}\nSPOTIFY_REFRESH_TOKEN=${body.refresh_token}\n`, { mode: 0o600 });
  env.SPOTIFY_REFRESH_TOKEN = body.refresh_token;
}

const server = createServer(async (req, res) => {
  const url = new URL(req.url, REDIRECT);
  if (url.pathname !== '/callback') return void res.writeHead(404).end();
  if (url.searchParams.get('state') !== state) return void res.writeHead(400).end('This sign-in link is out of date. Run the script again.');
  let message = 'Connected. You can close this tab.';
  try {
    if (!url.searchParams.get('code')) throw new Error(url.searchParams.get('error') || 'no code returned');
    await finish(url.searchParams.get('code'));
    const songs = await topSongs(env);
    const until = new Date();
    until.setMonth(until.getMonth() + 6);
    console.log(`\nConnected until about ${until.toDateString()}. Your top songs right now:`);
    songs.forEach((song, i) => console.log(`  ${i + 1}. ${song.title} by ${song.artist}`));
    if (!songs.length) console.log('  (Spotify returned none for the last four weeks)');
    if (!env.SPOTIFY_PLAYLIST) console.log('\nNo playlist for visitor picks yet. Add SPOTIFY_PLAYLIST to .env.local when you have one.');
    else if (!playlistId(env)) console.log('\nSPOTIFY_PLAYLIST is not a playlist link. Copy it from Share > Copy link to playlist.');
    else {
      const { name, mine } = await playlistInfo(env);
      console.log(mine ? `\nVisitor picks will go to "${name}".` : `\n"${name}" belongs to someone else, so picks can't be added. Use a playlist you made.`);
    }
  } catch (error) {
    message = 'That did not work. The terminal says why.';
    console.error(`\nSpotify sign-in failed: ${error.message}`);
    process.exitCode = 1;
  }
  res.writeHead(200, { 'content-type': 'text/plain; charset=utf-8', connection: 'close' }).end(message);
  server.close();
});
server.on('error', (error) => { console.error(`Could not start the sign-in page: ${error.message}`); process.exit(1); });
server.listen(8888, '127.0.0.1', () => {
  console.log(`Opening Spotify. If nothing opens, go to:\n${login}`);
  if (process.platform === 'darwin') execFile('open', [login], () => {});
});
