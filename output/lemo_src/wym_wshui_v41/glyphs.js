// 王阳明·心外无物 — 书法字中心线 (照 MaShanZheng 真字形手迹, 引擎画笔 + 真字体轮廓裁切)
// 坐标系: 每字 100×100 box (box 中心=字中心), 顶=0 底=100. 笔画中心线照此对齐, 末笔被 glyphMask(MaShanZheng) 裁成真实字形
import { mk, draw, TONE } from '/styles/ink-wash/demo/ink.js';
import { clamp, lerp, mulberry } from '/core/lib.js';

// —— 心: 三点 + 卧钩 (4 笔), 参照 MaShanZheng "心"
const XIN = [
  [[22, 30, .55], [16, 35, 1.0], [20, 40, .55]],                                    // 上左点
  [[78, 25, .55], [84, 31, 1.0], [78, 34, .5]],                                    // 上右点
  [[49, 15, .55], [47, 23, 1.0], [45, 31, .5]],                                    // 中点(垂)
  [[39, 26, .6], [42, 33, 1.0], [43, 50, .95], [42, 66, 1.05], [38, 74, 1.12], [27, 68, .6], [20, 58, .3], [52, 32, .85], [60, 41, 1.1]],  // 卧钩
];
// —— 物: 牛字旁 + 勿 (5 笔)
const WU = [
  [[22, 36, .5], [18, 32, 1.0], [22, 28, .5]],                                     // 撇
  [[14, 44, .6], [46, 41, 1.05], [44, 72, .95], [38, 78, .6]],                     // 横(带下折)
  [[32, 35, .5], [31, 76, 1.0]],                                                   // 竖
  [[34, 50, .5], [74, 33, .85], [78, 39, 1.0], [68, 66, .55], [60, 74, .3]],       // 斜钩
  [[37, 55, .5], [78, 55, 1.0], [75, 74, .9], [69, 82, .6]],                       // 横折
];
// —— 阳: 左耳(⺆) + 日 (4 笔)
const YANG = [
  [[28, 27, .5], [24, 23, 1.0], [21, 31, .7]],                                     // 耳上
  [[21, 31, .5], [18, 74, 1.0], [24, 80, .7]],                                    // 耳竖钩
  [[35, 29, .6], [74, 28, 1.05], [72, 66, .9], [37, 66, .6]],                    // 日上横+折
  [[54, 29, .5], [54, 66, .9], [37, 66, .9]],                                     // 日中竖+下横
];
// —— 明: 日 + 月 (5 笔)
const MING = [
  [[12, 30, .6], [38, 29, 1.0], [36, 63, .9], [14, 63, .6]],                     // 日框
  [[25, 29, .5], [25, 63, .9]],                                                   // 日中竖
  [[14, 63, .5], [36, 62, 1.0]],                                                  // 日下横
  [[50, 28, .5], [52, 72, 1.05], [46, 82, .8], [39, 74, .3]],                    // 月(弯钩)
  [[52, 33, .5], [74, 36, 1.0], [72, 64, .9], [54, 64, .5]],                     // 月内
];
// —— 骗: 马 + 贝 (6 笔), 参照 MaShanZheng "骗"
const PIAN = [
  [[22, 34, .5], [18, 44, 1.0], [24, 52, .6]],                                    // 马: 头点/撇
  [[16, 52, .55], [52, 50, 1.0], [50, 66, .9], [44, 70, .5]],                      // 马: 横折
  [[30, 52, .5], [29, 76, 1.0]],                                                  // 马: 竖
  [[30, 64, .5], [48, 64, .95]],                                                  // 马: 中横
  [[60, 32, .6], [60, 30, 1.0], [80, 30, .95], [80, 56, .9], [60, 56, .8], [70, 60, .9], [80, 64, .55]],  // 贝: 框
  [[64, 44, .5], [72, 44, .9], [68, 52, .95], [62, 54, .5]],                      // 贝: 点
];
// —— 中: 口 + 竖 (4 笔), 参照 MaShanZheng "中"
const ZHONG = [
  [[38, 32, .55], [36, 30, 1.0], [36, 68, .9], [38, 70, .5]],                      // 口: 左竖
  [[36, 30, .5], [68, 30, 1.0], [68, 70, .9], [38, 70, .5]],                       // 口: 上横+右竖
  [[38, 70, .5], [64, 68, .95]],                                                   // 口: 下横
  [[52, 18, .6], [52, 84, 1.0], [58, 92, .5]],                                     // 中: 长竖(穿过)
];
// —— 贼: 贝 + 戎 (5 笔), 参照 MaShanZheng "贼"
const ZE = [
  [[58, 30, .5], [58, 30, 1.0], [80, 30, .9], [80, 60, .85], [58, 60, .55]],          // 贝: 框
  [[64, 44, .5], [74, 44, .9], [68, 52, .95], [62, 54, .5]],                          // 贝: 点
  [[38, 26, .55], [34, 36, 1.0], [26, 54, .6], [30, 56, .5]],                          // 戎: 撇
  [[46, 38, .5], [30, 42, 1.0], [30, 46, .55]],                                        // 戎: 点
  [[30, 54, .6], [44, 60, .9], [30, 74, 1.0], [22, 84, .5]],                          // 戎: 斜钩
];
const STROKES = { 心: XIN, 物: WU, 阳: YANG, 明: MING, 骗: PIAN, 中: ZHONG, 贼: ZE };
const WID = { 心: [6, 6, 5.5, 10], 物: [5.5, 8, 6.5, 10, 8], 阳: [6.5, 8, 9, 5.5], 明: [9, 5.5, 8, 10, 8],
  骗: [7, 8, 6.5, 6, 7, 6.5], 中: [8, 8, 7, 9], 贼: [8, 6.5, 6, 6, 8] };

