"""韩非子法家职场 v3 — 8 takes, night look, 法家 法/术/势 职场权柄.
Density pass (v4): every take now carries a textured PaperDoc OR a dense Card plus 2-4
layered elements (BigText + PaperDoc + Stamps + PenMarks + StringLine), matching the OLD
zeng_guofan/wang_yangming standard. Overlap rule preserved: each take's items clear via
t_out right before the next take boundary; camera keys sit on each take's real start line."""
from engine import (
    Film, BigText, Card, PaperDoc, StringLine,
    Stamp, PenMark, Counter, WHITE, MUSTARD, HILITE, RUST,
)

# Take structure. L(i) = start of narration line i. Clear a take's items right before its successor.
TAKES = [
    ("open",      1, 5),
    ("shu",       6, 10),
    ("quanbing",  11, 15),
    ("keitihuan", 16, 20),
    ("fa",        21, 25),
    ("jiangsheng", 26, 30),
    ("zhuanzhi",  31, 35),
    ("close",     36, 42),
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

    # T01_open: 50份简历没人回 — L1-L5. BigText + Counter + PaperDoc texture + 法家/扬榷 seals.
    t1 = L(1)
    c1 = _clear(doc, "open", names["shu"][0])
    film.add(BigText("50份简历", 0, -1100, 640, t1 - 0.1, t_out=L(3) - 0.8,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Counter(2400, 200, 240, 90, t1 + 0.5, t_out=L(3) - 0.8, prefix="", suffix="份", rgb=RUST))
    film.add(Stamp("50", -2500, 150, 180, rot=-8, t_in=t1 + 0.6, t_out=L(3) - 0.8, rgb=MUSTARD))
    film.cue("boom", t1 + 0.1, gain=0.3)

    t2 = L(4)
    film.add(BigText("韩非子", 0, -1100, 700, t2 - 0.1, t_out=c1,
                     bar=HILITE, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(PaperDoc(0, -250, 2400, 600, rot=-1.0, t_in=t2 + 0.4, t_out=c1,
                      header=[("韩非子", 80, "serif"),("法家集大成", 56, "mono")],
                      sentence="两千三百年前就点破了",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=21))
    film.add(Stamp("法家", 2400, 200, 200, rot=-8, t_in=t2 + 0.6, t_out=c1, rgb=MUSTARD))
    film.cue("boom", t2 + 0.1, gain=0.25)
    film.cue("riser", t2, dur=0.8)

    # T02_shu: 拼术不拼德 — L6-L10. Card + 扬榷 PaperDoc(古语) + 术 seal + 执要 string-line.
    t3 = L(6)
    c2 = _clear(doc, "shu", names["quanbing"][0])
    film.add(Card(0, -200, 3000, 500, t3 + 0.4, t_out=c2,
                  title="硬通货", lines=("靠德 靠不住", "靠术 才硬"),
                  accent=RUST, rot=-1.5, title_size=160))
    film.cue("boom", t3 + 0.4, gain=0.3)

    t4 = L(9)
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t4 + 0.4, t_out=c2,
                      header=[("韩非子", 80, "serif"),("扬榷", 56, "mono")],
                      sentence="事在四方 要在中央",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=33))
    film.add(Stamp("术", 2400, 200, 200, rot=8, t_in=t4 + 0.7, t_out=c2, rgb=RUST))
    film.add(StringLine((-400, 1500), (3200, 1000), t4 + 0.8, t_out=c2, dur=1.0, pins=True))
    film.cue("riser", t4, dur=0.8)

    # T03_quanbing: 权柄在中央 — L11-L15. BigText + 权柄 PaperDoc + 中央/代码 seals + strike.
    t5 = L(11)
    c3 = _clear(doc, "quanbing", names["keitihuan"][0])
    film.add(BigText("事在四方 要在中央", 0, -1100, 540, t5 - 0.1, t_out=c3,
                     bar=MUSTARD, type_on=0.6, rgb=WHITE, shadow=False))
    film.cue("boom", t5 + 0.1, gain=0.3)

    t6 = L(15)
    film.add(PaperDoc(0, -250, 2400, 600, rot=-1.0, t_in=t6 + 0.4, t_out=c3,
                      header=[("权柄", 80, "serif"),("执要", 56, "mono")],
                      sentence="代码 客户 放不掉",
                      sentence_row=6, sentence_size=100,
                      rows=12, pin=True, seed=44))
    film.add(Stamp("中央", 2400, 200, 200, rot=-8, t_in=t6 + 0.7, t_out=c3, rgb=MUSTARD))
    film.add(Stamp("代码", -2500, 200, 180, rot=6, t_in=t6 + 0.9, t_out=c3, rgb=RUST))
    film.add(PenMark("strike", 400, 600, 2200, 80, t_in=t6 + 1.0, t_out=c3, rgb=RUST))
    film.cue("riser", t6, dur=0.8)

    # T04_keitihuan: 可替换的零件 — L16-L20. BigText + 零件 seal + strike(2) + 可替换 PaperDoc.
    t7 = L(16)
    c4 = _clear(doc, "keitihuan", names["fa"][0])
    film.add(BigText("可替换的零件", 0, -1100, 640, t7 - 0.1, t_out=c4,
                     bar=RUST, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Stamp("零件", 2400, 200, 200, rot=8, t_in=t7 + 0.6, t_out=c4, rgb=RUST))
    film.cue("boom", t7 + 0.1, gain=0.3)

    t8 = L(20)
    film.add(PenMark("strike", 400, 200, 2200, 80, t_in=t8 + 0.3, t_out=c4, rgb=RUST))
    film.add(PenMark("strike", 400, 400, 2200, 80, t_in=t8 + 0.6, t_out=c4, rgb=RUST))
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t8 + 0.5, t_out=c4,
                      header=[("功劳簿", 80, "serif"),("被替代", 56, "mono")],
                      sentence="应届生 也能接",
                      sentence_row=6, sentence_size=90,
                      rows=10, pin=True, seed=66))
    film.cue("boom", t8, gain=0.2)

    # T05_fa: 法不阿贵 绳不挠曲 — L21-L25. BigText + 有度 PaperDoc(古语) + 法 seal + 墨线 string.
    t9 = L(21)
    c5 = _clear(doc, "fa", names["jiangsheng"][0])
    film.add(BigText("法不阿贵 绳不挠曲", 0, -1100, 540, t9 - 0.1, t_out=c5,
                     bar=HILITE, type_on=0.6, rgb=WHITE, shadow=False))
    film.cue("boom", t9 + 0.1, gain=0.3)

    t10 = L(23)
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t10 + 0.4, t_out=c5,
                      header=[("韩非子", 80, "serif"),("有度", 56, "mono")],
                      sentence="法不阿贵 绳不挠曲",
                      sentence_row=6, sentence_size=90,
                      rows=12, pin=True, seed=55))
    film.add(Stamp("法", 2400, 200, 200, rot=-8, t_in=t10 + 0.7, t_out=c5, rgb=MUSTARD))
    film.add(StringLine((-400, 1500), (3200, 1000), t10 + 0.9, t_out=c5, dur=1.0, pins=True))
    film.cue("riser", t10, dur=0.8)

    # T06_jiangsheng: 忠诚是缰绳 — L26-L30. Card(缰绳) + 命门 PaperDoc + StringLine + 命门 seal.
    t11 = L(26)
    c6 = _clear(doc, "jiangsheng", names["zhuanzhi"][0])
    film.add(Card(0, -200, 3000, 500, t11 + 0.4, t_out=c6,
                  title="缰绳", lines=("忠诚 不是护城河", "是老板手里的绳"),
                  accent=HILITE, rot=-1.0, title_size=160))
    film.add(StringLine((-400, 1500), (3200, 1000), t11 + 0.5, t_out=c6, dur=1.0, pins=True))
    film.cue("boom", t11 + 0.4, gain=0.3)

    t12 = L(29)
    film.add(PaperDoc(0, -250, 2400, 600, rot=-1.0, t_in=t12 + 0.4, t_out=c6,
                      header=[("防身术", 80, "serif"),("命门", 56, "mono")],
                      sentence="不可替代性 做成老板的命门",
                      sentence_row=6, sentence_size=80,
                      rows=10, pin=True, seed=77))
    film.add(Stamp("命门", 2400, 200, 180, rot=8, t_in=t12 + 0.7, t_out=c6, rgb=RUST))
    film.cue("riser", t12, dur=0.8)

    # T07_zhuanzhi: 专治内耗 — L31-L35. BigText + 10min Counter + 资源 PaperDoc + strike/underline.
    t13 = L(31)
    c7 = _clear(doc, "zhuanzhi", names["close"][0])
    film.add(BigText("专治内耗", 0, -1100, 700, t13 - 0.1, t_out=c7,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(Counter(2400, 200, 240, 10, t13 + 0.5, t_out=c7, prefix="今晚", suffix="分钟", rgb=RUST))
    film.cue("boom", t13 + 0.1, gain=0.3)

    t14 = L(33)
    film.add(PaperDoc(0, -250, 2400, 600, rot=1.0, t_in=t14 + 0.4, t_out=c7,
                      header=[("作业", 80, "serif"),("一个资源", 56, "mono")],
                      sentence="老板最依赖的那个资源",
                      sentence_row=6, sentence_size=90,
                      rows=10, pin=True, seed=88))
    film.add(PenMark("strike", 400, 600, 2200, 80, t_in=t14 + 0.8, t_out=c7, rgb=RUST))
    film.add(PenMark("underline", 400, 900, 2200, 80, t_in=t14 + 1.1, t_out=c7, rgb=MUSTARD))
    film.cue("boom", t14, gain=0.2)

    # T08_close: 护城河 vs 苦劳 + 法·术·势 — L36-L42. Card(护城河) + 法·术·势 PaperDoc +
    #    法/术/势 triple seals + 三件套 Counter + closing underline.
    t15 = L(36)
    c8 = _clear(doc, "close", None)
    film.add(Card(0, -300, 2800, 500, t15 + 0.3, t_out=c8,
                  title="护城河", lines=("资源独占说明", "不是苦劳"),
                  accent=HILITE, rot=0, title_size=140))
    film.cue("boom", t15 + 0.3, gain=0.2)

    t16 = L(39)
    film.add(BigText("法 · 术 · 势", 0, -400, 480, t16 + 0.5, t_out=c8,
                     bar=MUSTARD, type_on=0.5, rgb=WHITE, shadow=False))
    film.add(PaperDoc(0, 700, 2400, 560, rot=-1.0, t_in=t16 + 0.6, t_out=c8,
                      header=[("韩非子", 80, "serif"),("法家三件套", 56, "mono")],
                      sentence="法不阿贵 术藏于心 势众皆畏",
                      sentence_row=5, sentence_size=70,
                      rows=8, pin=True, seed=99))
    film.add(Stamp("法", -2500, 250, 200, rot=-8, t_in=t16 + 0.7, t_out=c8, rgb=MUSTARD))
    film.add(Stamp("术", 0, 300, 200, rot=4, t_in=t16 + 0.9, t_out=c8, rgb=RUST))
    film.add(Stamp("势", 2400, 250, 200, rot=8, t_in=t16 + 1.1, t_out=c8, rgb=MUSTARD))
    film.add(Counter(2400, 900, 240, 3, t16 + 0.8, t_out=c8, prefix="三", suffix="件套", rgb=RUST))
    film.cue("riser", t16, dur=0.8)

    t17 = L(42)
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
