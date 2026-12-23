"""The Shorts' five styles (Mr Samra, 21 Dec 2026): every open and close Short is one of them, by weekday.

  twist   kinetic numbers: the EGX30 against what most stocks did, a dot for every stock, where the money went
  top5    leaderboard countdown, #5 to #1, bars racing, the biggest drop
  chart   chart story: the last sessions, the 52-week range, a gauge needle, the year so far
  money   "what happened to EGP 10,000": counters, a cash stack, bars
  quiz    guess the top stock: A, B or C, a 3-2-1 countdown, the reveal

The Saturday weekly review's own Shorts (phase "week") are three of the same styles, told about the week: twist,
top5 and chart (WEEK_STYLES).

Close Short by weekday: Sunday twist, Monday top5, Tuesday chart, Wednesday money, Thursday quiz. The open Short
is two styles on (Sunday chart, Monday money, Tuesday quiz, Wednesday twist, Thursday top5). A style that lacks
the data it needs (e.g. fewer than 3 gainers early in the session) hands over to the next one.

Each Short is made for its app: same style and numbers, the app's language (TikTok and Instagram English,
Facebook Arabic, YouTube both) and the app's own ending. Real numbers from the day's data file only. Every frame
is drawn (motion.py: living background, story-style progress bar, light sweep between scenes), with a soft beat,
sound effects and word-by-word captions, all inside the apps' safe area and the 3:4 profile-grid crop.

  python v2/styles.py DATA_JSON OUT_DIR [--silent] [--lang en|ar] [style ...]   (test: every style for every app)
"""

import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anim  # noqa: E402
import look  # noqa: E402
import make  # noqa: E402
import motion  # noqa: E402
import script  # noqa: E402
from intro import A  # noqa: E402

W, H, FPS = 1080, 1920, 30
SR = 48000
UP, DOWN, GOLD, WHITE, MUTED, FLAT = anim.UP, anim.DOWN, anim.ACC, anim.WHITE, anim.MUTED, motion.FLAT
INK = look.INK
ease, back, clamp = motion.ease, motion.back, motion.clamp
fmt = look.fmt


# ---------------------------------------------------------------- sound: effects and a soft beat, made here
def _env(n, a=0.005, r=None):
    t = np.arange(n) / SR
    e = np.minimum(1, t / a)
    if r:
        e *= np.exp(-t / r)
    return e


def sfx(name):
    rnd = np.random.default_rng(len(name))
    if name == "whoosh":
        n = int(SR * 0.45)
        x = rnd.standard_normal(n)
        k = np.linspace(0, 1, n)
        lp = np.convolve(x, np.ones(24) / 24, "same")
        return (lp * np.sin(np.pi * k) ** 2 * 0.9).astype(np.float32)
    if name == "pop":
        n = int(SR * 0.12)
        t = np.arange(n) / SR
        f = 900 * np.exp(-t * 18) + 380
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.002, 0.035) * 0.7).astype(np.float32)
    if name == "tick":
        n = int(SR * 0.03)
        return (rnd.standard_normal(n) * _env(n, 0.0005, 0.004) * 0.45).astype(np.float32)
    if name == "hit":
        n = int(SR * 0.6)
        t = np.arange(n) / SR
        body = np.sin(2 * np.pi * (55 + 90 * np.exp(-t * 25)) * t) * _env(n, 0.002, 0.18)
        return ((body + rnd.standard_normal(n) * _env(n, 0.001, 0.03) * 0.5) * 0.9).astype(np.float32)
    if name == "ding":
        n = int(SR * 1.2)
        t = np.arange(n) / SR
        x = sum(np.sin(2 * np.pi * f * t) * g for f, g in ((1318.5, 0.5), (1975.5, 0.3), (2637, 0.15)))
        return (x * _env(n, 0.003, 0.35) * 0.55).astype(np.float32)
    if name == "riser":
        n = int(SR * 1.0)
        t = np.arange(n) / SR
        f = 200 + 900 * (t / t[-1]) ** 2
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25 + rnd.standard_normal(n) * 0.15
        return (x * (t / t[-1]) ** 2 * 0.6).astype(np.float32)
    if name == "buzz":
        n = int(SR * 0.35)
        t = np.arange(n) / SR
        return (np.sign(np.sin(2 * np.pi * 110 * t)) * _env(n, 0.003, 0.12) * 0.25).astype(np.float32)
    raise KeyError(name)


