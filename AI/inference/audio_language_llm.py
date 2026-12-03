"""
VoiceShield AI Bilingual Audio-Language & Trained Context Analysis Engine.
Performs in-memory bilingual Speech-to-Text (English, Hindi & Hinglish),
trained Ensemble NLP classification, suspicious phrase scanning, and plain reasoning.
"""
import io, os, re
from typing import Dict, Any, List, Optional
import numpy as np
import soundfile as sf
import speech_recognition as sr
from AI.models.context_classifier import TrainedContextClassifier

FRAUD_PHRASE_PATTERNS = [
    {"category": "FINANCIAL_COERCION", "severity": "CRITICAL", "weight": 35.0,
     "regex": r"(wire transfer|transfer funds|send money|rtgs|neft|upi|new account|beneficiary|urgent payment|emergency fund|paise bhejo|पैसे भेजो|ट्रांसफर|फंड ट्रांसफर|खाते में पैसे|पेमेंट)",
     "description": "Demand for immediate money transfer or beneficiary switch"},
    {"category": "URGENCY_MANIPULATION", "severity": "HIGH", "weight": 25.0,
     "regex": r"(immediately|right now|urgent|hurry|do not wait|asap|critical deadline|keep this quiet|turant|jaldi|block ho jayega|तुरंत|जल्दी|बंद हो जाएगा|फ्रीज|किसी को मत बताना|गुप्त)",
     "description": "Urgency or secrecy pressure preventing secondary verification"},
    {"category": "CREDENTIAL_HARVESTING", "severity": "CRITICAL", "weight": 40.0,
     "regex": r"(otp|passcode|password|atm pin|upi pin|cvv|security code|verification code|anydesk|teamviewer|disable mfa|otp batao|ओटीपी|एटीएम पिन|यूपीआई पिन|पासवर्ड|सीवीवी|वेरिफिकेशन कोड|एनीडेस्क|केवाईसी)",
     "description": "Attempted theft of OTP, PIN, password, CVV, KYC, or remote access"},
    {"category": "IMPERSONATION_CLAIM", "severity": "HIGH", "weight": 25.0,
     "regex": r"(this is (rajesh|anita|vikram|the ceo|the cfo|police|cyber crime)|calling on behalf of|digital arrest|मैं.*सीईओ|सीएफओ|पुलिस|साइबर क्राइम|डिजिटल अरेस्ट|कस्टम विभाग)",
     "description": "Claiming executive, police, or bank authority to compel action"}
]

