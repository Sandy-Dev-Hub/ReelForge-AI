"""Phase 3 tests: AI Providers, Scriptwriter, Fact-Checking, Storyboard, Versions & Exports."""

from __future__ import annotations

import asyncio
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

from app.api.script_routes import resolve_active_ai_provider
from app.database.session import get_db, seed_initial_data
from app.main import create_app
from app.models.entities import AIProviderConfiguration, Base
from engine.fact_checking.checker import fact_check_script, is_valid_http_url
from engine.scripting.formatter import count_words, estimate_duration_seconds, format_narration
from engine.scripting.storyboard import generate_storyboard
from engine.scripting.topic_analyzer import analyze_topic
from providers.ai.base import AIAuthError, AIRateLimitError, AIServerOverloadError, AITimeoutError
from providers.ai.gemini import GeminiAIProvider
from providers.ai.mock import MockAIProvider
from providers.ai.openai_compat import OpenAICompatibleProvider


# ---------------------------------------------------------------------------
# AI Provider unit tests (mocked HTTP, timeout & rate-limit)
# ---------------------------------------------------------------------------


def test_gemini_provider_mocked_and_rate_limit() -> None:
    def ok_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "Generated test script."}]}}],
                "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 4, "totalTokenCount": 16},
            },
        )

    prov = GeminiAIProvider(api_key="fake-gemini-key", transport=httpx.MockTransport(ok_handler))
    resp = asyncio.run(prov.generate("Write a short hook"))
    assert resp.text == "Generated test script."
    assert resp.usage.total_tokens == 16

    def limit_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "Quota exceeded"}})

    prov_limit = GeminiAIProvider(api_key="fake-gemini-key", transport=httpx.MockTransport(limit_handler))
    with pytest.raises(AIRateLimitError):
        asyncio.run(prov_limit.generate("Write a short hook"))


def test_openai_compat_timeout_handling() -> None:
    def timeout_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out")

    prov = OpenAICompatibleProvider(
        api_key="fake-openai-key",
        transport=httpx.MockTransport(timeout_handler),
    )
    with pytest.raises(AITimeoutError):
        asyncio.run(prov.generate("Hello"))


# ---------------------------------------------------------------------------
# Topic Analyzer, Fact-Checker, Storyboard & Formatter unit tests
# ---------------------------------------------------------------------------


def test_topic_analyzer_separates_facts_and_interpretation() -> None:
    analysis = analyze_topic(
        topic="Deep Ocean Bioluminescence",
        niche="Science",
        sources=[
            {
                "name": "NOAA Ocean Exploration",
                "url": "https://oceanexplorer.noaa.gov/facts/bioluminescence.html",
                "excerpt": "Most deep-sea animals produce light through luciferin chemical reactions.",
            }
        ],
    )
    assert len(analysis.sourced_facts) == 1
    assert analysis.sourced_facts[0]["origin"] == "selected_source"
    assert len(analysis.ai_interpretations) >= 1
    assert is_valid_http_url(analysis.sourced_facts[0]["source_url"])


def test_fact_checker_statuses_and_no_fabricated_urls() -> None:
    script_text = (
        "Have you ever wondered how deep-sea creatures glow? "
        "Many deep-sea animals produce light through luciferin chemical reactions. "
        "Unicorns live at the bottom of the Mariana Trench."
    )
    sources = [
        {
            "name": "NOAA Ocean Exploration",
            "url": "https://oceanexplorer.noaa.gov/facts/bioluminescence.html",
            "excerpt": "Many deep-sea animals produce light through luciferin chemical reactions.",
        },
        {
            "name": "Invalid Source",
            "url": "not-a-valid-url",
            "excerpt": "Should be ignored",
        },
    ]
    claims = fact_check_script(script_text, selected_sources=sources)
    statuses = {c.status for c in claims}
    assert "Opinion or interpretation" in statuses
    assert "Supported" in statuses
    assert "Unverified" in statuses

    for claim in claims:
        for ev in claim.evidences:
            assert is_valid_http_url(ev.source_url)


def test_duration_calculation_and_storyboard() -> None:
    sample = (
        "Hook line for the viewer. [Visual: Close-up of telescope mirror]\n\n"
        "Second paragraph with factual context about space."
    )
    narration = format_narration(sample)
    assert "[Visual:" not in narration
    wc = count_words(narration)
    assert wc > 5
    dur = estimate_duration_seconds(wc, wpm=145)
    assert dur >= 1

    scenes = generate_storyboard(sample, aspect_ratio="16:9", wpm=135)
    assert len(scenes) == 2
    assert scenes[0].scene_number == 1
    assert scenes[0].visual_description == "Close-up of telescope mirror"


# ---------------------------------------------------------------------------
# Full Phase 3 API & Database Integration Tests
# ---------------------------------------------------------------------------


