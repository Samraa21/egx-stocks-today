"""Auto-posting with one approval (Mr Samra, 8 Dec 2026).

After the daily video is built, the bot sends Mr Samra a Telegram message with today's titles and a preview.
He taps "Post it" and everything goes out on its own; "Skip" posts nothing.

    python v2/publish.py ask  --run RUN_ID --dir PACK_DIR   # send the approval message, then wait for the tap
    python v2/publish.py poll                                # check for a tap on any recent pack (backup, runs on a timer)
    python v2/publish.py hello                               # tell the bot owner their chat id (setup)

Secrets (GitHub > Settings > Secrets and variables > Actions), never printed:
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
    YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
Platforms without their secrets are skipped, so each one can be switched on when its setup is done.
"""
import argparse
import datetime as dt
import io
import json
import os
import re
import sys
import time
import zipfile
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state" / "published.json"
CAIRO = ZoneInfo("Africa/Cairo")

# What goes to YouTube each trading day. YouTube allows about 6 uploads a day on the free quota (1,600 units each).
YT_LONG = ["ar", "en"]                       # long reviews: public as soon as you approve
YT_SHORTS = ["AR_1", "AR_2", "AR_3", "AR_4", "EN_1", "EN_2", "EN_3", "EN_4"]  # all 8 Shorts, scheduled through the evening
SHORT_SLOTS_CAIRO = ["16:00", "16:45", "17:30", "18:15", "19:00", "19:45", "20:30", "21:15"]

CHAT_FILE = ROOT / "state" / "telegram_chat.json"


def env(k, d=None):
    v = os.environ.get(k) or d
    if k == "TELEGRAM_CHAT_ID" and not v and CHAT_FILE.exists():
        v = str(json.loads(CHAT_FILE.read_text()).get("chat_id") or "") or None
    return v


# ---------- Telegram ----------
def tg(method, **kw):
    tok = env("TELEGRAM_BOT_TOKEN")
    files = kw.pop("_files", None)
    for attempt in range(4):
        try:
            r = requests.post(f"https://api.telegram.org/bot{tok}/{method}", data=kw if files else None,
                              json=None if files else kw, files=files, timeout=120)
            break
        except requests.RequestException:
            if attempt == 3:
                print(f"Telegram {method}: no connection")
                return None
            time.sleep(5)
    try:
        j = r.json()
    except ValueError:
        j = {"ok": False}
    if not j.get("ok"):
        print(f"Telegram {method} failed ({r.status_code})")
    return j.get("result")


def updates(offset=None):
    return tg("getUpdates", offset=offset, timeout=0, allowed_updates=["message", "callback_query"]) or []


def confirm(upds):
    if upds:
        updates(upds[-1]["update_id"] + 1)


# ---------- the day's pack ----------
def parse_long(txt):
    m = re.search(r"TITLE:\n(.+?)\n\nDESCRIPTION:\n(.*?)\n\nTAGS:\n(.+?)\n", txt, re.S)
    if not m:
        return None
    return {"title": m.group(1).strip(), "desc": m.group(2).strip(),
            "tags": [t.strip() for t in m.group(3).split(",") if t.strip()]}


def parse_shorts(txt):
    out = {}
    for m in re.finditer(r"=== SHORT (\S+?)\.mp4[^\n]*===\nTITLE:\n(.+?)\nDESCRIPTION:\n(.+?)(?:\n|$)", txt):
        out[m.group(1)] = {"title": m.group(2).strip(), "desc": m.group(3).strip()}
    return out


def plan(pack):
    """everything that will be posted, read from the files the pipeline already writes"""
    items = []
    for lang in YT_LONG:
        f, v = pack / f"youtube_{lang}.txt", pack / f"review_{lang.upper()}.mp4"
        if f.exists() and v.exists():
            meta = parse_long(f.read_text(encoding="utf-8"))
            if meta:
                items.append({"kind": "long", "file": v, "lang": lang, **meta})
    shorts = {}
    for lang in ("en", "ar"):
        f = pack / f"youtube_shorts_{lang}.txt"
        if f.exists():
            shorts.update(parse_shorts(f.read_text(encoding="utf-8")))
        f = pack / f"youtube_{lang}.txt"
        if f.exists():
            shorts.update({k: v for k, v in parse_shorts(f.read_text(encoding="utf-8")).items() if k not in shorts})
    slot = 0
    for name in YT_SHORTS:
        v = pack / "shorts" / f"{name}.mp4"
        if v.exists() and name in shorts:
            items.append({"kind": "short", "file": v, "name": name, "slot": SHORT_SLOTS_CAIRO[slot % len(SHORT_SLOTS_CAIRO)],
                          "tags": ["EGX", "EGX30", "البورصة المصرية"], **shorts[name]})
            slot += 1
    return items


