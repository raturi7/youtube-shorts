"""AI-written hook, title, description and tags (Claude API), with a simple
fallback when no API key is set."""
from __future__ import annotations

import json
import os
import re

from .common import Candidate, log

PROMPT = """You write YouTube Shorts packaging for a clip channel that clips livestreamers (with their permission).

Streamer: {streamer}
Platform: {platform}
Original clip title: {title}
Transcript of the clip:
\"\"\"{transcript}\"\"\"

Return ONLY a JSON object with these keys:
- "hook": a punchy on-screen line plus spoken voiceover, 5-12 words, written as our reaction or a teaser. No hashtags, no emojis.
- "title": YouTube title, max 70 characters including " #Shorts" at the end. Mention the streamer's name.
- "description": 2-3 sentences of our own take on the moment, in {language}.
- "tags": list of 8-12 short tags.
Do not invent events that are not in the transcript or title."""


def _fallback(c: Candidate) -> dict:
    title = f"{c.streamer}: {c.title}"[:60].rstrip() + " #Shorts"
    return {
        "hook": f"Wait for what {c.streamer} does next",
        "title": title,
        "description": f"A wild moment from {c.streamer}'s stream.",
        "tags": [c.streamer, "stream highlights", "clips", "shorts", "gaming"],
    }


def write(c: Candidate, transcript: str, cfg: dict) -> dict:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        log.warning("ANTHROPIC_API_KEY not set — using template commentary")
        return _fallback(c)
    import anthropic
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=cfg["commentary"]["model"],
        max_tokens=600,
        messages=[{"role": "user", "content": PROMPT.format(
            streamer=c.streamer, platform=c.platform, title=c.title,
            transcript=transcript[:4000] or "(no speech detected)",
            language=cfg["commentary"].get("language", "English"))}],
    )
    raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        data = {}
    base = _fallback(c)
    for k in base:
        data.setdefault(k, base[k])
    if "#shorts" not in data["title"].lower():
        data["title"] = data["title"][:61].rstrip() + " #Shorts"
    data["title"] = data["title"][:100]
    return data
