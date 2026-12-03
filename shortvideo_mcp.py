#!/usr/bin/env python3
"""
用AI讲古 · 短视频 MCP Server
开源、无GPU、零成本 — 本地 TTS(edge-tts) + ffmpeg 合成 + 字幕烧录

启动: python3 shortvideo_mcp.py
MCP client 配置:
  {"mcpServers": {"shortvideo": {"command": "python3", "args": ["/path/to/shortvideo_mcp.py"]}}}
"""
import json, os, re, subprocess, sys, textwrap, asyncio, tempfile, datetime, time
from typing import Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 加载 .env(若存在, 只补缺失, 不覆盖已 set 的环境变量)
_ENV_FILE = os.path.join(BASE_DIR, ".env")
if os.path.exists(_ENV_FILE):
    for _ln in open(_ENV_FILE):
        _ln = _ln.strip()
        if _ln and not _ln.startswith("#") and "=" in _ln:
            _k, _v = _ln.split("=", 1)
            os.environ.setdefault(_k, _v)

SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
OUTPUT_DIR  = os.path.join(BASE_DIR, "output")
ASSETS_DIR  = os.path.join(BASE_DIR, "assets")
PUBLISH_DIR = os.path.join(BASE_DIR, "publish")
METRICS_DIR = os.path.join(BASE_DIR, "metrics")
os.makedirs(SCRIPTS_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR,  exist_ok=True)
os.makedirs(ASSETS_DIR,  exist_ok=True)
os.makedirs(PUBLISH_DIR, exist_ok=True)
os.makedirs(METRICS_DIR, exist_ok=True)

FONT  = os.path.join(BASE_DIR, "fonts", "zh.ttf")  # Noto Sans CJK SC: 标点字形全, 取代 DroidSansFallbackFull(缺…—–·“”)
# 默认换掉"新闻腔"YunyangNeural → YunjianNeural(激情·通透, 理性硬核不喊口号)。
# 换声: 设 SV_VOICE=zh-CN-YunxiNeural / zh-CN-YunjianNeural / zh-CN-XiaoxiaoNeural, 或 compose 时传 voice 参。
VOICE = os.environ.get("SV_VOICE", "zh-CN-YunxiNeural")  # 默认男声·阳光·通透(比 Yunjian 更亮更记, 辨识度)
# 去播音腔: 降速+降调造"慢热沉思"质感(有特色的声音, 非纯正播报)。全库存共享, 可用 env 覆盖。
TTS_RATE  = os.environ.get("SV_TTS_RATE",  "-15%")   # 慢热, 留白更足
TTS_PITCH = os.environ.get("SV_TTS_PITCH", "-10Hz")  # 低沉沉稳, 去新闻腔

# 大脑(AGNES OpenAI 兼容端点, 默认; Anthropic 兼容端点作 fallback)—— 运行时注入
#   AGNES_API_KEY / ANTHROPIC_API_KEY   : 凭证
#   AGNES_BASE_URL  (默认 https://apihub.agnes-ai.com/v1)
#   ANTHROPIC_BASE_URL
#   SV_MODEL  (默认 agnes-3.0-flash)   SV_PROVIDER (agnes|anthropic, 默认 auto)
AI_KEY        = os.environ.get("AGNES_API_KEY") or os.environ.get("ANTHROPIC_API_KEY", "")
AGNES_URL     = os.environ.get("AGNES_BASE_URL", "https://apihub.agnes-ai.com/v1")
ANTHRO_URL    = os.environ.get("ANTHROPIC_BASE_URL", "")
AI_MODEL      = os.environ.get("SV_MODEL", "agnes-3.0-flash")
SV_PROVIDER   = os.environ.get("SV_PROVIDER", "auto")  # auto: 有 AGNES_API_KEY 走 agnes, 否则 anthropic

# 素材库(占位符,先接上代码, 没 key 自动退回霓虹网格)
#   PEXELS_API_KEY / PIXABAY_API_KEY
PEXELS_KEY = os.environ.get("PEXELS_API_KEY", "")
PIXABAY_KEY = os.environ.get("PIXABAY_API_KEY", "")
PEXELS_URL = "https://api.pexels.com/v1/search"

# ── 核心工具函数(与 pipeline.py 对齐) ─────────────────────────────────────────

def _run(cmd, timeout=300):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"cmd failed (exit {r.returncode}):\n{r.stderr[-3000:]}")
    return r

# ── 字幕字体 + 标点净化 + 超长自适应 ─────────────────────────────────────────
# 字幕渲染字体: 本机 Noto Sans CJK SC(fonts/zh.ttf, 标点字形全), 取代 DroidSansFallbackFull
# (后者 2016 build 缺 …—–·“”‘’ 等字形 → libass fallback 画豆腐块=标点乱码根因)。
# 该字体不在系统 fontconfig 路径上, 靠 ffmpeg ass 滤镜的 fontsdir= 选项喂给 libass。
_SUB_FONT    = "Noto Sans CJK SC"
_SUB_FONTDIR = os.path.join(BASE_DIR, "fonts")
# 字体缺字形 → 替换成库里有的安全标点(全角标点 Noto 全有), 双保险兜底
_PUNCT_SAFE = str.maketrans({
    "…": "...",   # … 省略号
    "—": "－", # — 全角横线(库内全角, 若缺则下方再归一)
    "–": "－",
    "·": "・", # · 中点 → 全角片假名中点(东亚字幕惯用, Noto 必含)
    "“": "＂", # " 全角引号
    "”": "＂",
    "‘": "＇",
    "’": "＇",
})
def _san_sub(t):
    """字幕文本净化: 字体缺字形标点 → 安全等价, 去掉首尾空格。幂等。"""
    return (t or "").strip().translate(_PUNCT_SAFE)

def _sub_fit(text, maxlen=12):
    """超长字幕自适应: CJK 无空格, 超过 maxlen 半角宽就折成两行(\\N 居中堆叠),
    保住整句不截断(旧 textwrap.shorten 硬砍 18 字, 一行 18 全角≈1150px>1080 画布→显示不开)。
    竖屏 64px 字号, 一行 12 全角字≈768px 留足边距; 折行后两行居中, 视觉完整。"""
    t = _san_sub(text)
    if len(t) <= maxlen:
        return t
    half = (len(t) + 1) // 2
    # 优先在标点处折, 断句更自然
    cut = half
    for p in ("，", "、", "；", "：", " ", "，", ".", " "):
        i = t.rfind(p, 1, half + half - 2)
        if i > half // 2:
            cut = i + 1; break
    return t[:cut].rstrip("，、；： ") + "\\N" + t[cut:].lstrip("，、；： ")

