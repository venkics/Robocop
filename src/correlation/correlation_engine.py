"""
Correlation Engine - Phase 3 of Robocop RCA Pipeline.

World-Class Design Features:
1. Time-based anomaly correlation
2. Full 24-hour alert analysis (not just anomaly window)
3. Alert temporal categorization (precursor/window/aftermath)
4. Intelligent pattern detection and insights
5. Unified timeline for Phase 4 consumption
"""
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field, asdict
from collections import Counter
import re


@dataclass
class TimelineEvent:
    """A single event in the unified timeline."""
    timestamp: str
    bucket_index: int
    event_type: str  # "anomaly_start", "anomaly_peak", "changepoint", "alert"
    source: str      # Data source name
    metric: Optional[str] = None
    severity: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CorrelatedWindow:
    """A time window with correlated anomalies."""
    start_bucket: int
    end_bucket: int
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    
    # Metrics with anomalies in this window
    metrics: List[str] = field(default_factory=list)
    
    # Aggregated severity (highest among correlated)
    severity: str = "MEDIUM"
    
    # Total score (sum of individual scores)
    combined_score: float = 0.0


@dataclass
class AlertAnalysis:
    """Comprehensive alert analysis across the full lookback period."""
    
    # Alert counts by temporal category
    total_alerts: int = 0
    alerts_in_window: int = 0
    alerts_before_window: int = 0  # Precursors
    alerts_after_window: int = 0   # Aftermath/cascading
    
    # Alert details by category
    window_alerts: List[Dict] = field(default_factory=list)
    precursor_alerts: List[Dict] = field(default_factory=list)
    aftermath_alerts: List[Dict] = field(default_factory=list)
    
    # Pattern analysis
    unique_rules_fired: int = 0
    most_frequent_rule: Optional[str] = None
    rule_frequency: Dict[str, int] = field(default_factory=dict)
    
    # Temporal patterns
    alert_storm_detected: bool = False
    precursor_activity_level: str = "NONE"  # NONE, LOW, MODERATE, HIGH
    
    # Intelligent insights
    insights: List[str] = field(default_factory=list)


@dataclass
class CorrelationResult:
    """Output of Phase 3 correlation engine."""
    app_id: str
    incident_time: str
    
    # Correlated windows (overlapping anomalies)
    correlated_windows: List[CorrelatedWindow] = field(default_factory=list)
    
    # Unified timeline (full 24 hours)
    timeline: List[TimelineEvent] = field(default_factory=list)
    
    # Anomaly details (passed through from Phase 2)
    anomalies: List[Dict] = field(default_factory=list)
    
    # Alert analysis (NEW - world-class feature)
    alert_analysis: Optional[AlertAnalysis] = None
    
    # Summary for Phase 4
    metrics_with_anomalies: List[str] = field(default_factory=list)
    primary_incident_window: Optional[Dict] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = asdict(self)
        result["timeline"] = [asdict(e) for e in self.timeline]
        result["correlated_windows"] = [asdict(w) for w in self.correlated_windows]
        if self.alert_analysis:
            result["alert_analysis"] = asdict(self.alert_analysis)
        return result


