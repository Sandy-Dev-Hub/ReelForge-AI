"""FastAPI routes for Phase 4 Voiceover Studio & Audio Engine."""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, REPO_ROOT, settings
from app.core.secrets import delete_provider_secret, get_provider_secret, set_provider_secret
from app.database.session import SessionLocal, get_db
from app.models.entities import (
    AudioAsset,
    AudioGenerationJob,
    AudioTimeline,
    Project,
    ProjectSpeaker,
    Script,
    ScriptScene,
    VoiceoverScene,
    VoiceProfile,
)
from app.schemas.voice import (
    AudioAssetSchema,
    AudioJobResponse,
    ElevenLabsKeyRequest,
    GenerateVoiceoverRequest,
    ImportScriptToVoiceoverRequest,
    MergeVoiceoverRequest,
    ProjectSpeakerInput,
    ProjectSpeakerResponse,
    ProjectVoiceoverStateResponse,
    TTSProviderStatusSchema,
    VoiceInfoSchema,
    VoiceoverSceneResponse,
    VoiceoverSceneUpdateRequest,
    VoicePreviewRequest,
    VoiceProfileCreate,
    VoiceProfileResponse,
)
from engine.voice.audio_processing import (
    AudioProcessingError,
    concatenate_audio_clips,
    extract_waveform_peaks,
)
from engine.voice.cache import cleanup_unreferenced_cache_files
from engine.voice.generation import rebuild_project_timeline
from engine.voice.queue import audio_queue
from engine.voice.sanitizer import needs_sanitization, sanitize_narration_for_tts
from engine.voice.speakers import parse_speaker_lines
from engine.voice.validation import (
    ALLOWED_AUDIO_EXTENSIONS,
    MAX_AUDIO_UPLOAD_BYTES,
    resolve_project_audio_dir,
    safe_resolve_relative_path,
    sanitize_filename,
    validate_audio_file_with_ffprobe,
)
from providers.tts.base import TTSGenerationRequest, TTSProvider, TTSProviderError
from providers.tts.edge_tts import EdgeTTSProvider
from providers.tts.elevenlabs import ElevenLabsTTSProvider
from providers.tts.piper import PiperTTSProvider

voice_router = APIRouter(tags=["Voiceover Studio"])


def _storage_root() -> Path:
    raw = Path(settings.reelforge_storage_dir)
    if not raw.is_absolute():
        return (REPO_ROOT / raw).resolve()
    return raw.resolve()


def _resolve_existing_audio_path(relative_path: str) -> Path:
    """Resolve audio path in REPO_ROOT/storage, with fallback to backend/storage for legacy files."""
    primary = safe_resolve_relative_path(_storage_root(), relative_path)
    if primary.exists():
        return primary
    legacy_root = (BACKEND_DIR / "storage").resolve()
    if legacy_root.exists():
        try:
            legacy = safe_resolve_relative_path(legacy_root, relative_path)
            if legacy.exists():
                return legacy
        except ValueError:
            pass
    return primary


def get_tts_provider(provider_id: str) -> TTSProvider:
    """Resolve a TTSProvider instance from runtime config (overridable in tests)."""
    if provider_id == "edge_tts":
        return EdgeTTSProvider()
    if provider_id == "piper":
        return PiperTTSProvider(
            models_dir=Path(settings.piper_models_dir),
            piper_bin=settings.piper_executable,
        )
    if provider_id == "elevenlabs":
        key = get_provider_secret("elevenlabs", settings.elevenlabs_api_key, "ELEVENLABS_API_KEY")
        return ElevenLabsTTSProvider(api_key=key)
    raise HTTPException(status_code=404, detail=f"Unknown TTS provider '{provider_id}'")


