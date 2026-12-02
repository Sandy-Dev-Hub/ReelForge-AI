"""Tests for Phase 5.1 Automatic Storyboard Studio & Hardware Capability Detector."""

from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.database.session import SessionLocal, init_db
from app.main import app
from app.models.entities import AIProviderConfiguration, Project, Script, ScriptScene, VoiceoverScene
from providers.ai.base import AIProvider, AIProviderError, AIProviderStatus, AIResponse


class _MockStoryboardAIProvider(AIProvider):
    provider_id = "mock_sb_ai"
    display_name = "Mock Storyboard AI"
    tier = "free_tier"
    requires_api_key = False

    def __init__(self, mode: str = "valid") -> None:
        self.mode = mode

    def get_status(self) -> AIProviderStatus:
        return AIProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            tier="free_tier",
            available=True,
            configured=True,
            requires_api_key=False,
            has_api_key=True,
            default_model="mock-v1",
            available_models=["mock-v1"],
        )

    async def test_connection(self) -> dict:
        return {"ok": True}

    async def generate(self, prompt: str, system_prompt: str = "", model: str | None = None, temperature: float = 0.7, max_tokens: int = 2048) -> AIResponse:
        if self.mode == "error":
            raise AIProviderError(self.provider_id, "Simulated provider failure", 503)
        if self.mode == "invalid_json":
            return AIResponse(text="not valid json at all", provider_id=self.provider_id, model="mock-v1")
        payload = [
            {
                "shot_order": 1,
                "scene_title": "AI Hook Title",
                "visual_type": "historical_document",
                "visual_authenticity": "authentic_evidence",
                "visual_description": "Close-up of the 1912 catalog record.",
                "image_prompt": "Archival 1912 parchment catalog",
                "video_prompt": "Slow push-in on manuscript",
                "stock_query": "ancient manuscript archive",
                "camera_movement": "Slow push-in",
                "transition": "Cut",
                "text_overlay": "1912 DISCOVERY",
                "music_suggestion": "Mystery strings",
                "sfx_suggestion": "Paper rustle",
            }
        ]
        return AIResponse(text=json.dumps(payload), provider_id=self.provider_id, model="mock-v1")


def _reset_db(tmp_path) -> None:
    db_file = tmp_path / "test_storyboard.db"
    settings.reelforge_database_url = f"sqlite:///{db_file.as_posix()}"
    settings.reelforge_storage_dir = str(tmp_path / "storage")
    from app.database import session as db_sess
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    db_sess.engine = create_engine(settings.reelforge_database_url, connect_args={"check_same_thread": False}, future=True)
    db_sess.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_sess.engine, future=True)
    init_db()


def test_hardware_capabilities_endpoint(tmp_path) -> None:
    _reset_db(tmp_path)
    with TestClient(app) as client:
        resp = client.get("/api/system/hardware")
        assert resp.status_code == 200
        data = resp.json()
        assert data["cpu_cores"] >= 1
        assert isinstance(data["recommendations"], list)
        assert data["recommended_preview_resolution"] in {"360p", "480p"}


