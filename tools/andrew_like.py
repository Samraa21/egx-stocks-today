"""Voices like Andrew but cleaner/deeper: Kokoro male voices, blends, gentle deepening; plus Andrew himself deepened."""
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
FX = "highpass=f=60,loudnorm=I=-16:TP=-1.5:LRA=7"
DEEP = "rubberband=pitch=0.95:formant=preserved,"   # about one semitone lower, keeps it natural
DEEPER = "rubberband=pitch=0.91:formant=preserved,"


def mp3(src, name, pre=""):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", pre + FX, "-ar", "48000", "-b:a", "160k",
                    str(OUT / name)], check=True)


def main():
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="a")
    idx = []
    jobs = [("1", "am_michael", "", "Michael"), ("2", "am_onyx", "", "Onyx (deep)"), ("3", "am_eric", "", "Eric"),
            ("4", "am_liam", "", "Liam"), ("5", "am_echo", "", "Echo"),
            ("6", "am_michael,am_onyx", "", "Michael + Onyx mix"),
            ("7", "am_michael", DEEP, "Michael, a bit deeper"),
            ("8", "am_michael,am_onyx", DEEP, "Michael + Onyx mix, a bit deeper"),
            ("9", "am_fenrir,am_onyx", "", "Fenrir + Onyx mix"),
            ("10", "am_onyx", DEEP, "Onyx, deeper")]
    for k, v, pre, desc in jobs:
        audio = np.concatenate([a for _, _, a in pipe(EN, voice=v, speed=0.97)])
        sf.write("k.wav", audio, 24000)
        mp3("k.wav", f"L_{k}.mp3", pre)
        idx.append({"file": f"L_{k}.mp3", "desc": desc})
        print(idx[-1], flush=True)
    # Andrew himself (Microsoft), made deeper with a natural pitch shift
    import edge_tts
    asyncio.run(edge_tts.Communicate(EN, "en-US-AndrewNeural").save("a.mp3"))
    for k, pre, desc in (("11", DEEP, "Andrew (Microsoft), a bit deeper"), ("12", DEEPER, "Andrew (Microsoft), deeper")):
        mp3("a.mp3", f"L_{k}.mp3", pre)
        idx.append({"file": f"L_{k}.mp3", "desc": desc})
    (OUT / "l_index.json").write_text(json.dumps(idx, indent=1))


main()
