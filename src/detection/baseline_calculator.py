"""
Baseline Calculator - Stage 3 of Anomaly Detection Pipeline.

Creates clean baselines from healthy data by excluding anomalous buckets.
"""
import numpy as np
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class BaselineProfile:
    """Baseline statistics for a single metric."""
    metric_name: str
    mean: float
    std: float
    median: float
    p25: float
    p75: float
    p95: float
    p99: float
    iqr: float
    sample_count: int
    excluded_buckets: List[int] = field(default_factory=list)


class BaselineCalculator:
    """
    Calculates clean baselines from healthy data.
    
    Stage 3 of the detection pipeline - uses data before changepoint
    or excludes MAD-flagged buckets to create accurate baselines.
    """
    
    def __init__(self, min_samples: int = 10):
        """
        Initialize Baseline Calculator.
        
        Args:
            min_samples: Minimum number of healthy samples required
        """
        self.min_samples = min_samples
    
    def calculate_baseline(
        self,
        metric_name: str,
        values: List[float],
        exclude_buckets: Optional[List[int]] = None,
        use_before_bucket: Optional[int] = None
    ) -> BaselineProfile:
        """
        Calculate baseline profile for a metric.
        
        Args:
            metric_name: Name of the metric
            values: List of all metric values
            exclude_buckets: Bucket indices to exclude (MAD-flagged)
            use_before_bucket: Only use buckets before this index (changepoint)
            
        Returns:
            BaselineProfile with statistics
        """
        values_array = np.array(values, dtype=float)
        values_array = np.nan_to_num(values_array, nan=0.0)
        
        excluded = []
        
        # Method 1: Use data before changepoint
        if use_before_bucket is not None:
            baseline_values = values_array[:use_before_bucket]
            excluded = list(range(use_before_bucket, len(values_array)))
        
        # Method 2: Exclude specific buckets
        elif exclude_buckets:
            mask = np.ones(len(values_array), dtype=bool)
            for idx in exclude_buckets:
                if 0 <= idx < len(values_array):
                    mask[idx] = False
            baseline_values = values_array[mask]
            excluded = exclude_buckets
        
        # Method 3: Use all data
        else:
            baseline_values = values_array
        
        # Check minimum samples
        if len(baseline_values) < self.min_samples:
            # Fall back to using all data with warning
            baseline_values = values_array
            excluded = []
        
        # Calculate statistics
        return BaselineProfile(
            metric_name=metric_name,
            mean=float(np.mean(baseline_values)),
            std=float(np.std(baseline_values)),
            median=float(np.median(baseline_values)),
            p25=float(np.percentile(baseline_values, 25)),
            p75=float(np.percentile(baseline_values, 75)),
            p95=float(np.percentile(baseline_values, 95)),
            p99=float(np.percentile(baseline_values, 99)),
            iqr=float(np.percentile(baseline_values, 75) - np.percentile(baseline_values, 25)),
            sample_count=len(baseline_values),
            excluded_buckets=excluded
        )
    
    def calculate_all_baselines(
        self,
        data: Dict[str, List[float]],
        exclude_buckets: Optional[Dict[str, List[int]]] = None,
        use_before_bucket: Optional[int] = None
    ) -> Dict[str, BaselineProfile]:
        """
        Calculate baselines for all metrics.
        
        Args:
            data: Dictionary mapping metric names to values
            exclude_buckets: Per-metric bucket indices to exclude
            use_before_bucket: Use data before this bucket (same for all metrics)
            
        Returns:
            Dictionary mapping metric names to BaselineProfile
        """
        exclude_buckets = exclude_buckets or {}
        baselines = {}
        
        for metric_name, values in data.items():
            metric_excluded = exclude_buckets.get(metric_name, None)
            baselines[metric_name] = self.calculate_baseline(
                metric_name=metric_name,
                values=values,
                exclude_buckets=metric_excluded,
                use_before_bucket=use_before_bucket
            )
        
        return baselines
