"""Living motion for the vertical videos (Mr Samra, 21 Dec 2026: "I want the video to come to life").

Every frame is drawn, never a held still picture:
  * a living background: soft lights drift, the EGX30's own last 30 sessions glide by as a faint ghost chart,
    a perspective grid scrolls and small particles rise on an up day (green) or sink on a down day (red);
  * scenes change with a quick light sweep: the old graphics lift away, the new ones pop in with a small bounce;
  * a story-style progress bar at the top shows how far into the video you are.

Layout (verified 21 Dec 2026): Reels, TikTok and Shorts are 1080x1920. The Instagram and TikTok profile grids show
only the middle 3:4 (1080x1440, y 240-1680), and the apps' buttons and captions cover the right ~130 px and the
bottom ~420 px. So every word and number sits inside x 130-950, y 250-1500, centred on x 540.
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1080, 1920, 30
UP, DOWN, FLAT = (52, 211, 153), (251, 113, 133), (148, 163, 184)
GOLD, WHITE, MUTED = (250, 204, 21), (255, 255, 255), (190, 190, 220)
GRID_TOP, GRID_BOTTOM = 240, 1680          # what the 3:4 profile grid shows
SAFE_L, SAFE_R = 130, 950                  # clear of the right-hand buttons on every app, centred on 540


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_io(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def back(t, s=1.6):
    """ease out with a small overshoot: things land with a bounce"""
    t = clamp(t)
    return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2


def pulse(t, period=1.6):
    """0..1 ramp that repeats every period seconds"""
    return (t % period) / period


def _blob(size, color, alpha, inset=0.2):
    im = Image.new("L", (size, size), 0)
    ImageDraw.Draw(im).ellipse([size * inset, size * inset, size * (1 - inset), size * (1 - inset)], fill=int(255 * alpha))
    mask = im.filter(ImageFilter.GaussianBlur(size * 0.16))
    return Image.new("RGB", (size, size), color), mask


class LiveBG:
    """background that moves on its own; mood > 0 up day, < 0 down day"""

    def __init__(self, mood=0.0, hist=None, seed=7):
        rnd = random.Random(seed)
        self.mood = mood
        top, mid, bot = (16, 10, 42), (9, 12, 34), (4, 26, 48)
        sw, sh = 27, 48
        small = Image.new("RGB", (sw, sh))
        px = small.load()
        for y in range(sh):
            for x in range(sw):
                f = y / (sh - 1)
                a, b, k = (top, mid, f / 0.55) if f < 0.55 else (mid, bot, (f - 0.55) / 0.45)
                k = clamp(k + 0.08 * (1 - x / sw))
                px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))
        self.base = small.resize((W, H), Image.BICUBIC)
        mc = UP if mood > 0 else DOWN if mood < 0 else (90, 110, 160)
        # (sprite, mask, centre x, centre y, swing x, swing y, speed, phase)
        self.blobs = [(*_blob(1100, (124, 58, 237), 0.55), 860, 260, 160, 120, 0.11, 0.0),
                      (*_blob(1200, (14, 165, 233), 0.42), 160, 1600, 180, 140, 0.09, 1.7),
                      (*_blob(800, mc, 0.22), 540, 980, 260, 220, 0.13, 3.1)]
        # faint ghost chart of the real last sessions, wider than the frame so it can glide
        self.ghost = None
        if hist and len(hist) > 2:
            gw, gh = 1700, 520
            g = Image.new("L", (gw, gh), 0)
            gd = ImageDraw.Draw(g)
            lo, hi = min(hist), max(hist)
            pts = [(40 + (gw - 80) * i / (len(hist) - 1), gh - 40 - (gh - 80) * (v - lo) / ((hi - lo) or 1))
                   for i, v in enumerate(hist)]
            gd.polygon(pts + [(pts[-1][0], gh), (pts[0][0], gh)], fill=14)
            gd.line(pts, fill=46, width=6, joint="curve")
            self.ghost = (Image.new("RGB", (gw, gh), mc if mood else (140, 150, 210)), g)
        self.parts = [(rnd.uniform(SAFE_L - 100, SAFE_R + 100), rnd.uniform(0, H), rnd.uniform(2.5, 6.5),
                       rnd.uniform(40, 120), rnd.uniform(0, 6.28)) for _ in range(38)]

    def frame(self, t):
        img = self.base.copy()
        for sp, mk, cx, cy, sx, sy, sp_, ph in self.blobs:
            x = cx + sx * math.sin(t * sp_ * 6.28 / 6 + ph) - sp.width / 2
            y = cy + sy * math.cos(t * sp_ * 6.28 / 7 + ph) - sp.height / 2
            img.paste(sp, (int(x), int(y)), mk)
        if self.ghost:
            gi, gm = self.ghost
            x = int(-200 - 160 * (0.5 + 0.5 * math.sin(t * 0.25)))
            img.paste(gi, (x, 1080), gm)
        d = ImageDraw.Draw(img, "RGBA")
        # perspective floor grid, scrolling towards the viewer
        hz, vp = 1250, 540
        for k in range(9):
            f = ((k + (t * 0.35) % 1) / 9) ** 2
            y = hz + (H - hz) * f
            d.line([(0, y), (W, y)], fill=(150, 160, 255, int(10 + 30 * f)), width=2)
        for k in range(-8, 9):
            d.line([(vp + k * 30, hz), (vp + k * 260, H)], fill=(150, 160, 255, 16), width=2)
        # particles: rise on an up day, sink on a down day, drift on a flat one
        c = UP if self.mood > 0 else DOWN if self.mood < 0 else (180, 190, 255)
        dirn = -1 if self.mood >= 0 else 1
        for x, y, r, v, ph in self.parts:
            yy = (y + dirn * v * t) % (H + 80) - 40
            xx = x + 18 * math.sin(t * 0.9 + ph)
            a = int(60 + 70 * (0.5 + 0.5 * math.sin(t * 2.2 + ph)))
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(*c, a))
        return img


def fade(layer, a):
    if a >= 0.999:
        return layer
    out = layer.copy()
    out.putalpha(layer.getchannel("A").point(lambda v: int(v * clamp(a))))
    return out


def sweep(img, k):
    """a soft diagonal light streak crossing the screen at a scene change (k 0..1)"""
    if not 0 < k < 1:
        return
    d = ImageDraw.Draw(img, "RGBA")
    x = -500 + (W + 1000) * ease_io(k)
    a = int(70 * math.sin(math.pi * k))
    for i, wdt in enumerate((260, 150, 60)):
        d.polygon([(x - wdt, 0), (x + wdt, 0), (x + wdt - 600, H), (x - wdt - 600, H)], fill=(255, 255, 255, a // (3 - i) // 2))


def progress(img, segs, cur, k, alpha=1.0):
    """story-style bar: one segment per scene, the current one filling up"""
    if alpha <= 0:
        return
    d = ImageDraw.Draw(img, "RGBA")
    n = len(segs)
    gap, x0, x1, y = 10, SAFE_L, SAFE_R, GRID_TOP + 22
    w = (x1 - x0 - gap * (n - 1)) / n
    for i in range(n):
        a = x0 + i * (w + gap)
        d.rounded_rectangle([a, y, a + w, y + 8], 4, fill=(255, 255, 255, int(55 * alpha)))
        f = 1.0 if i < cur else (clamp(k) if i == cur else 0.0)
        if f > 0:
            d.rounded_rectangle([a, y, a + max(8, w * f), y + 8], 4,
                                fill=(*(GOLD if i == cur else WHITE), int(235 * alpha)))


def compose(bg, content, header, enter, leave, segs=None, cur=0, k=0.0, prog_a=1.0, flash=0.0):
    """one finished frame: background, header, the scene's graphics (lifting away when it leaves), progress, sweep"""
    img = bg
    if header is not None:
        img.paste(header, (0, 0), header)
    if leave > 0:
        e = ease_io(leave)
        content = fade(content, 1 - e)
        img.paste(content, (0, int(-70 * e)), content)
    else:
        img.paste(content, (0, 0), content)
    if segs:
        progress(img, segs, cur, k, prog_a)
    sweep(img, flash)
    return img


