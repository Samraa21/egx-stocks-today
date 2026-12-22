"""The extra daily series (Mr Samra, 2 Dec 2026): one more YouTube video every day (two on Saturday),
English + Arabic, with 4 Shorts per language. Same brand and colours, its own layout and animation (anim_x.py).

  Stock spotlight    one big EGX company, facts only
  Finance explained  one money idea, with a real EGX example
  EGX vs the world   EGX30 against world markets, gold, oil, bitcoin and the dollar
  Quiz               questions built from the latest real data, countdown, then the answer

Rules as everywhere: every number goes through the Reg registry (checked against data), no buy/sell wording,
data only, not investment advice.
"""
import datetime as dt
import json
from pathlib import Path

import script
from script import Reg, sname, updown, IDX_AR, SECTOR_AR, AR_DAYS, AR_MONTHS

SERIES = {
    "spotlight": {"en": "STOCK SPOTLIGHT", "ar": "سهم تحت المجهر", "accent": (45, 212, 191)},
    "explained": {"en": "FINANCE EXPLAINED", "ar": "الفلوس ببساطة", "accent": (250, 204, 21)},
    "world": {"en": "EGX VS THE WORLD", "ar": "البورصة المصرية والعالم", "accent": (96, 165, 250)},
    "quiz": {"en": "EGX QUIZ", "ar": "مسابقة البورصة", "accent": (244, 114, 182)},
}
# Cairo weekday (Mon=0) -> series; Saturday makes two
# Quiz removed by Mr Samra (2 Dec 2026); its code stays but is never scheduled.
SCHEDULE = {6: ["spotlight"], 0: ["explained"], 1: ["spotlight"], 2: ["explained"], 3: ["spotlight"], 4: ["world"],
            5: ["explained", "spotlight"]}

SPOT_COLS = ["name", "description", "close", "change", "Perf.W", "Perf.1M", "Perf.YTD", "Perf.Y",
             "price_52_week_high", "price_52_week_low", "market_cap_basic", "sector", "Value.Traded",
             "earnings_release_next_date", "dividend_ex_date_upcoming"]
OPT_COLS = ["price_earnings_ttm", "dividends_yield_current"]
WORLD = [("america", "SP:SPX", "S&P 500", "إس آند بي 500"), ("america", "NASDAQ:IXIC", "Nasdaq", "ناسداك"),
         ("ksa", "TADAWUL:TASI", "Saudi TASI", "مؤشر السوق السعودي"),
         ("cfd", "TVC:GOLD", "Gold", "الدهب"), ("cfd", "TVC:UKOIL", "Brent oil", "بترول برنت"),
         ("crypto", "BITSTAMP:BTCUSD", "Bitcoin", "البيتكوين"), ("forex", "FX_IDC:USDEGP", "US dollar in EGP", "الدولار بالجنيه")]


# ---------------------------------------------------------------- data
def _stocks_full():
    import collect
    for cols in (SPOT_COLS + OPT_COLS, SPOT_COLS):
        try:
            rows = collect._tv("egypt", {"filter": [{"left": "type", "operation": "equal", "right": "stock"}],
                                         "columns": cols, "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"},
                                         "range": [0, 60]})
            return [dict(zip(cols, x["d"]), symbol=x["s"]) for x in rows]
        except Exception as e:
            print(f"[extra] stock columns {len(cols)} failed: {e!r}", flush=True)
    return []


def _world():
    import collect
    out = []
    cols = ["name", "close", "Perf.W", "Perf.1M", "Perf.YTD"]
    for market, tic, en, ar in WORLD:
        try:
            rows = collect._tv(market, {"symbols": {"tickers": [tic]}, "columns": cols})
            if rows and rows[0]["d"][1] is not None:
                d = dict(zip(cols, rows[0]["d"]))
                out.append({"key": tic, "en": en, "ar": ar, **d})
        except Exception as e:
            print(f"[extra] {tic} failed: {e!r}", flush=True)
    return out


def _latest_daily(cfg, state_dir):
    """the latest close, fetched fresh (on a scratch copy of the state, so the daily video's state is untouched);
    falls back to the last daily data saved by make.py"""
    import collect
    import shutil
    import tempfile
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for f in ("history.json",):
                if (state_dir / f).exists():
                    shutil.copy(state_dir / f, tmp)
            return collect.build(cfg, Path(tmp), force=True)
    except Exception as e:
        print(f"[extra] fresh daily data failed ({e!r}); using the last saved daily data", flush=True)
        base = json.loads((state_dir / "last_data.json").read_text())
        if base.get("mode"):
            raise RuntimeError("No daily data available for the series video.")
        return base


def collect_extra(cfg, state_dir: Path, force=False, series=None):
    import collect
    now = collect.now_cairo()
    today = now.strftime("%Y-%m-%d")
    plan = SCHEDULE[now.weekday()]
    sf = state_dir / "last_extra.json"
    done = json.loads(sf.read_text()) if sf.exists() else {}
    if series is None:                 # the next episode not made yet today (Saturday has two)
        left = [x for x in plan if x not in done.get(today, [])]
        if not left:
            raise collect.NoNewSession("Today's series episode(s) already made.")
        series = left[0]
    elif not force and series in done.get(today, []):
        raise collect.NoNewSession(f"Today's {series} video was already made.")
    base = _latest_daily(cfg, state_dir)
    D = {"mode": "extra", "series": series, "review_date": today, "session_date": base["session_date"],
         "fetched_at": now.strftime("%Y-%m-%d %H:%M Cairo"), "base": base, "out_name": f"{today}_{series}"}
    hist = json.loads((state_dir / "history.json").read_text()) if (state_dir / "history.json").exists() else {}
    if series in ("spotlight", "explained", "quiz"):
        st = [s for s in _stocks_full() if s.get("close") and s.get("market_cap_basic")]
        ar = {r["symbol"]: r.get("description") for r in (collect._safe(collect.stocks, "ar") or [])}
        for s in st:
            s["name_ar"] = script.ar_name(s["name"], ar.get(s["symbol"]) or s.get("description"))
        D["stocks"] = st[:40]
    if series == "spotlight":
        used = (json.loads((state_dir / "spotlight_used.json").read_text())
                if (state_dir / "spotlight_used.json").exists() else [])
        pool = [s for s in D["stocks"] if s["name"] not in used[-30:]] or D["stocks"]
        D["pick"] = pool[0]
        D["rank"] = [s["name"] for s in D["stocks"]].index(pool[0]["name"]) + 1
        (state_dir / "spotlight_used.json").write_text(json.dumps((used + [pool[0]["name"]])[-60:]))
    if series == "explained":
        used = (json.loads((state_dir / "explained_used.json").read_text())
                if (state_dir / "explained_used.json").exists() else [])
        left = [t for t in TOPIC_ORDER if t not in used[-(len(TOPIC_ORDER) - 1):]] or TOPIC_ORDER
        D["topic"] = left[0]
        (state_dir / "explained_used.json").write_text(json.dumps((used + [left[0]])[-40:]))
    if series == "world":
        D["world"] = _world()
        if len(D["world"]) < 3:
            raise RuntimeError("World markets data missing. No video with missing data.")
    D["egx30_history"] = (hist.get("EGX30") or [])[-260:]
    done.setdefault(today, []).append(series)
    sf.write_text(json.dumps({today: done[today]}))
    return D


# ---------------------------------------------------------------- scripts
def _pct_word(x, en):
    return updown(x, en, "up", "down", "flat", "طالع", "نازل", "ثابت")


