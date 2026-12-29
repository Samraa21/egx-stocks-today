"""Check every platform key without posting anything (Mr Samra, 20 Dec 2026).

Run it from GitHub: Actions > EGX auto-post > Run workflow > cmd: keys.
It only reads: ElevenLabs plan and voices, the Facebook Page and Instagram account the Meta token opens,
and whether Buffer has the TikTok account connected. Prints a short report and sends it to Telegram.
Never prints a key."""
import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import platforms  # noqa: E402


def env(k):
    v = os.environ.get(k, "")
    return v.strip() if v and v.strip() else None


def eleven(speak=True):
    """speak=False (the daily and morning pre-checks): no test lines, so the check itself costs no characters"""
    if not env("ELEVENLABS_API_KEY"):
        return "missing: ELEVENLABS_API_KEY (the daily run waits for it and makes no videos with the wrong voice)"
    H = {"xi-api-key": env("ELEVENLABS_API_KEY")}
    cfg = json.loads((ROOT / "config.json").read_text())
    bad = []
    probe = requests.get("https://api.elevenlabs.io/v1/user/subscription", headers=H, timeout=30)
    if "invalid_api_key" in probe.text:
        msg = (probe.json().get("detail") or {}).get("message", "") if probe.headers.get("content-type", "").startswith("application/json") else ""
        if "key ID" in msg:
            return ("problem: the saved value is the key's ID, not the key. In ElevenLabs make a new API key and copy "
                    "the long value that starts with sk_ (shown only once), then replace ELEVENLABS_API_KEY in GitHub")
        return "problem: ElevenLabs says the key isn't valid; make a new key and replace ELEVENLABS_API_KEY in GitHub"
    names = []
    for lang, vid in (cfg.get("elevenlabs_voice_ids") or {}).items():
        r = requests.get(f"https://api.elevenlabs.io/v1/voices/{vid}", headers=H, timeout=30)
        if r.ok:
            j = r.json()
            names.append(f"{lang.upper()} {j.get('name')} ({j.get('category')}, {(j.get('labels') or {}).get('language') or (j.get('labels') or {}).get('accent') or '-'})")
        if not r.ok:
            bad.append(f"{lang} voice not in your account ({r.status_code})")
        if not speak:
            continue
        t = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128", headers=H,
                          json={"text": "EGX." if lang == "en" else "البورصة.", "model_id": cfg.get("elevenlabs_model")}, timeout=60)
        if t.ok and len(t.content) > 500:
            line = ("The EGX30 closed at forty one thousand points today, up one point two percent, "
                    "with Commercial International Bank leading the gains." if lang == "en" else
                    "إيجي إكس تلاتين قفل النهارده عند واحد وأربعين ألف نقطة، طالع واحد وتلاتة من عشرة في المية.")
            lt = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128", headers=H,
                               json={"text": line, "model_id": cfg.get("elevenlabs_model"), "language_code": lang}, timeout=90)
            if lt.ok:
                secs = len(lt.content) * 8 / 128000
                wps = len(line.split()) / max(secs, 0.1)
                names.append(f"{lang.upper()} test line {secs:.1f}s, {wps:.1f} words/s" + ("" if 1.0 <= wps <= 4.6 else " (OFF PACE)"))
                if not 1.0 <= wps <= 4.6:
                    bad.append(f"{lang} voice speaks at an odd pace ({wps:.1f} words/s)")
        if not (t.ok and len(t.content) > 500):
            bad.append(f"{lang} voice can't speak ({t.status_code} {t.text[:120]})")
    s = requests.get("https://api.elevenlabs.io/v1/user/subscription", headers=H, timeout=30)
    if s.status_code == 401:
        return "key refused: make a new ElevenLabs key"
    left = "" if s.ok else f" (plan lookup {s.status_code} {s.text[:160]})"
    if s.ok:
        j = s.json()
        left = f", plan {j.get('tier')}, {j.get('character_limit', 0) - j.get('character_count', 0):,} characters left"
    return (("OK, both voices speak: " if speak else "OK, both voices found: ") + "; ".join(names) + left) if not bad else "problem: " + "; ".join(bad) + left


