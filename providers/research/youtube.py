"""Official YouTube Data API v3 research provider.

Uses documented YouTube Data API v3 endpoints (`search` and `videos`) via
lightweight async HTTP requests (`httpx.AsyncClient`).
Requires `YOUTUBE_API_KEY` in environment configuration.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import re
from typing import Any

import httpx

from providers.research.base import (
    ProviderError,
    ProviderRateLimitError,
    ProviderStatus,
    RawTrendItem,
    ResearchProvider,
    ResearchQuery,
)

YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about",
    "what", "why", "how", "when", "where", "who", "are", "was", "were",
    "you", "your", "can", "will", "not", "all", "new", "shorts", "video",
}


def _extract_keywords(text: str, limit: int = 8) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9]{3,}", text.lower())
    counts = Counter(t for t in tokens if t not in _STOP_WORDS)
    return [word for word, _ in counts.most_common(limit)]


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


class YouTubeResearchProvider(ResearchProvider):
    """Official YouTube Data API v3 provider."""

    provider_id = "youtube"
    display_name = "YouTube Data API v3"
    requires_api_key = True

    def __init__(
        self,
        api_key: str = "",
        timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def get_status(self) -> ProviderStatus:
        configured = bool(self.api_key)
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            available=configured,
            requires_api_key=True,
            configured=configured,
            reason=(
                "Configured with YOUTUBE_API_KEY."
                if configured
                else "YOUTUBE_API_KEY is not set in environment."
            ),
            limitations=(
                "Subject to YouTube Data API v3 daily quota limits (search.list costs 100 units). "
                "Some channels hide public statistics or disable comments."
            ),
        )

    async def search(self, query: ResearchQuery) -> list[RawTrendItem]:
        if not self.api_key:
            return []

        if query.platform not in ("all", "youtube"):
            return []

        search_term = " ".join(part for part in [query.keyword.strip(), query.niche.strip()] if part)
        if not search_term:
            search_term = "trending shorts"

        published_after = query.published_after().strftime("%Y-%m-%dT%H:%M:%SZ")
        max_results = max(1, min(query.limit, 15))

        search_params: dict[str, Any] = {
            "part": "snippet",
            "type": "video",
            "order": "relevance",
            "q": search_term,
            "publishedAfter": published_after,
            "maxResults": max_results,
            "key": self.api_key,
        }
        if query.region:
            search_params["regionCode"] = query.region.upper()[:2]
        if query.language:
            search_params["relevanceLanguage"] = query.language.lower()[:5]

        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            transport=self._transport,
        ) as client:
            search_resp = await client.get(YOUTUBE_SEARCH_URL, params=search_params)
            self._check_response(search_resp)
            search_data = search_resp.json()

            items = search_data.get("items", [])
            video_ids = [
                item.get("id", {}).get("videoId")
                for item in items
                if item.get("id", {}).get("videoId")
            ]

            stats_by_id: dict[str, dict[str, Any]] = {}
            if video_ids:
                videos_resp = await client.get(
                    YOUTUBE_VIDEOS_URL,
                    params={
                        "part": "statistics,snippet",
                        "id": ",".join(video_ids),
                        "key": self.api_key,
                    },
                )
                self._check_response(videos_resp)
                for v_item in videos_resp.json().get("items", []):
                    vid = v_item.get("id")
                    if vid:
                        stats_by_id[vid] = v_item.get("statistics", {})

        # Identify repeated keywords across all returned titles/descriptions
        corpus = " ".join(
            f"{it.get('snippet', {}).get('title', '')} {it.get('snippet', {}).get('description', '')}"
            for it in items
        )
        corpus_keywords = _extract_keywords(corpus, limit=6)

        results: list[RawTrendItem] = []
        for item in items:
            vid = item.get("id", {}).get("videoId", "")
            snippet = item.get("snippet", {})
            title = (snippet.get("title") or "").strip()
            if not vid or not title:
                continue

            description = (snippet.get("description") or "").strip()
            channel = (snippet.get("channelTitle") or "Unknown Channel").strip()
            published_at = _parse_iso_datetime(snippet.get("publishedAt"))

            raw_stats = stats_by_id.get(vid, {})
            observed: dict[str, Any] = {}
            unavailable: list[str] = []

            for metric_key in ("viewCount", "likeCount", "commentCount"):
                val = raw_stats.get(metric_key)
                if val is not None and str(val).isdigit():
                    observed[metric_key] = int(val)
                else:
                    unavailable.append(metric_key)

            item_keywords = list(
                dict.fromkeys([*_extract_keywords(f"{title} {description}", limit=5), *corpus_keywords])
            )[:8]

            results.append(
                RawTrendItem(
                    title=title,
                    summary=description[:280] if description else f"YouTube video by {channel}.",
                    provider=self.provider_id,
                    platform="youtube",
                    source_name=f"YouTube · {channel}",
                    source_url=f"https://www.youtube.com/watch?v={vid}",
                    published_at=published_at,
                    keywords=item_keywords,
                    observed_metrics=observed,
                    unavailable_metrics=unavailable,
                    channel_name=channel,
                    raw_note="Retrieved from official YouTube Data API v3.",
                )
            )

        return results

    def _check_response(self, response: httpx.Response) -> None:
        if response.status_code in (403, 429):
            detail = self._extract_error_message(response)
            if "quota" in detail.lower() or "rate" in detail.lower() or response.status_code == 429:
                raise ProviderRateLimitError(
                    self.provider_id,
                    f"YouTube API quota or rate limit reached: {detail}",
                    status_code=response.status_code,
                )
            raise ProviderError(
                self.provider_id,
                f"YouTube API access denied ({response.status_code}): {detail}",
                status_code=response.status_code,
            )
        if response.status_code >= 400:
            detail = self._extract_error_message(response)
            raise ProviderError(
                self.provider_id,
                f"YouTube API error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )

    @staticmethod
    def _extract_error_message(response: httpx.Response) -> str:
        try:
            payload = response.json()
            return str(payload.get("error", {}).get("message") or response.text[:200])
        except Exception:
            return response.text[:200]
