"""
Hybrid Anomaly Detection Pipeline - Multi-Source Detection with Unified Results.

Architecture:
┌─────────────────────────────────────────────────────────────────────────┐
│                     Hybrid Detection Pipeline                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Elastic Traces ──► Trace Detection ───────┐                           │
│   (latency, errors, DB, external)           │                           │
│                                              │                           │
│   Elastic System ──► System Detection ──────┼──► Unified ──► Correlation│
│   (CPU, memory, disk, network)              │    Anomalies    Engine    │
│                                              │                           │
│   Elastic Process ──► Process Detection ────┘                           │
│   (FD, threads, per-process metrics)                                    │
│                                                                          │
├─────────────────────────────────────────────────────────────────────────┤
│ Key Feature: Detects noisy neighbor impact via hostname correlation     │
│ Example: Service A and B on same host, B causes CPU spike → A impacted │
└─────────────────────────────────────────────────────────────────────────┘

Data Flow:
1. Each source runs independent detection with source-specific thresholds
2. Detected anomalies are merged into unified list with source attribution
3. Correlation engine joins anomalies using host_hostnames
4. Heuristic rules can reference cross-source patterns
"""
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Any, Optional, Tuple
from enum import Enum
from datetime import datetime
import numpy as np
import pandas as pd


class AnomalySource(Enum):
    """Source of the anomaly detection."""
    TRACES = "traces"
    SYSTEM = "system"
    PROCESS = "process"


@dataclass
class SourceAnomaly:
    """Anomaly detected from a specific source."""
    rank: int
    metric: str
    source: AnomalySource
    severity: str
    score: float
    z_score_max: float
    deviation_pct: float
    
    # Baseline and observed values
    baseline: Dict[str, float] = field(default_factory=dict)
    observed: Dict[str, float] = field(default_factory=dict)
    
    # Window information
    window: Optional[Dict[str, int]] = None
    
    # Host information (for correlation)
    hostnames: List[str] = field(default_factory=list)
    
    # Additional context
    context: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result["source"] = self.source.value
        return result


@dataclass
class HybridDetectionResult:
    """Result from hybrid detection across all sources."""
    app_id: str
    detection_time: str
    
    # Per-source results
    trace_anomalies: List[SourceAnomaly] = field(default_factory=list)
    system_anomalies: List[SourceAnomaly] = field(default_factory=list)
    process_anomalies: List[SourceAnomaly] = field(default_factory=list)
    
    # Unified list (merged and ranked)
    unified_anomalies: List[SourceAnomaly] = field(default_factory=list)
    
    # Cross-source correlations (e.g., system issue affecting trace metrics)
    cross_source_correlations: List[Dict[str, Any]] = field(default_factory=list)
    
    # Summary
    total_anomalies: int = 0
    severity_summary: Dict[str, int] = field(default_factory=dict)
    
    # Hostnames involved (for noisy neighbor detection)
    affected_hosts: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "app_id": self.app_id,
            "detection_time": self.detection_time,
            "trace_anomalies": [a.to_dict() for a in self.trace_anomalies],
            "system_anomalies": [a.to_dict() for a in self.system_anomalies],
            "process_anomalies": [a.to_dict() for a in self.process_anomalies],
            "unified_anomalies": [a.to_dict() for a in self.unified_anomalies],
            "cross_source_correlations": self.cross_source_correlations,
            "total_anomalies": self.total_anomalies,
            "severity_summary": self.severity_summary,
            "affected_hosts": self.affected_hosts
        }


