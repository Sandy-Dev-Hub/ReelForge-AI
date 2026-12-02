"""Safe path resolution and audio upload validation (prevents traversal & invalid files)."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
ALLOWED_AUDIO_CODECS = {"mp3", "pcm_s16le", "pcm_s24le", "pcm_f32le", "aac", "vorbis", "opus", "flac"}
MAX_AUDIO_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB


def sanitize_filename(name: str, default_ext: str = ".wav") -> str:
    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(name).stem)[:64] or "audio"
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        ext = default_ext
    return f"{stem}{ext}"


def resolve_project_audio_dir(storage_root: Path, project_id: int) -> Path:
    base = (storage_root / "projects" / str(int(project_id)) / "audio").resolve()
    if not str(base).startswith(str(storage_root.resolve())):
        raise ValueError("Invalid project storage path.")
    for sub in ("scenes", "previews", "merged"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    return base


def safe_resolve_relative_path(storage_root: Path, relative_path: str) -> Path:
    candidate = (storage_root / relative_path).resolve()
    root_resolved = storage_root.resolve()
    if not str(candidate).startswith(str(root_resolved)):
        raise ValueError("Path traversal blocked.")
    return candidate


def validate_audio_file_with_ffprobe(file_path: Path, ffprobe_bin: str = "") -> dict[str, Any]:
    """Verify that an audio file contains a valid audio stream using ffprobe."""
    if not file_path.exists() or file_path.stat().st_size == 0:
        raise ValueError("Audio file is empty or missing.")
    if file_path.stat().st_size > MAX_AUDIO_UPLOAD_BYTES:
        raise ValueError("Audio file exceeds the 25 MB upload limit.")

    exe = ffprobe_bin.strip() if ffprobe_bin.strip() else shutil.which("ffprobe")
    if not exe:
        raise ValueError("ffprobe is required to validate uploaded audio files.")

    proc = subprocess.run(
        [
            exe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_streams",
            "-show_format",
            str(file_path),
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise ValueError("File is not a valid or supported audio recording.")

    try:
        info = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError("Unable to parse ffprobe output for uploaded audio.") from exc

    streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not streams:
        raise ValueError("Uploaded file does not contain an audio stream.")

    stream = streams[0]
    codec = str(stream.get("codec_name") or "").lower()
    if codec and codec not in ALLOWED_AUDIO_CODECS and not codec.startswith("pcm_"):
        raise ValueError(f"Unsupported audio codec '{codec}'.")

    duration = float(info.get("format", {}).get("duration") or stream.get("duration") or 0.0)
    if duration <= 0:
        raise ValueError("Audio file has zero or invalid duration.")

    return {
        "duration_seconds": round(duration, 3),
        "codec": codec,
        "sample_rate": int(stream.get("sample_rate") or 44100),
        "channels": int(stream.get("channels") or 1),
    }
