# ReelForge AI — Architecture Overview

## 1. Core Principles
- **Local-First & 8 GB RAM Optimized:** Sequential media processing by default, streaming subprocess FFmpeg pipelines, no mandatory GPU/Docker/Blender, no automatic multi-GB model downloads.
- **Free-First Three-Tier Design:** Mode A (Lightweight Free Mode) works end-to-end with FFmpeg, Pillow, SVG/CSS/Canvas, Voiceover Studio, and rule-based or free-tier AI fallbacks. Mode B (Optional Local AI) and Mode C (Optional Cloud AI) plug in via clean provider interfaces.
- **Security & Provenance:** OS keyring secrets (`backend/app/core/secrets.py`), SSRF-validated URLs (`engine/research/security.py`), project-scoped relative storage paths, and strict separation between authentic historical evidence and illustrative generated visuals.

## 2. Package Layout
- `backend/app/` — FastAPI routes, SQLAlchemy ORM (`models/entities.py`), Pydantic schemas, SQLite session & safe column migrations (`database/session.py`).
- `engine/` — Pure production logic:
  - `engine/research/` — Trend normalization, transparent scoring, automated research.
  - `engine/scripting/` — Topic analyzer, script generator, formatter, basic scene splitter.
  - `engine/fact_checking/` — Evidence-grounded claim verification.
  - `engine/voice/` — Sanitizer, cache, FFmpeg audio processing, sequential queue, timeline.
  - `engine/visuals/` *(Phase 5.1+)* — Storyboard Studio engine, hardware detector, common visual provider interfaces, future media asset & animation template manifest schemas, versioned storyboard export.
- `providers/` — Modular external/local adapters (`ai/`, `research/`, `tts/`, and `visuals/` in Phase 5.2+).
- `frontend/src/` — React + TypeScript + Vite SPA with charcoal/orange studio UI.

## 3. Phase 5.1 Integration Boundaries
- **Storyboard -> Audio Timeline:** Reads `VoiceoverScene` + `AudioTimeline` from Phase 4 to lock shot timings to actual spoken durations; marks timings as `is_provisional_timing = true` when audio is not yet generated.
- **Storyboard -> Visual Asset Studio (Phase 5.2):** Each `StoryboardShot` stores `stock_query`, `image_prompt`, `video_prompt`, `visual_type`, `visual_authenticity`, and `asset_id` (nullable FK/reference ready for Phase 5.2 `MediaAsset`).
- **Storyboard -> Animation Library (Phase 5.3):** Each `StoryboardShot` stores `template_id` and `camera_movement`/`transition` matching `AnimationTemplateManifest`.
- **Versioned Export:** `reelforge.storyboard.v1` JSON schema for deterministic handoff to Video Editor (Phase 5.4) and Automatic Video Creation Engine (Phase 5.5).
