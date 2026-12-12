"""Free neural text-to-speech via edge-tts."""
from __future__ import annotations

import asyncio
from pathlib import Path


def speak(text: str, voice: str, out: Path) -> Path:
    import edge_tts

    async def _run():
        await edge_tts.Communicate(text, voice, rate="+8%").save(str(out))

    asyncio.run(_run())
    return out
