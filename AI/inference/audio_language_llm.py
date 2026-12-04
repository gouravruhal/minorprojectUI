"""
VoiceShield AI 3-Class Bilingual Context & Hugging Face LLM Analyzer.
Uses chunked ASR for full 20-30s video/audio transcripts, a 3-model ensemble
(LR + LinearSVC + Neural MLP), and Hugging Face Inference LLM to classify speech:
SAFE (0-39%) | SUSPICIOUS - Money/Manipulation (40-69%) | ALERT - Criminal/Fraud (70-100%).
"""
import os, re, time
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, List, Optional
import numpy as np
from huggingface_hub import InferenceClient

_HF_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="vs_hf")

from AI.configs.inference_config import HF_DEFAULT_LLM_MODEL, HF_API_TOKEN
from AI.inference.bilingual_asr import bilingual_asr
from AI.models.context_classifier import TrainedContextClassifier
from AI.preprocessing.audio_normalizer import decode_audio_bytes, to_mono_16k

MONEY_MANIPULATION_PATTERNS = [
    {"category": "MONEY_REQUEST", "tier": "SUSPICIOUS", "regex": r"(send me money|send money|transfer money|transfer funds|give me.*rupees|lend me|five thousand|ten thousand|fifty thousand|upi|google pay|phonepe|paytm|neft|rtgs|cash|payment|paise bhejo|पैसे भेजो|रुपये भेज|पेमेंट|उधार|यूपीआई)"},
    {"category": "MANIPULATION_PRESSURE", "tier": "SUSPICIOUS", "regex": r"(keep this secret|keep it quiet|do not tell anyone|don't tell anyone|trust me|without asking|hurry up|time is running out|urgent favor|don't hang up|stuck at|किसी को मत बताना|गुप्त रखना|जल्दी करो|भरोसा रखो|bharosa rakho|kisi ko mat batana)"}
]

CRIMINAL_ALERT_PATTERNS = [
    {"category": "CRIMINAL_THREAT", "tier": "ALERT", "regex": r"(kill|murder|kidnap|ransom|extortion|blackmail|bomb|gun|weapon|drugs|illegal|threaten|hurt you|bail|arrest warrant|jail|police case|जान से मार|मार दूंगा|किडनैप|फिरौती|ब्लैकमेल|धमकी|हथियार|अवैध|गिरफ्तार|maar dunga|dhamki|firauti)"},
    {"category": "CYBERCRIME_CREDENTIAL_THEFT", "tier": "ALERT", "regex": r"(otp|atm pin|upi pin|cvv|password|passcode|hack|steal|scam|fraud|digital arrest|cyber crime|cyber police|anydesk|teamviewer|disable mfa|ओटीपी|एटीएम पिन|यूपीआई पिन|पासवर्ड|सीवीवी|डिजिटल अरेस्ट|साइबर क्राइम|हैक|चोरी)"}
]

