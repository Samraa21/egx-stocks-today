"""Step 3a: AI voice. One audio file per scene, so the picture changes exactly when the voice does.

Engines:
  edge   - free Microsoft neural voices (incl. Egyptian Arabic). Default.
  eleven - ElevenLabs (paid plan needed for a monetised channel). Set key + voice ids in config.json.
  silent - test mode, no internet: makes silence of the estimated speaking length.
"""
import asyncio
import re
import subprocess

import requests

from media import ffmpeg_exe


def duration(path):
    out = subprocess.run([ffmpeg_exe(), "-i", str(path)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", out)
    if not m:
        raise RuntimeError(f"Could not read audio length of {path}")
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def _edge(text, voice, rate, path):
    import edge_tts

    import time

    async def go():
        await edge_tts.Communicate(text, voice, rate=rate).save(str(path))
    # The free service sometimes drops a request ("No audio was received"); retry before giving up.
    for attempt in range(4):
        try:
            asyncio.run(go())
            return
        except Exception:
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))


def _eleven(text, key, voice_id, path):
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        headers={"xi-api-key": key, "Content-Type": "application/json"},
        json={"text": text, "model_id": "eleven_multilingual_v2"}, timeout=120)
    r.raise_for_status()
    path.write_bytes(r.content)


def _silent(text, path):
    secs = max(2.0, len(text.split()) / 2.6)
    subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "anullsrc=r=24000:cl=mono", "-t", f"{secs:.2f}", "-c:a", "libmp3lame", str(path)], check=True)


def speak(text, lang, cfg, path, engine=None):
    engine = engine or cfg["tts_engine"]
    if engine == "silent":
        _silent(text, path)
    elif engine == "eleven" and cfg.get("elevenlabs_api_key"):
        _eleven(text, cfg["elevenlabs_api_key"], cfg["elevenlabs_voice_ids"][lang], path)
    else:
        _edge(text, cfg["voices"][lang], cfg.get("voice_rate", "+0%"), path)
    return duration(path)
