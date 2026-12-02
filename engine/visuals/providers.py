"""Common visual provider interfaces for Mode A (Free), Mode B (Local), and Mode C (Cloud)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

VisualProviderCategory = Literal[
    "image_generation",
    "video_generation",
    "stock_images",
    "stock_videos",
    "character_animation",
    "rendering",
]

VisualProviderCostTier = Literal["free", "freemium", "paid", "unknown"]
VisualProviderMode = Literal["mode_a_free", "mode_b_local", "mode_c_cloud"]


@dataclass(slots=True)
class VisualProviderStatus:
    """Availability, cost, hardware, and licence metadata for a visual provider."""

    id: str
    name: str
    category: VisualProviderCategory
    mode: VisualProviderMode
    operation: Literal["local", "cloud", "hybrid"]
    cost_tier: VisualProviderCostTier
    available: bool
    configured: bool
    installed: bool
    requires_api_key: bool
    has_api_key: bool
    capabilities: list[str] = field(default_factory=list)
    hardware_requirements: str = "CPU / 8 GB RAM"
    configuration_requirements: str = ""
    licence_info: str = ""
    limitations: str = ""


@dataclass(slots=True)
class VisualGenerationRequest:
    """Standard request contract for optional image/video generation adapters."""

    prompt: str
    negative_prompt: str = ""
    aspect_ratio: str = "9:16"
    width: int | None = None
    height: int | None = None
    seed: int | None = None
    duration_seconds: float | None = None
    reference_image_path: Path | None = None
    style_preset: str = ""
    output_dir: Path | None = None


@dataclass(slots=True)
class VisualGenerationResult:
    """Standard output contract for generated visual assets."""

    output_path: Path
    provider_id: str
    media_type: Literal["image", "video"]
    width: int | None = None
    height: int | None = None
    duration_seconds: float | None = None
    seed: int | None = None
    licence_note: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class StockSearchRequest:
    """Standard query contract for documented stock media APIs."""

    query: str
    media_type: Literal["image", "video", "all"] = "all"
    aspect_ratio: str = ""
    commercial_only: bool = True
    limit: int = 12


@dataclass(slots=True)
class StockSearchResult:
    """Normalized stock media candidate with explicit attribution & licence fields."""

    external_id: str
    provider_id: str
    media_type: Literal["image", "video"]
    title: str
    preview_url: str
    download_url: str
    source_page_url: str
    width: int | None = None
    height: int | None = None
    duration_seconds: float | None = None
    licence_name: str = "Unknown"
    licence_url: str = ""
    attribution_required: bool = True
    attribution_text: str = ""
    creator_name: str = ""


class ImageGeneratorProvider(ABC):
    """Abstract interface for optional image generation providers (Phase 5.2)."""

    provider_id: str = "base_image"
    display_name: str = "Base Image Provider"

    @abstractmethod
    def get_status(self) -> VisualProviderStatus:
        """Return availability, cost tier, hardware requirements, and licence info."""

    @abstractmethod
    async def generate_image(self, request: VisualGenerationRequest) -> VisualGenerationResult:
        """Generate an image or raise a clear provider error."""


class VideoGeneratorProvider(ABC):
    """Abstract interface for optional video generation providers (Phase 5.2)."""

    provider_id: str = "base_video"
    display_name: str = "Base Video Provider"

    @abstractmethod
    def get_status(self) -> VisualProviderStatus:
        """Return availability, cost tier, hardware requirements, and licence info."""

    @abstractmethod
    async def generate_video(self, request: VisualGenerationRequest) -> VisualGenerationResult:
        """Generate a video clip or raise a clear provider error."""


class StockMediaProvider(ABC):
    """Abstract interface for documented stock media APIs (Phase 5.2)."""

    provider_id: str = "base_stock"
    display_name: str = "Base Stock Provider"

    @abstractmethod
    def get_status(self) -> VisualProviderStatus:
        """Return availability, quota, and attribution rules."""

    @abstractmethod
    async def search(self, request: StockSearchRequest) -> list[StockSearchResult]:
        """Search licensed stock media without scraping unauthorized sources."""
