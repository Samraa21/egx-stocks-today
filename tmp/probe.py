"""Which of the apps' own public, documented addresses answer from GitHub (no sign-in, no key, named honestly)."""
import re
import requests
H = {"User-Agent": "egx-upload-check/1.0"}
CH = "UCwJWwHzAp_wdjPxj3TLMUBQ"


def g(name, url, n=300, **p):
    r = requests.get(url, params=p, headers=H, timeout=30)
    print("\n###", name, r.status_code, len(r.text))
    print(r.text[:n])
    return r.text


t = g("yt feed", "https://www.youtube.com/feeds/videos.xml", 2500, channel_id=CH)
ids = re.findall(r"<yt:videoId>(.*?)<", t)
print(ids, re.findall(r"<published>(.*?)<", t))
t = g("yt playlist feed", "https://www.youtube.com/feeds/videos.xml", 200, playlist_id="PLNbQjZ0tdNVM")
print(re.findall(r"<yt:videoId>(.*?)<", t))
for v in ids[:2] + ["6IlflkNEk3A"]:
    g("yt oembed", "https://www.youtube.com/oembed", 700, format="json", url=f"https://www.youtube.com/watch?v={v}")
    for f in ("maxresdefault", "hqdefault", "oardefault"):
        r = requests.get(f"https://i.ytimg.com/vi/{v}/{f}.jpg", headers=H, timeout=20)
        print(f, r.status_code, len(r.content))
g("tiktok oembed", "https://www.tiktok.com/oembed", 1200, url="https://www.tiktok.com/@egxstockstoday/video/7722512437576011030")
