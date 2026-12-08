// 王阳明·心外无物 水墨 v2 — 惊艳层: 五色墨量山水(焦浓重淡清) + 立体皴 + 观花 + 书法"心"放大压场 + 题跋 + 朱印
// 单一真相时长/字幕/事件来自 story.js; 画面 beat(观花/心/破贼)跟 VO 走
import { makeComp, layerSet } from '/styles/ink-wash/demo/comp.js';
import { writeChar, seal, subtitle } from './glyphs.js';
import { mountainLayer, ridgeFn, cun, pine, reed, ripple } from '/styles/ink-wash/demo/land.js';
import { DUR, T, VO, subPos, events } from './story.js';
import { clamp, lerp, mulberry, vnoise } from '/core/lib.js';
import { mk, draw, TONE, blot } from '/styles/ink-wash/demo/ink.js';

const cv = document.getElementById('c');
await document.fonts.load('40px MaShanZheng', '心物阳明');
const W = 1080, H = 1920;
const comp = makeComp(cv);
const A = layerSet(W, H), B = layerSet(W, H);
const eo = u => 1 - Math.pow(1 - clamp(u), 3);        // easeOut
const ridge = (peaks, base, seed, rough) => ridgeFn(peaks, base, seed, rough);

// —— 五色墨量远山水 (远=清 淡 / 近=浓 焦), 越远越淡越湿, 越近越焦越实 ——
// 层序: far(清) → mid(淡) → near(重/焦), 近山最焦, 立体皴叠上去
const FAR = ridge([[280, 210, 320], [560, 180, 250], [840, 200, 300], [150, 150, 230]], 1080, 3, 24);
const MID = ridge([[260, 300, 300], [540, 260, 240], [820, 290, 300], [140, 220, 250]], 1230, 7, 20);
const NEAR = ridge([[300, 420, 330], [600, 380, 280], [880, 400, 320], [170, 300, 260]], 1420, 11, 16);
const MOUNT = [
  mountainLayer({ W, H, ridge: FAR, depth: 1100, tone: TONE.qing, rim: .30, rimW: 16, mist: 1.25, seed: 3 }),   // 清
  mountainLayer({ W, H, ridge: MID, depth: 950,  tone: TONE.dan,  rim: .55, rimW: 13, mist: .78, seed: 7 }),   // 淡
  mountainLayer({ W, H, ridge: NEAR, depth: 820, tone: TONE.nong, rim: .85, rimW: 11, mist: .38, seed: 11 }),  // 焦/浓(近山最实)
];
function blitM(A) {
  A.cd.save(); A.cd.setTransform(1, 0, 0, 1, 0, 0);
  for (const m of MOUNT) A.cd.drawImage(m, 0, 0);
  A.cd.restore();
}
// 立体皴: 中山(淡皴) + 近山(焦皴 + 点苔), 两层叠出立体岩脉 (确定性种子, 缓存)
function mkCun(seed, tone, cun, moss, cunW, cunDepth) {
  const c = { wet: document.createElement('canvas'), dry: document.createElement('canvas') };
  c.wet.width = c.dry.width = W; c.wet.height = c.dry.height = H;
  c.wet = c.wet.getContext('2d'); c.dry = c.dry.getContext('2d');
  return c;
}
const MID_CUN = mkCun(7, TONE.dan, 1.5, 1.6, 1.0, 1);
cun(MID_CUN, { x0: 0, x1: W, ridge: MID, tone: TONE.dan, seed: 7, cun: 1.5, moss: 1.6, cunW: 1.0 });
const NEAR_CUN = mkCun(11, TONE.nong, 1.7, 2.4, 1.15, 1.25);
cun(NEAR_CUN, { x0: 0, x1: W, ridge: NEAR, tone: TONE.nong, seed: 11, cun: 1.7, moss: 2.4, cunW: 1.15, cunDepth: 1.25 });
function blitCun(A) {
  A.cd.save(); A.cd.setTransform(1, 0, 0, 1, 0, 0);
  for (const L of [MID_CUN, NEAR_CUN]) { A.cd.drawImage(L.wet.canvas, 0, 0); A.cd.drawImage(L.dry.canvas, 0, 0); }
  A.cd.restore();
}

// —— 书法"心"顿悟: L08 起逐笔书写, 放大居中压场 (560, 比 v1 的 400 大一档) ——
const XIN_BOX = [260, 560, 560];        // 中心 (540, 840), 9:16 上 1/3
function xinProg(t) {
  const s = clamp((t - T.L08) / 4.2), n = 4, ov = .32;
  return Array.from({ length: n }, (_, i) => clamp((s - i * (1 - ov)) / (1 - ov + .001), 0, 1));
}

