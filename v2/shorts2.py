"""Platform Shorts, round 2 preview (Mr Samra, 20 Dec 2026).

Each app gets its own Shorts instead of one cut for all: its own hook, length, call to action, burned-in captions
placed where that app's buttons and text leave room, and a cover for that app. Every Short leads into the day's
session: the EGX30, the movers, then the beginner lesson and the full review on YouTube.

  TikTok    English  fast hook, big captions, "Follow"                      safe area: right 140, bottom 480
  Instagram English  "Save this", cover readable in the 3:4 grid crop        right 120, bottom 420
  Facebook  Arabic   conversational Egyptian, ask for a comment               right 130, bottom 400
  YouTube   EN + AR  points to the linked full review, "Subscribe"           right 130, bottom 380

  python v2/shorts2.py DATA_JSON REVIEW_OUT_DIR OUT_DIR [--silent]
Numbers come only from the day's data file; the lesson example (a P/E of 10) is a fixed teaching number.
"""
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anim  # noqa: E402
import intro  # noqa: E402
import make  # noqa: E402
import money  # noqa: E402
import script  # noqa: E402

W, H, FPS = 1080, 1920, 30
IN = 16
Pic, font, ease, A = intro.Pic, intro.font, intro.ease, intro.A

# left, top, right, bottom zones the app covers with its own buttons and text
SAFE = {"tiktok": (60, 150, 140, 480), "instagram": (60, 220, 120, 420), "facebook": (60, 200, 130, 400),
        "youtube": (60, 180, 130, 380)}
CAP_SIZE = {"tiktok": 86, "instagram": 76, "facebook": 84, "youtube": 78}
APP_NAME = {"tiktok": "TikTok", "instagram": "Instagram", "facebook": "Facebook", "youtube": "YouTube Shorts"}


def fmt(x, d=0):
    return f"{x:,.{d}f}"


def facts(D):
    import datetime as dt
    e = D["indices"]["EGX30"]
    g, l, m = D["gainers"], D["losers"], D["most_traded"][0]
    nm = lambda s, lang: script.sname(s, lang, 3)
    row = lambda s: (s["name"], nm(s, "en"), nm(s, "ar"), s["change"], s["close"])
    gl = [row(s) for s in g[:3]] or [row(m)]
    gl += [gl[-1]] * (3 - len(gl))          # an early session can have fewer than 3 gainers; the open Short uses 1
    ll = [row(s) for s in l[:1]] or [row(m)]
    F = dict(close=e["close"], prev=e["close"] - e["change_abs"], chg=e["change"], pts=e["change_abs"],
             up=D["breadth"]["up"], down=D["breadth"]["down"], hist=[h["close"] for h in D["egx30_history"]][-30:],
             g=gl, l=ll, m=(m["name"], nm(m, "en"), nm(m, "ar"), m["change"], m["Value.Traded"]),
             phase=D.get("phase") or "close", time=D.get("open_time") or "",
             ordinal=dt.date.fromisoformat(D["session_date"]).toordinal(), D=D,
             **days(D), **lesson_names(D))
    F["teach"] = {w: teach_topic(F, w) for w in ("lesson", "money", "explainer")}
    return F


def days(D):
    """the session's weekday and the next trading day (EGX trades Sunday to Thursday), so no Short names a fixed day"""
    import datetime as dt
    d = dt.date.fromisoformat(D["session_date"])
    en = d.strftime("%A")
    ar = script.AR_DAYS[d.weekday()]
    nxt = d + dt.timedelta(days=1)
    while nxt.weekday() in (4, 5):          # Friday, Saturday
        nxt += dt.timedelta(days=1)
    return dict(day_en=en, day_ar=ar, next_en=nxt.strftime("%A"), next_ar=script.AR_DAYS[nxt.weekday()])


def lesson_names(D):
    """the beginner lesson that is in today's full review (data.json "lesson"), named the way the review says it"""
    try:
        import extra
        T = extra.TOPICS[D["lesson"]]
        return dict(les_en=T["en"], les_ar=T["ar"])
    except Exception:
        return dict(les_en="", les_ar="")


def _v(F, opts):
    """one of several wordings, picked by the session date, so the same kind of Short doesn't open the same way
    every day (YouTube's repetitive-content rule, Mr Samra 21 Dec 2026)"""
    return opts[F["ordinal"] % len(opts)]


def teach_topic(F, which):
    """the lesson Short (today's review lesson, extra.TOPICS) or the money Short (money.TOPICS), in one shape"""
    import money
    if which == "explainer":
        k = F["D"].get("explainer")
        if k not in money.EX_BY_KEY:
            return None
        T = money.EX_BY_KEY[k]
        return {"key": k, "name_en": T["en"], "name_ar": T["ar"], "title_en": T["title_en"], "title_ar": T["title_ar"],
                "sub_en": T["sub_en"], "sub_ar": T["sub_ar"], "hook_en": T["hook_en"], "hook_ar": T["hook_ar"],
                "parts": T["parts"]}
    if which == "money":
        T = money.for_day(F["D"])
        return {"key": T["key"], "name_en": T["en"], "name_ar": T["ar"], "title_en": T["title_en"], "title_ar": T["title_ar"],
                "sub_en": T["sub_en"], "sub_ar": T["sub_ar"], "hook_en": T["hook_en"], "hook_ar": T["hook_ar"],
                "parts": T["parts"]}
    import extra
    key = F["D"].get("lesson") if F["D"].get("lesson") in extra.TOPICS else "pe"
    T, ar = extra.TOPICS[key], money.MARKET_AR[key]
    fs = money.first_sentences
    return {"key": key, "name_en": T["en"], "name_ar": T["ar"], "title_en": T["title"], "title_ar": ar[0],
            "sub_en": T["sub"], "sub_ar": ar[1], "hook_en": T["hook_en"], "hook_ar": T["hook_ar"],
            "parts": [("what", T["what_en"], T["what_ar"], T["points"], ar[2]),
                      ("why", fs(T["why_en"], 2), fs(T["why_ar"], 2), T["why_points"], ar[3]),
                      ("care", fs(T["careful_en"], 1), fs(T["careful_ar"], 1), T["careful_points"], ar[4])]}