def beat(secs, bpm=104, mood=1):
    """a quiet beat with a warm chord pad: kick, offbeat hat, soft bass"""
    n = int(secs * SR)
    out = np.zeros(n, np.float32)
    spb = 60 / bpm
    kick_n = int(SR * 0.3)
    tk = np.arange(kick_n) / SR
    kick = np.sin(2 * np.pi * (48 + 70 * np.exp(-tk * 30)) * tk) * np.exp(-tk * 9)
    hat_n = int(SR * 0.05)
    hat = np.random.default_rng(3).standard_normal(hat_n) * np.exp(-np.arange(hat_n) / SR * 90) * 0.18
    roots = [110.0, 87.31, 130.81, 98.0] if mood >= 0 else [110.0, 87.31, 73.42, 82.41]
    b = 0
    while b * spb < secs:
        i = int(b * spb * SR)
        if b % 2 == 0:
            j = min(n, i + kick_n)
            out[i:j] += kick[: j - i] * 0.55
        j = min(n, int((b + 0.5) * spb * SR) + hat_n)
        k = int((b + 0.5) * spb * SR)
        if k < n:
            out[k:j] += hat[: j - k]
        if b % 4 == 0:   # one chord per bar
            f = roots[(b // 4) % 4]
            m = int(spb * 4 * SR)
            tt = np.arange(m) / SR
            pad = sum(np.sin(2 * np.pi * f * r * tt) for r in (1, 1.26, 1.5, 2)) * 0.05
            pad *= np.minimum(1, tt / 0.4) * np.minimum(1, (tt[-1] - tt) / 0.4)
            bass = np.sin(2 * np.pi * f / 2 * tt) * 0.12 * np.exp(-(tt % spb) * 4)
            j = min(n, i + m)
            out[i:j] += (pad + bass)[: j - i]
        b += 1
    return out


def decode(path, fx):
    r = subprocess.run([make.ff(), "-loglevel", "error", "-i", str(path), "-af", fx, "-f", "f32le", "-ac", "1",
                        "-ar", str(SR), "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def mix(total, voices, events, mood, out):
    n = int(total * SR) + SR
    v = np.zeros(n, np.float32)
    for at, x in voices:
        i = int(at * SR)
        v[i:i + len(x)] += x[: n - i]
    m = beat(total + 1, mood=mood)[:n]
    # duck the beat under the voice
    env = np.convolve(np.abs(v), np.ones(4800) / 4800, "same")
    duck = 1 - 0.55 * np.clip(env / (env.max() or 1) * 4, 0, 1)
    fxl = np.zeros(n, np.float32)
    for at, name in events:
        x = sfx(name)
        i = int(max(0, at) * SR)
        fxl[i:i + len(x)] += x[: n - i]
    y = v + m * 0.5 * duck + fxl * 0.45
    fade = np.ones(n, np.float32)
    k = int(0.6 * SR)
    fade[int(total * SR) - k:int(total * SR)] = np.linspace(1, 0, k)
    fade[int(total * SR):] = 0
    y = y * fade
    y = y / max(1.0, np.abs(y).max() / 0.95)
    st = np.repeat(y[:, None], 2, 1).astype(np.float32)
    subprocess.run([make.ff(), "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-t", f"{total:.3f}", str(out)], input=st.tobytes(), check=True)


# ---------------------------------------------------------------- drawing helpers
def slam(C, xy, s, size, c, t, at=0.0, dur=0.35, w="x", maxw=None):
    """text that lands from big to its size with a bounce"""
    k = (t - at) / dur
    if k <= 0:
        return 0.0
    a = ease(k * 1.6)
    if maxw:
        size = C.fit(s, size, maxw, w)
    sz = int(size * (1 + 0.45 * (1 - back(k))))
    C.t(xy, s, max(10, sz), c, a, w=w)
    return a


def burst(C, x, y, t, at, colors=(GOLD, UP, WHITE, (96, 165, 250)), n=46, seed=5):
    """confetti from a point"""
    k = t - at
    if k <= 0 or k > 2.2:
        return
    rnd = random.Random(seed)
    for _ in range(n):
        ang = rnd.uniform(0, 2 * math.pi)
        sp = rnd.uniform(500, 1200)
        px = x + math.cos(ang) * sp * k
        py = y + math.sin(ang) * sp * k + 900 * k * k
        r = rnd.uniform(7, 14)
        a = clamp(1 - k / 2.2)
        c = colors[rnd.randrange(len(colors))]
        if rnd.random() < 0.5:
            C.d.ellipse([px - r, py - r, px + r, py + r], fill=A(c, a))
        else:
            C.d.rectangle([px - r, py - r / 2, px + r, py + r / 2], fill=A(c, a))


def count(v0, v1, t, at=0.0, dur=1.2):
    return v0 + (v1 - v0) * ease((t - at) / dur)


def hbar(C, x0, y, wmax, frac, c, a, h=56, rtl=False):
    C.d.rounded_rectangle([x0, y - h / 2, x0 + wmax, y + h / 2], h // 2, fill=(255, 255, 255, int(22 * a)))
    w = max(h, wmax * frac)
    if rtl:
        C.d.rounded_rectangle([x0 + wmax - w, y - h / 2, x0 + wmax, y + h / 2], h // 2, fill=A(c, a))
    else:
        C.d.rounded_rectangle([x0, y - h / 2, x0 + w, y + h / 2], h // 2, fill=A(c, a))
        C.d.rounded_rectangle([x0 + 6, y - h / 2 + 5, x0 + w - 6, y - 4], h // 3, fill=(255, 255, 255, int(40 * a)))


def fitname(C, name, size, maxw, w="x"):
    """a company name that fits its box: smaller first (down to 30), then fewer words"""
    words = name.split()
    while True:
        sz = size
        while sz > 30 and C.tw(name, sz, w) > maxw:
            sz -= 2
        if C.tw(name, sz, w) <= maxw or len(words) <= 1:
            return name, sz
        words = words[:-1]
        name = " ".join(words)


def logo(C, x, y, tk, c, a, r=46):
    C.d.ellipse([x - r, y - r, x + r, y + r], fill=A(c, a))
    C.t((x, y + 1), tk[:4], C.fit(tk[:4], 30, r * 1.7), INK, a, shadow=False)


# ---------------------------------------------------------------- the day's facts, wording helpers
def facts(D):
    e = D["indices"]["EGX30"]
    hist = [h["close"] for h in D.get("egx30_history") or []][-30:]
    if D.get("mode") == "weekly":      # the week's move, not Thursday's
        e = dict(e, change=e["Perf.W"], change_abs=e["close"] - e["close"] / (1 + e["Perf.W"] / 100))
        wk = [h for h in D.get("egx30_history") or [] if D["week_start"] <= h["date"] <= D["session_date"]]
        start = e["close"] - e["change_abs"]
        vals = [start] + [h["close"] for h in wk] + [e["close"]]
        e.update(open=start, low=min(vals), high=max(vals))      # the range bar shows the week's closes
        return dict(e=e, close=e["close"], prev=start, chg=e["change"], pts=e["change_abs"], br=D["breadth"],
                    g=D.get("gainers") or [], l=D.get("losers") or [], mt=D.get("most_traded") or [], hist=hist, D=D,
                    phase="week", time="", days=week_days(D))
    return dict(e=e, close=e["close"], prev=e["close"] - e["change_abs"], chg=e["change"], pts=e["change_abs"],
                br=D["breadth"], g=D.get("gainers") or [], l=D.get("losers") or [], mt=D.get("most_traded") or [],
                hist=hist, D=D, phase=D.get("phase") or "close", time=D.get("open_time") or "")


def week_days(D):
    """[(date, change %)] for each session of the week, from the stored daily closes"""
    h = [r for r in D.get("egx30_history") or [] if r.get("close")]
    return [(b["date"], (b["close"] / a["close"] - 1) * 100) for a, b in zip(h, h[1:])
            if D["week_start"] <= b["date"] <= D["session_date"]]


def nm(s, lang="en", w=3):
    """short company name; an all-capitals word like REKAZ is written Rekaz, so the voice says it as a word"""
    n = script.sname(s, lang, w)
    return " ".join(x.title() if len(x) > 3 and x.isalpha() and x.isupper() else x for x in n.split()) if lang == "en" else n


def p2(x):
    return f"{abs(x):.1f}%"


def pa(x):
    return f"{abs(x):.1f} في المية"      # Arabic: words, not "%" (the sign flips sides in right-to-left text)


class Say:
    """the few words that change between the open and the close, and between English and Arabic"""

    def __init__(self, lang, phase, F):
        self.en, self.open, self.week = lang == "en", phase == "open", phase == "week"
        self.lang = lang
        self.F = F
        d = __import__("datetime").date.fromisoformat(F["D"]["session_date"])
        self.last = d.strftime("%A") if self.en else script.AR_DAYS[d.weekday()]      # the week's last session (a Thursday can be a holiday)

    def __call__(self, en, ar):
        return en if self.en else ar

    @property
    def today(self):
        if self.week:
            return self("this week", "الأسبوع ده")
        return self("so far today", "لحد دلوقتي") if self.open else self("today", "النهارده")

    def went(self, up):   # the EGX30 went up / is up
        if self.en:
            return ("is up" if up else "is down") if self.open else ("went up" if up else "went down")
        return ("طالع" if up else "نازل") if self.open else ("طلع" if up else "نزل")

    def closed(self):
        if self.week:
            return self("closed the week at", "قفل الأسبوع عند")
        return self("is at", "واقف عند") if self.open else self("closed at", "قفل عند")


def cta_scene(app, lang, phase, kind, F, S):
    """each app's own ending (spoken line, big word, small line, icon)"""
    # the next session is not named: it can be a public holiday, and after Thursday it is not "tomorrow" (23 Dec 2026)
    op = phase == "open"
    # every ending gives a reason to follow (Mr Samra, 21 Dec 2026): the Egyptian market in 60 seconds, every trading day
    pen, par = "the EGX in 60 seconds, every trading day", "البورصة في ستين ثانية كل يوم تداول"
    if app == "tiktok":
        line = ("Follow so you get today's close in 60 seconds, and comment where you think it ends." if op else
                "Follow, and the next session comes to you in 60 seconds. Comment the stock we should check next.")
        return line, "FOLLOW", pen, "tiktok"
    if app == "instagram":
        line = ("Save this, and follow for today's close in 60 seconds." if op else
                "Save this, and follow for the next session in 60 seconds.")
        return line, "SAVE + FOLLOW", pen, "instagram"
    if app == "facebook":
        if kind == "quiz":
            q = "جاوبت صح؟ اكتب في الكومنتات، وتابع الصفحة عشان سؤال جديد والبورصة في ستين ثانية كل يوم تداول."
            return q, "جاوبت صح؟", "اكتب إجابتك في الكومنتات وتابع الصفحة", "facebook"
        q = ("تابع الصفحة عشان القفلة النهارده في ستين ثانية، وقولنا في الكومنتات: متوقع تقفل إزاي؟" if op else
             "تابع الصفحة عشان البورصة في ستين ثانية كل يوم تداول، وقولنا في الكومنتات: متوقع الأسبوع الجاي إيه؟"
             if phase == "week" else
             "تابع الصفحة عشان البورصة في ستين ثانية كل يوم تداول، وقولنا في الكومنتات: متوقع الجلسة الجاية إيه؟")
        return q, "تابع الصفحة", par, "facebook"
    if phase == "week":
        return (("The full weekly review is in the linked video. Subscribe for the EGX in 60 seconds, every trading day.",
                 "SUBSCRIBE", pen, "youtube") if lang == "en" else
                ("المراجعة الأسبوعية الكاملة في الفيديو المرتبط. اشترك عشان البورصة في ستين ثانية كل يوم تداول.",
                 "اشترك", par, "youtube"))
    if lang == "en":
        line = ("Subscribe for the open and the close, each in 60 seconds, every trading day." if op else
                "The full review is in the linked video. Subscribe for the EGX in 60 seconds, every trading day.")
        return line, "SUBSCRIBE", pen, "youtube"
    line = ("اشترك عشان يوصلك الافتتاح والقفلة في ستين ثانية كل يوم تداول." if op else
            "المراجعة الكاملة في الفيديو المرتبط. اشترك عشان البورصة في ستين ثانية كل يوم تداول.")
    return line, "اشترك", par, "youtube"


def cta(C, t, big, small, app):
    cx = C.cx
    iy = 700 - abs(math.sin(t * 3.2)) * 26
    ic = (220, 38, 38) if app == "youtube" else GOLD
    C.ring(cx, 700, 110, ic, 1, motion.pulse(t))
    if app == "facebook":
        C.d.rounded_rectangle([cx - 125, iy - 85, cx + 125, iy + 70], 46, fill=A(ic, 1))
        C.d.polygon([(cx - 50, iy + 60), (cx + 10, iy + 60), (cx - 60, iy + 120)], fill=A(ic, 1))
        for k_ in (-1, 0, 1):
            C.d.ellipse([cx + k_ * 60 - 14, iy - 22, cx + k_ * 60 + 14, iy + 6], fill=A(INK, 1))
    elif app == "instagram":
        C.d.polygon([(cx - 70, iy - 95), (cx + 70, iy - 95), (cx + 70, iy + 95), (cx, iy + 40), (cx - 70, iy + 95)], fill=A(ic, 1))
    elif app == "youtube":
        C.d.rounded_rectangle([cx - 120, iy - 82, cx + 120, iy + 82], 40, fill=A(ic, 1))
        C.d.polygon([(cx - 30, iy - 45), (cx - 30, iy + 45), (cx + 50, iy)], fill=A(WHITE, 1))
    else:
        C.d.ellipse([cx - 95, iy - 95, cx + 95, iy + 95], fill=A(ic, 1))
        C.d.line([(cx, iy - 48), (cx, iy + 48)], fill=A(INK, 1), width=22)
        C.d.line([(cx - 48, iy), (cx + 48, iy)], fill=A(INK, 1), width=22)
    slam(C, (cx, 900), big, 116, WHITE, t, 0.1, maxw=820)
    C.t((cx, 1010), small, C.fit(small, 56, 820, "b"), GOLD, ease((t - 0.3) * 3), w="b")
    C.pill(cx, 1140, "@EGXStocksToday", 50, WHITE, ease((t - 0.5) * 3), ring=motion.pulse(t))


def later_scene(S):
    """the open Short's reminder that the numbers are not final"""
    line = S("Prices can still change before the 2:30 close. The closing numbers come this afternoon.",
             "الأسعار لسه ممكن تتغير قبل القفلة الساعة اتنين ونص. وأرقام القفلة جاية بعد الضهر.")

    def fn(C, t, d):
        cx, cy, r = C.cx, 820, 170
        slam(C, (cx, 580), S("NOT FINAL YET", "لسه مش القفلة"), 100, WHITE, t, 0.0, maxw=820)
        C.ring(cx, cy, r, GOLD, 1, motion.pulse(t))
        C.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(24, 24, 64, 200), outline=A(GOLD, 1), width=10)
        for h_ in range(12):
            ang = h_ * math.pi / 6
            C.d.line([(cx + (r - 32) * math.sin(ang), cy - (r - 32) * math.cos(ang)),
                      (cx + (r - 14) * math.sin(ang), cy - (r - 14) * math.cos(ang))], fill=A(WHITE, 0.6), width=5)
        ang = t * 2.4
        C.d.line([(cx, cy), (cx + 125 * math.sin(ang), cy - 125 * math.cos(ang))], fill=A(GOLD, 1), width=10)
        C.d.line([(cx, cy), (cx + 75 * math.sin(ang / 12 + 2.6), cy - 75 * math.cos(ang / 12 + 2.6))], fill=A(WHITE, 1), width=12)
        C.d.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=A(WHITE, 1))
        C.t((cx, 1100), S("CLOSE 2:30 PM CAIRO", "القفلة 2:30 الضهر"), 62, GOLD, ease((t - 0.3) * 3))
        C.t((cx, 1190), S("closing numbers this afternoon", "أرقام القفلة بعد الضهر"), 40, MUTED, ease((t - 0.5) * 3), w="b")
    return (line, fn, [(0, "tick")])


def ending(app, lang, phase, kind, F, S):
    line, big, small, icon = cta_scene(app, lang, phase, kind, F, S)
    out = [later_scene(S)] if phase == "open" else []
    return out + [(line, lambda C, t, d: cta(C, t, big, small, icon), [(0, "pop")])]


def row_x(C, en):
    """left-to-right in English, mirrored in Arabic: (logo x, text x, text anchor, value x, value anchor)"""
    if en:
        return C.l + 50, C.l + 115, "lm", C.r, "rm"
    return C.r - 50, C.r - 115, "rm", C.l, "lm"


# ---------------------------------------------------------------- 1 twist: kinetic numbers
def style_twist(F, lang, app, phase):
    S = Say(lang, phase, F)
    en = S.en
    e, br = F["e"], F["br"]
    tot = br["up"] + br["down"] + br.get("flat", 0)
    up = F["chg"] >= 0
    more_up = br["up"] >= br["down"]
    agree = up == more_up
    c = UP if up else DOWN
    big = F["mt"][0] if F["mt"] else None
    tv = F["D"].get("value_traded")
    nmore = br["up"] if more_up else br["down"]
    level = br["up"] == br["down"]
    if level:
        agree = True
    if en:
        did = ("are up" if more_up else "are down") if S.open else ("went up" if more_up else "went down")
        most = ("as many stocks went up as down" if level else f"most Egyptian stocks {did}" if 2 * nmore > tot else
                f"more stocks {did} than {'down' if more_up else 'up'}")       # "most" only when it is more than half
        hook = (f"The EGX30 {S.went(up)} {S.today}. But {most}." if not agree else
                f"The EGX30 {S.went(up)} {S.today}, and {most}.")
        stamp, verdict = ("BUT..." if not agree else "AND..."), f"{nmore} STOCKS {'ROSE' if more_up else 'FELL'}"
    else:
        did = ("طالعة" if more_up else "نازلة") if S.open else ("طلعت" if more_up else "نزلت")
        most = ("الأسهم اللي طلعت قد اللي نزلت" if level else f"أغلب الأسهم {did}" if 2 * nmore > tot else
                f"الأسهم اللي {did} أكتر من اللي {'نزلت' if more_up else 'طلعت'}")
        hook = (f"EGX30 {S.went(up)} {S.today}، بس {most}." if not agree else f"EGX30 {S.went(up)} {S.today}، و{most}.")
        stamp, verdict = ("بس..." if not agree else "و..."), f"{nmore} سهم {'طالع' if more_up else 'نازل'}"

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 620), "EGX30", 110, WHITE, t, 0.05)
        pc = f"{F['chg']:+.2f}%"                  # the arrow is drawn, not typed: the Arabic font has no triangle
        k = (t - 0.25) / 0.35
        if k > 0:
            sz = C.fit(pc, 170, 680) * (1 + 0.45 * (1 - back(k)))
            half = C.tw(pc, int(sz)) / 2
            slam(C, (cx + 50, 790), pc, 170, c, t, 0.25, maxw=680)
            C.arrow(cx + 50 - half - 60, 790, up, c, ease(k * 1.6), s=int(sz * 0.3))
        if t > d * 0.45:
            k = t - d * 0.45
            C.d.rounded_rectangle([C.l + 40, 930, C.r - 40, 1060], 30, fill=A(DOWN if not agree else c, ease(k * 4)))
            slam(C, (cx, 995), stamp, 96, WHITE, t, d * 0.45)
            slam(C, (cx, 1180), verdict, 92, UP if more_up else DOWN, t, d * 0.45 + 0.3, maxw=820)

    def s1(C, t, d):
        cx = C.cx
        C.t((cx, 560), S("EGX30 CLOSED THE WEEK AT", "EGX30 قفل الأسبوع عند") if S.week else S("EGX30 CLOSED AT", "EGX30 قفل عند") if not S.open else S(f"EGX30 AT {F['time']} CAIRO", f"EGX30 الساعة {F['time']}"),
            44, MUTED, ease(t * 3), w="b")
        v = count(F["prev"], F["close"], t, 0.1, 1.6)
        C.t((cx, 700), fmt(v), 190, WHITE, ease(t * 3))
        C.pill(cx, 870, S(f"{F['pts']:+,.0f} POINTS", f"{F['pts']:+,.0f} نقطة"), 52, c, ease((t - 0.8) * 3), ring=motion.pulse(t))
        lo, hi = e.get("low"), e.get("high")
        if not lo or not hi or hi <= lo:
            return
        x0, x1, y = C.l + 40, C.r - 40, 1110
        a = ease((t - 1.0) * 2)
        C.t((cx, 1010), S("THE WEEK'S CLOSES", "قفلات الأسبوع") if S.week else S("TODAY'S RANGE", "مدى النهارده"), 32, MUTED, a, w="b", shadow=False)
        C.d.rounded_rectangle([x0, y - 14, x1, y + 14], 14, fill=(255, 255, 255, int(40 * a)))
        pos = lambda v_: x0 + (x1 - x0) * clamp((v_ - lo) / (hi - lo))
        k = ease((t - 1.2) / 1.2)
        xo, xc = pos(e.get("open") or F["prev"]), pos(F["close"])
        C.d.rounded_rectangle([min(xo, xo + (xc - xo) * k), y - 14, max(xo, xo + (xc - xo) * k) + 1, y + 14], 14, fill=A(c, a))
        C.t((x0, y + 60), S(f"LOW {fmt(lo)}", f"أقل {fmt(lo)}"), 28, MUTED, a, w="b", anchor="lm", shadow=False)
        C.t((x1, y + 60), S(f"HIGH {fmt(hi)}", f"أعلى {fmt(hi)}"), 28, MUTED, a, w="b", anchor="rm", shadow=False)
        C.d.ellipse([xo - 16, y - 16, xo + 16, y + 16], fill=A(WHITE, a))
        C.t((xo, y - 50), S("LAST WEEK", "الأسبوع اللي فات") if S.week else S("OPEN", "الفتح"), 26, WHITE, a, w="b", shadow=False)
        if k > 0.98:
            C.d.ellipse([xc - 20, y - 20, xc + 20, y + 20], fill=A(c, 1))
            C.ring(xc, y, 20, c, 1, motion.pulse(t, 1.2), 4)
            C.t((xc, y - 52), S("NOW", "دلوقتي") if S.open else S("CLOSE", "القفلة"), 26, c, 1, w="b", shadow=False)

    def s2(C, t, d):
        cx = C.cx
        C.t((cx, 545), S(f"ALL {tot} STOCKS", f"كل الأسهم: {tot}"), 64, WHITE, ease(t * 3))
        cols, r = 22, 15
        gx = (C.w - 20) / cols
        order = ["up"] * br["up"] + ["down"] * br["down"] + ["flat"] * br.get("flat", 0)
        shown = int(len(order) * ease(t / (d * 0.7)))
        rows = math.ceil(len(order) / cols)
        if rows > 16:     # a very big day: smaller dots so they still fit above the captions
            cols = math.ceil(len(order) / 16)
            gx = (C.w - 20) / cols
            r = gx * 0.4
            rows = 16
        for i, kind in enumerate(order):
            col_ = i % cols if en else cols - 1 - i % cols
            x = C.l + 10 + gx * col_ + gx / 2
            y = 640 + gx * (i // cols) + gx / 2
            if i < shown:
                C.d.ellipse([x - r, y - r, x + r, y + r], fill=A({"up": UP, "down": DOWN, "flat": FLAT}[kind], 1))
            else:
                C.d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, 50), width=2)
        yy = 640 + gx * rows + 75
        a = ease((t - 0.5) * 2)
        cells = [(br["up"], S("UP", "طالع"), UP), (br["down"], S("DOWN", "نازل"), DOWN), (br.get("flat", 0), S("FLAT", "ثابت"), FLAT)]
        xs = [C.l + 130, cx, C.r - 130] if en else [C.r - 130, cx, C.l + 130]
        for x, (n, lab, cc) in zip(xs, cells):
            C.t((x, yy), str(int(count(0, n, t, 0.3, d * 0.7))), 84, cc, a)
            C.t((x, yy + 70), lab, 34, WHITE, a, w="b", shadow=False)

    def s3(C, t, d):
        cx = C.cx
        slam(C, (cx, 570), S("THE MOST TRADED", "الأكثر تداولا"),
             84, WHITE, t, 0.0, maxw=820)
        rows = F["mt"][:5]
        mx = max((s.get("Value.Traded") or 0) for s in rows) or 1
        lx, tx, ta, vx, va = row_x(C, en)
        for i, s in enumerate(rows):
            y = 720 + i * 120
            a = ease((t - 0.3 - i * 0.15) * 3)
            hl = i == 0
            logo(C, lx, y, s["name"], GOLD if hl else WHITE, a)
            name = nm(s, lang, 2)
            C.t((tx, y - 22), name, C.fit(name, 36, 470, "b"), WHITE, a, w="b", anchor=ta, shadow=False)
            g = ease((t - 0.5 - i * 0.15) / 0.9)
            hbar(C, C.l + 115 if en else C.r - 115 - 520, y + 22, 520, (s.get("Value.Traded") or 0) / mx * g,
                 GOLD if hl else (120, 130, 200), a, h=26, rtl=not en)
            C.t((vx, y), S(f"{(s.get('Value.Traded') or 0) / 1e6:,.0f}M", f"{(s.get('Value.Traded') or 0) / 1e6:,.0f} م"), 38,
                GOLD if hl else WHITE, a, anchor=va, shadow=False)
        if tv:
            C.t((cx, 1290), S(f"EGP {tv / 1e9:,.2f} BILLION TRADED" + (" ON " + S.last.upper() if S.week else ""),
                              f"{tv / 1e9:,.2f} مليار جنيه اتداولوا" + (" يوم " + S.last if S.week else "")), 34, MUTED,
                ease((t - 1.2) * 2), w="b", shadow=False)

    lines = [(hook, s0, [(0, "hit"), (None, "hit")]),
             (S(f"It {S.closed()} {fmt(F['close'])} points, {'up' if up else 'down'} {fmt(abs(F['pts']))}.",
                f"{S.closed()} {fmt(F['close'])} نقطة، {'بزيادة' if up else 'بتراجع'} {fmt(abs(F['pts']))} نقطة."), s1, [(0.1, "riser")]),
             (S(f"Out of {tot} stocks, {br['up']} {'are up' if S.open else 'rose'}, {br['down']} {'are down' if S.open else 'fell'}, "
                f"and {br.get('flat', 0)} {'have not moved' if S.open else 'did not move'}.",
                f"من {tot} سهم، {br['up']} {'طالعين' if S.open else 'طلعوا'}، و{br['down']} {'نازلين' if S.open else 'نزلوا'}، "
                f"و{br.get('flat', 0)} ما اتحركوش."), s2, [])]
    if big:
        bup = big["change"] >= 0
        # 23 Dec 2026: the most traded stock is not proof of who moved the index, so the Short no longer says so
        q_en, q_ar = "Now, where the money went.", "ودلوقتي، الفلوس راحت فين."
        lines.append((S(f"{q_en} {nm(big)}, the most traded stock{' on ' + S.last if S.week else ''}, "
                        f"is {'up' if bup else 'down'} {p2(big['change'])}{' this week' if S.week else ''}.",
                        f"{q_ar} {nm(big, 'ar')}، أكتر سهم اتداول{' يوم ' + S.last if S.week else ''}، "
                        f"{'طالع' if bup else 'نازل'} {pa(big['change'])}{' الأسبوع ده' if S.week else ''}."), s3, [(0, "pop")]))
    if S.week and len(F["days"]) >= 3:
        lines.insert(2, days_scene(F, S))
    tag = look.video_tag("open" if S.open else "close", {"phase": phase, "time": F["time"], "chg": F["chg"]}, lang)
    return dict(lines=lines, mood=F["chg"], tag=tag)


def days_scene(F, S):
    """weekly review: one bar per session, the best and the hardest day said aloud"""
    import datetime as dt
    en, days = S.en, F["days"]
    wd = lambda iso: (lambda d: d.strftime("%A") if en else script.AR_DAYS[d.weekday()])(dt.date.fromisoformat(iso))
    best, worst = max(days, key=lambda x: x[1]), min(days, key=lambda x: x[1])
    mx = max(abs(v) for _, v in days) or 1
    mv = lambda v: S(f"{'up' if v >= 0 else 'down'} {p2(v)}", f"{'طالع' if v >= 0 else 'نازل'} {pa(v)}")
    line = S(f"Day by day: the best was {wd(best[0])}, {mv(best[1])}, and the weakest was {wd(worst[0])}, {mv(worst[1])}.",
             f"يوم بيوم: أحسن يوم كان {wd(best[0])}، {mv(best[1])}، وأضعف يوم كان {wd(worst[0])}، {mv(worst[1])}.")

    def fn(C, t, d):
        slam(C, (C.cx, 560), S("DAY BY DAY", "يوم بيوم"), 84, WHITE, t, 0.0, maxw=820)
        step = min(130, 640 / len(days))
        for i, (iso, v) in enumerate(days):
            y = 700 + i * step
            a = ease((t - 0.3 - i * 0.25) * 3)
            cc = UP if v >= 0 else DOWN
            C.card([C.l, y - step / 2 + 7, C.r, y + step / 2 - 7], a, cc if iso in (best[0], worst[0]) else None, r=24)
            C.t((C.l + 30 if en else C.r - 30, y), wd(iso), C.fit(wd(iso), 38, 215, "b"), WHITE, a, w="b",
                anchor="lm" if en else "rm", shadow=False)
            hbar(C, C.l + 265 if en else C.r - 265 - 340, y, 340, abs(v) / mx * ease((t - 0.5 - i * 0.25) / 0.8), cc, a, h=30, rtl=not en)
            C.t((C.r - 24 if en else C.l + 24, y), f"{v:+.1f}%", 42, cc, a, anchor="rm" if en else "lm", shadow=False)
    return (line, fn, [(0.3, "pop")])


# ---------------------------------------------------------------- 2 top 5: leaderboard countdown
def style_top5(F, lang, app, phase):
    S = Say(lang, phase, F)
    en = S.en
    g = F["g"][:5]
    if len(g) < 3:
        return None
    n = len(g)
    lo = F["l"][0] if F["l"] else None
    mx = g[0]["change"]
    over = S(f"over {int(mx)}%", f"أكتر من {int(mx)} في المية") if mx >= 2 else S(p2(mx), pa(mx))
    over_s = f"OVER {int(mx)}%" if mx >= 2 else p2(mx)

    def board(C, t, shown):
        cx = C.cx
        lx, tx, ta, vx, va = row_x(C, en)
        C.t((cx, 548), S("THIS WEEK'S BIGGEST JUMPS" if S.week else "TODAY'S BIGGEST JUMPS" if not S.open else "EARLY LEADERS", "أكتر الأسهم طلوعا" if not S.open else "الأعلى لحد دلوقتي"),
            56 if S.week else 60, WHITE, 1)
        hgt = 145 if n == 5 else 165
        for rank in range(1, n + 1):
            s = g[rank - 1]
            y = 650 + (rank - 1) * hgt
            on = rank in shown
            C.card([C.l, y - 62, C.r, y + 62], 1.0, GOLD if rank == 1 and on else (UP if on else None), r=28)
            rx = C.l + 62 if en else C.r - 62
            C.t((rx, y), f"#{rank}", 44, GOLD if rank == 1 else WHITE, 1)
            if not on:
                C.t((cx, y), "?", 60, MUTED, 1)
                continue
            at = shown[rank]
            k = ease((t - at) / 0.9)
            a = ease((t - at) * 3)
            logo(C, C.l + 150 if en else C.r - 150, y, s["name"], UP, a, r=38)
            name = nm(s, lang, 2)
            nx = C.l + 205 if en else C.r - 205
            name, nsz = fitname(C, name, 40, 330, "b")
            C.t((nx, y - 20), name, nsz, WHITE, a, w="b", anchor=ta, shadow=False)
            hbar(C, C.l + 205 if en else C.r - 205 - 380, y + 28, 380, s["change"] / mx * k, UP, a, h=22, rtl=not en)
            C.t((C.r - 24 if en else C.l + 24, y), f"+{s['change'] * k:.1f}%", 50, UP, a, anchor="rm" if en else "lm", shadow=False)

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 640), S(f"TOP {n}", f"أعلى {n}"), 230, GOLD, t, 0.05)
        slam(C, (cx, 820), S("EGYPTIAN STOCKS", "أسهم مصرية"), 84, WHITE, t, 0.35, maxw=820)
        slam(C, (cx, 920), S("THAT JUMPED THIS WEEK" if S.week else "THAT JUMPED TODAY" if not S.open else "LEADING THIS MORNING",
                               "طلعت الأسبوع ده" if S.week else "طلعت النهارده" if not S.open else "طالعة الصبح"),
             84, WHITE, t, 0.55, maxw=820)
        if t > d * 0.55:
            C.pill(cx, 1100, S(f"#1 IS UP {over_s}", f"الأول طالع {over_s.replace('OVER', 'أكتر من')}"), 52, UP, ease((t - d * 0.55) * 4),
                   ring=motion.pulse(t))

    def rank_line(rk):
        s = g[rk - 1]
        return S(f"Number {rk}, {nm(s)}, up {p2(s['change'])}.", f"رقم {rk}، {nm(s, 'ar')}، طالع {pa(s['change'])}.")

    groups = [list(range(n, 1, -1))[i:i + 2] for i in range(0, n - 1, 2)]   # e.g. [5,4], [3,2]
    lines = [(S(f"These are the {n} Egyptian stocks that jumped the most {S.today}. Number one is up {over}.",
                f"دول أكتر {n} أسهم مصرية طلعت {S.today}. الأول طالع {over}."), s0, [(0, "hit")])]
    done = {}
    for grp in groups:
        sh = dict(done)

        def fn(C, t, d, grp=grp, sh=sh):
            cur = dict(sh)
            for j, rk in enumerate(grp):
                cur[rk] = 0.1 if j == 0 else d * 0.5
            board(C, t, cur)
        lines.append((" ".join(rank_line(rk) for rk in grp), fn, [(0.1, "pop")] + ([(None, "pop")] if len(grp) > 1 else [])))
        for rk in grp:
            done[rk] = -9

    def s_one(C, t, d, sh=dict(done)):
        cur = dict(sh)
        cur[1] = 0.6
        board(C, t, cur)
        if t > 0.6:
            burst(C, C.r - 120 if en else C.l + 120, 640, t, 0.6)
    lines.append((S(f"And number one: {nm(g[0])}, up {p2(g[0]['change'])}, at {g[0]['close']:.2f} pounds.",
                    f"والأول: {nm(g[0], 'ar')}، طالع {pa(g[0]['change'])}، عند {g[0]['close']:.2f} جنيه."), s_one, [(0, "riser"), (0.6, "ding")]))
    if lo:
        def s_drop(C, t, d):
            cx = C.cx
            slam(C, (cx, 600), S("AND THE BIGGEST DROP", "وأكتر سهم نازل"), 66, WHITE, t, 0.0, maxw=820)
            a = ease((t - 0.3) * 3)
            C.card([C.l, 700, C.r, 1180], a, DOWN)
            logo(C, cx, 800, lo["name"], DOWN, a, r=56)
            name = nm(lo, lang, 3)
            C.t((cx, 920), name, C.fit(name, 58, 760), WHITE, a)
            C.t((cx, 1060), f"{lo['change'] * ease((t - 0.4) / 1.0):.1f}%", 150, DOWN, a)
        lines.append((S(f"The biggest drop {S.today}: {nm(lo)}, down {p2(lo['change'])}.",
                        f"وأكتر سهم نزل {S.today}: {nm(lo, 'ar')}، نازل {pa(lo['change'])}."), s_drop, [(0.3, "buzz")]))
    tag = look.video_tag("close", {"phase": "week", "chg": 1}, lang) if S.week else (S("TOP MOVERS", "الأكثر حركة"), UP)
    return dict(lines=lines, mood=1, tag=tag)


# ---------------------------------------------------------------- 3 chart story
def style_chart(F, lang, app, phase):
    S = Say(lang, phase, F)
    en = S.en
    e, h = F["e"], F["hist"]
    lo52, hi52, ytd = e.get("price_52_week_low"), e.get("price_52_week_high"), e.get("Perf.YTD")
    if len(h) < 5 or not lo52 or not hi52 or hi52 <= lo52:
        return None
    pos = clamp((F["close"] - lo52) / (hi52 - lo52))
    ch = (h[-1] / h[0] - 1) * 100
    c30 = UP if ch >= 0 else DOWN
    n_s = len(h)

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 640), S("IS THE EGX30", "هل EGX30"), 96, WHITE, t, 0.05, maxw=820)
        slam(C, (cx, 770), S("NEAR ITS 1-YEAR HIGH?", "قريب من قمة السنة؟"), 96, GOLD, t, 0.35, maxw=820)
        look.spark(C, [C.l + 20, 900, C.r - 20, 1240], h, ease((t - 0.6) / 1.0), ease((t - 0.6) * 3), c30, t)

    def s1(C, t, d):
        cx = C.cx
        C.t((cx, 560), S(f"LAST {n_s} SESSIONS", f"آخر {n_s} جلسة"), 50, WHITE, 1)
        look.spark(C, [C.l + 30, 680, C.r - 30, 1120], h, ease(t / (d * 0.75)), 1, c30, t, labels=True)
        C.pill(cx, 1230, S(f"{ch:+.1f}% IN {n_s} SESSIONS", f"{ch:+.1f}% في {n_s} جلسة"), 46, c30, ease((t - d * 0.75) * 3),
               ring=motion.pulse(t))

    def s2(C, t, d):
        cx = C.cx
        C.t((cx, 560), S("ITS 52-WEEK RANGE", "أقل وأعلى مستوى في سنة"), 56, WHITE, 1)
        x0, x1, y = C.l + 20, C.r - 20, 900
        C.d.rounded_rectangle([x0, y - 24, x0 + (x1 - x0) * ease(t / 0.8), y + 24], 24, fill=(255, 255, 255, 40))
        for v_, lab, cc, at, side in ((lo52, S("LOW", "الأقل"), DOWN, 0.5, "l"), (hi52, S("HIGH", "الأعلى"), UP, d * 0.45, "r")):
            a = ease((t - at) * 3)
            x = x0 if side == "l" else x1
            C.d.ellipse([x - 26, y - 26, x + 26, y + 26], fill=A(cc, a))
            C.t((x, y + 90), lab, 36, cc, a, w="b", anchor="lm" if side == "l" else "rm", shadow=False)
            C.t((x, y + 150), fmt(v_), 62, WHITE, a, anchor="lm" if side == "l" else "rm")
        a = ease((t - d * 0.7) * 3)
        if a > 0:
            xt = x0 + (x1 - x0) * pos * ease((t - d * 0.7) / 0.8)
            C.ring(xt, y, 22, GOLD, a, motion.pulse(t, 1.2))
            C.d.ellipse([xt - 22, y - 22, xt + 22, y + 22], fill=A(GOLD, a))
            C.t((xt, y - 75), S(f"NOW {fmt(F['close'])}", f"دلوقتي {fmt(F['close'])}"), 40, GOLD, a)

    def s3(C, t, d):
        cx, cy, r = C.cx, 980, 330
        C.t((cx, 560), S("WHERE IT ENDED THE WEEK", "قفل الأسبوع فين") if S.week else S("WHERE IT IS TODAY", "هو فين النهارده"), 60, WHITE, 1)
        C.d.arc([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=(255, 255, 255, 40), width=46)
        k = ease((t - 0.2) / 1.6) * pos
        for i in range(40):
            f0, f1 = i / 40, (i + 1) / 40
            if f0 > k:
                break
            cc = tuple(int(DOWN[j] + (UP[j] - DOWN[j]) * f0) for j in range(3))
            C.d.arc([cx - r, cy - r, cx + r, cy + r], 180 + 180 * f0, 180 + 180 * min(f1, k) + 0.5, fill=A(cc, 1), width=46)
        ang = math.pi * (1 - k) + (0.04 * math.sin(t * 6) if k >= pos * 0.99 else 0)
        C.d.line([(cx, cy), (cx + (r - 70) * math.cos(ang), cy - (r - 70) * math.sin(ang))], fill=A(WHITE, 1), width=14)
        C.d.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], fill=A(WHITE, 1))
        C.t((cx - r, cy + 60), S("LOW", "الأقل"), 30, DOWN, 1, w="b", shadow=False)
        C.t((cx + r, cy + 60), S("HIGH", "الأعلى"), 30, UP, 1, w="b", shadow=False)
        C.t((cx, cy + 150), f"{k * 100:.0f}%", 140, GOLD, ease(t * 3))
        C.t((cx, cy + 250), S("of the way up its 52-week range", "من المسافة بين أقل وأعلى مستوى"), 36, MUTED, ease((t - 0.5) * 3),
            w="b", shadow=False)

    def s4(C, t, d):
        cx = C.cx
        slam(C, (cx, 600), S("THIS YEAR SO FAR", "من أول السنة"), 70, WHITE, t, 0.0, maxw=820)
        C.t((cx, 800), f"{count(0, ytd, t, 0.3, 1.4):+.1f}%", 220, UP if ytd >= 0 else DOWN, ease(t * 3))
        rows = [(S("1 WEEK", "أسبوع"), e.get("Perf.W")), (S("1 MONTH", "شهر"), e.get("Perf.1M")), (S("THIS YEAR", "السنة"), ytd)]
        mxv = max(abs(v or 0) for _, v in rows) or 1
        for i, (lab, val) in enumerate(rows):
            if val is None:
                continue
            y = 1000 + i * 100
            a = ease((t - 0.8 - i * 0.2) * 3)
            cc = UP if val >= 0 else DOWN
            C.t((C.l + 10 if en else C.r - 10, y), lab, 36, WHITE, a, w="b", anchor="lm" if en else "rm", shadow=False)
            hbar(C, C.l + 250 if en else C.r - 250 - 430, y, 430, abs(val) / mxv * ease((t - 0.9 - i * 0.2) / 0.8), cc, a, h=34, rtl=not en)
            C.t((C.r if en else C.l, y), f"{val:+.1f}%", 38, cc, a, anchor="rm" if en else "lm", shadow=False)

    dirn = "up" if ch >= 0 else "down"
    lines = [(S("After this week, is the EGX30 close to its highest level in a year? Let's look at the chart.",
                "بعد الأسبوع ده، هل EGX30 قريب من أعلى مستوى ليه في سنة؟ تعالى نشوف الشارت.") if S.week else
              S("Is the EGX30 close to its highest level in a year? Let's look at the chart.", "هل EGX30 قريب من أعلى مستوى ليه في سنة؟ تعالى نشوف الشارت."),
              s0, [(0, "hit"), (0.6, "whoosh")]),
             (S(f"Over the last {n_s} sessions it went from {fmt(h[0])} to {fmt(h[-1])}, {dirn} {p2(ch)}.",
                f"في آخر {n_s} جلسة، راح من {fmt(h[0])} لـ{fmt(h[-1])}، {'طالع' if ch >= 0 else 'نازل'} {pa(ch)}."), s1, [(0.2, "riser")]),
             (S(f"In the last year, its lowest was {fmt(lo52)}, and its highest {fmt(hi52)}.",
                f"في آخر سنة، أقل مستوى كان {fmt(lo52)}، وأعلى مستوى {fmt(hi52)}."), s2, [(0.5, "pop"), (None, "pop")]),
             (S(f"It ended the week about {pos * 100:.0f}% of the way up that range.",
                f"وقفل الأسبوع في حوالي {pos * 100:.0f} في المية من المسافة دي.") if S.week else
              S(f"{'Right now' if S.open else 'Today'} it sits about {pos * 100:.0f}% of the way up that range.",
                f"{'دلوقتي' if S.open else 'النهارده'} هو في حوالي {pos * 100:.0f} في المية من المسافة دي."), s3, [(0.2, "riser"), (1.8, "ding")])]
    w = e.get("Perf.W")
    if ytd is not None:
        lines.append((S(f"This week the EGX30 went {'up' if w >= 0 else 'down'} {p2(w)}, and this year so far, it is {'up' if ytd >= 0 else 'down'} {p2(ytd)}.",
                        f"الأسبوع ده EGX30 {'طلع' if w >= 0 else 'نزل'} {pa(w)}، ومن أول السنة هو {'طالع' if ytd >= 0 else 'نازل'} {pa(ytd)}.")
                      if S.week else
                      S(f"And this year so far, the EGX30 is {'up' if ytd >= 0 else 'down'} {p2(ytd)}.",
                        f"ومن أول السنة، EGX30 {'طالع' if ytd >= 0 else 'نازل'} {pa(ytd)}."), s4, [(0.3, "pop")]))
    return dict(lines=lines, mood=F["chg"], tag=look.video_tag("close", F, lang) if S.week else (S("CHART STORY", "قصة الشارت"), GOLD))


