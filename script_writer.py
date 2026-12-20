"""Step 2: turn the real numbers into a voice script, scene by scene.

Every sentence is filled ONLY from the snapshot. If a number is missing, that sentence is dropped,
never guessed. Each scene = one narration chunk + the visual that shows the same numbers.
"""
import datetime as dt
import re

AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس",
             "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
AR_DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
SECTOR_AR = {
    "Finance": "القطاع المالي", "Real Estate": "العقارات", "Consumer Non-Durables": "السلع الاستهلاكية",
    "Process Industries": "الصناعات التحويلية", "Non-Energy Minerals": "مواد البناء والتعدين",
    "Producer Manufacturing": "الصناعة", "Health Technology": "الرعاية الصحية والأدوية",
    "Communications": "الاتصالات", "Technology Services": "التكنولوجيا",
    "Transportation": "النقل", "Utilities": "المرافق", "Energy Minerals": "الطاقة",
    "Industrial Services": "الخدمات الصناعية", "Consumer Services": "الخدمات الاستهلاكية",
    "Retail Trade": "التجزئة", "Distribution Services": "التوزيع", "Commercial Services": "الخدمات التجارية",
    "Consumer Durables": "السلع المعمرة", "Electronic Technology": "الإلكترونيات",
    "Health Services": "الخدمات الصحية", "Miscellaneous": "قطاعات متنوعة",
}
INDEX_AR = {"EGX30": "إيجي إكس 30", "EGX70": "إيجي إكس 70", "EGX100": "إيجي إكس 100"}


DANGLING = {"&", "and", "for", "of", "the", "in", "to", "-", "و", "لل", "ل", "في", "من", "S.A.E", "S.A.E."}


LEGAL = re.compile(r"\s*(?:\b(?:Co|Company|Corp|Corporation|S\.?A\.?E|SAE|Plc|PLC|Ltd|Limited|Inc)\.?|ليميتد|ش\.?\s?م\.?\s?م\.?|ش\.?\s?م\.?\s?م)\s*$", re.I)
TAIL_CUT = re.compile(r"\s+(?:&|and|for|For|FOR|-|و|لل)\s+", re.U)


def short_name(stock, lang, max_words=4):
    """the company name as people say it, never cut mid-phrase (17 Dec 2026: "Egyptian Media Production" and
    "QALA For Financial" were cut-off names). Legal endings (Co., SAE, Plc, ليميتد) go; a long name is cut only
    at a natural break ("Rubex International for Plastic & Acrylic Manufacturing" -> "Rubex International")."""
    name = (stock.get("name_ar") if lang == "ar" else stock.get("description")) or stock["name"]
    name = re.sub(r"\s*\(.*?\)", "", name).strip(" -")
    for _ in range(2):
        name = LEGAL.sub("", name).strip(" ,.-")
    name = re.sub(r"\s+-\s+Egypt$", "", name)
    limit = max(max_words, 5)
    if len(name.split()) <= limit:
        return name
    # cut at the first natural break that keeps at least 2 words
    for m in TAIL_CUT.finditer(name):
        head = name[:m.start()]
        if 2 <= len(head.split()) <= limit:
            return head
    words = name.split()[:limit]
    while len(words) > 1 and words[-1].lower() in DANGLING:
        words.pop()
    return " ".join(words)


def pct(x, signed=False):
    s = f"{abs(x):.2f}%"
    if signed:
        s = ("+" if x > 0 else "-" if x < 0 else "") + s
    return s


def num(x, decimals=0):
    return f"{x:,.{decimals}f}"


def money_words(egp, lang):
    if egp >= 1e9:
        v = egp / 1e9
        return f"{v:.1f} billion pounds" if lang == "en" else f"{v:.1f} مليار جنيه"
    v = egp / 1e6
    return f"{v:.0f} million pounds" if lang == "en" else f"{v:.0f} مليون جنيه"


def date_label(iso, lang):
    d = dt.date.fromisoformat(iso)
    if lang == "en":
        return d.strftime("%A %d %B %Y")
    return f"{AR_DAYS[d.weekday()]} {d.day} {AR_MONTHS[d.month - 1]} {d.year}"


