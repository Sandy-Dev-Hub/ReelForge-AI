"""SQLAlchemy models for ReelForge AI Phase 1."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Base class for all ORM models."""


class CreatorProfile(Base):
    """Configurable creator channel profile (brand, tone, defaults)."""

    __tablename__ = "creator_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    channel_name: Mapped[str] = mapped_column(String(120), nullable=False)
    niche: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    default_language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    preferred_tone: Mapped[str] = mapped_column(String(120), default="Informative", nullable=False)
    caption_style: Mapped[str] = mapped_column(String(80), default="bold-centered", nullable=False)
    brand_colors: Mapped[dict] = mapped_column(
        JSON,
        default=lambda: {"primary": "#F97316", "secondary": "#18181B", "text": "#FAFAFA"},
        nullable=False,
    )
    preferred_aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    output_folder: Mapped[str] = mapped_column(String(500), default="./storage/exports", nullable=False)
    is_example: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    projects: Mapped[list["Project"]] = relationship("Project", back_populates="profile")


class Project(Base):
    """Short-form video project entity."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    platform: Mapped[str] = mapped_column(String(32), default="youtube_shorts", nullable=False)
    niche: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    target_duration: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    profile_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("creator_profiles.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    profile: Mapped[CreatorProfile | None] = relationship("CreatorProfile", back_populates="projects")


class AppSettings(Base):
    """Singleton local application settings."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    storage_location: Mapped[str] = mapped_column(String(500), default="./storage", nullable=False)
    temp_cleanup_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    preview_resolution: Mapped[str] = mapped_column(String(16), default="480p", nullable=False)
    sequential_media_processing: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ffmpeg_path: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    require_publish_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(64), default="none", nullable=False)
    tts_provider: Mapped[str] = mapped_column(String(64), default="none", nullable=False)
    research_provider: Mapped[str] = mapped_column(String(64), default="none", nullable=False)
    image_provider: Mapped[str] = mapped_column(String(64), default="none", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
