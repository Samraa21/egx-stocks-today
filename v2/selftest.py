"""Offline test of the whole pipeline: no internet, no voice credits, nothing posted (23 Dec 2026).

  python v2/selftest.py [--draw]

Runs every weekday style, every app and language, every lesson, money and explainer topic and the Saturday review on
the last real day's numbers and on made-up hard days (a fall, no change, few stocks, missing gold, missing news,
the Sunday after a holiday), through the same guard.py checks as the real run. It also breaks things on purpose and
makes sure the guard says no. GitHub runs it on every change (checks.yml). --draw also draws every scene.
"""
import copy
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard  # noqa: E402
import look  # noqa: E402
import make  # noqa: E402
import money  # noqa: E402
import script  # noqa: E402
import styles  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BASE = json.loads((ROOT / "state" / "last_data.json").read_text(encoding="utf-8"))
FAILS = []


def fail(where, what):
    FAILS.append(f"{where}: {what}")
    print("  ✗", where, what, flush=True)


def on(D, date):
    """the same numbers on another date, with the stored closes moved to end on it"""
    D = copy.deepcopy(D)
    shift = dt.date.fromisoformat(date) - dt.date.fromisoformat(D["session_date"])
    D["session_date"] = date
    for r in D["egx30_history"]:
        r["date"] = (dt.date.fromisoformat(r["date"]) + shift).isoformat()
    return D


def moved(D, pct):
    """a day on which the index moved this much"""
    D = copy.deepcopy(D)
    e = D["indices"]["EGX30"]
    prev = e["close"] - e["change_abs"]
    e["change"], e["close"] = pct, prev * (1 + pct / 100)
    e["change_abs"] = e["close"] - prev
    e["high"], e["low"] = max(prev, e["close"]) * 1.004, min(prev, e["close"]) * 0.996
    D["egx30_history"][-1]["close"] = e["close"]
    if pct < 0:
        D["breadth"]["up"], D["breadth"]["down"] = sorted((D["breadth"]["up"], D["breadth"]["down"]))
    return D


def weekly(D):
    D = on(D, "2026-12-24")
    h = D["egx30_history"]
    D.update({"mode": "weekly", "review_date": "2026-12-26", "week_start": "2026-12-20", "upcoming": D.get("upcoming") or [],
              "giants": [{**s, "name_ar": script.ar_name(s["name"], None)} for s in D["most_traded"]]})
    for r, d in zip(h[-5:], ("20", "21", "22", "23", "24")):
        r["date"] = f"2026-12-{d}"
    D["egx30_history"] = [r for r in h[:-5] if r["date"] < "2026-12-20"] + h[-5:]
    D["week_days"] = h[-5:]
    e = D["indices"]["EGX30"]
    e["Perf.W"] = (e["close"] / D["egx30_history"][-6]["close"] - 1) * 100
    D["market_cap_change"] = D["market_cap"] * e["Perf.W"] / 100
    return D


def days():
    B = copy.deepcopy(BASE)
    week = {"Sunday": "2026-12-27", "Monday": "2026-12-28", "Tuesday": "2026-12-29", "Wednesday": "2026-12-30", "Thursday": "2026-12-31"}
    for name, d in week.items():
        yield name, on(B, d)
        yield name + ", fell 2.4%", moved(on(B, d), -2.4)
        yield name + ", unchanged", moved(on(B, d), 0.0)
        yield name + ", rose 0.04%", moved(on(B, d), 0.04)
    x = on(B, "2026-12-30")
    x.update({"gold_local": None, "metals": None, "news_en": [], "news_ar": [], "movers_news": {}, "sectors": []})
    yield "gold, metals, news and sectors missing", x
    x = on(B, "2026-12-29")
    x.update({"fx": None, "cbe": None, "losers": x["losers"][:1], "gainers": x["gainers"][:2]})
    yield "currency missing, few movers", x
    x = on(B, "2026-12-28")
    x["losers"] = []
    yield "no losers", x
    x = on(B, "2026-12-31")
    x["gainers"] = []
    yield "no gainers", moved(x, -1.1)
    w = weekly(B)
    yield "Saturday", w
    x = copy.deepcopy(w)
    x["week_days"], x["news_en"], x["news_ar"] = [], [], []
    yield "Saturday, a day and the news missing", x
    x = copy.deepcopy(w)
    x["session_date"], x["week_days"] = "2026-12-23", x["week_days"][:-1]
    x["egx30_history"] = x["egx30_history"][:-1]
    x["indices"]["EGX30"]["close"] = x["egx30_history"][-1]["close"]
    yield "Saturday after a Thursday holiday", x


def check(name, D):
    try:
        if D.get("phase") == "explainer":
            bad = guard.words(D)
        else:
            builder, _ = make.set_mode(D)
            scenes, R = builder(D)
            bad = guard.words(D, scenes)
            texts = [s[lg] for s in scenes for lg in ("en", "ar")]
            bad += [f"review number: {b}" for b in script.check_numbers(texts, R)]
            bad += [f"review words: {b}" for b in script.banned_hits([make.clean(script.cut(t)) for t in texts])]
    except Exception as e:
        import traceback
        traceback.print_exc()
        bad = [f"crashed: {type(e).__name__} {e}"]
    for b in bad:
        fail(name, b)
    return not bad


def topics():
    import extra
    for kind, keys in (("lesson", extra.TOPIC_ORDER), ("money", [x["key"] for x in money.TOPICS])):
        for k in keys:
            D = on(BASE, "2026-12-29")
            D[kind] = k
            yield f"{kind} {k}", D
    for x in money.EXPLAINERS:
        D = copy.deepcopy(BASE)
        D.update({"phase": "explainer", "explainer": x["key"], "session_date": "2027-01-01"})
        yield f"explainer {x['key']}", D


