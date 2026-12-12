"""AI-written hook, title, description and tags (Google Gemini API), with
fallbacks: configured model → backup model → simple template."""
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


def _ask_gemini(model: str, prompt: str) -> dict:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    resp = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    raw = resp.text or ""
    m = re.search(r"\{.*\}", raw, re.S)
    return json.loads(m.group(0)) if m else {}


def write(c: Candidate, transcript: str, cfg: dict) -> dict:
    base = _fallback(c)
    if not os.environ.get("GEMINI_API_KEY"):
        log.warning("GEMINI_API_KEY not set — using template commentary")
        return base

    cc = cfg["commentary"]
    prompt = PROMPT.format(
        streamer=c.streamer, platform=c.platform, title=c.title,
        transcript=transcript[:4000] or "(no speech detected)",
        language=cc.get("language", "English"))

    data: dict = {}
    for model in [cc.get("model", "gemini-pro-latest"), cc.get("backup_model")]:
        if not model:
            continue
        try:
            data = _ask_gemini(model, prompt)
            if data:
                log.info("Commentary written by %s", model)
                break
        except Exception as e:
            log.warning("Gemini model %s failed: %s", model, e)

    for k in base:
        data.setdefault(k, base[k])
    if not isinstance(data["tags"], list):
        data["tags"] = base["tags"]
    if "#shorts" not in data["title"].lower():
        data["title"] = data["title"][:61].rstrip() + " #Shorts"
    data["title"] = data["title"][:100]
    return data
