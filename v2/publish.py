"""Auto-posting with one approval (Mr Samra, 8 Dec 2026).

After the daily video is built, the bot sends Mr Samra a Telegram message with today's titles and a preview.
He taps "Post it" and everything goes out on its own; "Skip" posts nothing.

    python v2/publish.py ask  --run RUN_ID --dir PACK_DIR   # send the approval message, then wait for the tap
    python v2/publish.py poll                                # check for a tap on any recent pack (backup, runs on a timer)
    python v2/publish.py hello                               # tell the bot owner their chat id (setup)

Secrets (GitHub > Settings > Secrets and variables > Actions), never printed:
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
    YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
    TikTok / Instagram / Facebook: see platforms.py
Platforms without their secrets are skipped, so each one can be switched on when its setup is done.
"""
import argparse
import datetime as dt
import io
import json
import subprocess
import os
import re
import sys
import time
import zipfile
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

import platforms

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state" / "published.json"
CAIRO = ZoneInfo("Africa/Cairo")

# What goes to YouTube each trading day. YouTube allows about 6 uploads a day on the free quota (1,600 units each).
YT_LONG = ["ar", "en"]                       # long reviews: public as soon as you approve
# new plan (17 Dec 2026): 3 Shorts per language on YouTube, Arabic and English alternating through the evening
YT_SHORTS = ["AR_1", "EN_1", "AR_2", "EN_2", "AR_3", "EN_3"]
SHORT_SLOTS_CAIRO = ["16:00", "16:20", "18:00", "18:20", "20:00", "20:20"]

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
    for m in re.finditer(r"=== SHORT (\S+?)\.mp4[^\n]*===\nTITLE:\n(.+?)\n(?:SOCIAL:\n(.+?)\n)?DESCRIPTION:\n(.+?)(?:\n|$)", txt):
        out[m.group(1)] = {"title": m.group(2).strip(), "social": (m.group(3) or "").strip(), "desc": m.group(4).strip()}
    return out


# YouTube Shorts from shorts2.py, Arabic and English alternating through the evening
YT_SHORTS2 = ["open_ar", "open_en", "close_ar", "close_en", "lesson_ar", "lesson_en", "money_ar", "money_en",
              "explainer_ar", "explainer_en", "week1_ar", "week1_en", "week2_ar", "week2_en", "week3_ar", "week3_en"]   # 21 Dec 2026: + the open Short, the money lesson, Friday's explainer


def first_comment(m):
    """the comment posted under a Short; YouTube's packs don't carry one, so it comes from the same rules"""
    import rules
    kind = "week" if re.match(r"week\d", m["name"]) else m["name"].split("_")[0]
    return m.get("first_comment") or rules.FIRST_COMMENT.get(kind, rules.FIRST_COMMENT["close"])[m["lang"]]


def shorts2_posts(pack):
    """what shorts2.py made for each app (posts_en.json + posts_ar.json): file, cover, caption, title"""
    out = []
    for f in sorted((pack / "shorts2").glob("posts*.json")):
        out += json.loads(f.read_text(encoding="utf-8"))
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
    metas = shorts2_posts(pack)
    if metas:   # new plan (20 Dec 2026): Shorts made for each app by shorts2.py
        yt = sorted([m for m in metas if m["app"] == "youtube"], key=lambda m: YT_SHORTS2.index(m["name"])
                    if m["name"] in YT_SHORTS2 else 99)
        for k, m in enumerate(yt):
            items.append({"kind": "short", "file": pack / "shorts2" / m["file"], "cover": pack / "shorts2" / m["cover"],
                          "name": f"youtube_{m['name']}", "lang": m["lang"],
                          "slot": SHORT_SLOTS_CAIRO[k % len(SHORT_SLOTS_CAIRO)], "title": m["title"],
                          "desc": m["caption"], "social": "", "tags": ["EGX", "EGX30", "البورصة المصرية"],
                          "first_comment": first_comment(m)})
        return items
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
        raise RuntimeError(f"YouTube sign-in failed ({r.status_code} {r.text[:160]}). The YT_REFRESH_TOKEN secret needs renewing.")
    return r.json()["access_token"]


_late = [0]
STARTED, LIMIT = time.time(), 325 * 60     # publish.yml stops the job at 345 minutes
NOW = [True]   # Mr Samra's standing rule (14 Dec 2026): after the tap everything goes public at once, in order, 1 min apart