def broken():
    """the guard must refuse each of these"""
    B = on(BASE, "2026-12-29")
    keep = styles.spec_for

    def spoil(change):
        def f(D, lang, app, kind, *a):
            sp = keep(D, lang, app, kind, *a)
            if kind == "close":
                change(sp, lang)
            return sp
        return f

    def swap(fn):
        def g(sp, lang):
            sc = sp["scenes"]
            sc[0] = (fn(sc[0][0], lang),) + tuple(sc[0][1:])
        return g
    cases = {
        "the close is missing from the opening": lambda sp, lg: sp["scenes"].__delitem__(slice(0, 3)),
        "a number that is not today's": swap(lambda t, lg: t + (" It was 49,123 before." if lg == "en" else " كان 49,123 قبل كده.")),
        "an unfinished sentence": swap(lambda t, lg: t + " {name} None"),
        "a buy recommendation": swap(lambda t, lg: t + (" Buy now." if lg == "en" else " اشتري دلوقتي.")),
        "Arabic in the English voice": swap(lambda t, lg: t + " البورصة"),
        "no reason to follow": lambda sp, lg: sp.__setitem__("end", []),
    }
    for name, c in cases.items():
        styles.spec_for = spoil(c)
        try:
            found = guard.words(B)
        except Exception as e:
            found = [repr(e)]
        styles.spec_for = keep
        print("  ✓ refused:" if found else "  ✗ NOT refused:", name, "|", (found or [""])[0][:110], flush=True)
        if not found:
            fail("guard", f"did not notice: {name}")


