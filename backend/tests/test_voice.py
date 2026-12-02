"""Phase 4 tests: TTS providers, speaker parsing, FFmpeg audio, timeline, cache, queue & API."""

from __future__ import annotations

import asyncio
from pathlib import Path
import subprocess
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

from app.api import voice_routes
from app.database.session import get_db, seed_initial_data
from app.main import create_app
from app.models.entities import Base, Project, Script, ScriptScene
from engine.voice.audio_processing import (
    concatenate_audio_clips,
    extract_waveform_peaks,
    probe_audio_duration,
)
from engine.voice.cache import build_audio_cache_key
from engine.voice.speakers import detect_unique_speakers, parse_speaker_lines
from engine.voice.timeline import build_timeline_payload
from engine.voice.validation import safe_resolve_relative_path, validate_audio_file_with_ffprobe
from providers.tts.base import (
    TTSAuthError,
    TTSCapabilities,
    TTSGenerationRequest,
    TTSGenerationResult,
    TTSProvider,
    TTSProviderStatus,
    VoiceInfo,
)
from providers.tts.elevenlabs import ElevenLabsTTSProvider
from providers.tts.piper import PiperTTSProvider


def _make_tone_wav(out_path: Path, duration_sec: float = 0.6, freq: int = 440) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={freq}:duration={duration_sec}",
            "-ar",
            "44100",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(out_path),
        ],
        capture_output=True,
        check=True,
    )
    return out_path


class SyntheticTTSProvider(TTSProvider):
    """Deterministic FFmpeg-backed TTS provider for automated tests."""

    provider_id = "edge_tts"
    display_name = "Synthetic Test TTS"

    def get_status(self) -> TTSProviderStatus:
        return TTSProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            mode="test",
            available=True,
            configured=True,
            requires_api_key=False,
            has_api_key=False,
            reason="Test provider",
            limitations="",
            capabilities=TTSCapabilities(supported_formats=["wav", "mp3"]),
        )

    async def list_voices(self, language: str | None = None) -> list[VoiceInfo]:
        return [VoiceInfo(id="en-US-TestVoice", name="Test Voice", language="en-US", gender="female")]

    async def synthesize(self, req: TTSGenerationRequest) -> TTSGenerationResult:
        wav_tmp = req.output_path.with_suffix(".tmp.wav")
        _make_tone_wav(wav_tmp, duration_sec=0.5)
        if req.output_format == "wav":
            wav_tmp.replace(req.output_path)
        else:
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(wav_tmp), "-c:a", "libmp3lame", str(req.output_path)],
                capture_output=True,
                check=True,
            )
            wav_tmp.unlink(missing_ok=True)
        return TTSGenerationResult(
            audio_path=req.output_path,
            output_format=req.output_format,
            voice_id=req.voice_id,
            provider_id=self.provider_id,
            model_version="test-v1",
        )


def test_speaker_parsing_multi_speaker() -> None:
    script = (
        "ME: Space sent us a signal. Once.\n"
        "SIDEKICK: In 1977, a radio telescope detected something unusual.\n"
        "GUEST_DR: And nobody knows exactly what caused it."
    )
    utterances = parse_speaker_lines(script)
    assert len(utterances) == 3
    assert utterances[0].speaker == "ME"
    assert utterances[1].speaker == "SIDEKICK"
    assert utterances[2].speaker == "GUEST_DR"
    assert detect_unique_speakers([script]) == ["ME", "SIDEKICK", "GUEST_DR"]


