"""Edge TTS online provider (unofficial Microsoft Edge Read Aloud integration).

Important disclosures:
- Uses the maintained `edge-tts` Python library.
- Requires no paid API key, but is an UNOFFICIAL integration with an external service.
- Permanent availability, unlimited usage, and commercial-use rights are NOT guaranteed.
"""

from __future__ import annotations

from typing import Any

from providers.tts.base import (
    TTSCapabilities,
    TTSGenerationRequest,
    TTSGenerationResult,
    TTSProvider,
    TTSProviderError,
    TTSProviderStatus,
    VoiceInfo,
)


def _format_rate(rate: float) -> str:
    pct = round((max(0.5, min(2.0, rate)) - 1.0) * 100)
    return f"+{pct}%" if pct >= 0 else f"{pct}%"


def _format_pitch(pitch: int) -> str:
    clamped = max(-20, min(20, int(pitch)))
    return f"+{clamped}Hz" if clamped >= 0 else f"{clamped}Hz"


def _format_volume(volume: float) -> str:
    pct = round((max(0.2, min(2.0, volume)) - 1.0) * 100)
    return f"+{pct}%" if pct >= 0 else f"{pct}%"


class EdgeTTSProvider(TTSProvider):
    """Optional online Edge TTS provider."""

    provider_id = "edge_tts"
    display_name = "Edge TTS (Online, Unofficial)"
    requires_api_key = False

    def __init__(self) -> None:
        self._voices_cache: list[VoiceInfo] | None = None

    @staticmethod
    def _library_installed() -> bool:
        try:
            import edge_tts  # noqa: F401
            return True
        except ImportError:
            return False

    def get_status(self) -> TTSProviderStatus:
        installed = self._library_installed()
        return TTSProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            mode="online_unofficial",
            available=installed,
            configured=installed,
            requires_api_key=False,
            has_api_key=False,
            reason=(
                "Ready (edge-tts installed; requires internet connection)."
                if installed
                else "edge-tts Python package is not installed."
            ),
            limitations=(
                "Unofficial integration with an external service. No guarantee of permanent "
                "availability, unlimited usage, or commercial licensing."
            ),
            capabilities=TTSCapabilities(
                supports_rate=True,
                supports_pitch=True,
                supports_volume=True,
                supports_preview=True,
                supported_formats=["mp3"],
                supports_word_timings=True,
            ),
        )

    async def list_voices(self, language: str | None = None) -> list[VoiceInfo]:
        if not self._library_installed():
            return []
        try:
            import edge_tts

            if self._voices_cache is None:
                raw_voices = await edge_tts.list_voices()
                self._voices_cache = [
                    VoiceInfo(
                        id=str(v.get("ShortName") or v.get("Name") or ""),
                        name=str(v.get("FriendlyName") or v.get("ShortName") or ""),
                        language=str(v.get("Locale") or ""),
                        gender=str(v.get("Gender") or "unknown").lower(),
                        provider=self.provider_id,
                        licence="Microsoft Edge online service terms apply (non-guaranteed).",
                    )
                    for v in raw_voices
                    if v.get("ShortName")
                ]
        except Exception as exc:
            raise TTSProviderError(self.provider_id, f"Failed to list Edge TTS voices: {exc}") from exc

        if not language:
            return list(self._voices_cache)
        lang_low = language.strip().lower()
        return [v for v in self._voices_cache if v.language.lower().startswith(lang_low)]

    async def synthesize(self, req: TTSGenerationRequest) -> TTSGenerationResult:
        if not self._library_installed():
            raise TTSProviderError(self.provider_id, "edge-tts package is not installed.")
        if not req.text.strip():
            raise TTSProviderError(self.provider_id, "Narration text cannot be empty.")

        req.output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            import edge_tts

            comm = edge_tts.Communicate(
                text=req.text,
                voice=req.voice_id,
                rate=_format_rate(req.rate),
                pitch=_format_pitch(req.pitch),
                volume=_format_volume(req.volume),
            )
            word_timings: list[dict[str, Any]] = []
            with req.output_path.open("wb") as out_file:
                async for chunk in comm.stream():
                    ctype = chunk.get("type")
                    if ctype == "audio" and chunk.get("data"):
                        out_file.write(chunk["data"])
                    elif ctype == "WordBoundary":
                        # Edge TTS reports offset/duration in 100-nanosecond ticks
                        offset_sec = round((chunk.get("offset", 0) or 0) / 10_000_000, 3)
                        dur_sec = round((chunk.get("duration", 0) or 0) / 10_000_000, 3)
                        word_timings.append(
                            {
                                "word": chunk.get("text", ""),
                                "start_seconds": offset_sec,
                                "end_seconds": round(offset_sec + dur_sec, 3),
                            }
                        )
        except Exception as exc:
            raise TTSProviderError(self.provider_id, f"Edge TTS synthesis failed: {exc}") from exc

        if not req.output_path.exists() or req.output_path.stat().st_size == 0:
            raise TTSProviderError(self.provider_id, "Edge TTS returned empty audio.")

        return TTSGenerationResult(
            audio_path=req.output_path,
            output_format="mp3",
            voice_id=req.voice_id,
            provider_id=self.provider_id,
            model_version="edge-online",
            word_timings=word_timings,
        )
