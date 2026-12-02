"""Optional Google Trends research provider.

Uses Google Trends' public daily trending RSS feed when explicitly enabled
via `GOOGLE_TRENDS_ENABLED=true`.

Important limitations:
- Disabled by default (`GOOGLE_TRENDS_ENABLED=false`).
- Unofficial/undocumented feed access may be rate-limited (HTTP 429) or
  temporarily unavailable by region.
- Google Trends values represent relative trending rank or normalized
  search interest (0-100), NOT actual search volume.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

import httpx

from providers.research.base import (
    ProviderError,
    ProviderRateLimitError,
    ProviderStatus,
    RawTrendItem,
    ResearchProvider,
    ResearchQuery,
)

GOOGLE_TRENDS_RSS_URL = "https://trends.google.com/trending/rss"


class GoogleTrendsProvider(ResearchProvider):
    """Optional Google Trends public RSS provider."""

    provider_id = "google_trends"
    display_name = "Google Trends (Optional)"
    requires_api_key = False

    def __init__(
        self,
        enabled: bool = False,
        timeout_seconds: float = 8.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def get_status(self) -> ProviderStatus:
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            available=self.enabled,
            requires_api_key=False,
            configured=self.enabled,
            reason=(
                "Enabled via GOOGLE_TRENDS_ENABLED=true."
                if self.enabled
                else "Disabled by default (set GOOGLE_TRENDS_ENABLED=true to enable)."
            ),
            limitations=(
                "Public Trends RSS may rate-limit requests. Values indicate relative "
                "interest/trending topics, NOT absolute search volumes."
            ),
        )

    async def search(self, query: ResearchQuery) -> list[RawTrendItem]:
        if not self.enabled:
            return []

        geo = (query.region or "US").upper()[:2]
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            follow_redirects=True,
            transport=self._transport,
        ) as client:
            resp = await client.get(GOOGLE_TRENDS_RSS_URL, params={"geo": geo})
            if resp.status_code == 429:
                raise ProviderRateLimitError(
                    self.provider_id,
                    "Google Trends rate limit reached (HTTP 429).",
                    status_code=429,
                )
            if resp.status_code >= 400:
                raise ProviderError(
                    self.provider_id,
                    f"Google Trends request failed with HTTP {resp.status_code}.",
                    status_code=resp.status_code,
                )

        try:
            root = ET.fromstring(resp.text)
        except ET.ParseError as exc:
            raise ProviderError(self.provider_id, f"Invalid Trends XML: {exc}") from exc

        channel = root.find("channel")
        if channel is None:
            return []

        keyword_filter = query.keyword.strip().lower()
        results: list[RawTrendItem] = []

        for entry in channel.findall("item"):
            title = (entry.findtext("title") or "").strip()
            if not title:
                continue
            if keyword_filter and keyword_filter not in title.lower():
                continue

            link = (entry.findtext("link") or f"https://trends.google.com/trends/explore?geo={geo}").strip()
            pub_raw = entry.findtext("pubDate")
            pub_dt: datetime | None = None
            if pub_raw:
                try:
                    dt = parsedate_to_datetime(pub_raw)
                    pub_dt = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
                except (TypeError, ValueError):
                    pub_dt = None

            results.append(
                RawTrendItem(
                    title=title,
                    summary=f"Google Trends daily trending topic in region {geo}.",
                    provider=self.provider_id,
                    platform="all",
                    source_name=f"Google Trends ({geo})",
                    source_url=link,
                    published_at=pub_dt,
                    keywords=[w.lower() for w in title.split() if len(w) >= 3][:6],
                    observed_metrics={"relative_interest_note": "Daily trending feed"},
                    unavailable_metrics=["search_volume", "view_count", "like_count"],
                    raw_note="Relative trending signal only; not an absolute search volume.",
                )
            )

        return results[: max(1, min(query.limit, 15))]
