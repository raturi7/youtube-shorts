"""Speech-to-text with faster-whisper, written out as an .ass subtitle file
that also carries the hook title and the credit strip."""
from __future__ import annotations

from pathlib import Path

from .common import log


def transcribe(video: Path, model_name: str) -> tuple[list[dict], str]:
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(video), word_timestamps=True, vad_filter=True)
    words, text = [], []
    for seg in segments:
        text.append(seg.text.strip())
        for w in seg.words or []:
            words.append({"start": w.start, "end": w.end, "word": w.word.strip()})
    log.info("Transcribed %d words (language: %s)", len(words), info.language)
    return words, " ".join(text)


def _ts(t: float) -> str:
    t = max(t, 0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(s: str) -> str:
    return s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def build_ass(words: list[dict], hook: str, credit: str, duration: float,
              font: str, per_chunk: int, offset: float = 0.0) -> str:
    """offset shifts captions if the video timeline differs from the clip's."""
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{font},86,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,7,3,2,60,60,520,1
Style: Hook,{font},68,&H00000000,&H00000000,&H0000F0FF,&H0000F0FF,1,0,0,0,100,100,0,0,3,18,0,8,70,70,230,1
Style: Credit,{font},40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,3,12,0,2,60,60,140,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    end_all = _ts(duration)
    if hook:
        lines.append(f"Dialogue: 2,{_ts(0)},{end_all},Hook,,0,0,0,,{_esc(hook.upper())}")
    lines.append(f"Dialogue: 2,{_ts(0)},{end_all},Credit,,0,0,0,,{_esc(credit)}")

    for i in range(0, len(words), per_chunk):
        chunk = words[i:i + per_chunk]
        start = chunk[0]["start"] + offset
        end = chunk[-1]["end"] + offset
        if i + per_chunk < len(words):           # hold until next chunk starts
            end = max(end, words[i + per_chunk]["start"] + offset)
        if start >= duration:
            break
        text = " ".join(w["word"] for w in chunk).upper()
        # quick "pop-in" scale animation
        pop = r"{\fscx80\fscy80\t(0,90,\fscx100\fscy100)}"
        lines.append(f"Dialogue: 1,{_ts(start)},{_ts(min(end, duration))},Caption,,0,0,0,,{pop}{_esc(text)}")
    return header + "\n".join(lines) + "\n"
