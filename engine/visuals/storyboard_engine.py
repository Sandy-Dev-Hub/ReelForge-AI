"""Automatic Storyboard Studio engine (Phase 5.1).

Converts scripts and Voiceover Studio timelines into multi-shot visual production
plans with actual or provisional timings, source-grounded authenticity labels,
rule-based fallback, and optional AI-assisted enrichment.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any

from engine.scripting.formatter import count_words, estimate_duration_seconds
from engine.visuals.schemas import (
    CAMERA_MOVEMENTS,
    TRANSITIONS,
    VISUAL_AUTHENTICITY_LEVELS,
    VISUAL_TYPES,
)
from engine.voice.sanitizer import sanitize_narration_for_tts
from providers.ai.base import AIProvider


@dataclass(slots=True)
class SceneTimingInput:
    """Normalized scene input combining script text and Voiceover Studio timings."""

    scene_number: int
    scene_title: str
    narration_text: str
    speaker_name: str = "Narrator"
    start_seconds: float = 0.0
    duration_seconds: float = 5.0
    is_provisional_timing: bool = True
    visual_hint: str = ""
    on_screen_hint: str = ""
    music_mood: str = ""
    sfx_hint: str = ""


@dataclass(slots=True)
class GeneratedShotDraft:
    """Structured storyboard shot produced by AI or rule-based generation."""

    scene_number: int
    shot_order: int
    scene_title: str
    narration_text: str
    speaker_name: str
    start_seconds: float
    duration_seconds: float
    is_provisional_timing: bool
    visual_type: str
    visual_authenticity: str
    visual_description: str
    image_prompt: str
    video_prompt: str
    stock_query: str
    camera_movement: str
    transition: str
    text_overlay: str
    source_references: list[dict[str, Any]] = field(default_factory=list)
    music_suggestion: str = ""
    sfx_suggestion: str = ""
    is_locked: bool = False


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_YEAR_OR_DATE_RE = re.compile(r"\b(1[0-9]{3}|20[0-2][0-9]|century|ancient|archive|document|manuscript|war|history)\b", re.IGNORECASE)
_DATA_OR_PROCESS_RE = re.compile(r"\b(\d+%|percent|million|billion|step|compare|chart|timeline|diagram|increase|decrease|vs\.?)\b", re.IGNORECASE)
_MAP_OR_PLACE_RE = re.compile(r"\b(country|city|ocean|island|europe|asia|america|india|map|location|route|border)\b", re.IGNORECASE)


def _split_text_into_segments(text: str, count: int) -> list[str]:
    clean = sanitize_narration_for_tts(text, strip_speaker_label=False).strip()
    if not clean:
        return [""]
    if count <= 1:
        return [clean]

    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(clean) if s.strip()]
    if len(sentences) >= count:
        groups: list[list[str]] = [[] for _ in range(count)]
        for idx, sent in enumerate(sentences):
            groups[min(count - 1, (idx * count) // len(sentences))].append(sent)
        return [" ".join(g).strip() for g in groups if g]

    words = clean.split()
    if len(words) < count * 3:
        return [clean]
    chunk = max(1, (len(words) + count - 1) // count)
    return [" ".join(words[i : i + chunk]) for i in range(0, len(words), chunk)][:count]


def _pick_visual_type_and_authenticity(
    segment: str,
    visual_hint: str,
    speaker_name: str,
    has_real_sources: bool,
    shot_idx: int,
) -> tuple[str, str]:
    combined = f"{segment} {visual_hint}".lower()

    if speaker_name.lower() not in {"narrator", "host", ""} and shot_idx == 1:
        return "podcast_character", "procedural_graphic"

    if _MAP_OR_PLACE_RE.search(combined):
        return "map", "procedural_graphic"

    if _DATA_OR_PROCESS_RE.search(combined):
        if "timeline" in combined or "century" in combined or "year" in combined:
            return "timeline", "procedural_graphic"
        return ("infographic" if shot_idx % 2 == 1 else "diagram"), "procedural_graphic"

    if _YEAR_OR_DATE_RE.search(combined):
        if has_real_sources:
            return (
                "historical_document" if "document" in combined or "manuscript" in combined else "article_evidence",
                "authentic_evidence",
            )
        return "ai_generated_illustration", "illustrative_generated"

    if "screen" in combined or "ui" in combined or "website" in combined or "code" in combined:
        return "screen_recording", "user_provided"

    if shot_idx % 3 == 0:
        return "animated_text", "procedural_graphic"
    if shot_idx % 2 == 0:
        return "stock_video", "licensed_stock"
    return "stock_image", "licensed_stock"


def _match_real_sources(segment: str, selected_sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach only real, user-selected/researched sources; never fabricate citations."""
    if not selected_sources:
        return []
    seg_words = {w.lower().strip(".,!?;:\"'()") for w in segment.split() if len(w) > 4}
    matched: list[dict[str, Any]] = []
    for src in selected_sources:
        url = str(src.get("url") or src.get("source_url") or "").strip()
        title = str(src.get("title") or src.get("source_name") or "").strip()
        if not url and not title:
            continue
        haystack = f"{title} {src.get('excerpt', '')}".lower()
        if any(w in haystack for w in seg_words):
            matched.append(
                {
                    "title": title or "Referenced Source",
                    "url": url,
                    "source_type": str(src.get("source_type") or "secondary"),
                }
            )
        if len(matched) >= 2:
            break
    if not matched and selected_sources:
        first = selected_sources[0]
        url = str(first.get("url") or first.get("source_url") or "").strip()
        title = str(first.get("title") or first.get("source_name") or "").strip()
        if url or title:
            matched.append(
                {
                    "title": title or "Primary Topic Source",
                    "url": url,
                    "source_type": str(first.get("source_type") or "secondary"),
                }
            )
    return matched


