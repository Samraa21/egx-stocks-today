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

H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120 Safari/537.36"}
CAIRO = ZoneInfo("Africa/Cairo")
TV = "TradingView"
INDEX_TICKERS = {"EGX30": "EGX:EGX30", "EGX70 EWI": "EGX:EGX70EWI", "EGX100 EWI": "EGX:EGX100EWI"}
IDX_COLS = ["name", "close", "change", "change_abs", "open", "high", "low",
            "Perf.W", "Perf.1M", "Perf.YTD", "price_52_week_high", "price_52_week_low"]
STK_COLS = ["name", "description", "close", "change", "change_abs", "volume", "Value.Traded",
            "market_cap_basic", "sector", "Perf.W", "earnings_release_next_date",
            "dividend_ex_date_upcoming"]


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


EG_WORDS = ["egypt", "egx", "cairo", "cbe", "egyptian", "pound", "مصر", "البورصة", "المصري", "المركزي", "الجنيه"]
SKIP_WORDS = ["football", "match", "سعر الذهب", "اسعار الذهب", "أسعار الذهب", "horoscope", "boeing", "flightradar",
              "sgx:", "guide", "roadmap", "students develop", "مباراة", "الدوري"]
SKIP_SOURCES = ["Global Advisory Experts", "Simply Wall St", "Flightradar24", "ad-hoc-news.de"]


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
            if lang == "en" and not (h["source"] or "").isascii():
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
        if all(k in h["title"].lower() for k in keys):
            return h
    return None


def drop_stale(st, state_dir, today):
    """23 Dec 2026: the feed keeps an untraded stock's last move and volume, so stocks that did not trade were counted as
    risers and fallers. Same close and same volume as at the last session = it did not trade today: no move, no value."""
    f = state_dir / "last_prices.json"
    old = json.loads(f.read_text()) if f.exists() else {}
    base = old.get("prev") if old.get("date") == today else old.get("rows")
    rows = {s["symbol"]: [s.get("close"), s.get("volume")] for s in st}
    n = 0
    for s in st:
        if not s.get("volume") or (base and base.get(s["symbol"]) == rows[s["symbol"]]):
            s.update({"stale": True, "change_abs": 0, "Value.Traded": 0})
            if s.get("change") is not None:
                s["change"] = 0
            n += 1
    f.write_text(json.dumps({"date": today, "rows": rows, "prev": base or {}}, separators=(",", ":")))
    print(f"[collect] {n} of {len(st)} stocks did not trade today" + ("" if base else " (no earlier session saved yet)"), flush=True)


def correct(D, state_dir):
    """numbers checked against the exchange by hand: state/corrections/<date>.json, {"breadth": .., "value_traded": ..,
    "stocks": {ticker: {"change": .., "change_abs": ..}}}"""
    f = state_dir / "corrections" / f"{D['session_date']}.json"
    if not f.exists():
        return D
    fix = json.loads(f.read_text())
    for k in ("breadth", "value_traded"):
        if k in fix:
            D[k] = fix[k]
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
    """a remake of the same day: the numbers stay, the headlines are fetched again (now with the closing ones), and
    today's prices are saved so the next session can tell which stocks did not trade"""
    if D.get("mode") or D["session_date"] != now_cairo().strftime("%Y-%m-%d"):
        return D
    st = _safe(stocks, "en")
    if st:
        drop_stale(st, state_dir, D["session_date"])
    correct(D, state_dir)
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

    idx = indices()
    if "EGX30" not in idx:
        raise RuntimeError("EGX30 missing from TradingView. No video with missing data.")
    st = stocks("en")
    ar = {r["symbol"]: r.get("description") for r in (_safe(stocks, "ar") or [])}
    for s in st:
        s["name_ar"] = ar_name(s["name"], ar.get(s["symbol"]) or s.get("description"))

    fp = [idx["EGX30"]["close"]] + [s["close"] for s in st[:15]]
    if sf.exists() and not force:
        if json.loads(sf.read_text()).get("fingerprint") == fp:
            raise NoNewSession("Data unchanged since the last run (holiday / no session).")

    drop_stale(st, state_dir, now.strftime("%Y-%m-%d"))
    traded = [s for s in st if s.get("change") is not None and s.get("close")]
    # EGX price limits make a real one-day move above ~20% very rare; bigger jumps are almost always a feed
    # glitch or a split/bonus-share adjustment. Leave those stocks out rather than show a wrong number.
    odd = [s for s in traded if abs(s["change"]) > 20]
    for s in odd:
        print(f"[collect] skipping {s['name']}: {s['change']:+.1f}% looks like a data/split error", flush=True)
    traded = [s for s in traded if abs(s["change"]) <= 20]
    liquid = [s for s in traded if (s.get("Value.Traded") or 0) >= cfg["min_value_traded_egp"]]
    gainers = sorted([s for s in liquid if s["change"] > 0], key=lambda s: -s["change"])[:5]
    losers = sorted([s for s in liquid if s["change"] < 0], key=lambda s: s["change"])[:5]
    most = sorted(traded, key=lambda s: -(s.get("Value.Traded") or 0))[:5]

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

    hist_file = state_dir / "history.json"
    hist = json.loads(hist_file.read_text()) if hist_file.exists() else {"EGX30": []}
    # Before the 10:00 Cairo open, the feed still shows the previous session's close.
    sess = now
    if now.hour < 10:
        sess = now - dt.timedelta(days=1)
        while sess.weekday() in (4, 5):
            sess -= dt.timedelta(days=1)
    today = sess.strftime("%Y-%m-%d")
    h30 = [r for r in hist.get("EGX30", []) if r["date"] != today]
    h30.append({"date": today, "close": idx["EGX30"]["close"], "source": TV})
    hist["EGX30"] = h30[-120:]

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
    state_dir.mkdir(parents=True, exist_ok=True)
    hist_file.write_text(json.dumps(hist, indent=0))
    sf.write_text(json.dumps({"fingerprint": fp, "date": today}))
    return correct(data, state_dir)


