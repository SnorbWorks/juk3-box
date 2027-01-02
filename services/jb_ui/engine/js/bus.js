// The engine's link to the MQTT bus. Messages land in the store; blocks
// read the store, never the bus.

import { click, rotate } from './focus.js';
import { store } from './store.js';
import { libraryIndex } from './tracks.js';

let client = null;

// The admin's preview runs this same engine in a browser elsewhere on the
// network (index.html?preview). It shows the live jukebox but must never
// act on it: a keypad pick seen by both the kiosk and a preview would be
// picked twice. So a preview publishes nothing.
export const PREVIEW = new URLSearchParams(location.search).has('preview');

// Only what the engine uses. Not jukebox/#: that would also pull in large
// payloads it ignores (e.g. the retained crawl-result).
const HANDLERS = {
  'jukebox/jb-source-helper/pairing': p => store.set('helperPairing', p),
  'jukebox/jb-source-local/event': e => store.set('driveEvent', { ...e, at: Date.now() }),
  'jukebox/jb-admin/drive-offers': o => store.set('driveOffers', o.offers || []),
  'jukebox/jb-source-phone/connected': c => store.set('phone', c),
  // Which phone has the jukebox, Bluetooth or the app (jb-core's phone_choice.py),
  // and a phone that arrived meanwhile (offered); the app's phones; drives in.
  'jukebox/jb-core/source': s => store.set('source', s),
  'jukebox/jb-source-helper/connected': h => store.set('helper', h),
  'jukebox/jb-source-helper/settings': s => store.set('helperSettings', s),
  // Apple Music (catalog.js): whether it can be browsed now, and its genres.
  // The charts and a playlist's or album's songs are watched as they're needed.
  'jukebox/jb-source-helper/catalog/status': s => store.set('catalogStatus', s),
  'jukebox/jb-source-helper/catalog/genres': g => store.set('catalogGenres', g),
  // New covers from the app landed: tiles drawn before them load them now.
  'jukebox/jb-source-helper/artwork': a => store.set('coversAt', a.at),
  'jukebox/jb-library/drives-in': d => store.set('drivesIn', d.drives || []),
  'jukebox/jb-source-phone/sync': s => store.set('phoneSync', s),
  'jukebox/jb-core/queue': q => store.set('queue', q),
  'jukebox/jb-library/tracks': lib => {
    store.set('library', libraryIndex(lib.tracks || []));
    store.set('tracks', lib.tracks || []);
  },
  // Apple Music songs played here (jb-library): they join Recents and Most
  // Played only, never the song list. Views draw from 'tracks', so redraw them.
  'jukebox/jb-library/catalog-plays': p => {
    store.set('catalogPlays', p.tracks || []);
    if (store.get('tracks')) store.set('tracks', store.get('tracks'));
  },
  'jukebox/jb-library/playlists': p => store.set('playlists', p.playlists || []),
  'jukebox/jb-library/albums': a => store.set('albums', a),
  'jukebox/jb-crawl/album': s => store.set('albumFetch', s),
  'jukebox/jb-core/entry': e => { activity(); store.set('entry', e); },
  'jukebox/jb-core/selection': s => store.set('selection', s),
  'jukebox/jb-audio/state': v => store.set('volume', v),
  'jukebox/jb-core/notice': n => store.set('notice', n),
  // A software update is about to restart the jukebox to install (jb-update,
  // retained): a full-screen notice so the restart isn't taken for a crash.
  'jukebox/jb-update/installing': n => store.set('installing', n),
  'jukebox/jb-core/power': p => store.set('power', p),
  'jukebox/jb-source-phone/phones': p => store.set('phones', p.phones || []),
  'jukebox/jb-source-phone/pairing': s => store.set('pairing', s),
  'jukebox/jb-source-phone/switch': s => store.set('phoneSwitch', s),
  'jukebox/jb-source-phone/bluetooth': b => store.set('bluetooth', b),
  'jukebox/jb-audio/airplay': a => store.set('airplay', a.receivers || []),
  'jukebox/jb-display/state': d => store.set('display', d),
  'jukebox/jb-core/pick-problem': p => store.set('pickProblem', { ...p, at: Date.now() }),
  'jukebox/jb-input/gesture': knob,
  // Setup is open on a phone or computer: the cabinet's setup screen (setup.js).
  'jukebox/jb-admin/setup': s => store.set('setup', s),
  // The owner published a change in the admin (settings, layouts, theme):
  // start again with it. A preview is reloaded by the admin instead.
  // A module's own settings (what: ["module:<id>"]) are that module's
  // business: no reload for those.
  'jukebox/jb-admin/changed': p => {
    const what = Array.isArray(p?.what) ? p.what : [];
    if (what.length && what.every(w => String(w).startsWith('module:'))) return;
    if (!PREVIEW) location.reload();
  },
};

