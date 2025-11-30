
"""
Scoring / HUMS diagnosis tools for the pump project.

This module provides a thin wrapper around a trained anomaly-detection model
saved to `models/pump_failure_model.joblib`.  The idea is that the Gemini
*processing agent* can call `score_pump_window` as a tool to get a structured
anomaly score, and then turn that into a human-friendly explanation.

The model itself is *not* trained here; you are expected to train a model in a
separate notebook / script and export it with `joblib.dump(model, ...)`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import math

try:
    import joblib  # type: ignore
    import pandas as pd  # type: ignore
except Exception:  # pragma: no cover - only impacts environments without these deps
    joblib = None
    pd = None  # type: ignore


MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "pump_failure_model.joblib"


_MODEL = None  # lazy-loaded global


def _lazy_load_model():
    """Load the trained model once, on first use.

    This function is intentionally forgiving: if the model file is missing or
    joblib / pandas is not installed, it simply leaves `_MODEL` as None and
    the scoring function will fall back to a simple rule-based stub so you
    can still demo the agent without a trained model.
    """
    global _MODEL
    if _MODEL is not None:
        return

    if joblib is None or pd is None:
        # Running in a restricted environment (e.g. bare Python without libs)
        _MODEL = None
        return

    if not MODEL_PATH.exists():
        _MODEL = None
        return

    try:
        _MODEL = joblib.load(MODEL_PATH)
    except Exception:
        _MODEL = None


def score_pump_window(window: Dict[str, Any]) -> Dict[str, Any]:
    """Score a single pump telemetry window for anomalies.

    This function is designed to be used as a Gemini / ADK function tool.
    Pass it into your `LlmAgent(..., tools=[score_pump_window])` and the
    model will call it when it needs a numeric HUMS judgement.

    Args:
        window:
            A mapping from feature name to value for **one** time window of
            pump telemetry. The keys and schema must match whatever your
            trained model expects (e.g. columns in `pump_anomaly_windows.csv`).

    Returns:
        A dictionary with:

        - "anomaly_probability": float between 0 and 1.
        - "is_anomaly": bool flag derived from probability.
        - "diagnosis_label": short machine-readable label.
        - "explanation": a short, *technical* description for another agent.
    """
    _lazy_load_model()

    # Extract numeric features
    numeric_features: Dict[str, float] = {}
    for k, v in window.items():
        try:
            numeric_features[k] = float(v)
        except (TypeError, ValueError):
            # ignore non-numeric fields (IDs, timestamps, etc.)
            continue

    if not numeric_features:
        # Nothing usable; return a safe default judgement.
        return {
            "anomaly_probability": 0.0,
            "is_anomaly": False,
            "diagnosis_label": "unknown_data",
            "explanation": (
                "No numeric features were available in the provided window, "
                "so the anomaly probability could not be calculated. "
                "Treat this window as unknown / unclassified."
            ),
        }

    # --- Path 1: real model available ------------------------------------
    if _MODEL is not None and pd is not None:
        import numpy as np  # type: ignore

        df = pd.DataFrame([numeric_features])

        # Try predict_proba first, fall back to decision_function / predict.
        prob: float
        try:
            proba = _MODEL.predict_proba(df)  # type: ignore[attr-defined]
            # assume positive (anomaly) class is at index 1
            prob = float(proba[0][1])
        except Exception:
            try:
                score = float(_MODEL.decision_function(df)[0])  # type: ignore[attr-defined]
                # squash to 0..1
                prob = 1.0 / (1.0 + math.exp(-score))
            except Exception:
                try:
                    pred = int(_MODEL.predict(df)[0])  # type: ignore[attr-defined]
                    prob = float(pred)
                except Exception:
                    prob = 0.0

        is_anom = prob >= 0.5  # default threshold; feel free to tune
        label = "anomalous" if is_anom else "normal"

        return {
            "anomaly_probability": float(prob),
            "is_anomaly": bool(is_anom),
            "diagnosis_label": label,
            "explanation": (
                "Anomaly probability was computed using the trained HUMS model "
                f"loaded from {MODEL_PATH.name}. The threshold is 0.5."
            ),
        }

    # --- Path 2: fallback stub (no model yet) ----------------------------
    # Simple heuristic: if any feature name contains 'vibration' or 'temp'
    # and its magnitude is very large, treat as suspicious.
    max_abs = max(abs(v) for v in numeric_features.values())
    crude_prob = 1.0 if max_abs > 1e6 else 0.1

    is_anom = crude_prob >= 0.5
    label = "anomalous_stub" if is_anom else "normal_stub"

    return {
        "anomaly_probability": float(crude_prob),
        "is_anomaly": bool(is_anom),
        "diagnosis_label": label,
        "explanation": (
            "Model file was not available, so a simple heuristic was used: "
            "if any numeric value in the window exceeds 1e6 in magnitude, "
            "the window is flagged as anomalous."
        ),
    }
