"""Pydantic v2 schemas for Phase 2 Trend Discovery & Research API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


ResearchPlatformType = Literal["youtube", "instagram", "tiktok", "all"]
TimeRangeType = Literal["24h", "7d", "30d", "90d"]


class ProviderStatusSchema(BaseModel):
    id: str
    name: str
    available: bool
    requires_api_key: bool
    configured: bool
    reason: str
    limitations: str = ""


class ResearchSearchRequest(BaseModel):
    keyword: str = Field(default="", max_length=200)
    niche: str = Field(default="", max_length=160)
    platform: ResearchPlatformType = "all"
    region: str = Field(default="US", min_length=2, max_length=10)
    language: str = Field(default="en", min_length=2, max_length=16)
    time_range: TimeRangeType = "7d"
    profile_id: int | None = None
    limit: int = Field(default=12, ge=1, le=25)
    use_cache: bool = True


class ScoreFactorSchema(BaseModel):
    name: str
    points: int
    max_points: int
    detail: str


class TrendItemSchema(BaseModel):
    trend_id: str
    topic_key: str
    title: str
    summary: str
    platform: str
    providers: list[str]
    sources: list[dict[str, str]]
    published_at: datetime | None = None
    observed_at: datetime
    keywords: list[str]
    observed_metrics: dict[str, Any] = Field(default_factory=dict)
    unavailable_metrics: list[str] = Field(default_factory=list)
    calculated_metrics: dict[str, Any] = Field(default_factory=dict)
    why_interesting: str
    data_confidence: str
    trend_score: int | None = None
    score_status: str
    score_factors: list[ScoreFactorSchema] = Field(default_factory=list)


class ResearchSearchResponse(BaseModel):
    trends: list[TrendItemSchema]
    total: int
    providers_used: list[str]
    warnings: list[str]
    cached: bool = False


class SaveIdeaRequest(BaseModel):
    trend_id: str = Field(..., min_length=1, max_length=32)
    title: str = Field(..., min_length=1, max_length=300)
    summary: str = Field(default="", max_length=2000)
    platform: str = Field(default="all", max_length=32)
    niche: str = Field(default="", max_length=160)
    keywords: list[str] = Field(default_factory=list)
    sources: list[dict[str, str]] = Field(default_factory=list)
    observed_metrics: dict[str, Any] = Field(default_factory=dict)
    trend_score: int | None = None
    score_status: str = Field(default="Not enough data", max_length=48)
    score_factors: list[dict[str, Any]] = Field(default_factory=list)
    why_interesting: str = Field(default="", max_length=1000)
    data_confidence: str = Field(default="low", max_length=16)
    notes: str = Field(default="", max_length=2000)
    profile_id: int | None = None
    project_id: int | None = None


class SavedIdeaResponse(BaseModel):
    id: int
    trend_id: str
    title: str
    summary: str
    platform: str
    niche: str
    keywords: list[str]
    sources: list[dict[str, str]]
    observed_metrics: dict[str, Any]
    trend_score: int | None
    score_status: str
    score_factors: list[dict[str, Any]]
    why_interesting: str
    data_confidence: str
    notes: str
    profile_id: int | None
    project_id: int | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OpportunityRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    niche: str = Field(default="", max_length=160)
    keywords: list[str] = Field(default_factory=list)


class ContentAngleSchema(BaseModel):
    angle_type: str
    headline: str
    hook_idea: str
    notes: str


class OpportunityResponse(BaseModel):
    topic: str
    generation_mode: str
    angles: list[ContentAngleSchema]


ResearchModeType = Literal["quick", "standard", "deep"]


class AutoResearchRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    mode: ResearchModeType = "standard"
    niche: str = Field(default="", max_length=160)
    use_cache: bool = True


class AutoResearchSourceSchema(BaseModel):
    title: str
    url: str
    author_or_org: str = ""
    published_at: str | None = None
    excerpt: str = ""
    source_type: str = "secondary"
    provider: str = ""
    retrieved_at: str = ""
    quality_note: str = ""


class AutoResearchResponse(BaseModel):
    topic: str
    mode: ResearchModeType
    target_range: str
    queries_generated: list[str]
    research_questions: list[str]
    sources: list[AutoResearchSourceSchema]
    conflicts: list[dict[str, str]]
    knowledge_gaps: list[str]
    providers_used: list[str]
    warnings: list[str]
    cached: bool = False
