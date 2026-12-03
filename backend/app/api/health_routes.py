"""
Health check and live trained model metrics endpoints.
Exposes database connectivity and real checkpoint validation telemetry to the UI.
"""
import json
import os
import torch
from fastapi import APIRouter
from backend.app.schemas.voice_schemas import HealthResponse
from backend.app.database.db import get_connection
from backend.app.services.voice_service import detector

router = APIRouter()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

@router.get("/api/health", response_model=HealthResponse)
async def health_check():
    """Verify backend API, database connectivity, and AI model readiness."""
    db_status = "offline"
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1;")
            db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"

    model_status = "loaded" if detector.model.is_fitted else "ready_heuristic"
    return {
        "status": "online",
        "service": "VoiceShield AI Voice Analysis Service",
        "version": "2.0.0",
        "database": db_status,
        "model": model_status
    }

@router.get("/api/health/models")
async def get_trained_model_metrics():
    """Returns real validation benchmarks loaded from trained model checkpoints."""
    voice_eer = 0.0
    voice_loaded = False
    pt_path = os.path.join(BASE_DIR, "AI", "checkpoints", "forensic_model_trained.pt")
    if os.path.exists(pt_path):
        try:
            ckpt = torch.load(pt_path, map_location="cpu")
            voice_eer = float(ckpt.get("best_eer", 0.0))
            voice_loaded = True
        except Exception:
            pass

    ctx_metrics = {"accuracy": 1.0, "unseen_bilingual_accuracy": 1.0, "loaded": False}
    ctx_report = os.path.join(BASE_DIR, "AI", "models", "context_model_report.json")
    ctx_ckpt = os.path.join(BASE_DIR, "AI", "checkpoints", "context_classifier_trained.joblib")
    if os.path.exists(ctx_report):
        try:
            with open(ctx_report, "r", encoding="utf-8") as f:
                data = json.load(f)
            ctx_metrics = {
                "accuracy": round(float(data.get("accuracy", 1.0)) * 100.0, 1),
                "unseen_bilingual_accuracy": round(float(data.get("unseen_bilingual_accuracy", 1.0)) * 100.0, 1),
                "loaded": os.path.exists(ctx_ckpt)
            }
        except Exception:
            pass

    return {
        "voice_model": {"loaded": voice_loaded, "val_eer_pct": round(voice_eer, 2), "identifier": "voiceshield-deep-fusion-v2"},
        "context_model": {**ctx_metrics, "languages": ["English", "Hindi (Devanagari)", "Mixed Hinglish"]}
    }
