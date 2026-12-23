"""Platform Shorts (Mr Samra, 20 Dec 2026; new look 21 Dec 2026).

Each app gets its own Shorts: its own hook, length, call to action, burned-in captions inside the safe area, and a
cover that reads in the 3:4 profile grid. Every Short is 1080x1920 with a moving background, animated cards and
numbers, music and sound effects, and popping captions (styles.render).

  open + close Shorts   rotate through 5 styles by weekday (styles.py: twist, top5, chart, money, quiz)
  Saturday weekly review Shorts   three of the same styles, about the week (styles.WEEK_STYLES: week1, week2, week3)
  lesson, money, Friday explainer Shorts   same words as before, in the new look (teach.py)

  TikTok    English  ends on Follow + comment
  Instagram English  ends on Save + Follow
  Facebook  Arabic   ends asking for a comment
  YouTube   EN + AR  points to the linked full review, ends on Subscribe

  python v2/shorts2.py DATA_JSON REVIEW_OUT_DIR OUT_DIR [--lang en|ar] [--silent] [app_name ...]
Numbers come only from the day's data file; lesson and money examples are fixed teaching numbers.
"""
import json
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent))
import intro  # noqa: E402
import make  # noqa: E402
import money  # noqa: E402
import rules  # noqa: E402
import script  # noqa: E402
import styles  # noqa: E402
import teach  # noqa: E402

W, H, FPS = 1080, 1920, 30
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
    if D.get("mode") == "weekly":       # styles.py writes the words; this is what the captions need
        w = styles.facts(D)
        return dict(close=w["close"], chg=w["chg"], phase="week", time="", D=D,
                    ordinal=dt.date.fromisoformat(D["session_date"]).toordinal())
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
    when = "every Friday" if which == "explainer" else "every trading day"
    if lang == "en":
        return {"tiktok": f"Follow for a new {w} {when} and the EGX in 60 seconds, and comment what we should explain next.",
                "instagram": f"Save this for later, and follow for a new {w} {when} and the EGX in 60 seconds.",
                "youtube": f"Subscribe for a new {w} {when}, and the EGX in 60 seconds every trading day."}[app]
    return {"facebook": "اكتب في الكومنتات: عايز الدرس الجاي عن إيه؟ وتابع الصفحة عشان درس جديد كل يوم تداول."
                        if which != "explainer" else "اكتب في الكومنتات: عايز نشرح إيه الجمعة الجاية؟ وتابع الصفحة.",
            "youtube": "اشترك عشان يوصلك درس جديد كل يوم تداول." if which != "explainer" else
                       "اشترك عشان يوصلك شرح جديد كل جمعة."}[app]


def scripts(F):
    """(visual, written line) per scene, for every Short. Written lines keep digits; speak.py makes them sayable."""
    if F["phase"] == "week":
        S = {}
        for w in styles.WEEK_STYLES:
            S.update({("tiktok", w): ("en", []), ("instagram", w): ("en", []), ("facebook", w): ("ar", []),
                      ("youtube", f"{w}_ar"): ("ar", []), ("youtube", f"{w}_en"): ("en", [])})
        return S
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
                                       ("cta", "قولنا في الكومنتات: عايز الدرس الجاي عن إيه؟ وتابع الصفحة عشان ملخص البورصة كل يوم.")]),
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


