// Snow on the screen (a screen effect, effects.js; the owner, Dec 20: "a
// winter snowfall overlay on top of the kiosk ... snow accumulating on the
// bottom of the screen, with real gravity physics ... a snow plow could come
// by and get rid of it. or a guy with a snow blower ... fun ice skater
// animations now and again").
//
// Self-contained: give it a 2D canvas context, its size and where the
// ground is, call step(dt) and draw(). No DOM, no bus (tests and the
// harness drive it with their own clock).
//
// The owner's knobs (setTune, from the module's settings): density 1-10
// (how much snow), speed 1-10 (how fast it falls), size small / mixed /
// big, wind 0-10, depth 0-10 (how deep it can pile up; 0: it doesn't).
// 5, mixed, 3, 5 are the usual. The top of each is a real blizzard
// (owner: "id like the blizzard to REALLY be a blizzard"): density 10 is
// about 13 times the flakes, speed 10 nearly 4 times as fast, wind past 3
// blows steadily one way with gusts on top; fast flakes are drawn as
// streaks, and heavy snow brings a white haze that thickens in the gusts
// (haze(), for the caller's layer).
//
// Cheap to draw (measured on the Pi 5): with a second canvas for the ground
// (a strip along the bottom, from stripTop down), the sky erases only where
// each flake was instead of the whole screen, and the ground is drawn again
// four times a second while the snow is only piling up, every frame only
// while the plow, the blower or the skater goes by. With one canvas it
// draws everything every frame (tests, the harness).
//
//   flakes   fall under gravity toward their terminal speed (bigger ones
//            faster), blown by a wind that shifts and gusts, swaying as they
//            go; three depths, the far ones smaller, slower and fainter.
//   ground   a height per column. A flake that lands adds to it (some
//            places more than others, so it drifts unevenly); snow slides
//            off slopes steeper than its angle of repose, and the wind
//            pushes a little downwind: drifts. It builds slowly, to at most
//            CAP of the screen.
//   clearing now and then (or once it's deep) a snow plow drives across
//            pushing a mound ahead of its blade, or a man with a snow blower
//            walks across throwing an arc of snow; behind them it's clear.
//   skater   now and then a skater glides along the top of the snow, with a
//            spin or a little jump.

const TAU = Math.PI * 2;
const CELL = 6;                 // ground column width, px (at 1080 high)
const CAP = 0.11;               // the snow at most this much of the height, at depth 5
const DEEP_CAP = 0.5;           // ... and at depth 10: half the screen (owner: "to even cover like 1/2 the screen")
const FULL_FOR_S = 8 * 60;      // past depth 5 the plow comes by itself only once it's sat full this long
const FILL_S = 14 * 60;         // to fill to the cap, at the usual amount, seconds
const REPOSE = 0.4;             // the steepest slope snow holds
const FLAKES = 120;             // flakes on a 1920x1080 screen at density 5
const AMOUNTS = { light: 3, normal: 5, heavy: 8 };          // the older "amount" words, as densities
const SIZES = { small: [1.0, 2.2], mixed: [1.3, 4.8], big: [3.0, 6.0] };   // flake radius, px at 1080
const TUNE = { density: 5, speed: 5, size: 'mixed', wind: 3, depth: 5 };
const STREAK = 150;             // faster than this (px/s at 1080), a flake is drawn as a streak
const FULL_CLEAR = 450;         // more flakes than this: erase the whole sky, it's cheaper
const CLEAR_EVERY_S = [9 * 60, 20 * 60];
const SKATE_EVERY_S = [3 * 60, 8 * 60];
const ROOM = 420;               // over the snow, for the plow, the spray, a skier's or the snowmobile's jumps (px at 1080)
const GROUND_EVERY_S = 0.25;    // the ground drawn again this often while nothing goes by

const rand = (a, b) => a + Math.random() * (b - a);