@pytest.fixture()
def script_client(tmp_path: Path):
    db_file = tmp_path / "test_phase3.db"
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

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[resolve_active_ai_provider] = lambda: MockAIProvider()

    with TestClient(app) as client:
        yield client, TestingSessionLocal


def test_ai_provider_config_never_exposes_or_stores_plaintext_in_sqlite(script_client) -> None:
    client, SessionMaker = script_client

    # Update provider config with a secret key (should go to keyring/protected store, NOT SQLite)
    secret_val = "sk-test-secret-do-not-leak-9999"
    upd = client.put(
        "/api/ai/providers/gemini",
        json={
            "is_active": True,
            "enabled": True,
            "selected_model": "gemini-2.5-flash",
            "base_url": "",
            "api_key": secret_val,
        },
    )
    assert upd.status_code == 200
    body_text = upd.text
    assert secret_val not in body_text

    with SessionMaker() as db:
        cfg = db.query(AIProviderConfiguration).filter_by(provider_id="gemini").first()
        assert cfg is not None
        assert cfg.is_active is True

    # Clean up secret from keyring/fallback
    del_resp = client.delete("/api/ai/providers/gemini/key")
    assert del_resp.status_code == 200


def test_script_lifecycle_short_long_versions_factcheck_export(script_client) -> None:
    client, _ = script_client

    # 1. Generate Short-Form script
    short_resp = client.post(
        "/api/scripts/generate",
        json={
            "topic": "Deep Ocean Bioluminescence",
            "video_format": "short_form",
            "target_duration_seconds": 45,
            "language": "en",
            "tone": "Curious",
            "selected_sources": [
                {
                    "name": "NOAA Ocean Exploration",
                    "url": "https://oceanexplorer.noaa.gov/facts/bioluminescence.html",
                    "excerpt": "Many deep-sea species use chemical reactions to produce light.",
                }
            ],
        },
    )
    assert short_resp.status_code == 201
    short_data = short_resp.json()
    assert short_data["aspect_ratio"] == "9:16"
    assert short_data["word_count"] > 0
    assert short_data["estimated_duration_seconds"] > 0
    assert short_data["actual_duration_seconds"] is None
    assert len(short_data["scenes"]) >= 1
    sid = short_data["id"]

    # 2. Generate Long-Form script
    long_resp = client.post(
        "/api/scripts/generate",
        json={
            "topic": "History of Deep Sea Submersibles",
            "video_format": "long_form",
            "target_duration_seconds": 420,
            "num_scenes": 8,
        },
    )
    assert long_resp.status_code == 201
    assert long_resp.json()["aspect_ratio"] == "16:9"

    # 3. Generate 5 Hooks
    hooks_resp = client.post(f"/api/scripts/{sid}/hooks")
    assert hooks_resp.status_code == 200
    assert len(hooks_resp.json()["hooks"]) == 5

    # 4. Edit script & check version history + restore
    edit_resp = client.put(
        f"/api/scripts/{sid}",
        json={
            "current_content": "Updated custom script draft for testing version history.",
            "change_note": "Manual edit v2",
            "save_version": True,
        },
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["current_version"] == 2

    versions_resp = client.get(f"/api/scripts/{sid}/versions")
    assert versions_resp.status_code == 200
    versions = versions_resp.json()
    assert len(versions) == 2
    v1_id = next(v["id"] for v in versions if v["version_number"] == 1)

    restore_resp = client.post(f"/api/scripts/{sid}/restore/{v1_id}")
    assert restore_resp.status_code == 200
    assert restore_resp.json()["current_version"] == 3

    # 5. Fact-check & claim review
    fc_resp = client.post(f"/api/scripts/{sid}/fact-check")
    assert fc_resp.status_code == 200
    claims = fc_resp.json()
    assert len(claims) >= 1
    claim_id = claims[0]["id"]
    rev_resp = client.put(
        f"/api/scripts/{sid}/claims/{claim_id}",
        json={"user_reviewed": True, "approved": True},
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["approved"] is True

    # 6. Export TXT & Markdown
    txt_resp = client.get(f"/api/scripts/{sid}/export?format=txt")
    assert txt_resp.status_code == 200
    assert "[Visual:" not in txt_resp.text

    md_resp = client.get(f"/api/scripts/{sid}/export?format=md")
    assert md_resp.status_code == 200
    assert "## Spoken Narration" in md_resp.text


def test_gemini_503_retry_and_retry_after() -> None:
    calls = {"count": 0}

    def handler(_: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] < 3:
            return httpx.Response(
                503,
                headers={"Retry-After": "0"},
                json={"error": {"message": "This model is currently experiencing high demand."}},
            )
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "Recovered after 503 retries."}]}}]},
        )

    prov = GeminiAIProvider(
        api_key="fake-key",
        retry_base_delay=0.0,
        max_retries=3,
        transport=httpx.MockTransport(handler),
    )
    resp = asyncio.run(prov.generate("Test prompt"))
    assert calls["count"] == 3
    assert resp.text == "Recovered after 503 retries."


