// Reads Jordan's recent top songs from Spotify. Server side only: it uses the client secret.
// Shared by the site (app/api/songs) and the local preview server.

const TOKEN_URL = 'https://accounts.spotify.com/api/token';
const TOP_URL = 'https://api.spotify.com/v1/me/top/tracks';
const TIMEOUT = 6000;

export class SpotifyError extends Error {
  /** @param {'not_connected' | 'expired' | 'unavailable'} code @param {string} message */
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

async function accessToken(env) {
  const { SPOTIFY_CLIENT_ID: id, SPOTIFY_CLIENT_SECRET: secret, SPOTIFY_REFRESH_TOKEN: refresh } = env;
  if (!id || !secret || !refresh) throw new SpotifyError('not_connected', 'Spotify environment variables are missing');
  const res = await fetch(TOKEN_URL, {
    method: 'POST',
    cache: 'no-store',
    signal: AbortSignal.timeout(TIMEOUT),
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
  return body.access_token;
}

/** Top songs of roughly the last four weeks, most played first. */
export async function topSongs(env = process.env, limit = 5) {
  try {
    const token = await accessToken(env);
    const res = await fetch(`${TOP_URL}?time_range=short_term&limit=${limit}`, {
      cache: 'no-store',
      signal: AbortSignal.timeout(TIMEOUT),
      headers: { authorization: `Bearer ${token}` },
    });
    if (!res.ok) throw new SpotifyError('unavailable', `Spotify top songs request failed (${res.status})`);
    const { items = [] } = await res.json();
    return items.map((track) => ({
      uri: track.uri,
      url: track.external_urls.spotify,
      title: track.name,
      artist: track.artists.map((artist) => artist.name).join(', '),
      // Spotify lists covers largest first; 300px is plenty for the list and the player.
      cover: (track.album.images.find((image) => image.width <= 300) ?? track.album.images[0])?.url ?? null,
      seconds: Math.round(track.duration_ms / 1000),
    }));
  } catch (error) {
    if (error instanceof SpotifyError) throw error;
    throw new SpotifyError('unavailable', `Could not reach Spotify: ${error.message}`);
  }
}
