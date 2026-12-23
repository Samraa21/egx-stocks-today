"""The market-open Short (Mr Samra, 21 Dec 2026): how the EGX started, made every trading day around 10:40 Cairo.

  python v2/opening.py OUT_DIR [--force] [--lang en|ar] [--silent] [--data DATA_JSON]

Fetches the live EGX numbers (TradingView, the same feed as the daily review), writes OUT_DIR/data.json with
"phase": "open", then makes the open Shorts with shorts2.py (YouTube EN + AR, TikTok EN, Instagram EN, Facebook AR)
into OUT_DIR/shorts2 with posts_<lang>.json, so the same one-tap publisher posts them.
Skips (exit 0, no data.json) on Fridays, Saturdays, holidays (prices unchanged since the last close) and when
today's open Short already exists (state/last_open.json).
"""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "v2"))
import collect  # noqa: E402
import script  # noqa: E402

STATE = ROOT / "state" / "last_open.json"


def fetch(force=False):
    now = collect.now_cairo()
    if now.weekday() in (4, 5) and not force:
        print(f"[open] {now:%A}: no EGX session.")
        return None
    today = now.strftime("%Y-%m-%d")
    if STATE.exists() and not force and json.loads(STATE.read_text()).get("date") == today:
        print("[open] today's open Short was already made (backup run).")
        return None
    if not force and (now.hour < 10 or (now.hour, now.minute) >= (14, 0)):
        print(f"[open] {now:%H:%M} Cairo is outside the open window (10:00-14:00).")
        return None
    cfg = json.loads((ROOT / "config.json").read_text())
    idx = collect.indices()
    if "EGX30" not in idx:
        raise RuntimeError("EGX30 missing from TradingView. No video with missing data.")
    st = collect.stocks("en")
    ar = {r["symbol"]: r.get("description") for r in (collect._safe(collect.stocks, "ar") or [])}
    for s in st:
        s["name_ar"] = script.ar_name(s["name"], ar.get(s["symbol"]) or s.get("description"))
    snap = ROOT / "state" / "last_snapshot.json"
    fp = [idx["EGX30"]["close"]] + [s["close"] for s in st[:15]]
    if snap.exists() and not force and json.loads(snap.read_text()).get("fingerprint") == fp:
        print("[open] prices unchanged since the last close: no session today (holiday).")
        return None
    traded = [s for s in st if s.get("change") is not None and s.get("close") and abs(s["change"]) <= 20]
    # early in the session less money has traded: a lower bar than the close's EGP 1M, still no tiny trades
    min_v = cfg["min_value_traded_egp"] / 4
    liquid = [s for s in traded if (s.get("Value.Traded") or 0) >= min_v]
    gainers = sorted([s for s in liquid if s["change"] > 0], key=lambda s: -s["change"])[:5]
    losers = sorted([s for s in liquid if s["change"] < 0], key=lambda s: s["change"])[:5]
    most = sorted(traded, key=lambda s: -(s.get("Value.Traded") or 0))[:5]
    if not most:
        raise RuntimeError("No traded stocks yet. No video with missing data.")
    hist = json.loads((ROOT / "state" / "history.json").read_text()).get("EGX30", []) if (ROOT / "state" / "history.json").exists() else []
    hist = [h for h in hist if h["date"] != today][-29:] + [{"date": today, "close": idx["EGX30"]["close"]}]
    D = {"phase": "open", "session_date": today, "open_time": now.strftime("%-I:%M"),
         "fetched_at": now.strftime("%Y-%m-%d %H:%M Cairo"),
         "sources": {"market": "TradingView EGX scanner (live, may be delayed)"},
         "indices": idx, "breadth": {"up": sum(s["change"] > 0 for s in traded), "down": sum(s["change"] < 0 for s in traded),
                                     "flat": sum(s["change"] == 0 for s in traded)},
         "gainers": gainers, "losers": losers, "most_traded": most, "egx30_history": hist,
         "min_value_traded": min_v}
    return D


def explainer_data(force=False):
    """Friday's 2-minute money explainer (21 Dec 2026): a topic from money.EXPLAINERS, on the latest close's data file
    (the Short's header shows today's date; no market numbers are spoken)"""
    import money
    now = collect.now_cairo()
    if now.weekday() != 4 and not force:
        print(f"[explainer] {now:%A}: the explainer is made on Fridays.")
        return None
    today = now.strftime("%Y-%m-%d")
    f = ROOT / "state" / "last_explainer.json"
    if f.exists() and not force and json.loads(f.read_text()).get("date") == today:
        print("[explainer] today's explainer was already made (backup run).")
        return None
    D = json.loads((ROOT / "state" / "last_data.json").read_text())
    D.update({"phase": "explainer", "explainer": money.pick_explainer(ROOT / "state"), "session_date": today})
    f.write_text(json.dumps({"date": today, "topic": D["explainer"]}))
    return D


def main():
    a = sys.argv[1:]
    out = Path(a[0]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if "--explainer" in a:
        D = explainer_data("--force" in a)
        if D is None:
            return
    elif "--data" in a:
        D = json.loads(Path(a[a.index("--data") + 1]).read_text())
        D["phase"] = "open"
        D.setdefault("open_time", "10:40")
    else:
        D = fetch("--force" in a)
        if D is None:
            return
    (out / "data.json").write_text(json.dumps(D, ensure_ascii=False, indent=1), encoding="utf-8")
    if D.get("phase") == "open":
        print(f"[open] EGX30 {D['indices']['EGX30']['close']:,.0f} ({D['indices']['EGX30']['change']:+.2f}%) at {D['open_time']} Cairo, "
              f"{D['breadth']['up']} up / {D['breadth']['down']} down", flush=True)
    import guard
    guard.stop(guard.words(D) + guard.credits(D))
    langs = [a[a.index("--lang") + 1]] if "--lang" in a else ["en", "ar"]
    for lang in langs:
        cmd = [sys.executable, "-u", str(ROOT / "v2" / "shorts2.py"), str(out / "data.json"), str(out), str(out / "shorts2"),
               "--lang", lang] + (["--silent"] if "--silent" in a else [])
        subprocess.run(cmd, check=True)
    if D.get("phase") == "open" and "--data" not in a:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({"date": D["session_date"]}))   # only once the Shorts exist, so a backup can retry


if __name__ == "__main__":
    import guard
    guard.run(main)
