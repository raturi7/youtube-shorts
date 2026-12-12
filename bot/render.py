"""Compose the final 1080x1920 Short with ffmpeg:
blurred background fill + centred clip + hook card + captions + credit strip,
with the AI voiceover mixed over the ducked clip audio."""
from __future__ import annotations

import subprocess
from pathlib import Path

from .common import has_audio, log


def render(src: Path, ass: Path, voice: Path | None, out: Path,
           duration: float, duck: float, voice_len: float = 0.0) -> Path:
    inputs = ["-i", str(src)]
    if voice:
        inputs += ["-i", str(voice)]

    ass_path = str(ass).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
    video = (
        "[0:v]fps=30,split=2[a][b];"
        "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        "scale=270:480,boxblur=12:2,scale=1080:1920,eq=brightness=-0.18[bg];"
        "[b]scale=1080:-2[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,"
        f"ass='{ass_path}'[v]"
    )

    if has_audio(src):
        clip_a = f"[0:a]aresample=48000,volume='if(lt(t,{voice_len:.2f}),{duck},1)':eval=frame[ca]"
    else:
        clip_a = f"anullsrc=r=48000:cl=stereo,atrim=0:{duration:.2f}[ca]"

    if voice:
        audio = f"{clip_a};[1:a]aresample=48000,volume=1.6[va];[ca][va]amix=inputs=2:duration=first:normalize=0[aout]"
    else:
        audio = clip_a.replace("[ca]", "[aout]")

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs,
           "-filter_complex", f"{video};{audio}",
           "-map", "[v]", "-map", "[aout]",
           "-t", f"{duration:.2f}",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
           "-movflags", "+faststart", str(out)]
    log.info("Rendering %s", out.name)
    subprocess.run(cmd, check=True)
    return out