def build(D):
    import random
    R = Reg()
    script._REG = R
    for y in ("2026", "2027", "30", "52", "24", "21", "18", "100", "1", "5", "3", "2", "4", "10", "12", "40"):
        R.raw(y)
    rnd = random.Random(D["review_date"] + D["series"])
    sc = []
    ser = SERIES[D["series"]]

    def add(kind, en, ar, segment, **vis):
        vis.setdefault("accent", ser["accent"])
        vis.setdefault("series_en", ser["en"])
        vis.setdefault("series_ar", ser["ar"])
        sc.append({"kind": kind, "segment": segment, "en": en, "ar": ar, "vis": vis})

    fn = {"spotlight": _spotlight, "explained": _explained, "world": _world_script, "quiz": _quiz}[D["series"]]
    fn(D, R, add, rnd)
    # outro
    add("x_outro",
        f"That's today's {ser['en'].title()} from EGX Stocks Today. All numbers come from TradingView and the Central Bank "
        "of Egypt. This is data and education only, not investment advice, and the voice is AI generated. "
        "Subscribe for the daily market review after every session, and a new episode like this every day.",
        f"ده كان {ser['ar']} من البورصة المصرية اليوم. كل الأرقام من تريدنج فيو والبنك المركزي المصري. "
        "ده محتوى تعليمي وبيانات بس، مش توصية استثمارية، والصوت معمول بالذكاء الاصطناعي. "
        "اشترك عشان توصلك مراجعة البورصة بعد كل جلسة، وحلقة جديدة زي دي كل يوم.",
        "outro", series_en=ser["en"], series_ar=ser["ar"])
    for i, x in enumerate(sc):
        x["vis"]["step"] = (i, len(sc))
    return sc, R


def short_groups(scenes):
    """4 Shorts per language: overlapping pairs of scenes (a quiz: one question per Short)"""
    title = scenes[0]["vis"].get("series_en", "")
    body = list(range(len(scenes) - 1))            # everything except the outro
    if scenes[1]["kind"] == "x_quiz":
        qs = [i for i in body if scenes[i]["kind"] == "x_quiz"]
        return [(title, [i]) for i in qs[:4]]
    if len(body) <= 4:
        return [(title, [i]) for i in body]
    wins = [body[i:i + 2] for i in range(len(body) - 1)]
    pick = [round(k * (len(wins) - 1) / 3) for k in range(4)]
    return [(title, wins[k]) for k in dict.fromkeys(pick)]


def _spotlight(D, R, add, rnd):
    s = D["pick"]
    n_en, n_ar = sname(s, "en"), sname(s, "ar")
    full = R.q(s.get("description") or s["name"])
    sec = s.get("sector") or ""
    rank = D["rank"]
    R.raw(str(rank))
    add("x_title",
        f"Welcome to Stock Spotlight on EGX Stocks Today. Today we look at {n_en}, ticker {s['name']}, "
        f"number {rank} on the Egyptian Exchange by market value{', in the ' + sec + ' sector' if sec else ''}. "
        "Here are the facts: the price, the range, the performance and the numbers behind the company.",
        f"أهلاً بيكم في سهم تحت المجهر على البورصة المصرية اليوم. النهارده هنتكلم عن {n_ar}، رمزه {s['name']}، "
        f"وهو رقم {rank} في البورصة المصرية من حيث القيمة السوقية{('، في قطاع ' + SECTOR_AR.get(sec, sec)) if sec else ''}. "
        "ودي الحقايق: السعر، المدى، الأداء، والأرقام اللي ورا الشركة.",
        "intro", title=s["name"], sub=full, badge="STOCK SPOTLIGHT")
    mc = s["market_cap_basic"]
    tiles = [("LAST PRICE", f"EGP {R.n(s['close'], 2)}", f"{R.p(s['change'])} last session", s["change"]),
             ("MARKET VALUE", f"EGP {R.bn(mc)} bn", f"#{rank} on the EGX", None)]
    if s.get("Value.Traded"):
        tiles.append(("VALUE TRADED", f"EGP {R.n(s['Value.Traded'] / 1e6)} M", "last session", None))
    if sec:
        tiles.append(("SECTOR", sec, "TradingView sector", None))
    add("x_stats",
        f"{n_en} closed the last session at {R.n(s['close'], 2)} pounds, {_pct_word(s['change'], True)} {R.pw(s['change'])} percent. "
        f"The whole company is valued at about {R.bn(mc)} billion pounds"
        + (f", and {R.n(s['Value.Traded'] / 1e6)} million pounds' worth of its shares changed hands in that session." if s.get("Value.Traded") else "."),
        f"{n_ar} قفل آخر جلسة عند {R.n(s['close'], 2)} جنيه، {_pct_word(s['change'], False)} {R.pw(s['change'])} في المية. "
        f"وقيمة الشركة كلها حوالي {R.bn(mc)} مليار جنيه"
        + (f"، واتداول على أسهمها حوالي {R.n(s['Value.Traded'] / 1e6)} مليون جنيه في الجلسة دي." if s.get("Value.Traded") else "."),
        "facts", title="THE BASICS", tiles=tiles)
    hi, lo = s.get("price_52_week_high"), s.get("price_52_week_low")
    if hi and lo and hi > lo:
        pos = (s["close"] - lo) / (hi - lo) * 100
        from_hi = (s["close"] / hi - 1) * 100
        add("x_range",
            f"Over the past 52 weeks, the share traded between a low of {R.n(lo, 2)} and a high of {R.n(hi, 2)} pounds. "
            f"Today's price sits about {R.pw(pos)} percent of the way up that range, {R.pw(from_hi)} percent below the high.",
            f"على مدار 52 أسبوع، السهم اتحرك بين أقل سعر {R.n(lo, 2)} وأعلى سعر {R.n(hi, 2)} جنيه. "
            f"والسعر الحالي في حوالي {R.pw(pos)} في المية من المدى ده، وأقل من أعلى سعر بـ{R.pw(from_hi)} في المية.",
            "range", title="52-WEEK RANGE", lo=R.n(lo, 2), hi=R.n(hi, 2), cur=R.n(s["close"], 2), pos=pos)
    perf = [(k, lab_en, lab_ar) for k, lab_en, lab_ar in (("Perf.W", "1 week", "أسبوع"), ("Perf.1M", "1 month", "شهر"),
                                                          ("Perf.YTD", "this year", "من أول السنة"), ("Perf.Y", "12 months", "12 شهر"))
            if s.get(k) is not None]
    if perf:
        add("x_bars",
            "Here's how the share has moved: " + ", ".join(f"{_pct_word(s[k], True)} {R.pw(s[k])} percent over {le}" for k, le, _ in perf) + ".",
            "ودي حركة السهم: " + "، و".join(f"{_pct_word(s[k], False)} {R.pw(s[k])} في المية على مدار {la}" for k, _, la in perf) + ".",
            "performance", title="PERFORMANCE", rows=[(le.upper(), R.p(s[k]), s[k]) for k, le, _ in perf])
    pe, dy = s.get("price_earnings_ttm"), s.get("dividends_yield_current")
    tiles, en, ar = [], [], []
    if pe and pe > 0:
        tiles.append(("P/E RATIO", R.n(pe, 1), "price ÷ yearly profit per share", None))
        en.append(f"Its price-to-earnings ratio is about {R.n(pe, 1)}: the share price equals roughly {R.n(pe, 1)} years of the company's current yearly profit per share.")
        ar.append(f"مكرر الربحية بتاعه حوالي {R.n(pe, 1)}: يعني سعر السهم بيساوي تقريباً {R.n(pe, 1)} سنة من ربح الشركة السنوي الحالي للسهم.")
    if dy and dy > 0:
        tiles.append(("DIVIDEND YIELD", f"{R.n(dy, 2)}%", "cash paid ÷ price, past year", None))
        en.append(f"Its dividend yield is {R.n(dy, 2)} percent, the cash it paid shareholders over the past year compared with today's price.")
        ar.append(f"وعائد التوزيعات {R.n(dy, 2)} في المية، يعني الفلوس اللي وزعتها على المساهمين في السنة اللي فاتت مقارنة بالسعر الحالي.")
    if tiles:
        add("x_stats", " ".join(en), " ".join(ar), "valuation", title="BEHIND THE PRICE", tiles=tiles)
    up = []
    for field, kind_en, kind_ar in (("earnings_release_next_date", "earnings results", "نتايج الأعمال"),
                                    ("dividend_ex_date_upcoming", "ex-dividend date", "تاريخ استحقاق الكوبون")):
        ts = s.get(field)
        if ts and ts > dt.datetime.now().timestamp():
            d = dt.datetime.fromtimestamp(ts).date()
            R.raw(str(d.day))
            up.append((kind_en, kind_ar, d))
    pts = [("SIZE", f"#{rank} of the 40 largest EGX companies"), ("MOVE", f"{R.p(s.get('Perf.YTD') or s['change'])} {'this year' if s.get('Perf.YTD') is not None else 'last session'}")]
    if up:
        k_en, k_ar, d = up[0]
        pts.append(("NEXT DATE", f"{k_en.capitalize()}: {d.strftime('%-d %B %Y')}"))
        en = f"On the calendar: {n_en} has its {k_en} on {d.strftime('%A %-d %B')}. "
        ar = f"وفي الأجندة: {n_ar} عندها {k_ar} يوم {AR_DAYS[d.weekday()]} {d.day} {AR_MONTHS[d.month - 1]}. "
    else:
        pts.append(("NEXT DATE", "No scheduled date announced"))
        en = f"On the calendar, there's no scheduled earnings or dividend date for {n_en} right now. "
        ar = f"وفي الأجندة، مافيش مواعيد نتايج أو توزيعات معلنة لـ{n_ar} دلوقتي. "
    add("x_points", en + "Remember: these are facts about the company, not a recommendation. Always do your own research.",
        ar + "وخلي بالك: دي حقايق عن الشركة، مش توصية. دايماً اعمل بحثك بنفسك.",
        "summary", title="IN SHORT", points=pts)


