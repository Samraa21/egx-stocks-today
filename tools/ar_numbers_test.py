"""Arabic numbers test with Hamed: 4 ways of saying the same numbers, Mr Samra picks by ear."""
import asyncio, json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "v2"))
import speak, edge_tts
from num2words import num2words
OUT = ROOT / "voice_samples"
OUT.mkdir(exist_ok=True)
FX = "highpass=f=70,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.5:g=2.5,deesser=i=0.3,loudnorm=I=-16:TP=-1.5:LRA=7"
TXT = ("المؤشر الرئيسي إيجي إكس 30 تراجع بنسبة 0.64 في المية وقفل عند 51,108 نقطة، و71 سهم ارتفعوا قصاد 159 سهم تراجعوا. "
       "كوبر طالع 9.70 في المية عند 0.51 جنيه، وأبوقير للأسمدة نازل 1.18 في المية عند 70.58 جنيه. "
       "وإجمالي قيمة التداول حوالي 8.97 مليار جنيه.")
NUM = r"\d[\d,]*(?:\.\d+)?"


def w(n):
    return num2words(int(n), lang="ar")


def num_msa(s):
    s = s.replace(",", "")
    if "." not in s:
        return w(s)
    a, b = s.split(".")
    b = b.rstrip("0")
    if not b:
        return w(a)
    frac = " ".join(w(c) for c in b) if b.startswith("0") else w(b)
    return f"{w(a)} فاصل {frac}"


def msa(text):
    """formal Arabic number words (the voice's own language)"""
    return re.sub(NUM, lambda m: num_msa(m.group(0)), text)


def simple(text):
    """fewer digits: % to 1 decimal, prices shorter, a short pause after every number"""
    t = re.sub(r"(\d+\.\d+)( في المية)", lambda m: f"{float(m.group(1)):.1f}{m.group(2)}", text)
    def price(m):
        v = float(m.group(1).replace(",", ""))
        return (f"{v:.2f}" if v < 1 else f"{v:.1f}" if v < 100 else f"{round(v)}") + " جنيه"
    t = re.sub(r"(\d[\d,]*\.\d\d) جنيه", price, t)
    t = re.sub(r"(\d+\.\d+) مليار", lambda m: f"{float(m.group(1)):.1f} مليار", t)
    t = msa(t)
    t = re.sub(r"(في المية|نقطة|جنيه)(?=[ .])", r"\1،", t)
    return t.replace("،.", ".").replace("،،", "،")


VARIANTS = {
    "A_now": speak.arabic(TXT),                       # Egyptian number words (what the video uses now)
    "B_formal": msa(TXT),                              # formal Arabic number words
    "C_voice_reads_digits": TXT.replace("%", " في المية"),   # let Hamed read the digits himself
    "D_simpler_with_pauses": simple(TXT),              # fewer digits + short pauses
}


async def main():
    idx = []
    for k, t in VARIANTS.items():
        raw = OUT / f"_{k}.mp3"
        for a in range(8):
            try:
                await edge_tts.Communicate(t, "ar-SA-HamedNeural").save(str(raw))
                if raw.stat().st_size > 1000:
                    break
            except Exception:
                await asyncio.sleep(2 + a)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", FX, "-ar", "48000", "-b:a", "160k",
                        str(OUT / f"ARNUM_{k}.mp3")], check=True)
        raw.unlink()
        idx.append({"file": f"ARNUM_{k}.mp3", "text": t})
    (OUT / "arnum_index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1))

asyncio.run(main())
