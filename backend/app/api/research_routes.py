"""FastAPI routes for Phase 2 Trend Discovery & Research Engine."""

from __future__ import annotations

from dataclasses import asdict
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.secrets import get_provider_secret
from app.database.session import get_db
from app.models.entities import CreatorProfile, Project, SavedIdea, TrendObservation
from app.schemas.research import (
    AutoResearchRequest,
    AutoResearchResponse,
    ContentAngleSchema,
    OpportunityRequest,
    OpportunityResponse,
    ProviderStatusSchema,
    ResearchSearchRequest,
    ResearchSearchResponse,
    SavedIdeaResponse,
    SaveIdeaRequest,
    TrendItemSchema,
)
from engine.research.auto_research import AutoResearchEngine
from engine.research.discovery import TrendDiscoveryEngine
from engine.research.opportunities import analyze_opportunities
from providers.research.base import ResearchQuery
from providers.research.crossref import CrossrefResearchProvider
from providers.research.gemini_grounding import GeminiGroundingResearchProvider
from providers.research.google_trends import GoogleTrendsProvider
from providers.research.manual import ManualResearchProvider
from providers.research.openalex import OpenAlexResearchProvider
from providers.research.rss import RSSResearchProvider
from providers.research.wikipedia import WikipediaResearchProvider
from providers.research.youtube import YouTubeResearchProvider

research_router = APIRouter(prefix="/research", tags=["Research"])


def get_discovery_engine() -> TrendDiscoveryEngine:
    """Build the TrendDiscoveryEngine from current runtime configuration."""
    providers = [
        YouTubeResearchProvider(api_key=settings.youtube_api_key),
        GoogleTrendsProvider(enabled=settings.google_trends_enabled),
        RSSResearchProvider(default_feeds=settings.rss_feeds_list),
        ManualResearchProvider(),
    ]
    return TrendDiscoveryEngine(
        providers=providers,
        cache_ttl_seconds=settings.research_cache_ttl,
        max_concurrent=settings.reelforge_max_concurrent_research,
    )


@research_router.get("/providers", response_model=list[ProviderStatusSchema])
def list_providers(
    engine: TrendDiscoveryEngine = Depends(get_discovery_engine),
) -> list[dict]:
    """Return availability and limitations of all registered research providers."""
    return engine.list_provider_statuses()


