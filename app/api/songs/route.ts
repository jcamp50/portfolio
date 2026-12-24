import { NextResponse } from 'next/server';
import { SpotifyError, topSongs } from '@/lib/spotify.mjs';

export const dynamic = 'force-dynamic';

export async function GET() {
  try {
    const songs = await topSongs();
    // Vercel's edge keeps the answer for an hour, so visitors don't each use up the Spotify quota.
    return NextResponse.json({ songs }, { headers: { 'Cache-Control': 'public, s-maxage=3600, stale-while-revalidate=3600' } });
  } catch (error) {
    const code = error instanceof SpotifyError ? error.code : 'unavailable';
    console.error('[spotify]', error instanceof Error ? error.message : error);
    return NextResponse.json({ error: code }, { status: 503, headers: { 'Cache-Control': 'public, s-maxage=60' } });
  }
}
