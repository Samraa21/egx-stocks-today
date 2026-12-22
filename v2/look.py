"""Drawing kit for the new-look vertical videos (21 Dec 2026): glass cards, pills with a breathing ring,
text with a soft shadow, charts that draw themselves, the brand header. Used by drafts.py and shorts2.py."""
import math

from PIL import Image, ImageDraw

import anim
import motion
from intro import font, ease, A
import script

W, H = motion.W, motion.H
TOP_CONTENT, BOTTOM_CONTENT = 500, 1330      # free rows under the header and above the burned-in captions
INK = (10, 10, 26)


def fmt(x, d=0):
    return f"{x:,.{d}f}"


class Canvas:
    def __init__(self, lang, app, base=None):
        """base: the finished frame to draw straight onto (RGB, so every shape blends properly over what is
        under it); without one, a clear layer (fine for shapes that don't overlap)"""
        self.lang, self.app = lang, app
        self.ov = base if base is not None else Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.ov, "RGBA")
        self.l, self.r = motion.SAFE_L, motion.SAFE_R
        self.top, self.b = TOP_CONTENT, BOTTOM_CONTENT
        self.cx, self.w = (self.l + self.r) / 2, self.r - self.l

    def t(self, xy, s, size, c, a=1.0, w="x", anchor="mm", shadow=None):
        if a <= 0.01:
            return
        kw = {"direction": "rtl"} if self.lang == "ar" and any("\u0600" <= ch <= "\u06ff" for ch in s) else {}
        f = font(self.lang, size, w)
        if shadow if shadow is not None else size >= 64:
            k = max(3, size // 22)
            self.d.text((xy[0] + k * 0.6, xy[1] + k), s, font=f, fill=(0, 0, 0, int(120 * min(1, a))), anchor=anchor, **kw)
        self.d.text(xy, s, font=f, fill=A(c, a), anchor=anchor, **kw)

    def tw(self, s, size, w="x"):
        return self.d.textlength(s, font=font(self.lang, size, w))

    def fit(self, s, size, maxw, w="x"):
        while size > 26 and self.tw(s, size, w) > maxw:
            size -= 2
        return size

    def card(self, box, a, hl=None, r=34):
        if a <= 0.01:
            return
        x0, y0, x1, y1 = box
        self.d.rounded_rectangle([x0 + 4, y0 + 14, x1 + 4, y1 + 14], r, fill=(0, 0, 0, int(80 * a)))
        self.d.rounded_rectangle(box, r, fill=(24, 24, 64, int(205 * a)),
                                 outline=A(hl, 0.9 * a) if hl else (255, 255, 255, int(48 * a)), width=3 if hl else 2)
        self.d.rounded_rectangle([x0 + 3, y0 + 3, x1 - 3, y0 + (y1 - y0) * 0.45], r, fill=(255, 255, 255, int(12 * a)))
        self.d.line([(x0 + r, y0 + 2), (x1 - r, y0 + 2)], fill=(255, 255, 255, int(70 * a)), width=2)
        if hl:
            bx = x0 + 14 if self.lang == "en" else x1 - 24
            self.d.rounded_rectangle([bx, y0 + 26, bx + 10, y1 - 26], 5, fill=A(hl, a))

    def pill(self, cx, cy, s, size, c, a, txt=INK, ring=None, outline=False):
        if a <= 0.01:
            return
        w = self.tw(s, size) + size * 1.4
        h = size * 0.95
        if ring is not None:
            g = 10 + 34 * ring
            self.d.rounded_rectangle([cx - w / 2 - g, cy - h - g, cx + w / 2 + g, cy + h + g], int(h + g),
                                     outline=A(c, a * 0.55 * (1 - ring)), width=4)
        if outline:
            self.d.rounded_rectangle([cx - w / 2, cy - h, cx + w / 2, cy + h], int(h), fill=A(c, a * 0.14),
                                     outline=A(c, a), width=3)
            self.t((cx, cy + (4 if self.lang == "ar" else 0)), s, size, c, a, shadow=False)
            return
        self.d.rounded_rectangle([cx - w / 2 + 3, cy - h + 8, cx + w / 2 + 3, cy + h + 8], int(h), fill=(0, 0, 0, int(90 * a)))
        self.d.rounded_rectangle([cx - w / 2, cy - h, cx + w / 2, cy + h], int(h), fill=A(c, a))
        self.d.rounded_rectangle([cx - w / 2 + 8, cy - h + 5, cx + w / 2 - 8, cy - h * 0.1], int(h * 0.8),
                                 fill=(255, 255, 255, int(45 * a)))
        self.t((cx, cy + (4 if self.lang == "ar" else 0)), s, size, txt, a, shadow=False)

    def arrow(self, x, y, up, c, a, s=24):
        pts = [(x - s, y + s * 0.7), (x + s, y + s * 0.7), (x, y - s)] if up else [(x - s, y - s * 0.7), (x + s, y - s * 0.7), (x, y + s)]
        self.d.polygon(pts, fill=A(c, a))

    def ring(self, cx, cy, r, c, a, k, width=6):
        """a ring that grows and fades, repeating (k 0..1)"""
        g = r + 60 * k
        self.d.ellipse([cx - g, cy - g, cx + g, cy + g], outline=A(c, a * 0.6 * (1 - k)), width=width)

    def img(self):
        return self.ov


def header_layer(lang, D, tag, tag_col):
    """brand lockup, date, what this video is, and the disclaimer; drawn once per video"""
    C = Canvas(lang, "")
    en = lang == "en"
    name = "STOCKS TODAY" if en else "البورصة المصرية اليوم"
    sz = 50 if en else 54
    bw = 96
    tw = C.tw(name, sz)
    x0 = C.cx - (bw + 18 + tw) / 2
    y = 340
    bx = x0 if en else x0 + tw + 18
    C.d.rounded_rectangle([bx, y - 34, bx + bw, y + 34], 16, fill=A(motion.GOLD, 1))
    C.t((bx + bw / 2, y + 1), "EGX", 34, INK, shadow=False)
    C.t((x0 + bw + 18 + tw / 2 if en else x0 + tw / 2, y + (4 if not en else 0)), name, sz, anim.WHITE, shadow=False)
    date = script.dlabel(D["session_date"], "en").upper() if en else script.dlabel(D["session_date"], "ar")
    ds, ts = 26 if en else 30, 26 if en else 30
    dw = C.tw(date, ds, "b") + 44
    tgw = C.tw(tag, ts) + 60
    gx = C.cx - (dw + 14 + tgw) / 2
    yy = 418
    first, second = ((gx, dw, "d"), (gx + dw + 14, tgw, "t")) if en else ((gx + tgw + 14, dw, "d"), (gx, tgw, "t"))
    for x, wd, k in (first, second):
        if k == "d":
            C.d.rounded_rectangle([x, yy - 24, x + wd, yy + 24], 24, outline=A(motion.GOLD, 0.9), width=2, fill=(250, 204, 21, 22))
            C.t((x + wd / 2, yy + (3 if not en else 0)), date, ds, motion.GOLD, w="b", shadow=False)
        else:
            C.d.rounded_rectangle([x, yy - 24, x + wd, yy + 24], 24, fill=A(tag_col, 1))
            C.d.ellipse([x + 16, yy - 6, x + 28, yy + 6], fill=A(INK, 0.85))
            C.t((x + wd / 2 + 10, yy + (3 if not en else 0)), tag, ts, INK, shadow=False)
    C.t((C.cx, 466), "Data only · Not investment advice · AI voice" if en
        else "بيانات فقط وليست توصية · صوت بالذكاء الاصطناعي", 22 if en else 24, anim.MUTED, w="b", shadow=False)
    return C.ov


def video_tag(kind, F, lang):
    """the coloured chip in the header: what this video is"""
    en = lang == "en"
    if kind in ("lesson",):
        return ("BEGINNER LESSON" if en else "درس للمبتدئين"), motion.WHITE
    if kind in ("money",):
        return ("MONEY LESSON" if en else "درس فلوس"), motion.GOLD
    if kind == "explainer":
        return ("MONEY EXPLAINER" if en else "شرح فلوس"), motion.GOLD
    if F["phase"] == "open":
        return (f"OPEN · {F['time']} CAIRO" if en else f"الافتتاح · {F['time']}"), motion.GOLD
    if F["phase"] == "week":
        return ("WEEKLY REVIEW" if en else "المراجعة الأسبوعية"), (anim.UP if F["chg"] >= 0 else anim.DOWN)
    return ("TODAY'S CLOSE" if en else "قفلة النهارده"), (anim.UP if F["chg"] >= 0 else anim.DOWN)


def spark(C, box, vals, cp, a, color, t=0.0, labels=False):
    """the last sessions as a line with a soft area under it; draws itself in (cp 0..1) then the last point breathes"""
    if a <= 0.01 or len(vals) < 2:
        return
    x0, y0, x1, y1 = box
    lo, hi = min(vals), max(vals)
    n = len(vals)
    pts = [(x0 + (x1 - x0) * i / (n - 1), y1 - (y1 - y0) * (v - lo) / (hi - lo or 1)) for i, v in enumerate(vals)]
    k = max(2, int(round(1 + (n - 1) * clamp(cp))))
    seg = pts[:k]
    C.d.polygon(seg + [(seg[-1][0], y1 + 30), (seg[0][0], y1 + 30)], fill=A(color, 0.16 * a))
    for yy in (y0, (y0 + y1) / 2, y1):
        C.d.line([(x0, yy), (x1, yy)], fill=(255, 255, 255, int(20 * a)), width=1)
    C.d.line(seg, fill=A(color, 0.35 * a), width=16, joint="curve")
    C.d.line(seg, fill=A(color, a), width=7, joint="curve")
    x, y = seg[-1]
    C.d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=A(color, a))
    C.d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=A(anim.WHITE, a))
    if k == n:
        C.ring(x, y, 14, color, a, motion.pulse(t, 1.4), 4)
    if labels and cp >= 1:
        C.t((x0, y1 + 46), fmt(vals[0]), 32, anim.MUTED, a, w="b", anchor="lm", shadow=False)
        C.t((x1, y1 + 46), fmt(vals[-1]), 32, color, a, w="b", anchor="rm", shadow=False)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


