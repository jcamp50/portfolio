// Remembers the records, picks and song places. Server side only.
// It talks to an Upstash Redis database over plain HTTPS. Vercel adds KV_REST_API_URL and KV_REST_API_TOKEN when one is connected.

const TIMEOUT = 4000;

// Previews keep their own numbers, so testing never touches the real records.
const key = (name, env) => `${env.VERCEL_ENV === 'production' ? 'live' : 'test'}:${name}`;

export const connected = (env = process.env) => Boolean(env.KV_REST_API_URL && env.KV_REST_API_TOKEN);

async function run(commands, env) {
  const res = await fetch(`${env.KV_REST_API_URL}/pipeline`, {
    method: 'POST',
    cache: 'no-store',
    signal: AbortSignal.timeout(TIMEOUT),
    headers: { authorization: `Bearer ${env.KV_REST_API_TOKEN}`, 'content-type': 'application/json' },
    body: JSON.stringify(commands),
  });
  if (!res.ok) throw new Error(`The database answered ${res.status}`);
  return (await res.json()).map(({ result, error }) => {
    if (error) throw new Error(`The database said: ${error}`);
    return result;
  });
}

// Replaces a record only when it is beaten, in one step, so two visitors at once can't undo each other. A tie stays with whoever was first.
const BEAT = `local best = redis.call('HGET', KEYS[1], 'rank')
if best and tonumber(best) >= tonumber(ARGV[1]) then return 0 end
redis.call('HSET', KEYS[1], 'rank', ARGV[1], 'record', ARGV[2], 'owner', ARGV[3], 'by', ARGV[4])
return 1`;

// A visit reports its weight so far, again and again. Only what is new since last time goes on the total.
const LIFT = `local old, new = tonumber(redis.call('GET', KEYS[1]) or '0'), tonumber(ARGV[1])
if new > old then redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2]) redis.call('INCRBY', KEYS[2], new - old) end
return 1`;

const NAME = `if redis.call('HGET', KEYS[1], 'owner') == ARGV[1] then redis.call('HSET', KEYS[1], 'by', ARGV[2]) return 1 end
return 0`;

export const RECORDS = ['streak', 'weight', 'shots', 'percent', 'row', 'far'];
const COUNTS = ['pounds', 'rolls', 'fits'];
const DAY = 24 * 60 * 60;
// Weeks run Monday to Sunday, in UTC.
const week = (ago = 0) => Math.floor((Date.now() / 1000 / DAY + 3) / 7) - ago;

/**
 * Saves what a visit did and answers with the names of the records it beat.
 * @param {{ owner?: string, by?: string, records?: { name: string, rank: number, record: object }[], pounds?: number, keep?: number, picks?: string[], looks?: string[], songs?: string[], rolls?: number, fits?: number, hour?: number }} visit
 */
export async function save({ owner = '', by = '', records = [], pounds = 0, keep = DAY, picks = [], looks = [], songs = [], rolls = 0, fits = 0, hour }, env = process.env) {
  const looksKey = key(`looks:${week()}`, env);
  const commands = [
    ...records.map(({ name, rank, record }) => ['EVAL', BEAT, '1', key(`record:${name}`, env), String(rank), JSON.stringify(record), owner, by]),
    ...(pounds ? [['EVAL', LIFT, '2', key(`visit:${owner}`, env), key('pounds', env), String(pounds), String(keep)]] : []),
    ...picks.map((id) => ['ZINCRBY', key('picks', env), '1', id]),
    ...looks.flatMap((look) => [['ZINCRBY', looksKey, '1', look], ['EXPIRE', looksKey, String(21 * DAY)]]),
    ...songs.map((uri) => ['ZINCRBY', key('plays', env), '1', uri]),
    ...(rolls ? [['INCRBY', key('rolls', env), String(rolls)]] : []),
    ...(fits ? [['INCRBY', key('fits', env), String(fits)]] : []),
    ...(hour === undefined ? [] : [['HINCRBY', key('hours', env), String(hour), '1']]),
  ];
  if (!commands.length) return [];
  const results = await run(commands, env);
  return records.filter((_, i) => results[i] === 1).map(({ name }) => name);
}

/** Puts initials on every record that this visit still holds. */
export const sign = (owner, by, env = process.env) => run(RECORDS.map((name) => ['EVAL', NAME, '1', key(`record:${name}`, env), owner, by]), env);

/** Where a recommended song came from. The songs themselves live in the Spotify playlist. */
export const savePlace = (uri, place, env = process.env) => run([['HSET', key('places', env), uri, place]], env);

const pairs = (list) => Array.from({ length: list.length / 2 }, (_, i) => ({ id: list[i * 2], count: Number(list[i * 2 + 1]) }));

/** Everything that is saved, and the places of the given songs. */
export async function load(uris, env = process.env) {
  const [picks, thisWeek, lastWeek, plays, hours, places, counts, ...records] = await run(
    [
      ['ZREVRANGE', key('picks', env), '0', '-1', 'WITHSCORES'],
      ['ZREVRANGE', key(`looks:${week()}`, env), '0', '0', 'WITHSCORES'],
      ['ZREVRANGE', key(`looks:${week(1)}`, env), '0', '0', 'WITHSCORES'],
      ['ZREVRANGE', key('plays', env), '0', '49', 'WITHSCORES'],
      ['HGETALL', key('hours', env)],
      ['HMGET', key('places', env), ...(uris.length ? uris : ['-'])],
      ['MGET', ...COUNTS.map((name) => key(name, env))],
      ...RECORDS.map((name) => ['HMGET', key(`record:${name}`, env), 'record', 'by']),
    ],
    env,
  );
  return {
    records: Object.fromEntries(RECORDS.map((name, i) => [name, records[i][0] ? { ...JSON.parse(records[i][0]), by: records[i][1] ?? '' } : null])),
    picks: pairs(picks),
    look: pairs(thisWeek)[0] ?? pairs(lastWeek)[0] ?? null,
    plays: pairs(plays),
    hours: pairs(hours),
    places: uris.map((_, i) => places[i] ?? ''),
    counts: Object.fromEntries(COUNTS.map((name, i) => [name, Number(counts[i] ?? 0)])),
  };
}