# ---------------------------------------------------------------- 4 your money: EGP 10,000
def style_money(F, lang, app, phase):
    S = Say(lang, phase, F)
    en = S.en
    e = F["e"]
    ytd, m1 = e.get("Perf.YTD"), e.get("Perf.1M")
    if ytd is None or m1 is None:
        return None
    now = 10000 * (1 + ytd / 100)
    mo = 10000 * (1 + m1 / 100)
    cy, cm = (UP if ytd >= 0 else DOWN), (UP if m1 >= 0 else DOWN)

    def stack(C, x, ybase, n, a, c=(34, 197, 94)):
        for i in range(n):
            y = ybase - i * 34
            C.d.rounded_rectangle([x - 230, y - 44, x + 230, y + 4], 10, fill=A(tuple(int(v * (0.75 + 0.25 * (i % 2))) for v in c), a),
                                  outline=A((10, 60, 30), a), width=3)
            C.d.ellipse([x - 30, y - 38, x + 30, y - 4], outline=A((220, 255, 230), a * 0.8), width=3)

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 600), S("EGP 10,000", "10,000 جنيه"), 160, GOLD, t, 0.05, maxw=820)
        slam(C, (cx, 740), S("IN THE EGX30", "في EGX30"), 84, WHITE, t, 0.35)
        slam(C, (cx, 840), S("THIS YEAR?", "من أول السنة؟"), 84, WHITE, t, 0.55)
        stack(C, cx, 1230, int(10 * ease((t - 0.7) / 1.0)), 1)

    def s1(C, t, d):
        cx = C.cx
        C.t((cx, 560), S("SINCE 1 JANUARY", "من أول يناير"), 46, MUTED, 1, w="b")
        v = count(10000, now, t, 0.3, 2.0)
        C.t((cx, 690), S(f"EGP {v:,.0f}", f"{v:,.0f} جنيه"), 150, cy, 1)
        C.pill(cx, 840, f"{ytd:+.1f}%", 50, cy, ease((t - 2.0) * 3), ring=motion.pulse(t))
        k = ease((t - 0.3) / 2.0)
        top = max(10000, now)
        cols = [(S("JANUARY", "يناير"), 10000, (130, 140, 200)), (S("TODAY", "النهارده"), 10000 + (now - 10000) * k, cy)]
        xs = [cx - 200, cx + 200] if en else [cx + 200, cx - 200]
        for x, (lab, val, cc) in zip(xs, cols):
            hh = 330 * val / top
            C.d.rounded_rectangle([x - 110, 1260 - hh, x + 110, 1260], 22, fill=A(cc, 1))
            C.t((x, 1260 - hh - 40), f"{val:,.0f}", 40, WHITE, 1, shadow=False)
            C.t((x, 1300), lab, 32, WHITE, 1, w="b", shadow=False)
        if k >= 1 and ytd >= 0:
            burst(C, xs[1], 940, t, 2.3, colors=(UP, GOLD, WHITE))

    def s2(C, t, d):
        cx = C.cx
        slam(C, (cx, 590), S("BUT THE LAST MONTH" if (m1 >= 0) != (ytd >= 0) else "AND THE LAST MONTH",
                             "بس آخر شهر" if (m1 >= 0) != (ytd >= 0) else "وآخر شهر"), 76, WHITE, t, 0.0, maxw=820)
        C.t((cx, 760), S(f"EGP {count(10000, mo, t, 0.4, 1.6):,.0f}", f"{count(10000, mo, t, 0.4, 1.6):,.0f} جنيه"), 150, cm, ease(t * 3))
        C.pill(cx, 910, S(f"{m1:+.1f}%  ·  {mo - 10000:+,.0f} POUNDS", f"{m1:+.1f}%  ·  {mo - 10000:+,.0f} جنيه"), 44, cm, ease((t - 1.8) * 3))
        k = ease((t - 0.4) / 1.6)
        sl = 160 if m1 < 0 else -160
        pts = [(C.l + 40 + 740 * i / 20, 1120 + sl * (i / 20) * k + 20 * math.sin(i * 1.3)) for i in range(21)]
        C.d.line(pts, fill=A(cm, 1), width=9, joint="curve")

    def s3(C, t, d):
        cx = C.cx
        slam(C, (cx, 580), S("THAT'S THE MARKET", "ده السوق"), 84, GOLD, t, 0.0, maxw=820)
        mxv = max(abs(ytd), abs(m1)) or 1
        for i, (lab, val) in enumerate(((S("THIS YEAR", "السنة دي"), ytd), (S("LAST MONTH", "آخر شهر"), m1))):
            y = 760 + i * 240
            a = ease((t - 0.3 - i * 0.4) * 3)
            cc = UP if val >= 0 else DOWN
            C.card([C.l, y - 90, C.r, y + 90], a, cc)
            C.t((C.l + 50 if en else C.r - 50, y - 30), lab, 40, WHITE, a, w="b", anchor="lm" if en else "rm", shadow=False)
            hbar(C, C.l + 50 if en else C.r - 50 - 520, y + 40, 520, abs(val) / mxv * ease((t - 0.4 - i * 0.4) / 1), cc, a, h=30, rtl=not en)
            C.t((C.r - 40 if en else C.l + 40, y), f"{val:+.1f}%", 70, cc, a, anchor="rm" if en else "lm")

    def s4(C, t, d):
        C.pill(C.cx, 520, S("TEACHING EXAMPLE · NOT ADVICE", "مثال للشرح · مش توصية"), 34, WHITE, ease(t * 3), outline=True)

    mv = "gained" if m1 >= 0 else "lost"
    summ_en = f"{'up' if ytd >= 0 else 'down'} {'a lot' if abs(ytd) >= 10 else 'a little'} this year, {'up' if m1 >= 0 else 'down'} over the last month"
    summ_ar = f"{'طالع' if ytd >= 0 else 'نازل'} {'كتير' if abs(ytd) >= 10 else 'شوية'} السنة دي، و{'طالع' if m1 >= 0 else 'نازل'} في آخر شهر"
    lines = [(S("What happened to 10,000 pounds in the EGX30 this year?", "عشرة آلاف جنيه في EGX30 من أول السنة، حصلهم إيه؟"),
              s0, [(0, "hit"), (0.7, "riser")]),
             (S(f"If it had followed the EGX30 since the start of the year, it would be about {fmt(round(now, -1))} pounds {'now' if S.open else 'today'}.",
                f"لو كانوا ماشيين مع EGX30 من أول السنة، كانوا هيبقوا حوالي {fmt(round(now, -1))} جنيه {'دلوقتي' if S.open else 'النهارده'}."),
              s1, [(0.3, "riser")] + ([(2.3, "ding")] if ytd >= 0 else [])),
             (S(f"And in the last month alone, it would have {mv} about {fmt(round(abs(10000 - mo), -1))} pounds.",
                f"وفي آخر شهر لوحده، كانوا {'هيكسبوا' if m1 >= 0 else 'هيخسروا'} حوالي {fmt(round(abs(10000 - mo), -1))} جنيه."),
              s2, [(0.4, "buzz" if m1 < 0 else "ding")]),
             (S(f"That's the market: {summ_en}.", f"ده السوق: {summ_ar}."), s3, [(0.3, "pop"), (0.7, "pop")])]
    tag = (S("MONEY CHECK", "فلوسك"), GOLD)
    return dict(lines=lines, mood=ytd, tag=tag, pre_cta=(S("A teaching example, not advice.", "ده مثال للشرح، مش توصية."), s4))