# ---- Finance explained: topic library. Each topic gives EN + AR lines and a real example from the data.
TOPIC_ORDER = ["pe", "egx30", "market_cap", "dividend_yield", "percent_points", "value_traded", "week52",
               "egp_rate", "gold_karats", "breadth", "equal_weight", "sectors"]


def _biggest(D, need=None):
    st = D.get("stocks") or []
    for s in st:
        if need is None or (s.get(need) or 0) > 0:
            return s
    return None


def _explained(D, R, add, rnd):
    b = D["base"]
    t = D["topic"]
    e = b["indices"]["EGX30"]
    T = TOPICS[t]
    add("x_title", f"Welcome to Finance Explained on EGX Stocks Today. Today: {T['en']}. {T['hook_en']}",
        f"أهلاً بيكم في الفلوس ببساطة على البورصة المصرية اليوم. النهارده: {T['ar']}. {T['hook_ar']}",
        "intro", title=T["title"], sub=T["sub"], badge="FINANCE EXPLAINED")
    add("x_points", T["what_en"], T["what_ar"], "what", title="WHAT IT IS", points=T["points"])
    ex = T["example"](D, R, b, e)
    if ex:
        kind, en, ar, vis = ex
        add(kind, en, ar, "example", **vis)
    add("x_points", T["why_en"], T["why_ar"], "why", title="WHY IT MATTERS", points=T["why_points"])
    add("x_points", T["careful_en"], T["careful_ar"], "careful", title="KEEP IN MIND", points=T["careful_points"])


def _ex_pe(D, R, b, e):
    s = _biggest(D, "price_earnings_ttm")
    if not s:
        return None
    pe = s["price_earnings_ttm"]
    eps = s["close"] / pe
    return ("x_formula",
            f"A real example: {sname(s, 'en')}, the largest EGX company with a P/E, closed at {R.n(s['close'], 2)} pounds. "
            f"Its yearly profit per share is about {R.n(eps, 2)} pounds. {R.n(s['close'], 2)} divided by {R.n(eps, 2)} gives a P/E of about {R.n(pe, 1)}.",
            f"مثال حقيقي: {sname(s, 'ar')}، أكبر شركة في البورصة ليها مكرر ربحية، قفلت عند {R.n(s['close'], 2)} جنيه. "
            f"وربحها السنوي للسهم حوالي {R.n(eps, 2)} جنيه. {R.n(s['close'], 2)} على {R.n(eps, 2)} يدينا مكرر ربحية حوالي {R.n(pe, 1)}.",
            {"title": "REAL EXAMPLE", "formula": "P/E = PRICE ÷ EARNINGS PER SHARE",
             "lhs": s["name"], "terms": [("PRICE", f"EGP {R.n(s['close'], 2)}"), ("EPS", f"EGP {R.n(eps, 2)}"), ("P/E", R.n(pe, 1))]})


def _ex_egx30(D, R, b, e):
    y = e.get("Perf.YTD")
    return ("x_stats",
            f"The EGX30 closed the last session at {R.n(e['close'])} points"
            + (f", and it is {_pct_word(y, True)} {R.pw(y)} percent since the start of the year." if y is not None else "."),
            f"إيجي إكس 30 قفل آخر جلسة عند {R.n(e['close'])} نقطة"
            + (f"، وهو {_pct_word(y, False)} {R.pw(y)} في المية من أول السنة." if y is not None else "."),
            {"title": "THE EGX30 NOW", "tiles": [("LEVEL", R.n(e["close"]), "points", None)]
             + ([("THIS YEAR", R.p(y), "since 1 January", y)] if y is not None else [])})


def _ex_mcap(D, R, b, e):
    st = (D.get("stocks") or [])[:3]
    if not st:
        return None
    return ("x_stats",
            "The three biggest companies on the EGX right now: " + "; ".join(
                f"{sname(s, 'en')} at about {R.bn(s['market_cap_basic'])} billion pounds" for s in st) + ".",
            "أكبر تلات شركات في البورصة المصرية دلوقتي: " + "، و".join(
                f"{sname(s, 'ar')} بحوالي {R.bn(s['market_cap_basic'])} مليار جنيه" for s in st) + ".",
            {"title": "THE BIGGEST COMPANIES", "tiles": [(s["name"], f"EGP {R.bn(s['market_cap_basic'])} bn", f"#{i + 1} by market value", None)
                                                         for i, s in enumerate(st)]})


def _ex_dy(D, R, b, e):
    s = _biggest(D, "dividends_yield_current")
    if not s:
        return None
    dy = s["dividends_yield_current"]
    per100 = dy
    return ("x_formula",
            f"A real example: {sname(s, 'en')} has a dividend yield of {R.n(dy, 2)} percent. "
            f"That means for every 100 pounds of its shares at today's price, it paid about {R.n(per100, 2)} pounds in cash over the past year.",
            f"مثال حقيقي: {sname(s, 'ar')} عائد التوزيعات بتاعها {R.n(dy, 2)} في المية. "
            f"يعني كل 100 جنيه من أسهمها بسعر النهارده، وزعت حوالي {R.n(per100, 2)} جنيه كاش في السنة اللي فاتت.",
            {"title": "REAL EXAMPLE", "formula": "YIELD = CASH PAID PER SHARE ÷ PRICE",
             "lhs": s["name"], "terms": [("PRICE", f"EGP {R.n(s['close'], 2)}"), ("YIELD", f"{R.n(dy, 2)}%")]})


def _ex_pp(D, R, b, e):
    one = e["close"] / 100
    return ("x_formula",
            f"With the EGX30 at {R.n(e['close'])} points, a 1 percent move is about {R.n(one)} points. "
            f"In the last session it moved {R.n(abs(e['change_abs']))} points, which is {R.pw(e['change'])} percent.",
            f"ولما إيجي إكس 30 يكون عند {R.n(e['close'])} نقطة، حركة 1 في المية تساوي حوالي {R.n(one)} نقطة. "
            f"وفي آخر جلسة اتحرك {R.n(abs(e['change_abs']))} نقطة، يعني {R.pw(e['change'])} في المية.",
            {"title": "REAL EXAMPLE", "formula": "% MOVE = POINTS MOVED ÷ PREVIOUS LEVEL",
             "lhs": "EGX30", "terms": [("LEVEL", R.n(e["close"])), ("1% =", f"{R.n(one)} pts"), ("LAST MOVE", R.p(e["change"]))]})


def _ex_vt(D, R, b, e):
    m = (b.get("most_traded") or [None])[0]
    return ("x_stats",
            f"In the last session, about {R.bn(b['value_traded'])} billion pounds of shares changed hands on the EGX"
            + (f", and the most traded stock was {sname(m, 'en')} with {R.n(m['Value.Traded'] / 1e6)} million pounds." if m else "."),
            f"في آخر جلسة، اتداول حوالي {R.bn(b['value_traded'])} مليار جنيه في البورصة المصرية"
            + (f"، وأكتر سهم اتداول كان {sname(m, 'ar')} بـ{R.n(m['Value.Traded'] / 1e6)} مليون جنيه." if m else "."),
            {"title": "LAST SESSION", "tiles": [("VALUE TRADED", f"EGP {R.bn(b['value_traded'])} bn", "all stocks", None)]
             + ([("MOST TRADED", m["name"], f"EGP {R.n(m['Value.Traded'] / 1e6)} M", None)] if m else [])})


