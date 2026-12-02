"""Phase 2 tests: Research providers, normalization, scoring, caching, and API."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
for p in (str(REPO_ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.api.research_routes import get_discovery_engine
from app.database.session import get_db, seed_initial_data
from app.main import create_app
from app.models.entities import Base
from engine.research.discovery import TrendDiscoveryEngine
from engine.research.normalization import normalize_raw_items
from engine.research.scoring import score_trend
from providers.research.base import ProviderRateLimitError, RawTrendItem, ResearchQuery
from providers.research.manual import ManualResearchProvider
from providers.research.rss import RSSResearchProvider, parse_rss_xml
from providers.research.youtube import YouTubeResearchProvider


# ---------------------------------------------------------------------------
# Provider unit tests (mocked HTTP)
# ---------------------------------------------------------------------------


def test_youtube_provider_mocked_success() -> None:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def handler(request: httpx.Request) -> httpx.Response:
        if "youtube/v3/search" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": {"videoId": "vid123"},
                            "snippet": {
                                "title": "James Webb Discovers Distant Galaxy",
                                "description": "Astronomy update on JWST deep field.",
                                "channelTitle": "SpaceBrief",
                                "publishedAt": now_iso,
                            },
                        }
                    ]
                },
            )
        if "youtube/v3/videos" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "vid123",
                            "statistics": {
                                "viewCount": "50000",
                                "likeCount": "3200",
                                # commentCount intentionally omitted to test unavailable tracking
                            },
                        }
                    ]
                },
            )
        return httpx.Response(404)

    provider = YouTubeResearchProvider(
        api_key="test-key",
        transport=httpx.MockTransport(handler),
    )
    items = asyncio.run(provider.search(ResearchQuery(keyword="James Webb", platform="youtube")))
    assert len(items) == 1
    assert items[0].title == "James Webb Discovers Distant Galaxy"
    assert items[0].observed_metrics["viewCount"] == 50000
    assert items[0].observed_metrics["likeCount"] == 3200
    assert "commentCount" in items[0].unavailable_metrics


def test_youtube_provider_rate_limit_error() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            json={"error": {"message": "The request cannot be completed because you have exceeded your quota."}},
        )

    provider = YouTubeResearchProvider(
        api_key="test-key",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderRateLimitError):
        asyncio.run(provider.search(ResearchQuery(keyword="space")))


def test_rss_provider_mocked_feeds_and_date_filter() -> None:
    recent_date = (datetime.now(timezone.utc) - timedelta(hours=6)).strftime("%a, %d %b %Y %H:%M:%S GMT")
    old_date = (datetime.now(timezone.utc) - timedelta(days=45)).strftime("%a, %d %b %Y %H:%M:%S GMT")

    rss_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Science Daily Mock</title>
        <item>
          <title>Deep Ocean Bioluminescence Study</title>
          <link>https://example.org/ocean</link>
          <description>Researchers mapped glowing species.</description>
          <pubDate>{recent_date}</pubDate>
        </item>
        <item>
          <title>Old Ocean Study</title>
          <link>https://example.org/old</link>
          <description>Older archive item.</description>
          <pubDate>{old_date}</pubDate>
        </item>
      </channel>
    </rss>"""

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=rss_xml)

    provider = RSSResearchProvider(
        default_feeds=["https://example.org/rss.xml"],
        transport=httpx.MockTransport(handler),
    )
    items = asyncio.run(provider.search(ResearchQuery(keyword="ocean", time_range="7d")))
    assert len(items) == 1
    assert items[0].title == "Deep Ocean Bioluminescence Study"
    assert items[0].source_url == "https://example.org/ocean"

    # Also test Atom parsing helper
    atom_xml = f"""<?xml version="1.0" encoding="utf-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <title>Atom Mock</title>
      <entry>
        <title>Quantum Battery Milestone</title>
        <link href="https://example.org/atom1" />
        <updated>{datetime.now(timezone.utc).isoformat()}</updated>
        <summary>Lab demonstration summary.</summary>
      </entry>
    </feed>"""
    atom_items = parse_rss_xml(atom_xml, "https://example.org/atom.xml")
    assert len(atom_items) == 1
    assert atom_items[0].title == "Quantum Battery Milestone"


def test_manual_research_provider() -> None:
    provider = ManualResearchProvider()
    assert provider.get_status().available is True
    items = asyncio.run(provider.search(ResearchQuery(keyword="Black Holes", niche="Space")))
    assert len(items) == 2
    assert "Black Holes" in items[0].title
    assert items[0].observed_metrics == {}


# ---------------------------------------------------------------------------
# Normalization & Transparent Scoring tests
# ---------------------------------------------------------------------------


def test_normalization_and_insufficient_data_scoring() -> None:
    now = datetime.now(timezone.utc)
    manual_only = [
        RawTrendItem(
            title="Black Holes Explained",
            summary="Manual anchor",
            provider="manual",
            platform="youtube",
            source_name="Wikipedia",
            source_url="https://en.wikipedia.org/wiki/Black_hole",
            published_at=now,
            keywords=["black", "holes"],
            observed_metrics={},
            unavailable_metrics=["view_count"],
        )
    ]
    normalized = normalize_raw_items(manual_only)
    assert len(normalized) == 1
    scored = score_trend(normalized[0], niche="Space")
    assert scored.trend_score is None
    assert scored.score_status == "Not enough data"
    assert scored.data_confidence == "low"


