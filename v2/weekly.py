"""Saturday weekly review (8-12 min): the week that ended at Thursday's close, in English and Arabic.

Same rules as the daily script: every number goes through the Reg registry so the checker can prove it comes
from data.json; sections with missing data are dropped; no buy/sell wording. Scene kinds reuse the daily
graphics, with "this week" titles (vis title/sub) and anim.RELABEL for small labels.
"""
import datetime as dt

import script
from script import Reg, sname, updown, opt, IDX_AR, AR_MONTHS, AR_DAYS, SECTOR_AR, has_banned

# small on-screen labels that say "today" in the daily graphics
RELABEL = {
    "DAILY MARKET REVIEW": "WEEKLY MARKET REVIEW",
    "EGX30 · CLOSE": "EGX30 · THIS WEEK",
    "EGX30 · LAST 30 SESSIONS": "EGX30 · LAST 30 SESSIONS",
    "TOP GAINER": "TOP GAINER (WEEK)",
    "TOP LOSER": "TOP LOSER (WEEK)",
    "VALUE TRADED": "VALUE TRADED (THU)",
    "EGX30 TODAY": "EGX30 THIS WEEK",
    "EGX30 CLOSED AT": "EGX30 THIS WEEK",
    "OPEN": "LAST WEEK'S CLOSE",
    "HIGH": "HIGHEST CLOSE",
    "LOW": "LOWEST CLOSE",
}
RELABEL_SUB = [(" on the day", " this week"), (" bn today", " bn this week"), ("today's move", "this week's move"),
               ("In today's", "In this week's"), (" traded today", " traded on {DAY}"),
               ("Where the money went today", "Value traded on {DAY}")]


def relabel(D):
    """the small labels with the week's real last session (a Thursday can be a public holiday)"""
    day = dt.date.fromisoformat(D["session_date"]).strftime("%A")
    return ({k: v.replace("(THU)", f"({day[:3].upper()})") for k, v in RELABEL.items()},
            [(a, b.replace("{DAY}", day)) for a, b in RELABEL_SUB])


def dshort(iso, lang):
    d = dt.date.fromisoformat(iso)
    return d.strftime("%a %-d %b") if lang == "en" else f"{AR_DAYS[d.weekday()]} {d.day} {AR_MONTHS[d.month - 1]}"