def _ex_52(D, R, b, e):
    hi, lo = e.get("price_52_week_high"), e.get("price_52_week_low")
    if not (hi and lo and hi > lo):
        return None
    pos = (e["close"] - lo) / (hi - lo) * 100
    return ("x_range",
            f"For the EGX30, the 52-week low is {R.n(lo)} and the high is {R.n(hi)} points. At {R.n(e['close'])}, it sits about {R.pw(pos)} percent of the way up that range.",
            f"لإيجي إكس 30، أقل مستوى في 52 أسبوع {R.n(lo)} وأعلى مستوى {R.n(hi)} نقطة. وعند {R.n(e['close'])}، هو في حوالي {R.pw(pos)} في المية من المدى ده.",
            {"title": "EGX30 · 52-WEEK RANGE", "lo": R.n(lo), "hi": R.n(hi), "cur": R.n(e["close"]), "pos": pos})


def _ex_egp(D, R, b, e):
    o = (b.get("cbe") or {}).get("USD")
    m = (b.get("fx") or {}).get("USDEGP")
    if not (o or m):
        return None
    tiles, en, ar = [], [], []
    if o:
        tiles.append(("CBE OFFICIAL", R.n(o["sell"], 2), "pounds per dollar", None))
        en.append(f"The Central Bank's official rate is about {R.n(o['sell'], 2)} pounds per dollar.")
        ar.append(f"السعر الرسمي في البنك المركزي حوالي {R.n(o['sell'], 2)} جنيه للدولار.")
    if m:
        tiles.append(("MARKET FEED", R.n(m["close"], 2), "TradingView", m.get("change")))
        en.append(f"The market feed shows {R.n(m['close'], 2)}.")
        ar.append(f"وبيانات السوق بتقول {R.n(m['close'], 2)}.")
    return ("x_stats", " ".join(en), " ".join(ar), {"title": "THE DOLLAR TODAY", "tiles": tiles})


def _ex_gold(D, R, b, e):
    g = b.get("gold_local")
    if not g:
        return None
    return ("x_stats",
            f"In Egypt right now, 24 karat gold is about {R.n(g['k24'])} pounds a gram and 21 karat about {R.n(g['k21'])}. "
            "The gap is the difference in pure gold inside each gram.",
            f"في مصر دلوقتي، جرام الدهب عيار 24 بحوالي {R.n(g['k24'])} جنيه، وعيار 21 بحوالي {R.n(g['k21'])}. "
            "والفرق ده هو فرق الدهب الصافي في كل جرام.",
            {"title": "GOLD IN EGYPT NOW", "tiles": [("24 KARAT", f"EGP {R.n(g['k24'])}", "per gram · 99.9% gold", None),
                                                    ("21 KARAT", f"EGP {R.n(g['k21'])}", "per gram · 87.5% gold", None)]})


def _ex_breadth(D, R, b, e):
    br = b["breadth"]
    return ("x_stats",
            f"In the last session, {R.n(br['up'])} stocks rose, {R.n(br['down'])} fell and {R.n(br['flat'])} didn't move, "
            f"while the EGX30 {updown(e['change'], True)} {R.pw(e['change'])} percent.",
            f"في آخر جلسة، {R.n(br['up'])} سهم طلعوا، و{R.n(br['down'])} نزلوا، و{R.n(br['flat'])} ماتحركوش، "
            f"وإيجي إكس 30 {updown(e['change'], False)} {R.pw(e['change'])} في المية.",
            {"title": "LAST SESSION", "tiles": [("UP", R.n(br["up"]), "stocks", 1), ("DOWN", R.n(br["down"]), "stocks", -1),
                                                ("FLAT", R.n(br["flat"]), "stocks", None)]})


def _ex_ew(D, R, b, e):
    o = [(k, b["indices"][k]) for k in ("EGX70 EWI", "EGX100 EWI") if k in b["indices"]]
    if not o:
        return None
    return ("x_stats",
            f"In the last session the EGX30 {updown(e['change'], True)} {R.pw(e['change'])} percent, while "
            + " and ".join(f"the {k.replace(' EWI', '')} equal-weighted index {updown(v['change'], True)} {R.pw(v['change'])} percent" for k, v in o) + ".",
            f"في آخر جلسة إيجي إكس 30 {updown(e['change'], False)} {R.pw(e['change'])} في المية، بينما "
            + "، و".join(f"مؤشر {IDX_AR[k]} {updown(v['change'], False)} {R.pw(v['change'])} في المية" for k, v in o) + ".",
            {"title": "LAST SESSION", "tiles": [("EGX30", R.p(e["change"]), "weighted by size", e["change"])]
             + [(k.replace(" EWI", " EWI"), R.p(v["change"]), "equal weights", v["change"]) for k, v in o]})


def _ex_sectors(D, R, b, e):
    S = b.get("sectors") or []
    if len(S) < 2:
        return None
    return ("x_stats",
            f"In the last session, the strongest sector was {S[0]['sector']} at {R.p(S[0]['change'])}, and the weakest was {S[-1]['sector']} at {R.p(S[-1]['change'])}.".replace("+", "plus ").replace("−", "minus ").replace("%", " percent"),
            f"في آخر جلسة، أقوى قطاع كان {SECTOR_AR.get(S[0]['sector'], S[0]['sector'])} {_pct_word(S[0]['change'], False)} {R.pw(S[0]['change'])} في المية، "
            f"والأضعف {SECTOR_AR.get(S[-1]['sector'], S[-1]['sector'])} {_pct_word(S[-1]['change'], False)} {R.pw(S[-1]['change'])} في المية.",
            {"title": "LAST SESSION", "tiles": [("STRONGEST", S[0]["sector"], R.p(S[0]["change"]), S[0]["change"]),
                                                ("WEAKEST", S[-1]["sector"], R.p(S[-1]["change"]), S[-1]["change"])]})


def T_(key, en, ar, title, sub, hook_en, hook_ar, what_en, what_ar, points, why_en, why_ar, why_points,
       careful_en, careful_ar, careful_points, example):
    return {"en": en, "ar": ar, "title": title, "sub": sub, "hook_en": hook_en, "hook_ar": hook_ar,
            "what_en": what_en, "what_ar": what_ar, "points": points, "why_en": why_en, "why_ar": why_ar,
            "why_points": why_points, "careful_en": careful_en, "careful_ar": careful_ar,
            "careful_points": careful_points, "example": example}


