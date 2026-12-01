"""Pydantic v2 request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


PlatformType = Literal["youtube_shorts", "instagram_reels", "tiktok"]
AspectRatioType = Literal["9:16", "16:9", "1:1"]
ProjectStatusType = Literal["draft", "in_progress", "review", "approved", "exported"]
PreviewResolutionType = Literal["360p", "480p", "720p"]


class BrandColors(BaseModel):
    primary: str = Field(default="#F97316", max_length=32)
    secondary: str = Field(default="#18181B", max_length=32)
    text: str = Field(default="#FAFAFA", max_length=32)


class CreatorProfileBase(BaseModel):
    channel_name: str = Field(..., min_length=1, max_length=120)
    niche: str = Field(default="", max_length=160)
    default_language: str = Field(default="en", min_length=2, max_length=32)
    preferred_tone: str = Field(default="Informative", max_length=120)
    caption_style: str = Field(default="bold-centered", max_length=80)
    brand_colors: BrandColors = Field(default_factory=BrandColors)
    preferred_aspect_ratio: AspectRatioType = "9:16"
    output_folder: str = Field(default="./storage/exports", max_length=500)
    is_example: bool = False


class CreatorProfileCreate(CreatorProfileBase):
    pass


class CreatorProfileUpdate(BaseModel):
    channel_name: str | None = Field(default=None, min_length=1, max_length=120)
    niche: str | None = Field(default=None, max_length=160)
    default_language: str | None = Field(default=None, min_length=2, max_length=32)
    preferred_tone: str | None = Field(default=None, max_length=120)
    caption_style: str | None = Field(default=None, max_length=80)
    brand_colors: BrandColors | None = None
    preferred_aspect_ratio: AspectRatioType | None = None
    output_folder: str | None = Field(default=None, max_length=500)


class CreatorProfileResponse(CreatorProfileBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)
    platform: PlatformType = "youtube_shorts"
    niche: str = Field(default="", max_length=160)
    language: str = Field(default="en", min_length=2, max_length=32)
    target_duration: int = Field(default=60, ge=5, le=600)
    aspect_ratio: AspectRatioType = "9:16"
    status: ProjectStatusType = "draft"
    profile_id: int | None = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    platform: PlatformType | None = None
    niche: str | None = Field(default=None, max_length=160)
    language: str | None = Field(default=None, min_length=2, max_length=32)
    target_duration: int | None = Field(default=None, ge=5, le=600)
    aspect_ratio: AspectRatioType | None = None
    status: ProjectStatusType | None = None
    profile_id: int | None = None


class ProjectResponse(ProjectBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AppSettingsUpdate(BaseModel):
    storage_location: str | None = Field(default=None, min_length=1, max_length=500)
    temp_cleanup_enabled: bool | None = None
    preview_resolution: PreviewResolutionType | None = None
    sequential_media_processing: bool | None = None
    ffmpeg_path: str | None = Field(default=None, max_length=500)
    require_publish_approval: bool | None = None
    ai_provider: str | None = Field(default=None, max_length=64)
    tts_provider: str | None = Field(default=None, max_length=64)
    research_provider: str | None = Field(default=None, max_length=64)
    image_provider: str | None = Field(default=None, max_length=64)


class AppSettingsResponse(BaseModel):
    id: int
    storage_location: str
    temp_cleanup_enabled: bool
    preview_resolution: PreviewResolutionType
    sequential_media_processing: bool
    ffmpeg_path: str
    require_publish_approval: bool
    ai_provider: str
    tts_provider: str
    research_provider: str
    image_provider: str
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HealthResponse(BaseModel):
    status: str
    app_name: str
    app_version: str
    database_connected: bool
    ffmpeg_available: bool
    ffmpeg_version: str | None
    pillow_version: str
    project_count: int
    profile_count: int
