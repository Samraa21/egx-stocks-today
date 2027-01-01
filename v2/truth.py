"""Is it really what happened today? (23 Dec 2026, Mr Samra: fix it once, not one new mistake a day.)

Checks the day's numbers against a second free source and against our own stored closes BEFORE anything is voiced:
  EGX30            TradingView and Yahoo Finance must show the same close; until they do, wait, and never make a video
  previous close   TradingView keeps a thin stock's LAST TRADE; the exchange's close is an average, so its percent moves
                   were wrong (FNAR, 23 Dec: -5.53% instead of -6.23%). Yahoo carries the exchange's own close: on
                   23 Dec 2026 it equalled the official reference price of 189 traded stocks out of 189. It lacks about
                   30 stocks, so the opening price is used where it proves equal to those closes (opens_are_closes)
  week and month   counted from the stored daily closes (TradingView's "1 week" starts on another day)
  stored closes    a day the pipeline missed is filled in, so "day by day" and "last 30 sessions" have no holes
Every function works when Yahoo can't be reached: our own stored closes are used, and D["checks"] says so.
"""
import datetime as dt
import json
import re
import time
from zoneinfo import ZoneInfo

import requests

CAIRO = ZoneInfo("Africa/Cairo")
H = {"User-Agent": "Mozilla/5.0"}         # Yahoo turns some longer browser names away ("Too Many Requests")
HOSTS = ("query1.finance.yahoo.com", "query2.finance.yahoo.com")
CALENDAR = ("COMI", "TMGH", "ETEL", "SWDY", "HRHO")       # traded every session: their dates are the exchange's calendar
IDX_TOL, PREV_ODD = 0.0005, 0.05
TICKER = re.compile(r"^[A-Z]{3,5}$")                        # rights issues and unlisted lines have ISIN-like codes


class NotSettled(RuntimeError):
    """the sources do not agree (yet): no video with a number we can't confirm"""


def _get(path, **params):
    for k in range(4):
        try:
            r = requests.get(f"https://{HOSTS[k % 2]}{path}", params=params, headers=H, timeout=30)
            if r.ok:
                return r.json()
            print(f"[truth] Yahoo Finance answered {r.status_code}, try {k + 1} of 4", flush=True)
        except (requests.RequestException, ValueError) as e:
            print(f"[truth] Yahoo Finance: {type(e).__name__}, try {k + 1} of 4", flush=True)
        time.sleep(2 * (k + 1))
    return None


def _day(ts):
    return dt.datetime.fromtimestamp(ts, CAIRO).strftime("%Y-%m-%d")


def yahoo_index():
    """{date, close, prev} of the EGX30 on Yahoo, or None"""
    try:
        m = _get("/v8/finance/chart/%5ECASE30", range="1d", interval="1d")["chart"]["result"][0]["meta"]
        return {"date": _day(m["regularMarketTime"]), "close": float(m["regularMarketPrice"]),
                "prev": float(m["chartPreviousClose"]), "days": yahoo_index_days()}
    except (TypeError, KeyError, IndexError, ValueError):
        return None


def yahoo_index_days():
    """{date: EGX30 close} from the hourly prices, which carry their own date"""
    try:
        r = _get("/v8/finance/chart/%5ECASE30", range="5d", interval="1h")["chart"]["result"][0]
        return {_day(t): float(c) for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c}
    except (TypeError, KeyError, IndexError, ValueError):
        return {}


def yahoo_closes(tickers, rng="5d"):
    """{ticker: {date: official close}}; only days the stock traded"""
    out, tk = {}, [t for t in tickers if TICKER.match(t)]
    for i in range(0, len(tk), 20):
        j = _get("/v8/finance/spark", symbols=",".join(t + ".CA" for t in tk[i:i + 20]), range=rng, interval="1d")
        if j is None and not out:
            break                  # Yahoo is not answering at all: don't wait for every batch
        for k, v in (j or {}).items():
            if isinstance(v, dict) and v.get("close"):
                out[k.split(".")[0]] = {_day(t): c for t, c in zip(v.get("timestamp") or [], v["close"]) if c}
    return out


