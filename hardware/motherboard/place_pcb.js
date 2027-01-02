const L = globalThis.__L, MIL = 39.3701, W = L.board[0], H = L.board[1];
const log = globalThis.__jbLog = [];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byRef = {}; for (const c of comps) byRef[c.getState_Designator()] = c.getState_PrimitiveId();
async function geom(ref, rot) {
  const id = byRef[ref];
  await eda.pcb_PrimitiveComponent.modify(id, {x: 0, y: 0, rotation: rot});
  const b = await eda.pcb_Primitive.getPrimitivesBBox([id]);
  const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id);
  const pads = {}; for (const q of pins) pads[String(q.getState_PadNumber ? q.getState_PadNumber() : q.getState_PinNumber())] = [q.getState_X() / MIL, q.getState_Y() / MIL];
  return {bb: [b.minX / MIL, b.minY / MIL, b.maxX / MIL, b.maxY / MIL], pads};
}
const rects = {};
const hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
function free(r, ref) {
  if (r[0] < 0.5 || r[1] < 0.5 || r[2] > W - 0.5 || r[3] > H - 0.5) return false;
  for (const k of L.keepout) if (hit(r, k)) return false;
  for (const [k, o] of Object.entries(rects)) if (k !== ref && hit(r, [o[0] - 0.4, o[1] - 0.4, o[2] + 0.4, o[3] + 0.4])) return false;
  return true;
}
async function put(ref, g, x, y, rot) {
  await eda.pcb_PrimitiveComponent.modify(byRef[ref], {x: x * MIL, y: y * MIL, rotation: rot});
  rects[ref] = [g.bb[0] + x, g.bb[1] + y, g.bb[2] + x, g.bb[3] + y];
  globalThis.__pos = globalThis.__pos || {}; globalThis.__pos[ref] = {x, y, rot, pads: Object.fromEntries(Object.entries(g.pads).map(([k, p]) => [k, [p[0] + x, p[1] + y]]))};
}
const OUT = {W: [-1, 0], E: [1, 0], N: [0, 1], S: [0, -1]};
// 1. fixed parts
for (const [ref, [x, y, test]] of Object.entries(L.fixed)) {
  let best = 0;
  if (test) {
    for (const r of [0, 90, 180, 270]) {
      const g = await geom(ref, r); const p1 = g.pads['1'], p2 = g.pads['2'], p3 = g.pads['3'];
      const ok = test === 'pi' ? (p2[0] < p1[0] - 1 && p3[1] > p1[1] + 1)
               : test === 'hat' ? (p2[1] > p1[1] + 1 && p3[0] > p1[0] + 1)
               : (p2[0] > p1[0] + 1 && Math.abs(p2[1] - p1[1]) < 0.5);
      if (ok) { best = r; break; }
      if (r === 270) log.push('NO ROTATION FITS ' + ref);
    }
  }
  const g = await geom(ref, best);
  const pc = Object.values(g.pads).reduce((a, p) => [a[0] + p[0], a[1] + p[1]], [0, 0]).map(v => v / Object.keys(g.pads).length);
  const cx = test ? (g.bb[0] + g.bb[2]) / 2 : 0, cy = test ? (g.bb[1] + g.bb[3]) / 2 : 0;
  const ox = test ? pc[0] : cx, oy = test ? pc[1] : cy;
  await put(ref, g, x - ox, y - oy, best);
}
log.push('fixed done');
// 2. edge parts
for (const [ref, [side, along]] of Object.entries(L.edge)) {
  const o = OUT[side]; let bestR = 0, bestS = -1e9, bestG = null;
  for (const r of [0, 90, 180, 270]) {
    const g = await geom(ref, r); const ps = Object.values(g.pads);
    const pc = ps.reduce((a, p) => [a[0] + p[0], a[1] + p[1]], [0, 0]).map(v => v / ps.length);
    const d = [(g.bb[0] + g.bb[2]) / 2 - pc[0], (g.bb[1] + g.bb[3]) / 2 - pc[1]];
    const sx = Math.max(...ps.map(p => p[0])) - Math.min(...ps.map(p => p[0])), sy = Math.max(...ps.map(p => p[1])) - Math.min(...ps.map(p => p[1]));
    const alongSpread = (side === 'N' || side === 'S') ? sx >= sy : sy >= sx;
    const p1 = g.pads['1'], p2 = g.pads['2'] || p1;
    const firstOk = (side === 'N' || side === 'S') ? p1[0] <= p2[0] : p1[1] >= p2[1];
    const s = (alongSpread ? 10 : 0) + d[0] * o[0] + d[1] * o[1] + (firstOk ? 0.1 : 0);
    if (s > bestS) { bestS = s; bestR = r; bestG = {g, pc, d}; }
  }
  const g = await geom(ref, bestR), pc = bestG.pc;
  const ra = bestG.d[0] * o[0] + bestG.d[1] * o[1] > 2;   // right-angle part: flush with the edge
  const m = ra ? 0 : 1;
  let x, y;
  if (side === 'W') { x = m - g.bb[0]; y = along - pc[1]; }
  if (side === 'E') { x = W - m - g.bb[2]; y = along - pc[1]; }
  if (side === 'N') { y = H - m - g.bb[3]; x = along - pc[0]; }
  if (side === 'S') { y = m - g.bb[1]; x = along - pc[0]; }
  await put(ref, g, x, y, bestR);
}
log.push('edge done');
// 3. anchored parts, spiralling out from their anchor
const todo = Object.keys(L.anchor); let guard = 0;
while (todo.length && guard++ < 500) {
  const ref = todo.shift(), a = L.anchor[ref];
  if (!rects[a]) { todo.push(ref); continue; }
  const g = await geom(ref, 0);
  const w = g.bb[2] - g.bb[0], h = g.bb[3] - g.bb[1];
  const A = rects[a], acx = (A[0] + A[2]) / 2, acy = (A[1] + A[3]) / 2;
  const r0 = Math.hypot(A[2] - A[0], A[3] - A[1]) / 2 + Math.hypot(w, h) / 2 - 1;
  let done = false;
  for (let r = Math.max(1, r0); r < 45 && !done; r += 0.8) {
    for (let k = 0; k < 32 && !done; k++) {
      const t = (k / 32) * 2 * Math.PI, cx = acx + r * Math.cos(t), cy = acy + r * Math.sin(t);
      const x = cx - (g.bb[0] + g.bb[2]) / 2, y = cy - (g.bb[1] + g.bb[3]) / 2;
      const rr = [g.bb[0] + x, g.bb[1] + y, g.bb[2] + x, g.bb[3] + y];
      if (free(rr, ref)) { await put(ref, g, x, y, 0); done = true; }
    }
  }
  if (!done) log.push('NO ROOM ' + ref);
}
log.push('anchored done');
const over = [];
const keys = Object.keys(rects);
for (let i = 0; i < keys.length; i++) for (let j = i + 1; j < keys.length; j++) if (hit(rects[keys[i]], rects[keys[j]])) over.push(keys[i] + '/' + keys[j]);
log.push('overlaps: ' + over.join(' '));
globalThis.__rects = rects;
log.push('saved ' + await eda.pcb_Document.save());
return log;
