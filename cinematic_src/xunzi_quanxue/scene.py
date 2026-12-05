"""荀子劝学 v3 — 8 takes, night look, 持续积累/复盘/精进.
Dense composition (matches the OLD zeng_guofan / wang_yangming standard):
every take carries a PaperDoc or dense Card plus 1-2 Stamps/PenMarks layered with
small offsets + rotation, so each take reads paper-textured and ink-annotated, not a
bare big-text on a dark panel. Overlap fix: every item clears via t_out at the next
take boundary; each take's camera key sits on its real narration-line start.
"""
from engine import (
    Film, BigText, Card, PaperDoc, StringLine,
    Stamp, PenMark, Counter, WHITE, MUSTARD, HILITE, RUST,
)

# Take structure. L(i) = start of narration line i. Clear a take's items right before its successor.
TAKES = [
    ("daka",     1, 5),
    ("quanxue",  6, 10),
    ("koubu",    11, 15),
    ("ji",       16, 20),
    ("zhensu",   21, 25),
    ("jixiang",  26, 30),
    ("fukuan",   31, 35),
    ("close",    36, 45),
]


def _clear(doc, take, nxt):
    """t_out that fades out fully BEFORE the next take opens. Item.fade tail is 0.6s
    (engine.py), so start 3.0s early -> completes at L(nxt)-2.4, a 2.4s clean gap before
    the next item's t_in=L(nxt)-0.1. Old 0.15s margin overlapped outgoing fade tail with the
    incoming type-in for ~0.5s -> on-screen big-text overlap."""
    return doc.L(nxt) - 3.0 if nxt else None


