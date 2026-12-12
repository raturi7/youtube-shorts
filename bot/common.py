"""Shared types and helpers."""
from __future__ import annotations

import json
import logging
import os
import statistics
import subprocess
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"
HISTORY_FILE = ROOT / "data" / "history.json"

log = logging.getLogger("shorts-bot")


class SkipCandidate(Exception):
    """Raised when a candidate can't be used; the bot moves to the next one."""


@dataclass
class Candidate:
    platform: str            # "twitch" | "youtube"
    uid: str                 # unique id used for de-duplication
    streamer: str            # credit name
    url: str                 # original clip / video URL
    title: str
    views: int
    created_at: datetime
    duration: float
    score: float = 0.0
    start: float | None = None   # segment start (YouTube long videos)
    end: float | None = None
    extra: dict = field(default_factory=dict)

    def describe(self) -> str:
        return (f"[{self.platform}] {self.streamer} — {self.title!r} "
                f"({self.views:,} views, score {self.score:.2f})")


def load_config() -> dict:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def env(name: str, required: bool = True) -> str | None:
    val = os.environ.get(name)
    if required and not val:
        raise RuntimeError(f"Missing environment variable {name}")
    return val


def hours_since(ts: datetime) -> float:
    return max((datetime.now(timezone.utc) - ts).total_seconds() / 3600, 0.5)


def score_group(cands: list[Candidate], weight: float) -> None:
    """Virality = how far a clip stands out from the streamer's other recent
    clips, times how fast it is gaining views. Scores are comparable
    across streamers because they are relative to each streamer's median."""
    by_streamer: dict[str, list[Candidate]] = {}
    for c in cands:
        by_streamer.setdefault(c.streamer, []).append(c)
    for group in by_streamer.values():
        median = statistics.median(c.views for c in group) or 1
        for c in group:
            standout = c.views / median                      # ~1 = normal day
            velocity = c.views / hours_since(c.created_at)   # views per hour
            c.score = weight * standout * (velocity ** 0.5)


# ── history (prevents re-uploading the same clip) ──────────────
def load_history() -> list[dict]:
    if HISTORY_FILE.exists():
        return json.loads(HISTORY_FILE.read_text() or "[]")
    return []


def save_history(entries: list[dict]) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(entries, indent=2, default=str))


def record_upload(c: Candidate, youtube_id: str | None) -> None:
    hist = load_history()
    hist.append({
        "uid": c.uid, "platform": c.platform, "streamer": c.streamer,
        "source_url": c.url, "youtube_id": youtube_id,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    })
    save_history(hist)


# ── ffprobe helpers ────────────────────────────────────────────
def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def has_audio(path: Path) -> bool:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a",
         "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True).stdout.strip()
    return bool(out)


def to_dict(c: Candidate) -> dict:
    d = asdict(c)
    d["created_at"] = c.created_at.isoformat()
    return d
