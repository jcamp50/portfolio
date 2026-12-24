// The site's song API, shared by Next (app/api/songs) and the local preview server.
//   GET  /api/songs              Jordan's top songs
//   GET  /api/songs/search?q=    songs to pick from
//   POST /api/songs/recommend    { uri } adds a song to the visitors' playlist
import { SpotifyError, recommendSong, searchSongs, topSongs } from './spotify.mjs';

const DAY = 24 * 60 * 60;
const PICKS = 3; // per visitor per day

const reply = (body, status = 200, cache = 'no-store') => Response.json(body, { status, headers: { 'cache-control': cache } });

// Kept in memory, so each server counts for itself. The playlist's own daily limit is the hard stop.
const seen = new Map();
function used(key, seconds, add = 0) {
  const now = Date.now();
  if (seen.size > 5000) for (const [k, v] of seen) if (v.until < now) seen.delete(k);
  let entry = seen.get(key);
  if (!entry || entry.until < now) seen.set(key, (entry = { count: 0, until: now + seconds * 1000 }));
  return (entry.count += add);
}

async function recommend(request, visitor) {
  const { headers } = request;
  // Only this site's own pages may add songs.
  const origin = headers.get('origin');
  if (!origin || !URL.canParse(origin) || new URL(origin).host !== headers.get('host')) return reply({ error: 'forbidden' }, 403);
  const { uri } = (await request.json().catch(() => null)) ?? {};
  if (typeof uri !== 'string' || !/^spotify:track:[A-Za-z0-9]{22}$/.test(uri)) return reply({ error: 'bad_request' }, 400);

  const cookie = Number(headers.get('cookie')?.match(/(?:^|;\s*)picks=(\d+)/)?.[1] ?? 0);
  const count = Math.max(cookie, used(`pick ${visitor}`, DAY));
  if (count >= PICKS) return reply({ result: 'limit' });
  const result = await recommendSong(uri);
  const response = reply({ result });
  if (result === 'added') {
    used(`pick ${visitor}`, DAY, 1);
    const secure = headers.get('x-forwarded-proto') === 'https' ? '; Secure' : '';
    response.headers.set('set-cookie', `picks=${count + 1}; Path=/api/songs; Max-Age=${DAY}; HttpOnly; SameSite=Strict${secure}`);
  }
  return response;
}

/** @param {Request} request @returns {Promise<Response>} */
export async function handleSongs(request) {
  const url = new URL(request.url);
  const route = `${request.method} ${url.pathname.replace(/\/$/, '')}`;
  const visitor = request.headers.get('x-forwarded-for')?.split(',')[0].trim() || 'local';
  try {
    // The edge keeps answers for an hour, so visitors don't each use up the Spotify quota.
    if (route === 'GET /api/songs') return reply({ songs: await topSongs() }, 200, 'public, s-maxage=3600, stale-while-revalidate=3600');
    if (route === 'GET /api/songs/search') {
      const query = (url.searchParams.get('q') ?? '').trim().slice(0, 100);
      if (!query) return reply({ songs: [] });
      if (used(`search ${visitor}`, 60, 1) > 40) return reply({ error: 'slow_down' }, 429);
      return reply({ songs: await searchSongs(query) }, 200, 'public, s-maxage=3600');
    }
    if (route === 'POST /api/songs/recommend') return await recommend(request, visitor);
    return reply({ error: 'not_found' }, 404);
  } catch (error) {
    console.error('[spotify]', error.message);
    return reply({ error: error instanceof SpotifyError ? error.code : 'unavailable' }, 503, request.method === 'GET' ? 'public, s-maxage=60' : 'no-store');
  }
}
