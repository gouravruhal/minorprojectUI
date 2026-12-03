"""
VoiceShield AI Audio-Language & Trained Context Analysis Engine.
Performs in-memory Speech-to-Text (ASR), trained TF-IDF + LogisticRegression
context classification, suspicious phrase extraction, and plain-English reasoning.
"""
import io
import os
import re
from typing import Dict, Any, List, Optional
import numpy as np
import soundfile as sf
import speech_recognition as sr

from AI.models.context_classifier import TrainedContextClassifier

FRAUD_PHRASE_PATTERNS = [
    {"category": "FINANCIAL_COERCION", "severity": "CRITICAL", "weight": 35.0,
     "regex": r"\b(wire transfer|transfer funds|send money|rtgs|neft|upi|new account|beneficiary|urgent payment|emergency fund|paise bhejo)\b",
     "description": "Request for immediate money transfer or beneficiary diversion"},
    {"category": "URGENCY_MANIPULATION", "severity": "HIGH", "weight": 25.0,
     "regex": r"\b(immediately|right now|urgent|hurry|do not wait|asap|critical deadline|keep this quiet|turant|jaldi|block ho jayega)\b",
     "description": "High-pressure urgency to bypass normal verification"},
    {"category": "CREDENTIAL_HARVESTING", "severity": "CRITICAL", "weight": 40.0,
     "regex": r"\b(otp|passcode|password|pin|cvv|security code|verification code|bypass|disable mfa|override|verify my voice|otp batao)\b",
     "description": "Attempted extraction of OTP, PIN, password, or MFA bypass"},
    {"category": "IMPERSONATION_CLAIM", "severity": "HIGH", "weight": 25.0,
     "regex": r"\b(this is (rajesh|anita|vikram|the ceo|the cfo|police|cyber crime)|calling on behalf of|executive order|authorized by ceo|digital arrest)\b",
     "description": "Claiming authority (CEO/CFO/Police) to compel compliance"}
]

