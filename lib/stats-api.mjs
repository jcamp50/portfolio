// The numbers behind /stats. Shared by Next (app/api/stats) and the local preview server.
//   GET  /api/stats         everything the page shows
//   POST /api/stats/start   { pass } a signed start time, taken when a visitor reaches the closet or the sports
//   POST /api/stats         { pass, ...the visit so far, see public/score.js }   answers { beat: [records] }
//   POST /api/stats/sign    { pass, initials } puts initials on the records this visit holds
import { createHmac, timingSafeEqual } from 'node:crypto';
import { recentPicks, topSongs } from './spotify.mjs';
import { connected, load, save, savePlace, sign } from './stats.mjs';
import { DAY, fromThisSite, reply, used, visitorOf } from './visitors.mjs';

// Every piece in the closet, as named in public/robot.js. A new piece needs a line here before its picks count.
const TOPS = { tee: 'Crew neck T', teeblack: 'Crew neck T', hoodie: 'Zip hoodie', crop: 'Cropped hoodie', moto: 'Leather jacket', shirt: 'Oxford shirt', bayern: 'Football jersey', tank: 'Basketball jersey', run: 'Training T' };
const PANTS = { fairfax: 'Baggy jeans', graph: 'Selvedge jeans', sweats: 'Wide sweats', cargo: 'Cargo pants', track: 'Track pants', camo: 'Camo shorts', shorts: 'Training shorts' };
const SHOES = { tokuten: 'Low sneakers', gel: 'Mesh runners', gat: 'Army trainers', nb: 'Suede runners', clog: 'Suede clogs', penny: 'Penny loafers' };
const EXTRAS = { pods: 'Wired earpods', cans: 'Over-ears', santa: 'Santa hat', puffer: 'Puffer jacket', chain: 'Rope chain', backpack: 'Backpack', shades: 'Square shades', watch: 'Digital watch' };
const CLOTHES = { ...TOPS, ...PANTS, ...SHOES, ...EXTRAS };
// Already on when the page opens, so nobody has to pick them. They can't be the least picked.
const START = ['tee', 'fairfax', 'tokuten'];

// The scores come from the visitor's browser, so they can be made up. The pass proves how long the visit has lasted,
// and these are the fastest the animations in public/app.js can go, with a little room.
const PASS = 3 * 60 * 60; // seconds a pass is good for
const SLACK = 5; // seconds between playing and getting the pass
const TOUCH = 0.7; // seconds per juggling touch
const SHOT = 3; // seconds per shot
const RATE = 125; // pounds per second, over whole reps
export const MIN_SHOTS = 10; // before a percentage counts

const seal = (time, env) => createHmac('sha256', env.KV_REST_API_TOKEN).update(`pass ${time}`).digest('hex');
const newPass = (env) => ((time) => `${time}.${seal(time, env)}`)(Date.now());

/** How many seconds ago a pass was handed out, or 0 when it is not one of ours or too old. */
function age(value, env) {
  const [, time, mark] = (typeof value === 'string' && value.match(/^(\d{13})\.([0-9a-f]{64})$/)) || [];
  if (!time || !timingSafeEqual(Buffer.from(mark), Buffer.from(seal(time, env)))) return 0;
  const seconds = (Date.now() - Number(time)) / 1000;
  return seconds <= PASS ? seconds : 0;
}

// Marks which records a visit holds, without anything about the visitor.
const ownerOf = (value, env) => createHmac('sha256', env.KV_REST_API_TOKEN).update(`owner ${value}`).digest('hex').slice(0, 20);

const header = (headers, name) => {
  const value = headers.get(name) ?? '';
  try {
    return decodeURIComponent(value).slice(0, 60);
  } catch {
    return '';
  }
};