def build_weekly(cfg, state_dir: Path, force=False):
    """Saturday review: the week that ended at Thursday's close. Same sources as the daily video.
    Week moves use TradingView's 1-week performance (Perf.W) at Thursday's close."""
    global NEWS_WINDOW
    now = now_cairo()
    if now.weekday() != 5 and not force:
        raise NoNewSession("The weekly review runs on Saturdays.")
    wf = state_dir / "last_weekly.json"
    if wf.exists() and not force and json.loads(wf.read_text()).get("date") == now.strftime("%Y-%m-%d"):
        raise NoNewSession("This week's review was already made (backup run).")
    NEWS_WINDOW = "7d"
    t = now.strftime("%Y-%m-%d %H:%M Cairo")
    idx = indices()
    if "EGX30" not in idx or idx["EGX30"].get("Perf.W") is None:
        raise RuntimeError("EGX30 weekly change missing from TradingView. No video with missing data.")
    st = stocks("en")
    ar = {r["symbol"]: r.get("description") for r in (_safe(stocks, "ar") or [])}
    for s in st:
        s["name_ar"] = ar_name(s["name"], ar.get(s["symbol"]) or s.get("description"))
        s["day_change"] = s.get("change")
        s["change"] = s.get("Perf.W")          # this week's move
    traded = [s for s in st if s.get("change") is not None and s.get("close")]
    odd = [s for s in traded if abs(s["change"]) > 45]   # weekly limit-up/down streaks can reach ~40%
    for s in odd:
        print(f"[collect] skipping {s['name']}: {s['change']:+.1f}% this week looks like a data/split error", flush=True)
    traded = [s for s in traded if abs(s["change"]) <= 45]
    liquid = [s for s in traded if (s.get("Value.Traded") or 0) >= cfg["min_value_traded_egp"]]
    gainers = sorted([s for s in liquid if s["change"] > 0], key=lambda s: -s["change"])[:5]
    losers = sorted([s for s in liquid if s["change"] < 0], key=lambda s: s["change"])[:5]
    most = sorted(traded, key=lambda s: -(s.get("Value.Traded") or 0))[:5]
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
    hist_file = state_dir / "history.json"
    hist = json.loads(hist_file.read_text()) if hist_file.exists() else {"EGX30": []}
    thu = now - dt.timedelta(days=(now.weekday() - 3) % 7)              # the Thursday that ended the week
    week_start = (thu - dt.timedelta(days=5)).strftime("%Y-%m-%d")     # Saturday before
    days = [r for r in hist.get("EGX30", []) if r["date"] >= week_start]
    # the index's week = Thursday's close against the last close of the week before, from the stored daily closes
    # (TradingView's 1-week figure can start a day off); without both closes, TradingView's figure stays
    e30, before = idx["EGX30"], [r for r in hist.get("EGX30", []) if r["date"] < week_start and r.get("close")]
    if before and days and (dt.date.fromisoformat(week_start) - dt.date.fromisoformat(before[-1]["date"])).days <= 7:
        e30["Perf.W"] = (e30["close"] / before[-1]["close"] - 1) * 100
    data = {
        "mode": "weekly",
        "session_date": thu.strftime("%Y-%m-%d"),
        "review_date": now.strftime("%Y-%m-%d"),
        "week_start": (thu - dt.timedelta(days=4)).strftime("%Y-%m-%d"),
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
        "egx30_history": hist["EGX30"][-30:],
        "week_days": days,
        "giants": [{k: s.get(k) for k in ("name", "description", "name_ar", "close", "change", "market_cap_basic")}
                   for s in heat[:8]],
        "min_value_traded": cfg["min_value_traded_egp"],
    }
    state_dir.mkdir(parents=True, exist_ok=True)
    wf.write_text(json.dumps({"date": now.strftime("%Y-%m-%d")}))
    return data
