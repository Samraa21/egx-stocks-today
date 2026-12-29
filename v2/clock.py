"""The pipeline's own clock (21 Dec 2026).

GitHub's scheduled runs ("cron") are often hours late and sometimes never start at all: on Monday 21 Dec 2026
not one scheduled run started, so nothing was made automatically. This script does not depend on them.
It runs inside clock.yml, watches the Cairo clock minute by minute, and starts each workflow itself
(workflow_dispatch, which GitHub always runs at once). Before a job's 6-hour limit it starts the next clock
run, so the clock never stops. The old crons stay as backups; every workflow skips itself if today's video
already exists, and this clock never starts a job that already ran today.

After a video run it looks at how it ended (23 Dec 2026):
  ready       the Telegram "Post it?" (publish.yml) must have started for that run; if not, it starts it
  broke       it tries again, up to 3 times. If the numbers and voices were fine, only the failed parts run again, so no
              ElevenLabs credits are spent twice
  a check     said no (guard.py), or 3 tries failed: Mr Samra gets a plain Telegram message with the reason
Nothing is ever posted without the tap. In the evening it starts the bot that checks every upload (audit.py).
"""
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import requests

REPO = os.environ["GITHUB_REPOSITORY"]
API = f"https://api.github.com/repos/{REPO}"
H = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}
UTC = dt.timezone.utc
BORN = [dt.datetime.now(UTC)]
CHAT = Path(__file__).resolve().parent.parent / "state" / "telegram_chat.json"

# (name, weekdays Mon=0..Sun=6, UTC hour, UTC minute, workflow file, inputs)
# 22 Dec 2026 (Mr Samra): one market review a day, at the close. The morning market-open Short is no longer made.
# The weekly review is made on Saturday; Friday has the money explainer only.
JOBS = [
    ("daily", {6, 0, 1, 2, 3}, 12, 22, "daily.yml", {}),
    ("weekly", {5}, 7, 31, "daily.yml", {"weekly": "true"}),
    ("explainer", {4}, 9, 40, "morning.yml", {"kind": "explainer"}),
]
# the bot that checks every upload (29 Dec 2026, audit.py): 20:00 Cairo, and 23:00 if something was still open
CHECKS = [("1", 18, 0), ("2", 21, 0)]
WINDOW = dt.timedelta(hours=3)        # a job may still start up to 3 h after its time
WATCH = dt.timedelta(hours=7)         # and is looked after until it is ready and offered
TRIES = 3
RUN_FOR = dt.timedelta(minutes=330)   # then hand over to the next clock run (job limit is 6 h)


def gh(method, path, **kw):
    for i in range(4):
        try:
            r = requests.request(method, API + path, headers=H, timeout=60, **kw)
            if r.status_code < 500:
                return r
        except requests.RequestException as e:
            print("GitHub API error:", e, flush=True)
        time.sleep(10 * (i + 1))
    return None


def runs(wf, since):
    r = gh("GET", f"/actions/workflows/{wf}/runs", params={"per_page": 30, "created": f">={since:%Y-%m-%dT%H:%M:%SZ}"})
    return r.json().get("workflow_runs", []) if r is not None and r.ok else []


def dispatch(wf, inputs):
    r = gh("POST", f"/actions/workflows/{wf}/dispatches", json={"ref": "main", "inputs": inputs})
    ok = r is not None and r.status_code == 204
    print(f"{dt.datetime.now(UTC):%H:%M} UTC start {wf} {inputs}: {'ok' if ok else (r.status_code, r.text[:200]) if r is not None else 'no answer'}", flush=True)
    return ok


def made(rid):
    """the run ended with a finished, checked set of videos"""
    r = gh("GET", f"/actions/runs/{rid}/artifacts", params={"per_page": 50})
    return r is not None and r.ok and any(a["name"].startswith("EGX_") for a in r.json().get("artifacts", []))


def failed_jobs(rid):
    r = gh("GET", f"/actions/runs/{rid}/jobs", params={"filter": "latest", "per_page": 50})
    return [j for j in (r.json().get("jobs", []) if r is not None and r.ok else []) if j["conclusion"] not in ("success", "skipped", None)]


def notes(jobs):
    """[(title, message)] that guard.py and make.py left on these jobs"""
    out = []
    for j in jobs:
        r = gh("GET", f"/check-runs/{j['id']}/annotations")
        out += [(a.get("title") or "", a.get("message") or "") for a in (r.json() if r is not None and r.ok else [])]
    return [n for n in out if n[0].startswith("EGX")]


def tell(text):
    """a plain Telegram message; the chat id is never printed"""
    tok, me = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not me and CHAT.exists():
        me = json.loads(CHAT.read_text()).get("chat_id")
    print("tell:", text.replace("\n", " "), flush=True)
    if not (tok and me):
        print("Telegram is not connected", flush=True)
        return
    for i in range(3):
        try:
            if requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", timeout=60,
                             json={"chat_id": me, "text": text[:3900], "disable_web_page_preview": True}).ok:
                return
        except requests.RequestException:
            pass
        time.sleep(5)
    print("Telegram did not take the message", flush=True)