TOPICS = {
    "pe": T_("pe", "the price-to-earnings ratio, or P/E", "مكرر الربحية", "THE P/E RATIO", "How many years of profit is in the price?",
             "It's one of the most used numbers in investing, and it's simpler than it sounds.",
             "ده من أشهر الأرقام في الاستثمار، وهو أبسط مما تتخيل.",
             "The P/E ratio compares a company's share price with the profit it makes per share in a year. You take the price and divide it by the yearly earnings per share. A P/E of 10 means the price equals about 10 years of today's profit.",
             "مكرر الربحية بيقارن سعر سهم الشركة بالربح اللي بتعمله للسهم الواحد في السنة. بتاخد السعر وتقسمه على ربح السهم السنوي. لو المكرر 10، يبقى السعر بيساوي حوالي 10 سنين من ربح النهارده.",
             [("PRICE", "what one share costs on the exchange"), ("EPS", "yearly profit per share"), ("P/E", "price ÷ EPS")],
             "Investors use it to compare companies of different sizes. A high P/E usually means the market expects profits to grow; a low P/E can mean low expectations, or a cheaper price for the same profit.",
             "المستثمرين بيستخدموه عشان يقارنوا شركات بأحجام مختلفة. المكرر العالي غالباً معناه إن السوق متوقع الأرباح تزيد، والمكرر الواطي ممكن يكون معناه توقعات أقل، أو سعر أرخص لنفس الربح.",
             [("HIGH P/E", "the market expects growth"), ("LOW P/E", "lower expectations, or a lower price for the same profit"), ("COMPARE", "best within the same sector")],
             "Keep in mind: the P/E uses past profit, profits can change fast, and banks, factories and tech companies normally have very different P/E levels. It's a starting point, not a verdict.",
             "خلي بالك: المكرر بيستخدم أرباح فاتت، والأرباح ممكن تتغير بسرعة، والبنوك والمصانع وشركات التكنولوجيا عادةً مكرراتها مختلفة جداً. هو نقطة بداية، مش حكم نهائي.",
             [("PAST PROFIT", "it looks backwards"), ("SECTORS DIFFER", "compare like with like"), ("ONE NUMBER", "never the whole story")], _ex_pe),
    "egx30": T_("egx30", "what the EGX30 really is", "يعني إيه إيجي إكس 30", "WHAT IS THE EGX30?", "The number everyone quotes, explained",
                "Every market report starts with it. Here's what's inside.", "كل تقرير عن البورصة بيبدأ بيه. تعالى نشوف جواه إيه.",
                "The EGX30 is the main index of the Egyptian Exchange. It tracks 30 of the largest and most actively traded companies, and bigger companies count for more, based on the shares that are freely traded.",
                "إيجي إكس 30 هو المؤشر الرئيسي للبورصة المصرية. بيتابع 30 من أكبر الشركات وأكترها تداولاً، والشركات الأكبر وزنها أكبر، حسب الأسهم المتاحة للتداول.",
                [("30 COMPANIES", "large and actively traded"), ("WEIGHTED", "bigger companies count for more"), ("REVIEWED", "the list is updated regularly")],
                "When people say the market is up or down, they usually mean the EGX30. It's a quick way to see the direction of the biggest names in one number.",
                "لما الناس تقول السوق طالع أو نازل، غالباً يقصدوا إيجي إكس 30. هو طريقة سريعة تشوف بيها اتجاه أكبر الأسهم في رقم واحد.",
                [("ONE NUMBER", "direction of the big names"), ("BENCHMARK", "funds compare themselves with it")],
                "But the EGX30 can rise while most smaller stocks fall, and the other way round. That's why we also look at the EGX70 and EGX100 and at how many stocks rose or fell.",
                "بس إيجي إكس 30 ممكن يطلع وأغلب الأسهم الصغيرة تنزل، والعكس. عشان كده بنبص كمان على إيجي إكس 70 و100 وعدد الأسهم اللي طلعت ونزلت.",
                [("BIG NAMES ONLY", "small stocks can differ"), ("CHECK BREADTH", "how many rose vs fell")], _ex_egx30),
    "market_cap": T_("market_cap", "market capitalisation", "القيمة السوقية", "MARKET CAP", "How the market measures a company's size",
                     "When we say a company is the biggest on the EGX, this is what we mean.", "لما نقول إن شركة هي الأكبر في البورصة، ده اللي نقصده.",
                     "Market capitalisation is the value the stock market puts on a whole company. It's the share price multiplied by the number of shares. If the price moves, the market cap moves with it.",
                     "القيمة السوقية هي القيمة اللي السوق بيحطها للشركة كلها. هي سعر السهم مضروب في عدد الأسهم. ولو السعر اتحرك، القيمة السوقية بتتحرك معاه.",
                     [("FORMULA", "price × number of shares"), ("CHANGES DAILY", "moves with the share price")],
                     "It tells you how big a company is compared with others, and in the EGX30, bigger companies have a bigger effect on the index.",
                     "بتعرفك الشركة حجمها قد إيه مقارنة بالباقي، وفي إيجي إكس 30، الشركات الأكبر ليها تأثير أكبر على المؤشر.",
                     [("SIZE", "compare companies"), ("INDEX WEIGHT", "bigger = more effect")],
                     "Market cap is not the money a company has in the bank, and it's not what it would cost to own everything it holds. It's simply price times shares.",
                     "القيمة السوقية مش الفلوس اللي في حساب الشركة، ومش تكلفة كل اللي تملكه. هي ببساطة السعر في عدد الأسهم.",
                     [("NOT CASH", "it's a market value"), ("CAN SWING", "follows the price")], _ex_mcap),
    "dividend_yield": T_("dividend_yield", "the dividend yield", "عائد التوزيعات", "DIVIDEND YIELD", "The cash a company pays you, as a percentage",
                         "Some companies share part of their profit in cash. This number shows how much.", "فيه شركات بتوزع جزء من أرباحها كاش. الرقم ده بيوضح قد إيه.",
                         "A dividend is cash a company pays to its shareholders from its profit. The dividend yield compares the cash paid per share over a year with today's share price, as a percentage.",
                         "التوزيعات هي فلوس كاش الشركة بتديها للمساهمين من أرباحها. وعائد التوزيعات بيقارن الفلوس اللي اتوزعت للسهم في سنة بسعر السهم النهارده، كنسبة مئوية.",
                         [("DIVIDEND", "cash paid to shareholders"), ("YIELD", "dividend ÷ price"), ("EX-DATE", "you must hold the share before it")],
                         "It helps compare the cash a share has paid with other options, like a bank deposit.", "بيساعدك تقارن الكاش اللي السهم دفعه بحاجات تانية، زي شهادة البنك.",
                         [("INCOME", "cash, not just price moves"), ("COMPARE", "with other options")],
                         "A very high yield can be a warning: it can come from a falling price, and past dividends are not promised in the future.",
                         "العائد العالي جداً ممكن يكون إنذار: ممكن يكون سببه إن السعر نزل، والتوزيعات اللي فاتت مش مضمونة إنها تتكرر.",
                         [("PAST, NOT PROMISED", "dividends can be cut"), ("HIGH YIELD", "check why the price fell")], _ex_dy),
    "percent_points": T_("percent_points", "points versus percent", "النقط ولا النسبة المئوية", "POINTS VS PERCENT", "Why 500 points isn't always a big day",
                         "Headlines say the index moved hundreds of points. Here's how to read that.", "العناوين بتقول المؤشر اتحرك مئات النقط. تعالى نفهم ده.",
                         "Points are the change in the index level. Percent is that change compared with where the index started. The same number of points means a smaller percent when the index is higher.",
                         "النقط هي التغير في مستوى المؤشر. والنسبة المئوية هي التغير ده مقارنة بالمستوى اللي بدأ منه. ونفس عدد النقط بيبقى نسبة أصغر لما المؤشر يكون أعلى.",
                         [("POINTS", "change in the level"), ("PERCENT", "change ÷ previous level")],
                         "Percent is the fair way to compare days, years and different markets.", "النسبة المئوية هي الطريقة العادلة عشان تقارن الأيام والسنين والأسواق المختلفة.",
                         [("COMPARE DAYS", "use percent"), ("COMPARE MARKETS", "use percent")],
                         "A 'record' points move can be an ordinary percent move when the index is at a high level.", "حركة 'قياسية' بالنقط ممكن تكون حركة عادية بالنسبة لما المؤشر يكون عالي.",
                         [("BIG POINTS", "not always a big move")], _ex_pp),
    "value_traded": T_("value_traded", "volume and value traded", "حجم وقيمة التداول", "VALUE TRADED", "How busy was the market?",
                       "Two numbers tell you how active a trading day was.", "فيه رقمين بيقولولك اليوم كان نشيط قد إيه.",
                       "Volume is the number of shares that changed hands. Value traded is how much money those shares were worth. Value is easier to compare, because share prices are very different.",
                       "حجم التداول هو عدد الأسهم اللي اتداولت. وقيمة التداول هي قيمة الأسهم دي بالفلوس. والقيمة أسهل في المقارنة، لأن أسعار الأسهم مختلفة جداً.",
                       [("VOLUME", "number of shares"), ("VALUE", "money that changed hands")],
                       "A big move on high value traded is backed by a lot of money; the same move on thin trading is weaker evidence.",
                       "حركة كبيرة مع قيمة تداول عالية وراها فلوس كتير، ونفس الحركة مع تداول ضعيف دليلها أضعف.",
                       [("HIGH VALUE", "lots of money behind a move"), ("THIN TRADING", "moves are easier")],
                       "That's why our top gainers and losers only include stocks with at least 1 million pounds traded.",
                       "وعشان كده أكتر الأسهم ارتفاعاً وتراجعاً عندنا بنحسبها بس من الأسهم اللي اتداول عليها مليون جنيه على الأقل.",
                       [("OUR FILTER", "at least EGP 1M traded")], _ex_vt),
    "week52": T_("week52", "the 52-week high and low", "أعلى وأقل سعر في 52 أسبوع", "52-WEEK RANGE", "Where is the price in its yearly range?",
                 "It's on every stock page. Here's how to use it.", "موجود في صفحة كل سهم. تعالى نشوف نستخدمه إزاي.",
                 "The 52-week high and low are the highest and lowest prices over the past year. Together they make the yearly range, and you can see where today's price sits inside it.",
                 "أعلى وأقل سعر في 52 أسبوع هما أعلى وأقل سعر في السنة اللي فاتت. مع بعض بيعملوا المدى السنوي، وتقدر تشوف السعر النهارده فين جواه.",
                 [("HIGH", "highest price in a year"), ("LOW", "lowest price in a year")],
                 "It gives quick context: near the high means the price has done well over the year, near the low means it has struggled.",
                 "بيديك صورة سريعة: قريب من الأعلى يعني السعر كان كويس السنة دي، وقريب من الأقل يعني كان صعب.",
                 [("CONTEXT", "one look at the year")],
                 "The range shows the past only. A price near its high can keep rising, and near its low can keep falling.",
                 "المدى بيوري اللي فات بس. السعر القريب من الأعلى ممكن يكمل، والقريب من الأقل ممكن يكمل نزول.",
                 [("PAST ONLY", "not a forecast")], _ex_52),
    "egp_rate": T_("egp_rate", "the Egyptian pound's exchange rate", "سعر صرف الجنيه", "THE EGP RATE", "Official rate vs market feed",
                   "Why does the dollar have more than one price?", "ليه الدولار ليه أكتر من سعر؟",
                   "The exchange rate is how many Egyptian pounds one dollar costs. The Central Bank publishes official rates that banks use, and market data feeds show the rate traded between institutions.",
                   "سعر الصرف هو عدد الجنيهات اللي بيساويها الدولار. البنك المركزي بينشر أسعار رسمية البنوك بتشتغل بيها، وبيانات السوق بتوري السعر اللي بيتعامل بيه بين المؤسسات.",
                   [("OFFICIAL", "published by the CBE"), ("MARKET FEED", "traded between institutions")],
                   "It matters for prices in Egypt, for companies that import or export, and for foreign investors looking at the EGX in dollars.",
                   "مهم لأسعار الحاجات في مصر، وللشركات اللي بتستورد أو بتصدر، وللمستثمرين الأجانب اللي بيبصوا للبورصة بالدولار.",
                   [("PRICES", "imports cost more when it rises"), ("FOREIGN INVESTORS", "they count in dollars")],
                   "A rising index can hide a falling pound: in dollar terms, the gain can be smaller.", "المؤشر الطالع ممكن يخبي جنيه نازل: بالدولار المكسب ممكن يكون أقل.",
                   [("IN DOLLARS", "check both")], _ex_egp),
    "gold_karats": T_("gold_karats", "gold karats", "عيارات الدهب", "GOLD KARATS", "24, 21 and 18: what's the difference?",
                      "Why is a gram of 21 karat cheaper than 24?", "ليه جرام 21 أرخص من 24؟",
                      "Karats measure how much pure gold is in the metal, out of 24 parts. 24 karat is almost pure gold, 21 karat is 21 parts out of 24, and 18 karat is 18 out of 24.",
                      "العيار بيقيس كمية الدهب الصافي في المعدن، من 24 جزء. عيار 24 تقريباً دهب صافي، وعيار 21 يعني 21 جزء من 24، وعيار 18 يعني 18 من 24.",
                      [("24K", "about 99.9% gold"), ("21K", "87.5% gold"), ("18K", "75% gold")],
                      "In Egypt, 21 karat is the most common for jewellery, and its price follows the world gold price and the dollar.",
                      "في مصر، عيار 21 هو الأشهر في المشغولات، وسعره بيمشي مع سعر الدهب العالمي والدولار.",
                      [("WORLD PRICE", "in dollars per ounce"), ("THE POUND", "turns it into EGP")],
                      "Shop prices also include the making charge, so jewellery costs more than the gram price.", "وأسعار المحلات فيها كمان المصنعية، فالمشغولات بتبقى أغلى من سعر الجرام.",
                      [("MAKING CHARGE", "added on top")], _ex_gold),
    "breadth": T_("breadth", "market breadth", "اتساع السوق", "MARKET BREADTH", "How many stocks really rose?",
                  "The index can say one thing while most stocks say another.", "المؤشر ممكن يقول حاجة وأغلب الأسهم تقول حاجة تانية.",
                  "Market breadth counts how many stocks rose, fell or stayed flat. It shows whether a move was shared across the market or driven by a few big names.",
                  "اتساع السوق بيعد كام سهم طلع وكام نزل وكام ثابت. بيوضح إذا كانت الحركة في السوق كله ولا شوية أسهم كبيرة هي اللي حركته.",
                  [("UP", "stocks that rose"), ("DOWN", "stocks that fell"), ("FLAT", "no change")],
                  "A rise with most stocks up is broad; a rise with most stocks down is narrow.", "الطلوع مع أغلب الأسهم طالعة يبقى واسع، والطلوع مع أغلب الأسهم نازلة يبقى ضيق.",
                  [("BROAD", "most stocks agree"), ("NARROW", "a few names lead")],
                  "Breadth counts every stock equally, so tiny companies count as much as giants.", "الاتساع بيعد كل سهم بنفس الوزن، فالشركة الصغيرة بتتحسب زي الكبيرة.",
                  [("EQUAL COUNT", "size is ignored")], _ex_breadth),
    "equal_weight": T_("equal_weight", "equal-weighted indices", "المؤشرات متساوية الأوزان", "EQUAL-WEIGHTED", "EGX70 and EGX100, explained",
                       "Why does the EGX have indices where every company counts the same?", "ليه البورصة عندها مؤشرات كل شركة فيها ليها نفس الوزن؟",
                       "In an equal-weighted index, every company counts the same, whatever its size. The EGX70 and EGX100 equal-weighted indices follow mid-sized and smaller companies this way.",
                       "في المؤشر متساوي الأوزان، كل شركة ليها نفس الوزن مهما كان حجمها. ومؤشرات إيجي إكس 70 و100 متساوية الأوزان بتتابع الشركات المتوسطة والصغيرة بالطريقة دي.",
                       [("EQUAL", "every company counts the same"), ("EGX70 / EGX100", "mid and small companies")],
                       "They show what the wider market did, not just the giants.", "بيوروك السوق الأوسع عمل إيه، مش بس الشركات الكبيرة.",
                       [("WIDER MARKET", "beyond the big names")],
                       "Smaller companies can move much more in a day, so these indices can swing more.", "الشركات الصغيرة ممكن تتحرك أكتر بكتير في اليوم، فالمؤشرات دي ممكن تتقلب أكتر.",
                       [("MORE SWINGS", "smaller companies move more")], _ex_ew),
    "sectors": T_("sectors", "market sectors", "قطاعات السوق", "SECTORS", "Why we group companies",
                  "Banks, real estate, chemicals: why sectors matter.", "بنوك، عقارات، كيماويات: ليه القطاعات مهمة.",
                  "A sector is a group of companies in the same kind of business. Grouping them shows which parts of the economy the market is favouring.",
                  "القطاع هو مجموعة شركات في نفس نوع النشاط. وتجميعهم بيوضح أنهي أجزاء من الاقتصاد السوق مهتم بيها.",
                  [("SECTOR", "same kind of business"), ("WEIGHTED", "we weight by company size")],
                  "Sector moves often follow news like interest rates, the pound or commodity prices.", "حركة القطاعات غالباً بتمشي مع أخبار زي الفايدة أو الجنيه أو أسعار الخامات.",
                  [("NEWS DRIVEN", "rates, pound, commodities")],
                  "One big company can move a small sector a lot.", "شركة واحدة كبيرة ممكن تحرك قطاع صغير جامد.",
                  [("ONE NAME", "can dominate a sector")], _ex_sectors),
}


