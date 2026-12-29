import io, sys, base64, requests
sys.path.insert(0, "v2")
import audit, publish
from PIL import Image
from pathlib import Path
def pic(u):
    r = requests.get(u, headers=audit.UA, timeout=30); return Image.open(io.BytesIO(r.content)).convert("RGB") if r.ok else Image.new("RGB",(9,16))
def mid(im):
    w = im.height * 9 // 16; x = (im.width - w) // 2; return im.crop((x, 0, x + w, im.height))
def sc(a, b, wide=False): return round(sum(x*y for x, y in zip(audit.shape(a, wide), audit.shape(b, wide))), 3)
publish.download_pack(52114062962, "/tmp/a"); publish.download_pack(51969337972, "/tmp/b")
print("=====")
posts, _ = audit.seen_youtube(); rows = []
for d in ("/tmp/a", "/tmp/b"):
    want = [w for w in audit.wanted(Path(d)) if w["app"] == "youtube"]; got, _ = audit.pair(want, posts)
    for i, w in enumerate(want):
        if i not in got: continue
        o = Image.open(w["cover"]).convert("RGB"); v = got[i]["id"]
        if w["kind"] == "long":
            m = pic(f"https://i.ytimg.com/vi/{v}/maxresdefault.jpg"); print(w["kind"], w["lang"], sc(o, m, True))
            if d == "/tmp/b": L = [o.resize((480,270)), m.resize((480,270))]
            continue
        m, f = mid(pic(f"https://i.ytimg.com/vi/{v}/maxresdefault.jpg")), pic(f"https://i.ytimg.com/vi/{v}/oardefault.jpg")
        wrong = max(sc(Image.open(x["cover"]), m) for x in want if x is not w and x["kind"] != "long")
        print(w["kind"], w["lang"], "middle of maxres", sc(o, m), "best wrong", wrong, "| oardefault", sc(o, f))
        rows.append((o, m, f))
S = Image.new("RGB", (len(rows)*110, 3*194+274))
for k, r in enumerate(rows):
    for j, im in enumerate(r): S.paste(im.resize((108, 192)), (k*110, j*194))
S.paste(L[0], (0, 584)); S.paste(L[1], (490, 584))
b = io.BytesIO(); S.save(b, "JPEG", quality=70); t = base64.b64encode(b.getvalue()).decode()
for i in range(0, len(t), 500): print("B64" + t[i:i+500])
