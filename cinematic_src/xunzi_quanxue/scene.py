"""荀子劝学 v3 — 8 takes, night look, 持续积累/复盘/精进.
Overlap fix: every item clears via t_out at the next take boundary; each take's
camera key sits on its real narration-line start (labels were drifting before)."""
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

    # T01_daka: 打卡≠学习 — L1-L5
    t1 = L(1)
    c1 = _clear(doc, "daka", names["quanxue"][0])
    film.add(BigText("打卡", 0, -1100, 700, t1 - 0.1, t_out=L(4) - 0.8,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Counter(2400, -200, 260, 90, t1 + 0.5, t_out=c1, prefix="第", suffix="天", rgb=HILITE))
    film.cue("boom", t1 + 0.1, gain=0.3)

    t2 = L(4)
    film.add(Card(0, -200, 3000, 500, t2 + 0.4, t_out=c1,
                  title="打卡", lines=("≠ 学习", "数字在涨"),
                  accent=RUST, rot=-1.5, title_size=160))
    film.cue("boom", t2 + 0.4, gain=0.3)

    # T02_quanxue: 学，是化 — L6-L10
    t3 = L(6)
    c2 = _clear(doc, "quanxue", names["koubu"][0])
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t3 + 0.4, t_out=c2,
                      header=[("荀子", 80, "serif"),("《劝学》", 56, "mono")],
                      sentence="学不可以已",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=33))
    film.cue("riser", t3, dur=0.8)

    t4 = L(10)
    film.add(BigText("学不可以已", 0, -1100, 680, t4 - 0.1, t_out=c2,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t4 + 0.1, gain=0.35)

    # T03_koubu: 学，不可以止 — L11-L15
    t5 = L(11)
    c3 = _clear(doc, "koubu", names["ji"][0])
    film.add(BigText("不停", 0, -1100, 700, t5 - 0.1, t_out=c3,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Counter(2400, -200, 260, 90, t5 + 0.5, t_out=c3, prefix="退", suffix="", rgb=RUST))
    film.cue("boom", t5 + 0.1, gain=0.3)

    t6 = L(13)
    film.add(PaperDoc(0, -250, 2400, 600, rot=-1.0, t_in=t6 + 0.4, t_out=c3,
                      header=[("劝学", 80, "serif"),("已", 56, "mono")],
                      sentence="已 = 止",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=44))
    film.cue("riser", t6, dur=0.8)

    # T04_ji: 不积跬步，无以至千里 — L16-L20
    t7 = L(16)
    c4 = _clear(doc, "ji", names["zhensu"][0])
    film.add(BigText("千里", 0, -1100, 700, t7 - 0.1, t_out=c4,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Counter(2400, -200, 260, 90, t7 + 0.5, t_out=c4, prefix="", suffix="里", rgb=HILITE))
    film.cue("boom", t7 + 0.1, gain=0.3)

    t8 = L(19)
    film.add(StringLine((-400, 1500), (3200, 1000), t8 + 0.5, t_out=c4, dur=1.0, pins=True))
    film.add(PenMark("strike", 400, 600, 2200, 80, t_in=t8 + 0.6, t_out=c4, rgb=RUST))
    film.cue("riser", t8, dur=0.8)

    # T05_zhensu: 锲而不舍，金石可镂 — L21-L25
    t9 = L(21)
    c5 = _clear(doc, "zhensu", names["jixiang"][0])
    film.add(Counter(2400, -200, 260, 90, t9 - 0.1, t_out=c5, prefix="", suffix="天", rgb=RUST))
    film.add(Card(0, -200, 3000, 500, t9 + 0.4, t_out=c5,
                  title="锲而不舍", lines=("金石可镂", "不放手才刻得动"),
                  accent=HILITE, rot=1.0, title_size=150))
    film.cue("boom", t9 + 0.4, gain=0.3)

    t10 = L(24)
    film.add(BigText("金石可镂", 0, -1100, 680, t10 - 0.1, t_out=c5,
                     bar=HILITE, type_on=0.6, rgb=WHITE, shadow=False))
    film.cue("boom", t10 + 0.1, gain=0.35)

    # T06_jixiang: 积善成德 — L26-L30
    t11 = L(26)
    c6 = _clear(doc, "jixiang", names["fukuan"][0])
    film.add(BigText("积善成德", 0, -1100, 680, t11 - 0.1, t_out=c6,
                     bar=MUSTARD, type_on=0.6, rgb=WHITE, shadow=False))
    film.cue("boom", t11 + 0.1, gain=0.35)

    t12 = L(30)
    film.add(StringLine((-400, 1500), (3200, 1000), t12 + 0.5, t_out=c6, dur=1.0, pins=True))
    film.add(PenMark("underline", 400, 200, 2200, 80, t_in=t12 + 0.3, t_out=c6, rgb=MUSTARD))
    film.cue("riser", t12, dur=0.8)

    # T07_fukuan: 复盘 — L31-L35
    t13 = L(31)
    c7 = _clear(doc, "fukuan", names["close"][0])
    film.add(Card(0, -200, 3000, 500, t13 + 0.4, t_out=c7,
                  title="复盘", lines=("不是打卡", "是回头看"),
                  accent=HILITE, rot=-1.0, title_size=160))
    film.add(Stamp("复盘", 2400, 200, 200, rot=8, t_in=t13 + 0.6, t_out=c7, rgb=MUSTARD))
    film.cue("boom", t13 + 0.4, gain=0.3)

    t14 = L(35)
    film.add(PenMark("strike", 400, 600, 2200, 80, t_in=t14 + 0.3, t_out=c7, rgb=RUST))
    film.add(Counter(2400, -200, 260, 90, t14 + 0.3, t_out=c7, prefix="明天", suffix="调", rgb=RUST))
    film.cue("boom", t14, gain=0.2)

    # T08_close: 打卡的尽头，不是勤奋，是化 — L36-L45
    t15 = L(36)
    c8 = _clear(doc, "close", None)
    film.add(Card(0, -300, 2800, 500, t15 + 0.3, t_out=c8,
                  title="学不可以已", lines=("别数天数", "数你长出来的"),
                  accent=HILITE, rot=0, title_size=140))
    film.cue("boom", t15 + 0.3, gain=0.2)

    t16 = L(41)
    film.add(BigText("化", 0, -1100, 760, t16 - 0.1, t_out=c8,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Stamp("化", 2400, 200, 220, rot=-8, t_in=t16 + 0.5, t_out=c8, rgb=MUSTARD))
    film.cue("riser", t16, dur=1.0)

    t17 = L(44)
    film.add(PenMark("underline", 400, 200, 2200, 80, t_in=t17 + 0.3, t_out=c8, rgb=MUSTARD))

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
