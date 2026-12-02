# ReelForge AI — Open-Source Dependency Evaluation Matrix

This document evaluates candidate open-source repositories and media tools for ReelForge AI's expanded video production studio.  
**Target Baseline Hardware:** Windows 11/10 consumer laptop, **8 GB system RAM**, no dedicated GPU, no Docker, no Blender, no automatic multi-gigabyte model downloads.

> **Licensing Principle:** ReelForge AI itself is licensed under the **MIT License**. Using an MIT/Apache-2.0 software library does **not** make external model weights, stock media, or third-party templates MIT-licensed or unrestricted for commercial use. Model weights, fonts, and media assets carry their own licences and attribution duties.

---

## 1. Decision Summary

| Category | Recommended Core (Mode A — 8 GB RAM) | Optional / Later Phase | Rejected / Not Core |
| :--- | :--- | :--- | :--- |
| **Video Rendering & Assembly** | **FFmpeg** (LGPL/GPL CLI) + **FFprobe** | **HyperFrames** (Apache 2.0, HTML-to-video, optional Phase 5.5) | **MoviePy** (heavy memory/frame-buffer overhead), **Motion Canvas** (slowed core maintenance, Node/browser overhead) |
| **Animation & Motion Graphics** | CSS/SVG + **Anime.js** (MIT) or **Lottie-web** (MIT) | **D3.js** (ISC, charts/timelines in Phase 5.3/6), **Three.js** (MIT, optional) | **Manim** (requires LaTeX/Cairo/heavy Python deps ~1.5–3 GB; overkill for 8 GB core) |
| **Canvas & Thumbnail Editing** | **Pillow** (MIT-CMU, backend) + **Fabric.js** (MIT, Phase 6.3 frontend) | **Konva** (MIT, alternative to Fabric.js; pick one) | — |
| **AI Image Generation** | None (optional Mode B/C) | **stable-diffusion.cpp** (MIT, Mode B CPU/low-VRAM), **ComfyUI** (GPL-3.0, external server API only — never bundle) | **diffusers** as core (multi-GB PyTorch + CUDA/weights; optional Mode B only) |
| **AI Video Generation** | None (use animated stills + FFmpeg Ken Burns/pan/zoom) | **LTX-Video** / **Wan2.2** / **AnimateDiff** (Mode B/C external/high-VRAM adapters only) | **CogVideo** for 8 GB machines (16 GB+ VRAM minimum) |
| **Character Animation** | Procedural audio-energy mouth/idle motion (Pillow/Canvas/FFmpeg) | **Rhubarb Lip Sync** (MIT, lightweight CLI offline phoneme timing) | **SadTalker**, **LivePortrait** as core (heavy PyTorch + non-commercial InsightFace/Wav2Lip checkpoint caveats) |
| **Subtitles & Transcription** | Provider word timings + approximate timing fallback + **FFmpeg** `subtitles`/`ass` | **faster-whisper** (MIT, small/tiny CPU int8 models, explicitly enabled in Phase 6.1) | **openai/whisper** (heavier PyTorch footprint than CTranslate2 `faster-whisper`) |
| **Audio Processing** | **FFmpeg / FFprobe** (already core in Phase 4) | **pydub** (MIT, thin wrapper, optional) | **librosa** as core (NumPy/SciPy/LLVM/numba stack unnecessary when FFmpeg handles loudness/peaks/concat) |
| **Icons & UI Graphics** | **Lucide** (`lucide-react` / SVG, ISC) | **Tabler Icons** (MIT) | — |

---

## 2. Detailed Repository Evaluation

### A. Video Rendering and Editing

