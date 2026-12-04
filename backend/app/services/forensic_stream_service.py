"""
Forensic Stream & Real-Time Call Analysis Service (Acoustic, Context LLM, or Dual Mode).
"""
from typing import Dict, Any, Optional, Tuple
import os, time, uuid
import numpy as np
import torch

from AI.data.preprocessing_pipeline import AudioPreprocessor
from AI.features.unified_extractor import UnifiedForensicFeatureExtractor
from AI.models.forensic_classifier import ForensicDetectionModel
from AI.inference.speaker_verifier import SpeakerConsistencyTracker, verify_against_vip, get_enrolled_vip_catalog
from AI.inference.calibrator import PhysicsGuidedCalibrator
from backend.app.services.risk_engine import ForensicRiskEngine
from backend.app.services.multi_segment_aggregator import aggregate_segments
from backend.app.services.forensic_timeline_helper import build_forensic_report_extensions
from backend.app.services.forensic_speech_helper import evaluate_speech_intent, is_context_mode_enabled
from backend.app.services.forensic_report_builder import build_and_save_report
from AI.preprocessing.audio_normalizer import decode_audio_bytes

class ForensicStreamService:
    """Singleton service managing deep learning inference and active call session state."""

    def __init__(self):
        self.preprocessor = AudioPreprocessor(target_sr=16000, target_duration_sec=4.0)
        self.extractor = UnifiedForensicFeatureExtractor(sr=16000)
        self.calibrator = PhysicsGuidedCalibrator()
        self.model = ForensicDetectionModel(prosody_dim=12, embedding_dim=128)
        self.active_calls: Dict[str, Dict[str, Any]] = {}

        ckpt_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "AI", "checkpoints", "forensic_model_trained.pt")
        if os.path.exists(ckpt_path):
            try:
                ckpt = torch.load(ckpt_path, map_location="cpu")
                self.model.load_state_dict(ckpt["model_state_dict"])
            except Exception:
                pass
        self.model.eval()

    def get_or_create_call_session(self, call_id: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if call_id not in self.active_calls:
            self.active_calls[call_id] = {
                "speaker_tracker": SpeakerConsistencyTracker(), "risk_engine": ForensicRiskEngine(),
                "context": context or {}, "pcm_buffer": np.array([], dtype=np.float32),
                "transcript_history": [], "frame_count": 0
            }
        elif context:
            self.active_calls[call_id]["context"].update(context)
        return self.active_calls[call_id]

    def close_call_session(self, call_id: str):
        self.active_calls.pop(call_id, None)

    def _infer_window(self, chunk: np.ndarray) -> Tuple[float, np.ndarray, Dict[str, float], Dict[str, float]]:
        feats = self.extractor.extract_features(chunk)
        c_t = torch.from_numpy(np.stack([feats["lfcc"], feats["mfcc"]]).astype(np.float32)).unsqueeze(0)
        s_t = torch.from_numpy(np.stack([feats["spectrogram"], feats["phase_derivative"]]).astype(np.float32)).unsqueeze(0)
        p_t = torch.from_numpy(np.array([list(feats["prosody"].values())[:12]], dtype=np.float32))
        with torch.no_grad():
            out = self.model(c_t, s_t, p_t)
        raw_p = float(out["spoof_prob"].squeeze().item())
        emb = out["forensic_embedding"].squeeze().cpu().numpy()
        raw_attrs = {k: float(v.squeeze().item()) for k, v in out["attributions"].items()}
        p_spoof, attributions = self.calibrator.calibrate(raw_p, raw_attrs, feats, chunk, sr=16000)
        return p_spoof, emb, attributions, feats["prosody"]

    def analyze_full_call(self, contents: bytes, filename: Optional[str] = None, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        t_start = time.perf_counter()
        raw_samples, sr = decode_audio_bytes(contents, filename=filename)
        duration_sec = round(len(raw_samples) / float(sr), 2) if sr > 0 else 1.0
        mode = str((context or {}).get("model_mode", "acoustic_only")).lower()
        is_ctx_only = mode in ("context", "llm", "context_llm_only")
        sanitized = raw_samples if is_ctx_only else self.preprocessor.sanitize(raw_samples, orig_sr=sr)
        speech_intent = evaluate_speech_intent(
            sanitized, sr=sr if is_ctx_only else 16000, filename=filename,
            claimed_vip=(context or {}).get("claimed_vip"), context=context
        )

        # Strict isolation: if context_llm_only selected, skip Voice Deepfake CNN & DSP scoring
        if is_ctx_only:
            c_score = float(speech_intent.get("semantic_threat_score", 0.0))
            verdict = speech_intent.get("context_verdict", "SAFE")
            tier = "CRITICAL" if verdict == "ALERT" else ("WARN" if verdict == "SUSPICIOUS" else "SAFE")
            action = "FREEZE_TRANSACTION" if tier == "CRITICAL" else ("REQUEST_CALLBACK" if tier == "WARN" else "CONTINUE_MONITORING")
            agg = {
                "final_risk_score": c_score, "final_threat_tier": tier, "action_recommendation": action,
                "overall_spoof_prob": 0.0, "voice_detection_risk": None, "context_detection_risk": c_score,
                "attributions": {}, "peak_segment": None
            }
            latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
            return build_and_save_report(
                f"ANL-{uuid.uuid4().hex[:10].upper()}", filename or "media_recording",
                duration_sec, latency_ms, agg, [], {"enrolled": False, "voice_swap_detected": False},
                {"timeline_5s_intervals": [], "comparison_metrics": {}, "llm_risk_explanation": None, "metrics": {"duration_seconds": duration_sec}},
                context, speech_intent
            )

        windows = self.preprocessor.strided_windows(sanitized, window_sec=4.0, hop_sec=2.0)
        tracker, risk_engine, segments = SpeakerConsistencyTracker(), ForensicRiskEngine(), []
        claimed_vip = (context or {}).get("claimed_vip") or (context or {}).get("claimed_identity")
        vip_res = {"impersonation_detected": False, "voiceprint_match_pct": 100.0}

        for idx, (chunk, s_sec, e_sec) in enumerate(windows):
            p_spoof, emb, attributions, prosody = self._infer_window(chunk)
            spk_res = tracker.update_with_chunk(emb, spoof_prob=p_spoof)
            vip_res = verify_against_vip(emb, claimed_vip_id=claimed_vip)
            spk_metrics = {
                "voice_swap_detected": spk_res["voice_swap_detected"], "speaker_drift": spk_res["speaker_drift"],
                "impersonation_detected": vip_res["impersonation_detected"], "voiceprint_match_pct": vip_res["voiceprint_match_pct"],
                "claimed_vip": claimed_vip
            }
            r_res = risk_engine.compute_risk(
                spoof_prob=p_spoof, attributions=attributions, dsp_features=prosody,
                speaker_metrics=spk_metrics, context=context, speech_analysis=speech_intent
            )
            segments.append({
                "segment_index": idx, "start_sec": s_sec, "end_sec": e_sec,
                "time_range": f"{int(s_sec//60):02d}:{int(s_sec%60):02d} - {int(e_sec//60):02d}:{int(e_sec%60):02d}",
                "spoof_prob": round(p_spoof * 100.0, 1), "risk_score": r_res["risk_score"],
                "voice_detection_risk": r_res["voice_detection_risk"], "context_detection_risk": r_res["context_detection_risk"],
                "analysis_mode": r_res["analysis_mode"], "threat_tier": r_res["threat_tier"],
                "speaker_drift": spk_res["speaker_drift"], "voice_swap_detected": spk_res["voice_swap_detected"],
                "attributions": {k: round(attributions.get(v, 0.05) * 100.0, 1) for k, v in [("spectral_anomaly", "spectral_score"), ("phase_discontinuity", "phase_score"), ("prosodic_unnaturalness", "prosodic_score")]},
                "dsp_features": {"f0_pitch_hz": prosody.get("f0_mean", 135.0), "jitter_percent": prosody.get("jitter_ppq", 0.35), "shimmer_percent": prosody.get("shimmer_apq", 2.5), "pause_ratio": prosody.get("pause_ratio", 0.20)}
            })

        speaker_summary = {
            "enrolled": tracker.enrolled, "max_drift": max([s["speaker_drift"] for s in segments]) if segments else 0.0,
            "voice_swap_detected": any(s["voice_swap_detected"] for s in segments),
            "impersonation_detected": vip_res["impersonation_detected"] if claimed_vip else False,
            "vip_verification": vip_res, "available_vips": get_enrolled_vip_catalog()
        }
        agg = aggregate_segments(segments, speaker_summary, context=context)
        ext = build_forensic_report_extensions(
            sanitized, duration_sec, agg, infer_fn=lambda c: self._infer_window(c)[0],
            speech_intent=speech_intent, precomputed_segments=segments
        )
        return build_and_save_report(
            f"ANL-{uuid.uuid4().hex[:10].upper()}", filename or "call_audio.wav", duration_sec,
            round((time.perf_counter() - t_start) * 1000.0, 2), agg, segments, speaker_summary, ext, context, speech_intent
        )

    def process_stream_chunk(self, call_id: str, pcm_chunk: np.ndarray, sr: int = 16000) -> Optional[Dict[str, Any]]:
        session = self.get_or_create_call_session(call_id)
        mono_16k = self.preprocessor.to_mono(pcm_chunk)
        if sr != 16000 and sr > 0:
            mono_16k = self.preprocessor.resample_polyphase(mono_16k, sr)
        session["pcm_buffer"] = np.concatenate([session["pcm_buffer"], mono_16k])
        mode = str(session["context"].get("model_mode", "acoustic_only")).lower()
        min_samples = 72000 if is_context_mode_enabled(session["context"]) else 32000  # 4.5s sentence for context, 2s fast acoustic
        if len(session["pcm_buffer"]) < min_samples:
            return None

        t0 = time.perf_counter()
        win_cap = 96000 if min_samples >= 72000 else 64000
        analysis_window = session["pcm_buffer"][-win_cap:]
        speech_intent = evaluate_speech_intent(
            analysis_window, sr=16000, context=session["context"], transcript_history=session["transcript_history"]
        )

        if mode in ("context", "llm", "context_llm_only"):
            c_score = float(speech_intent.get("semantic_threat_score", 0.0))
            v = speech_intent.get("context_verdict", "SAFE")
            tier = "CRITICAL" if v == "ALERT" else ("WARN" if v == "SUSPICIOUS" else "SAFE")
            action = "FREEZE_TRANSACTION" if tier == "CRITICAL" else ("REQUEST_CALLBACK" if tier == "WARN" else "CONTINUE_MONITORING")
            session["frame_count"] += 1
            session["pcm_buffer"] = session["pcm_buffer"][-16000:]
            return {
                "call_id": call_id, "frame_index": session["frame_count"], "timestamp_sec": round(session["frame_count"] * 4.5, 2),
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1), "threat_tier": tier,
                "risk_score": c_score, "voice_detection_risk": None, "context_detection_risk": c_score,
                "analysis_mode": "context_llm_only", "action": action, "voice_swap": False,
                "speech_text_analysis": speech_intent
            }

        waveform = self.preprocessor.temporal_framing(analysis_window, mode="eval")
        p_spoof, emb, attributions, prosody = self._infer_window(waveform)
        spk_res = session["speaker_tracker"].update_with_chunk(emb, spoof_prob=p_spoof)
        claimed_vip = session["context"].get("claimed_vip") or session["context"].get("claimed_identity")
        vip_res = verify_against_vip(emb, claimed_vip_id=claimed_vip)
        spk_metrics = {"voice_swap_detected": spk_res["voice_swap_detected"], "speaker_drift": spk_res["speaker_drift"], "impersonation_detected": vip_res["impersonation_detected"], "voiceprint_match_pct": vip_res["voiceprint_match_pct"], "claimed_vip": claimed_vip}

        r_res = session["risk_engine"].compute_risk(
            spoof_prob=p_spoof, attributions=attributions, dsp_features=prosody,
            speaker_metrics=spk_metrics, context=session["context"], speech_analysis=speech_intent
        )
        session["frame_count"] += 1
        session["pcm_buffer"] = session["pcm_buffer"][-16000 if min_samples >= 72000 else -48000:]
        return {
            "call_id": call_id, "frame_index": session["frame_count"], "timestamp_sec": round(session["frame_count"] * (4.5 if min_samples >= 72000 else 1.5), 2),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1), "threat_tier": r_res["threat_tier"],
            "risk_score": r_res["risk_score"], "voice_detection_risk": r_res["voice_detection_risk"],
            "context_detection_risk": r_res["context_detection_risk"], "analysis_mode": r_res["analysis_mode"],
            "action": r_res["action_recommendation"], "voice_swap": spk_res["voice_swap_detected"],
            "speaker_status": vip_res["status"] if claimed_vip else spk_res["verification_status"],
            "vip_verification": vip_res, "risk_breakdown": r_res["risk_breakdown"], "speech_text_analysis": speech_intent,
            "dsp_features": {"f0_pitch_hz": prosody.get("f0_mean", 135.0), "jitter_percent": prosody.get("jitter_ppq", 0.35), "shimmer_percent": prosody.get("shimmer_apq", 1.8), "pause_ratio": prosody.get("pause_ratio", 0.12), "spectral_flatness": prosody.get("spectral_flatness", 0.015)}
        }

forensic_stream_service = ForensicStreamService()
