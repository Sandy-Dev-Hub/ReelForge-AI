"""FastAPI routes for Phase 5.1 Automatic Storyboard Studio & Hardware Capabilities."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.script_routes import _build_provider_instance
from app.core.config import settings
from app.database.session import get_db
from app.models.entities import (
    AIProviderConfiguration,
    AppSettings,
    Project,
    Script,
    ScriptScene,
    Storyboard,
    StoryboardShot,
    VoiceoverScene,
)
from app.schemas.visuals import (
    HardwareCapabilitiesResponse,
    StoryboardGenerateRequest,
    StoryboardReorderRequest,
    StoryboardResponse,
    StoryboardShotCreateRequest,
    StoryboardShotResponse,
    StoryboardShotUpdateRequest,
)
from engine.visuals.hardware import detect_hardware_capabilities
from engine.visuals.schemas import (
    STORYBOARD_EXPORT_SCHEMA_VERSION,
    VISUAL_AUTHENTICITY_LEVELS,
    VISUAL_TYPES,
    StoryboardExportShotV1,
    StoryboardExportV1,
)
from engine.visuals.storyboard_engine import (
    build_scene_timings_from_project,
    generate_storyboard_shots,
)

storyboard_router = APIRouter(tags=["Storyboard Studio"])


def _recompute_storyboard_timings(storyboard: Storyboard) -> None:
    running = 0.0
    any_provisional = False
    ordered = sorted(storyboard.shots, key=lambda s: s.shot_order)
    for idx, shot in enumerate(ordered, start=1):
        shot.shot_order = idx
        shot.start_seconds = round(running, 2)
        running += float(shot.duration_seconds or 0.0)
        if shot.is_provisional_timing:
            any_provisional = True
    storyboard.total_duration_seconds = round(running, 2)
    storyboard.has_provisional_timings = any_provisional


def _resolve_active_ai(db: Session):
    cfg = (
        db.query(AIProviderConfiguration)
        .filter(AIProviderConfiguration.is_active == True, AIProviderConfiguration.enabled == True)  # noqa: E712
        .first()
    )
    if not cfg:
        return None, ""
    try:
        provider = _build_provider_instance(cfg.provider_id, cfg)
        st = provider.get_status()
        if not st.available:
            return None, ""
        return provider, cfg.selected_model or st.default_model
    except Exception:
        return None, ""


@storyboard_router.get("/system/hardware", response_model=HardwareCapabilitiesResponse)
def get_hardware_capabilities(db: Session = Depends(get_db)) -> HardwareCapabilitiesResponse:
    cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    storage_dir = cfg.storage_location if cfg else settings.reelforge_storage_dir
    ffmpeg_path = cfg.ffmpeg_path if cfg else ""
    caps = detect_hardware_capabilities(storage_path=storage_dir, ffmpeg_path=ffmpeg_path)
    return HardwareCapabilitiesResponse(**asdict(caps))


@storyboard_router.get("/projects/{project_id}/storyboard", response_model=StoryboardResponse)
def get_project_storyboard(project_id: int, db: Session = Depends(get_db)) -> StoryboardResponse:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    sb = db.query(Storyboard).filter(Storyboard.project_id == project_id).first()
    if not sb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storyboard not yet generated for this project")
    return StoryboardResponse.model_validate(sb)


@storyboard_router.post("/projects/{project_id}/storyboard/generate", response_model=StoryboardResponse)
async def generate_project_storyboard(
    project_id: int,
    payload: StoryboardGenerateRequest,
    db: Session = Depends(get_db),
) -> StoryboardResponse:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    script: Script | None = None
    if payload.script_id is not None:
        script = db.query(Script).filter(Script.id == payload.script_id).first()
        if not script:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Script not found")
    else:
        script = (
            db.query(Script)
            .filter(Script.project_id == project_id)
            .order_by(Script.updated_at.desc())
            .first()
        )

    voiceover_scenes = (
        db.query(VoiceoverScene)
        .filter(VoiceoverScene.project_id == project_id)
        .order_by(VoiceoverScene.scene_number.asc())
        .all()
    )
    script_scenes = (
        db.query(ScriptScene)
        .filter(ScriptScene.script_id == script.id)
        .order_by(ScriptScene.scene_number.asc())
        .all()
        if script
        else []
    )

    scene_timings = build_scene_timings_from_project(
        voiceover_scenes=voiceover_scenes,
        script_scenes=script_scenes,
        script_content=script.current_content if script else "",
        wpm=script.wpm_rate if script else 145,
    )
    if payload.scene_number is not None:
        scene_timings = [s for s in scene_timings if s.scene_number == payload.scene_number]
        if not scene_timings:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Scene {payload.scene_number} not found in voiceover or script",
            )

    if not scene_timings:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No script or voiceover scenes found for this project. Import or generate a script first.",
        )

    ai_provider, model_name = _resolve_active_ai(db) if payload.use_ai else (None, "")
    drafts, gen_mode, provider_used, model_used = await generate_storyboard_shots(
        scenes=scene_timings,
        topic=script.topic if script else project.name,
        aspect_ratio=project.aspect_ratio,
        tone=script.tone if script else "Documentary",
        selected_sources=script.selected_sources if script else [],
        shots_per_scene=payload.shots_per_scene,
        ai_provider=ai_provider,
        model=model_name,
        use_ai=payload.use_ai,
    )

    sb = db.query(Storyboard).filter(Storyboard.project_id == project_id).first()
    if not sb:
        sb = Storyboard(
            project_id=project_id,
            script_id=script.id if script else None,
            title=f"{project.name} — Storyboard",
            aspect_ratio=project.aspect_ratio,
            generation_mode=gen_mode,
            ai_provider_used=provider_used,
            ai_model_used=model_used,
        )
        db.add(sb)
        db.flush()
    else:
        sb.script_id = script.id if script else sb.script_id
        sb.aspect_ratio = project.aspect_ratio
        sb.generation_mode = gen_mode
        sb.ai_provider_used = provider_used
        sb.ai_model_used = model_used

    existing_shots = list(sb.shots)
    locked_by_scene: dict[int, list[StoryboardShot]] = {}
    if payload.preserve_locked:
        for es in existing_shots:
            if es.is_locked:
                locked_by_scene.setdefault(es.scene_number, []).append(es)

    # Remove unlocked shots (all or just the target scene)
    for es in existing_shots:
        if payload.scene_number is not None and es.scene_number != payload.scene_number:
            continue
        if payload.preserve_locked and es.is_locked:
            continue
        db.delete(es)
    db.flush()

    # Add newly generated shots for scenes that aren't completely locked
    for d in drafts:
        if payload.preserve_locked and d.scene_number in locked_by_scene:
            # Preserve user's locked shots for this scene rather than duplicating over them
            continue
        db.add(
            StoryboardShot(
                storyboard_id=sb.id,
                scene_number=d.scene_number,
                shot_order=d.shot_order,
                scene_title=d.scene_title,
                narration_text=d.narration_text,
                speaker_name=d.speaker_name,
                start_seconds=d.start_seconds,
                duration_seconds=d.duration_seconds,
                is_provisional_timing=d.is_provisional_timing,
                visual_type=d.visual_type,
                visual_authenticity=d.visual_authenticity,
                visual_description=d.visual_description,
                image_prompt=d.image_prompt,
                video_prompt=d.video_prompt,
                stock_query=d.stock_query,
                camera_movement=d.camera_movement,
                transition=d.transition,
                text_overlay=d.text_overlay,
                source_references=d.source_references,
                music_suggestion=d.music_suggestion,
                sfx_suggestion=d.sfx_suggestion,
                is_locked=False,
            )
        )

    db.flush()
    db.refresh(sb)
    sb.shots.sort(key=lambda s: (s.scene_number, s.shot_order, s.id))
    for idx, s in enumerate(sb.shots, start=1):
        s.shot_order = idx
    _recompute_storyboard_timings(sb)
    db.commit()
    db.refresh(sb)
    return StoryboardResponse.model_validate(sb)


@storyboard_router.post("/projects/{project_id}/storyboard/shots", response_model=StoryboardShotResponse, status_code=status.HTTP_201_CREATED)
def create_storyboard_shot(
    project_id: int,
    payload: StoryboardShotCreateRequest,
    db: Session = Depends(get_db),
) -> StoryboardShotResponse:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if payload.visual_type not in VISUAL_TYPES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid visual_type")
    if payload.visual_authenticity not in VISUAL_AUTHENTICITY_LEVELS:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid visual_authenticity")

    sb = db.query(Storyboard).filter(Storyboard.project_id == project_id).first()
    if not sb:
        sb = Storyboard(
            project_id=project_id,
            title=f"{project.name} — Storyboard",
            aspect_ratio=project.aspect_ratio,
            generation_mode="manual",
        )
        db.add(sb)
        db.flush()

    next_order = (max((s.shot_order for s in sb.shots), default=0)) + 1
    shot = StoryboardShot(
        storyboard_id=sb.id,
        scene_number=payload.scene_number,
        shot_order=next_order,
        scene_title=payload.scene_title,
        narration_text=payload.narration_text,
        speaker_name=payload.speaker_name,
        duration_seconds=payload.duration_seconds,
        is_provisional_timing=True,
        visual_type=payload.visual_type,
        visual_authenticity=payload.visual_authenticity,
        visual_description=payload.visual_description,
        image_prompt=payload.image_prompt,
        video_prompt=payload.video_prompt,
        stock_query=payload.stock_query,
        camera_movement=payload.camera_movement,
        transition=payload.transition,
        text_overlay=payload.text_overlay,
        source_references=payload.source_references,
        music_suggestion=payload.music_suggestion,
        sfx_suggestion=payload.sfx_suggestion,
        is_locked=payload.is_locked,
    )
    db.add(shot)
    db.flush()
    db.refresh(sb)
    _recompute_storyboard_timings(sb)
    db.commit()
    db.refresh(shot)
    return StoryboardShotResponse.model_validate(shot)


@storyboard_router.patch("/projects/{project_id}/storyboard/shots/{shot_id}", response_model=StoryboardShotResponse)
def update_storyboard_shot(
    project_id: int,
    shot_id: int,
    payload: StoryboardShotUpdateRequest,
    db: Session = Depends(get_db),
) -> StoryboardShotResponse:
    sb = db.query(Storyboard).filter(Storyboard.project_id == project_id).first()
    if not sb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storyboard not found")
    shot = db.query(StoryboardShot).filter(StoryboardShot.id == shot_id, StoryboardShot.storyboard_id == sb.id).first()
    if not shot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storyboard shot not found")

    data = payload.model_dump(exclude_unset=True)
    if "visual_type" in data and data["visual_type"] not in VISUAL_TYPES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid visual_type")
    if "visual_authenticity" in data and data["visual_authenticity"] not in VISUAL_AUTHENTICITY_LEVELS:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid visual_authenticity")

    for k, v in data.items():
        setattr(shot, k, v)

    db.flush()
    db.refresh(sb)
    _recompute_storyboard_timings(sb)
    db.commit()
    db.refresh(shot)
    return StoryboardShotResponse.model_validate(shot)


@storyboard_router.post("/projects/{project_id}/storyboard/shots/{shot_id}/duplicate", response_model=StoryboardResponse)
def duplicate_storyboard_shot(
    project_id: int,
    shot_id: int,
    db: Session = Depends(get_db),
) -> StoryboardResponse:
    sb = db.query(Storyboard).filter(Storyboard.project_id == project_id).first()
    if not sb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storyboard not found")
    shot = db.query(StoryboardShot).filter(StoryboardShot.id == shot_id, StoryboardShot.storyboard_id == sb.id).first()
    if not shot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storyboard shot not found")

    for s in sb.shots:
        if s.shot_order > shot.shot_order:
            s.shot_order += 1

    copy_shot = StoryboardShot(
        storyboard_id=sb.id,
        scene_number=shot.scene_number,
        shot_order=shot.shot_order + 1,
        scene_title=f"{shot.scene_title} (Copy)",
        narration_text=shot.narration_text,
        speaker_name=shot.speaker_name,
        duration_seconds=shot.duration_seconds,
        is_provisional_timing=shot.is_provisional_timing,
        visual_type=shot.visual_type,
        visual_authenticity=shot.visual_authenticity,
        visual_description=shot.visual_description,
        image_prompt=shot.image_prompt,
        video_prompt=shot.video_prompt,
        stock_query=shot.stock_query,
        camera_movement=shot.camera_movement,
        transition=shot.transition,
        text_overlay=shot.text_overlay,
        source_references=list(shot.source_references or []),
        music_suggestion=shot.music_suggestion,
        sfx_suggestion=shot.sfx_suggestion,
        is_locked=False,
        asset_id=shot.asset_id,
        template_id=shot.template_id,
    )
    db.add(copy_shot)
    db.flush()
    db.refresh(sb)
    _recompute_storyboard_timings(sb)
    db.commit()
    db.refresh(sb)
    return StoryboardResponse.model_validate(sb)


@storyboard_router.delete("/projects/{project_id}/storyboard/shots/{shot_id}", response_model=StoryboardResponse)
def delete_storyboard_shot(
    project_id: int,
    shot_id: int,
    db: Session = Depends(get_db),
) -> StoryboardResponse:
    sb = db.query(Storyboard).filter(Storyboard.project_id == project_id).first()
    if not sb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storyboard not found")
    shot = db.query(StoryboardShot).filter(StoryboardShot.id == shot_id, StoryboardShot.storyboard_id == sb.id).first()
    if not shot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storyboard shot not found")
    if shot.is_locked:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Shot is locked. Unlock it before deleting.",
        )

    db.delete(shot)
    db.flush()
    db.refresh(sb)
    _recompute_storyboard_timings(sb)
    db.commit()
    db.refresh(sb)
    return StoryboardResponse.model_validate(sb)


@storyboard_router.post("/projects/{project_id}/storyboard/reorder", response_model=StoryboardResponse)
def reorder_storyboard_shots(
    project_id: int,
    payload: StoryboardReorderRequest,
    db: Session = Depends(get_db),
) -> StoryboardResponse:
    sb = db.query(Storyboard).filter(Storyboard.project_id == project_id).first()
    if not sb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storyboard not found")

    by_id = {s.id: s for s in sb.shots}
    if set(payload.shot_ids) != set(by_id.keys()) or len(payload.shot_ids) != len(by_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="shot_ids must include every shot in the storyboard exactly once.",
        )

    for order_idx, sid in enumerate(payload.shot_ids, start=1):
        by_id[sid].shot_order = order_idx

    db.flush()
    db.refresh(sb)
    _recompute_storyboard_timings(sb)
    db.commit()
    db.refresh(sb)
    return StoryboardResponse.model_validate(sb)


@storyboard_router.get("/projects/{project_id}/storyboard/export")
def export_storyboard_v1(
    project_id: int,
    download: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    sb = db.query(Storyboard).filter(Storyboard.project_id == project_id).first()
    if not sb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storyboard not found")

    export_doc = StoryboardExportV1(
        schema_version=STORYBOARD_EXPORT_SCHEMA_VERSION,
        project_id=project.id,
        project_name=project.name,
        script_id=sb.script_id,
        title=sb.title,
        aspect_ratio=sb.aspect_ratio,
        total_duration_seconds=sb.total_duration_seconds,
        has_provisional_timings=sb.has_provisional_timings,
        generation_mode=sb.generation_mode,
        ai_provider_used=sb.ai_provider_used,
        ai_model_used=sb.ai_model_used,
        exported_at=datetime.now(timezone.utc).isoformat(),
        shots=[
            StoryboardExportShotV1(
                shot_id=s.id,
                scene_number=s.scene_number,
                shot_order=s.shot_order,
                scene_title=s.scene_title,
                narration_text=s.narration_text,
                speaker_name=s.speaker_name,
                start_seconds=s.start_seconds,
                duration_seconds=s.duration_seconds,
                is_provisional_timing=s.is_provisional_timing,
                visual_type=s.visual_type,
                visual_authenticity=s.visual_authenticity,
                visual_description=s.visual_description,
                image_prompt=s.image_prompt,
                video_prompt=s.video_prompt,
                stock_query=s.stock_query,
                camera_movement=s.camera_movement,
                transition=s.transition,
                text_overlay=s.text_overlay,
                source_references=s.source_references,
                music_suggestion=s.music_suggestion,
                sfx_suggestion=s.sfx_suggestion,
                is_locked=s.is_locked,
                asset_id=s.asset_id,
                template_id=s.template_id,
            )
            for s in sorted(sb.shots, key=lambda x: x.shot_order)
        ],
    )
    headers = (
        {"Content-Disposition": f'attachment; filename="project-{project_id}-storyboard-v1.json"'}
        if download
        else {}
    )
    return JSONResponse(content=export_doc.model_dump(), headers=headers)
