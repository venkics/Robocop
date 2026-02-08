"""
Z-Score Detector - Stage 4 of Anomaly Detection Pipeline.

Performs precise anomaly detection using Z-scores against clean baselines.
"""
import numpy as np
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

from .baseline_calculator import BaselineProfile


@dataclass
class DetectedAnomaly:
    """A detected anomaly for a single metric."""
    metric_name: str
    bucket_indices: List[int]
    z_scores: List[float]
    observed_values: List[float]
    baseline_mean: float
    baseline_std: float
    max_z_score: float
    avg_deviation_pct: float
    duration_buckets: int


# Default per-metric Z-score thresholds
DEFAULT_THRESHOLDS = {
    # Critical metrics - stricter
    "error_rate_pct": 2.0,
    "error_count": 2.0,
    "latency_p99_ms": 2.5,
    "latency_p95_ms": 2.5,
    "db_error_rate_pct": 2.0,
    "external_error_rate_pct": 2.0,
    
    # Important metrics - moderate
    "latency_avg_ms": 3.0,
    "db_avg_ms": 3.0,
    "db_p95_ms": 2.5,
    "cpu_avg_pct": 3.0,
    "memory_used_pct": 3.0,
    "jvm_heap_usage_pct": 2.5,
    "gc_time_avg_ms": 2.5,
    
    # Informational - relaxed
    "throughput_avg": 3.5,
    "total_transactions": 3.5,
}


class ZScoreDetector:
    """
    Z-Score based anomaly detector.
    
    Stage 4 of the detection pipeline - uses clean baselines from Stage 3
    to precisely measure deviations and flag anomalies.
    """
    
    def __init__(
        self,
        default_threshold: float = 3.0,
        thresholds: Optional[Dict[str, float]] = None
    ):
        """
        Initialize Z-Score Detector.
        
        Args:
            default_threshold: Default Z-score threshold for detection
            thresholds: Per-metric threshold overrides
        """
        self.default_threshold = default_threshold
        self.thresholds = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    
    def detect(
        self,
        metric_name: str,
        values: List[float],
        baseline: BaselineProfile,
        threshold: Optional[float] = None
    ) -> Optional[DetectedAnomaly]:
        """
        Detect anomalies in a metric using Z-scores.
        
        Args:
            metric_name: Name of the metric
            values: List of metric values (all buckets)
            baseline: Baseline profile for comparison
            threshold: Z-score threshold (uses default if not specified)
            
        Returns:
            DetectedAnomaly if anomalies found, None otherwise
        """
        threshold = threshold or self.thresholds.get(metric_name, self.default_threshold)
        values_array = np.array(values, dtype=float)
        values_array = np.nan_to_num(values_array, nan=0.0)
        
        # Handle zero standard deviation
        if baseline.std == 0:
            return None
        
        # Calculate Z-scores
        z_scores = (values_array - baseline.mean) / baseline.std
        
        # Find anomalous buckets
        anomaly_mask = np.abs(z_scores) > threshold
        anomaly_indices = np.where(anomaly_mask)[0].tolist()
        
        if not anomaly_indices:
            return None
        
        # Calculate statistics
        anomaly_z_scores = z_scores[anomaly_mask].tolist()
        anomaly_values = values_array[anomaly_mask].tolist()
        
        avg_observed = np.mean(anomaly_values)
        if baseline.mean != 0:
            avg_deviation_pct = abs(avg_observed - baseline.mean) / abs(baseline.mean) * 100
        else:
            avg_deviation_pct = 0
        
        return DetectedAnomaly(
            metric_name=metric_name,
            bucket_indices=anomaly_indices,
            z_scores=anomaly_z_scores,
            observed_values=anomaly_values,
            baseline_mean=baseline.mean,
            baseline_std=baseline.std,
            max_z_score=float(np.max(np.abs(anomaly_z_scores))),
            avg_deviation_pct=float(avg_deviation_pct),
            duration_buckets=len(anomaly_indices)
        )
    
    def detect_all(
        self,
        data: Dict[str, List[float]],
        baselines: Dict[str, BaselineProfile]
    ) -> Dict[str, DetectedAnomaly]:
        """
        Detect anomalies for all metrics.
        
        Args:
            data: Dictionary mapping metric names to values
            baselines: Dictionary mapping metric names to baseline profiles
            
        Returns:
            Dictionary mapping metric names to DetectedAnomaly (only for metrics with anomalies)
        """
        results = {}
        
        for metric_name, values in data.items():
            if metric_name not in baselines:
                continue
            
            anomaly = self.detect(metric_name, values, baselines[metric_name])
            if anomaly:
                results[metric_name] = anomaly
        
        return results
    
    def get_contiguous_windows(
        self,
        anomaly: DetectedAnomaly
    ) -> List[Dict[str, Any]]:
        """
        Group anomaly buckets into contiguous windows.
        
        Args:
            anomaly: DetectedAnomaly object
            
        Returns:
            List of window dictionaries with start/end bucket indices
        """
        if not anomaly.bucket_indices:
            return []
        
        windows = []
        current_window = {"start": anomaly.bucket_indices[0], "end": anomaly.bucket_indices[0]}
        
        for i in range(1, len(anomaly.bucket_indices)):
            if anomaly.bucket_indices[i] == anomaly.bucket_indices[i-1] + 1:
                # Contiguous bucket
                current_window["end"] = anomaly.bucket_indices[i]
            else:
                # Gap found, start new window
                current_window["duration"] = current_window["end"] - current_window["start"] + 1
                windows.append(current_window)
                current_window = {"start": anomaly.bucket_indices[i], "end": anomaly.bucket_indices[i]}
        
        # Add last window
        current_window["duration"] = current_window["end"] - current_window["start"] + 1
        windows.append(current_window)
        
        return windows
