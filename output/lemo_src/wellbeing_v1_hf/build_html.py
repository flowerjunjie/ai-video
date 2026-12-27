#!/usr/bin/env python3
# 单一真相: copy_full.json {id, text, start, d}
# hero 大字: 标题(i==0) + 各章头 + 收尾金句; 其余卡片
import json, subprocess, re, os

LINES = [l for l in open('lines.txt', encoding='utf-8').read().splitlines() if l.strip()]
N = len(LINES)
GAP = 0.3

def ffprobe_dur(p):
    try:
        return float(subprocess.check_output(
            ['ffprobe','-v','error','-show_entries','format=duration',
             '-of','default=noprint_wrappers=1:nokey=1',p], text=True).strip())
    except Exception:
        return 0.0

durs = [ffprobe_dur(f'vo/vo_L{i:02d}.wav') for i in range(1, N+1)]
cur = 0.0
copy = []
for i in range(N):
    copy.append({'id': f'L{i+1:02d}', 'text': LINES[i], 'start': round(cur,3), 'd': round(durs[i],3)})
    cur += durs[i] + GAP
total = round(cur - GAP, 3)

def is_hero(i, text):
    if i == 0:
        return True
    # 章头大字
    if re.search(r'^一堆养生名家|^你想想|^《黄帝内经》|^养生的目标|^教养生的人|^运动能让人|^真正的医学|^真正该记住|^人这一辈子|^再说$|^养生不是万能', text):
        return True
    # 收尾金句
    if re.search(r'不是让你刀枪不入|别把命，寄托在哪个大师身上|理性看生死|病科学|任何方法都替代不了看病', text):
        return True
    return False

def hero_font(text):
    n = len(text)
    if n <= 10: return 180
    if n <= 14: return 140
    if n <= 18: return 110
    return 92

json.dump(copy, open('copy_full.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'copy_full.json: {N} lines, total {total}s')

CSS = open('/tmp/hanfeizi_v1/index.html', encoding='utf-8').read()
style_block = re.search(r'(<style>.*?</style>)', CSS, re.S).group(1)

def esc(s):
    return s.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')

def card_html(text):
    m = re.split(r'[，、；]', text, 2)
    if len(m) >= 2 and len(m[0]) > 3:
        l1 = m[0]
        l2 = text[len(m[0]):]
        return (f'<div class="card"><div class="line">{esc(l1)}<br/>'
                f'<span class="em">{esc(l2)}</span></div></div>')
    return f'<div class="card"><div class="line">{esc(text)}</div></div>'

beats, gaps = [], []
for idx, c in enumerate(copy):
    b = idx + 1
    bid = f'b{b:02d}'
    st = f"data-start={c['start']:.3f} data-duration={c['d']:.3f}"
    if is_hero(idx, c['text']):
        cls = 'hero'
        if re.search(r'骗局|白练|耽误|带沟|不靠谱|警惕', c['text']):
            cls = 'hero red'
        elif re.search(r'养生|健康|医学|尊重|科学|闲适', c['text']):
            cls = 'hero green'
        fs = hero_font(c['text'])
        beats.append(f'    <div id="{bid}" class="clip stage z" {st} data-track-index="1">\n'
                     f'      <div class="{cls}" style="font-size:{fs}px">{esc(c["text"])}</div>\n    </div>')
    else:
        beats.append(f'    <div id="{bid}" class="clip stage z" {st} data-track-index="1">\n'
                     f'      {card_html(c["text"])}\n    </div>')
    gaps.append(f"    beat({b}, {c['start']:.3f}, {c['d']:.3f});")

audio_lines = ['    <audio id="bgm" src="bgm_bed.wav"></audio>']
for idx, c in enumerate(copy):
    b = idx + 1
    audio_lines.append(f'    <audio id="vo{b}" src="vo/vo_L{b:02d}.wav" '
                       f'data-start="{c["start"]:.3f}" data-duration="{c["d"]:.3f}"></audio>')

html = f'''<!doctype html>
<html lang="zh">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=1080, height=1920"/>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
  {style_block}
  <style>.hero {{ width:100%; box-sizing:border-box; white-space:pre-line; }}</style>
</head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920">
{chr(10).join(beats)}
{chr(10).join(audio_lines)}
  </div>

  <script>
    const tl = gsap.timeline({{ paused: true }});
    const P = "power3.out";
    function beat(id, start, dur) {{
      const el = "#b" + (id < 10 ? "0" : "") + id;
      tl.from(el, {{ y: 30, opacity: 0, filter: "blur(9px)", duration: 0.4, ease: P }}, start + 0.05);
      tl.to(el, {{ opacity: 0, filter: "blur(6px)", duration: 0.3, ease: "power2.in" }}, start + dur - 0.35);
    }}
{chr(10).join(gaps)}
    window.__timelines = window.__timelines || {{}};
    window.__timelines["main"] = tl;
    tl.seek(0);
  </script>
</body>
</html>
'''
open('index.html','w',encoding='utf-8').write(html)
print(f'index.html: {N} beats, {N} audio, root duration {total}s')