def _build_stock_query(segment: str, topic: str) -> str:
    stop = {
        "the", "and", "for", "that", "this", "with", "from", "into", "about", "over",
        "have", "has", "was", "were", "are", "been", "they", "their", "what", "when",
        "where", "which", "while", "still", "even", "most", "more", "very", "just",
    }
    words = [
        re.sub(r"[^a-zA-Z0-9-]", "", w)
        for w in segment.split()
    ]
    keywords = [w for w in words if len(w) > 3 and w.lower() not in stop][:4]
    if not keywords:
        return topic[:60].strip() or "documentary background"
    return " ".join(keywords)


def build_rule_based_shots(
    scenes: list[SceneTimingInput],
    topic: str,
    aspect_ratio: str = "9:16",
    tone: str = "Documentary",
    selected_sources: list[dict[str, Any]] | None = None,
    shots_per_scene: int | None = None,
) -> list[GeneratedShotDraft]:
    """Deterministic, zero-API-key storyboard generator for Mode A."""
    sources = selected_sources or []
    drafts: list[GeneratedShotDraft] = []
    global_order = 1

    for scene in scenes:
        desired_shots = shots_per_scene or (
            3 if scene.duration_seconds >= 18 else (2 if scene.duration_seconds >= 8 else 1)
        )
        segments = _split_text_into_segments(scene.narration_text, desired_shots)
        num_shots = len(segments)
        base_dur = round(scene.duration_seconds / max(1, num_shots), 2)
        running_start = round(scene.start_seconds, 2)

        for idx, segment in enumerate(segments, start=1):
            if idx == num_shots:
                shot_dur = round(max(1.0, (scene.start_seconds + scene.duration_seconds) - running_start), 2)
            else:
                shot_dur = max(1.0, base_dur)

            matched_sources = _match_real_sources(segment, sources)
            v_type, v_auth = _pick_visual_type_and_authenticity(
                segment=segment,
                visual_hint=scene.visual_hint,
                speaker_name=scene.speaker_name,
                has_real_sources=bool(matched_sources),
                shot_idx=idx,
            )
            # Strict rule: never mark authentic_evidence without a real attached source
            if v_auth == "authentic_evidence" and not matched_sources:
                v_auth = "illustrative_generated"
                v_type = "ai_generated_illustration"

            stock_query = _build_stock_query(segment, topic)
            words = segment.split()
            overlay = scene.on_screen_hint if (idx == 1 and scene.on_screen_hint) else (
                " ".join(words[:5]) + ("..." if len(words) > 5 else "")
            )
            cam = CAMERA_MOVEMENTS[(global_order - 1) % len(CAMERA_MOVEMENTS)]
            trans = "Cut" if aspect_ratio == "9:16" else TRANSITIONS[(global_order - 1) % 3]

            auth_prefix = (
                "Authentic source-backed visual"
                if v_auth == "authentic_evidence"
                else ("Illustrative recreation (not historical photo)" if v_auth == "illustrative_generated" else "Visual")
            )
            visual_desc = (
                f"{auth_prefix}: {scene.visual_hint}"
                if (idx == 1 and scene.visual_hint)
                else f"{auth_prefix} depicting: {segment[:140]}"
            )
            image_prompt = (
                f"{tone} {aspect_ratio} visual frame, {stock_query}, clean composition, high clarity, no watermarks"
            )
            video_prompt = (
                f"{cam} over {stock_query}, {tone.lower()} pacing, smooth motion for {shot_dur:.1f}s"
            )

            drafts.append(
                GeneratedShotDraft(
                    scene_number=scene.scene_number,
                    shot_order=global_order,
                    scene_title=scene.scene_title or f"Scene {scene.scene_number}",
                    narration_text=segment,
                    speaker_name=scene.speaker_name or "Narrator",
                    start_seconds=running_start,
                    duration_seconds=shot_dur,
                    is_provisional_timing=scene.is_provisional_timing,
                    visual_type=v_type,
                    visual_authenticity=v_auth,
                    visual_description=visual_desc,
                    image_prompt=image_prompt,
                    video_prompt=video_prompt,
                    stock_query=stock_query,
                    camera_movement=cam,
                    transition=trans,
                    text_overlay=overlay,
                    source_references=matched_sources if v_auth == "authentic_evidence" else [],
                    music_suggestion=scene.music_mood or f"{tone} ambient underscore",
                    sfx_suggestion=scene.sfx_hint or ("Subtle whoosh" if idx == 1 else "Soft transition swell"),
                    is_locked=False,
                )
            )
            running_start = round(running_start + shot_dur, 2)
            global_order += 1

    return drafts


