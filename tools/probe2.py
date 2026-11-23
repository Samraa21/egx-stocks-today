import re, requests, html
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
def snip(url, pats, n=3, w=500):
    t = requests.get(url, headers=H, timeout=30).text
    print("=====", url, len(t))
    for p in pats:
        for m in list(re.finditer(p, t))[:n]:
            s = t[max(0, m.start()-200): m.start()+w]
            s = re.sub(r"\s+", " ", s)
            print("---", p, ":", s)
snip("https://egypt.gold-price-today.com/", ["عيار 21", "عيار 24", "الفضة", "آخر تحديث"])
snip("https://www.isagha.com/", ["عيار 21", "عيار 24", "فضة"], 2)
snip("https://www.cbe.org.eg/en/economic-research/statistics/cbe-exchange-rates", ["US Dollar", "Euro"], 2, 700)
r = requests.get("https://news.google.com/rss/search?q=EGX%20OR%20%22Egyptian%20Exchange%22%20OR%20%22Egypt%20stocks%22%20when:1d&hl=en-US&gl=US&ceid=US:en", headers=H, timeout=30).text
print("===== gnews en"); print("\n".join(re.findall(r"<title>(.*?)</title>", r)[:15]))