def sessions(closes):
    """the exchange's trading days in this window (Yahoo), oldest first"""
    n = {}
    for t in CALENDAR:
        for d in closes.get(t) or {}:
            n[d] = n.get(d, 0) + 1
    return sorted(d for d, k in n.items() if k >= 2)


# ---------------------------------------------------------------- the index
def confirm_index(e, y, today, hist, notes):
    """the EGX30 of today: raises NotSettled when the two sources differ"""
    if y and y["date"] == today:
        if abs(e["close"] - y["close"]) / y["close"] > IDX_TOL:
            raise NotSettled(f"EGX30 is {e['close']:,.1f} on TradingView but {y['close']:,.1f} on Yahoo Finance")
        notes.append(f"EGX30 close confirmed by Yahoo Finance ({y['close']:,.1f})")
    else:
        notes.append("EGX30 close not confirmed: Yahoo Finance had no figure for today")
    if not (e["low"] * 0.999 <= e["close"] <= e["high"] * 1.001):
        raise NotSettled(f"EGX30 close {e['close']} is outside today's range {e['low']}-{e['high']}")
    if abs(e["change"]) > 12:
        raise NotSettled(f"EGX30 move {e['change']:.1f}% is not plausible")


def had_session(e, y, today, hist):
    """False on a public holiday. The old test (prices unchanged) failed when TradingView touched up one old price."""
    old = [r for r in hist if r["date"] < today]
    same = bool(old) and abs(e["close"] - old[-1]["close"]) < 0.11
    if y and y["date"] == today and not same:
        return True
    if y and y["date"] == today and same:
        raise NotSettled("TradingView still shows the last session's EGX30")
    return not same


def heal(hist, today, days, y, notes, e=None):
    """fill in the last session if the pipeline missed it, and keep its exact close. 27 Dec 2026: Yahoo's "previous close"
    was still Wednesday's on a Sunday, so a right Thursday close was replaced and the day's move came out as -0.18%
    instead of -0.09%. Now no single source decides: a close counts only when two of them agree on it."""
    old = [r for r in hist if r["date"] < today]
    prev_day = max((d for d in days if d < today), default=None)
    if not y or y["date"] != today or not prev_day:
        return hist
    row = next((r for r in old if r["date"] == prev_day), None)
    votes = {"TradingView": e["close"] - e["change_abs"] if e and e.get("change_abs") is not None else None,
             "Yahoo Finance": (y.get("days") or {}).get(prev_day), "Yahoo Finance's previous close": y["prev"]}
    votes = {k: v for k, v in votes.items() if v}
    if row:
        votes = {"our stored close": row["close"], **votes}

    def near(a, b):
        return abs(a - b) / b <= IDX_TOL
    right = next((v for k, v in votes.items() if any(near(v, w) for j, w in votes.items() if j != k)), None)
    said = ", ".join(f"{k} {v:,.1f}" for k, v in votes.items())
    if right is None:
        raise NotSettled(f"no two sources agree on the EGX30 close of {prev_day}: {said}")
    if row is None:
        hist = sorted(hist + [{"date": prev_day, "close": right, "source": "Yahoo Finance"}], key=lambda r: r["date"])
        notes.append(f"the missing close of {prev_day} was filled in ({said})")
    elif not near(row["close"], right):
        notes.append(f"stored close of {prev_day} corrected to {right:,.1f} ({said})")
        row["close"] = right
    elif not all(near(v, right) for v in votes.values()):
        notes.append(f"the EGX30 close of {prev_day} is {right:,.1f}; one source had another figure ({said})")
    return hist


