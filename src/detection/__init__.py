# Detection package - Anomaly Detection Engine (Phase 2)
# Single responsibility: Statistical anomaly detection only

from .mad_scanner import MADScanner, MADResult
from .changepoint_detector import ChangepointDetector, Changepoint
from .baseline_calculator import BaselineCalculator, BaselineProfile
from .zscore_detector import ZScoreDetector, DetectedAnomaly
from .anomaly_scorer import AnomalyScorer, ScoredAnomaly, Severity
from .detection_engine import DetectionEngine, DetectionResult

__all__ = [
    # Stage 1: MAD Scan
    "MADScanner",
    "MADResult",
    # Stage 2: Changepoint Detection
    "ChangepointDetector", 
    "Changepoint",
    # Stage 3: Baseline Calculation
    "BaselineCalculator",
    "BaselineProfile",
    # Stage 4: Z-Score Detection
    "ZScoreDetector",
    "DetectedAnomaly",
    # Stage 5: Scoring
    "AnomalyScorer",
    "ScoredAnomaly",
    "Severity",
    # Orchestrator
    "DetectionEngine",
    "DetectionResult",
]
