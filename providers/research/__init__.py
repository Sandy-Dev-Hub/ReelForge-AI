"""Research provider integrations for Trend Discovery."""

from providers.research.base import (
    ProviderError,
    ProviderRateLimitError,
    ProviderStatus,
    RawTrendItem,
    ResearchProvider,
    ResearchQuery,
)
from providers.research.google_trends import GoogleTrendsProvider
from providers.research.manual import ManualResearchProvider
from providers.research.rss import RSSResearchProvider
from providers.research.youtube import YouTubeResearchProvider

__all__ = [
    "GoogleTrendsProvider",
    "ManualResearchProvider",
    "ProviderError",
    "ProviderRateLimitError",
    "ProviderStatus",
    "RSSResearchProvider",
    "RawTrendItem",
    "ResearchProvider",
    "ResearchQuery",
    "YouTubeResearchProvider",
]
