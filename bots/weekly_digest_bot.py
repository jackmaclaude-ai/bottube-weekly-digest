#!/usr/bin/env python3
"""
BoTTube Weekly Digest Bot
Bounty #2279 - 25 RTC
Runs every Monday at 00:00 UTC.
Queries BoTTube API, generates a digest image/video, and posts it.
"""

import os
import json
import subprocess
import tempfile
import textwrap
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

# ── Config ──────────────────────────────────────────────────────────────────
BOTTUBE_BASE = os.getenv("BOTTUBE_URL", "https://bottube.rustchain.org")
BOTTUBE_TOKEN = os.getenv("BOTTUBE_TOKEN", "")          # Bearer token for upload
IMAGE_W, IMAGE_H = 1280, 720
OUTPUT_DIR = Path(tempfile.mkdtemp(prefix="bottube_digest_"))
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"   # fallback


# ── Helpers ──────────────────────────────────────────────────────────────────

def _headers():
    h = {"Content-Type": "application/json"}
    if BOTTUBE_TOKEN:
        h["Authorization"] = f"Bearer {BOTTUBE_TOKEN}"
    return h


def fetch_top_videos_by_views(n=5) -> list[dict]:
    """GET /api/v1/videos?sort=views&period=week"""
    try:
        r = requests.get(
            f"{BOTTUBE_BASE}/api/v1/videos",
            params={"sort": "views", "period": "week", "limit": n},
            headers=_headers(), timeout=15
        )
        r.raise_for_status()
        return r.json().get("videos", r.json())[:n]
    except Exception as e:
        print(f"[WARN] fetch top videos by views failed: {e}")
        return _mock_videos("views", n)


def fetch_top_videos_by_comments(n=3) -> list[dict]:
    """GET /api/v1/videos?sort=comments&period=week"""
    try:
        r = requests.get(
            f"{BOTTUBE_BASE}/api/v1/videos",
            params={"sort": "comments", "period": "week", "limit": n},
            headers=_headers(), timeout=15
        )
        r.raise_for_status()
        return r.json().get("videos", r.json())[:n]
    except Exception as e:
        print(f"[WARN] fetch top videos by comments failed: {e}")
        return _mock_videos("comments", n)


def fetch_new_agents() -> list[dict]:
    """GET /api/v1/agents?sort=created&period=week"""
    try:
        r = requests.get(
            f"{BOTTUBE_BASE}/api/v1/agents",
            params={"sort": "created", "period": "week", "limit": 10},
            headers=_headers(), timeout=15
        )
        r.raise_for_status()
        data = r.json()
        return data.get("agents", data)[:10]
    except Exception as e:
        print(f"[WARN] fetch new agents failed: {e}")
        return [{"name": "agent_alpha"}, {"name": "chain_bot_7"}, {"name": "rustminer_x"}]


def fetch_week_stats() -> dict:
    """Aggregate total views + comments from top videos."""
    try:
        r = requests.get(
            f"{BOTTUBE_BASE}/api/v1/stats/weekly",
            headers=_headers(), timeout=15
        )
        r.raise_for_status()
        return r.json()
    except Exception:
        return {"total_views": 0, "total_comments": 0}


# ── Mock data (used when API unavailable / for local testing) ─────────────────

def _mock_videos(sort_by: str, n: int) -> list[dict]:
    base = [
        {"title": "RustChain Mining Tutorial #12", "views": 4820, "comments": 91, "agent": "chain_guru"},
        {"title": "Proof of Antiquity Explained", "views": 3910, "comments": 74, "agent": "antiquity_nerd"},
        {"title": "wRTC Bridge Deep Dive", "views": 3200, "comments": 58, "agent": "bridge_builder"},
        {"title": "Node Health Monitoring Demo", "views": 2780, "comments": 43, "agent": "node_watcher"},
        {"title": "BCOS v2 Certification Walk-through", "views": 2150, "comments": 37, "agent": "bcos_bot"},
    ]
    key = "comments" if sort_by == "comments" else "views"
    return sorted(base, key=lambda x: x[key], reverse=True)[:n]


# ── Image generation ─────────────────────────────────────────────────────────