#### 1. FFmpeg (`FFmpeg/FFmpeg`)
- **Official Repository URL:** https://github.com/FFmpeg/FFmpeg
- **Maintenance Status:** Very active (industry standard, continuous releases).
- **Software Licence:** **LGPL v2.1+** or **GPL v2+/v3+** depending on build configuration (most Windows prebuilt binaries with `libx264` are GPL).
- **Model Weight / Asset Licences:** N/A (media codec & filter engine).
- **Commercial-Use Restrictions:** Allowed; if distributing GPL-configured FFmpeg binaries, GPL source-offer obligations apply to the FFmpeg binary. ReelForge AI invokes the user's local `ffmpeg` CLI subprocess rather than statically linking it.
- **Redistribution Requirements:** Do not bundle GPL binaries into proprietary distributions; instruct users to install FFmpeg or configure `ffmpeg_path`, and include FFmpeg notices if ever packaged.
- **Windows Compatibility:** Excellent (official/gyan.dev/BtbN Windows builds).
- **Minimum Hardware Requirements:** 2+ CPU cores, < 512 MB RAM for streaming 720p/1080p filters.
- **Approx. Installation Size:** ~80–150 MB binary.
- **GPU Required:** No (optional NVENC/QSV/AMF hardware acceleration if detected).
- **Internet / API Key Required:** No / No.
- **Integration Complexity:** Low (already integrated in Phase 4 via `subprocess` with `ffprobe`).
- **Security Considerations:** Sanitize all filenames/paths, disable arbitrary filtergraph injection from untrusted inputs, enforce timeouts.
- **8 GB RAM Suitability:** **Yes (Core Recommended).**

#### 2. MoviePy (`Zulko/moviepy`)
- **Official Repository URL:** https://github.com/Zulko/moviepy
- **Maintenance Status:** Active (v2.x rewrite released, moderate cadence).
- **Software Licence:** **MIT License**.
- **Model / Asset Licences:** N/A (wraps FFmpeg & ImageIO).
- **Commercial-Use Restrictions:** None from MoviePy (subject to underlying FFmpeg build).
- **Redistribution Requirements:** Preserve MIT copyright notice.
- **Windows Compatibility:** Good.
- **Minimum Hardware Requirements:** 2+ GB RAM; Python numpy frame arrays can spike RAM on long timelines.
- **Approx. Installation Size:** ~50–100 MB (plus numpy, imageio, decorator, proglog).
- **GPU / Internet / API Key Required:** No / No / No.
- **Integration Complexity:** Low–Medium.
- **Security Considerations:** Uses subprocess FFmpeg; avoid passing untrusted Python expressions.
- **8 GB RAM Suitability:** **Marginal for long-form.** Frame-by-frame Python/NumPy compositing uses noticeably more RAM and CPU than direct FFmpeg `filter_complex` pipelines. **Decision:** Prefer direct FFmpeg CLI pipelines.

#### 3. HyperFrames (`heygen-com/hyperframes`)
- **Official Repository URL:** https://github.com/heygen-com/hyperframes
- **Maintenance Status:** Active (Apache 2.0 HTML-to-video composition framework).
- **Software Licence:** **Apache License 2.0**.
- **Model / Asset Licences:** Composition templates/assets vary by source; GSAP standard license has separate terms if used.
- **Commercial-Use Restrictions:** Permissive Apache 2.0 for core framework.
- **Redistribution Requirements:** Preserve Apache 2.0 notice and `NOTICE` file.
- **Windows Compatibility:** Good (Node.js + headless Chromium + FFmpeg).
- **Minimum Hardware Requirements:** 4–8 GB RAM (headless Chromium frame capture).
- **Approx. Installation Size:** ~250–500 MB (Node deps + Chromium if not already installed).
- **GPU / Internet / API Key Required:** No / No (for local render) / No.
- **Integration Complexity:** Medium (CLI/HTML composition boundary).
- **Security Considerations:** Never render untrusted HTML/JS without sandboxing; disable network access inside headless renderers for untrusted templates.
- **8 GB RAM Suitability:** **Conditional (Optional Phase 5.5).** Good candidate as the single optional HTML/motion-graphics renderer if needed, kept strictly optional behind FFmpeg core.

#### 4. Motion Canvas (`motion-canvas/motion-canvas`)
- **Official Repository URL:** https://github.com/motion-canvas/motion-canvas
- **Maintenance Status:** Slowed core maintenance (community forks active).
- **Software Licence:** **MIT License**.
- **Model / Asset Licences:** N/A.
- **Commercial-Use Restrictions:** None (MIT).
- **Redistribution Requirements:** Preserve MIT copyright notice.
- **Windows Compatibility:** Good (Node.js + Vite + Chromium).
- **Minimum Hardware Requirements:** 4–8 GB RAM.
- **Approx. Installation Size:** ~200–400 MB.
- **GPU / Internet / API Key Required:** No / No / No.
- **Integration Complexity:** High (requires TypeScript scene compilation & Vite runtime).
- **Security Considerations:** Executes TypeScript/JS scene modules — untrusted templates must never be executed.
- **8 GB RAM Suitability:** **Deferred.** Given slowed core maintenance and TypeScript build overhead, prefer lightweight JSON/CSS/SVG templates + FFmpeg (and optionally HyperFrames) first.

