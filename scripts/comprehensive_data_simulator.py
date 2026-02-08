"""
Comprehensive Data Simulation for Robocop RCA Pipeline.

Generates simulation data for all 143 fields across:
- Elastic Traces (32 fields)
- Elastic System (64 fields)  
- Elastic Process (47 fields)

Scenarios:
1. db_connection_exhaustion - DB latency spike with connection pool issues
2. downstream_timeout - External service timeout causing cascade
3. memory_exhaustion - OOM / GC pressure causing latency
4. cpu_saturation - CPU spike causing across-the-board slowdown
5. disk_io_saturation - Disk I/O causing DB and latency issues
6. noisy_neighbor - Another service on same host causing resource contention
7. fd_exhaustion - File descriptor exhaustion
8. normal - Healthy baseline data
"""
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import json
import os
import random
import math


class ComprehensiveDataSimulator:
    """
    Generates realistic simulation data for all data sources.
    
    Features:
    - 96 time buckets (24 hours @ 15-min intervals)
    - Baseline period (first 76 buckets = ~19 hours)
    - Anomaly window (buckets 76-91 = ~4 hours)
    - Aftermath (buckets 92-95 = ~1 hour)
    - Multiple hosts per service (for noisy neighbor scenarios)
    """
    
    def __init__(
        self,
        app_id: str = "ROBOCOP_TEST",
        service_name: str = "order-service",
        hostnames: Optional[List[str]] = None,
        bucket_count: int = 96,
        anomaly_start_bucket: int = 76
    ):
        """
        Initialize simulator.
        
        Args:
            app_id: Application identifier
            service_name: Primary service name
            hostnames: List of hostnames for this service
            bucket_count: Total number of 15-min buckets (default 96 = 24 hours)
            anomaly_start_bucket: Bucket where anomaly begins
        """
        self.app_id = app_id
        self.service_name = service_name
        self.hostnames = hostnames or ["host-app-01", "host-app-02"]
        self.bucket_count = bucket_count
        self.anomaly_start = anomaly_start_bucket
        self.anomaly_end = anomaly_start_bucket + 15
        
        # Noisy neighbor configuration
        self.noisy_neighbor_service = "batch-processor"
        self.noisy_neighbor_host = self.hostnames[0]  # Same host as primary
        
        # Base timestamp (24 hours ago)
        self.base_time = datetime.now() - timedelta(hours=24)
    
    def generate_all(self, scenario: str = "normal") -> Dict[str, List[Dict]]:
        """
        Generate all simulation data for a scenario.
        
        Args:
            scenario: One of the defined scenarios
            
        Returns:
            Dictionary with traces, system, process, alerts data
        """
        traces = self._generate_traces(scenario)
        system = self._generate_system(scenario)
        process = self._generate_process(scenario)
        alerts = self._generate_alerts(scenario)
        
        return {
            "traces": traces,
            "system": system,
            "process": process,
            "alerts": alerts
        }
    
    def _get_bucket_timestamp(self, bucket: int) -> str:
        """Get ISO timestamp for a bucket."""
        ts = self.base_time + timedelta(minutes=bucket * 15)
        return ts.isoformat()
    
    def _is_anomaly_window(self, bucket: int) -> bool:
        """Check if bucket is in anomaly window."""
        return self.anomaly_start <= bucket < self.anomaly_end
    
    def _add_noise(self, value: float, pct: float = 5) -> float:
        """Add random noise to a value."""
        return value * (1 + random.uniform(-pct/100, pct/100))
    
    # ==========================================
    # TRACES GENERATION (32 fields)
    # ==========================================
    
    def _generate_traces(self, scenario: str) -> List[Dict]:
        """Generate APM traces data (32 fields)."""
        data = []
        
        # Baseline values
        base = {
            "latency_avg_ms": 150,
            "latency_p95_ms": 250,
            "latency_max_ms": 500,
            "latency_p99_ms": 400,
            "throughput_avg_ms": 100,
            "throughput_p95_ms": 120,
            "throughput_max_ms": 150,
            "throughput_p99_ms": 140,
            "error_count": 2,
            "error_rate": 0.5,
            "total_transactions": 400,
            "external_call_count": 50,
            "external_avg_ms": 80,
            "external_p95_ms": 120,
            "external_max_ms": 200,
            "external_p99_ms": 180,
            "external_error_count": 1,
            "external_error_rate": 0.2,
            "db_query_count": 200,
            "db_avg_ms": 20,
            "db_p95_ms": 40,
            "db_max_ms": 100,
            "db_p99": 80,
            "db_error_count": 0,
            "db_error_rate": 0.0,
        }
        
        for bucket in range(self.bucket_count):
            is_anomaly = self._is_anomaly_window(bucket)
            
            # Apply scenario-specific modifications
            m = self._get_trace_multipliers(scenario, is_anomaly, bucket)
            
            point = {
                "timestamp": self._get_bucket_timestamp(bucket),
                "service_name": self.service_name,
                "app_id": self.app_id,
                "host_hostnames": self.hostnames.copy(),
                
                # Latency
                "latency_avg_ms": self._add_noise(base["latency_avg_ms"] * m.get("latency", 1)),
                "latency_p95_ms": self._add_noise(base["latency_p95_ms"] * m.get("latency", 1)),
                "latency_max_ms": self._add_noise(base["latency_max_ms"] * m.get("latency", 1)),
                "latency_p99_ms": self._add_noise(base["latency_p99_ms"] * m.get("latency", 1)),
                
                # Throughput (inversely affected by latency issues)
                "throughput_avg_ms": self._add_noise(base["throughput_avg_ms"] * m.get("throughput", 1)),
                "throughput_p95_ms": self._add_noise(base["throughput_p95_ms"] * m.get("throughput", 1)),
                "throughput_max_ms": self._add_noise(base["throughput_max_ms"] * m.get("throughput", 1)),
                "throughput_p99_ms": self._add_noise(base["throughput_p99_ms"] * m.get("throughput", 1)),
                "total_transactions": int(base["total_transactions"] * m.get("throughput", 1)),
                
                # Errors
                "error_count": int(base["error_count"] * m.get("errors", 1)),
                "error_rate": self._add_noise(base["error_rate"] * m.get("errors", 1)),
                
                # External calls
                "external_call_count": int(base["external_call_count"] * m.get("external_count", 1)),
                "external_avg_ms": self._add_noise(base["external_avg_ms"] * m.get("external_latency", 1)),
                "external_p95_ms": self._add_noise(base["external_p95_ms"] * m.get("external_latency", 1)),
                "external_max_ms": self._add_noise(base["external_max_ms"] * m.get("external_latency", 1)),
                "external_p99_ms": self._add_noise(base["external_p99_ms"] * m.get("external_latency", 1)),
                "external_error_count": int(base["external_error_count"] * m.get("external_errors", 1)),
                "external_error_rate": self._add_noise(base["external_error_rate"] * m.get("external_errors", 1)),
                "external_destinations": ["payment-service", "inventory-service"],
                
                # Database
                "db_query_count": int(base["db_query_count"] * m.get("db_count", 1)),
                "db_avg_ms": self._add_noise(base["db_avg_ms"] * m.get("db_latency", 1)),
                "db_p95_ms": self._add_noise(base["db_p95_ms"] * m.get("db_latency", 1)),
                "db_max_ms": self._add_noise(base["db_max_ms"] * m.get("db_latency", 1)),
                "db_p99": self._add_noise(base["db_p99"] * m.get("db_latency", 1)),
                "db_error_count": int(base["db_error_count"] + m.get("db_errors", 0)),
                "db_error_rate": self._add_noise(base["db_error_rate"] + m.get("db_error_rate", 0)),
                "db_types": ["postgresql"],
                "db_instances": ["orders-db-primary"],
            }
            data.append(point)
        
        return data
    
    def _get_trace_multipliers(self, scenario: str, is_anomaly: bool, bucket: int) -> Dict[str, float]:
        """Get multipliers for trace metrics based on scenario."""
        if not is_anomaly:
            return {}
        
        # Ramp up factor within anomaly window
        progress = (bucket - self.anomaly_start) / (self.anomaly_end - self.anomaly_start)
        ramp = 1 + progress * 0.3  # Gradually increase
        
        scenarios = {
            "db_connection_exhaustion": {
                "latency": 3.5 * ramp,
                "throughput": 0.5,
                "errors": 15 * ramp,
                "db_latency": 8.0 * ramp,
                "db_errors": 10,
                "db_error_rate": 15.0,
            },
            "downstream_timeout": {
                "latency": 4.0 * ramp,
                "throughput": 0.4,
                "errors": 20 * ramp,
                "external_latency": 10.0 * ramp,
                "external_errors": 25 * ramp,
            },
            "memory_exhaustion": {
                "latency": 5.0 * ramp,  # GC pauses
                "throughput": 0.3,
                "errors": 10 * ramp,
            },
            "cpu_saturation": {
                "latency": 3.0 * ramp,
                "throughput": 0.5,
                "errors": 5 * ramp,
            },
            "disk_io_saturation": {
                "latency": 2.5 * ramp,
                "db_latency": 6.0 * ramp,
                "errors": 8 * ramp,
            },
            "noisy_neighbor": {
                "latency": 2.5 * ramp,
                "throughput": 0.6,
                "errors": 5 * ramp,
            },
            "fd_exhaustion": {
                "latency": 2.0 * ramp,
                "errors": 30 * ramp,
                "external_errors": 20 * ramp,
            },
        }
        return scenarios.get(scenario, {})
    
    # ==========================================
    # SYSTEM METRICS GENERATION (64 fields)
    # ==========================================
    
    def _generate_system(self, scenario: str) -> List[Dict]:
        """Generate system metrics data (64 fields)."""
        data = []
        
        base = {
            "cpu_total_pct_avg": 35, "cpu_total_pct_p95": 45, "cpu_total_pct_max": 55, "cpu_total_pct_p99": 50,
            "cpu_user_pct_avg": 25, "cpu_user_pct_p95": 35, "cpu_user_pct_max": 45, "cpu_user_pct_p99": 40,
            "cpu_system_pct_avg": 10, "cpu_system_pct_p95": 15, "cpu_system_pct_max": 20, "cpu_system_pct_p99": 18,
            "cpu_cores": 8,
            "memory_total_bytes": 17179869184,  # 16 GB
            "memory_used_bytes_avg": 10737418240, "memory_used_bytes_p95": 11811160064, "memory_used_bytes_max": 12884901888, "memory_used_bytes_p99": 12348030976,
            "memory_free_bytes_avg": 6442450944, "memory_free_bytes_p95": 5368709120, "memory_free_bytes_max": 4294967296, "memory_free_bytes_p99": 4831838208,
            "memory_actual_used_bytes_avg": 10737418240, "memory_actual_used_bytes_p95": 11811160064, "memory_actual_used_bytes_max": 12884901888, "memory_actual_used_bytes_p99": 12348030976,
            "memory_actual_used_pct_avg": 62, "memory_actual_used_pct_p95": 69, "memory_actual_used_pct_max": 75, "memory_actual_used_pct_p99": 72,
            "swap_total": 4294967296,  # 4 GB
            "swap_used_bytes_avg": 214748364, "swap_used_bytes_p95": 322122547, "swap_used_bytes_max": 429496729, "swap_used_bytes_p99": 386547056,
            "swap_used_pct_avg": 5, "swap_used_pct_p95": 7.5, "swap_used_pct_max": 10, "swap_used_pct_p99": 9,
            "swap_free_avg": 4080218931, "swap_free_p95": 3972844749, "swap_free_max": 3865470566, "swap_free_p99": 3908419739,
            "diskio_read_bytes": 52428800, "diskio_write_bytes": 104857600, "diskio_read_count": 1000, "diskio_write_count": 2000,
            "diskio_io_time_ms": 500,
            "filesystem_total_bytes": 107374182400,  # 100 GB
            "filesystem_used_bytes": 53687091200, "filesystem_used_pct_avg": 50,
            "filesystem_available_bytes": 53687091200, "filesystem_free_bytes": 53687091200,
            "network_in_bytes": 104857600, "network_out_bytes": 52428800, "network_in_packets": 100000, "network_out_packets": 50000,
            "network_in_errors": 0, "network_out_errors": 0,
            "process_total": 150, "process_running": 5, "process_sleeping": 140, "process_stopped": 0, "process_zombie": 0,
        }
        
        for hostname in self.hostnames:
            for bucket in range(self.bucket_count):
                is_anomaly = self._is_anomaly_window(bucket)
                
                # Apply scenario-specific modifications
                m = self._get_system_multipliers(scenario, is_anomaly, bucket, hostname)
                
                point = {
                    "timestamp": self._get_bucket_timestamp(bucket),
                    "hostname": hostname,
                    "app_id": self.app_id,
                    
                    # CPU
                    "cpu_total_pct_avg": min(100, self._add_noise(base["cpu_total_pct_avg"] * m.get("cpu", 1))),
                    "cpu_total_pct_p95": min(100, self._add_noise(base["cpu_total_pct_p95"] * m.get("cpu", 1))),
                    "cpu_total_pct_max": min(100, self._add_noise(base["cpu_total_pct_max"] * m.get("cpu", 1))),
                    "cpu_total_pct_p99": min(100, self._add_noise(base["cpu_total_pct_p99"] * m.get("cpu", 1))),
                    "cpu_user_pct_avg": min(100, self._add_noise(base["cpu_user_pct_avg"] * m.get("cpu", 1))),
                    "cpu_user_pct_p95": min(100, self._add_noise(base["cpu_user_pct_p95"] * m.get("cpu", 1))),
                    "cpu_user_pct_max": min(100, self._add_noise(base["cpu_user_pct_max"] * m.get("cpu", 1))),
                    "cpu_user_pct_p99": min(100, self._add_noise(base["cpu_user_pct_p99"] * m.get("cpu", 1))),
                    "cpu_system_pct_avg": min(100, self._add_noise(base["cpu_system_pct_avg"] * m.get("cpu_sys", 1))),
                    "cpu_system_pct_p95": min(100, self._add_noise(base["cpu_system_pct_p95"] * m.get("cpu_sys", 1))),
                    "cpu_system_pct_max": min(100, self._add_noise(base["cpu_system_pct_max"] * m.get("cpu_sys", 1))),
                    "cpu_system_pct_p99": min(100, self._add_noise(base["cpu_system_pct_p99"] * m.get("cpu_sys", 1))),
                    "cpu_cores": base["cpu_cores"],
                    
                    # Memory
                    "memory_total_bytes": base["memory_total_bytes"],
                    "memory_used_bytes_avg": int(base["memory_used_bytes_avg"] * m.get("memory", 1)),
                    "memory_used_bytes_p95": int(base["memory_used_bytes_p95"] * m.get("memory", 1)),
                    "memory_used_bytes_max": int(base["memory_used_bytes_max"] * m.get("memory", 1)),
                    "memory_used_bytes_p99": int(base["memory_used_bytes_p99"] * m.get("memory", 1)),
                    "memory_free_bytes_avg": int(base["memory_free_bytes_avg"] / m.get("memory", 1)),
                    "memory_free_bytes_p95": int(base["memory_free_bytes_p95"] / m.get("memory", 1)),
                    "memory_free_bytes_max": int(base["memory_free_bytes_max"] / m.get("memory", 1)),
                    "memory_free_bytes_p99": int(base["memory_free_bytes_p99"] / m.get("memory", 1)),
                    "memory_actual_used_bytes_avg": int(base["memory_actual_used_bytes_avg"] * m.get("memory", 1)),
                    "memory_actual_used_bytes_p95": int(base["memory_actual_used_bytes_p95"] * m.get("memory", 1)),
                    "memory_actual_used_bytes_max": int(base["memory_actual_used_bytes_max"] * m.get("memory", 1)),
                    "memory_actual_used_bytes_p99": int(base["memory_actual_used_bytes_p99"] * m.get("memory", 1)),
                    "memory_actual_used_pct_avg": min(100, self._add_noise(base["memory_actual_used_pct_avg"] * m.get("memory", 1))),
                    "memory_actual_used_pct_p95": min(100, self._add_noise(base["memory_actual_used_pct_p95"] * m.get("memory", 1))),
                    "memory_actual_used_pct_max": min(100, self._add_noise(base["memory_actual_used_pct_max"] * m.get("memory", 1))),
                    "memory_actual_used_pct_p99": min(100, self._add_noise(base["memory_actual_used_pct_p99"] * m.get("memory", 1))),
                    
                    # Swap
                    "swap_total": base["swap_total"],
                    "swap_used_bytes_avg": int(base["swap_used_bytes_avg"] * m.get("swap", 1)),
                    "swap_used_bytes_p95": int(base["swap_used_bytes_p95"] * m.get("swap", 1)),
                    "swap_used_bytes_max": int(base["swap_used_bytes_max"] * m.get("swap", 1)),
                    "swap_used_bytes_p99": int(base["swap_used_bytes_p99"] * m.get("swap", 1)),
                    "swap_used_pct_avg": min(100, self._add_noise(base["swap_used_pct_avg"] * m.get("swap", 1))),
                    "swap_used_pct_p95": min(100, self._add_noise(base["swap_used_pct_p95"] * m.get("swap", 1))),
                    "swap_used_pct_max": min(100, self._add_noise(base["swap_used_pct_max"] * m.get("swap", 1))),
                    "swap_used_pct_p99": min(100, self._add_noise(base["swap_used_pct_p99"] * m.get("swap", 1))),
                    "swap_free_avg": int(base["swap_free_avg"] / m.get("swap", 1)),
                    "swap_free_p95": int(base["swap_free_p95"] / m.get("swap", 1)),
                    "swap_free_max": int(base["swap_free_max"] / m.get("swap", 1)),
                    "swap_free_p99": int(base["swap_free_p99"] / m.get("swap", 1)),
                    
                    # Disk IO
                    "diskio_read_bytes": int(base["diskio_read_bytes"] * m.get("diskio", 1)),
                    "diskio_write_bytes": int(base["diskio_write_bytes"] * m.get("diskio", 1)),
                    "diskio_read_count": int(base["diskio_read_count"] * m.get("diskio", 1)),
                    "diskio_write_count": int(base["diskio_write_count"] * m.get("diskio", 1)),
                    "diskio_io_time_ms": int(base["diskio_io_time_ms"] * m.get("diskio_time", 1)),
                    
                    # Filesystem
                    "filesystem_total_bytes": base["filesystem_total_bytes"],
                    "filesystem_used_bytes": int(base["filesystem_used_bytes"] * m.get("fs_used", 1)),
                    "filesystem_used_pct_avg": min(100, self._add_noise(base["filesystem_used_pct_avg"] * m.get("fs_used", 1))),
                    "filesystem_available_bytes": int(base["filesystem_available_bytes"] / m.get("fs_used", 1)),
                    "filesystem_free_bytes": int(base["filesystem_free_bytes"] / m.get("fs_used", 1)),
                    
                    # Network
                    "network_in_bytes": int(base["network_in_bytes"] * m.get("network", 1)),
                    "network_out_bytes": int(base["network_out_bytes"] * m.get("network", 1)),
                    "network_in_packets": int(base["network_in_packets"] * m.get("network", 1)),
                    "network_out_packets": int(base["network_out_packets"] * m.get("network", 1)),
                    "network_in_errors": int(base["network_in_errors"] + m.get("network_errors", 0)),
                    "network_out_errors": int(base["network_out_errors"] + m.get("network_errors", 0)),
                    
                    # Processes
                    "process_total": int(base["process_total"] * m.get("procs", 1)),
                    "process_running": int(base["process_running"] * m.get("procs", 1)),
                    "process_sleeping": int(base["process_sleeping"]),
                    "process_stopped": int(base["process_stopped"]),
                    "process_zombie": int(base["process_zombie"] + m.get("zombies", 0)),
                }
                data.append(point)
        
        return data
    
    def _get_system_multipliers(self, scenario: str, is_anomaly: bool, bucket: int, hostname: str) -> Dict[str, float]:
        """Get multipliers for system metrics based on scenario."""
        if not is_anomaly:
            return {}
        
        progress = (bucket - self.anomaly_start) / (self.anomaly_end - self.anomaly_start)
        ramp = 1 + progress * 0.3
        
        # For noisy neighbor, only affect the shared host
        if scenario == "noisy_neighbor" and hostname != self.noisy_neighbor_host:
            return {}
        
        scenarios = {
            "db_connection_exhaustion": {},  # No system-level changes
            "downstream_timeout": {},  # No system-level changes
            "memory_exhaustion": {
                "memory": 1.45 * ramp,  # 90%+ memory
                "swap": 12.0 * ramp,  # Heavy swap
            },
            "cpu_saturation": {
                "cpu": 2.5 * ramp,  # 85%+ CPU
                "cpu_sys": 2.0 * ramp,
            },
            "disk_io_saturation": {
                "diskio": 5.0 * ramp,
                "diskio_time": 10.0 * ramp,
            },
            "noisy_neighbor": {
                "cpu": 2.5 * ramp,  # High CPU from noisy neighbor
                "memory": 1.3 * ramp,
            },
            "fd_exhaustion": {},  # Process-level issue
        }
        return scenarios.get(scenario, {})
    
    # ==========================================
    # PROCESS METRICS GENERATION (47 fields)
    # ==========================================
    
    def _generate_process(self, scenario: str) -> List[Dict]:
        """Generate process metrics data (47 fields)."""
        data = []
        
        base = {
            "pid": 12345,
            "process_name": "java",
            "process_cmdline": "java -jar order-service.jar",
            "process_state": "running",
            "user_name": "appuser",
            "cpu_pct_avg": 15, "cpu_pct_p95": 25, "cpu_pct_max": 35, "cpu_pct_p99": 30,
            "cpu_norm_pct_avg": 15, "cpu_norm_pct_p95": 25, "cpu_norm_pct_max": 35, "cpu_norm_pct_p99": 30,
            "memory_size_avg": 2147483648, "memory_size_p95": 2362232012, "memory_size_max": 2576980377, "memory_size_p99": 2469606195,
            "memory_rss_bytes_avg": 1610612736, "memory_rss_bytes_p95": 1771674009, "memory_rss_bytes_max": 1932735283, "memory_rss_bytes_p99": 1852204646,
            "memory_rss_pct_avg": 10, "memory_rss_pct_p95": 11, "memory_rss_pct_max": 12, "memory_rss_pct_p99": 11.5,
            "memory_share_avg": 268435456, "memory_share_p95": 295279001, "memory_share_max": 322122547, "memory_share_p99": 308700774,
            "io_read_bytes": 10485760, "io_write_bytes": 20971520, "io_read_char": 15728640, "io_write_char": 26214400,
            "io_read_ops": 500, "io_write_ops": 1000,
            "fd_open_avg": 200, "fd_open_p95": 250, "fd_open_max": 300, "fd_open_p99": 280,
            "fd_limit_soft": 65536, "fd_limit_hard": 65536,
            "num_threads_avg": 50, "num_threads_p95": 60, "num_threads_max": 70, "num_threads_p99": 65,
        }
        
        for hostname in self.hostnames:
            for bucket in range(self.bucket_count):
                is_anomaly = self._is_anomaly_window(bucket)
                
                m = self._get_process_multipliers(scenario, is_anomaly, bucket, hostname)
                
                point = {
                    "timestamp": self._get_bucket_timestamp(bucket),
                    "hostname": hostname,
                    "app_id": self.app_id,
                    
                    # Core
                    "pid": base["pid"],
                    "process_name": base["process_name"],
                    "process_cmdline": base["process_cmdline"],
                    "process_state": base["process_state"],
                    "user_name": base["user_name"],
                    
                    # CPU
                    "cpu_pct_avg": min(100, self._add_noise(base["cpu_pct_avg"] * m.get("cpu", 1))),
                    "cpu_pct_p95": min(100, self._add_noise(base["cpu_pct_p95"] * m.get("cpu", 1))),
                    "cpu_pct_max": min(100, self._add_noise(base["cpu_pct_max"] * m.get("cpu", 1))),
                    "cpu_pct_p99": min(100, self._add_noise(base["cpu_pct_p99"] * m.get("cpu", 1))),
                    "cpu_norm_pct_avg": min(100, self._add_noise(base["cpu_norm_pct_avg"] * m.get("cpu", 1))),
                    "cpu_norm_pct_p95": min(100, self._add_noise(base["cpu_norm_pct_p95"] * m.get("cpu", 1))),
                    "cpu_norm_pct_max": min(100, self._add_noise(base["cpu_norm_pct_max"] * m.get("cpu", 1))),
                    "cpu_norm_pct_p99": min(100, self._add_noise(base["cpu_norm_pct_p99"] * m.get("cpu", 1))),
                    
                    # Memory
                    "memory_size_avg": int(base["memory_size_avg"] * m.get("memory", 1)),
                    "memory_size_p95": int(base["memory_size_p95"] * m.get("memory", 1)),
                    "memory_size_max": int(base["memory_size_max"] * m.get("memory", 1)),
                    "memory_size_p99": int(base["memory_size_p99"] * m.get("memory", 1)),
                    "memory_rss_bytes_avg": int(base["memory_rss_bytes_avg"] * m.get("memory", 1)),
                    "memory_rss_bytes_p95": int(base["memory_rss_bytes_p95"] * m.get("memory", 1)),
                    "memory_rss_bytes_max": int(base["memory_rss_bytes_max"] * m.get("memory", 1)),
                    "memory_rss_bytes_p99": int(base["memory_rss_bytes_p99"] * m.get("memory", 1)),
                    "memory_rss_pct_avg": min(100, self._add_noise(base["memory_rss_pct_avg"] * m.get("memory", 1))),
                    "memory_rss_pct_p95": min(100, self._add_noise(base["memory_rss_pct_p95"] * m.get("memory", 1))),
                    "memory_rss_pct_max": min(100, self._add_noise(base["memory_rss_pct_max"] * m.get("memory", 1))),
                    "memory_rss_pct_p99": min(100, self._add_noise(base["memory_rss_pct_p99"] * m.get("memory", 1))),
                    "memory_share_avg": int(base["memory_share_avg"]),
                    "memory_share_p95": int(base["memory_share_p95"]),
                    "memory_share_max": int(base["memory_share_max"]),
                    "memory_share_p99": int(base["memory_share_p99"]),
                    
                    # IO
                    "io_read_bytes": int(base["io_read_bytes"] * m.get("io", 1)),
                    "io_write_bytes": int(base["io_write_bytes"] * m.get("io", 1)),
                    "io_read_char": int(base["io_read_char"] * m.get("io", 1)),
                    "io_write_char": int(base["io_write_char"] * m.get("io", 1)),
                    "io_read_ops": int(base["io_read_ops"] * m.get("io", 1)),
                    "io_write_ops": int(base["io_write_ops"] * m.get("io", 1)),
                    
                    # File Descriptors
                    "fd_open_avg": int(base["fd_open_avg"] * m.get("fd", 1)),
                    "fd_open_p95": int(base["fd_open_p95"] * m.get("fd", 1)),
                    "fd_open_max": int(base["fd_open_max"] * m.get("fd", 1)),
                    "fd_open_p99": int(base["fd_open_p99"] * m.get("fd", 1)),
                    "fd_limit_soft": base["fd_limit_soft"],
                    "fd_limit_hard": base["fd_limit_hard"],
                    
                    # Threads
                    "num_threads_avg": int(base["num_threads_avg"] * m.get("threads", 1)),
                    "num_threads_p95": int(base["num_threads_p95"] * m.get("threads", 1)),
                    "num_threads_max": int(base["num_threads_max"] * m.get("threads", 1)),
                    "num_threads_p99": int(base["num_threads_p99"] * m.get("threads", 1)),
                }
                data.append(point)
        
        return data
    
    def _get_process_multipliers(self, scenario: str, is_anomaly: bool, bucket: int, hostname: str) -> Dict[str, float]:
        """Get multipliers for process metrics based on scenario."""
        if not is_anomaly:
            return {}
        
        progress = (bucket - self.anomaly_start) / (self.anomaly_end - self.anomaly_start)
        ramp = 1 + progress * 0.3
        
        if scenario == "noisy_neighbor" and hostname != self.noisy_neighbor_host:
            return {}
        
        scenarios = {
            "db_connection_exhaustion": {
                "fd": 2.0 * ramp,  # Connection pool exhaustion = many FDs
            },
            "memory_exhaustion": {
                "memory": 1.6 * ramp,
            },
            "cpu_saturation": {
                "cpu": 3.0 * ramp,
            },
            "noisy_neighbor": {
                "cpu": 2.5 * ramp,  # Noisy neighbor consuming CPU
            },
            "fd_exhaustion": {
                "fd": 200 * ramp,  # FD leak
                "threads": 3.0 * ramp,
            },
        }
        return scenarios.get(scenario, {})
    
    # ==========================================
    # ALERTS GENERATION
    # ==========================================
    
    def _generate_alerts(self, scenario: str) -> List[Dict]:
        """Generate Grafana alerts for the scenario."""
        alerts = []
        alert_templates = {
            "db_connection_exhaustion": [
                {"offset": -2, "rule": "DatabaseConnectionPoolLow", "desc": "Connection pool utilization above 90%"},
                {"offset": 0, "rule": "DatabaseLatencyHigh", "desc": "Database query latency exceeded 500ms"},
                {"offset": 2, "rule": "ApplicationErrorRateHigh", "desc": "Error rate exceeded 10%"},
            ],
            "downstream_timeout": [
                {"offset": -1, "rule": "ExternalServiceLatency", "desc": "Payment service latency degraded"},
                {"offset": 1, "rule": "ExternalServiceTimeout", "desc": "Timeout connecting to payment-service"},
                {"offset": 3, "rule": "CascadeFailure", "desc": "Circuit breaker opened for downstream"},
            ],
            "memory_exhaustion": [
                {"offset": -3, "rule": "MemoryWarning", "desc": "Memory usage above 80%"},
                {"offset": 0, "rule": "MemoryCritical", "desc": "Memory usage above 95%"},
                {"offset": 2, "rule": "GCPressureHigh", "desc": "GC pause time exceeded 500ms"},
            ],
            "cpu_saturation": [
                {"offset": 0, "rule": "CPUHigh", "desc": "CPU usage above 90%"},
                {"offset": 2, "rule": "LatencyDegraded", "desc": "Application latency degraded"},
            ],
            "disk_io_saturation": [
                {"offset": 0, "rule": "DiskIOHigh", "desc": "Disk I/O latency exceeded 100ms"},
                {"offset": 1, "rule": "DatabaseSlowQuery", "desc": "Slow queries detected"},
            ],
            "noisy_neighbor": [
                {"offset": 0, "rule": "CPUHigh", "desc": "CPU usage above 90% on host-app-01"},
                {"offset": 1, "rule": "LatencyDegraded", "desc": "Application latency degraded"},
            ],
            "fd_exhaustion": [
                {"offset": 0, "rule": "FileDescriptorWarning", "desc": "FD usage above 80%"},
                {"offset": 1, "rule": "SocketError", "desc": "Too many open files error detected"},
            ],
        }
        
        templates = alert_templates.get(scenario, [])
        for tmpl in templates:
            bucket = self.anomaly_start + tmpl["offset"]
            if 0 <= bucket < self.bucket_count:
                alerts.append({
                    "alert_id": f"alert_{scenario}_{abs(hash(tmpl['rule'])) % 10000}",
                    "app_id": self.app_id,
                    "timestamp": self._get_bucket_timestamp(bucket),
                    "alert_rule": tmpl["rule"],
                    "alert_desc": tmpl["desc"],
                    "occurrence": 1,
                    "status": "firing"
                })
        
        return alerts
    
    def save_to_files(self, scenario: str, output_dir: str = "sample_data"):
        """Save generated data to JSON files."""
        os.makedirs(output_dir, exist_ok=True)
        
        data = self.generate_all(scenario)
        
        for source, records in data.items():
            filename = f"{output_dir}/{scenario}_{source}.json"
            with open(filename, "w") as f:
                json.dump(records, f, indent=2)
            print(f"  ✅ Saved {len(records)} records to {filename}")
        
        return data


def main():
    """Generate sample data for all scenarios."""
    scenarios = [
        "db_connection_exhaustion",
        "downstream_timeout", 
        "memory_exhaustion",
        "cpu_saturation",
        "disk_io_saturation",
        "noisy_neighbor",
        "fd_exhaustion",
        "normal",
    ]
    
    print("=" * 60)
    print("Comprehensive Data Simulation")
    print("=" * 60)
    
    for scenario in scenarios:
        print(f"\n📊 Generating: {scenario}")
        simulator = ComprehensiveDataSimulator()
        simulator.save_to_files(scenario)
    
    print("\n" + "=" * 60)
    print("✅ All scenarios generated!")
    print("=" * 60)


if __name__ == "__main__":
    main()
