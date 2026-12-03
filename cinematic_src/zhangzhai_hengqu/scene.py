"""张载横渠四句 v3 — 7 takes, night look, 士人担当.
The 古语 spine drives the camera: 立心/立命 (T03), 继学/开太平 (T06), 判断力 (T04/T07).
Overlap fix: every item clears via t_out at the next take boundary; each take's
camera key sits on its real narration-line start."""
from engine import (
    Film, BigText, Card, PaperDoc, StringLine,
    Stamp, PenMark, Counter, WHITE, MUSTARD, HILITE, RUST,
)

# Take structure. L(i) = start of narration line i. Clear a take's items right before its successor.
TAKES = [
    ("open",    1, 5),
    ("decor",   6, 10),
    ("lixin",   11, 14),
    ("judge",   15, 19),
    ("destiny", 20, 24),
    ("xinxue",  25, 28),
    ("close",   29, 35),
]


def _clear(doc, take, nxt):
    """t_out that fades out fully BEFORE the next take opens. Item.fade tail is 0.6s
    (engine.py), so start 3.0s early -> completes at L(nxt)-2.4, a 2.4s clean gap before
    the next item's t_in=L(nxt)-0.1. Old 0.15s margin overlapped outgoing fade tail with
    the incoming type-in -> on-screen big-text overlap."""
    return doc.L(nxt) - 3.0 if nxt else None


