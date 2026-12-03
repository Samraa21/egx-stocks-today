"""4 one-time starter posts for the new @egxstockstoday Instagram (4:5, 1080x1350) + captions.
Post them in this order (1 first), so on the grid they read: Welcome · What you get · When · Follow."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "v2"))
sys.path.insert(0, str(ROOT))
from anim import A, ACC, MUTED, UP, DOWN, WHITE, F  # noqa: E402
from post import _bg, PW, PH  # noqa: E402

OUT = ROOT / "starter_posts"
OUT.mkdir(exist_ok=True)


def canvas():
    base = _bg()
    ov = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    return base, ov, ImageDraw.Draw(ov)


def card(d, box, hl=None):
    d.rounded_rectangle(box, 30, fill=(255, 255, 255, 23), outline=A(hl, 0.9) if hl else (255, 255, 255, 51),
                        width=3 if hl else 1)


def logo(d, y=110, size=92):
    w1 = d.textlength("EGX ", font=F(size, "x"))
    w2 = d.textlength("TODAY", font=F(size, "x"))
    x = (PW - w1 - w2) / 2
    d.text((x, y), "EGX ", font=F(size, "x"), fill=WHITE)
    d.text((x + w1, y), "TODAY", font=F(size, "x"), fill=ACC)


def footer(d):
    d.text((PW / 2, 1270), "YouTube · TikTok · Instagram  @EGXStocksToday", font=F(28, "b"), fill=WHITE, anchor="mm")
    d.text((PW / 2, 1312), "Market data only · Not investment advice", font=F(22, "r"), fill=MUTED, anchor="mm")


def save(base, ov, name):
    Image.alpha_composite(base, ov).convert("RGB").save(OUT / name, quality=95)


# 1 Welcome
base, ov, d = canvas()
logo(d, 170, 120)
d.text((PW / 2, 360), "EGX STOCKS TODAY", font=F(44, "b"), fill=MUTED, anchor="mm")
d.text((PW / 2, 520), "The Egyptian stock market,", font=F(60, "x"), fill=WHITE, anchor="mm")
d.text((PW / 2, 600), "every trading day.", font=F(60, "x"), fill=WHITE, anchor="mm")
card(d, [130, 720, 950, 1010], ACC)
d.text((PW / 2, 790), "EGX30 · gainers & losers · EGP · gold", font=F(34, "b"), fill=WHITE, anchor="mm")
d.text((PW / 2, 860), "In English and Arabic", font=F(34, "b"), fill=ACC, anchor="mm")
d.text((PW / 2, 935), "Numbers from real market data", font=F(30, "r"), fill=MUTED, anchor="mm")
footer(d)
save(base, ov, "starter_1_welcome.png")

# 2 What you get
base, ov, d = canvas()
logo(d, 90, 80)
d.text((PW / 2, 250), "WHAT WE POST", font=F(56, "x"), fill=WHITE, anchor="mm")
items = [("Daily review", "Video after every session, English + Arabic"),
         ("Daily episode", "Stock Spotlight · Finance Explained · EGX vs the World"),
         ("Short clips & cards", "Shorts every day + the day's numbers and top movers"),
         ("Friday review", "The whole week in one video, every Friday")]
for i, (h, t) in enumerate(items):
    y = 340 + i * 215
    card(d, [70, y, 1010, y + 185])
    d.ellipse([105, y + 62, 165, y + 122], fill=A(ACC, 1))
    d.text((135, y + 92), str(i + 1), font=F(34, "x"), fill=(12, 12, 24), anchor="mm")
    d.text((200, y + 52), h, font=F(44, "x"), fill=WHITE)
    d.text((200, y + 112), t, font=F(26, "r"), fill=MUTED)
footer(d)
save(base, ov, "starter_2_what_we_post.png")

# 3 When
base, ov, d = canvas()
logo(d, 90, 80)
d.text((PW / 2, 250), "WHEN", font=F(56, "x"), fill=WHITE, anchor="mm")
rows = [("SUN – THU", "Daily review after the close", "around 3 PM Cairo", UP),
        ("EVERY DAY", "A new episode", "Spotlight · Explained · EGX vs the World", ACC),
        ("FRIDAY", "Weekly review", "the whole week in one video", (96, 165, 250))]
for i, (day, what, when, c) in enumerate(rows):
    y = 350 + i * 270
    card(d, [70, y, 1010, y + 235], c)
    d.text((115, y + 45), day, font=F(40, "x"), fill=c)
    d.text((115, y + 110), what, font=F(46, "x"), fill=WHITE)
    d.text((115, y + 172), when, font=F(30, "r"), fill=MUTED)
footer(d)
save(base, ov, "starter_3_when.png")

# 4 Follow
base, ov, d = canvas()
logo(d, 140, 100)
d.text((PW / 2, 360), "FULL VIDEOS ON YOUTUBE", font=F(54, "x"), fill=WHITE, anchor="mm")
card(d, [130, 460, 950, 700], ACC)
d.text((PW / 2, 540), "YouTube", font=F(40, "b"), fill=MUTED, anchor="mm")
d.text((PW / 2, 620), "@EGXStocksToday", font=F(72, "x"), fill=ACC, anchor="mm")
d.text((PW / 2, 790), "Link in bio", font=F(44, "b"), fill=WHITE, anchor="mm")
for i, t in enumerate(["We show market data, not tips.", "We never tell you to buy or sell.",
                       "The voice in our videos is AI-generated."]):
    d.text((PW / 2, 900 + i * 62), t, font=F(32, "r"), fill=MUTED, anchor="mm")
footer(d)
save(base, ov, "starter_4_follow.png")

caps = {
    "starter_1_welcome": [
        "Welcome to EGX Stocks Today 📈",
        "The Egyptian stock market, every trading day, in English and Arabic.",
        "EGX30, top gainers and losers, the Egyptian pound and gold, from real market data.", "",
        "أهلاً بيكم في البورصة المصرية اليوم.",
        "ملخص البورصة المصرية بعد كل جلسة، بالعربي والإنجليزي: إيجي إكس 30، أكتر الأسهم ارتفاعاً وتراجعاً، الجنيه والدهب.", "",
        "Market data only, not investment advice. | بيانات فقط وليست توصية.", "",
        "#EGX #EGX30 #EgyptStocks #البورصة_المصرية #البورصة_اليوم"],
    "starter_2_what_we_post": [
        "What you'll get here:",
        "1. A review after every session (English + Arabic)",
        "2. A new episode every day: Stock Spotlight, Finance Explained or EGX vs the World",
        "3. Short clips and daily cards: the numbers and the top movers",
        "4. A Friday review of the whole week", "",
        "هتلاقي هنا: مراجعة يومية بعد كل جلسة، حلقة جديدة كل يوم (سهم تحت المجهر، الفلوس ببساطة، البورصة المصرية والعالم)، فيديوهات قصيرة وكروت بالأرقام، ومراجعة أسبوعية كل جمعة.", "",
        "#EGX #EgyptStocks #البورصة_المصرية"],
    "starter_3_when": [
        "When we post:",
        "Sunday to Thursday: the daily review after the close, around 3 PM Cairo time.",
        "Every day: a new episode (Stock Spotlight, Finance Explained or EGX vs the World).",
        "Friday: the weekly review.", "",
        "مواعيدنا: من الحد للخميس بعد قفلة البورصة، وحلقة جديدة كل يوم، والمراجعة الأسبوعية كل جمعة.", "",
        "#EGX #EGX30 #البورصة_المصرية"],
    "starter_4_follow": [
        "The full videos are on YouTube: @EGXStocksToday (link in bio).",
        "We show market data, not tips. We never tell you to buy or sell. The voice in our videos is AI-generated.", "",
        "الفيديوهات الكاملة على يوتيوب: البورصة المصرية اليوم @EGXStocksToday (اللينك في البايو).",
        "بنعرض أرقام السوق بس، ومش بنقول لحد يشتري أو يبيع.", "",
        "#EGX #EgyptStocks #البورصة_المصرية"],
}
for k, v in caps.items():
    (OUT / f"{k}_caption.txt").write_text("\n".join(v), encoding="utf-8")
print("starter posts in", OUT)
