import { handleFit } from '@/lib/fit-api.mjs';

export const dynamic = 'force-dynamic';

export const POST = (request: Request) => handleFit(request);