/** "Brooklyn, NY" or "Lyon, France", from what Vercel guesses from the address. The address itself is never kept. */
export function placeOf(headers) {
  const city = header(headers, 'x-vercel-ip-city');
  const region = header(headers, 'x-vercel-ip-country-region');
  const code = header(headers, 'x-vercel-ip-country');
  const country = /^[A-Z]{2}$/.test(code) ? new Intl.DisplayNames('en', { type: 'region' }).of(code) : '';
  return [...new Set([city, (code === 'US' && region) || country])].filter(Boolean).join(', ');
}

// Miles from a rough point on the US East Coast, which is enough to rank cities.
const HOME = [39, -77];
function milesAway(headers) {
  const [lat, lon] = ['latitude', 'longitude'].map((name) => Number.parseFloat(header(headers, `x-vercel-ip-${name}`)));
  if (!(Math.abs(lat) <= 90 && Math.abs(lon) <= 180)) return 0;
  const [a, b, c] = [lat, HOME[0], lon - HOME[1]].map((degrees) => (degrees * Math.PI) / 180);
  return Math.round(3959 * Math.acos(Math.min(1, Math.sin(a) * Math.sin(b) + Math.cos(a) * Math.cos(b) * Math.cos(c))));
}

const count = (value) => (Number.isSafeInteger(value) && value > 0 ? value : 0);

/** The records in a visit that could really have happened. */
function records(visit, seconds, at, place) {
  const time = seconds + SLACK;
  const streak = count(visit.streak);
  const weight = count(visit.weight);
  const [made, taken] = [count(visit.made), count(visit.taken)];
  const row = count(visit.row);
  const best = { made: count(visit.best?.made), taken: count(visit.best?.taken) };
  const shots = made <= taken && taken * SHOT <= time;
  return [
    streak && streak * TOUCH <= time && { name: 'streak', rank: streak, record: { value: streak, at, place } },
    // Every barbell weighs a multiple of 45 lb.
    weight && weight % 45 === 0 && weight <= time * RATE && { name: 'weight', rank: weight, record: { value: weight, at, place } },
    shots && row && row <= made && { name: 'row', rank: row, record: { value: row, at, place } },
    shots && made && { name: 'shots', rank: made, record: { value: made, at, place } },
    // The same percentage over more shots is the better record.
    shots && best.made && best.made <= best.taken && best.made <= made && best.taken <= taken && best.taken >= MIN_SHOTS && {
      name: 'percent',
      rank: Math.round((best.made / best.taken) * 1e4) * 1e5 + Math.min(best.taken, 99999),
      record: { value: Math.round((best.made / best.taken) * 100), ...best, at, place },
    },
  ].filter(Boolean);
}

const strings = (value, max) => [...new Set(Array.isArray(value) ? value.slice(0, max) : [])].filter((item) => typeof item === 'string');

/** Keeps the ones this visitor hasn't counted for today. */
const fresh = (kind, items, visitor) => items.filter((item) => !used(`${kind} ${item} ${visitor}`, DAY));

// Reaching the closet or the sports is a visit. It counts once a day for the busiest hour and the farthest visitor.
async function start(request, env) {
  const visitor = visitorOf(request);
  if (!used(`visit ${visitor}`, DAY)) {
    used(`visit ${visitor}`, DAY, 1);
    const at = Date.now();
    const hour = Number(new Date(at).toLocaleString('en-US', { timeZone: 'America/New_York', hour: 'numeric', hourCycle: 'h23' }));
    const [place, miles] = [placeOf(request.headers), milesAway(request.headers)];
    const records = place && miles ? [{ name: 'far', rank: miles, record: { at, place } }] : [];
    await save({ hour, records }, env).catch((error) => console.error('[stats]', error.message));
  }
  return reply({ pass: newPass(env) });
}

