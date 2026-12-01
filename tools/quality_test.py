"""Does the voice service give us higher-quality audio than the default 48 kbps? Same lines, Andrew + Ava + Shakir."""
import asyncio, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "v2"))
import speak, edge_tts
import edge_tts.communicate as ec
OUT = ROOT / "voice_samples"
OUT.mkdir(exist_ok=True)
EN = speak.english("Hello and welcome to EGX Stocks Today. The EGX30 rose 0.56 percent to close at 51,440 points. "
                   "Sharm Dreams was the top gainer, up 13.10 percent at 95.00 pounds, and 10.31 billion pounds changed hands.")
AR = speak.arabic("أهلاً بيكم، النهارده في البورصة المصرية اليوم. المؤشر الرئيسي إيجي إكس 30 ارتفع بنسبة 0.56 في المية "
                  "وقفل عند 51,440 نقطة، وقيمة التداول حوالي 10.31 مليار جنيه.")
CLEAN = "highpass=f=70,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.5:g=2.5,deesser=i=0.3,loudnorm=I=-16:TP=-1.5:LRA=7"
FORMATS = ["audio-24khz-48kbitrate-mono-mp3", "audio-24khz-96kbitrate-mono-mp3", "audio-48khz-96kbitrate-mono-mp3",
           "audio-48khz-192kbitrate-mono-mp3", "webm-24khz-16bit-mono-opus"]
SRC = Path(ec.__file__).read_text()


async def get(text, voice, fmt, path):
    # swap the output format the library asks for
    orig = ec.Communicate._Communicate__stream if hasattr(ec.Communicate, "_Communicate__stream") else None
    import types
    code = SRC.replace('"outputFormat":"audio-24khz-48kbitrate-mono-mp3"', f'"outputFormat":"{fmt}"')
    mod = types.ModuleType("ec2")
    mod.__dict__.update({"__name__": "edge_tts.communicate", "__package__": "edge_tts", "__file__": ec.__file__})
    exec(compile(code, ec.__file__, "exec"), mod.__dict__)
    for a in range(5):
        try:
            await mod.Communicate(text, voice).save(str(path))
            if path.exists() and path.stat().st_size > 1000:
                return True
        except Exception as e:
            print(fmt, voice, "error:", type(e).__name__, str(e)[:120], flush=True)
        await asyncio.sleep(2)
    return False


async def main():
    idx = []
    for voice, text in (("en-US-AndrewNeural", EN), ("en-US-AvaNeural", EN), ("ar-EG-ShakirNeural", AR)):
        for k, fmt in enumerate(FORMATS):
            ext = "webm" if "webm" in fmt else "mp3"
            raw = OUT / f"_r.{ext}"
            ok = await get(text, voice, fmt, raw)
            print(voice, fmt, "OK" if ok else "FAILED", raw.stat().st_size if ok else 0, flush=True)
            if not ok:
                continue
            name = f"Q_{voice.split('-')[2].replace('Neural','')}_{k}.mp3"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", CLEAN, "-ar", "48000", "-b:a", "192k",
                            str(OUT / name)], check=True)
            raw.unlink()
            idx.append({"file": name, "voice": voice, "format": fmt})
    (OUT / "q_index.json").write_text(json.dumps(idx, indent=1))

asyncio.run(main())
