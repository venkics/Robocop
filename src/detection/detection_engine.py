"""
Detection Engine - Orchestrates the 5-stage anomaly detection pipeline.

Phase 2 - Statistical Anomaly Detection Only
Single Responsibility: Detect and score anomalies

Pipeline:
1. MAD Scan - Robust outlier detection
2. Changepoint Detection - Find behavioral shifts
3. Baseline Calculation - Clean baseline from healthy data
4. Z-Score Detection - Precise anomaly detection
5. Scoring & Ranking - Prioritize by severity

NOTE: Correlation and pattern matching are handled in Phase 3 (Correlation Engine)
      and Phase 4 (Heuristic Rules / LLM Engine).
"""
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field, asdict

from .mad_scanner import MADScanner, MADResult
from .changepoint_detector import ChangepointDetector, Changepoint
from .baseline_calculator import BaselineCalculator, BaselineProfile
from .zscore_detector import ZScoreDetector, DetectedAnomaly
from .anomaly_scorer import AnomalyScorer, ScoredAnomaly


@dataclass
class DetectionResult:
    """Complete result of the detection pipeline (Phase 2 output)."""
    # Metadata
    app_id: str
    incident_time: str
    total_buckets: int
    bucket_interval_minutes: int = 15
    
    # Stage results
    mad_summary: Dict[str, Any] = field(default_factory=dict)
    changepoints: List[Dict] = field(default_factory=list)
    primary_changepoint: Optional[int] = None
    baselines: Dict[str, Dict] = field(default_factory=dict)
    
    # Final output - ranked anomalies for Phase 3/4
    anomalies: List[Dict] = field(default_factory=list)
    severity_summary: Dict[str, int] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)
    
    def get_anomaly_buckets(self) -> Dict[str, List[int]]:
        """Get anomaly bucket indices per metric (for Phase 3 correlation)."""
        result = {}
        for anomaly in self.anomalies:
            metric = anomaly.get("metric")
            window = anomaly.get("window", {})
            start = window.get("start_bucket", 0)
            end = window.get("end_bucket", 0)
            result[metric] = list(range(start, end + 1))
        return result


class DetectionEngine:
    """
    Orchestrates the complete anomaly detection pipeline.
    
    Runs all 5 stages and produces a DetectionResult that can be
    passed to Phase 3 (Correlation Engine) and Phase 4 (RCA Extraction).
    """
    
    def __init__(
        self,
        mad_threshold: float = 3.5,
        zscore_default_threshold: float = 3.0
    ):
        """
        Initialize Detection Engine with all component stages.
        
        Args:
            mad_threshold: Threshold for MAD scanner
            zscore_default_threshold: Default threshold for Z-score detector
        """
        self.mad_scanner = MADScanner(default_threshold=mad_threshold)
        self.changepoint_detector = ChangepointDetector()
        self.baseline_calculator = BaselineCalculator()
        self.zscore_detector = ZScoreDetector(default_threshold=zscore_default_threshold)
        self.anomaly_scorer = AnomalyScorer()
    
    def run(
        self,
        data: Dict[str, List[float]],
        timestamps: Optional[List[str]] = None,
        app_id: str = "",
        incident_time: str = ""
    ) -> DetectionResult:
        """
        Run the complete detection pipeline.
        
        Args:
            data: Dictionary mapping metric names to their values (list per bucket)
            timestamps: Optional list of timestamps for each bucket
            app_id: Application identifier
            incident_time: Incident report time (ISO format)
            
        Returns:
            DetectionResult with all findings (ready for Phase 3/4)
        """
        total_buckets = max(len(v) for v in data.values()) if data else 0
        
        result = DetectionResult(
            app_id=app_id,
            incident_time=incident_time,
            total_buckets=total_buckets
        )
        
        if not data:
            return result
        
        # ========== Stage 1: MAD Scan ==========
        mad_results = self.mad_scanner.scan_all_metrics(data)
        result.mad_summary = self.mad_scanner.get_anomaly_summary(mad_results)
        
        # Collect flagged buckets per metric
        mad_flagged = {m: r.flagged_buckets for m, r in mad_results.items()}
        
        # ========== Stage 2: Changepoint Detection ==========
        changepoints_per_metric = self.changepoint_detector.detect_all_metrics(
            data, timestamps
        )
        
        # Find primary changepoint (consensus across metrics)
        primary_cp = self.changepoint_detector.find_primary_changepoint(
            changepoints_per_metric
        )
        result.primary_changepoint = primary_cp
        
        # Flatten changepoints for result
        for metric, cps in changepoints_per_metric.items():
            for cp in cps:
                result.changepoints.append({
                    "metric": metric,
                    "bucket": cp.bucket_index,
                    "timestamp": cp.timestamp,
                    "confidence": round(cp.confidence, 3),
                    "shift_magnitude": round(cp.shift_magnitude, 2)
                })
        
        # ========== Stage 3: Baseline Calculation ==========
        # Use data before primary changepoint, or exclude MAD-flagged buckets
        if primary_cp and primary_cp > 10:
            baselines = self.baseline_calculator.calculate_all_baselines(
                data, use_before_bucket=primary_cp
            )
        else:
            baselines = self.baseline_calculator.calculate_all_baselines(
                data, exclude_buckets=mad_flagged
            )
        
        # Store baseline summaries
        for metric, baseline in baselines.items():
            result.baselines[metric] = {
                "mean": round(baseline.mean, 2),
                "std": round(baseline.std, 2),
                "median": round(baseline.median, 2),
                "sample_count": baseline.sample_count
            }
        
        # ========== Stage 4: Z-Score Detection ==========
        detected_anomalies = self.zscore_detector.detect_all(data, baselines)
        
        # ========== Stage 5: Scoring & Ranking ==========
        # NOTE: Correlation is NOT done here - that's Phase 3/4
        scored_anomalies = self.anomaly_scorer.score_all(detected_anomalies)
        
        # Convert to dictionaries for result
        for sa in scored_anomalies:
            result.anomalies.append({
                "rank": sa.rank,
                "metric": sa.metric_name,
                "source": sa.source,
                "severity": sa.severity.value,
                "score": sa.score,
                "window": {
                    "start_bucket": sa.start_bucket,
                    "end_bucket": sa.end_bucket,
                    "duration": sa.duration_buckets
                },
                "baseline": {
                    "mean": sa.baseline_mean,
                    "std": sa.baseline_std
                },
                "observed": {
                    "avg": sa.observed_avg,
                    "max": sa.observed_max
                },
                "z_score_max": sa.z_score_max,
                "deviation_pct": sa.deviation_pct
            })
        
        result.severity_summary = self.anomaly_scorer.get_severity_summary(scored_anomalies)
        
        return result
