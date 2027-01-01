"""The checks every video must pass (Mr Samra, 23 Dec 2026: "fix it once"). Two moments:

  words(D, scenes)   before anything is voiced: what every video of the day will say, in both languages
  pack(folder)       after everything is made, before Telegram offers it: the files, covers, lengths, captions

  python v2/guard.py pack FOLDER

A problem stops the day: nothing wrong is voiced (no credits spent) or offered for posting. The reason is printed as a
GitHub "error" line; clock.py reads it and sends it to Mr Samra on Telegram.
"""
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules  # noqa: E402

CREDITS = Path(__file__).resolve().parent.parent / "state" / "credits.json"
BROKEN = re.compile(r"\{[A-Za-z_]*\}|\bNone\b|\bnan\b|\binf\b|⟦|⟧|undefined", re.I)
AR_LETTER = re.compile(r"[\u0621-\u064a]")
FOLLOW = {"en": re.compile(r"\b(follow|subscribe)\b", re.I), "ar": re.compile("تابع|اشترك")}
WRONG_DAY = re.compile(r"\btomorrow\b|بكره|بكرة", re.I)      # the next session can be a holiday or after the weekend


def stop(bad):
    if bad:
        for b in bad[:12]:
            print(f"::error title=EGX check::{b}", flush=True)
        raise SystemExit(f"CHECK FAILED, nothing was voiced or offered: {len(bad)} problem(s)")
    print("[guard] all checks passed", flush=True)


def run(main):
    """run a stage; if it breaks, leave the reason where clock.py can read it. "EGX check": trying again won't help;
    "EGX error": the clock tries again."""
    try:
        main()
    except SystemExit as e:
        if isinstance(e.code, str) and not e.code.startswith("CHECK FAILED"):
            print("::error title=EGX check::" + " ".join(e.code.split())[:400], flush=True)
        raise
    except Exception as e:
        kind = "check" if isinstance(e, RuntimeError) and "FAILED" in str(e) else "error"
        print(f"::error title=EGX {kind}::{type(e).__name__}: " + " ".join(str(e).split())[:400], flush=True)
        raise


def balance(j, day=None, f=None):
    """credits left on the plan, and credits that can be used after it. ElevenLabs' answer (its API has no field for it)
    does not show credits bought on top of the plan, so those are noted in state/credits.json: {"bought": N, "used": {date: n}}.
    Until 1 Jan 2027 only the plan was counted, so a day would have been refused right after a top-up."""
    left = max(0, j["character_limit"] - j["character_count"])
    more = j.get("max_credit_limit_extension") or 0            # usage-based billing, where a plan still has it
    more = 10 ** 9 if more == "unlimited" else max(0, int(more) + min(0, j["character_limit"] - j["character_count"]))
    f = f or CREDITS
    c = json.loads(f.read_text()) if f.exists() else {}
    spent = sum(n for d, n in (c.get("used") or {}).items() if d != day)      # a second try of the same day is not counted twice
    return left, more + max(0, (c.get("bought") or 0) - spent)


def note_used(day, n, f=None):
    """bought credits this day takes (the largest need of the day's tries)"""
    f = f or CREDITS
    c = json.loads(f.read_text()) if f.exists() else {}
    if n > 0 and c.get("bought"):
        u = c.setdefault("used", {})
        u[day] = max(u.get(day, 0), n)
        f.write_text(json.dumps(c, indent=1))


