"""Five example Shorts in five different styles (Mr Samra, 21 Dec 2026: "draft 5 video examples ... each different").

Real numbers from the day's data file, the new living background (motion.py), charts and bars that move all the
time, sound effects and a soft beat under the voice, captions that pop word by word, everything inside the
apps' safe area and the 3:4 profile-grid crop.

  1 twist      kinetic numbers: "the EGX30 rose, but most stocks fell" (dot grid of every stock)
  2 top5       leaderboard countdown, #5 to #1, bars racing
  3 chart      chart story: 30 sessions, the 52-week range, a gauge needle
  4 money      "what happened to EGP 10,000": counters, cash stack, bars
  5 quiz       Arabic quiz: guess the top stock, countdown, reveal with confetti

  python v2/drafts.py DATA_JSON OUT_DIR [--silent] [name ...]
"""
import json
import math
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anim  # noqa: E402
import look  # noqa: E402
import make  # noqa: E402
import motion  # noqa: E402
import script  # noqa: E402
from intro import A, font  # noqa: E402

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


def logo(C, x, y, tk, c, a, r=46):
    C.d.ellipse([x - r, y - r, x + r, y + r], fill=A(c, a))
    C.t((x, y + 1), tk[:4], C.fit(tk[:4], 30, r * 1.7), INK, a, shadow=False)


# ---------------------------------------------------------------- the five drafts
def facts(D):
    e = D["indices"]["EGX30"]
    return dict(e=e, close=e["close"], prev=e["close"] - e["change_abs"], chg=e["change"], pts=e["change_abs"],
                br=D["breadth"], g=D["gainers"], l=D["losers"], mt=D["most_traded"],
                hist=[h["close"] for h in D["egx30_history"]][-30:], D=D)


def nm(s, lang="en", w=3):
    """short company name; an all-capitals word like REKAZ is written Rekaz, so the voice says it as a word"""
    n = script.sname(s, lang, w)
    return " ".join(x.title() if len(x) > 3 and x.isalpha() and x.isupper() else x for x in n.split()) if lang == "en" else n


def p2(x):
    return f"{abs(x):.1f}%"


