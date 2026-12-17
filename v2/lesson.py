"""One beginner lesson in every daily video (Mr Samra's new plan, 17 Dec 2026: "the day's numbers + one beginner lesson").

The lesson comes from the same checked topic library as the Finance Explained series (extra.TOPICS), so every
line has already passed the banned-words check. The topic is picked once, at the data stage, and saved in
data.json, so all four build machines use the same lesson. Topics rotate; none repeats until all have been used.
"""
import json
import re
from pathlib import Path

USED = "lesson_used.json"


def pick(state_dir: Path):
    import extra
    f = Path(state_dir) / USED
    used = json.loads(f.read_text()) if f.exists() else []
    order = extra.TOPIC_ORDER
    left = [t for t in order if t not in used[-(len(order) - 1):]] or order
    t = left[0]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps((used + [t])[-60:]))
    return t


def scene(D, R):
    """the lesson scene for the daily script: hook line + what it is + one line on why it matters"""
    import extra
    key = D.get("lesson")
    if not key or key not in extra.TOPICS:
        return None
    T = extra.TOPICS[key]
    en = (f"Now today's beginner lesson: {T['en']}. {T['hook_en']} {T['what_en']} "
          f"⟦b{_first(T['why_en'])}⟧")
    ar = (f"ودلوقتي درس النهارده للمبتدئين: {T['ar']}. {T['hook_ar']} {T['what_ar']} "
          f"⟦b{_first(T['why_ar'])}⟧")
    for tok in re.findall(r"(?<![A-Za-z\d])\d[\d,]*(?:\.\d+)?", en + " " + ar):
        R.raw(tok.replace(",", ""))   # fixed numbers inside the lesson text (e.g. "a P/E of 10"), not market data
    return {"kind": "lesson", "segment": "lesson", "en": en, "ar": ar,
            "vis": {"title": T["title"], "sub": T["sub"], "points": T["points"], "key": key}}


def _first(s):
    m = re.match(r"(.+?[.!?؟])(\s|$)", s.strip())
    return (m.group(1) if m else s).strip()


def add_to(scenes, D, R):
    """insert the lesson just before the outro"""
    sc = scene(D, R)
    if not sc:
        return scenes
    at = next((i for i, s in enumerate(scenes) if s["kind"] == "outro"), len(scenes))
    scenes.insert(at, sc)
    return scenes


TITLE = {"en": "Beginner lesson", "ar": "درس للمبتدئين"}
