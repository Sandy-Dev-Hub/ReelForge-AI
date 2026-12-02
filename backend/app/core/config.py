"""Application configuration and system capability detection."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve repository root (ReelForge-AI/) and backend root
REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_STORAGE_DIR = REPO_ROOT / "storage"
DEFAULT_DB_PATH = DEFAULT_STORAGE_DIR / "reelforge.db"


def resolve_storage_dir(raw_path: str, repo_root: Path = REPO_ROOT) -> str:
    """Resolve relative storage paths against REPO_ROOT instead of process cwd."""
    cleaned = raw_path.strip() or "./storage"
    p = Path(cleaned)
    if not p.is_absolute():
        p = (repo_root / p).resolve()
    else:
        p = p.resolve()
    return str(p)


def resolve_database_url(raw_url: str, repo_root: Path = REPO_ROOT) -> str:
    """Resolve relative SQLite URLs against REPO_ROOT regardless of working directory."""
    url = raw_url.strip()
    if not url.startswith("sqlite:///"):
        return url
    raw_path = url.removeprefix("sqlite:///")
    if not raw_path or raw_path == ":memory:":
        return url
    p = Path(raw_path)
    if not p.is_absolute():
        resolved = (repo_root / p).resolve()
        return f"sqlite:///{resolved.as_posix()}"
    return f"sqlite:///{p.resolve().as_posix()}"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    app_name: str = "ReelForge AI"
    app_version: str = "0.2.0"
    reelforge_env: str = "development"
    reelforge_host: str = "127.0.0.1"
    reelforge_port: int = 8000
    reelforge_database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    reelforge_storage_dir: str = str(DEFAULT_STORAGE_DIR)
    reelforge_require_existing_db: bool = False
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

    @model_validator(mode="after")
    def _normalize_relative_paths(self) -> "Settings":
        self.reelforge_database_url = resolve_database_url(self.reelforge_database_url)
        self.reelforge_storage_dir = resolve_storage_dir(self.reelforge_storage_dir)
        self.piper_models_dir = resolve_storage_dir(self.piper_models_dir)
        return self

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