def build_film(doc):
    L, E, W = doc.L, doc.E, doc.W
    film = Film(doc.duration, fps=30, look="night")
    film.drift_bound = 500  # bounded per-shot pan-in (verified in-frame on big-text shots)
    names = {n: (a, b) for n, a, b in TAKES}

    # T01_daka: 打卡≠学习 — L1-L5. PaperDoc board + rolling day counter + struck card.
    t1 = L(1)
    c1 = _clear(doc, "daka", names["quanxue"][0])
    film.add(PaperDoc(0, -1250, 2200, 560, rot=-1.2, t_in=t1 + 0.3, t_out=c1,
                      header=[("打卡", 84, "serif"),("第 0 天", 56, "mono")],
                      rows=8, pin=True, seed=21, row_start=0.34))
    film.add(Stamp("打卡", 2400, -1150, 180, rot=-8, t_in=t1 + 0.5, t_out=c1, rgb=MUSTARD))
    film.cue("boom", t1 + 0.1, gain=0.3)

    t2 = L(4)
    film.add(BigText("打卡", 0, -1100, 640, t2 - 0.1, t_out=c1,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Counter(2380, -1150, 240, 300, t2 + 0.4, t_out=c1,
                     prefix="第", suffix="天", rgb=HILITE))
    film.add(Card(-60, -200, 3000, 520, t2 + 0.6, t_out=c1,
                  title="打卡 ≠ 学习", lines=("数字在涨", "但你有没有变？"),
                  accent=RUST, rot=-1.5, title_size=140))
    film.add(PenMark("strike", 1450, 120, 2400, 90, t_in=t2 + 1.1, t_out=c1, rgb=RUST))
    film.cue("boom", t2 + 0.4, gain=0.3)

    # T02_quanxue: 学，是化 — L6-L10. 劝学 paper + 已 seal + 学不可以已 big text.
    t3 = L(6)
    c2 = _clear(doc, "quanxue", names["koubu"][0])
    film.add(PaperDoc(0, -200, 2400, 620, rot=1.0, t_in=t3 + 0.4, t_out=c2,
                      header=[("荀子·劝学", 80, "serif"),("开篇", 56, "mono")],
                      sentence="学不可以已",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=33))
    film.add(Stamp("学", 2450, 120, 200, rot=8, t_in=t3 + 0.9, t_out=c2, rgb=RUST))
    film.cue("riser", t3, dur=0.8)

    t4 = L(10)
    film.add(BigText("学不可以已", 0, -1100, 680, t4 - 0.1, t_out=c2,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t4 + 0.1, gain=0.35)

    # T03_koubu: 学，不可以止 — L11-L5. 已=止 card + 不停 big text + 已 seal.
    t5 = L(11)
    c3 = _clear(doc, "koubu", names["ji"][0])
    film.add(PaperDoc(-100, -1300, 2000, 560, rot=1.4, t_in=t5 + 0.3, t_out=c3,
                      header=[("劝学", 80, "serif"),("已", 56, "mono")],
                      sentence="学不可以已",
                      sentence_row=6, sentence_size=90,
                      rows=10, pin=True, seed=44, row_start=0.34))
    film.add(Stamp("已", -2100, -1300, 170, rot=-9, t_in=t5 + 0.7, t_out=c3, rgb=MUSTARD))
    film.cue("boom", t5 + 0.1, gain=0.3)

    t6 = L(13)
    film.add(BigText("不停", 0, -1100, 700, t6 - 0.1, t_out=c3,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Card(0, -150, 3000, 520, t6 + 0.4, t_out=c3,
                  title="已 = 止", lines=("学，不可以止", "你停了，就退步了"),
                  accent=HILITE, rot=-1.0, title_size=150))
    film.add(PenMark("underline", 1500, -380, 2200, 90, t_in=t6 + 1.0, t_out=c3, rgb=HILITE))
    film.cue("riser", t6, dur=0.8)

    # T04_ji: 不积跬步，无以至千里 — L16-L20. 跬步→千里 paper + line + strike + 里 counter.
    t7 = L(16)
    c4 = _clear(doc, "ji", names["zhensu"][0])
    film.add(PaperDoc(0, -1100, 2200, 560, rot=-1.2, t_in=t7 + 0.3, t_out=c4,
                      header=[("不积跬步", 84, "serif"),("无以至千里", 56, "mono")],
                      rows=8, pin=True, seed=55, row_start=0.34))
    film.add(Stamp("千里", 2350, -1100, 160, rot=7, t_in=t7 + 0.8, t_out=c4, rgb=RUST))
    film.cue("boom", t7 + 0.1, gain=0.3)

    t8 = L(19)
    film.add(StringLine((-400, 1500), (3200, 1000), t8 + 0.5, t_out=c4, dur=1.0, pins=True))
    film.add(PenMark("strike", 400, 600, 2200, 80, t_in=t8 + 0.7, t_out=c4, rgb=RUST))
    film.add(Counter(2400, 300, 260, 1, t8 + 0.5, t_out=c4, prefix="跬步", suffix="·里", rgb=HILITE))
    film.cue("riser", t8, dur=0.8)

    # T05_zhensu: 锲而不舍，金石可镂 — L21-L25. 锲而不舍 card + 金石可镂 paper + 金石 seal.
    t9 = L(21)
    c5 = _clear(doc, "zhensu", names["jixiang"][0])
    film.add(PaperDoc(-120, -1250, 2000, 560, rot=1.4, t_in=t9 + 0.3, t_out=c5,
                      header=[("锲而不舍", 80, "serif"),("金石可镂", 56, "mono")],
                      rows=9, pin=True, seed=66, row_start=0.34))
    film.add(Counter(2450, -1250, 260, 3, t9 + 0.4, t_out=c5, prefix="", suffix="天", rgb=RUST))
    film.cue("boom", t9 + 0.1, gain=0.3)

    t10 = L(24)
    film.add(Card(0, -200, 3000, 520, t10 + 0.4, t_out=c5,
                  title="锲而不舍", lines=("金石可镂", "不放手才刻得动"),
                  accent=HILITE, rot=1.0, title_size=150))
    film.add(Stamp("金石", 2400, -40, 190, rot=-7, t_in=t10 + 0.9, t_out=c5, rgb=RUST))
    film.add(BigText("金石可镂", 0, -1050, 680, t10 - 0.1, t_out=c5,
                     bar=HILITE, type_on=0.6, rgb=WHITE, shadow=False))
    film.cue("boom", t10 + 0.1, gain=0.35)

    # T06_jixiang: 积善成德 — L26-L30. 积善成德 big + 德 seal + 积善成德 paper + underline.
    t11 = L(26)
    c6 = _clear(doc, "jixiang", names["fukuan"][0])
    film.add(BigText("积善成德", 0, -1100, 680, t11 - 0.1, t_out=c6,
                     bar=MUSTARD, type_on=0.6, rgb=WHITE, shadow=False))
    film.add(PaperDoc(0, -180, 2300, 580, rot=-1.0, t_in=t11 + 0.4, t_out=c6,
                      header=[("积善成德", 80, "serif"),("而神明自得", 56, "mono")],
                      sentence="而神明自得",
                      sentence_row=6, sentence_size=90,
                      rows=10, pin=True, seed=77))
    film.add(Stamp("德", 2450, 350, 200, rot=8, t_in=t11 + 0.9, t_out=c6, rgb=MUSTARD))
    film.cue("boom", t11 + 0.1, gain=0.35)

    t12 = L(30)
    film.add(PenMark("underline", 400, 200, 2200, 80, t_in=t12 + 0.3, t_out=c6, rgb=MUSTARD))
    film.cue("riser", t12, dur=0.8)

    # T07_fukuan: 复盘 — L31-L35. 复盘 card + 复盘 seal + 回头看 paper + strike.
    t13 = L(31)
    c7 = _clear(doc, "fukuan", names["close"][0])
    film.add(PaperDoc(0, -1250, 2200, 560, rot=1.2, t_in=t13 + 0.3, t_out=c7,
                      header=[("复盘", 84, "serif"),("回头看", 56, "mono")],
                      rows=8, pin=True, seed=88, row_start=0.34))
    film.add(Stamp("复盘", 2400, -1200, 190, rot=-8, t_in=t13 + 0.6, t_out=c7, rgb=MUSTARD))
    film.cue("boom", t13 + 0.1, gain=0.3)

    t14 = L(33)
    film.add(Card(0, -150, 3000, 520, t14 + 0.4, t_out=c7,
                  title="复盘", lines=("不是打卡", "是回头看"),
                  accent=HILITE, rot=-1.0, title_size=150))
    film.add(PenMark("strike", 400, 600, 2200, 80, t_in=t14 + 0.6, t_out=c7, rgb=RUST))
    film.add(Counter(2400, 300, 240, 1, t14 + 0.5, t_out=c7, prefix="明天", suffix="调", rgb=RUST))
    film.cue("boom", t14, gain=0.2)

    # T08_close: 打卡的尽头，是化 — L36-L45. 学不可以已 paper + 化 big + 化 seal.
    t15 = L(36)
    c8 = _clear(doc, "close", None)
    film.add(PaperDoc(0, -1300, 2200, 560, rot=-1.2, t_in=t15 + 0.3, t_out=c8,
                      header=[("荀子·劝学", 80, "serif"),("学不可以已", 56, "mono")],
                      rows=9, pin=True, seed=99, row_start=0.34))
    film.add(Stamp("荀子", 2450, -1200, 180, rot=7, t_in=t15 + 0.6, t_out=c8, rgb=MUSTARD))
    film.cue("boom", t15 + 0.3, gain=0.2)

    t16 = L(41)
    film.add(BigText("化", 0, -1000, 760, t16 - 0.1, t_out=c8,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Stamp("化", 2400, -850, 220, rot=-8, t_in=t16 + 0.5, t_out=c8, rgb=MUSTARD))
    film.cue("riser", t16, dur=1.0)

    t17 = L(44)
    film.add(Card(0, -150, 2800, 500, t17 + 0.3, t_out=c8,
                  title="别数天数", lines=("数你长出来的", "那个东西"),
                  accent=HILITE, rot=0, title_size=140))
    film.add(PenMark("underline", 400, 200, 2200, 80, t_in=t17 + 0.5, t_out=c8, rgb=MUSTARD))

    # Camera keys on each take's REAL start line.
    film.shot(t1, 0, -300, 0.85)
    film.shot(t3, 100, -200, 1.0)
    film.shot(t5, 0, -200, 0.95)
    film.shot(t9, 0, -300, 0.85)
    film.shot(t13, 0, -100, 1.0)
    film.shot(t15, 0, -200, 0.9)

    film.fade_in = 0.5
    film.fade_out = 1.5
    film.room_tone = [[0, film.duration]]
    return film
