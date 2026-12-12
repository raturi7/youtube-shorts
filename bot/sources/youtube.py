"""YouTube source: fast-rising recent uploads from approved channels.

Finding videos uses the official YouTube Data API. The best moment inside a
long video is picked later (in download.py) from YouTube's "most replayed"
heatmap.
"""
from __future__ import annotations

from datetime import datetime, timezone

import requests

from ..common import Candidate, env, hours_since, log, score_group

API = "https://www.googleapis.com/youtube/v3"


def _iso_duration(s: str) -> float:
    import re
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return 0.0
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


def fetch(config: dict) -> list[Candidate]:
    streamers = [s for s in config["streamers"]
                 if s.get("platform") == "youtube" and s.get("clip_permission")]
    if not streamers:
        return []
    key = env("YOUTUBE_API_KEY")
    v = config["virality"]
    cands: list[Candidate] = []

    for st in streamers:
        cid = st["channel_id"]
        uploads = "UU" + cid[2:]
        r = requests.get(f"{API}/playlistItems", params={
            "part": "contentDetails", "playlistId": uploads,
            "maxResults": 15, "key": key}, timeout=30)
        r.raise_for_status()
        vids = [i["contentDetails"]["videoId"] for i in r.json().get("items", [])]
        if not vids:
            continue
        r = requests.get(f"{API}/videos", params={
            "part": "snippet,statistics,contentDetails,liveStreamingDetails",
            "id": ",".join(vids), "key": key}, timeout=30)
        r.raise_for_status()
        for it in r.json().get("items", []):
            sn = it["snippet"]
            if sn.get("liveBroadcastContent") in ("live", "upcoming"):
                continue
            published = datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
            # For streams, count from when the stream ended
            lsd = it.get("liveStreamingDetails") or {}
            if lsd.get("actualEndTime"):
                published = datetime.fromisoformat(lsd["actualEndTime"].replace("Z", "+00:00"))
            if hours_since(published) > v["window_hours"]:
                continue
            cands.append(Candidate(
                platform="youtube",
                uid=f"youtube:{it['id']}",
                streamer=st.get("name") or sn["channelTitle"],
                url=f"https://www.youtube.com/watch?v={it['id']}",
                title=sn["title"],
                views=int(it.get("statistics", {}).get("viewCount", 0)),
                created_at=published,
                duration=_iso_duration(it["contentDetails"]["duration"]),
            ))
    score_group(cands, v.get("youtube_weight", 1.0))
    kept = [c for c in cands if c.views >= v["youtube_min_views"]]
    log.info("YouTube: %d recent videos, %d above %d views",
             len(cands), len(kept), v["youtube_min_views"])
    return kept
