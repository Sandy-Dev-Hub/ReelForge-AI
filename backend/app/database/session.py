"""SQLite database engine, session management, and initial seed data."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import REPO_ROOT, settings
from app.models.entities import AppSettings, Base, CreatorProfile


def _ensure_sqlite_dir(database_url: str) -> None:
    if database_url.startswith("sqlite:///"):
        raw_path = database_url.removeprefix("sqlite:///")
        if raw_path and raw_path != ":memory:":
            Path(raw_path).parent.mkdir(parents=True, exist_ok=True)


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


def init_db() -> None:
    """Create database tables and seed initial configuration."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)