class CorrelationEngine:
    """
    Phase 3: Correlates anomalies and provides comprehensive alert analysis.
    
    World-Class Features:
    - Categorizes alerts by temporal relationship to anomaly window
    - Detects precursor patterns and alert storms
    - Generates intelligent insights for Phase 4
    """
    
    # Precursor window: how many buckets before anomaly to consider as precursor
    PRECURSOR_WINDOW_BUCKETS = 12  # 3 hours before anomaly
    
    # Alert storm threshold: X alerts in Y buckets
    ALERT_STORM_THRESHOLD = 5
    ALERT_STORM_WINDOW = 4  # 1 hour
    
    def __init__(self, overlap_tolerance: int = 2):
        """
        Initialize Correlation Engine.
        
        Args:
            overlap_tolerance: Number of buckets tolerance for overlap detection
        """
        self.overlap_tolerance = overlap_tolerance
    
    def correlate(
        self,
        detection_result: Dict[str, Any],
        alerts: Optional[List[Dict]] = None,
        timestamps: Optional[List[str]] = None
    ) -> CorrelationResult:
        """
        Correlate anomalies and analyze alerts across full lookback period.
        
        Args:
            detection_result: Output from Phase 2 DetectionEngine (as dict)
            alerts: All Grafana alerts from 24-hour lookback (full period!)
            timestamps: Optional bucket timestamps
            
        Returns:
            CorrelationResult with comprehensive analysis for Phase 4
        """
        alerts = alerts or []
        total_buckets = detection_result.get("total_buckets", 97)
        
        result = CorrelationResult(
            app_id=detection_result.get("app_id", ""),
            incident_time=detection_result.get("incident_time", ""),
            anomalies=detection_result.get("anomalies", [])
        )
        
        # Extract anomaly windows per metric
        anomaly_windows = {}
        for anomaly in detection_result.get("anomalies", []):
            metric = anomaly.get("metric")
            window = anomaly.get("window", {})
            anomaly_windows[metric] = {
                "start": window.get("start_bucket", 0),
                "end": window.get("end_bucket", 0),
                "severity": anomaly.get("severity", "MEDIUM"),
                "score": anomaly.get("score", 0)
            }
            result.metrics_with_anomalies.append(metric)
        
        # Find correlated windows (overlapping anomalies)
        correlated_windows = self._find_correlated_windows(anomaly_windows)
        result.correlated_windows = correlated_windows
        
        # Identify primary incident window
        primary_window = None
        if correlated_windows:
            primary = max(correlated_windows, key=lambda w: w.combined_score)
            primary_window = {
                "start_bucket": primary.start_bucket,
                "end_bucket": primary.end_bucket,
                "metrics": primary.metrics,
                "severity": primary.severity,
                "combined_score": primary.combined_score
            }
            result.primary_incident_window = primary_window
        
        # Comprehensive alert analysis (NEW - world-class feature)
        alert_analysis = self._analyze_alerts(
            alerts=alerts,
            anomaly_window=primary_window,
            total_buckets=total_buckets,
            timestamps=timestamps
        )
        result.alert_analysis = alert_analysis
        
        # Build unified timeline (full 24 hours)
        timeline = self._build_timeline(
            detection_result=detection_result,
            alerts=alerts,
            timestamps=timestamps
        )
        result.timeline = timeline
        
        return result
    
    def _analyze_alerts(
        self,
        alerts: List[Dict],
        anomaly_window: Optional[Dict],
        total_buckets: int,
        timestamps: Optional[List[str]]
    ) -> AlertAnalysis:
        """
        Comprehensive alert analysis across full lookback period.
        
        Categorizes alerts as:
        - In-window: During anomaly window (strong evidence)
        - Precursor: Before anomaly window (early warnings)
        - Aftermath: After anomaly window (cascading effects)
        """
        analysis = AlertAnalysis()
        analysis.total_alerts = len(alerts)
        
        if not alerts:
            analysis.insights.append("No Grafana alerts in the 24-hour lookback period.")
            return analysis
        
        # Determine anomaly window boundaries
        window_start = anomaly_window.get("start_bucket", total_buckets) if anomaly_window else total_buckets
        window_end = anomaly_window.get("end_bucket", total_buckets) if anomaly_window else total_buckets
        precursor_start = max(0, window_start - self.PRECURSOR_WINDOW_BUCKETS)
        
        # Map alerts to bucket indices
        for alert in alerts:
            alert_bucket = self._get_alert_bucket(alert, timestamps, total_buckets)
            alert_with_bucket = {**alert, "_bucket": alert_bucket}
            
            if anomaly_window is None:
                # No anomaly window - all alerts are context
                analysis.precursor_alerts.append(alert_with_bucket)
                analysis.alerts_before_window += 1
            elif window_start <= alert_bucket <= window_end:
                # Within anomaly window
                analysis.window_alerts.append(alert_with_bucket)
                analysis.alerts_in_window += 1
            elif alert_bucket < window_start:
                # Before anomaly window (precursor)
                analysis.precursor_alerts.append(alert_with_bucket)
                analysis.alerts_before_window += 1
            else:
                # After anomaly window (aftermath)
                analysis.aftermath_alerts.append(alert_with_bucket)
                analysis.alerts_after_window += 1
        
        # Rule frequency analysis
        all_rules = [a.get("alert_rule", "unknown") for a in alerts]
        analysis.rule_frequency = dict(Counter(all_rules))
        analysis.unique_rules_fired = len(analysis.rule_frequency)
        if all_rules:
            analysis.most_frequent_rule = Counter(all_rules).most_common(1)[0][0]
        
        # Detect alert storm
        analysis.alert_storm_detected = self._detect_alert_storm(alerts, timestamps, total_buckets)
        
        # Assess precursor activity
        analysis.precursor_activity_level = self._assess_precursor_activity(
            analysis.alerts_before_window,
            window_start - precursor_start if anomaly_window else 12
        )
        
        # Generate intelligent insights
        analysis.insights = self._generate_insights(analysis, anomaly_window, total_buckets)
        
        return analysis
    
    def _get_alert_bucket(
        self,
        alert: Dict,
        timestamps: Optional[List[str]],
        total_buckets: int
    ) -> int:
        """Map alert timestamp to bucket index."""
        alert_ts = alert.get("timestamp", "")
        if not alert_ts or not timestamps:
            return -1
        
        try:
            # Parse alert timestamp
            alert_dt = datetime.fromisoformat(alert_ts.replace("Z", "+00:00"))
            
            # Find closest bucket
            for i, ts in enumerate(timestamps):
                bucket_dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                if alert_dt <= bucket_dt:
                    return max(0, i - 1)
            
            return total_buckets - 1
        except (ValueError, TypeError):
            return -1
    
    def _detect_alert_storm(
        self,
        alerts: List[Dict],
        timestamps: Optional[List[str]],
        total_buckets: int
    ) -> bool:
        """Detect if there's an alert storm (many alerts in short period)."""
        if len(alerts) < self.ALERT_STORM_THRESHOLD:
            return False
        
        # Group alerts by bucket
        bucket_counts = Counter()
        for alert in alerts:
            bucket = self._get_alert_bucket(alert, timestamps, total_buckets)
            if bucket >= 0:
                bucket_counts[bucket] += 1
        
        # Check for storm in any sliding window
        sorted_buckets = sorted(bucket_counts.keys())
        for i in range(len(sorted_buckets)):
            window_count = 0
            for j in range(i, len(sorted_buckets)):
                if sorted_buckets[j] - sorted_buckets[i] <= self.ALERT_STORM_WINDOW:
                    window_count += bucket_counts[sorted_buckets[j]]
                else:
                    break
            if window_count >= self.ALERT_STORM_THRESHOLD:
                return True
        
        return False
    
    def _assess_precursor_activity(self, precursor_count: int, window_size: int) -> str:
        """Assess the level of precursor alert activity."""
        if precursor_count == 0:
            return "NONE"
        
        rate = precursor_count / max(window_size, 1)
        
        if rate >= 0.5:  # More than 1 alert per 30 mins
            return "HIGH"
        elif rate >= 0.25:  # More than 1 alert per hour
            return "MODERATE"
        else:
            return "LOW"
    
    def _generate_insights(
        self,
        analysis: AlertAnalysis,
        anomaly_window: Optional[Dict],
        total_buckets: int
    ) -> List[str]:
        """Generate intelligent insights about alert patterns."""
        insights = []
        
        # No anomaly window case
        if anomaly_window is None:
            if analysis.total_alerts > 0:
                insights.append(
                    f"⚠️ No metric anomalies detected, but {analysis.total_alerts} Grafana alert(s) "
                    f"fired in the 24-hour period. Consider investigating these alerts independently."
                )
                if analysis.most_frequent_rule:
                    insights.append(
                        f"Most frequent alert: '{analysis.most_frequent_rule}' "
                        f"({analysis.rule_frequency.get(analysis.most_frequent_rule, 0)} occurrences)"
                    )
            return insights
        
        # In-window alerts
        if analysis.alerts_in_window > 0:
            insights.append(
                f"✅ {analysis.alerts_in_window} alert(s) fired within the anomaly window - "
                f"strong supporting evidence for root cause correlation."
            )
        else:
            insights.append(
                f"⚠️ No alerts fired within the anomaly window (buckets {anomaly_window['start_bucket']}-"
                f"{anomaly_window['end_bucket']}). "
                f"Consider checking alert thresholds or rule coverage."
            )
        
        # Precursor analysis
        if analysis.precursor_activity_level == "HIGH":
            insights.append(
                f"🔴 HIGH precursor activity: {analysis.alerts_before_window} alert(s) fired "
                f"before the anomaly window. This suggests a building problem that wasn't addressed."
            )
        elif analysis.precursor_activity_level == "MODERATE":
            insights.append(
                f"🟡 MODERATE precursor activity: {analysis.alerts_before_window} alert(s) fired "
                f"before the anomaly. Early warning signs were present."
            )
        elif analysis.alerts_before_window > 0:
            insights.append(
                f"ℹ️ {analysis.alerts_before_window} precursor alert(s) detected before anomaly window."
            )
        
        # Alert storm
        if analysis.alert_storm_detected:
            insights.append(
                f"🚨 ALERT STORM detected: Multiple alerts ({self.ALERT_STORM_THRESHOLD}+) "
                f"fired within a 1-hour window. This indicates a severe cascading issue."
            )
        
        # Rule diversity
        if analysis.unique_rules_fired >= 3:
            insights.append(
                f"📊 {analysis.unique_rules_fired} different alert rules fired - "
                f"suggests a complex, multi-faceted issue affecting multiple components."
            )
        
        # Aftermath alerts
        if analysis.alerts_after_window > 0:
            insights.append(
                f"ℹ️ {analysis.alerts_after_window} alert(s) fired after anomaly window - "
                f"may indicate ongoing issues or cascading effects."
            )
        
        return insights
    
    def _find_correlated_windows(
        self,
        anomaly_windows: Dict[str, Dict]
    ) -> List[CorrelatedWindow]:
        """Find time windows where multiple anomalies overlap."""
        if not anomaly_windows:
            return []
        
        # Find all unique bucket ranges
        all_buckets = set()
        for window in anomaly_windows.values():
            for b in range(window["start"], window["end"] + 1):
                all_buckets.add(b)
        
        if not all_buckets:
            return []
        
        # Group contiguous buckets into windows
        sorted_buckets = sorted(all_buckets)
        windows = []
        current_start = sorted_buckets[0]
        current_end = sorted_buckets[0]
        
        for bucket in sorted_buckets[1:]:
            if bucket <= current_end + self.overlap_tolerance:
                current_end = bucket
            else:
                windows.append((current_start, current_end))
                current_start = bucket
                current_end = bucket
        windows.append((current_start, current_end))
        
        # For each window, find which metrics have anomalies
        correlated = []
        for start, end in windows:
            metrics_in_window = []
            severities = []
            total_score = 0
            
            for metric, window in anomaly_windows.items():
                # Check overlap
                if window["start"] <= end and window["end"] >= start:
                    metrics_in_window.append(metric)
                    severities.append(window["severity"])
                    total_score += window["score"]
            
            if len(metrics_in_window) >= 1:
                # Highest severity in window
                severity_order = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
                max_severity = max(severities, key=lambda s: severity_order.get(s, 0))
                
                correlated.append(CorrelatedWindow(
                    start_bucket=start,
                    end_bucket=end,
                    metrics=metrics_in_window,
                    severity=max_severity,
                    combined_score=round(total_score, 3)
                ))
        
        # Sort by combined score
        correlated.sort(key=lambda w: w.combined_score, reverse=True)
        return correlated
    
    def _build_timeline(
        self,
        detection_result: Dict[str, Any],
        alerts: List[Dict],
        timestamps: Optional[List[str]]
    ) -> List[TimelineEvent]:
        """Build unified timeline of ALL events (full 24 hours)."""
        timeline = []
        total_buckets = detection_result.get("total_buckets", 97)
        
        # Add changepoints
        for cp in detection_result.get("changepoints", []):
            timeline.append(TimelineEvent(
                timestamp=cp.get("timestamp", ""),
                bucket_index=cp.get("bucket", 0),
                event_type="changepoint",
                source="detection",
                metric=cp.get("metric"),
                details={
                    "confidence": cp.get("confidence"),
                    "shift_magnitude": cp.get("shift_magnitude")
                }
            ))
        
        # Add anomaly starts
        for anomaly in detection_result.get("anomalies", []):
            window = anomaly.get("window", {})
            start_bucket = window.get("start_bucket", 0)
            
            ts = ""
            if timestamps and start_bucket < len(timestamps):
                ts = timestamps[start_bucket]
            
            timeline.append(TimelineEvent(
                timestamp=ts,
                bucket_index=start_bucket,
                event_type="anomaly_start",
                source=anomaly.get("source", "unknown"),
                metric=anomaly.get("metric"),
                severity=anomaly.get("severity"),
                details={
                    "z_score_max": anomaly.get("z_score_max"),
                    "deviation_pct": anomaly.get("deviation_pct"),
                    "duration_buckets": window.get("duration")
                }
            ))
        
        # Add ALL alerts (full 24 hours - world-class feature)
        for alert in alerts:
            bucket = self._get_alert_bucket(alert, timestamps, total_buckets)
            timeline.append(TimelineEvent(
                timestamp=alert.get("timestamp", ""),
                bucket_index=bucket,
                event_type="alert",
                source="grafana",
                details={
                    "alert_rule": alert.get("alert_rule"),
                    "alert_desc": alert.get("alert_desc"),
                    "status": alert.get("status"),
                    "occurrence": alert.get("occurrence")
                }
            ))
        
        # Sort by bucket index (or timestamp if bucket unknown)
        timeline.sort(key=lambda e: (e.bucket_index if e.bucket_index >= 0 else 999, e.timestamp))
        
        return timeline