def _world_script(D, R, add, rnd):
    b = D["base"]
    e = b["indices"]["EGX30"]
    W = D["world"]
    egx = {"key": "EGX30", "en": "EGX30", "ar": "إيجي إكس 30", "close": e["close"],
           "Perf.W": e.get("Perf.W"), "Perf.1M": e.get("Perf.1M"), "Perf.YTD": e.get("Perf.YTD")}
    rows = [egx] + W
    for r in W:                       # names like "S&P 500" are labels, not our numbers
        R.q(r["en"]); R.q(r["ar"])
    add("x_title",
        "Welcome to EGX vs the World on EGX Stocks Today. How did the Egyptian market do compared with world stocks, gold, oil, bitcoin and the dollar? Let's compare.",
        "أهلاً بيكم في البورصة المصرية والعالم على البورصة المصرية اليوم. السوق المصري عمل إيه مقارنة بالبورصات العالمية والدهب والبترول والبيتكوين والدولار؟ يلا نقارن.",
        "intro", title="EGX VS THE WORLD", sub="EGX30 against world markets, gold, oil, bitcoin and the dollar", badge="EGX VS THE WORLD")
    for key, lab_en, lab_ar, title in (("Perf.W", "over the past week", "على مدار الأسبوع", "THE PAST WEEK"),
                                       ("Perf.YTD", "since the start of the year", "من أول السنة", "THIS YEAR")):
        rr = sorted([r for r in rows if r.get(key) is not None], key=lambda r: -r[key])
        if len(rr) < 3:
            continue
        en = f"Here's how they moved {lab_en}, from best to worst: " + "; ".join(f"{r['en']} {_pct_word(r[key], True)} {R.pw(r[key])} percent" for r in rr) + "."
        ar = f"ودي الحركة {lab_ar}، من الأحسن للأضعف: " + "، و".join(f"{r['ar']} {_pct_word(r[key], False)} {R.pw(r[key])} في المية" for r in rr) + "."
        add("x_bars", en, ar, "compare", title=title, rows=[(r["en"].upper(), R.p(r[key]), r[key]) for r in rr], hl="EGX30")
    usd = next((r for r in W if r["key"] == "FX_IDC:USDEGP"), None)
    if usd and egx.get("Perf.YTD") is not None and usd.get("Perf.YTD") is not None:
        in_usd = ((1 + egx["Perf.YTD"] / 100) / (1 + usd["Perf.YTD"] / 100) - 1) * 100
        add("x_stats",
            f"Now the dollar view. This year the EGX30 is {_pct_word(egx['Perf.YTD'], True)} {R.pw(egx['Perf.YTD'])} percent in pounds, "
            f"and the dollar is {_pct_word(usd['Perf.YTD'], True)} {R.pw(usd['Perf.YTD'])} percent against the pound. "
            f"So for someone counting in dollars, the EGX30 is about {_pct_word(in_usd, True)} {R.pw(in_usd)} percent this year.",
            f"ودلوقتي بالدولار. السنة دي إيجي إكس 30 {_pct_word(egx['Perf.YTD'], False)} {R.pw(egx['Perf.YTD'])} في المية بالجنيه، "
            f"والدولار {_pct_word(usd['Perf.YTD'], False)} {R.pw(usd['Perf.YTD'])} في المية قصاد الجنيه. "
            f"يعني اللي بيحسب بالدولار، إيجي إكس 30 بالنسباله {_pct_word(in_usd, False)} حوالي {R.pw(in_usd)} في المية السنة دي.",
            "dollar", title="IN DOLLAR TERMS", tiles=[("EGX30 IN EGP", R.p(egx["Perf.YTD"]), "this year", egx["Perf.YTD"]),
                                                     ("USD / EGP", R.p(usd["Perf.YTD"]), "this year", usd["Perf.YTD"]),
                                                     ("EGX30 IN USD", R.p(in_usd), "approximate", in_usd)])
    key = "Perf.YTD" if sum(r.get("Perf.YTD") is not None for r in rows) >= 3 else "Perf.W"
    rr = sorted([r for r in rows if r.get(key) is not None], key=lambda r: -r[key])
    place = [r["key"] for r in rr].index("EGX30") + 1 if any(r["key"] == "EGX30" for r in rr) else None
    if place:
        R.raw(str(place)); R.raw(str(len(rr)))
        add("x_points",
            f"In short: {rr[0]['en']} leads this comparison and {rr[-1]['en']} is last. The EGX30 ranks number {place} of {len(rr)}. "
            "Markets move for different reasons, and past moves don't tell you what comes next.",
            f"باختصار: {rr[0]['ar']} في الأول و{rr[-1]['ar']} في الآخر. وإيجي إكس 30 ترتيبه {place} من {len(rr)}. "
            "الأسواق بتتحرك لأسباب مختلفة، واللي فات مش بيقول اللي جاي.",
            "summary", title="IN SHORT", points=[("LEADER", rr[0]["en"]), ("LAST", rr[-1]["en"]), ("EGX30", f"#{place} of {len(rr)}")])


