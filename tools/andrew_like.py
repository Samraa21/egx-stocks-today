"""Round 2: Michael (Kokoro) at 3 speeds, and Andrew made clearer: gentle clean-up, multilingual Andrew, AI restoration."""
import asyncio, json, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "v2"))
import speak
OUT = ROOT / "voice_samples"
OUT.mkdir(exist_ok=True)
EN = speak.english("Hello and welcome to EGX Stocks Today. The EGX30 rose 0.56 percent to close at 51,440 points. "
                   "Sharm Dreams was the top gainer, up 13.10 percent at 95.00 pounds, and 10.31 billion pounds changed hands.")
NORM = "loudnorm=I=-16:TP=-1.5:LRA=7"
GENTLE = "adeclick=w=40:o=75,afftdn=nf=-30,highpass=f=70,equalizer=f=220:t=q:w=1:g=-1.5,equalizer=f=4000:t=q:w=1.5:g=1.5," + NORM
DEEP = "rubberband=pitch=0.95:formant=preserved,"
idx = []


def mp3(src, name, af, desc):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", af, "-ar", "48000", "-b:a", "192k",
                    str(OUT / name)], check=True)
    idx.append({"file": name, "desc": desc})
    print(idx[-1], flush=True)


from kokoro import KPipeline
pipe = KPipeline(lang_code="a")
for k, sp, d in (("M1", 1.0, "Michael, normal speed"), ("M2", 1.06, "Michael, a little faster"), ("M3", 1.12, "Michael, faster")):
    sf.write("k.wav", np.concatenate([a for _, _, a in pipe(EN, voice="am_michael", speed=sp)]), 24000)
    mp3("k.wav", f"{k}.mp3", "highpass=f=60," + NORM, d)

import edge_tts
asyncio.run(edge_tts.Communicate(EN, "en-US-AndrewNeural").save("a.mp3"))
asyncio.run(edge_tts.Communicate(EN, "en-US-AndrewMultilingualNeural").save("am.mp3"))
mp3("a.mp3", "A1.mp3", NORM, "Andrew, untouched (reference)")
mp3("a.mp3", "A2.mp3", GENTLE, "Andrew, gentle clean-up")
mp3("am.mp3", "A3.mp3", GENTLE, "Andrew multilingual, gentle clean-up")
try:
    from voicefixer import VoiceFixer
    vf = VoiceFixer()
    for src, k, pre, d in (("a.mp3", "A4", "", "Andrew, AI-restored (clearer)"),
                           ("am.mp3", "A5", "", "Andrew multilingual, AI-restored"),
                           ("a.mp3", "A6", DEEP, "Andrew, AI-restored, a bit deeper")):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ar", "44100", "-ac", "1", "in.wav"], check=True)
        vf.restore(input="in.wav", output="fx.wav", cuda=False, mode=0)
        mp3("fx.wav", f"{k}.mp3", pre + "highpass=f=60," + NORM, d)
except Exception as e:
    print("voicefixer failed:", type(e).__name__, e, flush=True)
(OUT / "l_index.json").write_text(json.dumps(idx, indent=1))
