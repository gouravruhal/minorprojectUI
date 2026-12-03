"""
Unit tests for Model Selection Modes and Strict Output Separation.
Verifies Acoustic-Only (Default), Context-LLM-Only, and Dual-Model Fusion ('both')
including SUSPICIOUS (money/manipulation) vs ALERT (criminal) escalation.
"""
import os
import sys
import unittest

root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from backend.app.services.risk_engine import ForensicRiskEngine
from fastapi.testclient import TestClient
from backend.app.main import app

class TestModelSelectionAndDualRisk(unittest.TestCase):

    def setUp(self):
        self.engine = ForensicRiskEngine()
        self.client = TestClient(app)

    def test_acoustic_only_default_mode(self):
        res = self.engine.compute_risk(
            spoof_prob=0.85,
            attributions={"spectral_score": 0.8, "phase_score": 0.7, "prosodic_score": 0.8},
            dsp_features={"jitter_ppq": 0.15, "shimmer_apq": 0.9},
            context={"model_mode": "acoustic_only"}
        )
        self.assertEqual(res["analysis_mode"], "acoustic_only")
        self.assertGreaterEqual(res["voice_detection_risk"], 70.0)
        self.assertIsNone(res["context_detection_risk"])
        self.assertEqual(res["risk_score"], res["voice_detection_risk"])

    def test_context_llm_only_mode_isolated(self):
        res = self.engine.compute_risk(
            spoof_prob=0.90,
            attributions={"spectral_score": 0.9, "phase_score": 0.9, "prosodic_score": 0.9},
            dsp_features={"jitter_ppq": 0.15, "shimmer_apq": 0.9},
            context={"model_mode": "context_llm_only"},
            speech_analysis={"enabled": True, "semantic_threat_score": 55.0}
        )
        self.assertEqual(res["analysis_mode"], "context_llm_only")
        self.assertIsNone(res["voice_detection_risk"])
        self.assertEqual(res["context_detection_risk"], 55.0)
        self.assertEqual(res["risk_score"], 55.0)
        self.assertEqual(res["threat_tier"], "WARN")

    def test_both_mode_human_voice_with_criminal_words_alerts(self):
        res = self.engine.compute_risk(
            spoof_prob=0.08,
            attributions={"spectral_score": 0.08, "phase_score": 0.08, "prosodic_score": 0.08},
            dsp_features={"jitter_ppq": 0.95, "shimmer_apq": 2.4, "f0_std": 22.0},
            context={"model_mode": "both"},
            speech_analysis={"enabled": True, "semantic_threat_score": 88.0}
        )
        self.assertEqual(res["analysis_mode"], "dual_fusion")
        self.assertLess(res["voice_detection_risk"], 20.0)
        self.assertGreaterEqual(res["context_detection_risk"], 85.0)
        self.assertGreaterEqual(res["risk_score"], 70.0)
        self.assertEqual(res["threat_tier"], "CRITICAL")

    def test_api_endpoint_strict_mode_switching(self):
        downloads_dir = os.path.join(root_dir, "downloads")
        sample_path = os.path.join(downloads_dir, "human_sample_1.wav")
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                res = self.client.post("/api/v1/analyze-audio", files={"file": ("human_sample_1.wav", f, "audio/wav")})
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["analysis_mode"], "acoustic_only")
            self.assertIsNotNone(data["voice_detection_risk"])
            self.assertIsNone(data["context_detection_risk"])

    def test_health_models_and_real_context_sync(self):
        res_models = self.client.get("/api/health/models")
        self.assertEqual(res_models.status_code, 200)
        m_data = res_models.json()
        self.assertTrue(m_data["voice_model"]["loaded"])
        self.assertTrue(m_data["context_model"]["loaded"])

        res_ctx = self.client.post("/api/context/generate", json={
            "filename": "real_scam_test.wav", "acoustic_risk": 12.0,
            "transcript": "bhai jaldi o t p batao warna digital arrest",
            "keywords": ["otp", "digital arrest"], "semantic_threat_score": 88.0
        })
        self.assertEqual(res_ctx.status_code, 200)
        self.assertEqual(res_ctx.json()["unified_threat_tier"], "CRITICAL")

if __name__ == "__main__":
    unittest.main()
