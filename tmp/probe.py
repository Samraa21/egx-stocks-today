import json, os, sys
sys.path.insert(0, "v2")
import audit, publish
real = audit.cover_match
def loud(f, urls):
    c = real(f, urls); print("   cover", f.name, c and round(c, 3)); return c
audit.check_app.__defaults__  # (playlists, cover, comments)
audit.check_app.__defaults__ = (None, loud, audit.comments)
for d in sys.argv[1:]:
    print("=====", d); print(audit.report(d, audit.run_day(d)))
# calibration: every live cover of 27 Dec against every designed one
from pathlib import Path
want = [w for w in audit.wanted(Path("/tmp/audit_2026-12-27")) if w["app"] == "youtube"]
posts, _ = audit.seen_youtube(); got, _ = audit.pair(want, posts)
print("=== scores: right pair, then the best wrong one")
for i, w in enumerate(want):
    if i in got:
        s = [round(real(x["cover"], got[i]["cover"]) or 0, 3) for x in want]
        print(audit.label(w), s[i], max(v for k, v in enumerate(s) if k != i), got[i]["at"].isoformat())
