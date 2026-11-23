"""Step 1b: real headlines from the last 24 hours (Google News RSS), used for the "why" part.

Rules: only headlines that actually name the company are kept, and the video says
"in today's news" with the source, never "this is why" as a fact.
"""
import re
import urllib.parse
import xml.etree.ElementTree as ET

import requests

STOP = {"egypt", "egyptian", "company", "co", "for", "and", "the", "group", "holding", "holdings",
        "investment", "investments", "bank", "s.a.e", "sae", "of",
        "مصر", "المصرية", "شركة", "للاستثمار", "القابضة", "بنك", "و", "ال"}


def _keywords(name):
    words = [w for w in re.split(r"[\s\-\.,()]+", (name or "").lower()) if len(w) > 2 and w not in STOP]
    return words[:2]


def headlines(query, lang="ar", limit=5):
    hl, gl, ceid = ("ar", "EG", "EG:ar") if lang == "ar" else ("en", "EG", "EG:en")
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(f"{query} when:1d")
           + f"&hl={hl}&gl={gl}&ceid={ceid}")
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception:
        return []
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        source = (item.findtext("source") or "").strip()
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3].strip()
        out.append({"title": title, "source": source, "link": item.findtext("link")})
        if len(out) >= limit:
            break
    return out


def news_for_stock(stock, lang):
    name = stock.get("name_ar") if lang == "ar" else stock.get("description")
    keys = _keywords(name)
    if not keys:
        return None
    for h in headlines(f"\"{keys[0]}\" البورصة" if lang == "ar" else f"\"{keys[0]}\" EGX", lang):
        if any(k in h["title"].lower() for k in keys):
            return h
    return None


def collect(snapshot, lang):
    found = []
    for s in (snapshot["gainers"][:2] + snapshot["losers"][:2]):
        h = news_for_stock(s, lang)
        if h:
            found.append({"symbol": s["name"], "stock": s, **h})
    return found
