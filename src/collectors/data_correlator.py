"""
Data Correlator - Joins data across sources using host_hostnames.

This module handles the correlation of:
- Elastic Traces (by host_hostnames list)
- Elastic Process Metrics (by hostname)
- Elastic System Metrics (by hostname)

The join logic handles the fact that host_hostnames in traces is a LIST,
allowing traces to be associated with multiple hosts.
"""
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
import pandas as pd


@dataclass
class CorrelatedData:
    """
    Correlated data from all sources for a single time bucket.
    
    Traces are joined with system/process metrics using hostname.
    """
    timestamp: str
    app_id: str
    
    # Service-level trace data
    trace_data: Optional[Dict[str, Any]] = None
    
    # Host-level data (keyed by hostname)
    system_metrics: Dict[str, Dict] = field(default_factory=dict)
    process_metrics: Dict[str, List[Dict]] = field(default_factory=dict)
    
    # Hosts associated with this trace
    hosts: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "timestamp": self.timestamp,
            "app_id": self.app_id,
            "trace_data": self.trace_data,
            "hosts": self.hosts,
            "system_metrics": self.system_metrics,
            "process_metrics": self.process_metrics,
        }


class DataCorrelator:
    """
    Correlates data from multiple sources using hostname as join key.
    
    Key Features:
    - Handles host_hostnames as a list in trace data
    - Aggregates system metrics across all associated hosts
    - Flattens correlated data for anomaly detection
    """
    
    def __init__(self, app_id: str):
        """
        Initialize Data Correlator.
        
        Args:
            app_id: Application identifier for filtering
        """
        self.app_id = app_id
    
    def correlate(
        self,
        traces_data: List[Dict[str, Any]],
        system_data: List[Dict[str, Any]],
        process_data: Optional[List[Dict[str, Any]]] = None
    ) -> List[CorrelatedData]:
        """
        Correlate trace data with system and process metrics.
        
        Join Logic:
        - traces.host_hostnames (list) → system.hostname
        - traces.host_hostnames (list) → process.hostname
        
        Args:
            traces_data: List of trace data points with host_hostnames
            system_data: List of system metric data points
            process_data: Optional list of process metric data points
            
        Returns:
            List of CorrelatedData objects
        """
        # Index system data by (timestamp, hostname)
        system_index = {}
        for s in system_data:
            key = (s.get("timestamp"), s.get("hostname"))
            system_index[key] = s
        
        # Index process data by (timestamp, hostname)
        process_index = {}
        if process_data:
            for p in process_data:
                key = (p.get("timestamp"), p.get("hostname"))
                if key not in process_index:
                    process_index[key] = []
                process_index[key].append(p)
        
        # Correlate traces with system/process data
        results = []
        for trace in traces_data:
            timestamp = trace.get("timestamp")
            hosts = trace.get("host_hostnames", [])
            
            # Ensure hosts is a list
            if isinstance(hosts, str):
                hosts = [hosts]
            
            correlated = CorrelatedData(
                timestamp=timestamp,
                app_id=self.app_id,
                trace_data=trace,
                hosts=hosts
            )
            
            # Join system metrics for all associated hosts
            for hostname in hosts:
                key = (timestamp, hostname)
                if key in system_index:
                    correlated.system_metrics[hostname] = system_index[key]
                if key in process_index:
                    correlated.process_metrics[hostname] = process_index[key]
            
            results.append(correlated)
        
        return results
    
    def flatten_for_detection(
        self,
        correlated_data: List[CorrelatedData]
    ) -> List[Dict[str, Any]]:
        """
        Flatten correlated data into detection-ready format.
        
        Aggregates system metrics across all hosts and combines with trace data.
        
        Args:
            correlated_data: List of CorrelatedData objects
            
        Returns:
            List of flattened data points ready for anomaly detection
        """
        results = []
        
        for cd in correlated_data:
            flat = {
                "timestamp": cd.timestamp,
                "app_id": cd.app_id,
                "host_count": len(cd.hosts),
            }
            
            # Copy trace data with prefix
            if cd.trace_data:
                for key, value in cd.trace_data.items():
                    if key not in ["timestamp", "app_id", "host_hostnames"]:
                        flat[key] = value
            
            # Aggregate system metrics across hosts (avg for metrics)
            if cd.system_metrics:
                system_aggregated = self._aggregate_system_metrics(cd.system_metrics)
                flat.update(system_aggregated)
            
            # Aggregate process metrics (sum for counts, avg for percentages)
            if cd.process_metrics:
                process_aggregated = self._aggregate_process_metrics(cd.process_metrics)
                flat.update(process_aggregated)
            
            results.append(flat)
        
        return results
    
    def _aggregate_system_metrics(
        self,
        system_metrics: Dict[str, Dict]
    ) -> Dict[str, Any]:
        """
        Aggregate system metrics across multiple hosts.
        
        - CPU/Memory percentages: average
        - Bytes/Counts: sum
        - Totals: max
        """
        if not system_metrics:
            return {}
        
        aggregated = {}
        host_count = len(system_metrics)
        
        # Fields to average (percentages)
        avg_fields = [
            "cpu_total_pct_avg", "cpu_total_pct_p95", "cpu_total_pct_max", "cpu_total_pct_p99",
            "cpu_user_pct_avg", "cpu_system_pct_avg",
            "memory_actual_used_pct_avg", "memory_actual_used_pct_p95", "memory_actual_used_pct_max",
            "swap_used_pct_avg", "swap_used_pct_p95", "swap_used_pct_max",
            "filesystem_used_pct_avg"
        ]
        
        # Fields to sum (bytes/counts)
        sum_fields = [
            "diskio_read_bytes", "diskio_write_bytes", "diskio_read_count", "diskio_write_count",
            "diskio_io_time_ms",
            "network_in_bytes", "network_out_bytes", "network_in_packets", "network_out_packets",
            "network_in_errors", "network_out_errors",
            "process_total", "process_zombie"
        ]
        
        # Fields to max (totals/cores)
        max_fields = [
            "cpu_cores", "memory_total_bytes", "swap_total",
            "filesystem_total_bytes", "filesystem_available_bytes"
        ]
        
        for field in avg_fields:
            values = [m.get(field, 0) for m in system_metrics.values() if m.get(field) is not None]
            if values:
                aggregated[f"sys_{field}"] = sum(values) / len(values)
        
        for field in sum_fields:
            values = [m.get(field, 0) for m in system_metrics.values() if m.get(field) is not None]
            aggregated[f"sys_{field}"] = sum(values)
        
        for field in max_fields:
            values = [m.get(field, 0) for m in system_metrics.values() if m.get(field) is not None]
            aggregated[f"sys_{field}"] = max(values) if values else 0
        
        return aggregated
    
    def _aggregate_process_metrics(
        self,
        process_metrics: Dict[str, List[Dict]]
    ) -> Dict[str, Any]:
        """
        Aggregate process metrics across multiple hosts and processes.
        
        For RCA, we're typically interested in:
        - Total process count
        - Max CPU/memory usage across processes
        - FD limit warnings
        """
        if not process_metrics:
            return {}
        
        all_processes = []
        for host_processes in process_metrics.values():
            all_processes.extend(host_processes)
        
        if not all_processes:
            return {}
        
        aggregated = {
            "proc_count": len(all_processes),
            "proc_cpu_pct_max": max(p.get("cpu_pct_max", 0) for p in all_processes),
            "proc_memory_rss_pct_max": max(p.get("memory_rss_pct_max", 0) for p in all_processes),
            "proc_fd_open_max": max(p.get("fd_open_max", 0) for p in all_processes),
            "proc_num_threads_max": max(p.get("num_threads_max", 0) for p in all_processes),
        }
        
        # Check for FD exhaustion risk
        fd_limits = [p.get("fd_limit_soft", 0) for p in all_processes if p.get("fd_limit_soft")]
        if fd_limits:
            min_limit = min(fd_limits)
            aggregated["proc_fd_limit_soft"] = min_limit
            aggregated["proc_fd_usage_pct"] = (aggregated["proc_fd_open_max"] / min_limit * 100) if min_limit > 0 else 0
        
        return aggregated
    
    def to_dataframe(
        self,
        flattened_data: List[Dict[str, Any]]
    ) -> pd.DataFrame:
        """Convert flattened data to pandas DataFrame."""
        if not flattened_data:
            return pd.DataFrame()
        
        df = pd.DataFrame(flattened_data)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        return df
