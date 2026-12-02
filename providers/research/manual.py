"""Manual topic research provider (always available, zero external API required).

Helps creators explore a manual keyword or topic by deriving structured
sub-topics, related keywords, and direct links to permitted public search
pages without scraping or fabricating engagement metrics.
"""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import quote_plus

from providers.research.base import (
    ProviderStatus,
    RawTrendItem,
    ResearchProvider,
    ResearchQuery,
)


def _extract_tokens(text: str) -> list[str]:
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "into", "about",
        "what", "why", "how", "when", "where", "who", "are", "was", "were",
        "you", "your", "can", "will", "not", "all", "new", "top", "best",
    }
    words = [w.strip(".,!?;:\"'()[]{}").lower() for w in text.split()]
    seen: list[str] = []
    for w in words:
        if len(w) >= 3 and w not in stop and w not in seen:
            seen.append(w)
    return seen


class ManualResearchProvider(ResearchProvider):
    """Generates structured research starting points from manual user topics."""

    provider_id = "manual"
    display_name = "Manual Topic Research"
    requires_api_key = False

    def get_status(self) -> ProviderStatus:
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            available=True,
            requires_api_key=False,
            configured=True,
            reason="Ready (local keyword & public source link builder).",
            limitations=(
                "Does not fetch live view counts or search volumes; provides "
                "structured starting points and public search links."
            ),
        )

    async def search(self, query: ResearchQuery) -> list[RawTrendItem]:
        topic = query.keyword.strip() or query.niche.strip()
        if not topic:
            return []

        now = datetime.now(timezone.utc)
        tokens = _extract_tokens(f"{topic} {query.niche}")
        encoded = quote_plus(topic)
        niche_suffix = f" {query.niche.strip()}" if query.niche.strip() else ""
        encoded_niche = quote_plus(f"{topic}{niche_suffix}".strip())

        target_platform = query.platform if query.platform != "all" else "youtube"

        base_keywords = list(dict.fromkeys([*tokens, *( [query.niche.lower()] if query.niche else [] )]))[:8]

        candidates = [
            RawTrendItem(
                title=f"{topic}: Core Concept & Public Sources",
                summary=(
                    f"Manual research anchor for '{topic}'"
                    + (f" in the '{query.niche}' niche." if query.niche else ".")
                    + " Use the linked public reference search to verify facts before scripting."
                ),
                provider=self.provider_id,
                platform=target_platform,
                source_name="Wikipedia & Public Reference Search",
                source_url=f"https://en.wikipedia.org/w/index.php?search={encoded}",
                published_at=now,
                keywords=base_keywords,
                observed_metrics={},
                unavailable_metrics=["view_count", "like_count", "search_volume"],
                raw_note="Manual topic anchor; no automated engagement metrics.",
            ),
            RawTrendItem(
                title=f"{topic} — Common Questions & Search Angles",
                summary=(
                    f"Explore how creators and viewers frame '{topic}' on short-form video "
                    "and open encyclopedic/academic sources."
                ),
                provider=self.provider_id,
                platform=target_platform,
                source_name="OpenAlex & Google Scholar Search",
                source_url=f"https://openalex.org/works?search={encoded_niche}",
                published_at=now,
                keywords=list(dict.fromkeys([*base_keywords, "explained", "basics", "facts"]))[:8],
                observed_metrics={},
                unavailable_metrics=["view_count", "like_count", "search_volume"],
                raw_note="Manual research angle; metrics require an external API provider.",
            ),
        ]

        return candidates[: max(1, min(query.limit, len(candidates)))]
