"""FastAPI routes for Phase 3 AI Providers, Topic Analysis, Scripts, Storyboard, and Fact-Checking."""

from __future__ import annotations

from dataclasses import asdict
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.api.research_routes import get_auto_research_engine
from app.core.config import settings
from app.core.secrets import (
    delete_provider_secret,
    get_provider_secret,
    get_storage_mode,
    set_provider_secret,
)
from app.database.session import get_db
from app.models.entities import (
    AIProviderConfiguration,
    ClaimEvidence,
    CreatorProfile,
    Project,
    SavedIdea,
    Script,
    ScriptClaim,
    ScriptScene,
    ScriptVersion,
    TopicAnalysis,
    VoiceoverScene,
)
from app.schemas.scripting import (
    AIProviderTestRequest,
    AIProviderUpdateRequest,
    AIProviderView,
    ClaimReviewUpdateRequest,
    ScriptClaimSchema,
    ScriptGenerateRequest,
    ScriptResponse,
    ScriptSceneSchema,
    ScriptUpdateRequest,
    ScriptVersionSchema,
    TopicAnalyzeRequest,
    TopicAnalyzeResponse,
)
from engine.fact_checking.checker import fact_check_script
from engine.scripting.formatter import (
    count_words,
    estimate_duration_seconds,
    export_markdown,
    format_narration,
)
from engine.scripting.generator import (
    DEFAULT_LONG_FORM_STRUCTURE,
    DEFAULT_SHORT_FORM_STRUCTURE,
    ScriptGenerationParams,
    generate_script,
)
from engine.scripting.hooks import generate_hooks
from engine.scripting.storyboard import generate_storyboard
from engine.scripting.topic_analyzer import analyze_topic
from providers.ai.base import (
    AIAuthError,
    AIProvider,
    AIProviderError,
    AIRateLimitError,
    AIServerOverloadError,
    AITimeoutError,
)
from providers.ai.gemini import GEMINI_MODELS, GeminiAIProvider
from providers.ai.mock import MockAIProvider
from providers.ai.ollama import OLLAMA_RECOMMENDED_SMALL_MODELS, OllamaAIProvider
from providers.ai.openai_compat import OPENAI_MODELS, OpenAICompatibleProvider

logger = logging.getLogger("reelforge.scripting")

script_router = APIRouter(tags=["Scripting & AI"])


def _build_provider_instance(
    provider_id: str,
    cfg: AIProviderConfiguration | None = None,
) -> AIProvider:
    if provider_id == "gemini":
        key = get_provider_secret("gemini", settings.gemini_api_key, "GEMINI_API_KEY")
        model = (cfg.selected_model if cfg and cfg.selected_model else GEMINI_MODELS[0])
        fallback_model = (cfg.fallback_model if cfg else "")
        allow_fallback = bool(cfg.allow_fallback) if cfg else False
        return GeminiAIProvider(
            api_key=key,
            model=model,
            fallback_model=fallback_model,
            allow_fallback=allow_fallback,
            timeout_seconds=settings.reelforge_ai_timeout_seconds,
        )
    if provider_id == "ollama":
        model = (cfg.selected_model if cfg and cfg.selected_model else OLLAMA_RECOMMENDED_SMALL_MODELS[0])
        base_url = (cfg.base_url if cfg and cfg.base_url else settings.ollama_base_url)
        enabled = bool(cfg.enabled) if cfg else False
        return OllamaAIProvider(
            base_url=base_url,
            model=model,
            enabled=enabled,
            timeout_seconds=settings.reelforge_ai_timeout_seconds,
        )
    if provider_id == "openai_compatible":
        key = get_provider_secret("openai_compatible", settings.openai_api_key, "OPENAI_API_KEY")
        model = (cfg.selected_model if cfg and cfg.selected_model else OPENAI_MODELS[0])
        base_url = (cfg.base_url if cfg and cfg.base_url else settings.openai_base_url)
        return OpenAICompatibleProvider(
            api_key=key,
            base_url=base_url,
            model=model,
            timeout_seconds=settings.reelforge_ai_timeout_seconds,
        )
    if provider_id == "mock" and settings.reelforge_allow_mock_ai:
        return MockAIProvider()
    raise HTTPException(status_code=404, detail=f"Unknown AI provider '{provider_id}'")


