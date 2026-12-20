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


# Platform safe zone (Mr Samra, 17 Dec 2026): TikTok, Reels and Shorts cover the top ~140 px, the right ~150 px
# (like/comment/share buttons) and the bottom ~380 px (caption, music, username). The whole design is drawn
# at full size, then placed at 80% inside the area all three apps leave clear. The captions sit just under it.
SAFE_S, SAFE_X, SAFE_Y = 0.80, 64, 140
CAPTION_BOTTOM = 1545          # lowest pixel of the burned-in captions (MarginV = 1920 - this)


def safe_frame(base, ov, note="Data only · Not investment advice · AI voice"):
    small = ov.resize((int(VW * SAFE_S), int(VH * SAFE_S)), Image.BICUBIC)
    out = base.copy()
    out.alpha_composite(small, (SAFE_X, SAFE_Y))
    if note:
        ImageDraw.Draw(out).text((SAFE_X + VW * SAFE_S / 2, 432), note, font=F(24, "b"), fill=MUTED, anchor="mm")
    return out.convert("RGB")


class VCanvas(anim.Canvas):
    def __init__(self, date_label, title):
        self.base = background_v().copy()
        self.ov = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.ov)
        d = self.d
        d.text((VW / 2, 120), "EGX STOCKS TODAY", font=F(58, "x"), fill=WHITE, anchor="mm")
        d.text((VW / 2, 190), anim.L(date_label.upper()), font=F(32, "b"), fill=ACC, anchor="mm")
        w = d.textlength(title, font=F(44, "x")) + 70
        d.rounded_rectangle([VW / 2 - w / 2, 250, VW / 2 + w / 2, 330], 40, fill=(255, 255, 255, 30),
                            outline=(255, 255, 255, 70), width=2)
        d.text((VW / 2, 290), title, font=F(44, "x"), fill=WHITE, anchor="mm")

    def frame(self):
        return safe_frame(self.base, self.ov)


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
        y = 1100 + (i // 2) * 265
        C.card([x, y + 30 * (1 - e), x + 480, y + 245 + 30 * (1 - e)], e)
        C.t((x + 40, y + 40 + 30 * (1 - e)), lab, 30, "b", MUTED, e)
        C.t((x + 40, y + 110 + 30 * (1 - e)), count_str(val, e), 66, "x", c, e)


def v_bars(C, v, p, beat, bp, kind):
    rows = v["bars"]
    n = max(1, len(rows))
    top, rh = 420, min(250, 1200 / n)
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
        y = 420 + i * 610
        C.card([50, y + 40 * (1 - e), 1030, y + 580 + 40 * (1 - e)], e)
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
        y = 420 + i * 300
        C.card([50, y + 30 * (1 - e), 1030, y + 275 + 30 * (1 - e)], e)
        C.t((100, y + 40), it[0], 34, "b", MUTED, e)
        C.t((100, y + 100), count_str(it[1], e), 96, "x", it[2], e)
        if len(it) > 3:
            lab = pct_label(it[3], it[4])
            C.pill(990 - (C.tl(lab, 30, "d") + 33), y + 60, lab, 30, col(it[4]), e, anchor="l")


def v_market(C, v, p, beat, bp):
    for i, (name, close, chs, raw) in enumerate(v["cards"]):
        e = stag(p, i, 6)
        y = 420 + i * 250
        C.card([50 + 100 * (1 - e), y, 1030 + 100 * (1 - e), y + 225], e)
        C.t((90 + 100 * (1 - e), y + 34), name, 34, "b", MUTED, e)
        C.t((90 + 100 * (1 - e), y + 86), count_str(close, e), 92, "x", WHITE, e)
        C.pill(990 - (C.tl(pct_label(chs, raw), 36, "d") + 40) + 100 * (1 - e), y + 60, pct_label(chs, raw), 36, col(raw), e, anchor="l")
    e = stag(p, 4, 6)
    y = 1180
    C.card([50, y, 1030, y + 200], e)
    C.t((90, y + 30), "VALUE TRADED", 30, "b", MUTED, e)
    C.t((90, y + 80), f"EGP {count_str(v['value'], e)} bn", 80, "x", WHITE, e)
    if v.get("breadth"):
        e = stag(p, 5, 6)
        up, fl, dn = v["breadth"]
        tot = max(1, up + fl + dn)
        g = ease((p - 0.5) / 0.5)
        x0, x1, y = 90, 990, 1440
        C.card([50, 1400, 1030, 1610], e)
        wu, wf, wd = [(x1 - x0) * x / tot * g for x in (up, fl, dn)]
        C.d.rounded_rectangle([x0, y, x1, y + 50], 14, fill=(255, 255, 255, 18))
        if g > 0:
            C.d.rectangle([x0, y, x0 + wu, y + 50], fill=A(UP, e))
            C.d.rectangle([x0 + wu, y, x0 + wu + wf, y + 50], fill=A(FLAT, e))
            C.d.rectangle([x1 - wd, y, x1, y + 50], fill=A(DOWN, e))
        ut, ft, dt_ = v["breadth_txt"]
        C.t((x0, 1550), f"▲ {ut} up", 34, "d", UP, e, "lm")
        C.t(((x0 + x1) / 2, 1550), f"■ {ft} flat", 34, "d", FLAT, e, "mm")
        C.t((x1, 1550), f"▼ {dt_} down", 34, "d", DOWN, e, "rm")


def v_most(C, v, p, beat, bp):
    rows = v["bars"]
    n = max(1, len(rows))
    top, rh = 420, min(240, 1200 / n)
    mx = max(r[5] for r in rows) or 1
    for i, (tic, nm, m, chs, raw, vt) in enumerate(rows):
        e = stag(p, i, n + 1)
        y = top + i * rh
        dx = 120 * (1 - e)
        C.card([50 + dx, y, 1030 + dx, y + rh - 22], e, hl=ease(bp) if i == beat else 0)
        C.t((90 + dx, y + 26), tic, 50, "x", WHITE, e)
        C.t((90 + dx, y + 88), C.fit(nm, 26, "r", 520), 26, "r", MUTED, e)
        C.t((990 + dx, y + 52), pct_label(chs, raw), 34, "d", col(raw), e, "rm")
        L = 560 * vt / mx * ease((p - 0.2 - 0.08 * i) / 0.6)
        by = y + rh - 70
        C.d.rounded_rectangle([90 + dx, by, 90 + dx + max(L, 2), by + 28], 10, fill=A((56, 189, 248), e))
        C.t((110 + dx + L, by + 14), f"EGP {m} {v.get('unit', 'M')}", 32, "b", (56, 189, 248), e, "lm")


def v_sectors(C, v, p, beat, bp):
    rows = v["bars"][:10]
    n = len(rows)
    rh = min(118, 1180 / max(1, n))
    mx = max(abs(r[2]) for r in rows) or 1
    for i, (name, s, raw) in enumerate(rows):
        e = stag(p, i, n + 1)
        y = 420 + i * rh
        C.t((60, y + 26), C.fit(name, 34, "b", 600), 34, "b", WHITE, e, "lm")
        C.t((1020, y + 26), s, 34, "d", col(raw), e, "rm")
        L = 960 * abs(raw) / mx * ease((p - 0.15 - 0.04 * i) / 0.6)
        C.d.rounded_rectangle([60, y + 56, 60 + max(L, 3), y + 80], 10, fill=A(col(raw), e))


def v_watch(C, v, p, beat, bp):
    items = v["items"][:4]
    if not items:
        e = stag(p, 0, 2)
        C.card([50, 600, 1030, 1000], e)
        for j, ln in enumerate(C.wrap("No scheduled earnings or dividend dates in the next 7 days", 44, "b", 860, 3)):
            C.t((VW / 2, 720 + j * 64), ln, 44, "b", MUTED, e, "mm")
        return
    for i, (sym, kind, date, *rest) in enumerate(items):
        e = stag(p, i, len(items) + 1)
        y = 420 + i * 300
        dx = 100 * (1 - e)
        C.card([50 + dx, y, 1030 + dx, y + 270], e, hl=ease(bp) if i == beat else 0)
        C.pill(90 + dx, y + 60, date, 32, ACC, e, anchor="l")
        C.t((90 + dx, y + 120), sym, 60, "x", WHITE, e)
        C.t((990 + dx, y + 150), kind.upper(), 32, "b", MUTED, e, "rm")
        if rest and rest[0]:
            C.t((90 + dx, y + 210), C.fit(rest[0], 30, "r", 880), 30, "r", MUTED, e)


def v_why(C, v, p, beat, bp):
    items = v["items"][:4]
    for i, (tic, nm, chs, raw, news) in enumerate(items):
        e = stag(p, i, len(items) + 1)
        y = 420 + i * 300
        C.card([50, y + 30 * (1 - e), 1030, y + 280 + 30 * (1 - e)], e, hl=ease(bp) if i == beat else 0)
        C.t((90, y + 30), tic, 52, "x", WHITE, e)
        C.pill(90 + C.tl(tic, 52, "x") + 30, y + 62, pct_label(chs, raw), 30, col(raw), e, anchor="l")
        txt = news[0] if news else "In today's Arabic-language business news"
        for j, ln in enumerate(C.wrap(txt, 32, "b", 900, 3)):
            C.t((90, y + 120 + j * 44), ln, 32, "b", WHITE if news else MUTED, e)


def v_cta(C, v, p, beat, bp):
    """one ending for every app (YouTube Shorts, TikTok, Reels): no Subscribe button, points to YouTube"""
    ch = v["raw_change"]
    a = stag(p, 0, 4)
    C.t((VW / 2, 560 - 30 * (1 - a)), "THE FULL BREAKDOWN", 60, "x", WHITE, a, "mm")
    C.t((VW / 2, 642 - 30 * (1 - a)), "IS ON YOUTUBE", 60, "x", WHITE, a, "mm")
    b = stag(p, 1, 4)
    C.card([110, 760, 970, 1060], b)
    C.t((VW / 2, 840), "EGX30 TODAY", 36, "b", MUTED, b, "mm")
    C.t((VW / 2, 930), v["close"], 96, "x", WHITE, b, "mm")
    C.pill(VW / 2, 1020, pct_label(v["change"], ch), 34, col(ch), b)
    c = stag(p, 2, 4)
    C.card([150, 1170 + 20 * (1 - c), 930, 1330 + 20 * (1 - c)], c, hl=c)
    C.t((VW / 2, 1222 + 20 * (1 - c)), "YouTube", 34, "b", MUTED, c, "mm")
    C.t((VW / 2, 1282 + 20 * (1 - c)), "@EGXStocksToday", 56, "x", ACC, c, "mm")
    d = stag(p, 3, 4)
    C.t((VW / 2, 1420), "New review every trading day", 36, "b", WHITE, d, "mm")


def v_lesson(C, v, p, beat, bp):
    """today's beginner lesson, vertical: big title, the question, three numbered points"""
    a = stag(p, 0, 5)
    C.pill(VW / 2, 440, "BEGINNER LESSON", 34, ACC, a)
    for j, ln in enumerate(C.wrap(v.get("title", ""), 76, "x", 940, 2)):
        C.t((VW / 2, 560 + j * 90 - 20 * (1 - a)), ln, 76, "x", WHITE, a, "mm")
    for j, ln in enumerate(C.wrap(v.get("sub", ""), 38, "b", 900, 2)):
        C.t((VW / 2, 730 + j * 50), ln, 38, "b", MUTED, a, "mm")
    pts = (v.get("points") or [])[:3]
    for k, (key, text) in enumerate(pts):
        e = stag(p, k + 1, len(pts) + 1)
        y = 860 + k * 250
        C.card([50, y + 30 * (1 - e), 1030, y + 220 + 30 * (1 - e)], e, hl=ease(bp) if k == beat else 0)
        C.pill(90, y + 60, key, 32, ACC, e, anchor="l")
        for j, ln in enumerate(C.wrap(text, 38, "b", 900, 2)):
            C.t((90, y + 115 + j * 48), ln, 38, "b", WHITE, e)


FN = {"hook": v_hook, "egx30": v_egx30, "market": v_market, "fx": v_fx, "gold": v_gold, "most": v_most,
      "sectors": v_sectors, "days": v_sectors, "watch": v_watch, "why": v_why, "cta": v_cta, "lesson": v_lesson,
      "gainers": lambda C, v, p, b, bp: v_bars(C, v, p, b, bp, "gainers"),
      "losers": lambda C, v, p, b, bp: v_bars(C, v, p, b, bp, "losers")}


def draw_v(scene, title, date_label, p, beat=-1, bp=0.0):
    C = VCanvas(date_label, title)
    FN[scene["kind"]](C, scene["vis"], p, beat, bp)
    return C.frame()
