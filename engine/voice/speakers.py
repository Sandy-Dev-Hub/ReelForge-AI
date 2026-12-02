"""Speaker parsing for single-narrator and multi-speaker podcast scripts."""

from __future__ import annotations

from dataclasses import dataclass
import re

from engine.scripting.formatter import format_narration

# Matches lines like `ME: ...`, `HOST_1: ...`, `Dr. Patel: ...`
_SPEAKER_LINE_RE = re.compile(r"^\s*\*{0,2}([A-Za-z][A-Za-z0-9 _.-]{0,30})\*{0,2}\s*:\s+(.+)$")

_NON_SPEAKER_LABELS = {
    "visual",
    "visual cue",
    "visual description",
    "sfx",
    "sound effect",
    "sound effects",
    "music",
    "music mood",
    "camera",
    "camera movement",
    "note",
    "on-screen",
    "spoken narration",
    "narration",
    "voiceover",
    "hook",
    "opening hook",
    "context",
    "intro",
    "introduction",
    "conclusion",
}


@dataclass(slots=True)
class ParsedUtterance:
    speaker: str
    text: str


def parse_speaker_lines(script_text: str, default_speaker: str = "Narrator") -> list[ParsedUtterance]:
    """Parse speaker labels from script text and clean non-spoken Markdown/cues."""
    utterances: list[ParsedUtterance] = []
    for raw_line in script_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _SPEAKER_LINE_RE.match(line)
        if match:
            label = match.group(1).strip()
            spoken = format_narration(match.group(2).strip())
            if not spoken:
                continue
            if label.lower() in _NON_SPEAKER_LABELS or label.lower().startswith("scene "):
                utterances.append(ParsedUtterance(speaker=default_speaker, text=spoken))
                continue
            utterances.append(ParsedUtterance(speaker=label, text=spoken))
            continue

        cleaned = format_narration(line)
        if cleaned:
            utterances.append(ParsedUtterance(speaker=default_speaker, text=cleaned))
    return utterances


def detect_unique_speakers(scenes_texts: list[str], default_speaker: str = "Narrator") -> list[str]:
    """Return ordered unique speaker names across scenes."""
    seen: list[str] = []
    for txt in scenes_texts:
        for utt in parse_speaker_lines(txt, default_speaker=default_speaker):
            if utt.speaker not in seen:
                seen.append(utt.speaker)
    return seen or [default_speaker]
