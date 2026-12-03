"""
Audio normalization, multimedia decoding (WAV/MP3/FLAC/M4A/MP4/MOV/MKV/WEBM),
and resampling utilities converting incoming media into 16kHz mono float32 in-memory.
"""
import io
import os
import subprocess
import tempfile
from typing import Optional, Tuple
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from AI.configs.inference_config import TARGET_SAMPLE_RATE, ENERGY_THRESHOLD_RMS

CONTAINER_SIGNATURES = (b"ftyp", b"RIFF", b"OggS", b"fLaC", b"ID3", b"\x1aE\xdf\xa3", b"\xff\xfb", b"\xff\xf3")

def _decode_via_ffmpeg(data: bytes, filename: Optional[str] = None) -> Optional[Tuple[np.ndarray, int]]:
    """Extracts 16kHz mono PCM audio from MP4/MOV/MKV/M4A/WEBM containers using bundled FFmpeg."""
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None

    ext = os.path.splitext(filename or "")[1].lower() or ".mp4"
    fd, tmp_path = tempfile.mkstemp(suffix=ext)
    try:
        os.write(fd, data)
        os.close(fd)
        cmd = [
            ffmpeg_exe, "-y", "-i", tmp_path,
            "-vn", "-acodec", "pcm_s16le", "-ar", str(TARGET_SAMPLE_RATE),
            "-ac", "1", "-f", "wav", "pipe:1"
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
        if proc.returncode == 0 and len(proc.stdout) > 100:
            samples, sr = sf.read(io.BytesIO(proc.stdout), dtype="float32", always_2d=False)
            if len(samples) > 0:
                return samples, sr
    except Exception:
        return None
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
    return None

def decode_audio_bytes(data: bytes, filename: Optional[str] = None) -> tuple[np.ndarray, int]:
    """
    Decodes audio/video bytes (WAV, FLAC, OGG, MP4, MOV, MKV, M4A, MP3, WebM)
    into a float32 numpy array. Falls back to raw 16-bit PCM only when non-container PCM.
    """
    try:
        with io.BytesIO(data) as bio:
            samples, sr = sf.read(bio, dtype="float32", always_2d=False)
            return samples, sr
    except Exception:
        decoded = _decode_via_ffmpeg(data, filename=filename)
        if decoded is not None:
            return decoded

        # Check for compressed container header so corrupted containers raise rather than noise
        head = data[:32]
        if any(sig in head for sig in CONTAINER_SIGNATURES):
            raise ValueError("Unable to decode multimedia container audio track.")

        int_data = np.frombuffer(data, dtype=np.int16)
        samples = int_data.astype(np.float32) / 32768.0
        return samples, TARGET_SAMPLE_RATE

def to_mono_16k(samples: np.ndarray, sr: int) -> np.ndarray:
    """Converts multi-channel audio to mono and resamples to 16,000 Hz using Kaiser polyphase sinc."""
    if samples.ndim > 1:
        samples = np.mean(samples, axis=1)
    samples = samples.astype(np.float32)

    if sr != TARGET_SAMPLE_RATE and sr > 0:
        gcd = np.gcd(sr, TARGET_SAMPLE_RATE)
        up = TARGET_SAMPLE_RATE // gcd
        down = sr // gcd
        samples = resample_poly(samples, up, down, window=("kaiser", 5.0)).astype(np.float32)

    return samples

def compute_rms(samples: np.ndarray) -> float:
    if len(samples) == 0:
        return 0.0
    return float(np.sqrt(np.mean(samples**2) + 1e-12))

def normalize_rms(samples: np.ndarray, target_rms: float = 0.1) -> np.ndarray:
    current_rms = compute_rms(samples)
    if current_rms < 1e-6:
        return samples
    return np.clip(samples * (target_rms / current_rms), -0.99, 0.99).astype(np.float32)

def is_speech_present(samples: np.ndarray, threshold: float = ENERGY_THRESHOLD_RMS) -> bool:
    return compute_rms(samples) >= threshold
