"""Vertical 1080x1920 frames for the Shorts (same design language as anim.py, laid out for a phone).

draw_v(scene, short_title, date_label, p, beat, bp) -> RGB frame
"""
from PIL import Image, ImageDraw, ImageFilter

import anim
from anim import (A, ACC, DOWN, FLAT, MUTED, UP, WHITE, F, arrow, col, count_str, ease, line_chart,
                  pct_label, stag)

VW, VH = 1080, 1920
_bg = None


def background_v():
    global _bg
    if _bg is None:
        from PIL import ImageChops
        a, b = (18, 10, 38), (6, 40, 60)
        sw, sh = 36, 64
        small = Image.new("RGB", (sw, sh))
        px = small.load()
        for y in range(sh):
            for x in range(sw):
                t = max(0.0, min(1.0, 0.7 * (y / sh) + 0.3 * (1 - x / sw)))
                px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
        img = small.resize((VW, VH), Image.BICUBIC)
        glow = Image.new("RGB", (VW, VH), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([500, -300, 1400, 600], fill=(124, 58, 237))
        gd.ellipse([-400, 1300, 600, 2300], fill=(14, 165, 233))
        gd.ellipse([200, 700, 900, 1300], fill=(60, 30, 120))
        glow = glow.filter(ImageFilter.GaussianBlur(220))
        img = ImageChops.add(img, Image.eval(glow, lambda x: int(x * 0.45)))
        _bg = img.convert("RGBA")
    return _bg


class VCanvas(anim.Canvas):
    def __init__(self, date_label, title):
        self.base = background_v().copy()
        self.ov = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.ov)
        d = self.d
        d.text((VW / 2, 120), "EGX STOCKS TODAY", font=F(58, "x"), fill=WHITE, anchor="mm")
        d.text((VW / 2, 190), date_label.upper(), font=F(32, "b"), fill=ACC, anchor="mm")
        w = d.textlength(title, font=F(44, "x")) + 70
        d.rounded_rectangle([VW / 2 - w / 2, 250, VW / 2 + w / 2, 330], 40, fill=(255, 255, 255, 30),
                            outline=(255, 255, 255, 70), width=2)
        d.text((VW / 2, 290), title, font=F(44, "x"), fill=WHITE, anchor="mm")
        d.text((VW / 2, 1790), "Full daily review on the channel", font=F(34, "b"), fill=WHITE, anchor="mm")
        d.text((VW / 2, 1845), "Data only · Not investment advice · AI voice", font=F(26, "b"), fill=MUTED, anchor="mm")


def v_hook(C, v, p, beat, bp):
    ch = v["raw_change"]
    a = stag(p, 0, 4)
    C.t((VW / 2, 520 - 20 * (1 - a)), "EGX30 CLOSED AT", 46, "b", MUTED, a, "mm")
    C.t((VW / 2, 680), count_str(v["close"], p), 170, "x", WHITE, stag(p, 1, 4), "mm")
    b = stag(p, 2, 4)
    if b > 0:
        C.pill(VW / 2, 870 + 30 * (1 - b), pct_label(v["change"], ch), 80, col(ch), b)
        C.t((VW / 2, 1010 + 30 * (1 - b)), f"{'+' if ch > 0 else '−'}{v['pts']} points", 50, "b", col(ch), b, "mm")
    c = stag(p, 3, 4)
    if c > 0:
        for j, ln in enumerate(C.wrap(v["headline"].replace(" · ", "  ·  "), 40, "b", 900, 2)):
            C.t((VW / 2, 1180 + j * 60 + 30 * (1 - c)), ln, 40, "b", ACC, c, "mm")
    if v.get("breadth"):
        e = stag(p, 3, 4)
        C.card([50, 1300, 1030, 1620], e)
        C.t((90, 1330), "MARKET BREADTH", 30, "b", MUTED, e)
        up, fl, dn = v["breadth"]
        tot = max(1, up + fl + dn)
        g = ease((p - 0.5) / 0.5)
        x0, x1, y = 90, 990, 1420
        wu, wf, wd = [(x1 - x0) * x / tot * g for x in (up, fl, dn)]
        C.d.rounded_rectangle([x0, y, x1, y + 56], 14, fill=(255, 255, 255, 18))
        if g > 0:
            C.d.rectangle([x0, y, x0 + wu, y + 56], fill=A(UP, e))
            C.d.rectangle([x0 + wu, y, x0 + wu + wf, y + 56], fill=A(FLAT, e))
            C.d.rectangle([x1 - wd, y, x1, y + 56], fill=A(DOWN, e))
        ut, ft, dt_ = v["breadth_txt"]
        C.t((x0, 1540), f"▲ {ut} up", 36, "d", UP, e, "lm")
        C.t(((x0 + x1) / 2, 1540), f"■ {ft} flat", 36, "d", FLAT, e, "mm")
        C.t((x1, 1540), f"▼ {dt_} down", 36, "d", DOWN, e, "rm")


