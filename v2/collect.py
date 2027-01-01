"""Step 1 (v2): collect every number for the daily review into data.json.

Rules: every value comes from a named source with a fetch time. Missing data -> the section is
left out (None), never estimated.
"""
import datetime as dt
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from local_prices import cbe_rates
from script import ar_name
import truth

H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120 Safari/537.36"}
CAIRO = ZoneInfo("Africa/Cairo")
TV = "TradingView"
INDEX_TICKERS = {"EGX30": "EGX:EGX30", "EGX70 EWI": "EGX:EGX70EWI", "EGX100 EWI": "EGX:EGX100EWI"}
IDX_COLS = ["name", "close", "change", "change_abs", "open", "high", "low",
            "Perf.W", "Perf.1M", "Perf.YTD", "price_52_week_high", "price_52_week_low"]
STK_COLS = ["name", "description", "close", "change", "change_abs", "volume", "Value.Traded",
            "market_cap_basic", "sector", "Perf.W", "earnings_release_next_date",
            "dividend_ex_date_upcoming", "open", "high", "low"]


class NoNewSession(Exception):
    pass


def now_cairo():
    return dt.datetime.now(CAIRO)


def _tv(market, payload):
    r = requests.post(f"https://scanner.tradingview.com/{market}/scan", json=payload, headers=H, timeout=30)
    r.raise_for_status()
    return r.json().get("data", [])


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception as e:  # a failed source only removes its own section
        print(f"[collect] {fn.__name__} failed: {e!r}")
        return None


def indices():
    rows = _tv("egypt", {"symbols": {"tickers": list(INDEX_TICKERS.values())}, "columns": IDX_COLS})
    by = {x["s"]: dict(zip(IDX_COLS, x["d"])) for x in rows}
    return {k: by[t] for k, t in INDEX_TICKERS.items() if t in by and by[t].get("close") is not None}


def stocks(lang="en"):
    rows = _tv("egypt", {"filter": [{"left": "type", "operation": "equal", "right": "stock"}],
                         "columns": STK_COLS, "sort": {"sortBy": "Value.Traded", "sortOrder": "desc"},
                         "range": [0, 500], "options": {"lang": lang}})
    out = []
    for x in rows:
        r = dict(zip(STK_COLS, x["d"]))
        r["symbol"] = x["s"]
        out.append(r)
    return out


def fx():
    rows = _tv("forex", {"symbols": {"tickers": ["FX_IDC:USDEGP", "FX_IDC:EUREGP"]},
                         "columns": ["name", "close", "change", "change_abs", "Perf.1M", "Perf.W"]})
    out = {}
    for x in rows:
        d = dict(zip(["name", "close", "change", "change_abs", "perf_1m", "perf_w"], x["d"]))
        if d["close"]:
            out[d["name"]] = d
    return out or None


def metals_global():
    rows = _tv("cfd", {"symbols": {"tickers": ["TVC:GOLD", "TVC:SILVER"]},
                       "columns": ["name", "close", "change", "change_abs", "Perf.W"]})
    out = {}
    for x in rows:
        d = dict(zip(["name", "close", "change", "change_abs", "perf_w"], x["d"]))
        if d["close"]:
            out[d["name"].lower()] = d
    return out or None


def _num(s):
    s = s.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")).replace(",", "")
    return float(s)


def gold_local():
    """Egypt retail gold/silver per gram in EGP. Source 1: egypt.gold-price-today.com, cross-check: isagha.com."""
    from local_prices import parse_gold_price_today, parse_isagha
    a = _safe(parse_gold_price_today)
    b = _safe(parse_isagha)
    if not a:
        return None
    out = {"source": "egypt.gold-price-today.com", **a}
    if b and b.get("k21"):
        out["check_source"] = "isagha.com"
        out["check_k21"] = b["k21"]
        out["check_diff_pct"] = abs(a["k21"] - b["k21"]) / a["k21"] * 100
        if out["check_diff_pct"] > 3:  # sources disagree: don't show local gold
            print(f"[collect] local gold sources disagree by {out['check_diff_pct']:.1f}%; dropping")
            return None
    if b and b.get("silver999"):
        out["silver999"], out["silver_source"] = b["silver999"], "isagha.com"
    return out


NEWS_WINDOW = "1d"     # the Saturday review sets "7d"