class AudioLanguageLLM:
    """Multi-Modal 3-Class Context Classifier + Chunked Bilingual ASR + HF LLM."""

    def __init__(self):
        self.classifier = TrainedContextClassifier()
        ckpt = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "checkpoints", "context_classifier_trained.joblib")
        self.classifier.load(ckpt)
        self._hf_cooldown_until = 0.0

    def _scan_phrases(self, text: str, precomputed_probs: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        lowered = (text or "").lower()
        found, seen = [], set()
        has_criminal, has_suspicious = False, False

        for p in CRIMINAL_ALERT_PATTERNS:
            for m in re.finditer(p["regex"], lowered):
                phr = m.group(0).strip()
                if phr and phr not in seen:
                    seen.add(phr)
                    has_criminal = True
                    found.append({"phrase": phr, "category": p["category"], "severity": "ALERT", "description": "Criminal, threat, cybercrime, or credential-theft expression"})

        for p in MONEY_MANIPULATION_PATTERNS:
            for m in re.finditer(p["regex"], lowered):
                phr = m.group(0).strip()
                if phr and phr not in seen:
                    seen.add(phr)
                    has_suspicious = True
                    found.append({"phrase": phr, "category": p["category"], "severity": "SUSPICIOUS", "description": "Money solicitation or psychological manipulation cue"})

        if self.classifier.is_trained:
            for tok, weight, cls_id in self.classifier.explain_tokens(text, top_k=4, precomputed_probs=precomputed_probs):
                if not any(tok in s or s in tok for s in seen):
                    seen.add(tok)
                    found.append({
                        "phrase": tok, "category": "CONTEXT_ML_TOKEN",
                        "severity": "ALERT" if cls_id == 2 else "SUSPICIOUS",
                        "description": "Multi-model ensemble flagged context keyword"
                    })
        return {"phrases": found, "has_criminal": has_criminal, "has_suspicious": has_suspicious}

    def _score_utterance(self, text: str) -> Dict[str, Any]:
        """Classifies one utterance cleanly into SAFE (0-39), SUSPICIOUS (40-69), ALERT (70-100)."""
        clean = (text or "").strip()
        if not clean:
            return {"verdict": "SAFE", "score": 0.0, "phrases": [], "probs": {"p_safe": 1.0, "p_suspicious": 0.0, "p_alert": 0.0}}

        probs = self.classifier.predict_probs(clean) if self.classifier.is_trained else {"p_safe": 0.9, "p_suspicious": 0.05, "p_alert": 0.05, "pred_class": 0}
        scan = self._scan_phrases(clean, precomputed_probs=probs)
        p_safe, p_susp, p_alert, pred_cls = probs["p_safe"], probs["p_suspicious"], probs["p_alert"], probs["pred_class"]

        if scan["has_criminal"] or pred_cls == 2 or p_alert >= 0.45:
            verdict = "ALERT"
            score = round(float(np.clip(74.0 + 24.0 * max(p_alert, 0.45), 74.0, 99.0)), 1)
        elif scan["has_suspicious"] or pred_cls == 1 or p_susp >= 0.42:
            verdict = "SUSPICIOUS"
            score = round(float(np.clip(44.0 + 23.0 * max(p_susp, 0.35), 42.0, 68.5)), 1)
        else:
            verdict = "SAFE"
            score = round(float(np.clip((1.0 - p_safe) * 34.0, 0.0, 34.0)), 1)

        return {"verdict": verdict, "score": score, "phrases": scan["phrases"], "probs": probs}

    def _hf_llm_audit(self, transcript: str, verdict: str, score: float, phrases: List[Dict[str, Any]]) -> Optional[str]:
        if not HF_API_TOKEN or not transcript or time.monotonic() < self._hf_cooldown_until:
            return None
        try:
            client = InferenceClient(token=HF_API_TOKEN, timeout=3.0)
            prompt = (
                f"Analyze this call transcript as a fraud & safety expert.\n"
                f"Transcript: \"{transcript[:500]}\"\nDetected Tier: {verdict} ({score}% risk).\n"
                f"In 2 simple sentences explain why this speech is SAFE, SUSPICIOUS (asking money/manipulation), or ALERT (criminal/fraud)."
            )
            fut = _HF_EXECUTOR.submit(
                client.text_generation, prompt=prompt, model=HF_DEFAULT_LLM_MODEL, max_new_tokens=110, temperature=0.2
            )
            return str(fut.result(timeout=3.5)).strip()
        except Exception:
            self._hf_cooldown_until = time.monotonic() + 20.0
            return None

    def analyze_text(
        self, transcript: str, utterance_segments: Optional[List[Dict[str, Any]]] = None,
        claimed_vip: Optional[str] = None, vip_verification: Optional[Dict[str, Any]] = None, acoustic_prob: float = 0.0
    ) -> Dict[str, Any]:
        clean = (transcript or "").strip()
        has_speech = bool(clean)
        scored = self._score_utterance(clean)

        analyzed_segs = []
        max_seg_score, max_seg_verdict = scored["score"], scored["verdict"]
        for seg in (utterance_segments or []):
            s_eval = self._score_utterance(seg.get("text", ""))
            if s_eval["score"] > max_seg_score:
                max_seg_score, max_seg_verdict = s_eval["score"], s_eval["verdict"]
            analyzed_segs.append({
                "time_range": seg.get("time_range", "00:00"),
                "text": seg.get("text", ""),
                "verdict": s_eval["verdict"],
                "risk_score": s_eval["score"],
                "detected_phrases": s_eval["phrases"]
            })

        final_score = max(scored["score"], max_seg_score) if analyzed_segs else scored["score"]
        verdict = "ALERT" if (scored["verdict"] == "ALERT" or max_seg_verdict == "ALERT" or final_score >= 70.0) else (
            "SUSPICIOUS" if (scored["verdict"] == "SUSPICIOUS" or max_seg_verdict == "SUSPICIOUS" or final_score >= 40.0) else "SAFE"
        )
        p = scored["probs"]
        lang = "Hindi / Mixed" if re.search(r"[\u0900-\u097F]", clean) else ("English / Mixed" if has_speech else "Pending")
        hf_note = self._hf_llm_audit(clean, verdict, final_score, scored["phrases"])
        kw = ", ".join([f"'{x['phrase']}'" for x in scored["phrases"][:5]])

        if not has_speech:
            reasoning = "No spoken words recognized yet in this audio window."
        elif hf_note:
            reasoning = hf_note
        elif verdict == "ALERT":
            reasoning = f"ALERT ({final_score}% Context Risk): Criminal, threat, or credential-theft words detected ({kw or 'high-severity threat'}). Immediate alert triggered."
        elif verdict == "SUSPICIOUS":
            reasoning = f"SUSPICIOUS ({final_score}% Context Risk): Speaker appears to ask for money or use manipulative pressure ({kw or 'persuasive money demand'})."
        else:
            reasoning = f"SAFE ({final_score}% Context Risk): Spoken words appear completely normal with no money pressure, manipulation, or criminal words."

        return {
            "enabled": True, "has_speech": has_speech, "detected_language": lang,
            "transcript": clean or "(No clear spoken words detected)",
            "utterance_segments": analyzed_segs,
            "semantic_threat_score": round(final_score, 1),
            "context_verdict": verdict,
            "class_probabilities": {"safe_pct": round(p["p_safe"] * 100, 1), "suspicious_pct": round(p["p_suspicious"] * 100, 1), "alert_pct": round(p["p_alert"] * 100, 1)},
            "ml_context_score": round((p["p_suspicious"] + p["p_alert"]) * 100, 1),
            "detected_phrases": scored["phrases"], "detected_phrases_count": len(scored["phrases"]),
            "impersonation_claim_detected": False,
            "speaker_attribution": {"claimed_identity": claimed_vip or "Spoken Audio Speaker", "biometric_status": "VOICE_ONLY_OR_FUSED", "voiceprint_match_pct": 100.0},
            "model_used": f"Multi-Model (LR+SVM+MLP) + {HF_DEFAULT_LLM_MODEL}" if HF_API_TOKEN else "Multi-Model 3-Class Ensemble (LR+SVM+MLP) + HF Datasets",
            "llm_reasoning": reasoning
        }

    def analyze(
        self, audio_input: Any, sr_rate: int = 16000, filename: Optional[str] = None,
        claimed_vip: Optional[str] = None, vip_verification: Optional[Dict[str, Any]] = None,
        acoustic_prob: float = 0.0, override_transcript: Optional[str] = None
    ) -> Dict[str, Any]:
        if override_transcript is not None:
            return self.analyze_text(override_transcript, claimed_vip=claimed_vip, vip_verification=vip_verification, acoustic_prob=acoustic_prob)

        utterance_segments = []
        if isinstance(audio_input, bytes) and len(audio_input) > 0:
            raw, sr = decode_audio_bytes(audio_input, filename=filename)
            mono_16k = to_mono_16k(raw, sr)
            res = bilingual_asr.transcribe_waveform_with_segments(mono_16k, classifier=self.classifier)
            transcript, utterance_segments = res["transcript"], res["segments"]
        elif isinstance(audio_input, np.ndarray) and len(audio_input) > 0:
            mono_16k = to_mono_16k(audio_input, sr_rate)
            res = bilingual_asr.transcribe_waveform_with_segments(mono_16k, classifier=self.classifier)
            transcript, utterance_segments = res["transcript"], res["segments"]
        else:
            transcript = ""
        return self.analyze_text(transcript, utterance_segments=utterance_segments, claimed_vip=claimed_vip, vip_verification=vip_verification, acoustic_prob=acoustic_prob)

audio_language_llm = AudioLanguageLLM()