def test_piper_unavailable_and_elevenlabs_mocked(tmp_path: Path) -> None:
    piper = PiperTTSProvider(models_dir=tmp_path / "missing_models", piper_bin="nonexistent_piper_bin")
    st = piper.get_status()
    assert st.available is False

    def el_handler(request: httpx.Request) -> httpx.Response:
        if "voices" in str(request.url):
            return httpx.Response(
                200,
                json={"voices": [{"voice_id": "v1", "name": "Rachel", "labels": {"language": "en", "gender": "female"}}]},
            )
        return httpx.Response(401, json={"detail": "Invalid API key"})

    el = ElevenLabsTTSProvider(api_key="fake-key", transport=httpx.MockTransport(el_handler))
    voices = asyncio.run(el.list_voices())
    assert len(voices) == 1 and voices[0].id == "v1"

    with pytest.raises(TTSAuthError):
        asyncio.run(
            el.synthesize(
                TTSGenerationRequest(
                    text="Hello",
                    voice_id="v1",
                    output_path=tmp_path / "out.mp3",
                )
            )
        )


def test_ffmpeg_validation_concat_peaks_and_timeline(tmp_path: Path) -> None:
    clip1 = _make_tone_wav(tmp_path / "c1.wav", duration_sec=0.5, freq=440)
    clip2 = _make_tone_wav(tmp_path / "c2.wav", duration_sec=0.5, freq=660)

    meta = validate_audio_file_with_ffprobe(clip1)
    assert meta["duration_seconds"] >= 0.45

    bad_file = tmp_path / "fake.mp3"
    bad_file.write_text("not audio data", encoding="utf-8")
    with pytest.raises(ValueError):
        validate_audio_file_with_ffprobe(bad_file)

    merged = tmp_path / "merged.mp3"
    res = concatenate_audio_clips(
        clips_with_pauses=[(clip1, 0.3), (clip2, 0.0)],
        output_path=merged,
        output_format="mp3",
        normalize_loudness=False,
    )
    assert merged.exists()
    assert res["duration_seconds"] >= 1.1

    peaks = extract_waveform_peaks(merged, num_bins=32)
    assert len(peaks) > 0
    assert all(0.0 <= p <= 1.0 for p in peaks)

    tl = build_timeline_payload(
        project_id=1,
        scenes=[
            {"scene_number": 1, "speaker_name": "Host", "actual_duration_seconds": 0.5, "pause_seconds": 0.3},
            {"scene_number": 2, "speaker_name": "Guest", "actual_duration_seconds": 0.5, "pause_seconds": 0.0},
        ],
    )
    assert tl["total_duration_seconds"] == 1.3
    assert tl["scenes"][1]["start_seconds"] == 0.8

    # Path traversal blocked
    with pytest.raises(ValueError):
        safe_resolve_relative_path(tmp_path, "../../etc/passwd")

    # Deterministic cache key
    k1 = build_audio_cache_key("Hello", "edge_tts", "v1", rate=1.0)
    k2 = build_audio_cache_key("Hello", "edge_tts", "v1", rate=1.2)
    assert k1 != k2