def teach_scenes(F, which, lang, lead, cta, app):
    L = F["teach"][which]
    en = lang == "en"
    if which == "explainer":
        intro = _v(F, ["Money explained in 2 minutes: {n}.", "Two minutes on {n}.", "Let's explain {n}."] if en else
                   ["شرح فلوس في دقيقتين: {n}.", "دقيقتين عن {n}.", "تعالى نشرح {n}."])
    elif which == "money":
        intro = _v(F, ["60-second money lesson: {n}.", "Money in 60 seconds: {n}.", "One minute on {n}."] if en else
                   ["درس فلوس في 60 ثانية: {n}.", "الفلوس في دقيقة: {n}.", "دقيقة واحدة عن {n}."])
    else:
        intro = _v(F, ["Beginner lesson: {n}.", "Today's market lesson: {n}.", "Quick market lesson: {n}."] if en else
                   ["درس النهارده للمبتدئين: {n}.", "درس البورصة النهارده: {n}.", "درس سريع في البورصة: {n}."])
    intro = intro.format(n=L["name_en" if en else "name_ar"])
    sc = [(f"thook:{which}", intro + " " + L["hook_en" if en else "hook_ar"])]
    for i, part in enumerate(L["parts"]):
        sc.append((f"tp:{which}:{i}", part[1] if en else part[2]))
    return sc + ([("lead", lead)] if lead else []) + [(cta, _cta_line(F, which, lang, app))]


def _cta_line(F, which, lang, app):
    """each app's own ending: TikTok follow + comment, Instagram save + follow, Facebook comment, YouTube subscribe"""
    w = {"lesson": "beginner lesson", "money": "money lesson", "explainer": "money explainer"}[which]
    if lang == "en":
        return {"tiktok": f"Follow for a new {w} every trading day, and comment what we should explain next.",
                "instagram": f"Save this for later, and follow for a new {w} every trading day.",
                "youtube": f"Subscribe for a new {w} every trading day." if which != "explainer" else
                           "Subscribe for a new money explainer every Friday."}[app]
    return {"facebook": "اكتب في الكومنتات: عايز الدرس الجاي عن إيه؟ وتابع الصفحة عشان درس جديد كل يوم تداول."
                        if which != "explainer" else "اكتب في الكومنتات: عايز نشرح إيه الجمعة الجاية؟ وتابع الصفحة.",
            "youtube": "اشترك عشان يوصلك درس جديد كل يوم تداول." if which != "explainer" else
                       "اشترك عشان يوصلك شرح جديد كل جمعة."}[app]