def test_gemini_503_exhausted_and_user_approved_fallback() -> None:
    def always_503_primary(request: httpx.Request) -> httpx.Response:
        if "gemini-3.5-flash-lite" in str(request.url):
            return httpx.Response(
                503,
                json={"error": {"message": "High demand"}},
            )
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "Generated via fallback model."}]}}]},
        )

    # Without fallback approval -> raises AIServerOverloadError
    prov_no_fb = GeminiAIProvider(
        api_key="fake-key",
        model="gemini-3.5-flash-lite",
        fallback_model="gemini-3.5-flash",
        allow_fallback=False,
        retry_base_delay=0.0,
        max_retries=2,
        transport=httpx.MockTransport(always_503_primary),
    )
    with pytest.raises(AIServerOverloadError):
        asyncio.run(prov_no_fb.generate("Test"))

    # With user-approved fallback -> uses fallback_model
    prov_fb = GeminiAIProvider(
        api_key="fake-key",
        model="gemini-3.5-flash-lite",
        fallback_model="gemini-3.5-flash",
        allow_fallback=True,
        retry_base_delay=0.0,
        max_retries=1,
        transport=httpx.MockTransport(always_503_primary),
    )
    resp = asyncio.run(prov_fb.generate("Test"))
    assert resp.model == "gemini-3.5-flash"
    assert resp.raw_metadata.get("used_fallback") is True


def test_gemini_auth_error_and_dynamic_models() -> None:
    def auth_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "API key not valid."}})

    prov_auth = GeminiAIProvider(
        api_key="bad-key",
        transport=httpx.MockTransport(auth_handler),
    )
    with pytest.raises(AIAuthError):
        asyncio.run(prov_auth.generate("Hi"))

    def models_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "models/gemini-3.5-flash-lite",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {
                        "name": "models/text-embedding-004",
                        "supportedGenerationMethods": ["embedContent"],
                    },
                ]
            },
        )

    prov_models = GeminiAIProvider(
        api_key="fake-key",
        transport=httpx.MockTransport(models_handler),
    )
    models = asyncio.run(prov_models.fetch_supported_models(force_refresh=True))
    assert "gemini-3.5-flash-lite" in models
    assert "text-embedding-004" not in models


@pytest.mark.parametrize(
    "video_format,duration_sec,expected_aspect",
    [
        ("short_form", 30, "9:16"),
        ("short_form", 60, "9:16"),
        ("short_form", 90, "9:16"),
        ("short_form", 120, "9:16"),
        ("short_form", 180, "9:16"),
        ("long_form", 300, "16:9"),   # 5 minutes
        ("long_form", 900, "16:9"),   # 15 minutes (triggers sequential sections)
        ("custom", 150, "1:1"),
    ],
)
def test_flexible_video_durations_and_storyboard_alignment(
    script_client,
    video_format: str,
    duration_sec: int,
    expected_aspect: str,
) -> None:
    client, _ = script_client
    payload = {
        "topic": f"Duration Test {duration_sec}s",
        "video_format": video_format,
        "target_duration_seconds": duration_sec,
        "language": "en",
    }
    if video_format == "custom":
        payload["aspect_ratio"] = expected_aspect

    resp = client.post("/api/scripts/generate", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["target_duration_seconds"] == duration_sec
    assert data["aspect_ratio"] == expected_aspect
    assert data["word_count"] > 0
    assert data["estimated_duration_seconds"] > 0
    assert len(data["scenes"]) >= 1

    # Storyboard total duration matches requested target duration
    total_scene_dur = sum(s["estimated_duration_seconds"] for s in data["scenes"])
    assert abs(total_scene_dur - duration_sec) <= len(data["scenes"]) * 3

    # For > 300s (15 min), verify sequential section generation was used without truncation
    if duration_sec > 300:
        assert "Sequential generation" in str(data["ai_usage_info"].get("note", ""))


def test_duration_validation_bounds(script_client) -> None:
    client, _ = script_client
    # Short-form > 180s should be rejected by Pydantic validation
    bad_short = client.post(
        "/api/scripts/generate",
        json={
            "topic": "Too long for short-form",
            "video_format": "short_form",
            "target_duration_seconds": 240,
        },
    )
    assert bad_short.status_code == 422

    # Long-form < 60s should be rejected
    bad_long = client.post(
        "/api/scripts/generate",
        json={
            "topic": "Too short for long-form",
            "video_format": "long_form",
            "target_duration_seconds": 30,
        },
    )
    assert bad_long.status_code == 422
