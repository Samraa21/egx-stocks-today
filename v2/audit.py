"""The bot that checks every upload (29 Dec 2026, Mr Samra: "make sure everything is uploaded, everything is correct").

    python v2/audit.py [--date 2026-12-27] [--slot 1|2] [--quiet]

Runs by itself every evening (audit.yml, started by clock.py) at 20:00 Cairo, and again at 23:00 only if something was
open. It posts nothing, changes nothing on any app and spends no ElevenLabs credits. It asks, for the day's set:
  made        were the videos made at all? If not, why (the reason guard.py or make.py left on GitHub)
  posted      is every video of the set up on every app, once, in order?
  right       title and caption as made, the designed cover, the app's language, the playlist, no old numbers
  numbers     does the set's EGX30 and do its top movers still equal Yahoo Finance now that the day has settled?
  rules       AI label, subtitles, first comment (rules.py), where an app lets us read them

What it can see
  YouTube     without any key: the channel's public feed, covers and playlists. With a key that may read (youtube.readonly
              or youtube.force-ssl): also private or stuck videos, AI label, language, subtitles, first comments
  Instagram, Facebook    with META_PAGE_TOKEN: captions, covers, first comments
  TikTok      with BUFFER_API_KEY: only what went out through Buffer, its caption and whether TikTok took it
  Without its key an app can't be read: what was noted down, and it says "not seen by me".
              Whoever posts by hand notes it in state/by_hand/<date>.json, e.g.
              {"tiktok": {"close": "https://www.tiktok.com/...", "lesson": "...", "money": "..."}, "facebook": {...}}
  No key can read the location and AI label on Instagram and Facebook (publish.py reports it when they could not be set), or
  the cover, location and comments on TikTok.
"""
import argparse
import datetime as dt
import difflib
import io
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import platforms  # noqa: E402
import publish  # noqa: E402
import rules  # noqa: E402
import truth  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CAIRO = publish.CAIRO
NOTES = ROOT / "state" / "audit.json"
BY_HAND = ROOT / "state" / "by_hand"
CHANNEL = "UCwJWwHzAp_wdjPxj3TLMUBQ"
UA = {"User-Agent": "egx-upload-check/1.0"}
APPS = ("youtube", "tiktok", "instagram", "facebook")
NAME = {"youtube": "YouTube", **platforms.NAME}
ARABIC = re.compile("[\u0621-\u064a]")
SAME_TEXT = 0.72
SAME_COVER = 0.93       # 26 and 27 Dec 2026: the right cover scores 0.999 to 1, the nearest wrong one 0.87
KIND = {"close": "close", "lesson": "lesson", "money": "money tip", "explainer": "money explainer", "open": "market open",
        "week1": "weekly Short 1", "week2": "weekly Short 2", "week3": "weekly Short 3", "long": "long review"}
ORDER = ["long", "open", "close", "lesson", "money", "explainer", "week1", "week2", "week3"]


class CantSee(RuntimeError):
    """this app can't be read right now: that is said, never guessed"""


# ---------------------------------------------------------------- what the day should have
def day_label(date):
    return f"{dt.date.fromisoformat(date):%A %-d %b}"


def wanted(pack):
    """[{app, kind, lang, title, text, cover, comment}] from the files that were made, as publish.py posts them"""
    out = []
    for i in publish.plan(pack):
        if i["kind"] == "long":
            out.append({"app": "youtube", "kind": "long", "lang": i["lang"], "title": i["title"][:100], "text": i["desc"],
                        "cover": pack / f"thumbnail_{i['lang'].upper()}.png", "comment": ""})
    for m in publish.shorts2_posts(pack):
        out.append({"app": m["app"], "kind": m["name"].split("_")[0], "lang": m["lang"],
                    "title": m.get("title") or m["caption"].split("\n")[0], "text": m["caption"],
                    "cover": pack / "shorts2" / m["cover"], "comment": m.get("first_comment") or rules.FIRST_COMMENT.get(
                        "week" if m["name"].startswith("week") else m["name"].split("_")[0], rules.FIRST_COMMENT["close"])[m["lang"]]})
    return sorted(out, key=lambda w: (APPS.index(w["app"]), ORDER.index(w["kind"]) if w["kind"] in ORDER else 99, w["lang"]))


