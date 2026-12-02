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
    default_tts_provider: Mapped[str] = mapped_column(String(64), default="edge_tts", nullable=False)
    default_narrator_voice: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    default_speech_rate: Mapped[float] = mapped_column(default=1.0, nullable=False)
    default_pitch: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    default_pause_seconds: Mapped[float] = mapped_column(default=0.35, nullable=False)
    podcast_speaker_presets: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    audio_export_format: Mapped[str] = mapped_column(String(16), default="mp3", nullable=False)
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


class ResearchCache(Base):
    """TTL-based SQLite cache for external research query payloads."""

    __tablename__ = "research_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    cache_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    query_summary: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)


class ResearchQueryLog(Base):
    """Lightweight history of trend discovery searches."""

    __tablename__ = "research_queries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    keyword: Mapped[str] = mapped_column(String(200), default="", index=True, nullable=False)
    niche: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    platform: Mapped[str] = mapped_column(String(32), default="all", nullable=False)
    region: Mapped[str] = mapped_column(String(16), default="US", nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    time_range: Mapped[str] = mapped_column(String(16), default="7d", nullable=False)
    profile_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("creator_profiles.id", ondelete="SET NULL"), nullable=True
    )
    result_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    providers_used: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)


class TrendObservation(Base):
    """Observed trend snapshots stored for transparent historical growth tracking."""

    __tablename__ = "trend_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    trend_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    topic_key: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    platform: Mapped[str] = mapped_column(String(32), default="all", nullable=False)
    providers: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    sources: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    keywords: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    observed_metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    unavailable_metrics: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    calculated_metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    trend_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_status: Mapped[str] = mapped_column(String(48), default="Not enough data", nullable=False)
    score_factors: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    why_interesting: Mapped[str] = mapped_column(Text, default="", nullable=False)
    data_confidence: Mapped[str] = mapped_column(String(16), default="low", nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)


class SavedIdea(Base):
    """Creator-saved topic ideas linked to optional creator profile and project."""

    __tablename__ = "saved_ideas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    trend_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    platform: Mapped[str] = mapped_column(String(32), default="all", nullable=False)
    niche: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    keywords: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    sources: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    observed_metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    trend_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_status: Mapped[str] = mapped_column(String(48), default="Not enough data", nullable=False)
    score_factors: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    why_interesting: Mapped[str] = mapped_column(Text, default="", nullable=False)
    data_confidence: Mapped[str] = mapped_column(String(16), default="low", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    profile_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("creator_profiles.id", ondelete="SET NULL"), nullable=True
    )
    project_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)


# ---------------------------------------------------------------------------
# Phase 3: AI Provider Config, Scripts, Versions, Scenes & Fact-Checking
# ---------------------------------------------------------------------------


class AIProviderConfiguration(Base):
    """Non-secret AI provider configuration (keys are stored in OS keyring/secrets)."""

    __tablename__ = "ai_provider_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    provider_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    selected_model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    fallback_model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    allow_fallback: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    base_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    tier: Mapped[str] = mapped_column(String(32), default="free_tier", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class TopicAnalysis(Base):
    """Stored topic analysis separating sourced facts from AI interpretation."""

    __tablename__ = "topic_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    topic: Mapped[str] = mapped_column(String(300), index=True, nullable=False)
    niche: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    subtopics: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    entities_and_dates: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    key_factual_questions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    storytelling_angles: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    sourced_facts: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    ai_interpretations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    knowledge_gaps: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    sources_used: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)


