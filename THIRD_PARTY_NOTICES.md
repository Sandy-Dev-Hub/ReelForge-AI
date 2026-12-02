# Third-Party Notices & Attributions

ReelForge AI is licensed under the **MIT License** (see `LICENSE`).  
This file preserves copyright and licence notices for open-source packages and tools used by ReelForge AI.

---

## Core Backend Dependencies (Python)

- **FastAPI** — MIT License (Sebastián Ramírez)
- **Uvicorn** — BSD 3-Clause License (Encode OSS Ltd.)
- **SQLAlchemy** — MIT License (SQLAlchemy authors)
- **Pydantic / pydantic-settings** — MIT License (Samuel Colvin & contributors)
- **Pillow** — MIT-CMU (Historical PIL) License (Secret Labs AB, Fredrik Lundh, Jeffrey A. Clark & Pillow contributors)
- **HTTPX** — BSD 3-Clause License (Encode OSS Ltd.)
- **Keyring** — MIT License (Jason R. Coombs & contributors)
- **edge-tts** — LGPL v3.0 / GPL-compatible Python client for Microsoft Edge's online TTS service (used as an optional runtime package; no proprietary Microsoft assets are bundled in this repo)
- **python-multipart** — Apache License 2.0
- **pytest** — MIT License

## Core Frontend Dependencies (Node.js)

- **React & React DOM** — MIT License (Meta Platforms, Inc. and affiliates)
- **Vite** — MIT License (Evan You & Vite contributors)
- **TypeScript** — Apache License 2.0 (Microsoft Corporation)
- **Vitest / Testing Library** — MIT License

## External System Tools (User-Installed, Invoked via Subprocess)

- **FFmpeg & FFprobe** — LGPL v2.1+ / GPL v2+ depending on the user's installed build (https://ffmpeg.org). ReelForge AI does not statically link or redistribute FFmpeg binaries in this repository.

## Optional Future / Plugin Integrations (Not Bundled)

- **Lucide Icons** (`lucide-react`) — ISC License
- **Fabric.js** — MIT License
- **Anime.js** — MIT License
- **Lottie-web** — MIT License
- **D3.js** — ISC License
- **faster-whisper** — MIT License
- **Rhubarb Lip Sync** — MIT License
- **HyperFrames** — Apache License 2.0
- **ComfyUI** — GPL v3.0 (external user-run server only; never bundled)
- **stable-diffusion.cpp** — MIT License (model weights carry separate licences)
