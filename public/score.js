/* Counts what a visitor does in the closet, the music and the sports, for /stats. No cookie, and no name unless they sign a record.
   The visit so far is sent after a pause, and when they leave one of those sections or the page. Where there is no server for it, nothing happens. */
{
const MIN = 10; // shots before a percentage counts, same as in lib/stats-api.mjs
const PAUSE = 6000; // longer than any one shot, lift or touch, so a game in progress is not cut short
const visit = { streak: 0, weight: 0, made: 0, taken: 0, row: 0, best: null }, seen = new Set(), $ = id => document.getElementById(id);
let run = 0, extra = {}, pass, initials = '', asked = false, picked = false, sent = JSON.stringify(visit), pause = 0;
const post = (path, body) => fetch('/api/stats' + path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), keepalive: true });
// Taken before the first game, so the server can tell how long the visitor has been playing.
async function start() { if (pass !== undefined) return; pass = ''; try { pass = (await (await post('/start', {})).json()).pass || ''; } catch { /* no server here */ } }
const once = (kind, item) => { if (item && !seen.has(kind + item)) { seen.add(kind + item); (extra[kind] ??= []).push(item); } };
const later = () => { clearTimeout(pause); pause = setTimeout(send, PAUSE); };
async function send(leaving) {
  clearTimeout(pause); if (!pass) return; const now = JSON.stringify(visit), more = extra; if (now === sent && !Object.keys(more).length) return;
  const body = { pass, initials, ...visit, ...more }, was = sent; sent = now; extra = {};
  if (leaving === true) { navigator.sendBeacon?.('/api/stats', JSON.stringify(body)); return; }
  try { const r = await post('', body); if (!r.ok) throw r.status; const { beat } = await r.json(); if (beat?.length && !initials && !asked) ask(beat); }
  catch { if (sent === now) sent = was; for (const k in more) extra[k] = k === 'rolls' ? (extra[k] || 0) + more[k] : [...more[k], ...(extra[k] || [])]; } // goes with the next one
}
/* a record: two letters, like an arcade */
const n = v => v.toLocaleString('en-US'), SAY = { streak: () => `${n(visit.streak)} ${visit.streak === 1 ? 'touch' : 'touches'}`, weight: () => `${n(visit.weight)} lb`, shots: () => `${n(visit.made)} made`, row: () => `${n(visit.row)} in a row`, percent: () => `${Math.round(visit.best.made / visit.best.taken * 100)}%` };
function ask(beat) { const k = Object.keys(SAY).find(x => beat.includes(x)); if (!k) return; asked = true; $('rt').textContent = `New record: ${SAY[k]()}`; $('record').hidden = false; }
const close = () => { $('record').hidden = true; };
$('record').querySelector('.x').onclick = close;
$('record').onsubmit = async e => {
  e.preventDefault(); const by = $('ri').value.toUpperCase(), label = e.target.querySelector('label'), b = e.target.querySelector('.btn'); b.disabled = true;
  try { const r = await post('/sign', { pass, initials: by }); if (!r.ok) throw r.status; initials = by; $('rt').textContent = `You're on the board, ${by}`; label.innerHTML = '<a href="/stats">See all the records</a>'; e.target.querySelector('.row').hidden = true; setTimeout(close, 8000); }
  catch { label.textContent = "That didn't save. Try again."; } b.disabled = false;
};
window.Score = {
  look: null, // app.js says what I have on
  juggled(n) { visit.streak = Math.max(visit.streak, n); later(); },
  lifted(lb) { visit.weight += lb; later(); },
  shot(ok) { visit.taken++; run = ok ? run + 1 : 0; if (ok) visit.made++; visit.row = Math.max(visit.row, run); const { made, taken, best } = visit, more = best ? made * best.taken - best.made * taken : 1; if (taken >= MIN && (more > 0 || !more && taken > best.taken)) visit.best = { made, taken }; later(); },
  wore(id) { picked = true; once('picks', id); },
  rolled() { extra.rolls = (extra.rolls || 0) + 1; },
  played(uri) { once('songs', uri); },
};
// What I have on when they walk away is their look, if they picked any of it.
const dressed = () => { if (picked && Score.look) once('looks', Score.look()); };
const near = new IntersectionObserver(list => { for (const e of list) { const id = e.target.id; if (e.isIntersecting) start(); else { if (id === 'closet') dressed(); send(); } } }, { threshold: .15 });
for (const id of ['closet', 'music', 'sport']) near.observe($(id));
new IntersectionObserver(([e]) => { $('record').classList.toggle('away', e.isIntersecting); }, { threshold: .15 }).observe($('contact')); // out of the way of the buttons there
const leave = () => { dressed(); send(true); }; document.addEventListener('visibilitychange', () => { if (document.hidden) leave(); }); addEventListener('pagehide', leave);
}
