"""Intro videos (Mr Samra, 17-19 Dec 2026): one per app, pinned on the profile, explaining the new way we post.

TikTok (English), Instagram (English), Facebook (Arabic, Mawardy voice). 9:16, about 30 s, the channel's look,
words on screen in the video's own language, captions burned in, everything inside the apps' safe zone.

  python v2/intro.py OUT_DIR [--silent]
Writes intro_tiktok.mp4, intro_instagram.mp4, intro_facebook.mp4, a cover .jpg for each and intro_captions.txt.
"""
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anim  # noqa: E402
import anim_v  # noqa: E402
import make  # noqa: E402
import script  # noqa: E402

W, H, FPS = 1080, 1920, 30
CX = 496                     # centre of the safe zone (the apps' buttons sit on the right)
IN = 18                      # entrance frames per scene (0.6 s)
FONTS = anim.FONTS

LINES = {   # 21 Dec 2026: the open and the close every trading day, plus two lessons (market + money)
    "en": ["Egypt's stock market, twice a day, in under a minute. Here's how it works.",
           "Every trading day, Sunday to Thursday: the opening numbers in the morning, and the close right after 2:30.",
           "You get the real numbers: the EGX30, the biggest gainers and losers, and what moved them.",
           "Plus two quick lessons every day: one about the market, and one about your own money.",
           "Real data only. Never investment advice.",
           "Short videos here, and the full daily review on YouTube."],
    "ar": ["البورصة المصرية مرتين في اليوم، في أقل من دقيقة. تعالى أقولك إزاي.",
           "كل يوم تداول، من الأحد للخميس: أرقام الافتتاح الصبح، والقفلة بعد الساعة اتنين ونص على طول.",
           "هتعرف الأرقام الحقيقية: EGX30، وأكتر الأسهم ارتفاعاً وتراجعاً، وإيه اللي حركها.",
           "وكمان درسين سريعين كل يوم: واحد عن البورصة، وواحد عن فلوسك إنت.",
           "أرقام حقيقية بس، ومن غير أي توصيات.",
           "فيديوهات قصيرة هنا، والمراجعة الكاملة كل يوم على يوتيوب."],
}
APPS = {   # app: (language, app name on screen, closing line)
    "tiktok": ("en", "TikTok", "Follow for the open and the close, every trading day."),
    "instagram": ("en", "Instagram", "Save this, and follow for today's numbers."),
    "facebook": ("ar", "فيسبوك", "تابع الصفحة عشان يوصلك الافتتاح والقفلة كل يوم."),
}
CTA_CARD = {"tiktok": "FOLLOW FOR THE OPEN + CLOSE", "instagram": "FOLLOW FOR TODAY'S NUMBERS",
            "facebook": "تابع الصفحة"}
CAPTION = {
    "tiktok": ("Egypt's stock market twice a day, in under a minute: the open in the morning, the close after 2:30, "
               "plus a market lesson and a money lesson every trading day. Full daily review on YouTube: @EGXStocksToday\n\n"
               "Data only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarket #LearnOnTikTok"),
    "instagram": ("New here? Every trading day, Sunday to Thursday: the EGX open in the morning, the close after 2:30, "
                  "a beginner market lesson and a 60-second money lesson. Full daily review on YouTube: @EGXStocksToday\n\n"
                  "Data only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarketForBeginners #PersonalFinance"),
    "facebook": ("البورصة المصرية مرتين في اليوم: الافتتاح الصبح والقفلة بعد 2:30، ودرس عن البورصة ودرس عن فلوسك كل يوم تداول "
                 "من الأحد للخميس. المراجعة الكاملة كل يوم على يوتيوب: https://www.youtube.com/@EGXStocksToday\n\n"
                 "بيانات فقط وليست توصية. صوت بالذكاء الاصطناعي."),
}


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


def header(P, lang):
    P.t((CX, 240), "EGX STOCKS TODAY" if lang == "en" else "البورصة المصرية اليوم", 64 if lang == "en" else 70, anim.WHITE)
    P.t((CX, 322), "Data only · Not investment advice · AI voice" if lang == "en"
        else "بيانات فقط وليست توصية · صوت بالذكاء الاصطناعي", 28, anim.MUTED, w="b")


