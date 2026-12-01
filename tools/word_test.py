"""Test spellings of one word ("today" = النهارده) with the Egyptian voices, so Mr Samra can pick the one said right."""
import asyncio, json, subprocess
from pathlib import Path
import edge_tts
OUT = Path(__file__).resolve().parent.parent / "voice_samples"
OUT.mkdir(exist_ok=True)
CLEAN = "highpass=f=70,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.5:g=2.5,deesser=i=0.3,loudnorm=I=-16:TP=-1.5:LRA=7"
V = {"A": "النهارده", "B": "النهاردة", "C": "إنَّهارده", "D": "النَّهَارْدَه", "E": "إنهارده", "F": "النهار ده",
     "G": "انَّهَرْدَه", "H": "اليوم"}
VOICES = {"male": "ar-EG-ShakirNeural", "female": "ar-EG-SalmaNeural"}


async def main():
    idx = []
    for k, w in V.items():
        text = f"أهلاً بيكم، {w} في البورصة المصرية اليوم. الجلسة {w} كانت خضرا."
        for g, v in VOICES.items():
            raw = OUT / f"_r_{k}_{g}.mp3"
            for a in range(8):
                try:
                    await edge_tts.Communicate(text, v).save(str(raw))
                    if raw.stat().st_size > 1000:
                        break
                except Exception:
                    await asyncio.sleep(2 + a)
            name = f"TODAY_{k}_{g}.mp3"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", CLEAN, "-ar", "48000",
                            "-b:a", "128k", str(OUT / name)], check=True)
            raw.unlink()
            idx.append({"file": name, "spelling": w, "voice": v})
    (OUT / "today_index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1))

asyncio.run(main())
