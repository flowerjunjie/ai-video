// 王阳明·心外无物 水墨 9:16 — 远山水(披麻皴+点苔) + 书法"心"顿悟 + 题跋字幕 + 朱印
import { makeComp, layerSet } from '/styles/ink-wash/demo/comp.js';
import { writeChar, seal, subtitle } from './glyphs.js';
import { mountainLayer, ridgeFn, cun } from '/styles/ink-wash/demo/land.js';
import { DUR, T, VO, subPos, events } from './story.js';
import { clamp, lerp, mulberry, vnoise } from '/core/lib.js';
import { mk, draw, TONE } from '/styles/ink-wash/demo/ink.js';

const cv = document.getElementById('c');
await document.fonts.load('40px MaShanZheng', '心物阳明');
const W = 1080, H = 1920;
const comp = makeComp(cv);
const A = layerSet(W, H), B = layerSet(W, H);

// —— 远山水: 三层 ridge, 越远越淡; 近山加披麻皴 + 点苔, 中山加皴痕 ——
function ridge(peaks, base, seed, rough) {
  return ridgeFn(peaks, base, seed, rough);
}
const MOUNT = [
  mountainLayer({ W, H, ridge: ridge([[280, 210, 320], [560, 180, 250], [840, 200, 300], [150, 150, 230]], 1080, 3, 24), depth: 1100, tone: .13, rim: .35, rimW: 14, mist: 1.2, seed: 3 }),
  mountainLayer({ W, H, ridge: ridge([[260, 300, 300], [540, 260, 240], [820, 290, 300], [140, 220, 250]], 1230, 7, 20), depth: 950, tone: .32, rim: .6, rimW: 12, mist: .75, seed: 7 }),
  mountainLayer({ W, H, ridge: ridge([[300, 420, 330], [600, 380, 280], [880, 400, 320], [170, 300, 260]], 1420, 11, 16), depth: 780, tone: .58, rim: .8, rimW: 10, mist: .4, seed: 11 }),
];
function blitM(A) {
  A.cd.save(); A.cd.setTransform(1, 0, 0, 1, 0, 0);
  for (const m of MOUNT) A.cd.drawImage(m, 0, 0);
  A.cd.restore();
}
// 近山披麻皴 + 点苔 (缓存到独立 layer, 确定性种子)
const NEAR_RIDGE = ridge([[300, 420, 330], [600, 380, 280], [880, 400, 320], [170, 300, 260]], 1420, 11, 16);
const CUN_LAYER = { wet: document.createElement('canvas'), dry: document.createElement('canvas') };
CUN_LAYER.wet.width = CUN_LAYER.dry.width = W; CUN_LAYER.wet.height = CUN_LAYER.dry.height = H;
CUN_LAYER.wet = CUN_LAYER.wet.getContext('2d'); CUN_LAYER.dry = CUN_LAYER.dry.getContext('2d');
cun(CUN_LAYER, { x0: 0, x1: W, ridge: NEAR_RIDGE, tone: .5, seed: 11, cun: 1.6, moss: 2.2, cunW: 1.1 });

// —— 书法"心"顿悟: L3 起逐笔书写, 居中放大 ——
const XIN_BOX = [340, 640, 400];
function xinProg(t) {
  const s = clamp((t - T.L3) / 4.2), n = 4, ov = .32;
  return Array.from({ length: n }, (_, i) => clamp((s - i * (1 - ov)) / (1 - ov + .001), 0, 1));
}
// 题跋字幕 (上方留白), 逐行
function subs(A, t) {
  for (const v of VO) {
    const [a, b] = v.sub; if (t < a || t > b) continue;
    const k = Math.min(clamp((t - a) / .4), clamp((b - t) / .45));
    const [px, py] = subPos(v.id);
    v.text.split('\n').forEach((ln, i) => subtitle(A.cc, ln, px, py + i * 46, 36, k));
  }
}

function frame(t) {
  A.clear(); blitM(A);
  A.cd.save(); A.cd.setTransform(1, 0, 0, 1, 0, 0); A.cd.drawImage(CUN_LAYER.wet.canvas, 0, 0); A.cd.drawImage(CUN_LAYER.dry.canvas, 0, 0); A.cd.restore();
  if (t >= T.L3) writeChar(A.ink, '心', XIN_BOX, xinProg(t), { seed: 51, dry: .1, wet: .9 });
  subs(A, t);
  if (t >= T.L4) seal(A.cc, 880, 1180, 110, clamp((t - T.L4) / .5), 5);
  comp(A, B, {});
}

window.render = frame;
window.DUR = DUR;
window.EV = events();
window.READY = true;