def _extract_json_array(raw: str) -> list[dict[str, Any]] | None:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        parsed = json.loads(text[start : end + 1])
        return parsed if isinstance(parsed, list) else None
    except Exception:
        return None


async def generate_storyboard_shots(
    scenes: list[SceneTimingInput],
    topic: str,
    aspect_ratio: str = "9:16",
    tone: str = "Documentary",
    selected_sources: list[dict[str, Any]] | None = None,
    shots_per_scene: int | None = None,
    ai_provider: AIProvider | None = None,
    model: str | None = None,
    use_ai: bool = True,
) -> tuple[list[GeneratedShotDraft], str, str, str]:
    """Generate storyboard shots, returning (shots, generation_mode, provider_id, model_used)."""
    baseline = build_rule_based_shots(
        scenes=scenes,
        topic=topic,
        aspect_ratio=aspect_ratio,
        tone=tone,
        selected_sources=selected_sources,
        shots_per_scene=shots_per_scene,
    )
    if not use_ai or ai_provider is None or not baseline:
        return baseline, "rule_based", "", ""

    scene_brief = [
        {
            "shot_order": s.shot_order,
            "scene_number": s.scene_number,
            "narration_text": s.narration_text,
            "duration_seconds": s.duration_seconds,
            "has_sources": bool(selected_sources),
        }
        for s in baseline[:24]
    ]
    prompt = (
        f"Create visual storyboard directions for a {aspect_ratio} {tone} video about '{topic}'.\n"
        f"Allowed visual_type values: {', '.join(VISUAL_TYPES)}.\n"
        f"Allowed visual_authenticity values: {', '.join(VISUAL_AUTHENTICITY_LEVELS)}.\n"
        "IMPORTANT: Never invent URLs or claim historical evidence unless has_sources is true. "
        "Label generated illustrations as 'illustrative_generated'.\n"
        "Return ONLY a JSON array matching shot_order with keys: "
        "shot_order, scene_title, visual_type, visual_authenticity, visual_description, "
        "image_prompt, video_prompt, stock_query, camera_movement, transition, text_overlay, "
        "music_suggestion, sfx_suggestion.\n"
        f"Shots: {json.dumps(scene_brief, ensure_ascii=False)}"
    )

    try:
        resp = await ai_provider.generate(
            prompt=prompt,
            system_prompt="You are a meticulous video storyboard director. Output valid JSON only.",
            model=model or None,
            temperature=0.4,
            max_tokens=2048,
        )
        items = _extract_json_array(resp.text)
        if not items:
            return baseline, "rule_based_fallback", ai_provider.provider_id, resp.model

        by_order = {int(item["shot_order"]): item for item in items if isinstance(item, dict) and "shot_order" in item}
        for shot in baseline:
            ai_item = by_order.get(shot.shot_order)
            if not ai_item:
                continue
            vt = str(ai_item.get("visual_type") or "").strip()
            va = str(ai_item.get("visual_authenticity") or "").strip()
            if vt in VISUAL_TYPES:
                shot.visual_type = vt
            if va in VISUAL_AUTHENTICITY_LEVELS:
                # Enforce no fabricated evidence
                if va == "authentic_evidence" and not shot.source_references:
                    shot.visual_authenticity = "illustrative_generated"
                else:
                    shot.visual_authenticity = va
            for attr in (
                "scene_title",
                "visual_description",
                "image_prompt",
                "video_prompt",
                "stock_query",
                "camera_movement",
                "transition",
                "text_overlay",
                "music_suggestion",
                "sfx_suggestion",
            ):
                val = str(ai_item.get(attr) or "").strip()
                if val:
                    setattr(shot, attr, val[:500])

        return baseline, "ai_assisted", resp.provider_id, resp.model
    except Exception:
        return baseline, "rule_based_fallback", ai_provider.provider_id, ""


