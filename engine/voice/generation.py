"""Scene-level voiceover generation, caching, and timeline synchronization."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import (
    AudioAsset,
    AudioTimeline,
    ProjectSpeaker,
    VoiceoverScene,
)
from engine.voice.audio_processing import (
    extract_waveform_peaks,
    probe_audio_duration,
)
from engine.voice.cache import build_audio_cache_key
from engine.voice.sanitizer import sanitize_narration_for_tts
from engine.voice.timeline import build_timeline_payload, write_timeline_json
from engine.voice.validation import resolve_project_audio_dir, safe_resolve_relative_path
from providers.tts.base import TTSGenerationRequest, TTSProvider


async def generate_scene_audio(
    db: Session,
    scene: VoiceoverScene,
    provider: TTSProvider,
    storage_root: Path,
    speaker_cfg: ProjectSpeaker | None = None,
    output_format: str = "mp3",
    use_cache: bool = True,
) -> VoiceoverScene:
    """Synthesize (or reuse cached) audio for a single VoiceoverScene."""
    clean_text = sanitize_narration_for_tts(
        scene.narration_text,
        speaker_name=scene.speaker_name,
    )
    if not clean_text:
        raise ValueError(f"Scene {scene.scene_number} has empty narration text after sanitization.")

    voice_id = (speaker_cfg.voice_id if speaker_cfg and speaker_cfg.voice_id else "")
    if not voice_id:
        voices = await provider.list_voices(speaker_cfg.language if speaker_cfg else None)
        if not voices:
            raise ValueError(f"No voices available for provider '{provider.provider_id}'.")
        voice_id = voices[0].id

    rate = float(speaker_cfg.rate) if speaker_cfg else 1.0
    pitch = int(speaker_cfg.pitch) if speaker_cfg else 0
    volume = float(speaker_cfg.volume) if speaker_cfg else 1.0

    caps = provider.get_status().capabilities
    target_fmt = output_format.lower()
    if target_fmt not in caps.supported_formats:
        target_fmt = caps.supported_formats[0]

    cache_key = build_audio_cache_key(
        text=clean_text,
        provider=provider.provider_id,
        voice_id=voice_id,
        rate=rate,
        pitch=pitch,
        volume=volume,
        output_format=target_fmt,
    )

    if use_cache:
        existing_asset = (
            db.query(AudioAsset)
            .filter(
                AudioAsset.cache_key == cache_key,
                AudioAsset.project_id == scene.project_id,
            )
            .first()
        )
        if existing_asset:
            try:
                asset_path = safe_resolve_relative_path(storage_root, existing_asset.relative_path)
                if asset_path.exists() and asset_path.stat().st_size > 0:
                    scene.audio_asset_id = existing_asset.id
                    scene.actual_duration_seconds = existing_asset.duration_seconds
                    scene.status = "completed"
                    scene.is_outdated = False
                    scene.error_message = ""
                    db.commit()
                    db.refresh(scene)
                    return scene
            except ValueError:
                pass

    audio_dir = resolve_project_audio_dir(storage_root, scene.project_id)
    filename = f"scene-{scene.scene_number:02d}-{cache_key[:8]}.{target_fmt}"
    out_path = audio_dir / "scenes" / filename

    req = TTSGenerationRequest(
        text=clean_text,
        voice_id=voice_id,
        output_path=out_path,
        output_format=target_fmt,
        rate=rate,
        pitch=pitch,
        volume=volume,
    )
    result = await provider.synthesize(req)

    actual_dur = probe_audio_duration(result.audio_path)
    peaks = extract_waveform_peaks(result.audio_path)
    rel_path = result.audio_path.resolve().relative_to(storage_root.resolve()).as_posix()

    asset = AudioAsset(
        project_id=scene.project_id,
        cache_key=cache_key,
        relative_path=rel_path,
        output_format=result.output_format,
        provider=result.provider_id,
        voice_id=result.voice_id,
        duration_seconds=actual_dur,
        waveform_peaks=peaks,
        word_timings=result.word_timings,
        is_imported=False,
    )
    db.add(asset)
    db.flush()

    scene.audio_asset_id = asset.id
    scene.actual_duration_seconds = actual_dur
    scene.status = "completed"
    scene.is_outdated = False
    scene.error_message = ""
    db.commit()
    db.refresh(scene)
    return scene


def rebuild_project_timeline(
    db: Session,
    project_id: int,
    storage_root: Path,
) -> AudioTimeline:
    """Recompute and persist timeline.json + AudioTimeline from current scenes."""
    scenes = (
        db.query(VoiceoverScene)
        .filter(VoiceoverScene.project_id == project_id)
        .order_by(VoiceoverScene.scene_number.asc())
        .all()
    )

    scene_dicts: list[dict[str, Any]] = []
    for sc in scenes:
        asset = (
            db.query(AudioAsset).filter(AudioAsset.id == sc.audio_asset_id).first()
            if sc.audio_asset_id
            else None
        )
        scene_dicts.append(
            {
                "scene_number": sc.scene_number,
                "speaker_name": sc.speaker_name,
                "actual_duration_seconds": sc.actual_duration_seconds or 0.0,
                "pause_seconds": sc.pause_seconds,
                "audio_file": Path(asset.relative_path).name if asset else "",
                "provider": asset.provider if asset else "",
                "voice_id": asset.voice_id if asset else "",
                "script_version": sc.script_version,
                "generated_at": asset.created_at.isoformat() if asset else datetime.now(timezone.utc).isoformat(),
                "word_timings": asset.word_timings if asset else [],
            }
        )

    payload = build_timeline_payload(project_id=project_id, scenes=scene_dicts)
    audio_dir = resolve_project_audio_dir(storage_root, project_id)
    write_timeline_json(audio_dir, payload)

    timeline = db.query(AudioTimeline).filter(AudioTimeline.project_id == project_id).first()
    if not timeline:
        timeline = AudioTimeline(
            project_id=project_id,
            total_duration_seconds=payload["total_duration_seconds"],
            timeline_json=payload,
        )
        db.add(timeline)
    else:
        timeline.total_duration_seconds = payload["total_duration_seconds"]
        timeline.timeline_json = payload

    db.commit()
    db.refresh(timeline)
    return timeline
