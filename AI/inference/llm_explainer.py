"""
Hugging Face & Production Forensic LLM Risk Assessment Explainer.
Generates structured acoustic forensic reports and 5-second timeline logs.
"""
import os
from typing import Dict, Any
from huggingface_hub import InferenceClient
from AI.configs.inference_config import HF_DEFAULT_LLM_MODEL, HF_API_TOKEN
from AI.models.forensic_llm import ForensicLLMReasoner

# Load trained production forensic LLM reasoner
_base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_weights_path = os.path.join(_base_dir, "models", "forensic_llm_weights.joblib")
_reasoner = ForensicLLMReasoner()
if os.path.exists(_weights_path):
    try:
        _reasoner.load(_weights_path)
    except Exception:
        pass

def generate_risk_explanation(analysis_result: Dict[str, Any]) -> Dict[str, Any]:
    """Produces forensic risk summary and 5-second interval logs via LLM or production reasoner."""
    prob = float(analysis_result.get("synthetic_probability", 50.0))
    label = analysis_result.get("label", "Inconclusive")
    metrics = analysis_result.get("metrics", {})
    duration = metrics.get("duration_seconds", 0.0)
    jitter = metrics.get("jitter_ppq", 0.74)
    shimmer = metrics.get("shimmer_apq", 2.15)
    hnr = metrics.get("hnr_db", 18.0)
    vocoder = metrics.get("vocoder_signature", "None")

    # 1. Attempt Hugging Face remote LLM if token configured
    if HF_API_TOKEN:
        prompt = (
            f"You are a Senior Audio Forensic Scientist and Cybercrime Investigator.\n"
            f"Analyze this 10-30 second audio telemetry report:\n"
            f"- Duration: {duration}s | Classification: {label} | AI Probability: {prob}%\n"
            f"- Jitter: {jitter}% (Norm: 0.5-2.0%) | Shimmer: {shimmer}% (Norm: 1.5-4.5%)\n"
            f"- HNR: {hnr} dB | Vocoder Trace: {vocoder}\n"
            f"Provide a concise forensic risk summary and actionable security recommendation."
        )
        try:
            client = InferenceClient(token=HF_API_TOKEN, timeout=4.0)
            response = client.text_generation(
                prompt=prompt, model=HF_DEFAULT_LLM_MODEL, max_new_tokens=220, temperature=0.2
            )
            base_report = _reasoner.generate_report(analysis_result)
            base_report["source"] = "huggingface_llm"
            base_report["model"] = HF_DEFAULT_LLM_MODEL
            base_report["summary"] = response.strip()
            return base_report
        except Exception:
            pass

    # 2. Production Local Forensic LLM Reasoner (Sub-5ms, Zero API dependency)
    report = _reasoner.generate_report(analysis_result)
    speech = analysis_result.get("speech_text_analysis") or {}
    if speech.get("enabled") and speech.get("has_speech"):
        ctx_score = float(speech.get("semantic_threat_score", 0.0))
        kw = ", ".join([f"'{p.get('phrase')}'" for p in speech.get("detected_phrases", [])[:4]])
        ctx_note = (
            f"\n• **Context & Spoken Words ({speech.get('detected_language', 'EN/HI')}):** "
            f"Recognized \"{speech.get('transcript', '')[:90]}\" — Context Risk: {ctx_score}% "
            f"({f'Flagged: {kw}' if kw else 'No fraud keywords'})."
        )
        report["summary"] = f"{report.get('summary', '')}{ctx_note}"
        if ctx_score >= 70.0:
            report["threat_tier"] = "CRITICAL"
            report["recommendation"] = "HIGH_RISK_INTERVENE: Freeze transaction & trigger MFA due to suspicious spoken fraud context."
    report["model"] = "VoiceShield-DualFusion-v2"
    return report
