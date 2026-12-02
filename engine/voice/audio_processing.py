"""FFmpeg & FFprobe audio processing engine (safe subprocess execution, low RAM)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from typing import Any


class AudioProcessingError(Exception):
    """Raised when FFmpeg or FFprobe fails."""


def resolve_bin(name: str, custom_path: str = "") -> str:
    if custom_path.strip() and Path(custom_path.strip()).exists():
        return custom_path.strip()
    found = shutil.which(name)
    if not found:
        raise AudioProcessingError(f"{name} executable not found on PATH.")
    return found


def probe_audio_duration(audio_path: Path, ffprobe_bin: str = "") -> float:
    """Return exact audio duration in seconds via ffprobe."""
    exe = resolve_bin("ffprobe", ffprobe_bin)
    proc = subprocess.run(
        [
            exe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise AudioProcessingError(f"ffprobe failed for {audio_path.name}.")
    data = json.loads(proc.stdout)
    dur = float(data.get("format", {}).get("duration") or 0.0)
    return round(dur, 3)


def normalize_audio_to_wav(
    src_path: Path,
    dst_wav: Path,
    sample_rate: int = 44100,
    channels: int = 1,
    volume: float = 1.0,
    trim_silence: bool = False,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    ffmpeg_bin: str = "",
) -> Path:
    """Normalize an audio clip to consistent PCM WAV for reliable concatenation."""
    exe = resolve_bin("ffmpeg", ffmpeg_bin)
    dst_wav.parent.mkdir(parents=True, exist_ok=True)

    filters: list[str] = []
    if abs(volume - 1.0) > 0.01:
        filters.append(f"volume={max(0.1, min(3.0, volume)):.2f}")
    if trim_silence:
        filters.append("silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:stop_threshold=-45dB")
    if fade_in > 0:
        filters.append(f"afade=t=in:st=0:d={fade_in:.2f}")
    if fade_out > 0:
        dur = probe_audio_duration(src_path)
        start_out = max(0.0, dur - fade_out)
        filters.append(f"afade=t=out:st={start_out:.2f}:d={fade_out:.2f}")

    cmd = [exe, "-y", "-i", str(src_path)]
    if filters:
        cmd.extend(["-af", ",".join(filters)])
    cmd.extend(["-ar", str(sample_rate), "-ac", str(channels), "-c:a", "pcm_s16le", str(dst_wav)])

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0 or not dst_wav.exists():
        raise AudioProcessingError(f"FFmpeg normalization failed: {proc.stderr.strip()[:240]}")
    return dst_wav


def generate_silence_wav(
    dst_wav: Path,
    duration_seconds: float,
    sample_rate: int = 44100,
    channels: int = 1,
    ffmpeg_bin: str = "",
) -> Path:
    """Generate a silent WAV clip of exact duration."""
    exe = resolve_bin("ffmpeg", ffmpeg_bin)
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    cl = "mono" if channels == 1 else "stereo"
    proc = subprocess.run(
        [
            exe,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"anullsrc=r={sample_rate}:cl={cl}",
            "-t",
            f"{max(0.05, duration_seconds):.3f}",
            "-c:a",
            "pcm_s16le",
            str(dst_wav),
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if proc.returncode != 0 or not dst_wav.exists():
        raise AudioProcessingError("Failed to generate silence clip.")
    return dst_wav


def concatenate_audio_clips(
    clips_with_pauses: list[tuple[Path, float]],
    output_path: Path,
    output_format: str = "mp3",
    normalize_loudness: bool = True,
    trim_silence: bool = False,
    volume: float = 1.0,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    ffmpeg_bin: str = "",
) -> dict[str, Any]:
    """Normalize and concatenate scene clips + pauses, cleaning up temp files."""
    if not clips_with_pauses:
        raise AudioProcessingError("No audio clips provided to merge.")

    exe = resolve_bin("ffmpeg", ffmpeg_bin)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="reelforge_audio_") as tmp_dir:
        tmp = Path(tmp_dir)
        concat_list: list[Path] = []

        for idx, (clip_path, pause_sec) in enumerate(clips_with_pauses):
            norm_wav = tmp / f"norm_{idx:03d}.wav"
            normalize_audio_to_wav(
                src_path=clip_path,
                dst_wav=norm_wav,
                volume=volume,
                trim_silence=trim_silence,
                ffmpeg_bin=exe,
            )
            concat_list.append(norm_wav)

            if pause_sec > 0.05 and idx < len(clips_with_pauses) - 1:
                sil_wav = tmp / f"pause_{idx:03d}.wav"
                generate_silence_wav(sil_wav, pause_sec, ffmpeg_bin=exe)
                concat_list.append(sil_wav)

        list_file = tmp / "concat.txt"
        list_file.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in concat_list),
            encoding="utf-8",
        )

        merged_wav = tmp / "merged_raw.wav"
        proc_concat = subprocess.run(
            [
                exe,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_file),
                "-c:a",
                "pcm_s16le",
                str(merged_wav),
            ],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if proc_concat.returncode != 0 or not merged_wav.exists():
            raise AudioProcessingError(
                f"FFmpeg concat failed: {proc_concat.stderr.strip()[:240]}"
            )

        filters: list[str] = []
        if normalize_loudness:
            filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")
        if fade_in > 0:
            filters.append(f"afade=t=in:st=0:d={fade_in:.2f}")
        if fade_out > 0:
            dur = probe_audio_duration(merged_wav)
            filters.append(f"afade=t=out:st={max(0.0, dur - fade_out):.2f}:d={fade_out:.2f}")

        cmd = [exe, "-y", "-i", str(merged_wav)]
        if filters:
            cmd.extend(["-af", ",".join(filters)])
        if output_format.lower() == "wav":
            cmd.extend(["-c:a", "pcm_s16le", str(output_path)])
        else:
            cmd.extend(["-c:a", "libmp3lame", "-b:a", "192k", str(output_path)])

        proc_final = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        if proc_final.returncode != 0 or not output_path.exists():
            raise AudioProcessingError(
                f"FFmpeg final encode failed: {proc_final.stderr.strip()[:240]}"
            )

    final_duration = probe_audio_duration(output_path)
    return {"output_path": str(output_path), "duration_seconds": final_duration}


def extract_waveform_peaks(audio_path: Path, num_bins: int = 96, ffmpeg_bin: str = "") -> list[float]:
    """Stream low-rate 8kHz mono PCM via FFmpeg to compute real normalized peaks."""
    exe = resolve_bin("ffmpeg", ffmpeg_bin)
    proc = subprocess.run(
        [
            exe,
            "-v",
            "quiet",
            "-i",
            str(audio_path),
            "-ac",
            "1",
            "-ar",
            "8000",
            "-f",
            "s16le",
            "pipe:1",
        ],
        capture_output=True,
        timeout=20,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        return []

    raw = proc.stdout
    sample_count = len(raw) // 2
    if sample_count == 0:
        return []

    bins = max(16, min(200, num_bins))
    step = max(1, sample_count // bins)
    peaks: list[float] = []
    for i in range(0, sample_count, step):
        chunk = raw[i * 2 : (i + step) * 2]
        if len(chunk) < 2:
            continue
        samples = struct.unpack(f"<{len(chunk) // 2}h", chunk)
        max_amp = max(abs(s) for s in samples) / 32768.0
        peaks.append(round(min(1.0, max_amp), 3))
        if len(peaks) >= bins:
            break
    return peaks