def scripts(F):
    """(visual, written line) per scene, for every Short. Written lines keep digits; speak.py makes them sayable."""
    c, pt = fmt(F["close"]), fmt(F["pts"])
    g0, g1, g2, l0, mm = F["g"][0], F["g"][1], F["g"][2], F["l"][0], F["m"]
    p = lambda x: f"{abs(x):.2f}%"
    pa = lambda x: f"{abs(x):.2f} في المية"      # Arabic captions: words, not "%" (the sign flips sides in right-to-left text)
    cha = pa(F["chg"])
    mv = f"{F['m'][4] / 1e6:,.0f}"
    up = F["chg"] >= 0
    chs = f"{abs(F['chg']):.2f}%"
    ptsa = fmt(abs(F["pts"]))
    mvd = lambda x: f"{'up' if x >= 0 else 'down'} {p(x)}"
    mva = lambda x: f"{'وطالع' if x >= 0 else 'ونازل'} {pa(x)}"
    if F["phase"] == "explainer":
        cta = "cta_explainer"
        return {("tiktok", "explainer"): ("en", teach_scenes(F, "explainer", "en", None, cta, "tiktok")),
                ("instagram", "explainer"): ("en", teach_scenes(F, "explainer", "en", None, cta, "instagram")),
                ("facebook", "explainer"): ("ar", teach_scenes(F, "explainer", "ar", None, cta, "facebook")),
                ("youtube", "explainer_en"): ("en", teach_scenes(F, "explainer", "en", None, cta, "youtube")),
                ("youtube", "explainer_ar"): ("ar", teach_scenes(F, "explainer", "ar", None, cta, "youtube"))}
    if F["phase"] == "open":
        tm = F["time"]
        hh, mi = (tm.split(":") + ["0"])[:2]
        tm_ar = f"{int(hh)} و{int(mi)} دقيقة" if int(mi) else f"{int(hh)}"   # said as words, not "10:40"
        hook_en = _v(F, [f"The EGX30 opened {'higher' if up else 'lower'} this {F['day_en']}.",
                         f"First hour on the EGX: the EGX30 is {'up' if up else 'down'} {chs}.",
                         f"Here's how the Egyptian market started {F['day_en']}."])
        hook_ar = _v(F, [f"البورصة فتحت {'طالعة' if up else 'نازلة'} النهارده.",
                         f"أول ساعة في البورصة: EGX30 {'طالع' if up else 'نازل'} {cha}.",
                         f"تعالى نشوف البورصة المصرية بدأت يوم {F['day_ar']} إزاي."])
        idx_en = f"At {tm} Cairo time, the EGX30 is at {c}, {'up' if up else 'down'} {chs} from the last close."
        idx_ar = f"الساعة {tm_ar} بتوقيت القاهرة، EGX30 عند {c} نقطة، {'طالع' if up else 'نازل'} {cha} عن آخر قفلة."
        more_up = F["up"] >= F["down"]
        br_en = f"So far, {F['up']} stocks are up and {F['down']} are down."
        br_ar = f"لحد دلوقتي، {F['up']} سهم طالعين و{F['down']} نازلين."
        mov_en = f"Early leader: {g0[1]}, up {p(g0[3])}. Biggest early drop: {l0[1]}, down {p(l0[3])}."
        mov_ar = f"أكتر سهم طالع لحد دلوقتي {g0[2]} {pa(g0[3])}، وأكتر سهم نازل {l0[2]} {pa(l0[3])}."
        close_en = "Prices can still change before the 2:30 close. The closing numbers come this afternoon."
        close_ar = "الأسعار لسه ممكن تتغير قبل القفلة الساعة اتنين ونص. وأرقام القفلة جاية بعد الضهر."
        base_en = [("hook", hook_en), ("index", idx_en), ("breadth", br_en), ("movers", mov_en), ("later", close_en)]
        base_ar = [("hook", hook_ar), ("index", idx_ar), ("breadth", br_ar), ("movers", mov_ar), ("later", close_ar)]
        return {
            ("tiktok", "open"): ("en", base_en + [("cta_open", "Follow for the close later today, and comment where you think it ends.")]),
            ("instagram", "open"): ("en", base_en + [("cta_open", "Follow so you get the close later today.")]),
            ("facebook", "open"): ("ar", base_ar + [("cta_open", "قولنا في الكومنتات: متوقع البورصة تقفل إزاي النهارده؟")]),
            ("youtube", "open_en"): ("en", base_en + [("cta_open", "Subscribe for the open and the close, every trading day.")]),
            ("youtube", "open_ar"): ("ar", base_ar + [("cta_open", "اشترك عشان يوصلك الافتتاح والقفلة كل يوم تداول.")]),
        }
    cross_up = F["close"] >= 50000 > F["prev"]
    hook_en = ("The EGX30 is back above 50,000." if cross_up else
               _v(F, [f"The EGX30 {'rose' if up else 'fell'} {chs} today.",
                      f"EGX30 today: {'up' if up else 'down'} {chs} to {c}.",
                      f"{F['day_en']} on the EGX: the EGX30 {'rose' if up else 'fell'} {chs}."]))
    idx_en = f"It {'rose' if up else 'fell'} {chs} today to close at {c}, {'up' if up else 'down'} {ptsa} points."
    if F["down"] > F["up"]:
        br_en = f"{'But more' if up else 'And more'} stocks fell than rose: {F['up']} up, {F['down']} down."
    else:
        br_en = f"{'And more' if up else 'But more'} stocks rose than fell: {F['up']} up, {F['down']} down."
    les_en = F["teach"]["lesson"]["name_en"]
    les_ar = F["teach"]["lesson"]["name_ar"]
    hook_ar = ("البورصة المصرية رجعت فوق الخمسين ألف نقطة النهارده!" if cross_up
               else _v(F, [f"EGX30 {'طلع' if up else 'نزل'} {cha} النهارده.",
                           f"البورصة النهارده: EGX30 {'طالع' if up else 'نازل'} {cha}.",
                           f"جلسة {F['day_ar']}: EGX30 {'طلع' if up else 'نزل'} {cha}."]))
    idx_ar = f"EGX30 {'طلع' if up else 'نزل'} {cha} وقفل عند {c} نقطة، {'بزيادة' if up else 'بتراجع'} {ptsa} نقطة."
    if F["down"] > F["up"]:
        br_ar = f"{'بس خلي بالك' if up else 'وكمان'}: الأسهم اللي نزلت أكتر من اللي طلعت، {F['up']} سهم طلعوا و{F['down']} نزلوا."
    else:
        br_ar = f"{'والأسهم اللي طلعت' if up else 'بس الأسهم اللي طلعت'} أكتر من اللي نزلت، {F['up']} سهم طلعوا و{F['down']} نزلوا."
    lead_en = f"Today the EGX30 closed at {c}, {mvd(F['chg'])}. The full review is on our YouTube."
    lead_ig = f"Today the EGX30 closed at {c}, {mvd(F['chg'])}. Full review on YouTube, link in bio."
    lead_yt = f"Today the EGX30 closed at {c}, {mvd(F['chg'])}. The full review is in the linked video."
    lead_ar = f"والنهارده EGX30 قفل عند {c} نقطة، {'طالع' if up else 'نازل'} {cha}. المراجعة الكاملة على يوتيوب."
    lead_yar = f"والنهارده EGX30 قفل عند {c} نقطة، {'طالع' if up else 'نازل'} {cha}. المراجعة الكاملة في الفيديو المرتبط."
    S = {
        ("tiktok", "close"): ("en", [("hook", hook_en), ("index", idx_en), ("breadth", br_en),
                                     ("movers", f"Top gainer: {g0[1]}, up {p(g0[3])}. Top loser: {l0[1]}, down {p(l0[3])}."),
                                     ("lead", f"Today's beginner lesson, {les_en}, is in the full review on YouTube."),
                                     ("cta", "Follow for every EGX close, and comment the stock you want us to cover next.")]),
        ("instagram", "close"): ("en", [("datehook", f"{F['day_en']}'s EGX close, the quick version."),
                                        ("index", f"The EGX30 {'rose' if up else 'fell'} {chs} to {c} points."),
                                        ("movers2", f"{g0[1]} led the gainers, up {p(g0[3])}. {g1[1]} rose {p(g1[3])}."),
                                        ("money", f"The most traded stock was {mm[1]}, with {mv} million pounds, {mvd(mm[3])}."),
                                        ("lead", f"And today's beginner lesson, {les_en}, is in the full review on YouTube, link in bio."),
                                        ("cta", f"Save this, and follow for {F['next_en']}'s close.")]),
        ("facebook", "close"): ("ar", [("hook", hook_ar), ("index", idx_ar), ("breadth", br_ar),
                                       ("movers", f"أكتر سهم طلع {g0[2]} {pa(g0[3])}، وأكتر سهم نزل {l0[2]} {pa(l0[3])}."),
                                       ("lead", f"ودرس النهارده للمبتدئين عن {les_ar}، في المراجعة الكاملة على يوتيوب."),
                                       ("cta", "قولنا في الكومنتات: عايز درس بكره عن إيه؟ وتابع الصفحة عشان ملخص البورصة كل يوم.")]),
        ("youtube", "close_en"): ("en", [("hook", f"{hook_en[:-1]}. Here's {F['day_en']} in under a minute."), ("index", idx_en),
                                         ("breadth", br_en),
                                         ("movers3", f"The top gainers were {g0[1]}, up {p(g0[3])}, {g1[1]}, up {p(g1[3])}, and {g2[1]}, up {p(g2[3])}."),
                                         ("money", f"The most traded stock was {mm[1]}, with {mv} million pounds, {mvd(mm[3])}."),
                                         ("lead", f"Tap the linked video for the full review, with today's beginner lesson on {les_en}."),
                                         ("cta", "Subscribe for every EGX close.")]),
        ("youtube", "close_ar"): ("ar", [("hook", (f"EGX30 رجع فوق الخمسين ألف نقطة. ودي جلسة {F['day_ar']} في أقل من دقيقة."
                                          if cross_up else hook_ar)), ("index", idx_ar), ("breadth", br_ar),
                                         ("movers3", f"أكتر الأسهم طلوعا: {g0[2]} {pa(g0[3])}، و{g1[2]} {pa(g1[3])}، و{g2[2]} {pa(g2[3])}."),
                                         ("money", f"وأكتر سهم اتداول كان {mm[2]} بـ{mv} مليون جنيه، {mva(mm[3])}."),
                                         ("lead", f"دوس على الفيديو المرتبط عشان المراجعة الكاملة، وفيها درس النهارده عن {les_ar}."),
                                         ("cta", "اشترك عشان يوصلك ملخص كل جلسة.")]),
    }
    for which in ("lesson", "money"):
        cta = "cta_" + which
        S[("tiktok", which)] = ("en", teach_scenes(F, which, "en", lead_en, cta, "tiktok"))
        S[("instagram", which)] = ("en", teach_scenes(F, which, "en", lead_ig, cta, "instagram"))
        S[("facebook", which)] = ("ar", teach_scenes(F, which, "ar", lead_ar, cta, "facebook"))
        S[("youtube", f"{which}_en")] = ("en", teach_scenes(F, which, "en", lead_yt, cta, "youtube"))
        S[("youtube", f"{which}_ar")] = ("ar", teach_scenes(F, which, "ar", lead_yar, cta, "youtube"))
    return S


