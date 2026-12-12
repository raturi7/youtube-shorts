"""Upload to your channel with the YouTube Data API (OAuth refresh token)."""
from __future__ import annotations

from pathlib import Path

from .common import Candidate, env, log

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _client():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials(
        None,
        refresh_token=env("YT_REFRESH_TOKEN"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=env("YT_CLIENT_ID"),
        client_secret=env("YT_CLIENT_SECRET"),
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(video: Path, c: Candidate, meta: dict, cfg: dict) -> str:
    from googleapiclient.http import MediaFileUpload
    up = cfg["upload"]
    description = (
        f"{meta['description']}\n\n"
        f"🎥 Original: {c.url}\n"
        f"All credit to {c.streamer}. Clipped with permission.\n\n"
        "#Shorts #" + "".join(ch for ch in c.streamer if ch.isalnum())
    )
    body = {
        "snippet": {
            "title": meta["title"],
            "description": description[:4900],
            "tags": meta.get("tags", [])[:15],
            "categoryId": up.get("category_id", "20"),
        },
        "status": {
            "privacyStatus": up.get("privacy", "public"),
            "selfDeclaredMadeForKids": bool(up.get("made_for_kids", False)),
        },
    }
    req = _client().videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(str(video), mimetype="video/mp4",
                                   chunksize=8 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            log.info("Upload %d%%", int(status.progress() * 100))
    vid = resp["id"]
    log.info("Uploaded: https://youtube.com/shorts/%s", vid)
    return vid
