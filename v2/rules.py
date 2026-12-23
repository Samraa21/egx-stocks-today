"""Mr Samra's standing posting rules, in one place, so every day repeats them without being fixed again (21 Dec 2026).
shorts2.py writes them into posts_<lang>.json for every Short; publish.py follows them and the Telegram message
lists them next to each video that still goes up by hand.

  Every Short      1080x1920, about 58 s (never over 60), burned-in subtitles inside the app's safe area,
                   ends with a reason to follow: the EGX in 60 seconds, every trading day
  Look             every new video, short or long, has the look of the pinned intro (Mr Samra, 22 Dec 2026): moving
                   background, animated cards and numbers, popping words. The market Shorts rotate through the 5 styles
  Language         YouTube: English + Arabic. TikTok + Instagram: English only. Facebook: Arabic only
  Location         Cairo, Egypt on every TikTok, Instagram and Facebook post
  AI label         on, everywhere (the voice is AI generated)
  Cover            the designed title picture (<app>_<name>_cover.jpg), which is also the video's very first frame, on
                   every app, every day; long reviews use thumbnail_EN/AR.png. Never a random frame from the middle
  First comment    posted under every TikTok, Instagram and Facebook Short (text below); pinning is done in the app
  Order            the order the Shorts were made (close, then lesson +60 min, then money +120 min;
                   Saturday: the weekly review's three Shorts, 1 hour apart)
  Voices           English: Mark. Arabic: Mawardy (ElevenLabs). Never anyone's own or cloned voice
  Posting          always waits for the Telegram tap
  Week             Sunday to Thursday the daily videos, Friday the money explainer, Saturday the weekly review
  Intro            ONE per app (TikTok, Instagram, Facebook), pinned: what we post and when, never how it is made or
                   the daily styles (intro.py). YouTube has none. A new intro replaces the old one
"""

LANGS = {"youtube": ("en", "ar"), "tiktok": ("en",), "instagram": ("en",), "facebook": ("ar",)}
LOCATION = "Cairo, Egypt"
AI_LABEL = True
COVER = {"tiktok": "Edit cover, then the very first frame (or upload the cover picture)",
         "instagram": "Edit cover, then add the cover picture sent under the video BEFORE sharing (Instagram picks a random frame otherwise)",
         "facebook": "choose the very first frame, or upload the cover picture",
         "youtube": "upload the cover picture as the thumbnail"}
MAX_SECS, TARGET_SECS = 60.0, 58.0

FIRST_COMMENT = {
    "close": {"en": "Which Egyptian stock should we check next? Tell us below. Follow for the EGX in 60 seconds, every trading day.",
              "ar": "عايزنا نتكلم عن أنهي سهم المرة الجاية؟ اكتبه هنا. وتابع الصفحة عشان البورصة في ستين ثانية كل يوم تداول."},
    "open": {"en": "Where do you think the EGX30 closes today? Guess below, and follow for the close.",
             "ar": "متوقع EGX30 يقفل فين النهارده؟ اكتب توقعك هنا، وتابع الصفحة عشان القفلة."},
    "lesson": {"en": "What should the next beginner lesson be about? Tell us below.",
               "ar": "عايز الدرس الجاي عن إيه؟ اكتبه هنا."},
    "money": {"en": "What money topic should we explain next? Tell us below.",
              "ar": "عايز نشرح إيه في الفلوس المرة الجاية؟ اكتبه هنا."},
    "week": {"en": "Which stock surprised you this week? Tell us below. Follow for the EGX in 60 seconds, every trading day.",
             "ar": "أنهي سهم فاجئك الأسبوع ده؟ اكتبه هنا. وتابع الصفحة عشان البورصة في ستين ثانية كل يوم تداول."},
    "explainer": {"en": "What should next Friday's money explainer be about? Tell us below.",
                  "ar": "عايز نشرح إيه الجمعة الجاية؟ اكتبه هنا."},
    "intro": {"en": "Which market or money word should we explain first? Write it here.",
              "ar": "عايزنا نشرح أنهي كلمة من البورصة أو الفلوس الأول؟ اكتبها هنا."},
}


def for_post(app, kind, lang):
    """the fields every Short's entry in posts_<lang>.json carries"""
    social = app != "youtube"
    return {"location": LOCATION if social else "", "ai_label": AI_LABEL,
            "first_comment": FIRST_COMMENT.get(kind, FIRST_COMMENT["close"])[lang] if social else ""}


def checklist(app):
    """the one-line reminder sent on Telegram before each app's videos"""
    lang = " + ".join(x.upper() for x in LANGS[app])
    name = {"tiktok": "TikTok", "instagram": "Instagram", "facebook": "Facebook", "youtube": "YouTube"}[app]
    return (f"{name} ({lang} only): post in this order. For each one: location {LOCATION}; "
            f"cover: {COVER[app]}; AI-generated label ON; paste the caption, then post the first comment under it (sent after each video).")
