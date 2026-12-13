// 王阳明·心外无物 × 反常识悬念  v4.1 时间线 (单一真相)
// 10句 (v4 12句收紧): 反常识钩子(L01-04) → 揭机制+实锤(L05-07) → 反鸡汤+心中贼+转发(L08-10)
// G=0.9 句间停顿, B=1.8 层间留白; 两句删 (旧 L08 意义 / 旧 L10 金句陷阱)
const G = .9, B = 1.8;
let t = 1.2;
const seq = [
  { id:'L01', d:3.456, ch:'读' },
  { id:'L02', d:4.656, ch:'骗' },
  { id:'L03', d:5.352, ch:'判' },
  { id:'L04', d:5.016, ch:'记' },
  null,
  { id:'L05', d:4.44,  ch:'花' },
  { id:'L06', d:2.784, ch:'物' },
  { id:'L07', d:3.984, ch:'看' },
  null,
  { id:'L08', d:5.184, ch:'心' },
  { id:'L09', d:3.408, ch:'贼' },
  { id:'L10', d:3.888, ch:'印' },
];
export const T = {};
export const VO = [];
const SUB = {
  L01:'读书越多的人，\n越容易被自己骗。',
  L02:'你读书时，\n先给新知识分了个类，再点头。',
  L03:'你看到什么，\n先按自己的分类法切一遍，再下判断。',
  L04:'你以为的独立思考，\n是把别人的结论，记成了自己的。',
  L05:'五百多年前，\n王阳明把这个，给戳破了。',
  L06:'他说，\n心外无物。',
  L07:'不是世界不存在，\n是你没有真在看着。',
  L08:'道理不在书里，\n在你敢不敢关掉专家模式，重看一遍。',
  L09:'他把那个骗你的贼，\n叫心中贼。',
  L10:'转给那个收藏了100篇，\n一个没动手的人。',
};
seq.forEach((s, i) => {
  if (!s) { t += B; return; }
  T[s.id] = t;
  const a = t - .15;
  const b = t + s.d + .15;
  VO.push({ id: s.id, t: T[s.id], sub: [a, b], text: SUB[s.id], ch: s.ch });
  t += s.d + G;
});
export const DUR = Math.ceil(t + 3);

// 画面 beat: L01-04 screen(钩子) → L05-08 flower(观花·心字顿悟) → L09-10 seal(心中贼·转发)
export function beatOf(id) {
  if (['L05','L06','L07','L08'].includes(id)) return 'flower';
  if (['L09','L10'].includes(id)) return 'seal';
  return 'screen';
}

const _subPos = {};
VO.forEach((v, i) => {
  _subPos[v.id] = [110, 430 + (i % 4) * 55];
});
export function subPos(id) { return _subPos[id] || [110, 520]; }

export function events() {
  const E = VO.map(v => ({ t: v.t, type: 'vo', id: v.id }));
  E.push({ t: .5,  type: 'drip',  gain: 1 });                       // 开场墨滴
  E.push({ t: T.L05 - .4, type: 'brush', gain: .6 });                // 观花落笔
  E.push({ t: T.L08 - .4, type: 'brush', gain: 1, dur: 5 });        // 心字顿悟 (L08)
  E.push({ t: T.L09, type: 'drip', gain: .7 });                      // 破心中贼 (L09)
  E.push({ t: T.L09 + .6, type: 'seal', gain: 1 });                  // 朱印 (L09)
  E.push({ type: 'amb', kind: 'paper', t0: 0, t1: DUR });           // 纸面
  return E;
}
