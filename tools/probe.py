"""One-off: check which data sources answer from GitHub's servers."""
import json, re, requests
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 Chrome/124 Safari/537.36",
     "Accept-Language": "en-US,en;q=0.9,ar;q=0.8"}
def show(name, url, method="get", body=None, pat=None, n=400):
    try:
        r = requests.request(method, url, headers={**H, "Content-Type": "application/json"} if body else H,
                             data=json.dumps(body) if body else None, timeout=25)
        t = r.text
        print(f"\n### {name} -> {r.status_code} len={len(t)}")
        if pat:
            for m in list(re.finditer(pat, t))[:4]:
                print("  ...", re.sub(r"\s+", " ", t[max(0, m.start()-150):m.end()+250]))
        else:
            print("  ", re.sub(r"\s+", " ", t[:n]))
    except Exception as e:
        print(f"\n### {name} -> ERROR {e}")

Y = "https://query1.finance.yahoo.com/v8/finance/chart/"
for s, q in [("^CASE30", "interval=5m&range=1d"), ("EGP=X", "interval=1d&range=1mo"), ("EUREGP=X", "interval=1d&range=5d"),
             ("GC=F", "interval=1d&range=5d"), ("SI=F", "interval=1d&range=5d")]:
    try:
        r = requests.get(Y + requests.utils.quote(s) + "?" + q, headers=H, timeout=25)
        res = r.json()["chart"]["result"][0]
        ts = res.get("timestamp") or []
        c = res["indicators"]["quote"][0]["close"]
        print(f"\n### yahoo {s} -> {r.status_code} pts={len(ts)} meta={ {k: res['meta'].get(k) for k in ('regularMarketPrice','chartPreviousClose','regularMarketTime','currency')} } last={c[-3:] if c else None}")
    except Exception as e:
        print(f"\n### yahoo {s} -> ERROR {e} {getattr(r,'status_code','')}")

show("tv forex", "https://scanner.tradingview.com/forex/scan", "post",
     {"symbols": {"tickers": ["FX_IDC:USDEGP", "FX_IDC:EUREGP"]}, "columns": ["close", "change", "change_abs"]})
show("tv cfd metals", "https://scanner.tradingview.com/cfd/scan", "post",
     {"symbols": {"tickers": ["TVC:GOLD", "TVC:SILVER", "OANDA:XAUUSD", "OANDA:XAGUSD"]}, "columns": ["close", "change", "change_abs"]})
show("tv egypt mcap+sector", "https://scanner.tradingview.com/egypt/scan", "post",
     {"columns": ["name", "close", "change", "market_cap_basic", "sector", "Value.Traded"], "range": [0, 3],
      "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}})
show("tv EGX30 intraday-ish", "https://scanner.tradingview.com/egypt/scan", "post",
     {"symbols": {"tickers": ["EGX:EGX30"]}, "columns": ["close", "open", "high", "low", "change", "change_abs", "change|5", "change|15", "change|60"]})
show("gold egypt 1", "https://egypt.gold-price-today.com/", pat=r"21")
show("gold isagha", "https://market.isagha.com/prices", pat=r"21")
show("gold edahab", "https://edahabapp.com/", pat=r"21")
show("gold goldbullioneg", "https://goldbullioneg.com/%D8%A3%D8%B3%D8%B9%D8%A7%D8%B1-%D8%A7%D9%84%D8%B0%D9%87%D8%A8/", pat=r"21")
show("cbe rates", "https://www.cbe.org.eg/en/economic-research/statistics/exchange-rates", pat=r"US Dollar")
show("egx home", "https://www.egx.com.eg/en/homepage.aspx", pat=r"(Foreign|Arab|Egyptian)")
show("egx market summary", "https://www.egx.com.eg/en/MarketSummary.aspx", pat=r"(Foreign|Arab)")
show("arabfinance", "https://www.arabfinance.com/en/news", pat=r"EGX30")
show("gnews", "https://news.google.com/rss/search?q=%D8%A7%D9%84%D8%A8%D9%88%D8%B1%D8%B5%D8%A9+%D8%A7%D9%84%D9%85%D8%B5%D8%B1%D9%8A%D8%A9+when:1d&hl=ar&gl=EG&ceid=EG:ar", pat=r"<title>")