def draft_twist(F):
    e, br = F["e"], F["br"]
    tot = br["up"] + br["down"] + br["flat"]
    up = F["chg"] >= 0
    c = UP if up else DOWN
    cib = F["mt"][0]
    tv = F["D"]["value_traded"]

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 620), "EGX30", 110, WHITE, t, 0.05)
        slam(C, (cx, 790), f"{'▲' if up else '▼'} {F['chg']:+.2f}%", 170, c, t, 0.25, maxw=800)
        if t > d * 0.45:
            k = t - d * 0.45
            C.d.rounded_rectangle([C.l + 40, 930, C.r - 40, 1060], 30, fill=A(DOWN, ease(k * 4)))
            slam(C, (cx, 995), "BUT...", 96, WHITE, t, d * 0.45)
            slam(C, (cx, 1180), f"{br['down']} STOCKS FELL", 92, DOWN, t, d * 0.45 + 0.3, maxw=820)

    def s1(C, t, d):
        cx = C.cx
        C.t((cx, 560), "EGX30 CLOSED AT", 44, MUTED, ease(t * 3), w="b")
        v = count(F["prev"], F["close"], t, 0.1, 1.6)
        C.t((cx, 700), fmt(v), 190, WHITE, ease(t * 3))
        C.pill(cx, 870, f"{F['pts']:+,.0f} POINTS", 52, c, ease((t - 0.8) * 3), ring=motion.pulse(t))
        # the day's range: low to high, with open and close
        lo, hi = e["low"], e["high"]
        x0, x1, y = C.l + 40, C.r - 40, 1110
        a = ease((t - 1.0) * 2)
        C.t((cx, 1010), "TODAY'S RANGE", 32, MUTED, a, w="b", shadow=False)
        C.d.rounded_rectangle([x0, y - 14, x1, y + 14], 14, fill=(255, 255, 255, int(40 * a)))
        pos = lambda v_: x0 + (x1 - x0) * (v_ - lo) / (hi - lo)
        k = ease((t - 1.2) / 1.2)
        xo, xc = pos(e["open"]), pos(F["close"])
        C.d.rounded_rectangle([min(xo, xo + (xc - xo) * k), y - 14, max(xo, xo + (xc - xo) * k), y + 14], 14, fill=A(c, a))
        for v_, lab, cc in ((lo, f"LOW {fmt(lo)}", MUTED), (hi, f"HIGH {fmt(hi)}", MUTED)):
            C.t((pos(v_), y + 60), lab, 28, cc, a, w="b", anchor="lm" if v_ == lo else "rm", shadow=False)
        C.d.ellipse([xo - 16, y - 16, xo + 16, y + 16], fill=A(WHITE, a))
        C.t((xo, y - 50), "OPEN", 26, WHITE, a, w="b", shadow=False)
        if k > 0.98:
            xx = xc
            C.d.ellipse([xx - 20, y - 20, xx + 20, y + 20], fill=A(c, 1))
            C.ring(xx, y, 20, c, 1, motion.pulse(t, 1.2), 4)
            C.t((xx, y - 52), "CLOSE", 26, c, 1, w="b", shadow=False)

    def s2(C, t, d):
        cx = C.cx
        C.t((cx, 545), f"ALL {tot} STOCKS", 64, WHITE, ease(t * 3))
        cols, r = 22, 15
        gx = (C.w - 20) / cols
        order = ["up"] * br["up"] + ["down"] * br["down"] + ["flat"] * br["flat"]
        shown = int(len(order) * ease(t / (d * 0.7)))
        for i, kind in enumerate(order):
            x = C.l + 10 + gx * (i % cols) + gx / 2
            y = 640 + gx * (i // cols) + gx / 2
            if i < shown:
                cc = {"up": UP, "down": DOWN, "flat": FLAT}[kind]
                C.d.ellipse([x - r, y - r, x + r, y + r], fill=A(cc, 1))
            else:
                C.d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, 50), width=2)
        yy = 640 + gx * (math.ceil(tot / cols)) + 75
        a = ease((t - 0.5) * 2)
        for x, n, lab, cc in ((C.l + 130, br["up"], "UP", UP), (cx, br["down"], "DOWN", DOWN), (C.r - 130, br["flat"], "FLAT", FLAT)):
            C.t((x, yy), str(int(count(0, n, t, 0.3, d * 0.7))), 84, cc, a)
            C.t((x, yy + 70), lab, 34, WHITE, a, w="b", shadow=False)

    def s3(C, t, d):
        cx = C.cx
        slam(C, (cx, 570), "WHO HELD IT UP?", 84, WHITE, t, 0.0, maxw=820)
        rows = F["mt"][:5]
        mx = max(s["Value.Traded"] for s in rows)
        for i, s in enumerate(rows):
            y = 720 + i * 120
            a = ease((t - 0.3 - i * 0.15) * 3)
            hl = i == 0
            logo(C, C.l + 50, y, s["name"], GOLD if hl else WHITE, a)
            C.t((C.l + 115, y - 22), nm(s, "en", 2), C.fit(nm(s, "en", 2), 36, 470, "b"), WHITE, a, w="b", anchor="lm", shadow=False)
            g = ease((t - 0.5 - i * 0.15) / 0.9)
            hbar(C, C.l + 115, y + 22, 520, s["Value.Traded"] / mx * g, GOLD if hl else (120, 130, 200), a, h=26)
            C.t((C.r, y), f"{s['Value.Traded'] / 1e6:,.0f}M", 38, GOLD if hl else WHITE, a, anchor="rm", shadow=False)
        C.t((cx, 1330 - 40), f"EGP {tv / 1e9:,.2f} BILLION TRADED TODAY", 34, MUTED, ease((t - 1.2) * 2), w="b", shadow=False)

    def s4(C, t, d):
        cta(C, t, "FOLLOW", "for the close, every trading day", "tiktok")

    cname = nm(cib, "en", 3)
    return dict(name="1_twist_kinetic", lang="en", mood=F["chg"], tag=("TODAY'S CLOSE", c), scenes=[
        (f"The EGX30 went {'up' if up else 'down'} today. But most Egyptian stocks went down.", s0, [(0, "hit")], ),
        (f"It closed at {fmt(F['close'])} points, {'up' if up else 'down'} {fmt(abs(F['pts']))}.", s1, [(0.1, "riser")]),
        (f"But out of {tot} stocks, only {br['up']} rose. {br['down']} fell, and {br['flat']} didn't move.", s2, []),
        (f"So who held the index up? The big names. {cname}, the most traded stock, rose {p2(cib['change'])}.", s3, [(0, "pop")]),
        ("Follow for the close, every trading day.", s4, [(0, "pop")]),
    ])


