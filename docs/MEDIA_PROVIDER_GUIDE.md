# ReelForge AI — Media Provider & Three-Tier Generation Guide

ReelForge AI uses a **Three-Tier Generation Architecture** so every creator can produce complete videos on an ordinary **8 GB RAM** laptop without mandatory GPUs or paid subscriptions, while power users can optionally connect local or cloud AI engines.

---

## 1. Three-Tier Operating Modes

### Mode A — Lightweight Free Mode (Default)
Works out of the box on 8 GB RAM Windows/macOS/Linux laptops with zero GPU and zero paid APIs:
- **Core Assembly & Rendering:** FFmpeg + FFprobe (streaming filters, H.264/AAC MP4, WebM).
- **Graphics & Motion:** Pillow, SVG, CSS/Canvas procedural animations, reusable JSON animation templates.
- **Audio & Voice:** Existing Voiceover Studio (Edge TTS online, Piper local CPU, or user-uploaded WAV/MP3).
- **Visual Assets:** User-uploaded media + documented public-domain / CC-licensed stock media (Wikimedia Commons, Openverse) + optional free API-key stock sources (Pexels, Pixabay).
- **Storyboard & Script:** Works with existing AI text provider (Gemini free tier / Ollama / OpenAI-compatible) **and** a deterministic rule-based fallback when no AI provider is configured.

### Mode B — Optional Local AI Mode
For users with capable hardware (e.g., 16+ GB RAM and 6–24 GB VRAM GPU):
- **Supported Provider Adapters (Connect External Running Services Only):**
  - `stable_diffusion_cpp` (`leejet/stable-diffusion.cpp` local server/CLI)
  - `comfyui` (user-managed `http://127.0.0.1:8188` API — never bundled due to GPL-3.0)
  - Local video workflows (Wan2.2 / LTX-Video / AnimateDiff via ComfyUI)
  - Character lip-sync (`rhubarb_lip_sync` CLI) & optional `faster-whisper` (`tiny`/`base` CPU int8)
- **Strict Rules:**
  - ReelForge AI **never** auto-downloads multi-gigabyte model weights.
  - Hardware requirements are displayed before enabling any local AI provider.
  - If a local provider is offline or unavailable, ReelForge AI degrades gracefully to Mode A.

### Mode C — Optional Cloud AI Mode
For users who supply their own API keys (stored in OS Credential Manager / `0600` local secret store, never in SQLite or React):
- **Transparency Requirements:**
  - Every cloud provider displays free quota (if any), rate limits, credit/cost classification (`free`, `freemium`, `paid`, `unknown`), output licence restrictions, and live availability.
  - ReelForge AI **never** claims unlimited free generation.
  - Paid credits are **never** consumed automatically without explicit user initiation.
  - No account rotation or rate-limit bypassing.

---

## 2. Stock Media Providers (Verified Terms & Attribution)

| Provider | API Key | Free Quota / Rate Limit | Commercial Use | Attribution Requirement |
| :--- | :--- | :--- | :--- | :--- |
| **Wikimedia Commons** | Not required for basic search (set descriptive `User-Agent`) | Standard automated limits (~100 req/min); respect MediaWiki API etiquette | Yes (depends on per-file CC/PD licence; avoid NC/ND if monetizing) | **Required** per file licence (CC BY, CC BY-SA, etc.) |
| **Openverse** | Optional for light queries; free OAuth2 client key recommended | Anonymous ~20 req/min / 200/day; higher with free key | Yes when filtered (`license_type=commercial`) | **Required** (use API-supplied `attribution` string) |
| **Pexels** | Required (`Authorization` header, free) | Default 200 req/hour, 20,000 req/month | Yes (Pexels License; no raw stock redistribution) | **Credit encouraged / required for higher limits** ("Photos/Videos provided by Pexels") |
| **Pixabay** | Required (free API key) | ~100 req / 60s; cache responses >= 24h per docs | Yes (Pixabay Content License; no raw stock redistribution) | Optional (encouraged: "by User on Pixabay") |

> **Important:** Google Images, arbitrary scraped web pages, YouTube videos, and social media posts are **never** treated as automatically reusable stock media.

---

## 3. Provider Categories (Unified Provider Manager)

1. `research` — Wikipedia, OpenAlex, Crossref, YouTube Data API, RSS, Manual
2. `script_generation` — Gemini, Ollama, OpenAI-compatible, Rule-based fallback
3. `tts` — Edge TTS, Piper TTS, ElevenLabs, Manual Audio Import
4. `image_generation` — Mode A Placeholder/SVG, Mode B (`comfyui`, `stable_diffusion_cpp`), Mode C (optional API keys)
5. `video_generation` — Mode A Motion-from-Still (FFmpeg), Mode B/C optional adapters
6. `stock_images` / `stock_videos` — Wikimedia Commons, Openverse, Pexels, Pixabay, Local Upload
7. `character_animation` — Audio-energy procedural (Mode A), Rhubarb Lip Sync (Mode B CLI)
8. `transcription` — Provider word timings, Approximate fallback, `faster-whisper` (optional)
9. `music_generation` / `sound_effects` — Local upload, CC/PD libraries, procedural SFX
10. `rendering` — FFmpeg core (Mode A), optional HyperFrames (Phase 5.5)
