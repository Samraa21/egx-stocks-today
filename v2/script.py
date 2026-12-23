"""Step 2 (v2): turn data.json into ~14 scenes. Each scene = narration (EN + AR) + the visual payload.

Every number goes through the F registry, so the checker can prove that each number spoken or shown
exists in data.json. Sections with missing data are dropped, never guessed.
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from script_writer import SECTOR_AR, short_name, AR_MONTHS, AR_DAYS  # noqa: E402

IDX_AR = {"EGX30": "إيجي إكس 30", "EGX70 EWI": "إيجي إكس 70 متساوي الأوزان", "EGX100 EWI": "إيجي إكس 100 متساوي الأوزان"}


class Reg:
    """Every number that leaves this module is formatted here and remembered for the checker."""

    def __init__(self):
        self.vals = set()
        self.quotes = []

    def q(self, s):                 # quoted third-party text (headlines, names): not our numbers
        if s:
            self.quotes.append(s)
        return s

    def _r(self, s):
        self.vals.add(norm(s))
        return s

    def n(self, x, d=0):            # 50,712
        return self._r(f"{x:,.{d}f}")

    def p(self, x, signed=True):    # +1.44%
        s = f"{abs(x):.2f}"
        self._r(s)
        return (("+" if x > 0 else "−" if x < 0 else "") if signed else "") + s + "%"

    def pw(self, x):                # 1.44 (for speech)
        return self._r(f"{abs(x):.2f}")

    def bn(self, x):                # 4.21 (billions)
        return self._r(f"{x / 1e9:,.2f}")

    def tn(self, x):                # 2.31 (trillions)
        return self._r(f"{x / 1e12:,.2f}")

    def raw(self, s):
        return self._r(str(s))


def norm(s):
    return re.sub(r"[,+−\-%]", "", str(s)).strip()


ALLOWED = {"5", "3", "30", "70", "100", "21", "24", "999", "1", "7", "0"}


def check_numbers(texts, reg):
    bad = []
    for t in texts:
        for qt in sorted(reg.quotes, key=len, reverse=True):
            t = t.replace(qt, " ")
        for m in re.finditer(r"(?<![A-Za-z\d])\d[\d,]*(?:\.\d+)?", t):
            v = norm(m.group(0))
            if v not in reg.vals and v not in ALLOWED:
                bad.append((v, t[max(0, m.start() - 40): m.end() + 20]))
    return bad


def opt(level, text):
    """optional words: dropped (lowest level first) when a voice track runs over 6:30"""
    return f"⟦{level}{text}⟧" if level else text


OPT_RE = re.compile(r"⟦([a-e])(.*?)⟧", re.S)


def cut(text, level=""):
    """resolve optional spans: drop those with priority <= level ('' keeps all)"""
    return OPT_RE.sub(lambda m: "" if level and m.group(1) <= level else m.group(2), text)


def dlabel(iso, lang):
    d = dt.date.fromisoformat(iso)
    if lang == "en":
        return d.strftime("%A %-d %B %Y")
    return f"{AR_DAYS[d.weekday()]} {d.day} {AR_MONTHS[d.month - 1]} {d.year}"


_REG = None


# Arabic names for when the data feed has none: every EGX stock by ticker, as listed by Halan Borsa (22 Dec 2026)
AR_FIX = json.loads((Path(__file__).parent / "names_ar.json").read_text(encoding="utf-8"))
# Arabic names that always win over the feed (20 Dec 2026): the feed had a ticker spelled out, an old company
# name (CRST was Lift Slab Misr) or a short code the voice can't say; these follow the English names
AR_NAME = {"TWSA": "توسع للتخصيم", "CRST": "كريست مارك", "ADCI": "العربية للأدوية", "RREI": "العربية للاستثمار العقاري",
           "SMFR": "سماد مصر", "NHPS": "الإسكان للنقابات المهنية", "COMI": "البنك التجاري الدولي",
           "ORAS": "أوراسكوم كونستراكشون", "ETEL": "المصرية للاتصالات", "TMGH": "طلعت مصطفى",
           # 22 Dec 2026: the feed still had the old names (RKAZ was Port Said Agricultural, ARAB was Porto Group)
           "RKAZ": "ركاز القابضة للاستثمارات المالية", "ARAB": "المطورون العرب القابضة", "EFIH": "إي فاينانس"}


def ar_name(ticker, feed):
    """the Arabic company name: our own fix, else the feed's, else the list (the feed gives the English name when it
    has no Arabic one, as it did for TANM on 22 Dec 2026)"""
    if AR_NAME.get(ticker):
        return AR_NAME[ticker]
    if feed and re.search(r"[\u0621-\u064a]", feed) and not re.search(r"[A-Za-z]", feed):
        return feed
    if ticker not in AR_FIX:
        print(f"[names] WARNING: no Arabic name for {ticker}; add it to v2/names_ar.json", flush=True)
    return AR_FIX.get(ticker) or feed


def sname(s, lang, w=3):
    n = AR_NAME.get(s.get("name")) if lang == "ar" else None
    n = n or short_name(s, lang, w)
    if lang == "ar" and re.search(r"[A-Za-z]", n):
        n = short_name({"name": s["name"], "name_ar": AR_FIX.get(s["name"])}, "ar", w)   # no Arabic name: the voice spells the ticker in Arabic letters
    if _REG is not None:
        _REG.q(n)
    return n


def updown(x, en, up="rose", down="fell", flat="was unchanged", up_ar="ارتفع", down_ar="تراجع", flat_ar="استقر"):
    if en:
        return up if x > 0 else down if x < 0 else flat
    return up_ar if x > 0 else down_ar if x < 0 else flat_ar


def build(D):
    global _REG
    import random
    rnd = random.Random(D["session_date"])
    R = Reg()
    _REG = R
    for y in ("2026", "2027"):
        R.raw(y)
    sc = []
    e = D["indices"]["EGX30"]
    c = e["change"]
    date = D["session_date"]
    d_day = dt.date.fromisoformat(date)
    R.raw(str(d_day.day)); R.raw(str(d_day.year))

    def add(kind, en, ar, segment, **vis):
        sc.append({"kind": kind, "segment": segment, "en": en, "ar": ar, "vis": vis})

    tone_en = "green" if c > 0 else "red" if c < 0 else "flat"
    b = D["breadth"]
    # 1 Hook
    open_en = rnd.choice([f"Welcome to EGX Stocks Today, your daily review of the Egyptian Exchange for {dlabel(date, 'en')}. ",
                          f"This is EGX Stocks Today, and here is how the Egyptian Exchange closed on {dlabel(date, 'en')}. ",
                          f"Hello and welcome to EGX Stocks Today. Let's break down the Egyptian Exchange for {dlabel(date, 'en')}. "])
    # Mr Samra's fixed Arabic greeting (1 Dec 2026): "أهلاً بيكم، النهارده في البورصة المصرية اليوم"
    open_ar = (f"أهلاً بيكم، النهارده في البورصة المصرية اليوم. "
               + rnd.choice([f"ودي مراجعة جلسة {dlabel(date, 'ar')}. ",
                             f"ويلا نشوف البورصة عملت إيه يوم {dlabel(date, 'ar')}. ",
                             f"ودي قفلة البورصة يوم {dlabel(date, 'ar')}. "]))
    add("hook",
        open_en +
        f"It was a {tone_en} session. The EGX30 {updown(c, True)} {R.pw(c)} percent to close at {R.n(e['close'])} points, "
        f"and {R.n(b['up'])} stocks rose while {R.n(b['down'])} fell. Here is everything that moved the market today.",
        open_ar +
        f"الجلسة النهاردة كانت {'خضرا' if c > 0 else 'حمرا' if c < 0 else 'مستقرة'}. المؤشر الرئيسي إيجي إكس 30 "
        f"{updown(c, False)} بنسبة {R.pw(c)} في المية وقفل عند {R.n(e['close'])} نقطة، "
        f"و{R.n(b['up'])} سهم ارتفعوا قصاد {R.n(b['down'])} سهم تراجعوا. يلا نشوف كل اللي حرك السوق النهاردة.",
        "hook", close=R.n(e["close"]), change=R.p(c), pts=R.n(abs(e["change_abs"])), raw_change=c,
        hist=[(h["date"], h["close"]) for h in (D.get("egx30_history") or [])],
        top_g=("TOP GAINER", D["gainers"][0]["name"], R.p(D["gainers"][0]["change"]), D["gainers"][0]["change"]) if D.get("gainers") else None,
        top_l=("TOP LOSER", D["losers"][0]["name"], R.p(D["losers"][0]["change"]), D["losers"][0]["change"]) if D.get("losers") else None,
        value=R.bn(D["value_traded"]),
        headline=f"{'GREEN' if c > 0 else 'RED' if c < 0 else 'FLAT'} SESSION · {R.n(b['up'])} UP · {R.n(b['down'])} DOWN",
        breadth=(b["up"], b["flat"], b["down"]), breadth_txt=(R.n(b["up"]), R.n(b["flat"]), R.n(b["down"])))

    # 2 EGX30 day + 30-day context
    hist = D.get("egx30_history") or []
    en2 = (f"Let's start with the main index. The EGX30 opened at {R.n(e['open'])} points. "
           f"During the session it reached a high of {R.n(e['high'])} and a low of {R.n(e['low'])}, "
           f"before closing at {R.n(e['close'])}, a move of {R.n(abs(e['change_abs']))} points.")
    ar2 = (f"نبدأ بالمؤشر الرئيسي. إيجي إكس 30 فتح عند {R.n(e['open'])} نقطة، "
           f"وخلال الجلسة وصل لأعلى مستوى {R.n(e['high'])} وأقل مستوى {R.n(e['low'])}، "
           f"وقفل عند {R.n(e['close'])}، بحركة {R.n(abs(e['change_abs']))} نقطة.")
    perf = [(k, e.get(k)) for k in ("Perf.W", "Perf.1M", "Perf.YTD") if e.get(k) is not None]
    if perf:
        lab_en = {"Perf.W": "over the past week", "Perf.1M": "over the past month", "Perf.YTD": "since the start of the year"}
        lab_ar = {"Perf.W": "على مدار الأسبوع", "Perf.1M": "على مدار الشهر", "Perf.YTD": "من أول السنة"}
        en2 += opt("b", " For context, the index is " + ", ".join(
            f"{'up' if v > 0 else 'down'} {R.pw(v)} percent {lab_en[k]}" for k, v in perf) + ".")
        ar2 += opt("b", " وللمقارنة، المؤشر " + "، و".join(
            f"{'طالع' if v > 0 else 'نازل'} {R.pw(v)} في المية {lab_ar[k]}" for k, v in perf) + ".")
    if e.get("price_52_week_high"):
        en2 += opt("a", f" Its 52-week high is {R.n(e['price_52_week_high'])} points.")
        ar2 += opt("a", f" وأعلى مستوى ليه في 52 أسبوع هو {R.n(e['price_52_week_high'])} نقطة.")
    R.raw("52")
    add("egx30", en2, ar2, "overview",
        hist=[(h["date"], h["close"]) for h in hist], open=R.n(e["open"]), high=R.n(e["high"]), low=R.n(e["low"]),
        close=R.n(e["close"]), change=R.p(c), raw_change=c,
        perf=[({"Perf.W": "1 week", "Perf.1M": "1 month", "Perf.YTD": "Year to date"}[k], R.p(v), v) for k, v in perf])

    # 3 Other indices + breadth + liquidity
    others = [(k, D["indices"][k]) for k in ("EGX70 EWI", "EGX100 EWI") if k in D["indices"]]
    en3 = "Now the wider market. " + " ".join(
        f"The {k.replace(' EWI', ' equal-weighted index')} {updown(v['change'], True)} {R.pw(v['change'])} percent to {R.n(v['close'])} points."
        for k, v in others)
    ar3 = "ننتقل للسوق الأوسع. " + " ".join(
        f"مؤشر {IDX_AR[k]} {updown(v['change'], False)} {R.pw(v['change'])} في المية لمستوى {R.n(v['close'])} نقطة."
        for k, v in others)
    en3 += (f" Market breadth: {R.n(b['up'])} stocks went up, {R.n(b['down'])} went down and {R.n(b['flat'])} were unchanged. "
            f"Total value traded across all stocks was about {R.bn(D['value_traded'])} billion pounds.")
    ar3 += (f" اتساع السوق: {R.n(b['up'])} سهم طلعوا، و{R.n(b['down'])} نزلوا، و{R.n(b['flat'])} ثابتين. "
            f"وإجمالي قيمة التداول على الأسهم حوالي {R.bn(D['value_traded'])} مليار جنيه.")
    if D.get("market_cap"):
        mc, mcc = D["market_cap"], D["market_cap_change"]
        en3 += opt("b", f" The total market value of listed stocks is around {R.tn(mc)} trillion pounds, "
                        f"{'gaining' if mcc > 0 else 'losing'} about {R.bn(abs(mcc))} billion today.")
        ar3 += opt("b", f" والقيمة السوقية للأسهم المقيدة حوالي {R.tn(mc)} تريليون جنيه، "
                        f"{'كسبت' if mcc > 0 else 'خسرت'} النهاردة حوالي {R.bn(abs(mcc))} مليار.")
    add("market", en3, ar3, "overview",
        cards=[(k, R.n(v["close"]), R.p(v["change"]), v["change"]) for k, v in [("EGX30", e)] + others],
        breadth=(b["up"], b["flat"], b["down"]), breadth_txt=(R.n(b["up"]), R.n(b["flat"]), R.n(b["down"])),
        value=R.bn(D["value_traded"]), mcap=R.tn(D["market_cap"]) if D.get("market_cap") else None,
        mcap_chg=(R.bn(abs(D["market_cap_change"])), D["market_cap_change"]) if D.get("market_cap") else None)

    # 4 Drivers (Egypt-only headlines)
    ne, na = pick_news(D.get("news_en"), D, 4), pick_news(D.get("news_ar"), D, 3)
    if ne or na:
        top_en, top_ar = ne[:4], na[:3]
        en4 = ("What moved the Egyptian market today? These are the Egypt-related headlines from the last 24 hours. "
               + opt("a", "Headlines show what was in the news, not proof of what caused the move. "))
        en4 += " ".join((opt("c", f" ¦{R.q(h['title'])}.") if i >= 2 else f"¦{R.q(h['title'])}.")
                        for i, h in enumerate(top_en))
        ar4 = ("إيه اللي حرك السوق المصري النهاردة؟ دي أهم العناوين الخاصة بمصر في آخر 24 ساعة. "
               + opt("a", "والعناوين بتوضح اللي اتنشر، مش دليل أكيد على سبب الحركة. "))
        ar4 += " ".join((opt("c", f" ¦{R.q(h['title'])}.") if i >= 2 else f"¦{R.q(h['title'])}.")
                        for i, h in enumerate(top_ar))
        R.raw("24")
        add("drivers", en4, ar4, "drivers", items=[(h["title"], h["source"]) for h in top_en],
            items_ar=[(h["title"], h["source"]) for h in top_ar])

    # 5/6 Gainers & losers
    mn = D.get("movers_news") or {}

    def _why(L, lang):
        """23 Dec 2026: the news part about the movers rarely fits in 5 minutes, so the first mover with a real headline
        in this language gets it here, right after the list"""
        for s in L[:3]:
            h = (mn.get(s["name"]) or {}).get(lang)
            if h and not has_banned(h["title"]) and news_ok(h["title"], D):
                return (f" In the news: {R.q(h['title'])}." if lang == "en" else f" وفي الأخبار: {R.q(h['title'])}.")
        return ""

    for key, title_en, title_ar, vkind in (("gainers", "top gainers", "أكتر الأسهم ارتفاعاً", "gainers"),
                                           ("losers", "biggest losers", "أكتر الأسهم تراجعاً", "losers")):
        L = D.get(key) or []
        if not L:
            continue
        lim = R.n(D["min_value_traded"] / 1e6)
        en5 = (f"Here are today's {title_en}, counting only stocks with at least {lim} million pounds traded. "
               + " ".join(opt("d" if i >= 3 else "", f"¦{sname(s, 'en')}, {updown(s['change'], True, 'up', 'down')} {R.pw(s['change'])} percent at {R.n(s['close'], 2)} pounds.")
                          for i, s in enumerate(L)) + _why(L, "en"))
        ar5 = (f"ودي {title_ar} النهاردة، من الأسهم اللي اتداول عليها {lim} مليون جنيه على الأقل. "
               + " ".join(opt("d" if i >= 3 else "", f"¦{sname(s, 'ar')}، {'طالع' if s['change'] > 0 else 'نازل'} {R.pw(s['change'])} في المية عند {R.n(s['close'], 2)} جنيه.")
                          for i, s in enumerate(L)) + _why(L, "ar"))
        add(vkind, en5, ar5, "movers",
            bars=[(s["name"], sname(s, "en", 3), R.n(s["close"], 2), R.p(s["change"]), s["change"]) for s in L])

    # 8 Most traded
    M = D.get("most_traded") or []
    if M:
        en8 = ("Where was the money? The most traded stocks by value were " + "".join(
            opt("c" if i >= 3 else "", ("; " if i else "") +
                f"¦{sname(s, 'en')} with {R.n(s['Value.Traded'] / 1e6)} million pounds, {updown(s['change'], True, 'up', 'down')} {R.pw(s['change'])} percent")
            for i, s in enumerate(M)) + ".")
        ar8 = ("الفلوس راحت فين؟ أكتر الأسهم تداولاً بالقيمة كانت " + "".join(
            opt("c" if i >= 3 else "", ("، و" if i else "") +
                f"¦{sname(s, 'ar')} بـ{R.n(s['Value.Traded'] / 1e6)} مليون جنيه و{'طالع' if s['change'] > 0 else 'نازل'} {R.pw(s['change'])} في المية")
            for i, s in enumerate(M)) + ".")
        add("most", en8, ar8, "liquidity",
            bars=[(s["name"], sname(s, "en", 3), R.n(s["Value.Traded"] / 1e6), R.p(s["change"]), s["change"], s["Value.Traded"]) for s in M])

    # 9 Sectors
    S = D.get("sectors") or []
    if len(S) >= 2:
        best, worst = S[:3], S[-3:][::-1]
        en9 = ("By sector, weighted by company size, the strongest were " + ", ".join(
            f"{x['sector']} at {R.p(x['change'])}" for x in best) + ". The weakest were " + ", ".join(
            f"{x['sector']} at {R.p(x['change'])}" for x in worst) + ".")
        ar9 = ("وعلى مستوى القطاعات، وبالوزن حسب حجم الشركات، الأقوى كان " + "، و".join(
            f"{SECTOR_AR.get(x['sector'], x['sector'])} {R.pw(x['change'])} في المية {'طالع' if x['change'] > 0 else 'نازل'}" for x in best)
            + ". والأضعف " + "، و".join(
            f"{SECTOR_AR.get(x['sector'], x['sector'])} {R.pw(x['change'])} في المية {'طالع' if x['change'] > 0 else 'نازل'}" for x in worst) + ".")
        en9 = en9.replace("+", "plus ").replace("−", "minus ").replace("%", " percent")
        add("sectors", en9, ar9, "liquidity",
            bars=[(x["sector"], R.p(x["change"]), x["change"]) for x in S[:12]])

    # 10 Heatmap
    hm = D.get("heatmap") or []
    if hm:
        big = sorted(hm[:10], key=lambda x: -abs(x["change"]))[:2]
        known = {s["name"]: s for k in ("gainers", "losers", "most_traded") for s in (D.get(k) or [])}
        en10 = ("Here is the whole market at a glance: the forty largest companies, sized by market value and coloured by today's move. "
                + opt("a", " ".join(f"Among the giants, {sname(known[x['name']], 'en') if x['name'] in known else R.q(x['name'])} moved {R.p(x['change'])}." for x in big)))
        ar10 = ("ودي خريطة السوق كله في نظرة واحدة: أكبر أربعين شركة، الحجم حسب القيمة السوقية واللون حسب حركة النهاردة. "
                + opt("a", " ".join(f"ومن الشركات الكبيرة، {sname(known.get(x['name']) or {'name': x['name'], 'name_ar': ar_name(x['name'], None)}, 'ar')} اتحرك {R.pw(x['change'])} في المية {'طالع' if x['change'] > 0 else 'نازل'}." for x in big)))
        en10 = en10.replace("+", "plus ").replace("−", "minus ").replace("%", " percent")
        add("heatmap", en10, ar10, "liquidity", cells=[(x["name"], x["cap"], R.p(x["change"]), x["change"]) for x in hm])

    # 11 EGP
    fx, cbe = D.get("fx") or {}, D.get("cbe") or {}
    if fx or cbe:
        en11, ar11, cards = ["Now the Egyptian pound."], ["ننتقل للجنيه المصري."], []
        for k, lab_en, lab_ar in (("USD", "US dollar", "الدولار"), ("EUR", "euro", "اليورو")):
            m = fx.get(k + "EGP")
            o = cbe.get(k)
            parts_en, parts_ar = [], []
            if o:
                parts_en.append(f"the Central Bank's official rate for the {lab_en} is between {R.n(o['buy'], 2)} and {R.n(o['sell'], 2)} pounds")
                parts_ar.append(f"سعر {lab_ar} الرسمي في البنك المركزي بين {R.n(o['buy'], 2)} و{R.n(o['sell'], 2)} جنيه")
            if m:
                parts_en.append(f"on the market feed the {lab_en} is at {R.n(m['close'], 2)} pounds, {updown(m['change'], True, 'up', 'down', 'flat')} {R.pw(m['change'])} percent on the day")
                parts_ar.append(f"وعلى بيانات السوق {lab_ar} عند {R.n(m['close'], 2)} جنيه، {'طالع' if m['change'] > 0 else 'نازل'} {R.pw(m['change'])} في المية في اليوم")
            if parts_en:
                cutm = "d" if o and m else ""       # the market rate is nearly the official one: optional
                en11.append(parts_en[0][0].upper() + parts_en[0][1:] + (opt(cutm, "; " + parts_en[1]) if len(parts_en) > 1 else "") + ".")
                ar11.append(parts_ar[0] + (opt(cutm, "، " + parts_ar[1]) if len(parts_ar) > 1 else "") + ".")
                cards.append((f"{k} / EGP", R.n(o["sell"], 2) if o else R.n(m["close"], 2),
                              "CBE official (sell)" if o else "Market rate",
                              R.p(m["change"]) if m else None, m["change"] if m else 0,
                              R.n(m["close"], 2) if (m and o) else None))
        add("fx", " ".join(en11), " ".join(ar11), "egp", cards=cards)

    # 12 Gold & silver
    g, mt = D.get("gold_local"), D.get("metals") or {}
    if g or mt:
        en12, ar12 = ["And gold and silver."], ["ونختم الأسعار بالدهب والفضة."]
        if g:
            en12.append(f"In Egypt, 21 karat gold is at {R.n(g['k21'])} pounds per gram and 24 karat at {R.n(g['k24'])}.")
            ar12.append(f"في مصر، جرام الدهب عيار 21 بـ{R.n(g['k21'])} جنيه، وعيار 24 بـ{R.n(g['k24'])} جنيه.")
            if g.get("silver999"):
                en12.append(f"Pure silver is about {R.n(g['silver999'], 2)} pounds per gram.")
                ar12.append(f"والفضة النقية حوالي {R.n(g['silver999'], 2)} جنيه للجرام.")
        for k, lab_en, lab_ar in (("gold", "gold", "الدهب"), ("silver", "silver", "الفضة")):
            m = mt.get(k)
            if m:
                en12.append(f"{'Globally, ' if k == 'gold' else 'And '}{lab_en} is at {R.n(m['close'], 2)} dollars an ounce, {updown(m['change'], True, 'up', 'down', 'flat')} {R.pw(m['change'])} percent.")
                ar12.append(f"{'وعالمياً، ' if k == 'gold' else 'و'}أونصة {lab_ar} بـ{R.n(m['close'], 2)} دولار، {'طالعة' if m['change'] > 0 else 'نازلة'} {R.pw(m['change'])} في المية.")
        add("gold", " ".join(en12), " ".join(ar12), "gold",
            local=(R.n(g["k21"]), R.n(g["k24"]), R.n(g["silver999"], 2) if g.get("silver999") else None, g["source"]) if g else None,
            glob=[(k.upper(), R.n(v["close"], 2), R.p(v["change"]), v["change"]) for k, v in mt.items()])

    # 13 Watch tomorrow
    U = (D.get("upcoming") or [])[:4]
    if U:
        def dd(iso, lang):
            x = dt.date.fromisoformat(iso)
            R.raw(str(x.day))
            return x.strftime("%A %-d %B") if lang == "en" else f"{AR_DAYS[x.weekday()]} {x.day} {AR_MONTHS[x.month - 1]}"
        en13 = "What to watch in the coming days, from the scheduled company calendar: " + "; ".join(
            f"¦{R.q(u['name']) or u['symbol']} has its {u['kind']} date on {dd(u['date'], 'en')}" for u in U) + "."
        ar13 = "إيه اللي نتابعه الأيام الجاية حسب جدول الشركات: " + "؛ ".join(
            f"¦{R.q(AR_NAME.get(u['symbol']) or (u['name_ar'] if not re.search('[A-Za-z]', u.get('name_ar') or 'x') else AR_FIX.get(u['symbol']) or u['symbol']))} عندها {'نتايج أعمال' if u['kind'] == 'earnings' else 'تاريخ استحقاق كوبون'} يوم {dd(u['date'], 'ar')}" for u in U) + "."
        add("watch", en13, ar13, "watch", items=[(u["symbol"], u["kind"], dd(u["date"], "en"), u.get("name")) for u in U])
    else:
        add("watch", "For the coming days, the company calendar shows no scheduled earnings or dividend dates for listed stocks in the next week.",
            "وللأيام الجاية، جدول الشركات مافيهوش مواعيد نتايج أعمال أو توزيعات مسجلة الأسبوع الجاي.", "watch", items=[])

    # 14 Outro (21 Dec 2026): short, and it names the video on the end slide ({NEXT} is filled in by make.daily_build)
    add("outro",
        rnd.choice(["That's the Egyptian market for today. ", "And that wraps up today's session. ", "That's all for today's EGX review. "]) +
        "Data from TradingView, the Central Bank of Egypt, Egyptian gold price sites and Google News. Not investment advice, and the voice is AI generated. "
        "Subscribe for a new review after every trading session, and watch {NEXT}, on screen now. The link is in the description.",
        rnd.choice(["ده كان ملخص البورصة المصرية النهاردة. ", "وكده خلصنا جلسة النهاردة. ", "ده كل اللي حصل في البورصة النهاردة. "]) +
        "البيانات من تريدنج فيو والبنك المركزي المصري ومواقع أسعار الدهب وجوجل نيوز. ده مش توصية استثمارية، والصوت معمول بالذكاء الاصطناعي. "
        "اشترك عشان توصلك مراجعة جديدة بعد كل جلسة، وشوف {NEXT}، على الشاشة دلوقتي. اللينك في الوصف.",
        "outro", close=R.n(e["close"]), change=R.p(c), raw_change=c)
    return sc, R


# one ending that works on YouTube Shorts, TikTok, Instagram and Facebook (no "subscribe", no button)
SHORT_CTA = {
    "en": "That's the short version. The full breakdown is on YouTube, on EGX Stocks Today.",
    "ar": "ده الملخص السريع، والتحليل الكامل على يوتيوب، على قناة البورصة المصرية اليوم.",
}

# ---------------------------------------------------------------- banned words (FRA: no investment advice)
BANNED_EN = re.compile(r"\b(buy|buying|sell|selling|you should|target price|price target|targets?)\b", re.I)
BANNED_AR = re.compile(r"(اشتري|اشترى|إشتري|تشتري|(?<!\w)(و|ف)?(ال|لل|ب)?بيع(ه|ها|وا)?(?!\w)|نصيحة استثمارية)")


JUNK_NEWS = re.compile(r"(سعر سهم|البورصة السلعية|سهم حق اكتتاب|\([A-Z]{3,5}\)|latest stock news|stock news and headlines|stock price|share price|stock quote|"
                       r"market cap\b|purchase info|stock overview|investment information|exchange rates?:|dividend (history|yield)|"
                       r"EGX:[A-Z]{3,}|\b[A-Z]{3,5}\.CA\b|\||historical (data|prices)|financial statements|technical analysis|"
                       r"\.\.\.|…|\([A-Z0-9 .]+\.CA\)|\(EGP - [A-Z]{3}\) Exchange Rate|أسعار الأسهم اليوم لحظة بلحظة)", re.I)
INDEX_WORDS = re.compile(r"(EGX\s?30|إيجي إكس ?30|EGX30|المؤشر الرئيسي)", re.I)
DOWN_WORDS = re.compile(r"\b(sheds?|falls?|fell|drops?|dropped|declines?|declined|loses|lost|slides?|slips?)\b|تراجع|يخسر|خسر|هبوط|انخفاض", re.I)
UP_WORDS = re.compile(r"\b(gains?|gained|rises?|rose|climbs?|jumps?|rallies|rallied|exceeds?|surges?)\b|ارتفاع|يرتفع|صعود|يربح|ربح", re.I)


# 23 Dec 2026: the review is about the close, so headlines about the open or the middle of the session are out of date
MIDDAY = re.compile(r"(المستهل|مستهل|بداية (ال)?تعاملات|بداية (ال)?جلسة|منتصف (ال)?تعاملات|منتصف (ال)?جلسة|في ساعتين|أول ساعة|"
                    r"\b(early trading|at the open|opens? (higher|lower|up|down)|mid-?(day|session))\b)", re.I)
MARKET_NEWS = re.compile(r"(EGX|Egyptian Exchange|stock|shares?\b|bourse|\bIPO\b|\bFRA\b|listing|market-mak|short sell|البورصة|بورصة|أسهم|سهم|"
                         r"الرقابة المالية|اكتتاب|طرح)", re.I)
MONEY_NEWS = re.compile(r"(central bank|\bCBE\b|interest rate|inflation|\bIMF\b|pound|econom|invest|البنك المركزي|الفائدة|التضخم|"
                        r"صندوق النقد|الجنيه|اقتصاد|استثمار)", re.I)


# "the market closed up today": the review already says it, so at most one of these, after the real stories
RECAP = re.compile(r"تراجعات البورصة|مع (هبوط|صعود)|(البورصة|بورصة|المؤشرات|EGX).*(ختام|تختتم|نهاية|تربح|ربح|تخسر|خسر|مكاسب|تصعد|صعود|تهبط|هبوط|ترتفع|تتراجع|خضراء|حمراء|"
                   r"\b(closes?|ends?|gains?|rises?|falls?|drops?|edges?)\b)|(ختام|نهاية|صعود جماعي|هبوط جماعي).*(البورصة|بورصة)", re.I)


def pick_news(items, D, n, recaps=1):
    """the day's headlines for the review: market news first, then the economy, never two about the same story"""
    ok = [h for h in items or [] if not has_banned(h["title"]) and news_ok(h["title"], D) and not MIDDAY.search(h["title"])]
    rank = lambda h: 1 if RECAP.search(h["title"]) else 0 if MARKET_NEWS.search(h["title"]) else 2 if MONEY_NEWS.search(h["title"]) else 3
    out, seen, recap = [], [], recaps == 0
    for h in sorted(ok, key=rank):               # sorted() keeps the feed's order inside each group
        if rank(h) == 3 or (rank(h) == 1 and recap):
            continue
        words = {re.sub(r"^(وال|بال|لل|ال|و|ب|ل)", "", w) for w in re.findall(r"\w{4,}", h["title"].lower())} - {
            "egypt", "egyptian", "exchange", "بورصة", "مصرية", "مصر", "2026", "2027"}
        if any(len(words & s) >= 2 for s in seen):
            continue
        seen.append(words)
        out.append(h)
        recap = recap or rank(h) == 1
    return out[:n]