@research_router.get("/trends", response_model=list[TrendItemSchema])
def list_recent_trends(
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[TrendItemSchema]:
    """Return recently observed trends stored in SQLite."""
    rows = (
        db.query(TrendObservation)
        .order_by(TrendObservation.observed_at.desc(), TrendObservation.id.desc())
        .limit(limit)
        .all()
    )
    return [
        TrendItemSchema(
            trend_id=r.trend_id,
            topic_key=r.topic_key,
            title=r.title,
            summary=r.summary,
            platform=r.platform,
            providers=r.providers,
            sources=r.sources,
            published_at=r.published_at,
            observed_at=r.observed_at,
            keywords=r.keywords,
            observed_metrics=r.observed_metrics,
            unavailable_metrics=r.unavailable_metrics,
            calculated_metrics=r.calculated_metrics,
            why_interesting=r.why_interesting,
            data_confidence=r.data_confidence,
            trend_score=r.trend_score,
            score_status=r.score_status,
            score_factors=r.score_factors,
        )
        for r in rows
    ]


@research_router.post("/search", response_model=ResearchSearchResponse)
async def search_trends(
    payload: ResearchSearchRequest,
    db: Session = Depends(get_db),
    engine: TrendDiscoveryEngine = Depends(get_discovery_engine),
) -> dict:
    """Execute a multi-provider trend discovery search."""
    if not payload.keyword.strip() and not payload.niche.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide a keyword/topic or niche to search.",
        )

    if payload.profile_id is not None:
        profile = db.query(CreatorProfile).filter(CreatorProfile.id == payload.profile_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Creator profile not found")

    query = ResearchQuery(
        keyword=payload.keyword,
        niche=payload.niche,
        platform=payload.platform,
        region=payload.region,
        language=payload.language,
        time_range=payload.time_range,
        limit=payload.limit,
        rss_feeds=settings.rss_feeds_list,
    )
    return await engine.discover(
        db=db,
        query=query,
        profile_id=payload.profile_id,
        use_cache=payload.use_cache,
    )


@research_router.get("/trends/{trend_id}", response_model=TrendItemSchema)
def get_trend_detail(trend_id: str, db: Session = Depends(get_db)) -> TrendItemSchema:
    """Retrieve the latest stored observation for a specific trend_id."""
    row = (
        db.query(TrendObservation)
        .filter(TrendObservation.trend_id == trend_id)
        .order_by(TrendObservation.observed_at.desc(), TrendObservation.id.desc())
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Trend observation not found")
    return TrendItemSchema(
        trend_id=row.trend_id,
        topic_key=row.topic_key,
        title=row.title,
        summary=row.summary,
        platform=row.platform,
        providers=row.providers,
        sources=row.sources,
        published_at=row.published_at,
        observed_at=row.observed_at,
        keywords=row.keywords,
        observed_metrics=row.observed_metrics,
        unavailable_metrics=row.unavailable_metrics,
        calculated_metrics=row.calculated_metrics,
        why_interesting=row.why_interesting,
        data_confidence=row.data_confidence,
        trend_score=row.trend_score,
        score_status=row.score_status,
        score_factors=row.score_factors,
    )


@research_router.post(
    "/save",
    response_model=SavedIdeaResponse,
    status_code=status.HTTP_201_CREATED,
)
def save_idea(payload: SaveIdeaRequest, db: Session = Depends(get_db)) -> SavedIdea:
    """Save a researched topic idea to SQLite."""
    if payload.profile_id is not None:
        if not db.query(CreatorProfile).filter(CreatorProfile.id == payload.profile_id).first():
            raise HTTPException(status_code=404, detail="Creator profile not found")
    if payload.project_id is not None:
        if not db.query(Project).filter(Project.id == payload.project_id).first():
            raise HTTPException(status_code=404, detail="Project not found")

    idea = SavedIdea(**payload.model_dump())
    db.add(idea)
    db.commit()
    db.refresh(idea)
    return idea


@research_router.get("/saved", response_model=list[SavedIdeaResponse])
def list_saved_ideas(db: Session = Depends(get_db)) -> list[SavedIdea]:
    """List all saved topic ideas."""
    return db.query(SavedIdea).order_by(SavedIdea.created_at.desc(), SavedIdea.id.desc()).all()


@research_router.delete("/saved/{idea_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_idea(idea_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a saved topic idea."""
    idea = db.query(SavedIdea).filter(SavedIdea.id == idea_id).first()
    if not idea:
        raise HTTPException(status_code=404, detail="Saved idea not found")
    db.delete(idea)
    db.commit()


@research_router.post("/opportunities", response_model=OpportunityResponse)
def get_topic_opportunities(payload: OpportunityRequest) -> OpportunityResponse:
    """Generate 6 structured content angles for a researched topic."""
    analysis = analyze_opportunities(
        topic=payload.topic,
        niche=payload.niche,
        keywords=payload.keywords,
        ai_provider=settings.reelforge_ai_provider,
    )
    return OpportunityResponse(
        topic=analysis.topic,
        generation_mode=analysis.generation_mode,
        angles=[ContentAngleSchema(**asdict(a)) for a in analysis.angles],
    )


def get_auto_research_engine() -> AutoResearchEngine:
    """Build AutoResearchEngine with free official APIs + optional Gemini grounding."""
    gemini_key = get_provider_secret("gemini", settings.gemini_api_key, "GEMINI_API_KEY")
    return AutoResearchEngine(
        wikipedia=WikipediaResearchProvider(),
        openalex=OpenAlexResearchProvider(),
        crossref=CrossrefResearchProvider(),
        gemini_grounding=GeminiGroundingResearchProvider(api_key=gemini_key),
        cache_ttl_seconds=settings.research_cache_ttl,
        max_concurrent=settings.reelforge_max_concurrent_research,
    )


@research_router.get("/auto/providers", response_model=list[ProviderStatusSchema])
def list_auto_research_providers(
    auto_engine: AutoResearchEngine = Depends(get_auto_research_engine),
) -> list[dict]:
    """Return availability and limitations of automated topic-research providers."""
    return auto_engine.list_provider_statuses()


@research_router.post("/auto", response_model=AutoResearchResponse)
async def run_auto_research(
    payload: AutoResearchRequest,
    db: Session = Depends(get_db),
    auto_engine: AutoResearchEngine = Depends(get_auto_research_engine),
) -> dict:
    """Automatically collect credible sources, excerpts, conflicts, and gaps for a topic."""
    if not payload.topic.strip():
        raise HTTPException(status_code=422, detail="Topic is required for automated research.")
    return await auto_engine.research(
        db=db,
        topic=payload.topic,
        mode=payload.mode,
        niche=payload.niche,
        use_cache=payload.use_cache,
    )
