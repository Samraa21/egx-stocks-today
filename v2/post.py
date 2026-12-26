"""One daily Instagram post (4:5, 1080x1350) made automatically from the same data.json, plus its caption.

Output: instagram_post.png and instagram_caption.txt (English + Arabic) in the day's folder.
Every number comes from data.json through the same formatter (R) the videos use.
"""
import datetime as dt

from PIL import Image, ImageDraw, ImageFilter

import anim
import script
from anim import A, ACC, DOWN, FLAT, MUTED, UP, WHITE, F, arrow, col

PW, PH = 1080, 1350


def _bg():
    from PIL import ImageChops
    a, b = (18, 10, 38), (6, 40, 60)
    small = Image.new("RGB", (36, 45))
    px = small.load()
    for y in range(45):
        for x in range(36):
            t = max(0.0, min(1.0, 0.7 * (y / 45) + 0.3 * (1 - x / 36)))
            px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    img = small.resize((PW, PH), Image.BICUBIC)
    glow = Image.new("RGB", (PW, PH), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([520, -320, 1400, 520], fill=(124, 58, 237))
    gd.ellipse([-420, 900, 560, 1800], fill=(14, 165, 233))
    glow = glow.filter(ImageFilter.GaussianBlur(200))
    return ImageChops.add(img, Image.eval(glow, lambda x: int(x * 0.45))).convert("RGBA")


def instagram(D, R, out_dir):
    e = D["indices"]["EGX30"]
    c = e["change"]
    base = _bg()
    ov = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    def card(box, hl=None):
        d.rounded_rectangle(box, 26, fill=(255, 255, 255, 23), outline=(255, 255, 255, 51) if not hl else A(hl, 0.9),
                            width=1 if not hl else 3)

    def pill(x, y, s, size, colr, anchor="l"):
        w = d.textlength(s, font=F(size, "d")) + size * 1.1
        h = size * 1.6
        x0 = x if anchor == "l" else x - w if anchor == "r" else x - w / 2
        d.rounded_rectangle([x0, y - h / 2, x0 + w, y + h / 2], h / 2, fill=colr)
        d.text((x0 + w / 2, y), s, font=F(size, "d"), fill=(12, 12, 24), anchor="mm")

    # header
    d.text((60, 60), "EGX STOCKS TODAY", font=F(52, "x"), fill=WHITE)
    week = D.get("mode") == "weekly"
    d.text((60, 128), ("WEEK ENDING " if week else "") + script.dlabel(D["session_date"], "en").upper(), font=F(28, "b"), fill=ACC)
    d.text((PW - 60, 76), "THE WEEK IN NUMBERS" if week else "DAILY CLOSE", font=F(28, "b"), fill=MUTED, anchor="ra")

    # EGX30 hero
    card([50, 200, 1030, 520], hl=col(c))
    d.text((90, 236), "EGX30", font=F(36, "b"), fill=MUTED)
    d.text((86, 272), R.n(e["close"]), font=F(118, "x"), fill=WHITE)
    pill(90, 474, f"{arrow(c)} {abs(c):.2f}%", 40, col(c))
    R.pw(c)
    d.text((990, 474), f"{'+' if e['change_abs'] > 0 else '−'}{R.n(abs(e['change_abs']))} pts", font=F(40, "b"),
           fill=col(c), anchor="rm")

    # small stats row
    b = D["breadth"]
    stats = []
    for k in ("EGX70 EWI", "EGX100 EWI"):
        if k in D["indices"]:
            v = D["indices"][k]
            stats.append((k.replace(" EWI", ""), R.n(v["close"]), v["change"]))
    last = dt.date.fromisoformat(D["session_date"])
    wk = D.get("mode") == "weekly"           # the money traded is always one day's
    stats.append((f"TRADED {last:%a}".upper() if wk else "TRADED", f"EGP {R.bn(D['value_traded'])}bn", None))
    w = (980 - 20 * (len(stats) - 1)) / len(stats)
    for i, (lab, val, ch) in enumerate(stats):
        x = 50 + i * (w + 20)
        card([x, 545, x + w, 720])
        d.text((x + 28, 568), lab, font=F(26, "b"), fill=MUTED)
        d.text((x + 28, 600), val, font=F(44, "x"), fill=WHITE)
        if ch is not None:
            d.text((x + 28, 688), f"{arrow(ch)} {R.pw(ch)}%", font=F(26, "d"), fill=col(ch), anchor="lm")
        else:
            d.text((x + 28, 688), f"▲{R.n(b['up'])}  ▼{R.n(b['down'])}", font=F(26, "d"), fill=MUTED, anchor="lm")

    # gainers / losers
    for j, (key, title, colr) in enumerate((("gainers", "TOP GAINERS", UP), ("losers", "TOP LOSERS", DOWN))):
        x = 50 + j * 500
        card([x, 742, x + 480, 1072])
        d.text((x + 28, 764), title, font=F(28, "b"), fill=colr)
        for i, s in enumerate((D.get(key) or [])[:3]):
            y = 832 + i * 78
            d.text((x + 28, y), s["name"], font=F(40, "x"), fill=WHITE, anchor="lm")
            d.text((x + 452, y), f"{arrow(s['change'])} {R.pw(s['change'])}%", font=F(32, "d"), fill=col(s["change"]), anchor="rm")
            d.text((x + 28, y + 34), anim.Canvas.fit(_Fit(d), script.sname(s, "en", 3), 20, "r", 400), font=F(20, "r"), fill=MUTED, anchor="lm")

    # EGP + gold
    fx, cbe, g = D.get("fx") or {}, D.get("cbe") or {}, D.get("gold_local")
    bottom = []
    if cbe.get("USD"):
        bottom.append(("USD / EGP (CBE)", R.n(cbe["USD"]["sell"], 2)))
    elif fx.get("USDEGP"):
        bottom.append(("USD / EGP", R.n(fx["USDEGP"]["close"], 2)))
    if g:
        bottom.append(("GOLD 21K / gram", f"EGP {R.n(g['k21'])}"))
    for i, (lab, val) in enumerate(bottom):
        x = 50 + i * 500
        card([x, 1094, x + 480, 1228])
        d.text((x + 28, 1114), lab, font=F(26, "b"), fill=MUTED)
        d.text((x + 28, 1150), val, font=F(48, "x"), fill=ACC if "GOLD" in lab else WHITE)

    d.text((PW / 2, 1272), f"Full {'weekly' if week else 'daily'} review on YouTube · @EGXStocksToday", font=F(28, "b"), fill=WHITE, anchor="mm")
    d.text((PW / 2, 1312), "Data: TradingView · CBE · Egyptian gold sites  ·  Not investment advice", font=F(20, "r"),
           fill=MUTED, anchor="mm")
    Image.alpha_composite(base, ov).convert("RGB").save(out_dir / "instagram_post.png", quality=95)

    g0 = (D.get("gainers") or [None])[0]
    l0 = (D.get("losers") or [None])[0]
    date_en, date_ar = script.dlabel(D["session_date"], "en"), script.dlabel(D["session_date"], "ar")
    up_en = "rose" if c > 0 else "fell" if c < 0 else "was flat"
    cap = [f"EGX30 {up_en} {abs(c):.2f}% to {R.n(e['close'])} today ({date_en}).",
           f"{R.n(b['up'])} stocks up, {R.n(b['down'])} down. Value traded{f' on {last:%A}' if wk else ''} EGP {R.bn(D['value_traded'])}bn."]
    if g0 and l0:
        cap.append(f"Top gainer {g0['name']} {R.p(g0['change'])} · Top loser {l0['name']} {R.p(l0['change'])}")
    cap += ["Full daily review (English + Arabic) on YouTube: @EGXStocksToday", "",
            f"إيجي إكس 30 {'ارتفع' if c > 0 else 'تراجع' if c < 0 else 'استقر'} {abs(c):.2f}% وقفل عند {R.n(e['close'])} النهارده ({date_ar}).",
            f"{R.n(b['up'])} سهم طلعوا و{R.n(b['down'])} نزلوا. قيمة التداول{f' يوم {script.AR_DAYS[last.weekday()]}' if wk else ''} {R.bn(D['value_traded'])} مليار جنيه.",
            "المراجعة الكاملة على يوتيوب: البورصة المصرية اليوم @EGXStocksToday", "",
            "Data only, not investment advice. | بيانات فقط وليست توصية.", "",
            "#EGX30 #EgyptStocks #EGX #البورصة_المصرية #البورصة_اليوم #الأسهم_المصرية #stockmarket"]
    (out_dir / "instagram_caption.txt").write_text("\n".join(cap), encoding="utf-8")


class _Fit:
    """lets post.py reuse Canvas.fit without a full Canvas"""

    def __init__(self, d):
        self.d = d

    def tl(self, s, size, w="b"):
        return self.d.textlength(s, font=F(size, w))


# ---------------------------------------------------------------- 2 posts a day (Mr Samra, 2 Dec 2026)
def _week_view(D):
    """Saturday: same cards, but every move is the week's move"""
    import copy
    D2 = copy.deepcopy(D)
    for v in D2["indices"].values():
        if v.get("Perf.W") is not None:
            v["change"] = v["Perf.W"]
            v["change_abs"] = v["close"] - v["close"] / (1 + v["Perf.W"] / 100)
    return D2


def daily_posts(D, R, out_dir):
    """post 1: the numbers card; post 2: the top movers card. Saturday: the week's versions."""
    weekly = D.get("mode") == "weekly"
    D1 = _week_view(D) if weekly else D
    instagram(D1, R, out_dir)
    (out_dir / "instagram_post.png").rename(out_dir / "instagram_1_numbers.png")
    (out_dir / "instagram_caption.txt").rename(out_dir / "instagram_1_caption.txt")
    if weekly:   # small wording swap on the numbers card caption
        p = out_dir / "instagram_1_caption.txt"
        p.write_text(p.read_text(encoding="utf-8").replace(" today (", " this week (").replace("النهارده (", "الأسبوع ده (")
                     .replace("Full daily review", "Full weekly review"), encoding="utf-8")
    movers_card(D, R, out_dir, weekly)
    facebook_captions(out_dir)
    if not weekly and D.get("lesson"):
        carousel(D, R, out_dir)


def _wrap(d, s, size, w, maxw):
    out, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=F(size, w)) <= maxw:
            cur = t
        else:
            out.append(cur)
            cur = word
    return out + [cur]


