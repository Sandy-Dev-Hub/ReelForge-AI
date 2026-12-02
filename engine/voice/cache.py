"""Deterministic audio cache key generation and safe cleanup."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def build_audio_cache_key(
    text: str,
    provider: str,
    voice_id: str,
    model_version: str = "",
    rate: float = 1.0,
    pitch: int = 0,
    volume: float = 1.0,
    output_format: str = "mp3",
) -> str:
    payload: dict[str, Any] = {
        "v": 2,  # bumped for centralized TTS sanitization
        "text": text.strip(),
        "provider": provider,
        "voice_id": voice_id,
        "model_version": model_version,
        "rate": round(rate, 2),
        "pitch": int(pitch),
        "volume": round(volume, 2),
        "output_format": output_format.lower(),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def cleanup_unreferenced_cache_files(
    cache_dir: Path,
    referenced_paths: set[str],
) -> int:
    """Delete unreferenced cached audio files; never delete referenced project audio."""
    if not cache_dir.exists():
        return 0
    removed = 0
    for f in cache_dir.iterdir():
        if f.is_file() and str(f.resolve()) not in referenced_paths:
            try:
                f.unlink()
                removed += 1
            except OSError:
                pass
    return removed
