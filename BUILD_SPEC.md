# EGX Stocks Today: Daily Review Video, build spec (v2)

Owner: Hamza Samra. Decided 23 Nov 2026. This replaces the 55-second Shorts-only pipeline. Reuse its code (egx_data.py, news.py, tts.py, render.py, run.py) wherever it helps.

## 1. What gets made every EGX trading day (Sunday to Thursday)
Output folder: `videos/<YYYY-MM-DD>/`. Must be ready by **15:00 Barcelona time**. The job starts at 14:15.

| File | Spec |
|---|---|
| `review_EN.mp4` | 16:9, 1920x1080, 30 fps, **5 to 7 min**, English AI voice |
| `review_AR.mp4` | **Same English visuals**, Arabic AI voice (Egyptian), length follows the Arabic voice |
| `shorts/EN_1..3.mp4`, `shorts/AR_1..3.mp4` | 9:16, 1080x1920, 30 to 60 s each, cut and re-laid-out from 3 segments: (1) the EGX30 move, (2) top gainer and top loser, (3) EGP + gold |
| `thumbnail.png` | 1280x720, design C, big EGX30 % move + a 3 to 5 word headline |
| `review_EN.srt`, `review_AR.srt` | subtitles for YouTube upload (not burned in) |
| `youtube_*.txt` | title, description with chapters (timestamps), tags, sources, disclaimer, AI-voice disclosure, for each long video and each Short |
| `data.json` | every number used, with its source and fetch time |
| `script_EN.md`, `script_AR.md` | final narration per segment |

## 2. Design: style C, "dark gradient modern"
Reference image: `design_reference.png` in this folder. Match it.
- Background: deep purple-to-teal gradient (#120A26 to #06283C) with soft blurred glow blobs (purple #7C3AED, sky #0EA5E9).
- Glass cards: white at about 9% opacity, a 1 px white border at about 20%, radius 24.
- Text white. Muted text #BEBEDC. Up #34D399. Down #FB7185. Accent #FACC15. Font: Inter (in fonts/). DejaVu Sans only for arrows and Arabic.
- Header bar on every screen: "EGX STOCKS TODAY · DAILY MARKET REVIEW · <date>". Bottom: a scrolling ticker bar with real closes of the top 15 stocks by value.
- **Animation is required** (no static slides): line charts draw on left to right, bars grow, numbers count up, cards slide or fade in, smooth transitions between segments, slow drift on the background glow. Use Python (Pillow + matplotlib frames to ffmpeg) or Remotion if Node is available. Choose whichever gives the best result and renders both videos in under 15 minutes on a MacBook Air M5.
- Every chart shows its source in small text (for example "Source: TradingView · EGX").

## 3. Segments (about 6 min total)
1. **Hook (0:00 to 0:20).** The day's headline in one sentence, plus the EGX30 % move.
2. **Market overview (about 60 s).** EGX30 intraday chart with the previous close line. Cards for EGX30, EGX70 EWI and EGX100 EWI (close, % change, points). Breadth bar (up/flat/down). Total value traded. Market cap and its change.
3. **What moved the Egyptian market today (about 70 s).** Claude's analysis of **Egypt-relevant drivers only**: CBE decisions, EGP moves, government and IMF news, company disclosures, large deals, foreign flows, and regional events only when they clearly hit Egypt. Each driver on screen as a card with a real headline and its source. Nothing unrelated to Egypt's market.
4. **Top 5 gainers and top 5 losers (about 70 s).** Animated bar charts (only stocks with at least EGP 1M traded). For each of the top 2 in each list, one line on why, but only if a real news item exists; otherwise say "no company news today".
5. **Most traded + sectors (about 50 s).** Top 5 by value. A sector bar chart (market-cap weighted). A **market heatmap** (treemap of the largest ~40 stocks: size = market cap, colour = % change).
6. **Who bought and who sold (about 30 s).** Net buying/selling by Egyptians, Arabs and foreigners, and retail vs institutions, from the EGX daily session summary or Arab Finance's closing report. If it isn't published by run time, **skip the segment** (no guessing).
7. **The Egyptian pound (about 30 s).** USD/EGP and EUR/EGP (CBE official rate first, market rate as a fallback, labelled), day change, and a 30-day mini chart.
8. **Gold and silver (about 40 s).** Egypt: 21K and 24K gold per gram in EGP, and silver per gram in EGP (local prices, from two sources, using the one stated). Global: gold and silver per ounce in USD with day change. One sentence linking gold to the EGP if the data supports it.
9. **What to watch tomorrow (about 30 s).** Scheduled, confirmed items only: dividend and ex-dates, earnings, general assemblies, CBE MPC meetings, major IPOs or offerings, economic data releases.
10. **Outro (about 15 s).** "Data only, not investment advice. Voice is AI-generated." Subscribe.

## 4. How the daily run works
1. **launchd** (Sunday to Thursday at 14:15 local) runs `daily.sh`, which runs **Claude Code headless** (`claude -p` with `daily_prompt.md` and only the tools it needs) from this folder.
2. **Collect data in code** (`collect.py`) into `data.json`. Every value carries its `source` and `fetched_at`. Sources: TradingView scanner (stocks and indices). An intraday EGX30 source (find one that works, for example Yahoo `^CASE30`, or the Halan Borsa connector if Claude Code has it). CBE for the EGP. Local Egyptian gold price sites (two, cross-checked). Global gold and silver (for example Yahoo `GC=F`/`SI=F` or spot). The EGX or Arab Finance closing report for investor flows.
3. **Claude researches** today's Egypt-only market news (web search, Egyptian and Arab financial outlets) and writes `script_EN.md` and `script_AR.md` (Egyptian-Arabic narration), segment by segment. **Numbers in the script are written as tokens** (for example `{{egx30.change_pct}}`) and filled in by code from data.json.
4. **Number checker (must pass):** after filling in the tokens, every number in the final scripts and on every rendered card must exist in data.json (allow normal rounding). If the check fails, the run stops and nothing is rendered.
5. **Voice:** edge-tts, `en-US-AndrewNeural` and `ar-EG-ShakirNeural` (from config.json; ElevenLabs later via the existing setting). One audio file per segment. Visual timing follows the audio, so picture and voice stay in sync. Make SRTs from word timings.
6. **Render** the long videos, Shorts and thumbnail. Run ffprobe checks: durations, audio present, 1080p.
7. **macOS notification:** "EGX review ready: EGX30 ±x.xx%". Open the folder.
8. **Publishing is NOT done by this job.** Hamza checks the video, then uses the egx-daily-video skill in Claude (the Posty plugin) to upload.

## 5. Guards
- Weekend or holiday, or data unchanged since the last run: no video, logged.
- A missing data section skips its segment and the narration says it plainly. Never estimate.
- No buy or sell advice, no price targets, no "you should buy".
- Total long-video length stays between 5:00 and 7:00. Tune segment depth, not speaking speed.
- Log every run to `logs/`. On failure, send a notification with the reason.

## 6. Done means
A real run for the latest session produces every file in section 1. The checker passes. Both long videos are 5 to 7 min. Frames from every segment have been checked by eye against design_reference.png and data.json. The launchd job is loaded.
