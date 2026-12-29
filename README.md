# EGX Stocks Today | البورصة المصرية اليوم

The one video pipeline for the channel. Full guide: the "Pipeline guide" and "The new pipeline" tabs in the EGX Stocks Overview doc.

## What runs
- `.github/workflows/daily.yml` ("EGX daily video"): after the EGX close, Sun–Thu (and a Saturday weekly review). Gets real data, writes the EN and AR scripts, voices them (ElevenLabs if `ELEVENLABS_API_KEY` is set, otherwise the free stock voice), builds the long review per language, 10 per-app Shorts, thumbnails, covers, captions and subtitles.
- `.github/workflows/publish.yml` ("EGX auto-post"): sends everything to Telegram first. Nothing goes public until the one tap there. Then it uploads to YouTube (with EN + AR subtitles) and posts to TikTok, Instagram and Facebook where their keys are set; otherwise it sends those files to Telegram to post by hand.

## The upload check
Every evening at 20:00 Cairo a bot (`v2/audit.py`, workflow "EGX upload check") looks at what is really up and sends one
Telegram message: what is fine, what is missing or wrong, and what it can't see. If something was open it looks again at 23:00.
To check any day by hand: Actions > EGX upload check > Run workflow > date. It never posts or changes anything.

An app without its key can't be read. After posting there by hand, write the links in `state/by_hand/<date>.json`:
`{"tiktok": {"close": "https://...", "lesson": "https://...", "money": "https://..."}, "instagram": {...}, "facebook": {...}}`
(Saturday: `week1`, `week2`, `week3`; Friday: `explainer`).

## Code (`v2/`)
`collect.py` data · `script.py` + `script_writer.py` scripts · `speak.py` voice text · `make.py` long review and voice · `anim.py`, `anim_v.py`, `anim_x.py` drawing · `shorts2.py` per-app Shorts · `intro.py` intros · `lesson.py` beginner lesson · `weekly.py` Saturday review · `extra.py` thumbnails · `publish.py` Telegram ask and uploads · `platforms.py` TikTok, Instagram, Facebook · `preflight.py` secrets check.

## Secrets (GitHub → Settings → Secrets and variables → Actions)
`ELEVENLABS_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, `META_PAGE_TOKEN`, `META_PAGE_ID`, `IG_USER_ID`, `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN`. Never commit keys or videos: this repo is public.