def test_storyboard_lifecycle_timings_locking_and_export(tmp_path) -> None:
    _reset_db(tmp_path)
    from app.database import session as db_sess

    db = db_sess.SessionLocal()
    try:
        project = Project(name="Voynich Mystery", platform="youtube_shorts", niche="History", aspect_ratio="9:16", target_duration=45)
        db.add(project)
        db.flush()

        script = Script(
            project_id=project.id,
            title="Voynich Script",
            topic="Voynich Manuscript",
            aspect_ratio="9:16",
            tone="Documentary",
            selected_sources=[
                {
                    "title": "Beinecke Rare Book Library — Voynich MS",
                    "url": "https://collections.library.yale.edu/catalog/2002046",
                    "source_type": "primary",
                    "excerpt": "Dated to the early 15th century.",
                }
            ],
        )
        db.add(script)
        db.flush()

        db.add(
            ScriptScene(
                script_id=script.id,
                scene_number=1,
                estimated_start_seconds=0,
                estimated_duration_seconds=12,
                narration="In 1912, Wilfrid Voynich acquired a mysterious 15th-century manuscript.",
                visual_description="15th-century manuscript pages",
            )
        )
        # Scene 1 has actual Voiceover audio duration; Scene 2 is provisional
        db.add(
            VoiceoverScene(
                project_id=project.id,
                script_id=script.id,
                scene_number=1,
                speaker_name="Narrator",
                narration_text="In 1912, Wilfrid Voynich acquired a mysterious 15th-century manuscript. Nobody could read a single word.",
                estimated_duration_seconds=10.0,
                actual_duration_seconds=14.0,
                pause_seconds=0.5,
                status="completed",
            )
        )
        db.add(
            VoiceoverScene(
                project_id=project.id,
                script_id=script.id,
                scene_number=2,
                speaker_name="SIDEKICK",
                narration_text="Even modern codebreakers still debate its origin today.",
                estimated_duration_seconds=6.0,
                actual_duration_seconds=None,
                pause_seconds=0.35,
                status="pending",
            )
        )
        db.commit()
        project_id = project.id
    finally:
        db.close()

    with TestClient(app) as client:
        # 1. Generate storyboard (rule-based)
        gen_resp = client.post(
            f"/api/projects/{project_id}/storyboard/generate",
            json={"use_ai": False, "shots_per_scene": 2},
        )
        assert gen_resp.status_code == 200
        sb = gen_resp.json()
        assert sb["generation_mode"] == "rule_based"
        assert sb["has_provisional_timings"] is True
        assert len(sb["shots"]) >= 3

        scene1_shots = [s for s in sb["shots"] if s["scene_number"] == 1]
        scene2_shots = [s for s in sb["shots"] if s["scene_number"] == 2]
        assert all(s["is_provisional_timing"] is False for s in scene1_shots)
        assert all(s["is_provisional_timing"] is True for s in scene2_shots)
        # Scene 1 includes its 0.5s inter-scene pause (14.0 + 0.5 = 14.5s)
        assert round(sum(s["duration_seconds"] for s in scene1_shots), 2) == 14.5

        # 2. Edit and lock shot 1
        shot1_id = scene1_shots[0]["id"]
        patch_resp = client.patch(
            f"/api/projects/{project_id}/storyboard/shots/{shot1_id}",
            json={"scene_title": "Locked Custom Opening", "is_locked": True, "visual_type": "historical_document"},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["is_locked"] is True
        assert patch_resp.json()["scene_title"] == "Locked Custom Opening"

        # 3. Locked shot cannot be deleted directly
        del_locked = client.delete(f"/api/projects/{project_id}/storyboard/shots/{shot1_id}")
        assert del_locked.status_code == 400

        # 4. Regenerate with preserve_locked=True preserves locked scene 1
        regen_resp = client.post(
            f"/api/projects/{project_id}/storyboard/generate",
            json={"use_ai": False, "preserve_locked": True},
        )
        assert regen_resp.status_code == 200
        titles = [s["scene_title"] for s in regen_resp.json()["shots"]]
        assert "Locked Custom Opening" in titles

        # 5. Duplicate & Reorder
        dup_resp = client.post(f"/api/projects/{project_id}/storyboard/shots/{shot1_id}/duplicate")
        assert dup_resp.status_code == 200
        all_ids = [s["id"] for s in dup_resp.json()["shots"]]
        reversed_ids = list(reversed(all_ids))
        reorder_resp = client.post(
            f"/api/projects/{project_id}/storyboard/reorder",
            json={"shot_ids": reversed_ids},
        )
        assert reorder_resp.status_code == 200
        assert [s["id"] for s in reorder_resp.json()["shots"]] == reversed_ids

        # 6. Export v1
        exp_resp = client.get(f"/api/projects/{project_id}/storyboard/export")
        assert exp_resp.status_code == 200
        exp = exp_resp.json()
        assert exp["schema_version"] == "reelforge.storyboard.v1"
        assert exp["project_id"] == project_id
        assert len(exp["shots"]) == len(reversed_ids)


def test_storyboard_ai_and_fallback_and_no_fabricated_evidence(tmp_path, monkeypatch) -> None:
    _reset_db(tmp_path)
    from app.database import session as db_sess

    db = db_sess.SessionLocal()
    try:
        project = Project(name="Unsourced Topic", platform="youtube_shorts", niche="Science", aspect_ratio="9:16")
        db.add(project)
        db.flush()
        db.add(
            VoiceoverScene(
                project_id=project.id,
                scene_number=1,
                speaker_name="Narrator",
                narration_text="In 1912, an unexplained artifact was found.",
                estimated_duration_seconds=6.0,
            )
        )
        db.add(AIProviderConfiguration(provider_id="gemini", is_active=True, enabled=True, selected_model="mock-v1"))
        db.commit()
        project_id = project.id
    finally:
        db.close()

    # Valid AI JSON but NO selected_sources -> must downgrade authentic_evidence to illustrative_generated
    monkeypatch.setattr("app.api.storyboard_routes._resolve_active_ai", lambda _db: (_MockStoryboardAIProvider("valid"), "mock-v1"))
    with TestClient(app) as client:
        resp = client.post(
            f"/api/projects/{project_id}/storyboard/generate",
            json={"use_ai": True, "preserve_locked": False, "shots_per_scene": 1},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["generation_mode"] == "ai_assisted"
        assert data["shots"][0]["visual_authenticity"] == "illustrative_generated"
        assert data["shots"][0]["source_references"] == []

        # Provider error -> graceful rule_based_fallback
        monkeypatch.setattr("app.api.storyboard_routes._resolve_active_ai", lambda _db: (_MockStoryboardAIProvider("error"), "mock-v1"))
        resp_err = client.post(
            f"/api/projects/{project_id}/storyboard/generate",
            json={"use_ai": True, "preserve_locked": False, "shots_per_scene": 1},
        )
        assert resp_err.status_code == 200
        assert resp_err.json()["generation_mode"] == "rule_based_fallback"


def test_database_and_storage_path_resolution_across_cwd(tmp_path, monkeypatch) -> None:
    from pathlib import Path
    from app.core.config import REPO_ROOT, resolve_database_url, resolve_storage_dir

    # Simulate running from backend/ directory
    monkeypatch.chdir(REPO_ROOT / "backend")
    assert resolve_database_url("sqlite:///./storage/reelforge.db") == f"sqlite:///{(REPO_ROOT / 'storage' / 'reelforge.db').resolve().as_posix()}"
    assert resolve_database_url("sqlite:///:memory:") == "sqlite:///:memory:"
    abs_db = (tmp_path / "custom.db").resolve()
    assert resolve_database_url(f"sqlite:///{abs_db.as_posix()}") == f"sqlite:///{abs_db.as_posix()}"
    assert Path(resolve_storage_dir("./storage")) == (REPO_ROOT / "storage").resolve()


def test_require_existing_db_prevents_silent_empty_creation(tmp_path, monkeypatch) -> None:
    from app.database import session as db_sess

    missing_db = tmp_path / "missing_expected.db"
    monkeypatch.setattr(settings, "reelforge_database_url", f"sqlite:///{missing_db.as_posix()}")
    monkeypatch.setattr(settings, "reelforge_require_existing_db", True)
    with pytest.raises(RuntimeError, match="Refusing to create an empty database"):
        db_sess.init_db()
    assert not missing_db.exists()


def test_voiceover_timeline_pause_sync_and_outdated_flag(tmp_path) -> None:
    _reset_db(tmp_path)
    from app.database import session as db_sess

    db = db_sess.SessionLocal()
    try:
        project = Project(name="Sync Check", platform="youtube_shorts", niche="Science", aspect_ratio="9:16")
        db.add(project)
        db.flush()
        db.add(
            VoiceoverScene(
                project_id=project.id,
                scene_number=1,
                speaker_name="Narrator",
                narration_text="First scene.",
                estimated_duration_seconds=5.0,
                actual_duration_seconds=6.12,
                pause_seconds=0.35,
                status="completed",
                is_outdated=False,
            )
        )
        db.add(
            VoiceoverScene(
                project_id=project.id,
                scene_number=2,
                speaker_name="Narrator",
                narration_text="Second scene.",
                estimated_duration_seconds=5.0,
                actual_duration_seconds=6.22,
                pause_seconds=0.35,
                status="completed",
                is_outdated=True,
            )
        )
        db.commit()
        project_id = project.id
    finally:
        db.close()

    with TestClient(app) as client:
        resp = client.post(
            f"/api/projects/{project_id}/storyboard/generate",
            json={"use_ai": False, "shots_per_scene": 1},
        )
        assert resp.status_code == 200
        sb = resp.json()
        # Total = 6.12 + 0.35 (inter-scene pause) + 6.22 (no trailing pause) = 12.69
        assert sb["total_duration_seconds"] == pytest.approx(12.69, abs=0.02)
        assert sb["shots"][0]["is_provisional_timing"] is False
        assert sb["shots"][1]["is_provisional_timing"] is True
        assert sb["has_provisional_timings"] is True
