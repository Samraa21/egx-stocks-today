"""Intro videos (Mr Samra, 22 Dec 2026): ONE per app, pinned on the profile. It says what we post and when we post it,
and nothing else: not how the videos are made, not the daily styles.

TikTok and Instagram in English (Mark), Facebook in Arabic (Mawardy), each with its own opening and ending.
YouTube has no intro. About 58 s like every Short; styles.render makes the frames, music, effects and captions.
If the posting plan changes, change the words here and make the three intros again.

  python v2/intro.py OUT_DIR [--silent] [tiktok|instagram|facebook]
Writes intro_<app>.mp4 with its _cover.jpg and _grid_preview.jpg, and intro_captions.txt.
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
HOOK = {     # spoken line, big words, small words
    "tiktok": ("Egypt's whole stock market, in sixty seconds. Here's what we post, and when.", "EGYPT'S STOCK MARKET", "IN 60 SECONDS"),
    "instagram": ("New here? This is what we post about Egypt's stock market, and when.", "WHAT WE POST", "AND WHEN"),
    "facebook": ("البورصة المصرية كلها في ستين ثانية. تعالى نقولك بننزل إيه، وإمتى.", "البورصة المصرية", "في 60 ثانية"),
}
CTA = {      # spoken line, big word, small line
    "tiktok": ("Follow, and the next close comes to you in sixty seconds.", "FOLLOW", "the EGX in 60 seconds, every trading day"),
    "instagram": ("Follow for the next close, and save this for later.", "SAVE + FOLLOW", "the EGX in 60 seconds, every trading day"),
    "facebook": ("تابع الصفحة عشان القفلة الجاية توصلك في ستين ثانية.", "تابع الصفحة", "البورصة في ستين ثانية كل يوم تداول"),
}
CAPTION = {
    "tiktok": "What we post, and when. Sunday to Thursday, after the market closes: the EGX in 60 seconds, a beginner market lesson and a money lesson. Friday: one money topic explained. Saturday: the weekly review. The full 5-minute review is on YouTube: @EGXStocksToday\n\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarket #Investing",
    "instagram": "Start here: what we post, and when.\n\nSunday to Thursday, after the market closes: the EGX in 60 seconds, a beginner market lesson and a money lesson.\nFriday: one money topic explained.\nSaturday: the weekly review.\nThe full 5-minute review is on YouTube: @EGXStocksToday\n\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarketForBeginners #PersonalFinance",
    "facebook": "بننزل إيه، وإمتى؟\n\nمن الأحد للخميس بعد قفلة السوق: البورصة في 60 ثانية، ودرس للمبتدئين عن البورصة، ودرس عن فلوسك.\nيوم الجمعة: موضوع واحد عن الفلوس بنشرحه.\nيوم السبت: المراجعة الأسبوعية.\nالمراجعة الكاملة في 5 دقايق على يوتيوب: https://www.youtube.com/@EGXStocksToday\n\nبيانات فقط وليست توصية. صوت بالذكاء الاصطناعي.\n\n#البورصة_المصرية #EGX30 #البورصة_اليوم",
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


def scenes(app):
    """[(spoken line, draw function, sound effects)] for one intro"""
    import look
    import motion
    import styles
    from styles import DOWN, GOLD, INK, MUTED, UP, WHITE, clamp, slam
    ez = motion.ease
    lang = APPS[app]
    en = lang == "en"
    S = lambda e, a: e if en else a
    line, big, small = HOOK[app]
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

    def the_close(C, t, d):
        cx = C.cx
        slam(C, (cx, 560), S("THE CLOSE", "القفلة"), 96, GOLD, t, 0.0)
        C.t((cx, 645), S("RIGHT AFTER THE MARKET CLOSES", "بعد ما السوق يقفل"), 40, WHITE, ez((t - 0.3) * 3), w="b", shadow=False)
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

    def friday(C, t, d):
        cx = C.cx
        slam(C, (cx, 570), S("EVERY FRIDAY", "كل جمعة"), 92, GOLD, t, 0.0)
        C.t((cx, 665), S("one money topic, explained", "موضوع واحد عن الفلوس"), 44, WHITE, ez((t - 0.3) * 3), w="b", shadow=False)
        base = 1240
        for i in range(9):          # coins stack up: saving over time
            n = i + 1
            x = C.l + 60 + i * 87 if en else C.r - 60 - i * 87
            for j in range(n):
                a = ez((t - 0.3 - i * 0.1 - j * 0.05) * 4)
                y = base - j * 44 - 60 * (1 - a)
                C.d.rounded_rectangle([x - 36, y - 38, x + 36, y], 12, fill=A(GOLD if j % 2 else (234, 179, 8), a), outline=A((120, 80, 0), a), width=3)

    def saturday(C, t, d):
        cx = C.cx
        slam(C, (cx, 570), S("EVERY SATURDAY", "كل سبت"), 92, UP, t, 0.0, maxw=820)
        C.t((cx, 665), S("the weekly review", "المراجعة الأسبوعية"), 48, WHITE, ez((t - 0.3) * 3), w="b", shadow=False)
        a = ez((t - 0.2) * 3)
        C.card([C.l, 740, C.r, 1290], a, UP, r=30)
        days = S(["SUN", "MON", "TUE", "WED", "THU"], ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس"])
        for i, s in enumerate(days):        # the week's five trading days get ticked off, then become one video
            x = side(C, 98 + i * 156)
            b = ez((t - 0.4 - i * d * 0.08) * 3)
            C.d.rounded_rectangle([x - 66, 790, x + 66, 960], 22, fill=(255, 255, 255, int(38 * b)), outline=A(UP, b), width=3)
            C.t((x, 832), s, 30, WHITE, b, w="b", shadow=False)
            C.d.line([(x - 26, 902), (x - 6, 922), (x + 30, 880)], fill=A(UP, b), width=10, joint="curve")
        p = ez((t - 0.6 - d * 0.42) * 3)
        C.d.rounded_rectangle([C.l + 40, 1020, C.r - 40, 1240], 30, fill=A(UP, p))
        x = side(C, 150)
        C.d.polygon([(x - 34, 1130 - 46), (x - 34, 1130 + 46), (x + 48, 1130)], fill=A(INK, p))
        C.t((side(C, 240), 1130), S("THE WHOLE WEEK", "الأسبوع كله"), S(46, 60), INK, p, anchor=lead, shadow=False)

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
        C.pill(cx, 1240, S("YOUTUBE · AFTER EVERY CLOSE", "على يوتيوب بعد كل قفلة"), 42, WHITE, ez((t - 0.6) * 3))

    def hours(C, t, d):
        cx, cy, r = C.cx, 850, 205
        slam(C, (cx, 560), S("SUNDAY TO THURSDAY", "من الأحد للخميس"), 80, WHITE, t, 0.0, maxw=820)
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

    def week(C, t, d):
        cx = C.cx
        slam(C, (cx, 560), S("YOUR WEEK", "أسبوعك معانا"), 88, WHITE, t, 0.0, maxw=820)
        days = S(["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"],
                 ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"])
        for i, s in enumerate(days):
            a = ez((t - 0.3 - i * d * 0.07) * 3)
            y = 670 + i * 96
            C.card([C.l, y - 42, C.r, y + 42], a, {5: GOLD, 6: UP}.get(i), r=22)
            C.t((side(C, 44), y), s, 42, WHITE, a, anchor=lead, shadow=False)
            if a <= 0.01:
                continue
            if i < 5:       # three videos: the close, the market lesson, the money lesson
                for j, c in enumerate((GOLD, WHITE, UP)):
                    x = far(C, 70 + (2 - j) * 96)
                    b = ez((t - 0.5 - i * d * 0.07 - j * 0.12) * 4)
                    C.d.rounded_rectangle([x - 36, y - 24, x + 36, y + 24], 14, fill=A(c, b))
                    C.d.polygon([(x - 9, y - 13), (x - 9, y + 13), (x + 14, y)], fill=A(INK, b))
            else:
                C.t((far(C, 40), y), S(["1 money topic", "weekly review"], ["موضوع عن الفلوس", "المراجعة الأسبوعية"])[i - 5], 38,
                    GOLD if i == 5 else UP, a, w="b", anchor=tail, shadow=False)

    _, cbig, csmall = CTA[app]
    end = (CTA[app][0], lambda C, t, d: styles.cta(C, t, cbig, csmall, app), [(0, "pop")])
    body = [
        (line, ring60, [(0, "hit"), (0.3, "riser")]),
        (S("The market trades Sunday to Thursday, ten to two thirty. After it closes, you get three short videos.",
           "السوق بيشتغل من الأحد للخميس، من الساعة عشرة الصبح لحد اتنين ونص الضهر. وبعد ما يقفل، بننزل هنا تلات فيديوهات قصيرين."),
         hours, [(0.3, "tick"), (None, "pop")]),
        (S("First, the close: where the EGX30 ended, what rose, what fell, where the money went.",
           "الأول القفلة: EGX30 قفل فين، ومين طلع، ومين نزل، والفلوس راحت فين."),
         the_close, [(0.4, "pop"), (None, "pop")]),
        (S("Then two quick lessons the same day: one on the market, one on your own money.",
           "وبعدها، في نفس اليوم، درسين سريعين: واحد عن البورصة للمبتدئين، وواحد عن فلوسك إنت."),
         lessons, [(0.4, "pop"), (None, "pop")]),
        (S("On Friday, we explain one money topic.",
           "يوم الجمعة، بنشرح موضوع واحد عن الفلوس."),
         friday, [(0.3, "riser")]),
        (S("On Saturday, the weekly review: the whole week on the market.",
           "ويوم السبت، المراجعة الأسبوعية: أسبوع البورصة كله."),
         saturday, [(0.3, "pop"), (None, "pop")]),
        (S("The full five-minute review is on YouTube, after every close.",
           "عايز تفاصيل أكتر؟ المراجعة الكاملة في خمس دقايق على يوتيوب، بعد كل قفلة."),
         youtube, [(0.2, "pop")]),
        (S("That's your week: three videos a day, one on Friday, and the review on Saturday.",
           "يعني أسبوعك معانا: تلات فيديوهات كل يوم من الأحد للخميس، وفيديو يوم الجمعة، والمراجعة الأسبوعية يوم السبت."),
         week, [(0.3, "tick"), (None, "tick")]),
    ]
    return body, end


def build(app, out, silent=False):
    import look
    import make
    import motion
    import script
    import speak
    import styles
    lang = APPS[app]
    D = json.loads((Path(__file__).resolve().parent.parent / "state" / "last_data.json").read_text())   # only the background uses it
    body, end = scenes(app)
    texts = [make.clean(x[0]) for x in body + [end]]
    bad = script.banned_hits(texts + [CAPTION[app]])
    if bad:
        raise RuntimeError(f"intro {app}: banned words {bad}")
    if lang == "ar":
        print("[intro] Arabic as spoken:", *(speak.for_voice(x, "ar") for x in texts), sep="\n  ", flush=True)
        left = speak.ar_check(texts)
        if left:
            print(f"WARNING intro {app}: Arabic left after the word fix: {left}", flush=True)
    tag = "START HERE" if lang == "en" else "ابدأ من هنا"
    spec = dict(name=f"intro_{app}", lang=lang, mood=0.0, tag=(tag, motion.GOLD),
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
        v, secs = build(app, out, "--silent" in args)
        caps.append(f"== {v.name} ({APPS[app].upper()}, {secs}s) ==\n{CAPTION[app]}\n")
    (out / "intro_captions.txt").write_text("\n".join(caps), encoding="utf-8")


if __name__ == "__main__":
    main()
