# ReelForge AI

**Create. Edit. Review. Publish.**

ReelForge AI is an open-source, local-first AI-assisted content creation platform for **YouTube Shorts**, **Instagram Reels**, and **TikTok**. It is designed to run smoothly on **8 GB RAM** machines without requiring a GPU, Docker, or a locally hosted LLM.

---

## Phase 1 Implemented Features

- **Studio Dashboard:** ReelForge AI branding, Create New Project action, recent projects list, project status, quick navigation, and live system status (Backend API, SQLite database, FFmpeg availability).
- **Project Management (SQLite CRUD):** Create, view, edit, filter, and delete projects with platform (`youtube_shorts`, `instagram_reels`, `tiktok`), niche, language, target duration, aspect ratio (`9:16`, `16:9`, `1:1`), status, and optional creator profile presets.
- **Creator Profiles:** Configure channel name, niche, default language, preferred tone, caption style, brand colors, preferred aspect ratio, and output folder. Includes an example profile for **StoryRush Studio**.
- **Application Settings:** Configure local storage location, 8 GB RAM sequential media processing, preview resolution (`360p` / `480p` / `720p`), automatic temp file cleanup, custom FFmpeg path, explicit publish approval gate, and optional provider placeholders.
- **Cross-Platform Foundation:** FastAPI + SQLite backend and React + Vite + TypeScript frontend, with Windows `.bat` startup scripts.

> **Note:** Phases 1–4 cover the studio foundation, project/profile management, Trend Discovery & Automated Research, AI Scriptwriter & Fact-Checking, and Voiceover Studio & Audio Engine. Video assembly, subtitle burning, and approval-gated publishing are planned for Phases 5+. Publishing always requires explicit user approval.

---

## Phase 4 Implemented Features (Voiceover Studio & Audio Engine)

- **3-Panel Voiceover Studio (`VoiceoverStudioPage`):**
  - **Left Panel (Script & Scenes):** Import scripts, edit scene narration, assign speakers, adjust per-scene pauses, import external audio, and regenerate individual scenes. Automatically flags scenes as **outdated** when scripts are edited.
  - **Middle Panel (Audio Workspace):** Real FFmpeg-extracted waveform peaks, HTML5 audio player with seek, loudness normalization (`-16 LUFS`), optional silence trimming, master volume, sequential job queue (cancel/retry), and machine-readable `timeline.json`.
  - **Right Panel (Voice Settings):** Single-narrator and multi-speaker podcast assignment with capability-gated rate, pitch, volume, and voice preview controls.
- **Modular TTS Providers (`providers/tts/`):**
  - **Edge TTS (`edge_tts`, Online Unofficial):** Dynamic multilingual voices (English, Tamil, Hindi, etc.), rate/pitch/volume controls, MP3 output, and word-boundary timings. *Requires internet; unofficial external service without guaranteed availability or commercial rights.*
  - **Piper TTS (`piper`, Offline Local):** Optional CPU-only local `.onnx` voice synthesis. Models are never auto-downloaded; place `.onnx` + `.onnx.json` files in `PIPER_MODELS_DIR` (`./storage/piper_models`). Check each model's licence.
  - **ElevenLabs (`elevenlabs`, Optional Paid API):** Requires `ELEVENLABS_API_KEY` (stored in OS Credential Manager, never in SQLite or React). Usage/credits depend on your plan.
  - **Manual Audio Import:** Upload `MP3`, `WAV`, `M4A`, `OGG`, or `FLAC` recordings validated via `ffprobe`.

---

## Phase 3 Implemented Features (AI Scriptwriter & Fact-Checking Engine)

- **Provider-Independent AI Architecture (`providers/ai/`):**
  - **Google Gemini API (`gemini`):** Free-tier eligible via Google AI Studio (subject to RPM/RPD quota limits; not unlimited).
  - **Ollama (`ollama`, Optional Local):** Optional local model execution (`127.0.0.1:11434`). Never auto-downloads models; on 8 GB RAM systems, use small quantized models (e.g., 3B) or prefer cloud free-tier APIs.
  - **OpenAI / Compatible API (`openai_compatible`, Optional Paid):** Configurable `base_url` and model for OpenAI or compatible endpoints.
- **Credential Security (`backend/app/core/secrets.py`):**
  - API keys are stored in the OS Credential Manager (`keyring`) or a `0600`-protected local `storage/.secrets.json` fallback outside Git—**never** in plaintext SQLite or frontend code.
- **Topic Analyzer & Original Script Generator (`engine/scripting/`):**
  - Supports **Short-Form** (`9:16`, 15–60s, ~120–160 WPM) and **Long-Form** (`16:9`, 3–15m, ~120–150 WPM) with customizable sections, tone, audience, storytelling style, creator profile, and selectable research sources.
  - Generates 5 alternative opening hooks (`curiosity`, `mystery`, `surprising_fact`, `question`, `documentary`) without viral guarantees.
- **Research-Based Fact-Checking (`engine/fact_checking/checker.py`):**
  - Evaluates claims strictly against user-selected sources (`Supported`, `Partially supported`, `Contradicted`, `Unverified`, `Opinion or interpretation`), distinguishes `primary` vs. `secondary` sources, flags outdated (> 5 years) sources, and never fabricates citations or auto-deletes claims.
  - Automated checks assist review and do not guarantee truth.