// Every source reports now-playing on jukebox/<its id>/now-playing (the
// phone, USB drives, the Juk3box Helper app, the 440's records: whatever is
// installed, docs/contracts/modules.md). Only one plays at a time (jb-core
// pauses or stops the others), so the screen shows the one playing -- or,
// when none is, the last one that was.
const NOW_PLAYING = 'jukebox/+/now-playing';
const nowPlayingSource = topic => {
  const m = /^jukebox\/([^/]+)\/now-playing$/.exec(topic);
  return m ? m[1] : null;
};
let npSource = 'jb-source-phone';
function nowPlayingFrom(source, np) {
  if (np?.status === 'playing') npSource = source;
  if (source === npSource) store.set('nowPlaying', np);
}

// The knob arrives from jb-input, which grabs the keypad exclusively, so
// navigation works whether or not the kiosk window has keyboard focus.
// A turn carries signed steps, clockwise positive.
function knob(g) {
  if (g.control !== 'knob' && g.control !== 'volume') return;
  activity();
  if (asleepSwallow()) return;
  // Volume keys (a keyboard's up and down): main.js opens the volume popup.
  if (g.control === 'volume') {
    if (Number.isInteger(g.steps)) store.set('volumeKey', { steps: g.steps, at: Date.now() });
    return;
  }
  if (g.gesture === 'turn' && Number.isInteger(g.steps)) rotate(g.steps);
  else if (g.gesture === 'click') click();
}

// The screen is asleep (jb-display): the first turn or click only wakes it
// (jb-display hears it too and turns the screen on), so nothing is picked
// in the dark. Once per sleep: if jb-display has gone away its retained
// state may still say asleep, and the knob must not stay dead.
let swallowed = false;
function asleepSwallow() {
  if (!store.get('display')?.asleep) {
    swallowed = false;
    return false;
  }
  if (swallowed) return false;
  swallowed = true;
  return true;
}

// Someone is using the jukebox (knob or keypad).
function activity() {
  store.set('activity', Date.now());
}

// Topics blocks from modules show (installed-modules.md), and Apple Music's
// lists (catalog.js): each message is kept in the store as "topic:<topic>".
// `tick` names a store key also set on every message, for a block that
// shows whichever of several topics.
const extra = new Set();
const ticks = new Map();   // topic -> store key
export function watchTopic(topic, tick) {
  if (tick) ticks.set(topic, tick);
  if (extra.has(topic) || HANDLERS[topic]) return;
  extra.add(topic);
  if (client?.connected) client.subscribe(topic);
}

// Stop watching a topic and forget its message (a long list no longer shown).
export function unwatchTopic(topic) {
  if (!extra.delete(topic)) return;
  if (client?.connected) client.unsubscribe(topic);
  store.set(`topic:${topic}`, undefined);
  ticks.delete(topic);
}

export function publish(topic, payload) {
  if (PREVIEW) return;
  client?.publish(topic, JSON.stringify(payload));
}

export function connectBus() {
  // timerVariant 'native': the default keepalive timers break when NTP
  // jumps the Pi's clock forward at boot (no RTC), and the connection then
  // drops every few seconds forever. See the 2026-09-29 fix (6d1ccaf).
  // The kiosk loads the page from the jukebox itself and reaches the broker
  // directly; the admin's preview, in a browser elsewhere, through the
  // admin's relay (the broker only answers the jukebox: jb_admin/bus_relay.py).
  const local = ['127.0.0.1', 'localhost', ''].includes(location.hostname);
  const url = local ? `ws://${location.hostname || 'localhost'}:9001`
    : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/bus`;
  client = mqtt.connect(url, { timerVariant: 'native' });
  client.on('connect', () => {
    store.set('bus', 'connected');
    client.subscribe([...Object.keys(HANDLERS), NOW_PLAYING, ...extra]);
  });
  client.on('close', () => store.set('bus', 'disconnected'));
  client.on('message', (topic, payload) => {
    // mqtt.js calls this from inside its stream parser; an exception
    // escaping here can tear down the connection. One bad message should
    // cost that message only.
    try {
      const npFrom = nowPlayingSource(topic);
      if (HANDLERS[topic]) HANDLERS[topic](JSON.parse(payload.toString()));
      else if (npFrom) nowPlayingFrom(npFrom, payload.length ? JSON.parse(payload.toString()) : null);
      else if (extra.has(topic)) {
        store.set(`topic:${topic}`, payload.length ? JSON.parse(payload.toString()) : null);
        if (ticks.has(topic)) store.set(ticks.get(topic), Date.now());
      }
    } catch (e) {
      console.error('bad message on', topic, e);
    }
  });
}