def numbers():
    """collect.py on a made-up market of 120 stocks with a known answer: wrong previous closes, stocks that did not trade, a
    split, a missed day, a holiday, sources that disagree, Yahoo not answering, a week without a Thursday"""
    import random
    import tempfile
    import collect
    import truth
    cfg = json.loads((ROOT / "config.json").read_text())
    rnd = random.Random(7)
    A = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    names = list(truth.CALENDAR) + [f"{A[i // 26]}{A[i % 26]}ZQ" for i in range(114)] + ["EGR012345678"]
    prev = {n: rnd.uniform(2, 90) for n in names}
    true = {n: rnd.choice((-1, 1)) * rnd.uniform(0.1, 6) for n in names}
    idle, split = set(names[20:50]), names[60]
    true[names[10]], true[names[11]], true[names[-1]] = 9.0, -9.0, 15.0

    def world(now, y_close=50000.0, tv_close=50000.0, yahoo=True, same=False, gap=False, week=False, opens=False):
        tmp = Path(tempfile.mkdtemp())
        today = now.strftime("%Y-%m-%d")
        days = ["2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23"]
        past = [d for d in days if d < today]
        h = [{"date": f"2026-{m:02d}-{d:02d}", "close": 47000.0 + d} for m in (11, 12) for d in range(1, 18)]
        h += [{"date": d, "close": 49500.0 + 10 * i} for i, d in enumerate(past)]
        last = h[-1]["close"]
        if gap:
            h.pop()
        (tmp / "history.json").write_text(json.dumps({"EGX30": h, "year_end": {"EGX30": {"2025": 41828.97}}}))
        rows = []
        for i, n in enumerate(names):
            still = n in idle
            c = prev[n] * (1 + (0 if still else true[n]) / 100)
            wrong = prev[n] * (1.008 if i % 3 == 0 else 1)           # TradingView's last trade instead of the close
            if n == split:
                wrong = prev[n] * 1.5
            rows.append({"symbol": "EGX:" + n, "name": n, "description": f"Company {n}", "close": c, "change": (c / wrong - 1) * 100 if not still else 3.3,
                         "change_abs": 0, "volume": 5000 + i, "Value.Traded": 4e6 + i * 1e6, "open": prev[n] if opens else c * 0.995, "high": c * 1.01, "low": c * 0.99,
                         "market_cap_basic": 1e9 + i * 1e7, "sector": "Finance" if i % 2 else "Utilities", "Perf.W": true[n]})
        (tmp / "last_prices.json").write_text(json.dumps({"date": past[-1] if past else "", "rows": {
            r["symbol"]: [prev[r["name"]], r["volume"] if r["name"] in idle else 77, r["open"] if r["name"] in idle else 1, r["high"], r["low"]] for r in rows}}))
        close = last if same else tv_close
        idx = {"EGX30": {"name": "EGX30", "close": close, "change": (close / last - 1) * 100, "change_abs": close - last, "open": last,
                         "high": max(close, last) + 50, "low": min(close, last) - 50, "Perf.W": 9.9, "Perf.1M": 9.9, "Perf.YTD": 9.9,
                         "price_52_week_high": 56937.0, "price_52_week_low": 40232.0}}
        moved_on = [days[-1]] if week else [d for d in days if d >= today]
        hist = {n: {d: prev[n] for d in ["2026-12-17"] + days if d not in moved_on} | {d: prev[n] * (1 + true[n] / 100) for d in moved_on if n not in idle} for n in names}
        if opens:              # the top riser, a stock with a wrong previous close and 20 more are not on Yahoo
            for n in names[9:13] + names[80:100]:
                hist.pop(n)
        put = {"now_cairo": lambda: now, "indices": lambda: copy.deepcopy(idx), "stocks": lambda lang="en": copy.deepcopy(rows),
               "fx": lambda: None, "cbe_rates": lambda: None, "metals_global": lambda: None, "gold_local": lambda: None,
               "ar_name": lambda n, d=None: "شركة تجريبية", "news": lambda lg: [], "news_for": lambda s, lg: None}
        put2 = {"yahoo_index": lambda: {"date": today if not (same or week) else past[-1], "close": last if same else y_close, "prev": last} if yahoo else None,
                "yahoo_closes": lambda t, rng="5d": hist if yahoo else {}}
        for k, v in put.items():
            setattr(collect, k, v)
        for k, v in put2.items():
            setattr(truth, k, v)
        return tmp, last

    def run(label, want, fn, *a):
        try:
            r = fn(*a)
        except Exception as e:
            r = type(e).__name__
        ok = want(r) if callable(want) else r == want
        print("  ✓" if ok else "  ✗", label, flush=True)
        if not ok:
            fail("numbers", f"{label}: {r if isinstance(r, str) else ''}")
        return r
    saved = {m: dict(vars(m)) for m in (collect, truth)}
    time.sleep, nap = (lambda s: None), time.sleep
    at = dt.datetime(2026, 12, 23, 14, 50, tzinfo=collect.CAIRO)
    up = sum(1 for n in names if n not in idle | {split} and true[n] > 0)
    down = sum(1 for n in names if n not in idle | {split} and true[n] < 0)

    def right(D):
        if isinstance(D, str):
            return False
        g, lo, b = D["gainers"][0], D["losers"][0], D["breadth"]
        return (g["name"] == names[10] and abs(g["change"] - 9) < 0.01 and lo["name"] == names[11] and abs(lo["change"] + 9) < 0.01
                and abs(b["up"] - up) <= 1 and abs(b["down"] - down) <= 1 and D["indices"]["EGX30"]["Perf.YTD"] < 21
                and all(s["name"] not in (split, names[-1]) for k in ("gainers", "losers", "most_traded") for s in D[k]))
    try:
        tmp, last = world(at)
        D = run("wrong previous closes, idle stocks and a split are handled", right, collect.build, cfg, tmp)
        run("the same day is not made twice", "NoNewSession", collect.build, cfg, tmp)
        if not isinstance(D, str):
            D["lesson"], D["money"] = BASE["lesson"], BASE["money"]
            check("made-up market", D)
        tmp, last = world(at, opens=True)
        O = run("stocks that Yahoo does not have still get the exchange's previous close", right, collect.build, cfg, tmp)
        if not isinstance(O, str):
            heat = {h["name"]: h["change"] for h in O["heatmap"]}
            off = [n for n in names[80:100] if n in heat and abs(heat[n] - true[n]) > 0.01]
            run("  and each of their moves is right", [], lambda: off or ([] if any(n in heat for n in names[80:100]) else ["none checked"]))
            kept = json.loads((tmp / "closes.json").read_text())
            run("  and their closes are kept for the weekly review", True, lambda: abs(kept["2026-12-22"][names[12]] - prev[names[12]]) < 1e-9
                and names[25] not in kept["2026-12-23"] and set(truth.with_ours({}, tmp / "closes.json")[names[12]]) == {"2026-12-22", "2026-12-23"})
        tmp, last = world(at, yahoo=False)
        run("Yahoo not answering: our own stored closes are used", right, collect.build, cfg, tmp)
        tmp, last = world(at, y_close=49000.0)
        run("two sources disagree about the close: no video", "NotSettled", collect.build, cfg, tmp)
        tmp, last = world(at, same=True)
        run("a public holiday: no video", "NoNewSession", collect.build, cfg, tmp)
        tmp, last = world(at, gap=True)
        run("a missed day is filled in", lambda D: not isinstance(D, str) and D["egx30_history"][-2] ["date"] == "2026-12-22"
            and abs(D["indices"]["EGX30"]["change"] - (50000 / last - 1) * 100) < 1e-6, collect.build, cfg, tmp)
        # 27 Dec 2026: Yahoo's "previous close" was a day old and replaced our right one
        day_move = lambda D: not isinstance(D, str) and abs(D["indices"]["EGX30"]["change"] - (50000 / last - 1) * 100) < 1e-6 and abs(D["egx30_history"][-2]["close"] - last) < 1
        for label, kw, prev_y, dated, ours in (("Yahoo's previous close is a day old: ours stays", {}, 49300.0, {}, None),
                                               ("  also on a missed day, from Yahoo's dated prices", {"gap": True}, 49300.0, {"2026-12-22": "last"}, None),
                                               ("our own stored close is wrong: the two others correct it", {}, "last", {}, 49300.0)):
            tmp, last = world(at, **kw)
            val = lambda v: last if v == "last" else v
            truth.yahoo_index = lambda: {"date": "2026-12-23", "close": 50000.0, "prev": val(prev_y), "days": {k: val(v) for k, v in dated.items()}}
            if ours:
                h = json.loads((tmp / "history.json").read_text())
                h["EGX30"][-1]["close"] = ours
                (tmp / "history.json").write_text(json.dumps(h))
            run(label, day_move, collect.build, cfg, tmp)
        tmp, last = world(at)
        truth.yahoo_index = lambda: {"date": "2026-12-23", "close": 50000.0, "prev": 49300.0, "days": {"2026-12-22": 48000.0}}
        h = json.loads((tmp / "history.json").read_text())
        h["EGX30"][-1]["close"] = 47500.0
        (tmp / "history.json").write_text(json.dumps(h))
        run("no two sources agree on the last close: no video", "NotSettled", collect.build, cfg, tmp)
        sat = dt.datetime(2026, 12, 26, 9, 31, tzinfo=collect.CAIRO)
        tmp, last = world(sat, tv_close=49530.0, y_close=49530.0, week=True)
        W = run("a week that ended on Wednesday (Thursday was a holiday)", lambda D: not isinstance(D, str) and D["session_date"] == "2026-12-23"
                and len(D["week_days"]) == 4 and abs(D["indices"]["EGX30"]["Perf.W"] - (49530 / 47017 - 1) * 100) < 1e-6, collect.build_weekly, cfg, tmp)
        if not isinstance(W, str):
            check("made-up week", W)
        # 26 Dec 2026: Thursday's hand corrections were shown as the week's, and Yahoo had an old price for a big stock
        tmp, last = world(sat, tv_close=49530.0, y_close=49530.0, week=True)
        big = names[118]
        right_close = prev[big] * (1 + true[big] / 100)
        (tmp / "closes.json").write_text(json.dumps({"2026-12-17": {big: prev[big]}, "2026-12-23": {big: right_close}}))
        (tmp / "corrections").mkdir()
        (tmp / "corrections" / "2026-12-23.json").write_text(json.dumps({"breadth": {"up": 1, "down": 2, "flat": 3}, "stocks": {big: {"change": 77.0}}}))
        honest = truth.yahoo_closes(None)
        stuck = {**honest, big: {d: prev[big] / 10 for d in honest[big]}}
        old = {n for n in names[50:60] if n != split}        # no close anywhere: only the feed's old "1 week" move
        for n in old:
            stuck.pop(n)
        truth.yahoo_closes = lambda t, rng="5d": stuck
        run("a week keeps its own counts and moves, and a wrong Yahoo price is not used", lambda D: not isinstance(D, str)
            and D["breadth"]["up"] > 20 and D["breadth"]["down"] > 20 and sum(D["breadth"].values()) == len(names) - len(old)
            and [s for s in D["most_traded"] if s["name"] == big and abs(s["change"] - true[big]) < 0.01 and abs(s["close"] - right_close) < 1e-6]
            and not truth.shown_prices(D, tmp / "closes.json"), collect.build_weekly, cfg, tmp)
    finally:
        time.sleep = nap
        for m, v in saved.items():
            vars(m).update(v)


