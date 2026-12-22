"""The pipeline's own clock (21 Dec 2026).

GitHub's scheduled runs ("cron") are often hours late and sometimes never start at all: on Monday 21 Dec 2026
not one scheduled run started, so nothing was made automatically. This script does not depend on them.
It runs inside clock.yml, watches the Cairo clock minute by minute, and starts each workflow itself
(workflow_dispatch, which GitHub always runs at once). Before a job's 6-hour limit it starts the next clock
run, so the clock never stops. The old crons stay as backups; every workflow skips itself if today's video
already exists, and this clock never starts a job that already ran today.

After a video run finishes, it checks that the Telegram "Post it?" step (publish.yml) started; if not, it
starts it with cmd=ask, so the approval message always arrives. Nothing is ever posted without the tap.
"""
import datetime as dt
import os
import sys
import time

import requests

REPO = os.environ["GITHUB_REPOSITORY"]
API = f"https://api.github.com/repos/{REPO}"
H = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}
UTC = dt.timezone.utc

# (name, weekdays Mon=0..Sun=6, UTC hour, UTC minute, workflow file, inputs)
# 22 Dec 2026 (Mr Samra): one market review a day, at the close. The morning market-open Short is no longer made.
# The weekly review is made on Saturday; Friday has the money explainer only.
JOBS = [
    ("daily", {6, 0, 1, 2, 3}, 12, 22, "daily.yml", {}),
    ("weekly", {5}, 7, 31, "daily.yml", {"weekly": "true"}),
    ("explainer", {4}, 9, 40, "morning.yml", {"kind": "explainer"}),
]
WINDOW = dt.timedelta(hours=3)        # a job may still start up to 3 h after its time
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


def tick(started, watch, now):
    for name, days, hh, mm, wf, inputs in JOBS:
        t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if now.weekday() not in days or not (t <= now <= t + WINDOW):
            continue
        key = f"{name}:{t:%Y-%m-%d}"
        if key in started:
            continue
        rs = runs(wf, t - dt.timedelta(minutes=30))
        good = [r for r in rs if r["status"] != "completed" or r["conclusion"] == "success"]
        failed = [r for r in rs if r["status"] == "completed" and r["conclusion"] not in ("success", "skipped")]
        if good:
            print(f"{name}: a run already exists today ({good[0]['html_url']}), not starting another", flush=True)
            started.add(key)
            for r in good:
                if r["status"] != "completed":
                    watch[r["id"]] = r["created_at"]
            continue
        if len(failed) >= 2:
            print(f"{name}: failed twice today, not retrying ({failed[0]['html_url']})", flush=True)
            started.add(key)
            continue
        if dispatch(wf, inputs):
            started.add(key)
            time.sleep(15)
            for r in runs(wf, now - dt.timedelta(minutes=2)):
                if r["event"] == "workflow_dispatch":
                    watch[r["id"]] = r["created_at"]
                    break


def check_watch(watch):
    """when a video run finishes, make sure the Telegram ask (publish.yml) started for it"""
    for rid in list(watch):
        r = gh("GET", f"/actions/runs/{rid}")
        if r is None or not r.ok:
            continue
        run = r.json()
        if run["status"] != "completed":
            continue
        done = dt.datetime.fromisoformat(run["updated_at"].replace("Z", "+00:00"))
        if run["conclusion"] != "success":
            print(f"run {rid} ended {run['conclusion']}: no ask", flush=True)
            watch.pop(rid)
            continue
        if dt.datetime.now(UTC) - done < dt.timedelta(minutes=4):
            continue   # give GitHub's own follow-up (workflow_run) a few minutes first
        asks = [p for p in runs("publish.yml", done - dt.timedelta(minutes=2))
                if p["event"] in ("workflow_run", "workflow_dispatch")]
        if asks:
            print(f"run {rid}: Telegram ask already started ({asks[0]['html_url']})", flush=True)
        else:
            dispatch("publish.yml", {"cmd": "ask", "run_id": str(rid)})
        watch.pop(rid)


def main():
    start = dt.datetime.now(UTC)
    started, watch = set(), {}
    print(f"Clock started {start:%Y-%m-%d %H:%M} UTC", flush=True)
    while dt.datetime.now(UTC) - start < RUN_FOR:
        now = dt.datetime.now(UTC)
        try:
            tick(started, watch, now)
            check_watch(watch)
        except Exception as e:   # the clock must keep going whatever happens
            print("clock error:", repr(e), flush=True)
        time.sleep(60)
    # hand over: any run still being watched is picked up by the next clock run's checks only if not finished;
    # finish watching for up to 25 more minutes so no ask is missed
    end = time.time() + 25 * 60
    while watch and time.time() < end:
        check_watch(watch)
        time.sleep(60)
    if "--no-chain" not in sys.argv:
        dispatch("clock.yml", {})


if __name__ == "__main__":
    main()
