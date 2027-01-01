"""EGX Stocks Today v2: daily 5-7 min review video (EN + AR voice), 3 Shorts each, thumbnail, SRT, YouTube text.

  python v2/make.py            normal daily run
  python v2/make.py --force    run even if it looks like a holiday / unchanged data
  python v2/make.py --data X   use an existing data.json (no collection; for testing)
  python v2/make.py --silent   no TTS (silent audio of estimated length; for offline tests)
"""
import asyncio
import json
import os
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
import anim_v  # noqa: E402
import script  # noqa: E402
import speak  # noqa: E402

FPS = 30
INTRO = 54          # frames of entrance animation per scene
BEAT = 12           # frames per highlight transition
PAD = 0.6           # silence after each scene (s)
VOICES = {"en": "en-US-AndrewNeural", "ar": "ar-SA-HamedNeural"}   # Arabic: Hamed, picked by Mr Samra 2 Dec 2026
RATE = {"en": "+0%", "ar": "+0%"}   # both at normal speed (Mr Samra picked A1 Andrew untouched, 2 Dec 2026)   # Arabic at normal speed, as in the sample Mr Samra approved   # calm voices; length is kept under 6:30 by cutting words, not speeding up
MAX_SECS = 390
# voice clean-up: cut low rumble, soften boxiness, add clarity, tame "s" sounds, even loudness
VOICE_FX_BY_LANG = {
    # Arabic (Mawardy, ElevenLabs, 20 Dec 2026): a very deep, dark voice, so cut the boom under 220 Hz and lift
    # 2.5-5 kHz where the consonants are; this is what makes the words clear (was the Hamed clean-up filter)
    "ar": os.environ.get("AR_VOICE_FX") or ("highpass=f=90,lowshelf=f=220:g=-4,equalizer=f=2500:t=q:w=1:g=4,"
                                            "equalizer=f=5000:t=q:w=1:g=2.5,deesser=i=0.2,loudnorm=I=-16:TP=-1.5:LRA=7"),
    # English (his clone): untouched voice, only evened-out loudness
    "en": "loudnorm=I=-16:TP=-1.5:LRA=7",
}      # 6:30 per review video
DRAW, DRAW_V, VFN = anim.draw, anim_v.draw_v, anim_v.FN   # the extra series swaps in anim_x
SEG_X = {"intro": ("Intro", "المقدمة"), "facts": ("The basics", "الأساسيات"), "range": ("52-week range", "المدى في 52 أسبوع"),
         "performance": ("Performance", "الأداء"), "valuation": ("Behind the price", "ورا السعر"),
         "summary": ("In short", "باختصار"), "what": ("What it is", "يعني إيه"), "example": ("A real example", "مثال حقيقي"),
         "why": ("Why it matters", "ليه مهم"), "careful": ("Keep in mind", "خلي بالك"), "compare": ("The comparison", "المقارنة"),
         "dollar": ("In dollar terms", "بالدولار"), "outro": ("Outro", "الختام"),
         **{f"q{i}": (f"Question {i}", f"السؤال {i}") for i in range(1, 6)}}
SEG_TITLE = {"hook": "Intro", "overview": "Market overview", "drivers": "What moved the market",
             "movers": "Top gainers & losers", "liquidity": "Most traded & sectors",
             "egp": "The Egyptian pound", "gold": "Gold & silver", "watch": "What to watch", "lesson": "Beginner lesson", "outro": "Outro"}
SEG_TITLE_AR = {"hook": "المقدمة", "overview": "نظرة على السوق", "drivers": "إيه اللي حرك السوق",
                "movers": "الأكثر ارتفاعاً وانخفاضاً", "liquidity": "الأكثر تداولاً والقطاعات",
                "egp": "الجنيه المصري", "gold": "الدهب والفضة", "watch": "نتابع إيه", "lesson": "درس للمبتدئين", "outro": "الختام"}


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