AR_LET = ["إيه", "بي", "سي", "دي"]   # the screen shows A B C D, so the Arabic voice says the same letters


def _quiz(D, R, add, rnd):
    b = D["base"]
    e = b["indices"]["EGX30"]
    Q = []
    letters = ["A", "B", "C", "D"]
    g = b.get("gainers") or []
    pool = [s for s in (b.get("most_traded") or []) + (b.get("losers") or []) if s not in g[:1]]
    if g and len(pool) >= 3:
        opts = [g[0]] + rnd.sample(pool, 3)
        rnd.shuffle(opts)
        Q.append(("Which of these stocks rose the most in the last session?", "أنهي سهم من دول ارتفع أكتر في آخر جلسة؟",
                  [sname(x, "en") for x in opts], [sname(x, "ar") for x in opts], opts.index(g[0]),
                  f"{sname(g[0], 'en')}, up {R.pw(g[0]['change'])} percent.", f"{sname(g[0], 'ar')}، طالع {R.pw(g[0]['change'])} في المية."))
    S = b.get("sectors") or []
    if len(S) >= 4:
        opts = [S[0]] + rnd.sample(S[1:], 3)
        rnd.shuffle(opts)
        Q.append(("Which sector was strongest in the last session?", "أنهي قطاع كان الأقوى في آخر جلسة؟",
                  [x["sector"] for x in opts], [SECTOR_AR.get(x["sector"], x["sector"]) for x in opts], opts.index(S[0]),
                  f"{S[0]['sector']}, at {R.p(S[0]['change'])}.".replace("+", "plus ").replace("%", " percent"),
                  f"{SECTOR_AR.get(S[0]['sector'], S[0]['sector'])}، {_pct_word(S[0]['change'], False)} {R.pw(S[0]['change'])} في المية."))
    w = e.get("Perf.W")
    if w is not None:
        buckets = [("Up more than 1%", "طالع أكتر من 1%", w > 1), ("Up less than 1%", "طالع أقل من 1%", 0 <= w <= 1),
                   ("Down less than 1%", "نازل أقل من 1%", -1 <= w < 0), ("Down more than 1%", "نازل أكتر من 1%", w < -1)]
        ans = [i for i, x in enumerate(buckets) if x[2]][0]
        Q.append(("Over the past week, what did the EGX30 do?", "على مدار الأسبوع اللي فات، إيجي إكس 30 عمل إيه؟",
                  [x[0] for x in buckets], [x[1] for x in buckets], ans,
                  f"It moved {R.p(w)} over the week.".replace("+", "plus ").replace("−", "minus ").replace("%", " percent"),
                  f"اتحرك {_pct_word(w, False)} {R.pw(w)} في المية على الأسبوع."))
    st = (D.get("stocks") or [])[:8]
    if len(st) >= 4:
        opts = [st[0]] + rnd.sample(st[1:8], 3)
        rnd.shuffle(opts)
        Q.append(("Which of these is the largest company on the EGX by market value?", "أنهي شركة من دول هي الأكبر في البورصة المصرية من حيث القيمة السوقية؟",
                  [sname(x, "en") for x in opts], [sname(x, "ar") for x in opts], opts.index(st[0]),
                  f"{sname(st[0], 'en')}, worth about {R.bn(st[0]['market_cap_basic'])} billion pounds.",
                  f"{sname(st[0], 'ar')}، قيمتها حوالي {R.bn(st[0]['market_cap_basic'])} مليار جنيه."))
    o = (b.get("cbe") or {}).get("USD")
    if o:
        v = o["sell"]
        opts = sorted({round(v), round(v) - 3, round(v) + 3, round(v) + 6})
        for x in opts:
            R.raw(str(x))
        ans = opts.index(round(v))
        Q.append(("Roughly how many pounds is one US dollar at the Central Bank's official rate?", "الدولار بكام جنيه تقريباً بالسعر الرسمي في البنك المركزي؟",
                  [f"About {x}" for x in opts], [f"حوالي {x}" for x in opts], ans,
                  f"About {R.n(v, 2)} pounds.", f"حوالي {R.n(v, 2)} جنيه."))
    Q = Q[:5]
    R.raw(str(len(Q)))
    add("x_title",
        f"Welcome to the EGX Quiz on EGX Stocks Today. {len(Q)} questions, all from real market data. Count your points, and tell us your score in the comments.",
        f"أهلاً بيكم في مسابقة البورصة على البورصة المصرية اليوم. {len(Q)} أسئلة، كلها من بيانات السوق الحقيقية. عد نقطك، وقولنا نتيجتك في الكومنتات.",
        "intro", title="EGX QUIZ", sub=f"{len(Q)} questions from real market data", badge="EGX QUIZ")
    for qi, (q_en, q_ar, o_en, o_ar, ans, why_en, why_ar) in enumerate(Q, 1):
        R.raw(str(qi))
        en = (f"Question {qi}. {q_en} " + " ".join(f"{letters[i]}: {o_en[i]}." for i in range(4))
              + " Think about it. ¦Three. ¦Two. ¦One. ¦The answer is " + letters[ans] + ": " + why_en)
        ar = (f"السؤال رقم {qi}. {q_ar} " + " ".join(f"{AR_LET[i]}: {o_ar[i]}." for i in range(4))
              + " فكر كويس. ¦تلاتة. ¦اتنين. ¦واحد. ¦الإجابة " + AR_LET[ans] + ": " + why_ar)
        add("x_quiz", en, ar, f"q{qi}", title=f"QUESTION {qi}", question=q_en, options=o_en, answer=ans)