def cta(C, t, big, small, app, en=True):
    cx = C.cx
    iy = 700 - abs(math.sin(t * 3.2)) * 26
    ic = (220, 38, 38) if app == "youtube" else GOLD
    C.ring(cx, 700, 110, ic, 1, motion.pulse(t))
    if app == "facebook":
        C.d.rounded_rectangle([cx - 125, iy - 85, cx + 125, iy + 70], 46, fill=A(ic, 1))
        C.d.polygon([(cx - 50, iy + 60), (cx + 10, iy + 60), (cx - 60, iy + 120)], fill=A(ic, 1))
        for k_ in (-1, 0, 1):
            C.d.ellipse([cx + k_ * 60 - 14, iy - 22, cx + k_ * 60 + 14, iy + 6], fill=A(INK, 1))
    else:
        C.d.ellipse([cx - 95, iy - 95, cx + 95, iy + 95], fill=A(ic, 1))
        C.d.line([(cx, iy - 48), (cx, iy + 48)], fill=A(INK, 1), width=22)
        C.d.line([(cx - 48, iy), (cx + 48, iy)], fill=A(INK, 1), width=22)
    slam(C, (cx, 900), big, 116, WHITE, t, 0.1, maxw=820)
    C.t((cx, 1010), small, C.fit(small, 56, 820, "b"), GOLD, ease((t - 0.3) * 3), w="b")
    C.pill(cx, 1140, "@EGXStocksToday", 50, WHITE, ease((t - 0.5) * 3), ring=motion.pulse(t))


