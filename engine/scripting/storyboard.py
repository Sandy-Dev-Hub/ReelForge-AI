"""Scene and storyboard generator from script text (9:16 and 16:9)."""

from __future__ import annotations

from dataclasses import dataclass
import re

from engine.scripting.formatter import (
    count_words,
    estimate_duration_seconds,
    format_narration,
)


@dataclass(slots=True)
class SceneDraft:
    scene_number: int
    estimated_start_seconds: int
    estimated_duration_seconds: int
    narration: str
    visual_description: str
    suggested_footage: str
    camera_movement: str
    transition: str
    on_screen_text: str
    subtitle_text: str
    sfx_suggestion: str
    music_mood: str


_VISUAL_CUE_RE = re.compile(r"\[Visual:\s*([^\]]+)\]", re.IGNORECASE)


def generate_storyboard(
    script_content: str,
    aspect_ratio: str = "9:16",
    wpm: int = 140,
    target_scenes: int = 5,
    tone: str = "Documentary",
    target_duration_seconds: int | None = None,
) -> list[SceneDraft]:
    """Split a script into timed scenes for Phase 4 & 5 without generating images."""
    raw_blocks = [b.strip() for b in re.split(r"\n\s*\n", script_content.strip()) if b.strip()]
    if not raw_blocks:
        return []

    # If script is a single block, split by sentences into roughly target_scenes chunks
    if len(raw_blocks) == 1 and target_scenes > 1:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw_blocks[0]) if s.strip()]
        if len(sentences) > 1:
            chunk_size = max(1, (len(sentences) + target_scenes - 1) // target_scenes)
            raw_blocks = [
                " ".join(sentences[i : i + chunk_size])
                for i in range(0, len(sentences), chunk_size)
            ]

    is_vertical = aspect_ratio == "9:16"
    default_camera = "Slow vertical push-in (9:16)" if is_vertical else "Gentle horizontal pan (16:9)"
    music_mood = f"{tone} — subtle ambient underscore"

    scenes: list[SceneDraft] = []
    elapsed = 0

    for idx, block in enumerate(raw_blocks, start=1):
        cue_match = _VISUAL_CUE_RE.search(block)
        visual_cue = cue_match.group(1).strip() if cue_match else ""
        narration = format_narration(block)
        if not narration:
            continue

        wc = count_words(narration)
        dur = max(3, estimate_duration_seconds(wc, wpm=wpm))

        # Concise on-screen text from first few words
        words = narration.split()
        on_screen = " ".join(words[:6]) + ("..." if len(words) > 6 else "")

        visual_desc = (
            visual_cue
            if visual_cue
            else f"Illustrative visual matching: {on_screen} (label clearly if illustrative)"
        )
        suggested_footage = (
            f"{'Vertical (9:16)' if is_vertical else 'Widescreen (16:9)'} B-roll or archival graphic: {visual_desc}"
        )

        scenes.append(
            SceneDraft(
                scene_number=len(scenes) + 1,
                estimated_start_seconds=elapsed,
                estimated_duration_seconds=dur,
                narration=narration,
                visual_description=visual_desc,
                suggested_footage=suggested_footage,
                camera_movement=default_camera if idx % 2 == 1 else "Static framing with subtle zoom",
                transition="Cut" if is_vertical else "Cross-dissolve",
                on_screen_text=on_screen,
                subtitle_text=narration,
                sfx_suggestion="Subtle whoosh" if idx == 1 else "Soft ambient riser",
                music_mood=music_mood,
            )
        )
        elapsed += dur

    # Align scene durations proportionally to requested target_duration_seconds when provided
    if target_duration_seconds and target_duration_seconds > 0 and scenes and elapsed > 0:
        scale = target_duration_seconds / elapsed
        running = 0
        for idx, scene in enumerate(scenes):
            if idx == len(scenes) - 1:
                new_dur = max(3, target_duration_seconds - running)
            else:
                new_dur = max(3, round(scene.estimated_duration_seconds * scale))
            scene.estimated_start_seconds = running
            scene.estimated_duration_seconds = new_dur
            running += new_dur

    return scenes