def clock_test():
    """clock.py against a made-up GitHub: what it starts, tries again, offers and tells Mr Samra"""
    import os
    os.environ.setdefault("GITHUB_REPOSITORY", "x/y")
    os.environ.setdefault("GITHUB_TOKEN", "x")
    import clock
    UTC = dt.timezone.utc
    t0 = dt.datetime(2026, 12, 24, 12, 22, tzinfo=UTC)

    def play(plan, minutes=400, native_ask=True, born=None):
        """plan: what each start or retry ends as: "ok", "none" (holiday) or (failed job, [notes])"""
        plan, runs, log, now = list(plan), [], [], [t0]
        clock.BORN[0] = born or t0

        def z(t):
            return t.strftime("%Y-%m-%dT%H:%M:%SZ")

        def begin(r):
            r.update(status="in_progress", conclusion=None, end=now[0] + dt.timedelta(minutes=25), out=plan.pop(0) if plan else "ok")

        def gh(method, path, **kw):
            class R:
                ok, status_code, text, body = True, 200, "", {}
                def json(self): return self.body
            r = R()
            for x in runs:
                if x["status"] != "completed" and now[0] >= x["end"]:
                    x.update(status="completed", updated_at=z(x["end"]), conclusion="failure" if isinstance(x["out"], tuple) else "success")
                    if x["out"] == "ok" and native_ask and x["wf"] != "publish.yml":
                        runs.insert(0, {"id": len(runs) + 1, "wf": "publish.yml", "status": "completed", "conclusion": "success", "out": "ok", "run_attempt": 1,
                                        "created_at": z(now[0]), "updated_at": z(now[0]), "display_title": f"EGX auto-post: workflow_run {x['id']}", "html_url": "u", "head_branch": "main"})
            if path.endswith("/dispatches"):
                wf = path.split("/")[-2]
                x = {"id": len(runs) + 1, "wf": wf, "run_attempt": 1, "created_at": z(now[0]), "updated_at": z(now[0]), "head_branch": "main",
                     "display_title": f"EGX auto-post: workflow_dispatch {kw['json']['inputs'].get('run_id')}", "html_url": f"https://run/{len(runs) + 1}"}
                if wf == "publish.yml":
                    x.update(status="completed", conclusion="success", out="ok")
                    log.append("ask")
                else:
                    begin(x)
                    log.append("start")
                runs.insert(0, x)
                r.status_code = 204
            elif path.endswith("/rerun-failed-jobs"):
                x = next(x for x in runs if x["id"] == int(path.split("/")[-2]))
                x["run_attempt"] += 1
                begin(x)
                log.append("retry")
                r.status_code = 201
            elif path.endswith("/runs"):
                r.body = {"workflow_runs": [x for x in runs if x["wf"] == path.split("/")[-2]]}
            elif "/annotations" in path:
                x = next(x for x in runs if x["id"] == int(path.split("/")[-2]))
                r.body = [{"title": a, "message": b} for a, b in (x["out"][1] if isinstance(x["out"], tuple) else [("EGX no video", "holiday")])]
            else:
                x = next(x for x in runs if x["id"] == int(path.split("/")[3]))
                if path.endswith("/jobs"):
                    r.body = {"jobs": [{"id": x["id"], "name": x["out"][0] if isinstance(x["out"], tuple) else "data", "conclusion": "failure" if isinstance(x["out"], tuple) else "success"}]}
                else:
                    r.body = {"artifacts": [{"name": "EGX_1"}] if x["out"] == "ok" else []}
            return r
        clock.gh, clock.tell = gh, lambda text: log.append("tell: " + " ".join(text.split()))
        mem = {}
        for k in range(minutes):
            now[0] = t0 + dt.timedelta(minutes=k)
            clock.tick(mem, now[0])
        return log
    err, no = [("EGX error", "server hung")], [("EGX check", "close is wrong")]
    for label, want, got in (
            ("a normal day", ["start"], play(["ok"])),
            ("GitHub forgets to ask", ["start", "ask"], play(["ok"], native_ask=False)),
            ("one video part breaks: only that part again", ["start", "retry"], play([("build (en, shorts)", err), "ok"])),
            ("the numbers were not ready: a new start", ["start", "start"], play([("data", err), "ok"])),
            ("breaks three times", ["start", "retry", "retry", "tell"], play([("voice (ar)", err)] * 3)),
            ("a check says no: told at once", ["start", "tell"], play([("data", no)])),
            ("the finished pack is wrong", ["start", "tell"], play([("pack", no)])),
            ("a holiday", ["start", "tell"], play(["none"]))):
        ok = [x.split(":")[0] for x in got] == want
        print("  ✓" if ok else "  ✗", label, "|", got[-1][:170] if ok and got[-1].startswith("tell") else "" if ok else got, flush=True)
        if not ok:
            fail("clock", f"{label}: {got}")


