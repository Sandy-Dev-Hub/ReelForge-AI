"""Pydantic schemas for Phase 5.1 Storyboard Studio and hardware capabilities."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field

from engine.visuals.schemas import VISUAL_AUTHENTICITY_LEVELS, VISUAL_TYPES


class HardwareCapabilitiesResponse(BaseModel):
    os_name: str
    cpu_cores: int
    total_ram_mb: int
    available_ram_mb: int
    available_storage_gb: float
    gpu_available: bool
    gpu_name: str
    ffmpeg_available: bool
    ffprobe_available: bool
    hardware_encoders: list[str]
    recommended_preview_resolution: str
    recommended_max_threads: int
    sequential_processing_recommended: bool
    local_ai_video_supported: bool
    recommendations: list[str]


class StoryboardGenerateRequest(BaseModel):
    script_id: int | None = None
    use_ai: bool = True
    preserve_locked: bool = True
    shots_per_scene: int | None = Field(default=None, ge=1, le=6)
    scene_number: int | None = Field(default=None, ge=1)


class StoryboardShotCreateRequest(BaseModel):
    scene_number: int = Field(default=1, ge=1)
    scene_title: str = Field(default="Custom Shot", max_length=200)
    narration_text: str = ""
    speaker_name: str = Field(default="Narrator", max_length=80)
    duration_seconds: float = Field(default=4.0, ge=0.5, le=300.0)
    visual_type: str = "stock_image"
    visual_authenticity: str = "licensed_stock"
    visual_description: str = ""
    image_prompt: str = ""
    video_prompt: str = ""
    stock_query: str = ""
    camera_movement: str = "Static framing"
    transition: str = "Cut"
    text_overlay: str = ""
    source_references: list[dict[str, Any]] = Field(default_factory=list)
    music_suggestion: str = ""
    sfx_suggestion: str = ""
    is_locked: bool = False


class StoryboardShotUpdateRequest(BaseModel):
    scene_number: int | None = Field(default=None, ge=1)
    scene_title: str | None = Field(default=None, max_length=200)
    narration_text: str | None = None
    speaker_name: str | None = Field(default=None, max_length=80)
    duration_seconds: float | None = Field(default=None, ge=0.5, le=300.0)
    visual_type: str | None = None
    visual_authenticity: str | None = None
    visual_description: str | None = None
    image_prompt: str | None = None
    video_prompt: str | None = None
    stock_query: str | None = Field(default=None, max_length=240)
    camera_movement: str | None = Field(default=None, max_length=120)
    transition: str | None = Field(default=None, max_length=80)
    text_overlay: str | None = Field(default=None, max_length=240)
    source_references: list[dict[str, Any]] | None = None
    music_suggestion: str | None = Field(default=None, max_length=200)
    sfx_suggestion: str | None = Field(default=None, max_length=200)
    is_locked: bool | None = None
    asset_id: int | None = None
    template_id: str | None = Field(default=None, max_length=120)


class StoryboardReorderRequest(BaseModel):
    shot_ids: list[int] = Field(..., min_length=1)


class StoryboardShotResponse(BaseModel):
    id: int
    storyboard_id: int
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
    source_references: list[dict[str, Any]]
    music_suggestion: str
    sfx_suggestion: str
    is_locked: bool
    asset_id: int | None = None
    template_id: str
    updated_at: datetime

    model_config = {"from_attributes": True}


class StoryboardResponse(BaseModel):
    id: int
    project_id: int
    script_id: int | None
    title: str
    aspect_ratio: str
    has_provisional_timings: bool
    total_duration_seconds: float
    generation_mode: str
    ai_provider_used: str
    ai_model_used: str
    created_at: datetime
    updated_at: datetime
    shots: list[StoryboardShotResponse]
    available_visual_types: list[str] = Field(default_factory=lambda: list(VISUAL_TYPES))
    available_authenticity_levels: list[str] = Field(default_factory=lambda: list(VISUAL_AUTHENTICITY_LEVELS))

    model_config = {"from_attributes": True}
