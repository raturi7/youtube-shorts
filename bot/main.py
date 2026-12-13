"""Daily run: find the most viral approved clip → make a Short → upload.

    python -m bot.main              # full run (uploads)
    python -m bot.main --no-upload  # build the video only
    python -m bot.main --list       # just show ranked candidates
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone

from . import captions, commentary, render, tts, upload
from .common import (OUTPUT, SkipCandidate, load_config, load_history, log,
                     probe_duration, record_upload)
from .download import download
from .sources import twitch, youtube

MAX_ATTEMPTS = 5


def gather(cfg: dict) -> list:
    allowed = [s for s in cfg["streamers"] if s.get("clip_permission")][:10]
    if not allowed:
        log.error("No streamers have clip_permission: true in config.yaml")
        return []
    cfg = {**cfg, "streamers": allowed}
    cands = []
    for name, src in (("twitch", twitch), ("youtube", youtube)):
        try:
            cands += src.fetch(cfg)
        except Exception as e:                    # one source failing ≠ no video
            log.warning("%s source failed: %s", name, e)
    used = {h["uid"] for h in load_history()}
    cands = [c for c in cands if c.uid not in used]
    return sorted(cands, key=lambda c: c.score, reverse=True)


def make_short(c, cfg: dict) -> tuple:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    work = OUTPUT / f"{stamp}-{c.platform}"
    work.mkdir(parents=True, exist_ok=True)
    sc = cfg["short"]

    src = download(c, cfg, work)
    src_len = probe_duration(src)
    if src_len < sc["min_seconds"]:
        raise SkipCandidate(f"too short ({src_len:.0f}s)")
    duration = min(src_len, sc["max_seconds"])

    words, transcript = captions.transcribe(src, sc["whisper_model"])
    meta = commentary.write(c, transcript, cfg)
    log.info("Hook: %s | Title: %s", meta["hook"], meta["title"])

    voice, voice_len = None, 0.0
    vo = cfg["voiceover"]
    if vo.get("enabled"):
        try:
            voice = tts.speak(meta["hook"], vo["voice"], work / "voice.mp3")
            voice_len = probe_duration(voice)
        except Exception as e:
            log.warning("Voiceover failed, continuing without: %s", e)
            voice = None

    credit = f"Clip: {c.streamer} on {c.platform.title()}  |  {cfg['channel_name']}"
    ass = work / "subs.ass"
    ass.write_text(captions.build_ass(
        words, meta["hook"], credit, duration, sc["font"],
        sc["caption_words_per_chunk"]), encoding="utf-8")

    out = render.render(src, ass, voice, work / "short.mp4", duration,
                        vo.get("duck_clip_volume", 0.25), voice_len)
    (work / "meta.json").write_text(json.dumps(meta, indent=2))
    return out, meta


IST = timezone(timedelta(hours=5, minutes=30))


def already_posted_today() -> bool:
    today = datetime.now(IST).date()
    for h in load_history():
        try:
            if datetime.fromisoformat(h["uploaded_at"]).astimezone(IST).date() == today:
                return True
        except (KeyError, ValueError):
            continue
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config()

    # Scheduled runs fire several times a day as a backup (GitHub sometimes
    # skips scheduled runs). Only the first successful one should post.
    # Manual "Run workflow" clicks always post.
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and already_posted_today():
        log.info("Today's Short is already uploaded — nothing to do.")
        return 0
    cands = gather(cfg)
    if not cands:
        log.error("No new viral clips found today.")
        return 1

    log.info("Top candidates:")
    for c in cands[:10]:
        log.info("  %s", c.describe())
    if args.list:
        return 0

    for c in cands[:MAX_ATTEMPTS]:
        log.info("Trying %s", c.describe())
        try:
            video, meta = make_short(c, cfg)
        except SkipCandidate as e:
            log.warning("Skipped: %s", e)
            continue
        except Exception as e:
            log.exception("Failed on this clip, trying the next: %s", e)
            continue

        if args.no_upload:
            log.info("Built %s (not uploaded)", video)
            return 0
        vid = upload.upload(video, c, meta, cfg)
        record_upload(c, vid)
        shutil.rmtree(video.parent, ignore_errors=True)   # keep runner tidy
        return 0

    log.error("All top candidates failed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