def credits(D, scenes=None):
    """enough ElevenLabs characters for the whole day, before the first one is spent (needs the key; else skipped)"""
    import os
    import requests
    import script
    import speak
    lines = {(lang, t) for lang, _, main, end in shorts(D).values() for t in main + end}
    lines |= {(lg, script.cut(s[lg], "e")) for s in scenes or [] for lg in ("en", "ar")}
    need = sum(len(speak.for_voice(t, lg)) for lg, t in lines)
    cfg = json.loads((Path(__file__).resolve().parent.parent / "config.json").read_text())
    if any(k in str(cfg.get("elevenlabs_model")) for k in ("flash", "turbo")):
        need //= 2                      # these models cost half a character each
    elif "v4" in str(cfg.get("elevenlabs_model")):
        need = int(need * 0.6)          # the balance falls by 0.48 to 0.53 per character (24 and 26 Dec 2026), plus a margin
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        print(f"[guard] these videos need about {need:,} ElevenLabs characters (no key here, balance not read)", flush=True)
        return []
    day = D.get("review_date") or D["session_date"]
    try:
        j = requests.get("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": key}, timeout=30).json()
        left, more = balance(j, day)
    except Exception:
        print("[guard] could not read the ElevenLabs balance", flush=True)
        return []
    print(f"[guard] today's videos need about {need:,} ElevenLabs characters; {left:,} left on the plan, {more:,} more", flush=True)
    if left + more < need:
        return [f"ElevenLabs has {left + more:,} characters left and today's videos need about {need:,}"]
    note_used(day, need - left)
    return []


def say(lines, lang, where):
    """problems in what the voice will read"""
    import script
    import speak
    out = []
    for t in lines:
        if BROKEN.search(t):
            out.append(f"{where}: unfinished text: {t[:90]}")
        v = speak.for_voice(t, lang)
        if not v.strip():
            out.append(f"{where}: an empty line")
        if lang == "ar":
            if speak.AR_RISK.search(v):
                out.append(f"{where}: something Mawardy can't say: {v[:90]}")
            if t.strip() and len(AR_LETTER.findall(v)) < 0.6 * len(re.sub(r"[\W\d_]", "", v)):
                out.append(f"{where}: not Arabic: {t[:90]}")
        elif AR_LETTER.search(v):
            out.append(f"{where}: Arabic letters in the English voice: {v[:90]}")
    out += [f"{where}: banned words {b[0]!r}: {b[1][:80]}" for b in script.banned_hits(lines)]
    return out


def specs(D, thumb=Path("thumb.png")):
    """{(app, name): (lang, spec)} for all of the day's Shorts, exactly as they will be made"""
    import shorts2
    import styles
    import teach
    F, out = shorts2.facts(D), {}
    for (app, name), (lang, scenes) in shorts2.scripts(F).items():
        kind = name.split("_")[0]
        if kind in ("close", "open"):
            sp = styles.spec_for(D, lang, app, kind)
        elif kind in styles.WEEK_STYLES:
            sp = styles.spec_for(D, lang, app, "week", styles.WEEK_STYLES[kind])
        else:
            if kind == "money" and app != "youtube":
                scenes = [s for s in scenes if s[0] != "lead"]
            sp = teach.spec(app, name, lang, scenes, D, F, thumb)
        out[(app, name)] = (lang, sp)
    return out


def shorts(D):
    """{(app, name): (lang, [every line it can say], main lines, ending)}"""
    import make
    out = {}
    for k, (lang, sp) in specs(D).items():
        main = [make.clean(s[0]) for s in sp["scenes"]]
        end = [make.clean(s[0]) for s in sp.get("end", [])]
        out[k] = (lang, main + [make.clean(s[0]) for s in sp.get("extra", [])] + end, main, end)
    return out


def expected(D):
    """which Shorts the day must have"""
    if D.get("phase") == "explainer":
        kinds = ["explainer"]
    elif D.get("mode") == "weekly":
        kinds = ["week1", "week2", "week3"]
    else:
        kinds = ["close", "lesson", "money"]
    return {(app, f"{k}_{lg}" if app == "youtube" else k): lg for app, lgs in rules.LANGS.items() for lg in lgs for k in kinds}


