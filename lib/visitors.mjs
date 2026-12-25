// Shared by the site's public APIs: answers, simple per-visitor counts, and a check that the call comes from the site.

export const DAY = 24 * 60 * 60;

export const reply = (body, status = 200, cache = 'no-store') => Response.json(body, { status, headers: { 'cache-control': cache } });

export const visitorOf = (request) => request.headers.get('x-forwarded-for')?.split(',')[0].trim() || 'local';

/** Whether a request was made by this site's own pages. */
export function fromThisSite({ headers }) {
  const origin = headers.get('origin');
  return Boolean(origin) && URL.canParse(origin) && new URL(origin).host === headers.get('host');
}

// Kept in memory, so each server counts for itself. Use it next to a hard limit, not as one.
const seen = new Map();
export function used(key, seconds, add = 0) {
  const now = Date.now();
  if (seen.size > 5000) for (const [k, v] of seen) if (v.until < now) seen.delete(k);
  let entry = seen.get(key);
  if (!entry || entry.until < now) seen.set(key, (entry = { count: 0, until: now + seconds * 1000 }));
  return (entry.count += add);
}
