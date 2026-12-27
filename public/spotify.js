/* Real songs through Spotify's own embedded player. Same shape as Mv, so the page can use either.
   Sp.search(text) finds songs to play, and Sp.recommend(song) adds one to the visitors' playlist.
   Sp.load() gets the songs (or null, then keep Mv's samples). Sp.mount(el) puts Spotify's player in el.
   Sp.state is the one thing the page follows:
     playing  the song's position is moving (Sp.on)
     loading  asked to play, or playing but stuck for a moment (Sp.wait)
     paused   by the visitor, here or inside Spotify's player
     lost     it stopped by itself and did not come back, or never started (Sp.lost)
     idle     no song. A song that ends goes straight to Sp.onended, which picks the next. */
{
const API = 'https://open.spotify.com/embed/iframe-api/v1';
let ctl = null, ready = false, song = null, on = false, want = null, loaded = null, list = [], tries = [];
let danced = 0, since = 0, pos = 0, len = 0, sent = '', halted = true, filling = false, stuck = false, stale = false, moved = 0, since1 = 0;
// iPhones only let sound start straight from a tap, and changing the song reloads Spotify's player, which takes too long to count.
// So a phone keeps one player per song, all loaded before the tap, with only the current one showing.
const touch = matchMedia('(hover: none) and (pointer: coarse)').matches;
let api = null, box = null, cur = null, pool = [], queue = [];
const STUCK = 2.5, LOST = 6, SLOW = 15, LOAD = 10; // seconds. Spotify reports about once a second while a song plays
const now = () => performance.now() / 1000;
const tell = () => { const s = `${song?.uri}|${Sp.state}|${Sp.blocked}`; if (s !== sent) { sent = s; Sp.onchange?.(); } };
function dancing(v) { if (v === on) return; if (v) since = now(); else danced += now() - since; on = v; }
function lose() { calm(); dancing(false); want = null; stuck = false; stale = Sp.lost = true; tell(); } // stale: the next play fetches the song again
function finish() { const s = song; calm(); dancing(false); stuck = false; song = null; pos = 0; tell(); Sp.onended?.(s); }
// Spotify says nothing when a song stalls or cannot be loaded, so keep an eye on the position.
let ticked = 0;
setInterval(() => {
  const t = now(), gap = t - ticked; ticked = t;
  if (gap > 2) { moved = Math.max(moved, t - 1); since1 = Math.max(since1, t - 1); return; } // the tab was hidden or asleep: hear from Spotify first
  if (want) { if (ctl && !ready && t - since1 > LOAD) lose(); return; }
  if (!on && !stuck) return;
  const still = t - moved; if (still < STUCK) return;
  if (len && pos >= len - 1.5) return finish();
  if (still > (filling ? SLOW : LOST)) return lose();
  if (on) { dancing(false); stuck = true; tell(); }
}, 500);
function calm() { tries.forEach(clearTimeout); tries = []; }

const from = (s, { d, n, bpm, half, col }) => ({ t: s.title, a: s.artist, uri: s.uri, url: s.url, cover: s.cover, sec: s.seconds, d, n, bpm, half, col });
async function load() {
  try {
    const r = await fetch('/api/songs'); if (!r.ok) return null;
    const { songs } = await r.json(); if (!songs?.length) return null;
    // Spotify no longer shares tempo, so each place in the list borrows a sample's dance and its speed.
    return list = songs.map((s, i) => from(s, Mv.SONGS[i % Mv.SONGS.length]));
  } catch { return null; }
}

// Up to six songs, [] for no match, or null when search is down. A search overtaken by a newer one gives undefined: ignore it.
let asked = 0;
async function search(q) {
  const id = ++asked;
  try {
    const r = await fetch(`/api/songs/search?q=${encodeURIComponent(q.trim().toLowerCase())}`); if (!r.ok) throw r.status;
    const { songs } = await r.json(); return id === asked ? songs.map(s => from(s, Mv.EXTRA)) : undefined;
  } catch { return id === asked ? null : undefined; }
}

// 'added', 'duplicate' (already in the playlist), 'limit' (enough for today) or 'failed'
async function recommend(s) {
  try {
    const r = await fetch('/api/songs/recommend', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ uri: s.uri }) });
    return (await r.json()).result || 'failed';
  } catch { return 'failed'; }
}

function mount(el, first = list[0]) {
  return new Promise((done, fail) => {
    setTimeout(fail, 12000, new Error('Spotify player did not start')); // ad blockers can stop it without an error
    box = el.parentElement;
    window.onSpotifyIframeApiReady = a => {
      api = a; if (!loaded) loaded = first;
      add(loaded, el, () => { done(); warm(list); }); // loaded may already be a song clicked before the player was here
      show(pool[0]); warm([]);
    };
    const s = document.createElement('script'); s.src = API; s.async = true; s.onerror = () => fail(new Error('Spotify player did not load')); document.head.append(s);
  });
}