def audit_test():
    """audit.py against made-up apps: a perfect day says nothing is wrong, and every kind of mistake is named"""
    import tempfile
    import os
    os.environ.setdefault("GITHUB_REPOSITORY", "x/y")
    os.environ.setdefault("GITHUB_TOKEN", "x")
    import audit
    import clock
    import rules
    D = on(copy.deepcopy(BASE), "2026-12-27")
    e, day = D["indices"]["EGX30"], "2026-12-27"
    close = f"{e['close']:,.0f}"
    days_ = {"2026-12-24": e["close"] / (1 + e["change"] / 100), day: e["close"]}
    T = {"en": {"close": "The EGX30 moved today, and most stocks followed", "lesson": "Beginner lesson: the 52-week high and low",
                "money": "60-second money lesson: real return"},
         "ar": {"close": "السوق اتحرك النهارده والأسهم معاه", "lesson": "درس النهارده للمبتدئين: أعلى وأقل سعر", "money": "درس فلوس في 60 ثانية: العائد الحقيقي"}}

    def play(app=None, change=None, state=None, hand=None, can=None, cover=1.0, comments=1, index=None):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "shorts2").mkdir()
            (p / "data.json").write_text(json.dumps(D))
            metas = []
            for a, langs in rules.LANGS.items():
                for lg in langs:
                    for kind in ("close", "lesson", "money"):
                        text = T[lg][kind] + "\n\n" + (f"EGX30 {close}" if kind == "close" else "every trading day")
                        metas.append({"app": a, "name": f"{kind}_{lg}" if a == "youtube" else kind, "lang": lg, "file": "x.mp4", "cover": "x.jpg", "caption": text,
                                      **({"title": T[lg][kind] + " #Shorts"} if a == "youtube" else {}), **rules.for_post(a, kind, lg)})
            (p / "shorts2" / "posts.json").write_text(json.dumps(metas))
            for lg, t in (("en", f"EGX30 {close} | Daily Review"), ("ar", f"البورصة المصرية اليوم | {close}")):
                (p / f"youtube_{lg}.txt").write_text(f"TITLE:\n{t}\n\nDESCRIPTION:\nEGX30 {close}\n\nTAGS:\na,b\n\n", encoding="utf-8")
                (p / f"review_{lg.upper()}.mp4").write_text("x")
            up = {a: [] for a in audit.APPS}
            for w in audit.wanted(p):
                k = len(up[w["app"]])
                up[w["app"]].append({"id": f"{w['app']}{k}", "link": f"https://x/{w['app']}{k}", "title": w["title"], "text": w["text"], "cover": [],
                                     "at": audit.when("2026-12-27T14:00:00Z") + dt.timedelta(minutes=k)})
            if change:
                up[app] = change(up[app])
            oldest = audit.when("2026-12-20T14:00:00Z")
            first = {w["comment"] for w in audit.wanted(p) if w["comment"]}
            return audit.audit(day, p, state or {}, ["1"], hand or {}, index or days_, {}, seen={a: lambda a=a: (up[a], oldest) for a in up},
                               playlists={"en": {"youtube0", "youtube1"}, "ar": {"youtube0", "youtube1"}}, can=can or (lambda a: True),
                               cover=lambda f, u: cover, comments=lambda a, pid: sorted(first) * comments)

    def but(k, **kw):
        return lambda posts: [{**x, **kw} if i == k else x for i, x in enumerate(posts)]
    old = f"EGX30 {float(e['close']) + 900:,.0f}"
    noted = {"tiktok": {"close": "u", "lesson": "u", "money": "u"}, "instagram": {"close": "u"}}
    q = [{"run": "1", "platform": "tiktok", "name": f"tiktok_{k}", "tries": t, "slot": "19:00", **x}
         for k, t, x in (("close", 1, {"done": True, "result": "ok"}), ("lesson", 0, {}), ("money", 3, {}))]
    keyless = lambda a: a == "youtube"       # noqa: E731
    for label, r, want in (
            ("a perfect day", play(), []),
            ("one Short missing", play("tiktok", lambda x: x[1:]), ["TikTok, close: not up"]),
            ("nothing up on one app", play("facebook", lambda x: []), ["Facebook: none of the 3"]),
            ("posted twice", play("instagram", lambda x: x + [{**x[0], "id": "9", "link": "z", "at": x[-1]["at"]}]), ["Instagram, close: posted twice"]),
            ("yesterday's number in the text", play("youtube", but(1, text=old)), ["these numbers"]),
            ("Arabic video on TikTok", play("tiktok", lambda x: x + [{**x[0], "title": T["ar"]["money"], "text": T["ar"]["money"]}]), ["TikTok: a post in the wrong language"]),
            ("wrong order", play("tiktok", lambda x: [{**p, "at": x[-1 - i]["at"]} for i, p in enumerate(x)]), ["wrong order"]),
            ("not in the playlist", play("youtube", but(0, id="other")), ["not in the reviews playlist"]),
            ("private, AI label off", play("youtube", but(2, public=False, ai=False)), ["not public", "AI label"]),
            ("a random frame as the cover", play(cover=0.87), ["cover"] * 14),
            ("first comment twice", play(comments=2), ["there 2 times"] * 6),
            ("no first comment on YouTube", play("youtube", but(3, ai=True), comments=0), ["YouTube", *["Instagram"] * 3, *["Facebook"] * 3]),
            ("posted by hand, not in Buffer", play("tiktok", lambda x: [], hand=noted), []),
            ("posted without its location", play(state={"queue": [{**q[0], "result": "https://x (location not set, please add it in the app)"}]}), ["location not set"]),
            ("wrong EGX30", play(index={**days_, day: e["close"] * 1.004}), ["Numbers: the videos say EGX30", "Yahoo Finance's closes"]),
            ("no keys, noted by hand", play(can=keyless, hand=noted), ["Instagram: only 1 of 3"]),
            ("no keys, the posting queue", play(can=keyless, state={"queue": q}), ["TikTok, money tip: could not be posted"])):
        bad = r["bad"]
        ok = len(bad) == len(want) and all(any(w in b for b in bad) for w in want)
        print("  ✓" if ok else "  ✗", label)
        if not ok:
            fail("upload check", f"{label}: {bad}")
        if label == "no keys, noted by hand" and not any("Facebook" in u for u in r["unknown"]):
            fail("upload check", "an app it can't see is not mentioned")
        if label == "no keys, the posting queue" and not any("lesson" in u for u in r["waiting"]):
            fail("upload check", "a queued Short is not shown as still to come")
    keep = clock.runs, clock.notes, clock.failed_jobs
    run = {"status": "completed", "head_branch": "main", "created_at": f"{day}T12:22:00Z", "id": 1, "html_url": "u"}
    clock.notes, clock.failed_jobs = lambda j: [("EGX check", "not enough voice credits")], lambda i: []
    for label, rs, ds, want in (("the build failed", [{**run, "conclusion": "failure"}], days_, "not enough voice credits"), ("never started", [], days_, "never started"),
                                ("a holiday", [{**run, "conclusion": "success"}], {}, None)):
        clock.runs = lambda wf, t, rs=rs: rs
        bad, _ = audit.not_made(day, ds)
        ok = bad is None if want is None else want in (bad or "")
        print("  ✓" if ok else "  ✗", label)
        if not ok:
            fail("upload check", f"{label}: {bad}")
    clock.runs, clock.notes, clock.failed_jobs = keep


