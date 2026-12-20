// Screen effects (docs/contracts/installed-modules.md, "Screen effects"):
// drawn by the engine over the page and under the popups, in a layer
// that ignores touches (snow: a canvas for the sky, one for the ground).
// A module that asked for an effect in its manifest (theme.screen_effects:
// {module id: [effects]}) turns it on with a retained message on
// jukebox/<id>/screen/effect:
//   {"v": 1, "effect": "snow", "density": 1-10, "speed": 1-10,
//    "size": "small" | "mixed" | "big", "wind": 0-10, "depth": 0-10}
// (each optional; before v0.4.11 only "amount": "light" | "normal" | "heavy")
// or {"v": 1, "effect": null} to turn it off. It counts only while the
// module's heartbeat is fresh, so a module that stops or is removed takes
// its effect with it. Nothing is drawn (and nothing runs) with no effect
// on, or while the screen is asleep.

import { watchTopic } from './bus.js';
import { Snow } from './snow.js';
import { store } from './store.js';

const FPS = 30;
// The sky (the falling flakes) is drawn at half the screen's resolution and
// scaled up: soft flakes look the same, and there's a quarter as much canvas
// for the browser to hand to the GPU every frame (at full size the snow cost
// the cabinet's kiosk about 35% of a core).
const SKY_SCALE = 0.5;
const IDLE_MS = 60000;          // quiet this long, then a touch calls the plow (deep snow)
const ALIVE_MS = 20000;         // a heartbeat older than this: the module's gone
const CHECK_MS = 5000;
const GROUND_EVERY_MS = 3000;   // the picture area's bottom, looked up again

let layer = null;
let canvas = null;              // the sky
let groundCanvas = null;        // the ground: a strip along the bottom (snow.stripTop)
let snow = null;
let running = false;
let last = 0;
let groundAt = 0;
const wanted = new Map();       // module id -> its effect message
let shownHaze = 0;
const beats = new Map();        // module id -> when its heartbeat was last heard

export function initEffects(allowed) {
  const ids = Object.keys(allowed || {}).filter(id => (allowed[id] || []).includes('snow'));
  if (!ids.length) return;
  layer = document.createElement('div');
  layer.id = 'jb-effects';
  layer.setAttribute('aria-hidden', 'true');
  layer.hidden = true;
  canvas = document.createElement('canvas');
  groundCanvas = document.createElement('canvas');
  layer.append(canvas, groundCanvas);
  document.body.append(layer);
  for (const id of ids) {
    const topic = `jukebox/${id}/screen/effect`, beat = `jukebox/${id}/heartbeat`;
    watchTopic(topic);
    watchTopic(beat);
    store.watch(canvas, `topic:${topic}`, msg => { wanted.set(id, msg); update(); });
    store.watch(canvas, `topic:${beat}`, msg => { if (msg) beats.set(id, Date.now()); if (!running) update(); });
  }
  store.watch(canvas, 'display', () => update());
  // The first knob turn or keypad press after a quiet minute: deep snow
  // gets cleared for whoever's there.
  let lastActivity = Date.now();
  store.watch(canvas, 'activity', at => {
    if (!at) return;
    const quiet = at - lastActivity;
    lastActivity = at;
    if (running && quiet > IDLE_MS) snow.wake();
  });
  addEventListener('resize', () => { if (snow) size(); });
  setInterval(update, CHECK_MS);
}

// The snow a module asks for now (the most of it, if several do), or null.
const OLD_AMOUNTS = { light: 3, normal: 5, heavy: 8 };
function current() {
  let best = null;
  for (const [id, msg] of wanted) {
    if (!msg || msg.v !== 1 || msg.effect !== 'snow') continue;
    if (Date.now() - (beats.get(id) || 0) > ALIVE_MS) continue;
    const tune = { ...msg, density: msg.density ?? OLD_AMOUNTS[msg.amount] ?? 5 };
    if (!best || tune.density > best.density) best = tune;
  }
  return best;
}

function update() {
  if (!canvas) return;
  const tune = store.get('display')?.asleep ? null : current();
  if (!tune) {
    if (running) {
      running = false;
      layer.hidden = true;
      layer.style.backgroundColor = '';
      shownHaze = 0;
      snow.drawnAt = -1;          // draw it all again when it comes back
      snow.prev = null;
    }
    return;
  }
  if (!snow) {
    snow = new Snow(canvas.getContext('2d'), groundCanvas.getContext('2d'));
    loadSprites().then(sheets => snow.useSprites(sheets)).catch(e => console.warn('snow sprites:', e));
    size();
  }
  if (snow.setTune(tune)) groundCanvas.style.top = `${snow.stripTop}px`;
  if (!running) {
    running = true;
    layer.hidden = false;
    last = performance.now();
    requestAnimationFrame(frame);
  }
}

// The canvas fills the panel; the snow lands on the bottom of the picture
// area (#jb-root, fitted inside the cabinet's glass by display.js).
// The plow, the snow blower, the skater, the skiers and the snowmobile:
// sprite strips in engine/snow (made with tools/snow-art), loaded once.
async function loadSprites() {
  const meta = await (await fetch('/engine/snow/sprites.json')).json();
  const sheets = {};
  await Promise.all(Object.entries(meta).map(async ([name, m]) => {
    const img = new Image();
    await new Promise((ok, no) => {
      img.onload = ok;
      img.onerror = () => no(new Error(`${m.src} didn't load`));
      img.src = `/engine/snow/${m.src}`;
    });
    sheets[name] = { ...m, img };
  }));
  return sheets;
}

function size() {
  canvas.width = Math.round(innerWidth * SKY_SCALE);
  canvas.height = Math.round(innerHeight * SKY_SCALE);
  canvas.getContext('2d').setTransform(SKY_SCALE, 0, 0, SKY_SCALE, 0, 0);
  snow.resize(innerWidth, innerHeight, ground());
  groundCanvas.style.top = `${snow.stripTop}px`;
}

function ground() {
  const r = document.getElementById('jb-root')?.getBoundingClientRect();
  return r && r.height > 0 ? Math.min(innerHeight, r.bottom) : innerHeight;
}

function frame(now) {
  if (!running) return;
  requestAnimationFrame(frame);
  if (now - last < 1000 / FPS - 2) return;
  const dt = Math.min(0.1, (now - last) / 1000);
  last = now;
  if (now - groundAt > GROUND_EVERY_MS) {
    groundAt = now;
    const g = ground();
    if (Math.abs(g - snow.ground) > 1) size();
  }
  snow.step(dt);
  snow.draw();
  // A blizzard whitens the air: the layer's own colour, so the flakes
  // still erase only where they were.
  const haze = Math.round(snow.haze() * 100) / 100;
  if (haze !== shownHaze) {
    shownHaze = haze;
    layer.style.backgroundColor = haze ? `rgba(235,242,255,${haze})` : '';
  }
}