def _rss(q, lang):
    hl, gl, ceid = ("ar", "EG", "EG:ar") if lang == "ar" else ("en-US", "US", "US:en")
    url = (f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:' + NEWS_WINDOW)}"
           f"&hl={hl}&gl={gl}&ceid={ceid}")
    r = requests.get(url, headers=H, timeout=30)
    r.raise_for_status()
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3].strip()
        out.append({"title": title, "source": src, "link": it.findtext("link"), "pub": it.findtext("pubDate")})
    return out


EG_WORDS = ["egypt", "egx", "cairo", "egyptian", "مصر", "البورصة", "المصري", "المركزي", "الجنيه"]
SKIP_WORDS = ["football", "match", "سعر الذهب", "اسعار الذهب", "أسعار الذهب", "horoscope", "boeing", "flightradar",
              "sgx:", "guide", "roadmap", "students develop", "مباراة", "الدوري"]
# another country's market or central bank ("البورصة الكويتية"): only kept when the headline also names Egypt
FOREIGN = re.compile(r"السعودي|الكويت|دبي|أبوظبي|ابوظبي|قطر|الأردن|البحرين|مسقط|الإمارات|المغرب|تونس|وول ستريت|الأمريكي|الاميركي|الأميركي|اليابان|"
                     r"الصين|أوروب|تركيا|لندن|باكستان|saudi|kuwait|dubai|qatar|wall street|nasdaq|nikkei|british|sterling", re.I)
SKIP_SOURCES = ["Global Advisory Experts", "Simply Wall St", "Flightradar24", "ad-hoc-news.de"]


def readable(title, lang):
    """a headline the voice can say: no foreign words inside an Arabic one (EGX, EGX30 and tickers are fine), no Arabic
    in an English one"""
    if lang == "ar":
        return bool(re.search(r"[\u0621-\u064a]", title)) and not re.search(r"[A-Za-z]*[a-z][A-Za-z]*", title)
    return not re.search(r"[\u0600-\u06ff]", title)


def fresh(h):
    """really from the last day (or week): Google sometimes returns older pages"""
    from email.utils import parsedate_to_datetime
    try:
        age = dt.datetime.now(dt.timezone.utc) - parsedate_to_datetime(h["pub"])
    except (TypeError, ValueError, KeyError):
        return True
    return age < dt.timedelta(days=8 if NEWS_WINDOW == "7d" else 1.5)


def news(lang):
    qs = (["EGX Egypt stocks", "Egyptian Exchange", "Central Bank of Egypt", "Egypt IMF economy", "Egyptian pound"]
          if lang == "en" else ["البورصة المصرية", "البنك المركزي المصري", "الجنيه المصري الدولار", "صندوق النقد مصر"])
    seen, out = set(), []
    for q in qs:
        for h in _safe(_rss, q, lang) or []:
            t = h["title"]
            key = re.sub(r"\W+", "", t.lower())[:60]
            if key in seen or len(t) < 25 or len(t) > 140:
                continue
            low = t.lower()
            if (not any(w in low for w in EG_WORDS) or any(w in low for w in SKIP_WORDS)
                    or h["source"] in SKIP_SOURCES):
                continue
            if FOREIGN.search(t) and not re.search(r"egypt|egx|cairo|مصر", low):
                continue
            if not readable(t, lang) or (lang == "en" and not (h["source"] or "").isascii()) or not fresh(h):
                continue
            seen.add(key)
            out.append(h)
    return out[:12]


def news_for(stock_en, lang):
    """A same-day headline that names the company, or None."""
    name = (stock_en.get("description") if lang == "en" else stock_en.get("name_ar")) or ""
    stop = {"المجموعة", "مجموعة", "العقارية", "العقاري", "العربية", "الدولية", "للتنمية", "والتجارة", "للمقاولات", "العامة",
            "real", "estate", "development", "trade", "international", "arab", "general", "contracting", "national",
            "egypt", "egyptian", "company", "co", "for", "and", "the", "group", "holding", "holdings",
            "investment", "investments", "s.a.e", "sae", "of", "مصر", "المصرية", "شركة", "للاستثمار", "القابضة", "و"}
    keys = [w for w in re.split(r"[\s\-\.,()]+", name.lower()) if len(w) > 2 and w not in stop][:2]
    if not keys:
        return None
    q = f'"{keys[0]}" ' + ("EGX" if lang == "en" else "البورصة")
    for h in _safe(_rss, q, lang) or []:
        low = h["title"].lower()
        if (all(re.search(rf"(?<!\w)(و|ب|ل)?{re.escape(k)}(?!\w)", low) for k in keys) and readable(h["title"], lang) and fresh(h)
                and (len(keys) > 1 or any(w in low for w in EG_WORDS))):
            return h
    return None


