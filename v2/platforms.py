"""Posting to TikTok, Instagram and Facebook, plus YouTube extras.

Mr Samra taps "Post it" once (Telegram) and everything goes out on its own:
    YouTube    long reviews and Shorts, AR + EN (public), covers, subtitles, playlist, first comments   (YT_* secrets)
    Instagram  the English Shorts as Reels: cover, Cairo, AI label, first comment        (META_PAGE_TOKEN)
    Facebook   the Arabic Shorts as Reels: cover, Cairo, AI label, first comment         (META_PAGE_TOKEN)
    TikTok     the English Shorts: cover, AI label                                       (BUFFER_API_KEY)
A platform without its key is skipped and its Shorts go to Telegram as before.

Why TikTok goes through Buffer (checked 29 Dec 2026): TikTok only lets apps it has audited post publicly, and its
rules refuse apps made for one's own account. Buffer is an approved app; its free plan includes the key.
TikTok gives no app a way to set the location or write a comment, so those two stay in the TikTok app.

Secrets (GitHub > Settings > Secrets and variables > Actions), never printed, never in this public repo:
    META_PAGE_TOKEN   one Meta token (a system user's, which doesn't expire). The Page and Instagram ids are read from it
    BUFFER_API_KEY    lasts at most 1 year
Optional: META_PAGE_ID, IG_USER_ID (only if the token opens several Pages), META_PLACE_ID, META_GRAPH_VERSION.
"""
import base64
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


KEY = {"tiktok": "BUFFER_API_KEY", "instagram": "META_PAGE_TOKEN", "facebook": "META_PAGE_TOKEN"}


def connected(platform):
    return bool(env(KEY.get(platform, "")))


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
CAIRO_PLACE = "115351105145884"   # Facebook's place "Cairo, Egypt" (opened and checked 29 Dec 2026); Instagram uses the same ids


def version():
    return env("META_GRAPH_VERSION", "v27.0")


def graph(path):
    return f"https://graph.facebook.com/{version()}/{path}"


def place():
    return env("META_PLACE_ID", CAIRO_PLACE)


def _json(r):
    """the reply as a dictionary, also when a server sends an error page"""
    try:
        j = r.json()
        return j if isinstance(j, dict) else {"error": {"message": str(j)[:200]}}
    except ValueError:
        return {"error": {"message": f"no proper answer ({r.status_code})"}}


def why(j):
    e = j.get("error")
    return str((e.get("error_user_msg") or e.get("message")) if isinstance(e, dict) else e or j)[:300]


_META = {}


def meta_account():
    """{"page", "name", "token", "ig"}: the Page's own token and the Instagram account linked to it, read from the one
    saved token, so nobody has to look up ids. A Page token pasted directly works too."""
    tok = env("META_PAGE_TOKEN")
    if _META.get("saved") == tok and _META.get("page"):
        return _META
    fields = "id,name,access_token,instagram_business_account"
    r = _json(requests.get(graph("me/accounts"), params={"fields": fields, "limit": 100, "access_token": tok}, timeout=60))
    pages = r.get("data") or []
    if not pages:       # already a Page's own token
        me = _json(requests.get(graph("me"), params={"fields": "id,name,instagram_business_account", "access_token": tok}, timeout=60))
        if "id" not in me:
            raise RuntimeError(f"Meta refused the token: {why(me)}" if "error" in r else
                               "the Meta token opens no Facebook Page: give its system user the Page, then make the token again")
        pages = [me]
    want = env("META_PAGE_ID")
    page = next((p for p in pages if p["id"] == want), None) if want else (
        pages[0] if len(pages) == 1 else next((p for p in pages if "egx" in p.get("name", "").lower()), None))
    if not page:
        raise RuntimeError("the Meta token doesn't open the EGX Stocks Today Page")
    _META.clear()
    _META.update(saved=tok, page=page["id"], name=page.get("name", ""), token=page.get("access_token") or tok,
                 ig=env("IG_USER_ID") or (page.get("instagram_business_account") or {}).get("id"))
    return _META