def draft_top5(F):
    g = F["g"][:5]
    lo = F["l"][0]
    rows = list(reversed(g))       # #5 first
    mx = g[0]["change"]

    def board(C, t, shown, flash_i=None, start=None):
        cx = C.cx
        C.t((cx, 548), "TODAY'S BIGGEST JUMPS", 60, WHITE, 1)
        for rank in range(1, 6):
            s = g[rank - 1]
            y = 650 + (rank - 1) * 145
            on = rank in shown
            a = 1.0
            C.card([C.l, y - 62, C.r, y + 62], a, GOLD if rank == 1 and on else (UP if on else None), r=28)
            C.t((C.l + 62, y), f"#{rank}", 44, GOLD if rank == 1 else WHITE, a, anchor="mm")
            if not on:
                C.t((cx + 40, y), "?", 60, MUTED, a)
                continue
            at = shown[rank]
            k = ease((t - at) / 0.9)
            logo(C, C.l + 140, y, s["name"], UP, ease((t - at) * 3), r=38)
            C.t((C.l + 200, y - 20), nm(s, "en", 2), C.fit(nm(s, "en", 2), 40, 330, "b"), WHITE, ease((t - at) * 3), w="b",
                anchor="lm", shadow=False)
            hbar(C, C.l + 200, y + 28, 420, s["change"] / mx * k, UP, ease((t - at) * 3), h=22)
            C.t((C.r - 24, y), f"+{s['change'] * k:.1f}%", 50, UP, ease((t - at) * 3), anchor="rm", shadow=False)

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 640), "TOP 5", 230, GOLD, t, 0.05)
        slam(C, (cx, 820), "EGYPTIAN STOCKS", 84, WHITE, t, 0.35, maxw=820)
        slam(C, (cx, 920), "THAT JUMPED TODAY", 84, WHITE, t, 0.55, maxw=820)
        if t > d * 0.55:
            C.pill(cx, 1100, f"#1 ROSE OVER {int(mx)}%", 52, UP, ease((t - d * 0.55) * 4), ring=motion.pulse(t))

    def s1(C, t, d):
        board(C, t, {5: 0.1, 4: d * 0.5})

    def s2(C, t, d):
        board(C, t, {5: -9, 4: -9, 3: 0.1, 2: d * 0.5})

    def s3(C, t, d):
        board(C, t, {5: -9, 4: -9, 3: -9, 2: -9, 1: 0.6})
        if t > 0.6:
            burst(C, C.r - 120, 640, t, 0.6)

    def s4(C, t, d):
        cx = C.cx
        slam(C, (cx, 600), "AND THE BIGGEST DROP", 66, WHITE, t, 0.0, maxw=820)
        a = ease((t - 0.3) * 3)
        C.card([C.l, 700, C.r, 1180], a, DOWN)
        logo(C, cx, 800, lo["name"], DOWN, a, r=56)
        C.t((cx, 920), nm(lo, "en", 3), C.fit(nm(lo, "en", 3), 58, 760), WHITE, a)
        C.t((cx, 1060), f"{lo['change'] * ease((t - 0.4) / 1.0):.1f}%", 150, DOWN, a)
        C.d.line([(C.l + 60, 1240), (C.r - 60, 1240)], fill=A(DOWN, 0.3 * a), width=2)

    def s5(C, t, d):
        cta(C, t, "FOLLOW", "and comment a stock to check", "tiktok")

    def line(rk):
        s = g[rk - 1]
        return f"Number {rk}, {nm(s)}, up {p2(s['change'])}."
    return dict(name="2_top5_countdown", lang="en", mood=1, tag=("TOP MOVERS", UP), scenes=[
        (f"These are the 5 Egyptian stocks that jumped the most today. Number one rose over {int(mx)}%.", s0, [(0, "hit")]),
        (f"{line(5)} {line(4)}", s1, [(0.1, "pop"), (None, "pop")]),
        (f"{line(3)} {line(2)}", s2, [(0.1, "pop"), (None, "pop")]),
        (f"And number one: {nm(g[0])}, up {p2(g[0]['change'])}, to {g[0]['close']:.2f} pounds.", s3, [(0, "riser"), (0.6, "ding")]),
        (f"The biggest drop today: {nm(lo)}, down {p2(lo['change'])}.", s4, [(0.3, "buzz")]),
        ("Follow, and comment the stock you want us to check tomorrow.", s5, [(0, "pop")]),
    ])