def draw(k, app, lang, p):
    """scene k (0-6) of one app's intro at entrance progress p (0..1)"""
    P = Pic(lang)
    header(P, lang)
    st = lambda i, n: ease(p * (n + 1) - i)   # staggered entrance
    off = lambda a: int(40 * (1 - a))
    en = lang == "en"
    if k == 0:
        a, b = st(0, 2), st(1, 2)
        for i, s in enumerate(["EGYPT'S", "STOCK MARKET"] if en else ["البورصة", "المصرية"]):
            P.t((CX, 700 + i * 140 + off(a)), s, P.fit(s, 130, 860), anim.WHITE, a)
        s = "TWICE A DAY" if en else "مرتين في اليوم"
        P.t((CX, 1000 + off(b)), s, P.fit(s, 120, 860), anim.ACC, b)
        P.pill(CX, 1180 + off(b), "EVERY TRADING DAY" if en else "كل يوم تداول", 40, anim.WHITE, b)
    elif k == 1:
        a, b = st(0, 2), st(1, 2)
        P.t((CX, 560 + off(a)), "SUN – THU" if en else "الأحد – الخميس", 100, anim.ACC, a)
        rows = ([("THE OPEN", "every morning"), ("THE CLOSE", "right after 2:30 PM")] if en else
                [("الافتتاح", "كل يوم الصبح"), ("القفلة", "بعد 2:30 على طول")])
        for i, (h, sub) in enumerate(rows):
            c = st(0.5 + i * 0.6, 2)
            y = 700 + i * 300 + off(c)
            P.card([CX - 400, y, CX + 400, y + 250], c, anim.ACC if i else None)
            P.t((CX, y + 95), h, 78, anim.ACC if i else anim.WHITE, c)
            P.t((CX, y + 180), sub, 46, anim.WHITE, c, w="b")
    elif k == 2:
        rows = ([("EGX30", "the market in one number", anim.ACC, 0), ("TOP GAINERS", "the day's biggest risers", anim.UP, 1),
                 ("TOP LOSERS", "the day's biggest fallers", anim.DOWN, -1)] if en else
                [("EGX30", "السوق كله في رقم واحد", anim.ACC, 0), ("الأكثر ارتفاعاً", "أكتر الأسهم طلوعاً", anim.UP, 1),
                 ("الأكثر تراجعاً", "أكتر الأسهم نزولاً", anim.DOWN, -1)])
        for i, (h, sub, c, dirn) in enumerate(rows):
            a = st(i, 4)
            y = 520 + i * 230 + off(a)
            P.card([CX - 410, y, CX + 410, y + 200], a, c)
            P.t((CX, y + 72), h, 62, c, a)
            if dirn:   # drawn arrow (the Arabic font has no arrow glyph)
                hw = P.d.textlength(h, font=font(lang, 62)) / 2
                x = CX - hw - 50 if en else CX + hw + 50
                yy = y + 72
                pts = ([(x - 22, yy + 16), (x + 22, yy + 16), (x, yy - 22)] if dirn > 0 else
                       [(x - 22, yy - 16), (x + 22, yy - 16), (x, yy + 22)])
                P.d.polygon(pts, fill=A(c, a))
            P.t((CX, y + 142), sub, 38, anim.MUTED, a, w="b")
        a = st(3, 4)
        P.t((CX, 1270 + off(a)), "+ what moved them" if en else "+ وإيه اللي حركها", 50, anim.WHITE, a)
    elif k == 3:
        a = st(0, 4)
        P.pill(CX, 600 + off(a), "+ 2 LESSONS A DAY" if en else "+ درسين كل يوم", 56, anim.ACC, a)
        for i, s in enumerate(["Market: what is a P/E ratio?", "Money: what is inflation?", "Money: the 50/30/20 budget"] if en else
                              ["البورصة: يعني إيه مكرر الربحية؟", "فلوسك: يعني إيه التضخم؟", "فلوسك: ميزانية 50/30/20"]):
            b = st(i + 1, 4)
            y = 760 + i * 170 + off(b)
            P.card([CX - 400, y, CX + 400, y + 130], b)
            P.t((CX, y + 66), s, P.fit(s, 50, 740, "b"), anim.WHITE, b, w="b")
    elif k == 4:
        a, b = st(0, 2), st(1, 2)
        P.d.ellipse([CX - 130, 560 + off(a), CX + 130, 820 + off(a)], fill=A(anim.UP, a))
        P.d.line([(CX - 62, 700 + off(a)), (CX - 18, 744 + off(a)), (CX + 66, 640 + off(a))],
                 fill=A((12, 12, 24), a), width=28, joint="curve")
        s = "REAL DATA ONLY" if en else "أرقام حقيقية بس"
        P.t((CX, 960 + off(b)), s, P.fit(s, 96, 860), anim.WHITE, b)
        P.t((CX, 1090 + off(b)), "Never investment advice" if en else "ومن غير أي توصيات", 52, anim.ACC, b)
    elif k == 5:
        name = APPS[app][1]
        rows = ([("SHORT VIDEOS", f"here on {name}"), ("FULL DAILY REVIEW", "on YouTube @EGXStocksToday")] if en else
                [("فيديوهات قصيرة", f"هنا على {name}"), ("المراجعة الكاملة", "كل يوم على يوتيوب")])
        for i, (h, sub) in enumerate(rows):
            a = st(i, 2)
            y = 600 + i * 330 + off(a)
            P.card([CX - 410, y, CX + 410, y + 270], a, anim.ACC if i else None)
            P.t((CX, y + 100), h, 66, anim.ACC if i else anim.WHITE, a)
            P.t((CX, y + 185), sub, P.fit(sub, 44, 760, "b"), anim.WHITE, a, w="b")
    else:
        a, b = st(0, 2), st(1, 2)
        P.t((CX, 700 + off(a)), "NEW EVERY TRADING DAY" if en else "جديد كل يوم تداول", 48, anim.MUTED, a, w="b")
        s = CTA_CARD[app]
        P.pill(CX, 860 + off(a), s, P.fit(s, 58, 760), anim.ACC, a)
        P.t((CX, 1060 + off(b)), "@EGXStocksToday", 76, anim.WHITE, b)
        P.t((CX, 1160 + off(b)), "YouTube · TikTok · Instagram · Facebook", 34, anim.MUTED, b, w="b")
    return P.img()