def download_pack(run_id, dest):
    repo, tok = env("GITHUB_REPOSITORY"), env("GITHUB_TOKEN")
    h = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}
    arts = requests.get(f"https://api.github.com/repos/{repo}/actions/runs/{run_id}/artifacts", headers=h, timeout=60).json()
    art = next((a for a in arts.get("artifacts", []) if a["name"].startswith("EGX_") and not a["expired"]), None)
    if not art:
        return None
    z = requests.get(art["archive_download_url"], headers=h, timeout=600)
    zipfile.ZipFile(io.BytesIO(z.content)).extractall(dest)
    return Path(dest)


# ---------- YouTube ----------
def yt_token():
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": env("YT_CLIENT_ID"), "client_secret": env("YT_CLIENT_SECRET"),
        "refresh_token": env("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"}, timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"YouTube sign-in failed ({r.status_code}). The refresh token may need renewing.")
    return r.json()["access_token"]


_late = [0]
NOW = [False]  # "now" command: everything public immediately


def publish_at(slot):
    """the Short's Cairo time slot; if that has passed (late approval), space them 45 min apart from now"""
    hh, mm = map(int, slot.split(":"))
    now = dt.datetime.now(CAIRO)
    t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if t < now + dt.timedelta(minutes=15):
        t = now + dt.timedelta(minutes=15 + 45 * _late[0])
        _late[0] += 1
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def yt_upload(tok, it):
    status = {"selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if it["kind"] == "short":
        status.update(privacyStatus="private", publishAt=publish_at(it["slot"]))
    else:
        status["privacyStatus"] = "public"
    body = {"snippet": {"title": it["title"][:100], "description": it["desc"][:4900], "tags": it["tags"],
                        "categoryId": "25", "defaultLanguage": "ar" if re.search("[؀-ۿ]", it["title"]) else "en"},
            "status": status,
            "recordingDetails": {"locationDescription": "Cairo, Egypt",
                                 "location": {"latitude": 30.0444, "longitude": 31.2357}}}
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status,recordingDetails",
                      headers={**h, "Content-Type": "application/json", "X-Upload-Content-Type": "video/mp4"},
                      json=body, timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"YouTube refused the upload ({r.status_code}): {r.text[:300]}")
    with open(it["file"], "rb") as f:
        r = requests.put(r.headers["Location"], headers={**h, "Content-Type": "video/mp4"}, data=f, timeout=1800)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"YouTube upload failed ({r.status_code}): {r.text[:300]}")
    vid = r.json()["id"]
    thumb = it["file"].parent / "thumbnail.png"
    if it["kind"] == "long" and thumb.exists():
        requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                      headers={**h, "Content-Type": "image/png"}, data=thumb.read_bytes(), timeout=120)
    return vid


# ---------- state ----------
def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


# ---------- steps ----------
def post_all(run_id, pack):
    s = load_state()
    if s.get(str(run_id), {}).get("done"):
        tg("sendMessage", chat_id=env("TELEGRAM_CHAT_ID"), text="Already posted, nothing sent twice.")
        return
    items, lines = plan(pack), []
    if env("YT_REFRESH_TOKEN"):
        tok = yt_token()
        long_ids = {}
        for it in items:
            try:
                if it["kind"] == "short":
                    # point each Short to today's long review in the same language (Arabic Short -> Arabic review)
                    lang = "ar" if it.get("name", "").startswith("AR") else "en"
                    if long_ids.get(lang):
                        lead = "▶️ الفيديو الكامل: " if lang == "ar" else "▶️ Full video: "
                        it["desc"] = f"{lead}https://youtu.be/{long_ids[lang]}\n{it['desc']}"
                if NOW[0] and it["kind"] == "short":
                    it["kind"] = "short_now"  # public right away, no schedule
                vid = yt_upload(tok, it)
                if NOW[0]:
                    time.sleep(60)  # 1 min apart so they show in order
                if it["kind"] == "long":
                    long_ids[it["lang"]] = vid
                when = "now" if it["kind"] != "short" else f"at {it['slot']} Cairo"
                lines.append(f"✅ YouTube {when}: {it['title'][:60]}\nhttps://youtu.be/{vid}")
            except Exception as e:  # keep going with the rest
                lines.append(f"⚠️ YouTube: {it['title'][:60]}\n{e}")
    else:
        lines.append("YouTube not connected yet: nothing uploaded there.")
    lines.append("TikTok, Instagram and Facebook: not connected yet, post those by hand for now.")
    s[str(run_id)] = {"done": True, "at": dt.datetime.now(CAIRO).isoformat(timespec="minutes")}
    save_state(s)
    print("\n".join(lines))
    tg("sendMessage", chat_id=env("TELEGRAM_CHAT_ID"), text="\n\n".join(lines), disable_web_page_preview=True)
    send_shorts(items)