export class Snow {
  constructor(ctx, groundCtx = null) {
    this.ctx = ctx;
    this.gctx = groundCtx;
    this.drawnAt = -1;            // when the ground was last drawn
    this.prev = null;             // where the flakes were drawn: x, y, r for each
    this.t = 0;
    this.tune = { ...TUNE };
    this.windDir = Math.random() < 0.5 ? -1 : 1;   // which way a strong wind blows
    this.flakes = [];
    this.spray = [];            // snow thrown by the blower or the plow: [x, y, vx, vy, life]
    this.actor = null;          // the plow, the blower or the skater going by
    this.nextClear = rand(...CLEAR_EVERY_S);
    this.nextSkate = rand(...SKATE_EVERY_S);
    this.resize(ctx.canvas.width, ctx.canvas.height, ctx.canvas.height);
  }

  // The canvas is w x h; the ground (the bottom of the picture area) at y = ground.
  resize(w, h, ground) {
    const old = this.h;
    this.w = w;
    this.hgt = h;
    this.ground = Math.min(h, ground || h);
    this.s = h / 1080;
    this.cell = Math.max(3, Math.round(CELL * this.s));
    this.cols = Math.ceil(w / this.cell) + 1;
    const d = this.tune.depth;
    this.cap = h * (d <= 5 ? CAP * d / 5 : CAP + (DEEP_CAP - CAP) * (d - 5) / 5);
    // The ground's own canvas: the strip from stripTop to the bottom.
    this.stripTop = Math.max(0, Math.floor(this.ground - this.cap * 1.25 - ROOM * this.s));
    if (this.gctx) {
      this.gctx.canvas.width = w;
      this.gctx.canvas.height = h - this.stripTop;
    }
    this.prev = null;
    this.drawnAt = -1;
    // Keep what's fallen, stretched to the new width.
    const h2 = new Float32Array(this.cols);
    if (old) for (let i = 0; i < this.cols; i++) h2[i] = Math.min(this.cap * 1.25, old[Math.floor(i / this.cols * old.length)]);
    this.h = h2;
    // Where it piles more: a few soft humps (drifts form there first).
    this.weight = new Float32Array(this.cols);
    const humps = [0, 1, 2, 3].map(() => [rand(0, 1), rand(0.08, 0.22), rand(0.4, 1)]);
    for (let i = 0; i < this.cols; i++) {
      const x = i / this.cols;
      this.weight[i] = 0.55 + humps.reduce((a, [c, wd, k]) => a + k * Math.exp(-(((x - c) / wd) ** 2)), 0);
    }
    this.fill();
  }

  setAmount(amount) {
    this.setTune({ density: AMOUNTS[amount] ?? 5 });
  }

  // The owner's knobs; anything missing or out of range keeps its value.
  // True when the ground's strip moved (the depth changed): the caller
  // places its ground canvas again (stripTop).
  setTune(t = {}) {
    const n = { ...this.tune };
    const num = (k, lo, hi) => { const v = Number(t[k]); if (t[k] != null && Number.isFinite(v)) n[k] = Math.max(lo, Math.min(hi, v)); };
    num('density', 1, 10);
    num('speed', 1, 10);
    num('wind', 0, 10);
    num('depth', 0, 10);
    if (SIZES[t.size]) n.size = t.size;
    const resized = n.size !== this.tune.size, deeper = n.depth !== this.tune.depth;
    this.tune = n;
    if (resized) for (const f of this.flakes) f.r = this.radius(f.z);
    if (deeper) this.resize(this.w, this.hgt, this.ground);
    else this.fill();
    return deeper;
  }

  fill() {
    const n = Math.round(FLAKES * 2 ** ((this.tune.density - 5) * 0.75) * (this.w * this.hgt) / (1920 * 1080));
    if (n === this.flakes.length) return;
    while (this.flakes.length < n) this.flakes.push(this.flake(true));
    this.flakes.length = n;
    this.prev = null;             // erase the whole sky once
  }

  flake(anywhere) {
    const z = [0.45, 0.7, 1][Math.floor(Math.random() * 3)];
    const r = this.radius(z);
    return { x: rand(-0.05, 1.05) * this.w, y: anywhere ? rand(0, this.ground) : rand(-40, -5) * this.s,
             r, z, vx: 0, vy: 0, ph: rand(0, TAU), sw: rand(0.6, 1.6) };
  }

  radius(z) {
    return rand(...SIZES[this.tune.size]) * this.s * z;
  }

