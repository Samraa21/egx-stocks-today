import io, json, requests
from PIL import Image
H = {"User-Agent": "egx-upload-check/1.0"}
for v in ("4wlNtkrL3EY", "MAryP7Lz2Cs", "B506KHwB8RY", "ZMnAHJbf2fE", "6IlflkNEk3A", "W4tRu-gMePw", "zzzzzzzzzzz"):
    r = requests.get("https://www.youtube.com/oembed", params={"format": "json", "url": "https://www.youtube.com/watch?v=" + v}, headers=H, timeout=30)
    print("oembed", v, r.status_code, r.text[:200])
    for f in ("maxresdefault", "hqdefault", "oardefault", "sddefault"):
        r = requests.get(f"https://i.ytimg.com/vi/{v}/{f}.jpg", headers=H, timeout=20)
        im = Image.open(io.BytesIO(r.content)).convert("L") if r.ok else None
        print("  ", f, r.status_code, len(r.content), im and im.size)
        if im and f in ("oardefault", "maxresdefault"):
            t = im.resize((36, 20) if im.width > im.height else (18, 32))
            print("   ", "".join(" .:-=+*#%@"[p * 9 // 255] for p in t.getdata()))
for v in ("7722512437576011030", "7722512437576011031"):
    r = requests.get("https://www.tiktok.com/oembed", params={"url": "https://www.tiktok.com/@egxstockstoday/video/" + v}, headers=H, timeout=30)
    print("tiktok", r.status_code, r.text[:1500])
    try:
        im = Image.open(io.BytesIO(requests.get(r.json()["thumbnail_url"], headers=H, timeout=30).content)); print("thumb", im.size)
    except Exception as e: print("no thumb", type(e).__name__)