def pictures():
    """26 Dec 2026: the Saturday picture still said DAILY CLOSE and "Full daily review" over the week's move"""
    import tempfile

    import post
    from PIL import ImageDraw
    real = ImageDraw.ImageDraw.text
    for name, D in days():
        if D.get("mode") != "weekly" and name != "today":
            continue
        week, said = D.get("mode") == "weekly", []

        def text(self, xy, t, *a, **k):
            said.append(str(t))
            return real(self, xy, t, *a, **k)
        ImageDraw.ImageDraw.text = text
        try:
            with tempfile.TemporaryDirectory() as tmp:
                R = make.set_mode(D)[0](D)[1]
                post.daily_posts(D, R, Path(tmp))
                for lg in ("en", "ar"):   # the long review's cover: the week's move on Saturday, the day's otherwise
                    n = len(said)
                    make.thumbnail(D, R, Path(tmp) / "t.png", lg)
                    e = D["indices"]["EGX30"]
                    move = f"{abs(e['Perf.W'] if week else e['change']):.2f}%"
                    if not any(move in t for t in said[n:]) or (week and not any(
                            w in t for t in said[n:] for w in ("THIS WEEK", "الأسبوع ده"))):
                        fail(name, f"{lg} cover says {said[n:]}, the move is {move}")
                said += [f.read_text(encoding="utf-8") for f in Path(tmp).glob("*_caption.txt")]
        finally:
            ImageDraw.ImageDraw.text = real
        wrong = [t for t in said if week and any(w in t.lower() for w in ("daily", "today (", "today's", "النهارده"))]
        ok = said and not wrong
        print("  ✓" if ok else "  ✗", f"{name}: the pictures and captions speak about the {'week' if week else 'day'}")
        if not ok:
            fail(name, f"picture says {wrong[:3]}")


def next_review():
    """26 Dec 2026: after a Saturday the end slide must name the week and its move, never "yesterday" or the day's"""
    f = Path(__file__).resolve().parent.parent / "state" / "published.json"
    old = f.read_text()
    note = {"id": "x", "date": "2026-12-24", "close": 50760.76}
    cases = [("after a daily review", "2026-12-27", dict(note, chg=-0.09), "PREVIOUS REVIEW", "−0.09%"),
             ("after a weekly review", "2026-12-27", dict(note, chg=1.46, weekly=True), "THE WEEKLY REVIEW", "+1.46% on the week"),
             ("on the Saturday itself", "2026-12-24", dict(note, chg=-0.09), "MORE ON THE CHANNEL", "")]
    try:
        for label, day, last, kicker, move in cases:
            f.write_text(json.dumps(dict(json.loads(old), last_long={"en": last, "ar": last})))
            nx = make.next_slide({"session_date": day})
            ok = nx["kicker"] == kicker and move in nx["sub"]
            print("  ✓" if ok else "  ✗", f"end slide {label}: {nx['kicker']}, {nx['title']}")
            if not ok:
                fail("end slide", f"{label}: {nx}")
    finally:
        f.write_text(old)