# ---------------------------------------------------------------- 5 quiz
def style_quiz(F, lang, app, phase):
    S = Say(lang, phase, F)
    en = S.en
    g = F["g"]
    if len(g) < 3:
        return None
    win = g[0]
    opts = [g[1], g[2]]
    opts.insert(F["ordinal"] % 3, win)
    lo = F["l"][0] if F["l"] else None
    names = [nm(s, lang, 3) for s in opts]
    q = S("Which stock rose the most today?" if not S.open else "Which stock leads this morning?",
          "أنهي سهم طلع أكتر النهارده؟" if not S.open else "أنهي سهم طالع أكتر الصبح؟")

    def options(C, t, reveal=False, rv_at=0.0):
        for i, s in enumerate(opts):
            y = 820 + i * 170
            a = ease((t - 0.2 - i * 0.15) * 3) if not reveal else 1
            right = s is win
            hl = None
            if reveal and t > rv_at:
                hl = UP if right else None
                a = 1 if right else 0.35
            C.card([C.l, y - 70, C.r, y + 70], a, hl, r=30)
            bx = C.l + 60 if en else C.r - 60
            C.d.ellipse([bx - 40, y - 40, bx + 40, y + 40], fill=A(GOLD if hl is None else UP, a))
            C.t((bx, y + 2), "ABC"[i], 44, INK, a, shadow=False)
            nmi, nsz = fitname(C, names[i], 56, 450)
            C.t((C.l + 130 if en else C.r - 130, y), nmi, nsz, WHITE, a, anchor="lm" if en else "rm")
            if hl:
                C.t((C.r - 30 if en else C.l + 40, y), f"+{s['change']:.1f}%", 56, UP, 1, anchor="rm" if en else "lm")

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 560), S("QUICK QUESTION", "سؤال سريع"), 70, GOLD, t, 0.0)
        slam(C, (cx, 680), q, 64, WHITE, t, 0.3, maxw=820)
        options(C, t)

    def s1(C, t, d):
        cx = C.cx
        C.t((cx, 560), q, C.fit(q, 60, 820), WHITE, 1)
        options(C, 9)
        k = clamp(t / d)
        r, y = 80, 680
        C.d.ellipse([cx - r, y - r, cx + r, y + r], outline=(255, 255, 255, 50), width=12)
        C.d.arc([cx - r, y - r, cx + r, y + r], -90, -90 + 360 * (1 - (k * 3) % 1), fill=A(GOLD, 1), width=12)
        C.t((cx, y + 4), str(max(1, 3 - int(k * 3))), 90, GOLD, 1, shadow=False)

    def s2(C, t, d):
        slam(C, (C.cx, 580), S("THE ANSWER", "الإجابة"), 90, UP, t, 0.0)
        options(C, t, True, 0.3)
        burst(C, C.r - 60 if en else C.l + 60, 820 + opts.index(win) * 170, t, 0.35)

    letters = "ABC"
    lines = [(S(f"Quick question: {q[0].lower() + q[1:]} {names[0]}, {names[1]}, or {names[2]}?",
                f"سؤال سريع: {q} {names[0]}، ولا {names[1]}، ولا {names[2]}؟"), s0, [(0, "hit"), (None, "pop")]),
             (S("Think fast. Three, two, one.", "فكر بسرعة. تلاتة، اتنين، واحد."), s1, [(0.0, "tick"), (None, "tick")]),
             (S(f"The answer is {letters[opts.index(win)]}: {nm(win)}, up {p2(win['change'])}.",
                f"الإجابة: {nm(win, 'ar')}، طالع {pa(win['change'])}."), s2, [(0.3, "ding")])]
    if lo:
        def s3(C, t, d):
            cx = C.cx
            slam(C, (cx, 600), S("AND THE BIGGEST DROP?", "وأكتر سهم نزل؟"), 76, WHITE, t, 0.0, maxw=820)
            a = ease((t - 0.3) * 3)
            C.card([C.l, 700, C.r, 1180], a, DOWN)
            name = nm(lo, lang, 3)
            C.t((cx, 830), name, C.fit(name, 58, 760), WHITE, a)
            C.t((cx, 1010), f"{lo['change'] * ease((t - 0.4) / 1.0):.1f}%", 150, DOWN, a)
        lines.append((S(f"And the biggest drop {S.today}: {nm(lo)}, down {p2(lo['change'])}.",
                        f"وأكتر سهم نزل {S.today}: {nm(lo, 'ar')}، نازل {pa(lo['change'])}."), s3, [(0.3, "buzz")]))
    return dict(lines=lines, mood=1, tag=(S("QUIZ", "سؤال اليوم"), GOLD), kind="quiz")