def load_saved(state_dir, today):
    """(date, {symbol: [close, volume, open, high, low]}) of the last session before today"""
    f = state_dir / "last_prices.json"
    old = json.loads(f.read_text()) if f.exists() else {}
    return (old.get("prev_date") or "", old.get("prev") or {}) if old.get("date") == today else (old.get("date") or "", old.get("rows") or {})


def untraded(s, was):
    """the feed keeps an untraded stock's last move and volume, so stocks that did not trade were counted as risers and
    fallers (23 Dec 2026). Same volume, or the same open, high and low, as at the last session = it did not trade today."""
    if not s.get("volume"):
        return True
    if not was:
        return False
    if s["volume"] == was[1] and (s["volume"] > 100 or s.get("close") == was[0]):
        return True
    ohl = [s.get("open"), s.get("high"), s.get("low")]
    return len(was) >= 5 and None not in ohl and ohl == was[2:5] and len(set(ohl)) > 1


def drop_stale(st, state_dir, today):
    date, base = load_saved(state_dir, today)
    rows = {s["symbol"]: [s.get(k) for k in ("close", "volume", "open", "high", "low")] for s in st}
    n = 0
    for s in st:
        if untraded(s, base.get(s["symbol"])):
            s.update({"stale": True, "change_abs": 0, "Value.Traded": 0})
            if s.get("change") is not None:
                s["change"] = 0
            n += 1
    (state_dir / "last_prices.json").write_text(json.dumps({"date": today, "rows": rows, "prev_date": date, "prev": base}, separators=(",", ":")))
    print(f"[collect] {n} of {len(st)} stocks did not trade today" + ("" if base else " (no earlier session saved yet)"), flush=True)
    if n > 0.85 * len(st):
        raise NoNewSession("Almost no stock traded: no session today (holiday).")
    return date, base


def keep_prices(st, state_dir, last_day):
    """Saturday: note Thursday's prices when Thursday was never made, or on Sunday the stocks that don't trade would be
    counted with Thursday's move (untraded())"""
    f = state_dir / "last_prices.json"
    old = json.loads(f.read_text()) if f.exists() else {}
    if (old.get("date") or "") < last_day:
        rows = {s["symbol"]: [s.get(k) for k in ("close", "volume", "open", "high", "low")] for s in st}
        f.write_text(json.dumps({"date": last_day, "rows": rows, "prev_date": old.get("date") or "", "prev": old.get("rows") or {}},
                                separators=(",", ":")))


def correct(D, state_dir):
    """numbers checked against the exchange by hand: state/corrections/<date>.json, {"breadth": .., "value_traded": ..,
    "stocks": {ticker: {"change": .., "change_abs": ..}}, "egx30_closes": {date: close}, "keep_news": true}"""
    f = state_dir / "corrections" / f"{D['session_date']}.json"
    if D.get("mode") or not f.exists():      # they are one day's numbers: a week has its own (26 Dec 2026: Thursday's
        return D                             # 132 up / 63 down was shown as the whole week's)
    fix = json.loads(f.read_text())
    for k in ("breadth", "value_traded"):
        if k in fix:
            D[k] = fix[k]
    for r in D.get("egx30_history") or []:
        r["close"] = (fix.get("egx30_closes") or {}).get(r["date"], r["close"])
    if fix.get("egx30_closes") and len(D["egx30_history"]) > 1:      # the day's move follows from the corrected closes
        e, before = D["indices"]["EGX30"], D["egx30_history"][-2]["close"]
        e["change_abs"], e["change"] = e["close"] - before, (e["close"] / before - 1) * 100
    for tk, v in (fix.get("stocks") or {}).items():
        for key in ("gainers", "losers", "most_traded", "heatmap", "ticker"):
            for s in D.get(key) or []:
                if s["name"] == tk:
                    s.update({a: b for a, b in v.items() if a in s})
    D["gainers"].sort(key=lambda s: -s["change"])
    D["losers"].sort(key=lambda s: s["change"])
    print(f"[collect] corrections applied from {f.name}", flush=True)
    return D