def build_film(doc):
    L, E, W = doc.L, doc.E, doc.W
    film = Film(doc.duration, fps=30, look="night")
    film.drift_bound = 500  # bounded per-shot pan-in (verified in-frame on big-text shots)
    names = {n: (a, b) for n, a, b in TAKES}

    # T01_open: 工具化危机 — L1-L5
    t1 = L(1)
    c1 = _clear(doc, "open", names["decor"][0])
    film.add(BigText("工具化", 0, -1100, 700, t1 - 0.1, t_out=L(4) - 0.8,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Counter(2400, 200, 240, 90, t1 + 0.5, t_out=c1, prefix="回音 ", suffix="", rgb=RUST))
    film.add(Stamp("0", 2400, 500, 150, rot=-8, t_in=t1 + 0.7, t_out=c1, rgb=RUST))
    film.cue("boom", t1 + 0.1, gain=0.3)

    t2 = L(4)
    film.add(BigText("被工具化", 0, -1100, 640, t2 - 0.1, t_out=L(5) - 0.8,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t2 + 0.1, gain=0.3)

    # T02_decor: 装饰品 — L6-L10
    t3 = L(6)
    c2 = _clear(doc, "decor", names["lixin"][0])
    film.add(Card(0, -200, 3000, 500, t3 + 0.4, t_out=c2,
                  title="挂在书房", lines=("横渠四句", "自我感动"),
                  accent=RUST, rot=-1.5, title_size=160))
    film.cue("boom", t3 + 0.4, gain=0.3)

    t4 = L(10)
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t4 + 0.4, t_out=c2,
                      header=[("张载", 80, "serif"),("AI时代", 56, "mono")],
                      sentence="最硬的生存逻辑",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=33))
    film.cue("riser", t4, dur=0.8)

    # T03_lixin: 为天地立心·为生民立命 — L11-L14
    t5 = L(11)
    c3 = _clear(doc, "lixin", names["judge"][0])
    film.add(BigText("为天地立心", 0, -1100, 660, t5 - 0.1, t_out=L(12) - 0.8,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Stamp("立心", 2400, 200, 200, rot=8, t_in=t5 + 0.6, t_out=c3, rgb=MUSTARD))
    film.cue("boom", t5 + 0.1, gain=0.35)

    t6 = L(12)
    film.add(BigText("为生民立命", 0, -1100, 660, t6 - 0.1, t_out=c3,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t6 + 0.1, gain=0.3)

    # T04_judge: 判断力护城河 — L15-L19
    t7 = L(15)
    c4 = _clear(doc, "judge", names["destiny"][0])
    film.add(BigText("手速无意义", 0, -1100, 620, t7 - 0.1, t_out=L(16) - 0.8,
                     bar=RUST, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Counter(2400, 200, 240, 90, t7 + 0.5, t_out=c4, prefix="快 ", suffix="", rgb=RUST))
    film.cue("boom", t7 + 0.1, gain=0.3)

    t8 = L(16)
    film.add(PaperDoc(0, -250, 2400, 600, rot=-1.0, t_in=t8 + 0.4, t_out=L(17) - 0.8,
                      header=[("护城河", 80, "serif"),("判断力", 56, "mono")],
                      sentence="你的判断力才有意义",
                      sentence_row=6, sentence_size=96,
                      rows=12, pin=True, seed=44))
    film.cue("riser", t8, dur=0.8)

    t9 = L(17)
    film.add(Counter(0, 900, 480, 160, t9 + 0.3, t_out=c4, prefix="", suffix="份方案", rgb=HILITE))
    film.cue("boom", t9 + 0.3, gain=0.25)

    # T05_destiny: 命运=KPI — L20-L24
    t10 = L(20)
    c5 = _clear(doc, "destiny", names["xinxue"][0])
    film.add(Card(0, -200, 3000, 500, t10 + 0.4, t_out=c5,
                  title="焦虑的根", lines=("被替代", "≠ 命运"),
                  accent=RUST, rot=1.5, title_size=150))
    film.cue("boom", t10 + 0.4, gain=0.3)

    t11 = L(23)
    film.add(BigText("命运=KPI", 0, -1100, 620, t11 - 0.1, t_out=c5,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(StringLine((-400, 1500), (3200, 1000), t11 + 0.5, t_out=c5, dur=1.0, pins=True))
    film.cue("boom", t11 + 0.1, gain=0.3)

    # T06_xinxue: 继绝学·开太平 — L25-L28
    t12 = L(25)
    c6 = _clear(doc, "xinxue", names["close"][0])
    film.add(Card(0, -200, 3000, 480, t12 + 0.4, t_out=L(27) - 0.8,
                  title="不是玄学", lines=("这是", "心学"),
                  accent=HILITE, rot=-1.0, title_size=160))
    film.cue("boom", t12 + 0.4, gain=0.3)

    t13 = L(27)
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t13 + 0.4, t_out=c6,
                      header=[("张载", 80, "serif"),("横渠四句", 56, "mono")],
                      sentence="继绝学 · 开太平",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=55))
    film.cue("riser", t13, dur=0.8)

    t14 = L(28)
    film.add(BigText("为万世开太平", 0, -1100, 600, t14 - 0.1, t_out=c6,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t14 + 0.1, gain=0.35)

    # T07_close: 把判断力扛在肩上 — L29-L35
    t15 = L(29)
    c7 = _clear(doc, "close", None)
    film.add(Card(0, -300, 2800, 500, t15 + 0.3, t_out=L(33) - 0.8,
                  title="今晚", lines=("关掉手机", "写下被忽略的真实问题"),
                  accent=HILITE, rot=0, title_size=150))
    film.cue("boom", t15 + 0.3, gain=0.2)

    t16 = L(32)
    film.add(PenMark("strike", 400, 200, 2200, 80, t_in=t16 + 0.3, t_out=c7, rgb=RUST))
    film.add(PenMark("strike", 400, 400, 2200, 80, t_in=t16 + 0.6, t_out=c7, rgb=RUST))
    film.cue("boom", t16, gain=0.2)

    t17 = L(34)
    film.add(BigText("把判断力", 0, -900, 560, t17 - 0.1, t_out=c7,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(BigText("扛在肩上", 0, -100, 520, t17 + 0.5, t_out=c7,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(PenMark("underline", 400, 500, 2200, 80, t_in=t17 + 0.8, t_out=c7, rgb=MUSTARD))
    film.cue("riser", t17, dur=1.0)

    # Camera keys on each take's REAL start line.
    film.shot(t1, 0, -300, 0.85)
    film.shot(t3, 100, -200, 1.0)
    film.shot(t5, 0, -200, 0.95)
    film.shot(t7, 0, -300, 0.85)
    film.shot(t10, 0, -100, 1.0)
    film.shot(t12, 0, -200, 0.9)
    film.shot(t15, 0, -200, 0.95)

    film.fade_in = 0.5
    film.fade_out = 1.5
    film.room_tone = [[0, film.duration]]
    return film
