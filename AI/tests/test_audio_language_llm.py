"""
Unit tests for Trained Context Classifier, Audio-Language LLM, and Speech Intent.
Verifies checkpoint training/loading, generalized ML classification on unseen text,
suspicious phrase extraction, and default vs context-enabled forensic pipelines.
"""
import os
import sys
import unittest

root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from AI.inference.audio_language_llm import audio_language_llm
from backend.app.services.forensic_stream_service import forensic_stream_service

DOWNLOADS_DIR = os.path.join(root_dir, "downloads")

class TestAudioLanguageLLM(unittest.TestCase):

    def test_trained_context_classifier_loaded_and_discriminates(self):
        self.assertTrue(audio_language_llm.classifier.is_trained)
        scam = audio_language_llm.analyze_text(
            "Hello share your six digit verification code and wire funds right now or your account closes"
        )
        self.assertGreaterEqual(scam["ml_context_score"], 70.0)
        self.assertGreaterEqual(scam["semantic_threat_score"], 70.0)
        self.assertEqual(scam["context_verdict"], "CRITICAL")

        benign = audio_language_llm.analyze_text(
            "Good morning everyone let us meet tomorrow afternoon to discuss the project design slides"
        )
        self.assertLess(benign["ml_context_score"], 35.0)
        self.assertLess(benign["semantic_threat_score"], 40.0)
        self.assertEqual(benign["context_verdict"], "SAFE")

    def test_hindi_devanagari_and_hinglish_mixed_detection(self):
        hindi_scam = audio_language_llm.analyze_text(
            "आपका बैंक खाता अभी बंद हो जाएगा तुरंत अपना ओटीपी और एटीएम पिन बताइए"
        )
        self.assertGreaterEqual(hindi_scam["ml_context_score"], 70.0)
        self.assertGreaterEqual(hindi_scam["semantic_threat_score"], 70.0)
        self.assertEqual(hindi_scam["context_verdict"], "CRITICAL")

        hinglish_scam = audio_language_llm.analyze_text(
            "bhai jaldi se anydesk download karo aur apna upi pin enter karo warna account block ho jayega"
        )
        self.assertGreaterEqual(hinglish_scam["ml_context_score"], 70.0)
        self.assertGreaterEqual(hinglish_scam["semantic_threat_score"], 70.0)
        self.assertEqual(hinglish_scam["context_verdict"], "CRITICAL")

        hindi_safe = audio_language_llm.analyze_text(
            "नमस्ते कल सुबह दस बजे ऑफिस में मीटिंग है कृपया समय पर आएं"
        )
        self.assertLess(hindi_safe["ml_context_score"], 35.0)
        self.assertLess(hindi_safe["semantic_threat_score"], 40.0)
        self.assertEqual(hindi_safe["context_verdict"], "SAFE")

        hinglish_safe = audio_language_llm.analyze_text(
            "hello bhai kal office mein milte hain aur presentation discuss karenge"
        )
        self.assertLess(hinglish_safe["ml_context_score"], 35.0)
        self.assertLess(hinglish_safe["semantic_threat_score"], 40.0)
        self.assertEqual(hinglish_safe["context_verdict"], "SAFE")

    def test_suspicious_phrase_extraction(self):
        text = "Hello, this is Rajesh. Please execute an urgent wire transfer of funds immediately. Send the OTP verification code."
        phrases = audio_language_llm.extract_suspicious_phrases(text)
        categories = [p["category"] for p in phrases]
        self.assertIn("FINANCIAL_COERCION", categories)
        self.assertIn("URGENCY_MANIPULATION", categories)
        self.assertIn("CREDENTIAL_HARVESTING", categories)
        self.assertIn("IMPERSONATION_CLAIM", categories)

    def test_default_voice_only_vs_context_enabled_pipeline(self):
        sample_path = os.path.join(DOWNLOADS_DIR, "human_indian_english_rajesh.wav")
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                data = f.read()

            # Default mode: Voice Analysis Only
            rep_default = forensic_stream_service.analyze_full_call(
                data, filename="human_indian_english_rajesh.wav"
            )
            self.assertEqual(rep_default["analysis_mode"], "acoustic_only")
            self.assertFalse(rep_default["speech_text_analysis"]["enabled"])
            self.assertEqual(rep_default["context_detection_risk"], 0.0)

            # Combined mode: Voice + Context Analysis
            rep_both = forensic_stream_service.analyze_full_call(
                data, filename="human_indian_english_rajesh.wav",
                context={"model_mode": "both"}
            )
            self.assertEqual(rep_both["analysis_mode"], "both")
            self.assertTrue(rep_both["speech_text_analysis"]["enabled"])

if __name__ == "__main__":
    unittest.main()