async function add(request, visit, env) {
  const visitor = visitorOf(request);
  const seconds = age(visit.pass, env);
  const played = seconds ? records(visit, seconds, Date.now(), placeOf(request.headers)) : [];
  // One visitor counts once a day for each piece, look and song.
  const picks = fresh('wore', strings(visit.picks, 60).filter((id) => Object.hasOwn(CLOTHES, id)), visitor);
  const looks = fresh('look', strings(visit.looks, 10).filter((look) => { const [top, pants, shoes, more] = look.split(' '); return Object.hasOwn(TOPS, top) && Object.hasOwn(PANTS, pants ?? '') && Object.hasOwn(SHOES, shoes ?? '') && more === undefined; }), visitor);
  const songs = fresh('song', strings(visit.songs, 10).filter((uri) => /^spotify:track:[A-Za-z0-9]{22}$/.test(uri)), visitor);
  const rolls = Math.max(0, Math.min(count(visit.rolls), 50 - used(`rolls ${visitor}`, DAY)));
  const beat = await save(
    {
      owner: seconds ? ownerOf(visit.pass, env) : '',
      by: initialsOf(visit.initials),
      records: played,
      pounds: played.find(({ name }) => name === 'weight')?.record.value,
      keep: PASS,
      picks,
      looks,
      songs,
      rolls,
    },
    env,
  );
  for (const [kind, items] of Object.entries({ wore: picks, look: looks, song: songs })) for (const item of items) used(`${kind} ${item} ${visitor}`, DAY, 1);
  used(`rolls ${visitor}`, DAY, rolls);
  return reply({ beat });
}

const initialsOf = (value) => (typeof value === 'string' && /^[A-Z]{2}$/.test(value) ? value : '');

async function initial(visit, env) {
  const by = initialsOf(visit.initials);
  if (!by) return reply({ error: 'initials' }, 400);
  if (!age(visit.pass, env)) return reply({ error: 'bad_request' }, 400);
  await sign(ownerOf(visit.pass, env), by, env);
  return reply({ result: 'saved' });
}

async function post(path, request, env) {
  if (!fromThisSite(request)) return reply({ error: 'forbidden' }, 403);
  if (used(`stats ${visitorOf(request)}`, 60, 1) > 40) return reply({ error: 'slow_down' }, 429);
  if (path === '/start') return start(request, env);
  const text = await request.text();
  let visit = null;
  try {
    if (text.length < 5000) visit = JSON.parse(text);
  } catch {}
  if (!visit || typeof visit !== 'object') return reply({ error: 'bad_request' }, 400);
  return path === '/sign' ? initial(visit, env) : add(request, visit, env);
}

/** Called after a fit photo was emailed. */
export async function fitSent(env = process.env) {
  if (connected(env)) await save({ fits: 1 }, env).catch((error) => console.error('[stats]', error.message));
}

/** Called after a visitor's song went into the playlist. The song counts even when its place can't be saved. */
export async function songFrom(request, uri, env = process.env) {
  const place = placeOf(request.headers);
  if (connected(env) && place) await savePlace(uri, place, env).catch((error) => console.error('[stats]', error.message));
}

// Shown outside the live site for whatever is not connected there, and always marked as samples on the page.
const HOUR = 60 * 60 * 1000;
const sampleBoard = (now) => ({
  records: {
    streak: { value: 47, at: now - 5 * HOUR, place: 'Lisbon, Portugal', by: 'AR' },
    weight: { value: 6480, at: now - 30 * HOUR, place: 'Austin, TX', by: 'DM' },
    shots: { value: 23, at: now - 52 * HOUR, place: 'Toronto, Canada', by: '' },
    percent: { value: 83, made: 10, taken: 12, at: now - 9 * HOUR, place: 'Brooklyn, NY', by: 'KL' },
    row: { value: 7, at: now - 9 * HOUR, place: 'Brooklyn, NY', by: 'KL' },
    far: { at: now - 70 * HOUR, place: 'Perth, Australia', by: '' },
  },
  picks: Object.entries({ moto: 41, fairfax: 36, clog: 29, bayern: 22, puffer: 17, santa: 1 }).map(([id, count]) => ({ id, count })),
  look: { id: 'moto fairfax clog', count: 12 },
  plays: [],
  hours: [{ id: '20', count: 9 }],
  places: [],
  counts: { pounds: 101250, rolls: 312, fits: 14 },
});
const sampleSongs = (now) => ['Austin, TX', 'Lyon, France', '', 'Queens, NY', 'Osaka, Japan'].map((place, i) => ({ title: `Sample song ${i + 1}`, artist: 'Sample artist', cover: null, url: null, at: now - (i * 19 + 3) * HOUR, place }));
const EMPTY = { records: {}, picks: [], look: null, plays: [], hours: [], places: [], counts: { pounds: 0, rolls: 0, fits: 0 } };

