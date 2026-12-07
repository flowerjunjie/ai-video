// 王阳明·心外无物 水墨 时间线 (单一真相)。时长回填自 Kokoro 人声 dur.json
export const DUR = 31.5;
export const T = {
  L1: 1.2, L2: 7.5, L3: 11.3, L4: 19.3, L5: 23.5,   // 人声起始
};
export const VO = [
  { id: 'L1', t: T.L1, sub: [1.0, 6.4], text: '心外无物，被引用了五百多年，\n却被听成了一句鸡汤。', ch: '心' },
  { id: 'L2', t: T.L2, sub: [7.3, 10.8], text: '可它原本说的，\n不是心想事成。', ch: '物' },
  { id: 'L3', t: T.L3, sub: [11.1, 18.6], text: '王阳明在龙场，夜半顿悟：\n你看不见的东西，对你而言，就等于不存在。', ch: '阳' },
  { id: 'L4', t: T.L4, sub: [19.1, 22.9], text: '心外无物，是认识论，\n不是玄幻。', ch: '明' },
  { id: 'L5', t: T.L5, sub: [23.3, 31.2], text: '破了心中的贼，\n才谈得上破外物的难。', ch: '印' },
];
const _subPos = { L1: [120, 480], L2: [120, 540], L3: [120, 520], L4: [120, 540], L5: [120, 600] };
export function subPos(id) {  // 9:16 留白: 山水在下方 2/3, 题跋放上方留白
  return _subPos[id] || [120, 600];
}
// 事件 → mix.py: 人声 + 墨滴/落笔/纸面音效
export function events() {
  const E = VO.map(v => ({ t: v.t, type: 'vo', id: v.id }));
  E.push({ t: .5, type: 'drip', gain: 1 });            // 开场墨滴
  E.push({ t: 5.2, type: 'brush', gain: .5 });          // 远山落笔
  E.push({ t: T.L3 - .4, type: 'brush', gain: 1, dur: 5 }); // 心字顿悟书写
  E.push({ t: T.L4, type: 'seal', gain: 1 });          // 朱印落
  E.push({ type: 'amb', kind: 'paper', t0: 0, t1: DUR }); // 纸面 room
  return E;
}