def build_scene_timings_from_project(
    voiceover_scenes: list[Any],
    script_scenes: list[Any],
    script_content: str = "",
    wpm: int = 145,
) -> list[SceneTimingInput]:
    """Build normalized SceneTimingInput list preferring actual Voiceover Studio timings."""
    script_by_num = {getattr(s, "scene_number", idx + 1): s for idx, s in enumerate(script_scenes)}
    timings: list[SceneTimingInput] = []

    if voiceover_scenes:
        ordered_vs = sorted(voiceover_scenes, key=lambda x: x.scene_number)
        running = 0.0
        for idx, vs in enumerate(ordered_vs):
            ss = script_by_num.get(vs.scene_number)
            actual = getattr(vs, "actual_duration_seconds", None)
            est = float(getattr(vs, "estimated_duration_seconds", 0.0) or 0.0)
            dur = float(actual) if (actual is not None and actual > 0) else (est if est > 0 else 5.0)
            is_last = idx == len(ordered_vs) - 1
            pause = 0.0 if is_last else float(getattr(vs, "pause_seconds", 0.35) or 0.0)
            visual_dur = round(dur + pause, 2)
            has_valid_audio = (actual is not None and actual > 0) and not bool(getattr(vs, "is_outdated", False))
            timings.append(
                SceneTimingInput(
                    scene_number=vs.scene_number,
                    scene_title=f"Scene {vs.scene_number}",
                    narration_text=vs.narration_text,
                    speaker_name=vs.speaker_name or "Narrator",
                    start_seconds=round(running, 2),
                    duration_seconds=visual_dur,
                    is_provisional_timing=not has_valid_audio,
                    visual_hint=getattr(ss, "visual_description", "") if ss else "",
                    on_screen_hint=getattr(ss, "on_screen_text", "") if ss else "",
                    music_mood=getattr(ss, "music_mood", "") if ss else "",
                    sfx_hint=getattr(ss, "sfx_suggestion", "") if ss else "",
                )
            )
            running += visual_dur
        return timings

    if script_scenes:
        running = 0.0
        for ss in sorted(script_scenes, key=lambda x: x.scene_number):
            dur = float(getattr(ss, "estimated_duration_seconds", 5) or 5)
            timings.append(
                SceneTimingInput(
                    scene_number=ss.scene_number,
                    scene_title=f"Scene {ss.scene_number}",
                    narration_text=ss.narration,
                    speaker_name="Narrator",
                    start_seconds=round(running, 2),
                    duration_seconds=round(dur, 2),
                    is_provisional_timing=True,
                    visual_hint=ss.visual_description,
                    on_screen_hint=ss.on_screen_text,
                    music_mood=ss.music_mood,
                    sfx_hint=ss.sfx_suggestion,
                )
            )
            running += dur
        return timings

    if script_content.strip():
        blocks = [b.strip() for b in re.split(r"\n\s*\n", script_content.strip()) if b.strip()]
        running = 0.0
        for idx, block in enumerate(blocks, start=1):
            clean = sanitize_narration_for_tts(block, strip_speaker_label=False)
            if not clean:
                continue
            dur = float(max(3, estimate_duration_seconds(count_words(clean), wpm=wpm)))
            timings.append(
                SceneTimingInput(
                    scene_number=idx,
                    scene_title=f"Scene {idx}",
                    narration_text=clean,
                    speaker_name="Narrator",
                    start_seconds=round(running, 2),
                    duration_seconds=dur,
                    is_provisional_timing=True,
                )
            )
            running += dur

    return timings