const maskCache = {};
export function glyphMask(ch, box, W = 1080, H = 1920) {
  const key = ch + box.join(',');
  if (maskCache[key]) return maskCache[key];
  const [x0, y0, S] = box, cv = document.createElement('canvas'); cv.width = W; cv.height = H;
  const c = cv.getContext('2d');
  const probe = document.createElement('canvas'); probe.width = probe.height = 200;
  const pc = probe.getContext('2d'); pc.font = '100px MaShanZheng'; pc.textAlign = 'center'; pc.textBaseline = 'middle';
  pc.fillStyle = '#000'; pc.fillText(ch, 100, 100);
  const d = pc.getImageData(0, 0, 200, 200).data;
  let minx = 200, maxx = 0, miny = 200, maxy = 0;
  for (let yy = 0; yy < 200; yy++) for (let xx = 0; xx < 200; xx++) if (d[(yy * 200 + xx) * 4 + 3] > 12) { if (xx < minx) minx = xx; if (xx > maxx) maxx = xx; if (yy < miny) miny = yy; if (yy > maxy) maxy = yy; }
  const sc = S / 100, gw2 = (maxx - minx + 1) * sc, gh2 = (maxy - miny + 1) * sc;
  const px = x0 + (S - gw2) / 2 + gw2 / 2, py = y0 + S / 2;
  c.font = '100px MaShanZheng'; c.textAlign = 'center'; c.textBaseline = 'middle';
  c.fillStyle = '#000'; c.fillText(ch, px, py);
  c.strokeStyle = '#000'; c.lineWidth = S * .018; c.lineJoin = 'round'; c.strokeText(ch, px, py);
  return (maskCache[key] = cv);
}

