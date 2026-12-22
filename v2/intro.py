"""Intro videos (Mr Samra, 22 Dec 2026): two per app, pinned on the profile, in the same living look as the Shorts.

  welcome   what this page gives you: the EGX in 60 seconds, the week's five styles, the lessons, Friday's explainer
  basics    new to the EGX? how the market works, with one real trading day as the example

TikTok and Instagram in English (Mark), Facebook in Arabic (Mawardy), each with its own opening and ending.
YouTube has no intro. About 58 s like every Short; styles.render makes the frames, music, effects and captions.

  python v2/intro.py OUT_DIR [--silent] [tiktok|instagram|facebook] [welcome|basics]
Writes intro_<app>_<kind>.mp4 with its _cover.jpg and _grid_preview.jpg, and intro_captions.txt.
font, ease, A and Pic are the small drawing kit the other files import from here.
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anim  # noqa: E402
import anim_v  # noqa: E402

W, H = 1080, 1920
FONTS = anim.FONTS
APPS = {"tiktok": "en", "instagram": "en", "facebook": "ar"}
KINDS = ("welcome", "basics")


def font(lang, size, w="x"):
    if lang == "ar":
        return ImageFont.truetype(str(FONTS / ("Tajawal-ExtraBold.ttf" if w == "x" else "Tajawal-Bold.ttf")), size)
    return anim.F(size, w)


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def A(c, a):
    return (*c[:3], int(255 * max(0.0, min(1.0, a))))


class Pic:
    def __init__(self, lang):
        self.lang = lang
        self.base = anim_v.background_v().copy()
        self.ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.ov)

    def t(self, xy, s, size, c, a=1.0, w="x", anchor="mm"):
        kw = {"direction": "rtl"} if self.lang == "ar" and any("\u0600" <= ch <= "\u06ff" for ch in s) else {}
        self.d.text(xy, s, font=font(self.lang, size, w), fill=A(c, a), anchor=anchor, **kw)

    def fit(self, s, size, maxw, w="x"):
        while size > 26 and self.d.textlength(s, font=font(self.lang, size, w)) > maxw:
            size -= 2
        return size

    def card(self, box, a, hl=None):
        self.d.rounded_rectangle(box, 30, fill=(255, 255, 255, int(24 * a)),
                                 outline=A(hl, a) if hl else (255, 255, 255, int(55 * a)), width=3 if hl else 1)

    def pill(self, cx, cy, s, size, c, a, txt=(12, 12, 24)):
        w = self.d.textlength(s, font=font(self.lang, size)) + 70
        self.d.rounded_rectangle([cx - w / 2, cy - size * 0.95, cx + w / 2, cy + size * 0.95], int(size * 0.95), fill=A(c, a))
        self.t((cx, cy + (4 if self.lang == "ar" else 0)), s, size, txt, a)

    def img(self):
        return Image.alpha_composite(self.base, self.ov).convert("RGB")


# ---------------------------------------------------------------- the words
# basics uses one real trading day (state/last_data.json at the time): 21 Dec 2026, EGX30 +0.22%, 87 up, 148 down
DAY = {"en": "21 DEC 2026", "ar": "21 ديسمبر 2026", "chg": 0.22, "close": 50414, "up": 87, "down": 148}
STYLE_WEEK = {"en": [("SUN", "The numbers"), ("MON", "Top 5 countdown"), ("TUE", "Chart story"),
                     ("WED", "EGP 10,000"), ("THU", "Quiz")],
              "ar": [("الأحد", "الأرقام"), ("الاثنين", "أعلى 5 أسهم"), ("الثلاثاء", "قصة الشارت"),
                     ("الأربعاء", "10,000 جنيه"), ("الخميس", "سؤال")]}

HOOK = {
    ("tiktok", "welcome"): ("Egypt's whole stock market, in sixty seconds. Every trading day.", "EGYPT'S STOCK MARKET", "IN 60 SECONDS"),
    ("instagram", "welcome"): ("Egypt's stock market, without the jargon. Sixty seconds, every trading day.", "THE EGX, NO JARGON", "IN 60 SECONDS"),
    ("facebook", "welcome"): ("البورصة المصرية كلها في ستين ثانية، كل يوم تداول.", "البورصة المصرية", "في 60 ثانية"),
    ("tiktok", "basics"): ("New to Egypt's stock market? Here's how it works, in one minute.", "NEW TO THE EGX?", "START HERE"),
    ("instagram", "basics"): ("Never followed Egypt's stock market before? Start with this one.", "HOW THE EGX WORKS", "IN 1 MINUTE"),
    ("facebook", "basics"): ("جديد على البورصة المصرية؟ تعالى نفهمها في دقيقة.", "جديد على البورصة؟", "ابدأ من هنا"),
}
CTA = {   # spoken line, big word, small line
    ("tiktok", "welcome"): ("Follow, and the next close comes to you in sixty seconds.", "FOLLOW", "the EGX in 60 seconds, every trading day"),
    ("instagram", "welcome"): ("Follow for the next close, and save this so you know what comes when.", "SAVE + FOLLOW", "the EGX in 60 seconds, every trading day"),
    ("facebook", "welcome"): ("تابع الصفحة عشان القفلة الجاية توصلك، وقولنا في الكومنتات: عايزنا نشرح إيه الأول؟",
                              "تابع الصفحة", "البورصة في ستين ثانية كل يوم تداول"),
    ("tiktok", "basics"): ("Follow to learn the market one minute at a time. Comment the word you want explained first.",
                           "FOLLOW + COMMENT", "one minute, every trading day"),
    ("instagram", "basics"): ("Save this for later, send it to a friend who's new to it, and follow to learn the market one minute at a time.", "SAVE + FOLLOW", "one minute, every trading day"),
    ("facebook", "basics"): ("تابع الصفحة وافهم البورصة دقيقة بدقيقة، واكتب في الكومنتات أول كلمة عايزنا نشرحها.",
                             "تابع الصفحة", "دقيقة واحدة كل يوم تداول"),
}
CAPTION = {
    ("tiktok", "welcome"): "Egypt's stock market in 60 seconds, every trading day: the close, a beginner market lesson and a money lesson. Every Friday, one money topic explained. Full 5-minute review on YouTube: @EGXStocksToday\n\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarket #LearnOnTikTok",
    ("instagram", "welcome"): "Start here. Sunday to Thursday: the EGX close in 60 seconds, a beginner market lesson and a money lesson. Every Friday: one money topic explained. The full 5-minute review is on YouTube: @EGXStocksToday\n\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarketForBeginners #PersonalFinance",
    ("facebook", "welcome"): "البورصة المصرية في 60 ثانية كل يوم تداول: القفلة، ودرس للمبتدئين عن البورصة، ودرس عن فلوسك. وكل جمعة موضوع واحد عن الفلوس بنشرحه. المراجعة الكاملة في 5 دقايق على يوتيوب: https://www.youtube.com/@EGXStocksToday\n\nبيانات فقط وليست توصية. صوت بالذكاء الاصطناعي.",
    ("tiktok", "basics"): "New to the Egyptian stock market? What a share is, when the EGX is open, what the EGX30 means, and why it can rise on a day when most stocks fall. Which word should we explain first?\n\nExample day: 21 December 2026. Data only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarketForBeginners #LearnOnTikTok",
    ("instagram", "basics"): "Save this one. What a share is, when the EGX is open, what the EGX30 means, and why it can rise on a day when most stocks fall.\n\nExample day: 21 December 2026. Data only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarketForBeginners #InvestingBasics",
    ("facebook", "basics"): "جديد على البورصة؟ يعني إيه سهم، والبورصة بتفتح إمتى، ويعني إيه EGX30، وليه ممكن يطلع في يوم أغلب الأسهم نزلت فيه. اكتب أول كلمة عايزنا نشرحها.\n\nيوم المثال: 21 ديسمبر 2026. بيانات فقط وليست توصية. صوت بالذكاء الاصطناعي.",
}


# ---------------------------------------------------------------- the pictures
def header(lang, tag, tag_col):
    """brand and disclaimer like every Short, but no date: an intro stays pinned for weeks"""
    import look
    import motion
    en = lang == "en"
    C = look.Canvas(lang, "")
    name = "STOCKS TODAY" if en else "البورصة المصرية اليوم"
    sz, bw = (50 if en else 54), 96
    tw = C.tw(name, sz)
    x0, y = C.cx - (bw + 18 + tw) / 2, 340
    bx = x0 if en else x0 + tw + 18
    C.d.rounded_rectangle([bx, y - 34, bx + bw, y + 34], 16, fill=A(motion.GOLD, 1))
    C.t((bx + bw / 2, y + 1), "EGX", 34, look.INK, shadow=False)
    C.t((x0 + bw + 18 + tw / 2 if en else x0 + tw / 2, y + (0 if en else 4)), name, sz, anim.WHITE, shadow=False)
    w = C.tw(tag, 28) + 60      # flat chip: a glossy pill would punch holes in this clear layer
    C.d.rounded_rectangle([C.cx - w / 2, 394, C.cx + w / 2, 442], 24, fill=A(tag_col, 1))
    C.t((C.cx, 418 + (0 if en else 3)), tag, 28, look.INK, shadow=False)
    C.t((C.cx, 466), "Data only · Not investment advice · AI voice" if en
        else "بيانات فقط وليست توصية · صوت بالذكاء الاصطناعي", 22 if en else 24, anim.MUTED, w="b", shadow=False)
    return C.ov


def scenes(app, kind, F):
    """[(spoken line, draw function, sound effects)] for one intro"""
    import look
    import motion
    import styles
    from styles import DOWN, GOLD, INK, MUTED, UP, WHITE, burst, clamp, count, fmt, hbar, slam
    ez = motion.ease
    lang = APPS[app]
    en = lang == "en"
    S = lambda e, a: e if en else a
    line, big, small = HOOK[(app, kind)]
    side = lambda C, d: (C.l + d) if en else (C.r - d)     # d pixels in from the reading side
    lead, tail = ("lm", "rm") if en else ("rm", "lm")
    far = lambda C, d: (C.r - d) if en else (C.l + d)

    def ring60(C, t, d):
        cx, cy, r = C.cx, 960, 215
        slam(C, (cx, 570), big, 92, WHITE, t, 0.0, maxw=820)
        slam(C, (cx, 670), small, 84, GOLD, t, 0.3, maxw=820)
        C.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(24, 24, 64, 200), outline=(255, 255, 255, 45), width=22)
        k = clamp(t / (d * 0.85))
        C.d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * k, fill=A(GOLD, 1), width=22)
        C.t((cx, cy - 18), f"{int(round(60 * k))}", 170, WHITE)
        C.t((cx, cy + 92), S("seconds", "ثانية"), 40, MUTED, w="b", shadow=False)
        C.pill(cx, 1262, S("EVERY TRADING DAY", "كل يوم تداول"), 42, WHITE, ez((t - 0.6) * 3), ring=motion.pulse(t))

    def start(C, t, d):
        cx = C.cx
        slam(C, (cx, 580), big, 96, WHITE, t, 0.0, maxw=820)
        C.pill(cx, 710, small, 62, GOLD, ez((t - 0.3) * 3), ring=motion.pulse(t))
        look.spark(C, [C.l + 20, 860, C.r - 20, 1210], F["hist"], ez((t - 0.3) / (d * 0.6)), 1, GOLD, t)
        C.t((cx, 1285), S("EGX30, 30 sessions to 21 Dec 2026", "EGX30 في 30 جلسة لحد 21 ديسمبر 2026"), 30, MUTED, ez((t - 0.8) * 3), w="b", shadow=False)

    def the_close(C, t, d):
        cx = C.cx
        slam(C, (cx, 560), S("THE CLOSE", "القفلة"), 96, GOLD, t, 0.0)
        C.t((cx, 645), S("SUNDAY TO THURSDAY", "من الأحد للخميس"), 40, WHITE, ez((t - 0.3) * 3), w="b", shadow=False)
        rows = [(S("Where the EGX30 ended", "EGX30 قفل فين"), GOLD, "line"), (S("What rose", "مين طلع"), UP, "up"),
                (S("What fell", "مين نزل"), DOWN, "down"), (S("Where the money went", "الفلوس راحت فين"), WHITE, "bars")]
        for i, (s, c, ic) in enumerate(rows):
            a = ez((t - 0.4 - i * d * 0.17) * 3)
            y = 770 + i * 145
            C.card([C.l, y - 60, C.r, y + 60], a, c if a > 0.9 else None, r=28)
            x = side(C, 80)
            if a <= 0.01:
                continue
            if ic == "line":
                pts = [(x - 34, y + 18), (x - 12, y - 6), (x + 8, y + 8), (x + 34, y - 24 + 4 * math.sin(t * 4))]
                C.d.line(pts, fill=A(c, a), width=8, joint="curve")
            elif ic == "bars":
                for j, h in enumerate((22, 40, 58)):
                    hh = h * ez((t - 0.6 - i * d * 0.17) * 2)
                    C.d.rounded_rectangle([x - 34 + j * 24, y + 28 - hh, x - 18 + j * 24, y + 29], 4, fill=A(c, a))
            else:
                C.arrow(x, y + 6 * math.sin(t * 5), ic == "up", c, a, s=28)
            C.t((side(C, 150), y), s, C.fit(s, 52, 640), WHITE, a, anchor=lead, shadow=False)

    def lessons(C, t, d):
        cx = C.cx
        slam(C, (cx, 560), S("+ 2 LESSONS A DAY", "+ درسين كل يوم"), 84, WHITE, t, 0.0, maxw=820)
        for i, (h, sub, q, c) in enumerate([
                (S("THE MARKET", "البورصة"), S("for beginners", "للمبتدئين"), S("What is a P/E ratio?", "يعني إيه مكرر الربحية؟"), WHITE),
                (S("YOUR MONEY", "فلوسك"), S("for everyday life", "لحياتك اليومية"), S("What is inflation?", "يعني إيه تضخم؟"), GOLD)]):
            a = ez((t - 0.4 - i * d * 0.42) * 3)
            y = 640 + i * 330 + int(50 * (1 - a))
            C.card([C.l, y, C.r, y + 300], a, c)
            C.t((cx, y + 72), h, 72, c, a)
            C.t((cx, y + 138), sub, 38, MUTED, a, w="b", shadow=False)
            C.pill(cx, y + 222, q, 40, c, ez((t - 0.8 - i * d * 0.42) * 3), outline=True)

    def week(C, t, d):
        slam(C, (C.cx, 556), S("A NEW STYLE EVERY DAY", "كل يوم شكل جديد"), 66, WHITE, t, 0.0, maxw=820)
        rows = STYLE_WEEK[lang]
        step = (d - 1.4) / 5
        cur = int(clamp((t - 0.7) / step, 0, 4))
        for i, (day, s) in enumerate(rows):
            a = ez((t - 0.2 - i * 0.12) * 3)
            y = 690 + i * 134
            on = i == cur and t > 0.6
            C.card([C.l, y - 56, C.r, y + 56], a, GOLD if on else None, r=26)
            C.t((side(C, 56), y), day, 44, GOLD, a, anchor=lead, shadow=False)
            C.t((far(C, 40), y), s, C.fit(s, 54 if on else 46, 520), WHITE if on else MUTED, a, anchor=tail, shadow=False)

    def friday(C, t, d):
        cx = C.cx
        slam(C, (cx, 570), S("EVERY FRIDAY", "كل جمعة"), 92, GOLD, t, 0.0)
        C.t((cx, 665), S("one money topic, explained", "موضوع واحد عن الفلوس، بالراحة"), 44, WHITE, ez((t - 0.3) * 3), w="b", shadow=False)
        base = 1240
        for i in range(9):          # coins stack up: saving over time
            n = i + 1
            x = C.l + 60 + i * 87 if en else C.r - 60 - i * 87
            for j in range(n):
                a = ez((t - 0.3 - i * 0.1 - j * 0.05) * 4)
                y = base - j * 44 - 60 * (1 - a)
                C.d.rounded_rectangle([x - 36, y - 38, x + 36, y], 12, fill=A(GOLD if j % 2 else (234, 179, 8), a), outline=A((120, 80, 0), a), width=3)

    def real(C, t, d):
        cx, cy = C.cx, 770
        k = motion.back(t / 0.5)
        r = 140 * max(0.05, k)
        C.ring(cx, cy, 140, UP, 1, motion.pulse(t))
        C.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=A(UP, 1))
        p = [(cx - 66, cy + 4), (cx - 18, cy + 52), (cx + 70, cy - 54)]
        g = clamp((t - 0.35) / 0.35)
        if g > 0:
            u, v = clamp(g * 2), clamp(g * 2 - 1)
            pts = [p[0], (p[0][0] + (p[1][0] - p[0][0]) * u, p[0][1] + (p[1][1] - p[0][1]) * u)]
            if v:
                pts.append((p[1][0] + (p[2][0] - p[1][0]) * v, p[1][1] + (p[2][1] - p[1][1]) * v))
            C.d.line(pts, fill=A(INK, 1), width=30, joint="curve")
        slam(C, (cx, 1040), S("REAL MARKET DATA", "بيانات السوق الحقيقية"), 84, WHITE, t, 0.4, maxw=820)
        C.t((cx, 1150), S("No tips. No advice.", "من غير توصيات"), 58, GOLD, ez((t - d * 0.5) * 3))

    def youtube(C, t, d):
        cx = C.cx
        slam(C, (cx, 570), S("WANT THE FULL STORY?", "عايز التفاصيل؟"), 76, WHITE, t, 0.0, maxw=820)
        a = ez((t - 0.2) * 3)
        C.card([C.l, 680, C.r, 1140], a, (220, 38, 38), r=30)
        pr = 82 + 6 * math.sin(t * 4)
        C.ring(cx, 870, pr, WHITE, a, motion.pulse(t))
        C.d.ellipse([cx - pr, 870 - pr, cx + pr, 870 + pr], fill=(220, 38, 38, int(255 * a)))
        C.d.polygon([(cx - 24, 832), (cx - 24, 908), (cx + 42, 870)], fill=A(WHITE, a))
        x0, x1 = C.l + 50, C.r - 50
        k = clamp(t / d)
        C.d.rounded_rectangle([x0, 1040, x1, 1052], 6, fill=(255, 255, 255, int(60 * a)))
        C.d.rounded_rectangle([x0, 1040, x0 + 14 + (x1 - x0 - 14) * k, 1052], 6, fill=(220, 38, 38, int(255 * a)))
        C.t((x1, 1096), f"{int(5 * k)}:{int(300 * k) % 60:02d} / 5:00", 32, WHITE, a, w="b", anchor="rm", shadow=False)
        C.pill(cx, 1240, S("5-MINUTE REVIEW · YOUTUBE", "المراجعة الكاملة على يوتيوب"), 42, WHITE, ez((t - 0.6) * 3))

    def share(C, t, d):
        cx = C.cx
        slam(C, (cx, 570), S("ONE SHARE", "السهم"), 100, GOLD, t, 0.0)
        C.t((cx, 665), S("one small piece of a company", "حتة صغيرة من شركة"), 46, WHITE, ez((t - 0.3) * 3), w="b", shadow=False)
        k = ez((t - d * 0.5) / 0.7)
        for r in range(6):
            for c in range(6):
                x, y = cx - 285 + c * 98, 740 + r * 86
                if (r, c) == (2, 3):
                    continue
                a = ez((t - 0.1 - (r + c) * 0.04) * 3) * (1 - 0.55 * k)
                C.d.rounded_rectangle([x, y, x + 86, y + 74], 12, fill=A((96, 125, 235), a))
        x, y, g = cx - 285 + 3 * 98, 740 + 2 * 86, 34 * k
        C.d.rounded_rectangle([x - g, y - g, x + 86 + g, y + 74 + g], 14, fill=A(GOLD, 1))
        if k > 0.5:
            C.t((x + 43, y + 38), S("1", "1"), 80, INK, k, shadow=False)

    def hours(C, t, d):
        cx, cy, r = C.cx, 850, 205
        slam(C, (cx, 560), S("WHEN IS IT OPEN?", "بتفتح إمتى؟"), 80, WHITE, t, 0.0, maxw=820)
        k = ez((t - d * 0.35) / (d * 0.45))
        h = 10 + 4.5 * k
        C.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(24, 24, 64, 210), outline=(255, 255, 255, 70), width=8)
        a0 = 10 / 12 * 360 - 90
        C.d.arc([cx - r, cy - r, cx + r, cy + r], a0, a0 + max(1, 4.5 / 12 * 360 * k), fill=A(UP, 1), width=26)
        for n in range(12):
            g = n * math.pi / 6
            C.d.line([(cx + (r - 42) * math.sin(g), cy - (r - 42) * math.cos(g)),
                      (cx + (r - 30) * math.sin(g), cy - (r - 30) * math.cos(g))], fill=A(WHITE, 0.6), width=5)
        for ang, ln, w_, c in ((h / 12 * 2 * math.pi, 100, 14, WHITE), ((h % 1) * 2 * math.pi, 145, 9, GOLD)):
            C.d.line([(cx, cy), (cx + ln * math.sin(ang), cy - ln * math.cos(ang))], fill=A(c, 1), width=w_)
        C.d.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], fill=A(WHITE, 1))
        C.t((cx, 1130), S("10:00 AM – 2:30 PM", "من 10:00 لحد 2:30"), 66, UP, ez((t - d * 0.35) * 3))
        days = S(["S", "M", "T", "W", "T", "F", "S"], ["ح", "ن", "ث", "ر", "خ", "ج", "س"])
        for i, s in enumerate(days):
            x = side(C, 80 + i * 110)
            on = i < 5
            a = ez((t - 0.3 - i * 0.12) * 3)
            C.d.ellipse([x - 44, 1246 - 44, x + 44, 1246 + 44], fill=A(GOLD, a) if on else (255, 255, 255, int(28 * a)))
            C.t((x, 1246 + (0 if en else 4)), s, 42, INK if on else MUTED, a, shadow=False)

    def index30(C, t, d):
        cx, cy = C.cx, 940
        slam(C, (cx, 560), "EGX30", 110, GOLD, t, 0.0)
        C.t((cx, 655), S("30 companies, one number", "30 شركة في رقم واحد"), 46, WHITE, ez((t - 0.3) * 3), w="b", shadow=False)
        k = motion.ease_io((t - d * 0.45) / 1.0)
        for i in range(30):
            g = i * 2 * math.pi / 30 + t * 0.35
            rad = 250 * (1 - k * 0.12)
            x, y = cx + rad * math.cos(g), cy + rad * math.sin(g)
            a = ez((t - 0.3 - i * 0.03) * 4)
            C.d.line([(x, y), (cx + (x - cx) * (1 - k * 0.42), cy + (y - cy) * (1 - k * 0.42))], fill=A(GOLD, 0.5 * k), width=3)
            rr = 21
            C.d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=A((96, 125, 235) if i % 3 else UP, a))
        if k > 0:
            C.t((cx, cy - 6), fmt(DAY["close"] * k), 96, WHITE, k)
            C.t((cx, cy + 72), S("points", "نقطة"), 34, MUTED, k, w="b", shadow=False)
        C.t((cx, 1285), S("Close on 21 Dec 2026", "قفلة 21 ديسمبر 2026"), 32, MUTED, k, w="b", shadow=False)

    def greenred(C, t, d):
        cx = C.cx
        slam(C, (cx, 560), S("GREEN UP, RED DOWN", "الأخضر طلع، الأحمر نزل"), 72, WHITE, t, 0.0, maxw=820)
        C.pill(cx, 660, S("REAL EXAMPLE · 21 DEC 2026", "مثال حقيقي · 21 ديسمبر 2026"), 32, WHITE, ez((t - d * 0.35) * 3), outline=True)
        tot, cols = DAY["up"] + DAY["down"], 20
        gx = C.w / cols
        shown = int(tot * ez(t / (d * 0.75)))
        for i in range(shown):
            c = i % cols
            x = (C.l + gx * (c + 0.5)) if en else (C.r - gx * (c + 0.5))
            y = 745 + (i // cols) * 33
            r = 13 + 1.5 * math.sin(t * 3 + i * 0.4)
            C.d.ellipse([x - r, y - r, x + r, y + r], fill=A(UP if i < DAY["up"] else DOWN, 1))
        u = ez((t - d * 0.4) * 2)
        for x, v, s, c in ((side(C, 210), DAY["up"], S("ROSE", "طلعوا"), UP), (far(C, 210), DAY["down"], S("FELL", "نزلوا"), DOWN)):
            C.t((x, 1200), str(int(v * u)), 120, c, u)
            C.t((x, 1290), s, 40, WHITE, u, w="b", shadow=False)

    def twist(C, t, d):
        cx = C.cx
        slam(C, (cx, 570), S("SAME DAY, THE INDEX:", "نفس اليوم، المؤشر:"), 62, WHITE, t, 0.0, maxw=820)
        a = ez((t - 0.3) * 3)
        half = C.tw(f"+{DAY['chg']:.2f}%", 150) / 2
        C.arrow(cx - half - 25, 735, True, UP, a, s=44)
        C.t((cx + 45, 740), f"+{DAY['chg'] * ez((t - 0.3) / 1.0):.2f}%", 150, UP, a)
        b = ez((t - d * 0.42) * 3)
        C.card([C.l, 880, C.r, 1270], b, GOLD)
        C.t((cx, 960), S("INDEX UP", "المؤشر طلع"), 76, UP, b)
        n = 58 + 6 * math.sin(t * 4)
        for dy in (-15, 15):
            C.d.rounded_rectangle([cx - n, 1075 + dy - 6, cx + n, 1075 + dy + 6], 6, fill=A(WHITE, b))
        if b > 0.5:
            C.d.line([(cx - 34, 1115), (cx + 34, 1035)], fill=A(DOWN, b), width=14)
        C.t((cx, 1190), S("EVERY STOCK UP", "كل الأسهم طلعت"), C.fit(S("EVERY STOCK UP", "كل الأسهم طلعت"), 76, 760), WHITE, b)

    def promise(C, t, d):
        cx = C.cx
        slam(C, (cx, 600), S("WE EXPLAIN DAYS LIKE THAT", "بنشرحلك الأيام دي"), 70, WHITE, t, 0.0, maxw=820)
        slam(C, (cx, 780), S("60 SECONDS", "60 ثانية"), 150, GOLD, t, 0.35, maxw=820)
        for i, s in enumerate(S(["The close", "A market lesson", "A money lesson"], ["القفلة", "درس عن البورصة", "درس عن فلوسك"])):
            a = ez((t - 0.7 - i * 0.4) * 3)
            y = 950 + i * 130
            C.card([C.l + 60, y - 54, C.r - 60, y + 54], a, r=26)
            C.t((cx, y), s, 50, WHITE, a, shadow=False)

    _, cbig, csmall = CTA[(app, kind)]
    end = (CTA[(app, kind)][0], lambda C, t, d: styles.cta(C, t, cbig, csmall, app), [(0, "pop")])
    if kind == "welcome":
        body = [
            (line, ring60, [(0, "hit"), (0.3, "riser")]),
            (S("Sunday to Thursday, you get the close: where the EGX30 ended, what rose, what fell, and where the money went.",
               "من الأحد للخميس، هتلاقي هنا القفلة: EGX30 قفل فين، ومين طلع، ومين نزل، والفلوس راحت فين."),
             the_close, [(0.4, "pop"), (None, "pop")]),
            (S("Then two quick lessons: one about the market, for beginners, and one about your own money.",
               "وبعدها درسين سريعين: واحد عن البورصة للمبتدئين، وواحد عن فلوسك إنت."), lessons, [(0.4, "pop"), (None, "pop")]),
            (S("And it never looks the same. Sunday, the numbers. Monday, a top five countdown. Tuesday, a chart story. "
               "Wednesday, what happened to ten thousand pounds. Thursday, a quiz.",
               "وكل يوم شكل جديد: الأحد الأرقام، الاثنين أعلى خمس أسهم، الثلاثاء قصة الشارت، الأربعاء حكاية عشر تلاف جنيه، "
               "والخميس سؤال."), week, [(0.2, "tick"), (None, "tick")]),
            (S("Every Friday, one money topic, explained slowly.", "وكل يوم جمعة، موضوع واحد عن الفلوس بنشرحه بالراحة."),
             friday, [(0.3, "riser")]),
            (S("Every number is real market data. No tips, no advice.", "كل رقم من بيانات السوق الحقيقية، ومن غير توصيات."),
             real, [(0.4, "ding")]),
            (S("And the full five-minute review is on YouTube.", "والمراجعة الكاملة في خمس دقايق على يوتيوب."), youtube, [(0.2, "pop")]),
        ]
    else:
        body = [
            (line, start, [(0, "hit"), (0.3, "riser")]),
            (S("A share is one small piece of a company. The stock exchange is where those shares are traded.",
               "البورصة هي المكان اللي بيتم فيه تداول أسهم الشركات. والسهم يعني حتة صغيرة من شركة."), share, [(None, "pop")]),
            (S("It's open Sunday to Thursday, from ten to two thirty.",
               "بتفتح من الأحد للخميس، من الساعة عشرة الصبح لحد اتنين ونص الضهر."), hours, [(0.3, "tick"), (None, "tick")]),
            (S("The EGX30 is one number that follows thirty of the most traded companies.",
               "وEGX30 هو المؤشر الرئيسي: رقم واحد بيتابع تلاتين شركة من أكتر الشركات تداولا."), index30, [(0.3, "pop"), (None, "riser")]),
            (S(f"Green means up, red means down. On the 21st of December, {DAY['up']} stocks rose and {DAY['down']} fell.",
               f"الأخضر يعني السهم طلع، والأحمر يعني نزل. يوم واحد وعشرين ديسمبر، {DAY['up']} سهم طلعوا، و{DAY['down']} نزلوا."),
             greenred, [(0.1, "riser")]),
            (S("But the EGX30 still rose that day. Bigger companies count for more in it, so a rising index doesn't mean every stock rose.",
               "ومع كده، EGX30 طلع في نفس اليوم. يعني لما المؤشر يطلع، مش معناه إن كل الأسهم طلعت."), twist, [(0.3, "ding"), (None, "buzz")]),
            (S("We explain days like that in sixty seconds, every trading day.", "وده اللي بنشرحه هنا في ستين ثانية، كل يوم تداول."),
             promise, [(0.3, "hit")]),
        ]
    return body, end


def build(app, kind, out, silent=False):
    import look
    import make
    import motion
    import script
    import speak
    import styles
    lang = APPS[app]
    D = json.loads((Path(__file__).resolve().parent.parent / "state" / "last_data.json").read_text())
    D["egx30_history"] = [h for h in D["egx30_history"] if h["date"] <= "2026-12-21"]
    body, end = scenes(app, kind, styles.facts(D))
    texts = [make.clean(x[0]) for x in body + [end]]
    bad = script.banned_hits(texts + [CAPTION[(app, kind)]])
    if bad:
        raise RuntimeError(f"intro {app} {kind}: banned words {bad}")
    if lang == "ar":
        print("[intro] Arabic as spoken:", *(speak.for_voice(x, "ar") for x in texts), sep="\n  ", flush=True)
        left = speak.ar_check(texts)
        if left:
            print(f"WARNING intro {app}: Arabic left after the word fix: {left}", flush=True)
    tag = {"welcome": ("WELCOME", "أهلا بيك"), "basics": ("START HERE", "ابدأ من هنا")}[kind][0 if lang == "en" else 1]
    spec = dict(name=f"intro_{app}_{kind}", lang=lang, mood={"welcome": 0.0, "basics": 1.0}[kind], tag=(tag, motion.GOLD),
                header=header(lang, tag, motion.GOLD), scenes=body, end=[end],
                drop=[len(body) - 1])   # if the voice runs long, the last body scene goes, never a faster voice
    video, secs, _ = styles.render(spec, D, out, silent)
    return video, round(secs, 1)


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    args = sys.argv[2:]
    caps = []
    for app in [a for a in args if a in APPS] or APPS:
        for kind in [a for a in args if a in KINDS] or KINDS:
            v, secs = build(app, kind, out, "--silent" in args)
            caps.append(f"== {v.name} ({APPS[app].upper()}, {secs}s) ==\n{CAPTION[(app, kind)]}\n")
    (out / "intro_captions.txt").write_text("\n".join(caps), encoding="utf-8")


if __name__ == "__main__":
    main()