def speech_onsets(audio):
    """times where speech starts again after a pause (sentence and item starts)"""
    r = subprocess.run([ff(), "-hide_banner", "-i", str(audio), "-af", "silencedetect=noise=-38dB:d=0.12", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    return [0.0] + [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]


def beat_times(text, lang, audio, dur):
    """when the voice reaches each highlighted item (each ¦), in seconds into the line.
    20 Dec 2026: the highlight used to move at the item's share of the TEXT, which drifts wherever numbers are
    spoken (a headline with "27.7 Mln" takes far longer to say than to write), so it landed on the wrong headline.
    Now: count the spoken words before the item, take that word's time from the voice's word timings, then snap to
    the nearest place where speech starts after a pause (every item starts a new sentence)."""
    t = script.cut(text)
    parts = t.split("¦")
    try:
        words = json.loads(Path(audio).with_suffix(".json").read_text())
    except Exception:
        words = []
    total_sp = len(speak.for_voice(clean(t), lang).split()) or 1
    try:
        onsets = speech_onsets(audio)
    except Exception:
        onsets = []
    def norm(w):
        return re.sub(r"[^\w]", "", w.lower())
    ws = [norm(w[2]) for w in words]
    out, prefix, pos = [], "", 0
    for k in range(1, len(parts)):
        prefix += parts[k - 1]
        est, hit = None, None
        # 1) find the item's first spoken words in the voice's own word timings (robust to any count drift)
        first = [norm(x) for x in speak.for_voice(clean(parts[k]).strip(), lang).split()[:3]]
        if words and first:
            for j in range(pos, len(ws) - len(first) + 1):
                # an Arabic "و" (and) written right before the item joins its first word ("وأوراسكوم")
                head = ws[j] == first[0] or (ws[j].endswith(first[0]) and len(ws[j]) - len(first[0]) <= 2)
                if head and 1 + sum(a == b for a, b in zip(ws[j + 1:j + len(first)], first[1:])) >= len(first) - 1:
                    hit = j
                    break
        if hit is not None:
            pos = hit + 1
            est = words[hit][0]
            # the item starts where the voice comes back after the pause just before that word
            before = [o for o in onsets if est - 0.6 <= o <= est + 0.15]
            out.append(max(before) if before else est)
            continue
        # 2) fallback: count the spoken words before the item
        n = len(speak.for_voice(prefix.strip(), lang).split()) if prefix.strip() else 0
        if words:
            j = min(len(words) - 1, round(n * len(words) / total_sp))
            est = words[j][0]
            pos = max(pos, j)
        else:
            est = len(prefix) / max(1, len(clean(t))) * dur
        near = [o for o in onsets if abs(o - est) <= 0.9]
        out.append(min(near, key=lambda o: abs(o - est)) if near else est)
    return out


def tts(text, lang, path, silent=False):
    """single scene, blocking (used for tests)"""
    return tts_many([(text, lang, path)], silent)[0]


def hq_communicate():
    """edge-tts asks for 48 kbps audio; the service also serves 96 kbps (tested 2 Dec 2026), which is clearer.
    Load a copy of the library's Communicate with only the requested format changed. Falls back to the normal one."""
    import types
    import edge_tts
    import edge_tts.communicate as ec
    src = Path(ec.__file__).read_text()
    old = '"outputFormat":"audio-24khz-48kbitrate-mono-mp3"'
    if old not in src:
        return edge_tts.Communicate
    mod = types.ModuleType("edge_tts.communicate_hq")
    mod.__dict__.update({"__name__": "edge_tts.communicate", "__package__": "edge_tts", "__file__": ec.__file__})
    exec(compile(src.replace(old, '"outputFormat":"audio-24khz-96kbitrate-mono-mp3"'), ec.__file__, "exec"), mod.__dict__)
    return mod.Communicate


# 22 Dec 2026: the real voices' speed, measured on the 21 Dec reviews (words as the voice reads them, numbers
# spelled out): Mark 2.20 and Mawardy 2.27 words a second. Silent test builds and every length estimate use these,
# so a test's length is the real length.
VOICE_RATE = {"en": 2.20, "ar": 2.27}


def voice_secs(text, lang):
    """about how long the real voice takes to say this text"""
    return len(speak.for_voice(clean(text), lang).split()) / VOICE_RATE[lang]


def tts_many(jobs, silent=False, workers=6):
    """voice many scenes at once (both languages in parallel). jobs = [(text, lang, path)]; returns durations.
    The text is rewritten for the voice first (speak.py: numbers as words, clean names). Word timings are saved
    as <path>.json, used for the Shorts' burned-in captions. Each line retries on its own."""
    plan, vdir = os.environ.get("VOICE_PLAN", "").strip(), os.environ.get("VOICE_DIR", "").strip()
    if plan:   # preview tooling: list every line to voice (voiced elsewhere), then carry on silently
        import hashlib
        with open(plan, "a", encoding="utf-8") as fh:
            for text, lang, path in jobs:
                sp = speak.for_voice(text, lang)
                fh.write(json.dumps({"key": hashlib.sha1(f"{lang}|{sp}".encode()).hexdigest(), "lang": lang,
                                     "spoken": sp}, ensure_ascii=False) + "\n")
        silent = True
    elif vdir:   # preview tooling: lines voiced elsewhere (ElevenLabs app), word timings included
        import hashlib
        miss = []
        for text, lang, path in jobs:
            sp = speak.for_voice(text, lang)
            k = Path(vdir) / hashlib.sha1(f"{lang}|{sp}".encode()).hexdigest()
            if k.with_suffix(".mp3").exists():
                shutil.copy(k.with_suffix(".mp3"), path)
                shutil.copy(k.with_suffix(".json"), Path(path).with_suffix(".json"))
            else:
                miss.append((lang, sp[:60]))
        if miss:
            raise SystemExit(f"[tts] {len(miss)} lines not voiced yet: {miss[:3]}")
        return [dur(j[2]) for j in jobs]
    if silent:
        out = []
        for text, lang, path in jobs:
            words = speak.for_voice(text, lang).split()
            secs = max(3.0, len(words) / VOICE_RATE[lang])
            run([ff(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{secs:.2f}",
                 "-c:a", "libmp3lame", str(path)])
            step = secs / max(1, len(words))
            Path(path).with_suffix(".json").write_text(json.dumps(
                [[k * step, step * 0.9, w] for k, w in enumerate(words)], ensure_ascii=False))
            out.append(dur(path))
        return out
    cache = os.environ.get("VOICE_CACHE", "").strip()
    if cache and not silent:   # each line is voiced once per day and shared by all build machines (ElevenLabs credits)
        import hashlib
        cdir = Path(cache)
        cdir.mkdir(parents=True, exist_ok=True)

        def key(j):
            if engine(j[1]) == "gemini":
                who = "gemini|" + "|".join(gemini_cfg(j[1]))
            else:
                who = (eleven_voice(j[1]) + "|" + eleven_cfg()[0]) if eleven_voice(j[1]) else VOICES[j[1]]
            return cdir / hashlib.sha1(f"{who}|{j[1]}|{speak.for_voice(j[0], j[1])}".encode()).hexdigest()
        todo = []
        for j in jobs:
            k = key(j)
            if k.with_suffix(".mp3").exists() and k.with_suffix(".json").exists():
                shutil.copy(k.with_suffix(".mp3"), j[2])
                shutil.copy(k.with_suffix(".json"), Path(j[2]).with_suffix(".json"))
            else:
                todo.append(j)
        if todo:
            os.environ["VOICE_CACHE"] = ""
            try:
                tts_many(todo, silent, workers)
            finally:
                os.environ["VOICE_CACHE"] = cache
                for j in todo:          # also when a later line failed: the lines already paid for are kept
                    k, words = key(j), Path(j[2]).with_suffix(".json")
                    if Path(j[2]).exists() and words.exists():
                        shutil.copy(j[2], k.with_suffix(".mp3"))
                        shutil.copy(words, k.with_suffix(".json"))
        print(f"[tts] {len(jobs) - len(todo)} of {len(jobs)} lines from the shared voice cache", flush=True)
        return [dur(j[2]) for j in jobs]
    gem = [j for j in jobs if engine(j[1]) == "gemini"]
    if gem:
        import gemini_voice
        gemini_voice.many(gem)
        rest = [j for j in jobs if engine(j[1]) != "gemini"]
        if rest:
            tts_many(rest, silent, workers)
        return [dur(j[2]) for j in jobs]
    if any(eleven_voice(lg) for lg in {j[1] for j in jobs}):
        el = [j for j in jobs if eleven_voice(j[1])]
        rest = [j for j in jobs if not eleven_voice(j[1])]
        eleven_many(el, workers=3)
        if rest:
            tts_many(rest, silent, workers)
        return [dur(j[2]) for j in jobs]
    import edge_tts
    Communicate = edge_tts.Communicate   # standard quality: Mr Samra preferred it over 96 kbps (2 Dec 2026)
    sem = asyncio.Semaphore(workers)

    async def once(spoken, lang, path):
        audio, words = bytearray(), []
        comm = Communicate(spoken, VOICES[lang], rate=RATE[lang], boundary="WordBoundary")
        async for ch in comm.stream():
            if ch["type"] == "audio":
                audio += ch["data"]
            elif ch["type"] == "WordBoundary":
                words.append([ch["offset"] / 1e7, ch["duration"] / 1e7, ch["text"]])
        return audio, words

    async def one(text, lang, path):
        spoken = speak.for_voice(text, lang)
        async with sem:
            for attempt in range(10):
                try:
                    audio, words = await asyncio.wait_for(once(spoken, lang, path), 90)
                    if len(audio) > 1000:
                        path.write_bytes(bytes(audio))
                        if not words:   # no timings from the service: spread the words evenly (captions still work)
                            ws, secs = spoken.split(), dur(path)
                            words = [[k * secs / len(ws), secs / len(ws) * 0.9, w] for k, w in enumerate(ws)]
                            print(f"[tts] {lang} {path.name}: no word timings, using even spacing", flush=True)
                        path.with_suffix(".json").write_text(json.dumps(words, ensure_ascii=False))
                        return
                except Exception as e:
                    print(f"[tts] {lang} {path.name} retry {attempt + 1}: {type(e).__name__}", flush=True)
                await asyncio.sleep(1.5 + attempt)
            raise RuntimeError(f"TTS failed for {lang} {path.name}")

    async def go():
        await asyncio.gather(*(one(*j) for j in jobs))
    asyncio.run(go())
    return [dur(j[2]) for j in jobs]


def engine(lang):
    """which service voices this language: "elevenlabs" (Mark and Mawardy) unless config.json voice_engine says
    "gemini" (1 Jan 2027: ready but switched off until Mr Samra picks a Google voice)"""
    try:
        e = (json.loads((ROOT / "config.json").read_text()).get("voice_engine") or {}).get(lang)
    except Exception:
        e = None
    return "gemini" if e == "gemini" else "elevenlabs"


def gemini_cfg(lang):
    """(model, voice, style) for a Google voice, from config.json"""
    c = json.loads((ROOT / "config.json").read_text()).get("gemini") or {}
    return c.get("model") or "gemini-3.8-flash-tts", (c.get("voices") or {}).get(lang) or "", (c.get("style") or {}).get(lang) or ""


def eleven_voice(lang):
    """Mr Samra's own cloned voice (ElevenLabs), used once BOTH exist: the API key in the GitHub secret
    ELEVENLABS_API_KEY (never in this public repo) and the voice ID in config.json. Until then the stock voice."""
    if not os.environ.get("ELEVENLABS_API_KEY", "").strip():
        if os.environ.get("REQUIRE_ELEVENLABS") == "1":
            # Mr Samra, 20 Dec 2026: only his chosen voices, never the stock voice in the daily run
            raise SystemExit("[tts] STOPPED: the ElevenLabs key is missing (GitHub > Settings > Secrets and variables > "
                             "Actions > ELEVENLABS_API_KEY). No videos were made with the wrong voice.")
        return ""
    try:
        ids = json.loads((ROOT / "config.json").read_text()).get("elevenlabs_voice_ids") or {}
    except Exception:
        ids = {}
    env = os.environ.get(f"ELEVENLABS_VOICE_ID_{lang.upper()}", "").strip()
    return env or (ids.get(lang) or "").strip() or (ids.get("en") or "").strip()   # one voice can speak both languages


def eleven_cfg():
    """model + optional per-language voice settings from config.json (none = the voice's own saved defaults)"""
    try:
        c = json.loads((ROOT / "config.json").read_text())
    except Exception:
        c = {}
    return (os.environ.get("ELEVENLABS_MODEL", "").strip() or c.get("elevenlabs_model") or "eleven_multilingual_v2",
            c.get("elevenlabs_settings") or {})


def eleven_words(al):
    """ElevenLabs character timings -> [[start, duration, word], ...], the same shape edge-tts gives"""
    chars = al.get("characters") or []
    st = al.get("character_start_times_seconds") or []
    en = al.get("character_end_times_seconds") or []
    words, cur, a, b = [], "", None, None
    for c, s0, e0 in zip(chars, st, en):
        if c.isspace():
            if cur:
                words.append([a, max(0.01, b - a), cur])
            cur, a = "", None
            continue
        if a is None:
            a = s0
        cur += c
        b = e0
    if cur:
        words.append([a, max(0.01, b - a), cur])
    return words


def eleven_many(jobs, workers=3):
    """voice lines with the cloned voice; word timings come back with the audio (for captions and subtitles)"""
    import base64
    from concurrent.futures import ThreadPoolExecutor
    import requests
    key = os.environ["ELEVENLABS_API_KEY"].strip()

    model, settings = eleven_cfg()
    H = {"xi-api-key": key}
    mode = {"ts": True}   # with-timestamps first; if the model refuses it, plain audio + ElevenLabs forced alignment

    def refuse(r, lang):
        t = r.text[:300]
        if "invalid_api_key" in t:
            raise SystemExit("[tts] STOPPED: the ElevenLabs key in GitHub isn't a valid key (it may be the key's ID). "
                             "Make a new key in ElevenLabs and save the value that starts with sk_. No videos were made "
                             "with the wrong voice.")
        if r.status_code == 401 and "quota" in t.lower():
            raise SystemExit(f"[tts] ElevenLabs: out of characters on the plan ({t})")
        if r.status_code in (401, 403):
            raise SystemExit(f"[tts] ElevenLabs refused the key ({r.status_code}): {t}")
        if r.status_code in (400, 404) and "voice" in t.lower() and ("not" in t.lower() or "found" in t.lower()):
            raise SystemExit(f"[tts] ElevenLabs can't use the {lang} voice {eleven_voice(lang)}: {t}")

    def align(audio, spoken):
        r = requests.post("https://api.elevenlabs.io/v1/forced-alignment", headers=H,
                          files={"file": ("a.mp3", audio, "audio/mpeg")}, data={"text": spoken}, timeout=180)
        r.raise_for_status()
        return [[w["start"], max(0.01, w["end"] - w["start"]), w["text"].strip()]
                for w in r.json().get("words", []) if w.get("text", "").strip()]

    from collections import defaultdict
    qa_tries = defaultdict(int)

    def one(job):
        text, lang, path = job
        spoken = speak.for_voice(text, lang)
        body = {"text": spoken, "model_id": model, "language_code": lang}
        if settings.get(lang):
            body["voice_settings"] = settings[lang]
        for attempt in range(6):
            try:
                words = []
                if mode["ts"]:
                    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{eleven_voice(lang)}/with-timestamps"
                                      "?output_format=mp3_44100_128", json=body, headers=H, timeout=180)
                    if r.status_code == 400 and "language_code" in r.text:   # some models refuse the language hint
                        body.pop("language_code", None)
                        continue
                    if r.status_code in (400, 422) and "timestamp" in r.text.lower():
                        mode["ts"] = False
                        print(f"[tts] {model} has no timestamps: using forced alignment", flush=True)
                        continue
                    refuse(r, lang)
                    r.raise_for_status()
                    js = r.json()
                    audio = base64.b64decode(js["audio_base64"])
                    words = eleven_words(js.get("alignment") or js.get("normalized_alignment") or {})
                else:
                    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{eleven_voice(lang)}"
                                      "?output_format=mp3_44100_128", json=body, headers=H, timeout=180)
                    if r.status_code == 400 and "language_code" in r.text:
                        body.pop("language_code", None)
                        continue
                    refuse(r, lang)
                    r.raise_for_status()
                    audio = r.content
                    try:
                        words = align(audio, spoken)
                    except Exception as e:
                        print(f"[tts] alignment failed for {Path(path).name}: {type(e).__name__}", flush=True)
                Path(path).write_bytes(audio)
                if not words:
                    ws, secs = spoken.split(), dur(path)
                    words = [[k * secs / len(ws), secs / len(ws) * 0.9, w] for k, w in enumerate(ws)]
                Path(path).with_suffix(".json").write_text(json.dumps(words, ensure_ascii=False))
                bad = voice_qa(path, spoken)
                if bad and qa_tries[path] < 2:   # a crack, a stall or a cut-off: voice the line again (twice at most)
                    qa_tries[path] += 1
                    print(f"[tts] {lang} {Path(path).name} redone: {bad}", flush=True)
                    continue
                if bad:
                    print(f"[tts] WARNING {lang} {Path(path).name} kept after 2 redos: {bad}", flush=True)
                return
            except SystemExit:
                raise
            except Exception as e:
                print(f"[tts] elevenlabs {lang} {Path(path).name} retry {attempt + 1}: {type(e).__name__} {str(e)[:160]}", flush=True)
                time.sleep(2 + 2 * attempt)
        raise RuntimeError(f"ElevenLabs failed for {lang} {Path(path).name}")

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, jobs))


