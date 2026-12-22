"""Posting to TikTok, Instagram and Facebook, plus YouTube extras (new plan, 17 Dec 2026).

Mr Samra taps "Post it" once (Telegram) and everything goes out on its own:
    YouTube    long review AR + EN (public), 3 Shorts AR + 3 Shorts EN (scheduled), subtitles, playlist, watermark
    TikTok     the 3 English Shorts           (TIKTOK_* secrets)
    Instagram  the 3 English Shorts as Reels  (META_PAGE_TOKEN + IG_USER_ID)
    Facebook   the 3 Arabic Shorts as Reels   (META_PAGE_TOKEN + META_PAGE_ID)
TikTok / Instagram / Facebook posts are queued at Cairo times and posted by the 10-minute timer job, so they
don't all land at once. A platform without its secrets is skipped and its Shorts go to Telegram as before.

Secrets (GitHub > Settings > Secrets and variables > Actions), never printed, never in this public repo:
    META_PAGE_TOKEN, META_PAGE_ID, IG_USER_ID            (Meta app with a long-lived Page token)
    TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REFRESH_TOKEN   (TikTok app with Content Posting API)
Optional: IG_LOCATION_ID (a Facebook place id for Cairo), META_GRAPH_VERSION (default v24.0).
"""
import json
import os
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent

# which Shorts go where (Mr Samra's plan, 17 Dec 2026)
TARGETS = {"tiktok": ["EN_1", "EN_2", "EN_3"],
           "instagram": ["EN_1", "EN_2", "EN_3"],
           "facebook": ["AR_1", "AR_2", "AR_3"]}
# Cairo times for the 1st, 2nd and 3rd Short on TikTok / Instagram / Facebook
SOCIAL_SLOTS_CAIRO = ["16:30", "18:30", "20:30"]
COVER_MS = 0            # the very first frame IS the designed cover, fully drawn; by 600 ms the close chart is redrawing

HASHTAGS = {"tiktok": "#EGX #EGX30 #EgyptStocks #StockMarket #Investing",
            "instagram": "#EGX #EGX30 #EgyptStocks #StockMarket #Investing",   # Instagram allows 5
            "facebook": "#البورصة_المصرية #EGX30 #البورصة_اليوم"}
DISCLAIMER = {"en": "Data only, not investment advice. AI-generated voice.",
              "ar": "بيانات فقط وليست توصية بالبيع أو الشراء. صوت بالذكاء الاصطناعي."}


def env(k, d=None):
    v = os.environ.get(k, "")
    return v.strip() if v and v.strip() else d


