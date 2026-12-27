import { handleStats } from '@/lib/stats-api.mjs';

export const dynamic = 'force-dynamic';

export const GET = (request: Request) => handleStats(request);
export const POST = (request: Request) => handleStats(request);
