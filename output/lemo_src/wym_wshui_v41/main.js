// 王阳明·心外无物 × 反常识悬念  水墨 v4
// 钩子="读书越多的人，可能越容易被自己骗" → 揭机制 → 心学实锤 → 反鸡汤落点 → 转发
// 视觉沿用 v3: 屏幕墨滴点亮 + 五色墨量山水 + 观花 + 心字顿悟 + 朱印
import { makeComp, layerSet } from '/styles/ink-wash/demo/comp.js';
import { writeChar, writeVCol, seal, subtitle } from './glyphs.js';
import { mountainLayer, ridgeFn, cun, pine, reed, ripple } from '/styles/ink-wash/demo/land.js';
import { DUR, T, VO, subPos, events } from './story.js';
import { clamp, lerp, mulberry, vnoise } from '/core/lib.js';
import { mk, draw, TONE, blot } from '/styles/ink-wash/demo/ink.js';

const cv = document.getElementById('c');
await document.fonts.load('40px MaShanZheng', '读书多易自己骗你点分类知识切判再下独立结记五年前阳明把戳心外无不是世界不存在没有真在看着道理书关专家模式重新一遍贼叫中转发给个收藏100篇一个没动手越');
const W = 1080, H = 1920;
const comp = makeComp(cv);
const A = layerSet(W, H), B = layerSet(W, H);
const ridge = (peaks, base, seed, rough) => ridgeFn(peaks, base, seed, rough);

// 五色墨量远山水
const FAR = ridge([[280,210,320],[560,180,250],[840,200,300],[150,150,230]], 1080, 3, 24);
const MID = ridge([[260,300,300],[540,260,240],[820,290,300],[140,220,250]], 1230, 7, 20);
const NEAR = ridge([[300,420,330],[600,380,280],[880,400,320],[170,300,260]], 1420, 11, 16);
const MOUNT = [
  mountainLayer({ W, H, ridge: FAR,  depth: 1100, tone: TONE.qing, rim: .30, rimW: 16, mist: 1.25, seed: 3 }),
  mountainLayer({ W, H, ridge: MID,  depth: 950,  tone: TONE.dan,  rim: .55, rimW: 13, mist: .78,  seed: 7 }),
  mountainLayer({ W, H, ridge: NEAR, depth: 820,  tone: TONE.nong, rim: .85, rimW: 11, mist: .38, seed: 11 }),
];
function blitM(A) {
  A.cd.save(); A.cd.setTransform(1,0,0,1,0,0);
  for (const m of MOUNT) A.cd.drawImage(m, 0, 0);
  A.cd.restore();
}
function mkCunCanvas() {
  const c = { wet: document.createElement('canvas'), dry: document.createElement('canvas') };
  c.wet.width = c.dry.width = W; c.wet.height = c.dry.height = H;
  c.wet = c.wet.getContext('2d'); c.dry = c.dry.getContext('2d');
  return c;
}
const MID_CUN = mkCunCanvas();
cun(MID_CUN,  { x0: 0, x1: W, ridge: MID,  tone: TONE.dan,  seed: 7,  cun: 1.5, moss: 1.6, cunW: 1.0 });
const NEAR_CUN = mkCunCanvas();
cun(NEAR_CUN, { x0: 0, x1: W, ridge: NEAR, tone: TONE.nong, seed: 11, cun: 1.7, moss: 2.4, cunW: 1.15, cunDepth: 1.25 });
function blitCun(A) {
  A.cd.save(); A.cd.setTransform(1,0,0,1,0,0);
  for (const L of [MID_CUN, NEAR_CUN]) { A.cd.drawImage(L.wet.canvas, 0, 0); A.cd.drawImage(L.dry.canvas, 0, 0); }
  A.cd.restore();
}

// 屏幕墨滴"点亮"特效 (L01 起 ~2s)
function screenDrip(A, t) {
  if (t >= T.L02) return;
  const u = clamp(t / 2.0);
  const drops = [[60,60],[W-60,60],[60,H-60],[W-60,H-60]];
  drops.forEach(([dx, dy], i) => {
    const du = clamp(u - i * .12);
    if (du <= 0) return;
    A.cd.save();
    A.cd.globalAlpha = (1 - du) * .35;
    A.cd.fillStyle = `rgba(20,18,14,${(1 - du) * .4})`;
    A.cd.beginPath(); A.cd.arc(dx, dy, 4 + 22 * du, 0, Math.PI * 2); A.cd.fill();
    A.cd.restore();
  });
  if (u < 1) {
    A.cd.save();
    A.cd.setTransform(1,0,0,1,0,0);
    A.cd.fillStyle = `rgba(0,0,0,${(1 - u) * .55})`;
    A.cd.fillRect(0, 0, W, H);
    A.cd.restore();
  }
}

