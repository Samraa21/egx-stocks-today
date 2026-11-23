"""Step 3b: draw each scene (1080x1920 vertical) from the SAME numbers the voice reads, then join scenes + voice."""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from media import ffmpeg_exe
from script_writer import short_name, pct, num, money_words, date_label, INDEX_AR

W, H = 1080, 1920
HERE = Path(__file__).parent
FONTS = HERE / "fonts"
BG_TOP, BG_BOT = (8, 14, 28), (14, 28, 52)
WHITE, MUTED, GRID = (240, 244, 250), (140, 155, 180), (40, 56, 86)
GREEN, RED, GREY = (34, 197, 94), (239, 68, 68), (120, 130, 150)
RAQM = features.check("raqm")


def font(size, bold=False, lang="en"):
    if lang == "ar":
        f = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    else:
        f = "Inter-ExtraBold.otf" if bold == "x" else ("Inter-Bold.otf" if bold else "Inter-Regular.otf")
    return ImageFont.truetype(str(FONTS / f), size)


def _shape(text, rtl):
    if not rtl or RAQM:
        return text
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(text))


def text(d, xy, s, f, fill=WHITE, anchor="la", rtl=False):
    kw = {"direction": "rtl", "language": "ar"} if (rtl and RAQM) else {}
    d.text(xy, _shape(s, rtl), font=f, fill=fill, anchor=anchor, **kw)


def tlen(d, s, f, rtl=False):
    kw = {"direction": "rtl", "language": "ar"} if (rtl and RAQM) else {}
    return d.textlength(_shape(s, rtl), font=f, **kw)


def fit(d, s, f, maxw, rtl=False):
    if tlen(d, s, f, rtl) <= maxw:
        return s
    while s and tlen(d, s + "…", f, rtl) > maxw:
        s = s[:-1]
    return s + "…"


def wrap(d, s, f, maxw, rtl=False):
    lines, cur = [], ""
    for w in s.split():
        t = (cur + " " + w).strip()
        if tlen(d, t, f, rtl) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def col(ch):
    return GREEN if ch > 0 else RED if ch < 0 else GREY


def arrow(ch):
    return "▲" if ch > 0 else "▼" if ch < 0 else "■"


