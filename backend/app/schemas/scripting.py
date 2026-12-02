"""Pydantic v2 schemas for Phase 3 AI Providers, Topic Analysis, Scripts, Storyboard, and Fact-Checking."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


VideoFormatType = Literal["short_form", "long_form", "custom"]
AspectRatioType = Literal["9:16", "16:9", "1:1"]
DetailLevelType = Literal["concise", "balanced", "detailed"]


class AIProviderView(BaseModel):
    id: str
    name: str
    tier: str
    available: bool
    configured: bool
    is_active: bool
    requires_api_key: bool
    has_api_key: bool
    default_model: str
    selected_model: str
    fallback_model: str = ""
    allow_fallback: bool = False
    available_models: list[str]
    base_url: str
    reason: str
    limitations: str
    storage_mode: str
    storage_note: str


class AIProviderUpdateRequest(BaseModel):
    is_active: bool = True
    enabled: bool = True
    selected_model: str = Field(default="", max_length=120)
    fallback_model: str = Field(default="", max_length=120)
    allow_fallback: bool = False
    base_url: str = Field(default="", max_length=500)
    api_key: str | None = Field(default=None, max_length=500)


class AIProviderTestRequest(BaseModel):
    provider_id: str = Field(..., min_length=1, max_length=64)


class TopicAnalyzeRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    niche: str = Field(default="", max_length=160)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    auto_research: bool = True
    research_mode: Literal["quick", "standard", "deep"] = "quick"


class TopicAnalyzeResponse(BaseModel):
    id: int | None = None
    topic: str
    main_subject: str
    subtopics: list[str]
    entities_and_dates: list[str]
    key_factual_questions: list[str]
    storytelling_angles: list[str]
    sourced_facts: list[dict[str, str]]
    ai_interpretations: list[str]
    knowledge_gaps: list[str]
    sources_used: list[dict[str, Any]]


class ScriptGenerateRequest(BaseModel):
    title: str = Field(default="", max_length=240)
    topic: str = Field(..., min_length=1, max_length=300)
    video_format: VideoFormatType = "short_form"
    aspect_ratio: AspectRatioType | None = None
    target_duration_seconds: int = Field(default=45, ge=15, le=3600)
    language: str = Field(default="en", min_length=2, max_length=32)
    tone: str = Field(default="Conversational and informative", max_length=120)
    audience: str = Field(default="Curious general audience", max_length=160)
    storytelling_style: str = Field(default="Documentary", max_length=80)
    structure_sections: list[str] = Field(default_factory=list)
    num_scenes: int = Field(default=5, ge=2, le=60)
    detail_level: DetailLevelType = "balanced"
    wpm_rate: int | None = Field(default=None, ge=100, le=180)
    profile_id: int | None = None
    project_id: int | None = None
    saved_idea_id: int | None = None
    selected_sources: list[dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_duration_for_format(self) -> "ScriptGenerateRequest":
        if self.video_format == "short_form" and not (15 <= self.target_duration_seconds <= 180):
            raise ValueError("Short-form target duration must be between 15 and 180 seconds.")
        if self.video_format == "long_form" and not (60 <= self.target_duration_seconds <= 3600):
            raise ValueError("Long-form target duration must be between 60 and 3600 seconds.")
        return self


class ScriptUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    current_content: str | None = None
    tone: str | None = Field(default=None, max_length=120)
    target_duration_seconds: int | None = Field(default=None, ge=15, le=3600)
    actual_duration_seconds: int | None = Field(default=None, ge=1, le=3600)
    wpm_rate: int | None = Field(default=None, ge=100, le=180)
    selected_sources: list[dict[str, Any]] | None = None
    change_note: str = Field(default="Edited draft", max_length=240)
    save_version: bool = True


class ScriptSceneSchema(BaseModel):
    id: int | None = None
    scene_number: int
    estimated_start_seconds: int
    estimated_duration_seconds: int
    narration: str
    visual_description: str
    suggested_footage: str
    camera_movement: str
    transition: str
    on_screen_text: str
    subtitle_text: str
    sfx_suggestion: str
    music_mood: str

    model_config = ConfigDict(from_attributes=True)


class ClaimEvidenceSchema(BaseModel):
    id: int | None = None
    source_name: str
    source_url: str
    source_type: str
    source_excerpt: str
    is_outdated: bool
    weak_source_note: str

    model_config = ConfigDict(from_attributes=True)


class ScriptClaimSchema(BaseModel):
    id: int | None = None
    claim_text: str
    status: str
    confidence: str
    explanation: str
    suggested_correction: str
    user_reviewed: bool = False
    approved: bool = False
    evidences: list[ClaimEvidenceSchema] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ClaimReviewUpdateRequest(BaseModel):
    user_reviewed: bool = True
    approved: bool = False


class ScriptVersionSchema(BaseModel):
    id: int
    version_number: int
    content: str
    narration_text: str
    word_count: int
    estimated_duration_seconds: int
    change_note: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ScriptResponse(BaseModel):
    id: int
    title: str
    topic: str
    video_format: str
    aspect_ratio: str
    target_duration_seconds: int
    language: str
    tone: str
    audience: str
    storytelling_style: str
    structure_sections: list[str]
    detail_level: str
    wpm_rate: int
    current_content: str
    narration_text: str
    word_count: int
    estimated_duration_seconds: int
    actual_duration_seconds: int | None
    selected_sources: list[dict[str, Any]]
    hooks: list[dict[str, str]]
    ai_provider_used: str
    ai_model_used: str
    ai_usage_info: dict[str, Any]
    current_version: int
    profile_id: int | None
    project_id: int | None
    saved_idea_id: int | None
    created_at: datetime
    updated_at: datetime
    scenes: list[ScriptSceneSchema] = Field(default_factory=list)
    claims: list[ScriptClaimSchema] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