def when(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def look(name, wf, inputs, t, now, mem):
    """one job of today, from GitHub's own list of runs (so a new clock run knows as much as the old one):
    start it, try again what failed, make sure Telegram asks, and say so plainly when a day can't be made"""
    key = f"{name}:{t:%Y-%m-%d}"
    if mem.get(key, {}).get("over"):
        return
    m = mem.setdefault(key, {"asks": 0, "wait": now})
    if now < m["wait"]:
        return
    rs = [r for r in runs(wf, t - dt.timedelta(minutes=30)) if r["head_branch"] == "main"]
    if any(r["status"] != "completed" for r in rs):
        return
    if not rs:
        if now <= t + WINDOW and dispatch(wf, inputs):
            m["wait"] = now + dt.timedelta(minutes=2)
        return
    done = next((r for r in rs if r["conclusion"] == "success" and made(r["id"])), None)      # the newest
    if done:
        return follow_ask(done, now, m)
    bad = [r for r in rs if r["conclusion"] in ("failure", "timed_out", "startup_failure")]
    last = max(rs, key=lambda r: r["updated_at"])
    old = when(last["updated_at"]) < BORN[0] - dt.timedelta(minutes=15)      # the clock before this one dealt with it
    if not bad:
        m["over"] = True
        if last["conclusion"] == "success" and not old:
            r = gh("GET", f"/actions/runs/{last['id']}/jobs")
            why = [x[1] for x in notes(r.json().get("jobs", []) if r is not None and r.ok else [])]
            tell("No EGX videos today: " + (why[0] if why else "there was nothing new to make."))
        elif last["conclusion"] == "cancelled" and not old:
            tell(f"Today's EGX videos were stopped before they finished, so nothing is ready.\n{last['html_url']}")
        return
    # the run that got furthest: one whose numbers were fine keeps its numbers and its paid voices
    jobs = {r["id"]: failed_jobs(r["id"]) for r in bad}
    kept = [r for r in bad if jobs[r["id"]] and all(j["name"] not in ("data", "make") for j in jobs[r["id"]])]
    f = kept[0] if kept else bad[0]
    why = notes(jobs[f["id"]])
    checked = any(x[0] == "EGX check" for x in why)      # a check said no: the same run would say no again
    tries = f["run_attempt"] if kept else sum(r["run_attempt"] for r in bad)
    if not checked and tries < TRIES:
        if now - when(f["updated_at"]) < dt.timedelta(minutes=3):
            return
        if kept:
            r = gh("POST", f"/actions/runs/{f['id']}/rerun-failed-jobs")
            ok = r is not None and r.status_code == 201
            print(f"{key}: try {tries + 1} of {TRIES}, only the parts that failed: {'ok' if ok else r is not None and r.text[:200]}", flush=True)
        else:
            ok = now <= t + WINDOW + dt.timedelta(hours=1) and dispatch(wf, inputs)
        if ok:
            m["wait"] = now + dt.timedelta(minutes=2)
            return
        if m.setdefault("refused", 0) < 3:
            m["refused"] += 1
            return
    m["over"] = True
    if not old:
        reason = "\n".join("• " + x[1] for x in why[:5]) or "• " + ", ".join(j["name"] for j in jobs[f["id"]]) + " did not finish"
        tell(f"Today's EGX videos are not ready, and nothing wrong was sent to you to post.\n\nWhy:\n{reason}\n\n"
             + ("" if checked else f"I tried {tries} times. ") + f"Details: {f['html_url']}")


def follow_ask(run, now, m):
    """the videos are ready: the Telegram "Post it?" must have gone out for exactly this run"""
    finished = when(run["updated_at"])
    if now - finished < dt.timedelta(minutes=4):
        return                      # GitHub starts it on its own within a few minutes
    asks = [p for p in runs("publish.yml", finished - dt.timedelta(minutes=2))
            if str(run["id"]) in (p.get("display_title") or "") and p["conclusion"] not in ("cancelled", "failure", "timed_out", "startup_failure")]
    if asks:
        print(f"run {run['id']}: Telegram ask started ({asks[0]['html_url']})", flush=True)
        m["over"] = True
    elif m["asks"] < 2:
        m["asks"] += 1
        dispatch("publish.yml", {"cmd": "ask", "run_id": str(run["id"])})
        m["wait"] = now + dt.timedelta(minutes=3)
    else:
        m["over"] = True
        tell(f"Today's EGX videos are ready, but I couldn't send the Post it button. They are here: {run['html_url']}")


def tick(mem, now):
    for name, days, hh, mm, wf, inputs in JOBS:
        t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if now.weekday() in days and t <= now <= t + WATCH:
            look(name, wf, inputs, t, now, mem)


def check_uploads(now):
    """every evening, also on a day when nothing was made: that is the day it must not be silent"""
    for slot, hh, mm in CHECKS:
        t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if t <= now <= t + dt.timedelta(hours=2) and not any(
                r["event"] == "schedule" or (r.get("display_title") or "").endswith(f" {slot}") for r in runs("audit.yml", t)):
            dispatch("audit.yml", {"slot": slot})


def main():
    start = BORN[0]
    mem = {}
    print(f"Clock started {start:%Y-%m-%d %H:%M} UTC", flush=True)
    while dt.datetime.now(UTC) - start < RUN_FOR:
        try:
            tick(mem, dt.datetime.now(UTC))
        except Exception as e:   # the clock must keep going whatever happens
            print("clock error:", repr(e), flush=True)
        try:
            check_uploads(dt.datetime.now(UTC))
        except Exception as e:
            print("clock error (upload check):", repr(e), flush=True)
        time.sleep(60)
    if "--no-chain" not in sys.argv:
        dispatch("clock.yml", {})


if __name__ == "__main__":
    main()