class Frame:
    def __init__(self, lang, cfg, date_iso, idx, total, test=False):
        self.lang, self.rtl = lang, lang == "ar"
        self.img = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(self.img)
        for y in range(H):
            t = y / H
            d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOT)))
        self.d = d
        self.L, self.R = 70, W - 70
        # header
        text(d, (W // 2, 110), cfg["channel_name_en"].upper(), font(44, "x"), WHITE, "mm")
        text(d, (W // 2, 170), cfg["channel_name_ar"], font(38, True, "ar"), GREEN, "mm", rtl=True)
        text(d, (W // 2, 228), date_label(date_iso, lang), font(32, False, lang), MUTED, "mm", rtl=self.rtl)
        d.line([(self.L, 275), (self.R, 275)], fill=GRID, width=3)
        # footer
        foot = ("Data: TradingView  ·  Not investment advice  ·  AI voice" if lang == "en"
                else "البيانات: تريدنج فيو  ·  ليست توصية  ·  صوت بالذكاء الاصطناعي")
        text(d, (W // 2, 1800), foot, font(28, False, lang), MUTED, "mm", rtl=self.rtl)
        seg = (self.R - self.L) / total
        for i in range(total):
            d.rounded_rectangle([self.L + i * seg + 4, 1850, self.L + (i + 1) * seg - 4, 1862], 6,
                                fill=GREEN if i <= idx else GRID)
        self.test = test

    def x_start(self):
        return self.R if self.rtl else self.L

    def anchor(self, base="a"):
        return ("r" if self.rtl else "l") + base

    def heading(self, s, y=360, color=WHITE, size=64):
        text(self.d, (self.x_start(), y), s, font(size, True if self.rtl else "x", self.lang), color,
             self.anchor("m"), rtl=self.rtl)

    def finish(self, path):
        if self.test:
            wm = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            wd = ImageDraw.Draw(wm)
            wd.text((W // 2, H // 2), "TEST · SAMPLE DATA · NOT REAL", font=font(64, "x"),
                    fill=(255, 255, 0, 110), anchor="mm")
            self.img = Image.alpha_composite(self.img.convert("RGBA"), wm.rotate(28)).convert("RGB")
        self.img.save(path)


def draw_scene(sc, lang, cfg, date_iso, idx, total, path, test=False):
    F = Frame(lang, cfg, date_iso, idx, total, test)
    d, en, rtl = F.d, lang == "en", lang == "ar"
    k = sc["kind"]

    if k == "title":
        e = sc["egx30"]
        text(d, (W // 2, 560), "EGX30" if en else "إيجي إكس 30", font(70, True, lang), MUTED, "mm", rtl=rtl)
        text(d, (W // 2, 760), num(e["close"]), font(190, "x"), WHITE, "mm")
        pill = f"{arrow(e['change'])} {pct(e['change'], True)}"
        f = font(96, True, "ar")
        w = d.textlength(pill, font=f) + 90
        d.rounded_rectangle([W // 2 - w / 2, 900, W // 2 + w / 2, 1040], 70, fill=col(e["change"]))
        text(d, (W // 2, 970), pill, f, (10, 14, 24), "mm")
        if e.get("change_abs") is not None:
            if en:
                pts = f"{e['change_abs']:+,.0f} points"
            else:
                pts = ("ارتفاع " if e["change_abs"] > 0 else "تراجع ") + f"{abs(e['change_abs']):,.0f} نقطة"
            text(d, (W // 2, 1110), pts, font(48, False, lang), col(e["change"]), "mm", rtl=rtl)
        verdict = ("GREEN SESSION" if e["change"] > 0 else "RED SESSION" if e["change"] < 0 else "FLAT SESSION") if en \
            else ("جلسة خضرا" if e["change"] > 0 else "جلسة حمرا" if e["change"] < 0 else "جلسة هادية")
        text(d, (W // 2, 1300), verdict, font(80, True if rtl else "x", lang), col(e["change"]), "mm", rtl=rtl)

    elif k == "indices":
        F.heading("Market overview" if en else "نظرة على السوق")
        y = 470
        for label, v in sc["indices"].items():
            d.rounded_rectangle([F.L, y, F.R, y + 150], 28, fill=(20, 34, 62))
            name = label if en else INDEX_AR.get(label, label)
            text(d, (F.R - 40 if rtl else F.L + 40, y + 75), name, font(52, True, lang), WHITE,
                 "rm" if rtl else "lm", rtl=rtl)
            val = f"{num(v['close'])}   {arrow(v['change'])} {pct(v['change'], True)}"
            text(d, (F.L + 40 if rtl else F.R - 40, y + 75), val, font(48, True), col(v["change"]),
                 "lm" if rtl else "rm")
            y += 180
        b = sc["breadth"]
        tot = max(1, b["up"] + b["down"] + b["unchanged"])
        y += 40
        text(d, (F.x_start(), y), "Stocks up / down / flat" if en else "أسهم طالعة / نازلة / ثابتة",
             font(44, True, lang), MUTED, F.anchor("a"), rtl=rtl)
        y += 80
        x = F.L
        for n, c in ((b["up"], GREEN), (b["unchanged"], GREY), (b["down"], RED)):
            w = (F.R - F.L) * n / tot
            if w > 0:
                d.rectangle([x, y, x + w, y + 70], fill=c)
            x += w
        y += 110
        text(d, (F.L, y), f"▲ {b['up']}", font(56, True, "ar"), GREEN, "la")
        text(d, (W // 2, y), f"■ {b['unchanged']}", font(56, True, "ar"), GREY, "ma")
        text(d, (F.R, y), f"▼ {b['down']}", font(56, True, "ar"), RED, "ra")
        y += 150
        tv = ("Value traded: about " if en else "حجم التداول: حوالي ") + money_words(sc["value_traded_total"], lang)
        text(d, (W // 2, y), tv, font(46, True, lang), WHITE, "ma", rtl=rtl)

    elif k in ("gainers", "losers", "most_traded"):
        titles = {"gainers": ("Top gainers", "الأكثر ارتفاعاً"), "losers": ("Top losers", "الأكثر انخفاضاً"),
                  "most_traded": ("Most traded (by value)", "الأكثر تداولاً (بالقيمة)")}
        hc = {"gainers": GREEN, "losers": RED, "most_traded": WHITE}[k]
        F.heading(titles[k][0 if en else 1], color=hc)
        rows = sc["rows"]
        mx = max(abs(r["change"]) for r in rows) or 1
        y = 470
        for i, r in enumerate(rows, 1):
            d.rounded_rectangle([F.L, y, F.R, y + 200], 28, fill=(20, 34, 62))
            nm = f"{i}. " + short_name(r, lang)
            nm = fit(d, nm, font(46, True, lang), F.R - F.L - 230, rtl)
            text(d, (F.R - 40 if rtl else F.L + 40, y + 55), nm, font(46, True, lang), WHITE,
                 "rm" if rtl else "lm", rtl=rtl)
            text(d, (F.L + 40 if rtl else F.R - 40, y + 55), r["name"], font(34, False), MUTED,
                 "lm" if rtl else "rm")
            if k == "most_traded":
                info = money_words(r.get("Value.Traded") or 0, lang)
                text(d, (F.R - 40 if rtl else F.L + 40, y + 140), info, font(44, False, lang), MUTED,
                     "rm" if rtl else "lm", rtl=rtl)
                text(d, (F.L + 40 if rtl else F.R - 40, y + 140), f"{arrow(r['change'])} {pct(r['change'], True)}",
                     font(52, True, "ar"), col(r["change"]), "lm" if rtl else "rm")
            else:
                bw = (F.R - F.L - 420) * abs(r["change"]) / mx
                if rtl:
                    d.rounded_rectangle([F.R - 40 - bw, y + 115, F.R - 40, y + 165], 14, fill=col(r["change"]))
                    text(d, (F.L + 40, y + 140), pct(r["change"], True), font(56, True, "ar"), col(r["change"]), "lm")
                else:
                    d.rounded_rectangle([F.L + 40, y + 115, F.L + 40 + bw, y + 165], 14, fill=col(r["change"]))
                    text(d, (F.R - 40, y + 140), pct(r["change"], True), font(56, True, "ar"), col(r["change"]), "rm")
            y += 230
        if k != "most_traded":
            note = "Stocks with at least EGP 1M traded" if en else "أسهم اتداول عليها مليون جنيه أو أكتر"
            text(d, (W // 2, y + 20), note, font(30, False, lang), MUTED, "ma", rtl=rtl)

    elif k == "sectors":
        F.heading("Sectors today" if en else "القطاعات النهاردة")
        for i, (lab, key, label) in enumerate((("Best sector" if en else "أحسن قطاع", "best", sc["best_label"]),
                                               ("Weakest sector" if en else "أضعف قطاع", "worst", sc["worst_label"]))):
            y = 500 + i * 520
            v = sc[key]
            d.rounded_rectangle([F.L, y, F.R, y + 440], 36, fill=(20, 34, 62))
            text(d, (W // 2, y + 80), lab, font(44, True, lang), MUTED, "mm", rtl=rtl)
            for j, ln in enumerate(wrap(d, label, font(64, True, lang), F.R - F.L - 100, rtl)[:2]):
                text(d, (W // 2, y + 180 + j * 80), ln, font(64, True, lang), WHITE, "mm", rtl=rtl)
            text(d, (W // 2, y + 360), f"{arrow(v['change'])} {pct(v['change'], True)}", font(84, True, "ar"),
                 col(v["change"]), "mm")
        note = "Market-cap weighted average" if en else "متوسط مرجّح بالقيمة السوقية"
        text(d, (W // 2, 1560), note, font(30, False, lang), MUTED, "mm", rtl=rtl)

    elif k == "news":
        F.heading("In today's news" if en else "من أخبار النهاردة")
        y = 480
        for it in sc["items"]:
            s = it["stock"]
            d.rounded_rectangle([F.L, y, F.R, y + 520], 32, fill=(20, 34, 62))
            hdr = f"{short_name(s, lang)}  {pct(s['change'], True)}"
            text(d, (F.R - 40 if rtl else F.L + 40, y + 60), fit(d, hdr, font(44, True, lang), F.R - F.L - 80, rtl),
                 font(44, True, lang), col(s["change"]), "rm" if rtl else "lm", rtl=rtl)
            hrtl = any("؀" <= ch <= "ۿ" for ch in it["title"])
            for j, ln in enumerate(wrap(d, it["title"], font(42, False, "ar"), F.R - F.L - 80, hrtl)[:6]):
                text(d, (F.R - 40 if hrtl else F.L + 40, y + 140 + j * 58), ln, font(42, False, "ar"), WHITE,
                     "ra" if hrtl else "la", rtl=hrtl)
            text(d, (F.R - 40 if rtl else F.L + 40, y + 470), ("Source: " if en else "المصدر: ") + it["source"],
                 font(32, False, lang), MUTED, "rm" if rtl else "lm", rtl=rtl)
            y += 570

    elif k == "outro":
        text(d, (W // 2, 700), "EGX STOCKS TODAY", font(92, "x"), WHITE, "mm")
        text(d, (W // 2, 820), "البورصة المصرية اليوم", font(80, True, "ar"), GREEN, "mm", rtl=True)
        sub = "Every trading day after the close" if en else "كل يوم تداول بعد قفل الجلسة"
        text(d, (W // 2, 960), sub, font(46, False, lang), MUTED, "mm", rtl=rtl)
        d.rounded_rectangle([W // 2 - 260, 1100, W // 2 + 260, 1220], 60, fill=RED)
        text(d, (W // 2, 1160), "SUBSCRIBE" if en else "اشترك", font(60, True if rtl else "x", lang), WHITE, "mm",
             rtl=rtl)
        disc = "Data only. Not investment advice." if en else "رصد للأرقام وليس توصية بالبيع أو الشراء."
        text(d, (W // 2, 1400), disc, font(40, False, lang), MUTED, "mm", rtl=rtl)

    F.finish(path)


def assemble(scene_files, out_path, workdir):
    """scene_files: list of (png, mp3, seconds). Each clip lasts exactly as long as its voice line (+0.35s)."""
    ff = ffmpeg_exe()
    clips = []
    for i, (png, mp3, secs) in enumerate(scene_files):
        dur = secs + 0.35
        clip = workdir / f"clip_{i:02d}.mp4"
        vf = (f"scale={W}:{H},zoompan=z='min(zoom+0.0004,1.04)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(dur * 30) + 1}:s={W}x{H}:fps=30,"
              f"fade=t=in:st=0:d=0.2,fade=t=out:st={dur - 0.2:.2f}:d=0.2,format=yuv420p")
        subprocess.run([ff, "-y", "-loglevel", "error", "-loop", "1", "-i", str(png), "-i", str(mp3),
                        "-vf", vf, "-af", "apad", "-t", f"{dur:.2f}", "-r", "30",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", str(clip)], check=True)
        clips.append(clip)
    lst = workdir / "clips.txt"
    lst.write_text("".join(f"file '{c.name}'\n" for c in clips))
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", "-movflags", "+faststart", str(out_path)], check=True, cwd=workdir)
    return out_path
