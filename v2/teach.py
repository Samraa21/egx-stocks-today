"""The lesson, money and Friday explainer Shorts in the new look (moving background, animated cards, music, sound
effects, popping captions). Same words as before (shorts2.teach_scenes); styles.render makes the video.

Each scene draws on a look.Canvas: p is the entrance (0..1), t the seconds into the scene, so things keep moving.
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anim  # noqa: E402
import look  # noqa: E402
import make  # noqa: E402
import motion  # noqa: E402
from intro import A, ease  # noqa: E402
from look import INK, fmt  # noqa: E402

SFX = {"thook": [(0, "hit"), (0.6, "riser")], "tp": [(0.2, "pop"), (0.9, "pop"), (1.6, "pop")],
       "lead": [(0.3, "whoosh"), (1.0, "ding")], "cta": [(0, "pop")], "later": [(0.4, "tick")]}


_TH = {}


def _thumb(path, w, h):
    """the review thumbnail, read once (it is drawn on every frame of the lead scene)"""
    if (path, w, h) not in _TH:
        _TH[(path, w, h)] = Image.open(path).convert("RGBA").resize((w, h))
    return _TH[(path, w, h)]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def draw(kind, app, lang, D, F, C, p, t, thumb):
    """one scene of a lesson, money or explainer Short"""
    en = lang == "en"
    st = lambda i, n: ease(p * (n + 1) - i)                       # fade in, one after another
    bo = lambda i, n: motion.back(p * (n + 1) - i)                # the same, landing with a small bounce
    off = lambda i, n: int(70 * (1 - bo(i, n)))
    puls = motion.pulse(t, 1.6)
    top, bot = C.top, C.b
    cx, wd = C.cx, C.w - 40
    up = F["chg"] >= 0
    col = anim.UP if up else anim.DOWN
    if kind.startswith("recap:"):
        which = kind.split(":")[1]
        L = F["teach"][which]
        bigs = recap_points(L, en, which)
        C.t((cx, top + 60), "QUICK RECAP" if en else "الخلاصة بسرعة", 84, anim.ACC, st(0, 4))
        for j, big in enumerate(bigs):
            a = st(j + 1, 4)
            y = top + 220 + j * 210 + off(j + 1, 4)
            C.card([C.l, y, C.r, y + 170], a, anim.ACC if j == len(bigs) - 1 else None)
            bx = C.l + 70 if en else C.r - 70
            C.d.ellipse([bx - 34, y + 51, bx + 34, y + 119], fill=A(anim.ACC, a))
            C.t((bx, y + 86), str(j + 1), 38, INK, a, shadow=False)
            C.t((cx + (40 if en else -40), y + 85), big, C.fit(big, 60, wd - 170), anim.WHITE, a)
        return
    if kind == "lead":
        a, b = st(0, 2), st(1, 2)
        hd = "FULL REVIEW + TODAY'S LESSON" if en else "المراجعة الكاملة + درس النهارده"
        C.t((cx, top + 50 + off(0, 2)), hd, C.fit(hd, 54, wd), anim.ACC, a)
        tw_ = int(C.w)
        th_ = int(tw_ * 9 / 16)
        y = int(top + 120 + off(0, 2))
        if a > 0.01:
            C.d.rounded_rectangle([C.l - 8, y - 8, C.l + tw_ + 8, y + th_ + 8], 22, fill=A(anim.ACC, a))
            im = _thumb(thumb, tw_, th_)
            m = Image.new("L", (tw_, th_), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, tw_, th_], 16, fill=int(255 * a))
            C.ov.paste(im, (int(C.l), y), m)
            pr = 62 + 5 * math.sin(t * 4)
            px, py = C.l + tw_ / 2, y + th_ / 2
            C.ring(px, py, pr, anim.WHITE, a, puls)
            C.d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(220, 38, 38, int(235 * a)))
            C.d.polygon([(px - 18, py - 28), (px - 18, py + 28), (px + 30, py)], fill=A(anim.WHITE, a))
        where = {"tiktok": "on YouTube · @EGXStocksToday", "instagram": "on YouTube · link in bio",
                 "facebook": "على يوتيوب · @EGXStocksToday",
                 "youtube": "tap the linked video" if en else "دوس على الفيديو المرتبط"}[app]
        C.pill(cx, y + th_ + 95, where, 40, anim.WHITE, b, ring=puls)
        C.t((cx, y + th_ + 210), f"EGX30 {fmt(F['close'])}  {F['chg']:+.2f}%", 50, col, b)
    elif kind.startswith("thook:"):
        a, b = st(0, 3), st(1, 3)
        which = kind.split(":")[1]
        L = F["teach"][which]
        money_ = which != "lesson"
        tag = {"money": ("60-SECOND MONEY LESSON", "درس فلوس في 60 ثانية"), "lesson": ("BEGINNER LESSON", "درس للمبتدئين"),
               "explainer": ("60-SECOND MONEY EXPLAINER", "شرح فلوس في 60 ثانية")}[which][0 if en else 1]
        badge = {"money": "60s", "lesson": "101", "explainer": "60s"}[which]
        rc = anim.ACC if money_ else anim.WHITE
        ry = top + 110 + off(0, 3)
        C.d.ellipse([cx - 92, ry - 92, cx + 92, ry + 92], outline=A(rc, 0.25 * a), width=12)
        if a > 0.01:
            C.d.arc([cx - 92, ry - 92, cx + 92, ry + 92], -90, -90 + 360 * (motion.pulse(t, 3.0) if p >= 1 else 0.75),
                    fill=A(rc, a), width=12)
        C.t((cx, ry + 2), badge, 52 if len(badge) < 4 else 42, rc, a, shadow=False)
        C.pill(cx, top + 300 + off(0, 3), tag, 40, rc, a)
        ttl = L["title_en" if en else "title_ar"]
        C.t((cx, top + 470 + off(1, 3)), ttl, C.fit(ttl, 124, wd), anim.WHITE, b)
        sub = L["sub_en" if en else "sub_ar"]
        C.t((cx, top + 610 + off(2, 3)), sub, C.fit(sub, 54, wd, "b"), anim.ACC, st(2, 3), w="b")
        C.t((cx, bot - 50), ("teaching examples, not advice" if en else "أمثلة للشرح، مش توصية"), 30, anim.MUTED, st(2, 3), w="b")
    elif kind.startswith("tp:"):
        _, which, i = kind.split(":")
        L = F["teach"][which]
        part = L["parts"][int(i)]
        pts = (part[3] if en else part[4])[:3]
        head = {"what": ("WHAT IT IS", "يعني إيه"), "why": ("WHY IT MATTERS", "ليه مهم"),
                "care": ("KEEP IN MIND", "خلي بالك"), "how": ("HOW IT WORKS", "بيشتغل إزاي"),
                "example": ("AN EXAMPLE", "مثال للشرح"), "recap": ("IN SHORT", "الخلاصة")}[part[0]][0 if en else 1]
        ttl = L["title_en" if en else "title_ar"]
        C.t((cx, top + 20), ttl, C.fit(ttl, 44, wd), anim.MUTED, 1, w="b", shadow=False)
        C.t((cx, top + 100), head, C.fit(head, 80, wd), anim.ACC, 1)
        n = len(pts)
        hgt = 230 if n < 3 else 196
        y0 = top + 180
        for j, (big, small) in enumerate(pts):
            a = st(j, n + 0.5)
            y = y0 + j * (hgt + 24) + off(j, n + 0.5)
            hl = anim.ACC if j == n - 1 else None
            C.card([C.l, y, C.r, y + hgt], a, hl)
            bxx = C.l + 70 if en else C.r - 70
            C.d.ellipse([bxx - 34, y + hgt / 2 - 34, bxx + 34, y + hgt / 2 + 34], fill=A(anim.ACC, a))
            C.t((bxx, y + hgt / 2 + 1), str(j + 1), 38, INK, a, shadow=False)
            tx = cx + (40 if en else -40)
            C.t((tx, y + hgt * 0.37), big, C.fit(big, 62, wd - 170), anim.WHITE, a)
            C.t((tx, y + hgt * 0.72), small, C.fit(small, 40, wd - 170, "b"), anim.MUTED, a, w="b", shadow=False)
    elif kind == "later":
        a, b = st(0, 2), st(1, 2)
        C.t((cx, top + 70 + off(0, 2)), "NOT FINAL YET" if en else "لسه مش القفلة", C.fit("NOT FINAL YET", 100, wd), anim.WHITE, a)
        r = 160
        cy = top + 370
        C.ring(cx, cy, r, anim.ACC, a, puls)
        C.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(24, 24, 64, int(200 * a)), outline=A(anim.ACC, a), width=10)
        for h_ in range(12):
            ang = h_ * math.pi / 6
            C.d.line([(cx + (r - 30) * math.sin(ang), cy - (r - 30) * math.cos(ang)),
                      (cx + (r - 14) * math.sin(ang), cy - (r - 14) * math.cos(ang))], fill=A(anim.WHITE, 0.6 * a), width=5)
        ang = t * 2.4
        C.d.line([(cx, cy), (cx + 120 * math.sin(ang), cy - 120 * math.cos(ang))], fill=A(anim.ACC, a), width=10)
        C.d.line([(cx, cy), (cx + 70 * math.sin(ang / 12 + 2.6), cy - 70 * math.cos(ang / 12 + 2.6))], fill=A(anim.WHITE, a), width=12)
        C.d.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=A(anim.WHITE, a))
        C.t((cx, cy + 270 + off(1, 2)), "CLOSE 2:30 PM CAIRO" if en else "القفلة 2:30 الضهر", 62, anim.ACC, b)
        C.t((cx, cy + 360 + off(1, 2)), "closing numbers this afternoon" if en else "أرقام القفلة بعد الضهر", 38, anim.MUTED, b, w="b")
    elif kind.startswith("cta"):
        a, b = st(0, 2), st(1, 2)
        txt = {"tiktok": ("FOLLOW", "for every EGX close"), "instagram": ("SAVE + FOLLOW", f"for {F['next_en']}'s close"),
               "facebook": ("قولنا في الكومنتات", "عايز الدرس الجاي عن إيه؟"),
               "youtube": ("SUBSCRIBE", "for every EGX close") if en else ("اشترك", "عشان ملخص كل جلسة")}[app]
        if kind == "cta_open":
            txt = {"tiktok": ("FOLLOW", "for the open and the close"), "instagram": ("FOLLOW", "for today's close"),
                   "facebook": ("قولنا في الكومنتات", "متوقع تقفل إزاي؟"),
                   "youtube": ("SUBSCRIBE", "for the open and the close") if en else ("اشترك", "الافتتاح والقفلة كل يوم")}[app]
        elif kind in ("cta_lesson", "cta_money", "cta_explainer"):
            w_ = {"cta_money": "money lesson", "cta_lesson": "beginner lesson", "cta_explainer": "explainer"}[kind]
            when = "every Friday" if kind == "cta_explainer" else "every trading day"
            act = {"instagram": "SAVE + FOLLOW", "youtube": "SUBSCRIBE", "tiktok": "FOLLOW + COMMENT"}.get(app, "FOLLOW")
            txt = (act, f"a new {w_} {when}") if en else \
                  (("اشترك" if app == "youtube" else "قولنا في الكومنتات" if app == "facebook" else "تابعنا"),
                   "شرح جديد كل جمعة" if kind == "cta_explainer" else "درس جديد كل يوم تداول")
        iy = top + 140 - abs(math.sin(t * 3.2)) * 26 * (1 if p >= 1 else 0)
        ic = (220, 38, 38) if app == "youtube" else anim.ACC
        C.ring(cx, top + 140, 110, ic, a, puls)
        if app == "instagram":   # bookmark shape: the Save button
            C.d.polygon([(cx - 70, iy - 95), (cx + 70, iy - 95), (cx + 70, iy + 95), (cx, iy + 40), (cx - 70, iy + 95)], fill=A(ic, a))
        elif app == "facebook":  # speech bubble: comment
            C.d.rounded_rectangle([cx - 125, iy - 85, cx + 125, iy + 70], 46, fill=A(ic, a))
            C.d.polygon([(cx - 50, iy + 60), (cx + 10, iy + 60), (cx - 60, iy + 120)], fill=A(ic, a))
            for k_ in (-1, 0, 1):
                C.d.ellipse([cx + k_ * 60 - 14, iy - 22, cx + k_ * 60 + 14, iy + 6], fill=A(INK, a))
        elif app == "youtube":
            C.d.rounded_rectangle([cx - 120, iy - 82, cx + 120, iy + 82], 40, fill=A(ic, a))
            C.d.polygon([(cx - 30, iy - 45), (cx - 30, iy + 45), (cx + 50, iy)], fill=A(anim.WHITE, a))
        else:
            C.d.ellipse([cx - 95, iy - 95, cx + 95, iy + 95], fill=A(ic, a))
            C.d.line([(cx, iy - 48), (cx, iy + 48)], fill=A(INK, a), width=22)
            C.d.line([(cx - 48, iy), (cx + 48, iy)], fill=A(INK, a), width=22)
        C.t((cx, top + 360 + off(0, 2)), txt[0], C.fit(txt[0], 116, wd), anim.WHITE, a)
        C.t((cx, top + 480 + off(0, 2)), txt[1], C.fit(txt[1], 58, wd, "b"), anim.ACC, a, w="b")
        C.pill(cx, top + 620 + off(1, 2), "@EGXStocksToday", 50, anim.WHITE, b, ring=puls)
        C.t((cx, top + 730 + off(1, 2)), "New after every EGX trading session" if en else "جديد بعد كل جلسة تداول",
            32, anim.MUTED, b, w="b", shadow=False)

def scene(kind, app, lang, D, F, thumb):
    """(draw function, sound effects) for one scene, in the shape styles.render takes"""
    fn = lambda C, t, d: draw(kind, app, lang, D, F, C, clamp(t / 0.8), t, thumb)
    key = kind.split(":")[0].split("_")[0]
    return fn, SFX.get(key, SFX["tp"] if key == "recap" else [(0, "pop")])


def recap_points(L, en, which=""):
    """what the recap scene shows: the first point of each part. The Friday explainer loses its later parts to stay
    under a minute, so it recaps its opening points instead of numbers the viewer never saw (25 Dec 2026)."""
    if which == "explainer":
        part = L["parts"][0]
        return [p[0] for p in (part[3] if en else part[4])][:4]
    out = []
    for part in L["parts"]:
        pts = part[3] if en else part[4]
        if pts:
            out.append(pts[0][0])
    return out[:4]


def est(text, lang):
    """about how long the voice takes (only to avoid voicing lines that will be cut)"""
    return make.voice_secs(text, lang) + 0.4


def spec(app, name, lang, scenes, D, F, thumb):
    """a styles.render spec from shorts2.teach_scenes' (kind, line) list: the lesson parts, then the ending (the
    review lead where there is one, and the app's call to action). A short lesson gets a recap scene; a long one
    (the Friday explainer) loses its last parts so the Short stays under 60 seconds."""
    import styles
    which = name.split("_")[0]
    tg = look.video_tag(which, F, lang)
    sc = lambda kind, line: (line, *scene(kind, app, lang, D, F, thumb))
    core = [sc(k, ln) for k, ln in scenes if k not in ("lead",) and not k.startswith("cta")]
    end = [sc(k, ln) for k, ln in scenes if k == "lead" or k.startswith("cta")]
    parts = [i for i, (k, _) in enumerate(s for s in scenes if s[0] != "lead" and not s[0].startswith("cta"))
             if k.startswith("tp:")]
    while len(parts) > 2 and sum(est(x[0], lang) + 0.35 for x in core + end) > styles.LIMIT + 4:
        del core[parts.pop()]                         # far too long: don't even voice the last part
    L = F["teach"][which]
    pts = recap_points(L, lang == "en", which)
    extra = []
    if len(pts) >= 2:
        line = ("Quick recap: " + "; ".join(pts) + ".") if lang == "en" else ("الخلاصة بسرعة: " + "، و".join(pts) + ".")
        if which == "explainer":                      # its own written summary, one whole sentence
            import money
            part = L["parts"][-1]
            line = money.first_sentences(part[1] if lang == "en" else part[2], 1)
        extra.append(sc(f"recap:{which}", line))
    drop = [i for i in parts[2:]]                     # if still over after voicing: the later parts go first
    return dict(name=f"{app}_{name}", style=which, lang=lang, mood=0.0, tag=tg, scenes=core, end=end, extra=extra,
                drop=drop)