def _rupload(url, path, token):
    size = Path(path).stat().st_size
    with open(path, "rb") as f:
        r = requests.post(url, headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
                          data=f, timeout=1800)
    if r.status_code != 200:
        raise RuntimeError(f"upload refused ({r.status_code}): {r.text[:300]}")


def with_labels(path, data, place_field):
    """sends it with the Cairo location and the AI label. If Meta doesn't accept one of them, the post still goes out
    without that one, and the report says so. Returns (reply, note)"""
    loc, ai, first = {place_field: place()}, {"is_ai_generated": "true"}, ""
    for extra, lost in (({**loc, **ai}, ""), (ai, "location"), (loc, "AI label"), ({}, "location and AI label")):
        r = _json(requests.post(graph(path), data={**data, **extra}, timeout=120))
        if r.get("id") or r.get("success") or (r.get("error") or {}).get("code") != 100:   # 100 = a field it doesn't accept
            break
        first = first or why(r)[:120]
    return r, f" ({lost} not set, please add it in the app: {first})" if lost else ""


def meta_comment(post_id, text, tok, tries=5, wait=20):
    """the first comment under a new post. Never fails the post; returns a note for the report"""
    err = ""
    for k in range(tries):   # a Reel that is still processing can refuse it at first
        try:
            r = _json(requests.post(graph(f"{post_id}/comments"), data={"message": text, "access_token": tok}, timeout=60))
            if r.get("id"):
                return ""
            err = why(r)[:120]
        except requests.ConnectionError as e:
            err = type(e).__name__
        except requests.RequestException as e:   # no answer in time: it may be there, a second one would be a double
            return f" (check its first comment: {type(e).__name__})"
        if k < tries - 1:
            time.sleep(wait)
    return f" (first comment not added: {err})"


def facebook_cover(vid, cover, tok, tries=4, wait=20):
    """the designed cover as the Reel's preferred thumbnail. Meta documents this for Page videos, not for Reels by
    name, so it never fails the post: without it Facebook picks a frame itself. Returns a note for the report."""
    err = ""
    for k in range(tries):   # a Reel that is still processing can refuse it at first
        try:
            with open(cover, "rb") as f:
                r = _json(requests.post(graph(f"{vid}/thumbnails"), data={"is_preferred": "true", "access_token": tok},
                                        files={"source": ("cover.jpg", f, "image/jpeg")}, timeout=120))
            if r.get("success"):
                return ""
            err = why(r)[:120]
        except Exception as e:
            err = type(e).__name__   # never the message: it can hold the address with the token
        if k < tries - 1:
            time.sleep(wait)
    return f" (check its cover: Facebook didn't take ours: {err})"


