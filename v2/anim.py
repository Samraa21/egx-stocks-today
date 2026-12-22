"""Animated 16:9 renderer, design C (dark gradient, glass cards).

draw(scene, p, beat, bp) -> RGB frame
  p    intro progress 0..1 (elements slide/fade/grow/count in, staggered)
  beat index of the highlighted list item (-1 = none), bp = 0..1 progress of that highlight
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FONTS = Path(__file__).resolve().parent.parent / "fonts"
WHITE = (255, 255, 255)
MUTED = (190, 190, 220)
UP = (52, 211, 153)
DOWN = (251, 113, 133)
ACC = (250, 204, 21)
# 22 Dec 2026 (Mr Samra: the long YouTube reviews get the 5-style look of the Shorts). LIVE = the review's graphics
# are drawn on a clear layer and laid over a moving background (motion.LiveWide) when the video is put together,
# with darker glass cards so the words stay easy to read over it. make.set_mode switches it on.
LIVE = False
_KEY = [(0, 0, 0)]
FLAT = (148, 163, 184)
TICKER_Y = 1000

_fc = {}


def F(size, w="b"):
    key = (size, w)
    if key not in _fc:
        name = {"r": "Inter-Regular.otf", "b": "Inter-Bold.otf", "x": "Inter-ExtraBold.otf",
                "d": "DejaVuSans-Bold.ttf"}[w]
        _fc[key] = ImageFont.truetype(str(FONTS / name), size)
    return _fc[key]


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def stag(p, k, n=6, span=0.55):
    """progress of element k of n in a staggered intro"""
    start = (1 - span) * (k / max(1, n - 1)) if n > 1 else 0
    return ease((p - start) / span)


def col(ch):
    return UP if ch > 0 else DOWN if ch < 0 else FLAT


def arrow(ch):
    return "▲" if ch > 0 else "▼" if ch < 0 else "■"


def A(c, a):
    return (*c[:3], int(255 * max(0, min(1, a))))


def count_str(s, p):
    """animate a formatted number string (keeps decimals, commas, sign, %)"""
    if p >= 1 or not s:
        return s
    core = s.lstrip("+−-").rstrip("%")
    try:
        v = float(core.replace(",", ""))
    except ValueError:
        return s
    dec = len(core.split(".")[1]) if "." in core else 0
    cur = v * (0.7 + 0.3 * ease(p)) if v else 0
    out = f"{cur:,.{dec}f}"
    return s[: len(s) - len(s.lstrip("+−-"))] + out + ("%" if s.endswith("%") else "")


# ---------- background ----------
_bg = None


def background():
    global _bg
    if _bg is None:
        from PIL import ImageChops
        a, b = (18, 10, 38), (6, 40, 60)
        sw, sh = 64, 36
        small = Image.new("RGB", (sw, sh))
        px = small.load()
        for y in range(sh):
            for x in range(sw):
                t = max(0.0, min(1.0, 0.65 * (y / sh) + 0.35 * (1 - x / sw)))
                px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
        img = small.resize((W, H), Image.BICUBIC)
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([1300, -250, 2200, 550], fill=(124, 58, 237))
        gd.ellipse([-300, 600, 700, 1400], fill=(14, 165, 233))
        gd.ellipse([700, 300, 1300, 800], fill=(60, 30, 120))
        glow = glow.filter(ImageFilter.GaussianBlur(220))
        img = ImageChops.add(img, Image.eval(glow, lambda x: int(x * 0.45)))
        _bg = img.convert("RGBA")
    return _bg


CHAPTERS = [("OVERVIEW", ("hook", "egx30", "days", "market")), ("NEWS", ("drivers",)), ("MOVERS", ("gainers", "losers", "why")),
            ("MONEY & SECTORS", ("most", "sectors", "heatmap")), ("EGP", ("fx",)), ("GOLD", ("gold",)), ("AHEAD", ("watch",)), ("LESSON", ("lesson",))]


# Saturday weekly review: same graphics, "this week" wording. make.py fills this; empty on trading days.
RELABEL = {}
TITLE_OVERRIDE = {}


RELABEL_SUB = []      # (old, new) pieces, e.g. (" today", " this week")


def L(s):
    if not RELABEL or not isinstance(s, str):
        return s
    s = RELABEL.get(s, s)
    for a, b in RELABEL_SUB:
        s = s.replace(a, b)
    return s


class Canvas:
    def chapters(self, kind):
        """small chapter bar above the ticker: where we are in today's review"""
        if kind in (None, "outro"):
            return
        d, x, y = self.d, 60, 981
        for name, kinds in CHAPTERS:
            on = kind in kinds
            w = d.textlength(name, font=F(17, "b")) + 30
            if on:
                d.rounded_rectangle([x, y - 13, x + w, y + 13], 13, fill=A(ACC, 1))
            d.text((x + w / 2, y), name, font=F(17, "b"), fill=(12, 12, 24) if on else A(MUTED, 0.75), anchor="mm")
            x += w + 10

    def title(self, s, sub, p, size=50):
        """section title: slides in, with a yellow bar that grows beside it"""
        s, sub = TITLE_OVERRIDE.get("title") or s, TITLE_OVERRIDE.get("sub", sub)
        a = stag(p, 0, 6)
        h = 54 * ease(p / 0.35)
        self.d.rounded_rectangle([60, 152, 68, 152 + max(h, 1)], 4, fill=A(ACC, a))
        self.t((88 - 30 * (1 - a), 150), s, size, "x", WHITE, a)
        if sub:
            self.t((88 - 30 * (1 - a), 214), sub, 24, "r", MUTED, a)

    live = False      # the vertical Canvases (Shorts) never use the LIVE look

    def __init__(self, date_label, section):
        self.live = LIVE and type(self) is Canvas     # only the 16:9 review; the vertical Canvases keep their own
        if self.live:   # drawn twice, on black and on white (draw() works out each pixel's see-through amount)
            self.base = None
            self.ov = Image.new("RGB", (W, H), _KEY[0])
            self.d = ImageDraw.Draw(self.ov, "RGBA")
        else:
            self.base = background().copy()
            self.ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            self.d = ImageDraw.Draw(self.ov)
        d = self.d
        d.text((60, 34), "EGX STOCKS TODAY", font=F(44, "x"), fill=WHITE)
        tw = d.textlength("EGX STOCKS TODAY", font=F(44, "x"))
        d.text((60 + tw + 34, 44), L("DAILY MARKET REVIEW"), font=F(30, "b"), fill=ACC)
        d.text((W - 60, 44), date_label, font=F(28, "r"), fill=MUTED, anchor="ra")
        if section and section in ("Market overview",):
            d.text((60, 110), section.upper(), font=F(24, "b"), fill=A(MUTED, 0.9))
        d.rectangle([0, TICKER_Y, W, H], fill=(8, 8, 16, 255))

    # primitives -------------------------------------------------------
    def card(self, box, a=1.0, dy=0.0, hl=0.0):
        x0, y0, x1, y1 = box
        y0 += dy
        y1 += dy
        if self.live:   # glass card, as in the Shorts
            self.d.rounded_rectangle([x0, y0, x1, y1], 24, fill=(22, 22, 60, int(190 * a)),
                                     outline=(255, 255, 255, int(60 * a)), width=2)
            self.d.line([(x0 + 24, y0 + 1), (x1 - 24, y0 + 1)], fill=(255, 255, 255, int(90 * a)), width=2)
        else:
            self.d.rounded_rectangle([x0, y0, x1, y1], 24, fill=(255, 255, 255, int(23 * a)),
                                     outline=(255, 255, 255, int(51 * a)), width=1)
        if hl > 0:
            self.d.rounded_rectangle([x0, y0, x1, y1], 24, outline=A(ACC, hl * a), width=3)
        return y0

    def t(self, xy, s, size, w="b", c=WHITE, a=1.0, anchor="la"):
        self.d.text(xy, L(s), font=F(size, w), fill=A(c, a), anchor=anchor)

    def tl(self, s, size, w="b"):
        return self.d.textlength(s, font=F(size, w))

    def fit(self, s, size, w, maxw):
        if self.tl(s, size, w) <= maxw:
            return s
        while s and self.tl(s + "…", size, w) > maxw:
            s = s[:-1]
        return s + "…"

    def wrap(self, s, size, w, maxw, lines=2):
        out, cur = [], ""
        for word in s.split():
            tt = (cur + " " + word).strip()
            if self.tl(tt, size, w) <= maxw:
                cur = tt
            else:
                out.append(cur)
                cur = word
        out.append(cur)
        if len(out) > lines:
            out = out[:lines]
            out[-1] = self.fit(out[-1] + " …", size, w, maxw)
        return out

    def pill(self, cx, cy, s, size, c, a=1.0, anchor="c"):
        s = L(s)
        w = self.tl(s, size, "d") + size * 1.1
        h = size * 1.6
        x0 = cx - w / 2 if anchor == "c" else cx
        self.d.rounded_rectangle([x0, cy - h / 2, x0 + w, cy + h / 2], h / 2, fill=A(c, a))
        self.d.text((x0 + w / 2, cy), s, font=F(size, "d"), fill=A((12, 12, 24), a), anchor="mm")
        return w

    def frame(self):
        if self.live:
            return self.ov                      # clear layer: the moving background goes under it later
        return Image.alpha_composite(self.base, self.ov).convert("RGB")