class HybridDetectionEngine:
    """
    Hybrid detection engine that runs anomaly detection per source
    and merges results with cross-source correlation.
    """
    
    # Source-specific detection thresholds
    THRESHOLDS = {
        AnomalySource.TRACES: {
            # Latency metrics
            "latency_avg_ms": {"zscore": 3.0, "min_deviation_pct": 50},
            "latency_p95_ms": {"zscore": 3.0, "min_deviation_pct": 50},
            "latency_p99_ms": {"zscore": 3.0, "min_deviation_pct": 50},
            "latency_max_ms": {"zscore": 3.0, "min_deviation_pct": 100},
            
            # Error metrics
            "error_rate": {"zscore": 3.0, "min_deviation_pct": 100},
            "error_count": {"zscore": 3.0, "min_deviation_pct": 100},
            
            # Throughput
            "throughput_avg_ms": {"zscore": 3.0, "min_deviation_pct": 30},
            
            # Database metrics
            "db_avg_ms": {"zscore": 3.0, "min_deviation_pct": 50},
            "db_p95_ms": {"zscore": 3.0, "min_deviation_pct": 50},
            "db_error_rate": {"zscore": 3.0, "min_deviation_pct": 100},
            
            # External metrics
            "external_avg_ms": {"zscore": 3.0, "min_deviation_pct": 50},
            "external_p99_ms": {"zscore": 3.0, "min_deviation_pct": 50},
            "external_error_rate": {"zscore": 3.0, "min_deviation_pct": 100},
        },
        AnomalySource.SYSTEM: {
            # CPU
            "cpu_total_pct_avg": {"zscore": 2.5, "min_deviation_pct": 30},
            "cpu_total_pct_max": {"zscore": 2.5, "min_deviation_pct": 30},
            
            # Memory
            "memory_actual_used_pct_avg": {"zscore": 2.5, "min_deviation_pct": 15},
            "memory_actual_used_pct_max": {"zscore": 2.5, "min_deviation_pct": 15},
            
            # Swap
            "swap_used_pct_avg": {"zscore": 2.0, "min_deviation_pct": 50},
            
            # Disk I/O
            "diskio_io_time_ms": {"zscore": 3.0, "min_deviation_pct": 100},
            
            # Filesystem
            "filesystem_used_pct_avg": {"zscore": 2.0, "min_deviation_pct": 10},
            
            # Network errors
            "network_in_errors": {"zscore": 3.0, "min_deviation_pct": 200},
            "network_out_errors": {"zscore": 3.0, "min_deviation_pct": 200},
            
            # Zombie processes
            "process_zombie": {"zscore": 2.0, "min_deviation_pct": 100},
        },
        AnomalySource.PROCESS: {
            # CPU per process
            "cpu_pct_max": {"zscore": 3.0, "min_deviation_pct": 50},
            
            # Memory per process
            "memory_rss_pct_max": {"zscore": 3.0, "min_deviation_pct": 30},
            
            # File descriptors
            "fd_open_max": {"zscore": 3.0, "min_deviation_pct": 50},
            
            # Threads
            "num_threads_max": {"zscore": 3.0, "min_deviation_pct": 50},
        }
    }
    
    # Severity thresholds
    SEVERITY_THRESHOLDS = {
        "CRITICAL": {"score": 2.5, "zscore": 50},
        "HIGH": {"score": 2.0, "zscore": 25},
        "MEDIUM": {"score": 1.5, "zscore": 10},
        "LOW": {"score": 1.0, "zscore": 5}
    }
    
    def __init__(self, baseline_window_hours: int = 20, anomaly_window_buckets: int = 20):
        """
        Initialize hybrid detection engine.
        
        Args:
            baseline_window_hours: Hours to use for baseline calculation
            anomaly_window_buckets: Number of recent buckets to check for anomalies
        """
        self.baseline_window_hours = baseline_window_hours
        self.anomaly_window_buckets = anomaly_window_buckets
    
    def detect(
        self,
        traces_data: List[Dict[str, Any]],
        system_data: List[Dict[str, Any]],
        process_data: Optional[List[Dict[str, Any]]] = None,
        app_id: str = ""
    ) -> HybridDetectionResult:
        """
        Run hybrid detection across all sources.
        
        Args:
            traces_data: APM traces data with host_hostnames
            system_data: System metrics data by hostname
            process_data: Process metrics data by hostname (optional)
            app_id: Application identifier
        
        Returns:
            HybridDetectionResult with per-source and unified anomalies
        """
        result = HybridDetectionResult(
            app_id=app_id,
            detection_time=datetime.now().isoformat()
        )
        
        # Extract hostnames from traces
        all_hostnames = set()
        for trace in traces_data:
            hosts = trace.get("host_hostnames", [])
            if isinstance(hosts, str):
                hosts = [hosts]
            all_hostnames.update(hosts)
        
        result.affected_hosts = list(all_hostnames)
        
        # 1. Detect trace anomalies
        trace_df = pd.DataFrame(traces_data) if traces_data else pd.DataFrame()
        if not trace_df.empty:
            result.trace_anomalies = self._detect_source_anomalies(
                trace_df, AnomalySource.TRACES, traces_data
            )
        
        # 2. Detect system anomalies (per host, then aggregate)
        system_df = pd.DataFrame(system_data) if system_data else pd.DataFrame()
        if not system_df.empty:
            result.system_anomalies = self._detect_source_anomalies(
                system_df, AnomalySource.SYSTEM, system_data
            )
        
        # 3. Detect process anomalies
        if process_data:
            process_df = pd.DataFrame(process_data)
            if not process_df.empty:
                result.process_anomalies = self._detect_source_anomalies(
                    process_df, AnomalySource.PROCESS, process_data
                )
        
        # 4. Merge into unified list
        result.unified_anomalies = self._merge_anomalies(
            result.trace_anomalies,
            result.system_anomalies,
            result.process_anomalies
        )
        
        # 5. Detect cross-source correlations (noisy neighbor)
        result.cross_source_correlations = self._detect_cross_source(
            result.trace_anomalies,
            result.system_anomalies,
            result.process_anomalies,
            all_hostnames
        )
        
        # 6. Compute summary
        result.total_anomalies = len(result.unified_anomalies)
        result.severity_summary = {
            "CRITICAL": sum(1 for a in result.unified_anomalies if a.severity == "CRITICAL"),
            "HIGH": sum(1 for a in result.unified_anomalies if a.severity == "HIGH"),
            "MEDIUM": sum(1 for a in result.unified_anomalies if a.severity == "MEDIUM"),
            "LOW": sum(1 for a in result.unified_anomalies if a.severity == "LOW"),
        }
        
        return result
    
    def _detect_source_anomalies(
        self,
        df: pd.DataFrame,
        source: AnomalySource,
        raw_data: List[Dict[str, Any]]
    ) -> List[SourceAnomaly]:
        """Detect anomalies for a specific source."""
        anomalies = []
        thresholds = self.THRESHOLDS.get(source, {})
        
        # Get metrics to analyze
        metrics = [col for col in df.columns if col in thresholds]
        
        for metric in metrics:
            if metric not in df.columns:
                continue
            
            values = df[metric].dropna().values
            if len(values) < 10:  # Need enough data
                continue
            
            # Calculate baseline from first N buckets
            baseline_size = int(len(values) * 0.8)  # 80% for baseline
            baseline_values = values[:baseline_size]
            anomaly_values = values[baseline_size:]
            
            if len(baseline_values) < 5 or len(anomaly_values) < 1:
                continue
            
            baseline_mean = np.mean(baseline_values)
            baseline_std = np.std(baseline_values)
            
            if baseline_std == 0:
                baseline_std = 0.01  # Avoid division by zero
            
            # Check for anomalies in recent window
            for i, val in enumerate(anomaly_values):
                z_score = abs(val - baseline_mean) / baseline_std
                deviation_pct = abs(val - baseline_mean) / baseline_mean * 100 if baseline_mean != 0 else 0
                
                threshold = thresholds.get(metric, {})
                min_zscore = threshold.get("zscore", 3.0)
                min_deviation = threshold.get("min_deviation_pct", 50)
                
                if z_score >= min_zscore and deviation_pct >= min_deviation:
                    # Calculate severity
                    severity = self._calculate_severity(z_score, deviation_pct)
                    
                    # Calculate score
                    score = self._calculate_score(z_score, deviation_pct)
                    
                    # Extract hostnames
                    hostnames = []
                    if raw_data:
                        for d in raw_data:
                            if "host_hostnames" in d:
                                h = d["host_hostnames"]
                                hostnames.extend(h if isinstance(h, list) else [h])
                            elif "hostname" in d:
                                hostnames.append(d["hostname"])
                    
                    anomaly = SourceAnomaly(
                        rank=0,  # Will be set during merge
                        metric=metric,
                        source=source,
                        severity=severity,
                        score=score,
                        z_score_max=z_score,
                        deviation_pct=deviation_pct,
                        baseline={"mean": baseline_mean, "std": baseline_std},
                        observed={"avg": np.mean(anomaly_values), "max": np.max(anomaly_values)},
                        window={"start_bucket": baseline_size, "end_bucket": len(values) - 1},
                        hostnames=list(set(hostnames))
                    )
                    anomalies.append(anomaly)
                    break  # One anomaly per metric
        
        return anomalies
    
    def _calculate_severity(self, z_score: float, deviation_pct: float) -> str:
        """Calculate severity based on z-score and deviation."""
        if z_score >= 50 or deviation_pct >= 500:
            return "CRITICAL"
        elif z_score >= 25 or deviation_pct >= 200:
            return "HIGH"
        elif z_score >= 10 or deviation_pct >= 100:
            return "MEDIUM"
        else:
            return "LOW"
    
    def _calculate_score(self, z_score: float, deviation_pct: float) -> float:
        """Calculate normalized anomaly score (0-3 range)."""
        z_component = min(z_score / 30, 1.5)
        dev_component = min(deviation_pct / 300, 1.5)
        return round(z_component + dev_component, 3)
    
    def _merge_anomalies(
        self,
        trace_anomalies: List[SourceAnomaly],
        system_anomalies: List[SourceAnomaly],
        process_anomalies: List[SourceAnomaly]
    ) -> List[SourceAnomaly]:
        """Merge and rank anomalies from all sources."""
        all_anomalies = trace_anomalies + system_anomalies + process_anomalies
        
        # Sort by score descending
        all_anomalies.sort(key=lambda a: a.score, reverse=True)
        
        # Assign ranks
        for i, anomaly in enumerate(all_anomalies, 1):
            anomaly.rank = i
        
        return all_anomalies
    
    def _detect_cross_source(
        self,
        trace_anomalies: List[SourceAnomaly],
        system_anomalies: List[SourceAnomaly],
        process_anomalies: List[SourceAnomaly],
        all_hostnames: set
    ) -> List[Dict[str, Any]]:
        """
        Detect cross-source correlations (noisy neighbor scenarios).
        
        Example: If system CPU is high on a host AND trace latency is high
        for services on that host, flag as potential noisy neighbor.
        """
        correlations = []
        
        # Get hosts with system issues
        system_issue_hosts = set()
        for anomaly in system_anomalies:
            if anomaly.severity in ["CRITICAL", "HIGH"]:
                system_issue_hosts.update(anomaly.hostnames)
        
        # Check if trace anomalies correlate with system issues
        for trace_anomaly in trace_anomalies:
            trace_hosts = set(trace_anomaly.hostnames)
            overlapping_hosts = trace_hosts.intersection(system_issue_hosts)
            
            if overlapping_hosts:
                # Find the system anomaly for this host
                for sys_anomaly in system_anomalies:
                    if set(sys_anomaly.hostnames).intersection(overlapping_hosts):
                        correlations.append({
                            "type": "noisy_neighbor",
                            "description": f"System issue ({sys_anomaly.metric}) may be impacting {trace_anomaly.metric}",
                            "affected_hosts": list(overlapping_hosts),
                            "system_anomaly": {
                                "metric": sys_anomaly.metric,
                                "severity": sys_anomaly.severity,
                                "deviation_pct": sys_anomaly.deviation_pct
                            },
                            "trace_anomaly": {
                                "metric": trace_anomaly.metric,
                                "severity": trace_anomaly.severity,
                                "deviation_pct": trace_anomaly.deviation_pct
                            },
                            "confidence": 0.75 if sys_anomaly.severity == "CRITICAL" else 0.5
                        })
        
        # Check process anomalies affecting traces
        process_issue_hosts = set()
        for anomaly in process_anomalies:
            if anomaly.severity in ["CRITICAL", "HIGH"]:
                process_issue_hosts.update(anomaly.hostnames)
        
        for trace_anomaly in trace_anomalies:
            trace_hosts = set(trace_anomaly.hostnames)
            overlapping_hosts = trace_hosts.intersection(process_issue_hosts)
            
            if overlapping_hosts:
                for proc_anomaly in process_anomalies:
                    if set(proc_anomaly.hostnames).intersection(overlapping_hosts):
                        correlations.append({
                            "type": "process_impact",
                            "description": f"Process issue ({proc_anomaly.metric}) may be impacting {trace_anomaly.metric}",
                            "affected_hosts": list(overlapping_hosts),
                            "process_anomaly": {
                                "metric": proc_anomaly.metric,
                                "severity": proc_anomaly.severity,
                                "deviation_pct": proc_anomaly.deviation_pct
                            },
                            "trace_anomaly": {
                                "metric": trace_anomaly.metric,
                                "severity": trace_anomaly.severity,
                                "deviation_pct": trace_anomaly.deviation_pct
                            },
                            "confidence": 0.70
                        })
        
        return correlations