class Pipe:
    """raw frames straight into ffmpeg (no picture files on disk)"""

    def __init__(self, ff, out, fps=FPS, size=(W, H)):
        import subprocess
        self.p = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                   "-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
                                   "-preset", "veryfast", "-crf", "16", "-tune", "animation", "-pix_fmt", "yuv420p",
                                   str(out)], stdin=subprocess.PIPE)
        self.n = 0

    def add(self, img):
        self.p.stdin.write(img.convert("RGB").tobytes())
        self.n += 1

    def close(self):
        self.p.stdin.close()
        if self.p.wait() != 0:
            raise RuntimeError("ffmpeg could not encode the frames")


# ---------------------------------------------------------------------------------------------------------------
# 22 Dec 2026 (Mr Samra: the long YouTube reviews get the same 5-style look as the Shorts). The 16:9 version of the
# living background, one colour set per style; the review uses the style of that day's close Short.
STYLE_COLOURS = {   # (light 1, light 2, accent) - the accent is never the up green or the down red
    "twist": ((124, 58, 237), (14, 165, 233), (250, 204, 21)),
    "top5": ((217, 119, 6), (124, 58, 237), (251, 191, 36)),
    "chart": ((13, 148, 136), (37, 99, 235), (56, 189, 248)),
    "money": ((202, 138, 4), (5, 120, 110), (250, 204, 21)),
    "quiz": ((219, 39, 119), (124, 58, 237), (244, 114, 182)),
}


