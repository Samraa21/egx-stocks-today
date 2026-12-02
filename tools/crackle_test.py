"""Andrew has a creaky 'crackle' at phrase ends. Try pitch, de-click and smoother filters, plus smooth alternatives."""
import asyncio, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "v2"))
import speak, edge_tts
OUT = ROOT / "voice_samples"
OUT.mkdir(exist_ok=True)
EN = speak.english("Hello and welcome to EGX Stocks Today. The EGX30 rose 0.56 percent to close at 51,440 points. "
                   "Sharm Dreams was the top gainer, up 13.10 percent at 95.00 pounds, and 10.31 billion pounds changed hands.")
CLEAN = "highpass=f=70,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.5:g=2.5,deesser=i=0.3,loudnorm=I=-16:TP=-1.5:LRA=7"
SMOOTH = "adeclick=w=55:o=75,highpass=f=80,equalizer=f=200:t=q:w=1:g=-2.5,lowpass=f=9000,deesser=i=0.4,loudnorm=I=-16:TP=-1.5:LRA=7"
JOBS = [("A", "en-US-AndrewNeural", "+0Hz", CLEAN, "Andrew as now (reference)"),
        ("B", "en-US-AndrewNeural", "+4Hz", CLEAN, "Andrew, pitch a little higher"),
        ("C", "en-US-AndrewNeural", "+8Hz", CLEAN, "Andrew, pitch higher"),
        ("D", "en-US-AndrewNeural", "+0Hz", SMOOTH, "Andrew, de-crackle filter"),
        ("E", "en-US-AndrewNeural", "+4Hz", SMOOTH, "Andrew, pitch a little higher + de-crackle"),
        ("F", "en-US-AndrewMultilingualNeural", "+0Hz", SMOOTH, "Andrew multilingual + de-crackle"),
        ("G", "en-US-BrianNeural", "+0Hz", CLEAN, "Brian (smoother male)"),
        ("H", "en-US-ChristopherNeural", "+0Hz", CLEAN, "Christopher (smoother male)")]


async def main():
    idx = []
    for k, v, pitch, fx, desc in JOBS:
        raw = OUT / f"_r_{k}.mp3"
        for a in range(8):
            try:
                await edge_tts.Communicate(EN, v, pitch=pitch).save(str(raw))
                if raw.stat().st_size > 1000:
                    break
            except Exception:
                await asyncio.sleep(2 + a)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", fx, "-ar", "48000", "-b:a", "160k",
                        str(OUT / f"C_{k}.mp3")], check=True)
        raw.unlink()
        idx.append({"file": f"C_{k}.mp3", "desc": desc})
    (OUT / "c_index.json").write_text(json.dumps(idx, indent=1))

asyncio.run(main())