def send_shorts(items):
    """TikTok / Instagram / Facebook: send each Short with its caption, ready to save and post"""
    me = env("TELEGRAM_CHAT_ID")
    if not me:
        return
    tg("sendMessage", chat_id=me, text="For TikTok, Instagram and Facebook: each Short below with its caption. "
       "Save the video, copy the caption, post, and set the location to Cairo, Egypt.")
    for it in [i for i in items if i["kind"] == "short"]:
        cap = it["title"].replace("#shorts", "").strip() + "\n" + it["desc"] + "\n#EGX #EGX30 #البورصة_المصرية #البورصة #مصر"
        if it["file"].stat().st_size < 49_000_000:
            with open(it["file"], "rb") as f:
                tg("sendVideo", chat_id=me, caption=cap[:1000], _files={"video": f})


def handle(upds, pack_for):
    """act on taps; pack_for(run_id) -> pack folder or None"""
    me = str(env("TELEGRAM_CHAT_ID"))
    for u in upds:
        q = u.get("callback_query")
        if not q or str(q["message"]["chat"]["id"]) != me:
            continue
        what, _, run_id = q.get("data", "").partition(":")
        tg("answerCallbackQuery", callback_query_id=q["id"], text="Posting…" if what == "ok" else "Skipped")
        tg("editMessageReplyMarkup", chat_id=me, message_id=q["message"]["message_id"], reply_markup={"inline_keyboard": []})
        if what == "ok":
            pack = pack_for(run_id)
            if pack:
                post_all(run_id, pack)
            else:
                tg("sendMessage", chat_id=me, text="Couldn't find that day's videos any more (older than 14 days?).")
        elif what == "no":
            s = load_state()
            s[run_id] = {"done": True, "skipped": True}
            save_state(s)
            tg("sendMessage", chat_id=me, text="Skipped: nothing was posted.")
        yield run_id


def ask(run_id, pack, wait_min):
    me = env("TELEGRAM_CHAT_ID")
    items = plan(pack)
    if not items:
        print("Nothing to post in this pack.")
        return
    longs = [i for i in items if i["kind"] == "long"]
    shorts = [i for i in items if i["kind"] == "short"]
    text = ("📈 Today's EGX videos are ready.\n\nCheck the numbers, then tap Post it.\n\n"
            + "\n".join(f"▶️ {i['title']}" for i in longs)
            + "\n\nShorts (scheduled, Cairo time):\n" + "\n".join(f"• {i['slot']}  {i['title']}" for i in shorts)
            + f"\n\nAll files: https://github.com/{env('GITHUB_REPOSITORY')}/actions/runs/{run_id}")
    prev = pack / "shorts" / "AR_1.mp4"
    if prev.exists() and prev.stat().st_size < 49_000_000:
        with open(prev, "rb") as f:
            tg("sendVideo", chat_id=me, caption="Preview: AR_1", _files={"video": f})
    tg("sendMessage", chat_id=me, text=text[:4000], disable_web_page_preview=True,
       reply_markup={"inline_keyboard": [[{"text": "✅ Post it", "callback_data": f"ok:{run_id}"},
                                          {"text": "❌ Skip", "callback_data": f"no:{run_id}"}]]})
    end = time.time() + wait_min * 60
    while time.time() < end:
        upds = updates()
        done = list(handle(upds, lambda r: pack if r == str(run_id) else download_pack(r, f"/tmp/pack_{r}")))
        confirm(upds)
        if str(run_id) in done:
            return
        time.sleep(10)
    print("No tap yet; the timer job will keep checking for 24 hours.")


def poll():
    upds = updates()
    list(handle(upds, lambda r: download_pack(r, f"/tmp/pack_{r}")))
    confirm(upds)