export function writeChar(dst, ch, box, prog, o = {}) {
  const [x0, y0, sz] = box, k = sz / 100;
  const S = STROKES[ch]; if (!S) return null;
  const wid = WID[ch];
  // 在临时 offscreen 画布上画心 + 真字形裁切, 再 blit 回 dst —— 不污染 dst 已有的山水层
  const W = dst.wet.canvas.width, H = dst.wet.canvas.height;
  const tmp = document.createElement('canvas'); tmp.width = W; tmp.height = H;
  const tw = tmp.getContext('2d'); tw.globalCompositeOperation = 'source-over';
  const strokes = S.map((st, i) => mk(st.map(p => [x0 + p[0] * k, y0 + p[1] * k, p[2]]), {
    w: wid[i] * k * 1.6, tone: TONE.jiao, dry: o.dry ?? .1, wet: o.wet ?? .95, prof: 'press', rough: .04, nb: 80, solid: true, seed: (o.seed ?? 51) * 100 + i,
  }));
  const tmpL = { wet: tw, dry: tw, col: tw };   // 心只写到一个 ctx (用 tw 同时写 wet+dry)
  let any = false;
  strokes.forEach((s, i) => { if ((prog[i] ?? 0) > 0) { draw(tmpL, s, prog[i], o.am ?? 1); any = true; } });
  if (!any) return strokes;
  // destination-in 裁成真字形 (在 offscreen 上, 不碰 dst)
  tw.globalCompositeOperation = 'destination-in';
  tw.drawImage(glyphMask(ch, box, W, H), 0, 0);
  tw.globalCompositeOperation = 'source-over';
  // blit 回 dst 的 wet 和 dry 层 (用 drawImage 叠加, 不清除 dst 已有内容)
  dst.wet.drawImage(tmp, 0, 0);
  dst.dry.drawImage(tmp, 0, 0);
  return strokes;
}

// 竖排一行: cols=[{char,x,y,sz}], prog[i] 每字进度
export function writeVCol(dst, cols, prog, o = {}) { cols.forEach((c, i) => writeChar(dst, c.char, [c.x, c.y, c.sz], [prog ? (prog[i] ?? 0) : 1], o)); }

export function seal(cc, x, y, s, alpha = 1, seed = 5, grid = true) {
  const RR = mulberry(seed);
  cc.save(); cc.globalAlpha = alpha; cc.fillStyle = 'rgba(176,46,34,.95)';
  const jx = (RR() - .5) * s * .06, w = s, h = s;
  const P = [[x - w / 2 + jx, y - h / 2], [x + w / 2, y - h / 2 + jx], [x + w / 2 - jx, y + h / 2], [x - w / 2, y + h / 2 - jx]];
  const path = new Path2D(); P.forEach((p, i) => i ? path.lineTo(p[0], p[1]) : path.moveTo(p[0], p[1])); path.closePath(); cc.fill(path);
  if (grid) {
    cc.strokeStyle = 'rgba(245,240,230,.5)'; cc.lineWidth = s * .028;
    for (let i = 1; i < 3; i++) { cc.beginPath(); cc.moveTo(x - w / 2 + w * i / 3, y - h / 2); cc.lineTo(x - w / 2 + w * i / 3, y + h / 2); cc.stroke(); cc.beginPath(); cc.moveTo(x - w / 2, y - h / 2 + h * i / 3); cc.lineTo(x + w / 2, y - h / 2 + h * i / 3); cc.stroke(); }
  }
  cc.fillStyle = 'rgba(40,30,25,.5)';
  for (let i = 0; i < 4; i++) { cc.beginPath(); cc.arc(x - w / 2 + RR() * w, y - h / 2 + RR() * h, s * .015, 0, 7); cc.fill(); }
  cc.restore();
}

export function subtitle(cd, ch, x, y, size, alpha = 1) {
  cd.save(); cd.setTransform(1, 0, 0, 1, 0, 0); cd.globalAlpha = alpha; cd.fillStyle = 'rgba(30,28,24,.92)';
  cd.font = `${size}px MaShanZheng`; cd.textAlign = 'left'; cd.textBaseline = 'alphabetic';
  const w2 = Math.round(size * 1.15);
  cd.fillText(ch, x, y);
  cd.fillStyle = 'rgba(176,46,34,.9)'; cd.fillRect(x - w2 - 8, y - size * .62, size * .12, size * .12);
  cd.restore();
}
