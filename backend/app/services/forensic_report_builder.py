"""
Forensic Report Builder and DB Persistence Helper.
Constructs multi-modal forensic analysis reports incorporating acoustic,
biometric, and audio-language LLM intent telemetry.
"""
from typing import Dict, Any, List, Optional
from backend.app.database import repository

def build_and_save_report(
    analysis_id: str,
    filename: str,
    duration_sec: float,
    latency_ms: float,
    agg: Dict[str, Any],
    segments: List[Dict[str, Any]],
    speaker_summary: Dict[str, Any],
    ext: Dict[str, Any],
    context: Optional[Dict[str, Any]],
    speech_intent: Dict[str, Any]
) -> Dict[str, Any]:
    """Assembles and persists complete forensic report."""
    final_risk = agg["final_risk_score"]
    tier = agg["final_threat_tier"]
    action = agg["action_recommendation"]
    ctx_enabled = bool(speech_intent.get("enabled", False))
    mode = str((context or {}).get("model_mode", "acoustic_only")).lower()

    if ctx_enabled:
        c_verdict = speech_intent.get("context_verdict", "SAFE")
        c_score = float(speech_intent.get("semantic_threat_score", 0.0))
        if mode in ("context", "llm", "context_llm_only"):
            final_risk = c_score
            tier = "CRITICAL" if c_verdict == "ALERT" else ("WARN" if c_verdict == "SUSPICIOUS" else "SAFE")
            action = "FREEZE_TRANSACTION" if tier == "CRITICAL" else ("REQUEST_CALLBACK" if tier == "WARN" else "CONTINUE_MONITORING")
        elif c_verdict == "ALERT" or c_score >= 70.0:
            final_risk = max(final_risk, c_score)
            tier = "CRITICAL"
            action = "FREEZE_TRANSACTION"
        elif c_verdict == "SUSPICIOUS" or c_score >= 40.0:
            if tier != "CRITICAL":
                final_risk = max(final_risk, min(68.5, c_score))
                tier = "WARN"
                action = "REQUEST_CALLBACK"

    voice_risk = None if mode in ("context", "llm", "context_llm_only") else agg.get("voice_detection_risk", final_risk)
    if mode in ("acoustic", "voice", "acoustic_only"):
        context_risk = None
    else:
        context_risk = float(speech_intent.get("semantic_threat_score", 0.0))

    report = {
        "analysis_id": analysis_id,
        "filename": filename or "call_audio.wav",
        "duration_sec": duration_sec,
        "status": "COMPLETED",
        "latency_ms": latency_ms,
        "final_risk_score": final_risk,
        "risk_score": final_risk,
        "final_threat_tier": tier,
        "threat_tier": tier,
        "is_synthetic": bool(final_risk >= 50.0),
        "action_recommendation": action,
        "analysis_mode": mode,
        "voice_detection_risk": round(float(voice_risk), 1) if voice_risk is not None else None,
        "context_detection_risk": round(float(context_risk), 1) if context_risk is not None else None,
        "overall_spoof_prob": agg["overall_spoof_prob"],
        "spoof_probability": agg["overall_spoof_prob"],
        "segments_count": len(segments),
        "segments": segments,
        "speaker_verification": speaker_summary,
        "attributions": agg["attributions"],
        "context_applied": context or {},
        "risk_breakdown": segments[-1]["risk_score"] if segments else {},
        "multi_layer_analysis": segments[-1]["dsp_features"] if segments else {},
        "speech_text_analysis": speech_intent,
        "timeline_5s_intervals": ext["timeline_5s_intervals"],
        "comparison_metrics": ext["comparison_metrics"],
        "llm_risk_explanation": ext["llm_risk_explanation"],
        "metrics": ext["metrics"]
    }

    try:
        repository.save_analysis({
            "analysis_id": analysis_id,
            "session_id": (context or {}).get("call_id"),
            "mode": "telecom_rest",
            "filename": filename,
            "label": tier,
            "confidence": round(agg["overall_spoof_prob"] / 100.0, 2),
            "synthetic_probability": agg["overall_spoof_prob"],
            "is_synthetic": bool(final_risk >= 50.0),
            "status": "success",
            "processing_time_ms": latency_ms,
            "model_identifier": "voiceshield-deep-fusion-v2",
            "disclaimer": "Forensic estimation.",
            "segments_count": len(segments),
            "segments": segments,
            "timeline_5s_intervals": ext["timeline_5s_intervals"],
            "comparison_metrics": ext["comparison_metrics"],
            "llm_risk_explanation": ext["llm_risk_explanation"],
            "metrics": ext["metrics"]
        })
    except Exception:
        pass

    return report
