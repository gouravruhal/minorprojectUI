"""
Unit tests for Model Selection Modes and Dual Risk Output Separation.
Verifies Acoustic-Only (Default), Context-LLM-Only, and Dual-Model Fusion ('both')
including critical alerts when a real human voice speaks suspicious fraud words.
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
        self.assertEqual(res["context_detection_risk"], 0.0)
        self.assertEqual(res["risk_score"], res["voice_detection_risk"])

    def test_context_llm_only_mode(self):
        res = self.engine.compute_risk(
            spoof_prob=0.10,
            attributions={"spectral_score": 0.1, "phase_score": 0.1, "prosodic_score": 0.1},
            dsp_features={"jitter_ppq": 0.95, "shimmer_apq": 2.5},
            context={"model_mode": "context_llm_only"},
            speech_analysis={"enabled": True, "semantic_threat_score": 85.0}
        )
        self.assertEqual(res["analysis_mode"], "context_llm_only")
        self.assertEqual(res["context_detection_risk"], 85.0)
        self.assertEqual(res["risk_score"], 85.0)
        self.assertEqual(res["threat_tier"], "CRITICAL")

    def test_both_mode_human_voice_with_suspicious_words_alerts(self):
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

    def test_api_endpoint_default_model_mode(self):
        downloads_dir = os.path.join(root_dir, "downloads")
        sample_path = os.path.join(downloads_dir, "human_sample_1.wav")
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                res = self.client.post(
                    "/api/v1/analyze-audio",
                    files={"file": ("human_sample_1.wav", f, "audio/wav")}
                )
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["analysis_mode"], "acoustic_only")
            self.assertIn("voice_detection_risk", data)
            self.assertIn("context_detection_risk", data)

if __name__ == "__main__":
    unittest.main()
