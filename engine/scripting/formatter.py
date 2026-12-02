"""Narration formatter & script export utilities (TXT for TTS, Markdown for docs)."""

from __future__ import annotations

import re
from typing import Any


_BRACKET_NOTE_RE = re.compile(r"\[[^\]]*\]")
_PAREN_NOTE_RE = re.compile(r"\((?:visual|sfx|music|camera|note|on-screen)[^)]*\)", re.IGNORECASE)
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+.*$", re.MULTILINE)
_LABEL_PREFIX_RE = re.compile(
    r"^\s*(?:scene\s*\d+|hook|context|intro(?:duction)?|conclusion|narrator|voiceover)\s*:\s*",
    re.IGNORECASE | re.MULTILINE,
)


def format_narration(raw_script: str) -> str:
    """Extract clean spoken narration ready for Phase 4 TTS."""
    text = _HEADING_RE.sub("", raw_script)
    text = _BRACKET_NOTE_RE.sub("", text)
    text = _PAREN_NOTE_RE.sub("", text)
    text = _LABEL_PREFIX_RE.sub("", text)

    paragraphs: list[str] = []
    for block in re.split(r"\n\s*\n", text):
        cleaned = re.sub(r"\s+", " ", block).strip()
        if cleaned:
            paragraphs.append(cleaned)

    return "\n\n".join(paragraphs)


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
