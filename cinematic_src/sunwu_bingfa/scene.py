"""孙武兵法 v4 — 8 takes, night look, 孙子兵法 applied to job-hunting anxiety.
Dense-board look: every take is anchored on a PaperDoc (textured board + row numbers
+ serif/mono header + a seal pin) with 1-2 overlay elements layered per sub-beat,
so the frame never reads as a bare BigText on a dark panel.
Overlap fix kept: every item clears via t_out at the next take boundary; each take's
camera key sits on its real narration-line start."""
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
    # Dense: paper board (12行) + 50份 BigText + counting 50 stamp + Card 别怪行业.
    t1 = L(1)
    c1 = _clear(doc, "pain", names["guyu"][0])
    film.add(PaperDoc(0, -300, 2400, 600, rot=1.0, t_in=t1 - 0.1, t_out=c1,
                     header=[("简历", 80, "serif"),("投递·50", 56, "mono")],
                     rows=12, pin=True, seed=31))
    film.add(BigText("50份简历", 0, -1100, 700, t1 - 0.1, t_out=c1,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Stamp("50", 2350, 480, 150, rot=-8, t_in=t1 + 0.5, t_out=c1, rgb=MUSTARD))
    film.cue("boom", t1 + 0.1, gain=0.3)

    t2 = L(2)
    film.add(Card(0, -200, 3000, 500, t2 + 0.4, t_out=c1,
                  title="别怪行业", lines=("冷漠", "不是你不够好"),
                  accent=RUST, rot=-1.5, title_size=140))
    film.add(Stamp("错", 2400, 600, 180, rot=8, t_in=t2 + 0.8, t_out=c1, rgb=RUST))
    film.cue("boom", t2 + 0.4, gain=0.3)

    t4 = L(4)
    film.add(PenMark("strike", 400, 1000, 2200, 80, t_in=t4 + 0.3, t_out=c1, rgb=RUST))
    film.add(PenMark("highlight", 500, 1120, 1900, 60, t_in=t4 + 0.7, t_out=c1, rgb=HILITE))
    film.cue("riser", t4, dur=0.8)

    # T02_guyu: 古人有句话 — L6-L10
    # Dense: 孙子兵法·谋攻 paper board + 古人 seal + 古语/成于务 Card + 意志 BigText + 屈 seal.
    t5 = L(6)
    c2 = _clear(doc, "guyu", names["wu"][0])
    film.add(PaperDoc(0, -300, 2400, 600, rot=-1.0, t_in=t5 - 0.1, t_out=c2,
                     header=[("孙子兵法", 80, "serif"),("谋攻篇", 56, "mono")],
                     rows=10, pin=True, seed=32))
    film.add(Stamp("古人", 2400, 380, 150, rot=-8, t_in=t5 + 0.4, t_out=c2, rgb=MUSTARD))
    film.cue("boom", t5 + 0.1, gain=0.25)

    t6 = L(7)
    film.add(Card(0, -200, 3000, 500, t6 + 0.4, t_out=c2,
                  title="古语", lines=("事者，成于务", "不战而屈人之兵"),
                  accent=MUSTARD, rot=-1.0, title_size=150))
    film.cue("riser", t6, dur=0.8)

    t7 = L(9)
    film.add(BigText("意志", 0, -1000, 460, t7 + 0.4, t_out=c2,
                     bar=RUST, type_on=0.4, rgb=WHITE, shadow=False))
    film.add(Stamp("屈", 2350, 540, 200, rot=8, t_in=t7 + 0.7, t_out=c2, rgb=RUST))
    film.add(PenMark("ellipse", 1200, 800, 480, 280, t_in=t7 + 1.0, t_out=c2, rgb=HILITE))
    film.cue("boom", t7 + 0.1, gain=0.3)

    # T03_wu: 把协助改一句 — L11-L15
    # Dense: 简历动词 paper board + 协助→ BigText + 独立负责 Card + Counter 20% + 这就是务 + strike.
    t8 = L(11)
    c3 = _clear(doc, "wu", names["shuapi"][0])
    film.add(PaperDoc(0, -300, 2400, 600, rot=1.0, t_in=t8 - 0.1, t_out=c3,
                     header=[("简历", 80, "serif"),("动词·改", 56, "mono")],
                     rows=12, pin=True, seed=33))
    film.add(BigText("协助→", 0, -1100, 700, t8 - 0.1, t_out=c3,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(PenMark("strike", 400, 980, 1800, 70, t_in=t8 + 0.5, t_out=c3, rgb=RUST))
    film.cue("boom", t8 + 0.1, gain=0.3)

    t9 = L(12)
    film.add(Card(0, -200, 3000, 500, t9 + 0.4, t_out=c3,
                  title="独立负责", lines=("某个模块", "效率提升 20%"),
                  accent=HILITE, rot=-1.0, title_size=150))
    film.cue("boom", t9 + 0.4, gain=0.3)

    t10 = L(13)
    film.add(Counter(2350, 480, 220, 20, t10 + 0.5, t_out=c3, prefix="", suffix="%",
                     caption="效率提升", rgb=MUSTARD))
    film.add(BigText("这就是务", 0, -200, 440, t10 + 1.4, t_out=c3,
                     bar=HILITE, type_on=0.4, rgb=WHITE, shadow=False))
    film.add(PenMark("highlight", 400, 1150, 2000, 60, t_in=t10 + 1.7, t_out=c3, rgb=HILITE))
    film.cue("riser", t10, dur=0.8)

    # T04_shuapi: 刷手机没收获 — L16-L20
    # Dense: 时间去哪了 paper board + 刷手机 Card + 切碎 BigText + 掌控 seal.
    t11 = L(16)
    c4 = _clear(doc, "shuapi", names["zhuanzhu"][0])
    film.add(PaperDoc(0, -300, 2400, 600, rot=-1.0, t_in=t11 - 0.1, t_out=c4,
                     header=[("时间", 80, "serif"),("去哪了·碎片", 56, "mono")],
                     rows=10, pin=True, seed=41))
    film.add(Card(0, -200, 3000, 500, t11 + 0.4, t_out=c4,
                  title="刷手机", lines=("两小时", "没有收获"),
                  accent=RUST, rot=1.0, title_size=140))
    film.cue("boom", t11 + 0.4, gain=0.3)

    t12 = L(18)
    film.add(BigText("切碎", 0, -1000, 520, t12 + 0.4, t_out=c4,
                     bar=RUST, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(PenMark("strike", 400, 1000, 1900, 70, t_in=t12 + 0.8, t_out=c4, rgb=RUST))
    film.cue("boom", t12 + 0.1, gain=0.3)

    t13 = L(20)
    film.add(Stamp("掌控", 2350, 480, 180, rot=-8, t_in=t13 + 0.4, t_out=c4, rgb=RUST))
    film.cue("riser", t13, dur=0.8)

    # T05_zhuanzhu: 心无旁骛 — L21-L25
    # Dense: 修身 paper board + 心无旁骛 Card + 设计环境 BigText + 锁起来 seal.
    t14 = L(21)
    c5 = _clear(doc, "zhuanzhu", names["huoqu"][0])
    film.add(PaperDoc(0, -300, 2400, 600, rot=1.0, t_in=t14 - 0.1, t_out=c5,
                     header=[("古语", 80, "serif"),("修身", 56, "mono")],
                     rows=10, pin=True, seed=44))
    film.add(Card(0, -200, 3000, 500, t14 + 0.4, t_out=c5,
                  title="心无旁骛", lines=("设计环境", "把手机锁起来"),
                  accent=HILITE, rot=-1.0, title_size=150))
    film.add(Stamp("修", 2400, 400, 150, rot=-8, t_in=t14 + 0.7, t_out=c5, rgb=MUSTARD))
    film.cue("riser", t14, dur=0.8)

    t15 = L(23)
    film.add(BigText("设计环境", 0, -900, 440, t15 + 0.5, t_out=c5,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(PenMark("highlight", 400, 1100, 2000, 60, t_in=t15 + 0.9, t_out=c5, rgb=HILITE))
    film.cue("boom", t15 + 0.1, gain=0.3)

    t16 = L(24)
    film.add(Stamp("锁起来", 2350, 560, 170, rot=8, t_in=t16 + 0.4, t_out=c5, rgb=MUSTARD))
    film.cue("boom", t16 + 0.3, gain=0.3)

    # T06_huoqu: 灰度模式夺回节奏 — L26-L30
    # Dense: 夺回节奏 paper board + 灰度 BigText + 发呆 Card + Counter 10分 + 参与→省下 + underline.
    t18 = L(26)
    c6 = _clear(doc, "huoqu", names["xingdong"][0])
    film.add(PaperDoc(0, -300, 2400, 600, rot=-1.0, t_in=t18 - 0.1, t_out=c6,
                     header=[("节奏", 80, "serif"),("夺回", 56, "mono")],
                     rows=12, pin=True, seed=45))
    film.add(BigText("灰度", 0, -1100, 700, t18 - 0.1, t_out=c6,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Stamp("灰", 2400, 420, 150, rot=-8, t_in=t18 + 0.5, t_out=c6, rgb=MUSTARD))
    film.cue("boom", t18 + 0.1, gain=0.3)

    t19 = L(27)
    film.add(Card(0, -200, 3000, 500, t19 + 0.4, t_out=c6,
                  title="发呆", lines=("十分钟", "观察内心"),
                  accent=HILITE, rot=-1.0, title_size=140))
    film.add(Counter(2350, 480, 200, 10, t19 + 0.8, t_out=c6, prefix="", suffix="分钟",
                     caption="强制自己", rgb=WHITE))
    film.cue("boom", t19 + 0.4, gain=0.3)

    t20 = L(28)
    film.add(PenMark("underline", 400, 1000, 2000, 70, t_in=t20 + 0.3, t_out=c6, rgb=MUSTARD))
    film.cue("boom", t20, gain=0.2)

    t21 = L(29)
    film.add(BigText("参与→省下", 0, -300, 420, t21 + 0.4, t_out=c6,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(PenMark("highlight", 400, 780, 2000, 60, t_in=t21 + 0.8, t_out=c6, rgb=HILITE))
    film.cue("riser", t21, dur=0.8)

    # T07_xingdong: 就两步，立刻做 — L31-L35
    # Dense: 立刻做 paper board + 改一处 Card + Counter 2步 + 做 seal.
    t22 = L(31)
    c7 = _clear(doc, "xingdong", names["close"][0])
    film.add(PaperDoc(0, -300, 2400, 600, rot=1.0, t_in=t22 - 0.1, t_out=c7,
                     header=[("行动", 80, "serif"),("两步", 56, "mono")],
                     rows=10, pin=True, seed=46))
    film.add(Card(0, -200, 3000, 500, t22 + 0.4, t_out=c7,
                  title="改一处", lines=("简历动词", "锁一小时"),
                  accent=HILITE, rot=1.0, title_size=140))
    film.cue("boom", t22 + 0.4, gain=0.3)

    t23 = L(33)
    film.add(Counter(2350, 480, 240, 2, t23 + 0.4, t_out=c7, prefix="就", suffix="步",
                     caption="立刻做", rgb=MUSTARD))
    film.add(PenMark("underline", 400, 1000, 2000, 70, t_in=t23 + 0.8, t_out=c7, rgb=HILITE))
    film.cue("boom", t23 + 0.3, gain=0.3)

    t24 = L(34)
    film.add(Stamp("做", 2400, 560, 220, rot=-8, t_in=t24 + 0.4, t_out=c7, rgb=MUSTARD))
    film.cue("boom", t24 + 0.3, gain=0.3)

    # T08_close: 夺回注意力，以务而胜 — L36-L42
    # Dense: 孙子兵法·谋攻 paper board + 凌晨三点 BigText + 不战而屈人之兵 Card + 以务而胜 BigText + underline.
    t25 = L(36)
    c8 = _clear(doc, "close", None)
    film.add(PaperDoc(0, -300, 2400, 600, rot=1.0, t_in=t25 - 0.1, t_out=c8,
                     header=[("孙子兵法", 80, "serif"),("谋攻篇", 56, "mono")],
                     rows=12, pin=True, seed=55))
    film.add(BigText("凌晨三点", 0, -1100, 700, t25 - 0.1, t_out=c8,
                     bar=RUST, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Stamp("胜", 2400, 420, 160, rot=-8, t_in=t25 + 0.5, t_out=c8, rgb=MUSTARD))
    film.cue("boom", t25 + 0.1, gain=0.3)

    t26 = L(39)
    film.add(Card(0, -200, 3000, 500, t26 + 0.4, t_out=c8,
                  title="不战而屈人之兵", lines=("不靠蛮力", "以务而胜"),
                  accent=MUSTARD, rot=0, title_size=120))
    film.cue("riser", t26, dur=0.8)

    t27 = L(41)
    film.add(BigText("以务而胜", 0, -300, 480, t27 + 0.5, t_out=c8,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(PenMark("highlight", 400, 700, 2000, 60, t_in=t27 + 0.9, t_out=c8, rgb=HILITE))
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
