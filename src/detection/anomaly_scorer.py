"""
Anomaly Scorer - Stage 5 of Anomaly Detection Pipeline.

Scores and ranks anomalies by severity based on deviation and duration.
NOTE: Correlation-based scoring moved to Phase 3/4.
"""
import numpy as np
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum

from .zscore_detector import DetectedAnomaly


class Severity(Enum):
    """Anomaly severity levels."""
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


# Metric criticality weights (1.0 = most critical)
METRIC_CRITICALITY = {
    # Critical metrics
    "error_rate_pct": 1.0,
    "error_count": 1.0,
    "latency_p99_ms": 0.95,
    "db_error_rate_pct": 0.95,
    "external_error_rate_pct": 0.95,
    "latency_p95_ms": 0.9,
    
    # Important metrics
    "db_avg_ms": 0.85,
    "latency_avg_ms": 0.8,
    "db_p95_ms": 0.8,
    "jvm_heap_usage_pct": 0.75,
    "gc_time_avg_ms": 0.7,
    "external_avg_ms": 0.7,
    
    # Moderate metrics
    "cpu_avg_pct": 0.6,
    "memory_used_pct": 0.6,
    "cpu_total_pct": 0.6,
    "swap_used_pct": 0.55,
    
    # Informational
    "throughput_avg": 0.4,
    "total_transactions": 0.4,
}


@dataclass
class ScoredAnomaly:
    """A scored and ranked anomaly."""
    rank: int
    metric_name: str
    source: str  # e.g., "metricbeat", "traces-apm"
    severity: Severity
    score: float
    
    # Timing
    start_bucket: int
    end_bucket: int
    duration_buckets: int
    
    # Statistics
    baseline_mean: float
    baseline_std: float
    observed_avg: float
    observed_max: float
    deviation_pct: float
    z_score_max: float


class AnomalyScorer:
    """
    Scores and ranks anomalies by severity.
    
    Stage 5 of the detection pipeline - prioritizes anomalies
    based on deviation, duration, and metric criticality.
    
    NOTE: Correlation-based scoring is handled in Phase 3/4.
    """
    
    # Scoring weights (adjusted - no correlation in this phase)
    WEIGHT_DEVIATION = 0.45
    WEIGHT_DURATION = 0.30
    WEIGHT_CRITICALITY = 0.25
    
    # Severity thresholds
    THRESHOLD_CRITICAL = 1.8
    THRESHOLD_HIGH = 1.3
    THRESHOLD_MEDIUM = 0.8
    
    def __init__(
        self,
        criticality_weights: Optional[Dict[str, float]] = None
    ):
        """
        Initialize Anomaly Scorer.
        
        Args:
            criticality_weights: Optional override for metric criticality weights
        """
        self.criticality = {**METRIC_CRITICALITY, **(criticality_weights or {})}
    
    def score_anomaly(
        self,
        anomaly: DetectedAnomaly
    ) -> ScoredAnomaly:
        """
        Score a single anomaly.
        
        Args:
            anomaly: DetectedAnomaly from Z-Score detector
            
        Returns:
            ScoredAnomaly with score and severity
        """
        # Factor 1: Deviation magnitude (normalized by 10)
        deviation_score = min(anomaly.max_z_score / 10, 5.0)
        
        # Factor 2: Duration (normalized by 20 buckets = 5 hours)
        duration_score = min(anomaly.duration_buckets / 20, 2.0)
        
        # Factor 3: Metric criticality
        criticality_score = self.criticality.get(anomaly.metric_name, 0.5)
        
        # Calculate weighted score
        score = (
            deviation_score * self.WEIGHT_DEVIATION +
            duration_score * self.WEIGHT_DURATION +
            criticality_score * self.WEIGHT_CRITICALITY
        )
        
        # Determine severity
        if score >= self.THRESHOLD_CRITICAL:
            severity = Severity.CRITICAL
        elif score >= self.THRESHOLD_HIGH:
            severity = Severity.HIGH
        elif score >= self.THRESHOLD_MEDIUM:
            severity = Severity.MEDIUM
        else:
            severity = Severity.LOW
        
        # Calculate observed statistics
        observed_avg = float(np.mean(anomaly.observed_values))
        observed_max = float(np.max(anomaly.observed_values))
        
        # Start and end buckets
        start_bucket = min(anomaly.bucket_indices)
        end_bucket = max(anomaly.bucket_indices)
        
        # Determine source based on metric name patterns
        source = self._infer_source(anomaly.metric_name)
        
        return ScoredAnomaly(
            rank=0,  # Will be set after sorting
            metric_name=anomaly.metric_name,
            source=source,
            severity=severity,
            score=round(score, 3),
            start_bucket=start_bucket,
            end_bucket=end_bucket,
            duration_buckets=anomaly.duration_buckets,
            baseline_mean=round(anomaly.baseline_mean, 2),
            baseline_std=round(anomaly.baseline_std, 2),
            observed_avg=round(observed_avg, 2),
            observed_max=round(observed_max, 2),
            deviation_pct=round(anomaly.avg_deviation_pct, 2),
            z_score_max=round(anomaly.max_z_score, 2)
        )
    
    def score_all(
        self,
        anomalies: Dict[str, DetectedAnomaly]
    ) -> List[ScoredAnomaly]:
        """
        Score and rank all anomalies.
        
        Args:
            anomalies: Dictionary mapping metric names to DetectedAnomaly
            
        Returns:
            List of ScoredAnomaly sorted by score (highest first)
        """
        scored = []
        for metric_name, anomaly in anomalies.items():
            scored_anomaly = self.score_anomaly(anomaly)
            scored.append(scored_anomaly)
        
        # Sort by score descending
        scored.sort(key=lambda x: x.score, reverse=True)
        
        # Assign ranks
        for i, anomaly in enumerate(scored):
            anomaly.rank = i + 1
        
        return scored
    
    def _infer_source(self, metric_name: str) -> str:
        """Infer data source from metric name."""
        if metric_name.startswith("db_") or metric_name.startswith("external_"):
            return "traces-apm"
        elif metric_name.startswith("latency_") or metric_name.startswith("throughput_"):
            return "traces-apm"
        elif metric_name.startswith("error_"):
            return "traces-apm"
        elif metric_name.startswith("cpu_") or metric_name.startswith("memory_"):
            return "metricbeat"
        elif metric_name.startswith("jvm_") or metric_name.startswith("gc_"):
            return "metrics-apm"
        else:
            return "unknown"
    
    def get_severity_summary(
        self,
        scored_anomalies: List[ScoredAnomaly]
    ) -> Dict[str, Any]:
        """
        Generate severity summary.
        
        Args:
            scored_anomalies: List of ScoredAnomaly
            
        Returns:
            Summary dictionary with counts by severity
        """
        summary = {
            "total": len(scored_anomalies),
            "CRITICAL": 0,
            "HIGH": 0,
            "MEDIUM": 0,
            "LOW": 0
        }
        
        for anomaly in scored_anomalies:
            summary[anomaly.severity.value] += 1
        
        return summary
