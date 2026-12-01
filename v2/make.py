"""EGX Stocks Today v2: daily 5-7 min review video (EN + AR voice), 3 Shorts each, thumbnail, SRT, YouTube text.

  python v2/make.py            normal daily run
  python v2/make.py --force    run even if it looks like a holiday / unchanged data
  python v2/make.py --data X   use an existing data.json (no collection; for testing)
  python v2/make.py --silent   no TTS (silent audio of estimated length; for offline tests)
"""
import asyncio
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import anim  # noqa: E402
import script  # noqa: E402

FPS = 30
INTRO = 54          # frames of entrance animation per scene
BEAT = 12           # frames per highlight transition
PAD = 0.6           # silence after each scene (s)
VOICES = {"en": "en-US-AndrewNeural", "ar": "ar-EG-ShakirNeural"}
RATE = {"en": "+4%", "ar": "+5%"}   # calm voices; length is kept under 6:30 by cutting words, not speeding up
MAX_SECS = 390      # 6:30 per review video
SEG_TITLE = {"hook": "Intro", "overview": "Market overview", "drivers": "What moved the market",
             "movers": "Top gainers & losers", "liquidity": "Most traded, sectors & heatmap",
             "egp": "The Egyptian pound", "gold": "Gold & silver", "watch": "What to watch", "outro": "Outro"}
SEG_TITLE_AR = {"hook": "المقدمة", "overview": "نظرة على السوق", "drivers": "إيه اللي حرك السوق",
                "movers": "الأكثر ارتفاعاً وانخفاضاً", "liquidity": "الأكثر تداولاً والقطاعات وخريطة السوق",
                "egp": "الجنيه المصري", "gold": "الدهب والفضة", "watch": "نتابع إيه", "outro": "الختام"}


def ff():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + " ".join(map(str, cmd))[:400] + "\n" + r.stderr[-1500:])
    return r