def refresh(D, state_dir):
    """a remake of the same day: the numbers stay, the headlines are fetched again (now with the closing ones)"""
    if D.get("mode") or D["session_date"] != now_cairo().strftime("%Y-%m-%d"):
        return D
    correct(D, state_dir)
    import truth
    bad = truth.problems(D)
    if bad:
        raise truth.NotSettled("; ".join(bad))
    f = state_dir / "corrections" / f"{D['session_date']}.json"
    if f.exists() and json.loads(f.read_text()).get("keep_news"):   # same headlines: fewer lines to voice again
        return D
    for lang in ("en", "ar"):
        D[f"news_{lang}"] = _safe(news, lang) or D.get(f"news_{lang}") or []
    D["movers_news"] = {s["name"]: {"en": news_for(s, "en"), "ar": news_for(s, "ar")} for s in D["gainers"][:3] + D["losers"][:3]}
    return D


def build(cfg, state_dir: Path, force=False):
    now = now_cairo()
    if now.weekday() in (4, 5) and not force:
        raise NoNewSession(f"{now:%A} is not an EGX trading day.")
    sf = state_dir / "last_snapshot.json"
    if sf.exists() and not force and now.hour >= 10:
        if json.loads(sf.read_text()).get("date") == now.strftime("%Y-%m-%d"):
            raise NoNewSession("Today's video was already made (backup run).")
    # EGX closes 14:30 Cairo; closing-auction prices settle a few minutes later. An early start waits here,
    # so GitHub can start the job early (it is often 30-70 min late) without reading pre-close prices.
    ready = now.replace(hour=14, minute=42, second=0, microsecond=0)
    if not force and now < ready and now.hour >= 10:
        wait = (ready - now).total_seconds()
        print(f"[collect] waiting {wait / 60:.0f} min for the final close (14:42 Cairo)", flush=True)
        import time
        time.sleep(wait)
        now = now_cairo()
    t = now.strftime("%Y-%m-%d %H:%M Cairo")

    # Before the 10:00 Cairo open, the feed still shows the previous session's close.
    sess = now
    if now.hour < 10:
        sess = now - dt.timedelta(days=1)
        while sess.weekday() in (4, 5):
            sess -= dt.timedelta(days=1)
    today = sess.strftime("%Y-%m-%d")
    hist_file = state_dir / "history.json"
    hist = json.loads(hist_file.read_text()) if hist_file.exists() else {"EGX30": []}
    notes = []
    for k in range(7):          # wait until both sources show the same close (Yahoo can be a few minutes behind)
        idx, y = indices(), truth.yahoo_index()
        if "EGX30" not in idx:
            raise RuntimeError("EGX30 missing from TradingView. No video with missing data.")
        try:
            if not force and not truth.had_session(idx["EGX30"], y, today, hist["EGX30"]):
                raise NoNewSession("The EGX30 has not moved since the last session (holiday).")
            truth.confirm_index(idx["EGX30"], y, today, hist["EGX30"], notes)
            break
        except truth.NotSettled as e:
            if k == 6:
                raise
            print(f"[truth] {e}: looking again in 3 minutes", flush=True)
            import time
            time.sleep(180)
    st = stocks("en")
    ar = {r["symbol"]: r.get("description") for r in (_safe(stocks, "ar") or [])}
    for s in st:
        s["name_ar"] = ar_name(s["name"], ar.get(s["symbol"]) or s.get("description"))

    saved_date, saved = drop_stale(st, state_dir, today)
    closes = _safe(truth.yahoo_closes, [s["name"] for s in st] + list(truth.CALENDAR)) or {}
    days = truth.sessions(closes)
    hist["EGX30"] = truth.heal(hist["EGX30"], today, days, y, notes, idx["EGX30"])
    prev_day = max([r["date"] for r in hist["EGX30"] if r["date"] < today], default="")
    by_open = truth.official_moves(st, closes, saved if saved_date == prev_day else {}, today, prev_day, notes)
    truth.keep_closes(state_dir / "closes.json", st, today, prev_day, by_open)
    for k, e in idx.items():
        h = hist.setdefault(k, [])
        truth.moves(e, h, today, (hist.get("year_end") or {}).get(k))
        hist[k] = ([r for r in h if r["date"] != today] + [{"date": today, "close": e["close"], "source": TV}])[-260:]
    traded = [s for s in st if s.get("change") is not None and s.get("close")]
    # EGX price limits make a real one-day move above ~20% very rare; bigger jumps are almost always a feed
    # glitch or a split/bonus-share adjustment. Leave those stocks out rather than show a wrong number.
    odd = [s for s in traded if abs(s["change"]) > 20]
    for s in odd:
        print(f"[collect] skipping {s['name']}: {s['change']:+.1f}% looks like a data/split error", flush=True)
    traded = [s for s in traded if abs(s["change"]) <= 20]
    liquid = [s for s in traded if (s.get("Value.Traded") or 0) >= cfg["min_value_traded_egp"] and truth.rankable(s)]
    gainers = sorted([s for s in liquid if s["change"] > 0], key=lambda s: -s["change"])[:5]
    losers = sorted([s for s in liquid if s["change"] < 0], key=lambda s: s["change"])[:5]
    most = sorted([s for s in traded if truth.rankable(s)], key=lambda s: -(s.get("Value.Traded") or 0))[:5]

    caps = [s for s in traded if s.get("market_cap_basic")]
    mcap = sum(s["market_cap_basic"] for s in caps)
    mcap_prev = sum(s["market_cap_basic"] / (1 + s["change"] / 100) for s in caps)

    sec = {}
    for s in caps:
        if not s.get("sector"):
            continue
        a = sec.setdefault(s["sector"], {"w": 0.0, "wc": 0.0, "n": 0})
        a["w"] += s["market_cap_basic"]
        a["wc"] += s["market_cap_basic"] * s["change"]
        a["n"] += 1
    sectors = sorted([{"sector": k, "change": v["wc"] / v["w"], "count": v["n"]}
                      for k, v in sec.items() if v["n"] >= 3 and v["w"] > 0], key=lambda x: -x["change"])
    heat = sorted(caps, key=lambda s: -s["market_cap_basic"])[:40]

    # Scheduled items in the next 7 days (TradingView calendar fields).
    horizon = (now + dt.timedelta(days=7)).timestamp()
    upcoming = []
    for s in traded:
        for field, kind in (("earnings_release_next_date", "earnings"), ("dividend_ex_date_upcoming", "ex-dividend")):
            ts = s.get(field)
            if ts and now.timestamp() < ts <= horizon:
                upcoming.append({"symbol": s["name"], "name": s.get("description"), "name_ar": s.get("name_ar"),
                                 "kind": kind, "date": dt.datetime.fromtimestamp(ts, CAIRO).strftime("%Y-%m-%d")})
    upcoming.sort(key=lambda u: u["date"])

    movers_news = {}
    for s in gainers[:3] + losers[:3]:
        movers_news[s["name"]] = {"en": news_for(s, "en"), "ar": news_for(s, "ar")}

    data = {
        "session_date": today,
        "fetched_at": t,
        "sources": {"market": "TradingView EGX scanner", "fx": "TradingView (FX_IDC)", "metals_global": "TradingView (TVC)",
                    "news": "Google News (last 24h)", "history": "Halan Borsa / TradingView daily closes"},
        "indices": idx,
        "breadth": {"up": sum(s["change"] > 0 for s in traded), "down": sum(s["change"] < 0 for s in traded),
                    "flat": sum(s["change"] == 0 and not s.get("stale") for s in traded)},
        "value_traded": sum((s.get("Value.Traded") or 0) for s in traded),
        "market_cap": mcap, "market_cap_change": mcap - mcap_prev,
        "gainers": gainers, "losers": losers, "most_traded": most,
        "sectors": sectors, "heatmap": [{"name": s["name"], "cap": s["market_cap_basic"], "change": s["change"]} for s in heat],
        "ticker": [{"name": s["name"], "close": s["close"], "change": s["change"]} for s in most[:5] + [x for x in st[5:20] if x in traded][:10]],
        "fx": _safe(fx), "cbe": _safe(cbe_rates), "metals": _safe(metals_global), "gold_local": _safe(gold_local),
        "news_en": _safe(news, "en") or [], "news_ar": _safe(news, "ar") or [],
        "movers_news": movers_news, "upcoming": upcoming[:6],
        "egx30_history": hist["EGX30"][-30:],
        "min_value_traded": cfg["min_value_traded_egp"],
    }
    return finish(data, state_dir, hist, notes, sf)


