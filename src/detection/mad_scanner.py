"""
MAD Scanner - Stage 1 of Anomaly Detection Pipeline.

Uses Median Absolute Deviation (MAD) for robust outlier detection.
MAD is resistant to extreme outliers, making it ideal for initial scan
without assumptions about anomaly location.
"""
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class MADResult:
    """Result of MAD scan for a single metric."""
    metric_name: str
    median: float
    mad: float
    threshold: float
    flagged_buckets: List[int]  # Indices of anomalous buckets
    modified_z_scores: List[float]  # Z-scores for all buckets
    

class MADScanner:
    """
    Median Absolute Deviation (MAD) based anomaly scanner.
    
    Stage 1 of the detection pipeline - identifies potentially
    anomalous buckets using a robust statistical method.
    """
    
    # Consistency constant for MAD (assuming normal distribution)
    CONSISTENCY_CONSTANT = 0.6745
    
    def __init__(self, default_threshold: float = 3.5):
        """
        Initialize MAD Scanner.
        
        Args:
            default_threshold: Modified Z-score threshold for anomaly detection.
                              Values typically range from 3.0 (aggressive) to 4.0 (conservative).
                              Default 3.5 is a balanced choice.
        """
        self.default_threshold = default_threshold
    
    def compute_mad(self, values: np.ndarray) -> Tuple[float, float]:
        """
        Compute Median Absolute Deviation.
        
        Args:
            values: Array of metric values
            
        Returns:
            Tuple of (median, MAD)
        """
        median = np.median(values)
        deviations = np.abs(values - median)
        mad = np.median(deviations)
        
        return median, mad
    
    def compute_modified_z_scores(
        self, 
        values: np.ndarray,
        median: Optional[float] = None,
        mad: Optional[float] = None
    ) -> np.ndarray:
        """
        Compute modified Z-scores using MAD.
        
        Modified Z-score = 0.6745 × (value - median) / MAD
        
        Args:
            values: Array of metric values
            median: Pre-computed median (optional)
            mad: Pre-computed MAD (optional)
            
        Returns:
            Array of modified Z-scores
        """
        if median is None or mad is None:
            median, mad = self.compute_mad(values)
        
        # Handle zero MAD (constant values)
        if mad == 0:
            return np.zeros_like(values)
        
        modified_z = self.CONSISTENCY_CONSTANT * (values - median) / mad
        return modified_z
    
    def scan_metric(
        self,
        metric_name: str,
        values: List[float],
        threshold: Optional[float] = None
    ) -> MADResult:
        """
        Scan a single metric for anomalies.
        
        Args:
            metric_name: Name of the metric being scanned
            values: List of metric values (one per time bucket)
            threshold: Modified Z-score threshold (uses default if not specified)
            
        Returns:
            MADResult with flagged buckets and statistics
        """
        threshold = threshold or self.default_threshold
        values_array = np.array(values, dtype=float)
        
        # Handle NaN values
        values_array = np.nan_to_num(values_array, nan=0.0)
        
        # Compute MAD statistics
        median, mad = self.compute_mad(values_array)
        
        # Compute modified Z-scores
        z_scores = self.compute_modified_z_scores(values_array, median, mad)
        
        # Flag buckets exceeding threshold
        flagged_buckets = np.where(np.abs(z_scores) > threshold)[0].tolist()
        
        return MADResult(
            metric_name=metric_name,
            median=float(median),
            mad=float(mad),
            threshold=threshold,
            flagged_buckets=flagged_buckets,
            modified_z_scores=z_scores.tolist()
        )
    
    def scan_all_metrics(
        self,
        data: Dict[str, List[float]],
        thresholds: Optional[Dict[str, float]] = None
    ) -> Dict[str, MADResult]:
        """
        Scan all metrics for anomalies.
        
        Args:
            data: Dictionary mapping metric names to their values
            thresholds: Optional per-metric thresholds
            
        Returns:
            Dictionary mapping metric names to MADResult
        """
        thresholds = thresholds or {}
        results = {}
        
        for metric_name, values in data.items():
            threshold = thresholds.get(metric_name, self.default_threshold)
            results[metric_name] = self.scan_metric(metric_name, values, threshold)
        
        return results
    
    def get_anomaly_summary(
        self,
        results: Dict[str, MADResult]
    ) -> Dict[str, Any]:
        """
        Generate summary of anomaly scan.
        
        Args:
            results: Dictionary of MADResult objects
            
        Returns:
            Summary dictionary with flagged metrics and counts
        """
        flagged_metrics = []
        all_flagged_buckets = set()
        
        for metric_name, result in results.items():
            if result.flagged_buckets:
                flagged_metrics.append({
                    "metric": metric_name,
                    "flagged_count": len(result.flagged_buckets),
                    "buckets": result.flagged_buckets,
                    "max_z_score": max(abs(z) for z in result.modified_z_scores)
                })
                all_flagged_buckets.update(result.flagged_buckets)
        
        # Sort by flagged count descending
        flagged_metrics.sort(key=lambda x: x["flagged_count"], reverse=True)
        
        return {
            "total_metrics_scanned": len(results),
            "metrics_with_anomalies": len(flagged_metrics),
            "unique_anomaly_buckets": sorted(all_flagged_buckets),
            "flagged_metrics": flagged_metrics
        }