def v_egx30(C, v, p, beat, bp):
    ch = v["raw_change"]
    a = stag(p, 0, 6)
    C.card([50, 400, 1030, 1060], a)
    C.t((90, 430), "LAST 30 SESSIONS", 28, "b", MUTED, a)
    C.t((90, 470), count_str(v["close"], p), 80, "x", WHITE, a)
    C.pill(90, 620, pct_label(v["change"], ch), 36, col(ch), a, anchor="l")
    if len(v["hist"]) >= 3:
        line_chart(C, (170, 690, 990, 990), v["hist"], p, col(ch))
    rows = [("OPEN", v["open"], WHITE), ("HIGH", v["high"], UP), ("LOW", v["low"], DOWN), ("CLOSE", v["close"], WHITE)]
    for i, (lab, val, c) in enumerate(rows):
        e = stag(p, i + 1, 6)
        x = 50 + (i % 2) * 500
        y = 1110 + (i // 2) * 290
        C.card([x, y + 30 * (1 - e), x + 480, y + 260 + 30 * (1 - e)], e)
        C.t((x + 40, y + 40 + 30 * (1 - e)), lab, 30, "b", MUTED, e)
        C.t((x + 40, y + 110 + 30 * (1 - e)), count_str(val, e), 66, "x", c, e)


def v_bars(C, v, p, beat, bp, kind):
    rows = v["bars"]
    n = max(1, len(rows))
    top, rh = 420, min(250, 1280 / n)
    mx = max(abs(r[4]) for r in rows) or 1
    for i, (tic, nm, price, chs, raw) in enumerate(rows):
        e = stag(p, i, n + 1)
        y = top + i * rh
        dx = 120 * (1 - e)
        C.card([50 + dx, y, 1030 + dx, y + rh - 24], e, hl=ease(bp) if i == beat else 0)
        C.t((90 + dx, y + 30), tic, 52, "x", WHITE, e)
        C.t((90 + dx, y + 96), C.fit(nm, 28, "r", 560), 28, "r", MUTED, e)
        C.t((990 + dx, y + 58), f"EGP {price}", 34, "b", WHITE, e, "rm")
        L = 600 * abs(raw) / mx * ease((p - 0.2 - 0.08 * i) / 0.6)
        by = y + rh - 74
        C.d.rounded_rectangle([90 + dx, by, 90 + dx + max(L, 2), by + 30], 10, fill=A(col(raw), e))
        C.t((110 + dx + L, by + 15), pct_label(chs, raw), 34, "d", col(raw), e, "lm")


def v_fx(C, v, p, beat, bp):
    for i, (pair, main, lab, chs, raw, mkt) in enumerate(v["cards"][:2]):
        e = stag(p, i, 3)
        y = 420 + i * 640
        C.card([50, y + 40 * (1 - e), 1030, y + 600 + 40 * (1 - e)], e)
        C.t((100, y + 50), pair, 46, "b", MUTED, e)
        C.t((100, y + 130), count_str(main, e), 150, "x", WHITE, e)
        C.t((100, y + 330), lab, 32, "r", MUTED, e)
        if chs:
            C.pill(100, y + 430, pct_label(chs, raw) + " on the day", 36, col(raw), e, anchor="l")
        if mkt:
            C.t((100, y + 520), f"Market rate: {mkt}", 34, "b", WHITE, e)


def v_gold(C, v, p, beat, bp):
    items = []
    loc = v.get("local")
    if loc:
        items += [("GOLD 21K / gram · Egypt", f"EGP {loc[0]}", ACC), ("GOLD 24K / gram · Egypt", f"EGP {loc[1]}", ACC)]
    items += [(f"{name} · USD / ounce", "$" + val, WHITE, s, raw) for name, val, s, raw in v["glob"]]
    for i, it in enumerate(items[:4]):
        e = stag(p, i, 5)
        y = 420 + i * 320
        C.card([50, y + 30 * (1 - e), 1030, y + 290 + 30 * (1 - e)], e)
        C.t((100, y + 40), it[0], 34, "b", MUTED, e)
        C.t((100, y + 100), count_str(it[1], e), 96, "x", it[2], e)
        if len(it) > 3:
            lab = pct_label(it[3], it[4])
            C.pill(990 - (C.tl(lab, 30, "d") + 33), y + 60, lab, 30, col(it[4]), e, anchor="l")


FN = {"hook": v_hook, "egx30": v_egx30, "fx": v_fx, "gold": v_gold}


def draw_v(scene, title, date_label, p, beat=-1, bp=0.0):
    C = VCanvas(date_label, title)
    k = scene["kind"]
    if k in ("gainers", "losers"):
        v_bars(C, scene["vis"], p, beat, bp, k)
    else:
        FN[k](C, scene["vis"], p, beat, bp)
    return C.frame()