def label(w):
    return KIND.get(w["kind"], w["kind"]) + (f" ({'Arabic' if w['lang'] == 'ar' else 'English'})" if w["app"] == "youtube" else "")


# ---------------------------------------------------------------- what is really up. Each returns (posts, oldest time it can see)
# a post: {id, link, at, title, text, cover (address), + what only some apps tell}
def when(s):
    if isinstance(s, (int, float)):
        return dt.datetime.fromtimestamp(s, CAIRO)
    return dt.datetime.fromisoformat(re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", s.replace("Z", "+00:00"))).astimezone(CAIRO)


def feed(**which):
    err = ""
    for _ in range(3):
        try:
            r = requests.get("https://www.youtube.com/feeds/videos.xml", params=which, headers=UA, timeout=30)
            if r.ok:
                n = {"a": "http://www.w3.org/2005/Atom", "y": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}
                return [{"id": e.findtext("y:videoId", "", n), "title": e.findtext("a:title", "", n),
                         "text": e.findtext("m:group/m:description", "", n) or "", "at": when(e.findtext("a:published", "", n)),
                         "link": "https://youtu.be/" + e.findtext("y:videoId", "", n)}
                        for e in ET.fromstring(r.content).findall("a:entry", n)]
            err = f"answer {r.status_code}"
        except (requests.RequestException, ET.ParseError) as e:
            err = type(e).__name__
        publish.time.sleep(5)
    raise CantSee(f"YouTube's public feed did not answer ({err})")


def seen_youtube():
    posts = feed(channel_id=CHANNEL)
    for p in posts:
        p["cover"] = [f"https://i.ytimg.com/vi/{p['id']}/maxresdefault.jpg"]     # a Short's cover stands in the middle of it
    if posts and publish.env("YT_REFRESH_TOKEN"):
        try:        # what only the owner can read; a key that may only upload is refused here, and that is fine
            r = requests.get(f"{platforms.YT}/videos", headers={"Authorization": f"Bearer {publish.yt_token()}"}, timeout=60,
                             params={"part": "snippet,status,contentDetails", "id": ",".join(p["id"] for p in posts)})
            more = {v["id"]: v for v in r.json().get("items", [])} if r.ok else {}
        except Exception as e:
            print("YouTube details:", type(e).__name__)
            more = {}
        for p in posts:
            v = more.get(p["id"])
            if v:
                p.update(public=v["status"].get("privacyStatus") == "public", ai=v["status"].get("containsSyntheticMedia"),
                         lang=(v["snippet"].get("defaultLanguage") or "")[:2], subtitles=v["contentDetails"].get("caption") == "true")
    return posts, min((p["at"] for p in posts), default=None)


def meta_get(path, **params):
    """Meta's answer; an error never carries the address, which holds the token"""
    try:
        j = requests.get(platforms.graph(path), params={**params, "access_token": account()["token"]}, timeout=60).json()
    except (requests.RequestException, ValueError) as e:
        raise CantSee(type(e).__name__) from None
    if "error" in j:
        raise CantSee(str(j["error"].get("message", ""))[:160])
    return j


def account():
    try:
        return platforms.meta_account()
    except requests.RequestException as e:
        raise CantSee(type(e).__name__) from None
    except RuntimeError as e:
        raise CantSee(str(e)[:160]) from None


def comments(app, pid):
    """[text] under a post, or None if the key may not read them"""
    try:
        if app == "youtube":
            r = requests.get(f"{platforms.YT}/commentThreads", params={"part": "snippet", "videoId": pid, "maxResults": 50},
                             headers={"Authorization": f"Bearer {publish.yt_token()}"}, timeout=60)
            return [c["snippet"]["topLevelComment"]["snippet"]["textOriginal"] for c in r.json().get("items", [])] if r.ok else None
        field = "text" if app == "instagram" else "message"
        return [c.get(field) or "" for c in meta_get(f"{pid}/comments", fields=field, limit=50).get("data", [])]
    except Exception as e:
        print("comments:", type(e).__name__)
        return None


def seen_facebook():
    rows = meta_get(f"{account()['page']}/video_reels", limit=25,
                    fields="id,description,created_time,permalink_url,published,thumbnails{uri,is_preferred}").get("data", [])
    out = []
    for r in rows:
        th = (r.get("thumbnails") or {}).get("data") or []
        link = r.get("permalink_url") or f"/reel/{r['id']}"
        p = {"id": r["id"], "title": (r.get("description") or "").split("\n")[0], "text": r.get("description") or "", "at": when(r["created_time"]),
             "link": link if link.startswith("http") else "https://www.facebook.com" + link,
             "cover": [t["uri"] for t in th if t.get("is_preferred")][:1]}
        if "published" in r:
            p["public"] = r["published"]
        out.append(p)
    return out, min((p["at"] for p in out), default=None)


def seen_instagram():
    rows = meta_get(f"{account()['ig']}/media", limit=25,
                    fields="id,caption,permalink,timestamp,thumbnail_url,media_product_type").get("data", [])
    out = [{"id": r["id"], "title": (r.get("caption") or "").split("\n")[0], "text": r.get("caption") or "", "at": when(r["timestamp"]),
            "link": r.get("permalink"), "cover": [r["thumbnail_url"]] if r.get("thumbnail_url") else []}
           for r in rows if r.get("media_product_type") == "REELS"]
    return out, min((when(r["timestamp"]) for r in rows), default=None)


def seen_tiktok():
    """what Buffer sent to TikTok; a video posted by hand in the app is not in this list"""
    try:
        org, ch = platforms.buffer_tiktok()
        ids = f'organizationId: {json.dumps(org)}, sort: [{{field: dueAt, direction: desc}}], filter: {{status: [sent], channelIds: [{json.dumps(ch["id"])}]}}'
        rows = platforms.buffer(f"query {{ posts(input: {{{ids}}}) {{ edges {{ node {{ id text sentAt externalLink }} }} }} }}")["posts"]["edges"]
    except (RuntimeError, KeyError, TypeError) as e:
        raise CantSee(str(e)[:160]) from None
    except requests.RequestException as e:
        raise CantSee(type(e).__name__) from None
    out = [{"id": v["id"], "title": (v["text"] or "").split("\n")[0], "text": v["text"] or "", "at": when(v["sentAt"]),
            "link": v.get("externalLink") or "(no link from Buffer)", "cover": []} for v in (e["node"] for e in rows) if v.get("sentAt")]
    return out, None


SEEN = {"youtube": seen_youtube, "tiktok": seen_tiktok, "instagram": seen_instagram, "facebook": seen_facebook}


# ---------------------------------------------------------------- is it the same thing?
def plain(s):
    s = re.sub(r"#\w+|https?://\S+", " ", s or "").replace("\u2212", "-")
    return " ".join(re.sub(r"[^\w%+.,-]", " ", s).lower().split())


def alike(w, p):
    """how much a live post looks like this video's text (0 to 1). The title or first line decides"""
    a, b = plain(w["title"]), plain(p["title"] or p["text"])
    return difflib.SequenceMatcher(None, a, b[:len(a) + 12]).ratio()


def numbers(s):
    """the figures in a text: prices, percents. Single digits and years say nothing"""
    return {x.strip(".,") for x in re.findall(r"\d[\d,]*\.?\d*", re.sub(r"https?://\S+|#\w+", " ", s or ""))} - {str(i) for i in range(13)}


def pair(want, posts):
    """{index of the wanted video: its live post}, best matches first, and the posts left over"""
    score = sorted((-alike(w, p), p["at"], i, k) for i, w in enumerate(want) for k, p in enumerate(posts))     # a tie: the first one posted
    got, used = {}, set()
    for s, _, i, k in score:
        s = -s
        if s >= SAME_TEXT and i not in got and k not in used:
            got[i] = posts[k]
            used.add(k)
    return got, [p for k, p in enumerate(posts) if k not in used]


def shape(im, wide):
    from PIL import ImageOps
    im = ImageOps.fit(im.convert("L"), (64, 36) if wide else (36, 64))
    px = list(im.tobytes())
    m = sum(px) / len(px)
    d = [x - m for x in px]
    n = sum(x * x for x in d) ** 0.5 or 1
    return [x / n for x in d]


def cover_match(f, urls):
    """1 = the same picture. None when either picture can't be had"""
    from PIL import Image
    if not Path(f).exists():
        return None
    ours = Image.open(f)
    wide = ours.width > ours.height
    for u in urls:
        try:
            r = requests.get(u, headers=UA, timeout=30)
            im = Image.open(io.BytesIO(r.content)) if r.ok else None
        except (requests.RequestException, OSError):
            im = None
        if im and im.width > im.height and not wide:       # YouTube puts a Short's cover on a wide picture
            w = im.height * ours.width // ours.height
            im = im.crop(((im.width - w) // 2, 0, (im.width + w) // 2, im.height))
        if im and (im.width > im.height) == wide:
            return sum(a * b for a, b in zip(shape(ours, wide), shape(im, wide)))
    return None


# ---------------------------------------------------------------- the checks
def check_app(app, want, posts, oldest, start, playlists=None, noted=(), cover=cover_match, comments=comments):
    """compare one app with the day's set. -> (problems, unknown, live count)"""
    bad, unknown = [], []
    mine = [p for p in posts if p["at"] >= start]
    got, rest = pair(want, mine)
    for i, w in enumerate(want):
        p, what = got.get(i), f"{NAME[app]}, {label(w)}"
        if not p:
            if app == "tiktok" and w["kind"] in noted:
                unknown.append(f"{what}: noted as posted by hand, which Buffer can't show me")
            elif oldest and oldest > start and len(posts) >= 15:
                unknown.append(f"{what}: too long ago for me to see")
            else:
                bad.append(f"{what}: not up")
            continue
        here = f"{what}: "
        if p.get("public") is False:
            bad.append(here + f"it is not public. {p['link']}")
        lost = (numbers(w["title"]) - numbers(p["title"])) | (numbers(w["text"]) - numbers(p["text"]))
        if lost:
            bad.append(here + f"these numbers from the video are not in its text: {', '.join(sorted(lost)[:4])}. {p['link']}")
        if bool(ARABIC.search(p["title"])) != (w["lang"] == "ar"):
            bad.append(here + f"the text is in the wrong language. {p['link']}")
        c = 1 if app == "tiktok" else cover(w["cover"], p.get("cover") or [])
        if c is None:
            unknown.append(here + "couldn't compare the cover")
        elif c < SAME_COVER:
            bad.append(here + f"the cover is not the designed one. {p['link']}")
        if app == "youtube":
            if w["kind"] == "long" and playlists and playlists.get(w["lang"]) is not None and p["id"] not in playlists[w["lang"]]:
                bad.append(here + f"not in the reviews playlist. {p['link']}")
            if "ai" in p and not p["ai"]:
                bad.append(here + f"the AI label is off. {p['link']}")
            if p.get("lang") and p["lang"] != w["lang"]:
                bad.append(here + f"its language is set to {p['lang']}. {p['link']}")
            if w["kind"] == "long" and p.get("subtitles") is False:
                bad.append(here + f"no subtitles. {p['link']}")
        if w["comment"] and (app in ("instagram", "facebook") or app == "youtube" and "ai" in p):
            cs = comments(app, p["id"])
            n = None if cs is None else sum(plain(w["comment"])[:40] in plain(c) for c in cs)
            if n is None:
                unknown.append(here + "couldn't read the comments")
            elif n != 1:
                bad.append(here + ("the first comment is missing. " if not n else f"the first comment is there {n} times. ") + f"{p['link']}")
    for p in rest:
        twin = next((w for w in want if alike(w, p) >= 0.9), None)
        if twin:
            bad.append(f"{NAME[app]}, {label(twin)}: posted twice. {p['link']}")
        elif app in ("tiktok", "instagram") and ARABIC.search(p["title"]) or app == "facebook" and p["title"] and not ARABIC.search(p["title"]):
            bad.append(f"{NAME[app]}: a post in the wrong language. {p['link']}")
    for lang in {w["lang"] for w in want}:       # the order rule: close, lesson, money
        t = [(got[i]["at"], ORDER.index(w["kind"])) for i, w in enumerate(want) if i in got and w["lang"] == lang and w["kind"] in ORDER[1:]]
        if [k for _, k in sorted(t)] != sorted(k for _, k in t):
            bad.append(f"{NAME[app]}: the {'Arabic' if lang == 'ar' else 'English'} Shorts went up in the wrong order")
    return bad, unknown, len(got)


def check_noted(app, want, run_ids, state, hand):
    """no key to look with: what the poster or a person wrote down. -> (problems, waiting, noted, warnings the poster left)"""
    bad, waiting, n, warned = [], [], [], []
    q = {e["name"].split("_", 1)[-1]: e for e in state.get("queue", []) if e["platform"] == app and str(e["run"]) in run_ids}
    for w in want:
        e, h = q.get(w["kind"]), (hand.get(app) or {}).get(w["kind"])
        if h or e and e.get("done"):
            n.append(w["kind"])
            if e and re.search(r" \(|please", str(e.get("result"))):       # e.g. "location not set, please add it in the app"
                warned.append(f"{NAME[app]}, {label(w)}: {e['result']}")
        elif e and e.get("tries", 0) >= 3:
            bad.append(f"{NAME[app]}, {label(w)}: could not be posted after 3 tries")
        elif e:
            waiting.append(f"{NAME[app]}, {label(w)}: goes out at {e['slot']}")
    return bad, waiting, n, warned


def check_numbers(D, days, closes):
    """the set's own figures against Yahoo Finance, now that the day has settled. -> (problems, line to show)"""
    if D.get("phase") == "explainer":
        return [], ""
    bad, e, day = [], D["indices"]["EGX30"], D["session_date"]
    real, week = days.get(day), D.get("mode") == "weekly"
    if not real:
        return [], "I couldn't compare the EGX30 with Yahoo Finance today."
    if abs(e["close"] / real - 1) > truth.IDX_TOL:
        bad.append(f"Numbers: the videos say EGX30 {e['close']:,.1f}, Yahoo Finance says {real:,.1f}")
    before = max((d for d in days if d < day), default=None)
    if not week and before and abs((real / days[before] - 1) * 100 - e["change"]) > 0.05:
        bad.append(f"Numbers: the videos say EGX30 {e['change']:+.2f}%, Yahoo Finance's closes say {(real / days[before] - 1) * 100:+.2f}%")
    n = 0
    for s in [] if week else (D.get("gainers") or [])[:5] + (D.get("losers") or [])[:5]:
        c = closes.get(s["name"]) or {}
        if not (c.get(day) and before and c.get(before)) or abs(c[day] / s["close"] - 1) > 0.005:
            continue            # not on Yahoo, or Yahoo has another price (ORAS): nothing certain to compare with
        n += 1
        ch = (c[day] / c[before] - 1) * 100
        if abs(ch - s["change"]) > 0.1:
            bad.append(f"Numbers: the videos say {s['name']} {s['change']:+.2f}%, the exchange's closes say {ch:+.2f}%")
    return bad, "" if bad else f"Numbers: EGX30 {e['close']:,.1f}" + ("" if week else f" ({e['change']:+.2f}%)") + \
        (f" and {n} top movers match" if n else " matches") + " Yahoo Finance."


# ---------------------------------------------------------------- was it made?
def packs(date):
    """the day's finished sets on GitHub, newest first"""
    a = publish.gh("/actions/artifacts", per_page=100).get("artifacts")
    if a is None:
        raise CantSee("GitHub did not list the day's videos")
    return sorted((x for x in a if x["name"] in (f"EGX_{date}", f"EGX_EXPLAINER_{date}")), key=lambda x: x["created_at"], reverse=True)


def choose(found, state):
    """the set that was posted (it can come from another branch), else the newest on main"""
    def note(x):
        return state.get(str(x["workflow_run"]["id"])) or {}
    return next((x for x in found if note(x).get("done") and not note(x).get("skipped")), None) or \
        next((x for x in found if x["workflow_run"].get("head_branch") == "main"), None)


def not_made(date, days):
    """(problem or None, line): why there is no set for this day"""
    import clock
    wf = "morning.yml" if dt.date.fromisoformat(date).weekday() == 4 else "daily.yml"
    t = dt.datetime.fromisoformat(date + "T00:00").replace(tzinfo=CAIRO)
    rs = [r for r in clock.runs(wf, t.astimezone(dt.timezone.utc)) if r["head_branch"] == "main" and clock.when(r["created_at"]) < t + dt.timedelta(days=1)]
    if any(r["status"] != "completed" for r in rs):
        return "The videos are still being made.", ""
    failed = [r for r in rs if r["conclusion"] in ("failure", "timed_out", "startup_failure")]
    if failed:
        why = [m for _, m in clock.notes(clock.failed_jobs(failed[0]["id"]))]
        return "The videos were not made: " + (why[0] if why else "the build broke") + f"\n{failed[0]['html_url']}", ""
    if rs and any(r["conclusion"] == "success" for r in rs) and date not in days:
        return None, "The exchange was closed, so there was nothing to make."
    return "The videos were not made" + (": the build was stopped." if rs else ": the build never started."), ""


# ---------------------------------------------------------------- one day
def audit(date, pack, state, run_ids, hand, days, closes, seen=SEEN, playlists=None, can=None, **fake):
    """{"bad": [...], "waiting": [...], "unknown": [...], "fine": [...]} for a finished set"""
    can = can or (lambda app: app == "youtube" or platforms.connected(app))
    D = json.loads((pack / "data.json").read_text(encoding="utf-8"))
    want, start = wanted(pack), dt.datetime.fromisoformat(date + "T00:00").replace(tzinfo=CAIRO)
    out = {"bad": [], "waiting": [], "unknown": [], "fine": []}
    for app in APPS:
        mine = [w for w in want if w["app"] == app]
        if not mine:
            continue
        why = "no key yet"
        bad, waiting, noted, warned = check_noted(app, mine, run_ids, state, hand)
        out["bad"] += warned
        if can(app):
            try:
                posts, oldest = seen[app]()
                b, unknown, live = check_app(app, mine, posts, oldest, start, playlists, (hand.get(app) or {}).keys(), **fake)
                late = {x.split(": ")[0] for x in waiting}      # still in the queue: not missing yet
                b = [x for x in b if not (x.endswith(": not up") and x.split(": ")[0] in late)]
                if not live and not waiting and sum(x.endswith(": not up") for x in b) == len(mine):
                    b = [f"{NAME[app]}: none of the {len(mine)} videos are up"]
                out["bad"] += b
                out["waiting"] += waiting
                out["unknown"] += unknown
                if app == "tiktok" and live:
                    out["unknown"].append("TikTok: the location and the first comment can only be added in the app.")
                if not b and not warned and live:
                    out["fine"].append(f"{NAME[app]}: {live} of {len(mine)} up and right.")
                continue
            except CantSee as e:
                why = f"it did not let me look: {e}"
        out["bad"] += bad
        out["waiting"] += waiting
        done = any((state.get(r) or {}).get("done") and not (state.get(r) or {}).get("skipped") for r in run_ids)
        if len(noted) == len(mine):
            out["unknown"].append(f"{NAME[app]}: noted as posted ({len(noted)} of {len(mine)}), not seen by me ({why}).")
        elif noted and len(noted) + len(waiting) + len(bad) < len(mine):
            out["bad"].append(f"{NAME[app]}: only {len(noted)} of {len(mine)} noted as posted")
        elif not waiting and not bad:
            out["unknown"].append(f"{NAME[app]}: " + ("the day is marked as posted, but not seen by me" if done else "I can't tell if anything is up") + f" ({why}).")
    b, line = check_numbers(D, days, closes)
    out["bad"] += b
    if line:
        out["fine" if line.startswith("Numbers") else "unknown"].append(line)
    return out


def report(date, r, before=None):
    """the Telegram message"""
    day = day_label(date)
    if r["bad"]:
        n = len(r["bad"])
        head = f"⚠️ {day}: {n} thing{'s' if n > 1 else ''} to fix" + (" (second check)" if before else "")
    elif r["waiting"]:
        head = f"🕒 {day}: nothing wrong, some videos are still to go out"
    elif before and before.get("bad"):
        head = f"✅ {day}: now fixed"
    else:
        head = f"✅ {day}: " + ("everything I can see is up and right" if r["unknown"] else "everything is up and right" if r["fine"] else "nothing to post")
    parts = [head] + [t + "\n".join("• " + x for x in r[k]) for k, t in
                      (("bad", ""), ("waiting", "Still to come:\n"), ("fine", ""), ("unknown", "Please look yourself:\n")) if r[k]]
    return "\n\n".join(parts)


def run_day(date):
    state = publish.load_state()
    found = packs(date)
    pick = choose(found, state)
    days = truth.yahoo_index_days()
    if not pick:
        bad, line = not_made(date, days)
        return {"bad": [bad] if bad else [], "waiting": [], "unknown": [], "fine": [line] if line else []}
    ids = [str(x["workflow_run"]["id"]) for x in found]
    if all((state.get(i) or {}).get("skipped") for i in ids):
        return {"bad": [], "waiting": [], "unknown": [], "fine": ["You tapped Skip, so nothing was posted."]}
    pack = publish.download_pack(pick["workflow_run"]["id"], f"/tmp/audit_{date}")
    if not pack:
        raise CantSee("the day's videos could not be downloaded")
    D = json.loads((pack / "data.json").read_text(encoding="utf-8"))
    closes = truth.yahoo_closes([s["name"] for k in ("gainers", "losers") for s in (D.get(k) or [])[:5]]) if D.get("mode") != "weekly" and D.get("gainers") else {}
    lists = {}
    for lang, pid in (state.get("yt_playlists") or {}).items():
        try:
            lists[lang] = {p["id"] for p in feed(playlist_id=pid)}
        except CantSee:
            lists[lang] = None
    f = BY_HAND / f"{date}.json"
    return audit(date, pack, state, ids, json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}, days, closes, playlists=lists)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--slot", default="")
    ap.add_argument("--quiet", action="store_true", help="only print, no Telegram, nothing noted")
    a = ap.parse_args()
    today = dt.datetime.now(CAIRO).date().isoformat()
    date = a.date or today
    notes = json.loads(NOTES.read_text(encoding="utf-8")) if NOTES.exists() else {}
    old = notes.get(date)
    if a.slot and old and (old["slot"] >= a.slot or not (old["bad"] or old["waiting"])):
        print("Already checked, nothing was open.")
        return
    try:
        r = run_day(date)
    except CantSee as e:
        r = {"bad": [f"I couldn't check this day: {e}"], "waiting": [], "unknown": [], "fine": []}
    except Exception as e:      # the checker itself broke: say that too, silence would look like "all fine"
        print(repr(e), flush=True)
        r = {"bad": [f"I couldn't check this day, the checker itself broke ({type(e).__name__})"], "waiting": [], "unknown": [], "fine": []}
    msgs = [report(date, r, old if a.slot > "1" else None)]
    if not a.date and a.slot == "1":        # yesterday ended with something open: say once if it is fixed since
        y = (dt.date.fromisoformat(date) - dt.timedelta(days=1)).isoformat()
        if (notes.get(y) or {}).get("bad"):
            try:
                again = run_day(y)
                if not again["bad"]:
                    msgs.append(report(y, again, notes[y]))
                notes[y] = {**again, "slot": "3"}
            except Exception as e:
                print("yesterday:", repr(e))
    for m in msgs:
        print(m, "\n", flush=True)
        if not a.quiet:
            publish.tg("sendMessage", chat_id=publish.env("TELEGRAM_CHAT_ID"), text=m[:4000], disable_web_page_preview=True)
    if not a.quiet and a.slot:
        notes[date] = {**r, "slot": a.slot}
        NOTES.write_text(json.dumps({d: notes[d] for d in sorted(notes)[-14:]}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    os.environ.setdefault("GITHUB_REPOSITORY", "samraa21/egx-stocks-today")
    main()