def facebook_reel(path, text, cover=None, comment=""):
    m = meta_account()
    tok, page = m["token"], m["page"]
    r = _json(requests.post(graph(f"{page}/video_reels"), data={"upload_phase": "start", "access_token": tok}, timeout=60))
    if "video_id" not in r:
        raise RuntimeError(f"Facebook refused the Reel: {why(r)}")
    vid = r["video_id"]
    _rupload(r.get("upload_url") or f"https://rupload.facebook.com/video-upload/{version()}/{vid}", path, tok)
    done = {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED", "description": text, "access_token": tok}
    try:
        r, note = with_labels(f"{page}/video_reels", done, "place")
    except requests.RequestException:    # it may be published: trying again could post it twice
        return f"https://www.facebook.com/reel/{vid} (please check it: Facebook didn't confirm in time)"
    if not r.get("success"):
        raise RuntimeError(f"Facebook didn't publish the Reel: {why(r)}")
    if cover and Path(cover).exists():
        note += facebook_cover(vid, cover, tok)
    if comment:
        note += meta_comment(vid, comment, tok)
    return f"https://www.facebook.com/reel/{vid}{note}"


def _ig_status(cid, tok):
    return _json(requests.get(graph(cid), params={"fields": "status_code,status", "access_token": tok}, timeout=60))


def instagram_reel(path, text, cover=None, comment=""):   # its cover is the first frame (COVER_MS), so no file needed
    m = meta_account()
    tok, ig = m["token"], m["ig"]
    if not ig:
        raise RuntimeError("no Instagram account is linked to the Page this token opens")
    data = {"media_type": "REELS", "upload_type": "resumable", "caption": text, "share_to_feed": "true",
            "thumb_offset": str(COVER_MS), "access_token": tok}
    r, note = with_labels(f"{ig}/media", data, "location_id")
    if "id" not in r:
        raise RuntimeError(f"Instagram refused the Reel: {why(r)}")
    cid = r["id"]
    _rupload(r.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{version()}/{cid}", path, tok)
    for _ in range(60):   # Instagram processes the video first (usually under 2 minutes)
        st = _ig_status(cid, tok)
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram couldn't process the video: {str(st.get('status', ''))[:200]}")
        time.sleep(10)
    try:
        r = _json(requests.post(graph(f"{ig}/media_publish"), data={"creation_id": cid, "access_token": tok}, timeout=120))
    except requests.RequestException:
        r = {}
    if "id" not in r:
        time.sleep(10)
        try:                    # never a second copy of a Reel that did go up
            up = _ig_status(cid, tok).get("status_code") == "PUBLISHED"
        except requests.RequestException:
            up = not r
        if up:
            return "posted (please check its first comment: Instagram didn't confirm in time)" + note
        raise RuntimeError(f"Instagram didn't publish the Reel: {why(r)}")
    if comment:
        note += meta_comment(r["id"], comment, tok)
    try:
        link = _json(requests.get(graph(r["id"]), params={"fields": "permalink", "access_token": tok}, timeout=60)).get("permalink")
    except requests.RequestException:   # it is up: a missing link must never post it again
        link = None
    return (link or f"instagram media {r['id']}") + note


# ---------------------------------------------------------------- TikTok (through Buffer's API)
BUFFER = "https://api.buffer.com"
BUFFER_UPLOAD = "https://uploads.buffer.com/uploads"


def buffer(query, **variables):
    r = requests.post(BUFFER, headers={"Authorization": f"Bearer {env('BUFFER_API_KEY')}"},
                      json={"query": query, "variables": variables}, timeout=90)
    j = _json(r)
    if r.status_code == 401:
        raise RuntimeError("Buffer refused the key: BUFFER_API_KEY needs renewing (it lasts at most 1 year)")
    if j.get("errors") or j.get("error") or not j.get("data"):
        e = j.get("errors") or [{}]
        if ((e[0] or {}).get("extensions") or {}).get("code") == "UNAUTHORIZED":
            raise RuntimeError("Buffer refused the key: BUFFER_API_KEY needs renewing (it lasts at most 1 year)")
        raise RuntimeError(f"Buffer said no: {(e[0].get('message') if e[0] else None) or why(j)}"[:300])
    return j["data"]


def buffer_tiktok():
    """(organization id, TikTok channel) behind the key"""
    seen = []
    for o in buffer("query { account { organizations { id } } }")["account"]["organizations"]:
        for c in buffer("query($i: ChannelsInput!) { channels(input: $i) { id name displayName service isDisconnected isQueuePaused } }",
                        i={"organizationId": o["id"]})["channels"]:
            seen.append(c["service"])
            if str(c["service"]).lower() == "tiktok":
                if c.get("isDisconnected"):
                    raise RuntimeError("TikTok is signed out in Buffer: open Buffer > Channels and reconnect it")
                return o["id"], c
    raise RuntimeError("TikTok isn't connected in Buffer" + (f" (connected there: {', '.join(seen)})" if seen else ""))


def buffer_upload(org, path):
    b64 = lambda t: base64.b64encode(t.encode()).decode()
    size = Path(path).stat().st_size
    if size > 100_000_000:
        raise RuntimeError("the video is over Buffer's 100 MB limit for one upload")
    with open(path, "rb") as f:
        r = requests.post(BUFFER_UPLOAD, data=f, timeout=1800, headers={
            "Authorization": f"Bearer {env('BUFFER_API_KEY')}", "Tus-Resumable": "1.0.0", "Upload-Length": str(size),
            "Content-Type": "application/offset+octet-stream",
            "Upload-Metadata": f"filename {b64(Path(path).name)},organizationId {b64(org)}"})
    if r.status_code == 403:
        raise RuntimeError("the Buffer key may not upload videos: make a new key with every permission ticked")
    a = _json(r)
    if r.status_code != 201 or "id" not in a:
        raise RuntimeError(f"Buffer didn't take the video ({r.status_code}): {r.text[:200]}")
    for k in range(12):
        if a.get("status") == "ready":
            return a["id"]
        if a.get("status") == "failed":
            break
        time.sleep(min(60, 5 * 2 ** k))
        edges = buffer("query($i: AssetsInput!) { assets(input: $i) { edges { node { id status } } } }",
                       i={"organizationId": org, "ids": [a["id"]]})["assets"]["edges"]
        a = next((e["node"] for e in edges if e["node"]["id"] == a["id"]), a)
    raise RuntimeError(f"Buffer couldn't prepare the video ({a.get('status')})")


def tiktok_post(path, text, cover=None, comment=""):   # its cover is the first frame (COVER_MS), so no file needed
    org, ch = buffer_tiktok()
    asset = buffer_upload(org, path)
    ask = """mutation($i: CreatePostInput!) { createPost(input: $i) {
        ... on PostActionSuccess { post { id status } } ... on MutationError { message } } }"""
    try:
        r = buffer(ask, i={"channelId": ch["id"], "text": text[:2200], "schedulingType": "automatic", "mode": "shareNow",
                           "assets": [{"video": {"id": asset, "metadata": {"thumbnailOffset": COVER_MS}}}],
                           "metadata": {"tiktok": {"isAiGenerated": True}}})["createPost"]
    except requests.RequestException:    # it may be on its way: trying again could post it twice
        return "sent to TikTok (please check it: Buffer didn't confirm in time)"
    if "post" not in r:
        raise RuntimeError(f"Buffer refused the post: {r.get('message', r)}"[:300])
    pid, p = r["post"]["id"], {}
    for _ in range(40):     # from here the post exists: only a clear "error" may lead to another try
        time.sleep(15)
        try:
            p = buffer("query($i: PostInput!) { post(input: $i) { status externalLink error { message } } }", i={"id": pid})["post"]
        except Exception as e:
            print("Buffer status:", type(e).__name__)
            continue
        if p.get("status") == "sent":
            return p.get("externalLink") or f"TikTok post {pid}"
        if p.get("status") == "error":
            raise RuntimeError(f"TikTok didn't take it: {(p.get('error') or {}).get('message', '')}"[:300])
    return f"TikTok is still processing it (Buffer post {pid}); please check it in a few minutes"


POSTERS = {"tiktok": tiktok_post, "instagram": instagram_reel, "facebook": facebook_reel}


def problem(platform):
    """said before the tap, not after it: why this app would not post today ("" when its key works). Posts nothing"""
    try:
        if platform == "tiktok":
            buffer_tiktok()
        elif platform == "instagram" and not meta_account()["ig"]:
            return "no Instagram account is linked to the Page"
        elif platform == "facebook":
            meta_account()
        return ""
    except requests.RequestException as e:
        return f"no connection ({type(e).__name__})"   # never the message: it can hold the address with the token
    except Exception as e:
        return str(e)[:300]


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
    for vid, cover, title in shorts:   # YouTube (Dec 2026): a Short's cover may not stick before its processing has succeeded
        try:
            yt_wait_processed(tok, vid)
        except Exception as e:
            out.append(f"⚠️ YouTube processing check: {type(e).__name__}")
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


def yt_comment(tok, vid, text):
    """the first comment under a YouTube video (needs the youtube.force-ssl permission)"""
    r = requests.post(f"{YT}/commentThreads?part=snippet", headers={"Authorization": f"Bearer {tok}"}, timeout=60,
                      json={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": text}}}})
    if r.status_code != 200:
        raise RuntimeError(f"first comment not added ({r.status_code}): {r.text[:200]}")