STYLES = {"twist": style_twist, "top5": style_top5, "chart": style_chart, "money": style_money, "quiz": style_quiz}
ORDER = ["twist", "top5", "chart", "money", "quiz"]
# Mr Samra, 21 Dec 2026: the close Short rotates through the 5 styles by weekday (EGX trades Sunday to Thursday),
# the open Short is two styles further on, so the same day never shows one style twice and each runs twice a week.
CLOSE_BY_DAY = {6: "twist", 0: "top5", 1: "chart", 2: "money", 3: "quiz"}     # Python weekday: Monday = 0, Sunday = 6


WEEK_STYLES = {"week1": "twist", "week2": "top5", "week3": "chart"}      # Saturday: the weekly review's own three Shorts


def close_lines(F, S):
    """23 Dec 2026 (Mr Samra): the close Short always starts with how the market closed today, whatever the weekday's
    style: the EGX30's close, then how many stocks rose and fell. Its first sentence is also the cover and the title."""
    up, en, br = F["chg"] >= 0, S.en, F["br"]
    c = UP if up else DOWN
    pc = f"{abs(F['chg']):.2f}"

    def s_close(C, t, d):
        cx = C.cx
        slam(C, (cx, 580), S("TODAY'S CLOSE", "قفلة النهارده"), 92, GOLD, t, 0.0, maxw=820)
        C.t((cx, 700), "EGX30", 64, MUTED, ease(t * 3), w="b")
        C.t((cx, 840), fmt(count(F["prev"], F["close"], t, 0.1, 1.2)), 200, WHITE, ease(t * 3))
        s = f"{F['chg']:+.2f}%"
        half = C.tw(s, 130) / 2
        slam(C, (cx + 50, 1020), s, 130, c, t, 0.5, maxw=680)
        C.arrow(cx + 50 - half - 60, 1020, up, c, ease((t - 0.5) * 3), s=40)
        C.pill(cx, 1170, S(f"{F['pts']:+,.0f} POINTS", f"{F['pts']:+,.0f} نقطة"), 50, c, ease((t - 0.8) * 3), ring=motion.pulse(t))

    def s_br(C, t, d):
        cx = C.cx
        slam(C, (cx, 580), S("RISERS AND FALLERS", "مين طلع ومين نزل"), 76, WHITE, t, 0.0, maxw=820)
        mxv = max(br["up"], br["down"]) or 1
        for i, (lab, v, cc) in enumerate(((S("STOCKS UP", "أسهم طلعت"), br["up"], UP), (S("STOCKS DOWN", "أسهم نزلت"), br["down"], DOWN))):
            y = 790 + i * 260
            a = ease((t - 0.3 - i * 0.4) * 3)
            C.card([C.l, y - 105, C.r, y + 105], a, cc)
            C.t((C.l + 50 if en else C.r - 50, y - 40), lab, 44, WHITE, a, w="b", anchor="lm" if en else "rm", shadow=False)
            hbar(C, C.l + 50 if en else C.r - 50 - 520, y + 40, 520, v / mxv * ease(t - 0.4 - i * 0.4), cc, a, h=34, rtl=not en)
            C.t((C.r - 40 if en else C.l + 40, y), str(int(count(0, v, t, 0.3 + i * 0.4, 1.0))), 110, cc, a, anchor="rm" if en else "lm")

    more_up = br["up"] > br["down"]
    same = br["up"] == br["down"]
    link = S("And" if same or more_up == up else "But", "و" if same or more_up == up else "بس ")
    return [(S(f"The EGX30 closed at {fmt(F['close'])} points today, {'up' if up else 'down'} {pc}%.",
               f"EGX30 قفل النهارده عند {fmt(F['close'])} نقطة، {'طالع' if up else 'نازل'} {pc} في المية."), s_close, [(0, "hit"), (0.5, "pop")]),
            (S(f"{link} {br['up']} stocks rose while {br['down']} fell.",
               f"{link}{br['up']} سهم طلعوا قصاد {br['down']} سهم نزلوا."), s_br, [(0.3, "pop"), (0.7, "pop")])]


