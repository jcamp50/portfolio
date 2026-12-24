/* Real songs through Spotify's own embedded player. Same shape as Mv, so the page can use either.
   Sp.load() gets the songs (or null, then keep Mv's samples). Sp.mount(el) puts Spotify's player in el. */
{
const API = 'https://open.spotify.com/embed/iframe-api/v1';
let ctl = null, ready = false, song = null, on = false, want = null, loaded = '', list = [], tries = [];
let danced = 0, since = 0, pos = 0, len = 0, sent = '', halted = true;
const now = () => performance.now() / 1000;
const tell = () => { const s = `${song?.uri}|${on}|${Sp.blocked}`; if (s !== sent) { sent = s; Sp.onchange?.(); } };
function dancing(v) { if (v === on) return; if (v) since = now(); else danced += now() - since; on = v; }
function calm() { tries.forEach(clearTimeout); tries = []; }

async function load(from = '/api/songs') {
  try {
    const r = await fetch(from); if (!r.ok) return null;
    const { songs } = await r.json(); if (!songs?.length) return null;
    // Spotify no longer shares tempo, so each place in the list borrows a sample's dance and its speed.
    return list = songs.map((s, i) => { const { d, n, bpm, half, col } = Mv.SONGS[i % Mv.SONGS.length]; return { t: s.title, a: s.artist, uri: s.uri, url: s.url, cover: s.cover, sec: s.seconds, d, n, bpm, half, col }; });
  } catch { return null; }
}

function mount(el, first = list[0]) {
  return new Promise((done, fail) => {
    setTimeout(fail, 12000, new Error('Spotify player did not start')); // ad blockers can stop it without an error
    window.onSpotifyIframeApiReady = api => api.createController(el, { uri: first.uri, width: '100%', height: 80 }, c => {
      ctl = c; loaded = first.uri;
      c.addListener('ready', () => { ready = true; if (want) { const s = want; want = null; play(s); } done(); });
      c.addListener('playback_update', e => update(e.data));
    });
    const s = document.createElement('script'); s.src = API; s.async = true; s.onerror = () => fail(new Error('Spotify player did not load')); document.head.append(s);
  });
}

function update({ isPaused, isBuffering, position, duration }) {
  const was = pos, total = len; halted = isPaused; pos = position / 1000; len = duration / 1000;
  if (!isPaused && !isBuffering && pos > 0) { // Spotify says it is playing before any sound, so wait for it to move; also when the visitor presses play inside Spotify's player
    calm(); Sp.blocked = false; if (!song) { song = list.find(s => s.uri === loaded) || null; danced = 0; }
    dancing(true);
  } else if (isPaused) {
    const ended = on && total > 0 && (pos >= total - .5 || (pos < .5 && was >= total - 1.5));
    dancing(false); if (ended) { song = null; pos = 0; }
  } else dancing(false);
  tell();
}

function play(s) {
  calm(); dancing(false); song = s; danced = pos = len = 0; Sp.blocked = false; halted = true;
  if (!ready) { want = s; return tell(); }
  if (loaded === s.uri) ctl.restart(); else { ctl.loadEntity(s.uri); loaded = s.uri; }
  ctl.play();
  // A new song can miss the first call. Some browsers want the press to be inside Spotify's player.
  tries = [setTimeout(() => { if (halted) ctl.play(); }, 1500), setTimeout(() => { Sp.blocked = true; tell(); }, 4500)];
  tell();
}
function stop() { calm(); want = null; if (ready && song) ctl.pause(); dancing(false); song = null; pos = 0; tell(); }
const pause = () => { calm(); want = null; if (ready) ctl.pause(); dancing(false); tell(); }, resume = () => { if (song && ready) ctl.resume(); };
const beat = () => song ? (danced + (on ? now() - since : 0)) * song.bpm / 60 / (song.half ? 2 : 1) : 0;

window.Sp = { load, mount, play, stop, pause, resume, wake() { }, beat, secs: () => pos, blocked: false, onchange: null, get len() { return len || song?.sec || 0; }, get on() { return on; }, get song() { return song; } };
}
