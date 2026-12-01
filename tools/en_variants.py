"""More versions of Andrew (and Ava) so Mr Samra can pick the clearest English voice."""
import asyncio, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "v2"))
import speak, edge_tts
OUT = ROOT / "voice_samples"
OUT.mkdir(exist_ok=True)
EN = speak.english("Hello and welcome to EGX Stocks Today. The EGX30 rose 0.56 percent to close at 51,440 points. "
                   "Sharm Dreams was the top gainer, up 13.10 percent at 95.00 pounds, and 10.31 billion pounds changed hands.")
FX = {"clean": "highpass=f=70,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.5:g=2.5,deesser=i=0.3,loudnorm=I=-16:TP=-1.5:LRA=7",
      "warm": "highpass=f=60,equalizer=f=180:t=q:w=1:g=1.5,equalizer=f=3000:t=q:w=1.5:g=1,deesser=i=0.4,loudnorm=I=-16:TP=-1.5:LRA=7",
      "crisp": "highpass=f=90,equalizer=f=300:t=q:w=1:g=-3,equalizer=f=4500:t=q:w=1.2:g=4,deesser=i=0.5,loudnorm=I=-16:TP=-1.5:LRA=7"}
JOBS = [("A", "en-US-AndrewNeural", "+0%", "+0Hz", "clean", "Andrew, normal speed, clean (same as EN 01)"),
        ("B", "en-US-AndrewNeural", "-5%", "+0Hz", "clean", "Andrew, a bit slower"),
        ("C", "en-US-AndrewNeural", "+5%", "+0Hz", "clean", "Andrew, a bit faster"),
        ("D", "en-US-AndrewNeural", "+0%", "-4Hz", "clean", "Andrew, slightly deeper"),
        ("E", "en-US-AndrewNeural", "+0%", "+0Hz", "warm", "Andrew, warmer sound"),
        ("F", "en-US-AndrewNeural", "+0%", "+0Hz", "crisp", "Andrew, crisper sound"),
        ("G", "en-US-AndrewMultilingualNeural", "+0%", "+0Hz", "clean", "Andrew multilingual (more natural style)"),
        ("H", "en-US-AndrewMultilingualNeural", "-5%", "+0Hz", "warm", "Andrew multilingual, slower and warmer"),
        ("I", "en-US-AvaNeural", "+0%", "+0Hz", "clean", "Ava, normal"),
        ("J", "en-US-AvaMultilingualNeural", "+0%", "+0Hz", "clean", "Ava multilingual")]


async def main():
    idx = []
    for k, v, rate, pitch, fx, desc in JOBS:
        raw = OUT / f"_r_{k}.mp3"
        for a in range(8):
            try:
                await edge_tts.Communicate(EN, v, rate=rate, pitch=pitch).save(str(raw))
                if raw.stat().st_size > 1000:
                    break
            except Exception:
                await asyncio.sleep(2 + a)
        name = f"EN_{k}.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", FX[fx], "-ar", "48000", "-b:a", "128k",
                        str(OUT / name)], check=True)
        raw.unlink()
        idx.append({"file": name, "voice": v, "rate": rate, "pitch": pitch, "fx": fx, "desc": desc})
    (OUT / "en_index.json").write_text(json.dumps(idx, indent=1))

asyncio.run(main())
