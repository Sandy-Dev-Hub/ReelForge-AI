"""Base interfaces and data contracts for ReelForge AI TTS providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class TTSProviderError(Exception):
    """Base error for TTS provider failures."""

    def __init__(self, provider: str, message: str, status_code: int | None = None) -> None:
        self.provider = provider
        self.status_code = status_code
        super().__init__(f"[{provider}] {message}")


class TTSAuthError(TTSProviderError):
    """Raised when a TTS provider rejects credentials."""


class TTSRateLimitError(TTSProviderError):
    """Raised when a TTS provider quota or rate limit is reached."""


@dataclass(slots=True)
class VoiceInfo:
    id: str
    name: str
    language: str
    gender: str = "unknown"
    provider: str = ""
    model_version: str = ""
    licence: str = ""
    notes: str = ""


@dataclass(slots=True)
class TTSCapabilities:
    supports_rate: bool = True
    supports_pitch: bool = False
    supports_volume: bool = True
    supports_preview: bool = True
    supported_formats: list[str] = field(default_factory=lambda: ["mp3", "wav"])
    supports_word_timings: bool = False


@dataclass(slots=True)
class TTSProviderStatus:
    id: str
    name: str
    mode: str  # online_unofficial | offline_local | paid_api | manual
    available: bool
    configured: bool
    requires_api_key: bool
    has_api_key: bool
    reason: str
    limitations: str
    capabilities: TTSCapabilities = field(default_factory=TTSCapabilities)


@dataclass(slots=True)
class TTSGenerationRequest:
    text: str
    voice_id: str
    output_path: Path
    output_format: str = "mp3"
    rate: float = 1.0  # 0.5 to 2.0
    pitch: int = 0     # -20 to +20 Hz / semitone-like offset
    volume: float = 1.0  # 0.2 to 2.0


@dataclass(slots=True)
class TTSGenerationResult:
    audio_path: Path
    output_format: str
    voice_id: str
    provider_id: str
    model_version: str = ""
    word_timings: list[dict[str, Any]] = field(default_factory=list)


class TTSProvider(ABC):
    """Abstract base class for all ReelForge AI TTS providers."""

    provider_id: str = "base"
    display_name: str = "Base TTS"
    requires_api_key: bool = False

    @abstractmethod
    def get_status(self) -> TTSProviderStatus:
        """Return availability, capabilities, and licensing/quota notes."""

    @abstractmethod
    async def list_voices(self, language: str | None = None) -> list[VoiceInfo]:
        """List available voices, optionally filtered by language prefix."""

    @abstractmethod
    async def synthesize(self, req: TTSGenerationRequest) -> TTSGenerationResult:
        """Generate speech audio to `req.output_path`."""
