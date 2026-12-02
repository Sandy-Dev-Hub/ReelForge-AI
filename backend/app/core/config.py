"""Application configuration and system capability detection."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve repository root (ReelForge-AI/) and backend root
REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_STORAGE_DIR = REPO_ROOT / "storage"
DEFAULT_DB_PATH = DEFAULT_STORAGE_DIR / "reelforge.db"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    app_name: str = "ReelForge AI"
    app_version: str = "0.2.0"
    reelforge_env: str = "development"
    reelforge_host: str = "127.0.0.1"
    reelforge_port: int = 8000
    reelforge_database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    reelforge_storage_dir: str = str(DEFAULT_STORAGE_DIR)
    reelforge_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Phase 2 Research Configuration (never expose API keys to frontend)
    youtube_api_key: str = ""
    google_trends_enabled: bool = False
    reelforge_rss_feeds: str = (
        "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml,"
        "https://www.sciencedaily.com/rss/top/science.xml"
    )
    research_cache_ttl: int = 3600
    reelforge_max_concurrent_research: int = 3
    reelforge_ai_provider: str = "none"

    # Phase 3 AI Provider Environment Fallbacks (optional; never logged or exposed)
    gemini_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    ollama_base_url: str = "http://127.0.0.1:11434"
    reelforge_ai_timeout_seconds: float = 45.0
    reelforge_allow_mock_ai: bool = False

    # Phase 4 Voiceover & TTS Configuration
    elevenlabs_api_key: str = ""
    piper_models_dir: str = str(DEFAULT_STORAGE_DIR / "piper_models")
    piper_executable: str = ""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), str(REPO_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.reelforge_cors_origins.split(",") if o.strip()]

    @property
    def rss_feeds_list(self) -> list[str]:
        return [u.strip() for u in self.reelforge_rss_feeds.split(",") if u.strip()]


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