  // The wind now: gusts swinging both ways; past 3, a steady blow one way too.
  wind() {
    const t = this.t, k = this.tune.wind;
    const gusts = 0.45 * Math.sin(t / 23) + 0.25 * Math.sin(t / 7.3 + 1.3) + 0.15 * Math.sin(t / 2.1 + 4);
    const steady = Math.max(0, (k - 3) / 7) ** 1.5 * 6;
    return k / 3 * gusts + this.windDir * steady * (1 + 0.35 * Math.sin(t / 3.1) * Math.sin(t / 1.7));
  }

  fall() {
    const v = this.tune.speed;
    return v <= 5 ? 0.4 + 0.12 * v : 1 + (v - 5) * 0.55;   // 1 at 5, 3.75 at 10
  }

  // How white the air is (0 to about 0.3): heavy snow, more in the gusts.
  haze() {
    const d = Math.max(0, (this.tune.density - 6) / 4), w = Math.abs(this.wind());
    return d * (0.08 + Math.min(0.22, w * 0.03));
  }

  surface(x) {
    const i = Math.max(0, Math.min(this.cols - 1, Math.floor(x / this.cell)));
    return this.ground - this.h[i];
  }

  depth() {
    let sum = 0;
    for (let i = 0; i < this.cols; i++) sum += this.h[i];
    return sum / this.cols;
  }

  step(dt) {
    dt = Math.min(dt, 0.1);
    this.t += dt;
    const s = this.s, wind = this.wind(), fall = this.fall();
    // How much a landing flake adds, so the ground fills to the cap in about FILL_S.
    const landings = this.flakes.length * 70 * s * fall / Math.max(1, this.ground);   // a second, roughly
    // (more snow fills faster: about 14 minutes at 5, 6 at 10, an hour at 1)
    const add = this.cap / FILL_S * this.cols / Math.max(1, landings) * (this.tune.density / 5) ** 1.2;
    for (const f of this.flakes) {
      const term = (32 + 16 * f.r / s) * s * f.z * fall;   // terminal speed, px/s
      f.vy += (term - f.vy) * Math.min(1, dt * 2.2);        // gravity against the air
      f.vx = wind * 55 * s * f.z + Math.sin(this.t * f.sw + f.ph) * 14 * s;
      f.x += f.vx * dt;
      f.y += f.vy * dt;
      if (f.x < -0.08 * this.w) f.x += 1.16 * this.w;
      else if (f.x > 1.08 * this.w) f.x -= 1.16 * this.w;
      if (f.y >= this.surface(f.x)) {
        if (f.z === 1 && f.x >= 0 && f.x < this.w) {        // the near ones land on the screen's snow
          const i = Math.floor(f.x / this.cell), a = add * 3 * this.weight[i];
          for (let k = -2; k <= 2; k++) {                     // a flake's snow spreads a little
            const j = i + k;
            if (j >= 0 && j < this.cols) this.h[j] = Math.min(this.cap * 1.25, this.h[j] + a * [0.1, 0.2, 0.4, 0.2, 0.1][k + 2]);
          }
        }
        Object.assign(f, this.flake(false));
      }
    }
    this.settle(wind, dt);
    this.events(dt);
    for (const p of this.spray) {
      p[3] += 900 * s * dt;                                   // gravity
      p[0] += p[2] * dt;
      p[1] += p[3] * dt;
      p[4] -= dt;
    }
    this.spray = this.spray.filter(p => p[4] > 0 && p[1] < this.hgt);
  }