def pct_label(s, ch):
    return f"{arrow(ch)} {s.lstrip('+−-')}"


# ---------- scenes ----------
def line_chart(C, box, pts, p, color, show_axis=True, last_label=None):
    x0, y0, x1, y1 = box
    vals = [v for _, v in pts]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.12 or 1
    lo, hi = lo - pad, hi + pad
    n = len(vals)

    def P(i, v):
        return (x0 + (x1 - x0) * i / (n - 1), y1 - (y1 - y0) * (v - lo) / (hi - lo))
    if show_axis:
        step = 10 ** math.floor(math.log10((hi - lo) / 4))
        for m in (1, 2, 2.5, 5, 10):
            if (hi - lo) / (step * m) <= 5:
                step *= m
                break
        v = math.ceil(lo / step) * step
        while v <= hi:
            yy = P(0, v)[1]
            C.d.line([x0, yy, x1, yy], fill=(255, 255, 255, 22), width=1)
            C.t((x0 - 14, yy), f"{v:,.0f}", 18, "r", MUTED, 0.8, "rm")
            v += step
        for i in (0, n // 2, n - 1):
            d = pts[i][0]
            C.t((P(i, 0)[0], y1 + 16), d[5:].replace("-", "/"), 18, "r", MUTED, 0.8, "ma")
    k = max(2, int(round(1 + (n - 1) * ease(p))))
    xy = [P(i, vals[i]) for i in range(k)]
    if len(xy) >= 2:
        poly = xy + [(xy[-1][0], y1), (xy[0][0], y1)]
        C.d.polygon(poly, fill=A(color, 0.16))
        C.d.line(xy, fill=A(color, 1), width=5, joint="curve")
        ex, ey = xy[-1]
        r = 9
        C.d.ellipse([ex - r, ey - r, ex + r, ey + r], fill=A(color, 1))
        C.d.ellipse([ex - 2 * r, ey - 2 * r, ex + 2 * r, ey + 2 * r], outline=A(color, 0.4), width=3)
        if last_label and p >= 0.98:
            C.t((ex - 16, ey - 30), last_label, 24, "b", color, 1, "rb")


def s_hook(C, v, p, beat, bp):
    ch = v["raw_change"]
    c = col(ch)
    # the last 30 sessions drawn faintly across the whole screen
    hist = v.get("hist") or []
    if len(hist) >= 3:
        vals = [x for _, x in hist]
        lo, hi = min(vals), max(vals)
        pad = (hi - lo) * 0.15 or 1
        lo, hi = lo - pad, hi + pad
        n = len(vals)
        k = max(2, int(round(1 + (n - 1) * ease(p / 0.9))))
        x0, x1, y0, y1 = 60, 1860, 640, 955
        pts = [(x0 + (x1 - x0) * i / (n - 1), y1 - (y1 - y0) * (vals[i] - lo) / (hi - lo)) for i in range(k)]
        C.d.polygon(pts + [(pts[-1][0], y1), (pts[0][0], y1)], fill=A(c, 0.07))
        C.d.line(pts, fill=A(c, 0.35), width=4, joint="curve")
        ex, ey = pts[-1]
        C.d.ellipse([ex - 8, ey - 8, ex + 8, ey + 8], fill=A(c, 0.8))
    a = stag(p, 0, 6)
    C.t((100 - 40 * (1 - a), 170), "EGX30 · CLOSE", 40, "b", MUTED, a)
    C.t((92, 214), count_str(v["close"], stag(p, 1, 6)), 210, "x", WHITE, stag(p, 1, 6))
    b = stag(p, 2, 6)
    if b > 0:
        w = C.pill(100, 520 + 30 * (1 - b), pct_label(v["change"], ch), 60, c, b, anchor="l")
        C.t((100 + w + 30, 520 + 30 * (1 - b)), f"{'+' if ch > 0 else '−'}{v['pts']} points", 44, "b", c, b, "lm")
    hb = stag(p, 5, 6)
    if hb > 0:
        tw = C.tl(v["headline"], 30, "b") + 70
        C.card([100, 630, 100 + tw, 700], hb, dy=20 * (1 - hb))
        C.t((135, 665 + 20 * (1 - hb)), v["headline"], 30, "b", ACC, hb, "lm")
    side = [x for x in (v.get("top_g"), v.get("top_l")) if x]
    if v.get("value"):
        side.append(("VALUE TRADED", f"EGP {v['value']} bn", None, None))
    for i, (lab, big, pct, raw) in enumerate(side):
        e = stag(p, 2 + i, 6)
        dx = 160 * (1 - e)
        y = 160 + i * 140
        C.card([1300 + dx, y, 1860 + dx, y + 120], e)
        C.t((1334 + dx, y + 30), lab, 22, "b", MUTED, e, "lm")
        C.t((1334 + dx, y + 78), count_str(big, e) if pct is None else big, 44, "x", WHITE, e, "lm")
        if pct is not None:
            C.t((1826 + dx, y + 78), pct_label(pct, raw), 36, "d", col(raw), e, "rm")


def s_egx30(C, v, p, beat, bp):
    ch = v["raw_change"]
    a = stag(p, 0, 5)
    C.card([60, 150, 1260, 960], a)
    C.t((100, 180), "EGX30 · LAST 30 SESSIONS", 26, "b", MUTED, a)
    C.t((100, 216), count_str(v["close"], p), 74, "x", WHITE, a)
    w = C.tl(count_str(v["close"], 1), 74, "x")
    if a > 0:
        C.pill(100 + w + 30, 262, pct_label(v["change"], ch), 34, col(ch), a, anchor="l")
    if len(v["hist"]) >= 3:
        line_chart(C, (190, 360, 1210, 880), v["hist"], p, col(ch), last_label=None)
    C.t((1220, 930), "Source: Halan Borsa / TradingView daily closes", 16, "r", MUTED, 0.7, "ra")
    rows = [("OPEN", v["open"], WHITE), ("HIGH", v["high"], UP), ("LOW", v["low"], DOWN), ("CLOSE", v["close"], WHITE)]
    for i, (lab, val, c) in enumerate(rows):
        e = stag(p, i + 1, 7)
        y = 150 + i * 132
        C.card([1300, y, 1860, y + 116], e, dy=20 * (1 - e))
        C.t((1336, y + 22 + 20 * (1 - e)), lab, 24, "b", MUTED, e)
        C.t((1824, y + 58 + 20 * (1 - e)), count_str(val, e), 46, "x", c, e, "rm")
    e = stag(p, 6, 7)
    y = 690
    C.card([1300, y, 1860, 960], e)
    C.t((1336, y + 24), "PERFORMANCE", 24, "b", MUTED, e)
    for i, (lab, s, raw) in enumerate(v["perf"]):
        yy = y + 90 + i * 60
        C.t((1336, yy), lab, 28, "r", WHITE, e, "lm")
        C.t((1824, yy), pct_label(s, raw), 30, "d", col(raw), e, "rm")


def s_market(C, v, p, beat, bp):
    n = len(v["cards"])
    cw = (1800 - 30 * (n - 1)) / n
    for i, (name, close, chs, raw) in enumerate(v["cards"]):
        e = stag(p, i, 6)
        x = 60 + i * (cw + 30)
        y = C.card([x, 150, x + cw, 400], e, dy=30 * (1 - e))
        C.t((x + 36, y + 30), name, 30, "b", MUTED, e)
        C.t((x + 36, y + 80), count_str(close, e), 80, "x", WHITE, e)
        C.t((x + 36, y + 190), pct_label(chs, raw), 38, "d", col(raw), e)
    e = stag(p, 3, 6)
    C.card([60, 430, 1860, 640], e)
    C.t((96, 456), "MARKET BREADTH", 26, "b", MUTED, e)
    up, fl, dn = v["breadth"]
    tot = max(1, up + fl + dn)
    bx0, bx1, by = 96, 1824, 520
    g = ease((p - 0.45) / 0.5)
    wu, wf, wd = [(bx1 - bx0) * x / tot * g for x in (up, fl, dn)]
    C.d.rounded_rectangle([bx0, by, bx1, by + 46], 12, fill=(255, 255, 255, 18))
    if g > 0:
        C.d.rectangle([bx0, by, bx0 + wu, by + 46], fill=A(UP, e))
        C.d.rectangle([bx0 + wu, by, bx0 + wu + wf, by + 46], fill=A(FLAT, e))
        C.d.rectangle([bx1 - wd, by, bx1, by + 46], fill=A(DOWN, e))
    ut, ft, dt_ = v["breadth_txt"]
    C.t((bx0, 600), f"▲ {ut} up", 30, "d", UP, e, "lm")
    C.t(((bx0 + bx1) / 2, 600), f"■ {ft} unchanged", 30, "d", FLAT, e, "mm")
    C.t((bx1, 600), f"▼ {dt_} down", 30, "d", DOWN, e, "rm")
    e = stag(p, 4, 6)
    C.card([60, 670, 945, 960], e, dy=30 * (1 - e))
    C.t((96, 700), "VALUE TRADED", 26, "b", MUTED, e)
    C.t((96, 760), f"EGP {count_str(v['value'], e)} bn", 84, "x", WHITE, e)
    C.t((96, 880), "All listed stocks · TradingView", 22, "r", MUTED, e * 0.8)
    e = stag(p, 5, 6)
    if v.get("mcap"):
        C.card([975, 670, 1860, 960], e, dy=30 * (1 - e))
        C.t((1011, 700), "MARKET CAP", 26, "b", MUTED, e)
        C.t((1011, 760), f"EGP {count_str(v['mcap'], e)} tn", 84, "x", WHITE, e)
        chg, raw = v["mcap_chg"]
        C.t((1011, 880), f"{'+' if raw > 0 else '−'}EGP {chg} bn today", 30, "b", col(raw), e)


VIS_LANG = "en"   # 20 Dec 2026: the Arabic review shows the Arabic headlines its voice reads, so the highlight matches


def F_ar(size, w="b"):
    key = ("ar", size, w)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(str(FONTS / ("Tajawal-ExtraBold.ttf" if w == "x" else "Tajawal-Bold.ttf")), size)
    return _fc[key]


def s_drivers(C, v, p, beat, bp):
    C.title("WHAT MOVED THE EGYPTIAN MARKET TODAY", "Egypt-related headlines from the last 24 hours. News is context, not proof of cause.", p, 46)
    ar = VIS_LANG == "ar" and bool(v.get("items_ar"))
    items = v["items_ar"] if ar else v["items"]
    n = max(1, len(items))
    hgt = min(170, (960 - 270 - 20 * (n - 1)) / n)
    for i, (title, src) in enumerate(items):
        e = stag(p, i + 1, n + 1)
        y = 270 + i * (hgt + 20)
        hl = (1.0 if i < beat else ease(bp)) if (i <= beat) else 0
        hl = ease(bp) if i == beat else 0
        dx = 120 * (1 - e)
        C.card([60 + dx, y, 1860 + dx, y + hgt], e, hl=hl)
        C.d.rounded_rectangle([60 + dx, y, 72 + dx, y + hgt], 6, fill=A(ACC if i == beat else MUTED, e))
        if ar:   # right-to-left, Arabic font, right-aligned inside the card
            fa = F_ar(40, "b")
            words_, lines, cur = title.split(), [], ""
            for wd in words_:
                tt = (cur + " " + wd).strip()
                if C.d.textlength(tt, font=fa, direction="rtl") <= 1660:
                    cur = tt
                else:
                    lines.append(cur)
                    cur = wd
            lines.append(cur)
            if len(lines) > 2:
                lines = lines[:2]
                lines[-1] += " …"
            for j, ln in enumerate(lines):
                C.d.text((1810 + dx, y + 22 + j * 50), ln, font=fa, fill=A(WHITE, e), anchor="ra", direction="rtl")
        else:
            lines = C.wrap(title, 36, "b", 1660, 2)
            for j, ln in enumerate(lines):
                C.t((110 + dx, y + 26 + j * 46), ln, 36, "b", WHITE, e)
        if ar:
            if src:
                C.d.text((1810 + dx, y + hgt - 46), src, font=F_ar(26, "b"), fill=A(ACC if i == beat else MUTED, e),
                         anchor="ra", direction="rtl")
            continue
        src = src if (src and src.isascii()) else ""
        C.t((110 + dx, y + hgt - 40), (src or "").upper(), 22, "b", ACC if i == beat else MUTED, e)


def bars(C, rows, p, beat, bp, title, sub, kind):
    C.title(title, sub, p)
    n = max(1, len(rows))
    top, rh = 280, min(132, (960 - 280) / n)
    mx = max(abs(r["val"]) for r in rows) or 1
    for i, r in enumerate(rows):
        e = stag(p, i + 1, n + 1)
        y = top + i * rh
        hl = ease(bp) if i == beat else (0.35 if 0 <= beat and i < beat else 0)
        C.card([60, y, 1860, y + rh - 16], e, hl=ease(bp) if i == beat else 0)
        cy0 = y + (rh - 16) / 2
        C.d.ellipse([84, cy0 - 20, 124, cy0 + 20], fill=A(ACC if i == beat else (255, 255, 255), e * (1 if i == beat else 0.14)))
        C.t((104, cy0), str(i + 1), 22, "x", (12, 12, 24) if i == beat else WHITE, e, "mm")
        C.t((146, cy0 - 18), r["tic"], 34, "x", WHITE, e, "lm")
        C.t((146, cy0 + 20), C.fit(r["name"], 22, "r", 290), 22, "r", MUTED, e, "lm")
        bx0, bx1 = 450, 1380
        L = (bx1 - bx0) * abs(r["val"]) / mx * ease((p - 0.2 - 0.08 * i) / 0.6)
        cy = y + (rh - 16) / 2
        C.d.rounded_rectangle([bx0, cy - 22, bx0 + max(L, 2), cy + 22], 10, fill=A(r["c"], e * (0.65 + 0.35 * (1 if i == beat else 0))))
        C.t((bx0 + L + 18, cy), r["lab"], 32, "d", r["c"], e, "lm")
        C.t((1824, cy), r["right"], 30, "b", WHITE, e, "rm")
    C.t((1860, 952), "Source: TradingView · EGX", 16, "r", MUTED, 0.7, "rs")


def s_movers(C, v, p, beat, bp, kind):
    rows = [{"tic": t, "name": nm, "val": raw, "c": col(raw), "lab": pct_label(chs, raw),
             "right": f"EGP {price}"} for t, nm, price, chs, raw in v["bars"]]
    title = "TOP 5 GAINERS" if kind == "gainers" else "TOP 5 LOSERS"
    bars(C, rows, p, beat, bp, title, "Stocks with at least EGP 1M traded today", kind)


def s_most(C, v, p, beat, bp):
    unit = v.get("unit", "M")
    rows = [{"tic": t, "name": nm, "val": vt, "c": (56, 189, 248), "lab": f"EGP {m} {unit}",
             "right": pct_label(chs, raw)} for t, nm, m, chs, raw, vt in v["bars"]]
    bars(C, rows, p, beat, bp, "MOST TRADED BY VALUE", "Where the money went today", "most")
    for i, (t, nm, m, chs, raw, vt) in enumerate(v["bars"]):
        pass


def s_why(C, v, p, beat, bp):
    C.title("TODAY'S MOVERS IN THE NEWS", "Same-day news that names the company", p, 46)
    items = v["items"][:4]
    wide = len(items) <= 2          # one or two stories: full-width cards
    for i, (tic, nm, chs, raw, news) in enumerate(items):
        e = stag(p, i + 1, 5)
        if wide:
            cx, cy, cw = 60, 270 + i * 345, 1800
        else:
            cx, cy, cw = 60 + (i % 2) * 915, 270 + (i // 2) * 345, 885
        C.card([cx, cy, cx + cw, cy + 320], e, dy=30 * (1 - e), hl=ease(bp) if i == beat else 0)
        C.t((cx + 36, cy + 30), tic, 44, "x", WHITE, e)
        C.pill(cx + 36 + C.tl(tic, 44, "x") + 30, cy + 58, pct_label(chs, raw), 28, col(raw), e, anchor="l")
        C.t((cx + 36, cy + 100), C.fit(nm, 24, "r", 800), 24, "r", MUTED, e)
        txt = news[0] if news else "In today's Arabic-language business news"
        for j, ln in enumerate(C.wrap(txt, 28, "b", cw - 75, 3)):
            C.t((cx + 36, cy + 150 + j * 38), ln, 28, "b", WHITE if news else MUTED, e)


def s_sectors(C, v, p, beat, bp):
    C.title("SECTORS TODAY", "Weighted by market cap · TradingView sectors", p)
    rows = v["bars"]
    n = len(rows)
    rh = min(60, (960 - 280) / n)
    lo = min(0, min(r[2] for r in rows))
    hi = max(0, max(r[2] for r in rows))
    span = (hi - lo) or 1
    X0, X1 = 600, 1700
    axis = X0 + (X1 - X0) * (-lo) / span
    C.d.line([axis, 270, axis, 270 + n * rh], fill=(255, 255, 255, 60), width=2)
    for i, (name, s, raw) in enumerate(rows):
        e = stag(p, i, n + 2)
        cy = 270 + i * rh + rh / 2
        C.t((560, cy), name, 26, "b", WHITE, e, "rm")
        L = (X1 - X0) * abs(raw) / span * ease((p - 0.15 - 0.03 * i) / 0.6)
        c = col(raw)
        if raw >= 0:
            C.d.rounded_rectangle([axis + 2, cy - rh * 0.32, axis + 2 + max(L, 2), cy + rh * 0.32], 8, fill=A(c, e))
            C.t((axis + L + 16, cy), s, 26, "b", c, e, "lm")
        else:
            C.d.rounded_rectangle([axis - 2 - max(L, 2), cy - rh * 0.32, axis - 2, cy + rh * 0.32], 8, fill=A(c, e))
            C.t((axis + 16 if axis < X1 - 120 else axis - L - 16, cy), s, 26, "b", c, e, "lm" if axis < X1 - 120 else "rm")


def squarify(items, x, y, w, h):
    """items: list of (value, payload) sorted desc -> list of (rect, payload)"""
    out = []
    items = [it for it in items if it[0] > 0]
    tot = sum(v for v, _ in items)
    if not items:
        return out
    scale = w * h / tot
    items = [(v * scale, pl) for v, pl in items]

    def worst(row, side):
        s = sum(r[0] for r in row)
        return max(max(side * side * r[0] / (s * s), s * s / (side * side * r[0])) for r in row)
    while items:
        side = min(w, h)
        row = [items.pop(0)]
        while items and worst(row + [items[0]], side) <= worst(row, side):
            row.append(items.pop(0))
        s = sum(r[0] for r in row)
        if w >= h:
            cw = s / h
            yy = y
            for a, pl in row:
                ch = a / cw
                out.append(((x, yy, cw, ch), pl))
                yy += ch
            x += cw
            w -= cw
        else:
            rh = s / w
            xx = x
            for a, pl in row:
                cw = a / rh
                out.append(((xx, y, cw, rh), pl))
                xx += cw
            y += rh
            h -= rh
    return out


def heat_col(ch):
    t = max(-1, min(1, ch / 4))
    if t >= 0:
        base, tgt = (40, 44, 70), (16, 185, 129)
    else:
        base, tgt, t = (40, 44, 70), (244, 63, 94), -t
    return tuple(int(b + (g - b) * (0.25 + 0.75 * t)) for b, g in zip(base, tgt))


def s_heatmap(C, v, p, beat, bp):
    C.title("MARKET HEATMAP", "40 largest companies · size = market value · colour = today's move", p)
    cells = sorted(v["cells"], key=lambda c: -c[1])
    rects = squarify([(c[1], c) for c in cells], 60, 270, 1800, 700)
    for k, ((x, y, w, h), (name, cap, s, raw)) in enumerate(rects):
        e = ease((p - 0.1 - 0.015 * k) / 0.35)
        if e <= 0:
            continue
        if w < 8 or h < 8:
            continue
        sh = (1 - e) * min(w, h) * 0.3
        bx = [x + 3 + sh, y + 3 + sh, x + w - 3 - sh, y + h - 3 - sh]
        if bx[2] - bx[0] < 2 or bx[3] - bx[1] < 2:
            continue
        C.d.rounded_rectangle(bx, min(10, (bx[2] - bx[0]) / 2, (bx[3] - bx[1]) / 2), fill=A(heat_col(raw), e))
        if w > 90 and h > 56:
            sz = int(max(18, min(44, min(w / 5, h / 3))))
            C.t((x + w / 2, y + h / 2 - sz * 0.45), name, sz, "x", WHITE, e, "mm")
            C.t((x + w / 2, y + h / 2 + sz * 0.6), s, int(sz * 0.7), "b", WHITE, e * 0.9, "mm")
    C.t((1860, 228), "Source: TradingView · EGX", 18, "r", MUTED, 0.7, "rm")


def s_fx(C, v, p, beat, bp):
    C.title("THE EGYPTIAN POUND", None, p)
    for i, (pair, main, lab, chs, raw, mkt) in enumerate(v["cards"]):
        e = stag(p, i + 1, 4)
        x = 60 + i * 915
        C.card([x, 260, x + 885, 900], e, dy=40 * (1 - e))
        C.t((x + 40, 300), pair, 40, "b", MUTED, e)
        C.t((x + 40, 380), count_str(main, e), 150, "x", WHITE, e)
        C.t((x + 40, 570), lab, 28, "r", MUTED, e)
        if chs:
            C.pill(x + 40, 660, pct_label(chs, raw) + " on the day", 34, col(raw), e, anchor="l")
        if mkt:
            C.t((x + 40, 750), f"Market rate (TradingView): {mkt}", 30, "b", WHITE, e)
        C.t((x + 40, 850), "Sources: Central Bank of Egypt · TradingView", 20, "r", MUTED, e * 0.8)


def s_gold(C, v, p, beat, bp):
    C.title("GOLD & SILVER", None, p)
    loc = v.get("local")
    k = 1
    if loc:
        k21, k24, silv, src = loc
        rows = [("GOLD 21K / gram", f"EGP {k21}"), ("GOLD 24K / gram", f"EGP {k24}")]
        if silv:
            rows.append(("SILVER 999 / gram", f"EGP {silv}"))
        C.t((60, 225), "IN EGYPT", 28, "b", ACC, stag(p, 0, 6))
        for i, (lab, val) in enumerate(rows):
            e = stag(p, k, 6); k += 1
            y = 270 + i * 230
            C.card([60, y, 1000, y + 205], e, dy=30 * (1 - e))
            C.t((100, y + 30), lab, 30, "b", MUTED, e)
            C.t((100, y + 80), count_str(val, e), 84, "x", ACC if "GOLD" in lab else WHITE, e)
        C.t((60, 958), f"Local prices: {src}; silver: isagha.com", 16, "r", MUTED, 0.7, "lb")
    C.t((1060, 225), "GLOBAL (USD / ounce)", 28, "b", ACC, stag(p, 0, 6))
    for i, (name, val, s, raw) in enumerate(v["glob"]):
        e = stag(p, k, 6); k += 1
        y = 270 + i * 345
        C.card([1060, y, 1860, y + 315], e, dy=30 * (1 - e))
        C.t((1100, y + 30), name, 34, "b", MUTED, e)
        C.t((1100, y + 90), "$" + count_str(val, e), 96, "x", WHITE, e)
        C.pill(1100, y + 250, pct_label(s, raw), 32, col(raw), e, anchor="l")


def s_watch(C, v, p, beat, bp):
    C.title("WHAT TO WATCH", "Scheduled dates from the company calendar (TradingView)", p)
    items = v["items"]
    if not items:
        e = stag(p, 1, 3)
        C.card([60, 300, 1860, 600], e)
        C.t((W / 2, 450), "No scheduled earnings or dividend dates in the next 7 days", 40, "b", MUTED, e, "mm")
        return
    rh = min(112, (960 - 280) / len(items))
    for i, (sym, kind, date, *rest) in enumerate(items):
        e = stag(p, i + 1, len(items) + 1)
        y = 280 + i * rh
        dx = 100 * (1 - e)
        C.card([60 + dx, y, 1860 + dx, y + rh - 14], e, hl=ease(bp) if i == beat else 0)
        cy = y + (rh - 14) / 2
        C.pill(100 + dx, cy, date, 28, ACC, e, anchor="l")
        C.t((640 + dx, cy), sym, 40, "x", WHITE, e, "lm")
        if rest and rest[0]:
            C.t((820 + dx, cy), C.fit(rest[0], 26, "r", 680), 26, "r", MUTED, e, "lm")
        C.t((1824 + dx, cy), kind.upper(), 30, "b", MUTED, e, "rm")


def s_lesson(C, v, p, beat, bp):
    """today's beginner lesson: title, one-line question, three key points"""
    C.title(v.get("title", "BEGINNER LESSON"), v.get("sub", ""), p)
    pts = v.get("points") or []
    n = max(1, len(pts))
    h = min(190, (900 - 290 - 24 * (n - 1)) / n)
    for k, (key, text) in enumerate(pts):
        a = stag(p, k + 1, n + 1)
        y0 = 290 + k * (h + 24)
        dx = 80 * (1 - a)
        C.card([60 + dx, y0, 1860 + dx, y0 + h], a, hl=ease(bp) if k == beat else 0)
        cy = y0 + h / 2
        C.d.ellipse([100 + dx, cy - 34, 168 + dx, cy + 34], fill=A(ACC, a))
        C.t((134 + dx, cy), str(k + 1), 36, "x", (12, 12, 24), a, "mm")
        C.t((210 + dx, cy), key, 42, "x", ACC, a, "lm")
        C.t((760 + dx, cy), C.fit(text, 38, "b", 1060), 38, "b", WHITE, a, "lm")


def s_outro(C, v, p, beat, bp):
    """end slide, fully drawn into the video (Mr Samra, 17 Dec 2026): no empty boxes waiting for YouTube Studio
    elements. Left = today's recap; right = the video to watch next (its link is the first line of the description).
    21 Dec 2026: the Arabic review gets this slide in Arabic, and the voice names the same video the slide shows."""
    ch = v["raw_change"]
    nx = v.get("next") or {}
    if VIS_LANG == "ar":
        return s_outro_ar(C, v, p, ch, nx)
    e = stag(p, 0, 4)
    C.t((80, 230), "THANKS FOR", 60, "x", MUTED, e)
    C.t((80, 300), "WATCHING", 110, "x", WHITE, e)
    e2 = stag(p, 1, 4)
    C.t((80, 480), f"EGX30 {v['close']}", 54, "b", WHITE, e2)
    C.pill(80, 590, pct_label(v["change"], ch), 44, col(ch), e2, anchor="l")
    e3 = stag(p, 2, 4)
    C.t((80, 700), "New review after every EGX trading session", 32, "b", MUTED, e3)
    C.t((80, 750), "YouTube · TikTok · Instagram · Facebook", 32, "b", ACC, e3)
    C.t((80, 900), "Data only · Not investment advice · AI-generated voice", 24, "b", MUTED, e3)
    e4 = stag(p, 3, 4)
    x0, y0, x1, y1 = 1040 + 60 * (1 - e4), 200, 1860 + 60 * (1 - e4), 880
    C.card([x0, y0, x1, y1], e4, hl=0.9 * e4)
    C.pill(x0 + 40, y0 + 60, "WATCH NEXT", 30, ACC, e4, anchor="l")
    C.t((x0 + 40, y0 + 130), nx.get("kicker", "MORE ON THE CHANNEL"), 30, "b", MUTED, e4)
    for j, ln in enumerate(C.wrap(nx.get("title", "Every EGX review in one playlist"), 64, "x", x1 - x0 - 80, 3)):
        C.t((x0 + 40, y0 + 190 + j * 78), ln, 64, "x", WHITE, e4)
    if nx.get("sub"):
        for j, ln in enumerate(C.wrap(nx["sub"], 32, "b", x1 - x0 - 80, 2)):
            C.t((x0 + 40, y0 + 450 + j * 44), ln, 32, "b", MUTED, e4)
    C.t((x0 + 40, y1 - 70), "▶  Link in the description", 36, "x", ACC, e4)


def s_outro_ar(C, v, p, ch, nx):
    """the same end slide in Arabic, right to left: recap on the right, the next video on the left"""
    def ta(xy, s, size, w, c, a):
        if a > 0.01:
            C.d.text(xy, s, font=F_ar(size, w), fill=A(c, a), anchor="ra", direction="rtl")
    e = stag(p, 0, 4)
    ta((1840, 210), "شكرا", 64, "x", MUTED, e)
    ta((1840, 290), "إنك اتفرجت", 104, "x", WHITE, e)
    e2 = stag(p, 1, 4)
    C.t((1840, 480), f"EGX30 {v['close']}", 54, "b", WHITE, e2, anchor="ra")
    C.pill(1840 - C.tl(pct_label(v["change"], ch), 44) - 60, 590, pct_label(v["change"], ch), 44, col(ch), e2, anchor="l")
    e3 = stag(p, 2, 4)
    ta((1840, 680), "مراجعة جديدة بعد كل جلسة تداول", 36, "b", MUTED, e3)
    C.t((1840, 750), "YouTube · TikTok · Instagram · Facebook", 32, "b", ACC, e3, anchor="ra")
    ta((1840, 880), "بيانات بس · مش توصية استثمارية · الصوت بالذكاء الاصطناعي", 28, "b", MUTED, e3)
    e4 = stag(p, 3, 4)
    x0, y0, x1, y1 = 60 - 60 * (1 - e4), 200, 880 - 60 * (1 - e4), 880
    C.card([x0, y0, x1, y1], e4, hl=0.9 * e4)
    ta((x1 - 40, y0 + 40), "شوف كمان", 40, "x", ACC, e4)
    ta((x1 - 40, y0 + 120), nx.get("kicker_ar", "أكتر على القناة"), 34, "b", MUTED, e4)
    title = nx.get("title_ar", "كل المراجعات في قائمة واحدة")
    size = 58
    while size > 30 and C.d.textlength(title, font=F_ar(size, "x"), direction="rtl") > x1 - x0 - 80:
        size -= 2
    ta((x1 - 40, y0 + 190), title, size, "x", WHITE, e4)
    if nx.get("sub_ar"):
        ta((x1 - 40, y0 + 300), nx["sub_ar"], 34, "b", MUTED, e4)
    ta((x1 - 40, y1 - 90), "اللينك في الوصف", 40, "x", ACC, e4)


SECTION = {"hook": "", "egx30": "Market overview", "market": "Market overview", "drivers": "What moved the market",
           "gainers": "Top movers", "losers": "Top movers", "why": "Top movers", "most": "Liquidity",
           "sectors": "Sectors", "heatmap": "Heatmap", "fx": "Egyptian pound", "gold": "Gold & silver",
           "watch": "What to watch", "outro": "", "days": "Sectors", "lesson": "Beginner lesson"}


def draw(scene, date_label, p, beat=-1, bp=0.0):
    TITLE_OVERRIDE.clear()
    TITLE_OVERRIDE.update({k: scene["vis"][k] for k in ("title", "sub") if k in scene["vis"]})
    C = Canvas(date_label, SECTION.get(scene["kind"], ""))
    C.chapters(scene["kind"])
    v, k = scene["vis"], scene["kind"]
    fn = {"hook": s_hook, "egx30": s_egx30, "market": s_market, "drivers": s_drivers, "why": s_why,
          "most": s_most, "sectors": s_sectors, "heatmap": s_heatmap, "fx": s_fx, "gold": s_gold,
          "watch": s_watch, "outro": s_outro, "days": s_sectors, "lesson": s_lesson}.get(k)
    if LIVE and not _KEY[1:]:
        _KEY.append(1)
        try:
            layers = []
            for key in ((0, 0, 0), (255, 255, 255)):
                _KEY[0] = key
                layers.append(draw(scene, date_label, p, beat, bp))
        finally:
            _KEY[:] = [(0, 0, 0)]
        return unmatte(*layers)
    if k in ("gainers", "losers"):
        s_movers(C, v, p, beat, bp, k)
    else:
        fn(C, v, p, beat, bp)
    return C.frame()


def unmatte(on_black, on_white):
    """the same picture drawn on black and on white -> one see-through layer (RGBA) that looks exactly the same
    over any background, so the review's graphics can sit on the moving background"""
    import numpy as np
    b = np.asarray(on_black, dtype=np.float32)
    w = np.asarray(on_white, dtype=np.float32)
    a = np.clip(255.0 - (w - b).mean(axis=2), 0, 255)
    rgb = np.where(a[..., None] > 0, b * 255.0 / np.maximum(a[..., None], 1), 0)
    out = np.dstack([np.clip(rgb, 0, 255), a]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def ticker_strip(items, height=80):
    """one long PNG strip (repeated twice for seamless scrolling)"""
    f, fb = F(34, "x"), F(32, "d")
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    segs = []
    for it in items:
        a = f"{it['name']} {it['close']:,.2f}"
        b = f" {arrow(it['change'])}{abs(it['change']):.2f}%"
        segs.append((a, b, col(it["change"]), tmp.textlength(a, font=f), tmp.textlength(b, font=fb)))
    one = sum(w1 + w2 + 70 for _, _, _, w1, w2 in segs)
    img = Image.new("RGBA", (int(one * 2), height), (8, 8, 16, 255))
    d = ImageDraw.Draw(img)
    x = 0
    for _ in range(2):
        for a, b, c, w1, w2 in segs:
            d.text((x, height / 2), a, font=f, fill=WHITE, anchor="lm")
            d.text((x + w1, height / 2), b, font=fb, fill=c, anchor="lm")
            x += w1 + w2 + 70
    return img, one