// 升级①: L01「被蒙蔽」具象画 — 雾(vnoise+blot) + 分类网格 + 「骗」字浮出 (L01 窗内, 到 L02 淡出)
function veil(A, t) {
  if (t < T.L01 || t > T.L02) return;
  const u = clamp((t - T.L01) / (T.L02 - T.L01));          // 0→1 贯穿 L01 窗
  const fade = clamp(u * 1.4, 0, 1) * clamp((1 - u) * 3, 0, 1);  // 进淡出
  const cd = A.cd;
  cd.save(); cd.setTransform(1,0,0,1,0,0);
  // 分类网格 (脑内框架) 由淡入起
  cd.globalAlpha = .10 * fade; cd.strokeStyle = '#3a3530'; cd.lineWidth = 1;
  const gx = 360, gy = 560, gw = 380, gh = 300, cols = 4, rows = 3;
  for (let c = 0; c <= cols; c++) { const x = gx + gw * c / cols; cd.beginPath(); cd.moveTo(x, gy); cd.lineTo(x, gy + gh); cd.stroke(); }
  for (let r = 0; r <= rows; r++) { const y = gy + gh * r / rows; cd.beginPath(); cd.moveTo(gx, y); cd.lineTo(gx + gw, y); cd.stroke(); }
  // 雾: 网格区铺 vnoise 雾霭, 遮住部分格 → "被框架蒙住"
  const RR = mulberry(900 + Math.floor(t * 24));
  for (let i = 0; i < 7; i++) {
    const fx = gx + gw * (.1 + .8 * vnoise(i * .3, t * .1 + i)) ;
    const fy = gy + gh * (.15 + .7 * vnoise(i * .5, t * .1 + i * .2));
    const R3 = mulberry(900 + i);
    blot(cd, fx, fy, 90 + 60 * R3(), .09 * fade * TONE.nong, R3() * 6, 1.4, 400 + i);
  }
  cd.restore();
  // 「骗」字浮出 (手画笔画, 引擎 writeChar): 网格中央, L01 后半段显现
  const pu = clamp((u - .4) / .5, 0, 1);
  if (pu > 0) writeChar(A.ink, '骗', [470, 610, 190], [pu,pu,pu,pu,pu,pu], { seed: 61, dry: .1, wet: .9, am: fade });
}

// 南镇观花 (L05 起)
function flower(A, t) {
  if (t < T.L05) return;
  const u = clamp((t - T.L05) / .9);
  const ink = A.ink, cx = 858, cy = 900, s = 2.1;
  const stem = mk([[cx,cy+150],[cx-20*s,cy+60],[cx+6*s,cy-30*s]],
    { w: 3*s, tone: TONE.nong, dry: .45, wet: .4, prof: 'tip', seed: 401 });
  const br1 = mk([[cx-20*s,cy+60],[cx-90*s,cy-40*s],[cx-130*s,cy-70*s]],
    { w: 2.2*s, tone: TONE.zhong, dry: .5, wet: .35, prof: 'tip', seed: 402 });
  const br2 = mk([[cx+6*s,cy-30*s],[cx+70*s,cy-90*s],[cx+96*s,cy-104*s]],
    { w: 2.2*s, tone: TONE.zhong, dry: .5, wet: .35, prof: 'tip', seed: 403 });
  draw(ink, stem, u, 1);
  if (u > .4) { draw(ink, br1, clamp((u-.4)/.6), 1); draw(ink, br2, clamp((u-.5)/.5), 1); }
  const blossoms = [
    [cx+6*s, cy-30*s, .95], [cx-90*s, cy-40*s, .9], [cx+96*s, cy-104*s, 1],
    [cx-55*s, cy-55*s, .8], [cx+40*s, cy-78*s, .85],
  ];
  blossoms.forEach(([bx, by, kk], i) => {
    const bo = clamp(((u - .55)/.45) - i * .06); if (bo <= 0) return;
    const R2 = mulberry(420 + i);
    for (let p = 0; p < 5; p++) {
      const a = p * 1.256 + R2() * .4;
      blot(ink.wet, bx+Math.cos(a)*7*kk, by+Math.sin(a)*7*kk, 6*kk*bo, .5*TONE.nong, R2()*3, .7, 42+i*5+p);
      blot(ink.dry, bx+Math.cos(a)*7*kk, by+Math.sin(a)*7*kk, 5.5*kk*bo, .45*TONE.nong, R2()*3, .7, 43+i*5+p);
    }
    blot(ink.dry, bx, by, 3*kk*bo, .6*TONE.jiao, 0, 1, 50+i);
  });
}

