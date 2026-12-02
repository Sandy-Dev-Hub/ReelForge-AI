"""Lightweight single-worker sequential audio generation queue."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Callable

from sqlalchemy.orm import Session, sessionmaker

from app.models.entities import AudioGenerationJob, ProjectSpeaker, VoiceoverScene
from engine.voice.generation import generate_scene_audio, rebuild_project_timeline
from providers.tts.base import TTSProvider


class SingleWorkerAudioQueue:
    """Runs audio generation jobs sequentially (8 GB RAM safe, no Redis/Celery)."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    async def run_job(
        self,
        job_id: int,
        session_factory: sessionmaker[Session],
        provider_factory: Callable[[str], TTSProvider],
        storage_root: Path,
        output_format: str = "mp3",
        use_cache: bool = True,
    ) -> None:
        async with self._lock:
            with session_factory() as db:
                job = db.query(AudioGenerationJob).filter(AudioGenerationJob.id == job_id).first()
                if not job or job.cancel_requested or job.status == "cancelled":
                    return

                job.status = "processing"
                job.error_message = ""
                db.commit()

                scene_ids: list[int] = list(job.scene_ids or [])
                completed = 0
                try:
                    for sid in scene_ids:
                        db.refresh(job)
                        if job.cancel_requested:
                            job.status = "cancelled"
                            db.commit()
                            return

                        scene = db.query(VoiceoverScene).filter(VoiceoverScene.id == sid).first()
                        if not scene:
                            continue

                        speaker = (
                            db.query(ProjectSpeaker)
                            .filter(
                                ProjectSpeaker.project_id == job.project_id,
                                ProjectSpeaker.speaker_name == scene.speaker_name,
                            )
                            .first()
                        )
                        prov_id = speaker.provider if speaker else "edge_tts"
                        provider = provider_factory(prov_id)

                        scene.status = "processing"
                        db.commit()

                        await generate_scene_audio(
                            db=db,
                            scene=scene,
                            provider=provider,
                            storage_root=storage_root,
                            speaker_cfg=speaker,
                            output_format=output_format,
                            use_cache=use_cache,
                        )
                        completed += 1
                        job.completed_count = completed
                        db.commit()

                    rebuild_project_timeline(db, job.project_id, storage_root)
                    job.status = "completed"
                    db.commit()
                except Exception as exc:
                    job.status = "failed"
                    job.error_message = str(exc)
                    db.commit()


audio_queue = SingleWorkerAudioQueue()