def _serialize_scene(db: Session, sc: VoiceoverScene) -> VoiceoverSceneResponse:
    asset_schema: AudioAssetSchema | None = None
    if sc.audio_asset_id is not None:
        asset = db.query(AudioAsset).filter(AudioAsset.id == sc.audio_asset_id).first()
        if asset:
            asset_schema = AudioAssetSchema.model_validate(asset)
    return VoiceoverSceneResponse(
        id=sc.id,
        project_id=sc.project_id,
        script_id=sc.script_id,
        script_version=sc.script_version,
        scene_number=sc.scene_number,
        speaker_name=sc.speaker_name,
        narration_text=sc.narration_text,
        tts_input=sanitize_narration_for_tts(sc.narration_text, speaker_name=sc.speaker_name),
        needs_cleanup=needs_sanitization(sc.narration_text, speaker_name=sc.speaker_name),
        estimated_duration_seconds=sc.estimated_duration_seconds,
        actual_duration_seconds=sc.actual_duration_seconds,
        pause_seconds=sc.pause_seconds,
        status=sc.status,
        is_outdated=sc.is_outdated,
        error_message=sc.error_message,
        audio_asset=asset_schema,
    )


# ---------------------------------------------------------------------------
# TTS Providers & Preview
# ---------------------------------------------------------------------------


@voice_router.get("/voice/providers", response_model=list[TTSProviderStatusSchema])
def list_tts_providers() -> list[dict]:
    return [
        asdict(get_tts_provider(pid).get_status())
        for pid in ("edge_tts", "piper", "elevenlabs")
    ]


@voice_router.put("/voice/providers/elevenlabs/key", response_model=list[TTSProviderStatusSchema])
def save_elevenlabs_key(payload: ElevenLabsKeyRequest) -> list[dict]:
    set_provider_secret("elevenlabs", payload.api_key)
    return list_tts_providers()


@voice_router.delete("/voice/providers/elevenlabs/key", response_model=list[TTSProviderStatusSchema])
def delete_elevenlabs_key() -> list[dict]:
    delete_provider_secret("elevenlabs")
    return list_tts_providers()


@voice_router.get("/voice/providers/{provider}/voices", response_model=list[VoiceInfoSchema])
async def list_provider_voices(
    provider: str,
    language: str | None = Query(default=None),
) -> list[dict]:
    prov = get_tts_provider(provider)
    try:
        voices = await prov.list_voices(language=language)
        return [asdict(v) for v in voices]
    except TTSProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@voice_router.post("/voice/preview")
async def preview_voice(payload: VoicePreviewRequest) -> FileResponse:
    prov = get_tts_provider(payload.provider)
    st = prov.get_status()
    if not st.available:
        raise HTTPException(status_code=400, detail=st.reason)

    ext = st.capabilities.supported_formats[0] if st.capabilities.supported_formats else "mp3"
    preview_dir = _storage_root() / "temp" / "voice_previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    safe_vid = sanitize_filename(payload.voice_id, default_ext=f".{ext}").rsplit(".", 1)[0]
    out_path = preview_dir / f"preview_{payload.provider}_{safe_vid}.{ext}"

    clean_preview_text = sanitize_narration_for_tts(payload.text)
    if not clean_preview_text:
        raise HTTPException(status_code=400, detail="Preview text is empty after sanitization.")

    try:
        res = await prov.synthesize(
            TTSGenerationRequest(
                text=clean_preview_text,
                voice_id=payload.voice_id,
                output_path=out_path,
                output_format=ext,
                rate=payload.rate,
                pitch=payload.pitch,
                volume=payload.volume,
            )
        )
    except TTSProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    media_type = "audio/wav" if res.output_format == "wav" else "audio/mpeg"
    return FileResponse(path=res.audio_path, media_type=media_type, filename=res.audio_path.name)


# ---------------------------------------------------------------------------
# Voice Profiles CRUD
# ---------------------------------------------------------------------------


@voice_router.get("/voice/profiles", response_model=list[VoiceProfileResponse])
def list_voice_profiles(db: Session = Depends(get_db)) -> list[VoiceProfile]:
    return db.query(VoiceProfile).order_by(VoiceProfile.id.asc()).all()