// 心字顿悟: L08 起逐笔
const XIN_BOX = [260, 560, 560];
function xinProg(t) {
  const s = clamp((t - T.L08) / 4.2), n = 4, ov = .32;
  return Array.from({ length: n }, (_, i) => clamp((s - i*(1-ov))/(1-ov+.001), 0, 1));
}

// 升级②: 认知盲区涂抹笔 — L08(重看一遍) 一道横向墨抹逐帧扫过心字区, "把框架抹开"
const SMOKE_LEN = 1.2;
function smear(A, t) {
  if (t < T.L08 || t > T.L08 + SMOKE_LEN + .4) return;
  const p = clamp((t - T.L08) / SMOKE_LEN, 0, 1);
  const fade = clamp((SMOKE_LEN + .4 - (t - T.L08)) / .4, 0, 1);
  // 横向涂抹 stroke (左→右逐帧推进), 画在心字右侧留白, 呈"擦痕"
  const s = mk([[230, 800],[380, 786],[560, 792],[760, 810]],
    { w: 46, tone: TONE.jiao, dry: .15, wet: .85, prof: 'nail', rough: .06, nb: 80, solid: true, seed: 701 });
  draw(A.ink, s, p, .85 * fade);
  // 抹开的"露白": 一道浅纸色横带压过去, 表示盲区被擦开
  A.cd.save(); A.cd.setTransform(1,0,0,1,0,0); A.cd.globalAlpha = .30 * fade;
  A.cd.fillStyle = 'rgba(245,240,230,.9)';
  A.cd.fillRect(210, 770, 560 * p, 60);
  A.cd.restore();
}

// 题跋字幕
function subs(A, t) {
  for (const v of VO) {
    const [a, b] = v.sub; if (t < a || t > b) continue;
    const k = Math.min(clamp((t - a)/.4), clamp((b - t)/.45));
    const [px, py] = subPos(v.id);
    v.text.split('\n').forEach((ln, i) => subtitle(A.cc, ln, px, py + i*48, 38, k));
  }
}

// 升级③: 朱印 260px 砸下 + 印内「心中贼」三字 (L09 落, thump 由 events 出)
const SEAL_POS = [850, 1180, 260];
function sealBeat(A, t) {
  if (t < T.L09) return;
  const k = clamp((t - T.L09) / .5);
  seal(A.cc, SEAL_POS[0], SEAL_POS[1], SEAL_POS[2] * (0.6 + 0.4 * k), k, 5, false); // 无网格, 印内放字
  const su = clamp((t - T.L09 - .35) / .5, 0, 1);   // 字稍晚于印体落定
  if (su > 0) {
    // 三竖排「心中贼」: 手画笔画走 ink 层 (writeChar 读 dst.wet.canvas), 压在红印上
    writeVCol(A.ink, [
      { char: '中', x: 850 - 20, y: 1180 - 52, sz: 40 },
      { char: '心', x: 850 - 20, y: 1180 + 2, sz: 40 },
      { char: '贼', x: 850 - 20, y: 1180 + 56, sz: 40 },
    ], [su, su, su, su, su, su], { seed: 8, dry: .05, wet: .95 });
  }
}

function frame(t) {
  A.clear(); blitM(A); blitCun(A);
  screenDrip(A, t);
  veil(A, t);
  flower(A, t);
  if (t >= T.L08) writeChar(A.ink, '心', XIN_BOX, xinProg(t), { seed: 51, dry: .1, wet: .92 });
  smear(A, t);
  subs(A, t);
  sealBeat(A, t);
  comp(A, B, {});
}

window.render = frame;
window.DUR = DUR;
window.EV = events();
window.READY = true;
