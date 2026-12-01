"""FastAPI REST endpoints for Health, Projects, Creator Profiles, and Settings."""

from __future__ import annotations

import PIL
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import detect_ffmpeg, settings
from app.database.session import get_db
from app.models.entities import AppSettings, CreatorProfile, Project
from app.schemas.schemas import (
    AppSettingsResponse,
    AppSettingsUpdate,
    CreatorProfileCreate,
    CreatorProfileResponse,
    CreatorProfileUpdate,
    HealthResponse,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Return backend, SQLite database, and FFmpeg availability."""
    db_connected = False
    project_count = 0
    profile_count = 0
    custom_ffmpeg = ""

    try:
        db.execute(text("SELECT 1"))
        db_connected = True
        project_count = db.query(Project).count()
        profile_count = db.query(CreatorProfile).count()
        app_cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
        if app_cfg:
            custom_ffmpeg = app_cfg.ffmpeg_path
    except Exception:
        db_connected = False

    ffmpeg_info = detect_ffmpeg(custom_ffmpeg)
    overall_status = "ok" if db_connected else "degraded"

    return HealthResponse(
        status=overall_status,
        app_name=settings.app_name,
        app_version=settings.app_version,
        database_connected=db_connected,
        ffmpeg_available=bool(ffmpeg_info["available"]),
        ffmpeg_version=ffmpeg_info["version"] if isinstance(ffmpeg_info["version"], str) else None,
        pillow_version=PIL.__version__,
        project_count=project_count,
        profile_count=profile_count,
    )


# ---------------------------------------------------------------------------
# Projects CRUD
# ---------------------------------------------------------------------------


@router.get("/projects", response_model=list[ProjectResponse], tags=["Projects"])
def list_projects(db: Session = Depends(get_db)) -> list[Project]:
    return db.query(Project).order_by(Project.updated_at.desc(), Project.id.desc()).all()


@router.post(
    "/projects",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Projects"],
)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> Project:
    if payload.profile_id is not None:
        profile = db.query(CreatorProfile).filter(CreatorProfile.id == payload.profile_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Referenced creator profile not found")

    project = Project(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
def get_project(project_id: int, db: Session = Depends(get_db)) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.put("/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
def update_project(project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db)) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    updates = payload.model_dump(exclude_unset=True)
    if "profile_id" in updates and updates["profile_id"] is not None:
        profile = db.query(CreatorProfile).filter(CreatorProfile.id == updates["profile_id"]).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Referenced creator profile not found")

    for field, value in updates.items():
        setattr(project, field, value)

    db.commit()
    db.refresh(project)
    return project


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Projects"])
def delete_project(project_id: int, db: Session = Depends(get_db)) -> None:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(project)
    db.commit()


# ---------------------------------------------------------------------------
# Creator Profiles CRUD
# ---------------------------------------------------------------------------


@router.get("/profiles", response_model=list[CreatorProfileResponse], tags=["Profiles"])
def list_profiles(db: Session = Depends(get_db)) -> list[CreatorProfile]:
    return db.query(CreatorProfile).order_by(CreatorProfile.is_example.asc(), CreatorProfile.id.asc()).all()


@router.post(
    "/profiles",
    response_model=CreatorProfileResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Profiles"],
)
def create_profile(payload: CreatorProfileCreate, db: Session = Depends(get_db)) -> CreatorProfile:
    data = payload.model_dump()
    profile = CreatorProfile(**data)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/profiles/{profile_id}", response_model=CreatorProfileResponse, tags=["Profiles"])
def get_profile(profile_id: int, db: Session = Depends(get_db)) -> CreatorProfile:
    profile = db.query(CreatorProfile).filter(CreatorProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Creator profile not found")
    return profile


@router.put("/profiles/{profile_id}", response_model=CreatorProfileResponse, tags=["Profiles"])
def update_profile(
    profile_id: int, payload: CreatorProfileUpdate, db: Session = Depends(get_db)
) -> CreatorProfile:
    profile = db.query(CreatorProfile).filter(CreatorProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Creator profile not found")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile


@router.delete("/profiles/{profile_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Profiles"])
def delete_profile(profile_id: int, db: Session = Depends(get_db)) -> None:
    profile = db.query(CreatorProfile).filter(CreatorProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Creator profile not found")
    db.delete(profile)
    db.commit()


# ---------------------------------------------------------------------------
# Application Settings
# ---------------------------------------------------------------------------


@router.get("/settings", response_model=AppSettingsResponse, tags=["Settings"])
def get_settings(db: Session = Depends(get_db)) -> AppSettings:
    app_cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if not app_cfg:
        app_cfg = AppSettings(id=1, storage_location=settings.reelforge_storage_dir)
        db.add(app_cfg)
        db.commit()
        db.refresh(app_cfg)
    return app_cfg


@router.put("/settings", response_model=AppSettingsResponse, tags=["Settings"])
def update_settings(payload: AppSettingsUpdate, db: Session = Depends(get_db)) -> AppSettings:
    app_cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if not app_cfg:
        app_cfg = AppSettings(id=1, storage_location=settings.reelforge_storage_dir)
        db.add(app_cfg)
        db.commit()
        db.refresh(app_cfg)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(app_cfg, field, value)

    db.commit()
    db.refresh(app_cfg)
    return app_cfg
