"""SQLite-backed TTL cache helpers for research queries."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import ResearchCache


def build_cache_key(params: dict[str, Any]) -> str:
    canonical = json.dumps(params, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_cached_payload(db: Session, cache_key: str) -> dict[str, Any] | None:
    now = datetime.now(timezone.utc)
    entry = db.query(ResearchCache).filter(ResearchCache.cache_key == cache_key).first()
    if not entry:
        return None
    expires_at = entry.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        db.delete(entry)
        db.commit()
        return None
    return entry.payload_json


def set_cached_payload(
    db: Session,
    cache_key: str,
    query_summary: str,
    payload: dict[str, Any],
    ttl_seconds: int = 3600,
) -> None:
    if ttl_seconds <= 0:
        return
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=ttl_seconds)

    existing = db.query(ResearchCache).filter(ResearchCache.cache_key == cache_key).first()
    if existing:
        existing.payload_json = payload
        existing.query_summary = query_summary[:300]
        existing.created_at = now
        existing.expires_at = expires_at
    else:
        db.add(
            ResearchCache(
                cache_key=cache_key,
                query_summary=query_summary[:300],
                payload_json=payload,
                created_at=now,
                expires_at=expires_at,
            )
        )
    db.commit()
