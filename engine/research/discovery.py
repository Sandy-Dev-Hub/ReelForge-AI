"""Trend Discovery Engine orchestrator.

Coordinates enabled ResearchProviders with bounded concurrency (for 8 GB RAM),
normalizes results, checks SQLite historical observations, applies transparent
scoring, caches responses, and logs provider warnings/errors cleanly.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from datetime import datetime, timezone
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import ResearchQueryLog, TrendObservation
from engine.research.cache import build_cache_key, get_cached_payload, set_cached_payload
from engine.research.normalization import NormalizedTrend, normalize_raw_items
from engine.research.scoring import score_trend
from providers.research.base import (
    ProviderError,
    ProviderRateLimitError,
    ProviderStatus,
    RawTrendItem,
    ResearchProvider,
    ResearchQuery,
)

logger = logging.getLogger("reelforge.research")


def _serialize_trend(trend: NormalizedTrend) -> dict[str, Any]:
    data = asdict(trend)
    if trend.published_at is not None:
        data["published_at"] = trend.published_at.isoformat()
    data["observed_at"] = trend.observed_at.isoformat()
    return data


class TrendDiscoveryEngine:
    """Orchestrates multi-provider trend discovery, scoring, and caching."""

    def __init__(
        self,
        providers: list[ResearchProvider],
        cache_ttl_seconds: int = 3600,
        max_concurrent: int = 3,
    ) -> None:
        self.providers = providers
        self.cache_ttl_seconds = cache_ttl_seconds
        self.max_concurrent = max(1, max_concurrent)

    def list_provider_statuses(self) -> list[dict[str, Any]]:
        return [asdict(p.get_status()) for p in self.providers]

    async def discover(
        self,
        db: Session,
        query: ResearchQuery,
        profile_id: int | None = None,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        cache_params = {
            "keyword": query.keyword.strip().lower(),
            "niche": query.niche.strip().lower(),
            "platform": query.platform,
            "region": query.region.upper(),
            "language": query.language.lower(),
            "time_range": query.time_range,
            "limit": query.limit,
            "providers": [p.provider_id for p in self.providers if p.get_status().available],
        }
        cache_key = build_cache_key(cache_params)

        if use_cache:
            cached = get_cached_payload(db, cache_key)
            if cached is not None:
                return {**cached, "cached": True}

        semaphore = asyncio.Semaphore(self.max_concurrent)
        warnings: list[str] = []
        providers_used: list[str] = []

        async def _run_provider(provider: ResearchProvider) -> list[RawTrendItem]:
            status: ProviderStatus = provider.get_status()
            if not status.available:
                return []
            async with semaphore:
                try:
                    items = await provider.search(query)
                    if items:
                        providers_used.append(provider.provider_id)
                    return items
                except ProviderRateLimitError as exc:
                    logger.warning("Provider rate limit: %s", exc)
                    warnings.append(str(exc))
                    return []
                except ProviderError as exc:
                    logger.warning("Provider error: %s", exc)
                    warnings.append(str(exc))
                    return []
                except Exception as exc:
                    logger.exception("Unexpected error in provider %s", provider.provider_id)
                    warnings.append(f"[{provider.provider_id}] Unexpected error: {exc}")
                    return []

        raw_batches = await asyncio.gather(*(_run_provider(p) for p in self.providers))
        all_raw: list[RawTrendItem] = [item for batch in raw_batches for item in batch]

        normalized = normalize_raw_items(all_raw)
        scored: list[NormalizedTrend] = []

        for trend in normalized:
            history = (
                db.query(TrendObservation)
                .filter(TrendObservation.topic_key == trend.topic_key)
                .order_by(TrendObservation.observed_at.desc())
                .all()
            )
            prev_views: int | None = None
            if history:
                latest_metrics = history[0].observed_metrics or {}
                if isinstance(latest_metrics.get("viewCount"), int):
                    prev_views = latest_metrics["viewCount"]

            # Historical count includes current observation (+1)
            scored_trend = score_trend(
                trend,
                niche=query.niche,
                historical_observation_count=len(history) + 1,
                previous_view_count=prev_views,
            )
            scored.append(scored_trend)

            db.add(
                TrendObservation(
                    trend_id=scored_trend.trend_id,
                    topic_key=scored_trend.topic_key,
                    title=scored_trend.title[:300],
                    summary=scored_trend.summary,
                    platform=scored_trend.platform,
                    providers=scored_trend.providers,
                    sources=scored_trend.sources,
                    keywords=scored_trend.keywords,
                    observed_metrics=scored_trend.observed_metrics,
                    unavailable_metrics=scored_trend.unavailable_metrics,
                    calculated_metrics=scored_trend.calculated_metrics,
                    trend_score=scored_trend.trend_score,
                    score_status=scored_trend.score_status,
                    score_factors=scored_trend.score_factors,
                    why_interesting=scored_trend.why_interesting,
                    data_confidence=scored_trend.data_confidence,
                    published_at=scored_trend.published_at,
                    observed_at=datetime.now(timezone.utc),
                )
            )

        db.add(
            ResearchQueryLog(
                keyword=query.keyword.strip()[:200],
                niche=query.niche.strip()[:160],
                platform=query.platform,
                region=query.region.upper()[:16],
                language=query.language.lower()[:32],
                time_range=query.time_range,
                profile_id=profile_id,
                result_count=len(scored),
                providers_used=providers_used,
            )
        )
        db.commit()

        # Sort scored items first, then "Not enough data"
        scored.sort(
            key=lambda t: (t.trend_score is not None, t.trend_score or -1),
            reverse=True,
        )

        payload = {
            "trends": [_serialize_trend(t) for t in scored[: query.limit]],
            "total": len(scored),
            "providers_used": providers_used,
            "warnings": warnings,
            "cached": False,
        }
        set_cached_payload(
            db,
            cache_key=cache_key,
            query_summary=f"{query.keyword} | {query.niche} | {query.platform}",
            payload=payload,
            ttl_seconds=self.cache_ttl_seconds,
        )
        return payload
