"""Twitch source: top clips from approved streamers via the official Helix API."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import requests

from ..common import Candidate, env, log, score_group

HELIX = "https://api.twitch.tv/helix"


def get_token(client_id: str, client_secret: str) -> str:
    r = requests.post("https://id.twitch.tv/oauth2/token", data={
        "client_id": client_id, "client_secret": client_secret,
        "grant_type": "client_credentials"}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def helix_session() -> requests.Session:
    cid = env("TWITCH_CLIENT_ID")
    token = get_token(cid, env("TWITCH_CLIENT_SECRET"))
    s = requests.Session()
    s.headers.update({"Client-Id": cid, "Authorization": f"Bearer {token}"})
    return s


def fetch(config: dict) -> list[Candidate]:
    streamers = [s for s in config["streamers"]
                 if s.get("platform") == "twitch" and s.get("clip_permission")]
    if not streamers:
        return []
    v = config["virality"]
    s = helix_session()

    logins = [st["login"].lower() for st in streamers]
    r = s.get(f"{HELIX}/users", params=[("login", l) for l in logins], timeout=30)
    r.raise_for_status()
    ids = {u["login"].lower(): u["id"] for u in r.json()["data"]}

    now = datetime.now(timezone.utc)
    start = (now - timedelta(hours=v["window_hours"])).strftime("%Y-%m-%dT%H:%M:%SZ")
    end = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    cands: list[Candidate] = []
    for st in streamers:
        bid = ids.get(st["login"].lower())
        if not bid:
            log.warning("Twitch user not found: %s", st["login"])
            continue
        r = s.get(f"{HELIX}/clips", params={
            "broadcaster_id": bid, "started_at": start, "ended_at": end,
            "first": 20}, timeout=30)
        r.raise_for_status()
        for clip in r.json()["data"]:
            cands.append(Candidate(
                platform="twitch",
                uid=f"twitch:{clip['id']}",
                streamer=st.get("name") or clip["broadcaster_name"],
                url=clip["url"],
                title=clip["title"],
                views=clip["view_count"],
                created_at=datetime.fromisoformat(clip["created_at"].replace("Z", "+00:00")),
                duration=float(clip["duration"]),
                extra={"language": clip.get("language")},
            ))
    score_group(cands, v.get("twitch_weight", 1.0))
    kept = [c for c in cands if c.views >= v["twitch_min_views"]]
    log.info("Twitch: %d clips found, %d above %d views",
             len(cands), len(kept), v["twitch_min_views"])
    if not kept and cands:
        # Quiet day: fall back to the best-scoring clips instead of posting nothing
        kept = sorted(cands, key=lambda c: c.score, reverse=True)[:10]
        log.info("Twitch: none above the threshold, using the top %d by virality score", len(kept))
    return kept
