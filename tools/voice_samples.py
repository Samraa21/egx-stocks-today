"""Voice test: the same real lines read by many voices, so Mr Samra can pick by ear.
Writes voice_samples/*.mp3 + voices_all.txt + index.json. Every sample also gets the clean-up filter
(the one the daily video would use), except the "NOW" files, which are exactly what the channel uses today."""
import asyncio, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "v2"))
import speak, edge_tts

AR = ("أهلاً بيكم، النهارده في البورصة المصرية اليوم. المؤشر الرئيسي إيجي إكس 30 ارتفع بنسبة 0.56 في المية "
      "وقفل عند 51,440 نقطة. شارم دريمز طالع 13.10 في المية عند 95.00 جنيه، وقيمة التداول حوالي 10.31 مليار جنيه.")
EN = ("Hello and welcome to EGX Stocks Today. The EGX30 rose 0.56 percent to close at 51,440 points. "
      "Sharm Dreams was the top gainer, up 13.10 percent at 95.00 pounds, and 10.31 billion pounds changed hands.")
CLEAN = "highpass=f=70,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.5:g=2.5,deesser=i=0.3,loudnorm=I=-16:TP=-1.5:LRA=7"
OUT = ROOT / "voice_samples"
OUT.mkdir(exist_ok=True)


async def say(text, voice, rate, path):
    for a in range(8):
        try:
            await edge_tts.Communicate(text, voice, rate=rate).save(str(path))
            if path.stat().st_size > 1000:
                return True
        except Exception as e:
            print("retry", voice, type(e).__name__, flush=True)
        await asyncio.sleep(2 + a)
    return False


def clean(src, dst):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", CLEAN, "-ar", "48000",
                    "-b:a", "128k", str(dst)], check=True)


async def main():
    vs = await edge_tts.list_voices()
    (OUT / "voices_all.txt").write_text("\n".join(f"{v['ShortName']}\t{v['Gender']}\t{v['Locale']}" for v in vs))
    ar_text, en_text = speak.for_voice(AR, "ar"), speak.for_voice(EN, "en")
    multi = [v["ShortName"] for v in vs if "Multilingual" in v["ShortName"] and v["Locale"].startswith("en-")]
    ar_voices = [v["ShortName"] for v in vs if v["Locale"] in ("ar-EG", "ar-SA", "ar-AE", "ar-JO", "ar-LB", "ar-KW", "ar-QA")]
    en_voices = [v for v in ["en-US-AndrewNeural", "en-US-BrianNeural", "en-US-GuyNeural", "en-US-ChristopherNeural",
                             "en-US-EricNeural", "en-US-RogerNeural", "en-US-SteffanNeural", "en-GB-RyanNeural",
                             "en-GB-ThomasNeural", "en-AU-WilliamNeural", "en-US-AriaNeural", "en-US-JennyNeural",
                             "en-US-AvaNeural", "en-US-EmmaNeural", "en-GB-SoniaNeural"] if any(x["ShortName"] == v for x in vs)]
    jobs = [("ar", "ar-EG-ShakirNeural", "+5%", "NOW"), ("en", "en-US-AndrewNeural", "+4%", "NOW")]
    jobs += [("ar", v, "+0%", "") for v in ar_voices] + [("ar", v, "+0%", "") for v in multi]
    jobs += [("en", v, "+0%", "") for v in en_voices] + [("en", v, "+0%", "") for v in multi]
    index, n = [], {"ar": 0, "en": 0}
    sem = asyncio.Semaphore(4)

    async def one(lang, voice, rate, tag):
        async with sem:
            raw = OUT / f"_raw_{lang}_{voice}_{tag}.mp3"
            if not await say(ar_text if lang == "ar" else en_text, voice, rate, raw):
                return None
            return lang, voice, rate, tag, raw
    res = [r for r in await asyncio.gather(*(one(*j) for j in jobs)) if r]
    for lang, voice, rate, tag, raw in res:
        if tag == "NOW":
            name = f"{lang.upper()}_00_NOW_{voice}.mp3"
            subprocess.run(["cp", str(raw), str(OUT / name)])
        else:
            n[lang] += 1
            name = f"{lang.upper()}_{n[lang]:02d}_{voice}.mp3"
            clean(raw, OUT / name)
        raw.unlink()
        index.append({"file": name, "lang": lang, "voice": voice, "rate": rate, "now": tag == "NOW"})
    (OUT / "index.json").write_text(json.dumps(index, indent=1))
    print(len(index), "samples")

asyncio.run(main())