def build(app, out, silent=False):
    lang, _, cta = APPS[app]
    work = out / f"_intro_{app}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    lines = LINES[lang] + [cta]
    texts = [make.clean(x) for x in lines]
    bad = script.banned_hits(texts)
    if bad:
        raise RuntimeError(f"intro {app}: banned words {bad}")
    if lang == "ar":
        import speak
        say = speak.ar_check(texts)
        if say:
            print(f"WARNING intro {app}: Arabic left after the word fix: {say}", flush=True)
    durs = make.tts_many([(t, lang, work / f"l{i}.mp3") for i, t in enumerate(texts)], silent)
    fdt = 1 / FPS
    vl, al, pieces, T = [], [], [], 0.0
    for k, d in enumerate(durs):
        slot = d + (0.35 if k < len(durs) - 1 else 1.4)
        sd = work / f"s{k}"
        sd.mkdir()
        if k == 0:   # first frame fully drawn, so every app's automatic cover is a real picture
            draw(k, app, lang, 1.0).save(sd / "f.jpg", quality=93)
            vl += [f"file '{sd / 'f.jpg'}'", f"duration {slot:.4f}"]
        else:
            for f in range(IN):
                draw(k, app, lang, (f + 1) / IN).save(sd / f"i{f:02d}.jpg", quality=93)
                vl += [f"file '{sd / f'i{f:02d}.jpg'}'", f"duration {fdt:.5f}"]
            vl += [f"file '{sd / f'i{IN - 1:02d}.jpg'}'", f"duration {max(0.04, slot - IN * fdt):.4f}"]
        wav = work / f"l{k}.wav"
        make.run([make.ff(), "-y", "-loglevel", "error", "-i", str(work / f"l{k}.mp3"), "-af",
                  make.VOICE_FX_BY_LANG[lang] + ",apad", "-t", f"{slot:.4f}", "-ar", "48000", "-ac", "2", str(wav)])
        al.append(f"file '{wav}'")
        pieces.append((T, work / f"l{k}.json", texts[k]))
        T += slot
    vl.append(vl[-2])   # concat demuxer: repeat the last picture so its duration counts
    (work / "v.txt").write_text("\n".join(vl))
    (work / "a.txt").write_text("\n".join(al))
    ass = work / "c.ass"
    make.captions_ass(pieces, lang, ass)
    import shorts2   # captions placed inside this app's own safe area, right-to-left mark for Arabic (20 Dec 2026)
    shorts2.platform_captions(ass, app, lang)
    video = out / f"intro_{app}.mp4"
    flt = (f"[0:v]fps={FPS},ass=filename='{ass}':fontsdir='{make.FONTS_DIR}',format=yuv420p[v];"
           f"[1:a]afade=t=out:st={max(0, T - 0.6):.2f}:d=0.6[a]")
    make.run([make.ff(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "v.txt"),
              "-f", "concat", "-safe", "0", "-i", str(work / "a.txt"), "-filter_complex", flt,
              "-map", "[v]", "-map", "[a]", "-t", f"{T:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
              "-tune", "animation", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(video)])
    shutil.copy(work / "s0" / "f.jpg", out / f"intro_{app}_cover.jpg")
    shutil.rmtree(work, ignore_errors=True)
    return video, round(T, 1)


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    silent = "--silent" in sys.argv
    rep, caps = {}, []
    only = [x for x in sys.argv[2:] if x in APPS]
    for app in (only or APPS):
        v, secs = build(app, out, silent)
        rep[app] = secs
        caps.append(f"== {app} ({APPS[app][0].upper()}, {secs}s) ==\n{CAPTION[app]}\n")
        print(f"[intro] {app}: {v.name} {secs}s", flush=True)
    if only:
        return
    (out / "intro_captions.txt").write_text("\n".join(caps), encoding="utf-8")
    (out / "intro_report.json").write_text(json.dumps(rep))


if __name__ == "__main__":
    main()