class AudioLanguageLLM:
    """Multi-Modal Bilingual Speech-to-Text & Trained Context Threat Reasoner."""

    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = 200
        self.recognizer.dynamic_energy_threshold = True
        self.classifier = TrainedContextClassifier()
        ckpt = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "checkpoints", "context_classifier_trained.joblib")
        self.classifier.load(ckpt)

    def _normalize_wav_bytes(self, wav_bytes: bytes) -> bytes:
        try:
            data, sr_rate = sf.read(io.BytesIO(wav_bytes), dtype="float32")
            if data.ndim > 1:
                data = np.mean(data, axis=1)
            peak = float(np.max(np.abs(data))) if len(data) else 0.0
            if 0.008 < peak < 0.72:
                data = np.clip(data * (0.82 / peak), -1.0, 1.0)
            out = io.BytesIO()
            sf.write(out, data, sr_rate, format="WAV", subtype="PCM_16")
            return out.getvalue()
        except Exception:
            return wav_bytes

    def transcribe_audio_bytes(self, wav_bytes: bytes) -> str:
        """Zero-disk bilingual ASR: tries en-IN (English+Hinglish) and hi-IN (Hindi Devanagari)."""
        norm_bytes = self._normalize_wav_bytes(wav_bytes)
        en_text, hi_text = "", ""
        try:
            with sr.AudioFile(io.BytesIO(norm_bytes)) as src:
                audio = self.recognizer.record(src)
            try:
                en_text = self.recognizer.recognize_google(audio, language="en-IN").strip()
            except Exception:
                en_text = ""

            # Also run hi-IN when en-IN failed OR returned very few/uncertain tokens
            if not en_text or len(en_text.split()) < 4:
                try:
                    hi_text = self.recognizer.recognize_google(audio, language="hi-IN").strip()
                except Exception:
                    hi_text = ""
        except Exception:
            return ""

        if en_text and hi_text:
            en_prob = self.classifier.predict_proba(en_text) if self.classifier.is_trained else 0.0
            hi_prob = self.classifier.predict_proba(hi_text) if self.classifier.is_trained else 0.0
            # Keep whichever captures higher semantic clarity or fuse code-mixed cues
            if hi_prob > en_prob + 0.15 or len(hi_text.split()) > len(en_text.split()) + 1:
                return hi_text
            return en_text
        return en_text or hi_text

    def transcribe_waveform(self, waveform: np.ndarray, sr_rate: int = 16000) -> str:
        try:
            buf = io.BytesIO()
            sf.write(buf, waveform, sr_rate, format="WAV", subtype="PCM_16")
            return self.transcribe_audio_bytes(buf.getvalue())
        except Exception:
            return ""

    def extract_suspicious_phrases(self, text: str) -> List[Dict[str, Any]]:
        """Extracts English, Hindi Devanagari, and Hinglish fraud phrases + ML n-gram tokens."""
        if not text:
            return []
        found, seen = [], set()
        lowered = text.lower()
        for p in FRAUD_PHRASE_PATTERNS:
            for m in re.finditer(p["regex"], lowered):
                phrase = m.group(0).strip()
                if phrase and phrase not in seen:
                    seen.add(phrase)
                    found.append({
                        "phrase": phrase, "category": p["category"], "severity": p["severity"],
                        "weight": p["weight"], "description": p["description"]
                    })

        if self.classifier.is_trained and self.classifier.predict_proba(text) >= 0.40:
            for tok, weight in self.classifier.explain_tokens(text, top_k=4):
                if not any(tok in s or s in tok for s in seen):
                    seen.add(tok)
                    found.append({
                        "phrase": tok, "category": "CONTEXT_ML_SIGNAL",
                        "severity": "HIGH" if weight >= 0.35 else "MEDIUM",
                        "weight": round(min(32.0, weight * 45.0), 1),
                        "description": "Trained Bilingual Context Model flagged suspicious word/phrase"
                    })
        return found

    def analyze_text(
        self, transcript: str, claimed_vip: Optional[str] = None,
        vip_verification: Optional[Dict[str, Any]] = None, acoustic_prob: float = 0.0
    ) -> Dict[str, Any]:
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
            semantic_score = 0.75 * ml_prob + 0.25 * phrase_score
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
        detected_lang = "Hindi / Mixed" if re.search(r"[\u0900-\u097F]", clean_text) else ("English / Mixed" if has_speech else "Pending")
        reasoning = self._build_reasoning(clean_text, flagged, semantic_score, verdict, impersonation_mismatch)

        return {
            "enabled": True, "transcript": clean_text or "(No clear spoken words recognized in this audio window)",
            "has_speech": has_speech, "detected_language": detected_lang,
            "ml_context_score": round(ml_prob, 1), "semantic_threat_score": round(semantic_score, 1),
            "context_verdict": verdict, "detected_phrases": flagged, "detected_phrases_count": len(flagged),
            "impersonation_claim_detected": impersonation_mismatch,
            "speaker_attribution": {
                "claimed_identity": claimed_vip or "Detected Live Speaker", "biometric_status": spk_status,
                "voiceprint_match_pct": round(match_pct, 1), "impersonation_mismatch": impersonation_mismatch
            },
            "llm_reasoning": reasoning
        }

    def analyze(
        self, audio_input: Any, sr_rate: int = 16000, claimed_vip: Optional[str] = None,
        vip_verification: Optional[Dict[str, Any]] = None, acoustic_prob: float = 0.0,
        override_transcript: Optional[str] = None
    ) -> Dict[str, Any]:
        if override_transcript is not None:
            transcript = override_transcript
        elif isinstance(audio_input, bytes):
            transcript = self.transcribe_audio_bytes(audio_input)
        elif isinstance(audio_input, np.ndarray):
            transcript = self.transcribe_waveform(audio_input, sr_rate)
        else:
            transcript = ""
        return self.analyze_text(transcript, claimed_vip=claimed_vip, vip_verification=vip_verification, acoustic_prob=acoustic_prob)

    def _build_reasoning(self, transcript: str, phrases: List[Dict[str, Any]], score: float, verdict: str, imp_mismatch: bool) -> str:
        if not transcript:
            return "No spoken words recognized yet. Speak clearly into the microphone or upload speech audio."
        kw = ", ".join([f"'{p['phrase']}'" for p in phrases[:4]])
        if verdict == "CRITICAL" or imp_mismatch:
            return f"ALERT ({round(score, 1)}% Context Risk): High-risk suspicious words detected ({kw or 'fraud/coercion phrasing'}). Immediate caution recommended."
        if verdict == "SUSPICIOUS":
            return f"CAUTION ({round(score, 1)}% Context Risk): Potentially suspicious phrasing found ({kw}). Verify caller before proceeding."
        return f"SAFE ({round(score, 1)}% Context Risk): Spoken words appear safe ('{transcript[:70]}') with no fraud or urgency pressure."

audio_language_llm = AudioLanguageLLM()
