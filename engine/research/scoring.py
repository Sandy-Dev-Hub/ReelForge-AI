"""Transparent trend scoring engine.

Rules:
- Never claim to predict viral success.
- Never invent historical growth or compute growth from a single observation.
- Never compare raw view counts across unrelated channels as if equivalent.
- Clearly distinguish observed metrics, calculated metrics, and unavailable metrics.
- Return `trend_score = None` and `score_status = "Not enough data"` when
  available signals are insufficient for a meaningful score.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from engine.research.normalization import NormalizedTrend


def score_trend(
    trend: NormalizedTrend,
    niche: str = "",
    historical_observation_count: int = 0,
    previous_view_count: int | None = None,
) -> NormalizedTrend:
    """Compute a transparent 0-100 score when sufficient signals exist."""
    factors: list[dict[str, Any]] = []
    calculated: dict[str, Any] = {}

    # 1. Recency signal (observed from published_at)
    recency_pts: int | None = None
    if trend.published_at is not None:
        age_hours = max(
            0.0,
            (datetime.now(timezone.utc) - trend.published_at.astimezone(timezone.utc)).total_seconds()
            / 3600.0,
        )
        calculated["age_hours"] = round(age_hours, 1)
        if age_hours <= 24:
            recency_pts = 25
        elif age_hours <= 72:
            recency_pts = 20
        elif age_hours <= 168:
            recency_pts = 14
        elif age_hours <= 720:
            recency_pts = 8
        else:
            recency_pts = 3
        factors.append(
            {
                "name": "Recency",
                "points": recency_pts,
                "max_points": 25,
                "detail": f"Published ~{round(age_hours, 1)}h ago.",
            }
        )

    # 2. Cross-source repetition (independent sources)
    source_count = len(trend.sources)
    calculated["independent_source_count"] = source_count
    repetition_pts = min(25, (source_count - 1) * 12) if source_count > 1 else 0
    if source_count > 1:
        factors.append(
            {
                "name": "Cross-source repetition",
                "points": repetition_pts,
                "max_points": 25,
                "detail": f"Observed across {source_count} sources.",
            }
        )

    # 3. Engagement ratio (only if likeCount & viewCount are observed on the same item)
    # Never compare raw view counts across unrelated channels as equivalent.
    engagement_pts: int | None = None
    views = trend.observed_metrics.get("viewCount")
    likes = trend.observed_metrics.get("likeCount")
    comments = trend.observed_metrics.get("commentCount")
    if isinstance(views, int) and views > 0 and isinstance(likes, int):
        like_ratio = likes / views
        comment_ratio = (comments / views) if isinstance(comments, int) else 0.0
        calculated["engagement_rate_pct"] = round((like_ratio + comment_ratio) * 100, 2)
        # Normalize engagement rate (0-8%+) into 0-25 points
        engagement_pts = min(25, max(5, round((like_ratio + comment_ratio) * 350)))
        factors.append(
            {
                "name": "Engagement ratio",
                "points": engagement_pts,
                "max_points": 25,
                "detail": (
                    f"Observed {calculated['engagement_rate_pct']}% like+comment ratio "
                    "(not compared across unrelated channels)."
                ),
            }
        )

    # 4. Historical growth (ONLY if >= 2 observations exist in SQLite)
    growth_pts: int | None = None
    if historical_observation_count >= 2 and previous_view_count and isinstance(views, int) and previous_view_count > 0:
        growth_pct = ((views - previous_view_count) / previous_view_count) * 100.0
        calculated["observed_view_growth_pct"] = round(growth_pct, 2)
        growth_pts = min(15, max(0, round(growth_pct / 5.0)))
        factors.append(
            {
                "name": "Observed historical growth",
                "points": growth_pts,
                "max_points": 15,
                "detail": f"+{round(growth_pct, 1)}% across {historical_observation_count} stored observations.",
            }
        )
    else:
        calculated["historical_growth_status"] = "Unavailable (requires >= 2 stored observations)"

    # 5. Niche relevance
    niche_pts = 0
    if niche.strip():
        niche_tokens = [t.lower() for t in niche.split() if len(t) >= 3]
        haystack = f"{trend.title} {trend.summary} {' '.join(trend.keywords)}".lower()
        matches = sum(1 for tok in niche_tokens if tok in haystack)
        if matches > 0:
            niche_pts = min(15, matches * 8)
            factors.append(
                {
                    "name": "Niche relevance",
                    "points": niche_pts,
                    "max_points": 15,
                    "detail": f"Matched {matches} niche keyword(s) for '{niche}'.",
                }
            )

    # Determine whether we have sufficient independent signals to publish a 0-100 score.
    has_engagement = engagement_pts is not None
    has_multi_source = source_count >= 2
    has_history = growth_pts is not None
    has_only_manual = trend.providers == ["manual"]

    sufficient_data = (not has_only_manual) and (has_engagement or has_multi_source or has_history)

    trend.calculated_metrics = calculated
    trend.score_factors = factors

    if not sufficient_data:
        trend.trend_score = None
        trend.score_status = "Not enough data"
        trend.data_confidence = "low"
        trend.why_interesting = _build_why_interesting(trend, niche, sufficient=False)
        return trend

    raw_total = (recency_pts or 0) + repetition_pts + (engagement_pts or 0) + (growth_pts or 0) + niche_pts
    # Scale to 0-100 based on active max possible points (at least 50)
    max_possible = (25 if recency_pts is not None else 0) + (25 if has_multi_source else 0) + (25 if has_engagement else 0) + (15 if has_history else 0) + (15 if niche.strip() else 0)
    normalized_score = round((raw_total / max(1, max_possible)) * 100)
    trend.trend_score = max(0, min(100, normalized_score))
    trend.score_status = "Scored"

    if has_engagement and (has_multi_source or has_history):
        trend.data_confidence = "high"
    elif has_engagement or has_multi_source:
        trend.data_confidence = "medium"
    else:
        trend.data_confidence = "low"

    trend.why_interesting = _build_why_interesting(trend, niche, sufficient=True)
    return trend


def _build_why_interesting(trend: NormalizedTrend, niche: str, sufficient: bool) -> str:
    parts: list[str] = []
    if len(trend.sources) > 1:
        parts.append(f"Appears across {len(trend.sources)} independent sources.")
    if "engagement_rate_pct" in trend.calculated_metrics:
        parts.append(
            f"Observed engagement ratio of {trend.calculated_metrics['engagement_rate_pct']}%."
        )
    if niche.strip():
        parts.append(f"Relevant to '{niche}' workflows.")
    if not sufficient:
        parts.append("Limited public metrics available; treat as an exploratory research lead.")
    return " ".join(parts) or "Public topic lead for further verification."