def one_tap():
    """29 Dec 2026: one tap posts to every app by itself. Every app is played by a stand-in here: nothing is posted"""
    import contextlib
    import io
    import tempfile

    import platforms
    import publish
    import requests
    import rules
    seen, bad = [], {}

    class Reply:
        def __init__(self, j, code=200, headers=None):
            self.j, self.status_code, self.text, self.headers, self.ok = j, code, json.dumps(j), headers or {}, code < 400

        def json(self):
            return self.j

    def web(method, url, **k):
        data, q = k.get("data"), (k.get("json") or {})
        seen.append((method, url, data if isinstance(data, dict) else {}, q))
        if "telegram" in url:
            return Reply({"ok": True, "result": {}})
        if "oauth2.googleapis" in url:
            return Reply({"error": "invalid_grant"}, 400) if bad.get("youtube") else Reply({"access_token": "t"})
        if "upload/youtube/v3/videos" in url:
            return Reply({}, headers={"Location": "https://up.googleapis/x"})
        if "up.googleapis" in url:
            return Reply({"id": f"yt{len(seen)}"})
        if "googleapis" in url:
            return Reply({"items": [{"id": "c", "processingDetails": {}}], "id": "x"})
        if url.endswith("/me/accounts"):
            return Reply({"data": [{"id": "PAGE", "name": "EGX Stocks Today", "access_token": "pt", "instagram_business_account": {"id": "IG"}}]})
        if url.endswith("/PAGE/video_reels"):
            if data["upload_phase"] == "start":
                return Reply({"video_id": f"fb{len(seen)}", "upload_url": "https://rupload.facebook.com/x"})
            return Reply({"error": {"code": 100, "message": "bad place"}}, 400) if bad.get("place") and "place" in data else Reply({"success": True})
        if url.endswith("/IG/media"):
            return Reply({"id": "box", "uri": "https://rupload.facebook.com/y"})
        if url.endswith("/media_publish"):
            if bad.get("ig_silent"):
                bad["ig_up"] = True
                raise requests.ReadTimeout("no answer")
            return Reply({"id": f"ig{len(seen)}"})
        if url.endswith("/box"):
            return Reply({"status_code": "PUBLISHED" if bad.get("ig_up") else "FINISHED"})
        if url == platforms.BUFFER_UPLOAD:
            return Reply({"id": "as", "status": "ready"}, 201)
        if url == platforms.BUFFER:
            t = q["query"]
            return Reply({"data": {"account": {"organizations": [{"id": "o"}]}} if "organizations" in t else
                          {"channels": [{"id": "ch", "name": "egx", "service": "tiktok"}]} if "channels(" in t else
                          {"createPost": {"post": {"id": "bp", "status": "sending"}}} if "createPost" in t else
                          {"post": {"status": "sent", "externalLink": "https://tiktok/x"}}})
        return Reply({"success": True, "id": "x", "permalink": "https://ig/x"})

    keep = (requests.post, requests.get, requests.put, publish.time.sleep, publish.STATE, publish.dt.datetime, dict(os.environ))
    clock = [keep[5](2026, 12, 29, 14, 30, tzinfo=publish.CAIRO)]

    class Now(keep[5]):
        @classmethod
        def now(cls, tz=None):
            return clock[0]

    def sleep(sec):
        clock[0] += publish.dt.timedelta(seconds=sec)

    def play(label, want, **trouble):
        seen.clear()
        bad.clear()
        bad.update(trouble)
        platforms._META.clear()
        publish.STATE.write_text("{}")
        with contextlib.redirect_stdout(io.StringIO()):
            publish.post_all("1", pack)
            if trouble.get("youtube"):      # the key is renewed, then the second tap: only YouTube is left
                bad.clear()
                publish.post_all("1", pack)
        got = {"youtube": sum("upload/youtube/v3/videos" in u for _, u, _, _ in seen),
               "facebook": sum(d.get("upload_phase") == "finish" for _, _, d, _ in seen),
               "instagram": sum(u.endswith("/media_publish") for _, u, _, _ in seen),
               "tiktok": sum("createPost(" in q.get("query", "") for _, _, _, q in seen),
               "comments": sum(u.endswith("/comments") or "/commentThreads" in u for _, u, _, _ in seen)}
        ok = got == want and json.loads(publish.STATE.read_text())["1"].get("done")
        print("  ✓" if ok else "  ✗", label, "" if ok else f"{got}, wanted {want}")
        if not ok:
            fail("one tap", f"{label}: {got}, wanted {want}")

    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.environ.update({k: "x" for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "YT_CLIENT_ID", "YT_CLIENT_SECRET",
                                                "YT_REFRESH_TOKEN", "META_PAGE_TOKEN", "BUFFER_API_KEY")})
            for k in ("GITHUB_ACTIONS", "GITHUB_TOKEN", "META_PAGE_ID", "IG_USER_ID"):
                os.environ.pop(k, None)
            requests.post, requests.get, requests.put = (lambda u, _m=m, **k: web(_m, u, **k) for m in ("post", "get", "put"))
            publish.time.sleep, publish.dt.datetime = sleep, Now
            pack, publish.STATE = Path(tmp) / "pack", Path(tmp) / "state.json"
            (pack / "shorts2").mkdir(parents=True)
            for lang in ("en", "ar"):
                (pack / f"youtube_{lang}.txt").write_text(f"TITLE:\nReview {lang}\n\nDESCRIPTION:\ntext\n\nTAGS:\nEGX\n\n")
                (pack / f"review_{lang.upper()}.mp4").write_bytes(b"0" * 100)
                posts = []
                for app, langs in rules.LANGS.items():
                    for name in ("close", "lesson", "money") if lang in langs else ():
                        n = f"{name}_{lang}"
                        f = f"{app}_{n}"
                        (pack / "shorts2" / f"{f}.mp4").write_bytes(b"0" * 100)
                        (pack / "shorts2" / f"{f}_cover.jpg").write_bytes(b"0")
                        posts.append({"app": app, "name": n, "lang": lang, "secs": 58, "file": f"{f}.mp4", "cover": f"{f}_cover.jpg",
                                      "caption": f, "title": f})
                (pack / "shorts2" / f"posts_{lang}.json").write_text(json.dumps(posts))
            day = {"youtube": 8, "facebook": 3, "instagram": 3, "tiktok": 3, "comments": 12}
            play("a full day: every app, each video once, first comments under them", day)
            place = [d.get("place") or d.get("location_id") for _, u, d, _ in seen if d.get("upload_phase") == "finish" or u.endswith("/IG/media")]
            if set(place) != {platforms.CAIRO_PLACE}:
                fail("one tap", f"location missing on a post: {place}")
            play("the YouTube key is dead: the other apps still go out, a second tap posts only YouTube", day, youtube=True)
            play("Instagram doesn't answer after publishing: no second copy", dict(day, comments=9), ig_silent=True)
            play("Facebook doesn't take the location: the post still goes out", dict(day, facebook=6), place=True)
        finally:
            requests.post, requests.get, requests.put, publish.time.sleep, publish.STATE, publish.dt.datetime = keep[:6]
            os.environ.clear()
            os.environ.update(keep[6])
            platforms._META.clear()


def draw(out=None):
    """every scene of every Short, at its start, middle and end; returns how many pictures were drawn"""
    import tempfile
    from PIL import Image
    n, tmp = 0, Path(out or tempfile.mkdtemp())
    tmp.mkdir(parents=True, exist_ok=True)
    thumb = tmp / "thumb.png"
    Image.new("RGB", (1280, 720), (20, 20, 40)).save(thumb)
    for name, D in list(days()) + list(topics()):
        topic = name.split()[0] in ("lesson", "money", "explainer")
        for (app, short), (lang, sp) in guard.specs(D, thumb).items():
            kind = short.split("_")[0]
            if topic != (kind in ("lesson", "money", "explainer")) or (topic and kind != name.split()[0]):
                continue
            pics = []
            for k, sc in enumerate(sp["scenes"] + sp.get("extra", []) + sp.get("end", [])):
                for at in (0.1, 0.5, 0.95):
                    try:
                        C = look.Canvas(lang, "", Image.new("RGB", (styles.W, styles.H), (14, 14, 30)))
                        sc[1](C, 6 * at, 6.0)
                        n += 1
                    except Exception as e:
                        import traceback
                        traceback.print_exc()
                        fail(f"draw {name} {app} {short} scene {k}", repr(e))
                        break
                else:
                    pics.append(C.ov.convert("RGB").resize((270, 480)))
            if out and pics:
                sheet = Image.new("RGB", (270 * len(pics), 480))
                for k, im in enumerate(pics):
                    sheet.paste(im, (270 * k, 0))
                sheet.save(tmp / f"{name.replace(' ', '_').replace(',', '').replace('%', '')}__{app}_{short}.jpg", quality=80)
    print(f"{n} pictures drawn")


