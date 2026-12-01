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

> **Note:** Phase 1 focuses on the core foundation, project management, creator profiles, and settings. Automated AI scripting, voiceover synthesis, video rendering, and publishing modules are planned for upcoming phases. Publishing always requires explicit user approval.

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