// My top five changes slowly, so it is asked for once an hour.
let top = { until: 0, songs: [] };
async function mostPlayed(plays, env) {
  if (!plays.length) return null;
  if (Date.now() > top.until) top = { until: Date.now() + HOUR, songs: await topSongs(env) };
  for (const { id, count } of plays) {
    const song = top.songs.find(({ uri }) => uri === id);
    if (song) return { title: song.title, artist: song.artist, cover: song.cover, url: song.url, count };
  }
  return null;
}

const piece = (id, count) => ({ id, name: CLOTHES[id], count });

async function board(env) {
  const now = Date.now();
  const live = env.VERCEL_ENV === 'production';
  const quiet = (error) => void console.error('[stats]', error.message);
  let sample = false;
  let songs = (await recentPicks(5, env).catch(quiet)) ?? null;
  let saved = EMPTY;
  if (connected(env)) saved = await load((songs ?? []).map((song) => song.uri), env);
  else if (!live) [saved, sample] = [sampleBoard(now), true];
  let played = (await mostPlayed(saved.plays, env).catch(quiet)) ?? null;
  songs = songs?.map(({ uri, ...song }, i) => ({ ...song, place: saved.places[i] ?? '' })) ?? null;
  // Previews have no Spotify keys.
  if (!songs && !live) [songs, played, sample] = [sampleSongs(now), { title: 'Sample song', artist: 'Sample artist', cover: null, url: null, count: 58 }, true];

  const picks = saved.picks.filter(({ id }) => Object.hasOwn(CLOTHES, id));
  const times = Object.fromEntries(picks.map(({ id, count }) => [id, count]));
  const least = Object.keys(CLOTHES).filter((id) => !START.includes(id)).sort((a, b) => (times[a] ?? 0) - (times[b] ?? 0))[0];
  const look = saved.look && { count: saved.look.count, pieces: saved.look.id.split(' ').filter((id) => Object.hasOwn(CLOTHES, id)).map((id) => piece(id)) };
  const busiest = [...saved.hours].sort((a, b) => b.count - a.count)[0];
  return {
    records: saved.records,
    minShots: MIN_SHOTS,
    picks: picks.slice(0, 5).map(({ id, count }) => piece(id, count)),
    least: picks.length ? piece(least, times[least] ?? 0) : null,
    look,
    songs,
    played,
    counts: saved.counts,
    hour: busiest ? Number(busiest.id) : null,
    sample,
  };
}

/** @param {Request} request @returns {Promise<Response>} */
export async function handleStats(request, env = process.env) {
  const path = new URL(request.url).pathname.replace(/^\/api\/stats|\/$/g, '');
  try {
    if (request.method === 'GET' && !path) return reply(await board(env), 200, 'public, s-maxage=10');
    if (request.method !== 'POST' || !['', '/start', '/sign'].includes(path)) return reply({ error: 'not_found' }, 404);
    if (!connected(env)) return reply({ error: 'not_connected' }, 503);
    return await post(path, request, env);
  } catch (error) {
    console.error('[stats]', error.message);
    return reply({ error: 'unavailable' }, 503);
  }
}