def connected(platform):
    if platform == "tiktok":
        return all(env(k) for k in ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"))
    if platform == "instagram":
        return bool(env("META_PAGE_TOKEN") and env("IG_USER_ID"))
    if platform == "facebook":
        return bool(env("META_PAGE_TOKEN") and env("META_PAGE_ID"))
    return False


NAME = {"tiktok": "TikTok", "instagram": "Instagram", "facebook": "Facebook"}


def caption(platform, it):
    """each app's own style: the story in one hook sentence first, then where the full review is, the
    disclaimer, and a few hashtags (Instagram allows 5). Falls back to the Short's title."""
    lang = "ar" if it["name"].startswith("AR") else "en"
    head = it.get("social") or re.sub(r"\s*#shorts\b", "", it["title"]).strip()
    more = ("Full daily review on YouTube: @EGXStocksToday" if lang == "en"
            else "الملخص الكامل كل يوم على يوتيوب: @EGXStocksToday")
    return "\n\n".join([head, more, DISCLAIMER[lang], HASHTAGS[platform]])[:2100]


# ---------------------------------------------------------------- Meta (Facebook Page Reels, Instagram Reels)
def graph(path):
    return f"https://graph.facebook.com/{env('META_GRAPH_VERSION', 'v24.0')}/{path}"


def _rupload(url, path, token):
    size = Path(path).stat().st_size
    with open(path, "rb") as f:
        r = requests.post(url, headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
                          data=f, timeout=1800)
    if r.status_code != 200:
        raise RuntimeError(f"upload refused ({r.status_code}): {r.text[:300]}")


def facebook_cover(vid, cover, tok, tries=4, wait=20):
    """the designed cover as the Reel's preferred thumbnail. Meta documents this for Page videos, not for Reels by
    name, so it never fails the post: without it Facebook picks a frame itself. Returns a note for the report."""
    err = ""
    for k in range(tries):   # a Reel that is still processing can refuse it at first
        try:
            with open(cover, "rb") as f:
                r = requests.post(graph(f"{vid}/thumbnails"), data={"is_preferred": "true", "access_token": tok},
                                  files={"source": ("cover.jpg", f, "image/jpeg")}, timeout=120).json()
            if r.get("success"):
                return ""
            err = str((r.get("error") or {}).get("message", r))[:120]
        except Exception as e:
            err = type(e).__name__   # never the message: it can hold the address with the token
        if k < tries - 1:
            time.sleep(wait)
    return f" (check its cover: Facebook didn't take ours: {err})"


def facebook_reel(path, text, cover=None):
    tok, page = env("META_PAGE_TOKEN"), env("META_PAGE_ID")
    r = requests.post(graph(f"{page}/video_reels"), data={"upload_phase": "start", "access_token": tok}, timeout=60).json()
    if "video_id" not in r:
        raise RuntimeError(f"Facebook refused the Reel: {str(r)[:300]}")
    vid = r["video_id"]
    _rupload(r.get("upload_url") or f"https://rupload.facebook.com/video-upload/{env('META_GRAPH_VERSION', 'v24.0')}/{vid}",
             path, tok)
    r = requests.post(graph(f"{page}/video_reels"), data={"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                                                         "description": text, "access_token": tok}, timeout=120).json()
    if not r.get("success"):
        raise RuntimeError(f"Facebook didn't publish the Reel: {str(r)[:300]}")
    note = facebook_cover(vid, cover, tok) if cover and Path(cover).exists() else ""
    return f"https://www.facebook.com/reel/{vid}{note}"


def instagram_reel(path, text, cover=None):   # its cover is the first frame (COVER_MS), so no file needed
    tok, ig = env("META_PAGE_TOKEN"), env("IG_USER_ID")
    data = {"media_type": "REELS", "upload_type": "resumable", "caption": text, "share_to_feed": "true",
            "thumb_offset": str(COVER_MS), "access_token": tok}
    if env("IG_LOCATION_ID"):
        data["location_id"] = env("IG_LOCATION_ID")
    r = requests.post(graph(f"{ig}/media"), data=data, timeout=60).json()
    if "id" not in r:
        raise RuntimeError(f"Instagram refused the Reel: {str(r)[:300]}")
    cid = r["id"]
    _rupload(r.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{env('META_GRAPH_VERSION', 'v24.0')}/{cid}", path, tok)
    for _ in range(60):   # Instagram processes the video first (usually under 2 minutes)
        st = requests.get(graph(cid), params={"fields": "status_code,status", "access_token": tok}, timeout=60).json()
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram couldn't process the video: {st.get('status', '')[:200]}")
        time.sleep(10)
    r = requests.post(graph(f"{ig}/media_publish"), data={"creation_id": cid, "access_token": tok}, timeout=120).json()
    if "id" not in r:
        raise RuntimeError(f"Instagram didn't publish the Reel: {str(r)[:300]}")
    link = requests.get(graph(r["id"]), params={"fields": "permalink", "access_token": tok}, timeout=60).json()
    return link.get("permalink") or f"instagram media {r['id']}"


# ---------------------------------------------------------------- TikTok (Content Posting API, direct post)
TT = "https://open.tiktokapis.com/v2"


def tiktok_token():
    r = requests.post(f"{TT}/oauth/token/", data={"client_key": env("TIKTOK_CLIENT_KEY"), "client_secret": env("TIKTOK_CLIENT_SECRET"),
                                                  "grant_type": "refresh_token", "refresh_token": env("TIKTOK_REFRESH_TOKEN")},
                      headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=60).json()
    if "access_token" not in r:
        raise RuntimeError("TikTok sign-in failed: the TIKTOK_REFRESH_TOKEN secret may need renewing")
    return r["access_token"]


def tiktok_post(path, text, cover=None):   # its cover is the first frame (COVER_MS), so no file needed
    tok = tiktok_token()
    h = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8"}
    info = requests.post(f"{TT}/post/publish/creator_info/query/", headers=h, timeout=60).json().get("data") or {}
    opts = info.get("privacy_level_options") or ["SELF_ONLY"]
    # an app TikTok hasn't audited yet may only post privately; then the post is made private and we say so
    privacy = "PUBLIC_TO_EVERYONE" if "PUBLIC_TO_EVERYONE" in opts else opts[0]
    size = Path(path).stat().st_size
    chunk = size if size <= 64_000_000 else 10_000_000
    total = 1 if chunk == size else size // chunk
    body = {"post_info": {"title": text[:2200], "privacy_level": privacy, "disable_duet": False, "disable_comment": False,
                          "disable_stitch": False, "video_cover_timestamp_ms": COVER_MS, "is_aigc": True,
                          "brand_content_toggle": False, "brand_organic_toggle": False},
            "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": total}}
    r = requests.post(f"{TT}/post/publish/video/init/", headers=h, json=body, timeout=60).json()
    if (r.get("error") or {}).get("code", "ok") != "ok":
        raise RuntimeError(f"TikTok refused the post: {r['error'].get('message', '')[:300]}")
    url, pid = r["data"]["upload_url"], r["data"]["publish_id"]
    with open(path, "rb") as f:
        for k in range(total):
            a = k * chunk
            part = f.read(chunk if k < total - 1 else size - a)
            up = requests.put(url, data=part, timeout=1800, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(part)),
                "Content-Range": f"bytes {a}-{a + len(part) - 1}/{size}"})
            if up.status_code not in (200, 201, 206):
                raise RuntimeError(f"TikTok upload failed ({up.status_code})")
    for _ in range(60):
        st = requests.post(f"{TT}/post/publish/status/fetch/", headers=h, json={"publish_id": pid}, timeout=60).json().get("data") or {}
        if st.get("status") == "PUBLISH_COMPLETE":
            break
        if st.get("status") == "FAILED":
            raise RuntimeError(f"TikTok couldn't post it: {st.get('fail_reason', '')}")
        time.sleep(10)
    note = "" if privacy == "PUBLIC_TO_EVERYONE" else " (posted as private: TikTok hasn't approved the app for public posts yet)"
    return f"TikTok post {pid}{note}"


POSTERS = {"tiktok": tiktok_post, "instagram": instagram_reel, "facebook": facebook_reel}


# ---------------------------------------------------------------- YouTube extras
YT = "https://www.googleapis.com/youtube/v3"


def yt_thumbnail(tok, vid, img):
    """a video's own cover (long reviews and Shorts). YouTube takes JPG or PNG"""
    kind = "image/png" if Path(img).suffix.lower() == ".png" else "image/jpeg"
    r = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": kind}, data=Path(img).read_bytes(), timeout=120)
    if r.status_code != 200:
        raise RuntimeError(f"cover not set ({r.status_code}): {r.text[:200]}")


def yt_wait_processed(tok, vid, limit=600, blind=180):
    """a Short's cover only sticks once YouTube has processed the video. If the key may not read that, wait a bit"""
    end = time.time() + limit
    while time.time() < end:
        r = requests.get(f"{YT}/videos?part=processingDetails&id={vid}", headers={"Authorization": f"Bearer {tok}"}, timeout=60)
        items = r.json().get("items") if r.status_code == 200 else None
        if not items:
            time.sleep(blind)
            return
        if items[0].get("processingDetails", {}).get("processingStatus") != "processing":
            return
        time.sleep(15)


def yt_short_covers(tok, shorts):
    """after all uploads: give every Short its designed cover. shorts = [(video id, cover file, title)]; returns warnings"""
    out = []
    if shorts:   # the last one uploaded is the last one processed
        try:
            yt_wait_processed(tok, shorts[-1][0])
        except Exception as e:
            out.append(f"⚠️ YouTube processing check: {e}")
    for vid, cover, title in shorts:
        for k in range(3):
            try:
                yt_thumbnail(tok, vid, cover)
                break
            except Exception as e:
                if k == 2:
                    out.append(f"⚠️ YouTube cover: {title[:60]}\n{e}")
                else:
                    time.sleep(20)
    return out


def yt_captions(tok, vid, srt, lang):
    """the long review's subtitle file, so YouTube shows correct, timed subtitles in its own language"""
    meta = json.dumps({"snippet": {"videoId": vid, "language": lang, "isDraft": False,
                                   "name": "English" if lang == "en" else "العربية"}})
    bnd = "egxcapbnd"
    body = (f"--{bnd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
            f"--{bnd}\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + Path(srt).read_bytes() + f"\r\n--{bnd}--".encode()
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/captions?part=snippet&uploadType=multipart",
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": f"multipart/related; boundary={bnd}"},
                      data=body, timeout=300)
    if r.status_code != 200:
        raise RuntimeError(f"subtitles not added ({r.status_code}): {r.text[:200]}")


PLAYLIST = {"en": ("EGX daily market review (English)", "Every EGX trading session, reviewed. Data only, not investment advice."),
            "ar": ("ملخص البورصة المصرية اليومي", "ملخص كل جلسة في البورصة المصرية. بيانات فقط وليست توصية.")}


def yt_playlist(tok, lang, state):
    pl = state.setdefault("yt_playlists", {})
    if not pl.get(lang):
        t, d = PLAYLIST[lang]
        r = requests.post(f"{YT}/playlists?part=snippet,status", headers={"Authorization": f"Bearer {tok}"}, timeout=60,
                          json={"snippet": {"title": t, "description": d, "defaultLanguage": lang},
                                "status": {"privacyStatus": "public"}})
        if r.status_code != 200:
            raise RuntimeError(f"playlist not made ({r.status_code}): {r.text[:200]}")
        pl[lang] = r.json()["id"]
    return pl[lang]


def yt_add_to_playlist(tok, playlist, vid):
    r = requests.post(f"{YT}/playlistItems?part=snippet", headers={"Authorization": f"Bearer {tok}"}, timeout=60,
                      json={"snippet": {"playlistId": playlist, "position": 0,
                                        "resourceId": {"kind": "youtube#video", "videoId": vid}}})
    if r.status_code != 200:
        raise RuntimeError(f"not added to the playlist ({r.status_code}): {r.text[:200]}")


def yt_watermark(tok):
    """YouTube's channel watermark (the small logo bottom-right that subscribes on click), on every video"""
    img = ROOT / "v2" / "assets" / "watermark.png"
    meta = json.dumps({"timing": {"type": "offsetFromStart", "offsetMs": 0}, "position": {"type": "corner", "cornerPosition": "bottomRight"}})
    ch = requests.get(f"{YT}/channels?part=id&mine=true", headers={"Authorization": f"Bearer {tok}"}, timeout=60).json()
    cid = (ch.get("items") or [{}])[0].get("id")
    if not cid:
        raise RuntimeError("couldn't read the channel id")
    bnd = "egxwmbnd"
    body = (f"--{bnd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
            f"--{bnd}\r\nContent-Type: image/png\r\n\r\n").encode() + img.read_bytes() + f"\r\n--{bnd}--".encode()
    r = requests.post(f"https://www.googleapis.com/upload/youtube/v3/watermarks/set?channelId={cid}&uploadType=multipart",
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": f"multipart/related; boundary={bnd}"},
                      data=body, timeout=120)
    if r.status_code not in (200, 204):
        raise RuntimeError(f"watermark not set ({r.status_code}): {r.text[:200]}")