def meta():
    if not env("META_PAGE_TOKEN"):
        return {"Facebook": "missing: META_PAGE_TOKEN", "Instagram": "missing: META_PAGE_TOKEN"}
    out = {}
    try:
        m = platforms.meta_account()
    except Exception as e:
        t = f"problem: {type(e).__name__ if isinstance(e, requests.RequestException) else e}"
        return {"Facebook": t, "Instagram": t}
    out["Facebook"] = f"OK, Page: {m['name']}"
    get = lambda path, **p: platforms._json(requests.get(platforms.graph(path), params={**p, "access_token": m["token"]}, timeout=30))
    if m["ig"]:
        r = get(m["ig"], fields="username")
        out["Instagram"] = f"OK, @{r['username']}" if "username" in r else f"problem: {platforms.why(r)}"
    else:
        out["Instagram"] = "problem: no Instagram account is linked to the Page this token opens"
    r = get(platforms.place(), fields="name,location")
    out["Location"] = f"OK, {r['name']}" if "name" in r else f"couldn't be read ({platforms.why(r)[:120]}); the first post will show"
    d = platforms._json(requests.get(platforms.graph("debug_token"), params={"input_token": env("META_PAGE_TOKEN"),
                                                                             "access_token": env("META_PAGE_TOKEN")}, timeout=30)).get("data") or {}
    if d:
        need = {"pages_show_list", "pages_read_engagement", "pages_manage_posts", "pages_manage_engagement", "pages_read_user_content",
                "instagram_basic", "instagram_content_publish", "instagram_manage_comments"}
        miss = sorted(need - set(d.get("scopes") or []))
        if miss:
            out["Meta permissions"] = "missing: " + ", ".join(miss)
        if d.get("expires_at"):
            import datetime as dt
            out["Meta token"] = f"stops on {dt.date.fromtimestamp(d['expires_at'])}: make one that never expires (system user)"
    return out


def tiktok():
    if not platforms.connected("tiktok"):
        return "missing: BUFFER_API_KEY (TikTok Shorts come to Telegram to post by hand)"
    try:
        c = platforms.buffer_tiktok()[1]
    except Exception as e:
        return f"problem: {type(e).__name__ if isinstance(e, requests.RequestException) else e}"
    return f"OK, @{c.get('name') or c.get('displayName')}, through Buffer"


def youtube():
    """signs in with the refresh token, as the uploader does, and names the channel it opens"""
    if not all(env(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        return "missing a YT_ secret"
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": env("YT_CLIENT_ID"), "client_secret": env("YT_CLIENT_SECRET"),
        "refresh_token": env("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"}, timeout=60)
    if r.status_code != 200:
        try:
            j = r.json()
            why = f"{j.get('error')}: {j.get('error_description', '')}"
        except Exception:
            why = r.text[:160]
        return f"problem: Google refused the sign-in ({why}). The YT_REFRESH_TOKEN needs renewing."
    tok = r.json()["access_token"]
    have = set(r.json().get("scope", "").split())
    note = "" if any(x.endswith("/youtube.force-ssl") for x in have) else \
        " (subtitles and first comments need the youtube.force-ssl permission: tick it when renewing)"
    c = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"},
                     headers={"Authorization": f"Bearer {tok}"}, timeout=60).json()
    items = c.get("items") or []
    return f"OK, channel: {items[0]['snippet']['title']}{note}" if items else f"signed in, but no channel found ({str(c)[:120]})"


def main():
    rep = {"Voices (ElevenLabs)": eleven()}
    rep.update(meta())
    rep["TikTok"] = tiktok()
    rep["YouTube"] = youtube()
    text = "Key check (nothing was posted):\n" + "\n".join(f"• {k}: {v}" for k, v in rep.items())
    print(text)
    chat = env("TELEGRAM_CHAT_ID")
    f = ROOT / "state" / "telegram_chat.json"
    if not chat and f.exists():   # the same place the publisher reads it from
        chat = str(json.loads(f.read_text()).get("chat_id") or "")
    if env("TELEGRAM_BOT_TOKEN") and chat:
        r = requests.post(f"https://api.telegram.org/bot{env('TELEGRAM_BOT_TOKEN')}/sendMessage",
                          data={"chat_id": chat, "text": text}, timeout=30)
        print("Telegram:", "sent" if r.ok else f"failed {r.status_code}")
    else:
        print("Telegram: no bot token or chat id")


if __name__ == "__main__":
    main()
