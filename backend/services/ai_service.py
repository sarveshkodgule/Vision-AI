"""Doctor-side AI Diagnostics — powered by Clinical ML and EfficientNet-B0 Deep Learning.

Fundus image analysis:
  predict_fundus_palm()         — calls the PALM EfficientNet-B0 inference service (port 8001)
  (replaces the retired FundusCNN placeholder that used random weights)

Clinical biometry analysis:
  predict_clinical_evaluation() — XGBoost model on doctor-entered biometry (unchanged)
"""
import os
from pathlib import Path
from typing import Any, Dict
import numpy as np
import pandas as pd
from fastapi import HTTPException
import httpx

MODELS_DIR = Path(__file__).parent.parent / "models"

# ── PALM Inference Service (EfficientNet-B0) ─────────────────────────────────
# The trained model runs as a separate FastAPI service on port 8001.
# Start it with:  uvicorn ml.inference_service.main:app --port 8001

PALM_SERVICE_URL = os.getenv("PALM_SERVICE_URL", "http://127.0.0.1:8001").strip().rstrip("/")
PALM_MODEL_VERSION = os.getenv("PALM_MODEL_VERSION", "palm-efficientnet-b0-v1")
PALM_REVIEW_THRESHOLD = float(os.getenv("PALM_REVIEW_THRESHOLD", "0.80"))


async def predict_fundus_palm(image_bytes: bytes) -> dict:
    """
    Call the PALM EfficientNet-B0 inference microservice and return the result.

    Returns a dict with keys:
        fundus_pm_prediction : "PM" | "Non-PM" | "No Image"
        fundus_pm_confidence : float  (0.0 – 1.0)
        fundus_pm_label      : int    (1=PM, 0=Non-PM, -1=error)
    """
    # No image means no image prediction; it is not a fallback diagnosis.
    if not image_bytes:
        return {
            "fundus_pm_prediction": "No Image",
            "fundus_pm_confidence": None,
            "fundus_pm_label": -1,
        }

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(
                f"{PALM_SERVICE_URL}/predict",
                files={"file": ("fundus.jpg", image_bytes, "image/jpeg")},
                data={"explain": "true"},
            )
            response.raise_for_status()
            body = response.json()
            data = body.get("data", body)   # handle {status, data, ...} wrapper
            prediction = data["prediction"]
            label = int(data["label"])
            confidence = float(data["confidence"])
            if label not in (0, 1) or prediction != {0: "Non-PM", 1: "PM"}[label] or not np.isfinite(confidence) or not 0 <= confidence <= 1:
                raise ValueError("Invalid model response")
            explanation = data.get("gradcam")
            if (not isinstance(explanation, dict) or explanation.get("method") != "Grad-CAM++"
                    or explanation.get("target_class") != label
                    or not str(explanation.get("overlay", "")).startswith("data:image/png;base64,")
                    or not str(explanation.get("model_input", "")).startswith("data:image/png;base64,")):
                raise ValueError("Validated Grad-CAM++ explanation missing or invalid")
            return {
                "fundus_pm_prediction": prediction,
                "fundus_pm_confidence": confidence,
                "fundus_pm_label": label,
                "gradcam": explanation,
                "model_version": PALM_MODEL_VERSION,
                "review_required": confidence < PALM_REVIEW_THRESHOLD,
                "confidence_threshold": PALM_REVIEW_THRESHOLD,
            }
    except Exception as e:
        raise HTTPException(status_code=503, detail="Fundus model unavailable or inference failed") from e


# ── Lazy loading for doctor clinical model ───────────────────────────────────
_clf_doc: Any = None
_reg_prog: Any = None
_scaler_doc: Any = None
_scaler_prog: Any = None

def _load_doctor_models():
    global _clf_doc, _reg_prog, _scaler_doc, _scaler_prog
    if all(m is not None for m in (_clf_doc, _scaler_doc, _reg_prog, _scaler_prog)):
        return True
    try:
        import joblib
        _clf_doc     = joblib.load(MODELS_DIR / "detection_doctor.pkl")
        _scaler_doc  = joblib.load(MODELS_DIR / "scaler_doctor.pkl")
        _reg_prog    = joblib.load(MODELS_DIR / "progression_model.pkl")
        _scaler_prog = joblib.load(MODELS_DIR / "scaler_progression.pkl")
        return True
    except Exception as e:
        print(f"[AI-Doctor] Load error: {e}")
        return False

def predict_clinical_evaluation(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Evaluates REAL-TIME clinical biometry provided by the doctor.
    Accepts both alias names: axial_length/al, refractive_error/spheq, reading_hours/reading_time.
    """
    data = {k: v for k, v in data.items() if v is not None}
    # Support both ClinicalDataInput schema names AND direct field names
    al    = float(data.get("axial_length", data.get("al", 23.5)))
    spheq = float(data.get("refractive_error", data.get("spheq", -1.0)))
    reading = float(data.get("reading_hours", data.get("reading_time", 1.5)))

    if not _load_doctor_models():
        raise HTTPException(status_code=503, detail="Clinical models unavailable")

    try:
        gender_idx = 1.0 if str(data.get("gender", "")).lower() == "female" else 0.0
        
        # Features: [age, gender_idx, reading, screen, outdoor, sleep, parental, al, acd, lt, vcd, spheq, visit_year]
        X_doc = np.array([[
            float(data.get("age", 20)),
            gender_idx,
            reading,
            float(data.get("screen_time", 2)),
            float(data.get("outdoor_activity", 2)),
            float(data.get("sleep_hours", 8)),
            float(data.get("parental_myopia", 0)),
            al,
            float(data.get("acd", 3.5)),
            float(data.get("lt", 4.0)),
            float(data.get("vcd", 16.0)),
            spheq,
            float(data.get("visit_year", 2024))
        ]])
        
        # Detection
        X_doc_s = _scaler_doc.transform(pd.DataFrame(X_doc, columns=_scaler_doc.feature_names_in_))
        probability = float(_clf_doc.predict_proba(X_doc_s)[0][1])
        
        if probability >= 0.70: severity = "High"
        elif probability >= 0.40: severity = "Moderate"
        else: severity = "Low"
        
        # Progression: [age, gender_idx, spheq, al, reading, screen, outdoor]
        X_prog = np.array([[
            float(data.get("age", 20)),
            gender_idx,
            spheq,
            al,
            reading,
            float(data.get("screen_time", 2)),
            float(data.get("outdoor_activity", 2))
        ]])
        X_prog_s = _scaler_prog.transform(pd.DataFrame(X_prog, columns=_scaler_prog.feature_names_in_))
        next_spheq = float(_reg_prog.predict(X_prog_s)[0])
        
        # Progression rate
        diff = next_spheq - spheq
        if diff < -0.75: rate = "High"
        elif diff < -0.25: rate = "Normal"
        else: rate = "Low"
        
        return {
            "severity": severity,
            "confidence": round(probability, 3),
            "predicted_next_spheq": round(next_spheq, 2),
            "progression_rate": rate,
            "prediction": f"Myopia Severity: {severity} ({probability*100:.1f}%)"
        }
        
    except Exception as e:
        print(f"[AI-Doctor] Inference error: {e}")
        raise HTTPException(status_code=503, detail="Clinical inference failed") from e
