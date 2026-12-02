"""Centralized narration sanitization for TTS synthesis.

Removes non-spoken Markdown formatting, stage directions, timestamps, and
speaker/section labels while preserving spoken content, punctuation, numbers,
dates, proper nouns, and multilingual Unicode text (English, Tamil, Hindi, etc.).
"""

from __future__ import annotations

import re

# Markdown headings (# Title) and standalone scene headings (e.g. `Scene 1: First contact`)
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+.*$", re.MULTILINE)
_SCENE_HEADING_LINE_RE = re.compile(
    r"^\s*scene\s*\d+\s*[-–:]\s*[^\n.!?]{1,60}$",
    re.IGNORECASE | re.MULTILINE,
)

# Markdown bold/italic/code delimiters (preserves underscores inside words)
_MARKDOWN_EMPHASIS_RE = re.compile(r"(\*\*|__|`)")
_MARKDOWN_SINGLE_STAR_RE = re.compile(r"(?<!\w)\*|\*(?!\w)")
_MARKDOWN_SINGLE_UNDER_RE = re.compile(r"(?<!\w)_|_(?!\w)")

# Specific non-spoken stage/cue brackets & parentheses (does NOT blindly strip all brackets)
_STAGE_BRACKET_RE = re.compile(
    r"\[(?:\s*(?:visual|sfx|sound\s*effects?|camera|music|note|on-screen|scene\s*\d*)\b[^\]]*|S\d{1,3}|\d{1,2}:\d{2}(?::\d{2})?(?:\s*[-–]\s*\d{1,2}:\d{2}(?::\d{2})?)?)\]",
    re.IGNORECASE,
)
_STAGE_PAREN_RE = re.compile(
    r"\(\s*(?:visual|sfx|sound\s*effects?|camera|music|note|on-screen|\d{1,2}:\d{2}(?::\d{2})?(?:\s*[-–]\s*\d{1,2}:\d{2}(?::\d{2})?)?)[^)]*\)",
    re.IGNORECASE,
)

# Leading timestamps like `00:12 - 00:24` or `[00:12]`
_LEADING_TIMESTAMP_RE = re.compile(
    r"^\s*\d{1,2}:\d{2}(?::\d{2})?(?:\s*[-–]\s*\d{1,2}:\d{2}(?::\d{2})?)?\s*[-–:]?\s*",
    re.MULTILINE,
)

# Non-spoken script labels
_NON_SPOKEN_LABEL_RE = re.compile(
    r"^\s*(?:"
    r"scene\s*\d+(?:\s*[-–:]\s*[^\n:]+)?"
    r"|spoken\s+narration"
    r"|narration"
    r"|voiceover"
    r"|narrator"
    r"|hook"
    r"|opening\s+hook"
    r"|context"
    r"|intro(?:duction)?"
    r"|conclusion"
    r"|visual(?:\s+cue|\s+description)?"
    r"|camera(?:\s+movement)?"
    r"|sound\s+effects?"
    r"|sfx"
    r"|music(?:\s+mood)?"
    r")\s*:\s*",
    re.IGNORECASE | re.MULTILINE,
)

# Generic speaker prefix like `ME: ` or `SIDEKICK: `
_GENERIC_SPEAKER_PREFIX_RE = re.compile(r"^\s*[A-Za-z][A-Za-z0-9 _.-]{0,24}:\s+")


def sanitize_narration_for_tts(
    raw_text: str,
    speaker_name: str = "",
    strip_speaker_label: bool = True,
) -> str:
    """Return clean, natural spoken text ready for any TTS provider."""
    if not raw_text:
        return ""

    text = _HEADING_RE.sub("", raw_text)
    text = _SCENE_HEADING_LINE_RE.sub("", text)
    text = _STAGE_BRACKET_RE.sub("", text)
    text = _STAGE_PAREN_RE.sub("", text)
    text = _MARKDOWN_EMPHASIS_RE.sub("", text)
    text = _MARKDOWN_SINGLE_STAR_RE.sub("", text)
    text = _MARKDOWN_SINGLE_UNDER_RE.sub("", text)
    text = _LEADING_TIMESTAMP_RE.sub("", text)

    paragraphs: list[str] = []
    for block in re.split(r"\n\s*\n", text):
        cleaned_lines: list[str] = []
        for raw_ln in block.splitlines():
            ln = _NON_SPOKEN_LABEL_RE.sub("", raw_ln).strip()
            if strip_speaker_label and ln:
                if speaker_name.strip():
                    sp_re = re.compile(
                        rf"^\s*{re.escape(speaker_name.strip())}\s*:\s*",
                        re.IGNORECASE,
                    )
                    ln = sp_re.sub("", ln).strip()
                # Also strip generic uppercase/label speaker prefixes like `ME: ...`
                ln = _GENERIC_SPEAKER_PREFIX_RE.sub("", ln).strip()
            if ln:
                cleaned_lines.append(ln)
        joined = re.sub(r"\s+", " ", " ".join(cleaned_lines)).strip()
        if joined:
            paragraphs.append(joined)

    return "\n\n".join(paragraphs)


def needs_sanitization(raw_text: str, speaker_name: str = "") -> bool:
    """Return True if stored narration contains formatting/labels that sanitization removes."""
    cleaned = sanitize_narration_for_tts(raw_text, speaker_name=speaker_name)
    return cleaned != raw_text.strip()