- **Storyboard, Version History & Exports:**
  - Generates scene-by-scene storyboards (`9:16` / `16:9`), preserves immutable script revisions (`restore` without overwriting drafts), and exports **TTS-ready `.txt` narration** and **full `.md` scripts**.

---

## Phase 2 Implemented Features (Trend Discovery & Research Engine)

- **Modular Research Providers (`providers/research/`):**
  - **YouTube Data API v3 (`youtube`):** Official `search.list` and `videos.list` integration for keyword/region/language/date-filtered video research, public statistics (views/likes/comments when exposed), and recurring keyword extraction. Requires `YOUTUBE_API_KEY`.
  - **Public RSS/Atom Feeds (`rss`):** Configurable RSS 2.0 and Atom feed parser (`REELFORGE_RSS_FEEDS`) with date and keyword filtering.
  - **Google Trends (`google_trends`, Optional):** Disabled by default (`GOOGLE_TRENDS_ENABLED=false`). Uses Google Trends' public daily trending RSS feed when enabled. Values reflect relative trending interest, **not** absolute search volumes, and may be rate-limited.
  - **Manual Topic Research (`manual`):** Always available with zero API keys—builds structured topic anchors, related keywords, and public reference links (Wikipedia, OpenAlex).
- **Transparent Trend Scoring (`engine/research/scoring.py`):**
  - Scores `0–100` only when sufficient independent signals exist (engagement ratio, cross-source repetition, or >= 2 historical SQLite observations).
  - Returns `Not enough data` instead of inventing scores, growth rates, or search volumes.
  - Never compares raw view counts across unrelated channels as equivalent.
- **Topic Opportunity Analysis (`engine/research/opportunities.py`):** Generates 6 short-form content angles (Beginner explanation, Lesser-known facts, Mystery/unanswered questions, Myth vs. reality, Timeline/historical, Short-form storytelling) using local keyword-derived templates unless an AI provider is configured.
- **SQLite Caching & Persistence:** Caches research responses with configurable TTL (`RESEARCH_CACHE_TTL`) and stores saved ideas (`SavedIdea`) and observation snapshots (`TrendObservation`).
- **Trend Discovery & Saved Ideas UI:** Search controls, provider status indicators, transparent trend cards, research detail modal, Saved Ideas library, and one-click **Add to Project**.

---

## Research Provider Configuration & Environment Variables

Copy `.env.example` to `.env` and configure only what you need:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `YOUTUBE_API_KEY` | *(blank)* | Official YouTube Data API v3 key (kept strictly on backend). |
| `GOOGLE_TRENDS_ENABLED` | `false` | Enable optional Google Trends daily RSS feed (`true` / `false`). |
| `REELFORGE_RSS_FEEDS` | Science RSS URLs | Comma-separated public RSS/Atom feed URLs. |
| `RESEARCH_CACHE_TTL` | `3600` | SQLite research cache lifetime in seconds. |
| `REELFORGE_MAX_CONCURRENT_RESEARCH` | `3` | Max concurrent provider requests (8 GB RAM friendly). |

### YouTube Data API Setup
1. Create a project in Google Cloud Console and enable **YouTube Data API v3**.
2. Create an API key and set `YOUTUBE_API_KEY=...` in your local `.env` file.
3. **Quota Note:** `search.list` consumes 100 quota units per call on YouTube's default daily quota (10,000 units/day). ReelForge AI caches responses in SQLite to minimize quota usage.

### Privacy & Data-Handling Notes
- API keys are read only by the FastAPI backend and are **never** exposed to the React frontend.
- Research queries and saved ideas are stored locally in `storage/reelforge.db`.
- ReelForge AI does not scrape websites in violation of terms of service or bypass authentication.

---

## Prerequisites

- **Python** 3.11+ (tested on Python 3.14.1)
- **Node.js** 20+ and **npm** (tested on Node.js v24.13.0 / npm 11.9.0)
- **FFmpeg** (available on `PATH` or configured in Settings)
- **Git**

---

## Installation & Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/Sandy-Dev-Hub/ReelForge-AI.git
cd ReelForge-AI
```

### 2. Backend Setup (Python Virtual Environment)

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r backend\requirements.txt
```

*(macOS / Linux: `source .venv/bin/activate` and `pip install -r backend/requirements.txt`)*

### 3. Frontend Setup

```powershell
cd frontend
npm install
cd ..
```

### 4. Environment Variables (Optional)

Copy `.env.example` to `.env` if you want to customize ports, database path, or storage directories:

```powershell
copy .env.example .env
```

---

## Running the Application

### Windows One-Click Scripts

- Start both backend and frontend in separate terminals:
  ```bat
  scripts\start_all.bat
  ```
- Or start individually:
  - `scripts\start_backend.bat` (runs FastAPI on `http://127.0.0.1:8000`)
  - `scripts\start_frontend.bat` (runs Vite on `http://localhost:5173`)

### Manual Commands (Cross-Platform)

1. **Backend:**
   ```bash
   cd backend
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. **Frontend:**
   ```bash
   cd frontend
   npm run dev
   ```

Open `http://localhost:5173` in your browser.

---

## Running Tests

- **Backend (Pytest):**
  ```bash
  pytest backend/tests
  ```
- **Frontend (Vitest):**
  ```bash
  cd frontend
  npm test
  ```

---

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.