def resolve_active_ai_provider(db: Session = Depends(get_db)) -> AIProvider:
    """Dependency that returns the active configured AIProvider (overridable in tests)."""
    active_cfg = (
        db.query(AIProviderConfiguration)
        .filter(AIProviderConfiguration.is_active.is_(True))
        .first()
    )
    if not active_cfg:
        # Check if Gemini or OpenAI env key is configured even before UI setup
        if settings.gemini_api_key.strip():
            return _build_provider_instance("gemini", None)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No AI provider is configured. Open AI Provider Manager to select and configure a provider.",
        )

    provider = _build_provider_instance(active_cfg.provider_id, active_cfg)
    if not provider.get_status().available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Active AI provider '{active_cfg.provider_id}' is not ready: {provider.get_status().reason}",
        )
    return provider


def _sync_storyboard_scenes(db: Session, script: Script) -> None:
    db.query(ScriptScene).filter(ScriptScene.script_id == script.id).delete()
    drafts = generate_storyboard(
        script_content=script.current_content,
        aspect_ratio=script.aspect_ratio,
        wpm=script.wpm_rate,
        tone=script.tone,
        target_duration_seconds=script.target_duration_seconds,
    )
    for d in drafts:
        db.add(
            ScriptScene(
                script_id=script.id,
                scene_number=d.scene_number,
                estimated_start_seconds=d.estimated_start_seconds,
                estimated_duration_seconds=d.estimated_duration_seconds,
                narration=d.narration,
                visual_description=d.visual_description,
                suggested_footage=d.suggested_footage,
                camera_movement=d.camera_movement,
                transition=d.transition,
                on_screen_text=d.on_screen_text,
                subtitle_text=d.subtitle_text,
                sfx_suggestion=d.sfx_suggestion,
                music_mood=d.music_mood,
            )
        )


def _handle_ai_error(exc: AIProviderError) -> HTTPException:
    if isinstance(exc, AIAuthError):
        return HTTPException(
            status_code=401,
            detail="Authentication failed for the active AI provider. Please verify your API key in AI Providers.",
        )
    if isinstance(exc, AIRateLimitError):
        return HTTPException(
            status_code=429,
            detail="AI provider rate limit or quota exceeded. Wait a moment or select a lighter model.",
        )
    if isinstance(exc, AIServerOverloadError):
        return HTTPException(
            status_code=503,
            detail="AI provider is temporarily overloaded (503) after automatic retries. Please retry shortly or enable an approved fallback model in AI Providers.",
        )
    if isinstance(exc, AITimeoutError):
        return HTTPException(
            status_code=504,
            detail="AI provider request timed out. Please try again.",
        )
    return HTTPException(status_code=502, detail=str(exc))


# ---------------------------------------------------------------------------
# AI Provider Manager Endpoints
# ---------------------------------------------------------------------------