def voice_qa(path, spoken):
    """20 Dec 2026 (Mr Samra: no voice cracks, cut-offs or stray words). A line fails when
    - it is far too fast or slow for its text (a skipped or repeated part, or a stall),
    - it has a silence over 1.3 s inside it (the voice stopped mid-line),
    - speech is already loud at the very first or last moment (cut off)."""
    try:
        x = subprocess.run([ff(), "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                           capture_output=True).stdout
        import array
        a = array.array("h", x)
        fr = 160
        n = len(a) // fr
        if n < 30:
            return "too short"
        db = []
        for k in range(n):
            seg = a[k * fr:(k + 1) * fr]
            e = (sum(v * v for v in seg) / fr) ** 0.5 / 32768
            db.append(20 * __import__("math").log10(e + 1e-9))
        secs = n / 100
        words = len(spoken.split())
        rate = words / secs
        if rate > 4.6 or rate < 1.0:
            return f"{rate:.1f} words a second"
        run_, worst = 0, 0
        for v in db[30:-30]:
            run_ = run_ + 1 if v < -45 else 0
            worst = max(worst, run_)
        if worst > 130:
            return f"{worst / 100:.1f}s silence inside the line"
        if max(db[-2:]) > -25:
            return "cut off at the end"
        return ""
    except Exception:
        return ""


def ext():
    """review frames: see-through PNG over the moving background (LIVE look), else JPG"""
    return "png" if anim.LIVE else "jpg"


def save_frame(img, stem):
    if anim.LIVE:
        img.save(f"{stem}.png", compress_level=1)
    else:
        img.save(f"{stem}.jpg", quality=93)


def render_frames(scenes, label, work):
    """unique frames per scene: intro sequence + one transition sequence per beat"""
    t0 = time.time()
    for i, sc in enumerate(scenes):
        nb = sc["_nb"] if "_nb" in sc else min(sc["en"].count("¦"), sc["ar"].count("¦"))
        d = work / f"s{i:02d}"
        d.mkdir(parents=True, exist_ok=True)
        for f in range(INTRO):
            save_frame(DRAW(sc, label, (f + 1) / INTRO), d / f"i{f:03d}")
        for b in range(nb):
            for f in range(BEAT):
                save_frame(DRAW(sc, label, 1.0, b, (f + 1) / BEAT), d / f"b{b:02d}_{f:02d}")
        sc["_nb"] = nb
    bake_transitions(scenes, work, label)
    print(f"[render] frames done in {time.time() - t0:.0f}s")


TF = 10  # transition frames (~0.33 s) played before each scene's own build-in

CONTENT_BOX = (0, 92, 1920, 962)   # between the header and the chapter bar; header, chapter bar and ticker never move


def bake_transitions(scenes, work, label=""):
    """One calm, consistent transition (Mr Samra, 2 Dec 2026: the random slides/pushes/zooms looked bad).
    Only the content area changes: the old content lifts up a little and fades away to the empty background,
    then the new scene's cards build in (its normal intro). Header, chapter bar and ticker stay still."""
    from PIL import Image
    x0, y0, x1, y1 = CONTENT_BOX
    for i in range(1, len(scenes)):
        prev = work / f"s{i - 1:02d}"
        nb = scenes[i - 1]["_nb"]
        mode = "RGBA" if anim.LIVE else "RGB"
        last = Image.open(prev / (f"b{nb - 1:02d}_{BEAT - 1:02d}.{ext()}" if nb else f"i{INTRO - 1:03d}.{ext()}")).convert(mode)
        d = work / f"s{i:02d}"
        empty = DRAW(scenes[i], label, 0.0).convert(mode)   # the new scene before anything has appeared
        bg = empty.crop((x0, y0, x1, y1))
        for f in range(TF):
            a = ease_io((f + 1) / TF)
            lift = int(36 * a)
            old = bg.copy()
            old.paste(last.crop((x0, y0 + lift, x1, y1)), (0, 0))
            fr = empty.copy()
            fr.paste(Image.blend(old, bg, a), (x0, y0))
            save_frame(fr, d / f"t{f:02d}")


def ease_io(x):
    return x * x * (3 - 2 * x)


END_SECS = 12.0     # drawn-in end slide (17 Dec 2026): no YouTube Studio elements to place, so 12 s is enough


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
        if i > 0:                      # old scene fades out first
            for f in range(TF):
                lines += [f"file '{d / f't{f:02d}.{ext()}'}'", f"duration {fdt:.5f}"]
                t += fdt
        for f in range(INTRO):
            lines += [f"file '{d / f'i{f:03d}.{ext()}'}'", f"duration {fdt:.5f}"]
            t += fdt
        last = d / f"i{INTRO - 1:03d}.{ext()}"
        bts = beat_times(sc[lang], lang, work / f"{lang}_{i:02d}.mp3", audio_durs[i])[: sc["_nb"]]
        vdelay = TF / FPS if i > 0 else 0.0          # the voice starts after the fade-out (build_audio)
        for bb, bt in enumerate(bts):
            at = max(t, vdelay + bt - 0.12)
            if at > t:
                lines += [f"file '{last}'", f"duration {at - t:.4f}"]
                t = at
            for f in range(BEAT):
                lines += [f"file '{d / f'b{bb:02d}_{f:02d}.{ext()}'}'", f"duration {fdt:.5f}"]
                t += fdt
            last = d / f"b{bb:02d}_{BEAT - 1:02d}.{ext()}"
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
        delay = f"adelay={int(TF * 1000 / FPS)}:all=1," if i > 0 else ""   # voice starts after the fade-out
        run([ff(), "-y", "-loglevel", "error", "-i", str(src), "-af", delay + VOICE_FX_BY_LANG[lang] + ",apad", "-t", f"{L:.4f}",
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


def encode_live(lst, audio, ticker_png, ticker_w, out, total, D):
    """the LIVE look: the moving background (motion.LiveWide, drawn here frame by frame and piped in), the review's
    see-through graphics over it, then the scrolling ticker, the progress bar and the voice"""
    import motion
    hist = [h["close"] for h in D.get("egx30_history") or []][-30:]
    mood = (D.get("indices", {}).get("EGX30") or {}).get("change", 0.0)
    bg = motion.LiveWide(LIVE_STYLE[0], mood, hist, seed=len(D.get("session_date", "")))
    bar = "0x%02X%02X%02X" % anim.ACC
    flt = (f"[0:v]scale=1920:1080:flags=bicubic,format=rgba[bg];[1:v]fps={FPS},format=rgba[c];"
           f"[bg][c]overlay=0:0:format=auto,crop=1920:{anim.TICKER_Y}:0:0,pad=1920:1080:0:0:color=0x080810[base];"
           f"[2:v]format=rgba[t];[base][t]overlay=x='-mod(t*110\\,{ticker_w})':y={anim.TICKER_Y}:shortest=1,"
           f"drawbox=x=0:y=0:w='iw*t/{total:.3f}':h=6:color={bar}@0.9:t=fill,format=yuv420p[v]")
    cmd = [ff(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{bg.w}x{bg.h}",
           "-r", str(FPS), "-i", "-", "-f", "concat", "-safe", "0", "-i", str(lst),
           "-loop", "1", "-framerate", str(FPS), "-i", str(ticker_png), "-i", str(audio),
           "-filter_complex", flt, "-map", "[v]", "-map", "3:a", "-t", f"{total:.3f}",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-tune", "animation", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(int(total * FPS) + FPS):
            p.stdin.write(bg.frame(f / FPS).tobytes())
        p.stdin.close()
    except BrokenPipeError:
        pass
    if p.wait():
        raise RuntimeError("ffmpeg failed (review, live look)")


def encode(lst, lens, audio, ticker_png, ticker_w, out, total, seed):
    """Still picture, shown 1:1 (no zoom, no float, no moving light): only the graphics animate.
    Scrolling ticker, thin progress bar, voice. Higher quality than before (CRF 17)."""
    flt = (f"[0:v]fps={FPS},crop=1920:{anim.TICKER_Y}:0:0,pad=1920:1080:0:0:color=0x080810,format=rgb24[base];"
           f"[1:v]format=rgba[t];[base][t]overlay=x='-mod(t*110\\,{ticker_w})':y={anim.TICKER_Y}:shortest=1,"
           f"drawbox=x=0:y=0:w='iw*t/{total:.3f}':h=6:color=0xFACC15@0.9:t=fill,format=yuv420p[v]")
    run([ff(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-loop", "1", "-framerate", str(FPS), "-i", str(ticker_png), "-i", str(audio),
         "-filter_complex", flt, "-map", "[v]", "-map", "2:a", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-tune", "animation", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])


def srt_time(s):
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


SENT = re.compile(r"(?<=[.!?؟])\s+")


def voice_clock(spoken, words):
    """(character position in the spoken text, time) points from the word timings"""
    pts, cur = [(0, words[0][0] if words else 0.0)], 0
    for st, du, w in words:
        k = spoken.find(w, cur)
        if k < 0:
            continue
        pts += [(k, st), (k + len(w), st + du)]
        cur = k + len(w)
    pts.append((len(spoken), pts[-1][1]))
    return pts


def clock_at(pts, c):
    for (c0, t0), (c1, t1) in zip(pts, pts[1:]):
        if c0 <= c <= c1:
            return t0 if c1 == c0 else t0 + (t1 - t0) * (c - c0) / (c1 - c0)
    return pts[-1][1]


SPOKEN_SENT = re.compile(r"\S.*?(?:[.!?؟](?=\s|$)|$)")


def written_timings(text, lang, words):
    """word timings for the WRITTEN line (digits, tickers, normal spelling) from the voice's timings of the
    SPOKEN line (numbers as words, tickers letter by letter). Each sentence keeps the voice's exact start and
    end; inside a sentence words match one-to-one when the counts agree, otherwise they share its time by length."""
    spoken = speak.for_voice(text, lang)
    sents = [x.strip() for x in SENT.split(text) if x.strip()]
    ss = list(SPOKEN_SENT.finditer(spoken))
    pos, cur = [], 0
    for w in words:
        k = spoken.find(w[2], cur)
        pos.append(cur if k < 0 else k)
        cur = cur if k < 0 else k + len(w[2])
    if len(ss) != len(sents):
        ss, sents = [None], [" ".join(sents)]
    out = []
    for m, sent in zip(ss, sents):
        sw = [w for w, q in zip(words, pos) if m is None or m.start() <= q < m.end()]
        tw = sent.split()
        if not sw or not tw:
            continue
        if len(sw) == len(tw):
            out += [[a, d, t] for (a, d, _), t in zip(sw, tw)]
            continue
        a, b = sw[0][0], sw[-1][0] + sw[-1][1]
        L = sum(len(x) + 1 for x in tw)
        t = a
        for x in tw:
            d = (b - a) * (len(x) + 1) / L
            out.append([t, d * 0.95, x])
            t += d
    return out


def make_srt(scenes, lang, durs, starts, out, work=None):
    """subtitles in the written words (digits, tickers), timed to the voice: each sentence starts when the voice
    starts saying it, using the word timings saved with the audio (edge-tts or ElevenLabs)"""
    n, rows = 1, []
    lead = TF / FPS
    for i, sc in enumerate(scenes):
        text = clean(sc[lang])
        sents = [s.strip() for s in SENT.split(text) if s.strip()]
        v0 = starts[i] + (lead if i > 0 else 0.0)          # the voice starts after the fade (build_audio)
        spans = None
        try:
            words = json.loads((work / f"{lang}_{i:02d}.json").read_text()) if work else []
            spoken = speak.for_voice(text, lang)
            ss = [m for m in re.finditer(r"\S.*?(?:[.!?؟](?=\s|$)|$)", spoken)]
            if words and len(ss) == len(sents):
                pts = voice_clock(spoken, words)
                spans = [(clock_at(pts, m.start()), clock_at(pts, m.end())) for m in ss]
            elif words:
                spans = None
                a, b = words[0][0], words[-1][0] + words[-1][1]
                L = sum(len(x) for x in sents) or 1
                spans, t = [], a
                for x in sents:
                    d = (b - a) * len(x) / L
                    spans.append((t, t + d))
                    t += d
        except Exception:
            spans = None
        if not spans:   # no timings: spread over the scene's voice
            L = sum(len(x) for x in sents) or 1
            spans, t = [], 0.0
            for x in sents:
                d = durs[i] * len(x) / L
                spans.append((t, t + d))
                t += d
        for x, (a, b) in zip(sents, spans):
            ws = x.split()
            chunks = []
            while ws:   # at most ~12 words / 2 lines on screen
                chunks.append(" ".join(ws[:12]))
                ws = ws[12:]
            L = sum(len(c) for c in chunks) or 1
            t = a
            for c in chunks:
                d = max(0.6, (b - a) * len(c) / L)
                rows.append(f"{n}\n{srt_time(v0 + t)} --> {srt_time(v0 + t + d)}\n{c}\n")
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
        name = (SEG_TITLE if lang == 'en' else SEG_TITLE_AR).get(seg) or SEG_X.get(seg, (seg, seg))[lang != "en"]
        out.append(f"{int(st // 60)}:{int(st % 60):02d} {name}")
    return out


def thumbnail(D, R, out, lang="en"):
    """YouTube thumbnail, 1280x720, one per language (Arabic is written right to left in Tajawal)"""
    from PIL import Image, ImageDraw, ImageFont
    import extra
    e = D["indices"]["EGX30"]
    week = D.get("mode") == "weekly"
    c = e["Perf.W"] if week else e["change"]   # 26 Dec 2026: Saturday's cover showed Thursday's move
    img = anim.background().convert("RGB").resize((1280, 720))
    d = ImageDraw.Draw(img, "RGBA")
    s = f"{anim.arrow(c)} {abs(c):.2f}%"
    f = anim.F(170, "d")
    w = d.textlength(s, font=f) + 80
    T = extra.TOPICS.get(D.get("lesson") or "", {})
    if lang == "en":
        d.text((50, 40), "EGX STOCKS TODAY", font=anim.F(46, "x"), fill=anim.WHITE)
        d.text((50, 100), ("WEEKLY REVIEW · WEEK ENDING " if week else "") + script.dlabel(D["session_date"], "en").upper(), font=anim.F(30, "b"), fill=anim.ACC)
        head = ("EGX30 RALLIES" if c >= 1 else "EGX30 EDGES UP" if c > 0 else "EGX30 SLIDES" if c <= -1
                else "EGX30 DIPS" if c < 0 else "EGX30 FLAT")
        if week:
            head = f"EGX30 {'UP' if c > 0 else 'DOWN' if c < 0 else 'FLAT'} THIS WEEK"
        hs = 96
        while d.textlength(head, font=anim.F(hs, "x")) > 1170:
            hs -= 4
        d.text((50, 190), head, font=anim.F(hs, "x"), fill=anim.WHITE)
        d.rounded_rectangle([50, 330, 50 + w, 560], 60, fill=anim.col(c))
        d.text((50 + w / 2, 445), s, font=f, fill=(12, 12, 24), anchor="mm")
        sub = f"Close {R.n(e['close'])} · top movers" + (f" · lesson: {T['title'].title()}" if T else "")
        d.text((50, 600), sub, font=anim.F(34, "b"), fill=anim.MUTED)
    else:
        fonts = anim.FONTS
        A = lambda n, k="ExtraBold": ImageFont.truetype(str(fonts / f"Tajawal-{k}.ttf"), n)
        R0 = 1230
        d.text((R0, 30), "البورصة المصرية اليوم", font=A(52), fill=anim.WHITE, anchor="ra", direction="rtl")
        d.text((R0, 100), ("المراجعة الأسبوعية · الأسبوع المنتهي " if week else "") + script.dlabel(D["session_date"], "ar"), font=A(34, "Bold"), fill=anim.ACC, anchor="ra", direction="rtl")
        head = ("إيجي إكس 30 يقفز" if c >= 1 else "إيجي إكس 30 يرتفع" if c > 0 else "إيجي إكس 30 يهبط" if c <= -1
                else "إيجي إكس 30 يتراجع" if c < 0 else "إيجي إكس 30 مستقر")
        if week:
            head = f"إيجي إكس 30 {'طلع' if c > 0 else 'نزل' if c < 0 else 'ثابت'} الأسبوع ده"
        hs = 104
        while d.textlength(head, font=A(hs), direction="rtl") > R0 - 60:   # never cut at the edge
            hs -= 4
        d.text((R0, 170), head, font=A(hs), fill=anim.WHITE, anchor="ra", direction="rtl")
        d.rounded_rectangle([R0 - w, 330, R0, 560], 60, fill=anim.col(c))
        d.text((R0 - w / 2, 445), s, font=f, fill=(12, 12, 24), anchor="mm")
        sub = f"الإقفال {R.n(e['close'])} · أكتر الأسهم حركة" + (f" · درس: {T['ar']}" if T else "")
        d.text((R0, 600), sub, font=A(38, "Bold"), fill=anim.MUTED, anchor="ra", direction="rtl")
    img.save(out)


# 4 Shorts per language (Mr Samra, 1 Dec 2026): 65-90 s each, burned-in captions, subscribe line at the end
# New plan (17 Dec 2026): 3 Shorts per language, one story each, hook first. The third is the day's
# headline number + today's beginner lesson. YouTube gets all 3 in its language; TikTok and Instagram the
# English ones; Facebook the Arabic ones.
SHORT_GROUPS = [("EGX30 TODAY", ["hook", "egx30", "market"]),
                ("TOP GAINERS & LOSERS", ["gainers", "losers", "why"]),
                ("TODAY'S LESSON", ["hook", "lesson"])]
DAILY_SHORT_GROUPS = list(SHORT_GROUPS)
WEEKLY_SHORT_GROUPS = [("THE WEEK ON THE EGX", ["hook", "egx30", "days"]),
                       ("THE WEEK'S GAINERS & LOSERS", ["gainers", "losers", "why"]),
                       ("EGP · GOLD · NEXT WEEK", ["fx", "gold", "watch"])]
SHORT_MIN, SHORT_MAX = 50.0, 59.4   # 22 Dec 2026 (Mr Samra): every Short on every app is under 60 s
FONTS_DIR = ROOT / "fonts"


def scene_idx(scenes, ks):
    """a Short's scenes: by kind (daily/weekly) or by position (extra series)"""
    kinds = [s["kind"] for s in scenes]
    out = []
    for k in ks:
        i = k if isinstance(k, int) else (kinds.index(k) if k in kinds else None)
        if i is not None and scenes[i]["kind"] in VFN and i not in out:
            out.append(i)
    return out


def short_frames(scenes, label, work):
    """vertical frames for every scene a Short may use (rendered once, shared by both voices)"""
    t0 = time.time()
    done = set()
    for title, ks in SHORT_GROUPS:
        for i in scene_idx(scenes, ks):
            if i in done:
                continue
            done.add(i)
            sc = scenes[i]
            d = work / f"v{i:02d}"
            d.mkdir(parents=True, exist_ok=True)
            for f in range(INTRO):
                DRAW_V(sc, title, label, (f + 1) / INTRO).save(d / f"i{f:03d}.jpg", quality=92)
            for bb in range(sc["_nb"]):
                for f in range(BEAT):
                    DRAW_V(sc, title, label, 1.0, bb, (f + 1) / BEAT).save(d / f"b{bb:02d}_{f:02d}.jpg", quality=92)
    cta = {"kind": "cta", "vis": scenes[0]["vis"]}
    d = work / "vcta"
    d.mkdir(exist_ok=True)
    for f in range(INTRO):
        DRAW_V(cta, "FULL BREAKDOWN ON YOUTUBE", label, (f + 1) / INTRO).save(d / f"i{f:03d}.jpg", quality=92)
    print(f"[render] vertical Shorts frames done in {time.time() - t0:.0f}s", flush=True)


TASHKEEL = re.compile("[\u064B-\u0652]")


def ass_time(s):
    cs = int(round(s * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def ass_escape(w):
    return w.replace("\\", "").replace("{", "(").replace("}", ")")


def captions_ass(pieces, lang, out):
    """pieces = [(start_in_short, words_json_path)] -> karaoke-style captions, current word in yellow"""
    rows = []
    maxw, maxc = (4, 19) if lang == "en" else (3, 17)   # one line inside the safe zone (760 px wide)
    for piece in pieces:
        t0, wpath = piece[0], piece[1]
        try:
            words = json.loads(Path(wpath).read_text())
        except Exception:
            continue
        words = [w for w in words if w[2].strip()]
        if len(piece) > 2 and piece[2]:   # show the script's own words (digits, tickers), timed by the voice
            words = written_timings(piece[2], lang, words)
        elif lang == "en":   # the voice says "E G X" letter by letter; show it as EGX
            merged = []
            for w in words:
                if merged and re.fullmatch(r"[A-Z]", w[2]) and re.fullmatch(r"[A-Z]+", merged[-1][2]):
                    merged[-1] = [merged[-1][0], w[0] + w[1] - merged[-1][0], merged[-1][2] + w[2]]
                else:
                    merged.append(list(w))
            words = merged
        chunks, cur = [], []
        for w in words:
            if cur and (len(cur) >= maxw or sum(len(x[2]) + 1 for x in cur) + len(w[2]) > maxc
                        or re.search(r"[.,!?؟،;:]$", cur[-1][2])):
                chunks.append(cur)
                cur = []
            cur.append(w)
        if cur:
            chunks.append(cur)
        for ci, ch in enumerate(chunks):
            nxt = chunks[ci + 1][0][0] if ci + 1 < len(chunks) else ch[-1][0] + ch[-1][1] + 0.3
            for wi, w in enumerate(ch):
                a = t0 + w[0]
                b = t0 + (ch[wi + 1][0] if wi + 1 < len(ch) else min(nxt, w[0] + w[1] + 0.6))
                # current word in yellow; with Encoding -1 libass keeps Arabic right-to-left across the colour tags
                # (tested 17 Dec 2026), so Arabic gets the highlight too
                txt = " ".join(("{\\c&H15CCFA&}" + ass_escape(x[2]) + "{\\c&HFFFFFF&}") if k == wi else ass_escape(x[2])
                               for k, x in enumerate(ch))
                if lang != "en":
                    txt = TASHKEEL.sub("", txt)
                rows.append(f"Dialogue: 0,{ass_time(a)},{ass_time(max(b, a + 0.05))},Cap,,0,0,0,,{txt}")
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Cap,Tajawal ExtraBold,{78 if lang == 'en' else 84},&H00FFFFFF,&H00FFFFFF,&H00100A12,&H64000000,"
            f"0,0,0,0,100,100,0,0,1,7,3,2,{anim_v.SAFE_X + 20},{1080 - int(1080 * anim_v.SAFE_S) - anim_v.SAFE_X + 20},"
            f"{1920 - anim_v.CAPTION_BOTTOM},-1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    out.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")


def scene_lines(d, sc, lang, total, durs_i, fdt):
    """concat lines for one vertical scene: intro, beat highlights in time with the voice, hold"""
    lines, t = [], 0.0
    for f in range(INTRO):
        lines += [f"file '{d / f'i{f:03d}.jpg'}'", f"duration {fdt:.5f}"]
        t += fdt
    last = d / f"i{INTRO - 1:03d}.jpg"
    for bb, frac in enumerate(beat_fracs(sc[lang])[: sc.get("_nb", 0)]):
        at = max(t, frac * durs_i - 0.15)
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
    return lines, last, t


def full_line(line, d, full):
    for k in range(INTRO - 1):
        if line == f"file '{d / f'i{k:03d}.jpg'}'":
            return f"file '{full}'"
    return line


def shorts(scenes, lang, starts, durs, long_video, D, out_dir, work, cta_dur):
    """native 9:16 Shorts, 50-59.4 s: own vertical layout, same voice lines as the long video, captions burned in"""
    made = []
    fdt = 1 / FPS
    cta_slot = cta_dur + 0.4
    for gi, (title, ks) in enumerate(SHORT_GROUPS, 1):
        idx = scene_idx(scenes, ks)
        sel, tot = [], 0.0
        for j in idx:
            if tot + durs[j] + PAD + cta_slot <= SHORT_MAX:   # a scene that would push it past 60 s is left out
                sel.append(j)
                tot += durs[j] + PAD
        if not sel:
            continue
        length = min(SHORT_MAX, max(SHORT_MIN if tot + cta_slot >= 40 else 0, tot + cta_slot))
        lines, alines, pieces, T = [], [], [], 0.0
        for i in sel:
            lns, last, t = scene_lines(work / f"v{i:02d}", scenes[i], lang, durs[i] + PAD, durs[i], fdt)
            if i == sel[0]:   # 3 Dec 2026: first scene starts fully drawn, so the apps' automatic cover isn't a blank frame
                full = str(work / f"v{i:02d}" / f"i{INTRO - 1:03d}.jpg")
                lns = [full_line(l, work / f"v{i:02d}", full) for l in lns]
            lines += lns
            wav = work / f"short_{lang}_{i:02d}.wav"
            run([ff(), "-y", "-loglevel", "error", "-i", str(work / f"{lang}_{i:02d}.mp3"), "-af", VOICE_FX_BY_LANG[lang] + ",apad", "-t", f"{t:.4f}",
                 "-ar", "48000", "-ac", "2", str(wav)])
            alines.append(f"file '{wav}'")
            pieces.append((T, work / f"{lang}_{i:02d}.json", clean(scenes[i][lang])))
            T += t
        # closing line + card, held so the Short is at least 65 s (TikTok pays only for videos over a minute)
        hold = max(cta_slot, length - T)
        d = work / "vcta"
        for f in range(INTRO):
            lines += [f"file '{d / f'i{f:03d}.jpg'}'", f"duration {fdt:.5f}"]
        lines += [f"file '{d / f'i{INTRO - 1:03d}.jpg'}'", f"duration {max(0.04, hold - INTRO * fdt):.4f}",
                  f"file '{d / f'i{INTRO - 1:03d}.jpg'}'"]
        wav = work / f"short_{lang}_cta_{gi}.wav"
        run([ff(), "-y", "-loglevel", "error", "-i", str(work / f"{lang}_cta.mp3"), "-af", VOICE_FX_BY_LANG[lang] + ",apad", "-t", f"{hold:.4f}",
             "-ar", "48000", "-ac", "2", str(wav)])
        alines.append(f"file '{wav}'")
        pieces.append((T, work / f"{lang}_cta.json", script.SHORT_CTA[lang]))
        length = T + hold
        vl = work / f"short_{lang}_{gi}.txt"
        vl.write_text("\n".join(lines))
        al = work / f"short_{lang}_{gi}_a.txt"
        al.write_text("\n".join(alines))
        ass = work / f"short_{lang}_{gi}.ass"
        captions_ass(pieces, lang, ass)
        out = out_dir / "shorts" / f"{lang.upper()}_{gi}.mp4"
        out.parent.mkdir(exist_ok=True)
        flt = (f"[0:v]fps={FPS},"          # shown 1:1, no zoom or drift
               f"ass=filename='{ass}':fontsdir='{FONTS_DIR}',format=yuv420p[v];"
               f"[1:a]afade=t=out:st={max(0, length - 0.6):.2f}:d=0.6[a]")
        run([ff(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(vl),
             "-f", "concat", "-safe", "0", "-i", str(al),
             "-filter_complex", flt, "-map", "[v]", "-map", "[a]", "-t", f"{length:.3f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-tune", "animation", "-r", str(FPS),
             "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", str(out)])
        made.append((out, title, length))
    return made


def yt_text(D, R, lang, chaps, total, short_list):
    if D.get("mode") == "weekly":
        return yt_text_weekly(D, R, lang, chaps, total, short_list)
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
                 "Sources: TradingView (EGX prices, indices, sectors, FX, global metals), Yahoo Finance (previous closes), Central Bank of Egypt (official FX), "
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
           "Tick YouTube's 'altered or synthetic content' box (AI voice).\n"
           "Shorts below are 65-90 s with captions burned in: post the same files to YouTube Shorts, TikTok, "
           "Instagram Reels and Facebook Reels.\n")
    names = {"EGX30 TODAY": ("EGX30 today", "إيجي إكس 30 النهارده"),
             "TOP GAINERS & LOSERS": ("Top gainers & losers", "أكتر الأسهم ارتفاعاً وتراجعاً"),
             "TODAY'S LESSON": ("Today's beginner lesson", "درس النهارده للمبتدئين")}
    txt += shorts_text(D, R, lang, short_list, names, e["change"])
    return txt


def social_hook(D, R, lang, group):
    """first line of the TikTok / Instagram / Facebook caption: the Short's story in one sentence, numbers from data.json"""
    try:
        e = D["indices"]["EGX30"]
        up = e["change"] >= 0
        if group == "EGX30 TODAY":
            return (f"EGX30 {'rose' if up else 'fell'} {R.p(abs(e['change']), False)} today to {R.n(e['close'])}. "
                    "Here's what moved Egypt's stock market." if lang == "en" else
                    f"إيجي إكس 30 {'ارتفع' if up else 'تراجع'} النهارده {R.p(abs(e['change']), False)} وقفل عند {R.n(e['close'])}. "
                    "ده اللي حرك البورصة المصرية.")
        if group == "TOP GAINERS & LOSERS":
            g, l = D["gainers"][0], D["losers"][0]
            return (f"Biggest movers on the Egyptian Exchange today: {g['name']} {R.p(g['change'])} and {l['name']} {R.p(l['change'])}."
                    if lang == "en" else
                    f"أكتر الأسهم حركة في البورصة المصرية النهارده: {g.get('name_ar') or g['name']} {R.p(g['change'])} "
                    f"و{l.get('name_ar') or l['name']} {R.p(l['change'])}.")
        if group == "TODAY'S LESSON":
            import extra
            T = extra.TOPICS[D["lesson"]]
            return (f"Beginner lesson: {T['title']}. {T['hook_en']}" if lang == "en"
                    else f"درس للمبتدئين: {T['ar']}. {T['hook_ar']}")
    except Exception:
        return ""
    return ""


def shorts_text(D, R, lang, short_list, names, chg):
    date_en = script.dlabel(D["session_date"], "en")
    date_ar = script.dlabel(D["session_date"], "ar")
    txt = ""
    for p, t, length in short_list:
        ne, na = names.get(t, (t, t))
        st = f"{ne} | EGX30 {R.p(chg)} | {date_en} #shorts" if lang == "en" else \
             f"{na} | البورصة المصرية اليوم | {date_ar} #shorts"
        social = social_hook(D, R, lang, t)
        txt += f"\n=== SHORT {p.name} ({length:.0f}s) ===\nTITLE:\n{st}\n" + (f"SOCIAL:\n{social}\n" if social else "") + "DESCRIPTION:\n" + \
               ("Full breakdown on YouTube: @EGXStocksToday. Data only, not investment advice. AI-generated voice." if lang == "en"
                else "التحليل الكامل على يوتيوب: @EGXStocksToday. بيانات فقط وليست توصية. صوت بالذكاء الاصطناعي.") + "\n"
    return txt


WEEKLY_SHORT_NAMES = {"THE WEEK ON THE EGX": ("The week on the EGX", "البورصة المصرية في أسبوع"),
                      "THE WEEK'S GAINERS & LOSERS": ("Top gainers & losers of the week", "أكتر الأسهم ارتفاعاً وتراجعاً في الأسبوع"),
                      "SECTORS THIS WEEK": ("Sectors this week", "القطاعات الأسبوع ده"),
                      "EGP · GOLD · NEXT WEEK": ("Egyptian pound, gold & next week", "الجنيه والدهب والأسبوع الجاي")}


def yt_text_weekly(D, R, lang, chaps, total, short_list):
    e = D["indices"]["EGX30"]
    w = e["Perf.W"]
    end_en = script.dlabel(D["session_date"], "en")
    end_ar = script.dlabel(D["session_date"], "ar")
    if lang == "en":
        title = f"EGX30 {R.p(w)} this week | Egyptian Stock Market Weekly Review | week ending {end_en}"
        desc = [f"Weekly review of the Egyptian Exchange (EGX), the trading week ending {end_en}.",
                f"EGX30 closed the week at {R.n(e['close'])} ({R.p(w)} on the week).", "", "Chapters:"] + chaps + ["",
                "Sources: TradingView and Yahoo Finance (EGX prices), TradingView (sectors, FX, global metals), Central Bank of Egypt, "
                "egypt.gold-price-today.com and isagha.com, Google News (last 7 days).",
                f"Data fetched {D['fetched_at']}.", "Not investment advice. This video shows data only.",
                "The voiceover is AI-generated (synthetic voice).", "", "#EGX30 #EgyptStocks #EGX #البورصة_المصرية"]
        tags = "EGX30 weekly, Egyptian stock market, EGX, Egypt stocks this week, Egyptian Exchange, EGP, gold price Egypt"
    else:
        title = f"البورصة المصرية في أسبوع | إيجي إكس 30 {R.p(w)} | الأسبوع المنتهي {end_ar}"
        desc = [f"المراجعة الأسبوعية للبورصة المصرية، الأسبوع المنتهي {end_ar}.",
                f"إيجي إكس 30 قفل الأسبوع عند {R.n(e['close'])} ({R.p(w)} على الأسبوع).", "", "الفصول:"] + chaps + ["",
                "المصادر: تريدنج فيو وياهو فاينانس، البنك المركزي المصري، مواقع أسعار الدهب، أخبار جوجل (آخر 7 أيام).",
                f"وقت سحب البيانات {D['fetched_at']}.", "رصد للأرقام وليس توصية.", "التعليق الصوتي مولد بالذكاء الاصطناعي.",
                "", "#البورصة_المصرية #EGX30 #البورصة_اليوم"]
        tags = "البورصة المصرية, البورصة الأسبوع ده, EGX30, الأسهم المصرية, ملخص البورصة الأسبوعي"
    txt = (f"=== WEEKLY REVIEW ({int(total // 60)}:{int(total % 60):02d}) ===\nTITLE:\n{title}\n\nDESCRIPTION:\n"
           + "\n".join(desc) + f"\n\nTAGS:\n{tags}\n\nTick YouTube's 'altered or synthetic content' box (AI voice).\n")
    txt += shorts_text(D, R, lang, short_list, WEEKLY_SHORT_NAMES, w)
    return txt


def collect_data(args, cfg):
    """stage 1: fetch today's (or this week's) numbers. Returns D or None (no video today)."""
    import collect
    weekly = "--weekly" in args
    try:
        if "--extra" in args:
            import extra
            ser = args[args.index("--series") + 1] if "--series" in args else None
            return extra.collect_extra(cfg, ROOT / "state", force="--force" in args, series=ser)
        if weekly:
            return collect.build_weekly(cfg, ROOT / "state", force="--force" in args)
        D = collect.build(cfg, ROOT / "state", force="--force" in args)
        if D is not None and not D.get("lesson"):
            import lesson
            D["lesson"] = lesson.pick(ROOT / "state")
        if D is not None and not D.get("money"):
            import money   # the 60-second money lesson Short (21 Dec 2026), picked once for every build machine
            D["money"] = money.pick(ROOT / "state")
        return D
    except collect.NoNewSession as e:
        print("No video today:", e)
        print(f"::notice title=EGX no video::{e}")
        return None


LIVE_STYLE = ["twist"]


def live_look(D):
    """22 Dec 2026 (Mr Samra): the long reviews (daily and Saturday) get the Shorts' 5-style look, same content: the
    moving background, glass cards and the colours of that day's close Short style (styles.CLOSE_BY_DAY)."""
    import motion
    import styles
    st = styles.style_for(D, "close") if D.get("mode") != "weekly" else "twist"
    LIVE_STYLE[0] = st
    anim.LIVE = True
    anim.ACC = motion.STYLE_COLOURS[st][2]


def set_mode(D):
    """daily vs Saturday weekly review: which script, graphics wording, Shorts and length limit"""
    global MAX_SECS, SHORT_GROUPS, DRAW, DRAW_V, VFN, SHORT_MIN
    if D.get("mode") == "extra":
        import anim_x
        import extra
        DRAW, DRAW_V, VFN = anim_x.draw, anim_x.draw_v, anim_x.FN_V
        MAX_SECS, SHORT_MIN = 720, 0.0      # no trimming; Shorts keep their natural length
        return extra.build, script.dlabel(D["review_date"], "en")
    DRAW, DRAW_V, VFN, SHORT_MIN = anim.draw, anim_v.draw_v, anim_v.FN, 50.0
    live_look(D)
    if D.get("mode") == "weekly":
        import weekly
        anim.RELABEL.clear()
        small, sub = weekly.relabel(D)
        anim.RELABEL.update(small)
        anim.RELABEL_SUB[:] = sub
        MAX_SECS = 690                 # 11:30; the review aims for 8-12 min
        SHORT_GROUPS = WEEKLY_SHORT_GROUPS
        label = "WEEK ENDING " + script.dlabel(D["session_date"], "en").upper()
        return weekly.build, label
    MAX_SECS = int(os.environ.get("MAX_REVIEW_SECS", "300"))   # 22 Dec 2026 (Mr Samra): the daily review is 5 minutes
    SHORT_GROUPS = DAILY_SHORT_GROUPS
    return daily_build, script.dlabel(D["session_date"], "en")


def daily_build(D):
    """the day's numbers (script.py) + one beginner lesson (lesson.py) + a drawn-in watch-next slide"""
    import lesson
    scenes, R = script.build(D)
    lesson.add_to(scenes, D, R)
    nxt = next_slide(D)
    for sc in scenes:
        if sc["kind"] == "outro":   # the voice names exactly the video the slide shows (21 Dec 2026)
            sc["vis"]["next"] = nxt
            sc["en"] = sc["en"].replace("{NEXT}", nxt["say_en"])
            sc["ar"] = sc["ar"].replace("{NEXT}", nxt["say_ar"])
    return scenes, R


def next_slide(D):
    """what the end slide points to. 20 Dec 2026 (Mr Samra: the ending must lead exactly into the next video): the
    last review that was actually POSTED, as noted by publish.py (state/published.json "last_long"). The description
    link uses the same note, so the slide and the link are always the same video. Nothing noted yet: the playlist."""
    try:
        st = json.loads((Path(__file__).resolve().parent.parent / "state" / "published.json").read_text())
        notes = [v for v in (st.get("last_long") or {}).values() if v.get("date", "") < D["session_date"]]
    except Exception:
        notes = []
    if notes:
        y = max(notes, key=lambda v: v["date"])
        ch = y.get("chg", 0) or 0
        import datetime as dt       # "yesterday" only when it really was: on Sunday the last review is Thursday's
        one = dt.date.fromisoformat(D["session_date"]) - dt.date.fromisoformat(y["date"]) == dt.timedelta(days=1)
        week = bool(y.get("weekly"))   # 26 Dec 2026: Saturday's review covers a week, so its slide says so
        one = one and not week
        kicker = "THE WEEKLY REVIEW" if week else "YESTERDAY'S REVIEW" if one else "PREVIOUS REVIEW"
        sg = '+' if ch > 0 else '−' if ch < 0 else ''
        return {"kicker": kicker, "title": ("Week ending " if week else "") + script.dlabel(y["date"], "en"),
                "sub": f"EGX30 {y['close']:,.0f} ({sg}{abs(ch):.2f}%{' on the week' if week else ''}) · link in the description",
                "kicker_ar": "المراجعة الأسبوعية" if week else "مراجعة امبارح" if one else "المراجعة اللي فاتت",
                "title_ar": ("الأسبوع المنتهي " if week else "") + script.dlabel(y["date"], "ar"),
                "sub_ar": f"EGX30 {y['close']:,.0f} · {sg}{abs(ch):.2f}%" + (" في الأسبوع" if week else ""),
                "say_en": "yesterday's review" if kicker.startswith("YESTERDAY") else "the previous review",
                "say_ar": "مراجعة امبارح" if kicker.startswith("YESTERDAY") else "المراجعة اللي فاتت"}
    return {"kicker": "MORE ON THE CHANNEL", "title": "Every EGX review in one playlist", "sub": "New review after every trading session",
            "say_en": "the playlist with all our reviews", "say_ar": "قائمة كل المراجعات"}


# 22 Dec 2026 (Mr Samra): the daily long review is 5 minutes in both languages. The optional lines (levels a-e) are
# cut after voicing until it fits; if even the shortest wording can't fit, these scenes leave first, before anything
# is drawn or voiced, in this order.
DROP_FOR_5MIN = ["heatmap", "sectors", "egx30"]


def est_secs(scenes, lang, level="e"):
    return sum(voice_secs(script.cut(s[lang], level), lang) + PAD for s in scenes)


def fit_five(scenes, langs):
    for kind in DROP_FOR_5MIN:
        if max(est_secs(scenes, lang) for lang in langs) <= MAX_SECS + 5:
            break
        for i, s in enumerate(scenes):
            if s["kind"] == kind:
                print(f"[length] dropping the {kind} scene to keep the review near {MAX_SECS // 60} minutes", flush=True)
                del scenes[i]
                break
    print("[length] estimate at the shortest wording: " + ", ".join(f"{l} {est_secs(scenes, l):.0f}s" for l in langs), flush=True)


def build_parts(D, langs, parts, out, silent=False, extras=True):
    """stage 2: make the requested pieces. parts ⊆ {"review", "shorts"}; several machines can each run one piece."""
    builder, label = set_mode(D)
    weekly_mode = D.get("mode") == "weekly"
    tag = "_".join(langs) + "_" + "_".join(parts)
    work = out / f"_work_{tag}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    scenes, R = builder(D)
    extra_mode = D.get("mode") == "extra"
    if extra_mode:
        import extra
        global SHORT_GROUPS
        SHORT_GROUPS = extra.short_groups(scenes)
    texts = [s["en"] for s in scenes] + [s["ar"] for s in scenes]
    bad = script.check_numbers(texts, R)
    if bad:
        raise RuntimeError(f"Number check FAILED, nothing rendered: {bad[:5]}")
    print(f"[check] all numbers in both scripts trace to data.json ({len(scenes)} scenes)")
    banned = script.banned_hits([clean(script.cut(t)) for t in texts] + list(script.SHORT_CTA.values()))
    if banned:
        raise RuntimeError(f"Banned-words check FAILED (no buy/sell/advice words allowed), nothing rendered: {banned[:5]}")
    print("[check] banned-words check passed (English + Arabic)")

    # highlight beats are counted on the full script, before any trimming. 20 Dec 2026: a build of one language
    # counts that language's items (the Arabic news list can be shorter than the English one) and draws its own
    # headlines, so the highlight always sits on the item the voice is reading.
    if not weekly_mode and not extra_mode:
        fit_five(scenes, ("en", "ar"))   # both languages drop the same scenes, so EN and AR say the same
    one = langs[0] if len(langs) == 1 else None
    anim.VIS_LANG = one or "en"
    for sc in scenes:
        sc["_nb"] = sc[one].count("¦") if one else min(sc["en"].count("¦"), sc["ar"].count("¦"))
    t0 = time.time()
    import threading
    def frames():
        if "review" in parts:
            render_frames(scenes, label, work)
        if "shorts" in parts:
            short_frames(scenes, label, work)
    th = threading.Thread(target=frames)      # draw pictures while the voices are being made
    th.start()

    for sc in scenes:
        sc["_full"] = {lang: sc[lang] for lang in ("en", "ar")}
        for lang in ("en", "ar"):
            sc[lang] = script.cut(sc[lang])
    # 22 Dec 2026: pick the wording that fits 5 minutes before voicing (real voice speed), so lines aren't paid for twice
    start = {lang: "" for lang in langs}
    if not weekly_mode and not extra_mode:
        for lang in langs:
            for lv in ["", *"abcde"]:
                start[lang] = lv
                if sum(voice_secs(script.cut(sc["_full"][lang], lv), lang) + PAD for sc in scenes) <= MAX_SECS:
                    break
            for sc in scenes:
                sc[lang] = script.cut(sc["_full"][lang], start[lang])
            print(f"[length] {lang}: starting with cut level '{start[lang] or '-'}' (estimate at real voice speed)", flush=True)
    jobs = [(clean(s[lang]), lang, work / f"{lang}_{i:02d}.mp3") for lang in langs for i, s in enumerate(scenes)]
    if "shorts" in parts:   # only the weekly review's own Shorts still use this ending (daily Shorts: shorts2.py)
        jobs += [(script.SHORT_CTA[lang], lang, work / f"{lang}_cta.mp3") for lang in langs]
    res = tts_many(jobs, silent)
    durs_all = {lang: res[k * len(scenes):(k + 1) * len(scenes)] for k, lang in enumerate(langs)}
    cta_durs = dict(zip(langs, res[len(langs) * len(scenes):])) if "shorts" in parts else {}
    for lang in langs:
        for level in [lv for lv in "abcde" if lv > start[lang]]:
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
                print(f"[{lang}] {total:.0f}s is over the limit, cutting optional lines (level {level}) in {len(changed)} scenes", flush=True)
                nd = tts_many([(clean(scenes[i][lang]), lang, work / f"{lang}_{i:02d}.mp3") for i in changed], silent)
                for i, d in zip(changed, nd):
                    durs_all[lang][i] = d
        print(f"[{lang}] voice length {sum(slot(sc, d) for sc, d in zip(scenes, durs_all[lang])):.0f}s", flush=True)
    print(f"[tts] voice lines done in {time.time() - t0:.0f}s", flush=True)
    if parts == ["voice"]:   # the "voice" job only fills the shared voice cache
        th.join()
        return
    th.join()
    print(f"[render] pictures ready {time.time() - t0:.0f}s after start", flush=True)

    tick, tw = anim.ticker_strip(D.get("ticker") or D["base"]["ticker"])
    tick_p = work / "ticker.png"
    tick.save(tick_p)
    report = {}
    for lang in langs:
        t1 = time.time()
        durs = durs_all[lang]
        lst, lens, total, starts = timeline(scenes, lang, work, durs)
        rep = {}
        if "review" in parts:
            (out / f"script_{lang.upper()}.md").write_text(
                "\n\n".join(f"## {s['kind']}\n{clean(s[lang])}" for s in scenes), encoding="utf-8")
            audio = build_audio(lang, work, lens)
            video = out / f"review_{lang.upper()}.mp4"
            if anim.LIVE:
                encode_live(lst, audio, tick_p, tw, video, total, D)
            else:
                encode(lst, lens, audio, tick_p, tw, video, total, seed=D["session_date"] + lang)
            make_srt(scenes, lang, durs, starts, out / f"review_{lang.upper()}.srt", work)
            chaps = chapters(scenes, starts, lang)
            if extra_mode:
                (out / f"youtube_{lang}.txt").write_text(extra.yt_text(D, R, scenes, lang, chaps, total), encoding="utf-8")
            else:
                (out / f"youtube_{lang}.txt").write_text(yt_text(D, R, lang, chaps, total, []), encoding="utf-8")
            lo, hi = (90, MAX_SECS) if extra_mode else (480, MAX_SECS + 15) if weekly_mode else (240, MAX_SECS + 15)
            rep["review_seconds"] = round(total, 1)
            rep["review_length_ok"] = lo <= total <= hi
        if "shorts" in parts:
            sh = shorts(scenes, lang, starts, durs, None, D, out, work, cta_durs[lang])
            if extra_mode:
                (out / f"youtube_shorts_{lang}.txt").write_text(extra.shorts_text(D, scenes, lang, sh), encoding="utf-8")
                rep["shorts"] = [(p.name, round(l, 1)) for p, _, l in sh]
                print(f"[{lang}] {tag} done in {time.time() - t1:.0f}s: {rep}", flush=True)
                report[lang] = rep
                continue
            names = WEEKLY_SHORT_NAMES if weekly_mode else None
            (out / f"youtube_shorts_{lang}.txt").write_text(
                shorts_text(D, R, lang, sh, names or {
                    "EGX30 TODAY": ("EGX30 today", "إيجي إكس 30 النهارده"),
                    "TOP GAINERS & LOSERS": ("Top gainers & losers", "أكتر الأسهم ارتفاعاً وتراجعاً"),
                    "TODAY'S LESSON": ("Today's beginner lesson", "درس النهارده للمبتدئين")},
                    D["indices"]["EGX30"]["Perf.W"] if weekly_mode else D["indices"]["EGX30"]["change"]),
                encoding="utf-8")
            rep["shorts"] = [(p.name, round(l, 1)) for p, _, l in sh]
        print(f"[{lang}] {tag} done in {time.time() - t1:.0f}s: {rep}", flush=True)
        report[lang] = rep
    if extras and extra_mode:
        extra.thumbnail(D, scenes, out / "thumbnail.png")
        import post
        post.extra_posts(D, scenes, out)
    elif extras:
        for lg in ("en", "ar"):
            thumbnail(D, R, out / f"thumbnail_{lg.upper()}.png", lg)
        shutil.copy(out / "thumbnail_EN.png", out / "thumbnail.png")
        import post
        post.daily_posts(D, R, out)
    (out / f"report_{tag}.json").write_text(json.dumps(report, indent=1))
    shutil.rmtree(work, ignore_errors=True)
    return report


def main():
    """
      make.py                         everything on one machine (local tests)
      make.py --stage data            fetch the numbers -> videos/<date>/data.json  (add --weekly on Saturdays)
      make.py --stage build --data F --lang en --part review     one piece (GitHub runs 4 of these at once)
    """
    args = sys.argv[1:]
    cfg = json.loads((ROOT / "config.json").read_text())
    silent = "--silent" in args
    stage = args[args.index("--stage") + 1] if "--stage" in args else "all"
    if "--data" in args:
        D = json.loads(Path(args[args.index("--data") + 1]).read_text())
        if stage == "data":              # a remake: same numbers, today's corrections and the latest headlines
            import collect
            D = collect.refresh(D, ROOT / "state")
    elif stage in ("data", "all"):
        D = collect_data(args, cfg)
        if D is None:
            return
    else:
        raise SystemExit("--stage build needs --data")
    out = ROOT / "videos" / (D.get("out_name") or D.get("review_date") or D["session_date"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "data.json").write_text(json.dumps(D, ensure_ascii=False, indent=1))
    if stage == "data":
        (ROOT / "videos" / "LATEST").write_text(str(out.relative_to(ROOT)))
        if not D.get("mode"):            # the extra series builds on the latest daily numbers
            (ROOT / "state" / "last_data.json").write_text(json.dumps(D, ensure_ascii=False, indent=1))
        # check everything now, before 4 machines start: numbers + banned words
        builder, _ = set_mode(D)
        scenes, R = builder(D)
        texts = [s["en"] for s in scenes] + [s["ar"] for s in scenes]
        bad = script.check_numbers(texts, R)
        banned = script.banned_hits([clean(script.cut(t)) for t in texts])
        if bad or banned:
            raise RuntimeError(f"Checks FAILED, no video: numbers {bad[:3]} banned {banned[:3]}")
        import guard                     # every video's words, both languages, before one is voiced (23 Dec 2026)
        guard.stop(guard.words(D, scenes) + guard.credits(D, scenes))
        print(f"[data] ready: {out} ({len(scenes)} scenes, checks passed)")
        return
    if stage == "build":
        langs = [args[args.index("--lang") + 1]] if "--lang" in args else ["en", "ar"]
        parts = [args[args.index("--part") + 1]] if "--part" in args else ["review", "shorts"]
        extras = "--extras" in args
        build_parts(D, langs, parts, out, silent, extras)
        return
    build_parts(D, ["en", "ar"], ["review", "shorts"], out, silent, True)
    e = D["indices"]["EGX30"]
    print(f"EGX review ready: {D['session_date']} EGX30 {e['change']:+.2f}% -> {out}")


if __name__ == "__main__":
    import guard
    guard.run(main)