def style_for(D, phase):
    import datetime as dt
    wd = dt.date.fromisoformat(D["session_date"]).weekday()
    base = CLOSE_BY_DAY.get(wd) or ORDER[dt.date.fromisoformat(D["session_date"]).toordinal() % 5]
    if phase == "open":
        base = ORDER[(ORDER.index(base) + 2) % 5]
    return base


def spec_for(D, lang, app, phase, style=None):
    """the finished Short for one app: the day's style (or the next one that has the data it needs), then the
    app's own ending"""
    F = facts(D)
    F["ordinal"] = __import__("datetime").date.fromisoformat(D["session_date"]).toordinal()
    first = style or style_for(D, phase)
    S = Say(lang, phase, F)
    for k in range(5):
        name = ORDER[(ORDER.index(first) + k) % 5]
        try:
            sp = STYLES[name](F, lang, app, phase)
        except Exception as ex:           # today's numbers don't suit this style: the next one takes over, never no video
            print(f"[styles] WARNING {name} can't be used today ({ex!r}): using the next style", flush=True)
            sp = None
        if sp:
            break
    else:
        raise RuntimeError("no style has the data it needs")
    scenes = list(sp["lines"])
    extra = [(x[0], (x[1], x[2], x[3])) for x in extras(F, lang, phase, name)]
    drop = []
    if phase == "close" and name != "twist":      # twist already opens with the day's move and the close
        first2 = close_lines(F, S)
        if name == "money":                       # the day first (close, risers, fallers), then EGP 10,000 this year
            day = [x for k_, x in extra if k_ in ("gainers", "losers")]
            extra = [(k_, x) for k_, x in extra if k_ not in ("gainers", "losers")]
            scenes = first2 + day + scenes[:2]
            drop = [1 + len(day)] if day else []
        else:
            scenes = first2 + scenes
            drop = [1, len(scenes) - 1]           # too long: the style's last scene leaves first, never the close
        sp["tag"] = look.video_tag("close", F, lang)
    pre = sp.get("pre_cta")
    end = ending(app, lang, phase, sp.get("kind", name), F, S)
    if pre:   # the teaching-example note sits with the ending
        line, big, small, icon = cta_scene(app, lang, phase, name, F, S)
        draw_pre = pre[1]
        end[-1] = (pre[0] + " " + line, lambda C, t, d: (draw_pre(C, t, d), cta(C, t, big, small, icon)), [(0, "pop")])
    extra = [x for _, x in extra]
    return dict(name=f"{app}_{name}", style=name, lang=lang, mood=sp["mood"], tag=sp["tag"], scenes=scenes, end=end,
                extra=extra, drop=drop)


