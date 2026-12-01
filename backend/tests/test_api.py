"""Phase 1 backend API tests using an isolated temporary SQLite database."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend/ is on sys.path when pytest is invoked from repo root or backend/
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import get_db, seed_initial_data
from app.main import create_app
from app.models.entities import Base


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_reelforge.db"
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

    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database_connected"] is True
    assert data["profile_count"] >= 1
    assert "pillow_version" in data


def test_project_crud_flow(client: TestClient) -> None:
    # Create
    create_payload = {
        "name": "Why Ice Floats",
        "description": "60-second science explainer on hydrogen bonding.",
        "platform": "youtube_shorts",
        "niche": "Science",
        "language": "en",
        "target_duration": 55,
        "aspect_ratio": "9:16",
        "status": "draft",
    }
    create_resp = client.post("/api/projects", json=create_payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["name"] == "Why Ice Floats"
    project_id = created["id"]

    # List & Get
    list_resp = client.get("/api/projects")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = client.get(f"/api/projects/{project_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["platform"] == "youtube_shorts"

    # Update
    update_resp = client.put(
        f"/api/projects/{project_id}",
        json={"status": "review", "target_duration": 45, "platform": "instagram_reels"},
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["status"] == "review"
    assert updated["target_duration"] == 45
    assert updated["platform"] == "instagram_reels"

    # Delete
    del_resp = client.delete(f"/api/projects/{project_id}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_creator_profile_crud_and_example_seed(client: TestClient) -> None:
    # StoryRush Studio example should be seeded automatically
    list_resp = client.get("/api/profiles")
    assert list_resp.status_code == 200
    profiles = list_resp.json()
    assert any(p["channel_name"] == "StoryRush Studio" and p["is_example"] for p in profiles)

    # Create custom profile
    create_resp = client.post(
        "/api/profiles",
        json={
            "channel_name": "CodePulse Daily",
            "niche": "Developer Tips",
            "default_language": "en",
            "preferred_tone": "Direct and practical",
            "caption_style": "minimal-lower",
            "brand_colors": {"primary": "#F97316", "secondary": "#111827", "text": "#FFFFFF"},
            "preferred_aspect_ratio": "9:16",
            "output_folder": "./storage/exports/codepulse",
        },
    )
    assert create_resp.status_code == 201
    pid = create_resp.json()["id"]

    # Update
    upd_resp = client.put(f"/api/profiles/{pid}", json={"preferred_aspect_ratio": "1:1"})
    assert upd_resp.status_code == 200
    assert upd_resp.json()["preferred_aspect_ratio"] == "1:1"

    # Delete
    del_resp = client.delete(f"/api/profiles/{pid}")
    assert del_resp.status_code == 204


def test_settings_get_and_update(client: TestClient) -> None:
    get_resp = client.get("/api/settings")
    assert get_resp.status_code == 200
    assert get_resp.json()["preview_resolution"] == "480p"
    assert get_resp.json()["require_publish_approval"] is True

    upd_resp = client.put(
        "/api/settings",
        json={"preview_resolution": "360p", "temp_cleanup_enabled": False},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["preview_resolution"] == "360p"
    assert upd_resp.json()["temp_cleanup_enabled"] is False
