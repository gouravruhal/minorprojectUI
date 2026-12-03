"""
Unit tests for 3-Class Multi-Model Context Classifier, Bilingual EN/HI/Hinglish Detection,
Money/Manipulation (SUSPICIOUS) vs Criminal/Fraud (ALERT) discrimination, and Video/Long-Audio chunked ASR.
"""
import os
import sys
import unittest
import numpy as np

root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from AI.inference.audio_language_llm import audio_language_llm
from AI.inference.bilingual_asr import bilingual_asr
from backend.app.services.forensic_stream_service import forensic_stream_service

DOWNLOADS_DIR = os.path.join(root_dir, "downloads")

class TestAudioLanguageLLM(unittest.TestCase):

    def test_3class_safe_vs_suspicious_vs_alert(self):
        self.assertTrue(audio_language_llm.classifier.is_trained)

        # Class 0: Normal safe human self-introduction & chat
        safe = audio_language_llm.analyze_text("hello my name is Gaurav and this is human voice")
        self.assertEqual(safe["context_verdict"], "SAFE")
        self.assertLess(safe["semantic_threat_score"], 40.0)

        # Class 1: Asking money / manipulative pressure -> SUSPICIOUS (40-69%)
        suspicious = audio_language_llm.analyze_text(
            "Please send me five thousand rupees right now and keep this secret do not tell anyone"
        )
        self.assertEqual(suspicious["context_verdict"], "SUSPICIOUS")
        self.assertGreaterEqual(suspicious["semantic_threat_score"], 40.0)
        self.assertLess(suspicious["semantic_threat_score"], 70.0)

        # Class 2: Criminal words / OTP theft / threats -> ALERT (>= 70%)
        alert = audio_language_llm.analyze_text(
            "Give me your OTP and ATM pin right now or I will blackmail and kidnap you"
        )
        self.assertEqual(alert["context_verdict"], "ALERT")
        self.assertGreaterEqual(alert["semantic_threat_score"], 70.0)

    def test_hindi_devanagari_and_hinglish_3class(self):
        hi_safe = audio_language_llm.analyze_text("नमस्ते मेरा नाम गौरव है कल सुबह ऑफिस में मीटिंग है")
        self.assertEqual(hi_safe["context_verdict"], "SAFE")

        hi_money = audio_language_llm.analyze_text("भाई अभी मुझे पांच हजार रुपये भेज दो किसी को मत बताना")
        self.assertEqual(hi_money["context_verdict"], "SUSPICIOUS")

        hi_crime = audio_language_llm.analyze_text("अगर फिरौती नहीं दी तो मैं तुझे जान से मार दूंगा और किडनैप करूंगा")
        self.assertEqual(hi_crime["context_verdict"], "ALERT")

        mix_otp = audio_language_llm.analyze_text("bhai jaldi anydesk download karo aur otp batao warna digital arrest")
        self.assertEqual(mix_otp["context_verdict"], "ALERT")

    def test_long_audio_chunking_structure(self):
        sr = 16000
        silent_25s = np.zeros(25 * sr, dtype=np.float32)
        res = bilingual_asr.transcribe_waveform_with_segments(silent_25s)
        self.assertIn("transcript", res)
        self.assertIn("segments", res)

    def test_strict_mode_isolation_in_service(self):
        sample_path = os.path.join(DOWNLOADS_DIR, "human_indian_english_rajesh.wav")
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                data = f.read()

            # 1. Voice Analysis Only (Default) -> context_detection_risk is None
            rep_v = forensic_stream_service.analyze_full_call(data, filename="human_indian_english_rajesh.wav")
            self.assertEqual(rep_v["analysis_mode"], "acoustic_only")
            self.assertIsNotNone(rep_v["voice_detection_risk"])
            self.assertIsNone(rep_v["context_detection_risk"])
            self.assertFalse(rep_v["speech_text_analysis"]["enabled"])

            # 2. Context Analysis Only -> voice_detection_risk is None & no acoustic segments
            rep_c = forensic_stream_service.analyze_full_call(
                data, filename="human_indian_english_rajesh.wav", context={"model_mode": "context_llm_only"}
            )
            self.assertEqual(rep_c["analysis_mode"], "context_llm_only")
            self.assertIsNone(rep_c["voice_detection_risk"])
            self.assertIsNotNone(rep_c["context_detection_risk"])
            self.assertEqual(rep_c["segments_count"], 0)

            # 3. Both Models -> both Voice and Context populated
            rep_b = forensic_stream_service.analyze_full_call(
                data, filename="human_indian_english_rajesh.wav", context={"model_mode": "both"}
            )
            self.assertEqual(rep_b["analysis_mode"], "both")
            self.assertIsNotNone(rep_b["voice_detection_risk"])
            self.assertIsNotNone(rep_b["context_detection_risk"])
            self.assertTrue(rep_b["speech_text_analysis"]["enabled"])

if __name__ == "__main__":
    unittest.main()
