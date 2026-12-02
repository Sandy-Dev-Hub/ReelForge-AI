# ReelForge AI — Product Roadmap

**Tagline:** Create. Edit. Review. Publish.  
**Architecture:** Free-first, open-source, local-first AI content production studio optimized for **8 GB RAM** consumer laptops.

---

## Completed Phases

- **Phase 1 — Foundation & Workspace:** Studio Dashboard, SQLite Project CRUD, Creator Profiles (`StoryRush Studio` example), Application Settings, FFmpeg detection.
- **Phase 2 — Trend Discovery:** Modular research providers (YouTube Data API v3, RSS/Atom, Google Trends optional, Manual), transparent trend scoring (`Not enough data` when insufficient signals), Saved Ideas.
- **Phase 3 — AI Scriptwriter & Fact-Checking:** Provider-independent AI architecture (Gemini with 503 retry + dynamic models, Ollama optional local, OpenAI-compatible), OS keyring secrets, flexible durations (Short-Form 15–180s, Long-Form 60–3600s, Custom), claim-level fact-checking, version history.
- **Phase 3.1 — Automated Research:** Multi-query topic analysis, Wikipedia, OpenAlex, Crossref, Gemini Search Grounding (where supported), SSRF-hardened URL validation, conflict & gap detection.
- **Phase 4 / 4.1 / 4.2 — Voiceover Studio & Audio Engine:** 3-panel Voiceover Studio, Edge TTS / Piper / ElevenLabs / Manual Import, multi-speaker conversations, FFmpeg loudness normalization (`-16 LUFS`), waveform peaks, HTTP `206` range streaming, centralized TTS narration sanitization, and cache invalidation.

---

## Current Milestone: Phase 5.1 — Automatic Storyboard Studio (In Progress)

- Common visual provider interfaces (`engine/visuals/providers.py`) and hardware capability detector (`engine/visuals/hardware.py`).
- Future Media Asset & Animation Template Manifest schemas (`engine/visuals/schemas.py`).
- Dedicated `Storyboard` and `StoryboardShot` SQLite models with safe schema migration.
- Multi-shot-per-scene storyboard generation engine synced to actual Voiceover Studio timings (or clearly labelled provisional timings when audio is missing).
- Authentic evidence vs. generated illustration classification (`visual_authenticity`) — never fabricates source evidence.
- Shot editing, reordering, locking (`is_locked`), duplication, deletion, selective regeneration (preserving locked shots), and versioned JSON export (`reelforge.storyboard.v1`).
- Full Storyboard Studio UI integrated into ReelForge AI.

---

## Subsequent Milestones

- **Phase 5.2 — Visual Asset Studio:** Central asset library, stock media search (Wikimedia Commons, Openverse, Pexels, Pixabay) with licence/attribution tracking, safe user asset upload (JPG/PNG/WebP/SVG-sanitized/GIF/MP4/MOV/WebM/Lottie), optional Mode B/C AI image/video adapters.
- **Phase 5.3 — Animation & Template Library:** 10+ lightweight original procedural templates across Cinematic, Viral Shorts, Mystery & Documentary, Educational, Podcast, YouTube Engagement, and Lyrics & Music packs.
- **Phase 5.4 — Intelligent Video Editing Workspace:** 3-panel NLE workspace, multi-track timeline, non-destructive edit decisions, basic keyframe animation (position, scale, rotation, opacity), undo/redo, 360p/480p preview.
- **Phase 5.5 — Automatic Video Creation Engine:** End-to-end FFmpeg assembly pipeline, per-shot streaming renders, cancel/retry/resume, FFprobe validation (duration, A/V sync, codecs, blank frames).
- **Phase 5.6 — Podcast Character Studio:** Single/multi-speaker character layouts, transparent PNG characters, audio-energy procedural mouth/idle motion, optional Rhubarb Lip Sync CLI.
- **Phase 6.1 — Intelligent Caption Studio:** Provider word timings, optional `faster-whisper` (`tiny`/`base` CPU int8), approximate fallback, SRT/VTT/ASS/burned-in export, English/Tamil/Hindi Unicode shaping.
- **Phase 6.2 — Music & Sound Effects Studio:** Licensed audio library, ducking, fade-in/out, looping, normalization, attribution ledger.
- **Phase 6.3 — Thumbnail Designer:** Fabric.js 1280×720 YouTube canvas + vertical covers, brand presets, JPG/PNG export.
- **Phase 6.4 — YouTube SEO & Content Packaging:** Titles, descriptions, tags, chapters, credits, AI disclosure suggestions, complete publication package.
- **Phase 6.5 — Brand Kit & Creator Templates:** Multi-channel Brand Kits, credential-free profile export/import.
- **Phase 7 — Approval & Publishing Studio:** Pre-publish checklist (licence, attribution, disclosure, platform compatibility), explicit approval gate, official YouTube Data API OAuth upload & manual export fallback.