def carousel(D, R, out_dir):
    """Instagram carousel (English, Mr Samra's plan 18 Dec 2026): 1 numbers, 2 movers, 3 the lesson, 4 follow.
    Slides 1-2 are the two daily cards; this adds slides 3-4 and one English caption for the whole post."""
    import extra
    T = extra.TOPICS[D["lesson"]]
    # slide 3: the lesson
    base, ov = _bg(), Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.text((60, 60), "EGX STOCKS TODAY", font=F(52, "x"), fill=WHITE)
    d.text((60, 128), "TODAY'S BEGINNER LESSON", font=F(28, "b"), fill=ACC)
    d.text((60, 230), T["title"], font=F(84, "x"), fill=WHITE)
    y = 340
    for line in _wrap(d, T["sub"], 38, "b", 960):
        d.text((60, y), line, font=F(38, "b"), fill=MUTED)
        y += 50
    y += 30
    lines = _wrap(d, T["what_en"], 34, "r", 900)[:8]
    h = 60 + len(lines) * 46
    d.rounded_rectangle([50, y, 1030, y + h], 26, fill=(255, 255, 255, 23), outline=(255, 255, 255, 51))
    ty = y + 32
    for line in lines:
        d.text((90, ty), line, font=F(34, "r"), fill=WHITE)
        ty += 46
    y += h + 50
    for key, text in (T.get("points") or [])[:3]:
        d.rounded_rectangle([50, y, 1030, y + 110], 22, fill=(255, 255, 255, 18))
        w = d.textlength(key, font=F(28, "x")) + 40
        d.rounded_rectangle([80, y + 33, 80 + w, y + 77], 22, fill=ACC)
        d.text((80 + w / 2, y + 55), key, font=F(28, "x"), fill=(12, 12, 24), anchor="mm")
        d.text((110 + w, y + 55), anim.Canvas.fit(_Fit(d), text, 30, "b", 900 - w), font=F(30, "b"), fill=WHITE, anchor="lm")
        y += 130
    d.text((PW / 2, 1308), "Data only, not investment advice", font=F(20, "r"), fill=MUTED, anchor="mm")
    Image.alpha_composite(base, ov).convert("RGB").save(out_dir / "instagram_3_lesson.png", quality=95)
    # slide 4: follow
    base, ov = _bg(), Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.text((PW / 2, 330), "EGX STOCKS TODAY", font=F(76, "x"), fill=WHITE, anchor="mm")
    d.text((PW / 2, 420), "Egypt's stock market, every trading day", font=F(36, "b"), fill=MUTED, anchor="mm")
    for i, (k, v) in enumerate((("SUN–THU", "right after the EGX close"), ("NUMBERS", "EGX30, top gainers and losers"),
                                ("LESSON", "one beginner lesson a day"))):
        y = 540 + i * 130
        d.rounded_rectangle([140, y, 940, y + 104], 24, fill=(255, 255, 255, 23), outline=(255, 255, 255, 51))
        d.text((180, y + 52), k, font=F(30, "x"), fill=ACC, anchor="lm")
        d.text((430, y + 52), v, font=F(30, "b"), fill=WHITE, anchor="lm")
    d.rounded_rectangle([190, 970, 890, 1070], 50, fill=ACC)
    d.text((PW / 2, 1020), "Follow for the next close", font=F(38, "x"), fill=(12, 12, 24), anchor="mm")
    d.text((PW / 2, 1130), "Full daily review on YouTube @EGXStocksToday", font=F(30, "b"), fill=WHITE, anchor="mm")
    d.text((PW / 2, 1308), "Data only, not investment advice", font=F(20, "r"), fill=MUTED, anchor="mm")
    Image.alpha_composite(base, ov).convert("RGB").save(out_dir / "instagram_4_follow.png", quality=95)
    e = D["indices"]["EGX30"]
    g, lo = (D.get("gainers") or [])[:3], (D.get("losers") or [])[:3]
    cap = [f"EGX30 {'rose' if e['change'] >= 0 else 'fell'} {R.pw(e['change'])}% to {R.n(e['close'])} "
           f"({script.dlabel(D['session_date'], 'en')}). Swipe for the movers and today's beginner lesson: {T['title'].title()}.",
           ""]
    if g:
        cap.append("Top gainers: " + ", ".join(f"{s['name']} {R.p(s['change'])}" for s in g))
    if lo:
        cap.append("Top losers: " + ", ".join(f"{s['name']} {R.p(s['change'])}" for s in lo))
    cap += ["", "Save this and follow for the next close. Full daily review on YouTube: @EGXStocksToday", "",
            "Data only, not investment advice.", "",
            "#EGX #EGX30 #EgyptStocks #StockMarketForBeginners #EgyptEconomy"]
    (out_dir / "instagram_carousel_caption.txt").write_text("\n".join(cap), encoding="utf-8")


