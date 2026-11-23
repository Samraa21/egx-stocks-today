import json, requests, sys
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
def show(name, fn):
    try:
        out = fn()
        print(f"OK   {name}: {str(out)[:600]}")
    except Exception as e:
        print(f"FAIL {name}: {e!r}"[:300])
def tv_idx():
    cols = ["name","close","change","change_abs","open","high","low","Perf.W","Perf.1M","Perf.YTD","Perf.Y","price_52_week_high","price_52_week_low"]
    r = requests.post("https://scanner.tradingview.com/egypt/scan", json={"symbols":{"tickers":["EGX:EGX30","EGX:EGX70EWI","EGX:EGX100EWI"]},"columns":cols}, headers=H, timeout=30); r.raise_for_status(); return r.json()
def tv_stock():
    cols = ["name","close","change","Value.Traded","market_cap_basic","sector","Perf.W","Perf.1M","earnings_release_next_date","dividend_ex_date_upcoming","dividends_yield","price_earnings_ttm"]
    r = requests.post("https://scanner.tradingview.com/egypt/scan", json={"filter":[{"left":"type","operation":"equal","right":"stock"}],"columns":cols,"sort":{"sortBy":"Value.Traded","sortOrder":"desc"},"range":[0,3]}, headers=H, timeout=30); r.raise_for_status(); return r.json()
def tv_fx():
    r = requests.post("https://scanner.tradingview.com/forex/scan", json={"symbols":{"tickers":["FX_IDC:USDEGP","FX_IDC:EUREGP","TVC:GOLD","TVC:SILVER","FX_IDC:XAUEGP","FX_IDC:XAGEGP"]},"columns":["name","close","change","change_abs"]}, headers=H, timeout=30); r.raise_for_status(); return r.json()
def tv_cfd():
    r = requests.post("https://scanner.tradingview.com/cfd/scan", json={"symbols":{"tickers":["TVC:GOLD","TVC:SILVER","OANDA:XAUUSD","OANDA:XAGUSD"]},"columns":["name","close","change"]}, headers=H, timeout=30); r.raise_for_status(); return r.json()
def yahoo(sym, rng="1mo", itv="1d"):
    def f():
        r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval={itv}", headers=H, timeout=30); r.raise_for_status()
        res = r.json()["chart"]["result"][0]; q = res["indicators"]["quote"][0]["close"]
        return len(q), q[-3:], res["meta"].get("regularMarketPrice")
    return f
def get(url):
    def f():
        r = requests.get(url, headers=H, timeout=30); r.raise_for_status(); return r.status_code, len(r.text), r.text[:200].replace("\n"," ")
    return f
show("tv indices", tv_idx); show("tv stocks", tv_stock); show("tv forex", tv_fx); show("tv cfd", tv_cfd)
for s in ["^CASE30", "EGP=X", "EUREGP=X", "GC=F", "SI=F"]:
    show("yahoo "+s, yahoo(s))
show("yahoo CASE30 intraday", yahoo("^CASE30", "1d", "5m"))
for u in ["https://egypt.gold-price-today.com/", "https://www.isagha.com/", "https://www.goldpricez.com/eg/gram", "https://www.cbe.org.eg/en/economic-research/statistics/cbe-exchange-rates",
          "https://news.google.com/rss/search?q=%D8%A7%D9%84%D8%A8%D9%88%D8%B1%D8%B5%D8%A9%20%D8%A7%D9%84%D9%85%D8%B5%D8%B1%D9%8A%D8%A9%20when:1d&hl=ar&gl=EG&ceid=EG:ar",
          "https://www.egx.com.eg/en/homepage.aspx", "https://www.arabfinance.com/en", "https://english.mubasher.info/countries/eg"]:
    show(u, get(u))