def news_ok(title, D):
    """keep only real headlines that fit today: no page titles ("... latest stock news"), and no index headline
    from another day (a different EGX30 level, or the opposite direction to today's move)"""
    if JUNK_NEWS.search(title) or MIDDAY.search(title):
        return False
    if INDEX_WORDS.search(title):
        e = D["indices"]["EGX30"]
        if D.get("mode") == "weekly":       # an index headline belongs to one day of the week, not to the week
            return False
        for m in re.findall(r"\d{2},?\d{3}(?:\.\d+)?", title):
            v = float(m.replace(",", ""))
            if 10000 <= v <= 200000 and abs(v - e["close"]) / e["close"] > 0.005 \
                    and not (title.lower().count("exceed") or "يتخطى" in title or "يتجاوز" in title):
                return False
        if (e["change"] > 0.3 and DOWN_WORDS.search(title) and not UP_WORDS.search(title)) or \
                (e["change"] < -0.3 and UP_WORDS.search(title) and not DOWN_WORDS.search(title)):
            return False
    return True


def has_banned(text):
    return bool(BANNED_EN.search(text) or BANNED_AR.search(text))


def banned_hits(texts):
    """words the pipeline must never say; the video is stopped if any appear"""
    out = []
    for t in texts:
        for rx in (BANNED_EN, BANNED_AR):
            for m in rx.finditer(t):
                out.append((m.group(0), t[max(0, m.start() - 40): m.end() + 30]))
    return out
