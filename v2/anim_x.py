"""Graphics for the extra daily series (Stock Spotlight, Finance Explained, EGX vs the World, Quiz).

Same brand as the daily review (background, fonts, colours, ticker), but its own look so the series feels different:
centred titles that wipe in, one accent colour per series, cards that pop in from the centre,
step dots at the bottom instead of the chapter bar, and a countdown + reveal in the quiz.
draw(scene, label, p, beat, bp)          16:9 frame
draw_v(scene, title, label, p, beat, bp) 9:16 frame for the Shorts
"""
from PIL import Image, ImageDraw

import anim
import anim_v
from anim import A, DOWN, FLAT, MUTED, UP, WHITE, F, col, count_str, ease, stag

DARK = (12, 12, 24)


class XCanvas(anim.Canvas):
    def __init__(self, label, v, vertical=False, short_title=None):
        self.vert = vertical
        self.W, self.H = (1080, 1920) if vertical else (1920, 1080)
        self.acc = tuple(v.get("accent") or anim.ACC)
        self.base = (anim_v.background_v() if vertical else anim.background()).copy()
        self.ov = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.ov)
        d, W = self.d, self.W
        series = v.get("series_en") or ""
        if vertical:
            d.text((W / 2, 120), "EGX STOCKS TODAY", font=F(58, "x"), fill=WHITE, anchor="mm")
            d.text((W / 2, 190), label.upper(), font=F(32, "b"), fill=MUTED, anchor="mm")
            t = short_title or series
            w = d.textlength(t, font=F(42, "x")) + 80
            d.rounded_rectangle([W / 2 - w / 2, 250, W / 2 + w / 2, 330], 40, fill=A(self.acc, 1))
            d.text((W / 2, 290), t, font=F(42, "x"), fill=DARK, anchor="mm")
            self.top, self.bot = 380, 1600
        else:
            d.text((60, 34), "EGX STOCKS TODAY", font=F(44, "x"), fill=WHITE)
            x = 60 + d.textlength("EGX STOCKS TODAY", font=F(44, "x")) + 30
            w = d.textlength(series, font=F(26, "x")) + 44
            d.rounded_rectangle([x, 36, x + w, 84], 24, fill=A(self.acc, 1))
            d.text((x + w / 2, 60), series, font=F(26, "x"), fill=DARK, anchor="mm")
            d.text((W - 60, 44), label, font=F(28, "r"), fill=MUTED, anchor="ra")
            for i in range(0, W, 8):        # thin accent line under the header, fading at both ends
                a = max(0.0, 1 - abs(i - W / 2) / (W / 2)) * 0.5
                d.line([i, 104, i + 6, 104], fill=A(self.acc, a), width=2)
            d.rectangle([0, anim.TICKER_Y, W, self.H], fill=(8, 8, 16, 255))
            self.top, self.bot = 140, 950
            st = v.get("step")
            if st:                           # step dots instead of the chapter bar
                i, n = st
                gap = 34
                x0 = W / 2 - gap * (n - 1) / 2
                for k in range(n):
                    cx = x0 + k * gap
                    if k == i:
                        d.rounded_rectangle([cx - 18, 973, cx + 18, 987], 7, fill=A(self.acc, 1))
                    else:
                        d.ellipse([cx - 6, 974, cx + 6, 986], fill=A(WHITE, 0.6 if k < i else 0.22))

    # ------------------------------------------------------------ pieces
    def frame(self):
        if self.vert:   # same platform safe zone as the daily Shorts
            return anim_v.safe_frame(self.base, self.ov)
        return Image.alpha_composite(self.base, self.ov).convert("RGB")

    def fs(self, s, size, w, maxw, minsize=22):
        while size > minsize and self.tl(s, size, w) > maxw:
            size -= 2
        return size

    def wipe(self, xy, s, size, w, c, frac, anchor="mm"):
        """text revealed left to right"""
        if frac <= 0:
            return
        font = F(size, w)
        l, t, r, b = self.d.textbbox(xy, s, font=font, anchor=anchor)
        layer = Image.new("RGBA", (int(r - l) + 4, int(b - t) + 4), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((xy[0] - l + 2, xy[1] - t + 2), s, font=font, fill=A(c, 1), anchor=anchor)
        cw = max(1, int(layer.width * min(1.0, frac)))
        self.ov.alpha_composite(layer.crop((0, 0, cw, layer.height)), (int(l) - 2, int(t) - 2))

    def head(self, s, p, y=None):
        """centred title with an accent underline that grows from the middle"""
        y = y if y is not None else (self.top + 40 if not self.vert else self.top + 20)
        size = self.fs(s, 56 if not self.vert else 54, "x", self.W - 140)
        self.wipe((self.W / 2, y), s, size, "x", WHITE, ease(p / 0.45))
        half = (self.tl(s, size, "x") / 2 + 20) * ease((p - 0.15) / 0.4)
        if half > 2:
            self.d.rounded_rectangle([self.W / 2 - half, y + 42, self.W / 2 + half, y + 48], 3, fill=A(self.acc, 1))
        return y + 100

    def popcard(self, box, a, hl=0.0, fill=None):
        """card that grows from its centre"""
        x0, y0, x1, y1 = box
        s = 0.9 + 0.1 * ease(a)
        cx, cy, hw, hh = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 * s, (y1 - y0) / 2 * s
        bx = [cx - hw, cy - hh, cx + hw, cy + hh]
        self.d.rounded_rectangle(bx, 26, fill=fill or (255, 255, 255, int(24 * a)),
                                 outline=(255, 255, 255, int(55 * a)), width=1)
        if hl > 0:
            self.d.rounded_rectangle(bx, 26, outline=A(self.acc, hl * a), width=4)
        return bx

    def tile(self, box, label, value, sub, ch, a):
        bx = self.popcard(box, a)
        x0, y0, x1, y1 = bx
        cx, cy, w = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 - 40
        h = y1 - y0
        vs = self.fs(value, int(min(96, h * 0.34)), "x", w)
        self.t((cx, cy - h * 0.27), label, int(min(28, h * 0.11)), "b", MUTED, a, "mm")
        c = col(ch) if ch is not None else WHITE
        self.t((cx, cy + h * 0.02), count_str(value, a), vs, "x", c, a, "mm")
        if sub:
            self.t((cx, cy + h * 0.3), self.fit(sub, int(min(24, h * 0.1)), "r", w), int(min(24, h * 0.1)), "r", MUTED, a, "mm")


# ---------------------------------------------------------------- scenes
def x_title(C, v, p, beat, bp):
    W, top, bot = C.W, C.top, C.bot
    cy = (top + bot) / 2 - (40 if not C.vert else 80)
    r = (300 if not C.vert else 360) * ease(p / 0.6)
    if r > 4:                               # accent rings opening behind the title
        for k, al in ((1.0, 0.35), (1.25, 0.18), (1.5, 0.08)):
            rr = r * k
            C.d.ellipse([W / 2 - rr, cy - rr, W / 2 + rr, cy + rr], outline=A(C.acc, al), width=3)
    a = stag(p, 0, 4)
    badge = v.get("badge") or ""
    bw = C.tl(badge, 30, "x") + 60
    by = cy - (150 if not C.vert else 190)
    C.d.rounded_rectangle([W / 2 - bw / 2, by - 28, W / 2 + bw / 2, by + 28], 28, outline=A(C.acc, a), width=3)
    C.t((W / 2, by), badge, 30, "x", C.acc, a, "mm")
    title = v.get("title") or ""
    size = C.fs(title, 150 if not C.vert else 120, "x", W - 160)
    C.wipe((W / 2, cy), title, size, "x", WHITE, ease((p - 0.15) / 0.45))
    b = stag(p, 2, 4)
    sub = v.get("sub") or ""
    if C.vert:
        for i, line in enumerate(C.wrap(sub, 38, "b", W - 160, 3)):
            C.t((W / 2, cy + 150 + i * 52), line, 38, "b", MUTED, b, "mm")
    else:
        C.t((W / 2, cy + 130), C.fit(sub, 36, "b", W - 240), 36, "b", MUTED, b, "mm")


def _tiles_layout(C, n, y0):
    if C.vert:
        h = min(300, (C.bot - y0 - 30 * (n - 1)) / max(1, n))
        return [(90, y0 + i * (h + 30), C.W - 90, y0 + i * (h + 30) + h) for i in range(n)]
    gap = 40
    w = min(540, (C.W - 160 - gap * (n - 1)) / max(1, n))
    x0 = C.W / 2 - (w * n + gap * (n - 1)) / 2
    y1 = min(C.bot - 40, y0 + 400)
    return [(x0 + i * (w + gap), y0 + 30, x0 + i * (w + gap) + w, y1) for i in range(n)]


def x_stats(C, v, p, beat, bp):
    y = C.head(v.get("title", ""), p)
    tiles = v.get("tiles") or []
    for k, (box, (lab, val, sub, ch)) in enumerate(zip(_tiles_layout(C, len(tiles), y + 20), tiles)):
        C.tile(box, lab, val, sub, ch, stag(p, k + 1, len(tiles) + 1))


def x_formula(C, v, p, beat, bp):
    y = C.head(v.get("title", ""), p)
    f = v.get("formula", "")
    a = stag(p, 1, 4)
    size = C.fs(f, 40 if not C.vert else 34, "x", C.W - 240)
    w = C.tl(f, size, "x") + 80
    bh = 96
    C.d.rounded_rectangle([C.W / 2 - w / 2, y + 20, C.W / 2 + w / 2, y + 20 + bh], 22,
                          fill=A(C.acc, 0.14 * a), outline=A(C.acc, a), width=3)
    C.wipe((C.W / 2, y + 20 + bh / 2), f, size, "x", C.acc, ease((p - 0.2) / 0.4))
    y2 = y + 20 + bh + 40
    lhs = v.get("lhs")
    if lhs:
        C.t((C.W / 2, y2), lhs, 34, "x", WHITE, stag(p, 2, 4), "mm")
        y2 += 30
    terms = v.get("terms") or []
    for k, (box, (lab, val)) in enumerate(zip(_tiles_layout(C, len(terms), y2), terms)):
        if not C.vert:
            box = (box[0], box[1], box[2], min(box[3], box[1] + 260))
        else:
            box = (box[0], box[1], box[2], min(box[3], box[1] + 220))
        C.tile(box, lab, val, None, None, stag(p, k + 2, len(terms) + 2))


def x_range(C, v, p, beat, bp):
    y = C.head(v.get("title", ""), p)
    W = C.W
    x0, x1 = (220, W - 220) if not C.vert else (120, W - 120)
    ty = (y + C.bot) / 2 + (20 if not C.vert else -60)
    a = stag(p, 1, 4)
    C.d.rounded_rectangle([x0, ty - 14, x1, ty + 14], 14, fill=A(WHITE, 0.12 * a))
    pos = max(0.0, min(100.0, float(v.get("pos", 0)))) / 100
    fx = x0 + (x1 - x0) * pos * ease((p - 0.2) / 0.6)
    if fx - x0 > 4:
        C.d.rounded_rectangle([x0, ty - 14, fx, ty + 14], 14, fill=A(C.acc, 0.9 * a))
    e = ease((p - 0.2) / 0.6)
    C.d.ellipse([fx - 22, ty - 22, fx + 22, ty + 22], fill=A(WHITE, a), outline=A(C.acc, a), width=6)
    # price bubble above the marker
    cur = count_str(v.get("cur", ""), e)
    bw = C.tl(cur, 44, "x") + 50
    bx = min(max(fx - bw / 2, 40), W - 40 - bw)
    C.d.rounded_rectangle([bx, ty - 130, bx + bw, ty - 56], 20, fill=A(C.acc, a))
    C.t((bx + bw / 2, ty - 93), cur, 44, "x", DARK, a, "mm")
    c = stag(p, 3, 4)
    sz = 28 if not C.vert else 26
    C.t((x0, ty + 60), "52-WEEK LOW", sz, "b", MUTED, c, "la")
    C.t((x0, ty + 100), v.get("lo", ""), 46, "x", DOWN, c, "la")
    C.t((x1, ty + 60), "52-WEEK HIGH", sz, "b", MUTED, c, "ra")
    C.t((x1, ty + 100), v.get("hi", ""), 46, "x", UP, c, "ra")


def x_bars(C, v, p, beat, bp):
    y = C.head(v.get("title", ""), p)
    rows = v.get("rows") or []
    n = len(rows)
    if not n:
        return
    hl = (v.get("hl") or "").upper()
    rh = min(92 if not C.vert else 130, (C.bot - y - 20) / n)
    mx = max(abs(r[2]) for r in rows) or 1
    neg = any(r[2] < 0 for r in rows)
    if C.vert:
        bx0, bx1 = 90, C.W - 90
    else:
        lx, bx0, bx1 = 620, 660, C.W - 200
    zero = (bx0 + bx1) / 2 if neg else bx0
    half = (bx1 - zero) if not neg else (bx1 - bx0) / 2
    for k, (lab, val, raw) in enumerate(rows):
        a = stag(p, k + 1, n + 1)
        ry = y + 10 + k * rh
        if lab.upper() == hl:
            C.popcard([40 if not C.vert else 50, ry - 6, C.W - 40 if not C.vert else C.W - 50, ry + rh - 12], a, hl=1.0)
        if C.vert:
            C.t((bx0, ry + 8), lab, 30, "b", WHITE, a, "la")
            cy = ry + rh * 0.62
        else:
            cy = ry + rh / 2 - 4
            C.t((lx, cy), C.fit(lab, 32, "b", 520), 32, "b", WHITE, a, "rm")
        L = half * abs(raw) / mx * ease((p - 0.1 - k * 0.04) / 0.5)
        bh = 22 if not C.vert else 26
        if raw >= 0:
            C.d.rounded_rectangle([zero, cy - bh, zero + max(L, 2), cy + bh], 10, fill=A(UP, 0.9 * a))
            C.t((zero + L + 16, cy), val, 30, "x", UP, a, "lm") if zero + L + 170 < C.W else \
                C.t((zero + L - 12, cy), val, 28, "x", DARK, a, "rm")
        else:
            C.d.rounded_rectangle([zero - max(L, 2), cy - bh, zero, cy + bh], 10, fill=A(DOWN, 0.9 * a))
            C.t((zero - L - 16, cy), val, 30, "x", DOWN, a, "rm") if zero - L - 170 > (0 if C.vert else lx) else \
                C.t((zero - L + 12, cy), val, 28, "x", DARK, a, "lm")
    if neg:
        C.d.line([zero, y, zero, y + n * rh], fill=A(WHITE, 0.35), width=2)


def x_points(C, v, p, beat, bp):
    y = C.head(v.get("title", ""), p)
    pts = v.get("points") or []
    n = len(pts)
    if not n:
        return
    gap = 26
    h = min(170 if not C.vert else 260, (C.bot - y - gap * (n - 1)) / n)
    for k, (key, text) in enumerate(pts):
        a = stag(p, k + 1, n + 1)
        y0 = y + k * (h + gap)
        dx = 40 * (1 - a)
        if C.vert:
            box = C.popcard([90, y0, C.W - 90, y0 + h], a)
            C.pill(box[0] + 40, box[1] + 50, key, 30, C.acc, a, anchor="l")
            for i, line in enumerate(C.wrap(text, 36, "b", C.W - 260, 2)):
                C.t((box[0] + 40, box[1] + 100 + i * 46), line, 36, "b", WHITE, a, "la")
        else:
            box = C.popcard([180 + dx, y0, C.W - 180 + dx, y0 + h], a)
            C.d.ellipse([box[0] + 30, (box[1] + box[3]) / 2 - 30, box[0] + 90, (box[1] + box[3]) / 2 + 30], fill=A(C.acc, a))
            C.t((box[0] + 60, (box[1] + box[3]) / 2), str(k + 1), 32, "x", DARK, a, "mm")
            C.t((box[0] + 120, (box[1] + box[3]) / 2), key, 34, "x", C.acc, a, "lm")
            C.t((box[0] + 560, (box[1] + box[3]) / 2), C.fit(text, 34, "b", box[2] - box[0] - 600), 34, "b", WHITE, a, "lm")


LET = ["A", "B", "C", "D"]


def x_quiz(C, v, p, beat, bp):
    """question, 4 options, then (beats) 3-2-1 countdown and the reveal"""
    W, top = C.W, C.top
    a0 = stag(p, 0, 6)
    C.t((W / 2, top + 10), v.get("title", ""), 30, "x", C.acc, a0, "mm")
    q = v.get("question", "")
    qs = 50 if not C.vert else 50
    lines = C.wrap(q, qs, "x", W - (320 if not C.vert else 140), 3)
    for i, line in enumerate(lines):
        C.wipe((W / 2, top + 80 + i * 64), line, qs, "x", WHITE, ease((p - 0.05 * i) / 0.4))
    y = top + 80 + len(lines) * 64 + 30
    opts = v.get("options") or []
    ans = v.get("answer", 0)
    reveal = ease(bp) if beat == 3 else (1.0 if beat > 3 else 0.0)
    if C.vert:
        h = min(190, (C.bot - y - 3 * 26) / 4)
        boxes = [(90, y + i * (h + 26), W - 90, y + i * (h + 26) + h) for i in range(4)]
    else:
        y += 20
        gw, gh = 760, min(210, (C.bot - y - 40) / 2)
        boxes = [(W / 2 - gw - 20 + (i % 2) * (gw + 40), y + (i // 2) * (gh + 30),
                  W / 2 - 20 + (i % 2) * (gw + 40), y + (i // 2) * (gh + 30) + gh) for i in range(4)]
    for i, (box, o) in enumerate(zip(boxes, opts)):
        a = stag(p, i + 1, 6)
        right = i == ans
        dim = 1 - 0.65 * reveal if not right else 1.0
        fill = (52, 211, 153, int(90 * reveal)) if right and reveal > 0 else None
        bx = C.popcard(box, a * dim, hl=reveal if right else 0.0, fill=fill)
        cy = (bx[1] + bx[3]) / 2
        r = 34
        circ = UP if right and reveal > 0.5 else C.acc
        C.d.ellipse([bx[0] + 30, cy - r, bx[0] + 30 + 2 * r, cy + r], fill=A(circ, a * dim))
        C.t((bx[0] + 30 + r, cy), "✓" if right and reveal > 0.5 else LET[i], 34, "d" if right and reveal > 0.5 else "x",
            DARK, a * dim, "mm")
        size = C.fs(o, 38, "b", bx[2] - bx[0] - 150)
        C.t((bx[0] + 30 + 2 * r + 26, cy), C.fit(o, size, "b", bx[2] - bx[0] - 150), size, "b", WHITE, a * dim, "lm")
    # countdown: beats 0, 1, 2 show 3, 2, 1 with a ring that empties
    if 0 <= beat <= 2:
        n = 3 - beat
        cx, cy = (W / 2, boxes[-1][3] + 90) if not C.vert else (W / 2, C.bot - 20)
        if C.vert:
            cy = boxes[-1][3] + 110 if boxes[-1][3] + 110 < 1640 else 1560
        R = 62
        C.d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=A(DARK, 0.85), outline=A(WHITE, 0.2), width=8)
        C.d.arc([cx - R, cy - R, cx + R, cy + R], -90, -90 + 360 * (1 - ease(bp) * 0.33 - beat * 0.33), fill=A(C.acc, 1), width=8)
        s = 1.4 - 0.4 * ease(bp)
        C.t((cx, cy), str(n), int(70 * s), "x", WHITE, min(1, 0.3 + bp), "mm")


def x_outro(C, v, p, beat, bp):
    e = stag(p, 0, 4)
    C.t((80, 250), "THANKS FOR", 60, "x", MUTED, e)
    C.t((80, 320), "WATCHING", 110, "x", WHITE, e)
    e2 = stag(p, 1, 4)
    s = v.get("series_en", "")
    w = C.tl(s, 40, "x") + 60
    C.d.rounded_rectangle([80, 480, 80 + w, 550], 35, fill=A(C.acc, e2))
    C.t((80 + w / 2, 515), s, 40, "x", DARK, e2, "mm")
    e3 = stag(p, 2, 4)
    C.t((80, 640), "A new episode every day,", 36, "b", MUTED, e3)
    C.t((80, 690), "plus the daily market review", 36, "b", MUTED, e3)
    C.t((80, 880), "Data only · Not investment advice · AI-generated voice", 24, "b", MUTED, e3)
    e4 = stag(p, 3, 4)
    C.d.rounded_rectangle([1092, 196, 1740, 564], 24, outline=A(WHITE, 0.55 * e4), width=4, fill=(255, 255, 255, int(14 * e4)))
    C.t((1416, 380), "WATCH NEXT ▶", 44, "x", WHITE, e4 * 0.85, "mm")
    C.d.ellipse([1280, 618, 1576, 914], outline=A(C.acc, 0.8 * e4), width=5, fill=(*C.acc, int(20 * e4)))
    C.t((1428, 766), "SUBSCRIBE", 30, "x", C.acc, e4, "mm")


def x_cta(C, v, p, beat, bp):
    """end card of every Short (no button: works on YouTube, TikTok, Reels, Facebook)"""
    W = C.W
    a = stag(p, 0, 4)
    C.t((W / 2, 560 - 30 * (1 - a)), "THE FULL EPISODE", 62, "x", WHITE, a, "mm")
    C.t((W / 2, 642 - 30 * (1 - a)), "IS ON YOUTUBE", 62, "x", WHITE, a, "mm")
    b = stag(p, 1, 4)
    s = v.get("series_en", "")
    w = C.tl(s, 44, "x") + 70
    C.d.rounded_rectangle([W / 2 - w / 2, 780, W / 2 + w / 2, 870], 45, fill=A(C.acc, b))
    C.t((W / 2, 825), s, 44, "x", DARK, b, "mm")
    c = stag(p, 2, 4)
    C.popcard([150, 1000, 930, 1180], c, hl=c)
    C.t((W / 2, 1052), "YouTube", 34, "b", MUTED, c, "mm")
    C.t((W / 2, 1120), "@EGXStocksToday", 56, "x", anim.ACC, c, "mm")
    d = stag(p, 3, 4)
    C.t((W / 2, 1270), "New episode every day", 38, "b", WHITE, d, "mm")


FN = {"x_title": x_title, "x_stats": x_stats, "x_formula": x_formula, "x_range": x_range, "x_bars": x_bars,
      "x_points": x_points, "x_quiz": x_quiz, "x_outro": x_outro}
FN_V = {k: f for k, f in FN.items() if k != "x_outro"}
FN_V["cta"] = x_cta


def draw(scene, label, p, beat=-1, bp=0.0):
    C = XCanvas(label, scene["vis"])
    FN[scene["kind"]](C, scene["vis"], p, beat, bp)
    return C.frame()


def draw_v(scene, title, label, p, beat=-1, bp=0.0):
    C = XCanvas(label, scene["vis"], vertical=True, short_title=title)
    FN_V[scene["kind"]](C, scene["vis"], p, beat, bp)
    return C.frame()