def draft_chart(F):
    e, h = F["e"], F["hist"]
    lo52, hi52 = e["price_52_week_low"], e["price_52_week_high"]
    pos = (F["close"] - lo52) / (hi52 - lo52)
    ch30 = (h[-1] / h[0] - 1) * 100
    c30 = UP if ch30 >= 0 else DOWN

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 640), "IS THE EGX30", 96, WHITE, t, 0.05, maxw=820)
        slam(C, (cx, 770), "NEAR ITS RECORD?", 96, GOLD, t, 0.35, maxw=820)
        k = ease((t - 0.6) / 1.0)
        look.spark(C, [C.l + 20, 900, C.r - 20, 1240], h, k, ease((t - 0.6) * 3), c30, t)

    def s1(C, t, d):
        cx = C.cx
        C.t((cx, 560), "LAST 30 SESSIONS", 50, WHITE, 1)
        k = ease(t / (d * 0.75))
        look.spark(C, [C.l + 30, 680, C.r - 30, 1120], h, k, 1, c30, t, labels=True)
        a = ease((t - d * 0.75) * 3)
        C.pill(cx, 1230, f"{ch30:+.1f}% IN 30 SESSIONS", 46, c30, a, ring=motion.pulse(t))

    def s2(C, t, d):
        cx = C.cx
        C.t((cx, 560), "ITS 52-WEEK RANGE", 56, WHITE, 1)
        x0, x1, y = C.l + 20, C.r - 20, 900
        k = ease(t / 0.8)
        C.d.rounded_rectangle([x0, y - 24, x0 + (x1 - x0) * k, y + 24], 24, fill=(255, 255, 255, 40))
        for v_, lab, cc, at, side in ((lo52, "LOW", DOWN, 0.5, "l"), (hi52, "HIGH", UP, d * 0.45, "r")):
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
            C.t((xt, y - 75), f"TODAY {fmt(F['close'])}", 40, GOLD, a)

    def s3(C, t, d):
        cx, cy, r = C.cx, 980, 330
        C.t((cx, 560), "WHERE IT IS TODAY", 60, WHITE, 1)
        C.d.arc([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=(255, 255, 255, 40), width=46)
        k = ease((t - 0.2) / 1.6) * pos
        steps = 40
        for i in range(steps):
            f0, f1 = i / steps, (i + 1) / steps
            if f0 > k:
                break
            cc = tuple(int(DOWN[j] + (UP[j] - DOWN[j]) * f0) for j in range(3))
            C.d.arc([cx - r, cy - r, cx + r, cy + r], 180 + 180 * f0, 180 + 180 * min(f1, k) + 0.5, fill=A(cc, 1), width=46)
        ang = math.pi * (1 - k) + 0.04 * math.sin(t * 6) * (1 if k >= pos * 0.99 else 0)
        nx, ny = cx + (r - 70) * math.cos(ang), cy - (r - 70) * math.sin(ang)
        C.d.line([(cx, cy), (nx, ny)], fill=A(WHITE, 1), width=14)
        C.d.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], fill=A(WHITE, 1))
        C.t((cx - r, cy + 60), "LOW", 30, DOWN, 1, w="b", shadow=False)
        C.t((cx + r, cy + 60), "HIGH", 30, UP, 1, w="b", shadow=False)
        C.t((cx, cy + 150), f"{k * 100:.0f}%", 140, GOLD, ease(t * 3))
        C.t((cx, cy + 250), "of the way up its 52-week range", 36, MUTED, ease((t - 0.5) * 3), w="b", shadow=False)

    def s4(C, t, d):
        cx = C.cx
        ytd = e["Perf.YTD"]
        slam(C, (cx, 600), "THIS YEAR SO FAR", 70, WHITE, t, 0.0, maxw=820)
        v = count(0, ytd, t, 0.3, 1.4)
        C.t((cx, 800), f"{v:+.1f}%", 220, UP if ytd >= 0 else DOWN, ease(t * 3))
        for i, (lab, val) in enumerate((("1 WEEK", e["Perf.W"]), ("1 MONTH", e["Perf.1M"]), ("THIS YEAR", ytd))):
            y = 1000 + i * 100
            a = ease((t - 0.8 - i * 0.2) * 3)
            cc = UP if val >= 0 else DOWN
            C.t((C.l + 10, y), lab, 36, WHITE, a, w="b", anchor="lm", shadow=False)
            g = ease((t - 0.9 - i * 0.2) / 0.8)
            hbar(C, C.l + 250, y, 430, abs(val) / 25 * g, cc, a, h=34)
            C.t((C.r, y), f"{val:+.1f}%", 38, cc, a, anchor="rm", shadow=False)

    def s5(C, t, d):
        cta(C, t, "FOLLOW", "the EGX in charts, every day", "tiktok")

    return dict(name="3_chart_story", lang="en", mood=F["chg"], tag=("CHART STORY", GOLD), scenes=[
        ("Is the EGX30 close to its record? Let's look at the chart.", s0, [(0, "hit"), (0.6, "whoosh")]),
        (f"Over the last 30 sessions it went from {fmt(h[0])} to {fmt(h[-1])}, {'up' if ch30 >= 0 else 'down'} {p2(ch30)}.", s1, [(0.2, "riser")]),
        (f"In the last year, its lowest was {fmt(lo52)}, and its highest {fmt(hi52)}.", s2, [(0.5, "pop"), (None, "pop")]),
        (f"Today it sits about {pos * 100:.0f}% of the way up that range.", s3, [(0.2, "riser"), (1.8, "ding")]),
        (f"And this year so far, the EGX30 is {'up' if e['Perf.YTD'] >= 0 else 'down'} {p2(e['Perf.YTD'])}.", s4, [(0.3, "pop")]),
        ("Follow for the EGX in charts, every trading day.", s5, [(0, "pop")]),
    ])


