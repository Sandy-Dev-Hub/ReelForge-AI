"""SQLite database engine, session management, and initial seed data."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import REPO_ROOT, resolve_database_url, settings
from app.models.entities import AppSettings, AudioGenerationJob, Base, CreatorProfile

logger = logging.getLogger("reelforge.database")


def _sqlite_file_from_url(database_url: str) -> Path | None:
    if database_url.startswith("sqlite:///"):
        raw_path = database_url.removeprefix("sqlite:///")
        if raw_path and raw_path != ":memory:":
            return Path(raw_path)
    return None


def _ensure_sqlite_dir(database_url: str) -> None:
    db_file = _sqlite_file_from_url(database_url)
    if db_file is not None:
        db_file.parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir(settings.reelforge_database_url)

connect_args = (
    {"check_same_thread": False}
    if settings.reelforge_database_url.startswith("sqlite")
    else {}
)

engine = create_engine(
    settings.reelforge_database_url,
    connect_args=connect_args,
    future=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_initial_data(db: Session) -> None:
    """Seed default AppSettings and the StoryRush Studio example profile if empty."""
    existing_settings = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if not existing_settings:
        db.add(
            AppSettings(
                id=1,
                storage_location=settings.reelforge_storage_dir,
                temp_cleanup_enabled=True,
                preview_resolution="480p",
                sequential_media_processing=True,
                ffmpeg_path="",
                require_publish_approval=True,
                ai_provider="none",
                tts_provider="none",
                research_provider="none",
                image_provider="none",
            )
        )

    profile_count = db.query(CreatorProfile).count()
    if profile_count == 0:
        example_path = REPO_ROOT / "profiles" / "examples" / "storyrush-studio.json"
        if example_path.exists():
            data = json.loads(example_path.read_text(encoding="utf-8"))
            db.add(
                CreatorProfile(
                    channel_name=data.get("name", "StoryRush Studio"),
                    niche=data.get("niche", "Fast-paced Science & History Explainers"),
                    default_language=data.get("default_language", "en"),
                    preferred_tone=data.get("preferred_tone", "Energetic, curious, concise"),
                    caption_style=data.get("caption_style", "bold-centered-highlight"),
                    brand_colors=data.get(
                        "brand_colors",
                        {"primary": "#F97316", "secondary": "#18181B", "text": "#FAFAFA"},
                    ),
                    preferred_aspect_ratio=data.get("preferred_aspect_ratio", "9:16"),
                    output_folder=data.get("output_folder", "./storage/exports/storyrush-studio"),
                    default_tts_provider="edge_tts",
                    podcast_speaker_presets=[
                        {"speaker_name": "Host", "language": "en", "rate": 1.0, "pitch": 0},
                        {"speaker_name": "Co-Host", "language": "en", "rate": 1.05, "pitch": 2},
                    ],
                    is_example=True,
                )
            )
        else:
            db.add(
                CreatorProfile(
                    channel_name="StoryRush Studio",
                    niche="Fast-paced Science & History Explainers",
                    default_language="en",
                    preferred_tone="Energetic, curious, concise",
                    caption_style="bold-centered-highlight",
                    brand_colors={"primary": "#F97316", "secondary": "#18181B", "text": "#FAFAFA"},
                    preferred_aspect_ratio="9:16",
                    output_folder="./storage/exports/storyrush-studio",
                    is_example=True,
                )
            )

    db.commit()


def _ensure_sqlite_columns() -> None:
    """Safely add new columns to existing SQLite tables without losing data."""
    if not settings.reelforge_database_url.startswith("sqlite"):
        return
    with engine.begin() as conn:
        cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(ai_provider_configs)")).fetchall()
        }
        if cols:
            if "fallback_model" not in cols:
                conn.execute(
                    text("ALTER TABLE ai_provider_configs ADD COLUMN fallback_model VARCHAR(120) NOT NULL DEFAULT ''")
                )
            if "allow_fallback" not in cols:
                conn.execute(
                    text("ALTER TABLE ai_provider_configs ADD COLUMN allow_fallback BOOLEAN NOT NULL DEFAULT 0")
                )

        cp_cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(creator_profiles)")).fetchall()
        }
        if cp_cols:
            if "default_tts_provider" not in cp_cols:
                conn.execute(text("ALTER TABLE creator_profiles ADD COLUMN default_tts_provider VARCHAR(64) NOT NULL DEFAULT 'edge_tts'"))
            if "default_narrator_voice" not in cp_cols:
                conn.execute(text("ALTER TABLE creator_profiles ADD COLUMN default_narrator_voice VARCHAR(160) NOT NULL DEFAULT ''"))
            if "default_speech_rate" not in cp_cols:
                conn.execute(text("ALTER TABLE creator_profiles ADD COLUMN default_speech_rate FLOAT NOT NULL DEFAULT 1.0"))
            if "default_pitch" not in cp_cols:
                conn.execute(text("ALTER TABLE creator_profiles ADD COLUMN default_pitch INTEGER NOT NULL DEFAULT 0"))
            if "default_pause_seconds" not in cp_cols:
                conn.execute(text("ALTER TABLE creator_profiles ADD COLUMN default_pause_seconds FLOAT NOT NULL DEFAULT 0.35"))
            if "podcast_speaker_presets" not in cp_cols:
                conn.execute(text("ALTER TABLE creator_profiles ADD COLUMN podcast_speaker_presets JSON NOT NULL DEFAULT '[]'"))
            if "audio_export_format" not in cp_cols:
                conn.execute(text("ALTER TABLE creator_profiles ADD COLUMN audio_export_format VARCHAR(16) NOT NULL DEFAULT 'mp3'"))


def _recover_interrupted_jobs(db: Session) -> None:
    """Reset any jobs left in 'processing' after an unexpected restart."""
    stale = (
        db.query(AudioGenerationJob)
        .filter(AudioGenerationJob.status.in_(["queued", "processing"]))
        .all()
    )
    for job in stale:
        job.status = "failed"
        job.error_message = "Interrupted by application restart; click Retry to resume."
    if stale:
        db.commit()


def init_db() -> None:
    """Create database tables and seed initial configuration."""
    resolved_url = resolve_database_url(settings.reelforge_database_url)
    db_file = _sqlite_file_from_url(resolved_url)
    if db_file is not None and settings.reelforge_require_existing_db and not db_file.exists():
        raise RuntimeError(
            f"Configured SQLite database does not exist at {db_file}. "
            "Refusing to create an empty database while REELFORGE_REQUIRE_EXISTING_DB=true."
        )
    logger.info(
        "Database initialized: path=%s | storage_dir=%s",
        str(db_file) if db_file else "non-file-sqlite",
        settings.reelforge_storage_dir,
    )
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_columns()
    with SessionLocal() as db:
        seed_initial_data(db)
        _recover_interrupted_jobs(db)