# ---------------------------------------------------------------- making the videos (new look, 21 Dec 2026)
# The open and close Shorts rotate through 5 styles by weekday (styles.py); the lesson, money and explainer Shorts
# keep their words in the same new look (teach.py). styles.render draws every frame on the moving background.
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
    kind = name.split("_")[0]          # close, open, lesson, money, explainer
    if kind in ("close", "open"):
        sp = styles.spec_for(D, lang, app, kind)
    elif kind in styles.WEEK_STYLES:
        sp = styles.spec_for(D, lang, app, "week", styles.WEEK_STYLES[kind])
    else:
        if kind == "money" and app != "youtube":   # the money lesson stays on topic: no review plug outside YouTube
            scenes = [s for s in scenes if s[0] != "lead"]
        sp = teach.spec(app, name, lang, scenes, D, F, thumb)
    texts = [make.clean(s[0]) for s in sp["scenes"]]
    bad = script.banned_hits(texts)
    if bad:
        raise RuntimeError(f"{app}/{name}: banned words {bad}")
    if lang == "ar":
        import speak
        say = speak.ar_check(texts)
        if say:
            print(f"WARNING {app}/{name}: Arabic left after the word fix: {say}", flush=True)
    video, secs, _ = styles.render(sp, D, out, silent, fname=f"{app}_{name}")
    return video, round(secs, 1), texts, sp.get("style", kind)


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
    ("tiktok", "week"): "{hook}\n\nWeekly review: the EGX30 closed the week at {close} ({chg} on the week). Full weekly review on YouTube: @EGXStocksToday\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarket #LearnOnTikTok",
    ("instagram", "week"): "{hook}\n\nWeekly review: the EGX30 closed the week at {close} ({chg} on the week). Full weekly review on YouTube, link in bio.\nData only, not investment advice. AI voice.\n\n#EGX #EGX30 #EgyptStocks #StockMarketForBeginners #EgyptEconomy",
    ("facebook", "week"): "{hook}\n\nالمراجعة الأسبوعية: EGX30 قفل الأسبوع عند {close} ({chg} في الأسبوع). المراجعة الكاملة على يوتيوب: https://www.youtube.com/@EGXStocksToday\nبيانات فقط وليست توصية. صوت بالذكاء الاصطناعي.",
    ("youtube", "week"): "TITLE: {hook}\n\nWeekly review: the EGX30 closed the week at {close} ({chg} on the week). Full weekly review: the linked video.\nData only, not investment advice. The voice is AI generated (altered or synthetic content: yes).\n\n#EGX #EGX30 #Shorts",
    ("tiktok", "explainer"): "{hook}\n\nA 2-minute money explainer every Friday. Teaching examples with round numbers.\nEducation only, not financial advice. AI voice.\n\n#PersonalFinance #MoneyTips #Egypt #LearnOnTikTok",
    ("instagram", "explainer"): "{hook}\n\nSave this. A 2-minute money explainer every Friday, plus the EGX every trading day.\nEducation only, not financial advice. AI voice.\n\n#PersonalFinance #FinancialLiteracy #Egypt #MoneyTips",
    ("facebook", "explainer"): "{hook}\n\nشرح فلوس في دقيقتين كل جمعة. الأرقام أمثلة للشرح.\nللتعليم فقط وليست نصيحة مالية. صوت بالذكاء الاصطناعي.\nقولنا في الكومنتات: عايز نشرح إيه الجمعة الجاية؟",
    ("youtube", "explainer"): "TITLE: {hook}\n\nA 2-minute money explainer every Friday. Teaching examples with round numbers.\nEducation only, not financial advice. The voice is AI generated (altered or synthetic content: yes).\n\n#PersonalFinance #Money #Shorts",
    ("youtube", "money"): "TITLE: {hook}\n\nA new 60-second money lesson every trading day. Teaching examples with round numbers.\nEducation only, not financial advice. The voice is AI generated (altered or synthetic content: yes).\n\n#PersonalFinance #Money #Shorts",
}


def yt_title(hook):
    """at most 100 characters, never cut inside a word, always with #Shorts"""
    t = hook.rstrip(". ")
    while len(t) > 91:
        t = t.rsplit(" ", 1)[0].rstrip("،,;:.")
    return t + " #Shorts"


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
        v, secs, texts, style = build(app, name, lang, scenes, D, F, thumb, out, silent)
        rep[f"{app}_{name}"] = secs
        kind = name.split("_")[0]          # close, open, lesson, money, week1-3
        kind = "week" if kind in styles.WEEK_STYLES else kind
        hook = money.first_sentences(texts[0], 1) if kind in ("lesson", "money", "explainer") else texts[0]
        tmpl = POST_KIND.get((app, kind), POST[app])
        if kind in ("close", "week"):       # the ranking's rule, said plainly (it is spoken in the full review)
            lim = fmt(D["min_value_traded"] / 1e6)
            note = (f"Movers: stocks with at least EGP {lim}M traded." if lang == "en" else
                    f"الأسهم الأكثر حركة: اللي اتداول عليها {lim} مليون جنيه على الأقل.")
            tmpl = tmpl.replace("Data only", note + "\nData only", 1) if lang == "en" else tmpl.replace("بيانات فقط", note + "\nبيانات فقط", 1)
        cap = tmpl.format(hook=hook, close=fmt(F["close"]), chg=f"{F['chg']:+.2f}%", time=F["time"],
                          topic="")
        posts.append(f"== {app}_{name}.mp4 ({APP_NAME[app]}, {lang.upper()}, {secs}s) ==\n" + cap + "\n")
        m = {"app": app, "name": name, "lang": lang, "secs": secs, "file": f"{app}_{name}.mp4",
             "cover": f"{app}_{name}_cover.jpg", "caption": cap, "style": style, **rules.for_post(app, kind, lang)}
        if app == "youtube":
            m["title"] = yt_title(hook)
            m["caption"] = cap.split("\n\n", 1)[1] if cap.startswith("TITLE:") else cap
        meta.append(m)
        print(f"[shorts2] {app}_{name}: {secs}s", flush=True)
    sfx = f"_{lang_only}" if lang_only else ""
    (out / f"post_captions{sfx}.txt").write_text("\n".join(posts), encoding="utf-8")
    (out / f"posts{sfx}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / f"report{sfx}.json").write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    import guard
    guard.run(main)
