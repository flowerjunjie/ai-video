// 王阳明·心外无物 × 当下  v3 时间线 (单一真相)
// 15句, 四层信息增量, 钩子="你刷到这条视频，它才被你看见"
// G=0.9 句间停顿, B=1.8 层间留白, 总时长 ~104s
const G = .9, B = 1.8;
let t = 1.2;
const seq = [
  { id:'L01', d:3.576, ch:'心' },
  { id:'L02', d:4.488, ch:'物' },
  { id:'L03', d:3.816, ch:'阳' },
  null,
  { id:'L04', d:5.448, ch:'花' },
  { id:'L05', d:4.056, ch:'花' },
  { id:'L06', d:7.032, ch:'明' },
  { id:'L07', d:4.728, ch:'印' },
  null,
  { id:'L08', d:5.592, ch:'心' },
  { id:'L09', d:3.624, ch:'理' },
  { id:'L10', d:3.336, ch:'知' },
  { id:'L11', d:4.128, ch:'行' },
  null,
  { id:'L12', d:4.872, ch:'印' },
  { id:'L13', d:5.376, ch:'印' },
  { id:'L14', d:4.560, ch:'龙' },
  { id:'L15', d:3.360, ch:'印' },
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
    text: s.id === 'L01' ? '你刷到这条视频，\n它才被你看见。'
      : s.id === 'L02' ? '这五个字，五百年来，\n被听成了一句鸡汤。'
      : s.id === 'L03' ? '但王阳明，\n说的根本不是心想事成。'
      : s.id === 'L04' ? '他讲过：你没看花时，\n花和你，一起沉默。'
      : s.id === 'L05' ? '你一看，\n花的颜色才一下子亮起来。'
      : s.id === 'L06' ? '这话听着玄，其实是认识论：\n你感知不到的，对你，就不存在。'
      : s.id === 'L07' ? '意义不是世界给你的，\n是心，当下建构的。'
      : s.id === 'L08' ? '所以他说心即理——\n道理不在书里，在你此刻的判断里。'
      : s.id === 'L09' ? '真理不外包给权威，\n也不外包给经典。'
      : s.id === 'L10' ? '知行合一，\n不是知道了才去做。'
      : s.id === 'L11' ? '是你还没做到，\n就等于你还没真懂。'
      : s.id === 'L12' ? '最难的不是对抗世界，\n是照见自己的私心。'
      : s.id === 'L13' ? '他叫它，心中贼——\n剿匪容易，剿自己难。'
      : s.id === 'L14' ? '而这一切，\n是在龙场绝境里逼出来的学问。'
      : '在事上磨练，\n才磨得出良知。',
    ch: s.ch,
  });
  t += s.d + G;
});
export const DUR = Math.ceil(t + 3);

// 画面 beat 对应四层结构
// L01-03: screen (你看见 → 纠偏)
// L04-07: flower (观花·认识论)
// L08-11: xin (心字·工夫论)
// L12-15: seal (心中贼·龙场·收束)
export function beatOf(id) {
  if (['L04','L05','L06','L07'].includes(id)) return 'flower';
  if (['L08','L09','L10','L11'].includes(id)) return 'xin';
  if (['L12','L13','L14','L15'].includes(id)) return 'seal';
  return 'screen';
}

const _subPos = {};
VO.forEach((v, i) => {
  _subPos[v.id] = [110, 430 + (i % 4) * 55];
});
export function subPos(id) { return _subPos[id] || [110, 520]; }

export function events() {
  const E = VO.map(v => ({ t: v.t, type: 'vo', id: v.id }));
  E.push({ t: .5,  type: 'drip',  gain: 1 });           // 开场墨滴
  E.push({ t: T.L04 - .4, type: 'brush', gain: .6 });    // 观花落笔
  E.push({ t: T.L08 - .4, type: 'brush', gain: 1, dur: 5 });  // 心字顿悟
  E.push({ t: T.L12, type: 'drip', gain: .7 });           // 破心中贼
  E.push({ t: T.L14, type: 'seal', gain: 1 });            // 龙场朱印
  E.push({ type: 'amb', kind: 'paper', t0: 0, t1: DUR }); // 纸面
  return E;
}
