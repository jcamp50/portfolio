import { handleSongs } from '@/lib/songs-api.mjs';

export const dynamic = 'force-dynamic';

export const GET = (request: Request) => handleSongs(request);
export const POST = (request: Request) => handleSongs(request);