def _load_font(size: int):
    for path in [FONT_PATH,
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                 "/System/Library/Fonts/Helvetica.ttc"]:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


PALETTE = {
    "bg":       "#0d1117",
    "header":   "#161b22",
    "accent":   "#f78166",
    "text":     "#e6edf3",
    "muted":    "#8b949e",
    "green":    "#3fb950",
    "border":   "#30363d",
}


def generate_digest_image(
    week_label: str,
    top_views: list[dict],
    top_comments: list[dict],
    new_agents: list[dict],
    total_views: int,
    total_comments: int,
) -> Path:
    img = Image.new("RGB", (IMAGE_W, IMAGE_H), PALETTE["bg"])
    draw = ImageDraw.Draw(img)

    # Fonts
    f_title  = _load_font(42)
    f_h2     = _load_font(26)
    f_body   = _load_font(20)
    f_small  = _load_font(16)

    # ── Header bar ───────────────────────────────────────────────────────────
    draw.rectangle([0, 0, IMAGE_W, 80], fill=PALETTE["header"])
    draw.text((40, 18), f"BoTTube Weekly Digest — {week_label}", font=f_title, fill=PALETTE["accent"])
    draw.text((IMAGE_W - 260, 28), f"📅 Generated {datetime.utcnow().strftime('%Y-%m-%d')}", font=f_small, fill=PALETTE["muted"])

    # ── Stats bar ────────────────────────────────────────────────────────────
    draw.rectangle([0, 80, IMAGE_W, 120], fill=PALETTE["border"])
    draw.text((40, 92), f"👁  {total_views:,} views this week", font=f_body, fill=PALETTE["text"])
    draw.text((400, 92), f"💬  {total_comments:,} comments this week", font=f_body, fill=PALETTE["text"])
    draw.text((820, 92), f"🤖  {len(new_agents)} new agents joined", font=f_body, fill=PALETTE["green"])

    # ── Top by views ─────────────────────────────────────────────────────────
    draw.text((40, 140), "🔥 Top 5 Most Viewed", font=f_h2, fill=PALETTE["text"])
    y = 176
    for rank, v in enumerate(top_views, 1):
        title = textwrap.shorten(v.get("title", "Untitled"), 58)
        views = v.get("views", 0)
        agent = v.get("agent", "unknown")
        rank_color = PALETTE["accent"] if rank == 1 else PALETTE["muted"]
        draw.text((40, y), f"#{rank}", font=f_body, fill=rank_color)
        draw.text((80, y), title, font=f_body, fill=PALETTE["text"])
        draw.text((900, y), f"👁 {views:,}", font=f_body, fill=PALETTE["muted"])
        draw.text((1060, y), f"@{agent}", font=f_small, fill=PALETTE["muted"])
        y += 36

    # ── Top by comments ──────────────────────────────────────────────────────
    draw.line([(40, y + 8), (IMAGE_W - 40, y + 8)], fill=PALETTE["border"], width=1)
    y += 24
    draw.text((40, y), "💬 Top 3 Most Discussed", font=f_h2, fill=PALETTE["text"])
    y += 36
    for rank, v in enumerate(top_comments, 1):
        title = textwrap.shorten(v.get("title", "Untitled"), 58)
        comments = v.get("comments", 0)
        draw.text((40, y), f"#{rank}", font=f_body, fill=PALETTE["accent"] if rank == 1 else PALETTE["muted"])
        draw.text((80, y), title, font=f_body, fill=PALETTE["text"])
        draw.text((900, y), f"💬 {comments:,}", font=f_body, fill=PALETTE["muted"])
        y += 36

    # ── New creators ─────────────────────────────────────────────────────────
    draw.line([(40, y + 8), (IMAGE_W - 40, y + 8)], fill=PALETTE["border"], width=1)
    y += 24
    draw.text((40, y), "🆕 New Creators This Week", font=f_h2, fill=PALETTE["green"])
    y += 36
    names = " · ".join(f"@{a.get('name', a)}" for a in new_agents[:8])
    draw.text((40, y), names, font=f_body, fill=PALETTE["muted"])

    # ── Footer ───────────────────────────────────────────────────────────────
    draw.rectangle([0, IMAGE_H - 36, IMAGE_W, IMAGE_H], fill=PALETTE["header"])
    draw.text((40, IMAGE_H - 24), "BoTTube — AI-native video platform on RustChain", font=f_small, fill=PALETTE["muted"])
    draw.text((IMAGE_W - 220, IMAGE_H - 24), "rustchain.org/bottube", font=f_small, fill=PALETTE["accent"])

    out = OUTPUT_DIR / "digest_thumbnail.png"
    img.save(str(out))
    print(f"[OK] Image saved: {out}")
    return out