// One more of Spotify's players. Only the current one is listened to.
function add(s, el, then) {
  if (!el) { el = document.createElement('div'); box.append(el); }
  const p = { song: s, ready: false }; pool.push(p);
  api.createController(el, { uri: s.uri, width: '100%', height: 80 }, c => {
    p.c = c; p.el = c.iframeElement; if (p === cur) ctl = c;
    c.addListener('ready', () => { p.ready = true; then?.(); then = null; if (p === cur) { ready = true; if (want) start(true); } }); // comes again after every load
    c.addListener('playback_update', e => { if (p === cur && ready) update(e.data); });
  });
  show(cur); return p;
}
function show(p) {
  cur = p; ctl = p?.c || null; ready = !!p?.ready;
  if (pool.length > 1) for (const q of pool) if (q.el) { q.el.classList.toggle('off', q !== p); q.el.inert = q !== p; }
}
function reload(p, s) { p.song = s; p.ready = false; p.c.loadEntity(s.uri); }
// Load these songs ahead of a tap, one after the other, or all at once when a tap may be close. A song from the search box takes over the last search's player.
function warm(songs, rush) { if (!touch) return; if (rush) lanes = 4; queue.push(...songs); for (let i = 0; i < lanes; i++) next(); }
let busy = 0, lanes = 1;
function next() {
  if (busy >= lanes || !api || !pool.length || (lanes === 1 && !pool[0].ready)) return;
  const s = queue.shift(); if (!s) return; if (pool.some(p => p.song.uri === s.uri)) return next();
  const old = spare(); if (old) { reload(old, s); return next(); }
  busy++; let over = false; const on = () => { if (over) return; over = true; busy--; next(); }; add(s, null, on); setTimeout(on, 8000);
}
const spare = () => pool.find(p => p !== cur && p.c && !list.some(s => s.uri === p.song.uri));

function update({ isPaused, isBuffering, position, duration }) {
  const end = duration > 0 && position >= duration - 50;
  if (want && end) return; // still talking about the last song
  const was = pos, total = len; if (position / 1000 !== pos) moved = now(); halted = isPaused && !isBuffering; filling = isBuffering; pos = position / 1000; len = duration / 1000;
  if (!isPaused) Sp.blocked = false;
  if (end && song) return finish(); // Spotify keeps saying "playing" after the last second, then goes quiet
  if (end) return;
  if (!isPaused && !isBuffering && pos > 0 && (pos !== was || on)) { // Spotify says it is playing before any sound, so wait for it to move; also when the visitor presses play inside Spotify's player
    calm(); want = null; stuck = Sp.lost = false; if (!song) { song = loaded; danced = 0; } stale = false;
    dancing(true);
  } else if (isPaused) {
    const ended = on && total > 0 && (pos >= total - .5 || (pos < .5 && was >= total - 1.5));
    if (ended && song) return finish(); dancing(false); stuck = false;
  } else if (isBuffering && on) { dancing(false); stuck = true; }
  tell();
}

// Get a song into the player without starting it. A load takes a second or two, so do it as early as possible.
function prep(s) {
  if (loaded?.uri === s.uri && !stale) return;
  const again = stale; loaded = s; stale = false; if (!cur) return;
  halted = true; since1 = now();
  if (touch) {
    const p = pool.find(p => p.song.uri === s.uri) || spare();
    if (!p) return show(add(s)); show(p); if (p.song.uri === s.uri && !again) return;
  }
  ready = false; reload(cur, s);
}
// Every play command starts the song over, and two close together can leave the player saying it plays with no sound. So send one,
// leave it alone while it buffers, and try once more only if the song never moves. If it is still paused after that, the browser
// wants the press to be inside Spotify's player. On a phone a second try comes too late after the tap to help, so say so sooner,
// and sooner still when the song was not loaded yet at the tap.
function start(late) {
  calm(); halted = true; filling = false; ctl.play();
  let slow = touch;
  const again = () => { if (!want) return; if (filling) tries.push(setTimeout(again, 3000)); else { ctl.play(); tries.push(setTimeout(giveUp, 6000)); } };
  const giveUp = () => { if (!want) return; if (filling) return tries.push(setTimeout(giveUp, 3000)); if (!halted) { if (!slow) return lose(); slow = false; return tries.push(setTimeout(giveUp, 6500)); } Sp.blocked = true; want = null; tell(); };
  tries = [touch ? setTimeout(giveUp, late ? 2000 : 4500) : setTimeout(again, 5000)];
}
function play(s) {
  calm(); dancing(false); song = want = s; danced = pos = len = 0; since1 = now(); stuck = Sp.lost = Sp.blocked = false;
  prep(s); if (ready) start(); // or once it is ready
  tell();
}
function stop() { calm(); const was = song; want = song = null; if (ready && was) ctl.pause(); dancing(false); pos = 0; stuck = Sp.lost = Sp.blocked = false; tell(); }
const pause = () => { calm(); want = null; if (ready) ctl.pause(); dancing(false); stuck = false; tell(); };
function resume() { if (!song) return; if (!pos || Sp.lost) return play(song); if (ready) ctl.resume(); }
const beat = () => song ? (danced + (on ? now() - since : 0)) * song.bpm / 60 / (song.half ? 2 : 1) : 0;

window.Sp = { load, search, recommend, mount, prep, warm, touch, play, stop, pause, resume, wake() { }, beat, secs: () => pos, blocked: false, lost: false, onchange: null, onended: null, get len() { return len || song?.sec || 0; }, get on() { return on; }, get wait() { return !!want || stuck; }, get state() { return !song ? 'idle' : on ? 'playing' : want || stuck ? 'loading' : Sp.lost ? 'lost' : 'paused'; }, get song() { return song; } };
}
