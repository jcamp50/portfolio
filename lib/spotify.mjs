// Talks to Spotify as Jordan. Server side only: it uses the client secret.

const TOKEN_URL = 'https://accounts.spotify.com/api/token';
const API = 'https://api.spotify.com/v1';
const TIMEOUT = 6000;
const DAY = 24 * 60 * 60 * 1000;
const PICKS_PER_DAY = 25; // for all visitors together
const PLAYLIST_MAX = 1000;

export class SpotifyError extends Error {
  /** @param {'not_connected' | 'expired' | 'unavailable'} code @param {string} message */
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

async function request(url, options) {
  try {
    return await fetch(url, { cache: 'no-store', signal: AbortSignal.timeout(TIMEOUT), ...options });
  } catch (error) {
    throw new SpotifyError('unavailable', `Could not reach Spotify: ${error.message}`);
  }
}

let saved = { refresh: '', token: '', until: 0 };

async function accessToken(env) {
  const { SPOTIFY_CLIENT_ID: id, SPOTIFY_CLIENT_SECRET: secret, SPOTIFY_REFRESH_TOKEN: refresh } = env;
  if (!id || !secret || !refresh) throw new SpotifyError('not_connected', 'Spotify environment variables are missing');
  if (saved.refresh === refresh && Date.now() < saved.until) return saved.token;
  const res = await request(TOKEN_URL, {
    method: 'POST',
    headers: {
      authorization: `Basic ${Buffer.from(`${id}:${secret}`).toString('base64')}`,
      'content-type': 'application/x-www-form-urlencoded',
    },
    body: new URLSearchParams({ grant_type: 'refresh_token', refresh_token: refresh }).toString(),
  });
  const body = await res.json().catch(() => ({}));
  // Refresh tokens last 6 months from sign-in. After that only a new sign-in helps.
  if (body.error === 'invalid_grant') throw new SpotifyError('expired', 'Spotify sign-in expired: run node scripts/spotify-connect.mjs');
  if (!res.ok || !body.access_token) throw new SpotifyError('unavailable', `Spotify token request failed (${res.status})`);
  saved = { refresh, token: body.access_token, until: Date.now() + ((body.expires_in ?? 3600) - 60) * 1000 };
  return saved.token;
}

async function call(env, path, body) {
  const token = await accessToken(env);
  const res = await request(API + path, {
    method: body ? 'POST' : 'GET',
    headers: { authorization: `Bearer ${token}`, ...(body && { 'content-type': 'application/json' }) },
    body: body && JSON.stringify(body),
  });
  if (res.status === 401) saved.until = 0;
  if (!res.ok) throw new SpotifyError('unavailable', `Spotify answered ${res.status} for ${path.split('?')[0]}`);
  return res.json();
}

const toSong = (track) => ({
  uri: track.uri,
  url: track.external_urls.spotify,
  title: track.name,
  artist: track.artists.map((artist) => artist.name).join(', '),
  // Spotify lists covers largest first; 300px is plenty for the list and the player.
  cover: (track.album.images.find((image) => image.width <= 300) ?? track.album.images[0])?.url ?? null,
  seconds: Math.round(track.duration_ms / 1000),
});

/** Top songs of roughly the last four weeks, most played first. */
export async function topSongs(env = process.env) {
  const { items = [] } = await call(env, '/me/top/tracks?time_range=short_term&limit=5');
  return items.map(toSong);
}

export async function searchSongs(query, env = process.env) {
  const { tracks } = await call(env, `/search?${new URLSearchParams({ q: query, type: 'track', limit: '10' })}`);
  // The same song is often listed once per release, so keep the first of each.
  const songs = new Map();
  for (const song of tracks.items.filter(Boolean).map(toSong)) {
    const key = `${song.title} ${song.artist}`.toLowerCase();
    if (!songs.has(key)) songs.set(key, song);
  }
  return [...songs.values()].slice(0, 6);
}

/** The playlist's id. SPOTIFY_PLAYLIST can be the id or the link from Spotify's Share menu. */
export const playlistId = (env = process.env) => env.SPOTIFY_PLAYLIST?.match(/^(?:.*playlist[/:])?([A-Za-z0-9]{22})(?:\?.*)?$/)?.[1] ?? null;

/** The name of the playlist that recommendations go to, and whether the signed-in account owns it. */
export async function playlistInfo(env = process.env) {
  const [playlist, me] = await Promise.all([call(env, `/playlists/${playlistId(env)}?fields=name,owner(id)`), call(env, '/me')]);
  return { name: playlist.name, mine: playlist.owner.id === me.id };
}

/** Adds a song to the playlist. @returns {Promise<'added' | 'duplicate' | 'limit'>} */
export async function recommendSong(uri, env = process.env) {
  const id = playlistId(env);
  if (!id) throw new SpotifyError('not_connected', 'SPOTIFY_PLAYLIST is missing or is not a playlist link');
  let recent = 0;
  for (let offset = 0, total = 1; offset < total; offset += 100) {
    const page = await call(env, `/playlists/${id}/items?limit=100&offset=${offset}`);
    total = page.total;
    if (page.items.some((entry) => entry.item?.uri === uri)) return 'duplicate';
    recent += page.items.filter((entry) => Date.now() - Date.parse(entry.added_at) < DAY).length;
    if (total >= PLAYLIST_MAX) return 'limit';
  }
  if (recent >= PICKS_PER_DAY) return 'limit';
  await call(env, `/playlists/${id}/items`, { uris: [uri] });
  return 'added';
}

let latest = { id: '', count: 0, until: 0, songs: [] };

/** The newest songs in the visitors' playlist, newest first, with when each was added. Kept for a minute, to spare the Spotify quota. */
export async function recentPicks(count, env = process.env) {
  const id = playlistId(env);
  if (!id) throw new SpotifyError('not_connected', 'SPOTIFY_PLAYLIST is missing or is not a playlist link');
  if (latest.id === id && latest.count === count && Date.now() < latest.until) return latest.songs;
  const page = (offset) => call(env, `/playlists/${id}/items?limit=${count}&offset=${offset}`);
  // New songs go to the end.
  let { items, total } = await page(0);
  if (total > count) ({ items } = await page(total - count));
  const songs = items.filter((entry) => entry.item?.album).map((entry) => ({ ...toSong(entry.item), at: Date.parse(entry.added_at) })).reverse();
  latest = { id, count, until: Date.now() + 60_000, songs };
  return songs;
}