def finish(data, state_dir, hist, notes, stamp):
    """the last look at the numbers, then the state is saved; a day that fails is not marked as made, so it can be tried again"""
    truth.tidy(data, notes)
    correct(data, state_dir)
    data["checks"] = notes
    for n in notes:
        print("[truth]", n, flush=True)
    bad = truth.problems(data)
    if data.get("mode") == "weekly":
        bad += truth.shown_prices(data, state_dir / "closes.json")
    if bad:
        raise truth.NotSettled("; ".join(bad))
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "history.json").write_text(json.dumps(hist, indent=0))
    stamp.write_text(json.dumps({"date": data.get("review_date") or data["session_date"]}))
    return data


def build_weekly(cfg, state_dir: Path, force=False):
    """Saturday review: the week that ended at Thursday's close. Same sources as the daily video.
    Week moves are counted from the exchange's own closes (truth.py); TradingView's 1-week figure only fills gaps."""
    global NEWS_WINDOW
    now = now_cairo()
    if now.weekday() != 5 and not force:
        raise NoNewSession("The weekly review runs on Saturdays.")
    wf = state_dir / "last_weekly.json"
    if wf.exists() and not force and json.loads(wf.read_text()).get("date") == now.strftime("%Y-%m-%d"):
        raise NoNewSession("This week's review was already made (backup run).")
    NEWS_WINDOW = "7d"
    t = now.strftime("%Y-%m-%d %H:%M Cairo")
    notes, idx, y = [], indices(), truth.yahoo_index()
    if "EGX30" not in idx:
        raise RuntimeError("EGX30 missing from TradingView. No video with missing data.")
    hist_file = state_dir / "history.json"
    hist = json.loads(hist_file.read_text()) if hist_file.exists() else {"EGX30": []}
    st = stocks("en")
    closes = _safe(truth.yahoo_closes, [s["name"] for s in st] + list(truth.CALENDAR), "1mo") or {}
    yahoo, closes = closes, truth.with_ours(closes, state_dir / "closes.json")
    # the week that ended: its Sunday, and its last session (Thursday, or the day before when Thursday was a holiday)
    sun = now - dt.timedelta(days=(now.weekday() + 1) % 7 or 7)
    week_start, week_end = sun.strftime("%Y-%m-%d"), (sun + dt.timedelta(days=4)).strftime("%Y-%m-%d")
    known = sorted({d for d in truth.sessions(closes)} | {r["date"] for r in hist["EGX30"]})
    inside = [d for d in known if week_start <= d <= week_end]
    if not inside:
        raise NoNewSession("The exchange was closed all week.")
    last_day = inside[-1]
    closes = truth.fill_last(closes, yahoo, st, last_day, state_dir / "closes.json")
    keep_prices(st, state_dir, last_day)
    have = {r["date"] for r in hist["EGX30"]}
    if last_day not in have:
        hist["EGX30"].append({"date": last_day, "close": idx["EGX30"]["close"], "source": TV})
        notes.append(f"the missing close of {last_day} was filled in")
    miss = [d for d in inside[:-1] if d not in have]
    if miss:
        notes.append(f"no stored close for {', '.join(miss)}: day by day is left out")
    e30 = idx["EGX30"]
    truth.confirm_index(e30, y, last_day, hist["EGX30"], notes)
    for k, e in idx.items():
        h = hist.setdefault(k, [])
        if last_day not in {r["date"] for r in h}:
            h.append({"date": last_day, "close": e["close"], "source": TV})
        truth.moves(e, h, last_day, (hist.get("year_end") or {}).get(k))
        before = [r for r in h if r["date"] < week_start]
        # the week = this week's last close against the last close of the week before
        if before and (sun.date() - dt.date.fromisoformat(before[-1]["date"])).days <= 7:
            e["Perf.W"] = (e["close"] / before[-1]["close"] - 1) * 100
    if e30.get("Perf.W") is None:
        raise RuntimeError("EGX30 weekly change missing. No video with missing data.")
    ar = {r["symbol"]: r.get("description") for r in (_safe(stocks, "ar") or [])}
    for s in st:
        s["name_ar"] = ar_name(s["name"], ar.get(s["symbol"]) or s.get("description"))
        s["day_change"] = s.get("change")
        s["change"] = s.get("Perf.W")          # this week's move
    truth.week_moves(st, closes, week_start, last_day, notes)
    # only moves counted from real closes: the feed also lists rights and shares that last traded months ago, each with an
    # old "1 week" move (26 Dec 2026: 194 up / 51 down was shown instead of 185 / 40)
    traded = [s for s in st if s.get("change") is not None and s.get("close") and not s.get("unsure")]
    odd = [s for s in traded if abs(s["change"]) > 45]   # weekly limit-up/down streaks can reach ~40%
    for s in odd:
        print(f"[collect] skipping {s['name']}: {s['change']:+.1f}% this week looks like a data/split error", flush=True)
    traded = [s for s in traded if abs(s["change"]) <= 45]
    liquid = [s for s in traded if (s.get("Value.Traded") or 0) >= cfg["min_value_traded_egp"] and truth.rankable(s)]
    gainers = sorted([s for s in liquid if s["change"] > 0], key=lambda s: -s["change"])[:5]
    losers = sorted([s for s in liquid if s["change"] < 0], key=lambda s: s["change"])[:5]
    most = sorted([s for s in traded if truth.rankable(s)], key=lambda s: -(s.get("Value.Traded") or 0))[:5]
    caps = [s for s in traded if s.get("market_cap_basic")]
    mcap = sum(s["market_cap_basic"] for s in caps)
    mcap_prev = sum(s["market_cap_basic"] / (1 + s["change"] / 100) for s in caps)
    sec = {}
    for s in caps:
        if not s.get("sector"):
            continue
        a = sec.setdefault(s["sector"], {"w": 0.0, "wc": 0.0, "n": 0})
        a["w"] += s["market_cap_basic"]
        a["wc"] += s["market_cap_basic"] * s["change"]
        a["n"] += 1
    sectors = sorted([{"sector": k, "change": v["wc"] / v["w"], "count": v["n"]}
                      for k, v in sec.items() if v["n"] >= 3 and v["w"] > 0], key=lambda x: -x["change"])
    heat = sorted(caps, key=lambda s: -s["market_cap_basic"])[:40]
    horizon = (now + dt.timedelta(days=8)).timestamp()
    upcoming = []
    for s in traded:
        for field, kind in (("earnings_release_next_date", "earnings"), ("dividend_ex_date_upcoming", "ex-dividend")):
            ts = s.get(field)
            if ts and now.timestamp() < ts <= horizon:
                upcoming.append({"symbol": s["name"], "name": s.get("description"), "name_ar": s.get("name_ar"),
                                 "kind": kind, "date": dt.datetime.fromtimestamp(ts, CAIRO).strftime("%Y-%m-%d")})
    upcoming.sort(key=lambda u: u["date"])
    movers_news = {}
    for s in gainers[:2] + losers[:2]:
        movers_news[s["name"]] = {"en": news_for(s, "en"), "ar": news_for(s, "ar")}
    days = [] if miss else [r for r in hist["EGX30"] if week_start <= r["date"] <= last_day]
    data = {
        "mode": "weekly",
        "session_date": last_day,
        "review_date": now.strftime("%Y-%m-%d"),
        "week_start": inside[0],
        "fetched_at": t,
        "sources": {"market": "TradingView EGX scanner (1-week performance)", "fx": "TradingView (FX_IDC)",
                    "metals_global": "TradingView (TVC)", "news": "Google News (last 7 days)",
                    "history": "Halan Borsa / TradingView daily closes"},
        "indices": idx,
        "breadth": {"up": sum(s["change"] > 0 for s in traded), "down": sum(s["change"] < 0 for s in traded),
                    "flat": sum(s["change"] == 0 for s in traded)},
        "value_traded": sum((s.get("Value.Traded") or 0) for s in traded),
        "market_cap": mcap, "market_cap_change": mcap - mcap_prev,
        "gainers": gainers, "losers": losers, "most_traded": most,
        "sectors": sectors, "heatmap": [{"name": s["name"], "cap": s["market_cap_basic"], "change": s["change"]} for s in heat],
        "ticker": [{"name": s["name"], "close": s["close"], "change": s["change"]} for s in most[:5] + [x for x in st[5:20] if x in traded][:10]],
        "fx": _safe(fx), "cbe": _safe(cbe_rates), "metals": _safe(metals_global), "gold_local": _safe(gold_local),
        "news_en": _safe(news, "en") or [], "news_ar": _safe(news, "ar") or [],
        "movers_news": movers_news, "upcoming": upcoming[:6],
        "egx30_history": [r for r in hist["EGX30"] if r["date"] <= last_day][-30:],
        "week_days": days,
        "giants": [{k: s.get(k) for k in ("name", "description", "name_ar", "close", "change", "market_cap_basic")}
                   for s in heat[:8]],
        "min_value_traded": cfg["min_value_traded_egp"],
    }
    return finish(data, state_dir, hist, notes, wf)
