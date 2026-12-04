"""
Zero-Disk Bilingual Chunked Speech-to-Text Engine (English, Hindi & Hinglish).
Transcribes short 2-8s mic slices or slices long 20-30s+ audio/video tracks
into overlapping 7.5s windows so every spoken word is captured with timestamps.
"""
import io
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Dict, Any, List, Tuple
import numpy as np
import soundfile as sf
import speech_recognition as sr

_CHUNK_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="vs_chunk")
_ASR_EXECUTOR = ThreadPoolExecutor(max_workers=8, thread_name_prefix="vs_asr")
ASR_WALL_TIMEOUT_SEC = 3.5
ASR_OFFLINE_COOLDOWN_SEC = 20.0

def _normalize_slice(samples: np.ndarray) -> np.ndarray:
    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    if 0.006 < peak < 0.75:
        return np.clip(samples * (0.85 / peak), -1.0, 1.0).astype(np.float32)
    return samples.astype(np.float32)

def _merge_overlap_words(prev_text: str, next_text: str) -> str:
    """Merges consecutive chunks while trimming 1-2 duplicated boundary words."""
    if not prev_text:
        return next_text
    if not next_text:
        return prev_text
    p_words = prev_text.split()
    n_words = next_text.split()
    max_ov = min(3, len(p_words), len(n_words))
    overlap = 0
    for k in range(max_ov, 0, -1):
        if [w.lower() for w in p_words[-k:]] == [w.lower() for w in n_words[:k]]:
            overlap = k
            break
    return " ".join(p_words + n_words[overlap:]).strip()

class BilingualChunkedASR:
    """In-memory ASR supporting live mic windows and full 20-30s+ video tracks."""

    def __init__(self, target_sr: int = 16000):
        self.sr = target_sr
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = 180
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.operation_timeout = ASR_WALL_TIMEOUT_SEC
        self._google_cooldown_until = 0.0

    def _recognize_bounded(self, audio: sr.AudioData, language: str) -> str:
        """Executes Google ASR under a strict wall-clock budget to prevent hung sockets."""
        if time.monotonic() < self._google_cooldown_until:
            return ""
        try:
            fut = _ASR_EXECUTOR.submit(self.recognizer.recognize_google, audio, language=language)
            return str(fut.result(timeout=ASR_WALL_TIMEOUT_SEC) or "").strip()
        except sr.UnknownValueError:
            return ""
        except (FuturesTimeoutError, sr.RequestError, Exception):
            self._google_cooldown_until = time.monotonic() + ASR_OFFLINE_COOLDOWN_SEC
            return ""

    def transcribe_chunk(self, mono_16k: np.ndarray, classifier=None) -> str:
        """Transcribes one <= 9s mono 16kHz numpy array using en-IN and adaptive hi-IN."""
        rms = float(np.sqrt(np.mean(mono_16k ** 2) + 1e-12)) if len(mono_16k) else 0.0
        if rms < 0.003 or len(mono_16k) < int(0.35 * self.sr) or time.monotonic() < self._google_cooldown_until:
            return ""

        norm = _normalize_slice(mono_16k)
        buf = io.BytesIO()
        sf.write(buf, norm, self.sr, format="WAV", subtype="PCM_16")
        buf.seek(0)

        try:
            with sr.AudioFile(buf) as src:
                audio = self.recognizer.record(src)
        except Exception:
            return ""

        fut_en = _ASR_EXECUTOR.submit(self._recognize_bounded, audio, "en-IN")
        fut_hi = _ASR_EXECUTOR.submit(self._recognize_bounded, audio, "hi-IN")
        try:
            en_text = fut_en.result(timeout=ASR_WALL_TIMEOUT_SEC + 0.5)
        except Exception:
            en_text = ""
        try:
            hi_text = fut_hi.result(timeout=ASR_WALL_TIMEOUT_SEC + 0.5)
        except Exception:
            hi_text = ""

        if en_text and hi_text and classifier is not None and classifier.is_trained:
            ep = 1.0 - classifier.predict_probs(en_text)["p_safe"]
            hp = 1.0 - classifier.predict_probs(hi_text)["p_safe"]
            if hp > ep + 0.12 or len(hi_text.split()) > len(en_text.split()) + 1:
                return hi_text
        return en_text or hi_text

    def transcribe_waveform_with_segments(
        self, mono_16k: np.ndarray, classifier=None, chunk_sec: float = 7.5, hop_sec: float = 7.0
    ) -> Dict[str, Any]:
        """Captures full verbatim transcript and timestamped segments concurrently for long audio/video."""
        total_samples = len(mono_16k)
        if total_samples == 0 or time.monotonic() < self._google_cooldown_until:
            return {"transcript": "", "segments": []}

        duration_sec = total_samples / float(self.sr)
        if duration_sec <= 9.0:
            txt = self.transcribe_chunk(mono_16k, classifier=classifier)
            segs = [{"time_range": f"00:00 - 00:{int(round(duration_sec)):02d}", "text": txt}] if txt else []
            return {"transcript": txt, "segments": segs}

        win_len, hop_len = int(chunk_sec * self.sr), int(hop_sec * self.sr)
        windows: List[Tuple[int, int, np.ndarray]] = []
        start = 0
        while start < total_samples:
            end = min(total_samples, start + win_len)
            windows.append((start, end, mono_16k[start:end]))
            if end >= total_samples:
                break
            start += hop_len

        first_txt = self.transcribe_chunk(windows[0][2], classifier=classifier)
        texts = [first_txt]
        if len(windows) > 1 and time.monotonic() >= self._google_cooldown_until:
            futs = [_CHUNK_EXECUTOR.submit(self.transcribe_chunk, w[2], classifier) for w in windows[1:]]
            for f in futs:
                try:
                    texts.append(f.result(timeout=ASR_WALL_TIMEOUT_SEC + 2.0))
                except Exception:
                    texts.append("")
        else:
            texts.extend([""] * (len(windows) - 1))

        segments: List[Dict[str, Any]] = []
        full_transcript = ""
        for (start_s, end_s, _), txt in zip(windows, texts):
            if txt:
                s_sec, e_sec = int(start_s // self.sr), int(np.ceil(end_s / self.sr))
                t_range = f"{s_sec // 60:02d}:{s_sec % 60:02d} - {e_sec // 60:02d}:{e_sec % 60:02d}"
                segments.append({"time_range": t_range, "start_sec": s_sec, "end_sec": e_sec, "text": txt})
                full_transcript = _merge_overlap_words(full_transcript, txt)

        return {"transcript": full_transcript, "segments": segments}

bilingual_asr = BilingualChunkedASR(target_sr=16000)