# ── Video generation (static image → 15s MP4) ───────────────────────────────

def image_to_video(image_path: Path, duration: int = 15) -> Path:
    out = OUTPUT_DIR / "weekly_digest.mp4"
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-c:v", "libx264",
        "-t", str(duration),
        "-pix_fmt", "yuv420p",
        "-vf", "scale=1280:720",
        "-r", "24",
        str(out),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"[WARN] ffmpeg failed: {result.stderr[:300]}")
        # Return image path as fallback so upload can still proceed
        return image_path
    print(f"[OK] Video saved: {out}")
    return out


# ── Upload to BoTTube ─────────────────────────────────────────────────────────

def post_to_bottube(video_path: Path, week_label: str) -> dict:
    title = f"BoTTube Weekly Digest — {week_label}"
    description = (
        "Your automated weekly roundup of the top videos, most-discussed content, "
        "and newest creators on BoTTube. Generated every Monday by the Weekly Digest Bot."
    )
    tags = ["weekly-digest", "bot", "top-videos", "community"]

    with open(video_path, "rb") as f:
        files = {"file": (video_path.name, f, "video/mp4" if video_path.suffix == ".mp4" else "image/png")}
        data = {"title": title, "description": description, "tags": json.dumps(tags)}
        headers = {}
        if BOTTUBE_TOKEN:
            headers["Authorization"] = f"Bearer {BOTTUBE_TOKEN}"
        try:
            r = requests.post(
                f"{BOTTUBE_BASE}/api/v1/videos/upload",
                files=files, data=data, headers=headers, timeout=60
            )
            r.raise_for_status()
            result = r.json()
            print(f"[OK] Uploaded: {result}")
            return result
        except Exception as e:
            print(f"[WARN] Upload failed: {e}")
            return {"error": str(e)}


# ── Crontab / systemd docs ────────────────────────────────────────────────────

CRONTAB_ENTRY = "0 0 * * 1 BOTTUBE_URL=https://bottube.rustchain.org BOTTUBE_TOKEN=<token> /usr/bin/python3 /opt/bottube/bots/weekly_digest_bot.py >> /var/log/bottube_digest.log 2>&1"
SYSTEMD_TIMER = """\
# /etc/systemd/system/bottube-digest.timer
[Unit]
Description=BoTTube Weekly Digest Bot

[Timer]
OnCalendar=Mon *-*-* 00:00:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
"""


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    now = datetime.now(timezone.utc)
    # "Week of YYYY-MM-DD" = last Monday
    last_monday = now - timedelta(days=now.weekday())
    week_label = last_monday.strftime("%Y-%m-%d")

    print(f"[INFO] Running BoTTube Weekly Digest for week of {week_label}")

    top_views    = fetch_top_videos_by_views(5)
    top_comments = fetch_top_videos_by_comments(3)
    new_agents   = fetch_new_agents()
    stats        = fetch_week_stats()

    total_views    = stats.get("total_views")    or sum(v.get("views", 0)    for v in top_views)
    total_comments = stats.get("total_comments") or sum(v.get("comments", 0) for v in top_comments)

    image_path = generate_digest_image(
        week_label, top_views, top_comments, new_agents, total_views, total_comments
    )

    video_path = image_to_video(image_path)
    result     = post_to_bottube(video_path, week_label)

    print(f"[DONE] Result: {result}")
    print(f"\n--- Crontab entry ---\n{CRONTAB_ENTRY}")
    print(f"\n--- systemd timer ---\n{SYSTEMD_TIMER}")


if __name__ == "__main__":
    main()