---

### B. Animation and Motion Graphics

#### 5. Anime.js (`juliangarnier/anime`)
- **Official Repository URL:** https://github.com/juliangarnier/anime
- **Maintenance Status:** Active (v4 available).
- **Software Licence:** **MIT License**.
- **Commercial / Redistribution:** Commercial use permitted; preserve MIT notice.
- **Windows / Hardware / Size:** Browser/JS (~20–60 KB gzipped). Zero GPU/API/internet needed.
- **Integration Complexity / Security:** Low. Use declarative JSON template schemas rather than executing untrusted JS.
- **8 GB RAM Suitability:** **Yes (Recommended for Phase 5.3 preview UI).**

#### 6. Lottie-web (`airbnb/lottie-web`)
- **Official Repository URL:** https://github.com/airbnb/lottie-web
- **Maintenance Status:** Mature / Widely used (maintenance moderate; `lottie-web` / `@lottiefiles/dotlottie-web` ecosystem).
- **Software Licence:** **MIT License**.
- **Asset Licences:** **Critical:** Public Lottie JSON files on third-party sites are **not** automatically MIT/CC0; each animation asset's licence must be verified.
- **Windows / Hardware / Size:** Browser/JS (~60–150 KB). Zero GPU/API/internet needed.
- **Security Considerations:** Validate Lottie JSON schema, disallow script expressions (`eval`) in Lottie JSON, enforce file size limits.
- **8 GB RAM Suitability:** **Yes (Recommended for Phase 5.2/5.3).**

#### 7. Manim Community (`ManimCommunity/manim`)
- **Official Repository URL:** https://github.com/ManimCommunity/manim
- **Maintenance Status:** Active.
- **Software Licence:** **MIT License**.
- **Commercial / Redistribution:** MIT; preserve copyright notice.
- **Windows Compatibility:** Moderate (requires Python + Cairo + Pango + FFmpeg + optional LaTeX).
- **Minimum Hardware / Size:** 4–8 GB RAM; **1.5–3+ GB** with MiKTeX/TeXLive for formula rendering.
- **GPU / Internet / API Key:** No / No / No.
- **Security Considerations:** Executes Python scene classes — never run untrusted/AI-generated Manim code without explicit sandboxing.
- **8 GB RAM Suitability:** **Rejected for core.** Too heavy to install on ordinary laptops; optional future plugin at most.

#### 8. Three.js (`mrdoob/three.js`)
- **Official Repository URL:** https://github.com/mrdoob/three.js
- **Maintenance Status:** Very active.
- **Software Licence:** **MIT License**.
- **Hardware / Size:** ~600 KB–1 MB JS; WebGL works on integrated GPUs/CPU SwiftShader, though complex 3D scenes stress 8 GB laptops.
- **8 GB RAM Suitability:** **Optional only** for lightweight 3D cards/charts if needed later.

#### 9. D3.js (`d3/d3`)
- **Official Repository URL:** https://github.com/d3/d3
- **Maintenance Status:** Mature, stable, maintained.
- **Software Licence:** **ISC License** (MIT/BSD-2 equivalent).
- **Hardware / Size:** Modular JS (~30–250 KB); generates deterministic SVG charts/timelines.
- **8 GB RAM Suitability:** **Yes (Recommended for Phase 5.3 Educational & Documentary Pack charts/timelines).**

---

### C. Canvas and Thumbnail Editing

#### 10. Fabric.js (`fabricjs/fabric.js`)
- **Official Repository URL:** https://github.com/fabricjs/fabric.js
- **Maintenance Status:** Active (v6 TypeScript rewrite).
- **Software Licence:** **MIT License**.
- **Windows / Hardware / Size:** ~300 KB JS; runs smoothly in browser on 8 GB RAM.
- **Security Considerations:** Sanitize SVG imports before loading into Fabric canvas.
- **8 GB RAM Suitability:** **Yes (Recommended for Phase 6.3 Thumbnail Designer).**