def draft_money(F):
    e = F["e"]
    ytd, m1 = e["Perf.YTD"], e["Perf.1M"]
    now = 10000 * (1 + ytd / 100)
    mo = 10000 * (1 + m1 / 100)

    def stack(C, x, ybase, n, a, c=(34, 197, 94)):
        for i in range(n):
            y = ybase - i * 34
            C.d.rounded_rectangle([x - 230, y - 44, x + 230, y + 4], 10, fill=A(tuple(int(v * (0.75 + 0.25 * (i % 2))) for v in c), a),
                                  outline=A((10, 60, 30), a), width=3)
            C.d.ellipse([x - 30, y - 38, x + 30, y - 4], outline=A((220, 255, 230), a * 0.8), width=3)

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 600), "EGP 10,000", 160, GOLD, t, 0.05, maxw=820)
        slam(C, (cx, 740), "IN THE EGX30", 84, WHITE, t, 0.35)
        slam(C, (cx, 840), "THIS YEAR?", 84, WHITE, t, 0.55)
        stack(C, cx, 1230, int(10 * ease((t - 0.7) / 1.0)), 1)

    def s1(C, t, d):
        cx = C.cx
        C.t((cx, 560), "SINCE 1 JANUARY", 46, MUTED, 1, w="b")
        v = count(10000, now, t, 0.3, 2.0)
        C.t((cx, 690), f"EGP {v:,.0f}", 150, UP, 1)
        C.pill(cx, 840, f"+{ytd:.1f}%", 50, UP, ease((t - 2.0) * 3), ring=motion.pulse(t))
        k = ease((t - 0.3) / 2.0)
        for x, val, lab, cc in ((cx - 200, 10000, "JANUARY", (130, 140, 200)), (cx + 200, 10000 + (now - 10000) * k, "TODAY", UP)):
            hh = 330 * val / now
            C.d.rounded_rectangle([x - 110, 1260 - hh, x + 110, 1260], 22, fill=A(cc, 1))
            C.t((x, 1260 - hh - 40), f"{val:,.0f}", 40, WHITE, 1, shadow=False)
            C.t((x, 1300), lab, 32, WHITE, 1, w="b", shadow=False)
        if k >= 1:
            burst(C, cx + 200, 940, t, 2.3, colors=(UP, GOLD, WHITE))

    def s2(C, t, d):
        cx = C.cx
        slam(C, (cx, 590), "BUT THE LAST MONTH", 76, WHITE, t, 0.0, maxw=820)
        v = count(10000, mo, t, 0.4, 1.6)
        C.t((cx, 760), f"EGP {v:,.0f}", 150, DOWN, ease(t * 3))
        C.pill(cx, 910, f"{m1:.1f}%  ·  −{10000 - mo:,.0f} POUNDS", 44, DOWN, ease((t - 1.8) * 3))
        # falling line
        k = ease((t - 0.4) / 1.6)
        pts = [(C.l + 40 + 740 * i / 20, 1050 + 160 * (i / 20) * k + 20 * math.sin(i * 1.3)) for i in range(21)]
        C.d.line(pts, fill=A(DOWN, 1), width=9, joint="curve")

    def s3(C, t, d):
        cx = C.cx
        slam(C, (cx, 580), "THAT'S THE MARKET", 84, GOLD, t, 0.0, maxw=820)
        for i, (lab, val) in enumerate((("THIS YEAR", ytd), ("LAST MONTH", m1))):
            y = 760 + i * 240
            a = ease((t - 0.3 - i * 0.4) * 3)
            cc = UP if val >= 0 else DOWN
            C.card([C.l, y - 90, C.r, y + 90], a, cc)
            C.t((C.l + 50, y - 30), lab, 40, WHITE, a, w="b", anchor="lm", shadow=False)
            hbar(C, C.l + 50, y + 40, 520, abs(val) / 22 * ease((t - 0.4 - i * 0.4) / 1), cc, a, h=30)
            C.t((C.r - 40, y), f"{val:+.1f}%", 70, cc, a, anchor="rm")
        C.t((cx, 1260), "up a lot this year, down this month", 38, MUTED, ease((t - 1.2) * 3), w="b", shadow=False)

    def s4(C, t, d):
        C.pill(C.cx, 520, "TEACHING EXAMPLE · NOT ADVICE", 34, WHITE, ease(t * 3), outline=True)
        cta(C, t, "SAVE + FOLLOW", "real numbers, every trading day", "instagram")

    return dict(name="4_your_money", lang="en", mood=1, tag=("MONEY", GOLD), scenes=[
        ("What happened to 10,000 pounds in the EGX30 this year?", s0, [(0, "hit"), (0.7, "riser")]),
        (f"If it had followed the EGX30 since the start of the year, it would be about {fmt(round(now, -1))} pounds today.", s1,
         [(0.3, "riser"), (2.3, "ding")]),
        (f"But in the last month alone, it would have lost about {fmt(round(10000 - mo, -1))} pounds.", s2, [(0.4, "buzz")]),
        ("That's the market: up a lot this year, down this month.", s3, [(0.3, "pop"), (0.7, "pop")]),
        ("A teaching example, not advice. Save this, and follow for real numbers every trading day.", s4, [(0, "pop")]),
    ])