def hello():
    """setup helper: replies to /start with the chat id, in Telegram only (never in the public log)"""
    me = tg("getMe") or {}
    print(f"Token belongs to bot @{me.get('username')}")
    upds = updates()
    for u in upds:
        m = u.get("message")
        if m and m.get("text", "").strip().lower().lstrip("/").startswith("start"):
            CHAT_FILE.write_text(json.dumps({"chat_id": m["chat"]["id"]}))
            tg("sendMessage", chat_id=m["chat"]["id"],
               text="Hi Mr Samra. You're connected: I'll message you here every trading day before anything is posted.")
    confirm(upds)
    print(f"Answered {sum(1 for u in upds if u.get('message'))} message(s).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ask", "poll", "hello", "post", "now", "check", "public", "shorts", "test", "send"])
    ap.add_argument("--run")
    ap.add_argument("--dir")
    ap.add_argument("--wait", type=int, default=240)
    a = ap.parse_args()
    if not env("TELEGRAM_BOT_TOKEN") and a.cmd != "post":
        print("TELEGRAM_BOT_TOKEN is not set yet: auto-posting is off.")
        sys.exit(0)
    if a.cmd == "check":
        tok = yt_token()
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "status,processingDetails,snippet,contentDetails", "id": a.run},
                         headers={"Authorization": f"Bearer {tok}"}, timeout=60).json()
        for v in r.get("items", []):
            st, pd = v["status"], v.get("processingDetails", {})
            print(v["id"], "|", st.get("uploadStatus"), "|", pd.get("processingStatus"), "|", st.get("privacyStatus"), "|",
                  st.get("publishAt", "-"), "|", st.get("containsSyntheticMedia"), "|", v["contentDetails"].get("duration"), "|", v["snippet"]["title"][:50])
        sys.exit(0)
    if a.cmd == "public":
        # make scheduled videos public right now (run_id = comma-separated video ids)
        tok = yt_token()
        h = {"Authorization": f"Bearer {tok}"}
        for vid in [v.strip() for v in a.run.split(",") if v.strip()]:
            r = requests.put("https://www.googleapis.com/youtube/v3/videos?part=status", headers=h, timeout=60,
                             json={"id": vid, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False,
                                                         "containsSyntheticMedia": True}})
            print(vid, "public now" if r.status_code == 200 else f"failed ({r.status_code}): {r.text[:200]}")
        sys.exit(0)
    if a.cmd == "shorts":
        # upload extra Shorts public right now: --run "RUN_ID:AR_4,EN_2"
        run, _, rest = a.run.partition(":")
        names, _, longs = rest.partition(":")
        lid = dict(zip(["ar", "en"], longs.split(","))) if longs else {}
        pack = download_pack(run, f"/tmp/pack_{run}")
        if not pack:
            sys.exit("Couldn't find that run's videos.")
        globals()["YT_SHORTS"] = [n.strip() for n in names.split(",") if n.strip()]
        tok = yt_token()
        for it in plan(pack):
            if it["kind"] != "short":
                continue
            it.pop("slot", None)
            it["kind"] = "short_now"
            lang = "ar" if it["name"].startswith("AR") else "en"
            if lid.get(lang):
                lead = "▶️ الفيديو الكامل: " if lang == "ar" else "▶️ Full video: "
                it["desc"] = f"{lead}https://youtu.be/{lid[lang]}\n{it['desc']}"
            try:
                print("public now:", it["name"], "https://youtu.be/" + yt_upload(tok, it))
            except Exception as e:
                print("failed:", it["name"], e)
        sys.exit(0)
    if a.cmd == "now":
        NOW[0] = True
        a.cmd = "post"
    if a.cmd == "post":
        # direct post with no Telegram tap (Mr Samra approved in chat)
        pack = download_pack(a.run, f"/tmp/pack_{a.run}")
        if not pack:
            sys.exit("Couldn't find that run's videos.")
        if not env("TELEGRAM_CHAT_ID"):
            globals()["tg"] = lambda *x, **k: None
        post_all(a.run, pack)
        print("Posted.")
    elif a.cmd == "hello":
        hello()
    elif a.cmd == "send":
        pack = download_pack(a.run, f"/tmp/pack_{a.run}")
        if not pack:
            sys.exit("Couldn't find that run's videos.")
        send_shorts(plan(pack))
        print("Sent the Shorts to Telegram.")
    elif a.cmd == "test":
        ok = tg("sendMessage", chat_id=env("TELEGRAM_CHAT_ID"),
                text="✅ Test from EGX Poster: you're connected. Every trading day after the videos are built, I'll send you the titles here with Post it / Skip.")
        print("Test message sent." if ok else "Test message failed.")
    elif not env("TELEGRAM_CHAT_ID"):
        print("TELEGRAM_CHAT_ID is not set yet: send /start to the bot, then run the 'hello' step.")
    elif a.cmd == "ask":
        ask(a.run, Path(a.dir), a.wait)
    else:
        poll()
