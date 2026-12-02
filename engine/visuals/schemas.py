"""Versioned schemas for Storyboard Studio, Media Assets (Phase 5.2), and Animation Templates (Phase 5.3)."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

STORYBOARD_EXPORT_SCHEMA_VERSION = "reelforge.storyboard.v1"

VISUAL_TYPES: tuple[str, ...] = (
    "historical_photograph",
    "historical_document",
    "stock_image",
    "stock_video",
    "ai_generated_illustration",
    "ai_generated_video",
    "map",
    "timeline",
    "diagram",
    "infographic",
    "article_evidence",
    "animated_text",
    "podcast_character",
    "screen_recording",
    "procedural_animation",
    "user_uploaded_media",
)

VisualTypeLiteral = Literal[
    "historical_photograph",
    "historical_document",
    "stock_image",
    "stock_video",
    "ai_generated_illustration",
    "ai_generated_video",
    "map",
    "timeline",
    "diagram",
    "infographic",
    "article_evidence",
    "animated_text",
    "podcast_character",
    "screen_recording",
    "procedural_animation",
    "user_uploaded_media",
]

VISUAL_AUTHENTICITY_LEVELS: tuple[str, ...] = (
    "authentic_evidence",
    "licensed_stock",
    "illustrative_generated",
    "procedural_graphic",
    "user_provided",
)

VisualAuthenticityLiteral = Literal[
    "authentic_evidence",
    "licensed_stock",
    "illustrative_generated",
    "procedural_graphic",
    "user_provided",
]

CAMERA_MOVEMENTS: tuple[str, ...] = (
    "Static framing",
    "Slow push-in",
    "Slow pull-out",
    "Gentle pan left",
    "Gentle pan right",
    "Ken Burns subtle zoom",
    "Vertical tilt",
    "Dynamic punch-in",
)

TRANSITIONS: tuple[str, ...] = (
    "Cut",
    "Cross-dissolve",
    "Fade from black",
    "Slide left",
    "Whip pan",
    "Zoom match",
)


# ---------------------------------------------------------------------------
# Future Phase 5.2 Integration Boundary: Media Asset & Licence Schemas
# ---------------------------------------------------------------------------


class AssetLicenceSchema(BaseModel):
    """Attribution and licence metadata for any external or uploaded asset."""

    licence_name: str = "Unknown"
    licence_url: str = ""
    attribution_required: bool = True
    attribution_text: str = ""
    commercial_use_allowed: bool | None = None
    source_provider: str = "local_upload"
    source_url: str = ""
    creator_name: str = ""


class MediaAssetSchema(BaseModel):
    """Contract for Phase 5.2 Visual Asset Studio items."""

    id: int | None = None
    project_id: int
    media_type: Literal["image", "video", "audio", "lottie", "svg"]
    title: str
    relative_path: str
    mime_type: str = ""
    width: int | None = None
    height: int | None = None
    duration_seconds: float | None = None
    file_size_bytes: int = 0
    aspect_ratio: str = "9:16"
    is_ai_generated: bool = False
    is_user_approved: bool = False
    licence: AssetLicenceSchema = Field(default_factory=AssetLicenceSchema)
    tags: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Future Phase 5.3 Integration Boundary: Animation Template Manifest Schema
# ---------------------------------------------------------------------------


class TemplateParameterSchema(BaseModel):
    """Declarative parameter definition for safe, sandbox-free animation templates."""

    key: str
    label: str
    param_type: Literal["color", "text", "number", "select", "boolean"]
    default: Any
    options: list[str] = Field(default_factory=list)
    min_value: float | None = None
    max_value: float | None = None


class AnimationTemplateManifest(BaseModel):
    """Manifest contract for Phase 5.3 reusable animation packs."""

    template_id: str
    name: str
    category: Literal[
        "cinematic",
        "viral_shorts",
        "mystery_documentary",
        "educational",
        "podcast",
        "youtube_engagement",
        "lyrics_music",
    ]
    description: str = ""
    supported_aspect_ratios: list[str] = Field(default_factory=lambda: ["9:16", "16:9", "1:1"])
    min_duration_seconds: float = 1.0
    max_duration_seconds: float = 60.0
    rendering_engine: Literal["ffmpeg_procedural", "css_canvas", "lottie", "hyperframes_optional"] = "ffmpeg_procedural"
    editable_parameters: list[TemplateParameterSchema] = Field(default_factory=list)
    required_assets: list[str] = Field(default_factory=list)
    licence_name: str = "MIT"
    attribution: str = "ReelForge AI Original Template"


# ---------------------------------------------------------------------------
# Phase 5.1 Versioned Storyboard Export Format
# ---------------------------------------------------------------------------


class StoryboardExportShotV1(BaseModel):
    shot_id: int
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
    source_references: list[dict[str, Any]] = Field(default_factory=list)
    music_suggestion: str
    sfx_suggestion: str
    is_locked: bool
    asset_id: int | None = None
    template_id: str = ""


class StoryboardExportV1(BaseModel):
    schema_version: Literal["reelforge.storyboard.v1"] = STORYBOARD_EXPORT_SCHEMA_VERSION
    project_id: int
    project_name: str
    script_id: int | None = None
    title: str
    aspect_ratio: str
    total_duration_seconds: float
    has_provisional_timings: bool
    generation_mode: str
    ai_provider_used: str = ""
    ai_model_used: str = ""
    exported_at: str
    shots: list[StoryboardExportShotV1] = Field(default_factory=list)