def build(snapshot, news_items, lang):
    en = lang == "en"
    S = snapshot
    egx30 = S["indices"]["EGX30"]
    c = egx30["change"]
    scenes = []

    # 1. Hook / headline
    if en:
        move = "rose" if c > 0 else "fell" if c < 0 else "was flat"
        tone = "a green day" if c > 0 else "a red day" if c < 0 else "a flat day"
        text = (f"EGX Stocks Today, {date_label(S['session_date'], 'en')}. It was {tone} on the Egyptian Exchange. "
                f"The EGX30 {move}{'' if c == 0 else ' ' + pct(c)}, closing at {num(egx30['close'])} points.")
    else:
        move = "ارتفع" if c > 0 else "انخفض" if c < 0 else "استقر"
        tone = "جلسة خضرا" if c > 0 else "جلسة حمرا" if c < 0 else "جلسة هادية"
        text = (f"البورصة المصرية اليوم، {date_label(S['session_date'], 'ar')}. النهاردة كانت {tone}. "
                f"المؤشر الرئيسي إيجي إكس 30 {move}{'' if c == 0 else ' بنسبة ' + pct(c)} وقفل عند {num(egx30['close'])} نقطة.")
    scenes.append({"kind": "title", "text": text, "egx30": egx30, "date": S["session_date"]})

    # 2. Indices + breadth + turnover
    b = S["breadth"]
    parts = []
    for label in ("EGX70", "EGX100"):
        if label in S["indices"]:
            ch = S["indices"][label]["change"]
            if en:
                parts.append(f"The {label} {'gained' if ch > 0 else 'lost' if ch < 0 else 'was unchanged'}"
                             f"{'' if ch == 0 else ' ' + pct(ch)}.")
            else:
                parts.append(f"و{INDEX_AR[label]} {'طلع' if ch > 0 else 'نزل' if ch < 0 else 'ثبت'}"
                             f"{'' if ch == 0 else ' ' + pct(ch)}.")
    if en:
        parts.append(f"{b['up']} stocks went up, {b['down']} went down and {b['unchanged']} were unchanged.")
        parts.append(f"About {money_words(S['value_traded_total'], 'en')} worth of shares traded.")
    else:
        parts.append(f"{b['up']} سهم طلعوا، و{b['down']} نزلوا، و{b['unchanged']} ثابتين.")
        parts.append(f"وحجم التداول حوالي {money_words(S['value_traded_total'], 'ar')}.")
    scenes.append({"kind": "indices", "text": " ".join(parts), "indices": S["indices"], "breadth": b,
                   "value_traded_total": S["value_traded_total"]})

    # 3. Gainers  4. Losers
    for kind, rows in (("gainers", S["gainers"]), ("losers", S["losers"])):
        if not rows:
            continue
        top = rows[:3]
        if en:
            head = "Biggest gainers: " if kind == "gainers" else "Biggest losers: "
            items = ", ".join(f"{short_name(s, 'en')} {'up' if kind == 'gainers' else 'down'} {pct(s['change'])}" for s in top)
        else:
            head = "أكتر الأسهم ارتفاعاً: " if kind == "gainers" else "أكتر الأسهم انخفاضاً: "
            items = "، و".join(f"{short_name(s, 'ar')} {'طالع' if kind == 'gainers' else 'نازل'} {pct(s['change'])}" for s in top)
        scenes.append({"kind": kind, "text": head + items + ".", "rows": rows})

    # 5. Most traded
    if S["most_traded"]:
        m = S["most_traded"][0]
        dir_en = "up" if m["change"] > 0 else "down" if m["change"] < 0 else "flat"
        if en:
            text = (f"The most traded stock was {short_name(m, 'en')}, with about {money_words(m['Value.Traded'], 'en')} "
                    f"changing hands. It closed {dir_en}{'' if m['change'] == 0 else ' ' + pct(m['change'])}.")
        else:
            dir_ar = "طالع" if m["change"] > 0 else "نازل" if m["change"] < 0 else "ثابت"
            text = (f"أكتر سهم اتداول النهاردة كان {short_name(m, 'ar')}، بحوالي {money_words(m['Value.Traded'], 'ar')}، "
                    f"وقفل {dir_ar}{'' if m['change'] == 0 else ' ' + pct(m['change'])}.")
        scenes.append({"kind": "most_traded", "text": text, "rows": S["most_traded"]})

    # 6. Sectors
    if S["sector_best"] and S["sector_worst"]:
        best, worst = S["sector_best"][0], S["sector_worst"][0]
        if en:
            if best["change"] >= 0:
                b_txt = f"{best['sector']} did best, up {pct(best['change'])}"
            else:
                b_txt = f"every sector fell, and {best['sector']} held up best, down only {pct(best['change'])}"
            text = f"By sector, {b_txt}, while {worst['sector']} was weakest, {'down' if worst['change'] < 0 else 'up'} {pct(worst['change'])}."

        else:
            bn, wn = SECTOR_AR.get(best['sector'], best['sector']), SECTOR_AR.get(worst['sector'], worst['sector'])
            if best["change"] >= 0:
                b_txt = f"أحسن قطاع كان {bn} وطلع {pct(best['change'])}"
            else:
                b_txt = f"كل القطاعات نزلت، وأقلهم نزولاً {bn} بـ {pct(best['change'])} بس"
            text = f"وعلى مستوى القطاعات، {b_txt}، وأضعف قطاع {wn} {'نازل' if worst['change'] < 0 else 'طالع'} {pct(worst['change'])}."

        scenes.append({"kind": "sectors", "text": text, "best": best, "worst": worst,
                       "best_label": best["sector"] if en else SECTOR_AR.get(best["sector"], best["sector"]),
                       "worst_label": worst["sector"] if en else SECTOR_AR.get(worst["sector"], worst["sector"])})

    # 7. News (the "why"), only real headlines that name the company
    if news_items:
        n = news_items[0]
        nm = short_name(n["stock"], lang)
        if en:
            text = f"In today's news about {nm}: {n['title']}. Source: {n['source']}."
        else:
            text = f"ومن أخبار النهاردة، في خبر عن {nm} من {n['source']}، والتفاصيل على الشاشة."
        scenes.append({"kind": "news", "text": text, "items": news_items[:2], "lang": lang})

    # 8. Outro
    if en:
        text = ("That's the Egyptian market today. Data from TradingView. This is not investment advice. "
                "Subscribe for tomorrow's close.")
    else:
        text = ("ده كان ملخص البورصة المصرية النهاردة. البيانات من تريدنج فيو. ده رصد للأرقام مش توصية. "
                "اشترك عشان ملخص بكرة.")
    scenes.append({"kind": "outro", "text": text})
    return scenes