def build(D):
    import random
    rnd = random.Random(D["review_date"])
    R = Reg()
    script._REG = R
    for y in ("2026", "2027", "30", "5", "7"):
        R.raw(y)
    sc = []

    def add(kind, en, ar, segment, **vis):
        sc.append({"kind": kind, "segment": segment, "en": en, "ar": ar, "vis": vis})

    e = D["indices"]["EGX30"]
    w = e["Perf.W"]
    b = D["breadth"]
    ws, we = dt.date.fromisoformat(D["week_start"]), dt.date.fromisoformat(D["session_date"])
    for x in (ws.day, we.day, ws.year):
        R.raw(str(x))
    span_en = f"{ws.strftime('%A %-d %B')} to {we.strftime('%A %-d %B')}"
    span_ar = f"من {AR_DAYS[ws.weekday()]} {ws.day} {AR_MONTHS[ws.month - 1]} لحد {AR_DAYS[we.weekday()]} {we.day} {AR_MONTHS[we.month - 1]}"
    tone = "green" if w > 0 else "red" if w < 0 else "flat"

    # 1 Hook
    g0 = (D.get("gainers") or [None])[0]
    l0 = (D.get("losers") or [None])[0]
    add("hook",
        rnd.choice(["Welcome to the EGX Stocks Today weekly review. ",
                    "This is EGX Stocks Today, and this is your weekly review of the Egyptian Exchange. "])
        + f"We're covering the trading week from {span_en}. It was a {tone} week: the EGX30 {updown(w, True)} "
          f"{R.pw(w)} percent to close {we:%A} at {R.n(e['close'])} points, and {R.n(b['up'])} stocks ended the week higher "
          f"while {R.n(b['down'])} ended lower. In this review: the index day by day, the week's biggest news, the top gainers "
          f"and losers, sectors, the biggest companies, the Egyptian pound, gold, and next week's calendar.",
        "أهلاً بيكم، النهارده في البورصة المصرية اليوم، ودي المراجعة الأسبوعية. "
        f"هنتكلم عن أسبوع التداول {span_ar}. الأسبوع كان {'أخضر' if w > 0 else 'أحمر' if w < 0 else 'مستقر'}: "
        f"إيجي إكس 30 {updown(w, False)} {R.pw(w)} في المية وقفل يوم {AR_DAYS[we.weekday()]} عند {R.n(e['close'])} نقطة، "
        f"و{R.n(b['up'])} سهم خلصوا الأسبوع طالعين قصاد {R.n(b['down'])} سهم نازلين. في المراجعة دي: المؤشر يوم بيوم، أهم أخبار الأسبوع، "
        f"أكتر الأسهم ارتفاعاً وتراجعاً، القطاعات، أكبر الشركات، الجنيه، الدهب، وأجندة الأسبوع الجاي.",
        "hook", close=R.n(e["close"]), change=R.p(w), pts=R.n(abs(e["close"] - e["close"] / (1 + w / 100))), raw_change=w,
        hist=[(h["date"], h["close"]) for h in (D.get("egx30_history") or [])],
        top_g=("TOP GAINER", g0["name"], R.p(g0["change"]), g0["change"]) if g0 else None,
        top_l=("TOP LOSER", l0["name"], R.p(l0["change"]), l0["change"]) if l0 else None,
        value=R.bn(D["value_traded"]),
        headline=f"{'GREEN' if w > 0 else 'RED' if w < 0 else 'FLAT'} WEEK · {R.n(b['up'])} UP · {R.n(b['down'])} DOWN",
        breadth=(b["up"], b["flat"], b["down"]), breadth_txt=(R.n(b["up"]), R.n(b["flat"]), R.n(b["down"])))

    # 2 EGX30 week + context
    hist = D.get("egx30_history") or []
    pts = e["close"] - e["close"] / (1 + w / 100)
    en2 = (f"Let's start with the main index. Over the week the EGX30 {updown(w, True, 'gained', 'lost', 'was flat')} about "
           f"{R.n(abs(pts))} points, or {R.pw(w)} percent, to finish at {R.n(e['close'])}.")
    ar2 = (f"نبدأ بالمؤشر الرئيسي. على مدار الأسبوع إيجي إكس 30 {'كسب' if w > 0 else 'خسر' if w < 0 else 'استقر عند'} حوالي "
           f"{R.n(abs(pts))} نقطة، يعني {R.pw(w)} في المية، وقفل عند {R.n(e['close'])}.")
    perf = [(k, e.get(k)) for k in ("Perf.1M", "Perf.YTD") if e.get(k) is not None]
    if perf:
        lab_en = {"Perf.1M": "over the past month", "Perf.YTD": "since the start of the year"}
        lab_ar = {"Perf.1M": "على مدار الشهر", "Perf.YTD": "من أول السنة"}
        en2 += " For the bigger picture, the index is " + ", and ".join(
            f"{'up' if v > 0 else 'down'} {R.pw(v)} percent {lab_en[k]}" for k, v in perf) + "."
        ar2 += " وعلى المدى الأطول، المؤشر " + "، و".join(
            f"{'طالع' if v > 0 else 'نازل'} {R.pw(v)} في المية {lab_ar[k]}" for k, v in perf) + "."
    if e.get("price_52_week_high"):
        gap = (e["close"] / e["price_52_week_high"] - 1) * 100
        R.raw("52")
        en2 += opt("b", f" Its 52-week high is {R.n(e['price_52_week_high'])} points, so it closed {R.pw(gap)} percent below that peak.")
        ar2 += opt("b", f" وأعلى مستوى ليه في 52 أسبوع {R.n(e['price_52_week_high'])} نقطة، يعني قفل أقل منه بـ{R.pw(gap)} في المية.")
    wk = [r["close"] for r in hist if D["week_start"] <= r["date"] <= D["session_date"]] or [e["close"]]
    prev = [r["close"] for r in hist if r["date"] < D["week_start"]]
    add("egx30", en2, ar2, "overview",
        hist=[(h["date"], h["close"]) for h in hist],
        open=R.n(prev[-1] if prev else e["close"] / (1 + w / 100)), high=R.n(max(wk)), low=R.n(min(wk)),
        close=R.n(e["close"]), change=R.p(w), raw_change=w,
        perf=[("1 week", R.p(w), w)] + [({"Perf.1M": "1 month", "Perf.YTD": "Year to date"}[k], R.p(v), v) for k, v in perf])

    # 3 Day by day (from the stored daily closes)
    closes = [r for r in hist if r.get("close")]
    days = [r for r in closes if D["week_start"] <= r["date"] <= D["session_date"]]
    if len(days) >= 2:
        rows, en3, ar3 = [], [], []
        for r in days:
            i = closes.index(r)
            if i == 0:
                continue
            ch = (r["close"] / closes[i - 1]["close"] - 1) * 100
            rows.append((r, ch))
        best = max(rows, key=lambda x: x[1])
        worst = min(rows, key=lambda x: x[1])
        for r, ch in rows:
            en3.append(opt("c" if (r, ch) not in (best, worst) else "",
                           f"¦On {dshort(r['date'], 'en')} it {updown(ch, True)} {R.pw(ch)} percent to {R.n(r['close'])}."))
            ar3.append(opt("c" if (r, ch) not in (best, worst) else "",
                           f"¦يوم {dshort(r['date'], 'ar')} {updown(ch, False)} {R.pw(ch)} في المية لـ{R.n(r['close'])}."))
            R.raw(str(dt.date.fromisoformat(r["date"]).day))
        en = ("Here's how the week played out, day by day. " + " ".join(en3)
              + f" The best day was {dshort(best[0]['date'], 'en')} and the worst was {dshort(worst[0]['date'], 'en')}.")
        ar = ("ودي حركة الأسبوع يوم بيوم. " + " ".join(ar3)
              + f" أحسن يوم كان {dshort(best[0]['date'], 'ar')} وأصعب يوم كان {dshort(worst[0]['date'], 'ar')}.")
        add("days", en, ar, "overview", title="EGX30 DAY BY DAY", sub="Daily change and close, this week",
            bars=[(f"{dshort(r['date'], 'en')} · {R.n(r['close'])}", R.p(ch), ch) for r, ch in rows])

    # 4 Wider market
    others = [(k, D["indices"][k]) for k in ("EGX70 EWI", "EGX100 EWI") if k in D["indices"] and D["indices"][k].get("Perf.W") is not None]
    en4 = "Now the wider market this week. " + " ".join(
        f"The {k.replace(' EWI', ' equal-weighted index')} {updown(v['Perf.W'], True)} {R.pw(v['Perf.W'])} percent to {R.n(v['close'])} points."
        for k, v in others)
    ar4 = "ننتقل للسوق الأوسع الأسبوع ده. " + " ".join(
        f"مؤشر {IDX_AR[k]} {updown(v['Perf.W'], False)} {R.pw(v['Perf.W'])} في المية لمستوى {R.n(v['close'])} نقطة."
        for k, v in others)
    en4 += f" Across all stocks, {R.n(b['up'])} ended the week up, {R.n(b['down'])} down and {R.n(b['flat'])} unchanged."
    ar4 += f" وعلى مستوى كل الأسهم، {R.n(b['up'])} سهم خلصوا الأسبوع طالعين، و{R.n(b['down'])} نازلين، و{R.n(b['flat'])} ثابتين."
    if D.get("market_cap"):
        mc, mcc = D["market_cap"], D["market_cap_change"]
        en4 += (f" The total market value of listed stocks is around {R.tn(mc)} trillion pounds, "
                f"{'gaining' if mcc > 0 else 'losing'} about {R.bn(abs(mcc))} billion over the week.")
        ar4 += (f" والقيمة السوقية للأسهم المقيدة حوالي {R.tn(mc)} تريليون جنيه، "
                f"{'كسبت' if mcc > 0 else 'خسرت'} حوالي {R.bn(abs(mcc))} مليار على مدار الأسبوع.")
    add("market", en4, ar4, "overview",
        cards=[(k, R.n(v["close"]), R.p(v["Perf.W"]), v["Perf.W"]) for k, v in [("EGX30", e)] + others],
        breadth=(b["up"], b["flat"], b["down"]), breadth_txt=(R.n(b["up"]), R.n(b["flat"]), R.n(b["down"])),
        value=R.bn(D["value_traded"]), mcap=R.tn(D["market_cap"]) if D.get("market_cap") else None,
        mcap_chg=(R.bn(abs(D["market_cap_change"])), D["market_cap_change"]) if D.get("market_cap") else None)

    # 5 Biggest news of the week
    # 23 Dec 2026: the same filters as the daily review (web page titles, repeats, mid-session news), and no headline about
    # how one day of the week closed
    ne = script.pick_news(D.get("news_en"), D, 5, recaps=0)
    na = script.pick_news(D.get("news_ar"), D, 4, recaps=0)
    if ne or na:
        top_en, top_ar = ne[:5], na[:4]
        en5 = ("These were the biggest Egypt-related market headlines of the week. "
               + opt("a", "Headlines show what was in the news, not proof of what caused a move. ")
               + " ".join((opt("c", f" ¦{R.q(h['title'])}.") if i >= 3 else f"¦{R.q(h['title'])}.") for i, h in enumerate(top_en)))
        ar5 = ("ودي أهم عناوين الأسبوع الخاصة بالسوق المصري. "
               + opt("a", "والعناوين بتوضح اللي اتنشر، مش دليل أكيد على سبب الحركة. ")
               + " ".join((opt("c", f" ¦{R.q(h['title'])}.") if i >= 2 else f"¦{R.q(h['title'])}.") for i, h in enumerate(top_ar)))
        add("drivers", en5, ar5, "drivers", items=[(h["title"], h["source"]) for h in top_en],
            items_ar=[(h["title"], h["source"]) for h in top_ar],
            title="THE WEEK'S BIGGEST NEWS", sub="Egypt-related headlines from the last 7 days. News is context, not proof of cause.")

    # 6/7 Gainers & losers of the week
    lim = R.n(D["min_value_traded"] / 1e6)
    for key, en_t, ar_t, title in (("gainers", "top gainers", "أكتر الأسهم ارتفاعاً", "TOP 5 GAINERS OF THE WEEK"),
                                   ("losers", "biggest losers", "أكتر الأسهم تراجعاً", "TOP 5 LOSERS OF THE WEEK")):
        Lst = D.get(key) or []
        if not Lst:
            continue
        en = (f"Here are the week's {en_t}, among stocks with at least {lim} million pounds traded on {we:%A}. "
              + " ".join(f"¦{sname(s, 'en')}, {updown(s['change'], True, 'up', 'down')} {R.pw(s['change'])} percent on the week, "
                         f"from about {R.n(s['close'] / (1 + s['change'] / 100), 2)} to {R.n(s['close'], 2)} pounds."
                         for s in Lst))
        ar = (f"ودي {ar_t} الأسبوع ده، من الأسهم اللي اتداول عليها {lim} مليون جنيه على الأقل يوم {AR_DAYS[we.weekday()]}. "
              + " ".join(f"¦{sname(s, 'ar')}، {'طالع' if s['change'] > 0 else 'نازل'} {R.pw(s['change'])} في المية على الأسبوع، "
                         f"من حوالي {R.n(s['close'] / (1 + s['change'] / 100), 2)} لـ{R.n(s['close'], 2)} جنيه."
                         for s in Lst))
        add(key, en, ar, "movers", title=title, sub=f"Weekly change · stocks with at least EGP {lim}M traded on {we:%A}",
            bars=[(s["name"], sname(s, "en", 3), R.n(s["close"], 2), R.p(s["change"]), s["change"]) for s in Lst])

    # 8 Movers in the news this week
    mn = D.get("movers_news") or {}

    def _ok(h):
        return h and not has_banned(h["title"]) and script.news_ok(h["title"], D)
    picks = [s for s in (D.get("gainers") or [])[:3] + (D.get("losers") or [])[:3]
             if _ok((mn.get(s["name"]) or {}).get("en")) or _ok((mn.get(s["name"]) or {}).get("ar"))][:4]
    if picks:
        en8, ar8, items = ["Some of the week's biggest movers were in the news."], ["وفيه أسهم من اللي اتحركت جامد الأسبوع ده كانت في الأخبار."], []
        for s in picks:
            h = mn.get(s["name"]) or {}
            he = h.get("en") if _ok(h.get("en")) else None
            ha = h.get("ar") if _ok(h.get("ar")) else None
            en8.append(f"¦{sname(s, 'en')}: {R.q(he['title'])}." if he else f"¦{sname(s, 'en')} was in this week's Arabic-language business news.")
            ar8.append(f"¦{sname(s, 'ar')}: {R.q(ha['title'])}." if ha else f"¦{sname(s, 'ar')} كان في أخبار البيزنس الإنجليزي الأسبوع ده.")
            items.append((s["name"], sname(s, "en", 3), R.p(s["change"]), s["change"], (he["title"], he["source"]) if he else None))
        add("why", " ".join(en8), " ".join(ar8), "movers", items=items,
            title="THE WEEK'S MOVERS IN THE NEWS", sub="News from the last 7 days that names the company")

    # 9 Sectors of the week
    S = D.get("sectors") or []
    if len(S) >= 2:
        best, worst = S[:3], S[-3:][::-1]
        mid = S[3:-3]
        en9 = ("By sector, weighted by company size, the week's strongest were " + ", ".join(
            f"{x['sector']} at {R.p(x['change'])}" for x in best) + ". The weakest were " + ", ".join(
            f"{x['sector']} at {R.p(x['change'])}" for x in worst) + "."
            + opt("b", (" In between, " + ", ".join(f"{x['sector']} at {R.p(x['change'])}" for x in mid) + ".") if mid else ""))
        ar9 = ("وعلى مستوى القطاعات الأسبوع ده، وبالوزن حسب حجم الشركات، الأقوى كان " + "، و".join(
            f"{SECTOR_AR.get(x['sector'], x['sector'])} {R.pw(x['change'])} في المية {'طالع' if x['change'] > 0 else 'نازل'}" for x in best)
            + ". والأضعف " + "، و".join(
            f"{SECTOR_AR.get(x['sector'], x['sector'])} {R.pw(x['change'])} في المية {'طالع' if x['change'] > 0 else 'نازل'}" for x in worst) + "."
            + opt("b", (" وفي النص، " + "، و".join(
                f"{SECTOR_AR.get(x['sector'], x['sector'])} {R.pw(x['change'])} في المية {'طالع' if x['change'] > 0 else 'نازل'}" for x in mid) + ".") if mid else ""))
        en9 = en9.replace("+", "plus ").replace("−", "minus ").replace("%", " percent")
        add("sectors", en9, ar9, "liquidity", title="SECTORS THIS WEEK", sub="Weekly change, weighted by market cap · TradingView sectors",
            bars=[(x["sector"], R.p(x["change"]), x["change"]) for x in S[:12]])

    # 10 Heatmap of the week
    hm = D.get("heatmap") or []
    if hm:
        add("heatmap",
            "Here is the whole market for the week: the forty largest companies, sized by market value and coloured by their weekly move.",
            "ودي خريطة السوق للأسبوع كله: أكبر أربعين شركة، الحجم حسب القيمة السوقية واللون حسب حركة الأسبوع.",
            "liquidity", title="THE WEEK'S HEATMAP", sub="40 largest companies · size = market value · colour = this week's move",
            cells=[(x["name"], x["cap"], R.p(x["change"]), x["change"]) for x in hm])

    # 10b The biggest companies this week
    G = [x for x in (D.get("giants") or []) if x.get("change") is not None][:8]
    if len(G) >= 4:
        en = ("Now the market's biggest companies, the ones that move the index most. "
              + " ".join(opt("c" if i >= 5 else "", f"¦{sname(x, 'en')} {updown(x['change'], True)} {R.pw(x['change'])} percent to {R.n(x['close'], 2)} pounds.")
                         for i, x in enumerate(G)))
        ar = ("ودلوقتي أكبر الشركات في السوق، اللي بتحرك المؤشر أكتر. "
              + " ".join(opt("c" if i >= 5 else "", f"¦{sname(x, 'ar')} {updown(x['change'], False)} {R.pw(x['change'])} في المية لـ{R.n(x['close'], 2)} جنيه.")
                         for i, x in enumerate(G)))
        add("most", en, ar, "liquidity", title="THE BIGGEST COMPANIES THIS WEEK", sub="8 largest by market value · weekly change", unit="bn",
            bars=[(x["name"], sname(x, "en", 3), R.n(x["market_cap_basic"] / 1e9), R.p(x["change"]), x["change"], x["market_cap_basic"]) for x in G])

    # 11 EGP this week
    fx, cbe = D.get("fx") or {}, D.get("cbe") or {}
    if fx or cbe:
        en11, ar11, cards = ["Now the Egyptian pound this week."], ["ننتقل للجنيه المصري الأسبوع ده."], []
        for k, lab_en, lab_ar in (("USD", "US dollar", "الدولار"), ("EUR", "euro", "اليورو")):
            m, o = fx.get(k + "EGP"), cbe.get(k)
            wk = m.get("perf_w") if m else None
            if o:
                en11.append(f"The Central Bank's official rate for the {lab_en} is between {R.n(o['buy'], 2)} and {R.n(o['sell'], 2)} pounds.")
                ar11.append(f"سعر {lab_ar} الرسمي في البنك المركزي بين {R.n(o['buy'], 2)} و{R.n(o['sell'], 2)} جنيه.")
            if m and wk is not None:
                en11.append(f"On the market feed the {lab_en} is at {R.n(m['close'], 2)} pounds, {updown(wk, True, 'up', 'down', 'flat')} {R.pw(wk)} percent over the week.")
                ar11.append(f"وعلى بيانات السوق {lab_ar} عند {R.n(m['close'], 2)} جنيه، {'طالع' if wk > 0 else 'نازل'} {R.pw(wk)} في المية على مدار الأسبوع.")
            if o or m:
                cards.append((f"{k} / EGP", R.n(o["sell"], 2) if o else R.n(m["close"], 2),
                              "CBE official (sell)" if o else "Market rate",
                              R.p(wk) if wk is not None else None, wk or 0, R.n(m["close"], 2) if (m and o) else None))
        add("fx", " ".join(en11), " ".join(ar11), "egp", cards=cards, title="THE EGYPTIAN POUND THIS WEEK")

    # 12 Gold & silver this week
    g, mt = D.get("gold_local"), D.get("metals") or {}
    if g or mt:
        en12, ar12 = ["And gold and silver."], ["ونختم الأسعار بالدهب والفضة."]
        if g:
            en12.append(f"In Egypt, 21 karat gold is at {R.n(g['k21'])} pounds per gram and 24 karat at {R.n(g['k24'])}.")
            ar12.append(f"في مصر، جرام الدهب عيار 21 بـ{R.n(g['k21'])} جنيه، وعيار 24 بـ{R.n(g['k24'])} جنيه.")
            if g.get("silver999"):
                en12.append(f"Pure silver is about {R.n(g['silver999'], 2)} pounds per gram.")
                ar12.append(f"والفضة النقية حوالي {R.n(g['silver999'], 2)} جنيه للجرام.")
        glob = []
        for k, lab_en, lab_ar in (("gold", "gold", "الدهب"), ("silver", "silver", "الفضة")):
            m = mt.get(k)
            if m and m.get("perf_w") is not None:
                pw = m["perf_w"]
                en12.append(f"{'Globally, ' if k == 'gold' else 'And '}{lab_en} is at {R.n(m['close'], 2)} dollars an ounce, {updown(pw, True, 'up', 'down', 'flat')} {R.pw(pw)} percent this week.")
                ar12.append(f"{'وعالمياً، ' if k == 'gold' else 'و'}أونصة {lab_ar} بـ{R.n(m['close'], 2)} دولار، {'طالعة' if pw > 0 else 'نازلة'} {R.pw(pw)} في المية الأسبوع ده.")
                glob.append((k.upper(), R.n(m["close"], 2), R.p(pw), pw))
        add("gold", " ".join(en12), " ".join(ar12), "gold", title="GOLD & SILVER THIS WEEK",
            local=(R.n(g["k21"]), R.n(g["k24"]), R.n(g["silver999"], 2) if g.get("silver999") else None, g["source"]) if g else None,
            glob=glob)

    # 13 Next week's calendar
    U = (D.get("upcoming") or [])[:5]

    def dd(iso, lang):
        x = dt.date.fromisoformat(iso)
        R.raw(str(x.day))
        return x.strftime("%A %-d %B") if lang == "en" else f"{AR_DAYS[x.weekday()]} {x.day} {AR_MONTHS[x.month - 1]}"
    if U:
        en13 = "Now next week's calendar, from the scheduled company dates: " + "; ".join(
            f"¦{R.q(u['name']) or u['symbol']} has its {u['kind']} date on {dd(u['date'], 'en')}" for u in U) + "."
        ar13 = "ودي أجندة الأسبوع الجاي حسب جدول الشركات: " + "؛ ".join(
            f"¦{R.q(u['name_ar']) or u['symbol']} عندها {'نتايج أعمال' if u['kind'] == 'earnings' else 'تاريخ استحقاق كوبون'} يوم {dd(u['date'], 'ar')}" for u in U) + "."
        add("watch", en13, ar13, "watch", title="NEXT WEEK'S CALENDAR", sub="Scheduled dates from the company calendar (TradingView)",
            items=[(u["symbol"], u["kind"], dd(u["date"], "en"), u.get("name")) for u in U])
    else:
        add("watch", "For next week, the company calendar shows no scheduled earnings or dividend dates for listed stocks.",
            "وللأسبوع الجاي، جدول الشركات مافيهوش مواعيد نتايج أعمال أو توزيعات مسجلة.", "watch",
            title="NEXT WEEK'S CALENDAR", items=[])

    # 14 Outro, with the week in one breath
    S = D.get("sectors") or []
    recap_en = f"To sum up the week: the EGX30 {updown(w, True)} {R.pw(w)} percent"
    recap_ar = f"وباختصار الأسبوع: إيجي إكس 30 {updown(w, False)} {R.pw(w)} في المية"
    if g0:
        recap_en += f", the top gainer was {sname(g0, 'en')} at {R.p(g0['change'])}"
        recap_ar += f"، وأكتر سهم ارتفع {sname(g0, 'ar')} بـ{R.pw(g0['change'])} في المية"
    if l0:
        recap_en += f", the biggest loser was {sname(l0, 'en')} at {R.p(l0['change'])}"
        recap_ar += f"، وأكتر سهم تراجع {sname(l0, 'ar')} بـ{R.pw(l0['change'])} في المية"
    if S:
        recap_en += f", and the strongest sector was {S[0]['sector']}"
        recap_ar += f"، وأقوى قطاع كان {SECTOR_AR.get(S[0]['sector'], S[0]['sector'])}"
    recap_en = recap_en.replace("+", "plus ").replace("−", "minus ").replace("%", " percent") + ". "
    recap_ar += ". "
    add("outro",
        recap_en + "That's the week on the Egyptian Exchange. All the numbers in this video come from TradingView, the Central Bank of Egypt "
        "and Egyptian gold price sites, and the headlines from Google News. This video shows data only and is not investment advice, "
        "and the voice is AI generated. Subscribe to EGX Stocks Today for a review after every trading session, and a weekly review every Saturday.",
        recap_ar + "ده كان ملخص الأسبوع في البورصة المصرية. كل الأرقام في الفيديو ده من تريدنج فيو والبنك المركزي المصري ومواقع أسعار الدهب في مصر، "
        "والأخبار من جوجل نيوز. الفيديو ده بيعرض بيانات بس ومش توصية استثمارية، والصوت معمول بالذكاء الاصطناعي. "
        "اشترك في البورصة المصرية اليوم عشان توصلك مراجعة بعد كل جلسة، ومراجعة أسبوعية كل يوم سبت.",
        "outro", close=R.n(e["close"]), change=R.p(w), raw_change=w)
    return sc, R
