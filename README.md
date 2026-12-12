# Daily Shorts Bot

Every day at 10:07 IST, GitHub Actions:

1. **Finds viral clips** from your approved streamers (max 10):
   - **Twitch:** clips from the last 48 h (official Helix API)
   - **YouTube:** recent uploads/VODs (YouTube Data API); the viral moment is picked from YouTube's "most replayed" heatmap
   - **Virality score** = how far the clip beats that streamer's normal clip views × how fast it's gaining views
2. **Downloads** the top clip it hasn't used before (`yt-dlp`)
3. **Transforms** it: Whisper auto-captions, a Gemini-written hook with an AI voiceover, a title card, a streamer credit and your channel brand. The output is 1080×1920 with a blurred background
4. **Uploads** to your channel with an AI title, description, tags and a link to the original
5. **Saves** what it uploaded to `data/history.json` so it never posts the same clip twice

If a clip fails (no audio, too long, download blocked), it tries the next one, up to 5.

---

## Setup (about 30 min, once)

### 1. Put the code on GitHub
Create a **private** repo and push this folder to it.

### 2. Choose your streamers (`config.yaml`)
```bash
TWITCH_CLIENT_ID=... TWITCH_CLIENT_SECRET=... python scripts/suggest_top_streamers.py --language en
```
This lists the biggest Twitch streamers live right now. Check each one's clipping rules (stream description, Discord, clipping program). Add up to 10 to `config.yaml`, and set `clip_permission: true` only for streamers who allow clipping. The bot ignores everyone else. YouTube streamers need their `UC…` channel ID.

### 3. Get API keys
| Secret | Where to get it |
|---|---|
| `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET` | dev.twitch.tv/console → Register Application (any redirect URL, e.g. `http://localhost`) |
| `YOUTUBE_API_KEY` | Google Cloud Console → enable **YouTube Data API v3** → Credentials → API key |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | Run `scripts/get_youtube_refresh_token.py` on your PC (steps are at the top of the file) |
| `GEMINI_API_KEY` | aistudio.google.com → Get API key (optional; without it the bot uses template hooks). Separate from the Gemini app subscription |

Add each one under **repo → Settings → Secrets and variables → Actions → New repository secret**.

> ⚠️ On the OAuth consent screen, click **Publish app**. If the app stays in "Testing", the refresh token expires after 7 days and uploads stop.

### 4. Test it
**Actions → Daily Short → Run workflow**. To test locally without uploading:
```bash
pip install -r requirements.txt     # also needs ffmpeg installed
python -m bot.main --list           # show ranked viral candidates
python -m bot.main --no-upload      # build the Short into output/
```

---

## Things to know

- **Uploads may start as private.** Google locks uploads from new, unaudited API projects to private. Publish them by hand from YouTube Studio, or apply for the "YouTube API Services audit" in Google Cloud to unlock public uploads.
- **API quota:** one upload costs about 1,600 of your 10,000 free daily units. One Short a day fits easily.
- **YouTube downloads from GitHub Actions** often get blocked ("confirm you're not a bot") because GitHub's servers are datacenter IPs. When that happens, the bot falls back to Twitch clips. If you want YouTube sources to work reliably, run the bot on your own PC (Task Scheduler / cron) instead. Downloading from YouTube is also against YouTube's Terms of Service, so Twitch is the safer source.
- **Copyright:** only clip streamers who allow it, and keep the credit and original link (the bot adds both). Captions, commentary and branding help with YouTube's "reused content" rule for monetization, but they don't replace permission.
- **Change the time:** edit the `cron` line in `.github/workflows/daily-short.yml` (it's in UTC).

## Files
```
config.yaml                    streamers, thresholds, voice, privacy
bot/main.py                    the daily pipeline
bot/sources/twitch.py          Twitch clip discovery + scoring
bot/sources/youtube.py         YouTube discovery + scoring
bot/download.py                download + "most replayed" segment picker
bot/captions.py                Whisper transcription → styled subtitles
bot/commentary.py              Gemini hook/title/description/tags
bot/tts.py                     edge-tts voiceover
bot/render.py                  ffmpeg 9:16 composition
bot/upload.py                  YouTube upload
scripts/                       one-time helpers
.github/workflows/daily-short.yml
```
