"""Automated Research & Evidence Collection Engine (Phase 3.1).

Automatically queries free official APIs (Wikipedia, OpenAlex, Crossref) and
optional Gemini Google Search Grounding with bounded concurrency, SSRF guards,
deduplication, conflict detection, and SQLite caching.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict
import logging
import re
from typing import Any

from sqlalchemy.orm import Session

from engine.research.cache import build_cache_key, get_cached_payload, set_cached_payload
from engine.research.security import validate_safe_public_url
from providers.research.crossref import CrossrefResearchProvider
from providers.research.gemini_grounding import GeminiGroundingResearchProvider
from providers.research.openalex import OpenAlexResearchProvider
from providers.research.wikipedia import WikipediaResearchProvider

logger = logging.getLogger("reelforge.auto_research")

MODE_TARGETS: dict[str, tuple[int, int]] = {
    "quick": (3, 5),
    "standard": (5, 10),
    "deep": (15, 20),
}

_DISPUTE_MARKERS = re.compile(
    r"\b(disputed|debated|uncertain|unknown|undeciphered|controversy|scholars disagree|"
    r"no consensus|hypothesized|circa|c\.\s*\d|between \d+ and \d+)\b",
    re.IGNORECASE,
)


def generate_search_queries(topic: str, mode: str = "standard", niche: str = "") -> list[str]:
    clean = topic.strip()
    if not clean:
        return []
    queries = [clean]
    if mode in ("standard", "deep"):
        queries.append(f"{clean} scientific historical evidence")
    if mode == "deep":
        queries.append(f"{clean} timeline origin")
        queries.append(f"{clean} debate controversy unexplained")
    if niche.strip() and niche.strip().lower() not in clean.lower():
        queries.append(f"{clean} {niche.strip()}")
    return list(dict.fromkeys(queries))


def generate_research_questions(topic: str) -> list[str]:
    clean = topic.strip()
    return [
        f"What do primary or scholarly sources establish about {clean}?",
        f"What key dates, figures, or measurements are verified for {clean}?",
        f"Where do credible sources disagree or note uncertainty about {clean}?",
    ]


def _detect_conflicts_and_gaps(
    topic: str,
    sources: list[dict[str, Any]],
    target_min: int,
) -> tuple[list[dict[str, str]], list[str]]:
    conflicts: list[dict[str, str]] = []
    gaps: list[str] = []

    if not sources:
        gaps.append(f"No credible public sources were retrieved for '{topic}'.")
        return conflicts, gaps

    # Detect explicit scholarly/historical uncertainty or disagreement in excerpts
    years_by_source: list[tuple[str, set[str]]] = []
    for src in sources:
        excerpt = str(src.get("excerpt") or "")
        title = str(src.get("title") or "Source")
        if _DISPUTE_MARKERS.search(excerpt):
            conflicts.append(
                {
                    "type": "uncertainty_or_debate",
                    "description": f"Source '{title}' notes scholarly debate, uncertainty, or an approximate range.",
                    "source_url": str(src.get("url") or ""),
                }
            )
        yrs = set(re.findall(r"\b(?:1\d{3}|20[0-2]\d|\d{1,2}\s*(?:BC|BCE|AD|CE))\b", excerpt))
        if yrs:
            years_by_source.append((title, yrs))

    # Check if different sources cite different years/eras
    if len(years_by_source) >= 2:
        all_year_sets = [ys for _, ys in years_by_source]
        union_years = set().union(*all_year_sets)
        if len(union_years) >= 3 and len(conflicts) < 4:
            conflicts.append(
                {
                    "type": "date_variation",
                    "description": (
                        f"Multiple dates/eras appear across sources ({', '.join(sorted(union_years)[:5])}); "
                        "verify exact chronology in context."
                    ),
                    "source_url": str(sources[0].get("url") or ""),
                }
            )

    if len(sources) < target_min:
        gaps.append(
            f"Retrieved {len(sources)} unique source(s), below the {target_min}-source mode target."
        )

    has_primary = any(s.get("source_type") == "primary" for s in sources)
    if not has_primary:
        gaps.append(
            "No primary/peer-reviewed academic papers matched directly; verify claims against primary literature where possible."
        )

    return conflicts, gaps


class AutoResearchEngine:
    """Coordinates automated multi-source evidence collection."""

    def __init__(
        self,
        wikipedia: WikipediaResearchProvider | None = None,
        openalex: OpenAlexResearchProvider | None = None,
        crossref: CrossrefResearchProvider | None = None,
        gemini_grounding: GeminiGroundingResearchProvider | None = None,
        cache_ttl_seconds: int = 3600,
        max_concurrent: int = 3,
    ) -> None:
        self.wikipedia = wikipedia or WikipediaResearchProvider()
        self.openalex = openalex or OpenAlexResearchProvider()
        self.crossref = crossref or CrossrefResearchProvider()
        self.gemini_grounding = gemini_grounding or GeminiGroundingResearchProvider()
        self.cache_ttl_seconds = cache_ttl_seconds
        self.max_concurrent = max(1, max_concurrent)

    def list_provider_statuses(self) -> list[dict[str, Any]]:
        return [
            asdict(self.wikipedia.get_status()),
            asdict(self.openalex.get_status()),
            asdict(self.crossref.get_status()),
            asdict(self.gemini_grounding.get_status()),
        ]

    async def research(
        self,
        db: Session,
        topic: str,
        mode: str = "standard",
        niche: str = "",
        use_cache: bool = True,
    ) -> dict[str, Any]:
        clean_mode = mode if mode in MODE_TARGETS else "standard"
        target_min, target_max = MODE_TARGETS[clean_mode]
        queries = generate_search_queries(topic, mode=clean_mode, niche=niche)
        questions = generate_research_questions(topic)

        cache_key = build_cache_key(
            {
                "kind": "auto_research_v1",
                "topic": topic.strip().lower(),
                "mode": clean_mode,
                "niche": niche.strip().lower(),
                "gemini_enabled": self.gemini_grounding.get_status().available,
            }
        )
        if use_cache:
            cached = get_cached_payload(db, cache_key)
            if cached is not None:
                return {**cached, "cached": True}

        semaphore = asyncio.Semaphore(self.max_concurrent)
        warnings: list[str] = []
        providers_used: list[str] = []

        async def _guarded(name: str, coro):
            async with semaphore:
                try:
                    res = await coro
                    if res and name not in providers_used:
                        providers_used.append(name)
                    return res
                except Exception as exc:
                    logger.warning("Auto-research provider %s failed: %s", name, exc)
                    warnings.append(f"[{name}] Unavailable or failed: {exc}")
                    return []

        per_provider_limit = 2 if clean_mode == "quick" else (4 if clean_mode == "standard" else 6)
        tasks = [
            _guarded("wikipedia", self.wikipedia.search_articles(queries[0], limit=per_provider_limit)),
            _guarded("openalex", self.openalex.search_works(queries[0], limit=per_provider_limit)),
        ]
        if clean_mode in ("standard", "deep"):
            tasks.append(
                _guarded("crossref", self.crossref.search_works(queries[0], limit=per_provider_limit))
            )
        if clean_mode == "deep" and len(queries) > 1:
            for extra_q in queries[1:3]:
                tasks.append(_guarded("wikipedia", self.wikipedia.search_articles(extra_q, limit=2)))
                tasks.append(_guarded("openalex", self.openalex.search_works(extra_q, limit=3)))

        if self.gemini_grounding.get_status().available:
            tasks.append(
                _guarded(
                    "gemini_grounding",
                    self.gemini_grounding.search_grounded(queries[0], limit=per_provider_limit),
                )
            )

        batches = await asyncio.gather(*tasks)

        # Deduplicate by canonical URL and normalized title, validate safe URLs
        seen_urls: set[str] = set()
        seen_titles: set[str] = set()
        collected: list[dict[str, Any]] = []

        # Prioritize primary / encyclopedic / web_grounded cleanly
        raw_all = [item for batch in batches for item in batch]
        for item in raw_all:
            url = str(item.get("url") or "").strip()
            title_key = re.sub(r"[^a-z0-9]+", " ", str(item.get("title") or "").lower()).strip()
            ok, _ = validate_safe_public_url(url)
            if not ok or not title_key:
                continue
            if url in seen_urls or title_key in seen_titles:
                continue
            seen_urls.add(url)
            seen_titles.add(title_key)
            collected.append(item)
            if len(collected) >= target_max:
                break

        conflicts, gaps = _detect_conflicts_and_gaps(topic, collected, target_min)

        payload = {
            "topic": topic.strip(),
            "mode": clean_mode,
            "target_range": f"{target_min}-{target_max}",
            "queries_generated": queries,
            "research_questions": questions,
            "sources": collected,
            "conflicts": conflicts,
            "knowledge_gaps": gaps,
            "providers_used": providers_used,
            "warnings": warnings,
            "cached": False,
        }

        set_cached_payload(
            db,
            cache_key=cache_key,
            query_summary=f"auto:{clean_mode}:{topic.strip()[:120]}",
            payload=payload,
            ttl_seconds=self.cache_ttl_seconds,
        )
        return payload
