"""Step 1: get REAL end-of-day data for the Egyptian Exchange.

Source: TradingView's public market scanner (the same data its EGX screener shows).
Nothing here is estimated or invented: every number in the video comes from this file's output.
"""
import json
import datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

SCAN_URL = "https://scanner.tradingview.com/egypt/scan"
HEADERS = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
STOCK_COLS = ["name", "description", "close", "change", "change_abs", "volume",
              "Value.Traded", "market_cap_basic", "sector"]
INDEX_COLS = ["name", "description", "close", "change", "change_abs"]
INDEX_TICKERS = {"EGX30": "EGX:EGX30", "EGX70": "EGX:EGX70EWI", "EGX100": "EGX:EGX100EWI"}
CAIRO = ZoneInfo("Africa/Cairo")


class NoNewSession(Exception):
    """Raised when there is no fresh trading session to report (weekend, holiday, stale data)."""


def _post(payload):
    r = requests.post(SCAN_URL, data=json.dumps(payload), headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json().get("data", [])


def fetch_stocks(lang="en"):
    payload = {
        "filter": [{"left": "type", "operation": "equal", "right": "stock"}],
        "columns": STOCK_COLS,
        "sort": {"sortBy": "Value.Traded", "sortOrder": "desc"},
        "range": [0, 500],
        "options": {"lang": lang},
    }
    rows = []
    for item in _post(payload):
        row = dict(zip(STOCK_COLS, item["d"]))
        row["symbol"] = item["s"]
        rows.append(row)
    return rows


def fetch_indices():
    payload = {"symbols": {"tickers": list(INDEX_TICKERS.values())}, "columns": INDEX_COLS}
    by_ticker = {item["s"]: dict(zip(INDEX_COLS, item["d"])) for item in _post(payload)}
    out = {}
    for label, ticker in INDEX_TICKERS.items():
        if ticker in by_ticker and by_ticker[ticker].get("close") is not None:
            out[label] = by_ticker[ticker]
    return out


def build_snapshot(cfg, state_dir: Path, force=False):
    now = dt.datetime.now(CAIRO)
    # EGX trades Sunday (6) to Thursday (3) in Python's weekday numbering.
    if now.weekday() in (4, 5) and not force:
        raise NoNewSession(f"{now:%A} is not an EGX trading day.")

    stocks = fetch_stocks("en")
    ar_names = {r["symbol"]: r.get("description") for r in fetch_stocks("ar")}
    indices = fetch_indices()
    if "EGX30" not in indices:
        raise RuntimeError("Could not get the EGX30 index from the data source. Not making a video with missing data.")

    # Freshness guard: if the numbers are identical to the last run, the market didn't trade.
    fingerprint = [indices["EGX30"]["close"]] + [s["close"] for s in stocks[:15]]
    state_file = state_dir / "last_snapshot.json"
    if state_file.exists() and not force:
        last = json.loads(state_file.read_text())
        if last.get("fingerprint") == fingerprint:
            raise NoNewSession("Data is unchanged since the last video (holiday or no session).")

    for s in stocks:
        s["name_ar"] = ar_names.get(s["symbol"]) or s.get("description")

    traded = [s for s in stocks if s.get("change") is not None and s.get("close")]
    liquid = [s for s in traded if (s.get("Value.Traded") or 0) >= cfg["min_value_traded_egp"]]
    n = cfg["movers_count"]
    gainers = sorted([s for s in liquid if s["change"] > 0], key=lambda s: s["change"], reverse=True)[:n]
    losers = sorted([s for s in liquid if s["change"] < 0], key=lambda s: s["change"])[:n]
    most_traded = sorted(traded, key=lambda s: s.get("Value.Traded") or 0, reverse=True)[:n]

    # Sector moves, weighted by market cap (derived only from the stock rows above).
    sectors = {}
    for s in traded:
        sec, cap = s.get("sector"), s.get("market_cap_basic")
        if not sec or not cap:
            continue
        a = sectors.setdefault(sec, {"w": 0.0, "wc": 0.0, "count": 0})
        a["w"] += cap
        a["wc"] += cap * s["change"]
        a["count"] += 1
    sector_moves = sorted(
        [{"sector": k, "change": v["wc"] / v["w"], "count": v["count"]}
         for k, v in sectors.items() if v["count"] >= 3 and v["w"] > 0],
        key=lambda x: x["change"], reverse=True)

    snapshot = {
        "session_date": now.strftime("%Y-%m-%d"),
        "fetched_at_cairo": now.strftime("%Y-%m-%d %H:%M"),
        "source": "TradingView EGX market scanner (scanner.tradingview.com)",
        "indices": indices,
        "breadth": {
            "up": sum(1 for s in traded if s["change"] > 0),
            "down": sum(1 for s in traded if s["change"] < 0),
            "unchanged": sum(1 for s in traded if s["change"] == 0),
        },
        "value_traded_total": sum((s.get("Value.Traded") or 0) for s in traded),
        "gainers": gainers,
        "losers": losers,
        "most_traded": most_traded,
        "sector_best": sector_moves[:1],
        "sector_worst": sector_moves[-1:] if len(sector_moves) > 1 else [],
        "min_value_traded_for_movers": cfg["min_value_traded_egp"],
    }
    state_dir.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps({"fingerprint": fingerprint, "date": snapshot["session_date"]}))
    return snapshot
