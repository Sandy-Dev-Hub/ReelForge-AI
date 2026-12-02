"""Narration formatter & script export utilities (TXT for TTS, Markdown for docs)."""

from __future__ import annotations

import re
from typing import Any

from engine.voice.sanitizer import sanitize_narration_for_tts


def format_narration(raw_script: str) -> str:
    """Extract clean spoken narration ready for TTS, stripping Markdown & stage cues."""
    return sanitize_narration_for_tts(raw_script, strip_speaker_label=False)


def count_words(text: str) -> int:
    return len(re.findall(r"\b[\w']+\b", text))


def estimate_duration_seconds(word_count: int, wpm: int = 140) -> int:
    if word_count <= 0:
        return 0
    safe_wpm = max(80, min(220, wpm))
    return max(1, round((word_count / safe_wpm) * 60))


def export_markdown(
    title: str,
    topic: str,
    video_format: str,
    aspect_ratio: str,
    word_count: int,
    estimated_duration_seconds: int,
    script_content: str,
    narration_text: str,
    sources: list[dict[str, Any]] | None = None,
) -> str:
    """Render a complete Markdown export including metadata, script, narration, and sources."""
    lines = [
        f"# {title}",
        "",
        f"- **Topic:** {topic}",
        f"- **Format:** {video_format} ({aspect_ratio})",
        f"- **Word Count:** {word_count}",
        f"- **Estimated Speaking Duration:** {estimated_duration_seconds}s",
        "",
        "## Full Script",
        "",
        script_content.strip(),
        "",
        "## Spoken Narration (TTS-Ready)",
        "",
        narration_text.strip(),
        "",
        "## Selected Research Sources",
        "",
    ]
    if sources:
        for src in sources:
            name = src.get("title") or src.get("name") or "Source"
            url = src.get("url") or ""
            lines.append(f"- [{name}]({url})" if url else f"- {name}")
    else:
        lines.append("- No external sources attached.")
    lines.append("")
    return "\n".join(lines)