# ---------------------------------------------------------------- drawing
class Canvas(Pic):
    def __init__(self, lang, app):
        super().__init__(lang)
        l, t, r, b = SAFE[app]
        self.app, self.l, self.top, self.r, self.b = app, l, t, W - r, H - b
        self.cx = (l + W - r) / 2
        self.w = W - r - l

    def arrow(self, x, y, up, c, a, s=24):
        pts = [(x - s, y + s * 0.7), (x + s, y + s * 0.7), (x, y - s)] if up else [(x - s, y - s * 0.7), (x + s, y - s * 0.7), (x, y + s)]
        self.d.polygon(pts, fill=A(c, a))


def header(C, lang, D):
    y = C.top + 70
    C.t((C.cx, y), "EGX STOCKS TODAY" if lang == "en" else "البورصة المصرية اليوم", 54 if lang == "en" else 60, anim.WHITE)
    C.t((C.cx, y + 62), (script.dlabel(D["session_date"], "en").upper() if lang == "en" else script.dlabel(D["session_date"], "ar")),
        30, anim.ACC, w="b")
    C.t((C.cx, y + 106), "Data only · Not investment advice · AI voice" if lang == "en"
        else "بيانات فقط وليست توصية · صوت بالذكاء الاصطناعي", 24, anim.MUTED, w="b")


def spark(C, box, vals, p, a, color):
    x0, y0, x1, y1 = box
    lo, hi = min(vals), max(vals)
    n = len(vals)
    pts = [(x0 + (x1 - x0) * i / (n - 1), y1 - (y1 - y0) * (v - lo) / (hi - lo or 1)) for i, v in enumerate(vals)]
    k = max(2, int(n * min(1, p * 1.3)))
    C.d.line(pts[:k], fill=A(color, a), width=7, joint="curve")
    if k == n:
        x, y = pts[-1]
        C.d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=A(color, a))