class LiveWide:
    """moving 16:9 background, drawn at 960x540 (the video scales it up; it is soft anyway)"""
    w, h = 960, 540

    def __init__(self, style="twist", mood=0.0, hist=None, seed=7):
        rnd = random.Random(seed)
        c1, c2, _ = STYLE_COLOURS.get(style, STYLE_COLOURS["twist"])
        self.mood = mood
        w, h = self.w, self.h
        top, bot = (16, 10, 42), (4, 22, 44)
        small = Image.new("RGB", (32, 18))
        px = small.load()
        for y in range(18):
            for x in range(32):
                k = clamp(y / 17 * 0.8 + 0.2 * (1 - x / 31))
                px[x, y] = tuple(int(top[i] + (bot[i] - top[i]) * k) for i in range(3))
        self.base = small.resize((w, h), Image.BICUBIC)
        mc = UP if mood > 0 else DOWN if mood < 0 else (90, 110, 160)
        self.blobs = [(*_blob(760, c1, 0.6, 0.32), 760, 90, 120, 60, 0.11, 0.0),
                      (*_blob(800, c2, 0.48, 0.32), 150, 470, 130, 60, 0.09, 1.7),
                      (*_blob(600, mc, 0.22, 0.32), 480, 280, 220, 90, 0.13, 3.1)]
        self.ghost = None
        if hist and len(hist) > 2:
            gw, gh = 1300, 200
            g = Image.new("L", (gw, gh), 0)
            gd = ImageDraw.Draw(g)
            lo, hi = min(hist), max(hist)
            pts = [(20 + (gw - 40) * i / (len(hist) - 1), gh - 20 - (gh - 40) * (v - lo) / ((hi - lo) or 1))
                   for i, v in enumerate(hist)]
            gd.polygon(pts + [(pts[-1][0], gh), (pts[0][0], gh)], fill=12)
            gd.line(pts, fill=40, width=3, joint="curve")
            self.ghost = (Image.new("RGB", (gw, gh), mc if mood else (140, 150, 210)), g)
        self.parts = [(rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(1.2, 3.2), rnd.uniform(12, 40),
                       rnd.uniform(0, 6.28)) for _ in range(46)]

    def frame(self, t):
        img = self.base.copy()
        for sp, mk, cx, cy, sx, sy, sp_, ph in self.blobs:
            x = cx + sx * math.sin(t * sp_ * 6.28 / 6 + ph) - sp.width / 2
            y = cy + sy * math.cos(t * sp_ * 6.28 / 7 + ph) - sp.height / 2
            img.paste(sp, (int(x), int(y)), mk)
        if self.ghost:
            gi, gm = self.ghost
            img.paste(gi, (int(-170 - 150 * (0.5 + 0.5 * math.sin(t * 0.2))), 300), gm)
        d = ImageDraw.Draw(img, "RGBA")
        hz, vp = 380, 480
        for k in range(7):
            f = ((k + (t * 0.3) % 1) / 7) ** 2
            y = hz + (self.h - hz) * f
            d.line([(0, y), (self.w, y)], fill=(150, 160, 255, int(8 + 26 * f)), width=1)
        for k in range(-12, 13):
            d.line([(vp + k * 40, hz), (vp + k * 160, self.h)], fill=(150, 160, 255, 13), width=1)
        c = UP if self.mood > 0 else DOWN if self.mood < 0 else (180, 190, 255)
        dirn = -1 if self.mood >= 0 else 1
        for x, y, r, v, ph in self.parts:
            yy = (y + dirn * v * t) % (self.h + 20) - 10
            xx = x + 8 * math.sin(t * 0.9 + ph)
            a = int(50 + 60 * (0.5 + 0.5 * math.sin(t * 2.2 + ph)))
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(*c, a))
        return img