@pytest.fixture()
def voice_client(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_voice.db"
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    with TestingSessionLocal() as db:
        seed_initial_data(db)
        proj = Project(name="Voiceover Test Project", platform="youtube_shorts")
        db.add(proj)
        db.flush()
        scr = Script(
            title="Signal Podcast",
            topic="Wow Signal",
            current_content="ME: Space sent us a signal.\n\nSIDEKICK: In 1977 it was detected.",
            narration_text="ME: Space sent us a signal.\n\nSIDEKICK: In 1977 it was detected.",
            project_id=proj.id,
        )
        db.add(scr)
        db.flush()
        db.add(ScriptScene(script_id=scr.id, scene_number=1, narration="ME: Space sent us a signal."))
        db.add(ScriptScene(script_id=scr.id, scene_number=2, narration="SIDEKICK: In 1977 it was detected."))
        db.commit()

    monkeypatch.setattr(voice_routes.settings, "reelforge_storage_dir", str(storage_dir))
    monkeypatch.setattr(voice_routes, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(voice_routes, "get_tts_provider", lambda _: SyntheticTTSProvider())

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, tmp_path


def test_voiceover_end_to_end_import_generate_merge_outdated_and_jobs(voice_client) -> None:
    client, tmp_path = voice_client

    # 1. Providers & Voice Profiles CRUD
    assert client.get("/api/voice/providers").status_code == 200
    vp = client.post("/api/voice/profiles", json={"name": "Podcast Host", "provider": "edge_tts"}).json()
    assert client.delete(f"/api/voice/profiles/{vp['id']}").status_code == 204

    # 2. Import script into project 1 voiceover
    imp = client.post("/api/projects/1/voiceover/import-script", json={"script_id": 1})
    assert imp.status_code == 200
    data = imp.json()
    assert len(data["scenes"]) == 2
    assert {sp["speaker_name"] for sp in data["speakers"]} == {"ME", "SIDEKICK"}

    # 3. Generate voiceover for all scenes (runs BackgroundTasks in TestClient)
    gen = client.post(
        "/api/projects/1/voiceover/generate",
        json={"scene_ids": [s["id"] for s in data["scenes"]], "output_format": "wav"},
    )
    assert gen.status_code == 200
    job_id = gen.json()["id"]
    job_status = client.get(f"/api/voice/jobs/{job_id}").json()
    assert job_status["status"] == "completed"
    assert job_status["completed_count"] == 2

    # 4. Merge & export
    merged = client.post("/api/projects/1/voiceover/merge", json={"output_format": "wav"})
    assert merged.status_code == 200
    assert merged.json()["total_duration_seconds"] >= 1.0
    exp = client.get("/api/projects/1/voiceover/export")
    assert exp.status_code == 200

    # 5. Editing narration marks only affected scene as outdated
    s1_id = data["scenes"][0]["id"]
    upd = client.put(
        f"/api/projects/1/voiceover/scenes/{s1_id}",
        json={"narration_text": "Edited opening narration line."},
    )
    assert upd.status_code == 200
    assert upd.json()["is_outdated"] is True

    # 6. Manual audio import
    tone = _make_tone_wav(tmp_path / "manual_upload.wav", duration_sec=0.4)
    with tone.open("rb") as fh:
        imp_audio = client.post(
            "/api/projects/1/voiceover/import",
            data={"scene_id": str(s1_id), "speaker_name": "ME"},
            files={"file": ("manual_upload.wav", fh, "audio/wav")},
        )
    assert imp_audio.status_code == 200
    assert imp_audio.json()["is_outdated"] is False
    assert imp_audio.json()["audio_asset"]["is_imported"] is True

    # 7. Cancel & Retry job endpoints
    cancel_resp = client.post(f"/api/voice/jobs/{job_id}/cancel")
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["cancel_requested"] is True

    retry_resp = client.post(f"/api/voice/jobs/{job_id}/retry")
    assert retry_resp.status_code == 200


def test_narration_cleanup_strips_spoken_narration_markdown() -> None:
    raw = (
        "**Spoken Narration:** For over a century, the Voynich Manuscript has baffled "
        "the world's greatest cryptographers. [Visual: Close-up of manuscript]"
    )
    utterances = parse_speaker_lines(raw)
    assert len(utterances) == 1
    assert utterances[0].speaker == "Narrator"
    assert utterances[0].text == (
        "For over a century, the Voynich Manuscript has baffled the world's greatest cryptographers."
    )


def test_audio_export_http_range_206_and_download_header(voice_client) -> None:
    client, _ = voice_client
    imp = client.post("/api/projects/1/voiceover/import-script", json={"script_id": 1}).json()
    s1_id = imp["scenes"][0]["id"]
    client.post(
        "/api/projects/1/voiceover/generate",
        json={"scene_ids": [s1_id], "output_format": "wav"},
    )

    # Inline streaming (no attachment header) + Range 206
    inline_resp = client.get(f"/api/projects/1/voiceover/export?scene_id={s1_id}&t=12345")
    assert inline_resp.status_code == 200
    assert inline_resp.headers.get("accept-ranges") == "bytes"
    assert "attachment" not in (inline_resp.headers.get("content-disposition") or "")

    range_resp = client.get(
        f"/api/projects/1/voiceover/export?scene_id={s1_id}",
        headers={"Range": "bytes=0-127"},
    )
    assert range_resp.status_code == 206
    assert range_resp.headers.get("content-range", "").startswith("bytes 0-127/")
    assert len(range_resp.content) == 128

    # Explicit download=1 sets attachment
    dl_resp = client.get(f"/api/projects/1/voiceover/export?scene_id={s1_id}&download=1")
    assert dl_resp.status_code == 200
    assert "attachment" in (dl_resp.headers.get("content-disposition") or "")


@pytest.mark.parametrize(
    "raw_input,speaker,expected",
    [
        ("**Spoken Narration:** Hello, everyone.", "Narrator", "Hello, everyone."),
        ("Narration: Welcome to the video.", "Narrator", "Welcome to the video."),
        ("**Voiceover:** This is a mystery.", "Narrator", "This is a mystery."),
        ("ME: Space sent us a signal.", "ME", "Space sent us a signal."),
        ("Scene 1: First contact\n\nIn 1977, something happened.", "Narrator", "In 1977, something happened."),
        (
            "Look closely at the sky. [Visual: Night sky] (SFX: Thunder)",
            "Narrator",
            "Look closely at the sky.",
        ),
        (
            "**Spoken Narration:** வணக்கம்! Welcome to 2026 — 100% real.",
            "Narrator",
            "வணக்கம்! Welcome to 2026 — 100% real.",
        ),
    ],
)
def test_centralized_sanitizer_cases(raw_input: str, speaker: str, expected: str) -> None:
    from engine.voice.sanitizer import sanitize_narration_for_tts

    assert sanitize_narration_for_tts(raw_input, speaker_name=speaker) == expected


def test_mandatory_tts_sanitization_and_clean_scenes_endpoint(voice_client, monkeypatch) -> None:
    client, _ = voice_client
    captured_texts: list[str] = []

    class CapturingTTSProvider(SyntheticTTSProvider):
        async def synthesize(self, req: TTSGenerationRequest) -> TTSGenerationResult:
            captured_texts.append(req.text)
            return await super().synthesize(req)

    monkeypatch.setattr(voice_routes, "get_tts_provider", lambda _: CapturingTTSProvider())

    # Simulate a previously stored uncleaned scene with **Spoken Narration:** and [Visual: ...]
    imp = client.post("/api/projects/1/voiceover/import-script", json={"script_id": 1}).json()
    s1_id = imp["scenes"][0]["id"]
    client.put(
        f"/api/projects/1/voiceover/scenes/{s1_id}",
        json={"narration_text": "**Spoken Narration:** Space sent us a signal. [Visual: Radio dish]"},
    )

    state_before = client.get("/api/projects/1/voiceover").json()
    s1_state = next(s for s in state_before["scenes"] if s["id"] == s1_id)
    assert s1_state["needs_cleanup"] is True
    assert s1_state["tts_input"] == "Space sent us a signal."

    # Generate even BEFORE clicking Clean -> mandatory sanitizer strips labels before TTS!
    gen = client.post(
        "/api/projects/1/voiceover/generate",
        json={"scene_ids": [s1_id], "output_format": "wav"},
    )
    assert gen.status_code == 200
    assert captured_texts[-1] == "Space sent us a signal."

    # Now call /clean-scenes -> cleans stored narration & marks existing audio outdated
    cleaned_state = client.post(f"/api/projects/1/voiceover/clean-scenes?scene_id={s1_id}").json()
    s1_after = next(s for s in cleaned_state["scenes"] if s["id"] == s1_id)
    assert s1_after["narration_text"] == "Space sent us a signal."
    assert s1_after["needs_cleanup"] is False
    assert s1_after["is_outdated"] is True