  // Snow slides off steep slopes; the wind nudges it downwind.
  settle(wind, dt) {
    const h = this.h, n = this.cols, lim = REPOSE * this.cell, k = Math.min(1, dt * 12), top = this.cap * 1.25;
    // Loose snow evens out a little (no single-column spikes), keeping the drifts.
    const e = Math.min(0.25, dt * 1.5);
    for (let i = 1; i < n - 1; i++) h[i] += e * ((h[i - 1] + h[i + 1]) / 2 - h[i]);
    // Too steep slides down: a sweep each way, so a fast pile can't outrun it.
    const slide = i => {
      const d = h[i] - h[i + 1];
      if (d > lim) { const m = (d - lim) * 0.5 * k; h[i] -= m; h[i + 1] += m; }
      else if (-d > lim) { const m = (-d - lim) * 0.5 * k; h[i + 1] -= m; h[i] += m; }
    };
    for (let i = 0; i < n - 1; i++) slide(i);
    for (let i = n - 2; i >= 0; i--) slide(i);
    // The wind carries a little downwind; each column gives once (from the
    // downwind end back), so it doesn't comb the surface.
    const blow = Math.min(1.5, Math.abs(wind)) * 0.0013 * dt * 60;   // a gale still only drifts it
    if (blow > 0) {
      if (wind > 0) for (let i = n - 2; i >= 0; i--) { const m = h[i] * blow; h[i] -= m; h[i + 1] += m; }
      else for (let i = 1; i < n; i++) { const m = h[i] * blow; h[i] -= m; h[i - 1] += m; }
    }
    for (let i = 0; i < n; i++) if (h[i] > top) h[i] = top;
  }

  // Who comes by ---------------------------------------------------------------------
  //
  // The plow and the man with the snow blower clear it; between times a
  // visitor: the skater, a cross-country skier, a downhill skier, a
  // snowmobile (those two want drifts to jump off). All drawn from sprite
  // strips (engine/snow/, made with tools/snow-art): until they've loaded
  // (useSprites), nobody comes.

  useSprites(sheets) {
    this.sprites = sheets;
  }

  events(dt) {
    if (this.actor) {
      this.actor.update(dt);
      if (this.actor.done) { this.actor = null; this.drawnAt = -1; }
      return;
    }
    this.nextClear -= dt;
    this.nextSkate -= dt;
    const deep = this.depth();
    // Up to depth 5 the plow or the blower comes every so often; deeper, the
    // snow is left to pile up, cleared when someone comes (wake) or once
    // it has sat full a long while.
    const piling = this.tune.depth > 5;
    this.fullFor = piling && deep > 0.85 * this.cap ? (this.fullFor || 0) + dt : 0;
    if (piling ? this.fullFor > FULL_FOR_S
               : (this.nextClear <= 0 && deep > 0.2 * this.cap) || deep > 0.8 * this.cap) {
      this.start(Math.random() < 0.5 ? 'plow' : 'blower');
    } else if (this.nextSkate <= 0) {
      const kinds = ['skater'];                    // no snow: the skater, on the bottom
      if (deep > 0.12 * this.cap && this.cap > 0) kinds.push('xc');
      if (deep > 0.3 * this.cap && this.cap > 30 * this.s) kinds.push('downhill', 'sled', 'sled');
      this.start(kinds[Math.floor(Math.random() * kinds.length)]);
    }
  }

  // Someone came to the jukebox after a quiet spell (effects.js: the knob
  // or the keypad): if the snow is deep, the plow or the blower comes now,
  // in a hurry. True when one did.
  wake() {
    const deep = this.depth();
    if (this.cap === 0 || deep < Math.max(0.3 * this.cap, 0.08 * this.hgt)) return false;
    if (this.actor && this.actor.clears) return false;   // already on its way
    if (!this.start(Math.random() < 0.5 ? 'plow' : 'blower')) return false;
    this.actor.speed *= 1.7;
    return true;
  }

  // Start one now (also for a test, or the owner's preview): plow, blower,
  // skater, xc, downhill, sled. False until the sprites are in.
  start(kind) {
    const make = ACTORS[kind];
    if (!make || !this.sprites?.[make.sprite]) return false;
    this.actor = new make(this, Math.random() < 0.5 ? 1 : -1);
    if (this.actor.clears) this.nextClear = rand(...CLEAR_EVERY_S);
    else this.nextSkate = rand(...SKATE_EVERY_S);
    this.drawnAt = -1;
    return true;
  }