def moves(e, hist, today, year_end=None):
    """day, 1 week, 1 month, year to date from the stored closes (what the viewer can check), else TradingView's"""
    d0 = dt.date.fromisoformat(today)
    old = [r for r in hist if r["date"] < today and r.get("close")]
    if not old:
        return
    if (d0 - dt.date.fromisoformat(old[-1]["date"])).days <= 4 and abs(e["close"] - e["change_abs"] - old[-1]["close"]) / old[-1]["close"] > IDX_TOL:
        e["change_abs"] = e["close"] - old[-1]["close"]
        e["change"] = e["change_abs"] / old[-1]["close"] * 100

    def base(limit, slack):
        r = next((r for r in reversed(old) if r["date"] <= limit.isoformat()), None)
        return r["close"] if r and (limit - dt.date.fromisoformat(r["date"])).days <= slack else None
    m = d0.replace(day=1) - dt.timedelta(days=1)
    month = m.replace(day=min(d0.day, m.day))
    for key, b in (("Perf.W", base(d0 - dt.timedelta(days=7), 6)), ("Perf.1M", base(month, 6)),
                   ("Perf.YTD", (year_end or {}).get(str(d0.year - 1)) or base(dt.date(d0.year - 1, 12, 31), 6))):
        if b:
            e[key] = (e["close"] / b - 1) * 100
    for key, fn, col in (("price_52_week_high", max, "high"), ("price_52_week_low", min, "low")):
        if e.get(key) and e.get(col):
            e[key] = fn(e[key], e[col])


# ---------------------------------------------------------------- the stocks
def opens_are_closes(st, closes, saved, last_session, notes):
    """Just after the close TradingView shows the exchange's previous close as each stock's opening price, also for the 30 or
    so that Yahoo does not have (HBCO and QNBE, 24 Dec 2026: right for all 236 traded stocks). Later it can be a real opening
    price, so it is used only when it equals the closes it can be checked against."""
    own = {t: v[0] for t, v in saved.items() if v and v[0]}
    for name, need, ref in (("Yahoo Finance", 0.9, lambda s: (closes.get(s["name"]) or {}).get(last_session)),
                            ("our stored closes", 0.6, lambda s: own.get(s["symbol"]))):
        pairs = [(s["open"], ref(s)) for s in st if not s.get("stale") and s.get("open") and ref(s)]
        if len(pairs) >= 50:
            good = sum(abs(o - r) <= max(r * 2e-4, 6e-4) for o, r in pairs)
            notes.append(f"opening prices equal the previous close on {name} for {good} of {len(pairs)} stocks")
            return good >= need * len(pairs)
    return False


def official_moves(st, closes, saved, today, last_session, notes):
    """each traded stock's move against the exchange's own previous close. saved = our prices from the last close."""
    fixed, odd, guess = [], [], []
    by_open = opens_are_closes(st, closes, saved, last_session, notes)
    for s in st:
        if s.get("stale") or not s.get("close") or s.get("change") is None:
            continue
        ys = {d: c for d, c in (closes.get(s["name"]) or {}).items() if d < today}
        yd = max(ys, default=None)
        own = saved.get(s["symbol"])
        prev = (s["open"] if by_open and s.get("open") else ys[yd] if yd and yd == last_session
                else own[0] if own and own[0] else ys.get(yd))
        if not prev:
            continue
        if not by_open and closes and yd != last_session:
            guess.append(s["name"])                # only a last trade to count from: the percent can be a little off
        tv_prev = s["close"] / (1 + s["change"] / 100)
        if abs(prev / tv_prev - 1) > PREV_ODD:     # a split, bonus shares or a dividend: which one is right is not certain
            odd.append(s["name"])
            s["unsure"] = True
            continue
        ch = (s["close"] / prev - 1) * 100
        ch = 0 if abs(ch) < 0.005 else ch
        if abs(ch - s["change"]) > 0.02:
            fixed.append(f"{s['name']} {s['change']:+.2f}% -> {ch:+.2f}%")
        s["change"], s["change_abs"] = ch, s["close"] - prev
    notes.append(f"previous closes: {len(fixed)} moves corrected to the exchange's own close"
                 + (f" ({', '.join(fixed[:8])})" if fixed else ""))
    if guess:
        notes.append(f"previous close not on Yahoo Finance, counted from our own last price: {len(guess)} ({', '.join(guess[:12])})")
    if odd:
        notes.append(f"left out of the rankings, price adjusted or unclear: {', '.join(odd[:12])}")
    return by_open