def market_numbers(D):
    """every way today's real numbers can be written, so a Short can't say a number that isn't in the day's data"""
    ok = {"30", "10,000", "60", "52", "100", "70"} | {str(i) for i in range(0, 32)}

    def add(x):
        for v in (x, x / 1e6, x / 1e9):
            for d in (0, 1, 2):
                ok.add(f"{abs(v):,.{d}f}")
                ok.add(f"{abs(v):.{d}f}")

    def walk(o):
        if isinstance(o, bool):
            return
        if isinstance(o, (int, float)):
            add(o)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk({k: v for k, v in D.items() if k not in ("news_en", "news_ar", "movers_news")})
    e, b = D["indices"]["EGX30"], D["breadth"]
    add(b["up"] + b["down"] + b.get("flat", 0))
    hi, lo = e.get("price_52_week_high"), e.get("price_52_week_low")
    if hi and lo and hi > lo:
        add((hi - e["close"]) / hi * 100)
        add(max(0, min(1, (e["close"] - lo) / (hi - lo))) * 100)
    h = [r["close"] for r in D.get("egx30_history") or []][-30:]
    if h:
        add((h[-1] / h[0] - 1) * 100)
        ok.add(str(len(h)))
        for a, c in zip(h, h[1:]):
            add((c / a - 1) * 100)
    for k in ("Perf.YTD", "Perf.1M"):
        if e.get(k) is not None:
            v = 10000 * (1 + e[k] / 100)
            add(round(v, -1)), add(round(abs(10000 - v), -1))
    w = e.get("Perf.W")
    if w is not None:
        add(e["close"] - e["close"] / (1 + w / 100))
    for s in (D.get("gainers") or [])[:1]:
        ok.add(str(int(s["change"])))
    return ok


def words(D, scenes=None):
    out = []
    d = dt.date.fromisoformat(D["session_date"])
    # the long review
    if scenes is not None:
        import make
        for lang in ("en", "ar"):
            lines = [make.clean(s[lang]) for s in scenes]
            out += say(lines, lang, f"{lang.upper()} review")
            close = f"{D['indices']['EGX30']['close']:,.0f}"
            if close not in lines[0]:
                out.append(f"{lang.upper()} review: the opening doesn't give the close ({close})")
        kinds = [s["kind"] for s in scenes]
        for must in ("hook", "market", "outro") + (() if D.get("mode") == "weekly" else ("lesson",)):
            if must not in kinds:
                out.append(f"review: the {must} part is missing")
        import make as m
        for lang in ("en", "ar"):
            secs = m.est_secs(scenes, lang)
            if D.get("mode") == "weekly" and secs < 270:
                out.append(f"{lang.upper()} weekly review would be only {secs:.0f} seconds")
    # the Shorts
    want, have = expected(D), shorts(D)
    for key, lang in want.items():
        if key not in have or have[key][0] != lang:
            out.append(f"{key[0]} {key[1]} ({lang}) is missing")
    ok = market_numbers(D) if D.get("phase") != "explainer" else set()
    e, b = D["indices"]["EGX30"], D["breadth"]
    for (app, name), (lang, lines, main, end) in have.items():
        where, kind = f"{app} {name}", name.split("_")[0]
        if (app, name) not in want:
            out.append(f"{where}: should not exist on this day")
        out += say(lines, lang, where)
        if not end or not FOLLOW[lang].search(" ".join(end)):
            out.append(f"{where}: the ending gives no reason to follow")
        out += [f"{where}: names a day that may have no session: {t[:80]}" for t in lines if WRONG_DAY.search(t)]
        if kind in ("close", "week1", "week2", "week3"):
            for t in lines:
                for n in re.findall(r"(?<![A-Za-z\d.,])\d[\d,]*(?:\.\d+)?", t):
                    if n.rstrip(",") not in ok:
                        out.append(f"{where}: {n} is not in today's numbers: {t[:90]}")
        if kind == "close":                 # the close always comes first, whatever the day's style
            first = " ".join(main[:3])
            up = e["change"] >= 0
            words_ = ((("up", "rose") if up else ("down", "fell")) if lang == "en" else (("طالع", "طلع", "بزيادة") if up else ("نازل", "نزل", "بتراجع")))
            if f"{e['close']:,.0f}" not in first or not any(w in first for w in words_):
                out.append(f"{where}: doesn't open with today's close")
            if str(b["up"]) not in first or str(b["down"]) not in first:
                out.append(f"{where}: doesn't say how many stocks rose and fell")
    if len({tuple(have[k][2]) for k in have if k[0] == "youtube"}) < len([k for k in have if k[0] == "youtube"]):
        out.append("two YouTube Shorts say the same thing")
    if D.get("phase") != "explainer" and d.weekday() in (4, 5):
        out.append(f"{d} is not a trading day")
    return out