def draft_quiz(F):
    g = F["g"]
    lo = F["l"][0]
    win = g[0]
    opts = [g[1], win, g[2]]           # the answer is B
    pa = lambda x: f"{abs(x):.2f} في المية"

    def options(C, t, reveal=None, rv_at=0.0):
        for i, s in enumerate(opts):
            y = 820 + i * 170
            a = ease((t - 0.2 - i * 0.15) * 3) if reveal is None else 1
            right = s is win
            hl = None
            if reveal is not None and t > rv_at:
                hl = UP if right else None
                a = 1 if right else 0.35
            C.card([C.l, y - 70, C.r, y + 70], a, hl, r=30)
            C.d.ellipse([C.r - 100, y - 40, C.r - 20, y + 40], fill=A(GOLD if hl is None else UP, a))
            C.t((C.r - 60, y + 2), "ABC"[i], 44, INK, a, shadow=False)
            name = nm(s, "ar", 3)
            C.t((C.r - 130, y), name, C.fit(name, 56, 560), WHITE, a, anchor="rm")
            if hl:
                C.t((C.l + 40, y), f"+{s['change']:.1f}%", 56, UP, 1, anchor="lm")

    def s0(C, t, d):
        cx = C.cx
        slam(C, (cx, 560), "سؤال سريع", 70, GOLD, t, 0.0)
        slam(C, (cx, 680), "أنهي سهم طلع أكتر النهارده؟", 64, WHITE, t, 0.3, maxw=820)
        options(C, t)

    def s1(C, t, d):
        cx = C.cx
        C.t((cx, 560), "أنهي سهم طلع أكتر النهارده؟", C.fit("أنهي سهم طلع أكتر النهارده؟", 60, 820), WHITE, 1)
        options(C, 9)
        k = clamp(t / d)
        n = 3 - int(k * 3)
        r = 80
        y = 680
        C.d.ellipse([cx - r, y - r, cx + r, y + r], outline=(255, 255, 255, 50), width=12)
        C.d.arc([cx - r, y - r, cx + r, y + r], -90, -90 + 360 * (1 - (k * 3) % 1), fill=A(GOLD, 1), width=12)
        C.t((cx, y + 4), str(max(1, n)), 90, GOLD, 1, shadow=False)

    def s2(C, t, d):
        cx = C.cx
        slam(C, (cx, 580), "الإجابة", 90, UP, t, 0.0)
        options(C, t, True, 0.3)
        burst(C, C.r - 60, 990, t, 0.35)

    def s3(C, t, d):
        cx = C.cx
        slam(C, (cx, 600), "وأكتر سهم نزل؟", 84, WHITE, t, 0.0)
        a = ease((t - 0.3) * 3)
        C.card([C.l, 700, C.r, 1180], a, DOWN)
        C.t((cx, 830), nm(lo, "ar", 3), C.fit(nm(lo, "ar", 3), 58, 760), WHITE, a)
        C.t((cx, 1010), f"{lo['change'] * ease((t - 0.4) / 1.0):.1f}%", 150, DOWN, a)

    def s4(C, t, d):
        cta(C, t, "جاوبت صح؟", "اكتب إجابتك في الكومنتات", "facebook", en=False)

    names = [nm(s, "ar", 3) for s in opts]
    return dict(name="5_quiz_arabic", lang="ar", mood=1, tag=("سؤال اليوم", GOLD), scenes=[
        (f"سؤال سريع: أنهي سهم طلع أكتر النهارده في البورصة المصرية؟ {names[0]}، ولا {names[1]}، ولا {names[2]}؟", s0, [(0, "hit"), (None, "pop")]),
        ("فكر كويس. تلاتة، اتنين، واحد.", s1, [(0.0, "tick"), (None, "tick")]),
        (f"الإجابة: {names[1]}، طلع {pa(win['change'])}.", s2, [(0.3, "ding")]),
        (f"وأكتر سهم نزل النهارده: {nm(lo, 'ar', 3)}، نزل {pa(lo['change'])}.", s3, [(0.3, "buzz")]),
        ("جاوبت صح؟ اكتب في الكومنتات، وتابع الصفحة عشان سؤال جديد كل يوم.", s4, [(0, "pop")]),
    ])


