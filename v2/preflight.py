"""Check ElevenLabs before a build: is the key there, which plan, how many characters are left,
and can the API speak with both chosen voices? Prints a short report and writes preflight.json.
Never prints the key."""
import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent


def main(out):
    rep = {"key": bool(os.environ.get("ELEVENLABS_API_KEY", "").strip())}
    cfg = json.loads((ROOT / "config.json").read_text())
    ids, model = cfg.get("elevenlabs_voice_ids") or {}, cfg.get("elevenlabs_model")
    if not rep["key"]:
        rep["problem"] = "ELEVENLABS_API_KEY secret is missing"
    else:
        H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"].strip()}
        try:
            r = requests.get("https://api.elevenlabs.io/v1/user/subscription", headers=H, timeout=30)
            if r.ok:
                s = r.json()
                rep["plan"] = {k: s.get(k) for k in ("tier", "status", "character_count", "character_limit",
                                                     "next_character_count_reset_unix", "can_use_instant_voice_cloning")}
            else:
                rep["plan_error"] = f"{r.status_code} {r.text[:200]}"
        except Exception as e:
            rep["plan_error"] = type(e).__name__
        rep["voices"] = {}
        for lang, vid in ids.items():
            v = {"id": vid}
            try:
                r = requests.get(f"https://api.elevenlabs.io/v1/voices/{vid}", headers=H, timeout=30)
                v["in_account"] = r.ok
                if r.ok:
                    v["name"], v["category"] = r.json().get("name"), r.json().get("category")
                else:
                    v["lookup"] = f"{r.status_code} {r.text[:160]}"
                t = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128",
                                  headers=H, json={"text": "EGX." if lang == "en" else "البورصة.", "model_id": model},
                                  timeout=60)
                v["speaks"] = t.ok and len(t.content) > 500
                if not t.ok:
                    v["speak_error"] = f"{t.status_code} {t.text[:200]}"
            except Exception as e:
                v["error"] = type(e).__name__
            rep["voices"][lang] = v
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    ok = rep["key"] and all(v.get("speaks") for v in rep.get("voices", {}).values())
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "preflight.json"))