  // Take snow off at x (the snowmobile's ruts, a skier's carving), thrown
  // up as spray behind, going the other way to dir.
  dig(x, amount, dir, power) {
    const i = Math.floor(x / this.cell), s = this.s;
    if (i < 0 || i >= this.cols) return;
    let took = 0;
    for (let k = -1; k <= 1; k++) {
      const j = i + k;
      if (j < 0 || j >= this.cols) continue;
      const m = Math.min(this.h[j], amount * (k ? 0.5 : 1));
      this.h[j] -= m;
      took += m;
    }
    const n = Math.min(3, Math.round(took / (3 * s) + Math.random()));
    for (let k = 0; k < n; k++) {
      this.spray.push([x, this.surface(x) - 4 * s, -dir * rand(0.4, 1) * power * s, -rand(0.3, 1) * power * 0.8 * s, 1.1]);
    }
  }

  // A burst of snow (a landing).
  burst(x, n, power) {
    const s = this.s, y = this.surface(x);
    for (let k = 0; k < n; k++) this.spray.push([x + rand(-20, 20) * s, y - 3 * s, rand(-1, 1) * power * s, -rand(0.3, 1) * power * s, 1.2]);
  }

  // Clear the ground over [x0, x1], leaving a dusting; what it took, px².
  clear(x0, x1) {
    let took = 0;
    const a = Math.max(0, Math.floor(Math.min(x0, x1) / this.cell));
    const b = Math.min(this.cols - 1, Math.floor(Math.max(x0, x1) / this.cell));
    for (let i = a; i <= b; i++) {
      const keep = Math.min(this.h[i], 2 * this.s);
      took += (this.h[i] - keep) * this.cell;
      this.h[i] = keep;
    }
    return took;
  }

  // Drawing --------------------------------------------------------------------------

  draw() {
    if (!this.gctx) {
      this.ctx.clearRect(0, 0, this.w, this.hgt);
      const haze = this.haze();
      if (haze > 0.005) { this.ctx.fillStyle = `rgba(235,242,255,${haze})`; this.ctx.fillRect(0, 0, this.w, this.hgt); }
      this.drawFlakes();
      this.drawStrip(this.ctx);
      return;
    }
    this.eraseFlakes();
    this.drawFlakes();
    if (this.actor || this.spray.length || this.drawnAt < 0 || this.t - this.drawnAt >= GROUND_EVERY_S) {
      const g = this.gctx;
      g.clearRect(0, 0, this.w, g.canvas.height);
      g.save();
      g.translate(0, -this.stripTop);
      this.drawStrip(g);
      g.restore();
      this.drawnAt = this.t;
    }
  }

  // The flakes, far ones first; where each went, kept to erase next time.
  drawFlakes() {
    const c = this.ctx, n = this.flakes.length, streak = (STREAK * this.s) ** 2;
    const prev = this.prev && this.prev.length === n * 5 ? this.prev : new Float32Array(n * 5);
    c.lineCap = 'round';
    for (const [z, alpha] of [[0.45, 0.45], [0.7, 0.7], [1, 0.95]]) {
      const dots = new Path2D(), lines = new Path2D();
      let width = 0, nl = 0;
      for (let i = 0; i < n; i++) {
        const f = this.flakes[i];
        if (f.z !== z) continue;
        let x2 = f.x, y2 = f.y;
        if (f.vx * f.vx + f.vy * f.vy > streak) {        // fast: a streak back along its path
          x2 = f.x - f.vx * 0.04; y2 = f.y - f.vy * 0.04;
          lines.moveTo(f.x, f.y); lines.lineTo(x2, y2);
          width += f.r; nl++;
        } else {
          dots.moveTo(f.x + f.r, f.y);
          dots.arc(f.x, f.y, f.r, 0, TAU);
        }
        const o = i * 5;
        prev[o] = f.x; prev[o + 1] = f.y; prev[o + 2] = x2; prev[o + 3] = y2; prev[o + 4] = f.r;
      }
      c.fillStyle = `rgba(255,255,255,${alpha})`;
      c.fill(dots);
      if (nl) {                                          // thinner and fainter than a flake: blowing snow
        c.strokeStyle = `rgba(255,255,255,${alpha * 0.65})`;
        c.lineWidth = Math.max(0.8 * this.s, 0.9 * width / nl);
        c.stroke(lines);
      }
    }
    this.prev = prev;
  }

