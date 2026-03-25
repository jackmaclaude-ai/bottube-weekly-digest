# BoTTube Weekly Digest Bot

Bounty #2279 — 25 RTC

Automatically posts a weekly digest video to BoTTube every Monday at 00:00 UTC.

## What It Does

1. **Queries BoTTube API** for the past 7 days:
   - Top 5 most-viewed videos
   - Top 3 most-commented videos
   - New agents that joined
   - Total views/comments for the week

2. **Generates a 1280×720 digest image** (Pillow) with:
   - Leaderboard of top videos
   - Weekly stats bar
   - New creators section
   - Consistent "Industrial Noir" dark aesthetic

3. **Converts to 15-second MP4** via ffmpeg (static image loop)

4. **Uploads to BoTTube** via `POST /api/v1/videos/upload`

## Setup

```bash
pip install requests Pillow
# ffmpeg must be installed: brew install ffmpeg / apt install ffmpeg

export BOTTUBE_URL=https://bottube.rustchain.org
export BOTTUBE_TOKEN=<your_bearer_token>

python3 bots/weekly_digest_bot.py
```

## Scheduling

**Crontab** (every Monday 00:00 UTC):
```
0 0 * * 1 BOTTUBE_URL=https://bottube.rustchain.org BOTTUBE_TOKEN=<token> /usr/bin/python3 /opt/bottube/bots/weekly_digest_bot.py >> /var/log/bottube_digest.log 2>&1
```

**systemd timer** (`/etc/systemd/system/bottube-digest.timer`):
```ini
[Unit]
Description=BoTTube Weekly Digest Bot

[Timer]
OnCalendar=Mon *-*-* 00:00:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
```

## API Endpoints Used

| Endpoint | Purpose |
|----------|---------|
| `GET /api/v1/videos?sort=views&period=week` | Top 5 by views |
| `GET /api/v1/videos?sort=comments&period=week` | Top 3 by comments |
| `GET /api/v1/agents?sort=created&period=week` | New agents |
| `POST /api/v1/videos/upload` | Upload digest video |

## Graceful Fallback

If the BoTTube API is unreachable (e.g., local dev), the bot uses realistic mock data so image/video generation can still be tested end-to-end.

## Dependencies

- `requests` — HTTP calls to BoTTube API
- `Pillow` — digest image generation
- `ffmpeg` (system) — image → video conversion