def draw(kind, app, lang, D, F, p, thumb):
    C = Canvas(lang, app)
    header(C, lang, D)
    en = lang == "en"
    st = lambda i, n: ease(p * (n + 1) - i)
    off = lambda a: int(36 * (1 - a))
    top = C.top + 230                       # first free row under the header
    mid = (top + C.b - 230) / 2             # middle of the free area above the captions
    cx, wd = C.cx, C.w - 40
    up = F["chg"] >= 0
    col = anim.UP if up else anim.DOWN
    if kind in ("hook", "datehook"):
        a, b = st(0, 2), st(1, 2)
        if kind == "datehook":
            C.pill(cx, mid - 230 + off(a), f"{F['day_en'].upper()}'S CLOSE" if en else f"قفلة {F['day_ar']}", 44, anim.WHITE, a)
            C.t((cx, mid - 60 + off(a)), "THE QUICK", C.fit("THE QUICK", 130, wd), anim.WHITE, a)
            C.t((cx, mid + 80 + off(a)), "VERSION", C.fit("VERSION", 130, wd), anim.ACC, a)
        else:
            big = "BACK ABOVE" if F["close"] >= 50000 > F["prev"] else ("UP" if up else "DOWN")
            if not en:
                big = "رجعت فوق" if F["close"] >= 50000 > F["prev"] else ("طالعة" if up else "نازلة")
            C.t((cx, mid - 250 + off(a)), "EGX30", 120, anim.WHITE, a)
            C.t((cx, mid - 110 + off(a)), big, C.fit(big, 110, wd), anim.ACC, a)
            num = "50,000" if F["close"] >= 50000 > F["prev"] else fmt(F["close"])
            C.t((cx, mid + 50 + off(a)), num, C.fit(num, 170, wd), anim.WHITE, a)
        C.pill(cx, mid + 240 + off(b), f"{'▲' if en and up else ''}{F['chg']:+.2f}% · {fmt(F['close'])}", 46, col, b)
    elif kind == "qhook":
        a, b = st(0, 2), st(1, 2)
        C.t((cx, mid - 220 + off(a)), "P/E = 10", 170, anim.ACC, a)
        q = "What does it mean?" if en else "يعني إيه؟"
        C.t((cx, mid - 30 + off(a)), q, C.fit(q, 84, wd), anim.WHITE, a)
        C.pill(cx, mid + 150 + off(b), "BEGINNER LESSON" if en else "درس للمبتدئين", 46, anim.WHITE, b)
    elif kind == "savehook":
        a, b = st(0, 3), st(1, 3)
        C.pill(cx, mid - 280 + off(a), "SAVE THIS", 50, anim.ACC, a)
        C.t((cx, mid - 110 + off(a)), "THE P/E RATIO", C.fit("THE P/E RATIO", 116, wd), anim.WHITE, a)
        C.t((cx, mid + 30 + off(b)), "in 3 steps", 80, anim.ACC, b)
        for i in range(3):
            c = st(2 + i * 0.3, 3)
            C.d.ellipse([cx - 150 + i * 110, mid + 160, cx - 90 + i * 110, mid + 220], fill=A(anim.ACC, c))
            C.t((cx - 120 + i * 110, mid + 191), str(i + 1), 36, (12, 12, 24), c)
    elif kind == "index":
        a, b = st(0, 3), st(1, 3)
        C.card([C.l + 20, mid - 380 + off(a), C.r - 20, mid + 330 + off(a)], a, col)
        lab = (("EGX30 · CLOSE" if en else "EGX30 · القفلة") if F["phase"] != "open" else
               (f"EGX30 · {F['time']} CAIRO" if en else f"EGX30 · الساعة {F['time']}"))
        C.t((cx, mid - 310 + off(a)), lab, 40, anim.MUTED, a, w="b")
        v = F["prev"] + (F["close"] - F["prev"]) * ease(min(1, p * 1.6))
        C.t((cx, mid - 185 + off(a)), fmt(v), 150, anim.WHITE, a)
        C.pill(cx, mid - 40 + off(b), f"{F['chg']:+.2f}%   {F['pts']:+,.0f} pts" if en else f"{F['chg']:+.2f}%   {F['pts']:+,.0f} نقطة",
               48, col, b)
        spark(C, [C.l + 80, mid + 60, C.r - 80, mid + 280], F["hist"], p, b, col)
        C.t((cx, mid + 380 + off(b)), "last 30 sessions" if en else "آخر 30 جلسة", 30, anim.MUTED, b, w="b")
    elif kind == "breadth":
        a, b = st(0, 2), st(1, 2)
        tot = F["up"] + F["down"]
        x0, x1 = C.l + 40, C.r - 40
        xm = x0 + (x1 - x0) * F["up"] / tot * min(1, p * 1.5)
        y = mid - 40
        more_up = F["up"] >= F["down"]
        head = ("MORE STOCKS ROSE" if more_up else "MORE STOCKS FELL") if en else ("الأسهم الطالعة أكتر" if more_up else "الأسهم النازلة أكتر")
        C.t((cx, mid - 300 + off(a)), head, C.fit(head, 84, wd), anim.WHITE, a)
        C.d.rounded_rectangle([x0, y, x1, y + 120], 40, fill=A(anim.DOWN, a * 0.9))
        C.d.rounded_rectangle([x0, y, max(x0 + 80, xm), y + 120], 40, fill=A(anim.UP, a))
        C.t((x0 + 20, y + 200), f"{F['up']} UP" if en else f"{F['up']} طالع", 64, anim.UP, b, anchor="lm" if en else "lm")
        C.t((x1 - 20, y + 200), f"{F['down']} DOWN" if en else f"{F['down']} نازل", 64, anim.DOWN, b, anchor="rm")
        agree = more_up == up
        if F["phase"] == "open":
            sub = (f"{'and' if agree else 'even as'} the EGX30 is {'up' if up else 'down'}" if en else
                   f"{'و' if agree else 'مع إن '}EGX30 {'طالع' if up else 'نازل'}")
        else:
            sub = (f"{'and' if agree else 'even as'} the EGX30 {'rose' if up else 'fell'}" if en else
                   f"{'و' if agree else 'مع إن '}EGX30 {'طلع' if up else 'نزل'}")
        C.t((cx, y + 330 + off(b)), sub, 44, anim.MUTED, b, w="b")
    elif kind in ("movers", "movers2", "movers3"):
        rows = (F["g"][:1] + F["l"][:1]) if kind == "movers" else F["g"][:2] if kind == "movers2" else F["g"][:3]
        n = len(rows)
        hgt = 250 if n < 3 else 210
        y0 = mid - (n * hgt + (n - 1) * 30) / 2 - 40
        for i, (tk, ne, na, chg, close) in enumerate(rows):
            a = st(i, n + 1)
            y = y0 + i * (hgt + 30) + off(a)
            c = anim.UP if chg > 0 else anim.DOWN
            C.card([C.l + 20, y, C.r - 20, y + hgt], a, c)
            lab = ("TOP GAINER" if chg > 0 else "TOP LOSER") if en else ("الأكثر ارتفاعا" if chg > 0 else "الأكثر تراجعا")
            if F["phase"] == "open":
                lab = ("EARLY LEADER" if chg > 0 else "EARLY DROP") if en else ("الأعلى لحد دلوقتي" if chg > 0 else "الأقل لحد دلوقتي")
            nm = ne if en else na
            k3 = hgt / 250
            C.t((cx, y + 48 * k3), lab, 32, c, a, w="b")
            C.t((cx, y + 112 * k3), nm, C.fit(nm, 60 if n < 3 else 52, wd - 60), anim.WHITE, a)
            C.t((cx, y + 182 * k3), f"{chg:+.2f}%  ·  EGP {close:,.2f}" if en else f"{chg:+.2f}%  ·  {close:,.2f} جنيه", 44, c, a)
    elif kind == "money":
        a, b = st(0, 2), st(1, 2)
        tk, ne, na, chg, val = F["m"]
        C.t((cx, mid - 330 + off(a)), "WHERE WAS THE MONEY?" if en else "الفلوس راحت فين؟", C.fit("WHERE WAS THE MONEY?", 66, wd), anim.WHITE, a)
        C.card([C.l + 20, mid - 220 + off(a), C.r - 20, mid + 200 + off(a)], a, anim.ACC)
        C.t((cx, mid - 130 + off(a)), "MOST TRADED" if en else "الأكثر تداولا", 34, anim.ACC, a, w="b")
        C.t((cx, mid - 40 + off(a)), ne if en else na, C.fit(ne if en else na, 60, wd - 60), anim.WHITE, a)
        C.t((cx, mid + 70 + off(b)), f"EGP {val / 1e6:,.0f}M traded" if en else f"{val / 1e6:,.0f} مليون جنيه", 54, anim.WHITE, b)
        C.t((cx, mid + 140 + off(b)), f"{chg:+.2f}%", 46, anim.UP if chg > 0 else anim.DOWN, b)
    elif kind in ("formula", "step1", "step2", "step3"):
        step = {"formula": 3, "step1": 1, "step2": 2, "step3": 3}[kind]
        items = ([("PRICE", "what one share costs"), ("EPS", "yearly profit per share"), ("P/E", "price ÷ EPS")] if en else
                 [("السعر", "سعر السهم الواحد"), ("ربح السهم", "ربح السهم في سنة"), ("المكرر", "السعر ÷ ربح السهم")])
        C.t((cx, mid - 380), "THE P/E RATIO" if en else "مكرر الربحية", 72, anim.WHITE, 1)
        for i, (h, sub) in enumerate(items):
            a = st(i, 3) if kind == "formula" else (1.0 if i < step - 1 else st(0, 1) if i == step - 1 else 0.25)
            y = mid - 270 + i * 230 + off(min(1, a))
            hl = anim.ACC if (kind != "formula" and i == step - 1) or (kind == "formula" and i == 2) else None
            C.card([C.l + 20, y, C.r - 20, y + 200], a, hl)
            C.t((cx, y + 70), h, 62, anim.ACC if hl else anim.WHITE, a)
            C.t((cx, y + 145), sub, C.fit(sub, 42, wd - 60, "b"), anim.MUTED, a, w="b")
    elif kind == "years":
        a, b = st(0, 2), st(1, 2)
        C.t((cx, mid - 380 + off(a)), "P/E 10 ≈" if en else "مكرر 10 ≈", 96, anim.ACC, a)
        C.t((cx, mid - 260 + off(a)), "10 YEARS OF TODAY'S PROFIT" if en else "10 سنين من ربح النهارده",
            C.fit("10 YEARS OF TODAY'S PROFIT", 54, wd), anim.WHITE, a)
        bw = (C.w - 120) / 5
        for i in range(10):
            c = ease(p * 12 - i * 0.8)
            x = C.l + 60 + (i % 5) * bw
            y = mid - 120 + (i // 5) * 200
            C.d.rounded_rectangle([x + 10, y, x + bw - 10, y + 170], 24, fill=A(anim.ACC, 0.18 * c + 0.02),
                                  outline=A(anim.ACC, c), width=3)
            C.t((x + bw / 2, y + 85), str(i + 1), 64, anim.ACC, c)
        C.t((cx, mid + 340 + off(b)), "teaching example, not a real stock" if en else "مثال للشرح، مش سهم حقيقي", 32, anim.MUTED, b, w="b")
    elif kind == "compare":
        a, b = st(0, 2), st(1, 2)
        s1 = "COMPARE COMPANIES" if en else "قارن الشركات"
        C.t((cx, mid - 300 + off(a)), s1, C.fit(s1, 84, wd), anim.WHITE, a)
        C.t((cx, mid - 190 + off(a)), "of any size" if en else "مهما كان حجمها", 54, anim.ACC, a)
        for i, (sz, lab) in enumerate([(110, "S"), (170, "M"), (240, "L")]):
            x = cx - 270 + i * 270
            C.d.rounded_rectangle([x - sz / 2, mid + 160 - sz, x + sz / 2, mid + 160], 26, outline=A(anim.WHITE, a), width=4)
        C.pill(cx, mid + 300 + off(b), "a starting point, not a verdict" if en else "نقطة بداية، مش حكم نهائي", 40, anim.ACC, b)
    elif kind == "lead":
        a, b = st(0, 2), st(1, 2)
        C.t((cx, mid - 400 + off(a)), "FULL REVIEW + TODAY'S LESSON" if en else "المراجعة الكاملة + درس النهارده",
            C.fit("FULL REVIEW + TODAY'S LESSON", 52, wd), anim.ACC, a)
        tw = int(C.w - 60)
        th = int(tw * 9 / 16)
        im = Image.open(thumb).convert("RGB").resize((tw, th))
        y = int(mid - 320 + off(a))
        C.ov.alpha_composite(Image.new("RGBA", (tw + 12, th + 12), A(anim.ACC, a)), (int(C.l + 24), y - 6))
        tim = im.convert("RGBA")
        tim.putalpha(int(255 * a))
        C.ov.alpha_composite(tim, (int(C.l + 30), y))
        where = {"tiktok": "on YouTube · @EGXStocksToday", "instagram": "on YouTube · link in bio",
                 "facebook": "على يوتيوب · @EGXStocksToday",
                 "youtube": "tap the linked video" if en else "دوس على الفيديو المرتبط"}[app]
        C.pill(cx, y + th + 90, where, 40, anim.WHITE, b)
        C.t((cx, y + th + 200), f"EGX30 {fmt(F['close'])}  {F['chg']:+.2f}%", 50, col, b)
    elif kind.startswith("thook:"):
        a, b = st(0, 2), st(1, 2)
        L = F["teach"][kind.split(":")[1]]
        money_ = not kind.endswith("lesson")
        tag = {"money": ("60-SECOND MONEY LESSON", "درس فلوس في 60 ثانية"), "lesson": ("BEGINNER LESSON", "درس للمبتدئين"),
               "explainer": ("2-MINUTE MONEY EXPLAINER", "شرح فلوس في دقيقتين")}[kind.split(":")[1]][0 if en else 1]
        C.pill(cx, mid - 300 + off(a), tag, 44, anim.ACC if money_ else anim.WHITE, a)
        ttl = L["title_en" if en else "title_ar"]
        C.t((cx, mid - 110 + off(a)), ttl, C.fit(ttl, 120, wd), anim.WHITE, a)
        sub = L["sub_en" if en else "sub_ar"]
        C.t((cx, mid + 40 + off(b)), sub, C.fit(sub, 54, wd, "b"), anim.ACC, b, w="b")
        C.t((cx, mid + 200 + off(b)), ("teaching examples, not advice" if en else "أمثلة للشرح، مش توصية"), 32, anim.MUTED, b, w="b")
    elif kind.startswith("tp:"):
        _, which, i = kind.split(":")
        L = F["teach"][which]
        part = L["parts"][int(i)]
        pts = (part[3] if en else part[4])[:3]
        head = {"what": ("WHAT IT IS", "يعني إيه"), "why": ("WHY IT MATTERS", "ليه مهم"),
                "care": ("KEEP IN MIND", "خلي بالك"), "how": ("HOW IT WORKS", "بيشتغل إزاي"),
                "example": ("AN EXAMPLE", "مثال للشرح"), "recap": ("IN SHORT", "الخلاصة")}[part[0]][0 if en else 1]
        ttl = L["title_en" if en else "title_ar"]
        C.t((cx, mid - 400), ttl, C.fit(ttl, 48, wd), anim.MUTED, 1, w="b")
        C.t((cx, mid - 325), head, C.fit(head, 76, wd), anim.ACC, 1)
        n = len(pts)
        hgt = 230 if n < 3 else 200
        y0 = mid - 240
        for j, (big, small) in enumerate(pts):
            a = st(j, n + 0.5)
            y = y0 + j * (hgt + 26) + off(a)
            C.card([C.l + 20, y, C.r - 20, y + hgt], a, anim.ACC if j == n - 1 else None)
            C.t((cx, y + hgt * 0.36), big, C.fit(big, 64, wd - 60), anim.WHITE, a)
            C.t((cx, y + hgt * 0.72), small, C.fit(small, 42, wd - 60, "b"), anim.MUTED, a, w="b")
    elif kind == "later":
        a, b = st(0, 2), st(1, 2)
        C.t((cx, mid - 330 + off(a)), "NOT FINAL YET" if en else "لسه مش القفلة", C.fit("NOT FINAL YET", 96, wd), anim.WHITE, a)
        r = 150
        C.d.ellipse([cx - r, mid - 200, cx + r, mid + 100], outline=A(anim.ACC, a), width=10)
        C.d.line([(cx, mid - 50), (cx, mid - 160)], fill=A(anim.ACC, a), width=12)
        C.d.line([(cx, mid - 50), (cx - 75, mid - 20)], fill=A(anim.ACC, a), width=12)
        C.t((cx, mid + 210 + off(b)), "CLOSE 2:30 PM CAIRO" if en else "القفلة 2:30 الضهر", 58, anim.ACC, b)
        C.t((cx, mid + 300 + off(b)), "closing numbers this afternoon" if en else "أرقام القفلة بعد الضهر", 38, anim.MUTED, b, w="b")
    elif kind.startswith("cta"):
        a, b = st(0, 2), st(1, 2)
        txt = {"tiktok": ("FOLLOW", "for every EGX close"), "instagram": ("SAVE + FOLLOW", f"for {F['next_en']}'s close"),
               "facebook": ("قولنا في الكومنتات", "عايز درس بكره عن إيه؟"),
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
        if app == "instagram":   # bookmark shape: the Save button
            bx = cx
            C.d.polygon([(bx - 60, mid - 380), (bx + 60, mid - 380), (bx + 60, mid - 220), (bx, mid - 270), (bx - 60, mid - 220)],
                        fill=A(anim.ACC, a))
        elif app == "facebook":  # speech bubble: comment
            C.d.rounded_rectangle([cx - 110, mid - 390, cx + 110, mid - 250], 40, fill=A(anim.ACC, a))
            C.d.polygon([(cx - 40, mid - 255), (cx + 10, mid - 255), (cx - 50, mid - 205)], fill=A(anim.ACC, a))
        else:
            C.d.ellipse([cx - 80, mid - 390, cx + 80, mid - 230], fill=A(anim.ACC, a))
            C.d.line([(cx, mid - 350), (cx, mid - 270)], fill=A((12, 12, 24), a), width=18)
            C.d.line([(cx - 40, mid - 310), (cx + 40, mid - 310)], fill=A((12, 12, 24), a), width=18)
        C.t((cx, mid - 110 + off(a)), txt[0], C.fit(txt[0], 110, wd), anim.WHITE, a)
        C.t((cx, mid + 20 + off(a)), txt[1], C.fit(txt[1], 56, wd, "b"), anim.ACC, a, w="b")
        C.t((cx, mid + 170 + off(b)), "@EGXStocksToday", 64, anim.WHITE, b)
        C.t((cx, mid + 250 + off(b)), "New after every EGX trading session" if en else "جديد بعد كل جلسة تداول",
            32, anim.MUTED, b, w="b")
    return C.img()


def platform_captions(ass, app, lang):
    l, t, r, b = SAFE[app]
    txt = ass.read_text(encoding="utf-8").splitlines()
    for i, row in enumerate(txt):
        if row.startswith("Style: Cap,"):
            f = row.split(",")
            f[2] = str(CAP_SIZE[app] if lang == "en" else CAP_SIZE[app] + 6)
            f[19], f[20], f[21] = str(l + 30), str(r + 30), str(b + 40)
            txt[i] = ",".join(f)
        if lang != "en" and row.startswith("Dialogue:"):   # right-to-left mark: lines that start with EGX30 stay right-to-left
            head, body = row.split(",,", 1)[0], row.split(",,", 1)[1]
            pre, text = body.split(",,", 1)
            txt[i] = f"{head},,{pre},,\u200f{text}"
    ass.write_text("\n".join(txt) + "\n", encoding="utf-8")


def build(app, name, lang, scenes, D, F, thumb, out, silent):
    work = out / f"_s_{app}_{name}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    texts = [make.clean(t) for _, t in scenes]
    bad = script.banned_hits(texts)
    if bad:
        raise RuntimeError(f"{app}/{name}: banned words {bad}")
    if lang == "ar":
        import speak
        say = speak.ar_check(texts)
        if say:
            print(f"WARNING {app}/{name}: Arabic left after the word fix: {say}", flush=True)
    durs = make.tts_many([(t, lang, work / f"l{i}.mp3") for i, t in enumerate(texts)], silent)
    fdt = 1 / FPS
    vl, al, pieces, T = [], [], [], 0.0
    for k, (d, (kind, _)) in enumerate(zip(durs, scenes)):
        slot = d + (0.25 if k < len(durs) - 1 else 1.2)
        sd = work / f"s{k}"
        sd.mkdir()
        if k == 0:   # first frame fully drawn: the app's cover picker and the first look are a real picture
            draw(kind, app, lang, D, F, 1.0, thumb).save(sd / "f.jpg", quality=93)
            vl += [f"file '{sd / 'f.jpg'}'", f"duration {slot:.4f}"]
        else:
            n = min(IN * 2 if kind in ("index", "years", "breadth") else IN, int(slot * FPS) - 1)
            for f in range(n):
                draw(kind, app, lang, D, F, (f + 1) / n, thumb).save(sd / f"i{f:02d}.jpg", quality=92)
                vl += [f"file '{sd / f'i{f:02d}.jpg'}'", f"duration {fdt:.5f}"]
            vl += [f"file '{sd / f'i{n - 1:02d}.jpg'}'", f"duration {max(0.04, slot - n * fdt):.4f}"]
        wav = work / f"l{k}.wav"
        make.run([make.ff(), "-y", "-loglevel", "error", "-i", str(work / f"l{k}.mp3"), "-af",
                  make.VOICE_FX_BY_LANG[lang] + ",apad", "-t", f"{slot:.4f}", "-ar", "48000", "-ac", "2", str(wav)])
        al.append(f"file '{wav}'")
        pieces.append((T, work / f"l{k}.json", texts[k]))
        T += slot
    vl.append(vl[-2])
    (work / "v.txt").write_text("\n".join(vl))
    (work / "a.txt").write_text("\n".join(al))
    ass = work / "c.ass"
    make.captions_ass(pieces, lang, ass)
    platform_captions(ass, app, lang)
    video = out / f"{app}_{name}.mp4"
    flt = (f"[0:v]fps={FPS},ass=filename='{ass}':fontsdir='{make.FONTS_DIR}',format=yuv420p[v];"
           f"[1:a]afade=t=out:st={max(0, T - 0.5):.2f}:d=0.5[a]")
    make.run([make.ff(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "v.txt"),
              "-f", "concat", "-safe", "0", "-i", str(work / "a.txt"), "-filter_complex", flt,
              "-map", "[v]", "-map", "[a]", "-t", f"{T:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
              "-tune", "animation", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(video)])
    cover = Image.open(work / "s0" / "f.jpg")
    cover.save(out / f"{app}_{name}_cover.jpg", quality=93)
    if app == "instagram":   # what the profile grid shows: the middle 3:4 of the cover
        cover.crop((0, 240, 1080, 1680)).save(out / f"{app}_{name}_grid_preview.jpg", quality=90)
    shutil.rmtree(work, ignore_errors=True)
    return video, round(T, 1), texts


POST = {
    "tiktok": "{hook}\n\nEGX30 {close} ({chg}). Full daily review on YouTube: @EGXStocksToday\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarket #LearnOnTikTok",
    "instagram": "{hook}\n\nEGX30 {close} ({chg}). Full daily review on YouTube, link in bio.\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarketForBeginners #EgyptEconomy",
    "facebook": "{hook}\n\nEGX30 {close} ({chg}). المراجعة الكاملة كل يوم على يوتيوب: https://www.youtube.com/@EGXStocksToday\nبيانات فقط وليست توصية. صوت بالذكاء الاصطناعي.",
    "youtube": "TITLE: {hook}\n\nEGX30 {close} ({chg}). Full review: the linked video.\nData only, not investment advice. The voice is AI generated (altered or synthetic content: yes).\n\n#EGX #EGX30 #Shorts",
}


# captions for the open Short and the two lesson Shorts (the close keeps POST above)
POST_KIND = {
    ("tiktok", "open"): "{hook}\n\nEGX30 {close} ({chg}) at {time} Cairo, not the close. The closing numbers come this afternoon.\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarket",
    ("instagram", "open"): "{hook}\n\nEGX30 {close} ({chg}) at {time} Cairo, not the close. Follow for today's close.\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #EgyptEconomy",
    ("facebook", "open"): "{hook}\n\nEGX30 {close} ({chg}) الساعة {time}، ولسه مش القفلة. أرقام القفلة بعد الضهر.\nبيانات فقط وليست توصية. صوت بالذكاء الاصطناعي.",
    ("youtube", "open"): "TITLE: {hook}\n\nEGX30 {close} ({chg}) at {time} Cairo, before the 2:30 close.\nData only, not investment advice. The voice is AI generated (altered or synthetic content: yes).\n\n#EGX #EGX30 #Shorts",
    ("tiktok", "lesson"): "{hook}\n\nOne beginner market lesson every trading day. Full EGX review on YouTube: @EGXStocksToday\nEducation only, not investment advice. AI voice.\n\n#EGX #StockMarketForBeginners #LearnOnTikTok #EgyptStocks",
    ("instagram", "lesson"): "{hook}\n\nSave this. One beginner market lesson every trading day. Full EGX review on YouTube, link in bio.\nEducation only, not investment advice. AI voice.\n\n#EGX #StockMarketForBeginners #EgyptStocks #InvestingBasics",
    ("facebook", "lesson"): "{hook}\n\nدرس جديد للمبتدئين كل يوم تداول. المراجعة الكاملة على يوتيوب: https://www.youtube.com/@EGXStocksToday\nللتعليم فقط وليست توصية. صوت بالذكاء الاصطناعي.",
    ("youtube", "lesson"): "TITLE: {hook}\n\nOne beginner market lesson every trading day. Full review: the linked video.\nEducation only, not investment advice. The voice is AI generated (altered or synthetic content: yes).\n\n#EGX #Investing #Shorts",
    ("tiktok", "money"): "{hook}\n\nA new money lesson every trading day, for life in Egypt. Teaching examples with round numbers.\nEducation only, not financial advice. AI voice.\n\n#MoneyTips #PersonalFinance #Egypt #LearnOnTikTok",
    ("instagram", "money"): "{hook}\n\nSave this for later. A new money lesson every trading day. Teaching examples with round numbers.\nEducation only, not financial advice. AI voice.\n\n#PersonalFinance #MoneyTips #Egypt #FinancialLiteracy",
    ("facebook", "money"): "{hook}\n\nدرس فلوس جديد كل يوم تداول. الأرقام أمثلة للشرح.\nللتعليم فقط وليست نصيحة مالية. صوت بالذكاء الاصطناعي.\nقولنا في الكومنتات: عايز الدرس الجاي عن إيه؟",
    ("tiktok", "explainer"): "{hook}\n\nA 2-minute money explainer every Friday. Teaching examples with round numbers.\nEducation only, not financial advice. AI voice.\n\n#PersonalFinance #MoneyTips #Egypt #LearnOnTikTok",
    ("instagram", "explainer"): "{hook}\n\nSave this. A 2-minute money explainer every Friday, plus the EGX every trading day.\nEducation only, not financial advice. AI voice.\n\n#PersonalFinance #FinancialLiteracy #Egypt #MoneyTips",
    ("facebook", "explainer"): "{hook}\n\nشرح فلوس في دقيقتين كل جمعة. الأرقام أمثلة للشرح.\nللتعليم فقط وليست نصيحة مالية. صوت بالذكاء الاصطناعي.\nقولنا في الكومنتات: عايز نشرح إيه الجمعة الجاية؟",
    ("youtube", "explainer"): "TITLE: {hook}\n\nA 2-minute money explainer every Friday. Teaching examples with round numbers.\nEducation only, not financial advice. The voice is AI generated (altered or synthetic content: yes).\n\n#PersonalFinance #Money #Shorts",
    ("youtube", "money"): "TITLE: {hook}\n\nA new 60-second money lesson every trading day. Teaching examples with round numbers.\nEducation only, not financial advice. The voice is AI generated (altered or synthetic content: yes).\n\n#PersonalFinance #Money #Shorts",
}


def main():
    """python v2/shorts2.py DATA REVIEW_DIR OUT [--lang en|ar] [--silent] [app_name ...]
    Writes every platform Short + its cover, and posts_<lang>.json: what the one-tap publisher posts, per app
    (file, cover, caption, YouTube title/description), so Mr Samra sees exactly what goes out before he taps."""
    args = sys.argv[1:]
    lang_only = args[args.index("--lang") + 1] if "--lang" in args else None
    if lang_only:
        i = args.index("--lang")
        args = args[:i] + args[i + 2:]
    data, review_dir, out = Path(args[0]).resolve(), Path(args[1]).resolve(), Path(args[2]).resolve()   # absolute: ffmpeg concat lists read paths from the list's own folder
    silent = "--silent" in args
    out.mkdir(parents=True, exist_ok=True)
    D = json.loads(data.read_text())
    F = facts(D)
    rep, posts, meta = {}, [], []
    only = [a for a in args[3:] if not a.startswith("--")]
    for (app, name), (lang, scenes) in scripts(F).items():
        if only and f"{app}_{name}" not in only:
            continue
        if lang_only and lang != lang_only:
            continue
        thumb = review_dir / f"thumbnail_{lang.upper()}.png"
        if not thumb.exists() and any(k == "lead" for k, _ in scenes):   # this machine may not have built the review: draw the same thumbnail here
            make.set_mode(D)
            make.thumbnail(D, script.build(D)[1], thumb, lang)
        v, secs, texts = build(app, name, lang, scenes, D, F, thumb, out, silent)
        rep[f"{app}_{name}"] = secs
        kind = name.split("_")[0]          # close, open, lesson, money
        hook = money.first_sentences(texts[0], 1) if kind in ("lesson", "money", "explainer") else texts[0]
        tmpl = POST_KIND.get((app, kind), POST[app])
        cap = tmpl.format(hook=hook, close=fmt(F["close"]), chg=f"{F['chg']:+.2f}%", time=F["time"],
                          topic="")
        posts.append(f"== {app}_{name}.mp4 ({APP_NAME[app]}, {lang.upper()}, {secs}s) ==\n" + cap + "\n")
        m = {"app": app, "name": name, "lang": lang, "secs": secs, "file": f"{app}_{name}.mp4",
             "cover": f"{app}_{name}_cover.jpg", "caption": cap}
        if app == "youtube":
            m["title"] = (hook.rstrip(".") + " #Shorts")[:100]
            m["caption"] = cap.split("\n\n", 1)[1] if cap.startswith("TITLE:") else cap
        meta.append(m)
        print(f"[shorts2] {app}_{name}: {secs}s", flush=True)
    sfx = f"_{lang_only}" if lang_only else ""
    (out / f"post_captions{sfx}.txt").write_text("\n".join(posts), encoding="utf-8")
    (out / f"posts{sfx}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / f"report{sfx}.json").write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