def movers_card(D, R, out_dir, weekly=False):
    base = _bg()
    ov = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    fit = _Fit(d)

    def card(box, hl=None):
        d.rounded_rectangle(box, 26, fill=(255, 255, 255, 23), outline=(255, 255, 255, 51) if not hl else A(hl, 0.9),
                            width=1 if not hl else 3)

    d.text((60, 60), "EGX STOCKS TODAY", font=F(52, "x"), fill=WHITE)
    d.text((60, 128), ("WEEK ENDING " if weekly else "") + script.dlabel(D["session_date"], "en").upper(),
           font=F(28, "b"), fill=ACC)
    d.text((PW - 60, 76), "THE WEEK'S MOVERS" if weekly else "TODAY'S MOVERS", font=F(28, "b"), fill=MUTED, anchor="ra")
    lim = R.n(D["min_value_traded"] / 1e6)
    last_day = script.dlabel(D["session_date"], "en").split()[0]
    for j, (key, title, colr) in enumerate((("gainers", "TOP 5 GAINERS", UP), ("losers", "TOP 5 LOSERS", DOWN))):
        y0 = 200 + j * 540
        card([50, y0, 1030, y0 + 510])
        d.text((90, y0 + 30), title + (" OF THE WEEK" if weekly else ""), font=F(34, "x"), fill=colr)
        rows = (D.get(key) or [])[:5]
        mx = max([abs(s["change"]) for s in rows] or [1])
        for i, s in enumerate(rows):
            y = y0 + 110 + i * 78
            d.text((90, y), s["name"], font=F(40, "x"), fill=WHITE, anchor="lm")
            d.text((90, y + 30), anim.Canvas.fit(fit, script.sname(s, "en", 3), 20, "r", 260), font=F(20, "r"), fill=MUTED, anchor="lm")
            L = 360 * abs(s["change"]) / mx
            d.rounded_rectangle([370, y - 14, 370 + max(L, 4), y + 14], 10, fill=A(colr, 0.85))
            d.text((990, y), f"{arrow(s['change'])} {R.pw(s['change'])}%", font=F(34, "d"), fill=colr, anchor="rm")
    d.text((PW / 2, 1268), f"Stocks with at least EGP {lim}M traded{' on ' + last_day if weekly else ''} · Full review on YouTube @EGXStocksToday",
           font=F(22, "b"), fill=WHITE, anchor="mm")
    d.text((PW / 2, 1308), "Data: TradingView  ·  Data only, not investment advice", font=F(20, "r"), fill=MUTED, anchor="mm")
    Image.alpha_composite(base, ov).convert("RGB").save(out_dir / "instagram_2_movers.png", quality=95)

    g, lo = (D.get("gainers") or [])[:3], (D.get("losers") or [])[:3]
    when_en, when_ar = ("this week", "الأسبوع ده") if weekly else ("today", "النهارده")
    cap = [f"The EGX's biggest movers {when_en} ({script.dlabel(D['session_date'], 'en')})."]
    if g:
        cap.append("Top gainers: " + ", ".join(f"{s['name']} {R.p(s['change'])}" for s in g))
    if lo:
        cap.append("Top losers: " + ", ".join(f"{s['name']} {R.p(s['change'])}" for s in lo))
    cap += ["Full review (English + Arabic) on YouTube: @EGXStocksToday", "",
            f"أكتر الأسهم حركة في البورصة المصرية {when_ar}.",
            ("الأكثر ارتفاعاً: " + "، ".join(f"{s['name']} {R.p(s['change'])}" for s in g)) if g else "",
            ("الأكثر تراجعاً: " + "، ".join(f"{s['name']} {R.p(s['change'])}" for s in lo)) if lo else "",
            "المراجعة الكاملة على يوتيوب: البورصة المصرية اليوم @EGXStocksToday", "",
            "Data only, not investment advice. | بيانات فقط وليست توصية.", "",
            "#EGX #EGX30 #EgyptStocks #البورصة_المصرية #الأسهم_المصرية #topgainers"]
    (out_dir / "instagram_2_caption.txt").write_text("\n".join(x for x in cap if x is not None), encoding="utf-8")