def dur(path):
    out = subprocess.run([ff(), "-i", str(path)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", out)
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def clean(t):
    return script.cut(t).replace("¦", "")


def beat_fracs(t):
    """position of each ¦ marker as a fraction of the cleaned text"""
    t = script.cut(t)
    out, n = [], 0
    L = len(clean(t)) or 1
    for i, ch in enumerate(t):
        if ch == "¦":
            out.append((i - n) / L)
            n += 1
    return out


def tts(text, lang, path, silent=False):
    """single scene, blocking (used for tests)"""
    return tts_many([(text, lang, path)], silent)[0]


def tts_many(jobs, silent=False, workers=6):
    """voice many scenes at once (both languages in parallel). jobs = [(text, lang, path)]; returns durations.
    The free voice service often drops a request; each one retries on its own, so one bad line no longer
    holds up all the others."""
    if silent:
        out = []
        for text, lang, path in jobs:
            secs = max(3.0, len(text.split()) / (2.5 if lang == "en" else 1.9))
            run([ff(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{secs:.2f}",
                 "-c:a", "libmp3lame", str(path)])
            out.append(dur(path))
        return out
    import edge_tts
    sem = asyncio.Semaphore(workers)

    async def one(text, lang, path):
        async with sem:
            for attempt in range(10):
                try:
                    await asyncio.wait_for(edge_tts.Communicate(text, VOICES[lang], rate=RATE[lang]).save(str(path)), 90)
                    if path.exists() and path.stat().st_size > 1000:
                        return
                except Exception as e:
                    print(f"[tts] {lang} {path.name} retry {attempt + 1}: {type(e).__name__}", flush=True)
                await asyncio.sleep(1.5 + attempt)
            raise RuntimeError(f"TTS failed for {lang} {path.name}")

    async def go():
        await asyncio.gather(*(one(*j) for j in jobs))
    asyncio.run(go())
    return [dur(j[2]) for j in jobs]


def render_frames(scenes, label, work):
    """unique frames per scene: intro sequence + one transition sequence per beat"""
    t0 = time.time()
    for i, sc in enumerate(scenes):
        nb = min(sc["en"].count("¦"), sc["ar"].count("¦"))
        d = work / f"s{i:02d}"
        d.mkdir(parents=True, exist_ok=True)
        for f in range(INTRO):
            anim.draw(sc, label, (f + 1) / INTRO).save(d / f"i{f:03d}.jpg", quality=93)
        for b in range(nb):
            for f in range(BEAT):
                anim.draw(sc, label, 1.0, b, (f + 1) / BEAT).save(d / f"b{b:02d}_{f:02d}.jpg", quality=93)
        sc["_nb"] = nb
    bake_transitions(scenes, work)
    print(f"[render] frames done in {time.time() - t0:.0f}s")


TF = 15  # transition frames (0.5 s) blended over the start of each scene


def bake_transitions(scenes, work):
    """the first TF intro frames of every scene (after the first) also show the previous scene leaving:
    a fade, slide or push that changes from scene to scene and from day to day"""
    import random
    from PIL import Image
    rnd = random.Random(str(work))
    for i in range(1, len(scenes)):
        prev = work / f"s{i - 1:02d}"
        nb = scenes[i - 1]["_nb"]
        last = Image.open(prev / (f"b{nb - 1:02d}_{BEAT - 1:02d}.jpg" if nb else f"i{INTRO - 1:03d}.jpg")).convert("RGB")
        kind = rnd.choice(["fade", "slideleft", "slideup", "push", "fade", "zoom"])
        d = work / f"s{i:02d}"
        Wd, Hd = last.size
        for f in range(TF):
            a = ease_io((f + 1) / (TF + 1))
            new = Image.open(d / f"i{f:03d}.jpg").convert("RGB")
            if kind == "fade":
                fr = Image.blend(last, new, a)
            elif kind == "slideleft":
                fr = new.copy(); fr.paste(last, (-int(Wd * a), 0))
            elif kind == "slideup":
                fr = new.copy(); fr.paste(last, (0, -int(Hd * a)))
            elif kind == "push":
                fr = Image.new("RGB", last.size); fr.paste(last, (-int(Wd * a), 0)); fr.paste(new, (Wd - int(Wd * a), 0))
            else:  # zoom: old picture grows and fades
                s = 1 + 0.15 * a
                z = last.resize((int(Wd * s), int(Hd * s)))
                z = z.crop(((z.width - Wd) // 2, (z.height - Hd) // 2, (z.width - Wd) // 2 + Wd, (z.height - Hd) // 2 + Hd))
                fr = Image.blend(z, new, a)
            fr.save(d / f"i{f:03d}.jpg", quality=93)


def ease_io(x):
    return x * x * (3 - 2 * x)


END_SECS = 15.0     # outro held long enough for YouTube end-screen elements (needs 5-20 s)


def slot(sc, d):
    """seconds this scene occupies in the finished video"""
    return max(d + PAD, END_SECS) if sc["kind"] == "outro" else d + PAD


def timeline(scenes, lang, work, audio_durs):
    """one concat list for the whole video; returns list, per-scene lengths, total, scene start times"""
    lines, lens, starts, T = [], [], [], 0.0
    fdt = 1 / FPS
    last = None
    for i, sc in enumerate(scenes):
        d = work / f"s{i:02d}"
        total = slot(sc, audio_durs[i])
        starts.append(T)
        t = 0.0
        for f in range(INTRO):
            lines += [f"file '{d / f'i{f:03d}.jpg'}'", f"duration {fdt:.5f}"]
            t += fdt
        last = d / f"i{INTRO - 1:03d}.jpg"
        fr = beat_fracs(sc[lang])[: sc["_nb"]]
        for bb, frac in enumerate(fr):
            at = max(t, frac * audio_durs[i] - 0.15)
            if at > t:
                lines += [f"file '{last}'", f"duration {at - t:.4f}"]
                t = at
            for f in range(BEAT):
                lines += [f"file '{d / f'b{bb:02d}_{f:02d}.jpg'}'", f"duration {fdt:.5f}"]
                t += fdt
            last = d / f"b{bb:02d}_{BEAT - 1:02d}.jpg"
        if total > t:
            lines += [f"file '{last}'", f"duration {total - t:.4f}"]
            t = total
        lens.append(t)
        T += t
    lines.append(f"file '{last}'")
    p = work / f"list_{lang}.txt"
    p.write_text("\n".join(lines))
    return p, lens, T, starts


def build_audio(lang, work, lens):
    parts = []
    for i, L in enumerate(lens):
        src = work / f"{lang}_{i:02d}.mp3"
        out = work / f"{lang}_{i:02d}.wav"
        run([ff(), "-y", "-loglevel", "error", "-i", str(src), "-af", "apad", "-t", f"{L:.4f}",
             "-ar", "48000", "-ac", "2", str(out)])
        parts.append(out)
    lst = work / f"alist_{lang}.txt"
    lst.write_text("\n".join(f"file '{p}'" for p in parts))
    out = work / f"audio_{lang}.wav"
    run([ff(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)])
    return out


def glow_png(work):
    """soft light that drifts across the picture, so nothing on screen is ever fully still"""
    from PIL import Image, ImageDraw, ImageFilter
    p = work / "glow.png"
    if not p.exists():
        g = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([150, 150, 750, 750], fill=(167, 139, 250, 34))
        g.filter(ImageFilter.GaussianBlur(120)).save(p)
    return p


def encode(lst, lens, audio, ticker_png, ticker_w, out, total, seed):
    """slow camera drift (direction changes every scene), drifting light, progress bar, scrolling ticker, voice"""
    import random
    rnd = random.Random(seed)
    xs, ys, T = [], [], 0.0
    for L in lens:
        dx, dy = rnd.choice([(1, 0), (-1, 0), (1, 1), (-1, 1), (1, -1), (-1, -1), (0, 1)])
        x0, y0 = (38 if dx < 0 else 0 if dx > 0 else 19), (20 if dy < 0 else 0 if dy > 0 else 10)
        g = f"between(t\\,{T:.3f}\\,{T + L:.3f})"
        xs.append(f"{g}*({x0}+{dx * 38}*(t-{T:.3f})/{L:.3f})")
        ys.append(f"{g}*({y0}+{dy * 20}*(t-{T:.3f})/{L:.3f})")
        T += L
    X = "min(38\\,max(0\\," + "+".join(xs) + "))"
    Y = "min(20\\,max(0\\," + "+".join(ys) + "))"
    glow = glow_png(Path(str(audio)).parent)
    flt = (f"[0:v]fps={FPS},crop=1920:{anim.TICKER_Y}:0:0,scale=1958:1020,crop=1920:{anim.TICKER_Y}:x='{X}':y='{Y}',"
           f"pad=1920:1080:0:0:color=0x080810,format=rgb24[base];[1:v]format=rgba[g];"
           f"[base][g]overlay=x='-450+2370*mod(t/23\\,1)':y='120+260*sin(t/7)':shortest=1[lit];"
           f"[2:v]format=rgba[t];[lit][t]overlay=x='-mod(t*110\\,{ticker_w})':y={anim.TICKER_Y}:shortest=1,"
           f"drawbox=x=0:y=0:w='iw*t/{total:.3f}':h=6:color=0xFACC15@0.9:t=fill,format=yuv420p[v]")
    run([ff(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-loop", "1", "-framerate", str(FPS), "-i", str(glow),
         "-loop", "1", "-framerate", str(FPS), "-i", str(ticker_png), "-i", str(audio),
         "-filter_complex", flt, "-map", "[v]", "-map", "3:a", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "superfast", "-crf", "21", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])


def srt_time(s):
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def make_srt(scenes, lang, durs, starts, out):
    n, rows = 1, []
    for i, sc in enumerate(scenes):
        text = clean(sc[lang])
        sents = [s.strip() for s in re.split(r"(?<=[.!?؟])\s+", text) if s.strip()]
        chunks = []
        for s in sents:
            words = s.split()
            while words:
                chunks.append(" ".join(words[:14]))
                words = words[14:]
        L = sum(len(c) for c in chunks) or 1
        t = starts[i]
        for c in chunks:
            d = durs[i] * len(c) / L
            rows.append(f"{n}\n{srt_time(t)} --> {srt_time(t + d)}\n{c}\n")
            n += 1
            t += d
    out.write_text("\n".join(rows), encoding="utf-8")


def chapters(scenes, starts, lang):
    seen, out = set(), []
    for sc, st in zip(scenes, starts):
        seg = sc["segment"]
        if seg in seen:
            continue
        seen.add(seg)
        st = 0 if not out else st
        name = (SEG_TITLE if lang == 'en' else SEG_TITLE_AR)[seg]
        out.append(f"{int(st // 60)}:{int(st % 60):02d} {name}")
    return out


def thumbnail(D, R, out):
    from PIL import Image, ImageDraw
    e = D["indices"]["EGX30"]
    c = e["change"]
    img = anim.background().convert("RGB").resize((1280, 720))
    d = ImageDraw.Draw(img, "RGBA")
    d.text((50, 40), "EGX STOCKS TODAY", font=anim.F(46, "x"), fill=anim.WHITE)
    d.text((50, 100), script.dlabel(D["session_date"], "en").upper(), font=anim.F(30, "b"), fill=anim.ACC)
    head = ("EGX30 RALLIES" if c >= 1 else "EGX30 EDGES UP" if c > 0 else "EGX30 SLIDES" if c <= -1
            else "EGX30 DIPS" if c < 0 else "EGX30 FLAT")
    d.text((50, 190), head, font=anim.F(96, "x"), fill=anim.WHITE)
    s = f"{anim.arrow(c)} {abs(c):.2f}%"
    f = anim.F(170, "d")
    w = d.textlength(s, font=f) + 80
    d.rounded_rectangle([50, 330, 50 + w, 560], 60, fill=anim.col(c))
    d.text((50 + w / 2, 445), s, font=f, fill=(12, 12, 24), anchor="mm")
    d.text((50, 600), f"Close {R.n(e['close'])} · gainers, losers, EGP & gold", font=anim.F(34, "b"), fill=anim.MUTED)
    img.save(out)


SHORT_GROUPS = [("EGX30 TODAY", ["hook", "egx30"]), ("TOP GAINERS", ["gainers"]), ("EGP · GOLD · SILVER", ["fx", "gold"])]


def short_frames(scenes, label, work):
    """vertical frames for every scene a Short may use (rendered once, shared by both voices)"""
    import anim_v
    t0 = time.time()
    kinds = [s["kind"] for s in scenes]
    for title, ks in SHORT_GROUPS:
        for k in ks:
            if k not in kinds:
                continue
            i = kinds.index(k)
            sc = scenes[i]
            d = work / f"v{i:02d}"
            d.mkdir(parents=True, exist_ok=True)
            for f in range(INTRO):
                anim_v.draw_v(sc, title, label, (f + 1) / INTRO).save(d / f"i{f:03d}.jpg", quality=92)
            for bb in range(sc["_nb"]):
                for f in range(BEAT):
                    anim_v.draw_v(sc, title, label, 1.0, bb, (f + 1) / BEAT).save(d / f"b{bb:02d}_{f:02d}.jpg", quality=92)
    print(f"[render] vertical Shorts frames done in {time.time() - t0:.0f}s", flush=True)


def shorts(scenes, lang, starts, durs, long_video, D, out_dir, work):
    """native 9:16 Shorts: own vertical layout, same voice lines as the long video"""
    kinds = [s["kind"] for s in scenes]
    made = []
    fdt = 1 / FPS
    for gi, (title, ks) in enumerate(SHORT_GROUPS, 1):
        idx = [kinds.index(k) for k in ks if k in kinds]
        if not idx:
            continue
        sel = [idx[0]]
        for j in idx[1:]:
            if sum(durs[k] + PAD for k in sel) + durs[j] + PAD <= 59:
                sel.append(j)
        length = min(59.0, sum(durs[k] + PAD for k in sel))
        if length < 15:
            continue
        lines, alines = [], []
        for i in sel:
            sc, d = scenes[i], work / f"v{i:02d}"
            total, t = durs[i] + PAD, 0.0
            for f in range(INTRO):
                lines += [f"file '{d / f'i{f:03d}.jpg'}'", f"duration {fdt:.5f}"]
                t += fdt
            last = d / f"i{INTRO - 1:03d}.jpg"
            for bb, frac in enumerate(beat_fracs(sc[lang])[: sc["_nb"]]):
                at = max(t, frac * durs[i] - 0.15)
                if at > t:
                    lines += [f"file '{last}'", f"duration {at - t:.4f}"]
                    t = at
                for f in range(BEAT):
                    lines += [f"file '{d / f'b{bb:02d}_{f:02d}.jpg'}'", f"duration {fdt:.5f}"]
                    t += fdt
                last = d / f"b{bb:02d}_{BEAT - 1:02d}.jpg"
            if total > t:
                lines += [f"file '{last}'", f"duration {total - t:.4f}"]
            src = work / f"{lang}_{i:02d}.mp3"
            wav = work / f"short_{lang}_{i:02d}.wav"
            run([ff(), "-y", "-loglevel", "error", "-i", str(src), "-af", "apad", "-t", f"{max(total, t):.4f}",
                 "-ar", "48000", "-ac", "2", str(wav)])
            alines.append(f"file '{wav}'")
        lines.append(f"file '{last}'")
        vl = work / f"short_{lang}_{gi}.txt"
        vl.write_text("\n".join(lines))
        al = work / f"short_{lang}_{gi}_a.txt"
        al.write_text("\n".join(alines))
        out = out_dir / "shorts" / f"{lang.upper()}_{gi}.mp4"
        out.parent.mkdir(exist_ok=True)
        flt = (f"[0:v]fps={FPS},scale=1112:1978,crop=1080:1920:x='32*t/{length:.2f}':y='58-58*t/{length:.2f}',"
               f"format=yuv420p[v];[1:a]afade=t=out:st={max(0, length - 0.6):.2f}:d=0.6[a]")
        run([ff(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(vl),
             "-f", "concat", "-safe", "0", "-i", str(al),
             "-filter_complex", flt, "-map", "[v]", "-map", "[a]", "-t", f"{length:.3f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k",
             "-movflags", "+faststart", str(out)])
        made.append((out, title, length))
    return made


def yt_text(D, R, lang, chaps, total, short_list):
    e = D["indices"]["EGX30"]
    date_en = script.dlabel(D["session_date"], "en")
    date_ar = script.dlabel(D["session_date"], "ar")
    g = (D.get("gainers") or [None])[0]
    lo = (D.get("losers") or [None])[0]
    if lang == "en":
        title = f"EGX30 {R.p(e['change'])} | Egyptian Stock Market Daily Review | {date_en}"
        desc = [f"Daily review of the Egyptian Exchange (EGX), {date_en}.",
                f"EGX30 closed at {R.n(e['close'])} ({R.p(e['change'])})."]
        if g:
            desc.append(f"Top gainer: {g['name']} {R.p(g['change'])} · Top loser: {lo['name']} {R.p(lo['change'])}" if lo else "")
        desc += ["", "Chapters:"] + chaps + ["",
                 "Sources: TradingView (EGX prices, indices, sectors, FX, global metals), Central Bank of Egypt (official FX), "
                 "egypt.gold-price-today.com and isagha.com (local gold/silver), Google News (headlines, last 24h), "
                 "Halan Borsa (EGX30 history).",
                 f"Data fetched {D['fetched_at']}.",
                 "Not investment advice. This video shows data only.",
                 "The voiceover is AI-generated (synthetic voice).",
                 "", "#EGX30 #EgyptStocks #EGX #EgyptianStockMarket #البورصة_المصرية"]
        tags = "EGX30, Egyptian stock market, EGX, Egypt stocks, stock market today, Egyptian Exchange, EGP, gold price Egypt"
    else:
        title = f"البورصة المصرية اليوم | إيجي إكس 30 {R.p(e['change'])} | {date_ar}"
        desc = [f"المراجعة اليومية للبورصة المصرية، {date_ar}.",
                f"إيجي إكس 30 أغلق عند {R.n(e['close'])} ({R.p(e['change'])})."]
        desc += ["", "الفصول:"] + chaps + ["",
                 "المصادر: تريدنج فيو (الأسعار والمؤشرات والقطاعات والعملات والمعادن العالمية)، البنك المركزي المصري (السعر الرسمي)، "
                 "egypt.gold-price-today.com و isagha.com (الدهب والفضة محلياً)، أخبار جوجل (آخر 24 ساعة)، حالا بورصة (تاريخ المؤشر).",
                 f"وقت سحب البيانات {D['fetched_at']}.",
                 "رصد للأرقام وليس توصية بالبيع أو الشراء.",
                 "التعليق الصوتي مولد بالذكاء الاصطناعي.",
                 "", "#البورصة_المصرية #EGX30 #البورصة_اليوم #الأسهم_المصرية"]
        tags = "البورصة المصرية, البورصة النهاردة, EGX30, الأسهم المصرية, ملخص البورصة, الدولار, سعر الدهب"
    txt = (f"=== LONG VIDEO ({int(total // 60)}:{int(total % 60):02d}) ===\nTITLE:\n{title}\n\nDESCRIPTION:\n"
           + "\n".join(x for x in desc if x is not None) + f"\n\nTAGS:\n{tags}\n\n"
           "Tick YouTube's 'altered or synthetic content' box (AI voice).\n")
    for p, t, length in short_list:
        st = f"{t.title()} | EGX30 {R.p(e['change'])} | {date_en} #shorts" if lang == "en" else \
             f"البورصة المصرية اليوم | {t} | {date_ar} #shorts"
        txt += f"\n=== SHORT {p.name} ({length:.0f}s) ===\nTITLE:\n{st}\nDESCRIPTION:\n" + \
               ("Full daily review on the channel. Not investment advice. AI voice." if lang == "en"
                else "المراجعة الكاملة على القناة. ليست توصية. صوت بالذكاء الاصطناعي.") + "\n"
    return txt


def main():
    args = sys.argv[1:]
    cfg = json.loads((ROOT / "config.json").read_text())
    silent = "--silent" in args
    if "--data" in args:
        D = json.loads(Path(args[args.index("--data") + 1]).read_text())
    else:
        import collect
        try:
            D = collect.build(cfg, ROOT / "state", force="--force" in args)
        except collect.NoNewSession as e:
            print("No video today:", e)
            return
    out = ROOT / "videos" / D["session_date"]
    work = out / "_work"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    (out / "data.json").write_text(json.dumps(D, ensure_ascii=False, indent=1))

    scenes, R = script.build(D)
    bad = script.check_numbers([s["en"] for s in scenes] + [s["ar"] for s in scenes], R)
    if bad:
        raise RuntimeError(f"Number check FAILED, nothing rendered: {bad[:5]}")
    print(f"[check] all numbers in both scripts trace to data.json ({len(scenes)} scenes)")

    label = script.dlabel(D["session_date"], "en")
    render_frames(scenes, label, work)
    short_frames(scenes, label, work)
    tick, tw = anim.ticker_strip(D["ticker"])
    tick_p = work / "ticker.png"
    tick.save(tick_p)

    report = {}
    langs = ("en", "ar")
    t0 = time.time()
    for sc in scenes:
        sc["_full"] = {lang: sc[lang] for lang in langs}
        for lang in langs:
            sc[lang] = script.cut(sc[lang])
    jobs = [(clean(s[lang]), lang, work / f"{lang}_{i:02d}.mp3") for lang in langs for i, s in enumerate(scenes)]
    res = tts_many(jobs, silent)
    durs_all = {lang: res[k * len(scenes):(k + 1) * len(scenes)] for k, lang in enumerate(langs)}
    for lang in langs:
        # too long? drop optional sentences (least important first) and re-voice only the scenes that changed
        for level in "abcde":
            total = sum(slot(sc, d) for sc, d in zip(scenes, durs_all[lang]))
            if total <= MAX_SECS:
                break
            changed = []
            for i, sc in enumerate(scenes):
                new = script.cut(sc["_full"][lang], level)
                if new != sc[lang]:
                    sc[lang] = new
                    changed.append(i)
            if changed:
                print(f"[{lang}] {total:.0f}s is over 6:30, cutting optional lines (level {level}) in {len(changed)} scenes", flush=True)
                nd = tts_many([(clean(scenes[i][lang]), lang, work / f"{lang}_{i:02d}.mp3") for i in changed], silent)
                for i, d in zip(changed, nd):
                    durs_all[lang][i] = d
        print(f"[{lang}] voice length {sum(slot(sc, d) for sc, d in zip(scenes, durs_all[lang])):.0f}s", flush=True)
    print(f"[tts] all voice lines done in {time.time() - t0:.0f}s", flush=True)
    for lang in ("en", "ar"):
        (out / f"script_{lang.upper()}.md").write_text(
            "\n\n".join(f"## {s['kind']}\n{clean(s[lang])}" for s in scenes), encoding="utf-8")

    def build_lang(lang):
        t1 = time.time()
        durs = durs_all[lang]
        lst, lens, total, starts = timeline(scenes, lang, work, durs)
        audio = build_audio(lang, work, lens)
        video = out / f"review_{lang.upper()}.mp4"
        encode(lst, lens, audio, tick_p, tw, video, total, seed=D["session_date"] + lang)
        make_srt(scenes, lang, durs, starts, out / f"review_{lang.upper()}.srt")
        sh = shorts(scenes, lang, starts, durs, video, D, out, work)
        chaps = chapters(scenes, starts, lang)
        (out / f"youtube_{lang}.txt").write_text(yt_text(D, R, lang, chaps, total, sh), encoding="utf-8")
        ok = 300 <= total <= MAX_SECS + 15
        print(f"[{lang}] review {total / 60:.2f} min ({'OK' if ok else 'OUTSIDE 5:00-6:30'}), "
              f"{len(sh)} shorts, encoded in {time.time() - t1:.0f}s", flush=True)
        return {"seconds": round(total, 1), "in_5_to_6m30": ok, "shorts": [(p.name, round(l, 1)) for p, _, l in sh]}

    for lang in langs:  # one at a time: the GitHub runner (2 CPUs, 7 GB) gets killed if both encode together
        report[lang] = build_lang(lang)
    thumbnail(D, R, out / "thumbnail.png")
    (out / "report.json").write_text(json.dumps(report, indent=1))
    shutil.rmtree(work, ignore_errors=True)
    e = D["indices"]["EGX30"]
    print(f"EGX review ready: {D['session_date']} EGX30 {e['change']:+.2f}% -> {out}")


if __name__ == "__main__":
    main()