#### 11. Konva (`konvajs/konva`)
- **Official Repository URL:** https://github.com/konvajs/konva
- **Maintenance Status:** Active (`react-konva` available).
- **Software Licence:** **MIT License**.
- **8 GB RAM Suitability:** **Yes (Viable alternative to Fabric.js; select one in Phase 6.3 to avoid duplicate canvas libraries).**

#### 12. Pillow (`python-pillow/Pillow`)
- **Official Repository URL:** https://github.com/python-pillow/Pillow
- **Maintenance Status:** Very active (already installed in `backend/requirements.txt`).
- **Software Licence:** **MIT-CMU (PIL) License**.
- **8 GB RAM Suitability:** **Yes (Already Core).** Ideal for thumbnails, safe image validation, rasterization, and procedural frame overlays.

---

### D. AI Image Generation (Optional Mode B / Mode C Only)

#### 13. stable-diffusion.cpp (`leejet/stable-diffusion.cpp`)
- **Official Repository URL:** https://github.com/leejet/stable-diffusion.cpp
- **Maintenance Status:** Active.
- **Software Licence:** **MIT License**.
- **Model Weight Licences:** **Separate per model** (e.g., SD 1.5 CreativeML Open RAIL-M, SDXL Open RAIL++, Flux Schnell Apache 2.0, Flux Dev non-commercial).
- **Hardware / Size:** C++/GGML, CPU-capable (8–16 GB RAM depending on quantization; slow on CPU) or low-VRAM GPU (4–8 GB VRAM); weights are **2–8 GB** (never auto-downloaded).
- **8 GB RAM Suitability:** **Optional Mode B adapter only** (user-installed binary + user-supplied weights).

#### 14. ComfyUI (`Comfy-Org/ComfyUI`)
- **Official Repository URL:** https://github.com/Comfy-Org/ComfyUI
- **Maintenance Status:** Very active.
- **Software Licence:** **GPL v3.0**.
- **Commercial / Redistribution:** **Copyleft!** Do **not** bundle or embed ComfyUI code in ReelForge AI. Only communicate over HTTP API to a user-managed external ComfyUI instance (`127.0.0.1:8188`).
- **Hardware / Size:** 8–16+ GB RAM + 6–12+ GB VRAM recommended; 5–20 GB install + models.
- **Security Considerations:** Validate workflow JSON, restrict endpoint to localhost/user-configured URL with SSRF protection.
- **8 GB RAM Suitability:** **Optional external Mode B API adapter only.**

#### 15. Hugging Face Diffusers (`huggingface/diffusers`)
- **Official Repository URL:** https://github.com/huggingface/diffusers
- **Maintenance Status:** Very active.
- **Software Licence:** **Apache License 2.0** (model weights carry separate licences).
- **Hardware / Size:** Requires PyTorch (~2–5 GB) + multi-GB model weights + 8–16+ GB RAM / GPU VRAM.
- **8 GB RAM Suitability:** **Not suitable for core 8 GB install.** Optional Mode B plugin/external worker only.

---

### E. AI Video Generation (Optional Mode B / Mode C Only — Not 8 GB Core)

#### 16. Wan2.2 (`Wan-Video/Wan2.2`)
- **Official Repository URL:** https://github.com/Wan-Video/Wan2.2
- **Maintenance Status:** Active.
- **Software Licence & Weights:** **Apache License 2.0**.
- **Hardware / Size:** Lite 1.3B/5B models need **8–12 GB VRAM**; 14B flagship needs **24 GB VRAM** (or heavy offloading). Multi-GB weights.
- **8 GB RAM Suitability:** **No (requires dedicated GPU).** Optional remote/high-spec Mode B/C adapter only.

#### 17. LTX-Video (`Lightricks/LTX-Video`)
- **Official Repository URL:** https://github.com/Lightricks/LTX-Video
- **Maintenance Status:** Active.
- **Software Licence & Weights:** **LTX Community License** (custom commercial revenue threshold; verify current terms).
- **Hardware / Size:** ~8–16 GB VRAM minimum; large system RAM for offloading.
- **8 GB RAM Suitability:** **No.** Optional high-spec Mode B/C adapter only.