YT_LINK = "https://www.youtube.com/@EGXStocksToday"


def facebook_captions(out_dir):
    """Facebook allows links in posts: same 2 posts, captions with the YouTube link (the plan's FB CTA)"""
    for n in (1, 2):
        src = out_dir / f"instagram_{n}_caption.txt"
        if not src.exists():
            continue
        t = src.read_text(encoding="utf-8")
        t = (t.replace("on YouTube: @EGXStocksToday", f"on YouTube: {YT_LINK}")
              .replace("على يوتيوب: البورصة المصرية اليوم @EGXStocksToday", f"على يوتيوب: {YT_LINK}"))
        lines = [x for x in t.split("\n") if not x.startswith("#")]   # Facebook: hashtags matter little
        (out_dir / f"facebook_{n}_caption.txt").write_text("\n".join(lines).strip() + "\n", encoding="utf-8")


def extra_posts(D, scenes, out_dir):
    """one Instagram/Facebook card for the series episode. Quiz: the first question as a comment poll."""
    import anim_x
    base = _bg()
    ov = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    v0 = scenes[0]["vis"]
    acc = tuple(v0["accent"])
    d.text((PW / 2, 90), "EGX STOCKS TODAY", font=F(54, "x"), fill=WHITE, anchor="mm")
    s = v0["series_en"]
    w = d.textlength(s, font=F(40, "x")) + 70
    d.rounded_rectangle([PW / 2 - w / 2, 150, PW / 2 + w / 2, 230], 40, fill=A(acc, 1))
    d.text((PW / 2, 190), s, font=F(40, "x"), fill=(12, 12, 24), anchor="mm")
    q = next((x for x in scenes if x["kind"] == "x_quiz"), None)

    def wrap(t, size, maxw, n):
        out, cur = [], ""
        for word in t.split():
            tt = (cur + " " + word).strip()
            if d.textlength(tt, font=F(size, "x")) <= maxw:
                cur = tt
            else:
                out.append(cur)
                cur = word
        return (out + [cur])[:n]
    if q:
        y = 330
        for line in wrap(q["vis"]["question"], 56, PW - 140, 3):
            d.text((PW / 2, y), line, font=F(56, "x"), fill=WHITE, anchor="mm")
            y += 72
        y += 40
        for i, o in enumerate(q["vis"]["options"]):
            d.rounded_rectangle([90, y, PW - 90, y + 150], 26, fill=(255, 255, 255, 24), outline=(255, 255, 255, 60))
            d.ellipse([120, y + 40, 190, y + 110], fill=A(acc, 1))
            d.text((155, y + 75), "ABCD"[i], font=F(38, "x"), fill=(12, 12, 24), anchor="mm")
            d.text((220, y + 75), o, font=F(42, "b"), fill=WHITE, anchor="lm")
            y += 175
        d.text((PW / 2, PH - 120), "Comment A, B, C or D · answer in the video", font=F(34, "b"), fill=ACC, anchor="mm")
        cap_en = ("EGX Quiz: " + q["vis"]["question"] + "\nComment A, B, C or D. The answer (and 4 more questions) is in today's "
                  "quiz on YouTube: @EGXStocksToday")
        cap_ar = "مسابقة البورصة: اكتب إجابتك في الكومنتات (A أو B أو C أو D). الإجابة والأسئلة الباقية في حلقة النهارده على يوتيوب: @EGXStocksToday"
    else:
        t = v0["title"]
        size = 130
        while size > 60 and d.textlength(t, font=F(size, "x")) > PW - 120:
            size -= 6
        d.text((PW / 2, 470), t, font=F(size, "x"), fill=WHITE, anchor="mm")
        y = 600
        for line in wrap(v0.get("sub") or "", 40, PW - 160, 2):
            d.text((PW / 2, y), line, font=F(40, "x"), fill=MUTED, anchor="mm")
            y += 56
        pts = next((x["vis"].get("points") for x in scenes if x["kind"] == "x_points"), None) or []
        y = 790
        for key, text in pts[:3]:
            d.rounded_rectangle([90, y, PW - 90, y + 120], 24, fill=(255, 255, 255, 24), outline=(255, 255, 255, 60))
            d.text((130, y + 60), key, font=F(32, "x"), fill=A(acc, 1), anchor="lm")
            tx = text
            while tx and d.textlength(tx, font=F(30, "b")) > PW - 520:
                tx = tx[:-2]
            d.text((PW - 130, y + 60), tx, font=F(30, "b"), fill=WHITE, anchor="rm")
            y += 140
        d.text((PW / 2, PH - 120), "Full episode on YouTube · @EGXStocksToday", font=F(34, "b"), fill=ACC, anchor="mm")
        cap_en = f"{s.title()}: {t}. {v0.get('sub') or ''}\nFull episode on YouTube: @EGXStocksToday"
        cap_ar = f"{v0.get('series_ar') or ''}: الحلقة كاملة على يوتيوب: البورصة المصرية اليوم @EGXStocksToday"
    d.text((PW / 2, PH - 60), "Data and education only · Not investment advice", font=F(26, "b"), fill=MUTED, anchor="mm")
    Image.alpha_composite(base, ov).convert("RGB").save(out_dir / "instagram_extra.png", quality=95)
    tags = "#EGX #EGX30 #EgyptStocks #البورصة_المصرية #تعليم_مالي"
    (out_dir / "instagram_extra_caption.txt").write_text(f"{cap_en}\n\n{cap_ar}\n\nData and education only, not investment advice.\n{tags}\n",
                                                         encoding="utf-8")
    (out_dir / "facebook_extra_caption.txt").write_text(
        f"{cap_en}\n\n{cap_ar}\n".replace("@EGXStocksToday", YT_LINK).replace("YouTube: " + YT_LINK, "YouTube: " + YT_LINK),
        encoding="utf-8")
