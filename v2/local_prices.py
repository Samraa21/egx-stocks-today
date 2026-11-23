"""Egypt local prices scraped from public pages: retail gold/silver per gram (EGP) and CBE official FX."""
import re

import requests

H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


def _get(url):
    r = requests.get(url, headers=H, timeout=30)
    r.raise_for_status()
    return r.text


def _f(s):
    return float(s.replace(",", ""))


def parse_gold_price_today():
    t = _get("https://egypt.gold-price-today.com/")
    out = {}
    m = re.search(r'"name":"سعر الذهب عيار 21 في مصر".*?"dateModified":"([^"]+)","price":"([\d.,]+)"', t)
    if m:
        out["updated"], out["k21"] = m.group(1), _f(m.group(2))
    else:
        m = re.search(r"عيار 21</span>\s*</span>\s*</td>\s*<td[^>]*>\s*<span[^>]*>([\d,.]+)", t)
        if m:
            out["k21"] = _f(m.group(1))
    m = re.search(r"عيار 24</span>\s*</td>\s*<td[^>]*>\s*<span[^>]*>([\d,.]+)", t)
    if m:
        out["k24"] = _f(m.group(1))
    if not out.get("k21") or not out.get("k24") or not (1000 < out["k21"] < out["k24"] < 100000):
        raise ValueError(f"gold-price-today parse looks wrong: {out}")
    return out


def parse_isagha():
    t = _get("https://www.isagha.com/")
    out = {}
    m = re.search(r"unit: '21', metal: 'gold'[^>]*>عيار 21</a>.*?price-figure[^>]*>([\d.,]+)<", t, re.S)
    if m:
        out["k21"] = _f(m.group(1))
    m = re.search(r'data-unit="999"[^>]*href="[^"]*silver[^"]*".*?price-figure[^>]*>([\d.,]+)<', t, re.S) or \
        re.search(r'href="[^"]*prices/silver"[^>]*data-unit="999".*?price-figure[^>]*>([\d.,]+)<', t, re.S)
    if m:
        v = _f(m.group(1))
        if 10 < v < 2000:
            out["silver999"] = v
    return out


def cbe_rates():
    t = _get("https://www.cbe.org.eg/en/economic-research/statistics/cbe-exchange-rates")
    out = {}
    for name, key in (("US Dollar", "USD"), ("Euro", "EUR")):
        m = re.search(name + r"\s*</td>\s*<td[^>]*>\s*([\d.]+)\s*</td>\s*<td[^>]*>\s*([\d.]+)", t)
        if m:
            out[key] = {"buy": float(m.group(1)), "sell": float(m.group(2))}
    if "USD" not in out:
        raise ValueError("CBE USD rate not found")
    return out