def rankable(s):
    """only ordinary shares whose move is certain may be named as a mover"""
    return bool(TICKER.match(s["name"])) and not s.get("unsure")


def keep_closes(f, st, today, last_session, by_open):
    """our own list of official closes, stock by stock, for the ones Yahoo does not have (state/closes.json, 25 sessions)"""
    c = json.loads(f.read_text()) if f.exists() else {}
    live = [s for s in st if not s.get("stale") and s.get("close") and TICKER.match(s["name"])]
    if by_open and last_session:
        old = c.setdefault(last_session, {})
        old.update({s["name"]: s["open"] for s in live if s.get("open")})
    c[today] = {s["name"]: s["close"] for s in live}
    f.write_text(json.dumps({d: c[d] for d in sorted(c)[-25:]}, separators=(",", ":")))


def with_ours(closes, f):
    """Yahoo's closes, and ours for the stocks it does not have or has wrong (ORAS, 26 Dec 2026: Yahoo said 71.05, a real
    close was 729.32, so the weekly review showed a wrong price and no move)"""
    kept = json.loads(f.read_text()) if f.exists() else {}
    wrong = set()
    for t, c in closes.items():              # only the newest shared day counts: Yahoo adjusts older ones after a split
        d = max((d for d in c if (kept.get(d) or {}).get(t)), default=None)
        if d and abs(c[d] / kept[d][t] - 1) > 0.02:
            wrong.add(t)
    out = {t: c for t, c in closes.items() if t not in wrong}
    for d, row in kept.items():
        for t, v in row.items():
            if t not in closes or t in wrong:
                out.setdefault(t, {})[d] = v
    return out


def fill_last(closes, yahoo, st, last_day, f):
    """a week whose last day was never made (28-31 Dec 2026, no voice credits): for stocks that only our own list has, the
    week would silently end at the last stored day. The feed still shows the week's last close on Friday and Saturday."""
    kept = json.loads(f.read_text()) if f.exists() else {}
    if last_day not in kept:
        for s in st:
            c = closes.get(s["name"])
            if c and c is not yahoo.get(s["name"]) and last_day not in c and s.get("close"):
                c[last_day] = s["close"]
    return closes


def shown_prices(D, f):
    """weekly review: every price on screen must be that day's own stored close"""
    ours = (json.loads(f.read_text()) if f.exists() else {}).get(D["session_date"]) or {}
    bad = {f"{s['name']} {s['close']} is not its close of {ours[s['name']]}"
           for key in ("gainers", "losers", "most_traded", "ticker", "giants") for s in D.get(key) or []
           if ours.get(s["name"]) and abs(s["close"] / ours[s["name"]] - 1) > 0.005}
    return sorted(bad)


def week_moves(st, closes, week_start, last_day, notes):
    """weekly review: each stock's week = its last close of the week against its last close before it (exchange closes)"""
    n, calendar, unknown = 0, sessions(closes), []
    for s in st:
        c = closes.get(s["name"]) or {}
        before = [d for d in c if d < week_start]
        inside = [d for d in c if week_start <= d <= last_day]
        if not before:
            unknown.append(s)
            continue
        a = c[max(before)]
        b = c[max(inside)] if inside else a
        ch = (b / a - 1) * 100
        if s.get("change") is not None and abs(ch - s["change"]) > 25:     # a split inside the week
            s["unsure"] = True
            continue
        s["change"], s["close"] = 0 if abs(ch) < 0.005 else ch, b
        if last_day in calendar and last_day not in c:
            s["Value.Traded"] = 0                 # it did not trade on the week's last session
        n += 1
    if n >= 50:             # the feed's own "1 week" starts on another day (HBCO, 24 Dec 2026: -1.5% instead of -4.8%)
        for s in unknown:
            s["unsure"] = True
    notes.append(f"weekly moves of {n} stocks counted from the exchange's own closes")


