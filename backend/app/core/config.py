"""Application configuration and system capability detection."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve repository root (ReelForge-AI/)
REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_STORAGE_DIR = REPO_ROOT / "storage"
DEFAULT_DB_PATH = DEFAULT_STORAGE_DIR / "reelforge.db"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    app_name: str = "ReelForge AI"
    app_version: str = "0.1.0"
    reelforge_env: str = "development"
    reelforge_host: str = "127.0.0.1"
    reelforge_port: int = 8000
    reelforge_database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    reelforge_storage_dir: str = str(DEFAULT_STORAGE_DIR)
    reelforge_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.reelforge_cors_origins.split(",") if o.strip()]


settings = Settings()


def detect_ffmpeg(custom_path: str = "") -> dict[str, str | bool | None]:
    """Check whether FFmpeg is available on PATH or at a configured path."""
    executable = custom_path.strip() if custom_path.strip() else shutil.which("ffmpeg")
    if not executable:
        return {"available": False, "path": None, "version": None}

    try:
        proc = subprocess.run(
            [executable, "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            first_line = proc.stdout.splitlines()[0].strip()
            return {"available": True, "path": executable, "version": first_line}
    except (OSError, subprocess.SubprocessError):
        pass

    return {"available": False, "path": executable, "version": None}
