// 王阳明 · 心外无物 — Chalkboard film as data. Reuses the chalkboard demo's build() contract (see app.js).
// Three big characters 心 / 外 / 物 written stroke-by-stroke; lines limited to already-covered HZ glyphs.
import { clamp, lerp, ss, eio, eo } from '/core/lib.js';
import { Stroke, catmull, n1, rng } from './chalk.js';
import { writeChar, writeLine, writeLatin, latinWidth } from './hand.js';
import { HZ } from './hz.js';
import { PW } from './stage.js';

export const G1 = { x: 1150, y: 800, size: 620 }, G2 = { x: 2200, y: 800, size: 620 };
export const SMALL = [{ x: 560, y: 1330, size: 300 }];
const CH = 520;

// voice-over durations (Kokoro cmn, see vo/dur.json after synthesis) — picture is timed to these
export const VO = { n1: 4.015, n2: 1.525, n3: 1.925, n4: 2.921, n5: 3.403, n6: 3.059 };

// subtitles: one cue per line, Chinese only (no English plate)
export const SUB = {
  n1: [['王阳明龙场悟道，悟的不是神，是一个字：心。']],
  n2: [['他说：心外无物。']],
  n3: [['你以为是玄学？不是。']],
  n4: [['事在四方发生，判断在中央。']],
  n5: [['老板能夺你的职，夺不了你"怎么判断"。']],
  n6: [['判断力，是你唯一带不走的护城河。']],
};
const isCJK = c => /[\p{Script=Han}]/u.test(c);
export const needOf = txt => { let a = 0, b = 0; for (const c of txt) { if (/\s/.test(c)) continue; isCJK(c) ? a++ : b++; } return Math.max(1.5, a / 4.5 + b / 15 + 1.5); };