# ---------------------------------------------------------------- the rest of the data
def tidy(D, notes):
    """a section with a number that can't be right is left out, never shown"""
    g = D.get("gold_local")
    if g and abs(g["k24"] / g["k21"] - 24 / 21) > 0.03:
        D["gold_local"] = g = None
        notes.append("local gold left out: 21 and 24 karat do not match")
    fx, cbe, mt = D.get("fx") or {}, D.get("cbe") or {}, D.get("metals") or {}
    for k in ("USD", "EUR"):
        m, o = fx.get(k + "EGP"), cbe.get(k)
        if o and not o["buy"] <= o["sell"] < o["buy"] * 1.03:
            cbe.pop(k)
            notes.append(f"{k} official rate left out: buy and sell do not fit")
        elif m and o and abs(m["close"] / o["sell"] - 1) > 0.04:
            fx.pop(k + "EGP")
            notes.append(f"{k} market rate left out: too far from the Central Bank's")
    usd = (cbe.get("USD") or {}).get("sell") or (fx.get("USDEGP") or {}).get("close")
    if g and usd and (mt.get("gold") or {}).get("close"):
        world = mt["gold"]["close"] / 31.1035 * usd
        if not 0.85 < g["k24"] / world < 1.2:
            D["gold_local"] = g = None
            notes.append("local gold left out: too far from the world price")
    if g and g.get("silver999") and usd and (mt.get("silver") or {}).get("close"):
        if not 0.7 < g["silver999"] / (mt["silver"]["close"] / 31.1035 * usd) < 1.6:
            g.pop("silver999")
            notes.append("local silver left out: too far from the world price")
    D["fx"], D["cbe"], D["metals"] = fx or None, cbe or None, mt or None


def problems(D):
    """what must be true of any day's numbers; a non-empty list stops the day before a word is voiced"""
    out, e, b = [], D["indices"]["EGX30"], D["breadth"]
    week = D.get("mode") == "weekly"
    d = dt.date.fromisoformat(D["session_date"])
    if d.weekday() in (4, 5):
        out.append(f"{d} is not a trading day")
    if b["up"] + b["down"] < 80 or b["up"] + b["down"] + b["flat"] > 320:
        out.append(f"rising and falling stocks don't add up: {b}")
    if not 3e8 < D["value_traded"] < 8e10:
        out.append(f"value traded {D['value_traded']:,.0f} is not plausible")
    if len(D.get("most_traded") or []) < 3:
        out.append("fewer than 3 traded stocks")
    if not week and abs((e["close"] - e["change_abs"]) * (1 + e["change"] / 100) - e["close"]) > e["close"] * 0.0005:
        out.append("EGX30 close, points and percent don't fit together")
    for key, sign in (("gainers", 1), ("losers", -1)):
        ch = [s["change"] * sign for s in D.get(key) or []]
        if any(c <= 0 for c in ch) or ch != sorted(ch, reverse=True):
            out.append(f"{key} are not in order")
        if any(not s.get("close") or not s.get("name") for s in D.get(key) or []):
            out.append(f"a stock in {key} has no price or name")
    h = D.get("egx30_history") or []
    if not week and len(h) > 1 and abs((e["close"] / h[-2]["close"] - 1) * 100 - e["change"]) > 0.03:
        out.append(f"the EGX30 move {e['change']:+.2f}% does not fit the stored close of {h[-2]['date']}")
    if not h or h[-1]["date"] != D["session_date"] or [r["date"] for r in h] != sorted({r["date"] for r in h}):
        out.append("the stored daily closes don't end with this session")
    elif abs(h[-1]["close"] - e["close"]) > e["close"] * 0.0005:
        out.append("the last stored close is not this session's")
    return out