@voice_router.post(
    "/voice/profiles",
    response_model=VoiceProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_voice_profile(payload: VoiceProfileCreate, db: Session = Depends(get_db)) -> VoiceProfile:
    vp = VoiceProfile(**payload.model_dump())
    db.add(vp)
    db.commit()
    db.refresh(vp)
    return vp


@voice_router.put("/voice/profiles/{profile_id}", response_model=VoiceProfileResponse)
def update_voice_profile(
    profile_id: int,
    payload: VoiceProfileCreate,
    db: Session = Depends(get_db),
) -> VoiceProfile:
    vp = db.query(VoiceProfile).filter(VoiceProfile.id == profile_id).first()
    if not vp:
        raise HTTPException(status_code=404, detail="Voice profile not found")
    for k, v in payload.model_dump().items():
        setattr(vp, k, v)
    db.commit()
    db.refresh(vp)
    return vp


@voice_router.delete("/voice/profiles/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_voice_profile(profile_id: int, db: Session = Depends(get_db)) -> None:
    vp = db.query(VoiceProfile).filter(VoiceProfile.id == profile_id).first()
    if not vp:
        raise HTTPException(status_code=404, detail="Voice profile not found")
    db.delete(vp)
    db.commit()


# ---------------------------------------------------------------------------
# Project Voiceover State, Script Import, Speakers, Scene Edits & Import
# ---------------------------------------------------------------------------


@voice_router.get("/projects/{project_id}/voiceover", response_model=ProjectVoiceoverStateResponse)
def get_project_voiceover(project_id: int, db: Session = Depends(get_db)) -> ProjectVoiceoverStateResponse:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    scenes = (
        db.query(VoiceoverScene)
        .filter(VoiceoverScene.project_id == project_id)
        .order_by(VoiceoverScene.scene_number.asc())
        .all()
    )
    speakers = (
        db.query(ProjectSpeaker)
        .filter(ProjectSpeaker.project_id == project_id)
        .order_by(ProjectSpeaker.id.asc())
        .all()
    )
    jobs = (
        db.query(AudioGenerationJob)
        .filter(AudioGenerationJob.project_id == project_id)
        .order_by(AudioGenerationJob.id.desc())
        .limit(10)
        .all()
    )
    timeline = db.query(AudioTimeline).filter(AudioTimeline.project_id == project_id).first()

    return ProjectVoiceoverStateResponse(
        project_id=project_id,
        scenes=[_serialize_scene(db, s) for s in scenes],
        speakers=[ProjectSpeakerResponse.model_validate(sp) for sp in speakers],
        jobs=[AudioJobResponse.model_validate(j) for j in jobs],
        timeline=timeline.timeline_json if timeline else {"project_id": project_id, "total_duration_seconds": 0.0, "scenes": []},
        merged_audio_path=timeline.merged_audio_path if timeline else "",
        merged_waveform_peaks=timeline.merged_waveform_peaks if timeline else [],
        total_duration_seconds=timeline.total_duration_seconds if timeline else 0.0,
    )


@voice_router.post("/projects/{project_id}/voiceover/import-script", response_model=ProjectVoiceoverStateResponse)
def import_script_into_voiceover(
    project_id: int,
    payload: ImportScriptToVoiceoverRequest,
    db: Session = Depends(get_db),
) -> ProjectVoiceoverStateResponse:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    script = db.query(Script).filter(Script.id == payload.script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")

    # Replace pending/previous scenes for clean import of this script
    db.query(VoiceoverScene).filter(VoiceoverScene.project_id == project_id).delete()

    script_scenes = (
        db.query(ScriptScene)
        .filter(ScriptScene.script_id == script.id)
        .order_by(ScriptScene.scene_number.asc())
        .all()
    )

    scene_counter = 1
    discovered_speakers: list[str] = []

    if script_scenes:
        for sc in script_scenes:
            utterances = parse_speaker_lines(sc.narration, default_speaker="Narrator")
            if not utterances:
                continue
            for utt in utterances:
                if utt.speaker not in discovered_speakers:
                    discovered_speakers.append(utt.speaker)
                est_dur = max(1.0, round(sc.estimated_duration_seconds / len(utterances), 2))
                db.add(
                    VoiceoverScene(
                        project_id=project_id,
                        script_id=script.id,
                        script_version=script.current_version,
                        scene_number=scene_counter,
                        speaker_name=utt.speaker,
                        narration_text=utt.text,
                        estimated_duration_seconds=est_dur,
                        pause_seconds=0.35,
                        status="pending",
                    )
                )
                scene_counter += 1
    else:
        for utt in parse_speaker_lines(script.narration_text or script.current_content):
            if utt.speaker not in discovered_speakers:
                discovered_speakers.append(utt.speaker)
            db.add(
                VoiceoverScene(
                    project_id=project_id,
                    script_id=script.id,
                    script_version=script.current_version,
                    scene_number=scene_counter,
                    speaker_name=utt.speaker,
                    narration_text=utt.text,
                    estimated_duration_seconds=max(2.0, round(len(utt.text.split()) / 2.3, 1)),
                    pause_seconds=0.35,
                    status="pending",
                )
            )
            scene_counter += 1

    # Ensure ProjectSpeaker records exist for each discovered speaker
    existing_speakers = {
        sp.speaker_name: sp
        for sp in db.query(ProjectSpeaker).filter(ProjectSpeaker.project_id == project_id).all()
    }
    for sp_name in discovered_speakers:
        if sp_name not in existing_speakers:
            db.add(
                ProjectSpeaker(
                    project_id=project_id,
                    speaker_name=sp_name,
                    provider="edge_tts",
                    language=script.language or "en",
                )
            )

    db.commit()
    return get_project_voiceover(project_id, db)


@voice_router.put("/projects/{project_id}/voiceover/speakers", response_model=list[ProjectSpeakerResponse])
def upsert_project_speaker(
    project_id: int,
    payload: ProjectSpeakerInput,
    db: Session = Depends(get_db),
) -> list[ProjectSpeaker]:
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")

    sp = (
        db.query(ProjectSpeaker)
        .filter(
            ProjectSpeaker.project_id == project_id,
            ProjectSpeaker.speaker_name == payload.speaker_name,
        )
        .first()
    )
    if not sp:
        sp = ProjectSpeaker(project_id=project_id, **payload.model_dump())
        db.add(sp)
    else:
        for k, v in payload.model_dump().items():
            setattr(sp, k, v)
    db.commit()
    return (
        db.query(ProjectSpeaker)
        .filter(ProjectSpeaker.project_id == project_id)
        .order_by(ProjectSpeaker.id.asc())
        .all()
    )


@voice_router.put("/projects/{project_id}/voiceover/scenes/{scene_id}", response_model=VoiceoverSceneResponse)
def update_voiceover_scene(
    project_id: int,
    scene_id: int,
    payload: VoiceoverSceneUpdateRequest,
    db: Session = Depends(get_db),
) -> VoiceoverSceneResponse:
    scene = (
        db.query(VoiceoverScene)
        .filter(VoiceoverScene.id == scene_id, VoiceoverScene.project_id == project_id)
        .first()
    )
    if not scene:
        raise HTTPException(status_code=404, detail="Voiceover scene not found")

    if payload.narration_text is not None and payload.narration_text != scene.narration_text:
        scene.narration_text = payload.narration_text
        if scene.audio_asset_id is not None:
            scene.is_outdated = True
    if payload.speaker_name is not None:
        scene.speaker_name = payload.speaker_name
    if payload.pause_seconds is not None:
        scene.pause_seconds = payload.pause_seconds
    if payload.scene_number is not None:
        scene.scene_number = payload.scene_number

    db.commit()
    db.refresh(scene)
    rebuild_project_timeline(db, project_id, _storage_root())
    return _serialize_scene(db, scene)


@voice_router.post(
    "/projects/{project_id}/voiceover/clean-scenes",
    response_model=ProjectVoiceoverStateResponse,
)
def clean_project_voiceover_scenes(
    project_id: int,
    scene_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ProjectVoiceoverStateResponse:
    """Clean non-spoken Markdown/labels from stored VoiceoverScene rows without modifying Script."""
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")

    query = db.query(VoiceoverScene).filter(VoiceoverScene.project_id == project_id)
    if scene_id is not None:
        query = query.filter(VoiceoverScene.id == scene_id)
    scenes = query.all()

    any_changed = False
    for sc in scenes:
        cleaned = sanitize_narration_for_tts(sc.narration_text, speaker_name=sc.speaker_name)
        if cleaned != sc.narration_text:
            sc.narration_text = cleaned
            if sc.audio_asset_id is not None:
                sc.is_outdated = True
            any_changed = True

    if any_changed:
        timeline = db.query(AudioTimeline).filter(AudioTimeline.project_id == project_id).first()
        if timeline:
            timeline.merged_audio_path = ""
            timeline.merged_waveform_peaks = []
        db.commit()

    return get_project_voiceover(project_id, db)


@voice_router.post("/projects/{project_id}/voiceover/import", response_model=VoiceoverSceneResponse)
async def import_audio_file(
    project_id: int,
    scene_id: int | None = Form(default=None),
    speaker_name: str = Form(default="Narrator"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> VoiceoverSceneResponse:
    """Import an external MP3/WAV/M4A/OGG/FLAC recording with FFprobe validation."""
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")

    raw_name = file.filename or "imported.wav"
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Uploaded file exceeds 25 MB limit.")

    audio_dir = resolve_project_audio_dir(_storage_root(), project_id)
    safe_name = f"import_{sanitize_filename(raw_name, default_ext=ext)}"
    dest_path = audio_dir / "scenes" / safe_name
    dest_path.write_bytes(content)

    try:
        meta = validate_audio_file_with_ffprobe(dest_path)
    except ValueError as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    peaks = extract_waveform_peaks(dest_path)
    rel_path = dest_path.resolve().relative_to(_storage_root().resolve()).as_posix()

    asset = AudioAsset(
        project_id=project_id,
        cache_key="",
        relative_path=rel_path,
        output_format=ext.lstrip("."),
        provider="manual_import",
        voice_id="imported",
        duration_seconds=meta["duration_seconds"],
        waveform_peaks=peaks,
        is_imported=True,
    )
    db.add(asset)
    db.flush()

    if scene_id is not None:
        scene = (
            db.query(VoiceoverScene)
            .filter(VoiceoverScene.id == scene_id, VoiceoverScene.project_id == project_id)
            .first()
        )
        if not scene:
            raise HTTPException(status_code=404, detail="Target scene not found")
        scene.audio_asset_id = asset.id
        scene.actual_duration_seconds = meta["duration_seconds"]
        scene.status = "completed"
        scene.is_outdated = False
        scene.error_message = ""
    else:
        max_num = (
            db.query(VoiceoverScene)
            .filter(VoiceoverScene.project_id == project_id)
            .count()
        )
        scene = VoiceoverScene(
            project_id=project_id,
            scene_number=max_num + 1,
            speaker_name=speaker_name,
            narration_text=f"[Imported audio: {safe_name}]",
            estimated_duration_seconds=meta["duration_seconds"],
            actual_duration_seconds=meta["duration_seconds"],
            status="completed",
            audio_asset_id=asset.id,
        )
        db.add(scene)

    db.commit()
    db.refresh(scene)
    rebuild_project_timeline(db, project_id, _storage_root())
    return _serialize_scene(db, scene)


@voice_router.post(
    "/projects/{project_id}/voiceover/clean-scenes",
    response_model=ProjectVoiceoverStateResponse,
)
def clean_project_voiceover_scenes(
    project_id: int,
    scene_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ProjectVoiceoverStateResponse:
    """Clean non-spoken Markdown/labels from stored VoiceoverScene rows without modifying Script."""
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")

    query = db.query(VoiceoverScene).filter(VoiceoverScene.project_id == project_id)
    if scene_id is not None:
        query = query.filter(VoiceoverScene.id == scene_id)
    scenes = query.all()

    any_changed = False
    for sc in scenes:
        cleaned = sanitize_narration_for_tts(sc.narration_text, speaker_name=sc.speaker_name)
        if cleaned != sc.narration_text:
            sc.narration_text = cleaned
            if sc.audio_asset_id is not None:
                sc.is_outdated = True
            any_changed = True

    if any_changed:
        timeline = db.query(AudioTimeline).filter(AudioTimeline.project_id == project_id).first()
        if timeline:
            timeline.merged_audio_path = ""
            timeline.merged_waveform_peaks = []
        db.commit()

    return get_project_voiceover(project_id, db)


# ---------------------------------------------------------------------------
# Generation Queue, Merge & Export
# ---------------------------------------------------------------------------


@voice_router.post("/projects/{project_id}/voiceover/generate", response_model=AudioJobResponse)
async def enqueue_voiceover_generation(
    project_id: int,
    payload: GenerateVoiceoverRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> AudioGenerationJob:
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")

    query = db.query(VoiceoverScene).filter(VoiceoverScene.project_id == project_id)
    if payload.scene_ids:
        query = query.filter(VoiceoverScene.id.in_(payload.scene_ids))
    scenes = query.order_by(VoiceoverScene.scene_number.asc()).all()
    if not scenes:
        raise HTTPException(status_code=400, detail="No scenes found to generate.")

    job = AudioGenerationJob(
        project_id=project_id,
        scene_ids=[s.id for s in scenes],
        completed_count=0,
        total_count=len(scenes),
        status="queued",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    background_tasks.add_task(
        audio_queue.run_job,
        job.id,
        SessionLocal,
        get_tts_provider,
        _storage_root(),
        payload.output_format,
        payload.use_cache,
    )
    return job


@voice_router.get("/voice/jobs/{job_id}", response_model=AudioJobResponse)
def get_job_status(job_id: int, db: Session = Depends(get_db)) -> AudioGenerationJob:
    job = db.query(AudioGenerationJob).filter(AudioGenerationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Audio job not found")
    return job


@voice_router.post("/voice/jobs/{job_id}/cancel", response_model=AudioJobResponse)
def cancel_job(job_id: int, db: Session = Depends(get_db)) -> AudioGenerationJob:
    job = db.query(AudioGenerationJob).filter(AudioGenerationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Audio job not found")
    job.cancel_requested = True
    if job.status == "queued":
        job.status = "cancelled"
    db.commit()
    db.refresh(job)
    return job


@voice_router.post("/voice/jobs/{job_id}/retry", response_model=AudioJobResponse)
async def retry_job(
    job_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> AudioGenerationJob:
    job = db.query(AudioGenerationJob).filter(AudioGenerationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Audio job not found")
    job.status = "queued"
    job.cancel_requested = False
    job.error_message = ""
    job.completed_count = 0
    db.commit()
    db.refresh(job)

    background_tasks.add_task(
        audio_queue.run_job,
        job.id,
        SessionLocal,
        get_tts_provider,
        _storage_root(),
    )
    return job


@voice_router.post("/projects/{project_id}/voiceover/merge", response_model=ProjectVoiceoverStateResponse)
def merge_project_voiceover(
    project_id: int,
    payload: MergeVoiceoverRequest,
    db: Session = Depends(get_db),
) -> ProjectVoiceoverStateResponse:
    scenes = (
        db.query(VoiceoverScene)
        .filter(VoiceoverScene.project_id == project_id)
        .order_by(VoiceoverScene.scene_number.asc())
        .all()
    )
    clips: list[tuple[Path, float]] = []
    for sc in scenes:
        if sc.audio_asset_id is None:
            continue
        asset = db.query(AudioAsset).filter(AudioAsset.id == sc.audio_asset_id).first()
        if not asset:
            continue
        path = _resolve_existing_audio_path(asset.relative_path)
        if path.exists():
            clips.append((path, sc.pause_seconds))

    if not clips:
        raise HTTPException(status_code=400, detail="No generated or imported scene audio available to merge.")

    audio_dir = resolve_project_audio_dir(_storage_root(), project_id)
    merged_path = audio_dir / "merged" / f"narration_full.{payload.output_format}"

    try:
        res = concatenate_audio_clips(
            clips_with_pauses=clips,
            output_path=merged_path,
            output_format=payload.output_format,
            normalize_loudness=payload.normalize_loudness,
            trim_silence=payload.trim_silence,
            volume=payload.volume,
            fade_in=payload.fade_in,
            fade_out=payload.fade_out,
        )
    except AudioProcessingError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    peaks = extract_waveform_peaks(merged_path)
    rel_merged = merged_path.resolve().relative_to(_storage_root().resolve()).as_posix()

    timeline = rebuild_project_timeline(db, project_id, _storage_root())
    timeline.merged_audio_path = rel_merged
    timeline.merged_waveform_peaks = peaks
    timeline.total_duration_seconds = res["duration_seconds"]
    db.commit()

    return get_project_voiceover(project_id, db)


@voice_router.get("/projects/{project_id}/voiceover/timeline")
def get_project_timeline(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    timeline = db.query(AudioTimeline).filter(AudioTimeline.project_id == project_id).first()
    if not timeline:
        return {"project_id": project_id, "total_duration_seconds": 0.0, "scenes": []}
    return timeline.timeline_json


@voice_router.get("/projects/{project_id}/voiceover/export")
def export_project_audio(
    project_id: int,
    request: Request,
    scene_id: int | None = Query(default=None),
    download: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if scene_id is not None:
        scene = (
            db.query(VoiceoverScene)
            .filter(VoiceoverScene.id == scene_id, VoiceoverScene.project_id == project_id)
            .first()
        )
        if not scene or not scene.audio_asset_id:
            raise HTTPException(status_code=404, detail="Scene audio not found")
        asset = db.query(AudioAsset).filter(AudioAsset.id == scene.audio_asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="Audio asset not found")
        file_path = _resolve_existing_audio_path(asset.relative_path)
    else:
        timeline = db.query(AudioTimeline).filter(AudioTimeline.project_id == project_id).first()
        if not timeline or not timeline.merged_audio_path:
            raise HTTPException(status_code=404, detail="Merged audio not generated yet")
        file_path = _resolve_existing_audio_path(timeline.merged_audio_path)

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Audio file is missing on disk")

    media_type = "audio/wav" if file_path.suffix.lower() == ".wav" else "audio/mpeg"
    file_size = file_path.stat().st_size
    range_header = request.headers.get("range")

    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-cache",
    }
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{file_path.name}"'

    def _iter_chunks(start: int, length: int, chunk_size: int = 65536):
        with file_path.open("rb") as fh:
            fh.seek(start)
            remaining = length
            while remaining > 0:
                chunk = fh.read(min(chunk_size, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    if range_header and range_header.startswith("bytes="):
        spec = range_header.removeprefix("bytes=").split(",")[0].strip()
        start_str, _, end_str = spec.partition("-")
        try:
            start = int(start_str) if start_str else 0
            end = int(end_str) if end_str else file_size - 1
        except ValueError as exc:
            raise HTTPException(status_code=416, detail="Invalid Range header") from exc

        if start < 0 or start >= file_size or end < start:
            raise HTTPException(status_code=416, detail="Requested range not satisfiable")

        end = min(end, file_size - 1)
        content_length = end - start + 1
        headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"
        headers["Content-Length"] = str(content_length)
        return StreamingResponse(
            _iter_chunks(start, content_length),
            status_code=206,
            media_type=media_type,
            headers=headers,
        )

    headers["Content-Length"] = str(file_size)
    return StreamingResponse(
        _iter_chunks(0, file_size),
        status_code=200,
        media_type=media_type,
        headers=headers,
    )


@voice_router.post("/voice/cache/cleanup")
def cleanup_audio_cache(db: Session = Depends(get_db)) -> dict[str, int]:
    """Remove unreferenced preview/temp audio files without deleting project assets."""
    referenced = {
        str(safe_resolve_relative_path(_storage_root(), a.relative_path))
        for a in db.query(AudioAsset).all()
        if a.relative_path
    }
    preview_dir = _storage_root() / "temp" / "voice_previews"
    removed = cleanup_unreferenced_cache_files(preview_dir, referenced)
    return {"removed_files": removed}