def gates():
    """every pack passes the final check before it can be offered on Telegram, with no way around it"""
    for wf in ("daily.yml", "morning.yml"):
        s = (ROOT / ".github" / "workflows" / wf).read_text()
        at, up = s.find("guard.py pack out"), s.find("EGX_$")
        step = s[s.rfind("- name:", 0, at):at]
        ok = 0 < at < up and (wf != "daily.yml" or "if:" not in step)
        print("  ✓" if ok else "  ✗", wf, "checks the finished videos before offering them")
        if not ok:
            fail("gates", f"{wf}: the final check can be skipped")
    # 25 Dec 2026: the check wanted a 2-minute Friday explainer while every Short is made about 58 seconds long
    lo, hi = guard.SHORT_SECS
    ok = lo < styles.TARGET - 2.5 and styles.LIMIT <= hi
    print("  ✓" if ok else "  ✗", "the length made is the length the final check accepts")
    if not ok:
        fail("gates", f"Shorts are made {styles.TARGET}-{styles.LIMIT} s long but the check wants {lo}-{hi}")
    import re
    old = [f.name for f in (ROOT / "v2").glob("*.py") if f.name not in ("selftest.py", "platforms.py", "weekly.py")
           and re.search(r"(?i)\b2[- ]minute|two minutes|دقيقتين", f.read_text(encoding="utf-8"))]
    print("  ✗" if old else "  ✓", "no video or caption promises two minutes")
    if old:
        fail("gates", f"still promises two minutes: {old}")


def voices():
    """1 Jan 2027: credits bought on top of the plan count, and the Google voices work but stay off until picked.
    Every web call here is a stand-in: nothing is voiced or paid for."""
    import base64
    import os
    import tempfile
    from types import SimpleNamespace as NS
    import requests
    import gemini_voice
    import speak
    def ok(yes, what):
        print("  ✓" if yes else "  ✗", what)
        if not yes:
            fail("voices", what)
    D = next(days())[1]
    real, env = (requests.get, requests.post, make.gemini_cfg), dict(os.environ)
    sent = []

    def plan(left, status):
        requests.get = lambda *a, **k: NS(json=lambda: {"character_limit": 131000, "character_count": 131000 - left})
        requests.post = lambda u, **k: sent.append(k["json"]) or NS(status_code=status)
        sent.clear()
        return guard.credits(D)
    try:
        os.environ["ELEVENLABS_API_KEY"] = "test"
        ok(plan(100000, 500) == [] and not sent, "enough credits on the plan: goes on, no extra request")
        ok(bool(plan(84, 401)), "plan empty and nothing bought: stops")
        ok(plan(84, 200) == [] and len(sent[0]["text"]) * 0.3 > 84, "plan empty but credits bought: goes on")
        ok(bool(plan(2000, 200)) and not sent, "plan half used: no paid test, still stops")
        ok(guard.rate("eleven_v4_turbo") == guard.rate("eleven_v4") / 2, "v4 Turbo counts as half of v4")
        ok(all(make.engine(x) == "elevenlabs" for x in ("en", "ar")), "Mark and Mawardy are the voices in use")
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            make.run([make.ff(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=200:r=24000:d=1.5", "-af",
                      "adelay=300,apad=pad_dur=0.5", str(t / "s.wav")])
            wav = base64.b64encode((t / "s.wav").read_bytes()).decode()
            reply = {"steps": [{"type": "model_output", "content": [{"type": "audio", "data": wav}]}]}
            requests.post = lambda u, **k: sent.append(k["json"]) or NS(status_code=200, json=lambda: reply, text="")
            make.gemini_cfg = lambda lang: ("gemini-3.8-flash-tts", "Charon", "warm")
            os.environ["GEMINI_API_KEY"] = "test"
            sent.clear()
            gemini_voice.many([("The EGX30 rose today", "en", t / "a.mp3")])
            w = json.loads((t / "a.json").read_text())
            c = sent[0]["input"][0]["content"][0]
            ok([x[2] for x in w] == speak.for_voice("The EGX30 rose today", "en").split() and w[0][0] > 0.2
               and w[-1][0] + w[-1][1] < 2.0 and all(a[0] < b[0] for a, b in zip(w, w[1:])),
               "a Google line gets word times inside the spoken part")
            ok(c["text"] == speak.for_voice("The EGX30 rose today", "en") and "warm" not in c["text"],
               "the style is sent apart from the words")
    finally:
        requests.get, requests.post, make.gemini_cfg = real
        os.environ.clear()
        os.environ.update(env)


if __name__ == "__main__":
    print("== the voices")
    voices()
    print("== the week")
    for name, D in days():
        print("·", name, "ok" if check(name, D) else "FAILED", flush=True)
    print("== every topic")
    n = sum(check(name, D) for name, D in topics())
    print(n, "topics ok")
    print("== the numbers")
    numbers()
    print("== the final check")
    gates()
    print("== the pictures")
    pictures()
    print("== the end slide")
    next_review()
    print("== the upload check")
    audit_test()
    print("== the clock")
    clock_test()
    print("== one tap")
    one_tap()
    print("== broken on purpose")
    broken()
    if "--draw" in sys.argv:
        draw(sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None)
    if FAILS:
        print(f"\n{len(FAILS)} problem(s)")
        sys.exit(1)
    print("\nAll good.")