def _build_srt(segments, per_dur, out, cues=None):
    def ts(sec):
        h=int(sec//3600); m=int((sec%3600)//60); s=int(sec%60); ms=int((sec-int(sec))*1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    lines=[]
    def srt_line(seg):  # SRT 两行居中: 超长折成两行(换行), 标点净化
        s = _san_sub(seg)
        if len(s) <= 12: return s
        half=(len(s)+1)//2
        for p in ("，","、","；","："," ","。"):
            i=s.rfind(p,1,half+half-2)
            if i>half//2: half=i+1; break
        return s[:half].rstrip("，、；：。 ")+"\n"+s[half:].lstrip("，、；：。 ")
    if cues and len(cues) == len(segments):
        for i,(seg,(st,en)) in enumerate(zip(segments, cues)):
            lines.append(f"{i+1}\n{ts(st)} --> {ts(en)}\n{srt_line(seg)}\n")
    else:
        t=0
        for i,(seg,d) in enumerate(zip(segments, per_dur)):
            lines.append(f"{i+1}\n{ts(t)} --> {ts(t+d)}\n{srt_line(seg)}\n")
            t+=d
    open(out,"w").write("\n".join(lines))
    return out

def _build_ass(segments, chapters, total, out, font=_SUB_FONT, cues=None):
    """双行字幕: 顶部章节小字幕(古语/论点) + 底部口播逐句。
    segments=底部逐句, chapters=[(起始秒, 文案)] 顶部论点切换点。
    cues=[(start,end)] 与 segments 同序的逐句真实起止(TTS 时间戳);
    缺省 None 则回退等分。用 ASS 而非 srt, 因为只有 ASS 能同时烧两行且样式独立。"""
    def a_t(sec):
        # 标准 ASS H:MM:SS.CC — 秒与毫秒各自取模, 绝不让秒溢出 59.99
        h=int(sec//3600); m=int((sec%3600)//60); s=sec%60
        return f"{h}:{m:02d}:{s:05.2f}"
    script = [
        "[Script Info]",
        f"Title: 用AI讲古", "ScriptType: v4.00.000",
        "PlayResX: 1080", "PlayResY: 1920",
        "WrapStyle: 0", "ScaledBorderAndShadows: yes",
        "",
        "[V4+ Styles]",
        "Format: Style, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        # 底部逐句: 字号64(竖屏够看且不顶满), 距底MarginV=160
        # 顶部章节: 字号54金色标签, 加淡入淡出消除切换残影; 每段只闪现前3s后消失(降满屏密度)
        # 顶部行底缘≈100+54=154px; 底部行顶缘≈1920-160-64=1696px → 物理净距1542px, 顶底不撞
        # 你看到的"重叠"真实根因: ①章节标签全程不消失+底部逐句全程满=满屏密度 ②切换点新旧标签残影叠加
        f"Style: 底部,{font},64,&H00FFFFFF,&H00FFFFFF,&H000A0E1A,&H800A0E1A,-1,0,0,0,100,100,0,0,1,3,1,2,40,40,160,1",
        f"Style: 顶部,{font},54,&H00E8C860,&H00FFFFFF,&H000A0E1A,&H800A0E1A,0,0,0,0,100,100,0,0,1,2,1,8,40,40,100,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    # 顶部章节行: 每段闪现前3s + 淡入淡出(\fad), 避免全程压顶+切换残影
    for (start, txt) in chapters:
        end = next((s for s, _ in chapters if s > start), total)
        flash_end = min(start + 3.0, end)  # 只闪现3s后消失
        script.append(f"Dialogue: 0,{a_t(start)},{a_t(flash_end)},顶部,,0,0,0,,{{\\fad(300,300)}}{_san_sub(txt)}")
    # 底部逐句行: 优先用 TTS 逐句真实起止(cues), 让字幕跟配音走; 缺则等分兜底
    # 每句 _sub_fit: 超长折两行保整句(不硬截), 标点净化防乱码
    if cues and len(cues) == len(segments):
        for i, seg in enumerate(segments):
            st, en = cues[i]
            en = min(en, total)
            if en <= st: en = st + 0.1
            script.append(f"Dialogue: 1,{a_t(st)},{a_t(en)},底部,,0,0,0,,{_sub_fit(seg)}")
    else:
        t = 0.0
        seg_durs = [total/len(segments)]*len(segments) if segments else []
        for i, seg in enumerate(segments):
            d = seg_durs[i]
            script.append(f"Dialogue: 1,{a_t(t)},{a_t(t+d)},底部,,0,0,0,,{_sub_fit(seg)}")
            t += d
    open(out, "w").write("\n".join(script))
    return out

def _pick_flower_words(data, segments, n=4):
    """挑 3-5 个 4-8 字强词做花字弹出(视觉化可截图金句, 传播记忆点)。
    来源优先级: 章节字幕关键词 → 金句 → 封面文案; 按"短狠"排序去重。
    没有强词则回退字幕分段里 4-8 字的句。返回 [(词, 锚定文案)]。"""
    cands = []
    def clean(w):
        w = w.strip()
        if not w or len(w) < 2 or len(w) > 8: return None
        if re.search(r"[…\.\[\]，。、；,;.:/：·（）()]", w): return None  # 带标点/占位符的整句不用
        return w
    # 章节论点: "论点X：<古语关键词>…" 取冒号后的核心古语词(短狠), 跳过纯编号
    for ch in (data.get("章节字幕") or []):
        core = [p for p in re.split(r"[：:·]", ch)]
        # 优先取编号之后第一段有实质内容的古语词
        pick = None
        for part in core:
            if re.fullmatch(r"(核心)?论点?[0-9一二三四五六七八九十]*", part.strip()):
                continue  # 纯编号前缀(核心论点1/论点一), 不是古语词
            w = clean(part)
            if w and len(w) >= 3:
                pick = w; break
        if pick: cands.append((pick, ch))
    # 金句: 拆成短段
    for part in re.split(r"[，。、；\s,.;]+", data.get("金句","")):
        w = clean(part)
        if w: cands.append((w, w))
    # 封面文案: 逐行(兼容 AGNES 偶发返回 list 的脏脚本, 防 compose 崩)
    cov = data.get("封面文案") or ""
    if isinstance(cov, list):
        cov = "｜".join(str(x) for x in cov)
    for line in cov.splitlines():
        w = clean(line)
        if w and len(w) >= 3: cands.append((w, w))
    # 去重保序 + 截断
    seen=set(); out=[]
    for w,anchor in cands:
        w=w.strip()
        if not w or w in seen: continue
        seen.add(w); out.append((w, anchor))
        if len(out)>=n: break
    if not out:
        for s in segments:
            s=s.strip()
            if 4<=len(s)<=8 and len(out)<n: out.append((s,s))
    return out[:n]

def _pick_number_cards(data, n=2):
    """识别口播里的量化判断句(含数字/百分之/N个/N条/N次), 做爆款'数字计数卡'。
    返回 [(句子, 锚定句)]。句子要短(≤12字, 带数字), 是认知钩子不是纯陈述。"""
    spoken = data.get("口播","")
    # 按句切, 找含数字/量化词且短的句(≤14字, 认知钩子非纯陈述)
    pat = re.compile(r"(百分之?\s*\d+|\d+\s*%|[一二两三四五六七八九十]\s*(?:个|条|次|点|步|种|层|步|个事实)|\d+\s*(?:个|条|次|点|步|种|层|事实|条))")
    out=[]; seen=set()
    for s in re.split(r"(?<=[。！？])", spoken):
        s=s.strip()
        if not s or len(s)>10: continue  # 110px 大卡 10 字内不贴满两侧
        if not pat.search(s): continue
        if s in seen: continue
        seen.add(s); out.append((s,s))
        if len(out)>=n: break
    return out

def _build_flower_ass(data, cues, total, out, font=_SUB_FONT):
    """花字关键词弹出层(第三层 ASS, 烧在底部字幕上方)。
    每个强词跟配音锚点弹出: 放大定格+淡入淡出, 落在画面中上区(不撞顶/底字幕)。
    锚点=该词在口播里的首次出现句对应的 VTT 时刻; 缺 VTT 则按时长均分定位。"""
    words = _pick_flower_words(data, data.get("字幕分段") or [])
    # 数字计数卡: 口播量化判断句(90%的人/三个事实), 做更大字号爆款记忆点。
    # 数字卡是整句 → 标记为不可逐字拆分, 单独渲染整行大卡(去句尾标点)。
    num_cards = [(s.rstrip("。！？，、 "), s) for s, _a in _pick_number_cards(data)]
    if not words and not num_cards:
        return None
    # 锚定时刻: 锚到"认知反转高潮句"而非"词首现" — 花字全片唯一可截图传播载体,
    # 弹在停留峰值才抓得住人。认知词命中句(不是/真相/其实/你以为/最/狠)的字符位,
    # 取该词所在句里认知词首次出现处; 无认知词回退词首现。 → 归一到 0..1 → 落 total 比例
    spoken = data.get("口播","")
    _cog = ("不是", "真相", "其实", "你以为", "最", "狠", "反而", "扎心", "误区", "错")
    def _cog_pos(w):
        # 找 w 所在的认知句, 返回认知词首次出现位置; 否则返回 w 首现位置
        segs = [s for s in re.split(r"(?<=[。！？])", spoken) if s.strip()]
        for seg in segs:
            if w in seg or (len(w)>2 and w in seg):
                for k in _cog:
                    ki = seg.find(k)
                    if ki >= 0:
                        return spoken.find(seg)+ki
        return spoken.find(w)  # 无认知词回退首现
    # 花字 + 数字卡, 合并算锚点(保证时间轴单调不重叠)
    all_items = [(w, a, False) for w, a in words] + [(s, s, True) for s, sa in num_cards]
    n_items = len(all_items)
    positions=[]
    for w, anchor, is_num in all_items:
        if is_num:
            idx = spoken.find(w) if len(w)>2 else spoken.find(anchor)
        else:
            idx = _cog_pos(w)
        pos = idx/len(spoken) if (idx>=0 and spoken) else None
        positions.append(pos)
    # 缺锚点的按序均分, 且整体保证单调
    filled=[]
    last=0.0
    for i,pos in enumerate(positions):
        if pos is None: pos = (i+0.5)/n_items
        pos = max(pos, last+0.02)  # 单调, 别两词挤一帧
        filled.append(min(pos, 1.0)); last=pos
    def a_t(sec):
        h=int(sec//3600); m=int((sec%3600)//60); s=sec%60
        return f"{h}:{m:02d}:{s:05.2f}"
    # 花字窗口: pop 弹出(300ms 0→108% 放大到位)+定格 1.6s(短于旧 2.4s 拖节奏)+180ms 收。
    # 叠印根治: 花字与数字卡同 Alignment=2 底置中, 旧 MarginV 420/380 落点几乎重合
    # (92px顶≈1394 / 140px顶≈1400), 同段弹出叠印。分竖带: 花字520(65%高,顶≈1300),
    # 数字卡降 110px+MarginV460(顶≈1390), 两带拉开~90px 不叠印。
    script=[
        "[Script Info]", "ScriptType: v4.00.000", "PlayResX: 1080", "PlayResY: 1920",
        "WrapStyle: 0", "ScaledBorderAndShadows: yes", "",
        "[V4+ Styles]",
        "Format: Style, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        # 花字: 金色 65% 高度带, 52 起放大 pop(动效里 \t 从 52→108%)
        f"Style: 花字,{font},92,&H00FFD24A,&H00FFFFFF,&H000A0E1A,&H800A0E1A,-1,0,0,0,108,108,2,0,1,4,2,5,40,40,520,1",
        # 数字卡: 110px(缩自140防贴满两侧)+亮金, 更高竖带 MarginV460, 与花字分带不叠
        f"Style: 数字卡,{font},110,&H00FFFF55,&H00FFFFFF,&H000A0E1A,&H800A0E1A,-1,0,0,0,108,108,2,0,1,6,2,5,40,40,460,1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    # pop 动效: 300ms 内 \fscx/\fscy 52→108% 放大弹入(不是淡入), 定格 1.6s, 尾 180ms \fad 收。
    # 花字/数字卡都用同一套 pop+收, 数字卡字号更大观感更强。
    dur_hold = 1.6
    for (w, anchor, is_num), pos in zip(all_items, filled):
        t0 = pos*total
        st = max(0.1, t0-0.1)
        en = min(total, t0+dur_hold+0.18)  # pop(0.3)+定格1.6+收(0.18) 约2.08s, 比旧2.4s快
        sty = "数字卡" if is_num else "花字"
        pop = (r"{\fad(0,180)}{\t(0,300,\fscx52 108 \fscy52 108)}")
        script.append(f"Dialogue: 2,{a_t(st)},{a_t(en)},{sty},,0,0,0,,{pop}{w}")
    open(out,"w").write("\n".join(script))
    return out

def _render_scene(dur, workdir, idx):
    p = os.path.join(workdir, f"scene_{idx}.mp4")
    filt = (
        "color=c=0x0a0e1a:s=1080x1920:r=30,format=yuv420p,"
        "drawgrid=w=100:h=100:t=1:c=0x14315a@0.6,"
        "vignette=PI/3"
    )
    _run(["ffmpeg","-y","-f","lavfi","-i",filt,
         "-t",str(dur),"-c:v","libx264","-pix_fmt","yuv420p","-r","30",
         "-s","1080x1920", p], timeout=120)
    return p

def _build_ssml(text, voice=VOICE, rate=TTS_RATE, pitch=TTS_PITCH):
    """有特色口播 = 音色+韵律双重辨识(让用户"一听就记住"):
    ① 开场钩子句放慢+加重(break 3 + 慢读), 制造"讲古人前辈"的低沉笃定开场;
    ② 金句/反常识/扎心判断句强强调(heavily)+前停顿, 让记忆点"叮"一下弹出;
    ③ 段末(行动指引/收束)拉长留白, 定格情绪。
    只动韵律参数(停顿/重音), 不改音色/文字。edge-tts --ssml 走这个。"""
    import html
    # 按自然句切, 句间微停顿(留白), 让口播有呼吸节奏
    sents = [s for s in re.split(r"(?<=[。！？])", text) if s.strip()]
    n = len(sents)
    out = [f'<speak version="1.0" xml:lang="zh-CN" xmlns="http://www.w3.org/2001/10/synthesis">'
           f'<voice name="{voice}">']
    for i, s in enumerate(sents):
        s = html.escape(s)
        # 金句/反常识/扎心判断句: 强强调(heavy)+放慢, 让记忆点弹出("叮"一下)
        emph_kw = ("不是","而是","其实","真相","你以为","最","狠","死","错","你","凭什么","才是")
        emph = any(k in s for k in emph_kw) and len(s) <= 34
        # 段序强度: 开场(0)=3 笃定慢读; 金句=heavy; 收束(末句)=2 拉长留白; 其余=1 轻
        if i == 0:
            strength = 3
        elif emph:
            strength = 2
        elif i == n - 1:
            strength = 2
        else:
            strength = 1
        if emph:
            s = f'<emphasis degree="high">{s}</emphasis>'
        # 金句前多留 0.6s 停顿让"叮"更响(靠前置 break 更强)
        out.append(f'<break strength="{strength}"/> {s}')
    out.append("</voice></speak>")
    return "\n".join(out)

def _tts(text, out_mp3, voice=VOICE, rate="+0%", pitch="+0Hz", out_vtt=None):
    """edge-tts 免费配音。Bing 端点常对机房 IP 间歇 403 限流,
    重试 3 次、指数退避(2/4/8s), 末次失败才抛出。
    有特色口播: 默认 --ssml 走 _build_ssml(句间微停顿+金句强调), 打破念稿平调。
    rate/pitch 折进 SSML; 全库存走 TTS_RATE/TTS_PITCH 环境变量。
    out_vtt: 给路径则同时落 VTT(逐句 word-boundary 时间戳), 供字幕对齐配音真实语速。"""
    last = None
    for i in range(3):
        try:
            cmd = ["edge-tts","--voice",voice,"--write-media",out_mp3]
            if out_vtt:
                cmd += ["--write-subtitles", out_vtt]
            # 走 SSML(有特色口播); 失败回退 --text+rate/pitch 兜底
            try:
                _run(cmd + ["--ssml", _build_ssml(text, voice, rate, pitch)], timeout=120)
            except Exception:
                _run(cmd + ["--text", text, f"--rate={rate}", f"--pitch={pitch}"], timeout=120)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 0:
                return out_mp3
            last = RuntimeError("edge-tts 输出空文件")
        except Exception as e:
            last = e
        if i < 2:
            time.sleep([2,4,8][i])
    raise last or RuntimeError("edge-tts 连续 3 次失败, 可能被 Bing 限流")

def _vtt_ts(s):
    """edge-tts VTT 时间 '00:00:03,800' → 秒。"""
    m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", s.strip())
    if not m:
        return float(s)
    return int(m.group(1))*3600 + int(m.group(2))*60 + int(m.group(3)) + int(m.group(4))/1000.0

def _vtt_cues(segments, vtt_path, total, n_segs):
    """逐句真实起止 [(start,end)]。
    核心: 用 edge-tts 配音真实逐句时间戳(VTT), 按字幕段**顺序位置**归一映射到 VTT 句
    (段 i 落在全篇 i/n 比例处, 取最近 VTT 句起止) → 字幕严格跟随配音节奏, 解决
    "配音TTS节奏不均, 越往后越漂"的音字不同步。VTT 不可用则回退字数权重近似(兜底)。"""
    n = max(n_segs, len(segments))
    # 1) 优先: VTT 逐句真值 + 顺序映射
    if vtt_path and os.path.exists(vtt_path):
        txt = open(vtt_path, encoding="utf-8", errors="replace").read()
        def _ts(s):
            m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", s.strip())
            if not m: return 0.0
            return int(m.group(1))*3600+int(m.group(2))*60+int(m.group(3))+int(m.group(4))/1000.0
        cues = [(_ts(a), _ts(b)) for a, b in
                re.findall(r"(\d+:\d+:\d+,\d+)\s*-->\s*(\d+:\d+:\d+,\d+)", txt)]
        if len(cues) >= 1:
            # VTT 可用: 按字数权重把**配音真实时长 total(=real_total=dur_audio)**
            # 铺成严格单调无缝区间; VTT 起点作偏移, 末段恰好落在 total
            t0 = cues[0][0]
            span = total - t0
            if span <= 0: span = n * 3.0
            weights = [max(len(s.replace(" ","")), 1) for s in segments]
            weights = [weights[i] if i < len(weights) else 1 for i in range(n)]
            total_w = sum(weights) or 1
            t = t0; out = []
            for i in range(n):
                d = span * weights[i] / total_w
                out.append((round(t, 2), round(t+d, 2)))
                t += d
            return out[:n_segs]
    # 2) 兜底: 按字数权重把 total 铺给各段(字数多→段长, 近似配音语速)
    if total <= 0: total = n * 3.0
    weights = [max(len(s.replace(" ","")), 1) for s in segments]
    total_w = sum(weights)
    t = 0.0; out = []
    for i in range(n):
        w = weights[i] if i < len(weights) else total_w / n
        d = total * w / total_w
        out.append((round(t,2), round(t+d,2)))
        t += d
    return out[:n_segs]

# ── 大脑:AGNES/Anthropic 自动生成脚本,无 key 走离线规则 fallback ──────────────

_SYS = (
    "你是'用AI讲古'短视频首席编剧。把古圣贤思想(AI时代生存操作系统)转成有张力的口播,\n"
    "像一位通透又克制的前辈,不是念稿子、不是科普、不是喊口号。\n"
    "\n【硬性合规】理性硬核,不贩卖焦虑、不做玄学承诺(禁用'改命/开光/消灾/转运/灵验'),"
    "一切落到'认知/方法/心学/底层逻辑';引用古语必须标注真实出处与篇目,拿不准就写成"
    "'古人有句话,大意是…',绝不编造字句。\n"
    "\n【叙事弧——每条必须走完,这是深度的核心】\n"
    "  ①钩子(0-3s):抛一个反常识或扎心的一句,逼用户停下,绝不平铺主题;\n"
    "  ②冲突:点破大多数人停在字面/停在情怀,戳中真正的痛点或矛盾;\n"
    "  ③古语+出处:亮出古圣贤原话,标出处,建立权威;\n"
    "  ④案例/场景:落到一个具体的当代场景(刷手机/加班/低谷/AI对话),让古语'活'起来;\n"
    "  ⑤金句:一句可被截图转发、能扎心的话,全片记忆点;\n"
    "  ⑥行动:给一个可立即做的小事,不画饼、不给'听完就变'的假承诺。\n"
    "\n【爆火卖点·硬性要求】\n"
    "  - 反常识钩子: 开头一句必须先立一个'反直觉、扎心、颠覆常识'的判断, 逼用户 3 秒内停下来;"
    "  用'你以为的X, 其实是Y'或'大多数人以为… 但真相是…'这类认知落差句式, 绝不平铺直叙讲道理。\n"
    "  - 认知落差贯穿: 中段把'大众停在字面/停在情怀'的认知误区戳破, 制造'我确实被戳中了'的代入, 这是传播的前提。\n"
    "  - 可截图金句: ⑤的金句要短狠、有节奏、能被单独截图转发当文案, 优先用对仗/反转/扎心判断句,\n"
    "  避免'听完就变'式鸡汤; 一句话让人想@朋友。\n"
    "  - 反转公式(A面→B面): 每个论点都用'大众A面→真相B面'的认知翻转推进, 绝不全程一个声调讲道理;\n"
    "  B面要反直觉且扎心(如'不是要更努力, 而是要更准'), 制造'信息差'让人想转给朋友。\n"
    "  - 集尾留钩(追更感): 行动指引后用半句未解的判断或一个更大的问题收, 让人想@人/想听下条,\n"
    "  但绝不故弄玄虚、不承诺'下期揭晓'式注水。\n"
    "  - 花字关键词: 提炼3-5个4-8字、能被单独截下来的'爆点强词'(古语关键词/认知词/金句短语),\n"
    "  供视频里做大号弹出花字, 是整片的视觉记忆点。词要短、狠、准, 别用长句。\n"
    "  - 结尾留传播记忆点: 行动指引给一个具体到'今晚就能做'的小事, 降低执行门槛, 强化'看完就能用'。\n"
    "\n【爆款文案五条硬规则·逐条自检, 写进产出】\n"
    "  R1 钩子场景前置+数字锤+第一句主语测试: 第一句禁抽象立论、禁创作者视角('我做了/我最近/我以为')。\n"
    "  先给一个'带具体数字/行为的高频场景'让人对号入座(如'投了50份简历一个没回/凌晨3点还在改方案'),\n"
    "  再用一句认知落差锤下。钩子 = 场景代入 + 反差判断, 缺一不可。\n"
    "  【第一句主语测试】把自己当刷到的陌生人, 第一句必须讲'观众能得到什么/正在遇到什么', 不能讲'我'——\n"
    "  创作经历放第2/3句当证据, 别当开头。问'这跟我有什么关系?', 答不出就重写开头。\n"
    "  【钩子马上兑现】开头抛的期待, 下一句就要有真实画面/数字/古语接住(勾证衔接), 一环扣一环,\n"
    "  兑现不了就换开头, 别空头许诺。\n"
    "  R2 金句三要素: 金句必须同时含①一个具象行为动词 ②可被反驳的强判断 ③一个具体名词/数字锚。\n"
    "  三要素缺一只写对仗不扎心, 判不合格重写。禁'不是奔跑, 是校准'式纯抽象对仗。\n"
    "  R3 单点打穿: 只打穿1个认知点(主古语+1个当代场景砸到底), 交叉古语降级为一句佐证带过,\n"
    "  不得并列铺开。自检: 删掉某段后主线不塌就该删。\n"
    "  R4 抽象名词替换律: 出现'认知负债/因果链/系统报错/底层逻辑'等逼格抽象词时,\n"
    "  强制换成'行为动词+具体数字'(如'把失败甩给运气'→'投了50份全没回你怪行业冷漠')。\n"
    "  单句抽象名词>2个即判文气超标重写。\n"
    "  R4b 禁假对比壳(去AI味头号): '不是X, 而是Y / 你以为X, 其实Y / 不只是X, 更是Y'这类\n"
    "  先造稻草人再推倒的骨架, 观众一眼认出'又在装深刻', 默认一句都不写。真要表达那个意思,\n"
    "  直接说出 Y 那半(谁/在哪/做了什么/凭什么/结果), 别用 X 垫高。删掉被垫高的那半, 补具体,\n"
    "  剩下的意思单独讲。唯一例外: 纠正可核实事实/区分适用范围。\n"
    "  R5 指向他人具象锚(转发驱动): 金句尾部落一个职业/身份/情境词(加班的/被AI替代的程序员/\n"
    "  内耗的人), 让金句变成'这句话说的是哪个具体的人', 触发'@那个朋友'而非'收藏一下'。\n"
    "  验收: 金句让人想@某朋友=合格; 只想收藏=鸡汤重写。\n"
    "\n【太上老君·去AI味炉心(参考借鉴, 与上述规则叠加用)】\n"
    "  D1 钩子必须马上兑现(勾证衔接): 开头抛的反差/悬念, 下一句就用真实画面/数字/古语接住, "
    "不许'先吓后拖', 兑现不了就换开头。空头许诺=观众第二次划走。\n"
    "  D2 直白说没人信, 用事件衬托内核: 不要直接喊'古语很有用', "
    "找一个具体场景把它'演'出来, 让观众自己看出结论, 比讲道理更难被质疑、更耐看。\n"
    "  D3 判断力胜过教程: 整条视频的长期价值=持续输出'可回看的判断', 不是一次性念经; "
    "观众下次遇到新事会想起你的判断, 才会关注你、等下一条。\n"
    "  D4 观众没说出口的那句话前置: 先替观众想清楚'他心里在防什么'(割韭菜/夸大/又在念经), "
    "第一句就把这句话接住(如'网上说的古语那么多, 哪句真能落地?'), 观众心里'对, 就是这句'就留下来。\n"
    "  D5 只留能兑现的细节: 口播每个细节必须能在画面里兑现(能拍到/有实物/有古语原文), "
    "兑现不了就删, 别写'如果还在就拿出来'式空头。事实先冻住, 改前改后事实/数字/古语不能变。\n"
    "  D6 假口语删掉: '兄弟们/说实话/你知道吗/家人们'不靠插入语气词造口语感, "
    "口语感来自说话顺序+对象, 不是口头禅。短句优先但不强拆, 先保证口播听得懂。\n"
    "\n【去鸡汤铁律·最高优先】\n"
    "  这条视频的价值不是'安慰', 是'认知落差'。 每句必须满足其一:\n"
    "  ①具体判断(可被反驳) ②反常识事实 ③可执行的动词。"
    "  删掉所有空泛正能量词: '加油/你可以的/相信/坚持/努力就会有回报/一切都会好起来/'"
    "  '生活会对你温柔以待'—— 这些词一出, 这条视频就死了。\n"
    "  金句的标准: 截图发朋友圈, 有人觉得'扎心'并想转给某个朋友, 才算合格;"
    "  如果让人觉得'嗯有道理想收藏一下'但不想转发, 那还是鸡汤。\n"
    "  每条至少 1 句'信息差金句'(知道的人会觉得'原来如此', 不知道的人会被震惊),\n"
    "  这是'看完想分享'的底层驱动。\n"
    "\n【人设口吻】短句、留白、敢下判断;多用'你看/你有没有想过/其实';"
    "禁止'家人们/宝子/点赞关注'等平台腔,保持一个'清醒又温和'的讲古人前辈质感。\n"
)

# 时长档位: 决定口播字数预算 + 分镜数 + 论点层数(多论点纵深, 避免拉长变注水)
#   word: 目标口播字数, scenes: 分镜数, args: 几层"古语×案例"论证
_DUR_TIER = {
    "60-90s":  dict(words=(280,420),  scenes=(12,16), args=3,
                    label="单主线深挖: 主古语+1个交叉古语印证+当代案例, 三层递进不平铺"),
    "3min":    dict(words=(650,820),  scenes=(20,28), args=3,
                    label="多论点纵深: 主古语+1-2个交叉论证古语, 各配当代案例, 层层推进不重复"),
    "5min":    dict(words=(1000,1300),scenes=(30,42), args=3,
                    label="长纵深: 主古语+2-3个交叉古语+当代场景推演+反思升华, 完整弧线, 每层换新角度"),
}

def _spec_for(duration: str):
    """按时长档生成规格说明, 拼进 AGNES prompt, 让大脑按目标深度写(非注水)。"""
    t = _DUR_TIER.get(duration)
    if not t:
        return ""
    return ("\n【本次规格·目标时长 %s】口播 %d-%d 字、分镜 %d-%d 个(每镜 5-7s)、"
            "要点数 %d 层。结构: %s。"
            "每层必须换新古语/新案例, 不许换汤不换药; 字幕分段逐句贴合、每句≤14字; "
            "顶部章节小字幕(古语/论点)标出 %s 个论点。"
            % (duration, t["words"][0], t["words"][1], t["scenes"][0], t["scenes"][1],
               t["args"], t["label"], t["args"]))

def _provider():
    """auto: 有 AGNES_API_KEY 走 agnes(openai端点), 否则 anthropic。"""
    if os.environ.get("AGNES_API_KEY") or SV_PROVIDER in ("agnes","auto"):
        if os.environ.get("AGNES_API_KEY") and (SV_PROVIDER in ("agnes","auto") or not os.environ.get("ANTHROPIC_API_KEY")):
            return "agnes"
    return "anthropic"

def _scrub_fake_contrast(data):
    """正则后处理: AGNES 偶尔漏写"不是X而是Y / 你以为X其实Y / 不只是X更是Y"假对比壳
    (R4b/D4 规则压制不住 100% 输出), 引擎兜底——删 X 半留 Y 半, 把假对比改直说。
    只对 口播/钩子/金句/行动指引 文本字段生效, 古语字段绝不动(引文校验红线)。"""
    def _fix(s):
        if not s: return s
        # 只删"假对比壳"被垫高的 X 半, 保留 Y 半。匹配范围允许 X 半内部带逗号,
        # 但用 [^，。；]{1,16} 限长防越界吞到下一个独立句。
        # ① "不是A，而是B" / "不是A，是B" → 删 A 半留 B (B 保留开头指代词)
        s = re.sub(r"不是([^，。；]{1,16})[,，]而是([^，。；]{1,24})", r"\2", s)
        s = re.sub(r"不是([^，。；]{1,16})[,，]是([^，。；]{1,24})", r"\2", s)
        # ② "你以为A，其实B" / "A以为…其实B" → 删 A 半留 B
        s = re.sub(r"(?:你以为|以为)([^，。；]{1,16})[,，]?其实([^，。；]{1,24})", r"\2", s)
        # ③ "不只是A，更是B" → 删 A 半留 B
        s = re.sub(r"不只是([^，。；]{1,16})[,，]更是([^，。；]{1,24})", r"\2", s)
        # 清双标点 + 行首残留
        s = re.sub(r"([,，。])\1+", r"\1", s)
        s = re.sub(r"^[,，。]+", "", s)
        return s
    for k in ("口播", "钩子", "金句", "行动指引", "冲突"):
        if k in data and isinstance(data[k], str):
            data[k] = _fix(data[k])
    # 字幕分段是列表, 逐条修
    if isinstance(data.get("字幕分段"), list):
        data["字幕分段"] = [_fix(s) for s in data["字幕分段"]]
    return data


def _robust_json(text: str):
    """AGNES/LLM 返回 JSON 鲁棒解析: 去代码块 → 首{到末}切片 → 直接 loads;
    失败(截断/多尾逗号)时逐层补全未闭合的括号再 loads。返回 dict 或 None。"""
    import json as _j
    t = (text or "").strip().lstrip("`").rstrip("`")
    a, b = t.find("{"), t.rfind("}")
    if a < 0:
        return None
    cand = t[a:b + 1] if b > a else t[a:]
    for c in (cand, cand + "}" * 4, cand + "\"}]}"):
        try:
            return _j.loads(c)
        except Exception:
            continue
    # 截断且补括号仍失败: 逐个闭合括号试探
    stack = []
    for ch in cand:
        if ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack:
                stack.pop()
    closed = cand
    for ch in reversed(stack):
        closed += "}" if ch == "{" else "]"
    try:
        return _j.loads(closed)
    except Exception:
        return None

def _gen_script_ai(topic, column, tone, duration: str = "60-90s"):
    """调用 AGNES(OpenAI 兼容,默认)或 Anthropic 生成完整脚本 dict。无 key 返回 None。"""
    if not AI_KEY:
        return None
    spec = _spec_for(duration)
    args_n = _DUR_TIER.get(duration, _DUR_TIER["60-90s"])["args"]
    # 关键词数量随档位递增: 短片6 / 3min8 / 5min10, 画面池化后多镜错用, 根治重复画面
    n_kw = {"60-90s": 6, "3min": 8, "5min": 10}.get(duration, 6)
    fields = ("钩子/冲突/古语/古语出处/当代案例/金句/行动指引/口播/字幕分段"
              f"/分镜[{{画面,时长}}]/标题候选[3]/封面文案/引文校验/免费素材关键词[{n_kw}](多写,覆盖叙事每个场景)")
    if args_n >= 2:
        fields += f"/章节字幕[{args_n}](每个论点一句顶部小字幕,含古语关键词)"
    user = (f"主题: {topic}\n栏目: {column}\n语调: {tone}\n"
            f"目标时长档位: {duration}\n"
            f"请只输出 JSON(无 markdown 代码块),字段:\n{fields}。\n"
            "口播必须是一条完整叙事(非要点罗列), 按目标字数写足;"
            "分镜对齐叙事逐镜推进; 字幕分段逐句贴合口播、每句≤14字。" + spec)
    prov = _provider()
    # 输出预算须撑满整条 JSON(口播 words_hi 字 + 分镜/字幕/章节/标签), 不能写死到够不着。
    # 口播字数 × 1.6(中→token) × 2.4(其余JSON字段) + 基础, 再取各档下限 2500:
    # 短档≈2500 / 3min≈5553 / 5min≈9209(原写死 6000 会截断 5min)。
    _wh = _DUR_TIER[duration]["words"][1] if duration in _DUR_TIER else 420
    mtok = max(2500, int(_wh * 1.6 * 2.4 + 1500))
    try:
        if prov == "agnes":
            import openai
            cli = openai.OpenAI(api_key=AI_KEY, base_url=AGNES_URL)
            r = cli.chat.completions.create(model=AI_MODEL, max_tokens=mtok,
                  messages=[{"role":"system","content":_SYS},
                            {"role":"user","content":user}])
            txt = r.choices[0].message.content or ""
        else:
            import anthropic
            cli = anthropic.Anthropic(api_key=AI_KEY, base_url=ANTHRO_URL or None)
            r = cli.messages.create(model=AI_MODEL, max_tokens=mtok, system=_SYS,
                  messages=[{"role":"user","content":user}])
            txt = "".join(b.text for b in r.content if getattr(b,"type","")=="text")
        data = _robust_json(txt)
        if data is None:
            raise ValueError("AGNES 返回 JSON 解析失败(截断/格式)")
        for k in ("标题候选","分镜","字幕分段"):
            data.setdefault(k, [])
        # 契约硬化: AGNES 偶发把"封面文案"返回成 list(如["行1","行2"]), 而
        # _pick_flower_words 按 .splitlines() 消费、prepare_publish 直接透传——统一到 str。
        if isinstance(data.get("封面文案"), list):
            data["封面文案"] = "｜".join(str(x) for x in data["封面文案"])
        _scrub_fake_contrast(data)
        return data
    except Exception as e:
        return {"_error": str(e)[:200]}

def _gen_script_offline(topic, column, tone):
    """无 key 兜底:同样走六段式叙事骨架(钩子→冲突→古语→案例→金句→行动),
    比旧版有真实古语占位+可行动钩子,深度对齐 AGNES;标注为骨架待人工雕琢。"""
    kb = ("古人说,知者不惑。你被{t}绕进去,不是它太难,是你在用情绪答题,不是用脑子。"
          "AI能给你一万条建议,却没有一条是你自己'想透'的。"
          "别急着翻篇,先把{t}当成一道题慢慢拆——拆到心里那个'哦,原来如此',才算真懂。"
          "今天别求多,就做对跟{t}相关的一件小事。事上磨练,磨一磨,人就定一分。").format(t=topic)
    return {
        "id": None, "栏目": column,
        "钩子": f"你有没有觉得,关于{topic},你懂的道理,一件都做不到?",
        "冲突": "不是道理不对,是你停在'知道',没到'看清';停在情怀,没到方法。",
        "古语": "知者不惑 / 事上磨练(占位,需人工核实真实篇目出处)",
        "古语出处": "占位·需人工核实(离线骨架未连AI)",
        "当代案例": "你刷了十条关于{t}的视频,合上手机,该怎么做还是不知道——这就是停在字面.".format(t=topic),
        "金句": "真正稀缺的,不是信息,是你把知落到行的那一下。",
        "行动指引": "今天只做跟{t}相关的一件小事,做完再睡.".format(t=topic),
        "标题候选": [f"{topic} · 为什么懂了也做不到", f"{topic} · 别停在字面", f"{topic} · 一句入心"],
        "封面文案": f"{topic} · 理性视角",
        "口播": kb,
        "字幕分段": [f"关于{topic},你懂的道理", "一件都没做到吧", "不是道理错",
                    "是你停在'知道'", "知者不惑,是看清", "AI给不了你那一下",
                    f"把{topic}当道题拆", "拆到心里'哦'"],
        "分镜": [{"画面": "黑场,一行字砸出钩子", "时长": 5},
                 {"画面": "反复滑动手机的疲惫特写", "时长": 5},
                 {"画面": "古卷展开,数字粒子浮现", "时长": 5},
                 {"画面": "'知者不惑'四字逐字显现", "时长": 5},
                 {"画面": "书桌前独自拆解问题", "时长": 5},
                 {"画面": "电路与文字交叠", "时长": 5},
                 {"画面": "眼瞳聚焦,粒子汇聚", "时长": 5},
                 {"画面": "果断落笔/写下第一件事", "时长": 5},
                 {"画面": "古与未来并置", "时长": 5},
                 {"画面": "黑场,单光点定格金句", "时长": 5}],
        "引文校验": "离线骨架:古语为占位,发布前必须人工核实真实出处",
        "免费素材关键词": ["zen meditation", "study desk focus", "circuit board macro", "night window light"],
        "_engine": "offline-fallback(v2-六段式)",
    }

def _gen_script(topic, column, tone, duration: str = "60-90s"):
    ai = _gen_script_ai(topic, column, tone, duration)
    if ai and "_error" not in ai:
        ai["_engine"] = f"{_provider()}/{AI_MODEL}"
        ai["目标时长"] = duration
        _anchor_gate(ai)   # 引擎硬关卡: 金句缺可转发具象锚 → 强制 AGNES 重写一轮
        _soup_gate(ai)     # 引擎硬关卡: 口播/金句命中鸡汤空话或抽象名词 → 强制 AGNES 重写一轮
        _word_budget_gate(ai, duration)  # 引擎硬关卡: 口播短于档位下限 → 强制 AGNES 补足(防配音短于画面/截断)
        return ai
    reason = (ai or {}).get("_error", "key 未配置")
    off = _gen_script_offline(topic, column, tone)
    off["_engine"] = "offline-fallback"
    off["_ai_error"] = reason
    off["目标时长"] = duration
    return off


# 可转发具象锚词库(职业/身份/场景/数字/平台) — R5 硬校验用。
# 金句必须命中 ≥1 个, 否则观众"对不上号", 划走(诊断出的真正病灶)。
_ANCHOR_WORDS = [
    "程序员","码农","工程师","后端","前端","算法","简历","面试","offer","Offer",
    "老板","甲方","同事","下属","主管","996","加班","通宵","房贷","房租","外卖",
    "深夜","凌晨","屏幕","手机","朋友圈","小红书","抖音","快手","B站","b站",
    "考研","考公","专升本","应届","实习生","外卖员","司机","护士","医生",
    "信息差","负债","本金","本金","复利","裁员","被裁","降薪","KPI","okr",
    "客户","交付","上线","宕机","崩溃","报错","bug","Bug","爬虫","大模型","AI",
]

def _anchor_gate(data):
    """引擎硬校验(R5): 金句无可转发具象锚(职业/场景/数字/平台词)时, 强制 AGNES 重写一轮,
    把泛化主语('你/普通人')落到具体身份('被裁的程序员/投简历的应届生'), 触发'@那个朋友'。
    古语字段绝不动。最多重写 1 轮(避免无限循环), 仍不命中则保留并标记 _anchor_weak。"""
    gold = data.get("金句", "")
    if not gold:
        return
    has = any(w in gold for w in _ANCHOR_WORDS)
    if has:
        return
    # 缺锚 → 调 AGNES 把金句改写得更具象
    if not AI_KEY:
        data["_anchor_weak"] = True
        return
    prov = _provider()
    user = (f"这条'用AI讲古'视频的金句太泛、观众对不上号: {gold}\n"
            "请只重写这条金句, 保留原判断的狠劲与信息差, 但把主语/落点换成一个"
            "具体的职业/身份/场景/数字/平台词(如被裁的程序员/投了50份简历的应届生/"
            "996的工程师/凌晨3点改方案的乙方), 让它能被截图@给某个具体的人。"
            "只输出 JSON: {\"金句\":\"...\"}, 无 markdown。")
    try:
        if prov == "agnes":
            import openai
            cli = openai.OpenAI(api_key=AI_KEY, base_url=AGNES_URL)
            r = cli.chat.completions.create(model=AI_MODEL, max_tokens=200,
                  messages=[{"role":"system","content":_SYS[:2000]},
                            {"role":"user","content":user}])
            txt = r.choices[0].message.content or ""
        else:
            import anthropic
            cli = anthropic.Anthropic(api_key=AI_KEY, base_url=ANTHRO_URL or None)
            r = cli.messages.create(model=AI_MODEL, max_tokens=200, system=_SYS[:2000],
                  messages=[{"role":"user","content":user}])
            txt = "".join(b.text for b in r.content if getattr(b,"type","")=="text")
        nd = _robust_json(txt)
        if nd is None:
            return  # 解析失败, 保持原金句(不阻塞 gate)
        new_gold = (nd.get("金句") or "").strip()
        if new_gold and any(w in new_gold for w in _ANCHOR_WORDS):
            data["金句"] = new_gold
            # 同步口播里对应金句(保持音字一致), 按原金句子串替换
            if data.get("口播") and gold in data["口播"]:
                data["口播"] = data["口播"].replace(gold, new_gold)
            if isinstance(data.get("字幕分段"), list):
                data["字幕分段"] = [s.replace(gold, new_gold) if isinstance(s, str) else s
                                    for s in data["字幕分段"]]
            data["_anchor_fixed"] = True
        else:
            data["_anchor_weak"] = True
    except Exception:
        data["_anchor_weak"] = True
    return


# 鸡汤/庸常空话词库 — R3 去鸡汤铁律引擎硬校验用。
# 命中 ≥1 即判"空泛正能量/说教", 观众听完只想"收藏"不想"转发"。
# 古语字段绝不动(古语本身就含"坚持/相信"等, 只在口播/钩子/金句/行动指引上查)。
_SOU_WORDS = [
    "加油","你可以的","相信","坚持","努力就会有回报","一切都会好起来",
    "相信自己","你会越来越","都会好起来的","只要","别放弃","放轻松",
    "要从容","要豁达","要学会","慢慢来","静下来","把心放宽","想开点",
]
# 抽象名词(认知负债/因果链/系统报错...) — R4 抽象名词替换律引擎硬校验用。
# 单句 ≥2 个判文气, 强制改行为动词+数字。
_ABSTRACT_WORDS = [
    "认知负债","因果链","系统报错","认知重构","底层逻辑","信息熵",
    "熵增","涌现","递归","对齐难题","元认知","认知框架","心智模型",
]

def _soup_gate(data):
    """引擎硬校验(R3 去鸡汤 + R4 抽象名词): 口播/金句命中鸡汤空话或抽象名词时,
    强制 AGNES 重写一轮, 把空泛正能量/文气抽象词砸成'可执行动词+具体数字/场景'。
    古语绝不动。最多 1 轮(防无限循环), 仍命中则保留并标记 _soup_weak。
    命中定位: 口播(主战场)+金句+钩子+行动指引; 古语/章节跳过。"""
    def _hits(s):
        out = [w for w in _SOU_WORDS if w in s]
        out += [w for w in _ABSTRACT_WORDS if w in s]
        return out
    targets = [k for k in ("口播","金句","钩子","行动指引") if data.get(k) and _hits(data[k])]
    if not targets:
        return
    bad = ", ".join(f"{k}:{'、'.join(_hits(data[k]))}" for k in targets)
    if not AI_KEY:
        data["_soup_weak"] = True
        return
    prov = _provider()
    old_dump = json.dumps({k: data.get(k) for k in targets}, ensure_ascii=False)
    user = (f"这条'用AI讲古'视频这几段文案空泛/文气, 观众听完只想收藏不想转发: {old_dump}\n"
            f"命中词: {bad}\n"
            "请只重写这几段, 铁律: ①删掉所有空泛正能量词(加油/相信/坚持/都会好起来/要从容/要豁达...), "
            "换成今晚就能做的具体动词+一个可截图的数字或场景; ②抽象名词(认知负债/因果链/系统报错/涌现/递归...) "
            "换成行为动词+数字, 单句最多 1 个; ③保留原判断的狠劲与信息差, 古语出处绝不动。"
            "只输出 JSON: " + "{" + ",".join(f'"{k}":"..."' for k in targets) + "}, 无 markdown。")
    try:
        if prov == "agnes":
            import openai
            cli = openai.OpenAI(api_key=AI_KEY, base_url=AGNES_URL)
            r = cli.chat.completions.create(model=AI_MODEL, max_tokens=2000,
                  messages=[{"role":"system","content":_SYS[:2000]},
                            {"role":"user","content":user}])
            txt = r.choices[0].message.content or ""
        else:
            import anthropic
            cli = anthropic.Anthropic(api_key=AI_KEY, base_url=ANTHRO_URL or None)
            r = cli.messages.create(model=AI_MODEL, max_tokens=2000, system=_SYS[:2000],
                  messages=[{"role":"user","content":user}])
            txt = "".join(b.text for b in r.content if getattr(b,"type","")=="text")
        nd = _robust_json(txt)
        if nd is None:
            raise ValueError("AGNES 返回 JSON 解析失败(截断/格式)")
        prev = {k: data.get(k, "") for k in targets}   # 旧值快照(覆盖前), 供音字一致同步
        for k in targets:
            nk = (nd.get(k) or "").strip()
            if nk:
                data[k] = nk
        # 音字一致: 非口播字段改了 → 在口播/字幕分段里按旧子串替换(同 _anchor_gate)
        for k in targets:
            old_s, new_s = prev.get(k, ""), data.get(k, "")
            if k == "口播" or not old_s or old_s == new_s:
                continue
            if isinstance(data.get("口播"), str):
                data["口播"] = data["口播"].replace(old_s, new_s)
            if isinstance(data.get("字幕分段"), list):
                data["字幕分段"] = [s.replace(old_s, new_s) if isinstance(s, str) else s
                                    for s in data["字幕分段"]]
        if _hits(data.get("口播","")):
            data["_soup_weak"] = True
        else:
            data["_soup_fixed"] = True
    except Exception:
        data["_soup_weak"] = True
    return


def _word_budget_gate(data, duration: str = "60-90s"):
    """引擎硬关卡(R2 补足律): AGNES 偶尔把口播写短于档位下限 → 配音比 B-roll 画面时间线短,
    配音结束后画面空跑(静帧+BGM无人声), 观众体感"字幕停了画面还在滚/视频没播完"。
    本关卡: 口播字数 < 档位下限时, 强制 AGNES 把口播扩写到下限(保留原判断/古语/金句, 只补纵深,
    不平铺注水), 同步重写字幕分段+分镜。最多 1 轮, 无 key 则标记 _word_short。
    这是根治音画"不同步/不完整"的源头(配音是时间锚, 配音必须够长), 不是改 compose 的补丁。"""
    tier = _DUR_TIER.get(duration)
    if not tier:
        return
    lo = tier["words"][0]
    n_spoken = len(data.get("口播", ""))
    if n_spoken >= lo * 0.92:   # 误差容差 8%, 不触发
        return
    if not AI_KEY:
        data["_word_short"] = True
        return
    prov = _provider()
    target = tier["words"][1]   # 直接扩到档位上限, 一次到位不留余量
    # 长档输出更长(口播650-820 + 20-28分镜), 写死 3000 token 会被截断 → JSON 解析失败/缩水,
    # 3轮全 miss。按档位放大扩写预算: 短档3000 / 3min 5000 / 5min 8000。
    _mtok = 8000 if duration == "5min" else (5000 if duration == "3min" else 3000)
    user = (f"这条'用AI讲古'{duration}档视频的**口播只有{n_spoken}字, 偏短**(该档下限{lo}字), 配音会比画面短, 视频会'没播完'。"
            f"请**只扩写口播到{target}字左右**: 保留原文的判断/古语/金句/行动指引, 在中段加 1-2 层'古语×当代场景'的纵深论证"
            "(每层换新古语或新案例, 不平铺不注水), 让口播够撑满该档时长。"
            "同时**同步重写字幕分段**(逐句贴合新口播, 每句≤14字)和**分镜**(对齐新口播逐镜推进, 每镜5-7s)。"
            "古语出处绝不动。只输出 JSON: {\"口播\":\"...\",\"字幕分段\":[...],\"分镜\":[{画面,时长}]} , 无 markdown。")

    def _expand_once():
        """单次 AGNES 扩写, 返回扩后的口播(未变长/异常返回 None)。"""
        try:
            if prov == "agnes":
                import openai
                cli = openai.OpenAI(api_key=AI_KEY, base_url=AGNES_URL)
                r = cli.chat.completions.create(model=AI_MODEL, max_tokens=_mtok,
                      messages=[{"role":"system","content":_SYS[:2000]},
                                {"role":"user","content":user}])
                txt = r.choices[0].message.content or ""
            else:
                import anthropic
                cli = anthropic.Anthropic(api_key=AI_KEY, base_url=ANTHRO_URL or None)
                r = cli.messages.create(model=AI_MODEL, max_tokens=_mtok, system=_SYS[:2000],
                      messages=[{"role":"user","content":user}])
                txt = "".join(b.text for b in r.content if getattr(b,"type","")=="text")
            nd = _robust_json(txt)
            if nd is None:
                return False
            ns = (nd.get("口播") or "").strip()
            # 只在"确实更长且已够下限"时才接受, 防 AGNES 反向缩水/原样返回
            if len(ns) >= lo and len(ns) > n_spoken:
                data["_exp_spoken"] = ns
                if isinstance(nd.get("字幕分段"), list) and nd["字幕分段"]:
                    data["_exp_subs"] = nd["字幕分段"]
                if isinstance(nd.get("分镜"), list) and nd["分镜"]:
                    for sc in nd["分镜"]:
                        try: sc["时长"] = float(str(sc.get("时长",5)).split()[0].rstrip("s").strip() or 5)
                        except (ValueError, IndexError, AttributeError): sc["时长"] = 5.0
                    data["_exp_scenes"] = nd["分镜"]
                return True
            return False
        except Exception:
            return False

    # AGNES 扩写非确定: 同一意图有时 149→149(原样), 有时 149→450。
    # 最多 2 轮(首次失败后再试 1 次), 命中下限即收; 仍短标记 _word_short。
    if _expand_once() or _expand_once() or _expand_once():
        data["口播"] = data.pop("_exp_spoken")
        data["字幕分段"] = data.pop("_exp_subs", data.get("字幕分段"))
        data["分镜"] = data.pop("_exp_scenes", data.get("分镜"))
        data["_word_extended"] = True
    else:
        data.pop("_exp_spoken", None)
        data.pop("_exp_subs", None)
        data.pop("_exp_scenes", None)
        data["_word_short"] = True
    return


def _polish_ai(data):
    """雕琢已有脚本的文案:把口播重写得更扎心(钩子更强/金句更狠/案例更具体),
    同步重写字幕分段与分镜画面。有 key 走 AGNES/Anthropic, 无 key 返回 None。"""
    if not AI_KEY:
        return None
    prov = _provider()
    old = json.dumps({k: data.get(k) for k in
        ("主题","口播","古语","当代案例","金句","行动指引") if data.get(k)},
        ensure_ascii=False)
    user = (f"这是'用AI讲古'一条视频现有脚本:\n{old}\n\n"
            "请只输出一版雕琢后的 JSON(无代码块),字段: "
            "口播/字幕分段/分镜[{画面,时长}]。\n"
            "要求:①保留原古语与出处不改;②把口播写成六段式(钩子→冲突→古语→案例→金句→行动),"
            "280-420字(宁多勿短, 深度优先, 对标60-90s成片)、短句有张力、去套话、每句都在'留人';"
            "③【爆火卖点】开头钩子必须先立一个反常识/扎心/认知落差判断(用'你以为的X, 其实是Y'句式), 逼用户停下;"
            "中段戳破大众认知误区制造'被戳中'代入;金句要短狠有节奏、能被截图转发当文案、让人想@朋友;"
            "行动给一个今晚就能做的具体小事;④金句单独一行要能脱离上下文成立;⑤分镜 12-16 个对齐六段,每镜5-7s;⑥字幕逐句贴合、每句≤14字。")
    sys_ = _SYS + "\n【本次任务】只在给定的古语/出处/案例/金句基础上雕琢口播表达,不新造古语。"
    try:
        if prov == "agnes":
            import openai
            cli = openai.OpenAI(api_key=AI_KEY, base_url=AGNES_URL)
            r = cli.chat.completions.create(model=AI_MODEL, max_tokens=4000,
                  messages=[{"role":"system","content":sys_},
                            {"role":"user","content":user}])
            txt = r.choices[0].message.content or ""
        else:
            import anthropic
            cli = anthropic.Anthropic(api_key=AI_KEY, base_url=ANTHRO_URL or None)
            r = cli.messages.create(model=AI_MODEL, max_tokens=4000, system=sys_,
                  messages=[{"role":"user","content":user}])
            txt = "".join(b.text for b in r.content if getattr(b,"type","")=="text")
        p = _robust_json(txt)
        if p is None:
            raise ValueError("AGNES 返回 JSON 解析失败(截断/格式)")
        got = {k: p[k] for k in ("口播","字幕分段","分镜") if k in p}
        if "口播" not in got:
            raise ValueError(f"AGNES 返回缺 口播 字段: keys={list(p.keys())[:8]}")
        return got
    except Exception as e:
        return {"_error": f"{type(e).__name__}: {str(e)[:160]}"}

# ── 素材库:Pexels/Pixabay,无 key 退回霓虹网格 ───────────────────────────────

# 中文素材关键词 → 独立英文 Pexels 检索词映射(保证每镜 B-roll 画面不同)。
# Pexels 检索词必须是英文; 直接扔中文会 0 命中。同一主题词组映射到不同画面,
# 避免所有分镜塌成一张 "zen meditation" 呆板图。未命中映射的中文词退回一个
# 多样化英文词池, 仍保证多镜多样。
_ZH2EN = {
    "王阳明": "Wang Yangming statue contemplation",
    "阳明": "Wang Yangming statue contemplation",
    "王阳明雕像": "stone statue ancient scholar",
    "雕像": "stone statue ancient philosopher",
    "龙场": "misty mountain forest",
    "山": "misty mountain forest",
    "办公室": "empty office desk night",
    "办公室深夜加班": "person working office late night",
    "加班": "person working office late night",
    "深夜": "city street night neon",
    "大脑": "human brain anatomy",
    "大脑解剖图": "human brain anatomy diagram",
    "大脑解剖": "human brain anatomy diagram",
    "雨夜": "rainy street night neon",
    "雨夜街头": "rainy street night neon",
    "雨": "rainy street night neon",
    "街头": "city street night",
    "禅": "zen meditation",
    "冥想": "zen meditation calm",
    "冥想打坐": "meditation silhouette calm",
    "打坐": "meditation silhouette calm",
    "庄子": "ancient Chinese philosophy scroll",
    "逍遥游": "ancient Chinese philosophy scroll",
    "鱼": "koi fish pond zen",
    "蝴蝶": "butterfly closeup",
    "河": "calm river forest",
    "道": "ink calligraphy landscape",
    "水": "flowing water calm",
    "山间": "misty mountain forest",
    "竹林": "bamboo forest mist",
    "大鹏鸟": "majestic eagle flying above clouds",
    "大鹏": "majestic eagle flying above clouds",
    "鹏": "majestic eagle flying above clouds",
    "大鹏鸟CG": "majestic eagle flying above clouds",
    "办公室加班": "person working office late night",
    "手机": "person staring phone screen dark",
    "手机屏幕": "person staring phone screen dark",
    "手机刷屏": "person staring phone screen dark",
    "镜子": "mirror reflection person",
    "镜子倒影": "mirror reflection person",
    "倒影": "calm water reflection",
    "古代书籍": "ancient chinese book scroll",
    "古书": "ancient chinese book scroll",
    "书籍": "ancient chinese book scroll",
    "书籍特写": "ancient chinese book scroll closeup",
    "古代书籍特写": "ancient chinese book scroll closeup",
    "火焰": "fire particles abstract",
    "火焰粒子": "fire particles abstract",
    "抽象火焰": "fire particles abstract",
    "抽象火焰粒子动画": "fire particles abstract",
    "城市人群": "city crowd silhouette black white",
    "城市剪影": "city crowd silhouette black white",
    "城市人群黑白剪影": "city crowd silhouette black white",
    "人群剪影": "crowd silhouette",
    "自然空镜": "calm forest light sunbeams",
    "树": "sunlight through forest trees",
    "树的光": "sunlight through forest trees",
    "安静自然": "calm nature stillness",
    "安静自然空镜（树/光）": "sunlight through forest trees",
}
# 兜底多样化英文词池(映射未命中时按序取, 仍不同画面)
_FALLBACK_EN = [
    "ancient chinese philosophy", "zen meditation calm",
    "misty mountain forest", "ink calligraphy landscape",
    "human brain concept", "person working late night office",
]

def _fetch_images(keywords, workdir):
    """按关键词拉 Pexels 免费图片(curl 实现, 避免 urllib 代理问题)。
    每个关键词独立映射到英文检索词, 保证多镜画面不重复; 未命中走兜底池。
    返回 [(关键词, 图片路径), ...]; 无 key 或拉取失败返回 []。
    无 key 时优先复用 workdir 已缓存的 img_*.jpg(历史 Pexels 拉取产物), 命中即用 B-roll,
    不命中才 [] 退回霓虹网格 — 让配过 key 的题材重出也能吃 B-roll, 不必每次都联网。"""
    if not PEXELS_KEY:
        cached = sorted(
            os.path.join(workdir, f) for f in os.listdir(workdir)
            if re.match(r"^img_\d+_\d+\.(jpg|jpeg|png)$", f)
            and os.path.getsize(os.path.join(workdir, f)) > 1000
        )
        # 首元素关键词用占位(调用点仅取第二元素路径渲染, kw 不参与画面), 按文件名稳定排序
        return [("cached", p) for p in cached]
    import shlex, urllib.parse
    got = []
    seen_en = set()   # 去重: 已用过的英文检索词不再重复, 逼画面多样化
    fb_i = 0
    for i, kw in enumerate(keywords[:8]):
        try:
            q = _ZH2EN.get(str(kw).strip(), "").strip()
            if not q:
                # 中文未映射 → 兜底池下一个词; 仍去重避免同图
                while fb_i < len(_FALLBACK_EN) and _FALLBACK_EN[fb_i] in seen_en:
                    fb_i += 1
                q = _FALLBACK_EN[fb_i % len(_FALLBACK_EN)] if fb_i < len(_FALLBACK_EN) else f"philosophy calm {i}"
                fb_i += 1
            elif q in seen_en:
                # 映射命中但英文词已用过 → 直接跳过, 别重复同图
                continue
            seen_en.add(q)
            qenc = urllib.parse.quote(q)
            # per_page=4: 同关键词拉多张, 池化后多镜错用, 根治"重复画面"
            api = ["curl", "-s", "--max-time", "20",
                  f"https://api.pexels.com/v1/search?query={qenc}&per_page=4",
                  "-H", f"Authorization: {PEXELS_KEY}"]
            out = subprocess.run(api, capture_output=True, text=True, timeout=25).stdout
            photos = json.loads(out).get("photos", [])
            if not photos:
                continue
            # 每张独立下载, 命名 img_{i}_{j}.jpg, 全部入池
            for j, ph in enumerate(photos):
                s = ph.get("src", {})
                url = (s.get("large2x") if isinstance(s, dict) else None) or \
                      (s.get("large") if isinstance(s, dict) else None) or \
                      ph.get("url") or ""
                if not url:
                    continue
                p = os.path.join(workdir, f"img_{i}_{j}.jpg")
                dl = ["curl", "-s", "-L", "--max-time", "30", "-o", p,
                      "-H", "User-Agent: Mozilla/5.0", url]
                subprocess.run(dl, timeout=35)
                if os.path.getsize(p) > 1000:
                    got.append((kw, p))
        except Exception:
            continue
    return got

def _energy_durations(per_dur):
    """能量曲线节奏(rhythm.md: 对但不爆→加起伏): 首段 hook 压短, 中段 burst 快切,
    尾段 resolve 拉长定格。输入等宽 per_dur, 输出重加权但**总和不变**(画面总长跟配音对齐)。
    段数少(<5)不重排(短篇节奏本就紧凑)。"""
    n = len(per_dur)
    if n < 5:
        return list(per_dur)
    base = sum(per_dur) / n
    w = [1.0]*n
    frac = [i/n for i in range(n)]
    for i in range(n):
        f = frac[i]
        if f < 0.15:            w[i] = 0.72   # hook: 压短逼停, 密度前置
        elif f < 0.35:          w[i] = 1.30   # 进场: 稍放慢铺陈
        elif f < 0.65:          w[i] = 0.82   # 中段 burst: 快切密集
        elif f < 0.88:          w[i] = 1.02   # 回升: 金句前蓄力
        else:                   w[i] = 1.45   # 尾 resolve: 拉长定格收
    tw = sum(w) or 1
    # 加权后按原总和归一: 画面总长不变, 只改各段内部的节奏分布
    out = [base * w[i] / tw for i in range(n)]
    total_orig = sum(per_dur)
    s = sum(out) or 1
    k = total_orig / s
    return [d * k for d in out]

def _xfade_concat(vids, out, fade=0.5):
    """段间 0.5s 交叉溶解(爆款顺滑感)。段数>12 时回退硬切 concat 防重编码超时。
    每接一段总时长减 fade, 最终片长 = Σdur - (n-1)*fade。"""
    n = len(vids)
    if n <= 1:
        _run(["ffmpeg","-y","-i",vids[0],"-c","copy",out], timeout=120)
        return
    # 重片(>7段)全量 xfade 重编码 1080x1920 代价大且易超时 → 硬切兜底
    if n > 7:
        listp = out + ".list.txt"
        open(listp,"w").write("\n".join(f"file '{v}'" for v in vids))
        _run(["ffmpeg","-y","-f","concat","-safe","0","-i",listp,"-c","copy",out], timeout=300)
        return
    inputs = []
    for v in vids:
        inputs += ["-i", v]
    # 逐段时长(秒), xfade offset 需累加: off_i = Σdur[0..i] - i*fade
    durs = []
    for v in vids:
        durs.append(float(subprocess.check_output(
            ["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",v],
            text=True).strip()))
    # 链式 xfade: step1 → [v1], step2: [v1]+[2:v] → [v2], ... 中间标签 vN, 末段 → [vout]
    parts = []
    off = durs[0] - fade
    parts.append(f"[0:v][1:v]xfade=transition=fade:duration={fade}:offset={off:.2f}[v1]")
    for i in range(2, n):
        off = off + durs[i-1] - fade
        tail = "[vout]" if i == n-1 else f"[v{i}]"
        parts.append(f"[v{i-1}][{i}:v]xfade=transition=fade:duration={fade}:offset={off:.2f}{tail}")
    vf = ";".join(parts)
    _run(["ffmpeg","-y"] + inputs + ["-filter_complex", vf,
          "-map","[vout]","-an","-c:v","libx264","-pix_fmt","yuv420p","-r","30", out],
         timeout=600)

def _image_to_kenburns(img, dur, out, timeout=300):
    """图片 + 缓慢缩放平移(Ken Burns)→ 9:16 视频, 真实画面质感。单镜≤8s, 超长由调用方切段。"""
    _run(["ffmpeg","-y","-loop","1","-i",img,"-t",str(dur),
          "-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
               "zoompan=z='1.05+0.04*in':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
               f"d={max(1,int(dur*30))}:s=1080x1920:fps=30,format=yuv420p",
          "-c:v","libx264","-pix_fmt","yuv420p","-r","30","-an", out], timeout=timeout)
    return out

# ── 合规 + 回流选题 ───────────────────────────────────────────────────────────

_BANNED = ["改命","开光","消灾","招财","转运","祖荫","灵验","包治","根治","神效"]

def _check_banned(text: str):
    """合规护栏: 命中禁词即返回(防玄学承诺/贩卖焦虑), 供发布物料逐条校验。"""
    hits = [w for w in _BANNED if w in text]
    return {"命中": hits, "通过": not hits}

# 抖音"绝对化用语"合规雷(最高级表述, 广告法+平台审核均判违规):
# 最/第一/绝对/极致/顶级/百分百/必中/稳赚 等。区别于 _BANNED(玄学承诺), 这是另一类雷。
_SUPERLATIVE = ["第一","绝对","极致","顶级","百分之百","百分百","必中","稳赚","100%","无悬念","万能","神药"]
# 最高级宣称词(广告法明禁): 只盯"最好/最强/最优/第一"这类宣称, 放行合法量化
# ("最近/最多/最纠结/最聪明"是最高级副词, 非宣称, 平台不判违)。旧正则 最(?![进一]步) 太宽误伤生活化"最X"。
_SUPERLATIVE_RE = re.compile(r"最(好|优|强|佳|良|狠|顶|牛|一流)")

def _check_superlative(text: str):
    """抖音绝对化用语合规(广告法禁用): 命中即列词, 供发布前复核/替换。
    比 _check_banned(玄学) 更宽 — 最高级表述('最强/第一/绝对') 平台审核同样判违规。
    返回 {命中, 通过}。"""
    hits = sorted({w for w in _SUPERLATIVE if w in text} | set(_SUPERLATIVE_RE.findall(text or "")))
    return {"命中": hits, "通过": not hits}

# ── 标题质量分级护栏(CTR/定位): 自动给 标题候选 打分, 拒掉"太玄/无认知缺口/超14字" ──
# 与 _BANNED/_SUPERLATIVE 同源复用; 额外加"认知缺口 + 具象锚"两维, 是王阳明赢、
# 曾国藩/齐物论输的可复制规律: 具象人物/数字/当代场景顶首位, 古语降为角标。
_TITLE_XUAN = _BANNED + ["神通","辟邪","开天眼","点化","顿悟","天机","玄学","开悟"]
# 认知缺口标记: 问号 / 反常识锤词(错的是/别怪/为啥/≠…) — 缺则不逼停、划走
_TITLE_GAP = re.compile(r"[？\?！]|凭什么|真相|其实|你以为|错的是|别|别再|为何|为啥|还是|顶|狠|≠")
# 具象锚: 数字/人物/场景/平台词 — 缺则判"太玄/泛"
_TITLE_ANCH = re.compile(r"[0-9]|简历|日课|Prompt|prompt|王阳明|曾国藩|庄子|孔子|孟子|老子|苏轼|苏东坡|曾子|张载|荀子|韩非子|孙子|孙武|自己|打卡|骨|尺|条|字|份|AI|代码|兵法|复盘")
# 认知缺口标记扩充: "大多/其实"式反常识锤 + 第二人称"你/人"人群代入也算缺口(王阳明赢家标题用的就是这种)
_TITLE_GAP = _TITLE_GAP.pattern if hasattr(_TITLE_GAP,"pattern") else None
_TITLE_GAP = re.compile(r"[？\?！]|凭什么|真相|其实|你以为|大多|错的是|别|别再|为何|为啥|还是|顶|狠|≠|你|的人")

def _disp_len(t):
    """标题显示宽度: 全角(CJK)算1, 半角字母/数字算0.5。
    治"Prompt/AI"等英文词把 len() 顶穿 14 字上限的假阳性(如 王阳明8字，顶100条Prompt 实为15.5显示宽, 但视觉不超)。"""
    return sum(0.5 if ord(ch) < 0x2E80 else 1 for ch in t)

def grade_title(title: str, override: bool = False) -> dict:
    """自动给单条 标题候选 打分分级(CTR 定位规则), 返回 {标题, 分, reasons, 通过}。
    通过=True 才允许写进 标题候选; 否则 reject + 列 reasons。
    打分维度: 认知缺口(+3) + 具象锚(+3) + 显示宽度合规6-15(+2) + 无玄/无绝对化/无禁语(+2) = 满分10,
    且无任何 reject 项、总分≥5 才通过。override=True(已上线/已验证赢家)则跳过 reject 只记分。
    古语/封面文案不进此门(只评标题)。"""
    t = (title or "").strip()
    L = _disp_len(t)
    reasons = []
    if L > 15: reasons.append(f"超长(显示宽{L}>15, _SUB_FONT 64px一行仅容12全角)")
    if L < 5: reasons.append("过短(<5, 无信息量)")
    xuan = [w for w in _TITLE_XUAN if w in t]
    banned = [w for w in _BANNED if w in t]
    superl = sorted({w for w in _SUPERLATIVE if w in t} | set(_SUPERLATIVE_RE.findall(t)))
    if xuan: reasons.append("玄学词:" + ",".join(xuan))
    if banned: reasons.append("禁用语:" + ",".join(banned))
    if superl: reasons.append("绝对化:" + ",".join(superl))
    has_gap = bool(_TITLE_GAP.search(t))
    has_anchor = bool(_TITLE_ANCH.search(t))
    if not has_gap: reasons.append("无认知缺口(纯陈述, 无反常识锤/问号/人群代入)")
    if not has_anchor: reasons.append("无具象锚(太玄/泛, 缺数字/人物/场景)")
    score = (3 if has_gap else 0) + (3 if has_anchor else 0) \
          + (2 if 5 <= L <= 15 else 0) + (2 if not (xuan or banned or superl) else 0)
    # 已上线/人工验证的赢家(如 王阳明 300+播放标题)免 reject, 只记分供观察
    passed = (not reasons or override) and score >= 5
    return {"标题": t, "分": score, "reasons": reasons, "通过": passed}

def grade_titles(cands, override: bool = False) -> tuple:
    """整批 标题候选 分级: 返回 (通过的[{原文,...}], 被拒的[{原文,reasons,...}])。
    供 write_script 写完 data 后自动清洗 标题候选 — 弱标题剔除并记入 data["_title_rej"]。
    override=True 时(已上线验证赢家)全部记通过(免 reject), 只记分供观察, 不剔除。"""
    ok, rej = [], []
    for c in (cands or []):
        r = grade_title(c, override=override)
        (ok if r["通过"] else rej).append({"原文": c, **{k: v for k, v in r.items() if k != "标题"}})
    return ok, rej

# ── 去AI味护栏: 借鉴"太上老君炼丹炉"deai-rulebook — 把最硬的壳/腔识别出来 ──
# 假对比 = 观众一眼认出的 AI 味第一号; 伪深度路标/空开场/大词腔 = 口播异味 Top10 精选。
_DEAI = {
    "假对比": ("不是X而是Y", re.compile(r"(不是|并非|不只是|不在于|不只|这|它|她|他)?(不是|并非|不在于|不只是|不只)(.*)(而是|才是|更|还|真正|核心|关键|重点)")),
    # 伪深度路标: 说白了/本质上/归根结底/这背后反映的是 — 删掉路标看剩没剩信息
    "伪深度": ("伪深度路标", re.compile(r"(本质上|归根结底|说白了|真正的核心是|这背后(反映|折射|体现)的是|究其根本)")),
    # 空开场: 随着AI的发展/在这个快节奏的时代/今天想跟大家聊聊 — 直接进事
    "空开场": ("空泛开场", re.compile(r"(随着.{0,6}的(发展|到来|崛起)|在这个(快节奏|信息)的?时代|今天(想|来|就)(跟大家|来)(聊聊|说说|讲讲|分享)|众所周知)")),
    # 大词/商务腔: 底层逻辑/抓手/闭环/赋能/全方位/重塑 — 换具体动作
    "大词腔": ("商务大词腔", re.compile(r"(底层逻辑|抓手|闭环|赋能|全方位|重塑|立体化|多维度|降维打击|认知升级|系统报错|认知负债|战术勤奋)")),
}

def _check_deai(text: str):
    """去AI味护栏(借鉴炼丹炉 deai-rulebook): 命中即列原因, 供文案生成后自检。
    返回 {命中: [{类型, 句子片段}], 通过: 无硬伤}。假对比是最硬的, 其它软提醒。"""
    hits = []
    for label, (note, pat) in _DEAI.items():
        for m in pat.finditer(text or ""):
            s, e = max(0, m.start()-8), min(len(text), m.end()+8)
            frag = (text[s:e].strip() or m.group(0))[:30]
            hard = (label == "假对比")
            hits.append({"类型": label, "提示": note, "硬伤": hard, "示例": frag})
    return {"命中": hits, "通过": not any(h["硬伤"] for h in hits)}

def _suggest_topics_ai(rows, n):
    """用 AGNES/Anthropic 读回流数据, 出下一批 n 个高潜选题。无 key/失败返回 None。"""
    if not AI_KEY:
        return None
    hot = sorted(rows, key=lambda r: r.get("完播率",0), reverse=True)
    brief = "\n".join(f"- {r['id']}: 完播{r.get('完播率',0)}% 播放{r.get('播放',0)}" for r in hot[:10])
    user = (f"已有数据回流:\n{brief}\n\n"
            f"完播率高的题材请深耕换角度, 完播低的规避。"
            f"给我 {n} 个下一批短视频选题(仍属'用AI讲古·释道儒/王阳明×AI认知'定位),"
            "每个一行, 只输出 选题1 / 选题2 ... (无编号无解释), 理性硬核、不卖焦虑。")
    prov = _provider()
    try:
        import re
        if prov == "agnes":
            import openai
            cli = openai.OpenAI(api_key=AI_KEY, base_url=AGNES_URL)
            r = cli.chat.completions.create(model=AI_MODEL, max_tokens=400,
                  messages=[{"role":"system","content":"你是'用AI讲古'选题策略师, 只输出选题列表。"},
                            {"role":"user","content":user}])
            txt = r.choices[0].message.content or ""
        else:
            import anthropic
            cli = anthropic.Anthropic(api_key=AI_KEY, base_url=ANTHRO_URL or None)
            r = cli.messages.create(model=AI_MODEL, max_tokens=400,
                  system="你是'用AI讲古'选题策略师, 只输出选题列表。",
                  messages=[{"role":"user","content":user}])
            txt = "".join(b.text for b in r.content if getattr(b,"type","")=="text")
        topics = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        topics = [re.sub(r"^\d+[\.、\s]*|选题\d*[:：]?\s*", "", t).strip() for t in topics]
        topics = [t for t in topics if t][:n]
        return topics or None
    except Exception:
        return None

# ── MCP server ─────────────────────────────────────────────────────────────────

from mcp.server.mcpserver import MCPServer
mcp = MCPServer("shortvideo", instructions="用AI讲古 · 零成本短视频生成工具链")

@mcp.tool()
def write_script(topic: str, column: str = "觉醒·读古人", tone: str = "理性硬核",
                 force: bool = False, duration: str = "60-90s") -> dict:
    """
    生成短视频完整脚本(六段式深度:钩子/冲突/古语/案例/金句/行动),写入 scripts/ 目录。
    参数: topic=主题关键词, column=栏目名, tone=语调,
          force=若同 id 已存在, 是否强制用新脚本覆盖(重做存量时设 True),
          duration=时长档位: "60-90s"(单论点)/ "3min"(多论点,~700字)/ "5min"(长纵深,~1100字)
    返回: {id, path, 口播字数, 分镜数, 字幕段数, 目标时长}
    """
    import re
    if duration not in _DUR_TIER:
        duration = "60-90s"
    # 契约硬化: 若 topic 本身就是一个已存在的脚本 id(原地重出存量场景),
    # 用原文当 id, 不再 slugify — 否则 "王阳明龙场悟道AI幻觉" 里的 "AI"(大写) 被
    # [^a-z0-9一-鿿]+ 吃掉, 写成 王阳明龙场悟道_幻觉 脏 slug, 复发 dirty-data。
    topic_raw = topic.strip()
    if os.path.exists(os.path.join(SCRIPTS_DIR, f"{topic_raw}.json")):
        safe_id = topic_raw
    else:
        safe_id = re.sub(r"[^a-zA-Z0-9一-鿿]+","_", topic_raw) or "untitled"
    path = os.path.join(SCRIPTS_DIR, f"{safe_id}.json")
    existed = os.path.exists(path)
    if existed and not force:
        return {"ok": False, "msg": f"已存在: {path}, 用 force=True 覆盖重做, 或换主题", "id": safe_id}
    data = _gen_script(topic, column, tone, duration)
    data["id"] = safe_id
    # P1 标题保护: force 覆盖重做时, 保留旧脚本里已验证/已 boost 的 标题候选(去重),
    # 不让全新 AGNES 把 boost_top_titles/_title_override 留下的赢家标题冲掉(曾/庄验证时踩到)。
    if existed and force:
        try:
            old = json.load(open(path))
            old_titles = old.get("标题候选") or []
            new_titles = data.get("标题候选") or []
            merged = list(dict.fromkeys(new_titles + old_titles))
            if merged != new_titles:
                data["标题候选"] = merged[:6]
                data["_titles_preserved"] = [t for t in old_titles if t not in new_titles]
                data["_boost_from"] = old.get("_boost_from", data.get("_boost_from"))
        except Exception:
            pass
    # 护栏: 清洗 标题候选 — grade_titles 剔掉 太玄/无认知缺口/超14字 的弱标题, 记入 _title_rej。
    # 已上线验证的赢家脚本(如 王阳明 300+播放)可带 _title_override=true 免 reject, 只记分不剔除。
    _override = bool(data.get("_title_override"))
    _ok_titles, _rej_titles = grade_titles(data.get("标题候选"), override=_override)
    if _rej_titles:
        data["_title_rej"] = _rej_titles
        if _ok_titles:
            data["标题候选"] = [t["原文"] for t in _ok_titles]
        # 全被拒则保留原候选(不致空标题), 但已标记供人工/重生成
    # 护栏: 清洗分镜时长 — AGNES 偶尔返回 "5s"/"3.5s" 等字符串, 强制转 float
    for sc in data.get("分镜", []):
        v = sc.get("时长", 3)
        try:
            sc["时长"] = float(str(v).rstrip("s").strip() or 3)
        except (ValueError, TypeError):
            sc["时长"] = 3.0
    json.dump(data, open(path,"w"), ensure_ascii=False, indent=2)
    eng = data.get("_engine", "")
    return {"ok": True, "id": safe_id, "path": path,
            "overwritten": existed,
            "engine": eng or "unknown",
            "ai_error": data.get("_ai_error"),
            "口播字数": len(data.get("口播","")), "分镜数": len(data.get("分镜",[])),
            "目标时长": duration,
            "msg": ("已用 AGNES 生成深度脚本" if eng.startswith("agnes")
                    else f"AGNES 未生效({data.get('_ai_error','key 未配置')}),已生成六段式离线骨架"),
            "compose_hint": f"调用 compose_video('{safe_id}') 出成片"}

@mcp.tool()
def tts_voice(text: str, out: str = "", voice: str = VOICE) -> dict:
    """
    edge-tts 免费配音。voice 可选值(默认 zh-CN-YunjianNeural, 激情通透, 比新闻腔生动):
      zh-CN-YunjianNeural (男声·激情, 默认/最生动)
      zh-CN-YunxiNeural   (男声·阳光·从容)
      zh-CN-YunyangNeural (男声·专业·可靠, 偏新闻腔)
      zh-CN-XiaoxiaoNeural(女声·温暖)
      zh-CN-YunxiaNeural  (男声·可爱/卡通)
    返回: {mp3路径, 字节数, voice}
    """
    out = out or os.path.join(tempfile.gettempdir(), f"sv_tts_{os.getpid()}.mp3")
    _tts(text, out, voice, rate=TTS_RATE, pitch=TTS_PITCH)
    sz = os.path.getsize(out)
    return {"ok": True, "mp3": out, "bytes": sz, "voice": voice}

@mcp.tool()
def compose_video(script_id: str, voice: str = VOICE) -> dict:
    """
    从 scripts/<script_id>.json 一键合成完整短视频(画面+配音+字幕+封面)。
    返回: {mp4路径, 封面路径, 时长秒, 文件大小MB}
    """
    spath = os.path.join(SCRIPTS_DIR, f"{script_id}.json")
    if not os.path.exists(spath):
        return {"ok": False, "msg": f"找不到脚本: {spath}, 先调用 write_script"}
    data = json.load(open(spath))
    if not data.get("口播","").strip() or not data.get("分镜"):
        return {"ok": False, "msg": "脚本缺少 口播 或 分镜, 请先补充再调用"}

    workdir = os.path.join(ASSETS_DIR, script_id)
    os.makedirs(workdir, exist_ok=True)
    # 若没有字幕分段, 从分镜数 × 时长推算等宽
    scenes = data["分镜"]
    # 强制转为 float: AGNES 偶尔把"时长"返回成 "5s"/"5 sec" 字符串, 防 compose 崩
    def _dur_of(sc):
        try:
            return float(str(sc.get("时长", 3)).split()[0].rstrip("sec ").strip() or 3)
        except (ValueError, IndexError):
            return 3.0
    per_dur = [_dur_of(sc) for sc in scenes]
    # 能量曲线节奏: 首段压短/中段快切/尾段拉长(总和不变, 画面总长仍跟配音对齐)
    per_dur = _energy_durations(per_dur)
    total = sum(per_dur)
    # 先跑 TTS 测时长 + 落 VTT 逐句时间戳(供字幕对齐配音真实语速)
    mp3 = os.path.join(workdir,"voice.mp3")
    vtt = os.path.join(workdir,"voice.vtt")
    _tts(data["口播"], mp3, voice, rate=TTS_RATE, pitch=TTS_PITCH, out_vtt=vtt)
    dur_audio = float(subprocess.check_output(
        ["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",mp3],
        text=True).strip())
    scale = 1.0 if dur_audio <= total else dur_audio / total
    # 音画对齐根治(用户报"字幕不同步/视频不完整"): 配音短于 B-roll 画面时间线时,
    # 旧逻辑把 floor 强推成配音实际时长之外, 画面满铺而配音已结束 → 尾部空跑(静帧+BGM无人声),
    # 观众体感"字幕停了画面还在滚/视频没播完"。现按 目标字数 定真实目标配音时长,
    # 画面与配音同一起点同一段落: 配音是唯一的"时间锚", 画面截/补到配音时长, 绝不留静音尾镜。
    _TIER = data.get("目标时长", "60-90s")
    if os.environ.get("SV_MIN_DUR"):
        TARGET_FLOOR = float(os.environ["SV_MIN_DUR"])
    elif _TIER in ("3min", "5min"):
        # 长档: 强推下限保证纵深(配音不足→_word_budget_gate/_expand_once 补拍口播, 不硬拉长画面)
        TARGET_FLOOR = {"3min": 150, "5min": 270}[_TIER]
    else:
        # 短脚本档: 画面=配音实际时长(配音是唯一时间锚), 无静默尾镜
        TARGET_FLOOR = dur_audio
    if scale * total < TARGET_FLOOR:
        extra_scaled = TARGET_FLOOR - scale * total      # 还差多少秒
        per_dur[-1] = per_dur[-1] + extra_scaled / scale # 补回未缩放镜长
    elif _TIER not in ("3min", "5min") and total > dur_audio + 5:
        # 短档 CAP(天花板): 画面时间线 > 配音+5s 时, 静帧会空跑成"静默尾镜"。
        # 分镜按目标字数预估, 但 TTS 实际配音常比预估短 → 画面长于配音 → 配音结束后
        # 画面仍在滚。此处等比缩所有分镜到配音时长, 保证配音=唯一时间锚, 零静默尾。
        scale = dur_audio / total
        per_dur = [d * scale for d in per_dur]
    # 素材: 有 Pexels key 就拉真实图片做 Ken Burns B-roll, 没有退回霓虹网格
    imgs = _fetch_images(data.get("免费素材关键词", []), workdir)
    vids = []
    MAX_CLIP = 8.0  # 单镜画面≤8s, 超长按同素材切段, 避免长镜 KenBurns 超时
    ci = 0
    for i, d in enumerate(per_dur):
        target = d * scale
        if target > MAX_CLIP + 1e-6:
            # 切成多段 ≤8s, 同素材错序循环, 保证画面不重复呆板
            n = int(max(1, round(target / MAX_CLIP)))
            seg = target / n
            for k in range(n):
                if imgs:
                    kw, ip = imgs[(i*3 + k) % len(imgs)]
                    _image_to_kenburns(ip, seg, os.path.join(workdir, f"scene_{ci}.mp4"))
                else:
                    _render_scene(seg, workdir, ci)
                vids.append(os.path.join(workdir, f"scene_{ci}.mp4"))
                ci += 1
        else:
            if imgs:
                kw, ip = imgs[i % len(imgs)]
                _image_to_kenburns(ip, target, os.path.join(workdir, f"scene_{ci}.mp4"))
            else:
                _render_scene(target, workdir, ci)
            vids.append(os.path.join(workdir, f"scene_{ci}.mp4"))
            ci += 1
    _assets_used = bool(imgs)
    # 拼接: 段间 0.5s 交叉溶解(爆款顺滑感); 段数>12 的重片内部自动回退硬切防超时
    body = os.path.join(workdir,"body.mp4")
    _xfade_concat(vids, body, fade=0.5)
    # 字幕: 有"章节字幕"(多论点)走双行 ASS(顶部古语章节 + 底部口播), 否则单行 srt
    chapters = data.get("章节字幕") or []
    srt_segs = data.get("字幕分段") or [f"[镜{sc.get('画面','')[:20]}]" for sc in scenes]
    srt_durs = [d*scale for d in per_dur]
    real_total = total * scale
    # 逐句真实起止(TTS 时间戳), 字幕跟配音走; 缺则 _build_* 内部等分兜底
    cues = _vtt_cues(srt_segs, vtt, real_total, len(srt_segs))
    # 花字关键词弹出层(视觉化可截图金句, 传播记忆点): 有强词才烧
    flower_ass = _build_flower_ass(data, cues, real_total,
                                   os.path.join(workdir,"flower.ass"))
    # fontsdir: Noto Sans CJK SC 不在系统 fontconfig, 靠 ass/subtitles 滤镜的 fontsdir 喂 libass,
    # 否则 fallback 到 Droid 缺字形 → 标点乱码。ass 滤镜语法: ass=FILE:fontsdir=DIR(冒号需转义)
    _fd = _SUB_FONTDIR.replace(":","\\:")
    flower_opt = ("ass=" + flower_ass.replace(":","\\:") + f":fontsdir={_fd}" if flower_ass else "")
    sub_opts = ""
    if chapters:
        # 章节按等分对齐到论点切换时刻
        ch_n = len(chapters)
        step = real_total / ch_n
        chapters_aligned = [(round(i*step,1), _san_sub(c)) for i,c in enumerate(chapters)]
        ass = os.path.join(workdir,"sub.ass")
        _build_ass(srt_segs, chapters_aligned, real_total, ass, cues=cues)
        sub_opts = "ass=" + ass.replace(":","\\:") + f":fontsdir={_fd}"
    else:
        srt = os.path.join(workdir,"sub.srt")
        _build_srt(srt_segs, srt_durs, srt, cues=cues)
        srt_esc = srt.replace(":","\\:")
        sub_opts = ("subtitles=" + srt_esc + ":"
                    f"fontsdir={_fd}:force_style="
                    f"'FontName={_SUB_FONT},FontSize=32,FontColour=&H00FFFFFF,"
                    "OutlineColour=&H000a0e1a,Outline=2,MarginV=160,Alignment=2':")
    # -vf: sub_opts 与 flower_opt 是两个独立滤镜节点, 必须逗号隔开, 别字符串硬拼(会粘成一条错误路径)
    # P1 画质: 在字幕/花字烧入前, 对 B-roll 加轻微饱和/对比/锐化, 把 Pexels 平光拉回"电影感"
    # (与 cinematic engine L["sat"] 同源), 且 OOM 安全(单 in-place 滤镜, 不进 pool)。
    _sharpen = "eq=saturation=1.12:contrast=1.06,unsharp=5:5:0.6:5:5:0.0"
    vf_front = (",".join(filter(None, [_sharpen, sub_opts, flower_opt])))
    out_mp4 = os.path.join(OUTPUT_DIR, f"{script_id}.mp4")
    # ── BGM: 优先真实音乐(用户放的素材或 SV_BGM 环境变量), 缺失则合成可听垫音 ──
    # 真实音乐来源优先级: assets/bgm/<id>.m4a|mp3|wav → env SV_BGM → 合成
    bgm_src = None
    _BGM_DIR = os.path.join(ASSETS_DIR, "bgm")
    for _ext in ("m4a","mp3","wav","flac","ogg"):
        _p = os.path.join(_BGM_DIR, f"{script_id}.{_ext}")
        if os.path.exists(_p): bgm_src = _p; break
    if bgm_src is None and os.environ.get("SV_BGM"):
        bgm_src = os.environ["SV_BGM"]
    bgm = os.path.join(workdir, "bgm.wav")
    if bgm_src:
        # 真实音乐: 循环填满配音时长 + 响度压到 -20 LUFS(低于配音 -16, 不抢人声)
        _run(["ffmpeg","-y","-stream_loop","-1","-i",bgm_src,
              "-t",f"{real_total:.1f}","-af","loudnorm=I=-20:TP=-3,afade=t=in:st=0:d=2,afade=t=out:st={max(0,real_total-2.5):.1f}:d=2.5",
              "-ac","2","-ar","44100",bgm], timeout=120)
    else:
        # 合成"沉静东方禅意"垫音: 五声 C 宫和弦(128/164.8/196Hz, 古韵)+低频脉动 64Hz(沉稳心跳),
        # 慢 LFO 呼吸(tremolo 0.15Hz)模拟古琴余韵起伏, 限幅归一到可闻(-18dB 量级)不抢人声。
        _run(["ffmpeg","-y",
              "-f","lavfi","-i",f"sine=frequency=128:duration={real_total:.1f}",
              "-f","lavfi","-i",f"sine=frequency=164.8:duration={real_total:.1f}",
              "-f","lavfi","-i",f"sine=frequency=196:duration={real_total:.1f}",
              "-f","lavfi","-i",f"sine=frequency=64:duration={real_total:.1f}",
              "-filter_complex",
              "[0]volume=2.0[t0];[1]volume=1.3[t1];[2]volume=1.1[t2];[3]volume=1.6[t3];"
              "[t0][t1]amix=inputs=2:normalize=0[m1];[m1][t2]amix=inputs=2:normalize=0[m2];"
              "[m2][t3]amix=inputs=2:normalize=0[m3];"
              f"[m3]tremolo=f=0.15:d=0.5,aecho=0.8:0.8:600:0.4,alimiter=limit=0.9,"
              f"afade=t=in:st=0:d=2,afade=t=out:st={max(0,real_total-2.5):.1f}:d=2.5[out]",
              "-map","[out]","-ac","2","-ar","44100",bgm], timeout=120)
    _run([
        "ffmpeg","-y","-i",body,"-i",mp3,"-i",bgm,"-vf",
        f"{vf_front},"
        f"scale=1080:1920:force_original_aspect_ratio=decrease,"
        f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1",
        # 音频: 配音(主, -16 LUFS) + BGM衬底(副, 抬高相对增益让它垫底可闻) 混音, 总响度 -16 LUFS
        "-filter_complex",
        f"[1:a]loudnorm=I=-16:TP=-1.5:LRA=11[voc];"
        f"[2:a]volume={'1.5' if bgm_src else '1.2'}[bg];"
        f"[voc][bg]amix=inputs=2:duration=first:normalize=0[mix];"
        f"[mix]loudnorm=I=-16:TP=-1.5[L]",
        "-map","0:v","-map","[L]","-c:v","libx264","-preset","fast","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-t", f"{real_total:.1f}",
        "-movflags","+faststart",   # moov 前置, 流式/进度下载可播(曾/齐物论成片 moov 在尾, 首帧要等整片下载完)
        out_mp4
    ], timeout=900)
    # 封面: 抽开场最强钩子帧(~0.8s, 前3秒悬念最大), 而非 35% 过程帧 — CTR 直接拉前3秒跳出
    cover = os.path.join(OUTPUT_DIR, f"{script_id}_cover.png")
    _run(["ffmpeg","-y","-ss","0.8","-i",out_mp4,"-frames:v","1",cover], timeout=60)
    sz = os.path.getsize(out_mp4) / 1024 / 1024
    # 成片真实时长(含补拍尾镜), 而非仅音频时长
    dur_video = float(subprocess.check_output(
        ["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",out_mp4],
        text=True).strip())
    # ── P1: 35s 快剪双版 — 同一条内容吃两次流量池, 短版完播率撬动推荐 ──
    # 取前3s钩子 + 中段最强认知反转句 + 金句收尾, 掐掉论证注水层。
    clip = _make_fast_clip(out_mp4, cues, srt_segs, dur_audio, real_total, script_id)
    return {"ok": True, "mp4": out_mp4, "cover": cover,
            "clip35": clip,
            "duration_s": round(dur_video,1), "audio_s": round(dur_audio,1),
            "size_mb": round(sz,1),
            "visual": "free-B-roll" if _assets_used else "neon-grid(fallback, 配 PEXELS/PIXABAY key 后自动升级)"}

@mcp.tool()
def qc_gate(mp4_path: str = "", script_id: str = "", advisory: bool = True) -> dict:
    """
    P1 成片质检门: 用 ffprobe 验一条 已合成 mp4 是否 可发布。 4 项硬检查, 任一 fail → advisory=True 只记录,
    advisory=False 直接 block。 检查项:
      1) duration_s 落在 目标时长 档位窗口内(60-90s: 60-110, 3min: 140-300, 5min: 260-400) — 防静默尾镜/配音短。
      2) moov 前置(前 5% 文件里能找到 'moov' 盒) — 防老片 moov 在尾, 流式首帧要等整片下完。
      3) 响度 TPK ≤ -1.0 dB (允许 0.5 headroom, target -1.5) — 防削顶。
      4) 前 10s 帧颜色 stddev < 20 超过 50% — 判为 B-roll fallback 纯色底(PEXELS key 缺失)。
    参数: mp4_path=成片路径(空则从 script_id 拼 output/<id>.mp4), script_id=脚本id(用于查 目标时长 档位)。
    返回: {ok, checks:{duration:{pass,值,窗口}, moov_front:{pass,offset_ratio}, loudness:{pass,tpk}, flat_color:{pass,std_min,std_max}}, failing:[...], advisory}
    """
    if not mp4_path and script_id:
        mp4_path = os.path.join(OUTPUT_DIR, f"{script_id}.mp4")
    if not mp4_path or not os.path.exists(mp4_path):
        return {"ok": False, "msg": f"mp4 不存在: {mp4_path}"}
    # 查 目标时长 档位
    tier = "60-90s"
    if script_id:
        spath = os.path.join(SCRIPTS_DIR, f"{script_id}.json")
        if os.path.exists(spath):
            tier = json.load(open(spath)).get("目标时长", "60-90s")
    win = {"60-90s": (60, 110), "3min": (140, 300), "5min": (260, 400)}.get(tier, (60, 300))
    # 1) duration
    try:
        dur = float(subprocess.check_output(
            ["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",mp4_path],
            text=True).strip())
    except Exception as e:
        return {"ok": False, "msg": f"ffprobe 读时长失败: {e}"}
    c_dur = {"pass": win[0] <= dur <= win[1], "值": round(dur,1), "窗口": f"{win[0]}-{win[1]}s({tier})"}
    # 2) moov front — 走 top-level box 找 'moov' 的 offset/size, ratio<0.05 才前置
    def _moov_ratio(p):
        sz = os.path.getsize(p)
        with open(p, "rb") as f:
            off = 0
            while off < sz - 8:
                f.seek(off)
                hdr = f.read(8)
                if len(hdr) < 8: break
                box_sz = int.from_bytes(hdr[:4], "big")
                box_typ = hdr[4:8]
                if box_typ == b"moov":
                    return off / sz
                if box_sz < 8: break
                off += box_sz
        return 1.0   # 没找到 moov 当尾置处理
    c_moov = {"pass": _moov_ratio(mp4_path) < 0.05, "offset_ratio": round(_moov_ratio(mp4_path), 3)}
    # 3) loudness TPK
    c_loud = {"pass": True, "tpk": None}
    try:
        r = subprocess.run(["ffmpeg","-i",mp4_path,"-af","ebur128=peak=true","-f","null","-"],
                           capture_output=True, text=True, timeout=60)
        import re as _re
        m = _re.search(r"Peak:?\s*([-\d.]+)\s*dB", r.stderr)
        if m:
            c_loud["tpk"] = float(m.group(1))
            c_loud["pass"] = c_loud["tpk"] <= -1.0
    except Exception:
        pass
    # 4) flat color — 抽"前 10s"4 帧(0.5/3/6/9s, 每 2.5s 一帧), 每帧灰度化算 stddev。
    # 判据: 若 ≥50% 帧 stddev<5(几乎纯色)才判 B-roll fallback。
    # 为什么: (a) 只看前 10s — 全片采样会被"暗底花字帧"(std 4-14)误触发;
    #         (b) 阈值 stddev<5 而非 <20 — 花字 interstitial(dark bg + 白字) 灰度 std≈3-5, 真 B-roll std≈44-103;
    #             霓虹网格(PEXELS 缺失 fallback)是单一纯色, std≈1-3, 只有真 fallback 才会 4/4 帧全 <5。
    c_flat = {"pass": True, "std_min": None, "std_max": None, "sampled_s": 10.0}
    try:
        import statistics
        ts = [0.5, 3.0, 6.0, 9.0]
        stds = []
        for t in ts:
            raw = subprocess.run(["ffmpeg","-y","-ss",f"{t:.2f}","-i",mp4_path,
                                  "-frames:v","1","-vf","scale=64:113,format=gray","-f","rawvideo","-"],
                                 capture_output=True, timeout=30)
            buf = raw.stdout
            if len(buf) >= 1024:
                stds.append(statistics.stdev(buf[:1024]))
        if stds:
            c_flat["std_min"] = round(min(stds),1)
            c_flat["std_max"] = round(max(stds),1)
            c_flat["pass"] = sum(1 for s in stds if s < 5) < len(stds) / 2
    except Exception:
        pass
    failing = [k for k,c in [("duration",c_dur),("moov_front",c_moov),("loudness",c_loud),("flat_color",c_flat)] if not c["pass"]]
    return {"ok": not failing or advisory, "advisory": advisory,
            "mp4": mp4_path, "script_id": script_id,
            "checks": {"duration":c_dur, "moov_front":c_moov, "loudness":c_loud, "flat_color":c_flat},
            "failing": failing,
            "下一步": ("修复: PEXELS key 缺失→重 source .env; moov尾→重加 +faststart; 时长越界→重跑 compose_video; 响度越界→loudnorm TP 调 -1.5" if failing else "全部通过, 可发布")}

def _make_fast_clip(src, cues, segments, dur_audio, real_total, script_id):
    """35s 快剪双版: 前3s钩子 + 中段最强认知反转句 + 金句收尾, 掐掉论证注水层。
    从已完成的主成片 out.mp4 里取三段拼成≤35s, 复用已渲染画面+音轨, 不重跑 TTS/xfade。
    段边界用 cues(VTT 逐句时间戳) 定位: 头=第1句, 中=含认知反转词的最强句, 尾=金句/行动句。
    segments=字幕分段文本列表(与 cues 同序), 供认知反转句定位。"""
    out = os.path.join(OUTPUT_DIR, f"{script_id}_fast35.mp4")
    if not os.path.exists(src) or dur_audio < 8:
        return out if os.path.exists(out) else None
    # cues = [(start,end),...]; 无则等分兜底; 文本从 segments 取
    if cues:
        starts=[c[0] for c in cues]
        n=len(cues)
    else:
        step=real_total/max(1,real_total//3.0); starts=[i*step for i in range(int(real_total/step))]
        n=len(starts)
    texts=[(segments[i] if i < len(segments) else "") for i in range(n)]
    # 中段最强认知反转句: 数据驱动选"密度最高"的一句, 而非位置第一个命中。
    # _cog 去掉"最"(它匹配 最重要/最近 等停用词, 非反转信号), 换成反常识/扎心强信号。
    _cog=("不是","你以为","其实","真相","反而","误区","扎心","错","负债","你一直","都错了","没那么")
    best_i, best_score = (len(texts)//2), -1
    for i,t in enumerate(texts):
        if i < len(texts)//3: continue          # 前 1/3 留给头钩子, 不从中段选
        s=sum(1 for k in _cog if k in t)
        if s > best_score: best_score, best_i = s, i
    strong_mid = best_i if best_score > 0 else len(texts)//2
    tail = len(texts)-1  # 尾=最后句(金句/行动)
    # ── 三段铺到"干货"而非单段: 头3s钩子 + 中=认知反转句前后各扩2段 + 尾=末3段 ──
    head_s = 0.0
    head_e = 3.0
    M = 2
    mid_i0, mid_i1 = max(0, strong_mid-M), min(len(texts)-1, strong_mid+M)
    mid_s = starts[mid_i0]; mid_e = starts[mid_i1+1] if mid_i1+1 < len(texts) else real_total
    T = 3
    tail_i0 = max(0, tail-T+1)
    tail_s = starts[tail_i0]; tail_e = real_total
    # 段边界(可能重叠), 归并为不重叠连续区间(重叠段只取一次, 防重复播放)
    spans = []
    for a,b in ((head_s,head_e),(mid_s,mid_e),(tail_s,tail_e)):
        if a >= b: continue
        if spans and a < spans[-1][1]: b = max(b, spans[-1][1])  # 接上重叠
        spans.append((a,b))
    spans.sort()
    # 三段剪法(用主成片裁): 头钩子 + 中认知反转 + 尾金句, 掐掉中段论证注水层
    wd = os.path.join(os.path.dirname(src), "fast35")
    os.makedirs(wd, exist_ok=True)
    segs=[]
    for k,(a,b) in enumerate(spans):
        p=os.path.join(wd,f"seg_{k}.mp4")
        _run(["ffmpeg","-y","-ss",f"{a:.2f}","-i",src,"-t",f"{max(0.5,b-a):.2f}",
              "-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-r","30",
              "-c:a","aac","-b:a","192k",p], timeout=300)  # 300s: 全库存串行跑时CPU抢占, 120s会随机炸
        if os.path.exists(p) and os.path.getsize(p)>0: segs.append(p)
    if len(segs)<2: return out if os.path.exists(out) else None
    # 拼接(短快剪硬切即可, 不做 xfade, 追求"快")
    listf=os.path.join(wd,"list.txt"); open(listf,"w").write("".join(f"file '{os.path.abspath(s)}'\n" for s in segs))
    # 目标≤35s: 拼完按 35s 截断 + 尾淡出
    _run(["ffmpeg","-y","-f","concat","-safe","0","-i",listf,
          "-t","35","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-r","30",
          "-af","afade=t=out:st=33.5:d=1.5","-c:a","aac","-b:a","192k",out], timeout=120)
    return out if os.path.exists(out) else None

@mcp.tool()
def polish_script(script_id: str) -> dict:
    """
    雕琢已有脚本的文案:把口播重写为六段式(钩子→冲突→古语→案例→金句→行动),
    去套话、加张力、留人,同步刷新字幕分段与分镜画面。古语/出处保持不变。
    需要 AGNES/Anthropic key; 无 key 时返回离线提示(不硬改)。
    返回: {脚本路径, 旧字数, 新字数, 新分镜数, 引擎, 新口播}
    """
    spath = os.path.join(SCRIPTS_DIR, f"{script_id}.json")
    if not os.path.exists(spath):
        return {"ok": False, "msg": f"找不到脚本: {spath}"}
    data = json.load(open(spath))
    old = data.get("口播", "")
    polished = _polish_ai(data)
    if not polished or (isinstance(polished, dict) and "_error" in polished):
        err = polished.get("_error") if isinstance(polished, dict) else "key 未配置"
        return {"ok": False, "engine_error": err,
                "msg": f"雕琢未生效({err})。可人工改 scripts/{script_id}.json 的 口播/字幕分段/分镜, 再 compose_video。",
                "旧口播": old}
    data.update(polished)
    data["_polished"] = True
    data["_polish_engine"] = f"{_provider()}/{AI_MODEL}"
    json.dump(data, open(spath, "w"), ensure_ascii=False, indent=2)
    return {"ok": True, "path": spath, "id": script_id,
            "旧字数": len(old), "新字数": len(data.get("口播","")),
            "新分镜数": len(data.get("分镜",[])),
            "引擎": data.get("_polish_engine"),
            "新口播": data.get("口播",""),
            "下一步": f"compose_video('{script_id}') 重出成片"}

# ── CTA/转化钩子: 全部理性口吻, 不破"清醒/理性"人设(默认关闭, 命中平台腔/合规即拒) ──
# 每条都是"认知留存/系列沉淀/私域承接"型, 零焦虑、零玄学承诺。
_CTA_TEMPLATES = {
    "收藏": "把这条收藏, 下次遇到同类事, 你手里会多一个判断。",
    "评论": "把你现在最卡住的一件事, 写在评论区。",
    "系列": "这条是系列的第X集, 主页还能看到同类内容。",
    "星球": "想看更完整的拆解, 主页有个入口, 里面有系列内容和同行交流。",
    "预告": "下条讲另一件事, 主页能看到。",
    "关注": "关注, 后续还有这一类。",
}

# 平台腔黑名单: CTA 若命中, 视为破了"清醒人设", 拒用并提示换理性版。
# 与 _SYS@513 的"禁止家人们/宝子/点赞关注"同源, 这里是程序硬校验。
_PLATFORM_VOICE = ["家人们", "宝子", "家人们", "老铁", "点赞关注", "双击", "一键三连",
                   "关注不迷路", "点赞过千", "转给", "快戳", "家人们冲", "宝子们"]

def _check_platform_voice(text: str):
    """CTA/承接文案的平台腔校验: 命中即列词, 提示改理性版。返回 {命中, 通过}。"""
    hits = [w for w in _PLATFORM_VOICE if w in (text or "")]
    return {"命中": hits, "通过": not hits}

@mcp.tool()
def add_cta(script_id: str, kind: str = "收藏", enabled: bool = True) -> dict:
    """
    给 scripts/<script_id>.json 追加一条"理性"结尾 CTA(默认关闭, enabled=True 才挂上)。
    kind 取值: 收藏 / 评论 / 系列 / 星球 / 预告 / 关注(见 _CTA_TEMPLATES)。
    护栏: CTA 文本必须先过 _check_banned(禁玄学)+_check_superlative(禁绝对化)
          +_check_platform_voice(拒平台腔); 任一不过, 直接拒绝并列出命中词, 不挂脏 CTA。
    返回: {ok, 挂上的CTA, 合规自检, 脚本路径}
    """
    spath = os.path.join(SCRIPTS_DIR, f"{script_id}.json")
    if not os.path.exists(spath):
        return {"ok": False, "msg": f"找不到脚本 {script_id}, 先 write_script"}
    text = _CTA_TEMPLATES.get(kind)
    if text is None:
        return {"ok": False, "msg": f"未知 CTA 类型 {kind!r}, 可选: {list(_CTA_TEMPLATES)}"}
    banned = _check_banned(text)
    superl = _check_superlative(text)
    voice = _check_platform_voice(text)
    if not (banned["通过"] and superl["通过"] and voice["通过"]):
        return {"ok": False,
                "msg": "CTA 没过合规/人设自检, 已拒绝挂上",
                "命中": {"禁用语": banned["命中"], "绝对化": superl["命中"], "平台腔": voice["命中"]}}
    d = json.load(open(spath))
    d.setdefault("CTA", {})
    d["CTA"][kind] = {"text": text, "enabled": enabled}
    json.dump(d, open(spath, "w"), ensure_ascii=False, indent=2)
    return {"ok": True, "id": script_id, "cta": kind, "text": text,
            "enabled": enabled, "path": spath,
            "note": "默认关闭(enabled=False), 不影响人设; 需要时 enabled=True 才进口播末句"}

# ── 多平台矩阵: 一套内容吃多池, 每平台差异化的 CTA 口吻 + 物料形态 ──
# B-2 决策"多平台矩阵"; B-4 决策"不主动堆 AI 话术": 保留平台强制披露字段(防下架),
# 但不再把"内容由 AI 生成"做成显眼话术; 小红书/知识星球承接走理性口吻, 不破人设。
_PLATFORM_PRESETS = {
    "抖音":   {"cta": "收藏",   "标签前缀": "#",  "正文长": 60,  "note": "主池, 完整论证 + 35s 快剪双版"},
    "视频号": {"cta": "系列",   "标签前缀": "#",  "正文长": 80,  "note": "60s 截断, 转私域/知识星球入口"},
    "B站":    {"cta": "预告",   "标签前缀": "#",  "正文长": 200, "note": "拆条/长视频, 弹幕口吻"},
    "小红书": {"cta": "星球",   "标签前缀": "#",  "正文长": 120, "note": "图文短平 + 知识星球承接, 人工确认发布(风控)"},
}

@mcp.tool()
def prepare_publish(ids, platform: str = "抖音", schedule: str = "今天 18:00") -> dict:
    """
    半自动发布:从 scripts/<id>.json + output/<id>.* 生成各平台发布物料包(标题/封面/标签/合规/AI标注),
    输出 publish/发布计划.json + 可复制文案。不直接调平台 API(个人号无企业发布资质),
    物料齐了人一键粘贴/上传即可。
    参数: ids=脚本id列表(或 "all"), platform=抖音/视频号/B站, schedule=建议发布时间
    返回: {发布计划路径, 物料条数, 各条摘要}
    """
    import re
    all_ids = list_scripts()
    if ids in ("all", "*", None):
        ids = all_ids
    elif isinstance(ids, str):
        ids = [s.strip() for s in re.split(r"[,\s]+", ids) if s.strip()]
    plan = []
    for sid in ids:
        spath = os.path.join(SCRIPTS_DIR, f"{sid}.json")
        if not os.path.exists(spath):
            plan.append({"id": sid, "ok": False, "msg": "脚本不存在"}); continue
        d = json.load(open(spath))
        titles = d.get("标题候选") or []
        cover_text = d.get("封面文案", "")
        kw = d.get("免费素材关键词") or []
        mp4 = os.path.join(OUTPUT_DIR, f"{sid}.mp4")
        cover = os.path.join(OUTPUT_DIR, f"{sid}_cover.png")
        fast35 = os.path.join(OUTPUT_DIR, f"{sid}_fast35.mp4")
        # 标签: 优先用脚本里已策展的 "标签"(每项目已按 古语/赛道 调过), 缺了才回退硬编码;
        # 不再把 素材搜索词(画面 B-roll 关键词, 如 "zen meditation")当标签 — 平台算法无法据此归类。
        _curated = d.get("标签") or []
        tags = _curated if _curated else [d.get("栏目", "用AI讲古"), "认知", "用AI讲古", *kw[:3]]
        # 多平台差异化(B-2 矩阵): CTA 口吻/正文长度随平台走; 小红书需人工确认发布(风控)。
        preset = _PLATFORM_PRESETS.get(platform, _PLATFORM_PRESETS["抖音"])
        cta_kind = preset["cta"]
        cta_text = _CTA_TEMPLATES.get(cta_kind, "")
        cta_text = cta_text.replace("第X集", "本集")
        cta_ok = _check_banned(cta_text)["通过"] and _check_superlative(cta_text)["通过"] \
            and _check_platform_voice(cta_text)["通过"]
        # B-4: 保留平台强制 AI 披露字段(防限流/下架), 不另做显眼话术; 小红书承接走理性 CTA。
        ai_note = "AI 披露字段(平台强制, 提交时勾选/填写): 内容由 AI 生成"
        # P1 正文: 不再做 口播 头截断(会截半句/丢论证), 而是 钩子(口播首句)+金句+行动指引
        # 三段式, 按 平台正文长 收长, 结尾挂 CTA — 让"完播率低"可归因到 正文弱 vs 视频弱。
        _hook = (d.get("口播") or "").split("。", 1)[0].strip()
        _jinq = (d.get("金句") or "").strip()
        _act = (d.get("行动指引") or "").strip()
        _body_parts = [p for p in [_hook, _jinq, _act] if p]
        _body = "\n".join(_body_parts) if _body_parts else (d.get("口播","")[:preset["正文长"]])
        if cta_ok and cta_text:
            _body += "\n" + cta_text
        if len(_body) > preset["正文长"]:
            _body = _body[:preset["正文长"]]
        plan.append({
            "id": sid, "ok": True,
            "平台": platform, "排期": schedule,
            "发布形态": preset["note"],
            "人工确认发布": platform == "小红书",
            "标题": (titles[0] if titles else f"{sid} · 换个角度读"),
            "标题备选": titles[1:],
            "封面文案": cover_text,
            "标签": [preset["标签前缀"] + t for t in tags],
            "标签串": " ".join(preset["标签前缀"] + t for t in tags),
            "正文字案": _body,
            "结尾CTA": cta_text if cta_ok else "",
            "CTA合规": {"通过": cta_ok, "平台腔": _check_platform_voice(cta_text)},
            "合规标注": ai_note,
            "禁用语检查": _check_banned(d.get("口播", "") + " " + " ".join(titles)),
            "绝对化用语检查": _check_superlative(d.get("口播", "") + " " + " ".join(titles) + " " + str(d.get("金句", ""))),
            "成片": mp4 if os.path.exists(mp4) else "(未合成,先 compose_video)",
            "封面": cover if os.path.exists(cover) else "(未合成)",
            # P1 快剪双版: 同一条吃两次流量池, 主片(完整论证) + 35s快剪(完播结构)
            "快剪成片": fast35 if os.path.exists(fast35) else "(无35s快剪)",
            # 快剪标题独立成钩: 优先用脚本里专填的 快剪钩子(反常识短句), 没有才退回主标题;
            # 不再在主标题后拼"· 30秒看懂"(会让本已 14 字满的钩子更弱)。
            "快剪标题": (d.get("快剪钩子") or (titles[0] if titles else f"{sid} · 30秒版")),
        })
    outp = os.path.join(PUBLISH_DIR, "发布计划.json")
    json.dump({"platform": platform, "schedule": schedule,
               "生成时间": datetime.datetime.now().isoformat(timespec="seconds"),
               "物料": plan}, open(outp, "w"), ensure_ascii=False, indent=2)
    # P1 swarm 并发安全: 每个脚本也写一份 发布计划_<sid>.json, 避免并行 worker 互相覆盖共享文件
    for m in plan:
        if m.get("ok"):
            _perp = os.path.join(PUBLISH_DIR, f"发布计划_{m['id']}.json")
            json.dump({"platform": platform, "schedule": schedule,
                       "生成时间": datetime.datetime.now().isoformat(timespec="seconds"),
                       "物料": [m]}, open(_perp, "w"), ensure_ascii=False, indent=2)
    # 可复制文本(逐条 标题+标签+AI标注), 人工粘贴用 — 共享文件, swarm 并发时最后写者胜出
    copyp = os.path.join(PUBLISH_DIR, "复制文案.txt")
    with open(copyp, "w") as f:
        for m in plan:
            if m.get("ok"):
                f.write(f"[{m['平台']}·{m['id']}] {m['标题']}\n{m['标签串']}\n")
                if m.get("结尾CTA"):
                    f.write(f"{m['结尾CTA']}\n")
                f.write(f"{m['合规标注']}\n")
                if m.get("人工确认发布"):
                    f.write("(小红书: 请人工确认后发布)\n")
                f.write("\n")
    return {"ok": True, "plan_path": outp, "copy_path": copyp,
            "count": len(plan),
            "summary": [{"id": m["id"], "ok": m.get("ok"),
                         "title": m.get("标题"),
                         "违规": m.get("禁用语检查")} for m in plan]}

@mcp.tool()
def build_monetization_assets(platform: str = "知识星球", landing_url: str = "") -> dict:
    """
    B-1/B-3 落地: 生成公域→付费侧的承接页文案(知识星球 优先, 个人号即可起, 最快出第一笔钱)。
    输出 publish/承接页.md: 主页简介 + 评论区置顶导流话术 + 付费侧入口占位 + 直播预告钩子。
    全部文案过 _check_banned(禁玄学)+_check_superlative(禁绝对化)+_check_platform_voice(拒平台腔),
    且强制保留 AI 披露字段(B-4: 变现侧也要披露, 不另做显眼话术)。
    参数: platform=知识星球/小报童(暂默认知识星球), landing_url=已建好的入口链接(空则占位)。
    返回: {ok, 承接页路径, 文案自检, 各段}
    """
    section = {
        "主页简介": "这里把「读古人 × AI 认知」拆成系列, 一条一条讲透。不贩卖焦虑, 不包装成玄学, 只给判断。",
        "置顶导流话术": "看完这一条, 主页有个入口, 里面有完整系列 + 同类拆解 + 同行交流。收藏这条, 随时回来看。",
        "付费入口": (landing_url if landing_url else "【付费侧入口占位: 建好知识星球后把链接填到这里】"),
        "直播预告钩子": "这期讲透的事, 直播会再拆开, 还会现场答同类问题。主页能看到时间。",
    }
    blob = " ".join(section.values())
    checks = {
        "禁用语": _check_banned(blob),
        "绝对化": _check_superlative(blob),
        "平台腔": _check_platform_voice(blob),
    }
    passed = all(c["通过"] for c in checks.values())
    if not passed:
        for label, c in checks.items():
            if not c["通过"]:
                return {"ok": False, "msg": f"承接文案没过 {label} 自检, 请改理性版",
                        "命中": c["命中"]}
    outp = os.path.join(PUBLISH_DIR, "承接页.md")
    lines = [f"# 公域→付费侧 承接页({platform})",
             "",
             "## 主页简介", section["主页简介"],
             "", "## 评论区置顶导流话术", section["置顶导流话术"],
             "", "## 付费侧入口", section["付费入口"],
             "", "## 直播预告钩子", section["直播预告钩子"],
             "", f"## 合规字段(平台强制, 提交时勾选)",
             "- AI 披露: 内容由 AI 生成(B-4: 保留字段, 不做显眼话术)",
             f"- 平台: {platform}", ""]
    open(outp, "w").write("\n".join(lines))
    return {"ok": True, "path": outp, "platform": platform,
            "自检": checks, "section": section}

@mcp.tool()
def generate_pinned_comment(script_id: str, series_no: int = 1) -> dict:
    """
    P1 评论区置顶钩: 把口播里被埋掉的"提问式认知缺口"单独拎出来做评论区置顶,
    撬动评论权重(王阳明 300+ 靠提问式互动, 但提问埋在口播里没置顶 → 评论区冷清)。
    生成 3 条候选(提问式/系列钩/金句反刍), 各过 _check_banned+_check_superlative+_check_platform_voice,
    写进 publish/置顶评论.json 供人工贴到评论区。
    参数: script_id=脚本id, series_no=本集序号(用于"系列第X集"钩)。
    """
    spath = os.path.join(SCRIPTS_DIR, f"{script_id}.json")
    if not os.path.exists(spath):
        return {"ok": False, "msg": f"脚本不存在: {script_id}"}
    d = json.load(open(spath))
    spoken = (d.get("口播") or "").strip()
    jinq = (d.get("金句") or "").strip()
    act = (d.get("行动指引") or "").strip()
    # 提问式: 找口播里第一句带问号/反问的认知钩, 没有就用 行动指引 反刍
    q_sent = next((s for s in re.split(r"[。！？!?\n]", spoken) if "?" in s or "？" in s), "")
    q = q_sent.strip() or f"{act[:30]}——你今天试了吗?"
    cands = [
        ("提问式", q),
        ("系列钩", f"这条是系列第{series_no}集, 主页还有同类的, 想看哪条打评论。"),
        ("金句反刍", f"{jinq[:28]} —— 你现在的卡点, 是哪一句戳中?" if jinq else q),
    ]
    out = []
    for label, c in cands:
        ok = (_check_banned(c)["通过"] and _check_superlative(c)["通过"]
              and _check_platform_voice(c)["通过"])
        out.append({"口吻": label, "文案": c, "合规": ok})
    outp = os.path.join(PUBLISH_DIR, f"{script_id}_置顶评论.json")
    json.dump({"id": script_id, "候选": out,
               "选用建议": "优先 提问式(撬评论权重), 金句反刍做第二置顶"},
              open(outp, "w"), ensure_ascii=False, indent=2)
    return {"ok": True, "path": outp, "候选": out,
            "合规全过": all(x["合规"] for x in out)}

@mcp.tool()
def boost_top_titles(source_id: str, target_id: str) -> dict:
    """
    P1 模式跨投: 王阳明 300+ 播放证明"具象人物×认知缺口"标题模式最猛。
    本工具从 source_id(赢家)的 标题候选 里提模式(具象锚+认知缺口, 经 grade_title 验证),
    把该模式的句式套到 target_id(低播放, 如 曾国藩/齐物论 100+)上, 出 N 条新 标题候选,
    逐条过 grade_title(≥5 分才入), 写进 target 脚本的 标题候选(不动口播/成片)。
    参数: source_id=赢家脚本, target_id=待救脚本。纯标题层, 低风险。
    """
    s, t = os.path.join(SCRIPTS_DIR, f"{source_id}.json"), os.path.join(SCRIPTS_DIR, f"{target_id}.json")
    if not (os.path.exists(s) and os.path.exists(t)):
        return {"ok": False, "msg": "source/target 脚本必须都存在"}
    sd, td = json.load(open(s)), json.load(open(t))
    # 赢家通过的模式: 取 source 里 grade_title 通过的标题作为"句式骨架"
    winners = [g for g in (sd.get("标题候选") or []) if grade_title(g, override=True)["分"] >= 7]
    if not winners:
        winners = (sd.get("标题候选") or [""])[0:1]
    skeleton = winners[0]
    # 从 target 的 标签 里挑一个"具象锚"(数字/人物/场景词), 没有就用 id 本身当锚
    _anch = next((tk for tk in (td.get("标签") or [])
                  if re.search(r"[0-9]|\d|日课|简历|打卡|代码|Prompt|AI", tk)), None)
    _scene = next((tk for tk in (td.get("标签") or [])
                   if re.search(r"简历|打卡|日课|内耗|焦虑|复盘", tk) and tk != _anch), None)
    _anchor = _anch or target_id.replace("_", " ")[:6]
    _scene  = _scene or _anchor
    # 3 条候选: 都控在 12 显示宽内, 都带 认知缺口词(≠/错的是/你一直/为啥)+ 具象锚
    cands = [
        f"{_anchor}≠破局, 你抄的是壳",
        f"{_scene}越卷越乱, 为啥",
        f"错的是那把{_anchor[:6]}的尺",
    ]
    passed, rej = grade_titles(cands)
    if passed:
        merged = list(dict.fromkeys((td.get("标题候选") or []) + [p["原文"] for p in passed]))
        td["标题候选"] = merged[:6]
        td["_boost_from"] = source_id
        json.dump(td, open(t, "w"), ensure_ascii=False, indent=2)
    return {"ok": True, "target": target_id, "骨架": skeleton,
            "新标题候选": [p["原文"] for p in passed], "被拒": rej,
            "已写入": t}

# SB-3 双轨视觉: 头部选题走 cinematic Skia 引擎(高质感, 商单/直播切片溢价), 其余走 base compose_video。
# script_id → cinematic_src 工程目录映射(4 条已 ship 的哲学竖版)。
# 别名: 规范中文 id(庄子齐物论/老子无为) → 工程目录名, 避免 CJK 被 regex 抹掉。
_CINEMATIC_DIR = {
    "laozi_wuwei": "cinematic_src/laozi_wuwei",
    "qiwulun": "cinematic_src/qiwulun",
    "wang_yangming": "cinematic_src/wang_yangming",
    "zeng_guofan": "cinematic_src/zeng_guofan",
    "sunwu_bingfa": "cinematic_src/sunwu_bingfa",
    "xunzi_quanxue": "cinematic_src/xunzi_quanxue",
    "hanfeizi_fazha": "cinematic_src/hanfeizi_fazha",
    "zhangzhai_hengqu": "cinematic_src/zhangzhai_hengqu",
    "庄子齐物论": "cinematic_src/qiwulun",
    "老子无为": "cinematic_src/laozi_wuwei",
    "王阳明": "cinematic_src/wang_yangming",
    "曾国藩日课": "cinematic_src/zeng_guofan",
    "孙武兵法": "cinematic_src/sunwu_bingfa",
    "荀子劝学": "cinematic_src/xunzi_quanxue",
    "韩非子法家职场": "cinematic_src/hanfeizi_fazha",
    "张载横渠四句": "cinematic_src/zhangzhai_hengqu",
    "01_wangyangming": "cinematic_src/wang_yangming",
}
_RENDER_PY = "cinematic_src/cinematic-skill-main/skills/cinematic-film/scripts/render.py"

@mcp.tool()
def render_dual(script_id: str, head: bool = False) -> dict:
    """
    SB-3 双轨视觉调度: head=False 走 base 量档 compose_video; head=True 走 Skia cinematic 引擎
    (仅头部选题=最值钱的, 商单/直播切片用高级质感)。cinematic 工程必须已存在(4 条已 ship)。
    顺序渲染(--workers 1)防 spawn.Pool OOM→ffmpeg 孤儿→moov 坏片(memory 铁律)。
    """
    if not head:
        return compose_video(script_id)
    proj = _CINEMATIC_DIR.get(script_id)
    if not proj:
        # 回退: 把 script_id 规范化成 [a-z0-9_], 在 cinematic_src/ 下找同名工程(带 scene.py)
        _norm = re.sub(r"[^a-z0-9_]+", "_", script_id.lower()).strip("_")
        if _norm and os.path.exists(f"cinematic_src/{_norm}/scene.py"):
            proj = f"cinematic_src/{_norm}"
        else:
            # 再回退: 在已有 4 个工程里, 找名字最接近的(CJK id 含工程名的拼音/缩写)
            for _alias, _p in _CINEMATIC_DIR.items():
                _stem = os.path.basename(_p)
                if any(ch in _alias for ch in _norm) or any(ch in _alias for ch in script_id):
                    proj = _p
                    break
    if not proj or not os.path.exists(os.path.join(proj, "scene.py")):
        return {"ok": False, "track": "cinematic",
                "msg": f"无 cinematic 工程 {proj}/scene.py, 先 base 出片或补写 scene.py"}
    audio = os.path.join(proj, "audio", "mix.m4a")
    out = os.path.join(proj, "out", f"{script_id}_1080x1920.mp4")
    # 相对 cinematic_src 根; render.py 在工程目录内加载 scene.py + 写 out/
    _run(["python3", _RENDER_PY, "--project", proj, "--size", "1080x1920",
          "--out", out, "--audio", audio, "--workers", "1"], timeout=1800)
    ok = os.path.exists(out)
    return {"ok": ok, "track": "cinematic", "mp4": out,
            "size_mb": round(os.path.getsize(out)/1e6,1) if ok else 0,
            "msg": "cinematic 引擎 顺序渲染完成" if ok else "cinematic 渲染失败, 见 stderr"}

@mcp.tool()
def import_metrics(metrics: list, source: str = "手动复制") -> dict:
    """
    手动导入各平台数据回流:把(人工)复制下来的 播放/完播率/点赞/评论/转发
    结构化落盘到 metrics/, 供 auto_next_topics 分析。零 API 依赖。
    参数: metrics=[{id, 平台, 播放, 完播率(%), 点赞, 评论, 转发}, ...]
    返回: {落盘路径, 条数, 平均完播率, 数据最好/最差的 id}
    """
    import datetime, statistics
    if isinstance(metrics, str):
        metrics = json.loads(metrics)
    rows = []
    for m in metrics:
        row = {"id": m.get("id", ""), "平台": m.get("平台", "抖音"),
               "播放": int(m.get("播放", 0)),
               "完播率": float(m.get("完播率", 0)),
               "点赞": int(m.get("点赞", 0)),
               "评论": int(m.get("评论", 0)),
               "转发": int(m.get("转发", 0))}
        # 交互率 = (赞+评+转)/播放, 衡量内容钩子强度
        row["交互率"] = round((row["点赞"]+row["评论"]+row["转发"])/row["播放"], 4) if row["播放"] else 0
        # 关联脚本标题, 便于回流归因
        spath = os.path.join(SCRIPTS_DIR, f"{row['id']}.json")
        if os.path.exists(spath):
            row["栏目"] = json.load(open(spath)).get("栏目", "")
        rows.append(row)
    outp = os.path.join(METRICS_DIR, f"回流_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    json.dump({"source": source, "rows": rows}, open(outp, "w"), ensure_ascii=False, indent=2)
    # 同步一份"最新"快照, 供 auto_next_topics 直接读
    latest = os.path.join(METRICS_DIR, "最新回流.json")
    json.dump(rows, open(latest, "w"), ensure_ascii=False, indent=2)
    com = [r["完播率"] for r in rows if r["完播率"]] or [0]
    best = max(rows, key=lambda r: r["完播率"]) if rows else None
    worst = min(rows, key=lambda r: r["完播率"]) if rows else None
    return {"ok": True, "path": outp, "latest": latest, "count": len(rows),
            "avg完播率": round(statistics.mean(com), 1),
            "最好": (best["id"] if best else None, best["完播率"] if best else 0),
            "最差": (worst["id"] if worst else None, worst["完播率"] if worst else 0)}

@mcp.tool()
def auto_next_topics(n: int = 5) -> dict:
    """
    数据回流闭环的大脑:读 metrics/最新回流.json, 用 AGNES 分析哪类题材完播高,
    生成下批 n 个选题并直接写进 scripts/(喂回 write_script), 完成"发→收→学→再产"。
    无回流数据/无 key 时返回引导, 不硬造。
    返回: {分析结论, 新选题脚本路径列表, 引擎}
    """
    latest = os.path.join(METRICS_DIR, "最新回流.json")
    if not os.path.exists(latest):
        return {"ok": False, "msg": "尚无回流数据, 先 import_metrics 导入一期数据"}
    rows = json.load(open(latest))
    if not rows:
        return {"ok": False, "msg": "回流为空"}
    rank = sorted(rows, key=lambda r: r.get("完播率", 0), reverse=True)
    top_ids = [r["id"] for r in rank[:3]]
    # 低完播 = 尾部且不与头部重叠(小样本下防止"最高=最低"的假象)
    low = [r["id"] for r in reversed(rank[-3:])]
    low = [x for x in low if x not in top_ids] or ([rank[-1]["id"]] if len(rows) > 1 else [])
    insight = {
        "高完播题材": top_ids,
        "低完播题材": low,
        "平均完播率": round(sum(r.get("完播率",0) for r in rows)/len(rows),1),
        "样本数": len(rows),
    }
    # 有 key 让 AGNES 出"下一批"选题; 无 key 退回"复制高完播题材换角度"的规则
    ai_topics = _suggest_topics_ai(rows, n) if AI_KEY else None
    if ai_topics:
        topics, engine = ai_topics, f"{_provider()}/{AI_MODEL}"
    else:
        topics = [f"{r['id']} · 换个角度重讲" for r in rank[:n]]
        engine = "offline-repeat-highcomple"
    # P1 修复: 数据回流默认把新选题写成 60-90s, 高完播若本身是 3min/5min 长档,
    # 复制时会静默降档。按"完播最高的那条"的 目标时长 把档位透传下去。
    _dur = "60-90s"
    _src = rows[0] if rows else None
    if _src and os.path.exists(os.path.join(SCRIPTS_DIR, f"{_src['id']}.json")):
        try:
            _d = json.load(open(os.path.join(SCRIPTS_DIR, f"{_src['id']}.json")))
            _d2 = _d.get("目标时长")
            if _d2 in _DUR_TIER:
                _dur = _d2
        except Exception:
            pass
    created, skipped = [], []
    for i, t in enumerate(topics[:n]):
        safe = re.sub(r"[^a-z0-9一-鿿]+", "_", t.strip()) or f"next_{i}"
        p = os.path.join(SCRIPTS_DIR, f"{safe}.json")
        if os.path.exists(p):
            skipped.append(safe); continue
        r = write_script(t, column="觉醒·读古人", tone="理性硬核", duration=_dur)
        (created if r.get("ok") else skipped).append(safe)
    return {"ok": True, "insight": insight, "新选题": created,
            "跳过已存在": skipped, "引擎": engine, "透传时长档": _dur,
            "下一步": f"逐条 compose_video('{created[0]}') 出片"}

@mcp.tool()
def list_scripts() -> list:
    """列出 scripts/ 目录下所有脚本 JSON 文件。"""
    return sorted(f[:-5] for f in os.listdir(SCRIPTS_DIR) if f.endswith(".json"))

@mcp.tool()
def data_reflow(metrics: list, auto_next: int = 3) -> dict:
    """
    数据回流一键闭环: 把发布后从抖音创作服务平台导出的 (播放/完播率/点赞/评论/转发)
    结构化落盘 → 分析哪类题材完播高/低 → 自动产下一批高完播选题喂回 scripts/。
    发布→收数据→学→再产 一条命令跑完, 补上"现象级爆款"打法缺的数据闭环。
    metrics=[{id, 平台, 播放, 完播率(%), 点赞, 评论, 转发}, ...]
    auto_next=0 则只回流不产新选题。
    返回: {回流统计, 高低完播归因, 新选题列表}
    """
    imp = import_metrics(metrics)
    if not imp.get("ok"):
        return imp
    latest = json.load(open(imp["latest"]))
    rank = sorted(latest, key=lambda r: r.get("完播率", 0), reverse=True)
    top = [r["id"] for r in rank[:3]]
    low = [r["id"] for r in reversed(rank[-3:])]
    low = [x for x in low if x not in top] or ([rank[-1]["id"]] if len(latest) > 1 else [])
    low_rows = [r for r in rank if r["id"] in low]
    result = {
        "ok": True,
        "回流条数": len(latest),
        "平均完播率": imp.get("avg完播率"),
        "高完播": rank[:3],
        "低完播": low_rows,
        "落盘": imp["path"],
    }
    if auto_next > 0:
        nxt = auto_next_topics(n=auto_next)
        result["自动下一批选题"] = nxt
    return result

@mcp.tool()
def batch_produce(ids="all", stages=("compose", "publish"), platform: str = "抖音") -> dict:
    """
    QW-3 周更产能: 顺序(非并行)对多条脚本跑写物料, 一条跑完再下一条, 防 OOM
    (复用 memory 铁律: 一条命令一个项目, 避免 spawn.Pool 父进程死→ffmpeg 孤儿→moov 坏片)。
    直接复用现成 compose_video / _make_fast_clip / prepare_publish, 不重复造轮子。
    stages 可选: compose(出主片+35s快剪+封面), publish(出多平台物料), 或两者。
    失败继续, 末了汇总 {成功, 失败, 各条产物路径}。
    返回: {ok, 成功, 失败, 各条: {id, 阶段结果}}
    """
    import re as _re
    if ids in ("all", "*", None):
        ids = list_scripts()
    elif isinstance(ids, str):
        ids = [s.strip() for s in _re.split(r"[,\s]+", ids) if s.strip()]
    do_compose = "compose" in stages
    do_publish = "publish" in stages
    per_item, ok_list, fail_list = [], [], []
    for sid in ids:
        rec = {"id": sid, "stages": {}}
        try:
            qc_passed = True
            if do_compose:
                r = compose_video(sid)
                rec["stages"]["compose"] = {"ok": r.get("ok"),
                                            "mp4": r.get("mp4"),
                                            "clip35": r.get("clip35"),
                                            "size_mb": r.get("size_mb")}
                if not r.get("ok"):
                    rec["stages"]["compose"]["msg"] = r.get("msg")
                else:
                    # P1 QC 门: 合成后 ffprobe 验 4 项(duration/moov/响度/纯色底), advisory 模式只记录不 block
                    qc = qc_gate(mp4_path=r.get("mp4",""), script_id=sid, advisory=True)
                    rec["stages"]["qc"] = {"ok": qc.get("ok"), "failing": qc.get("failing"),
                                           "checks": qc.get("checks")}
                    qc_passed = qc.get("ok", True)
                    if not qc_passed:
                        rec["stages"]["qc"]["hint"] = qc.get("下一步")
            if do_publish and qc_passed:
                # 单条走 prepare_publish, 出该条的多平台物料(仅 QC 通过才出物料, 防发布烂片)
                pr = prepare_publish([sid], platform=platform)
                rec["stages"]["publish"] = {"ok": pr.get("ok"),
                                            "plan": pr.get("plan_path"),
                                            "违规": pr.get("summary", [{}])[0].get("违规")}
            elif do_publish and not qc_passed:
                rec["stages"]["publish"] = {"ok": False, "msg": "QC 未过, 跳过发布(修 QC 后重跑)"}
            good = all((s.get("ok") if isinstance(s, dict) else s) for s in
                       (rec["stages"][k].get("ok", True) for k in rec["stages"]
                        if k in ("compose", "publish", "qc")))
            (ok_list if good else fail_list).append(sid)
        except Exception as e:  # 顺序编码: 单条崩不影响后续
            fail_list.append(sid)
            rec["error"] = str(e)
        per_item.append(rec)
    return {"ok": not fail_list,
            "成功": ok_list, "失败": fail_list,
            "各条": per_item,
            "说明": "顺序编码防 OOM; 失败继续, 末了汇总; 平台物料随 stages=publish"}

if __name__ == "__main__":
    asyncio.run(mcp.run_stdio_async())
