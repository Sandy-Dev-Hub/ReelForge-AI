"""Machine-readable audio timeline calculation and JSON export."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_timeline_payload(
    project_id: int | str,
    scenes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Calculate cumulative start/end timestamps from actual scene audio durations."""
    cursor = 0.0
    timeline_scenes: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenes):
        actual_dur = float(sc.get("actual_duration_seconds") or 0.0)
        pause_dur = float(sc.get("pause_seconds") or 0.0)
        start_sec = round(cursor, 3)
        end_sec = round(cursor + actual_dur, 3)

        entry: dict[str, Any] = {
            "scene_id": f"scene-{int(sc.get('scene_number', idx + 1)):02d}",
            "scene_number": int(sc.get("scene_number", idx + 1)),
            "speaker": sc.get("speaker_name") or "Narrator",
            "start_seconds": start_sec,
            "end_seconds": end_sec,
            "actual_duration_seconds": round(actual_dur, 3),
            "pause_seconds": round(pause_dur, 3),
            "audio_file": sc.get("audio_file") or "",
            "provider": sc.get("provider") or "",
            "voice_id": sc.get("voice_id") or "",
            "script_version": sc.get("script_version"),
            "generated_at": sc.get("generated_at"),
        }
        if sc.get("word_timings"):
            entry["word_timings"] = sc["word_timings"]

        timeline_scenes.append(entry)
        cursor = end_sec + (pause_dur if idx < len(scenes) - 1 else 0.0)

    return {
        "project_id": project_id,
        "total_duration_seconds": round(cursor, 3),
        "scenes": timeline_scenes,
    }


def write_timeline_json(audio_dir: Path, payload: dict[str, Any]) -> Path:
    out_path = audio_dir / "timeline.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out_path