// —— 南镇观花: 花枝(reed 作茎) + 梅花(blot 墨点) 落到 L04 ——
function flower(A, t) {
  if (t < T.L04) return;
  const u = clamp((t - T.L04) / .9);                 // 落笔 0.9s
  const ink = A.ink, cx = 858, cy = 900, s = 2.1;     // 右上方, 避开心字(中偏上)与字幕(左中)
  const R = mulberry(41);
  // 花茎 + 枝桠 (reed 自带 3 叶 + 穗头, 复用为枝)
  const stem = mk([[cx, cy + 150], [cx - 20 * s, cy + 60], [cx + 6 * s, cy - 30 * s]], { w: 3 * s, tone: TONE.nong, dry: .45, wet: .4, prof: 'tip', seed: 401 });
  const br1 = mk([[cx - 20 * s, cy + 60], [cx - 90 * s, cy - 40 * s], [cx - 130 * s, cy - 70 * s]], { w: 2.2 * s, tone: TONE.zhong, dry: .5, wet: .35, prof: 'tip', seed: 402 });
  const br2 = mk([[cx + 6 * s, cy - 30 * s], [cx + 70 * s, cy - 90 * s], [cx + 96 * s, cy - 104 * s]], { w: 2.2 * s, tone: TONE.zhong, dry: .5, wet: .35, prof: 'tip', seed: 403 });
  draw(ink, stem, u, 1);
  if (u > .4) { draw(ink, br1, clamp((u - .4) / .6), 1); draw(ink, br2, clamp((u - .5) / .5), 1); }
  // 梅花: 5 瓣墨点, 沿花茎/枝桠分布, 后开 (bloom)
  const blossoms = [
    [cx + 6 * s, cy - 30 * s, .95], [cx - 90 * s, cy - 40 * s, .9], [cx + 96 * s, cy - 104 * s, 1],
    [cx - 55 * s, cy - 55 * s, .8], [cx + 40 * s, cy - 78 * s, .85],
  ];
  blossoms.forEach(([bx, by, kk], i) => {
    const bo = clamp(((u - .55) / .45) - i * .06); if (bo <= 0) return;
    const R2 = mulberry(420 + i);
    for (let p = 0; p < 5; p++) {                        // 5 瓣
      const a = p * 1.256 + R2() * .4;
      blot(ink.wet, bx + Math.cos(a) * 7 * kk, by + Math.sin(a) * 7 * kk, 6 * kk * bo, .5 * TONE.nong, R2() * 3, .7, 42 + i * 5 + p);
      blot(ink.dry, bx + Math.cos(a) * 7 * kk, by + Math.sin(a) * 7 * kk, 5.5 * kk * bo, .45 * TONE.nong, R2() * 3, .7, 43 + i * 5 + p);
    }
    blot(ink.dry, bx, by, 3 * kk * bo, .6 * TONE.jiao, 0, 1, 50 + i);   // 花心(焦)
  });
}

// —— 题跋字幕 (左中上), 跟 VO 15 句逐行, 朱点标记 ——
function subs(A, t) {
  for (const v of VO) {
    const [a, b] = v.sub; if (t < a || t > b) continue;
    const k = Math.min(clamp((t - a) / .4), clamp((b - t) / .45));
    const [px, py] = subPos(v.id);
    v.text.split('\n').forEach((ln, i) => subtitle(A.cc, ln, px, py + i * 48, 38, k));
  }
}

// —— 破心中贼: L12 起, 心字下方叠一枚焦墨重笔 + 朱印 (龙场), 落 L14 ——
function sealBeat(A, t) {
  if (t < T.L14) return;
  const k = clamp((t - T.L14) / .5);
  seal(A.cc, 850, 1180, 120, k, 5);
}

function frame(t) {
  A.clear(); blitM(A); blitCun(A);
  // 观花 (L04) 落在近山墨里, 在山水层之上、心字之下
  flower(A, t);
  if (t >= T.L08) writeChar(A.ink, '心', XIN_BOX, xinProg(t), { seed: 51, dry: .1, wet: .92 });
  subs(A, t);
  sealBeat(A, t);
  comp(A, B, {});
}

window.render = frame;
window.DUR = DUR;
window.EV = events();
window.READY = true;