  eraseFlakes() {
    const c = this.ctx, p = this.prev;
    if (!p || p.length > FULL_CLEAR * 5) { c.clearRect(0, 0, this.w, this.hgt); return; }
    for (let i = 0; i < p.length; i += 5) {
      const r = p[i + 4] + 3;          // and its soft edge, at half size too
      const x0 = Math.min(p[i], p[i + 2]), y0 = Math.min(p[i + 1], p[i + 3]);
      c.clearRect(x0 - r, y0 - r, Math.abs(p[i] - p[i + 2]) + 2 * r, Math.abs(p[i + 1] - p[i + 3]) + 2 * r);
    }
  }

  // The snow on the ground, whoever's going by, the snow they throw.
  drawStrip(c) {
    const s = this.s;
    this.drawGround(c);
    if (this.actor) this.actor.draw(c);
    if (this.spray.length) {
      c.beginPath();
      for (const [x, y] of this.spray) { c.moveTo(x + 2.4 * s, y); c.arc(x, y, 2.4 * s, 0, TAU); }
      c.fillStyle = 'rgba(255,255,255,0.9)';
      c.fill();
    }
  }

  drawGround(c) {
    const h = this.h, cell = this.cell, g = this.ground;
    let any = false;
    for (let i = 0; i < this.cols; i++) if (h[i] > 0.5) { any = true; break; }
    if (!any) return;
    c.beginPath();
    c.moveTo(0, g);
    c.lineTo(0, g - h[0]);
    for (let i = 1; i < this.cols; i++) {
      const x = i * cell, xm = x - cell / 2;
      c.quadraticCurveTo(xm - cell / 2, g - h[i - 1], xm, g - (h[i - 1] + h[i]) / 2);
    }
    c.lineTo(this.w, g - h[this.cols - 1]);
    c.lineTo(this.w, g);
    c.closePath();
    const top = g - this.cap * 1.25;
    const grad = c.createLinearGradient(0, top, 0, g);
    grad.addColorStop(0, '#ffffff');
    grad.addColorStop(0.6, '#eef5ff');
    grad.addColorStop(1, '#c9dcf2');
    c.fillStyle = grad;
    c.fill();
    c.strokeStyle = 'rgba(170,200,235,0.8)';
    c.lineWidth = 1.5 * this.s;
    c.stroke();
  }
}

// The visitors. Each is drawn from its sprite strip, facing right, flipped
// to go left; x is where it is (the front, for the plow and the blower).

// A frame of a sprite at (x, bottom y), its height `shown` (px at 1080),
// flipped for dir -1, turned by angle (radians, about its bottom centre).
function sprite(c, snow, name, frame, x, y, dir, angle = 0, squash = 1) {
  const sp = snow.sprites[name], k = snow.s * sp.shown / sp.h;
  const w = sp.w * k, h = sp.h * k, f = Math.floor(frame) % sp.frames;
  c.save();
  c.translate(x, y);
  if (angle) c.rotate(angle);
  c.scale(dir * squash, 1);
  c.drawImage(sp.img, f * sp.w, 0, sp.w, sp.h, -w / 2, -h, w, h);
  c.restore();
  return w;
}

function width(snow, name) {
  const sp = snow.sprites[name];
  return sp.w * snow.s * sp.shown / sp.h;
}

// Gone off the far side?
function past(snow, x, dir, margin) {
  return (dir > 0 && x > snow.w + margin) || (dir < 0 && x < -margin);
}

// The slope under x (radians, clockwise), from the snow's surface.
function slope(snow, x) {
  const d = 24 * snow.s;
  return Math.atan2(snow.surface(x + d) - snow.surface(x - d), 2 * d);   // the same lean either way
}

// The plow: a truck driving across, its blade pushing a growing mound ahead.
class Plow {
  static sprite = 'plow';
  constructor(snow, dir) {
    this.snow = snow;
    this.dir = dir;
    this.clears = true;
    this.len = width(snow, 'plow');
    this.x = dir > 0 ? -40 * snow.s : snow.w + 40 * snow.s;   // the blade's edge
    this.speed = snow.w / 7;
    this.pile = 0;
    this.t = 0;
    this.done = false;
  }

