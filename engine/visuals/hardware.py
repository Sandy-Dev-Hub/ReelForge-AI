"""Local hardware capability detector optimized for 8 GB RAM consumer laptops."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import platform
import shutil
import subprocess


@dataclass(slots=True)
class HardwareCapabilities:
    os_name: str
    cpu_cores: int
    total_ram_mb: int
    available_ram_mb: int
    available_storage_gb: float
    gpu_available: bool
    gpu_name: str
    ffmpeg_available: bool
    ffprobe_available: bool
    hardware_encoders: list[str] = field(default_factory=list)
    recommended_preview_resolution: str = "480p"
    recommended_max_threads: int = 2
    sequential_processing_recommended: bool = True
    local_ai_video_supported: bool = False
    recommendations: list[str] = field(default_factory=list)


def _get_memory_mb() -> tuple[int, int]:
    """Return (total_ram_mb, available_ram_mb) using OS APIs without extra packages."""
    system = platform.system()
    if system == "Windows":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                total = int(stat.ullTotalPhys // (1024 * 1024))
                avail = int(stat.ullAvailPhys // (1024 * 1024))
                return total, avail
        except Exception:
            pass
    elif system == "Linux":
        try:
            meminfo: dict[str, int] = {}
            with open("/proc/meminfo", "r", encoding="utf-8") as fh:
                for line in fh:
                    parts = line.split(":")
                    if len(parts) == 2:
                        val = parts[1].strip().split()[0]
                        meminfo[parts[0]] = int(val) // 1024
            total = meminfo.get("MemTotal", 0)
            avail = meminfo.get("MemAvailable", meminfo.get("MemFree", 0))
            if total > 0:
                return total, avail
        except Exception:
            pass
    return 0, 0


def _detect_gpu() -> tuple[bool, str]:
    """Check for NVIDIA GPU via nvidia-smi without failing if unavailable."""
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return False, "No dedicated NVIDIA GPU detected (CPU Mode A active)"
    try:
        proc = subprocess.run(
            [nvidia_smi, "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return True, proc.stdout.strip().splitlines()[0].strip()
    except Exception:
        pass
    return False, "No dedicated NVIDIA GPU detected (CPU Mode A active)"


def _detect_ffmpeg_encoders(ffmpeg_bin: str | None) -> list[str]:
    if not ffmpeg_bin:
        return []
    candidates = ("h264_nvenc", "h264_qsv", "h264_amf", "libx264")
    found: list[str] = []
    try:
        proc = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        if proc.returncode == 0:
            out = proc.stdout
            for enc in candidates:
                if enc in out:
                    found.append(enc)
    except Exception:
        pass
    return found


def detect_hardware_capabilities(storage_path: str = ".", ffmpeg_path: str = "") -> HardwareCapabilities:
    """Inspect local CPU, available RAM, storage, GPU, and FFmpeg capabilities."""
    cpu_cores = os.cpu_count() or 2
    total_ram_mb, available_ram_mb = _get_memory_mb()

    try:
        usage = shutil.disk_usage(storage_path if os.path.exists(storage_path) else ".")
        available_storage_gb = round(usage.free / (1024**3), 2)
    except Exception:
        available_storage_gb = 0.0

    ffmpeg_bin = ffmpeg_path.strip() if ffmpeg_path.strip() and os.path.exists(ffmpeg_path.strip()) else shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin and ffmpeg_bin:
        sibling = os.path.join(os.path.dirname(ffmpeg_bin), "ffprobe.exe" if platform.system() == "Windows" else "ffprobe")
        if os.path.exists(sibling):
            ffprobe_bin = sibling

    gpu_available, gpu_name = _detect_gpu()
    encoders = _detect_ffmpeg_encoders(ffmpeg_bin)

    low_ram = total_ram_mb > 0 and (total_ram_mb <= 9000 or available_ram_mb < 3000)
    recommended_preview = "360p" if (available_ram_mb and available_ram_mb < 2200) else "480p"
    recommended_threads = max(1, min(2, cpu_cores // 2)) if low_ram else max(2, min(4, cpu_cores // 2))

    recommendations: list[str] = []
    if low_ram or total_ram_mb == 0:
        recommendations.append(
            "Keep sequential media processing enabled and use 360p/480p preview renders for smooth 8 GB RAM performance."
        )
    if not gpu_available:
        recommendations.append(
            "Use Mode A (FFmpeg + Pillow + stock/procedural visuals). Local AI video diffusion models require a dedicated GPU."
        )
    if not ffmpeg_bin:
        recommendations.append("Install FFmpeg or configure its path in Settings before video rendering.")

    return HardwareCapabilities(
        os_name=f"{platform.system()} {platform.release()}".strip(),
        cpu_cores=cpu_cores,
        total_ram_mb=total_ram_mb,
        available_ram_mb=available_ram_mb,
        available_storage_gb=available_storage_gb,
        gpu_available=gpu_available,
        gpu_name=gpu_name,
        ffmpeg_available=bool(ffmpeg_bin),
        ffprobe_available=bool(ffprobe_bin),
        hardware_encoders=encoders,
        recommended_preview_resolution=recommended_preview,
        recommended_max_threads=recommended_threads,
        sequential_processing_recommended=True,
        local_ai_video_supported=gpu_available and total_ram_mb >= 15000,
        recommendations=recommendations,
    )
