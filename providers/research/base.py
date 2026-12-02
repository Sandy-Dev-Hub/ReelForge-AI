"""Base interfaces and data contracts for research providers.

All external and local research providers implement `ResearchProvider` so
additional public-data sources (e.g., future Reddit or Wikimedia APIs) can
be plugged into the Trend Discovery Engine without rewriting core logic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any


class ProviderError(Exception):
    """Raised when a research provider encounters an unrecoverable error."""

    def __init__(self, provider: str, message: str, status_code: int | None = None) -> None:
        self.provider = provider
        self.status_code = status_code
        super().__init__(f"[{provider}] {message}")


class ProviderRateLimitError(ProviderError):
    """Raised when an external provider rejects requests due to quota or rate limits."""


@dataclass(slots=True)
class ResearchQuery:
    """Normalized search parameters passed to every research provider."""

    keyword: str = ""
    niche: str = ""
    platform: str = "all"  # youtube | instagram | tiktok | all
    region: str = "US"
    language: str = "en"
    time_range: str = "7d"  # 24h | 7d | 30d | 90d
    limit: int = 12
    rss_feeds: list[str] = field(default_factory=list)

    def published_after(self) -> datetime:
        """Return UTC cutoff datetime for the requested time range."""
        now = datetime.now(timezone.utc)
        mapping = {
            "24h": timedelta(hours=24),
            "7d": timedelta(days=7),
            "30d": timedelta(days=30),
            "90d": timedelta(days=90),
        }
        return now - mapping.get(self.time_range, timedelta(days=7))


@dataclass(slots=True)
class RawTrendItem:
    """Standardized raw item emitted by a single research provider."""

    title: str
    summary: str
    provider: str
    platform: str
    source_name: str
    source_url: str
    published_at: datetime | None = None
    keywords: list[str] = field(default_factory=list)
    observed_metrics: dict[str, Any] = field(default_factory=dict)
    unavailable_metrics: list[str] = field(default_factory=list)
    channel_name: str = ""
    raw_note: str = ""


@dataclass(slots=True)
class ProviderStatus:
    """Availability and diagnostic status for a research provider."""

    id: str
    name: str
    available: bool
    requires_api_key: bool
    configured: bool
    reason: str
    limitations: str = ""


class ResearchProvider(ABC):
    """Abstract base class for all ReelForge AI research providers."""

    provider_id: str = "base"
    display_name: str = "Base Provider"
    requires_api_key: bool = False

    @abstractmethod
    def get_status(self) -> ProviderStatus:
        """Return whether the provider is configured and ready for queries."""

    @abstractmethod
    async def search(self, query: ResearchQuery) -> list[RawTrendItem]:
        """Execute a research query and return normalized raw trend items."""
