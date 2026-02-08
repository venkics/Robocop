"""
Changepoint Detector - Stage 2 of Anomaly Detection Pipeline.

Detects where significant behavioral shifts occurred in the time series.
Uses statistical methods (PELT algorithm) to find changepoints.
"""
import numpy as np
from typing import List, Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class Changepoint:
    """A detected changepoint in the time series."""
    bucket_index: int
    timestamp: Optional[str] = None
    confidence: float = 1.0
    before_mean: float = 0.0
    after_mean: float = 0.0
    shift_magnitude: float = 0.0


class ChangepointDetector:
    """
    Detects changepoints in metric time series.
    
    Stage 2 of the detection pipeline - finds WHERE behavioral
    shifts occurred, helpful for identifying incident start time.
    
    Uses a simplified CUSUM-based approach when ruptures is not available,
    or PELT algorithm when it is.
    """
    
    def __init__(self, min_segment_size: int = 5, penalty: float = 10.0):
        """
        Initialize Changepoint Detector.
        
        Args:
            min_segment_size: Minimum buckets between changepoints
            penalty: Penalty for adding changepoints (higher = fewer changepoints)
        """
        self.min_segment_size = min_segment_size
        self.penalty = penalty
        self._has_ruptures = self._check_ruptures()
    
    def _check_ruptures(self) -> bool:
        """Check if ruptures library is available."""
        try:
            import ruptures
            return True
        except ImportError:
            return False
    
    def detect(
        self,
        values: List[float],
        timestamps: Optional[List[str]] = None,
        max_changepoints: int = 3
    ) -> List[Changepoint]:
        """
        Detect changepoints in a metric time series.
        
        Args:
            values: List of metric values (one per time bucket)
            timestamps: Optional list of timestamps for each bucket
            max_changepoints: Maximum number of changepoints to detect
            
        Returns:
            List of Changepoint objects, sorted by bucket index
        """
        values_array = np.array(values, dtype=float)
        values_array = np.nan_to_num(values_array, nan=0.0)
        
        if len(values_array) < self.min_segment_size * 2:
            return []
        
        if self._has_ruptures:
            changepoint_indices = self._detect_with_ruptures(values_array, max_changepoints)
        else:
            changepoint_indices = self._detect_with_cusum(values_array, max_changepoints)
        
        # Build Changepoint objects with metadata
        changepoints = []
        for idx in changepoint_indices:
            if idx >= len(values_array) or idx < self.min_segment_size:
                continue
                
            before_mean = float(np.mean(values_array[:idx]))
            after_mean = float(np.mean(values_array[idx:]))
            shift_magnitude = abs(after_mean - before_mean)
            
            # Calculate confidence based on shift magnitude relative to variance
            overall_std = float(np.std(values_array))
            if overall_std > 0:
                confidence = min(1.0, shift_magnitude / (2 * overall_std))
            else:
                confidence = 1.0
            
            cp = Changepoint(
                bucket_index=idx,
                timestamp=timestamps[idx] if timestamps and idx < len(timestamps) else None,
                confidence=confidence,
                before_mean=before_mean,
                after_mean=after_mean,
                shift_magnitude=shift_magnitude
            )
            changepoints.append(cp)
        
        # Sort by bucket index
        changepoints.sort(key=lambda x: x.bucket_index)
        return changepoints
    
    def _detect_with_ruptures(
        self,
        values: np.ndarray,
        max_changepoints: int
    ) -> List[int]:
        """Detect changepoints using ruptures library (PELT algorithm)."""
        import ruptures as rpt
        
        # Use PELT with RBF model
        algo = rpt.Pelt(model="rbf", min_size=self.min_segment_size)
        algo.fit(values)
        
        # Predict changepoints
        result = algo.predict(pen=self.penalty)
        
        # Remove the last element (always equals len(values))
        changepoints = [cp for cp in result[:-1] if cp < len(values)]
        
        # Limit to max_changepoints
        if len(changepoints) > max_changepoints:
            # Keep the most significant changepoints
            # Calculate shift magnitude for each
            magnitudes = []
            for cp in changepoints:
                before = np.mean(values[:cp])
                after = np.mean(values[cp:])
                magnitudes.append((cp, abs(after - before)))
            
            # Sort by magnitude and keep top N
            magnitudes.sort(key=lambda x: x[1], reverse=True)
            changepoints = sorted([m[0] for m in magnitudes[:max_changepoints]])
        
        return changepoints
    
    def _detect_with_cusum(
        self,
        values: np.ndarray,
        max_changepoints: int
    ) -> List[int]:
        """
        Fallback changepoint detection using CUSUM (Cumulative Sum).
        
        This is a simpler method used when ruptures is not available.
        """
        n = len(values)
        mean_val = np.mean(values)
        
        # Cumulative sums
        cusum_pos = np.zeros(n)
        cusum_neg = np.zeros(n)
        
        for i in range(1, n):
            cusum_pos[i] = max(0, cusum_pos[i-1] + values[i] - mean_val)
            cusum_neg[i] = max(0, cusum_neg[i-1] - (values[i] - mean_val))
        
        # Find peaks in CUSUM values
        combined = cusum_pos + cusum_neg
        threshold = np.mean(combined) + 2 * np.std(combined)
        
        # Find changepoints where combined CUSUM exceeds threshold
        candidates = []
        in_region = False
        region_start = 0
        
        for i in range(self.min_segment_size, n - self.min_segment_size):
            if combined[i] > threshold:
                if not in_region:
                    in_region = True
                    region_start = i
            else:
                if in_region:
                    # Peak in this region
                    region_end = i
                    peak_idx = region_start + np.argmax(combined[region_start:region_end])
                    candidates.append(peak_idx)
                    in_region = False
        
        # Limit to max_changepoints (keep highest peaks)
        if len(candidates) > max_changepoints:
            scored = [(idx, combined[idx]) for idx in candidates]
            scored.sort(key=lambda x: x[1], reverse=True)
            candidates = sorted([s[0] for s in scored[:max_changepoints]])
        
        return candidates
    
    def detect_all_metrics(
        self,
        data: Dict[str, List[float]],
        timestamps: Optional[List[str]] = None,
        max_changepoints: int = 3
    ) -> Dict[str, List[Changepoint]]:
        """
        Detect changepoints for all metrics.
        
        Args:
            data: Dictionary mapping metric names to their values
            timestamps: Optional list of timestamps
            max_changepoints: Maximum changepoints per metric
            
        Returns:
            Dictionary mapping metric names to list of Changepoints
        """
        results = {}
        for metric_name, values in data.items():
            results[metric_name] = self.detect(values, timestamps, max_changepoints)
        return results
    
    def find_primary_changepoint(
        self,
        all_changepoints: Dict[str, List[Changepoint]]
    ) -> Optional[int]:
        """
        Find the most likely incident start time by aggregating changepoints.
        
        Looks for bucket indices where multiple metrics have changepoints.
        
        Args:
            all_changepoints: Dictionary of changepoints per metric
            
        Returns:
            Bucket index of primary changepoint, or None if no consensus
        """
        # Collect all changepoint bucket indices with their confidences
        bucket_scores = {}
        
        for metric_name, changepoints in all_changepoints.items():
            for cp in changepoints:
                # Allow some tolerance (±2 buckets)
                for offset in range(-2, 3):
                    bucket = cp.bucket_index + offset
                    if bucket < 0:
                        continue
                    weight = cp.confidence * (1 - abs(offset) * 0.2)  # Reduce weight for offsets
                    bucket_scores[bucket] = bucket_scores.get(bucket, 0) + weight
        
        if not bucket_scores:
            return None
        
        # Return bucket with highest score
        primary_bucket = max(bucket_scores.keys(), key=lambda x: bucket_scores[x])
        return primary_bucket
