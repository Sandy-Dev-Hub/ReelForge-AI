"""Normalize and deduplicate raw trend items across research providers."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import re
from typing import Any

from providers.research.base import RawTrendItem


def _topic_slug(title: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", "", title.lower())
    words = [w for w in cleaned.split() if len(w) >= 3][:6]
    return " ".join(words) or title.lower().strip()[:48]


def make_trend_id(topic_key: str, source_url: str) -> str:
    digest = hashlib.sha256(f"{topic_key}|{source_url}".encode("utf-8")).hexdigest()
    return digest[:16]


@dataclass(slots=True)
class NormalizedTrend:
    """Unified, deduplicated trend representation before/after scoring."""

    trend_id: str
    topic_key: str
    title: str
    summary: str
    platform: str
    providers: list[str]
    sources: list[dict[str, str]]
    published_at: datetime | None
    observed_at: datetime
    keywords: list[str]
    observed_metrics: dict[str, Any] = field(default_factory=dict)
    unavailable_metrics: list[str] = field(default_factory=list)
    why_interesting: str = ""
    data_confidence: str = "low"  # low | medium | high
    trend_score: int | None = None
    score_status: str = "Not enough data"
    score_factors: list[dict[str, Any]] = field(default_factory=list)
    calculated_metrics: dict[str, Any] = field(default_factory=dict)


def normalize_raw_items(items: list[RawTrendItem]) -> list[NormalizedTrend]:
    """Group and normalize raw provider items into deduplicated NormalizedTrends."""
    now = datetime.now(timezone.utc)
    grouped: dict[str, NormalizedTrend] = {}

    for item in items:
        key = _topic_slug(item.title)
        source_entry = {
            "name": item.source_name,
            "url": item.source_url,
            "provider": item.provider,
        }

        if key not in grouped:
            tid = make_trend_id(key, item.source_url)
            grouped[key] = NormalizedTrend(
                trend_id=tid,
                topic_key=key,
                title=item.title.strip(),
                summary=item.summary.strip(),
                platform=item.platform,
                providers=[item.provider],
                sources=[source_entry],
                published_at=item.published_at,
                observed_at=now,
                keywords=list(dict.fromkeys(k.lower() for k in item.keywords if k))[:10],
                observed_metrics=dict(item.observed_metrics),
                unavailable_metrics=list(dict.fromkeys(item.unavailable_metrics)),
            )
            continue

        existing = grouped[key]
        if item.provider not in existing.providers:
            existing.providers.append(item.provider)
        if source_entry not in existing.sources:
            existing.sources.append(source_entry)
        if existing.platform == "all" and item.platform != "all":
            existing.platform = item.platform
        elif existing.platform != item.platform and item.platform != "all":
            existing.platform = "all"

        for kw in item.keywords:
            low = kw.lower()
            if low and low not in existing.keywords and len(existing.keywords) < 10:
                existing.keywords.append(low)

        # Keep earliest or most specific published_at if missing
        if existing.published_at is None and item.published_at is not None:
            existing.published_at = item.published_at

        # Merge observed metrics without fabricating or summing unrelated channel views
        for mk, mv in item.observed_metrics.items():
            if mk not in existing.observed_metrics:
                existing.observed_metrics[mk] = mv
            elif mk in existing.unavailable_metrics:
                existing.unavailable_metrics.remove(mk)

    return list(grouped.values())
