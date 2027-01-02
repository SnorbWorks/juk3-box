// Widen power tracks after autorouting, keeping 0.2 mm from other nets' copper.
const MIL = 39.3701, CL = 0.2 * MIL, log = globalThis.__jbLog = [];
const heavy = ['+24V_IN','+24V_P','+24V','+24V_GRIP','+24V_MAG','GND_SRV','+12V_IN','+12V_P','+12V','+12V_MX1','+12V_MX2','+12V_MX3','+12V_RIGHT','+12V_UPPER','+12V_BUCK','GND_LED','SW5','+5V','+5V_PI_S','+5V_PI'];
const light = ['+5V_RLY','+5V_HB','+5V_KEYLED','PICO_VSYS','+3V3_PICO','PI_3V3','GND'];
const steps = {}; for (const n of heavy) steps[n] = [2.0, 1.5, 1.0, 0.6, 0.4]; for (const n of light) steps[n] = [0.6, 0.4];
const lines = await eda.pcb_PrimitiveLine.getAll();
const segs = lines.map(l => ({id: l.getState_PrimitiveId(), net: l.getState_Net(), layer: l.getState_Layer(), x1: l.getState_StartX(), y1: l.getState_StartY(), x2: l.getState_EndX(), y2: l.getState_EndY(), w: l.getState_LineWidth()}));
const pads = [];
for (const p of await eda.pcb_PrimitivePad.getAll()) pads.push(p);
for (const c of await eda.pcb_PrimitiveComponent.getAll()) for (const p of await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())) pads.push(p);
const P = pads.map(p => { const s = p.getState_Pad() || ['ELLIPSE', 0, 0]; return {net: p.getState_Net() || '', layer: p.getState_Layer(), x: p.getState_X(), y: p.getState_Y(), rot: (p.getState_Rotation() || 0) * Math.PI / 180, hw: (s[1] || 0) / 2, hh: (s[2] || s[1] || 0) / 2, round: s[0] === 'ELLIPSE'}; });
const V = (await eda.pcb_PrimitiveVia.getAll()).map(v => ({net: v.getState_Net(), x: v.getState_X(), y: v.getState_Y(), r: v.getState_Diameter() / 2}));
const segDist = (a, b) => { // distance between two segments
  const d = (px, py, s) => { const dx = s.x2 - s.x1, dy = s.y2 - s.y1, L2 = dx * dx + dy * dy; let t = L2 ? ((px - s.x1) * dx + (py - s.y1) * dy) / L2 : 0; t = Math.max(0, Math.min(1, t)); return Math.hypot(px - s.x1 - t * dx, py - s.y1 - t * dy); };
  return Math.min(d(a.x1, a.y1, b), d(a.x2, a.y2, b), d(b.x1, b.y1, a), d(b.x2, b.y2, a));
};
const ptSeg = (px, py, s) => segDist({x1: px, y1: py, x2: px, y2: py}, s);
const padDist = (p, s) => { // sampled segment-to-pad distance
  const n = Math.max(2, Math.ceil(Math.hypot(s.x2 - s.x1, s.y2 - s.y1) / 4)); let best = 1e9;
  for (let i = 0; i <= n; i++) { const x = s.x1 + (s.x2 - s.x1) * i / n - p.x, y = s.y1 + (s.y2 - s.y1) * i / n - p.y;
    const u = Math.abs(x * Math.cos(-p.rot) - y * Math.sin(-p.rot)), v = Math.abs(x * Math.sin(-p.rot) + y * Math.cos(-p.rot));
    const d = p.round && Math.abs(p.hw - p.hh) < 1 ? Math.hypot(u, v) - p.hw : Math.hypot(Math.max(0, u - p.hw), Math.max(0, v - p.hh));
    best = Math.min(best, d); }
  return best;
};
const fits = (s, w) => {
  const half = w / 2, e = 0.3 * MIL + half, BW = 240 * MIL, BH = 145.5 * MIL;
  if (Math.min(s.x1, s.x2) < e || Math.min(s.y1, s.y2) < e || Math.max(s.x1, s.x2) > BW - e || Math.max(s.y1, s.y2) > BH - e) return false;
  for (const o of segs) if (o !== s && o.net !== s.net && o.layer === s.layer && segDist(s, o) < half + o.w / 2 + CL) return false;
  for (const p of P) if (p.net !== s.net && (p.layer === 12 || p.layer === s.layer) && padDist(p, s) < half + CL) return false;
  for (const v of V) if (v.net !== s.net && ptSeg(v.x, v.y, s) < half + v.r + CL) return false;
  return true;
};
const stat = {};
const order = segs.filter(s => steps[s.net]).sort((a, b) => steps[b.net][0] - steps[a.net][0]);
for (const s of order) {
  for (const mm of steps[s.net]) { const w = mm * MIL; if (w <= s.w) break;
    if (fits(s, w)) { await eda.pcb_PrimitiveLine.modify(s.id, {lineWidth: w}); if (!globalThis.__wchk) { globalThis.__wchk = 1; const g = await eda.pcb_PrimitiveLine.get(s.id); log.push('check width ' + (g && g.getState_LineWidth ? g.getState_LineWidth().toFixed(1) : 'n/a') + ' want ' + w.toFixed(1)); } s.w = w; stat[s.net + ' ' + mm] = (stat[s.net + ' ' + mm] || 0) + 1; break; } }
}
log.push('segments ' + segs.length + ', power ' + order.length);
log.push(JSON.stringify(stat));
log.push('saved ' + await eda.pcb_Document.save());
return log;
