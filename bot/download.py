"""Download the chosen clip (and, for long YouTube videos, only the most
replayed segment)."""
from __future__ import annotations

from pathlib import Path

import yt_dlp
from yt_dlp.utils import download_range_func

from .common import Candidate, SkipCandidate, log


def best_segment(heatmap: list[dict], length: float) -> tuple[float, float] | None:
    """Slide a window of `length` seconds over the heatmap and return the
    window with the highest total replay intensity."""
    if not heatmap:
        return None
    best, best_val = None, -1.0
    for i, h in enumerate(heatmap):
        start, end, total = h["start_time"], h["start_time"] + length, 0.0
        for g in heatmap[i:]:
            if g["start_time"] >= end:
                break
            overlap = min(g["end_time"], end) - g["start_time"]
            total += g["value"] * max(overlap, 0)
        if total > best_val:
            best, best_val = (start, end), total
    return best


def download(c: Candidate, cfg: dict, workdir: Path) -> Path:
    short = cfg["short"]
    out_tmpl = str(workdir / "source.%(ext)s")
    opts = {
        "outtmpl": out_tmpl,
        "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]/b",
        "merge_output_format": "mp4",
        "quiet": True, "no_warnings": True, "noplaylist": True,
    }

    if c.platform == "youtube":
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
            info = ydl.extract_info(c.url, download=False)
        duration = info.get("duration") or c.duration
        if duration <= short["max_seconds"]:
            c.start, c.end = 0, duration
        else:
            seg = best_segment(info.get("heatmap") or [],
                               short["youtube_segment_seconds"])
            if not seg:
                raise SkipCandidate("no 'most replayed' data to find the viral moment")
            c.start, c.end = seg
        log.info("YouTube segment %.0fs → %.0fs", c.start, c.end)
        opts["download_ranges"] = download_range_func(None, [(c.start, c.end)])
        opts["force_keyframes_at_cuts"] = True

    elif c.duration > short["max_seconds"] + 5:
        raise SkipCandidate("clip longer than a Short")

    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([c.url])

    files = sorted(workdir.glob("source.*"))
    if not files:
        raise SkipCandidate("download produced no file")
    return files[0]