# ---------------------------------------------------------------- the finished files
def probe(f):
    """(seconds, width, height, has sound, loudest dB)"""
    import make
    t = subprocess.run([make.ff(), "-hide_banner", "-i", str(f), "-vn", "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", t)
    secs = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0
    s = re.search(r"Video:.*?(\d{3,4})x(\d{3,4})", t)
    v = re.search(r"mean_volume: (-?[\d.]+) dB", t)
    return secs, int(s[1]) if s else 0, int(s[2]) if s else 0, "Audio:" in t, float(v[1]) if v else -99.0


SHORT_SECS = (45, rules.MAX_SECS - 0.2)     # every Short, the Friday explainer too, is just under a minute


def pack(folder):
    from PIL import Image
    p, out = Path(folder), []
    D = json.loads((p / "data.json").read_text(encoding="utf-8"))
    metas = {}
    for f in (p / "shorts2").glob("posts*.json"):
        for m in json.loads(f.read_text(encoding="utf-8")):
            metas[(m["app"], m["name"])] = m
    lo, hi = SHORT_SECS
    close = f"{D['indices']['EGX30']['close']:,.0f}"
    for key, lang in expected(D).items():
        m, where = metas.get(key), " ".join(key)
        if not m:
            out.append(f"{where} was not made")
            continue
        v, c = p / "shorts2" / m["file"], p / "shorts2" / m["cover"]
        if not v.exists():
            out.append(f"{where}: no video file")
            continue
        secs, w, h, sound, vol = probe(v)
        if not lo <= secs <= hi:
            out.append(f"{where}: {secs:.1f} seconds long")
        if (w, h) != (1080, 1920):
            out.append(f"{where}: wrong size {w}x{h}")
        if not sound or vol < -45:
            out.append(f"{where}: no sound")
        if not c.exists() or Image.open(c).size != (1080, 1920):
            out.append(f"{where}: no designed cover")
        cap = m["caption"]
        if BROKEN.search(cap) or (lang == "ar") != bool(AR_LETTER.search(cap.split("\n")[0] if key[0] != "youtube" else m.get("title", ""))):
            out.append(f"{where}: the caption is wrong: {cap[:60]}")
        if key[1].split("_")[0] in ("close", "week1", "week2", "week3") and close not in cap:
            out.append(f"{where}: the caption doesn't give the close")
        if not m.get("ai_label"):
            out.append(f"{where}: the AI label is off")
        if key[0] != "youtube" and (m.get("location") != rules.LOCATION or not m.get("first_comment")):
            out.append(f"{where}: location or first comment missing")
        if key[0] == "youtube" and not (m.get("title", "").endswith("#Shorts") and len(m["title"]) <= 100):
            out.append(f"{where}: YouTube title is wrong: {m.get('title')}")
    titles = [m["title"] for m in metas.values() if m.get("title")]
    if len(set(titles)) < len(titles):
        out.append("two YouTube Shorts have the same title")
    if D.get("phase") != "explainer":
        lo, hi = (270, 720) if D.get("mode") == "weekly" else (235, 316)
        for lg in ("EN", "AR"):
            v = p / f"review_{lg}.mp4"
            if not v.exists():
                out.append(f"{lg} review was not made")
                continue
            secs, w, h, sound, vol = probe(v)
            if not lo <= secs <= hi:
                out.append(f"{lg} review: {secs / 60:.1f} minutes long")
            if (w, h) != (1920, 1080) or not sound or vol < -45:
                out.append(f"{lg} review: picture or sound is wrong ({w}x{h}, {vol} dB)")
            txt = p / f"youtube_{lg.lower()}.txt"
            t = txt.read_text(encoding="utf-8") if txt.exists() else ""
            if close not in t or BROKEN.search(t):
                out.append(f"{lg} review: the YouTube text is missing or wrong")
            if not (p / f"thumbnail_{lg}.png").exists() or not (p / f"review_{lg}.srt").exists():
                out.append(f"{lg} review: thumbnail or subtitles missing")
    return out


if __name__ == "__main__":
    stop(pack(sys.argv[2]))