  update(dt) {
    const sn = this.snow, s = sn.s;
    this.t += dt;
    const nx = this.x + this.dir * this.speed * dt;
    this.pile += sn.clear(this.x, nx + this.dir * 8 * s);
    this.x = nx;
    if (this.pile > 0 && Math.random() < dt * 25) {        // snow tumbling off the mound
      sn.spray.push([this.x + this.dir * this.moundW() * 0.6, sn.ground - this.moundH(),
                     this.dir * rand(60, 200) * s, -rand(80, 260) * s, 1.2]);
    }
    if (past(sn, this.x, this.dir, this.moundW() + this.len + 20)) this.done = true;
  }

  moundH() { return Math.min(this.snow.cap * 0.9, 160 * this.snow.s, Math.sqrt(this.pile) * 0.45); }
  moundW() { return Math.min(300 * this.snow.s, Math.sqrt(this.pile) * 1.6 + 10 * this.snow.s); }

  draw(c) {
    const sn = this.snow, g = sn.ground, d = this.dir, x = this.x;
    if (this.pile > 1) {                                     // the mound ahead of the blade
      const mh = this.moundH(), mw = this.moundW();
      c.beginPath();
      c.moveTo(x, g);
      c.lineTo(x, g - mh);
      c.quadraticCurveTo(x + d * mw * 0.45, g - mh * 1.15, x + d * mw, g);
      c.closePath();
      c.fillStyle = '#f4f8ff';
      c.fill();
    }
    // Wheels turning, the beacon flashing (frames 0 and 2 have it on).
    sprite(c, sn, 'plow', this.t * 6, x - d * this.len / 2, g + 2 * sn.s, d);
  }
}

// A man with a snow blower, walking across, throwing an arc of snow.
class Blower {
  static sprite = 'blower';
  constructor(snow, dir) {
    this.snow = snow;
    this.dir = dir;
    this.clears = true;
    this.len = width(snow, 'blower');
    this.x = dir > 0 ? -10 * snow.s : snow.w + 10 * snow.s;   // the blower's front
    this.speed = snow.w / 16;
    this.t = 0;
    this.done = false;
  }

  update(dt) {
    const sn = this.snow, s = sn.s;
    this.t += dt;
    const nx = this.x + this.dir * this.speed * dt;
    const took = sn.clear(this.x, nx + this.dir * 4 * s);
    this.x = nx;
    // Out of the chute (high on the blower), up and back over his shoulder.
    const n = Math.min(4, Math.round(took / (120 * s * s)));
    const cx = this.x - this.dir * this.len * 0.2, cy = sn.ground - 0.55 * 205 * s;
    for (let k = 0; k < n; k++) {
      sn.spray.push([cx, cy, -this.dir * rand(140, 300) * s, -rand(260, 420) * s, 1.6]);
    }
    if (past(sn, this.x, this.dir, this.len + 20)) this.done = true;
  }

  draw(c) {
    const sn = this.snow;
    sprite(c, sn, 'blower', this.t * 9 * this.speed / (sn.w / 16), this.x - this.dir * this.len / 2, sn.ground + 2 * sn.s, this.dir);
  }
}

// Riding the snow's surface: on it, or in the air off a crest (a skier, the
// snowmobile, the skater's jump). y is the bottom; vy, px/s down.
class Rider {
  constructor(snow, dir, name, speed) {
    this.snow = snow;
    this.dir = dir;
    this.name = name;
    this.len = width(snow, name);
    this.x = dir > 0 ? -this.len : snow.w + this.len;
    this.speed = speed;
    this.y = snow.surface(this.x);
    this.vy = 0;
    this.air = false;
    this.angle = 0;
    this.pop = 1;               // how hard it springs off a crest (skiers, the snowmobile: more)
    this.t = 0;
    this.done = false;
  }