def publish_at(slot):
    """the Short's Cairo time slot; if that has passed (late approval), space them 45 min apart from now"""
    hh, mm = map(int, slot.split(":"))
    now = dt.datetime.now(CAIRO)
    t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if t < now + dt.timedelta(minutes=15):
        t = now + dt.timedelta(minutes=15 + 45 * _late[0])
        _late[0] += 1
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def yt_lang(it):
    return it.get("lang") or ("ar" if re.search("[؀-ۿ]", it["title"]) else "en")


def yt_upload(tok, it):
    status = {"selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if it["kind"] == "short":
        status.update(privacyStatus="private", publishAt=publish_at(it["slot"]))
    else:
        status["privacyStatus"] = "public"
    body = {"snippet": {"title": it["title"][:100], "description": it["desc"][:4900], "tags": it["tags"],
                        "categoryId": "25", "defaultLanguage": yt_lang(it), "defaultAudioLanguage": yt_lang(it)},
            "status": status, "paidProductPlacementDetails": {"hasPaidProductPlacement": False}}   # YouTube ignores a location sent by an app
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status,paidProductPlacementDetails",
                      headers={**h, "Content-Type": "application/json", "X-Upload-Content-Type": "video/mp4"},
                      json=body, timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"YouTube refused the upload ({r.status_code}): {r.text[:300]}")
    with open(it["file"], "rb") as f:
        r = requests.put(r.headers["Location"], headers={**h, "Content-Type": "video/mp4"}, data=f, timeout=1800)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"YouTube upload failed ({r.status_code}): {r.text[:300]}")
    vid = r.json()["id"]
    thumb = it["file"].parent / f"thumbnail_{it.get('lang', 'en').upper()}.png"   # each language its own thumbnail
    if not thumb.exists():
        thumb = it["file"].parent / "thumbnail.png"
    if it["kind"] == "long" and thumb.exists():
        try:
            platforms.yt_thumbnail(tok, vid, thumb)
        except Exception as e:   # the video is up: never lose its id over the cover
            it["cover_error"] = str(e)
    return vid


# ---------- state ----------
def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def push_state():
    """Save what is already posted to main right away, not only when the job ends: if the job is stopped halfway,
    the next one must know, or it would post those videos again."""
    if not env("GITHUB_ACTIONS"):
        return
    sh = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=120)
    try:
        sh("config", "user.name", "egx-bot")
        sh("config", "user.email", "egx-bot@users.noreply.github.com")
        sh("add", "state/published.json")
        sh("commit", "-qm", "state: published")
        for _ in range(3):
            if sh("pull", "--rebase", "-X", "theirs", "-q").returncode == 0 and sh("push", "-q").returncode == 0:
                return
            sh("rebase", "--abort")
            time.sleep(5)
        print("state not saved to main yet; the job's last step tries again")
    except Exception as e:
        print("state:", type(e).__name__)