#### 18. AnimateDiff (`guoyww/AnimateDiff`)
- **Official Repository URL:** https://github.com/guoyww/AnimateDiff
- **Maintenance Status:** Moderate (widely used via ComfyUI).
- **Software Licence:** Code MIT/Apache; base SD checkpoints carry separate licences (Open RAIL-M, etc.).
- **Hardware / Size:** 6–16 GB VRAM depending on SD 1.5 vs SDXL.
- **8 GB RAM Suitability:** **No.** Optional ComfyUI workflow adapter only.

#### 19. CogVideo / CogVideoX (`THUDM/CogVideo`)
- **Official Repository URL:** https://github.com/THUDM/CogVideo
- **Maintenance Status:** Active.
- **Software Licence:** **CogVideoX License** (custom open-weights terms; check commercial clauses).
- **Hardware / Size:** **16 GB+ VRAM** minimum for 2B/5B.
- **8 GB RAM Suitability:** **Rejected for 8 GB laptops.**

---

### F. Character Animation

#### 20. Rhubarb Lip Sync (`DanielSWolf/rhubarb-lip-sync`)
- **Official Repository URL:** https://github.com/DanielSWolf/rhubarb-lip-sync
- **Maintenance Status:** Mature, stable releases.
- **Software Licence:** **MIT License**.
- **Hardware / Size:** CPU-only C++ CLI (~30–60 MB), runs easily on 8 GB RAM, zero GPU/internet/API key.
- **8 GB RAM Suitability:** **Yes (Recommended optional CLI for Phase 5.6 2D mouth-shape JSON timing).**

#### 21. SadTalker (`OpenTalker/SadTalker`) & LivePortrait (`KwaiVGI/LivePortrait`)
- **Official Repository URLs:** https://github.com/OpenTalker/SadTalker , https://github.com/KwaiVGI/LivePortrait
- **Software Licences:** SadTalker: **Apache 2.0**; LivePortrait: **MIT** (code/weights), **but** InsightFace/Wav2Lip/Deep3DFace dependencies carry **non-commercial research restrictions**.
- **Hardware / Size:** PyTorch + 4–8+ GB VRAM + multi-GB checkpoints.
- **8 GB RAM Suitability:** **Rejected for core.** Optional external Mode B only, with explicit non-commercial dependency warnings and likeness-consent checks.

---

### G. Subtitles, Transcription & Audio Processing

#### 22. faster-whisper (`SYSTRAN/faster-whisper`)
- **Official Repository URL:** https://github.com/SYSTRAN/faster-whisper
- **Maintenance Status:** Active.
- **Software Licence:** **MIT License** (Whisper model weights are MIT).
- **Hardware / Size:** CTranslate2 CPU `int8` `tiny`/`base` models use ~150–400 MB RAM and ~75–150 MB disk. **Never auto-download**; user must explicitly enable in Phase 6.1.
- **8 GB RAM Suitability:** **Yes (Recommended optional Phase 6.1 transcription engine using tiny/base CPU int8).**

#### 23. openai/whisper (`openai/whisper`)
- **Official Repository URL:** https://github.com/openai/whisper
- **Software Licence:** **MIT License**.
- **8 GB RAM Suitability:** **Superseded by `faster-whisper`** (requires full PyTorch and higher RAM).

#### 24. pydub (`jiaaro/pydub`) & librosa (`librosa/librosa`)
- **Official Repository URLs:** https://github.com/jiaaro/pydub (MIT), https://github.com/librosa/librosa (ISC).
- **8 GB RAM Suitability:** FFmpeg/FFprobe already handles loudness (`loudnorm`), silence detection, concatenation, and waveform peaks with minimal RAM. `pydub` is optional; `librosa` is **not needed** in core.

---

### H. Graphics and Icons

#### 25. Lucide (`lucide-icons/lucide`) & Tabler Icons (`tabler/tabler-icons`)
- **Official Repository URLs:** https://github.com/lucide-icons/lucide (**ISC**), https://github.com/tabler/tabler-icons (**MIT**).
- **8 GB RAM Suitability:** **Yes.** Lightweight tree-shakeable SVG icons for UI and video overlays (`lucide-react` recommended as primary icon set).