@script_router.get("/ai/providers", response_model=list[AIProviderView])
async def list_ai_providers(
    refresh_models: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[AIProviderView]:
    storage_mode, storage_note = get_storage_mode()
    configs = {
        c.provider_id: c
        for c in db.query(AIProviderConfiguration).all()
    }
    provider_ids = ["gemini", "ollama", "openai_compatible"]
    if settings.reelforge_allow_mock_ai:
        provider_ids.append("mock")
    views: list[AIProviderView] = []
    for pid in provider_ids:
        cfg = configs.get(pid)
        provider = _build_provider_instance(pid, cfg)
        st = provider.get_status()
        models_list = st.available_models
        if isinstance(provider, GeminiAIProvider) and st.has_api_key:
            models_list = await provider.fetch_supported_models(force_refresh=refresh_models)
        views.append(
            AIProviderView(
                id=st.id,
                name=st.name,
                tier=st.tier,
                available=st.available,
                configured=st.configured,
                is_active=bool(cfg.is_active) if cfg else False,
                requires_api_key=st.requires_api_key,
                has_api_key=st.has_api_key,
                default_model=st.default_model,
                selected_model=(cfg.selected_model if cfg and cfg.selected_model else st.default_model),
                fallback_model=(cfg.fallback_model if cfg else ""),
                allow_fallback=(bool(cfg.allow_fallback) if cfg else False),
                available_models=models_list,
                base_url=st.base_url,
                reason=st.reason,
                limitations=st.limitations,
                storage_mode=storage_mode,
                storage_note=storage_note,
            )
        )
    return views


def _allowed_provider_ids() -> tuple[str, ...]:
    if settings.reelforge_allow_mock_ai:
        return ("gemini", "ollama", "openai_compatible", "mock")
    return ("gemini", "ollama", "openai_compatible")


@script_router.put("/ai/providers/{provider_id}", response_model=list[AIProviderView])
async def update_ai_provider(
    provider_id: str,
    payload: AIProviderUpdateRequest,
    db: Session = Depends(get_db),
) -> list[AIProviderView]:
    if provider_id not in _allowed_provider_ids():
        raise HTTPException(status_code=404, detail=f"Unknown AI provider '{provider_id}'")

    if payload.api_key is not None:
        set_provider_secret(provider_id, payload.api_key)

    if payload.is_active:
        db.query(AIProviderConfiguration).update({AIProviderConfiguration.is_active: False})

    cfg = (
        db.query(AIProviderConfiguration)
        .filter(AIProviderConfiguration.provider_id == provider_id)
        .first()
    )
    tier_map = {
        "gemini": "free_tier",
        "ollama": "local_optional",
        "openai_compatible": "paid",
        "mock": "free_tier",
    }
    if not cfg:
        cfg = AIProviderConfiguration(
            provider_id=provider_id,
            is_active=payload.is_active,
            enabled=payload.enabled,
            selected_model=payload.selected_model,
            fallback_model=payload.fallback_model,
            allow_fallback=payload.allow_fallback,
            base_url=payload.base_url,
            tier=tier_map[provider_id],
        )
        db.add(cfg)
    else:
        cfg.is_active = payload.is_active
        cfg.enabled = payload.enabled
        if payload.selected_model:
            cfg.selected_model = payload.selected_model
        cfg.fallback_model = payload.fallback_model
        cfg.allow_fallback = payload.allow_fallback
        if payload.base_url:
            cfg.base_url = payload.base_url

    db.commit()
    return await list_ai_providers(refresh_models=False, db=db)


@script_router.delete("/ai/providers/{provider_id}/key", response_model=list[AIProviderView])
async def remove_ai_provider_key(
    provider_id: str,
    db: Session = Depends(get_db),
) -> list[AIProviderView]:
    if provider_id not in ("gemini", "ollama", "openai_compatible"):
        raise HTTPException(status_code=404, detail=f"Unknown AI provider '{provider_id}'")
    delete_provider_secret(provider_id)
    cfg = (
        db.query(AIProviderConfiguration)
        .filter(AIProviderConfiguration.provider_id == provider_id)
        .first()
    )
    if cfg:
        cfg.is_active = False
        cfg.enabled = False
        db.commit()
    return await list_ai_providers(refresh_models=False, db=db)


@script_router.post("/ai/providers/test")
async def test_ai_provider(
    payload: AIProviderTestRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cfg = (
        db.query(AIProviderConfiguration)
        .filter(AIProviderConfiguration.provider_id == payload.provider_id)
        .first()
    )
    provider = _build_provider_instance(payload.provider_id, cfg)
    return await provider.test_connection()


# ---------------------------------------------------------------------------
# Topic Analyzer
# ---------------------------------------------------------------------------


@script_router.post("/topics/analyze", response_model=TopicAnalyzeResponse)
async def analyze_topic_endpoint(
    payload: TopicAnalyzeRequest,
    db: Session = Depends(get_db),
) -> TopicAnalyzeResponse:
    sources = list(payload.sources)
    extra_gaps: list[str] = []
    if not sources and payload.auto_research:
        auto_engine = get_auto_research_engine()
        research_res = await auto_engine.research(
            db=db,
            topic=payload.topic,
            mode=payload.research_mode,
            niche=payload.niche,
        )
        sources = research_res.get("sources", [])
        extra_gaps = research_res.get("knowledge_gaps", [])

    result = analyze_topic(
        topic=payload.topic,
        sources=sources,
        niche=payload.niche,
    )
    for g in extra_gaps:
        if g not in result.knowledge_gaps:
            result.knowledge_gaps.append(g)

    record = TopicAnalysis(
        topic=result.topic,
        niche=payload.niche,
        subtopics=result.subtopics,
        entities_and_dates=result.entities_and_dates,
        key_factual_questions=result.key_factual_questions,
        storytelling_angles=result.storytelling_angles,
        sourced_facts=result.sourced_facts,
        ai_interpretations=result.ai_interpretations,
        knowledge_gaps=result.knowledge_gaps,
        sources_used=result.sources_used,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return TopicAnalyzeResponse(id=record.id, **asdict(result))


# ---------------------------------------------------------------------------
# Scripts CRUD, Generation, Hooks, Fact-Check, Versions & Export
# ---------------------------------------------------------------------------


@script_router.get("/scripts", response_model=list[ScriptResponse])
def list_scripts(db: Session = Depends(get_db)) -> list[Script]:
    return db.query(Script).order_by(Script.updated_at.desc(), Script.id.desc()).all()


@script_router.post(
    "/scripts/generate",
    response_model=ScriptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_script_endpoint(
    payload: ScriptGenerateRequest,
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(resolve_active_ai_provider),
) -> Script:
    creator_name = ""
    creator_niche = ""
    if payload.profile_id is not None:
        prof = db.query(CreatorProfile).filter(CreatorProfile.id == payload.profile_id).first()
        if not prof:
            raise HTTPException(status_code=404, detail="Creator profile not found")
        creator_name = prof.channel_name
        creator_niche = prof.niche

    if payload.project_id is not None:
        if not db.query(Project).filter(Project.id == payload.project_id).first():
            raise HTTPException(status_code=404, detail="Project not found")

    if payload.saved_idea_id is not None:
        if not db.query(SavedIdea).filter(SavedIdea.id == payload.saved_idea_id).first():
            raise HTTPException(status_code=404, detail="Saved idea not found")

    structure = payload.structure_sections or (
        DEFAULT_SHORT_FORM_STRUCTURE
        if payload.video_format == "short_form"
        else DEFAULT_LONG_FORM_STRUCTURE
    )
    aspect_ratio = payload.aspect_ratio or (
        "9:16" if payload.video_format == "short_form" else "16:9"
    )

    params = ScriptGenerationParams(
        topic=payload.topic,
        video_format=payload.video_format,
        aspect_ratio=aspect_ratio,
        target_duration_seconds=payload.target_duration_seconds,
        language=payload.language,
        tone=payload.tone,
        audience=payload.audience,
        storytelling_style=payload.storytelling_style,
        structure_sections=structure,
        num_scenes=payload.num_scenes,
        detail_level=payload.detail_level,
        wpm_rate=payload.wpm_rate,
        creator_name=creator_name,
        creator_niche=creator_niche,
        selected_sources=payload.selected_sources,
    )

    try:
        generated = await generate_script(provider=provider, params=params)
    except AIProviderError as exc:
        logger.warning("AI script generation failed: %s", exc)
        raise _handle_ai_error(exc) from exc

    script = Script(
        title=(payload.title.strip() or payload.topic.strip())[:240],
        topic=payload.topic.strip(),
        video_format=payload.video_format,
        aspect_ratio=aspect_ratio,
        target_duration_seconds=payload.target_duration_seconds,
        language=payload.language,
        tone=payload.tone,
        audience=payload.audience,
        storytelling_style=payload.storytelling_style,
        structure_sections=structure,
        detail_level=payload.detail_level,
        wpm_rate=generated.wpm_rate,
        current_content=generated.content,
        narration_text=generated.narration_text,
        word_count=generated.word_count,
        estimated_duration_seconds=generated.estimated_duration_seconds,
        selected_sources=payload.selected_sources,
        ai_provider_used=generated.ai_response.provider_id,
        ai_model_used=generated.ai_response.model,
        ai_usage_info=asdict(generated.ai_response.usage),
        current_version=1,
        profile_id=payload.profile_id,
        project_id=payload.project_id,
        saved_idea_id=payload.saved_idea_id,
    )
    db.add(script)
    db.flush()

    db.add(
        ScriptVersion(
            script_id=script.id,
            version_number=1,
            content=script.current_content,
            narration_text=script.narration_text,
            word_count=script.word_count,
            estimated_duration_seconds=script.estimated_duration_seconds,
            change_note="Initial AI-generated draft",
        )
    )
    _sync_storyboard_scenes(db, script)
    db.commit()
    db.refresh(script)
    return script


@script_router.get("/scripts/{script_id}", response_model=ScriptResponse)
def get_script(script_id: int, db: Session = Depends(get_db)) -> Script:
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")
    return script


@script_router.put("/scripts/{script_id}", response_model=ScriptResponse)
def update_script(
    script_id: int,
    payload: ScriptUpdateRequest,
    db: Session = Depends(get_db),
) -> Script:
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")

    if payload.title is not None:
        script.title = payload.title.strip()
    if payload.tone is not None:
        script.tone = payload.tone
    if payload.target_duration_seconds is not None:
        script.target_duration_seconds = payload.target_duration_seconds
    if payload.actual_duration_seconds is not None:
        script.actual_duration_seconds = payload.actual_duration_seconds
    if payload.wpm_rate is not None:
        script.wpm_rate = payload.wpm_rate
    if payload.selected_sources is not None:
        script.selected_sources = payload.selected_sources

    content_changed = False
    if payload.current_content is not None and payload.current_content != script.current_content:
        script.current_content = payload.current_content
        content_changed = True

    # Recalculate narration, word count, and estimated duration
    script.narration_text = format_narration(script.current_content)
    script.word_count = count_words(script.narration_text)
    script.estimated_duration_seconds = estimate_duration_seconds(script.word_count, script.wpm_rate)

    if content_changed or payload.save_version:
        next_ver = script.current_version + 1
        script.current_version = next_ver
        db.add(
            ScriptVersion(
                script_id=script.id,
                version_number=next_ver,
                content=script.current_content,
                narration_text=script.narration_text,
                word_count=script.word_count,
                estimated_duration_seconds=script.estimated_duration_seconds,
                change_note=payload.change_note,
            )
        )
        _sync_storyboard_scenes(db, script)
        # Mark any existing VoiceoverScene linked to this script as outdated
        vo_scenes = (
            db.query(VoiceoverScene)
            .filter(VoiceoverScene.script_id == script.id, VoiceoverScene.audio_asset_id.isnot(None))
            .all()
        )
        for vs in vo_scenes:
            vs.is_outdated = True

    db.commit()
    db.refresh(script)
    return script


@script_router.delete("/scripts/{script_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_script(script_id: int, db: Session = Depends(get_db)) -> None:
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")
    db.delete(script)
    db.commit()


@script_router.post("/scripts/{script_id}/hooks")
async def generate_script_hooks(
    script_id: int,
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(resolve_active_ai_provider),
) -> dict[str, Any]:
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")

    try:
        hooks = await generate_hooks(
            provider=provider,
            topic=script.topic,
            tone=script.tone,
            language=script.language,
        )
    except AIProviderError as exc:
        raise _handle_ai_error(exc) from exc

    script.hooks = hooks
    db.commit()
    return {"script_id": script.id, "hooks": hooks}


@script_router.post("/scripts/{script_id}/analyze", response_model=TopicAnalyzeResponse)
def analyze_script_topic(script_id: int, db: Session = Depends(get_db)) -> TopicAnalyzeResponse:
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")

    result = analyze_topic(topic=script.topic, sources=script.selected_sources)
    return TopicAnalyzeResponse(**asdict(result))


@script_router.post("/scripts/{script_id}/fact-check", response_model=list[ScriptClaimSchema])
def fact_check_script_endpoint(
    script_id: int,
    db: Session = Depends(get_db),
) -> list[ScriptClaim]:
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")

    db.query(ScriptClaim).filter(ScriptClaim.script_id == script.id).delete()
    results = fact_check_script(
        script_content=script.current_content,
        selected_sources=script.selected_sources,
    )

    for res in results:
        claim_row = ScriptClaim(
            script_id=script.id,
            claim_text=res.claim_text,
            status=res.status,
            confidence=res.confidence,
            explanation=res.explanation,
            suggested_correction=res.suggested_correction,
        )
        db.add(claim_row)
        db.flush()
        for ev in res.evidences:
            db.add(
                ClaimEvidence(
                    claim_id=claim_row.id,
                    source_name=ev.source_name,
                    source_url=ev.source_url,
                    source_type=ev.source_type,
                    source_excerpt=ev.source_excerpt,
                    is_outdated=ev.is_outdated,
                    weak_source_note=ev.weak_source_note,
                )
            )

    db.commit()
    return (
        db.query(ScriptClaim)
        .filter(ScriptClaim.script_id == script.id)
        .order_by(ScriptClaim.id.asc())
        .all()
    )


@script_router.put("/scripts/{script_id}/claims/{claim_id}", response_model=ScriptClaimSchema)
def review_claim(
    script_id: int,
    claim_id: int,
    payload: ClaimReviewUpdateRequest,
    db: Session = Depends(get_db),
) -> ScriptClaim:
    claim = (
        db.query(ScriptClaim)
        .filter(ScriptClaim.id == claim_id, ScriptClaim.script_id == script_id)
        .first()
    )
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    claim.user_reviewed = payload.user_reviewed
    claim.approved = payload.approved
    db.commit()
    db.refresh(claim)
    return claim


@script_router.get("/scripts/{script_id}/versions", response_model=list[ScriptVersionSchema])
def list_script_versions(script_id: int, db: Session = Depends(get_db)) -> list[ScriptVersion]:
    if not db.query(Script).filter(Script.id == script_id).first():
        raise HTTPException(status_code=404, detail="Script not found")
    return (
        db.query(ScriptVersion)
        .filter(ScriptVersion.script_id == script_id)
        .order_by(ScriptVersion.version_number.desc())
        .all()
    )


@script_router.post("/scripts/{script_id}/versions", response_model=ScriptVersionSchema)
def save_script_version(
    script_id: int,
    change_note: str = Query(default="Manual snapshot", max_length=240),
    db: Session = Depends(get_db),
) -> ScriptVersion:
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")

    next_ver = script.current_version + 1
    script.current_version = next_ver
    ver = ScriptVersion(
        script_id=script.id,
        version_number=next_ver,
        content=script.current_content,
        narration_text=script.narration_text,
        word_count=script.word_count,
        estimated_duration_seconds=script.estimated_duration_seconds,
        change_note=change_note,
    )
    db.add(ver)
    db.commit()
    db.refresh(ver)
    return ver


@script_router.post("/scripts/{script_id}/restore/{version_id}", response_model=ScriptResponse)
def restore_script_version(
    script_id: int,
    version_id: int,
    db: Session = Depends(get_db),
) -> Script:
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")
    ver = (
        db.query(ScriptVersion)
        .filter(ScriptVersion.id == version_id, ScriptVersion.script_id == script_id)
        .first()
    )
    if not ver:
        raise HTTPException(status_code=404, detail="Script version not found")

    next_ver = script.current_version + 1
    script.current_version = next_ver
    script.current_content = ver.content
    script.narration_text = ver.narration_text
    script.word_count = ver.word_count
    script.estimated_duration_seconds = ver.estimated_duration_seconds

    db.add(
        ScriptVersion(
            script_id=script.id,
            version_number=next_ver,
            content=ver.content,
            narration_text=ver.narration_text,
            word_count=ver.word_count,
            estimated_duration_seconds=ver.estimated_duration_seconds,
            change_note=f"Restored from v{ver.version_number}",
        )
    )
    _sync_storyboard_scenes(db, script)
    db.commit()
    db.refresh(script)
    return script


@script_router.get("/scripts/{script_id}/storyboard", response_model=list[ScriptSceneSchema])
def get_storyboard(script_id: int, db: Session = Depends(get_db)) -> list[ScriptScene]:
    if not db.query(Script).filter(Script.id == script_id).first():
        raise HTTPException(status_code=404, detail="Script not found")
    return (
        db.query(ScriptScene)
        .filter(ScriptScene.script_id == script_id)
        .order_by(ScriptScene.scene_number.asc())
        .all()
    )


@script_router.get("/scripts/{script_id}/export")
def export_script(
    script_id: int,
    format: str = Query(default="txt", pattern="^(txt|md)$"),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")

    if format == "txt":
        return PlainTextResponse(
            content=script.narration_text or format_narration(script.current_content),
            media_type="text/plain; charset=utf-8",
        )

    md_text = export_markdown(
        title=script.title,
        topic=script.topic,
        video_format=script.video_format,
        aspect_ratio=script.aspect_ratio,
        word_count=script.word_count,
        estimated_duration_seconds=script.estimated_duration_seconds,
        script_content=script.current_content,
        narration_text=script.narration_text,
        sources=script.selected_sources,
    )
    return PlainTextResponse(
        content=md_text,
        media_type="text/markdown; charset=utf-8",
    )