def youtube_metadata(snapshot, scenes, lang):
    S = snapshot
    c = S["indices"]["EGX30"]["change"]
    g = S["gainers"][0] if S["gainers"] else None
    l = S["losers"][0] if S["losers"] else None
    if lang == "en":
        title = f"EGX30 {pct(c, True)} | Egyptian Stock Market Today {dt.date.fromisoformat(S['session_date']):%d %b %Y} #shorts"
        lines = [f"Egyptian Exchange close, {date_label(S['session_date'], 'en')}.",
                 f"EGX30: {num(S['indices']['EGX30']['close'])} ({pct(c, True)})"]
        if g: lines.append(f"Top gainer: {short_name(g, 'en')} {pct(g['change'], True)}")
        if l: lines.append(f"Top loser: {short_name(l, 'en')} {pct(l['change'], True)}")
        lines += ["", f"Source: {S['source']}, fetched {S['fetched_at_cairo']} Cairo time.",
                  "Movers list excludes stocks with under EGP 1M traded.",
                  "Not investment advice. Voiceover and video are AI-generated.",
                  "", "#EGX30 #EgyptStocks #EGX #StockMarket #Egypt"]
        tags = "EGX30, Egyptian stock market, EGX, Egypt stocks, stock market today"
    else:
        title = f"البورصة المصرية اليوم | إيجي إكس 30 {pct(c, True)} | {date_label(S['session_date'], 'ar')} #shorts"
        lines = [f"ملخص إغلاق البورصة المصرية، {date_label(S['session_date'], 'ar')}.",
                 f"إيجي إكس 30: {num(S['indices']['EGX30']['close'])} ({pct(c, True)})"]
        if g: lines.append(f"أكبر ارتفاع: {short_name(g, 'ar')} {pct(g['change'], True)}")
        if l: lines.append(f"أكبر انخفاض: {short_name(l, 'ar')} {pct(l['change'], True)}")
        lines += ["", f"المصدر: {S['source']}، وقت السحب {S['fetched_at_cairo']} بتوقيت القاهرة.",
                  "قائمة الأكثر ارتفاعاً وانخفاضاً لا تشمل الأسهم اللي تداولها أقل من مليون جنيه.",
                  "رصد للأرقام وليس توصية بالبيع أو الشراء. التعليق الصوتي والفيديو مولدين بالذكاء الاصطناعي.",
                  "", "#البورصة_المصرية #EGX30 #البورصة_اليوم #الأسهم_المصرية"]
        tags = "البورصة المصرية, البورصة النهاردة, EGX30, الأسهم المصرية, ملخص البورصة"
    for sc in scenes:
        if sc["kind"] == "news":
            lines.insert(-2, ("News: " if lang == "en" else "أخبار: ") + " | ".join(
                f"{i['title']} ({i['source']})" for i in sc["items"]))
    return {"title": title[:100], "description": "\n".join(lines), "tags": tags}
