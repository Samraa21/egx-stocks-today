"""Google's ready-made Gemini voices (1 Jan 2027). Switched off: used only for a language whose voice_engine in
config.json is "gemini", with the key in the GitHub secret GEMINI_API_KEY.

The text goes in as the exact transcript and the style separately, so the style is never read out. Google sends no
word times, so they are worked out from the sound: words share the time in which the voice is speaking, by length,
and pauses stay pauses (captions and highlights need this)."""
import base64
import json
import os
import re
import subprocess
import time
from pathlib import Path

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


def audio_of(reply):
    """the WAV bytes in Google's reply, or b"" when it sent none"""
    found = [c.get("data") for s in reply.get("steps") or [] if s.get("type") == "model_output"
             for c in s.get("content") or [] if c.get("type") == "audio" and c.get("data")]
    return base64.b64decode(found[-1]) if found else b""


def word_times(spoken, secs, pauses):
    """[[start, duration, word], ...]. pauses = [(from, to)] silent parts"""
    talk, at = [], 0.0
    for a, b in sorted(pauses):
        if a > at:
            talk.append((at, a))
        at = max(at, b)
    if at < secs:
        talk.append((at, secs))
    talk = talk or [(0.0, secs)]
    total = sum(b - a for a, b in talk)

    def clock(x):
        for a, b in talk:
            if x < b - a:
                return a + x
            x -= b - a
        return talk[-1][1]
    words = spoken.split()
    size = [len(re.sub(r"[^\w]", "", w)) + 1.5 for w in words]
    step, x, out = total / (sum(size) or 1), 0.0, []
    for w, n in zip(words, size):
        a = clock(x)
        x += n * step
        out.append([a, max(0.05, min(n * step, clock(x - 1e-6) - a)), w])
    return out


def silences(path, secs):
    import make
    r = subprocess.run([make.ff(), "-hide_banner", "-i", str(path), "-af", "silencedetect=noise=-38dB:d=0.15", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    a = [max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", r)]
    b = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]
    return list(zip(a, b + [secs] * (len(a) - len(b))))


def many(jobs):
    """voice lines one after another (the free plan allows few requests a minute). jobs = [(text, lang, path)]"""
    import requests
    import make
    import speak
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("[tts] STOPPED: the Google voice key is missing (GitHub secret GEMINI_API_KEY). "
                         "No videos were made with the wrong voice.")
    for text, lang, path in jobs:
        path, spoken = Path(path), speak.for_voice(text, lang)
        model, voice, style = make.gemini_cfg(lang)
        if not voice:
            raise SystemExit(f"[tts] STOPPED: no Google voice is picked for {lang} (config.json > gemini > voices)")
        body = {"model": model,
                "input": [{"type": "user_input", "content": [{"type": "text", "text": spoken, "annotations": [
                    {"type": "speech_metadata", "style": style}]}]}],
                "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": voice}]}}
        why, redone = "", 0
        for attempt in range(6):
            try:
                r = requests.post(URL, headers={"x-goog-api-key": key}, json=body, timeout=240)
            except requests.RequestException as e:
                why = type(e).__name__
                time.sleep(3 + 3 * attempt)
                continue
            if r.status_code in (400, 401, 403, 404):
                raise SystemExit(f"[tts] Google refused the voice request ({r.status_code}): {r.text[:200]}")
            if r.status_code == 429 and re.search(r"per.?day", r.text, re.I):
                raise SystemExit("[tts] Google: the voice limit for today is used up")
            wav = audio_of(r.json()) if r.status_code == 200 else b""
            if not wav:
                why = f"{r.status_code} {r.text[:120] if r.status_code != 200 else 'no audio'}"
                time.sleep(20 if r.status_code == 429 else 3 + 3 * attempt)
                continue
            raw = path.with_suffix(".wav")
            raw.write_bytes(wav)
            make.run([make.ff(), "-y", "-loglevel", "error", "-i", str(raw), "-ar", "44100", "-b:a", "128k", str(path)])
            raw.unlink()
            why = make.voice_qa(path, spoken)
            if why and redone < 2:      # a stall or a cut-off: once more, twice at most
                redone += 1
                print(f"[tts] {lang} {path.name} redone: {why}", flush=True)
                continue
            if why:
                print(f"[tts] WARNING {lang} {path.name} kept after 2 redos: {why}", flush=True)
            secs = make.dur(path)
            path.with_suffix(".json").write_text(json.dumps(word_times(spoken, secs, silences(path, secs)), ensure_ascii=False))
            break
        else:
            raise RuntimeError(f"Google voice failed for {lang} {path.name}: {why}")
