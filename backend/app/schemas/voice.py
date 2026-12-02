"""Pydantic v2 schemas for Phase 4 Voiceover Studio & Audio Engine."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


AudioFormatType = Literal["mp3", "wav"]


class TTSCapabilitiesSchema(BaseModel):
    supports_rate: bool
    supports_pitch: bool
    supports_volume: bool
    supports_preview: bool
    supported_formats: list[str]
    supports_word_timings: bool


class TTSProviderStatusSchema(BaseModel):
    id: str
    name: str
    mode: str
    available: bool
    configured: bool
    requires_api_key: bool
    has_api_key: bool
    reason: str
    limitations: str
    capabilities: TTSCapabilitiesSchema


class VoiceInfoSchema(BaseModel):
    id: str
    name: str
    language: str
    gender: str = "unknown"
    provider: str = ""
    model_version: str = ""
    licence: str = ""
    notes: str = ""


class VoicePreviewRequest(BaseModel):
    provider: str = Field(..., min_length=1, max_length=64)
    voice_id: str = Field(..., min_length=1, max_length=160)
    text: str = Field(
        default="Hello! This is a voice preview from ReelForge AI.",
        min_length=1,
        max_length=400,
    )
    rate: float = Field(default=1.0, ge=0.5, le=2.0)
    pitch: int = Field(default=0, ge=-20, le=20)
    volume: float = Field(default=1.0, ge=0.2, le=2.0)


class ElevenLabsKeyRequest(BaseModel):
    api_key: str = Field(..., min_length=1, max_length=500)


class VoiceProfileCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    provider: str = Field(default="edge_tts", max_length=64)
    voice_id: str = Field(default="", max_length=160)
    language: str = Field(default="en", max_length=32)
    rate: float = Field(default=1.0, ge=0.5, le=2.0)
    pitch: int = Field(default=0, ge=-20, le=20)
    volume: float = Field(default=1.0, ge=0.2, le=2.0)
    pause_seconds: float = Field(default=0.35, ge=0.0, le=5.0)
    output_format: AudioFormatType = "mp3"
    profile_id: int | None = None


class VoiceProfileResponse(VoiceProfileCreate):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProjectSpeakerInput(BaseModel):
    speaker_name: str = Field(..., min_length=1, max_length=80)
    provider: str = Field(default="edge_tts", max_length=64)
    voice_id: str = Field(default="", max_length=160)
    language: str = Field(default="en", max_length=32)
    rate: float = Field(default=1.0, ge=0.5, le=2.0)
    pitch: int = Field(default=0, ge=-20, le=20)
    volume: float = Field(default=1.0, ge=0.2, le=2.0)
    pause_seconds: float = Field(default=0.35, ge=0.0, le=5.0)


class ProjectSpeakerResponse(ProjectSpeakerInput):
    id: int
    project_id: int
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AudioAssetSchema(BaseModel):
    id: int
    relative_path: str
    output_format: str
    provider: str
    voice_id: str
    duration_seconds: float
    waveform_peaks: list[float] = Field(default_factory=list)
    word_timings: list[dict[str, Any]] = Field(default_factory=list)
    is_imported: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VoiceoverSceneResponse(BaseModel):
    id: int
    project_id: int
    script_id: int | None
    script_version: int | None
    scene_number: int
    speaker_name: str
    narration_text: str
    tts_input: str = ""
    needs_cleanup: bool = False
    estimated_duration_seconds: float
    actual_duration_seconds: float | None
    pause_seconds: float
    status: str
    is_outdated: bool
    error_message: str
    audio_asset: AudioAssetSchema | None = None

    model_config = ConfigDict(from_attributes=True)


class VoiceoverSceneUpdateRequest(BaseModel):
    narration_text: str | None = None
    speaker_name: str | None = Field(default=None, max_length=80)
    pause_seconds: float | None = Field(default=None, ge=0.0, le=5.0)
    scene_number: int | None = Field(default=None, ge=1, le=200)


class ImportScriptToVoiceoverRequest(BaseModel):
    script_id: int


class GenerateVoiceoverRequest(BaseModel):
    scene_ids: list[int] = Field(default_factory=list)
    output_format: AudioFormatType = "mp3"
    use_cache: bool = True


class MergeVoiceoverRequest(BaseModel):
    output_format: AudioFormatType = "mp3"
    normalize_loudness: bool = True
    trim_silence: bool = False
    volume: float = Field(default=1.0, ge=0.2, le=2.0)
    fade_in: float = Field(default=0.0, ge=0.0, le=5.0)
    fade_out: float = Field(default=0.0, ge=0.0, le=5.0)


class AudioJobResponse(BaseModel):
    id: int
    project_id: int
    scene_ids: list[int]
    completed_count: int
    total_count: int
    status: str
    error_message: str
    cancel_requested: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProjectVoiceoverStateResponse(BaseModel):
    project_id: int
    scenes: list[VoiceoverSceneResponse]
    speakers: list[ProjectSpeakerResponse]
    jobs: list[AudioJobResponse]
    timeline: dict[str, Any]
    merged_audio_path: str
    merged_waveform_peaks: list[float]
    total_duration_seconds: float
