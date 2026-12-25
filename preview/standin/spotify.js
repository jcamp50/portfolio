/* Real songs through Spotify's own embedded player. Same shape as Mv, so the page can use either.
   Sp.search(text) finds songs to play, and Sp.recommend(song) adds one to the visitors' playlist.
   Sp.load() gets the songs (or null, then keep Mv's samples). Sp.mount(el) puts Spotify's player in el. */
{
const API = 'https://open.spotify.com/embed/iframe-api/v1';
let ctl = null, ready = false, song = null, on = false, want = null, loaded = null, list = [], tries = [];
let danced = 0, since = 0, pos = 0, len = 0, sent = '', halted = true, filling = false;
const now = () => performance.now() / 1000;
const tell = () => { const s = `${song?.uri}|${on}|${!!want}|${Sp.blocked}`; if (s !== sent) { sent = s; Sp.onchange?.(); } };
function dancing(v) { if (v === on) return; if (v) since = now(); else danced += now() - since; on = v; }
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
    window.onSpotifyIframeApiReady = api => api.createController(el, { uri: first.uri, width: '100%', height: 80 }, c => {
      ctl = c; if (!loaded) loaded = first; else if (loaded.uri !== first.uri) c.loadEntity(loaded.uri); // clicked before the player was here
      c.addListener('ready', () => { ready = true; done(); if (want) start(); }); // comes again after every load
      c.addListener('playback_update', e => { if (ready) update(e.data); });
    });
    const s = document.createElement('script'); s.src = API; s.async = true; s.onerror = () => fail(new Error('Spotify player did not load')); document.head.append(s);
  });
}

function update({ isPaused, isBuffering, position, duration }) {
  const was = pos, total = len; halted = isPaused && !isBuffering; filling = isBuffering; pos = position / 1000; len = duration / 1000;
  if (!isPaused) Sp.blocked = false;
  if (!isPaused && !isBuffering && pos > 0) { // Spotify says it is playing before any sound, so wait for it to move; also when the visitor presses play inside Spotify's player
    calm(); want = null; if (!song) { song = loaded; danced = 0; }
    dancing(true);
  } else if (isPaused) {
    const ended = on && total > 0 && (pos >= total - .5 || (pos < .5 && was >= total - 1.5));
    dancing(false); if (ended) { const s = song; song = null; pos = 0; tell(); if (s) return Sp.onended?.(s); }
  } else dancing(false);
  tell();
}

// Get a song into the player without starting it. A load takes a second or two, so do it as early as possible.
function prep(s) {
  if (loaded?.uri === s.uri) return;
  loaded = s; if (!ctl) return;
  ready = false; halted = true; ctl.loadEntity(s.uri);
}
// Every play command starts the song over, and two close together can leave the player saying it plays with no sound. So send one,
// leave it alone while it buffers, and try once more only if the song never moves. If it is still paused after that, the browser
// wants the press to be inside Spotify's player.
function start() {
  calm(); halted = true; filling = false; ctl.play();
  const again = () => { if (!want) return; if (filling) tries.push(setTimeout(again, 3000)); else { ctl.play(); tries.push(setTimeout(giveUp, 6000)); } };
  const giveUp = () => { if (!want) return; if (filling) return tries.push(setTimeout(giveUp, 3000)); Sp.blocked = halted; want = null; tell(); };
  tries = [setTimeout(again, 5000)];
}
function play(s) {
  calm(); dancing(false); song = want = s; danced = pos = len = 0; Sp.blocked = false;
  prep(s); if (ready) start(); // or once it is ready
  tell();
}
function stop() { calm(); const was = song; want = song = null; if (ready && was) ctl.pause(); dancing(false); pos = 0; Sp.blocked = false; tell(); }
const pause = () => { calm(); want = null; if (ready) ctl.pause(); dancing(false); tell(); };
function resume() { if (!song) return; if (!pos) return play(song); if (ready) ctl.resume(); }
const beat = () => song ? (danced + (on ? now() - since : 0)) * song.bpm / 60 / (song.half ? 2 : 1) : 0;

window.Sp = { load, search, recommend, mount, prep, play, stop, pause, resume, wake() { }, beat, secs: () => pos, blocked: false, onchange: null, onended: null, get len() { return len || song?.sec || 0; }, get on() { return on; }, get wait() { return !!want; }, get song() { return song; } };
}
