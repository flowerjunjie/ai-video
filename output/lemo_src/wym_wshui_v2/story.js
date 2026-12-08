// 王阳明·心外无物 水墨 v2 时间线 (单一真相)。15句, 三层信息增量。时长回填自 TTS dur.json
// 节奏: 句间 0.4s 停顿, 三层之间 0.8s 留白(呼吸), 画面beat跟文字走
// 人声起始时间 (累计 + 停顿)
// 三层: L01-03 钩子 / L04-07 认识论(观花) / L08-11 工夫论(心即理+知行) / L12-15 自我觉察(心中贼+龙场)
const G = .9, B = 1.8;  // gap句间, breath层间 (留白拉满, 观花/心/破贼各有呼吸空间)
let t = 1.2;
const seq = [
  { id:'L01', d:5.878, ch:'心' },
  { id:'L02', d:3.673, ch:'物' },
  { id:'L03', d:3.564, ch:'阳' },
  null,  // breath (第一层→第二层)
  { id:'L04', d:3.767, ch:'花' },
  { id:'L05', d:3.698, ch:'花' },
  { id:'L06', d:6.135, ch:'明' },
  { id:'L07', d:3.524, ch:'印' },
  null,
  { id:'L08', d:4.928, ch:'心' },
  { id:'L09', d:3.709, ch:'理' },
  { id:'L10', d:3.237, ch:'知' },
  { id:'L11', d:3.579, ch:'行' },
  null,
  { id:'L12', d:4.468, ch:'印' },
  { id:'L13', d:3.732, ch:'印' },
  { id:'L14', d:4.5, ch:'龙' },
  { id:'L15', d:3.235, ch:'印' },
];
export const T = {};
export const VO = [];
seq.forEach((s, i) => {
  if (!s) { t += B; return; }
  T[s.id] = t;
  const a = t - .15;
  const b = t + s.d + .15;
  VO.push({
    id: s.id, t: T[s.id], sub: [a, b],
    text: s.id === 'L01' ? '心外无物，被引用了五百多年，\n却被大多数人听成了鸡汤。'
      : s.id === 'L02' ? '可它原本说的，\n根本不是心想事成。'
      : s.id === 'L03' ? '这是王阳明\n最容易被误读的一句话。'
      : s.id === 'L04' ? '他讲过：你没看花时，\n花和你，一起沉默。'
      : s.id === 'L05' ? '你一看，\n花的颜色才一下子亮起来。'
      : s.id === 'L06' ? '这话听着玄，其实是认识论：\n你感知不到的，对你，就不存在。'
      : s.id === 'L07' ? '意义不是世界给你的，\n是心建构的。'
      : s.id === 'L08' ? '所以他说心即理——\n道理不在书里，在你当下的判断里。'
      : s.id === 'L09' ? '真理不外包给权威，\n也不外包给经典。'
      : s.id === 'L10' ? '知行合一，\n不是知道了才去做。'
      : s.id === 'L11' ? '是你没做到，\n就等于你还没真懂。'
      : s.id === 'L12' ? '最难的不是对抗世界，\n是照见自己的私心。'
      : s.id === 'L13' ? '他叫它心中贼——\n剿匪容易，剿自己难。'
      : s.id === 'L14' ? '而这一切，\n是在龙场绝境里逼出来的学问。'
      : '在事上磨练，\n才磨得出良知。',
    ch: s.ch,
  });
  t += s.d + G;
});
// 尾部留白让最后一句落定
export const DUR = Math.ceil(t + 3);

// 画面 beat: 三层信息增量对应不同视觉焦点
// 钩子 L01-03: 远山水 (静)
// 认识论 L04-07: 南镇观花 (花+山, 墨滴落点)
// 工夫论 L08-11: 心字顿悟书写 (放大居中)
// 自我觉察 L12-15: 破心中贼 (心+朱印, 龙场)
export function beatOf(id) {
  if (['L04','L05','L06','L07'].includes(id)) return 'flower';   // 观花
  if (['L08','L09','L10','L11'].includes(id)) return 'xin';      // 心字顿悟
  if (['L12','L13','L14','L15'].includes(id)) return 'seal';      // 朱印/龙场
  return 'mount';   // 钩子 L01-03
}

const _subPos = {};
VO.forEach(v => {
  const i = VO.indexOf(v);
  // 上方留白, 逐句微移避免呆板
  _subPos[v.id] = [110, 430 + (i % 4) * 55];
});
export function subPos(id) { return _subPos[id] || [110, 520]; }

// 事件 → mix.py: 人声 + 墨滴/落笔/纸面音效
export function events() {
  const E = VO.map(v => ({ t: v.t, type: 'vo', id: v.id }));
  E.push({ t: .5, type: 'drip', gain: 1 });                              // 开场墨滴
  E.push({ t: T.L04 - .4, type: 'brush', gain: .6 });                   // 观花落笔
  E.push({ t: T.L08 - .4, type: 'brush', gain: 1, dur: 5 });           // 心字顿悟书写
  E.push({ t: T.L12, type: 'drip', gain: .7 });                          // 破心中贼 墨点
  E.push({ t: T.L14, type: 'seal', gain: 1 });                          // 龙场朱印
  E.push({ type: 'amb', kind: 'paper', t0: 0, t1: DUR });               // 纸面 room
  return E;
}