DRAFTS = [draft_twist, draft_top5, draft_chart, draft_money, draft_quiz]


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


def render(spec, D, out, silent):
    import time
    t0 = time.time()
    lang = spec["lang"]
    work = out / f"_w_{spec['name']}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    texts = [s[0] for s in spec["scenes"]]
    durs = make.tts_many([(make.clean(tx), lang, work / f"l{i}.mp3") for i, tx in enumerate(texts)], silent)
    starts, slots, T = [], [], 0.0
    for k, d in enumerate(durs):
        sl = d + (0.35 if k < len(durs) - 1 else 1.4)
        starts.append(T)
        slots.append(sl)
        T += sl
    voices = [(starts[k] + 0.0, decode(work / f"l{k}.mp3", make.VOICE_FX_BY_LANG[lang])) for k in range(len(durs))]
    events = []
    for k, sc in enumerate(spec["scenes"]):
        if k:
            events.append((starts[k] - 0.15, "whoosh"))
        for at, name in sc[2]:
            events.append((starts[k] + (slots[k] * 0.5 if at is None else at), name))
    audio = work / "mix.wav"
    mix(T, voices, events, spec["mood"], audio)
    ass = work / "c.ass"
    caption_file([(starts[k], work / f"l{k}.json", make.clean(texts[k])) for k in range(len(durs))], lang, ass)
    bg = motion.LiveBG(spec["mood"], facts(D)["hist"], seed=len(spec["name"]))
    hdr = look.header_layer(lang, D, *spec["tag"])
    video = out / f"{spec['name']}.mp4"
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
    cover.save(out / f"{spec['name']}_cover.jpg", quality=93)
    cover.crop((0, motion.GRID_TOP, W, motion.GRID_BOTTOM)).save(out / f"{spec['name']}_grid.jpg", quality=90)
    shutil.rmtree(work, ignore_errors=True)
    print(f"[drafts] {spec['name']}: {T:.1f}s video in {time.time() - t0:.0f}s", flush=True)
    return video, T, texts


def main():
    args = sys.argv[1:]
    data, out = Path(args[0]).resolve(), Path(args[1]).resolve()
    silent = "--silent" in args
    only = [a for a in args[2:] if not a.startswith("--")]
    out.mkdir(parents=True, exist_ok=True)
    D = json.loads(data.read_text())
    F = facts(D)
    rep = {}
    for fn in DRAFTS:
        spec = fn(F)
        if only and not any(spec["name"].startswith(o) for o in only):
            continue
        bad = script.banned_hits([s[0] for s in spec["scenes"]])
        if bad:
            raise RuntimeError(f"{spec['name']}: banned words {bad}")
        v, T, texts = render(spec, D, out, silent)
        rep[spec["name"]] = {"secs": round(T, 1), "lines": texts}
    (out / "drafts.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
