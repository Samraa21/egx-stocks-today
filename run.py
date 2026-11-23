"""EGX Stocks Today: one command makes today's Arabic + English videos from real market data.

  python run.py            normal daily run (the scheduler calls this after the market closes)
  python run.py --force    run even if it looks like a weekend/holiday (re-make today's video)
  python run.py --check    only test that data + voice services are reachable
  python run.py --voices   make voice samples in voice_samples/ so you can pick a voice
  python run.py --test     offline test with SAMPLE data (videos are watermarked TEST)
"""
import json
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import script_writer  # noqa: E402
from render import draw_scene, assemble  # noqa: E402
from tts import speak  # noqa: E402

VOICE_CHOICES = {
    "ar": ["ar-EG-ShakirNeural", "ar-EG-SalmaNeural", "ar-SA-HamedNeural", "ar-AE-HamdanNeural"],
    "en": ["en-US-AndrewNeural", "en-US-GuyNeural", "en-GB-RyanNeural", "en-US-AvaNeural"],
}


def notify(msg):
    if sys.platform == "darwin":
        subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "EGX Stocks Today"'])
    print(msg)


def make_videos(snapshot, cfg, out_dir, test=False):
    """One English visual design; one video per voice language (English voice, Arabic voice)."""
    import news
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "data.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2))
    items = [] if (test or not cfg.get("include_news")) else news.collect(snapshot, "en")
    visual = script_writer.build(snapshot, items, "en")          # what is shown on screen (English)
    work = out_dir / "_work"
    work.mkdir(exist_ok=True)
    pngs = []
    for i, sc in enumerate(visual):
        png = work / f"s{i:02d}.png"
        draw_scene(sc, "en", cfg, snapshot["session_date"], i, len(visual), png, test=test)
        pngs.append(png)
    results = []
    for lang in cfg["languages"]:
        spoken = script_writer.build(snapshot, items, lang)       # what the voice says
        assert [s["kind"] for s in spoken] == [s["kind"] for s in visual], "voice and visuals out of sync"
        parts = []
        for i, sc in enumerate(spoken):
            mp3 = work / f"{lang}_s{i:02d}.mp3"
            secs = speak(sc["text"], lang, cfg, mp3, engine="silent" if test else None)
            parts.append((pngs[i], mp3, secs))
        lw = work / lang
        lw.mkdir(exist_ok=True)
        video = out_dir / f"EGX_{snapshot['session_date']}_{lang.upper()}-voice.mp4"
        assemble(parts, video, lw)
        (out_dir / f"script_{lang}.txt").write_text("\n\n".join(s["text"] for s in spoken), encoding="utf-8")
        meta = script_writer.youtube_metadata(snapshot, spoken, lang)
        (out_dir / f"youtube_{lang}.txt").write_text(
            f"TITLE:\n{meta['title']}\n\nDESCRIPTION:\n{meta['description']}\n\nTAGS:\n{meta['tags']}\n", encoding="utf-8")
        results.append(video)
    if not test:
        shutil.rmtree(work, ignore_errors=True)
    return results


def main():
    cfg = json.loads((HERE / "config.json").read_text())
    args = set(sys.argv[1:])

    if "--test" in args:
        snap = json.loads((HERE / "sample_data_TEST.json").read_text())
        vids = make_videos(snap, cfg, HERE / "videos" / "TEST", test=True)
        print("Test videos:", *vids, sep="\n  ")
        return

    if "--voices" in args:
        out = HERE / "voice_samples"
        out.mkdir(exist_ok=True)
        lines = {"ar": "البورصة المصرية اليوم. المؤشر الرئيسي إيجي إكس 30 ارتفع بنسبة واحد فاصل اتنين في المية.",
                 "en": "EGX Stocks Today. The EGX30 rose one point two percent, closing at fifty one thousand points."}
        for lang, voices in VOICE_CHOICES.items():
            for v in voices:
                speak(lines[lang], lang, {**cfg, "voices": {lang: v}, "tts_engine": "edge"}, out / f"{v}.mp3")
        notify(f"Voice samples ready in {out}")
        return

    import egx_data
    if "--check" in args:
        idx = egx_data.fetch_indices()
        print("EGX30 from TradingView:", idx.get("EGX30"))
        (HERE / "state").mkdir(exist_ok=True)
        speak("test", "en", cfg, HERE / "state" / "check.mp3")
        print("Voice OK. Everything works.")
        return

    try:
        snap = egx_data.build_snapshot(cfg, HERE / "state", force="--force" in args)
    except egx_data.NoNewSession as e:
        print("No video today:", e)
        return
    vids = make_videos(snap, cfg, HERE / "videos" / snap["session_date"])
    notify(f"Today's videos are ready ({snap['session_date']}). EGX30 {snap['indices']['EGX30']['change']:+.2f}%")
    if sys.platform == "darwin":
        subprocess.run(["open", str(vids[0].parent)])


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        notify("Video run FAILED. Open logs/run.log in the EGX-Stocks-Today folder.")
        sys.exit(1)