# ---------------------------------------------------------------- YouTube text, thumbnail
HASH = {"en": "#EGX #EGX30 #EgyptStocks #EgyptianStockMarket #البورصة_المصرية",
        "ar": "#البورصة_المصرية #EGX30 #الأسهم_المصرية #تعليم_مالي"}


def _titles(D, scenes):
    s0 = scenes[0]["vis"]
    dt_en = script.dlabel(D["review_date"], "en")
    dt_ar = script.dlabel(D["review_date"], "ar")
    ser = D["series"]
    if ser == "spotlight":
        p = D["pick"]
        en = f"{p['name']} Stock Spotlight: {script.short_name(p, 'en', 4)} in numbers | EGX | {dt_en}"
        ar = f"سهم تحت المجهر: {p.get('name_ar') or p['name']} بالأرقام | البورصة المصرية | {dt_ar}"
    elif ser == "explained":
        T = TOPICS[D["topic"]]
        en = f"{T['en'][0].upper() + T['en'][1:]}, explained simply with real EGX numbers | Finance Explained"
        ar = f"{T['ar']} ببساطة، بأرقام حقيقية من البورصة | الفلوس ببساطة"
    elif ser == "world":
        en = f"EGX vs the World: EGX30 vs S&P 500, gold, oil, bitcoin & the dollar | {dt_en}"
        ar = f"البورصة المصرية والعالم: إيجي إكس 30 قصاد الدهب والبترول والبيتكوين والدولار | {dt_ar}"
    else:
        n = sum(s["kind"] == "x_quiz" for s in scenes)
        en = f"EGX Quiz: can you get {n}/{n}? Egyptian stock market quiz | {dt_en}"
        ar = f"مسابقة البورصة: تقدر تجاوب على الـ{n}؟ | البورصة المصرية | {dt_ar}"
    fit = lambda t: t if len(t) <= 100 else t.rsplit(" | ", 1)[0][:100]   # YouTube's limit: drop the date first
    return fit(en), fit(ar)


def yt_text(D, R, scenes, lang, chaps, total):
    en, ar = _titles(D, scenes)
    ser = SERIES[D["series"]]
    if lang == "en":
        desc = [f"{ser['en'].title()} from EGX Stocks Today: a new episode every day, plus the daily Egyptian market review.",
                "", "Chapters:"] + chaps + ["",
                "Sources: TradingView (EGX prices, company data, world markets), Central Bank of Egypt (official FX), "
                "local gold price sites.", f"Data fetched {D['fetched_at']}.",
                "Education and data only. Not investment advice.", "The voiceover is AI-generated (synthetic voice).",
                "", HASH["en"]]
        tags = "EGX, Egyptian stock market, EGX30, Egypt stocks, investing basics, finance explained, stock market quiz"
        title = en
    else:
        desc = [f"{ser['ar']} من البورصة المصرية اليوم: حلقة جديدة كل يوم، ومعاها مراجعة البورصة اليومية.",
                "", "الفصول:"] + chaps + ["",
                "المصادر: تريدنج فيو، البنك المركزي المصري، مواقع أسعار الدهب.", f"وقت سحب البيانات {D['fetched_at']}.",
                "محتوى تعليمي وبيانات فقط، مش توصية استثمارية.", "التعليق الصوتي مولد بالذكاء الاصطناعي.", "", HASH["ar"]]
        tags = "البورصة المصرية, تعليم مالي, الاستثمار ببساطة, EGX30, الأسهم المصرية, مسابقة البورصة"
        title = ar
    return (f"=== {ser['en']} ({int(total // 60)}:{int(total % 60):02d}) ===\nTITLE:\n{title}\n\nDESCRIPTION:\n"
            + "\n".join(desc) + f"\n\nTAGS:\n{tags}\n\nTick YouTube's 'altered or synthetic content' box (AI voice).\n"
            "Add it to the playlist: " + ser["en"].title() + "\n")


def shorts_text(D, scenes, lang, short_list):
    ser = SERIES[D["series"]]
    en, ar = _titles(D, scenes)
    head = (en if lang == "en" else ar).split(" | ")[0]
    txt = ""
    for k, (p, t, length) in enumerate(short_list, 1):
        st = f"{head} (part {k}) #shorts" if lang == "en" else f"{head} (جزء {k}) #shorts"
        txt += f"\n=== SHORT {p.name} ({length:.0f}s) ===\nTITLE:\n{st[:100]}\nDESCRIPTION:\n" + \
               (f"{ser['en'].title()}. Full episode on YouTube: @EGXStocksToday. Data and education only, not investment advice. AI-generated voice."
                if lang == "en" else
                f"{ser['ar']}. الحلقة كاملة على يوتيوب: @EGXStocksToday. محتوى تعليمي وبيانات فقط، مش توصية. صوت بالذكاء الاصطناعي.") + "\n"
    return txt


def thumbnail(D, scenes, out):
    import anim
    from PIL import ImageDraw
    v = scenes[0]["vis"]
    acc = v["accent"]
    img = anim.background().convert("RGB").resize((1280, 720))
    d = ImageDraw.Draw(img, "RGBA")
    d.text((50, 40), "EGX STOCKS TODAY", font=anim.F(44, "x"), fill=anim.WHITE)
    s = v["series_en"]
    w = d.textlength(s, font=anim.F(40, "x")) + 60
    d.rounded_rectangle([50, 120, 50 + w, 190], 35, fill=acc)
    d.text((50 + w / 2, 155), s, font=anim.F(40, "x"), fill=(12, 12, 24), anchor="mm")
    t = v["title"]
    size = 150
    while size > 60 and d.textlength(t, font=anim.F(size, "x")) > 1180:
        size -= 6
    d.text((50, 250), t, font=anim.F(size, "x"), fill=anim.WHITE)
    for k, rr in enumerate((260, 200, 140)):
        d.ellipse([1130 - rr, 600 - rr, 1130 + rr, 600 + rr], outline=(*acc, 90 - 25 * k), width=6)
    sub = v.get("sub") or ""
    while sub and d.textlength(sub, font=anim.F(40, "b")) > 1000:
        sub = sub[:-2]
    d.text((50, 250 + size + 40), sub, font=anim.F(40, "b"), fill=anim.MUTED)
    img.save(out)