  move(dt) {
    const sn = this.snow;
    this.t += dt;
    this.x += this.dir * this.speed * dt;
    const ground = sn.surface(this.x);
    let landed = false;
    if (this.air) {
      this.vy += 1500 * sn.s * dt;                          // gravity
      this.y += this.vy * dt;
      if (this.y >= ground) { this.y = ground; this.air = false; landed = true; this.vy = 0; }
    } else if (ground > this.y + 3 * sn.s && this.vy < -40 * sn.s) {
      this.air = true;                                      // off a crest: flying
      this.vy = Math.max(this.vy * this.pop, -900 * sn.s);
      this.vy += 1500 * sn.s * dt;
      this.y += this.vy * dt;
    } else {
      this.vy = (ground - this.y) / Math.max(dt, 1e-3);     // up and down with the snow
      this.y = ground;
    }
    const want = this.air ? Math.atan2(this.vy, this.speed) * 0.6 * this.dir : slope(sn, this.x);
    this.angle += (want - this.angle) * Math.min(1, dt * 10);
    if (past(sn, this.x, this.dir, this.len + 20)) this.done = true;
    return landed;
  }
}

// The skater: glides on top of the drifts; a spin or a jump on the way.
class Skater extends Rider {
  static sprite = 'skater';
  constructor(snow, dir) {
    super(snow, dir, 'skater', snow.w / 10);
    this.trick = Math.random() < 0.5 ? 'spin' : 'jump';
    this.trickAt = rand(0.3, 0.7);
  }

  progress() { return this.dir > 0 ? this.x / this.snow.w : 1 - this.x / this.snow.w; }
  inTrick() { const p = this.progress(); return p > this.trickAt && p < this.trickAt + 0.08; }

  update(dt) {
    const spinning = this.inTrick() && this.trick === 'spin';
    const was = this.speed;
    if (spinning) this.speed = was * 0.15;
    this.move(dt);
    this.speed = was;
    if (this.inTrick() && this.trick === 'jump' && !this.air) { this.air = true; this.vy = -520 * this.snow.s; }
  }

  draw(c) {
    let squash = 1;
    if (this.inTrick() && this.trick === 'spin') {
      const k = (this.progress() - this.trickAt) / 0.08;
      squash = Math.cos(k * TAU * 3);                      // three turns on the spot
      if (Math.abs(squash) < 0.12) squash = 0.12 * Math.sign(squash || 1);
    }
    sprite(c, this.snow, 'skater', this.t * 7, this.x, this.y + 2 * this.snow.s, this.dir, this.angle * 0.5, squash);
  }
}

// A cross-country skier: kick and glide along the top of the drifts.
class CrossCountry extends Rider {
  static sprite = 'xc';
  constructor(snow, dir) { super(snow, dir, 'xc', snow.w / 13); }
  update(dt) { this.move(dt); }
  draw(c) { sprite(c, this.snow, 'xc', this.t * 8, this.x, this.y + 3 * this.snow.s, this.dir, this.angle); }
}

// A downhill skier: fast, tucked, flying off the crests of the drifts,
// carving the snow and landing in a burst of it.
class Downhill extends Rider {
  static sprite = 'downhill';
  constructor(snow, dir) { super(snow, dir, 'downhill', snow.w / 3.2); this.pop = 2.4; }
  update(dt) {
    if (this.move(dt)) this.snow.burst(this.x, 14, 260);
    else if (!this.air && Math.random() < dt * 30) this.snow.dig(this.x - this.dir * this.len * 0.3, 0.6 * this.snow.s, this.dir, 220);
  }
  draw(c) { sprite(c, this.snow, 'downhill', this.t * 5, this.x, this.y + 2 * this.snow.s, this.dir, this.angle); }
}

// A snowmobile: tears across, jumps off the drifts, digs ruts and throws a
// rooster tail of snow off its track.
class Sled extends Rider {
  static sprite = 'sled';
  constructor(snow, dir) { super(snow, dir, 'sled', snow.w / 3.6); this.pop = 2.8; }
  update(dt) {
    if (this.move(dt)) this.snow.burst(this.x, 20, 300);
    else if (Math.random() < dt * 45) this.snow.dig(this.x - this.dir * this.len * 0.3, 1.4 * this.snow.s, this.dir, 420);
  }
  draw(c) { sprite(c, this.snow, 'sled', this.t * 10, this.x, this.y + 4 * this.snow.s, this.dir, this.angle); }
}

const ACTORS = { plow: Plow, blower: Blower, skater: Skater, xc: CrossCountry, downhill: Downhill, sled: Sled };