# ---------------------------------------------------------------- extra scenes: every Short runs about 58 seconds
# A style that ends early takes some of these (the ones it doesn't already show) until the Short is near 60 s,
# because the channel promises "the market in 60 seconds" (Mr Samra, 21 Dec 2026). render() picks how many.
TARGET, LIMIT = 58.0, 59.4


def rows_scene(S, title, rows, col, fmt_v):
    """a ranked list with bars: rows of (stock, value); fmt_v writes the value"""
    en = S.en
    mx = max(abs(v) for _, v in rows) or 1

    def fn(C, t, d):
        cx = C.cx
        slam(C, (cx, 560), title, 66, WHITE, t, 0.0, maxw=820)
        for i, (st, v) in enumerate(rows):
            y = 720 + i * 190
            at = 0.3 + i * min(0.9, d / (len(rows) + 1))
            a = ease((t - at) * 3)
            if a <= 0.01:
                continue
            k = ease((t - at) / 0.9)
            C.card([C.l, y - 80, C.r, y + 80], a, col if i == 0 else None, r=28)
            lx = C.l + 70 if en else C.r - 70
            logo(C, lx, y, st["name"], col, a, r=40)
            name = nm(st, S.lang, 2)
            nx = C.l + 135 if en else C.r - 135
            name, nsz = fitname(C, name, 42, 400, "b")
            C.t((nx, y - 24), name, nsz, WHITE, a, w="b", anchor="lm" if en else "rm", shadow=False)
            hbar(C, nx if en else nx - 420, y + 30, 420, abs(v) / mx * k, col, a, h=22, rtl=not en)
            C.t((C.r - 26 if en else C.l + 26, y), fmt_v(v * k), 48, col, a, anchor="rm" if en else "lm", shadow=False)
    return fn


def extras(F, lang, phase, style):
    """extra scenes, in the order they are added; none repeats what the style already shows"""
    S = Say(lang, phase, F)
    e, out = F["e"], []
    g, lo, mt = F["g"][:3], F["l"][:3], F["mt"][:3]
    if style != "top5" and len(g) >= 3:
        line = S("The biggest risers " + S.today + ": " + ", ".join(f"{nm(x)} up {p2(x['change'])}" for x in g) + ".",
                 "أكتر الأسهم طلوعا " + S.today + ": " + "، و".join(f"{nm(x, 'ar')} {pa(x['change'])}" for x in g) + ".")
        out.append(("gainers", line, rows_scene(S, S("BIGGEST RISERS", "أكتر الأسهم طلوعا"), [(x, x["change"]) for x in g], UP,
                                                lambda v: f"+{v:.1f}%"), [(0.3, "pop"), (1.2, "pop"), (2.1, "pop")]))
    if len(lo) >= 3:
        line = S("The biggest fallers: " + ", ".join(f"{nm(x)} down {p2(x['change'])}" for x in lo) + ".",
                 "وأكتر الأسهم نزولا: " + "، و".join(f"{nm(x, 'ar')} {pa(x['change'])}" for x in lo) + ".")
        out.append(("losers", line, rows_scene(S, S("BIGGEST FALLERS", "أكتر الأسهم نزولا"), [(x, x["change"]) for x in lo], DOWN,
                                               lambda v: f"{v:.1f}%"), [(0.3, "buzz")]))
    if style != "twist" and len(mt) >= 3:
        mv = lambda x: f"{x['Value.Traded'] / 1e6:,.0f}"
        line = S("Where the money went" + (" on " + S.last if S.week else "") + ": " + ", ".join(f"{nm(x)}, {mv(x)} million pounds" for x in mt) + ".",
                 "الفلوس راحت فين" + (" يوم " + S.last if S.week else "") + ": " + "، و".join(f"{nm(x, 'ar')} {mv(x)} مليون جنيه" for x in mt) + ".")
        out.append(("traded", line, rows_scene(S, S("MOST TRADED " + S.last.upper(), "الأكثر تداولا " + S.last) if S.week else S("MOST TRADED", "الأكثر تداولا"), [(x, x["Value.Traded"] / 1e6) for x in mt], GOLD,
                                               lambda v: S(f"{v:,.0f}M", f"{v:,.0f} م")), [(0.3, "tick")]))
    w, m = e.get("Perf.W"), e.get("Perf.1M")
    if style not in ("chart", "money") and not S.week and w is not None and m is not None:
        line = S(f"Zoom out: the EGX30 is {'up' if w >= 0 else 'down'} {p2(w)} over the past week, and {'up' if m >= 0 else 'down'} {p2(m)} over the past month.",
                 f"ولو بصينا أبعد: EGX30 {'طالع' if w >= 0 else 'نازل'} {pa(w)} في آخر أسبوع، و{'طالع' if m >= 0 else 'نازل'} {pa(m)} في آخر شهر.")

        def zoom(C, t, d):
            cx = C.cx
            slam(C, (cx, 580), S("ZOOM OUT", "بص أبعد"), 90, GOLD, t, 0.0)
            for i, (lab, v) in enumerate([(S("PAST WEEK", "آخر أسبوع"), w), (S("PAST MONTH", "آخر شهر"), m)]):
                a = ease((t - 0.4 - i * d * 0.4) * 3)
                y = 790 + i * 260
                c = UP if v >= 0 else DOWN
                C.card([C.l, y - 105, C.r, y + 105], a, c)
                C.t((cx, y - 45), lab, 44, MUTED, a, w="b", shadow=False)
                C.t((cx, y + 35), f"{v * ease((t - 0.4 - i * d * 0.4) / 0.9):+.1f}%", 110, c, a)
        out.append(("zoom", line, zoom, [(0.4, "pop"), (None, "pop")]))
    hi = e.get("price_52_week_high")
    if style != "chart" and hi:
        gap = (hi - F["close"]) / hi * 100
        line = S(f"And the EGX30 is {p2(gap)} below its highest level of the past year, {fmt(hi)}.",
                 f"وEGX30 أقل بـ{pa(gap)} من أعلى مستوى ليه في آخر سنة، {fmt(hi)} نقطة.")

        def peak(C, t, d):
            cx = C.cx
            slam(C, (cx, 580), S("FROM THE 1-YEAR HIGH", "من أعلى مستوى في سنة"), 64, WHITE, t, 0.0, maxw=820)
            a = ease((t - 0.3) * 3)
            C.t((cx, 760), f"-{gap * ease((t - 0.3) / 1.0):.1f}%", 170, DOWN if gap > 0.5 else UP, a)
            C.pill(cx, 940, S(f"HIGH {fmt(hi)}", f"الأعلى {fmt(hi)}"), 48, GOLD, ease((t - 0.8) * 3))
            C.pill(cx, 1060, S(f"NOW {fmt(F['close'])}", f"دلوقتي {fmt(F['close'])}"), 48, WHITE, ease((t - 1.1) * 3))
        out.append(("peak", line, peak, [(0.3, "hit")]))
    return out


