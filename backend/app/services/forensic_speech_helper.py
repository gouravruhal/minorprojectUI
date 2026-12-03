"""
Forensic Speech & Intent Integration Helper.
Coordinates audio-language LLM transcription, trained ML context scoring,
suspicious phrase scanning, and rolling stream transcript buffers.
"""
from typing import Dict, Any, Optional, List
from AI.inference.audio_language_llm import audio_language_llm

CONTEXT_ENABLED_MODES = {"both", "dual_fusion", "context", "llm", "context_llm_only"}

def is_context_mode_enabled(context: Optional[Dict[str, Any]] = None) -> bool:
    mode = str((context or {}).get("model_mode", (context or {}).get("analysis_mode", "acoustic_only"))).lower()
    return mode in CONTEXT_ENABLED_MODES

def disabled_context_payload() -> Dict[str, Any]:
    return {
        "enabled": False,
        "has_speech": False,
        "transcript": "Context Analysis is off (Voice Analysis default mode). Switch to 'Voice + Context Analysis' to scan spoken words.",
        "ml_context_score": 0.0,
        "semantic_threat_score": 0.0,
        "context_verdict": "OFF",
        "detected_phrases": [],
        "detected_phrases_count": 0,
        "impersonation_claim_detected": False,
        "speaker_attribution": {},
        "llm_reasoning": "Running Deep Learning Voice Analysis model only. Switch to Voice + Context Analysis to inspect words and conversation threats."
    }

def evaluate_speech_intent(
    audio_data: Any,
    sr: int = 16000,
    filename: Optional[str] = None,
    claimed_vip: Optional[str] = None,
    vip_verification: Optional[Dict[str, Any]] = None,
    acoustic_prob: float = 0.0,
    context: Optional[Dict[str, Any]] = None,
    transcript_history: Optional[List[str]] = None,
    override_transcript: Optional[str] = None
) -> Dict[str, Any]:
    """Runs zero-disk audio-language LLM transcription and trained ML context scoring if enabled."""
    if not is_context_mode_enabled(context):
        return disabled_context_payload()

    res = audio_language_llm.analyze(
        audio_input=audio_data,
        sr_rate=sr,
        filename=filename,
        claimed_vip=claimed_vip,
        vip_verification=vip_verification,
        acoustic_prob=acoustic_prob,
        override_transcript=override_transcript
    )

    if transcript_history is not None and res.get("has_speech"):
        new_chunk = res["transcript"]
        if not transcript_history or transcript_history[-1] != new_chunk:
            transcript_history.append(new_chunk)
            if len(transcript_history) > 4:
                transcript_history.pop(0)
        combined_text = " ".join(transcript_history).strip()
        if combined_text and combined_text != new_chunk:
            res = audio_language_llm.analyze_text(
                combined_text, claimed_vip=claimed_vip,
                vip_verification=vip_verification, acoustic_prob=acoustic_prob
            )
            res["latest_chunk_transcript"] = new_chunk
    return res