def refresh_state():
    """The job that waits for the tap can be hours old. Read the state from main again before acting on the tap, so it
    never posts something already posted by hand, nor saves its old copy over newer notes (happened 22 Dec 2026)."""
    repo, tok = env("GITHUB_REPOSITORY"), env("GITHUB_TOKEN")
    if not (repo and tok):
        return
    r = requests.get(f"https://api.github.com/repos/{repo}/contents/state/published.json?ref=main", timeout=60,
                     headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github.raw+json"})
    if r.status_code != 200:
        raise RuntimeError(f"couldn't read the latest state ({r.status_code})")
    save_state(r.json())


# ---------- steps ----------
def yt_latest_long(tok, lang):
    """the newest long review already on the channel in this language: the end slide's 'yesterday's review'"""
    h = {"Authorization": f"Bearer {tok}"}
    ch = requests.get(f"{platforms.YT}/channels?part=contentDetails&mine=true", headers=h, timeout=60).json()
    up = (ch.get("items") or [{}])[0].get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
    if not up:
        return None
    items = requests.get(f"{platforms.YT}/playlistItems?part=snippet&maxResults=25&playlistId={up}", headers=h,
                         timeout=60).json().get("items", [])
    for x in items:
        t = x["snippet"]["title"]
        if "#shorts" in t.lower() or bool(re.search("[؀-ۿ]", t)) != (lang == "ar"):
            continue
        return x["snippet"]["resourceId"]["videoId"]
    return None


PACK = [None]   # the pack being posted (for the per-app Shorts)


def post_all(run_id, pack):
    PACK[0] = pack
    s = load_state()
    if s.get(str(run_id), {}).get("done"):
        tg("sendMessage", chat_id=env("TELEGRAM_CHAT_ID"), text="Already posted, nothing sent twice.")
        return
    items, lines, yt_covers, yt_comments, yt_ok, tok = plan(pack), [], [], [], True, None
    if env("YT_REFRESH_TOKEN"):
        try:
            tok = yt_token()
        except Exception as e:      # the sign-in expired: the other apps still go out, and the button comes back for YouTube
            print(e)
            yt_ok = False
            lines.append("⚠️ YouTube didn't let me sign in, so nothing went up there yet. The YT_REFRESH_TOKEN secret in GitHub "
                         f"needs renewing; then tap Post it again and only YouTube goes out.\n{str(e)[:300]}")
    if tok:
        sent = s.setdefault(str(run_id), {}).setdefault("yt", {})   # what is already up, so a second tap never repeats it
        long_ids = {k[5:]: v for k, v in sent.items() if k.startswith("long_")}
        if not s.get("yt_watermark"):
            try:
                platforms.yt_watermark(tok)
                s["yt_watermark"] = dt.date.today().isoformat()
                lines.append("✅ YouTube watermark set on the channel (bottom-right logo, every video).")
            except Exception as e:
                lines.append(f"⚠️ YouTube watermark: {e}")
        for it in items:
            uid = "long_" + it["lang"] if it["kind"] == "long" else it["name"]
            if uid in sent:
                continue
            try:
                if it["kind"] == "long":
                    # the end slide says "yesterday's review, link in the description": put that link first
                    extra, lang = [], it["lang"]
                    # the video the end slide shows; with none noted, the end slide shows the playlist card instead,
                    # so no "review on the end slide" link then (20 Dec 2026)
                    last = s.get("last_long", {}).get(lang) or {}
                    try:   # Saturday's slide shows the playlist: the last review has the same date (Thursday)
                        same = last.get("date", "") >= json.loads((pack / "data.json").read_text())["session_date"]
                    except Exception:
                        same = False
                    prev = None if same else last.get("id")
                    try:
                        pl = platforms.yt_playlist(tok, lang, s)
                    except Exception as e:
                        pl = None
                        lines.append(f"⚠️ YouTube playlist: {e}")
                    if prev:
                        extra.append(("▶️ شوف كمان، الملخص اللي في آخر الفيديو: " if lang == "ar" else "▶️ Watch next, the review on the end slide: ")
                                     + f"https://youtu.be/{prev}")
                    if pl:
                        extra.append(("📺 كل الملخصات اليومية: " if lang == "ar" else "📺 Every daily review: ")
                                     + f"https://www.youtube.com/playlist?list={pl}")
                    if extra:
                        it["desc"] = "\n".join(extra) + "\n\n" + it["desc"]
                if it["kind"] == "short":
                    # point each Short to today's long review in the same language (Arabic Short -> Arabic review)
                    lang = it.get("lang") or ("ar" if it.get("name", "").startswith("AR") else "en")
                    if long_ids.get(lang):
                        lead = "▶️ الفيديو الكامل: " if lang == "ar" else "▶️ Full video: "
                        it["desc"] = f"{lead}https://youtu.be/{long_ids[lang]}\n{it['desc']}"
                # repetitive-content guard (21 Dec 2026): never two YouTube videos with the same title; the topics
                # rotate and the numbers change daily, and a repeated title gets the session date added
                seen = s.setdefault("yt_titles", [])
                if it["title"] in seen:
                    day = dt.datetime.now(CAIRO).strftime("%-d %b")
                    it["title"] = (it["title"].replace(" #Shorts", "") + f" | {day}" +
                                   (" #Shorts" if "#Shorts" in it["title"] else ""))[:100]
                    lines.append(f"ℹ️ Title already used before, date added: {it['title'][:60]}")
                s["yt_titles"] = (seen + [it["title"]])[-300:]
                if NOW[0] and it["kind"] == "short":
                    it["kind"] = "short_now"  # public right away, no schedule
                vid = yt_upload(tok, it)
                sent[uid] = vid
                save_state(s)
                if it.get("cover_error"):
                    lines.append(f"⚠️ YouTube cover: {it['title'][:60]}\n{it['cover_error']}")
                if it["kind"] != "long" and it.get("cover") and it["cover"].exists():
                    yt_covers.append((vid, it["cover"], it["title"]))
                if it["kind"] != "long" and it.get("first_comment"):
                    yt_comments.append((vid, it["first_comment"], it["title"]))
                if NOW[0]:
                    time.sleep(60)  # 1 min apart so they show in order
                if it["kind"] == "long":
                    long_ids[it["lang"]] = vid
                    try:   # remembered for tomorrow's end slide ("previous review": its date and EGX30)
                        Dp = json.loads((pack / "data.json").read_text())
                        e30 = Dp["indices"]["EGX30"]
                        s.setdefault("last_long", {})[it["lang"]] = {"id": vid, "date": Dp["session_date"],
                                                                     "close": e30["close"], "chg": e30["change"]}
                        if Dp.get("mode") == "weekly":
                            s["last_long"][it["lang"]].update(weekly=True, chg=e30["Perf.W"])
                    except Exception as e:
                        lines.append(f"⚠️ could not note today's review for tomorrow's end slide: {e}")
                    srt = pack / f"review_{it['lang'].upper()}.srt"
                    for step, fn in (("subtitles", lambda: platforms.yt_captions(tok, vid, srt, it["lang"]) if srt.exists() else None),
                                     ("playlist", lambda: platforms.yt_add_to_playlist(tok, s["yt_playlists"][it["lang"]], vid)
                                      if s.get("yt_playlists", {}).get(it["lang"]) else None)):
                        try:
                            fn()
                        except Exception as e:
                            lines.append(f"⚠️ YouTube {step} ({it['lang']}): {e}")
                when = "now" if it["kind"] != "short" else f"at {it['slot']} Cairo"
                lines.append(f"✅ YouTube {when}: {it['title'][:60]}\nhttps://youtu.be/{vid}")
            except Exception as e:  # keep going with the rest
                lines.append(f"⚠️ YouTube: {it['title'][:60]}\n{e}")
    elif yt_ok:
        lines.append("YouTube not connected yet: nothing uploaded there.")
    # TikTok / Instagram / Facebook: queued at their Cairo times, posted by the timer job
    queued, manual = queue_social(s, run_id, items), []
    for plat in platforms.TARGETS:
        if platforms.connected(plat):
            q = [x for x in queued if x["platform"] == plat]
            if q:
                lines.append(f"🕒 {platforms.NAME[plat]}: {len(q)} Shorts queued at " + ", ".join(x["slot"] for x in q) + " Cairo")
        else:
            manual.append(plat)
    if manual:
        lines.append(", ".join(platforms.NAME[m] for m in manual) + ": not connected yet, their Shorts follow below to post by hand.")
    s[str(run_id)] = {**s.get(str(run_id), {}), **({"done": True} if yt_ok else {}), "at": dt.datetime.now(CAIRO).isoformat(timespec="minutes")}
    save_state(s)
    push_state()
    if yt_covers:   # after the state is saved, so a slow wait can never cause a second upload
        bad = platforms.yt_short_covers(tok, yt_covers)
        lines += bad or [f"✅ YouTube covers set on {len(yt_covers)} Shorts"]
    missed = 0
    for vid, text, title in yt_comments:
        try:
            platforms.yt_comment(tok, vid, text)
        except Exception as e:
            missed += 1
            print(f"{title[:60]}: {e}")
    if yt_comments:
        lines.append(f"⚠️ YouTube first comments: {missed} of {len(yt_comments)} not added" if missed else
                     f"✅ YouTube first comments added on {len(yt_comments)} Shorts")
    print("\n".join(lines))
    again = {} if yt_ok else {"reply_markup": {"inline_keyboard": [[{"text": "✅ Post it", "callback_data": f"ok:{run_id}"}]]}}
    tg("sendMessage", chat_id=env("TELEGRAM_CHAT_ID"), text="\n\n".join(lines)[:4000], disable_web_page_preview=True, **again)
    if manual and not s[str(run_id)].get("by_hand"):
        s[str(run_id)]["by_hand"] = True
        save_state(s)
        send_shorts(items, manual)
    pack_for = lambda r: pack if r == str(run_id) else download_pack(r, f"/tmp/pack_{r}")
    run_queue(pack_for)
    if yt_ok:       # otherwise the caller goes on watching for the second tap, and posts the queue meanwhile
        finish_queue(run_id, pack_for)


def finish_queue(run_id, pack_for):
    """One tap posts everything: the job that saw the tap stays until this run's later Shorts (1 and 2 hours after the
    first) are out, because GitHub's timer can be hours late. What is left at the job's time limit, the timer posts."""
    while True:
        left = [e for e in load_state().get("queue", []) if e["run"] == str(run_id) and not e.get("done") and e["tries"] < 3
                and platforms.connected(e["platform"])]
        if not left or time.time() > STARTED + LIMIT:
            print(f"{len(left)} post(s) left for the timer." if left else "Everything is out.")
            return
        time.sleep(30)
        run_queue(pack_for)


def queue_social(s, run_id, items):
    """add today's TikTok / Instagram / Facebook posts to the queue with their Cairo times"""
    by_name = {i["name"]: i for i in items if i["kind"] in ("short", "short_now")}
    q = s.setdefault("queue", [])
    now = dt.datetime.now(CAIRO)
    added = []
    metas = shorts2_posts(PACK[0]) if PACK[0] else []
    if metas:   # each app gets the Shorts made for it, with its own caption
        for plat in platforms.TARGETS:
            if not platforms.connected(plat):
                continue
            mine = sorted([m for m in metas if m["app"] == plat], key=lambda m: m["name"])
            late = 0
            for k, m in enumerate(mine):
                hh, mm = map(int, platforms.SOCIAL_SLOTS_CAIRO[k % len(platforms.SOCIAL_SLOTS_CAIRO)].split(":"))
                due = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
                if NOW[0] or due < now:   # close video right after the tap, the lesson about 1 hour later (20 Dec 2026)
                    due = now + dt.timedelta(minutes=60 * late)
                    late += 1
                if any(x["run"] == str(run_id) and x["name"] == f"{plat}_{m['name']}" for x in q):
                    continue    # a second tap never queues the same Short twice
                e = {"run": str(run_id), "platform": plat, "name": f"{plat}_{m['name']}", "file": f"shorts2/{m['file']}",
                     "cover": f"shorts2/{m['cover']}",
                     "caption": m["caption"], "comment": first_comment(m), "due": due.isoformat(timespec="minutes"), "slot": due.strftime("%H:%M"),
                     "title": m["caption"].split("\n")[0][:80], "desc": "", "tries": 0}
                q.append(e)
                added.append(e)
        return added
    for plat, names in platforms.TARGETS.items():
        if not platforms.connected(plat):
            continue
        late = 0
        for k, name in enumerate(names):
            if name not in by_name:
                continue
            hh, mm = map(int, platforms.SOCIAL_SLOTS_CAIRO[k % 3].split(":"))
            due = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if NOW[0] or due < now:   # late approval: one now, then 40 minutes apart
                due = now + dt.timedelta(minutes=40 * late)
                late += 1
            if any(x["run"] == str(run_id) and x["platform"] == plat and x["name"] == name for x in q):
                continue
            e = {"run": str(run_id), "platform": plat, "name": name, "due": due.isoformat(timespec="minutes"),
                 "slot": due.strftime("%H:%M"), "title": by_name[name]["title"], "social": by_name[name].get("social", ""),
                 "desc": by_name[name]["desc"], "tries": 0}
            q.append(e)
            added.append(e)
    return added


def run_queue(pack_for):
    """post every queued TikTok / Instagram / Facebook Short whose time has come (called after the tap and by the timer)"""
    s = load_state()
    q = s.get("queue", [])
    now = dt.datetime.now(CAIRO)
    packs, msgs = {}, []
    for e in q:
        if e.get("done") or e["tries"] >= 3 or dt.datetime.fromisoformat(e["due"]) > now:
            continue
        if not platforms.connected(e["platform"]):
            continue
        if e["run"] not in packs:
            packs[e["run"]] = pack_for(e["run"])
        pack = packs[e["run"]]
        f = (pack / e["file"] if e.get("file") else pack / "shorts" / f"{e['name']}.mp4") if pack else None
        e["tries"] += 1
        try:
            if not f or not f.exists():
                raise RuntimeError("video file not found (older than 14 days?)")
            res = platforms.POSTERS[e["platform"]](f, e.get("caption") or platforms.caption(e["platform"], e),
                                                   cover=pack / e["cover"] if e.get("cover") else None,
                                                   comment=e.get("comment", ""))
            e["done"], e["result"] = True, res
            msgs.append(f"✅ {platforms.NAME[e['platform']]} {e['name']}: {res}")
        except Exception as ex:
            if isinstance(ex, requests.RequestException):   # its message can hold the address with the token
                ex = f"no connection ({type(ex).__name__})"
            msgs.append(f"⚠️ {platforms.NAME[e['platform']]} {e['name']} (try {e['tries']} of 3): {ex}")
            e["due"] = (dt.datetime.now(CAIRO) + dt.timedelta(minutes=5)).isoformat(timespec="minutes")
        save_state(s)
        push_state()
    # keep the queue short: drop finished entries older than 3 days
    cut = now - dt.timedelta(days=3)
    s["queue"] = [e for e in q if not (e.get("done") or e["tries"] >= 3) or dt.datetime.fromisoformat(e["due"]) > cut]
    save_state(s)
    if msgs and env("TELEGRAM_CHAT_ID"):
        tg("sendMessage", chat_id=env("TELEGRAM_CHAT_ID"), text="\n".join(msgs), disable_web_page_preview=True)


def send_shorts(items, manual=("tiktok", "instagram", "facebook")):
    """platforms not connected yet: send each of their Shorts with its caption in that app's style, ready to post"""
    me = env("TELEGRAM_CHAT_ID")
    if not me:
        return
    metas = shorts2_posts(PACK[0]) if PACK[0] else []
    if metas:
        import rules   # the standing rules (location, AI label, first comment, language) travel with every video
        for plat in manual:
            tg("sendMessage", chat_id=me, text=rules.checklist(plat))
            for m in sorted([m for m in metas if m["app"] == plat], key=lambda m: m["name"]):
                f = PACK[0] / "shorts2" / m["file"]
                if f.exists() and f.stat().st_size < 49_000_000:
                    with open(f, "rb") as fh:
                        tg("sendVideo", chat_id=me, caption=m["caption"][:1000], _files={"video": fh})
                    cov = PACK[0] / "shorts2" / m["cover"]
                    if cov.exists():
                        with open(cov, "rb") as fh:   # as a file: Telegram shrinks photos
                            tg("sendDocument", chat_id=me, caption="Cover for the video above", _files={"document": fh})
                    if m.get("first_comment"):
                        tg("sendMessage", chat_id=me, text="First comment:\n" + m["first_comment"])
        return
    by_name = {i["name"]: i for i in items if i["kind"] in ("short", "short_now")}
    for plat in manual:
        tg("sendMessage", chat_id=me, text=f"{platforms.NAME[plat]}: save each video, copy its caption, post. "
           + ("Set the location to Cairo, Egypt." if plat != "tiktok" else "Turn on 'AI-generated content'."))
        for name in platforms.TARGETS[plat]:
            it = by_name.get(name)
            if it and it["file"].stat().st_size < 49_000_000:
                with open(it["file"], "rb") as f:
                    tg("sendVideo", chat_id=me, caption=platforms.caption(plat, it)[:1000], _files={"video": f})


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
        for k in range(4):
            try:
                refresh_state()
                break
            except Exception as e:
                print(f"state refresh, try {k + 1}: {e}")
                time.sleep(10)
        else:
            # without the latest state it could post twice or overwrite newer notes, so nothing is saved
            tg("sendMessage", chat_id=me, text="Skipped: nothing was posted." if what == "no" else
               "Nothing posted: I couldn't check what is already posted. Please run it again.")
            yield run_id
            continue
        if load_state().get(run_id, {}).get("done"):
            tg("sendMessage", chat_id=me, text="These videos were already handled, so nothing was posted or changed.")
            yield run_id
            continue
        if what == "ok" and replaced(run_id):
            tg("sendMessage", chat_id=me, text="Nothing posted from this message: these videos were remade. Please use the newest Post it message.")
            yield run_id
            continue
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


def show_before_tap(me, pack, items):
    """Everything that will go out, shown before the tap (Mr Samra, 20 Dec 2026): both YouTube thumbnails with their
    titles, every Short's cover with its app, and every caption exactly as it will be posted."""
    metas = shorts2_posts(pack)
    if not metas:   # old pack: one preview video
        prev = pack / "shorts" / "AR_1.mp4"
        if prev.exists() and prev.stat().st_size < 49_000_000:
            with open(prev, "rb") as f:
                tg("sendVideo", chat_id=me, caption="Preview: AR_1", _files={"video": f})
        return
    for i in [i for i in items if i["kind"] == "long"]:
        th = pack / f"thumbnail_{i['lang'].upper()}.png"
        if th.exists():
            with open(th, "rb") as f:
                tg("sendPhoto", chat_id=me, caption=f"YouTube {i['lang'].upper()} review\n{i['title']}"[:1000],
                   _files={"photo": f})
    label = {"tiktok": "TikTok", "instagram": "Instagram", "facebook": "Facebook", "youtube": "YouTube Shorts"}
    order = ["tiktok", "instagram", "facebook", "youtube"]
    ms = sorted(metas, key=lambda m: (order.index(m["app"]) if m["app"] in order else 9, m["name"]))
    files, media = {}, []
    for k, m in enumerate(ms[:10]):
        c = pack / "shorts2" / m["cover"]
        if c.exists():
            files[f"c{k}"] = open(c, "rb")
            media.append({"type": "photo", "media": f"attach://c{k}",
                          "caption": f"{label.get(m['app'], m['app'])} · {m['name']} · {m['lang'].upper()} · {m['secs']}s"})
    if media:
        tg("sendMediaGroup", chat_id=me, media=json.dumps(media), _files=files)
    for f in files.values():
        f.close()
    for m in ms:
        head = f"{label.get(m['app'], m['app'])} · {m['name']}"
        body = (f"TITLE: {m['title']}\n\n" if m.get("title") else "") + m["caption"]
        tg("sendMessage", chat_id=me, text=f"{head}\n\n{body}"[:4000], disable_web_page_preview=True)
    first = pack / "shorts2" / ms[0]["file"]
    if first.exists() and first.stat().st_size < 49_000_000:
        with open(first, "rb") as f:
            tg("sendVideo", chat_id=me, caption=f"Preview: {ms[0]['app']} {ms[0]['name']}", _files={"video": f})


def key_warnings():
    """said before the tap, not after it: which apps would not post today, and which key to renew"""
    out = []
    if env("YT_REFRESH_TOKEN"):
        try:
            yt_token()
        except Exception as e:
            print(e)
            out.append("⚠️ YouTube won't let me sign in, so its videos can't go up by themselves until YT_REFRESH_TOKEN is "
                       "renewed in GitHub.")
    for plat in platforms.TARGETS:
        if platforms.connected(plat):
            e = platforms.problem(plat)
            if e:
                out.append(f"⚠️ {platforms.NAME[plat]} won't post by itself: {e} (GitHub secret: {platforms.KEY[plat]})")
    return "".join("\n\n" + x for x in out) + ("\nThe tap still posts to the other apps." if out else "")


def ask(run_id, pack, wait_min):
    me = env("TELEGRAM_CHAT_ID")
    items = plan(pack)
    try:                    # this job may have queued for hours: the videos can have been posted by hand since
        refresh_state()
    except Exception as e:
        print("latest state:", e)
    if load_state().get(str(run_id), {}).get("done"):
        print("These videos were already posted or skipped.")
        return
    if not items:
        print("Nothing to post in this pack.")
        return
    longs = [i for i in items if i["kind"] == "long"]
    shorts = [i for i in items if i["kind"] == "short"]
    social = []
    metas = shorts2_posts(pack)
    for plat in (platforms.TARGETS if metas else []):
        how = "posted on its own" if platforms.connected(plat) else "sent to you to post by hand"
        mine = sorted(m["name"] for m in metas if m["app"] == plat)
        social.append(f"• {platforms.NAME[plat]}: {', '.join(mine)}: the first right after the tap, then 1 hour apart ({how})")
    for plat, names in ({} if metas else platforms.TARGETS).items():
        how = "auto" if platforms.connected(plat) else "sent to you to post by hand"
        social.append(f"• {platforms.NAME[plat]}: {', '.join(names)} at {', '.join(platforms.SOCIAL_SLOTS_CAIRO)} ({how})")
    try:
        dj = json.loads((pack / "data.json").read_text())
        phase = dj.get("phase") or ("weekly" if dj.get("mode") == "weekly" else "close")
    except Exception:
        phase = "close"
    if phase in ("open", "explainer"):
        # the morning packs stop waiting by 12:40 UTC so the afternoon video's approval never queues behind them
        # (the 10-minute timer still catches a later tap)
        now = dt.datetime.now(dt.timezone.utc)
        stop = now.replace(hour=12, minute=40, second=0, microsecond=0)
        wait_min = max(5, min(wait_min, int((stop - now).total_seconds() // 60)))
    head = {"open": "🌅 This morning's EGX open Short is ready.",
            "explainer": "🎓 Friday's money explainer is ready.",
            "weekly": "🗓 Saturday's weekly review is ready."}.get(phase, "📈 Today's EGX videos are ready.")
    text = (head + "\n\nCheck the numbers, then tap Post it. One tap posts everything.\n\n"
            + "\n".join(f"▶️ {i['title']}" for i in longs)
            + "\n\nYouTube Shorts (public right after the tap, 1 min apart):\n" + "\n".join(f"• {i['title']}" for i in shorts)
            + "\n\nOther apps:\n" + "\n".join(social)
            + key_warnings() + f"\n\nAll files: https://github.com/{env('GITHUB_REPOSITORY')}/actions/runs/{run_id}")
    show_before_tap(me, pack, items)
    tg("sendMessage", chat_id=me, text=text[:4000], disable_web_page_preview=True,
       reply_markup={"inline_keyboard": [[{"text": "✅ Post it", "callback_data": f"ok:{run_id}"},
                                          {"text": "❌ Skip", "callback_data": f"no:{run_id}"}]]})
    end, look = time.time() + wait_min * 60, time.time() + 300
    while time.time() < end:
        upds = updates()
        confirm(upds)       # first, so the timer job can never act on the same tap
        done = list(handle(upds, lambda r: pack if r == str(run_id) else download_pack(r, f"/tmp/pack_{r}")))
        if str(run_id) in done and load_state().get(str(run_id), {}).get("done"):
            return
        if time.time() > look:
            look = time.time() + 300
            if newer_pack(run_id):
                print("Newer videos are ready: this one stops waiting so their message can go out. The timer still checks for its tap.")
                return
            try:                # the timer steps aside while this job waits, so the queued posts go out from here
                if any(platforms.connected(p) for p in platforms.TARGETS):
                    run_queue(lambda r: pack if r == str(run_id) else download_pack(r, f"/tmp/pack_{r}"))
            except Exception as e:
                print("queue:", e)
        time.sleep(10)
    print("No tap yet; the timer job will keep checking for 24 hours.")


def gh(path, **params):
    r = requests.get(f"https://api.github.com/repos/{env('GITHUB_REPOSITORY')}{path}", params=params, timeout=60,
                     headers={"Authorization": f"Bearer {env('GITHUB_TOKEN')}", "Accept": "application/vnd.github+json"})
    return r.json() if r.ok else {}


def newer_pack(run_id):
    """a newer set of videos is ready (a remake, or the next video of the day)"""
    try:
        a = [x for x in gh("/actions/artifacts", per_page=60).get("artifacts", []) if x["name"].startswith("EGX_")]
        mine = [x["created_at"] for x in a if str(x["workflow_run"]["id"]) == str(run_id)]
        return bool(mine) and any(x["created_at"] > max(mine) and x["workflow_run"].get("head_branch") == "main" for x in a)
    except Exception as e:
        print("newer videos?", e)
        return False


def replaced(run_id):
    """the same day's videos were remade after this run: an old message's button must never post the old set as well"""
    try:
        a = [x for x in gh("/actions/artifacts", per_page=60).get("artifacts", []) if x["name"].startswith("EGX_")]
        mine = [x for x in a if str(x["workflow_run"]["id"]) == str(run_id)]
        return any(x["name"] == m["name"] and x["created_at"] > m["created_at"] and x["workflow_run"]["id"] != m["workflow_run"]["id"]
                   and x["workflow_run"].get("head_branch") == "main" for m in mine for x in a)
    except Exception as e:
        print("replaced?", e)
        return False


def ask_running():
    """another job is waiting for the tap right now: the timer leaves it to that job"""
    rs = gh("/actions/workflows/publish.yml/runs", status="in_progress", per_page=30).get("workflow_runs", [])
    return any(r["event"] != "schedule" and str(r["id"]) != env("GITHUB_RUN_ID") for r in rs)


def poll():
    if ask_running():
        print("A Post it message is being watched by its own job.")
        return
    upds = updates()
    confirm(upds)
    list(handle(upds, lambda r: download_pack(r, f"/tmp/pack_{r}")))
    run_queue(lambda r: download_pack(r, f"/tmp/pack_{r}"))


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
    ap.add_argument("cmd", choices=["ask", "poll", "hello", "post", "now", "check", "public", "shorts", "test", "send", "show"])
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
    if a.cmd == "show":
        # read-only: print what would go to YouTube (titles, descriptions, files, lengths); posts nothing
        pack = download_pack(a.run, f"/tmp/pack_{a.run}")
        if not pack:
            sys.exit("Couldn't find that run's videos.")
        for it in plan(pack):
            try:
                secs = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                       str(it["file"])], capture_output=True, text=True).stdout.strip()
            except FileNotFoundError:
                secs = f"{Path(it['file']).stat().st_size // 1000} KB"
            print(f"===== {it['kind']} | {it.get('lang')} | {Path(it['file']).name} | {secs}s | slot {it.get('slot', '-')}")
            print("TITLE:", it.get("title"))
            print("DESC:\n" + (it.get("desc") or ""))
            print("TAGS:", it.get("tags"))
        for f in sorted(pack.rglob("*")):
            if f.is_file():
                print("FILE", f.relative_to(pack), f.stat().st_size)
        for f in sorted(pack.glob("*_caption.txt")) + sorted(pack.glob("youtube_*.txt")):
            print(f"----- {f.name}\n" + f.read_text(encoding="utf-8"))
        for f in ["shorts2/post_captions_en.txt", "shorts2/post_captions_ar.txt", "shorts2/posts_en.json", "shorts2/posts_ar.json",
                  "shorts2/report_en.json", "shorts2/report_ar.json", "report_review.json"]:
            if (pack / f).exists():
                print(f"----- {f}\n" + (pack / f).read_text(encoding="utf-8"))
        for lg in ("EN", "AR"):
            srt = pack / f"review_{lg}.srt"
            if srt.exists():
                t = srt.read_text(encoding="utf-8").strip().split("\n\n")
                print(f"----- review_{lg}.srt: {len(t)} cues; first: {t[0]!r}; last: {t[-1]!r}")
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