export function build(W = 1920, H = 1080) {
  const S = [], TX = [], EV = [], SUBS = [];
  const T = {};
  const add = (arr, layer, phase = 'pre') => { arr.forEach(s => { s.layer = layer; s.phase = phase; S.push(s); }); return arr; };
  const text = (id, txt, layer, strokes, t1 = 1e9, pad = 6) => {
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const s of strokes) for (const [x, y] of s.pts) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
    if (!strokes.length) { x0 = x1 = 0; y0 = y1 = 0; }   // a run with no covered glyph (all-Latin fallback): keep the box legal, no t0
    TX.push({ id, text: txt, layer, box: [x0 - pad, y0 - pad, x1 + pad, y1 + pad], t0: strokes[0] ? strokes[0].t0 : (strokes.end ?? 0), t1 });
  };
  const line = (pts, o, t0, dur) => { const s = new Stroke(o.smooth ? catmull(pts, 10) : pts, { kind: 'write', taper: .2, taperLen: .2, land: .6, skip: .14, endSpecks: true, specks: .6, ...o }); s.t0 = t0; s.t1 = t0 + dur; return s; };
  const centred = (txt, cx, cy, size, t, o = {}) => { const w = writeLine(txt, 0, 0, size, 0, o).x; return writeLine(txt, cx - w / 2, cy, size, t, o); };
  const centredLatin = (txt, cx, by, cap, t, o = {}) => writeLatin(txt, cx - latinWidth(txt, cap) / 2, by, cap, t, o);

  // a voice line: push the subtitle cue; return the time the NEXT line may start
  const vo = (id, t) => {
    EV.push({ t, type: 'vo', id });
    const zh = SUB[id][0][0], end = t + VO[id], t0 = t - .08, t1 = end + .3;
    SUBS.push({ id, t0, t1, zh, en: '' });
    EV.push({ t: +t0.toFixed(3), type: 'sub', t1: +t1.toFixed(3), zh, en: '' });
    T[id] = end; return t1 + .05;
  };

  // ── already on the board (front panel, top): the question, written in chalk (teacher's hand)
  const q = add(writeLine('心外无物 是吗？', 1040, 248, 116, -20, { seed: 7, speed: 30 }), 'FL');
  text('q', '心外无物 是吗？', 'FL', q);

  // ── S1 · title (covered glyphs only), then the first big character 心 in grid 1
  const ti = add(writeLine('心外无物', 1040, 360, 140, .05, { seed: 4, speed: 24 }), 'FL');
  const tie = add(centredLatin('Wang Yangming · Mind Beyond Things', 1240, 470, 46, ti.end + .04, { seed: 5, lspeed: 200 }), 'FL');
  text('title', '心外无物', 'FL', ti); text('title-en', 'Wang Yangming · Mind Beyond Things', 'FL', tie);
  EV.push({ t: .05, type: 'title' });
  const wet = { x0: 1690, y0: 160, y1: 430, xEnd: 2280, t0: ti.end - .35, t1: ti.end + 1.2, bx0: 1700 };
  let next = vo('n1', 2.1);
  const xin = add(writeChar('心', G1.x, G1.y, CH, next + .1, { seed: 11, speed: 10, gap: .02, R: 2 }), 'FL');
  text('xin', '心', 'FL', xin);
  T.s2 = Math.max(next, xin.end + .3, tie[0].t0 + 3.4);

  // ── S2 · "心外无物" the verdict: 外 in grid 2, 物 on the back board; a short arrow 心 → 外
  next = vo('n2', T.s2);
  const wai = add(writeChar('外', G2.x, G2.y, CH, next + .1, { seed: 21, speed: 10, gap: .02, R: 2 }), 'FL');
  text('wai', '外', 'FL', wai);
  T.wide = next + 1.2;

  // ── S3 · panel slides, back board: 物, then the line 事在四方 · 判断在中央
  T.slide0 = Math.max(wai.end + .4, T.s2 + 3.0); T.slide1 = T.slide0 + .9; T.whip = T.slide0 + .72;
  EV.push({ t: T.slide0, type: 'slide', d: .9 }, { t: T.whip, type: 'whip' });
  next = vo('n3', Math.max(T.slide1 + .1, next));
  const wu = add(writeChar('物', 560, 900, 460, T.whip + .2, { seed: 31, speed: 11, gap: .02, R: 3 }), 'BK');
  text('wu', '物', 'BK', wu);
  next = vo('n4', Math.max(next, wu.end + .3));
  const a1 = add(centred('心外无物', 1200, 760, 150, next + .2, { seed: 41, speed: 40 }), 'BK');
  text('a1', '心外无物', 'BK', a1);
  const a2 = add(centred('不立文字', 2100, 940, 150, a1.end + .2, { seed: 42, speed: 40, colors: { 0: 'orange' } }), 'BK');
  text('a2', '不立文字', 'BK', a2);

  // ── S4 · the turn: 老板夺不了你的判断 → one orange underline under 判断
  next = vo('n5', a2.end + .4);
  const under = line([[1960, 1012], [2240, 1008]], { w: 9, color: 'orange' }, next + .6, .3);
  add([under], 'BK');
  EV.push({ t: next + .6, type: 'tap', big: 1 });

  // ── S5 · the payoff: 护城河 verdict, big and orange
  next = vo('n6', a2.end + 1.6);
  const moat = add(centred('立正', 1500, 1300, 240, next + .2, { seed: 51, speed: 30, colors: { 0: 'orange', 1: 'orange' } }), 'BK');
  text('moat', '立正', 'BK', moat);
  const moate = add(centredLatin('The moat only you keep', 1500, 1460, 50, moat.end + .1, { seed: 52, lspeed: 120 }), 'BK');
  text('moate', 'The moat only you keep', 'BK', moate);
  T.verdict = Math.max(moate.end + .4, next + 2.4);

  // ── end card · slide back; the title re-written clean on the panel
  T.back0 = T.verdict; T.back1 = T.back0 + .85;
  EV.push({ t: T.back0, type: 'slide', d: .85 });
  const e1 = add(centred('心外无物', 4800, 760, 200, T.back0 + .2, { seed: 98, speed: 170 }), 'FR');
  const c2 = add(centredLatin('the moat only you keep', 4800, 1010, 80, T.back0 + .7, { seed: 99, lspeed: 240 }), 'FR');
  text('end-title', '心外无物', 'FR', e1); text('end-credit', 'the moat only you keep', 'FR', c2);
  T.DUR = +Math.max(c2[0].t0 + 3.0, moate[0].t0 + needOf('The moat only you keep') + .05).toFixed(2);

  const slideX = tt => PW * (eio(clamp((tt - T.slide0) / (T.slide1 - T.slide0))) - eio(clamp((tt - T.back0) / (T.back1 - T.back0))));

  // camera keys [t, cx, cy, s]; each shot cuts to its own keys
  const QF = { cx: 1800, cy: 901, s: .58 };
  const shots = [
    { t0: 0, keys: [[0, 1360, 300, 1.5], [T.s2, QF.cx, QF.cy, QF.s]] },
    { t0: T.s2, keys: [[T.s2, 1800, 880, 1.1], [T.slide0, 1800, 880, 1.1]] },
    { t0: T.whip, blur: 3, keys: [[T.whip, 1300, 820, .9], [T.s3hold ?? (a1[0].t0 + 1.2), 1600, 820, .95]] },
    { t0: a1[0].t0 + 1.2, keys: [[a1[0].t0 + 1.2, 1500, 880, .95], [T.back0, 1700, 880, .85]] },
    { t0: T.endc ?? T.back0, keys: [[T.back0, 4800, 950, .8], [T.DUR, 4800, 948, .81]] },
  ];
  shots.forEach((s, i) => s.t1 = i + 1 < shots.length ? shots[i + 1].t0 : 1e9);
  const camAt = tt => {
    let i = 0; while (i + 1 < shots.length && tt >= shots[i + 1].t0) i++;
    const sh = shots[i], K = sh.keys;
    let k = 0; while (k + 1 < K.length - 1 && tt > K[k + 1][0]) k++;
    const a = K[k], b = K[Math.min(K.length - 1, k + 1)], u = b[0] > a[0] ? eio(clamp((tt - a[0]) / (b[0] - a[0]))) : 1;
    return { cx: lerp(a[1], b[1], u), cy: lerp(a[2], b[2], u), s: lerp(a[3], b[3], u), shot: i };
  };
  for (const st of S) {
    if (st.t1 <= 0 || st.t0 >= T.DUR) continue;
    const c = camAt((st.t0 + st.t1) / 2), p = st.at(st.len / 2), x = p[0] + (st.layer === 'FL' ? slideX(st.t0) : st.layer === 'FR' ? PW : 0);
    const sx = (x - c.cx) * c.s / W * 2;
    if (Math.abs(sx) > 1.3) continue;
    EV.push({ t: +st.t0.toFixed(3), type: 'chalk', d: +(st.t1 - st.t0).toFixed(3), len: Math.round(st.len * c.s), color: st.color, pan: +clamp(sx * .6, -.7, .7).toFixed(2), big: st.w > 12 ? 1 : 0 });
  }
  EV.sort((a, b) => a.t - b.t);

  const wipe = { t0: T.DUR, t1: T.DUR + .001, w: 0, path: new Path2D() };   // unused (app guards t > t0)
  return { S, TX, EV, SUBS, T, wet, wipe, slideX, camAt, shots, DUR: T.DUR, G1, G2, SMALL };
}
