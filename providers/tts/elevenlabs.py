"""Optional ElevenLabs official REST API provider (premium, requires API key)."""

from __future__ import annotations

import httpx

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

ELEVENLABS_API_BASE = "https://api.elevenlabs.io/v1"


class ElevenLabsTTSProvider(TTSProvider):
    """Official ElevenLabs API adapter (optional paid/credit-based provider)."""

    provider_id = "elevenlabs"
    display_name = "ElevenLabs API (Optional Paid)"
    requires_api_key = True

    def __init__(
        self,
        api_key: str = "",
        timeout_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def get_status(self) -> TTSProviderStatus:
        configured = bool(self.api_key)
        return TTSProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            mode="paid_api",
            available=configured,
            configured=configured,
            requires_api_key=True,
            has_api_key=configured,
            reason=(
                "Configured with ELEVENLABS_API_KEY."
                if configured
                else "ELEVENLABS_API_KEY not configured (optional paid provider)."
            ),
            limitations=(
                "Usage limits, character credits, and commercial rights depend on your ElevenLabs plan."
            ),
            capabilities=TTSCapabilities(
                supports_rate=True,
                supports_pitch=False,
                supports_volume=False,
                supports_preview=True,
                supported_formats=["mp3"],
                supports_word_timings=False,
            ),
        )

    async def list_voices(self, language: str | None = None) -> list[VoiceInfo]:
        if not self.api_key:
            return []
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.get(
                    f"{ELEVENLABS_API_BASE}/voices",
                    headers={"xi-api-key": self.api_key},
                )
        except httpx.HTTPError as exc:
            raise TTSProviderError(self.provider_id, f"Network error listing voices: {exc}") from exc

        if resp.status_code in (401, 403):
            raise TTSAuthError(self.provider_id, "ElevenLabs authentication failed.", status_code=resp.status_code)
        if resp.status_code == 429:
            raise TTSRateLimitError(self.provider_id, "ElevenLabs quota/rate limit reached.", status_code=429)
        if resp.status_code >= 400:
            raise TTSProviderError(self.provider_id, f"ElevenLabs error ({resp.status_code}).", status_code=resp.status_code)

        voices = [
            VoiceInfo(
                id=str(v.get("voice_id") or ""),
                name=str(v.get("name") or ""),
                language=str((v.get("labels") or {}).get("language") or "en"),
                gender=str((v.get("labels") or {}).get("gender") or "unknown").lower(),
                provider=self.provider_id,
                licence="ElevenLabs account terms apply.",
            )
            for v in resp.json().get("voices", [])
            if v.get("voice_id")
        ]
        if not language:
            return voices
        low = language.strip().lower()
        return [v for v in voices if v.language.lower().startswith(low)]

    async def synthesize(self, req: TTSGenerationRequest) -> TTSGenerationResult:
        if not self.api_key:
            raise TTSAuthError(self.provider_id, "ElevenLabs API key is not configured.")
        if not req.text.strip():
            raise TTSProviderError(self.provider_id, "Narration text cannot be empty.")

        req.output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.post(
                    f"{ELEVENLABS_API_BASE}/text-to-speech/{req.voice_id}",
                    headers={
                        "xi-api-key": self.api_key,
                        "Accept": "audio/mpeg",
                    },
                    json={
                        "text": req.text,
                        "model_id": "eleven_multilingual_v2",
                        "voice_settings": {
                            "stability": 0.5,
                            "similarity_boost": 0.75,
                            "speed": max(0.7, min(1.2, req.rate)),
                        },
                    },
                )
        except httpx.HTTPError as exc:
            raise TTSProviderError(self.provider_id, f"Network error during synthesis: {exc}") from exc

        if resp.status_code in (401, 403):
            raise TTSAuthError(self.provider_id, "ElevenLabs authentication failed.", status_code=resp.status_code)
        if resp.status_code == 429:
            raise TTSRateLimitError(self.provider_id, "ElevenLabs character quota or rate limit exceeded.", status_code=429)
        if resp.status_code >= 400:
            raise TTSProviderError(self.provider_id, f"ElevenLabs synthesis error ({resp.status_code}).", status_code=resp.status_code)

        req.output_path.write_bytes(resp.content)
        return TTSGenerationResult(
            audio_path=req.output_path,
            output_format="mp3",
            voice_id=req.voice_id,
            provider_id=self.provider_id,
            model_version="eleven_multilingual_v2",
        )