# ---------------------------------------------------------------- render
def caption_file(pieces, lang, out):
    make.captions_ass(pieces, lang, out)
    txt = out.read_text(encoding="utf-8").splitlines()
    for i, row in enumerate(txt):
        if row.startswith("Style: Cap,"):
            f = row.split(",")
            f[2] = "74" if lang == "en" else "80"
            f[16], f[17] = "8", "0"                       # outline, no drop shadow
            f[19], f[20], f[21] = "150", "150", "470"     # inside x 150-930, bottom of the words at y 1450
            txt[i] = ",".join(f)
        if row.startswith("Dialogue:"):
            row = row.replace("{\\c&H15CCFA&}", "{\\c&H15CCFA&\\fscx115\\fscy115}").replace(
                "{\\c&HFFFFFF&}", "{\\c&HFFFFFF&\\fscx100\\fscy100}")
            if lang != "en":
                head, body = row.split(",,", 1)
                pre, text = body.split(",,", 1)
                row = f"{head},,{pre},,\u200f{text}"
            txt[i] = row
    out.write_text("\n".join(txt) + "\n", encoding="utf-8")


def timeline(durs, pad=0.0):
    """when each scene starts and how long it stays: a short breath between lines, a held ending"""
    starts, slots, T = [], [], 0.0
    n = len(durs)
    for k, d in enumerate(durs):
        sl = d + (0.35 + pad / n if k < n - 1 else 1.4 + pad / n)
        starts.append(T)
        slots.append(sl)
        T += sl
    return starts, slots, T


def fit_length(spec, lang, work, silent):
    """voice the scenes and make the Short about TARGET seconds: add extra scenes while it is short, drop the
    scenes marked optional while it is long, then spread the spare time as small pauses (at most 0.8 s each)
    and a longer held ending (up to 4.5 s)"""
    core, end = list(spec["scenes"]), list(spec.get("end", []))
    extra, drop = list(spec.get("extra", [])), set(spec.get("drop", []))
    n = [0]

    def voice(items):
        jobs = []
        for sc in items:
            n[0] += 1
            jobs.append((make.clean(sc[0]), lang, work / f"l{n[0]}.mp3"))
        ds = make.tts_many(jobs, silent)
        return [j[2] for j in jobs], ds

    cp, cd = voice(core)
    ep, ed = voice(end) if end else ([], [])
    total = lambda: timeline(cd + ed)[2]
    while extra and total() < TARGET - 2.5:
        x = extra.pop(0)
        if total() + make.voice_secs(x[0], lang) + 0.35 > LIMIT:
            continue                                   # clearly too long to fit: try the next one, don't voice it
        xp, xd = voice([x])
        if timeline(cd + xd + ed)[2] > LIMIT:
            continue
        core.append(x), cp.append(xp[0]), cd.append(xd[0])
    for i in sorted(drop, reverse=True):
        if total() <= LIMIT:
            break
        if i < len(core):
            del core[i], cp[i], cd[i]
    while total() / 1.15 > LIMIT and len(core) > 3:      # even a little faster it would pass a minute: the last middle scene goes
        del core[-1], cp[-1], cd[-1]
    scenes, paths, durs = core + end, cp + ep, cd + ed
    T = timeline(durs)[2]
    if T < TARGET:   # spread the spare time: a little more breath between scenes, then a longer ending
        spare = TARGET - T
        per = min(0.8, spare / len(durs))
        gaps = per * (len(durs) - 1)
        last = min(4.5, spare - gaps)
        durs = [d + (per if k < len(durs) - 1 else last) for k, d in enumerate(durs)]
    return scenes, paths, durs


def render(spec, D, out, silent, fname=None):
    """voice, sound, every frame, captions -> OUT/<fname>.mp4 + _cover.jpg + _grid_preview.jpg; returns (video, secs, lines)"""
    import time
    t0 = time.time()
    lang = spec["lang"]
    work = out / f"_w_{spec['name']}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    scenes, paths, durs = fit_length(spec, lang, work, silent)
    spec = dict(spec, scenes=scenes)
    texts = [sc[0] for sc in scenes]
    starts, slots, T = timeline(durs)
    rate = 1.0
    if T > LIMIT:   # still long: say it a little faster (never more than 20%; tests need at most 1%), so it stays a Short
        rate = min(1.2, (sum(durs) + 0.2) / max(1.0, LIMIT - (T - sum(durs))))
        print(f"[styles] {spec['name']}: {T:.1f}s, voice sped up x{rate:.3f} to stay under 60 s", flush=True)
        for pth in paths:
            js = pth.with_suffix(".json")
            js.write_text(json.dumps([[w[0] / rate, w[1] / rate, w[2]] for w in json.loads(js.read_text())], ensure_ascii=False))
        durs = [d / rate for d in durs]
        starts, slots, T = timeline(durs)
    fx = make.VOICE_FX_BY_LANG[lang] + (f",atempo={rate:.4f}" if rate > 1.0 else "")
    voices = [(starts[k], decode(paths[k], fx)) for k in range(len(durs))]
    events = []
    for k, sc in enumerate(scenes):
        if k:
            events.append((starts[k] - 0.15, "whoosh"))
        for at, name in sc[2]:
            events.append((starts[k] + (slots[k] * 0.5 if at is None else at), name))
    audio = work / "mix.wav"
    mix(T, voices, events, spec["mood"], audio)
    ass = work / "c.ass"
    caption_file([(starts[k], paths[k].with_suffix(".json"), make.clean(texts[k])) for k in range(len(durs))], lang, ass)
    bg = motion.LiveBG(spec["mood"], facts(D)["hist"], seed=len(spec["name"]))
    hdr = spec.get("header") or look.header_layer(lang, D, *spec["tag"])   # the intros bring their own (no date)
    fname = fname or spec['name']
    video = out / f"{fname}.mp4"
    cmd = [make.ff(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", str(audio), "-filter_complex",
           f"[0:v]ass=filename='{ass}':fontsdir='{make.FONTS_DIR}',format=yuv420p[v]", "-map", "[v]", "-map", "1:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-tune", "animation", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{T:.3f}", str(video)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(T * FPS)
    segs = list(range(len(slots)))
    cover = None
    for f in range(n):
        gt = f / FPS
        k = max(i for i in range(len(starts)) if starts[i] <= gt + 1e-9)
        t = gt - starts[k]
        d = slots[k]
        base = bg.frame(gt)
        base.paste(hdr, (0, 0), hdr)
        C = look.Canvas(lang, "", base.copy())
        spec["scenes"][k][1](C, t if f else d * 0.9, d)      # frame 0 = the cover: the hook fully drawn
        img = C.ov
        leave = clamp((t - (d - 0.2)) / 0.2) if k < len(slots) - 1 else 0
        if leave > 0:
            img = Image.blend(img, base, motion.ease_io(leave))
        motion.progress(img, segs, k, t / d, clamp(gt - 0.8) if gt > 0 else 0)
        motion.sweep(img, clamp(t / 0.35) if k else 0)
        if f == 0:
            cover = img.copy()
        p.stdin.write(img.tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed")
    cover.save(out / f"{fname}_cover.jpg", quality=93)
    cover.crop((0, motion.GRID_TOP, W, motion.GRID_BOTTOM)).save(out / f"{fname}_grid_preview.jpg", quality=90)   # what the 3:4 profile grid shows
    shutil.rmtree(work, ignore_errors=True)
    print(f"[styles] {fname}: {T:.1f}s video in {time.time() - t0:.0f}s", flush=True)
    return video, T, texts


def main():
    args = sys.argv[1:]
    data, out = Path(args[0]).resolve(), Path(args[1]).resolve()
    silent = "--silent" in args
    langs = [args[args.index("--lang") + 1]] if "--lang" in args else ["en", "ar"]
    skip = {args[i + 1] for i, a in enumerate(args) if a in ("--lang", "--app")}
    only = [a for a in args[2:] if not a.startswith("--") and a not in skip] or ORDER
    out.mkdir(parents=True, exist_ok=True)
    D = json.loads(data.read_text())
    apps = {"en": ["tiktok", "instagram", "youtube"], "ar": ["facebook", "youtube"]}
    if "--app" in args:
        apps = {k: [args[args.index("--app") + 1]] for k in apps}
    for st in only:
        for lang in langs:
            for app in apps[lang]:
                sp = spec_for(D, lang, app, D.get("phase") or "close", st)
                render(sp, D, out, silent, f"{app}_{lang}_{sp['style']}")


if __name__ == "__main__":
    main()