class Script(Base):
    """Generated and editable video script with version history and fact-checks."""

    __tablename__ = "scripts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    topic: Mapped[str] = mapped_column(String(300), index=True, nullable=False)
    video_format: Mapped[str] = mapped_column(String(32), default="short_form", nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    target_duration_seconds: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    tone: Mapped[str] = mapped_column(String(120), default="Conversational", nullable=False)
    audience: Mapped[str] = mapped_column(String(160), default="General audience", nullable=False)
    storytelling_style: Mapped[str] = mapped_column(String(80), default="Documentary", nullable=False)
    structure_sections: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    detail_level: Mapped[str] = mapped_column(String(32), default="balanced", nullable=False)
    wpm_rate: Mapped[int] = mapped_column(Integer, default=145, nullable=False)

    current_content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    narration_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    actual_duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    selected_sources: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    hooks: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    ai_provider_used: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    ai_model_used: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    ai_usage_info: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    profile_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("creator_profiles.id", ondelete="SET NULL"), nullable=True
    )
    project_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    saved_idea_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("saved_ideas.id", ondelete="SET NULL"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    versions: Mapped[list["ScriptVersion"]] = relationship(
        "ScriptVersion", back_populates="script", cascade="all, delete-orphan"
    )
    scenes: Mapped[list["ScriptScene"]] = relationship(
        "ScriptScene", back_populates="script", cascade="all, delete-orphan"
    )
    claims: Mapped[list["ScriptClaim"]] = relationship(
        "ScriptClaim", back_populates="script", cascade="all, delete-orphan"
    )


class ScriptVersion(Base):
    """Immutable revision snapshot for a Script."""

    __tablename__ = "script_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    script_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("scripts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    narration_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    change_note: Mapped[str] = mapped_column(String(240), default="Saved revision", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    script: Mapped[Script] = relationship("Script", back_populates="versions")


class ScriptScene(Base):
    """Scene-by-scene storyboard item generated from a Script."""

    __tablename__ = "script_scenes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    script_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("scripts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    scene_number: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_start_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_duration_seconds: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    narration: Mapped[str] = mapped_column(Text, default="", nullable=False)
    visual_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    suggested_footage: Mapped[str] = mapped_column(Text, default="", nullable=False)
    camera_movement: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    transition: Mapped[str] = mapped_column(String(80), default="Cut", nullable=False)
    on_screen_text: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    subtitle_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sfx_suggestion: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    music_mood: Mapped[str] = mapped_column(String(160), default="", nullable=False)

    script: Mapped[Script] = relationship("Script", back_populates="scenes")


class ScriptClaim(Base):
    """Extracted factual claim from a Script with verification status."""

    __tablename__ = "script_claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    script_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("scripts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="Unverified", nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), default="low", nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    suggested_correction: Mapped[str] = mapped_column(Text, default="", nullable=False)
    user_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    script: Mapped[Script] = relationship("Script", back_populates="claims")
    evidences: Mapped[list["ClaimEvidence"]] = relationship(
        "ClaimEvidence", back_populates="claim", cascade="all, delete-orphan"
    )


class ClaimEvidence(Base):
    """Source evidence linked to a ScriptClaim."""

    __tablename__ = "claim_evidences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    claim_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("script_claims.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_name: Mapped[str] = mapped_column(String(240), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="secondary", nullable=False)
    source_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_outdated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    weak_source_note: Mapped[str] = mapped_column(String(240), default="", nullable=False)

    claim: Mapped[ScriptClaim] = relationship("ScriptClaim", back_populates="evidences")


# ---------------------------------------------------------------------------
# Phase 4: Voiceover Studio, Speakers, Audio Assets, Jobs & Timeline
# ---------------------------------------------------------------------------


class VoiceProfile(Base):
    """Reusable voice preset for creators or speakers."""

    __tablename__ = "voice_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), default="edge_tts", nullable=False)
    voice_id: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    rate: Mapped[float] = mapped_column(default=1.0, nullable=False)
    pitch: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    volume: Mapped[float] = mapped_column(default=1.0, nullable=False)
    pause_seconds: Mapped[float] = mapped_column(default=0.35, nullable=False)
    output_format: Mapped[str] = mapped_column(String(16), default="mp3", nullable=False)
    profile_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("creator_profiles.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class ProjectSpeaker(Base):
    """Speaker-to-voice assignment for single or multi-speaker projects."""

    __tablename__ = "project_speakers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    speaker_name: Mapped[str] = mapped_column(String(80), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), default="edge_tts", nullable=False)
    voice_id: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    rate: Mapped[float] = mapped_column(default=1.0, nullable=False)
    pitch: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    volume: Mapped[float] = mapped_column(default=1.0, nullable=False)
    pause_seconds: Mapped[float] = mapped_column(default=0.35, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class AudioAsset(Base):
    """Metadata and relative storage path for generated or imported audio files."""

    __tablename__ = "audio_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    cache_key: Mapped[str] = mapped_column(String(64), index=True, default="", nullable=False)
    relative_path: Mapped[str] = mapped_column(String(500), nullable=False)
    output_format: Mapped[str] = mapped_column(String(16), default="mp3", nullable=False)
    provider: Mapped[str] = mapped_column(String(64), default="edge_tts", nullable=False)
    voice_id: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    duration_seconds: Mapped[float] = mapped_column(default=0.0, nullable=False)
    waveform_peaks: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    word_timings: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_imported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class VoiceoverScene(Base):
    """Per-scene narration text, speaker assignment, and audio status."""

    __tablename__ = "voiceover_scenes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    script_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("scripts.id", ondelete="SET NULL"), index=True, nullable=True
    )
    script_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scene_number: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker_name: Mapped[str] = mapped_column(String(80), default="Narrator", nullable=False)
    narration_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    estimated_duration_seconds: Mapped[float] = mapped_column(default=0.0, nullable=False)
    actual_duration_seconds: Mapped[float | None] = mapped_column(nullable=True)
    pause_seconds: Mapped[float] = mapped_column(default=0.35, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    is_outdated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    audio_asset_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("audio_assets.id", ondelete="SET NULL"), nullable=True
    )
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class AudioGenerationJob(Base):
    """Lightweight persisted queue job for sequential voiceover generation."""

    __tablename__ = "audio_generation_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    scene_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    completed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class AudioTimeline(Base):
    """Persisted timeline metadata and merged audio reference for a project."""

    __tablename__ = "audio_timelines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    total_duration_seconds: Mapped[float] = mapped_column(default=0.0, nullable=False)
    merged_audio_path: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    merged_waveform_peaks: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    timeline_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


# ---------------------------------------------------------------------------
# Phase 5.1: Automatic Storyboard Studio
# ---------------------------------------------------------------------------


class Storyboard(Base):
    """Project-level visual storyboard synced to script and voiceover timings."""

    __tablename__ = "storyboards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    script_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("scripts.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(240), default="Project Storyboard", nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    has_provisional_timings: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    total_duration_seconds: Mapped[float] = mapped_column(default=0.0, nullable=False)
    generation_mode: Mapped[str] = mapped_column(String(32), default="rule_based", nullable=False)
    ai_provider_used: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    ai_model_used: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    shots: Mapped[list["StoryboardShot"]] = relationship(
        "StoryboardShot",
        back_populates="storyboard",
        cascade="all, delete-orphan",
        order_by="StoryboardShot.shot_order",
    )


class StoryboardShot(Base):
    """Individual visual shot within a Storyboard (supports multiple shots per scene)."""

    __tablename__ = "storyboard_shots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    storyboard_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("storyboards.id", ondelete="CASCADE"), index=True, nullable=False
    )
    scene_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    shot_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    scene_title: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    narration_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    speaker_name: Mapped[str] = mapped_column(String(80), default="Narrator", nullable=False)
    start_seconds: Mapped[float] = mapped_column(default=0.0, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(default=5.0, nullable=False)
    is_provisional_timing: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    visual_type: Mapped[str] = mapped_column(String(64), default="stock_image", nullable=False)
    visual_authenticity: Mapped[str] = mapped_column(String(48), default="licensed_stock", nullable=False)
    visual_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    image_prompt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    video_prompt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    stock_query: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    camera_movement: Mapped[str] = mapped_column(String(120), default="Static framing", nullable=False)
    transition: Mapped[str] = mapped_column(String(80), default="Cut", nullable=False)
    text_overlay: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    source_references: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    music_suggestion: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    sfx_suggestion: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    asset_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    template_id: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    storyboard: Mapped[Storyboard] = relationship("Storyboard", back_populates="shots")