def test_scoring_with_engagement_and_history() -> None:
    now = datetime.now(timezone.utc)
    items = [
        RawTrendItem(
            title="Fusion Energy Net Gain",
            summary="Lab milestone",
            provider="youtube",
            platform="youtube",
            source_name="YouTube · ScienceChannel",
            source_url="https://youtube.com/watch?v=abc",
            published_at=now - timedelta(hours=4),
            keywords=["fusion", "energy"],
            observed_metrics={"viewCount": 20000, "likeCount": 1400, "commentCount": 120},
        ),
        RawTrendItem(
            title="Fusion Energy Net Gain",
            summary="Press coverage",
            provider="rss",
            platform="all",
            source_name="RSS · ScienceDaily",
            source_url="https://example.org/fusion",
            published_at=now - timedelta(hours=5),
            keywords=["fusion"],
            observed_metrics={},
        ),
    ]
    normalized = normalize_raw_items(items)
    assert len(normalized) == 1  # Deduplicated across YouTube + RSS
    scored = score_trend(
        normalized[0],
        niche="Science",
        historical_observation_count=2,
        previous_view_count=10000,
    )
    assert scored.trend_score is not None
    assert 0 <= scored.trend_score <= 100
    assert scored.score_status == "Scored"
    assert scored.data_confidence == "high"
    assert scored.calculated_metrics["observed_view_growth_pct"] == 100.0


# ---------------------------------------------------------------------------
# Research API, Caching & Saved Ideas tests
# ---------------------------------------------------------------------------


@pytest.fixture()
def research_client(tmp_path: Path):
    db_file = tmp_path / "test_research.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    with TestingSessionLocal() as db:
        seed_initial_data(db)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_engine() -> TrendDiscoveryEngine:
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        def yt_handler(request: httpx.Request) -> httpx.Response:
            if "youtube/v3/search" in str(request.url):
                return httpx.Response(
                    200,
                    json={
                        "items": [
                            {
                                "id": {"videoId": "yt999"},
                                "snippet": {
                                    "title": "Why Saturn Has Rings",
                                    "description": "Short astronomy explainer.",
                                    "channelTitle": "AstroShorts",
                                    "publishedAt": now_iso,
                                },
                            }
                        ]
                    },
                )
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "yt999",
                            "statistics": {"viewCount": "15000", "likeCount": "900", "commentCount": "45"},
                        }
                    ]
                },
            )

        return TrendDiscoveryEngine(
            providers=[
                YouTubeResearchProvider(api_key="mock-key", transport=httpx.MockTransport(yt_handler)),
                ManualResearchProvider(),
            ],
            cache_ttl_seconds=3600,
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_discovery_engine] = override_engine

    with TestClient(app) as client:
        yield client


def test_research_api_search_cache_detail_save_delete(research_client: TestClient) -> None:
    # 1. Providers status
    prov_resp = research_client.get("/api/research/providers")
    assert prov_resp.status_code == 200
    assert len(prov_resp.json()) >= 2

    # 2. Search (uncached first)
    search_payload = {
        "keyword": "Saturn Rings",
        "niche": "Space",
        "platform": "all",
        "region": "US",
        "language": "en",
        "time_range": "7d",
    }
    s1 = research_client.post("/api/research/search", json=search_payload)
    assert s1.status_code == 200
    d1 = s1.json()
    assert d1["cached"] is False
    assert len(d1["trends"]) >= 2

    yt_trend = next(t for t in d1["trends"] if "youtube" in t["providers"])
    assert yt_trend["trend_score"] is not None

    # 3. Search again -> served from SQLite cache
    s2 = research_client.post("/api/research/search", json=search_payload)
    assert s2.status_code == 200
    assert s2.json()["cached"] is True

    # 4. Trend list & detail
    trends_list = research_client.get("/api/research/trends")
    assert trends_list.status_code == 200
    assert len(trends_list.json()) >= 2

    detail = research_client.get(f"/api/research/trends/{yt_trend['trend_id']}")
    assert detail.status_code == 200
    assert detail.json()["title"] == "Why Saturn Has Rings"

    # 5. Opportunity analysis
    opp = research_client.post(
        "/api/research/opportunities",
        json={"topic": "Why Saturn Has Rings", "niche": "Space", "keywords": ["saturn", "rings"]},
    )
    assert opp.status_code == 200
    assert len(opp.json()["angles"]) == 6

    # 6. Save idea & delete idea
    save_resp = research_client.post(
        "/api/research/save",
        json={
            "trend_id": yt_trend["trend_id"],
            "title": yt_trend["title"],
            "summary": yt_trend["summary"],
            "platform": yt_trend["platform"],
            "niche": "Space",
            "keywords": yt_trend["keywords"],
            "sources": yt_trend["sources"],
            "observed_metrics": yt_trend["observed_metrics"],
            "trend_score": yt_trend["trend_score"],
            "score_status": yt_trend["score_status"],
            "score_factors": yt_trend["score_factors"],
            "why_interesting": yt_trend["why_interesting"],
            "data_confidence": yt_trend["data_confidence"],
        },
    )
    assert save_resp.status_code == 201
    idea_id = save_resp.json()["id"]

    saved_list = research_client.get("/api/research/saved")
    assert saved_list.status_code == 200
    assert len(saved_list.json()) == 1

    del_resp = research_client.delete(f"/api/research/saved/{idea_id}")
    assert del_resp.status_code == 204
    assert research_client.get("/api/research/saved").json() == []
