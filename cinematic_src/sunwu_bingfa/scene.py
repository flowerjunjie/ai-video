"""孙武兵法 v3 — 8 takes, night look, 孙子兵法 applied to job-hunting anxiety.
Overlap fix: every item clears via t_out at the next take boundary; each take's
camera key sits on its real narration-line start (labels were drifting before)."""
from engine import (
    Film, BigText, Card, PaperDoc, StringLine,
    Stamp, PenMark, Counter, WHITE, MUSTARD, HILITE, RUST,
)

# Take structure. L(i) = start of narration line i. Clear a take's items right before its successor.
TAKES = [
    ("pain",    1, 5),
    ("guyu",    6, 10),
    ("wu",      11, 15),
    ("shuapi",  16, 20),
    ("zhuanzhu", 21, 25),
    ("huoqu",   26, 30),
    ("xingdong", 31, 35),
    ("close",   36, 42),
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

    # T01_pain: 投了50份简历全没回 — L1-L5
    t1 = L(1)
    c1 = _clear(doc, "pain", names["guyu"][0])
    film.add(BigText("50份简历", 0, -1100, 700, t1 - 0.1, t_out=c1,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Counter(2400, 200, 240, 50, t1 + 0.5, t_out=c1, prefix="", suffix="份", rgb=WHITE))
    film.cue("boom", t1 + 0.1, gain=0.3)

    t2 = L(2)
    film.add(Card(0, -200, 3000, 500, t2 + 0.4, t_out=c1,
                  title="别怪行业", lines=("冷漠", "不是你不够好"),
                  accent=RUST, rot=-1.5, title_size=140))
    film.add(Stamp("错", 2400, 200, 200, rot=8, t_in=t2 + 0.8, t_out=c1, rgb=RUST))
    film.cue("boom", t2 + 0.4, gain=0.3)

    t3 = L(3)
    film.add(PenMark("strike", 400, 1000, 2200, 80, t_in=t3 + 0.3, t_out=c1, rgb=RUST))
    film.cue("boom", t3, gain=0.2)

    t4 = L(4)
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t4 + 0.4, t_out=c1,
                      header=[("简历", 80, "serif"),("动词", 56, "mono")],
                      sentence="参与  协助",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=33))
    film.cue("riser", t4, dur=0.8)

    # T02_guyu: 古人有句话 — L6-L10
    t5 = L(6)
    c2 = _clear(doc, "guyu", names["wu"][0])
    film.add(Stamp("古人", 2400, 200, 200, rot=-8, t_in=t5 + 0.3, t_out=c2, rgb=MUSTARD))
    film.cue("boom", t5 + 0.1, gain=0.25)

    t6 = L(7)
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t6 + 0.4, t_out=c2,
                      header=[("古语", 80, "serif"),("成于务", 56, "mono")],
                      sentence="事者，成于务",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=34))
    film.cue("riser", t6, dur=0.8)

    t7 = L(9)
    film.add(BigText("屈", 0, -200, 620, t7 + 0.5, t_out=c2,
                     bar=RUST, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Stamp("意志", 2400, 200, 200, rot=8, t_in=t7 + 0.8, t_out=c2, rgb=RUST))
    film.cue("boom", t7 + 0.1, gain=0.3)

    # T03_wu: 把协助改一句 — L11-L15
    t8 = L(11)
    c3 = _clear(doc, "wu", names["shuapi"][0])
    film.add(BigText("协助→", 0, -1100, 700, t8 - 0.1, t_out=c3,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t8 + 0.1, gain=0.3)

    t9 = L(12)
    film.add(Card(0, -200, 3000, 500, t9 + 0.4, t_out=c3,
                  title="独立负责", lines=("某个模块", "效率提升 20%"),
                  accent=HILITE, rot=-1.0, title_size=160))
    film.cue("boom", t9 + 0.4, gain=0.3)

    t10 = L(13)
    film.add(Counter(2400, 200, 300, 60, t10 + 0.5, t_out=c3, prefix="", suffix="%",
                     caption="效率提升", rgb=MUSTARD))
    film.add(BigText("这就是务", 0, -200, 480, t10 + 1.4, t_out=c3,
                     bar=HILITE, type_on=0.4, rgb=WHITE, shadow=False))
    film.cue("riser", t10, dur=0.8)

    # T04_shuapi: 刷手机没收获 — L16-L20
    t11 = L(16)
    c4 = _clear(doc, "shuapi", names["zhuanzhu"][0])
    film.add(Card(0, -200, 3000, 500, t11 + 0.4, t_out=c4,
                  title="刷手机", lines=("两小时", "没有收获"),
                  accent=RUST, rot=1.0, title_size=140))
    film.cue("boom", t11 + 0.4, gain=0.3)

    t12 = L(18)
    film.add(BigText("切碎", 0, -200, 620, t12 + 0.5, t_out=c4,
                     bar=RUST, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t12 + 0.1, gain=0.3)

    t13 = L(20)
    film.add(Stamp("掌控", 2400, 200, 200, rot=-8, t_in=t13 + 0.5, t_out=c4, rgb=RUST))
    film.cue("riser", t13, dur=0.8)

    # T05_zhuanzhu: 心无旁骛 — L21-L25
    t14 = L(21)
    c5 = _clear(doc, "zhuanzhu", names["huoqu"][0])
    film.add(PaperDoc(0, -250, 2400, 600, rot=-1.0, t_in=t14 + 0.4, t_out=c5,
                      header=[("古语", 80, "serif"),("修身", 56, "mono")],
                      sentence="心无旁骛",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=44))
    film.cue("riser", t14, dur=0.8)

    t15 = L(23)
    film.add(BigText("设计环境", 0, -200, 560, t15 + 0.5, t_out=c5,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t15 + 0.1, gain=0.3)

    t16 = L(24)
    film.add(Stamp("锁起来", 2400, 200, 220, rot=8, t_in=t16 + 0.5, t_out=c5, rgb=MUSTARD))
    film.cue("boom", t16 + 0.3, gain=0.3)

    t17 = L(25)
    film.add(BigText("碎片→完整", 0, -200, 480, t17 + 0.3, t_out=c5,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("riser", t17, dur=0.8)

    # T06_huoqu: 灰度模式夺回节奏 — L26-L30
    t18 = L(26)
    c6 = _clear(doc, "huoqu", names["xingdong"][0])
    film.add(BigText("灰度", 0, -1100, 700, t18 - 0.1, t_out=c6,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t18 + 0.1, gain=0.3)

    t19 = L(27)
    film.add(Card(0, -200, 3000, 500, t19 + 0.4, t_out=c6,
                  title="发呆", lines=("十分钟", "观察内心"),
                  accent=HILITE, rot=-1.0, title_size=140))
    film.add(Counter(2400, 200, 240, 10, t19 + 0.8, t_out=c6, prefix="", suffix="分钟",
                     caption="强制自己", rgb=WHITE))
    film.cue("boom", t19 + 0.4, gain=0.3)

    t20 = L(28)
    film.add(PenMark("underline", 400, 1000, 2200, 80, t_in=t20 + 0.3, t_out=c6, rgb=MUSTARD))
    film.cue("boom", t20, gain=0.2)

    t21 = L(29)
    film.add(BigText("参与→省下", 0, -200, 480, t21 + 0.5, t_out=c6,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("riser", t21, dur=0.8)

    # T07_xingdong: 就两步，立刻做 — L31-L35
    t22 = L(31)
    c7 = _clear(doc, "xingdong", names["close"][0])
    film.add(Card(0, -200, 3000, 500, t22 + 0.4, t_out=c7,
                  title="改一处", lines=("简历动词", "锁一小时"),
                  accent=HILITE, rot=1.0, title_size=140))
    film.cue("boom", t22 + 0.4, gain=0.3)

    t23 = L(33)
    film.add(Counter(2400, 200, 300, 2, t23 + 0.4, t_out=c7, prefix="就", suffix="步",
                     caption="立刻做", rgb=MUSTARD))
    film.cue("boom", t23 + 0.3, gain=0.3)

    t24 = L(34)
    film.add(Stamp("做", 2400, 200, 240, rot=-8, t_in=t24 + 0.4, t_out=c7, rgb=MUSTARD))
    film.cue("boom", t24 + 0.3, gain=0.3)

    # T08_close: 夺回注意力，以务而胜 — L36-L42
    t25 = L(36)
    c8 = _clear(doc, "close", None)
    film.add(BigText("凌晨三点", 0, -1100, 700, t25 - 0.1, t_out=c8,
                     bar=RUST, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t25 + 0.1, gain=0.3)

    t26 = L(39)
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t26 + 0.4, t_out=c8,
                      header=[("孙子兵法", 80, "serif"),("谋攻篇", 56, "mono")],
                      sentence="不战而屈人之兵",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=55))
    film.cue("riser", t26, dur=0.8)

    t27 = L(41)
    film.add(BigText("以务而胜", 0, -200, 560, t27 + 0.5, t_out=c8,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.cue("boom", t27 + 0.1, gain=0.3)

    t28 = L(42)
    film.add(PenMark("underline", 400, 200, 2200, 80, t_in=t28 + 0.3, t_out=c8, rgb=MUSTARD))

    # Camera keys on each take's REAL start line.
    film.shot(t1, 0, -300, 0.85)
    film.shot(t5, 0, -200, 0.95)
    film.shot(t8, 0, -300, 0.85)
    film.shot(t11, 0, -200, 1.0)
    film.shot(t14, 100, -200, 0.95)
    film.shot(t18, 0, -300, 0.85)
    film.shot(t22, 0, -200, 1.0)
    film.shot(t25, 0, -200, 0.9)

    film.fade_in = 0.5
    film.fade_out = 1.5
    film.room_tone = [[0, film.duration]]
    return film
