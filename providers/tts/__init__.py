"""Text-to-speech provider adapters for ReelForge AI Phase 4."""

from providers.tts.base import (
    TTSAuthError,
    TTSCapabilities,
    TTSGenerationRequest,
    TTSGenerationResult,
    TTSProvider,
    TTSProviderError,
    TTSProviderStatus,
    TTSRateLimitError,
    VoiceInfo,
)
from providers.tts.edge_tts import EdgeTTSProvider
from providers.tts.elevenlabs import ElevenLabsTTSProvider
from providers.tts.piper import PiperTTSProvider

__all__ = [
    "EdgeTTSProvider",
    "ElevenLabsTTSProvider",
    "PiperTTSProvider",
    "TTSAuthError",
    "TTSCapabilities",
    "TTSGenerationRequest",
    "TTSGenerationResult",
    "TTSProvider",
    "TTSProviderError",
    "TTSProviderStatus",
    "TTSRateLimitError",
    "VoiceInfo",
]
