"""Optional local Piper TTS provider (CPU-only, offline WAV generation).

Requirements:
- Never auto-downloads large voice models.
- Only reports voices/languages for `.onnx` models actually installed in the
  configured Piper models directory (`PIPER_MODELS_DIR` or `./storage/piper_models`).
- Displays model file sizes and individual model `.onnx.json` licence info where known.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess

from providers.tts.base import (
    TTSCapabilities,
    TTSGenerationRequest,
    TTSGenerationResult,
    TTSProvider,
    TTSProviderError,
    TTSProviderStatus,
    VoiceInfo,
)


class PiperTTSProvider(TTSProvider):
    """Optional offline Piper TTS adapter."""

    provider_id = "piper"
    display_name = "Piper TTS (Offline Local)"
    requires_api_key = False

    def __init__(self, models_dir: Path, piper_bin: str = "") -> None:
        self.models_dir = models_dir
        self.piper_bin = piper_bin.strip()

    def _resolve_executable(self) -> str | None:
        if self.piper_bin and Path(self.piper_bin).exists():
            return self.piper_bin
        return shutil.which("piper")

    def _scan_installed_models(self) -> list[VoiceInfo]:
        if not self.models_dir.exists():
            return []
        voices: list[VoiceInfo] = []
        for onnx_path in sorted(self.models_dir.glob("*.onnx")):
            size_mb = round(onnx_path.stat().st_size / (1024 * 1024), 1)
            meta_path = Path(f"{onnx_path}.json")
            lang = "unknown"
            licence = "Check model card / .onnx.json"
            if meta_path.exists():
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    lang = str(meta.get("language", {}).get("code") or meta.get("espeak", {}).get("voice") or "unknown")
                    licence = str(meta.get("license") or licence)
                except Exception:
                    pass
            voices.append(
                VoiceInfo(
                    id=onnx_path.stem,
                    name=f"{onnx_path.stem} ({size_mb} MB)",
                    language=lang,
                    provider=self.provider_id,
                    model_version=f"{size_mb}MB",
                    licence=licence,
                    notes=f"Local ONNX model in {self.models_dir.name}",
                )
            )
        return voices

    def get_status(self) -> TTSProviderStatus:
        exe = self._resolve_executable()
        models = self._scan_installed_models()
        available = bool(exe) and len(models) > 0
        if not exe:
            reason = "Piper executable not found on PATH (optional offline install)."
        elif not models:
            reason = f"Piper found, but no .onnx voice models are installed in {self.models_dir}."
        else:
            reason = f"Ready offline with {len(models)} installed Piper voice model(s)."

        return TTSProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            mode="offline_local",
            available=available,
            configured=available,
            requires_api_key=False,
            has_api_key=False,
            reason=reason,
            limitations=(
                "Models are never downloaded automatically. Download compatible .onnx + .onnx.json "
                "files manually into the Piper models folder. Check each model's individual licence."
            ),
            capabilities=TTSCapabilities(
                supports_rate=True,
                supports_pitch=False,
                supports_volume=False,
                supports_preview=True,
                supported_formats=["wav"],
                supports_word_timings=False,
            ),
        )

    async def list_voices(self, language: str | None = None) -> list[VoiceInfo]:
        models = self._scan_installed_models()
        if not language:
            return models
        low = language.strip().lower()
        return [m for m in models if m.language.lower().startswith(low)]

    async def synthesize(self, req: TTSGenerationRequest) -> TTSGenerationResult:
        exe = self._resolve_executable()
        if not exe:
            raise TTSProviderError(self.provider_id, "Piper executable is not installed.")

        model_path = self.models_dir / f"{req.voice_id}.onnx"
        if not model_path.exists():
            raise TTSProviderError(
                self.provider_id,
                f"Installed Piper model '{req.voice_id}.onnx' not found in {self.models_dir}.",
            )

        req.output_path.parent.mkdir(parents=True, exist_ok=True)
        length_scale = round(1.0 / max(0.5, min(2.0, req.rate)), 3)

        try:
            proc = subprocess.run(
                [
                    exe,
                    "--model",
                    str(model_path),
                    "--length_scale",
                    str(length_scale),
                    "--output_file",
                    str(req.output_path),
                ],
                input=req.text,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise TTSProviderError(self.provider_id, f"Piper execution failed: {exc}") from exc

        if proc.returncode != 0 or not req.output_path.exists():
            raise TTSProviderError(
                self.provider_id,
                f"Piper failed (exit {proc.returncode}): {proc.stderr.strip()[:200]}",
            )

        return TTSGenerationResult(
            audio_path=req.output_path,
            output_format="wav",
            voice_id=req.voice_id,
            provider_id=self.provider_id,
            model_version="piper-local",
        )
