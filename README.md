# EGX Stocks Today | البورصة المصرية اليوم

Automatic daily video maker. Every trading day (Sun–Thu) at 14:15 Barcelona time it:

1. **Gets real data** from TradingView's EGX market scanner: EGX30/70/100, every stock's close and % change, value traded, sectors. Stops if the data is unchanged (holiday) or EGX30 is missing. Never guesses.
2. **Finds real news** (Google News, last 24h) that names today's biggest movers. Shown as "in today's news" with the source, not as a proven cause.
3. **Writes the voice script** in English and Arabic (on-screen text is always English), sentence by sentence from those numbers only.
4. **Makes the AI voice** for each scene (free Microsoft voices, or ElevenLabs if you add a key).
5. **Draws each scene** from the same numbers and cuts it to the exact length of its voice line, so picture and voice always match.

Output folder `videos/<date>/`:
- `EGX_<date>_EN-voice.mp4` and `EGX_<date>_AR-voice.mp4`: the SAME English visuals, one with an English AI voice and one with an Arabic AI voice (vertical Shorts, 1080x1920)
- `youtube_ar.txt`, `youtube_en.txt` (title, description, tags to paste)
- `script_ar.txt`, `script_en.txt`, `data.json` (the raw numbers, your proof)

## Commands (in Terminal, inside this folder)
- First time: `bash setup.command`
- Make today's video now: `./.venv/bin/python run.py --force`
- Voice samples: `./.venv/bin/python run.py --voices`
- Change voice: edit `"voices"` in `config.json`

## Files
`egx_data.py` data · `news.py` headlines · `script_writer.py` script + YouTube text · `tts.py` voice · `render.py` visuals + video · `run.py` runs everything.

## Cloud (GitHub Actions) — your Mac can be off
This folder is also a private GitHub repo. `.github/workflows/daily.yml` runs the same pipeline on GitHub's free servers every Sunday–Thursday at about 14:05 Barcelona time.
- **Get the videos:** GitHub → repo → **Actions** → latest "EGX daily video" run → **Artifacts** → download `EGX_<date>` (zip with both videos, scripts, YouTube text, data.json). Kept 14 days.
- **Make one now:** Actions → EGX daily video → **Run workflow** (tick *force* to remake today's).
- **If it fails:** GitHub emails you. Open the run and read the red step.
- Cost: free (about 5 min of the 2,000 free minutes a month per run).
- Note: the schedule is in UTC. When Spain moves to summer time (late March) the run happens at 15:05 Barcelona; change `5 13` to `5 12` in daily.yml then.

## Changes 1 Dec 2026 (Mr Samra's review of run #17)
- Arabic voice always opens with "أهلاً بيكم، النهارده في البورصة المصرية اليوم".
- Cleaner pronunciation (`v2/speak.py`): Arabic numbers are spoken as Egyptian words (prices as pounds + piasters,
  billions as "عشرة مليار وتلتمية مليون"), tricky words get vowel marks, English tickers/names are spelled or cleaned.
  The script still keeps digits so the number checker works; only the voice text is rewritten.
- "Why did the movers move" only appears when a mover has real same-day news.
- Sources are said once, in the closing, not after each number.
- Design: new opening screen (EGX30 + 30-day chart + top gainer/loser + value traded), chapter bar, animated titles,
  numbers count up from zero, ranked lists.
- Shorts: 4 English + 4 Arabic, 65–90 s, captions burned in (`shorts/EN_1..4`, `AR_1..4`). Same files for
  YouTube Shorts, TikTok, Instagram Reels and Facebook Reels.
- Daily Instagram post: `instagram_post.png` (4:5) + `instagram_caption.txt` (English + Arabic).