class AudioLanguageLLM:
    """Multi-Modal Speech-to-Text & Trained Context Threat Reasoner."""

    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = 220
        self.recognizer.dynamic_energy_threshold = True
        self.classifier = TrainedContextClassifier()
        ckpt = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "checkpoints", "context_classifier_trained.joblib"
        )
        self.classifier.load(ckpt)

    def _normalize_wav_bytes(self, wav_bytes: bytes) -> bytes:
        """Gently gain-normalizes quiet audio in-memory to improve ASR clarity."""
        try:
            data, sr_rate = sf.read(io.BytesIO(wav_bytes), dtype="float32")
            if data.ndim > 1:
                data = np.mean(data, axis=1)
            peak = float(np.max(np.abs(data))) if len(data) else 0.0
            if 0.01 < peak < 0.70:
                data = np.clip(data * (0.80 / peak), -1.0, 1.0)
            out = io.BytesIO()
            sf.write(out, data, sr_rate, format="WAV", subtype="PCM_16")
            return out.getvalue()
        except Exception:
            return wav_bytes

    def transcribe_audio_bytes(self, wav_bytes: bytes) -> str:
        """In-memory zero-disk speech recognition from raw WAV bytes."""
        try:
            norm_bytes = self._normalize_wav_bytes(wav_bytes)
            with sr.AudioFile(io.BytesIO(norm_bytes)) as source:
                audio = self.recognizer.record(source)
            return self.recognizer.recognize_google(audio, language="en-IN").strip()
        except Exception:
            return ""

    def transcribe_waveform(self, waveform: np.ndarray, sr_rate: int = 16000) -> str:
        """Transcribes numpy float32 audio waveform in-memory."""
        try:
            buf = io.BytesIO()
            sf.write(buf, waveform, sr_rate, format="WAV", subtype="PCM_16")
            return self.transcribe_audio_bytes(buf.getvalue())
        except Exception:
            return ""

    def extract_suspicious_phrases(self, text: str) -> List[Dict[str, Any]]:
        """Extracts regex fraud phrases + top contributing tokens from trained ML model."""
        if not text:
            return []
        found: List[Dict[str, Any]] = []
        seen_phrases = set()
        lowered = text.lower()
        for p in FRAUD_PHRASE_PATTERNS:
            for m in re.finditer(p["regex"], lowered):
                phrase = m.group(0)
                if phrase not in seen_phrases:
                    seen_phrases.add(phrase)
                    found.append({
                        "phrase": phrase, "category": p["category"], "severity": p["severity"],
                        "weight": p["weight"], "description": p["description"]
                    })

        if self.classifier.is_trained and self.classifier.predict_proba(text) >= 0.40:
            for tok, weight in self.classifier.explain_tokens(text, top_k=4):
                if not any(tok in s or s in tok for s in seen_phrases):
                    seen_phrases.add(tok)
                    found.append({
                        "phrase": tok, "category": "CONTEXT_ML_SIGNAL",
                        "severity": "HIGH" if weight >= 0.35 else "MEDIUM",
                        "weight": round(min(30.0, weight * 45.0), 1),
                        "description": "Trained Context Classifier flagged suspicious intent keyword"
                    })
        return found

    def analyze_text(
        self, transcript: str, claimed_vip: Optional[str] = None,
        vip_verification: Optional[Dict[str, Any]] = None, acoustic_prob: float = 0.0
    ) -> Dict[str, Any]:
        """Evaluates recognized text using trained Context Model + phrase audit."""
        clean_text = (transcript or "").strip()
        has_speech = bool(clean_text)
        flagged = self.extract_suspicious_phrases(clean_text) if has_speech else []

        ml_prob = (self.classifier.predict_proba(clean_text) * 100.0) if (has_speech and self.classifier.is_trained) else 0.0
        phrase_score = float(np.clip(sum(item["weight"] for item in flagged), 0.0, 100.0))

        if not has_speech:
            semantic_score = 0.0
        elif flagged or ml_prob >= 55.0:
            semantic_score = max(ml_prob, phrase_score)
        else:
            semantic_score = 0.70 * ml_prob + 0.30 * phrase_score
        semantic_score = float(np.clip(semantic_score, 0.0, 100.0))

        vip_ver = vip_verification or {}
        match_pct = float(vip_ver.get("voiceprint_match_pct", 100.0 if not claimed_vip else 0.0))
        is_imp = bool(vip_ver.get("impersonation_detected", False))
        has_id_claim = any(p["category"] == "IMPERSONATION_CLAIM" for p in flagged)
        impersonation_mismatch = bool(has_id_claim and (match_pct < 70.0 or is_imp))
        if impersonation_mismatch:
            semantic_score = max(semantic_score, 85.0)

        verdict = "CRITICAL" if semantic_score >= 70.0 else ("SUSPICIOUS" if semantic_score >= 40.0 else "SAFE")
        spk_status = "VERIFIED_BIOMETRIC_MATCH" if match_pct >= 82.0 else ("CRITICAL_BIOMETRIC_MISMATCH" if (match_pct < 70.0 and claimed_vip) else "UNVERIFIED_VOICE")
        reasoning = self._build_reasoning(clean_text, flagged, semantic_score, verdict, impersonation_mismatch, acoustic_prob)

        return {
            "enabled": True,
            "transcript": clean_text or "(No clear spoken words recognized in this audio window)",
            "has_speech": has_speech,
            "ml_context_score": round(ml_prob, 1),
            "semantic_threat_score": round(semantic_score, 1),
            "context_verdict": verdict,
            "detected_phrases": flagged,
            "detected_phrases_count": len(flagged),
            "impersonation_claim_detected": impersonation_mismatch,
            "speaker_attribution": {
                "claimed_identity": claimed_vip or "Detected Live Speaker",
                "biometric_status": spk_status,
                "voiceprint_match_pct": round(match_pct, 1),
                "impersonation_mismatch": impersonation_mismatch
            },
            "llm_reasoning": reasoning
        }

    def analyze(
        self, audio_input: Any, sr_rate: int = 16000, claimed_vip: Optional[str] = None,
        vip_verification: Optional[Dict[str, Any]] = None, acoustic_prob: float = 0.0,
        override_transcript: Optional[str] = None
    ) -> Dict[str, Any]:
        """Transcribes audio in-memory (unless transcript provided) and scores context risk."""
        if override_transcript is not None:
            transcript = override_transcript
        elif isinstance(audio_input, bytes):
            transcript = self.transcribe_audio_bytes(audio_input)
        elif isinstance(audio_input, np.ndarray):
            transcript = self.transcribe_waveform(audio_input, sr_rate)
        else:
            transcript = ""
        return self.analyze_text(transcript, claimed_vip=claimed_vip, vip_verification=vip_verification, acoustic_prob=acoustic_prob)

    def _build_reasoning(
        self, transcript: str, phrases: List[Dict[str, Any]], score: float,
        verdict: str, imp_mismatch: bool, acoustic_prob: float
    ) -> str:
        if not transcript:
            return "No spoken words recognized yet. Keep speaking clearly or ensure speech is audible."
        kw = ", ".join([f"'{p['phrase']}'" for p in phrases[:4]])
        if verdict == "CRITICAL" or imp_mismatch:
            return f"ALERT ({round(score, 1)}% Context Risk): High-risk suspicious words detected ({kw or 'coercive phrasing'}). Immediate caution recommended."
        if verdict == "SUSPICIOUS":
            return f"CAUTION ({round(score, 1)}% Context Risk): Potentially suspicious phrasing found ({kw}). Verify caller before taking action."
        return f"SAFE ({round(score, 1)}% Context Risk): Spoken words appear normal ('{transcript[:70]}') with no fraud or urgency pressure detected."

audio_language_llm = AudioLanguageLLM()
