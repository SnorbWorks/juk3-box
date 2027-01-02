const MIL = 39.3701, m = v => v * MIL, L = globalThis.__L, R = globalThis.__rects, P = globalThis.__pos;
const W = L.board[0], H = L.board[1], log = globalThis.__jbLog = [];
const hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
const holes = [[4,4,3.2],[236,4,3.2],[95.5,83.5,2.7],[144.5,83.5,2.7],[95.5,141.5,2.7],[144.5,141.5,2.7],[176.5,89.5,2.7],[234.5,89.5,2.7],[176.5,138.5,2.7],[234.5,138.5,2.7]];
const blocks = Object.values(R).concat(holes.map(([x, y, d]) => [x - d, y - d, x + d, y + d]));
const texts = [];
const tw = (t, s) => t.length * 0.62 * s / 40, th = s => s / 40 * 1.02;
function free(r, inside) {
  if (r[0] < 0.6 || r[1] < 0.6 || r[2] > W - 0.6 || r[3] > H - 0.6) return false;
  if (!inside && L.keepout.some(k => hit(r, k))) return false;
  const g = [r[0] - 0.25, r[1] - 0.25, r[2] + 0.25, r[3] + 0.25];
  return !blocks.some(b => hit(g, b)) && !texts.some(b => hit(g, b));
}
let made = 0, forced = [];
async function put(t, cx, cy, s, step, tries, inside) {
  const w = tw(t, s), h = th(s);
  for (let i = 0; i <= tries; i++) {
    const x = cx + step[0] * i - w / 2, y = cy + step[1] * i - h / 2, r = [x, y, x + w, y + h];
    if (free(r, inside)) { await eda.pcb_PrimitiveString.create(3, m(x), m(y), t, 'default', s, s <= 32 ? 5 : 7); texts.push(r); made++; return r; }
  }
  forced.push(t + '@' + cx.toFixed(0) + ',' + cy.toFixed(0)); return null;
}
async function line(pts, w) { const a = [m(pts[0][0]), m(pts[0][1]), 'L']; for (const p of pts.slice(1)) a.push(m(p[0]), m(p[1])); await eda.pcb_PrimitivePolyline.create('', 3, eda.pcb_MathPolygon.createPolygon(a), w || 8); }
const IN = {W: [1, 0], E: [-1, 0], N: [0, -1], S: [0, 1]};
// connector pin labels and names
for (const [ref, [side]] of Object.entries(L.edge)) {
  const r = R[ref], d = IN[side], pads = P[ref].pads, labels = L.pinlabels[ref] || {};
  const S = 32, hh = th(S);
  let far = 0;
  for (const [pin, lab] of Object.entries(labels)) {
    if (!lab || !pads[pin]) continue;
    const [px, py] = pads[pin];
    let cx, cy;
    if (side === 'S') { cx = px; cy = r[3] + 0.5 + hh / 2; }
    if (side === 'N') { cx = px; cy = r[1] - 0.5 - hh / 2; }
    if (side === 'W') { cx = r[2] + 0.5 + tw(lab, S) / 2; cy = py; }
    if (side === 'E') { cx = r[0] - 0.5 - tw(lab, S) / 2; cy = py; }
    const got = await put(lab, cx, cy, S, [d[0] * 0.4, d[1] * 0.4], 12);
    if (got) far = Math.max(far, side === 'S' ? got[3] - r[3] : side === 'N' ? r[1] - got[1] : side === 'W' ? got[2] - r[2] : r[0] - got[0]);
  }
  const name = ref + ' ' + L.name[ref], NS = 40, off = far + 0.6;
  let cx = (r[0] + r[2]) / 2, cy = (r[1] + r[3]) / 2;
  if (side === 'S') cy = r[3] + off + th(NS) / 2;
  if (side === 'N') cy = r[1] - off - th(NS) / 2;
  if (side === 'W') { cx = r[2] + off + tw(name, NS) / 2; cy = r[3] + 0.4 + th(NS) / 2; }
  if (side === 'E') { cx = r[0] - off - tw(name, NS) / 2; }
  const ok = await put(name, cx, cy, NS, [d[0] * 0.5, d[1] * 0.5], 24);
  if (!ok && (side === 'W' || side === 'E')) await put(name, cx, r[1] - 0.4 - th(NS) / 2, NS, [0, -0.5], 10);
}
log.push('connectors done');
// keypad pin key
{ const r = R.J18; await put('1=3V3  2-17=P00-P17  20=GND', (r[0] + r[2]) / 2, r[3] + 3.2, 32, [0, 0.4], 12); }
// daughter-board outlines
await line([[92, H - 0.3], [92, 80], [148, 80], [148, H - 0.3]], 8);
await line([[173, 86], [238, 86], [238, 142], [173, 142], [173, 86]], 8);
await line([[94.5, 12.5], [145.5, 12.5], [145.5, 33.5], [94.5, 33.5], [94.5, 12.5]], 8);
await put('RASPBERRY PI 5', 118, 118, 60, [0, -1], 10, true);
await put('MOUNTS FACE DOWN', 118, 112, 40, [0, -1], 10, true);
await put('USB / ETHERNET HANG OFF TOP EDGE', 118, 106, 32, [0, -1], 10, true);
await put('HIFIBERRY DAC+ ADC PRO', 205, 116, 56, [0, -1], 10, true);
await put('HAT ON TOP, COMPONENT SIDE UP', 205, 110, 32, [0, -1], 10, true);
await put('< USB    PICO 2    (PIN 1 AT USB END)', 120, 23, 36, [0, 1], 6, true);
// pin-1 marks
for (const ref of ['J10', 'J11', 'J14']) {
  const p = ref === 'J10' ? P.J10.pads['2'] : P[ref].pads['1'];
  await put('1', p[0] - 2, p[1], 40, [-0.5, 0], 8, true);
}
// section labels
await put('24V SERVO POWER', 30, 52, 48, [0, 1], 20);
await put('12V LED POWER', 30, 100, 48, [0, -1], 20);
await put('5V 6A BUCK', 30, 78, 40, [0, -1], 20);
await put('RELAYS: PLUG-IN MODULES', 222, 58, 32, [0, 1], 20);
await put('JUKE.BOX MOTHERBOARD V1', 120, 64, 64, [0, -1], 20);
await put('2027  ORDER 2 OZ COPPER', 120, 58, 36, [0, -1], 20);
log.push('made ' + made + ' forced: ' + forced.join(' | '));
log.push('saved ' + await eda.pcb_Document.save());
return log;
