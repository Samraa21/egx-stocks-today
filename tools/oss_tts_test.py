"""Free open-source voices, run on the GitHub runner (no account, no key).
kokoro  -> English (Kokoro-82M, Apache-2.0)
chatter -> Arabic + English (Chatterbox Multilingual, MIT)"""
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "v2"))
import speak
OUT = ROOT / "voice_samples"
OUT.mkdir(exist_ok=True)
EN = speak.english("Hello and welcome to EGX Stocks Today. The EGX30 rose 0.56 percent to close at 51,440 points. "
                   "Sharm Dreams was the top gainer, up 13.10 percent at 95.00 pounds, and 10.31 billion pounds changed hands.")
AR = speak.arabic("أهلاً بيكم، النهارده في البورصة المصرية اليوم. المؤشر الرئيسي إيجي إكس 30 ارتفع بنسبة 0.56 في المية "
                  "وقفل عند 51,440 نقطة، وقيمة التداول حوالي 10.31 مليار جنيه.")
AR_PLAIN = AR.translate({c: None for c in range(0x064B, 0x0653)})   # same text without vowel marks
FX = "highpass=f=60,loudnorm=I=-16:TP=-1.5:LRA=7"


def to_mp3(wav, name):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af", FX, "-ar", "48000", "-b:a", "160k",
                    str(OUT / name)], check=True)
    Path(wav).unlink()


def kokoro():
    import numpy as np, soundfile as sf
    from kokoro import KPipeline
    res = []
    for lang, voices in (("a", ["am_michael", "am_adam", "am_fenrir", "am_puck", "af_heart", "af_bella"]),
                         ("b", ["bm_george", "bm_fable"])):
        pipe = KPipeline(lang_code=lang)
        for v in voices:
            t = time.time()
            audio = np.concatenate([a for _, _, a in pipe(EN, voice=v)])
            sf.write("k.wav", audio, 24000)
            secs = len(audio) / 24000
            to_mp3("k.wav", f"K_{v}.mp3")
            res.append({"file": f"K_{v}.mp3", "voice": v, "secs": round(secs, 1), "took": round(time.time() - t, 1)})
            print(res[-1], flush=True)
    return res


def chatter():
    import torchaudio
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    m = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    res = []
    for name, text, lang, kw in (("C_ar_marks", AR, "ar", {}), ("C_ar_plain", AR_PLAIN, "ar", {}),
                                 ("C_ar_calm", AR_PLAIN, "ar", {"exaggeration": 0.35, "cfg_weight": 0.3}),
                                 ("C_en", EN, "en", {})):
        t = time.time()
        wav = m.generate(text, language_id=lang, **kw)
        torchaudio.save("c.wav", wav, m.sr)
        secs = wav.shape[-1] / m.sr
        to_mp3("c.wav", name + ".mp3")
        res.append({"file": name + ".mp3", "secs": round(secs, 1), "took": round(time.time() - t, 1)})
        print(res[-1], flush=True)
    return res


which = sys.argv[1]
r = kokoro() if which == "kokoro" else chatter()
(OUT / f"{which}_index.json").write_text(json.dumps(r, indent=1))
