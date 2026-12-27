// Emails Jordan the fit photo a visitor took. Shared by Next (app/api/fit) and the local preview server.
//   POST /api/fit   { photo: base64 JPEG, name, note, wearing: [names] }   answers { result: 'sent' | 'limit' }
import { createHmac } from 'node:crypto';
import { fitSent } from './stats-api.mjs';
import { DAY, fromThisSite, reply, used, visitorOf } from './visitors.mjs';

const RESEND = 'https://api.resend.com/emails';
// Resend's shared sender needs no domain, but only delivers to the Resend account's own address, so TO_EMAIL must be that one.
const FROM = 'Jordan-O1 <onboarding@resend.dev>';
const TIMEOUT = 15000;
const PER_VISITOR = 3; // a day
const PER_DAY = 40; // for all visitors, per server. Resend's free plan stops at 100 a day whatever happens here.
const MAX_BODY = 3_000_000; // a photo is about 300 KB

const oneLine = (value, max) => (typeof value === 'string' ? value.replace(/[\p{Cc}\p{Zl}\p{Zp}]+/gu, ' ').trim().slice(0, max) : '');
const escape = (text) => text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** The visitor's input, cleaned, or null when it is not a photo with a name. */
function read(body) {
  const name = oneLine(body?.name, 60);
  const note = typeof body?.note === 'string' ? body.note.trim().slice(0, 300) : '';
  const wearing = (Array.isArray(body?.wearing) ? body.wearing : []).slice(0, 12).map((item) => oneLine(item, 60)).filter(Boolean);
  const photo = typeof body?.photo === 'string' ? Buffer.from(body.photo, 'base64') : Buffer.alloc(0);
  const jpeg = photo.length > 1000 && photo.readUIntBE(0, 3) === 0xffd8ff;
  return name && jpeg ? { name, note, wearing: wearing.length ? wearing : ['Just the shell'], photo: photo.toString('base64') } : null;
}

// The same input must always give the same email: that is how Resend recognizes a retry.
function email({ name, note, wearing, photo }, env) {
  const html = `<div style="font:16px/1.5 Helvetica,Arial,sans-serif;color:#141414;max-width:540px">
<p><b>${escape(name)}</b> sent you a fit.</p>
${note ? `<p style="white-space:pre-wrap">${escape(note)}</p>` : ''}
<img src="cid:fit" alt="The fit" width="540" style="width:100%;height:auto;display:block;border-radius:8px">
<ul style="padding-left:20px">${wearing.map((item) => `<li>${escape(item)}</li>`).join('')}</ul></div>`;
  return {
    from: FROM,
    to: [env.TO_EMAIL],
    subject: `${name} sent you a fit`,
    text: [`${name} sent you a fit.`, note, `Wearing:\n${wearing.map((item) => `- ${item}`).join('\n')}`].filter(Boolean).join('\n\n'),
    html,
    attachments: [{ filename: 'fit.jpg', content: photo, content_type: 'image/jpeg', content_id: 'fit' }],
  };
}

async function send(fit, visitor, env) {
  const body = JSON.stringify(email(fit, env));
  // Resend remembers a key for 24 hours and refuses it for a different email. So each visitor gets a few
  // numbered keys, and the limit holds across servers without a database. The address itself is not sent.
  const id = createHmac('sha256', env.RESEND_API_KEY).update(visitor).digest('hex').slice(0, 32);
  for (let n = 1; n <= PER_VISITOR; n++) {
    const res = await fetch(RESEND, {
      method: 'POST',
      cache: 'no-store',
      signal: AbortSignal.timeout(TIMEOUT),
      headers: { authorization: `Bearer ${env.RESEND_API_KEY}`, 'content-type': 'application/json', 'idempotency-key': `fit/${id}/${n}` },
      body,
    });
    if (res.ok) return 'sent';
    const { name, message } = await res.json().catch(() => ({}));
    if (name === 'daily_quota_exceeded' || name === 'monthly_quota_exceeded') return 'limit';
    if (name !== 'invalid_idempotent_request') throw new Error(`Resend answered ${res.status}: ${message ?? name ?? 'no reason'}`);
  }
  return 'limit';
}

/** @param {Request} request @returns {Promise<Response>} */
export async function handleFit(request, env = process.env) {
  if (request.method !== 'POST') return reply({ error: 'not_found' }, 404);
  if (!fromThisSite(request)) return reply({ error: 'forbidden' }, 403);
  if (!(Number(request.headers.get('content-length')) <= MAX_BODY)) return reply({ error: 'too_large' }, 413);
  if (!env.RESEND_API_KEY || !env.TO_EMAIL) {
    console.error('[fit] RESEND_API_KEY or TO_EMAIL is missing');
    return reply({ error: 'not_connected' }, 503);
  }
  const visitor = visitorOf(request);
  if (used(`fit tries ${visitor}`, 60, 1) > 10) return reply({ error: 'slow_down' }, 429);
  const fit = read(await request.json().catch(() => null));
  if (!fit) return reply({ error: 'bad_request' }, 400);
  if (used('fit all', DAY) >= PER_DAY) return reply({ result: 'limit' });
  try {
    const result = await send(fit, visitor, env);
    if (result === 'sent') {
      used('fit all', DAY, 1);
      await fitSent(env);
    }
    return reply({ result });
  } catch (error) {
    console.error('[fit]', error.message);
    return reply({ error: 'unavailable' }, 503);
  }
}
