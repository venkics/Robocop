"""
Elastic Metricbeat System-Level Collector
Collects system-level metrics from metricbeat-* indices.

Fields collected (64 total - aligned with sources_fields):
CORE: timestamp, hostname

CPU:
- cpu_total_pct_avg, cpu_total_pct_p95, cpu_total_pct_max, cpu_total_pct_p99
- cpu_user_pct_avg, cpu_user_pct_p95, cpu_user_pct_max, cpu_user_pct_p99
- cpu_system_pct_avg, cpu_system_pct_p95, cpu_system_pct_max, cpu_system_pct_p99
- cpu_cores

MEMORY:
- memory_total_bytes
- memory_used_bytes_avg, memory_used_bytes_p95, memory_used_bytes_max, memory_used_bytes_p99
- memory_free_bytes_avg, memory_free_bytes_p95, memory_free_bytes_max, memory_free_bytes_p99
- memory_actual_used_bytes_avg, memory_actual_used_bytes_p95, memory_actual_used_bytes_max, memory_actual_used_bytes_p99
- memory_actual_used_pct_avg, memory_actual_used_pct_p95, memory_actual_used_pct_max, memory_actual_used_pct_p99

SWAP:
- swap_total
- swap_used_bytes_avg, swap_used_bytes_p95, swap_used_bytes_max, swap_used_bytes_p99
- swap_used_pct_avg, swap_used_pct_p95, swap_used_pct_max, swap_used_pct_p99
- swap_free_avg, swap_free_p95, swap_free_max, swap_free_p99

DISK IO:
- diskio_read_bytes, diskio_write_bytes, diskio_read_count, diskio_write_count
- diskio_io_time_ms

FILESYSTEM:
- filesystem_total_bytes, filesystem_used_bytes, filesystem_used_pct_avg
- filesystem_available_bytes, filesystem_free_bytes

NETWORK:
- network_in_bytes, network_out_bytes, network_in_packets, network_out_packets
- network_in_errors, network_out_errors

PROCESSES:
- process_total, process_running, process_sleeping, process_stopped, process_zombie

Source: draft_requirements/sources_fields
"""
from datetime import datetime
from typing import List, Dict, Any, Optional
import pandas as pd

from .base_collector import ElasticBaseCollector


class ElasticMetricbeatSystemCollector(ElasticBaseCollector):
    """
    Collector for Metricbeat System-Level Metrics (metricbeat-* index).
    
    Collects ALL 64 fields as defined in sources_fields.
    Hostname is used for joining with trace data via host_hostnames.
    """
    
    # Elasticsearch field mappings
    FIELD_MAPPINGS = {
        # CPU
        "cpu_total_pct": "system.cpu.total.pct",
        "cpu_user_pct": "system.cpu.user.pct",
        "cpu_system_pct": "system.cpu.system.pct",
        "cpu_cores": "system.cpu.cores",
        
        # Memory
        "memory_total_bytes": "system.memory.total",
        "memory_used_bytes": "system.memory.used.bytes",
        "memory_free_bytes": "system.memory.free",
        "memory_actual_used_bytes": "system.memory.actual.used.bytes",
        "memory_actual_used_pct": "system.memory.actual.used.pct",
        
        # Swap
        "swap_total": "system.swap.total",
        "swap_used_bytes": "system.swap.used.bytes",
        "swap_used_pct": "system.swap.used.pct",
        "swap_free": "system.swap.free",
        
        # Disk IO
        "diskio_read_bytes": "system.diskio.read.bytes",
        "diskio_write_bytes": "system.diskio.write.bytes",
        "diskio_read_count": "system.diskio.read.count",
        "diskio_write_count": "system.diskio.write.count",
        "diskio_io_time_ms": "system.diskio.io.time",
        
        # Filesystem
        "filesystem_total_bytes": "system.filesystem.total",
        "filesystem_used_bytes": "system.filesystem.used.bytes",
        "filesystem_used_pct": "system.filesystem.used.pct",
        "filesystem_available_bytes": "system.filesystem.available",
        "filesystem_free_bytes": "system.filesystem.free",
        
        # Network
        "network_in_bytes": "system.network.in.bytes",
        "network_out_bytes": "system.network.out.bytes",
        "network_in_packets": "system.network.in.packets",
        "network_out_packets": "system.network.out.packets",
        "network_in_errors": "system.network.in.errors",
        "network_out_errors": "system.network.out.errors",
        
        # Process counts
        "process_total": "system.process.summary.total",
        "process_running": "system.process.summary.running",
        "process_sleeping": "system.process.summary.sleeping",
        "process_stopped": "system.process.summary.stopped",
        "process_zombie": "system.process.summary.zombie",
    }
    
    # All output fields
    OUTPUT_FIELDS = [
        # Core
        "timestamp", "hostname",
        # CPU
        "cpu_total_pct_avg", "cpu_total_pct_p95", "cpu_total_pct_max", "cpu_total_pct_p99",
        "cpu_user_pct_avg", "cpu_user_pct_p95", "cpu_user_pct_max", "cpu_user_pct_p99",
        "cpu_system_pct_avg", "cpu_system_pct_p95", "cpu_system_pct_max", "cpu_system_pct_p99",
        "cpu_cores",
        # Memory
        "memory_total_bytes",
        "memory_used_bytes_avg", "memory_used_bytes_p95", "memory_used_bytes_max", "memory_used_bytes_p99",
        "memory_free_bytes_avg", "memory_free_bytes_p95", "memory_free_bytes_max", "memory_free_bytes_p99",
        "memory_actual_used_bytes_avg", "memory_actual_used_bytes_p95", "memory_actual_used_bytes_max", "memory_actual_used_bytes_p99",
        "memory_actual_used_pct_avg", "memory_actual_used_pct_p95", "memory_actual_used_pct_max", "memory_actual_used_pct_p99",
        # Swap
        "swap_total",
        "swap_used_bytes_avg", "swap_used_bytes_p95", "swap_used_bytes_max", "swap_used_bytes_p99",
        "swap_used_pct_avg", "swap_used_pct_p95", "swap_used_pct_max", "swap_used_pct_p99",
        "swap_free_avg", "swap_free_p95", "swap_free_max", "swap_free_p99",
        # Disk IO
        "diskio_read_bytes", "diskio_write_bytes", "diskio_read_count", "diskio_write_count",
        "diskio_io_time_ms",
        # Filesystem
        "filesystem_total_bytes", "filesystem_used_bytes", "filesystem_used_pct_avg",
        "filesystem_available_bytes", "filesystem_free_bytes",
        # Network
        "network_in_bytes", "network_out_bytes", "network_in_packets", "network_out_packets",
        "network_in_errors", "network_out_errors",
        # Processes
        "process_total", "process_running", "process_sleeping", "process_stopped", "process_zombie"
    ]
    
    def __init__(
        self,
        es_client,
        app_id: str,
        index_pattern: str = "metricbeat-*"
    ):
        """
        Initialize Metricbeat System collector.
        
        Args:
            es_client: Elasticsearch client
            app_id: Application identifier  
            index_pattern: Index pattern (default: metricbeat-*)
        """
        super().__init__(es_client, index_pattern, app_id)
    
    def _build_aggregations(self) -> Dict[str, Any]:
        """Build comprehensive aggregations for all system metrics."""
        return {
            # CPU total
            "cpu_total_pct_avg": {"avg": {"field": self.FIELD_MAPPINGS["cpu_total_pct"]}},
            "cpu_total_pct_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["cpu_total_pct"],
                    "percents": [95, 99]
                }
            },
            "cpu_total_pct_max": {"max": {"field": self.FIELD_MAPPINGS["cpu_total_pct"]}},
            
            # CPU user
            "cpu_user_pct_avg": {"avg": {"field": self.FIELD_MAPPINGS["cpu_user_pct"]}},
            "cpu_user_pct_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["cpu_user_pct"],
                    "percents": [95, 99]
                }
            },
            "cpu_user_pct_max": {"max": {"field": self.FIELD_MAPPINGS["cpu_user_pct"]}},
            
            # CPU system
            "cpu_system_pct_avg": {"avg": {"field": self.FIELD_MAPPINGS["cpu_system_pct"]}},
            "cpu_system_pct_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["cpu_system_pct"],
                    "percents": [95, 99]
                }
            },
            "cpu_system_pct_max": {"max": {"field": self.FIELD_MAPPINGS["cpu_system_pct"]}},
            
            # CPU cores (max to get the constant)
            "cpu_cores": {"max": {"field": self.FIELD_MAPPINGS["cpu_cores"]}},
            
            # Memory total (constant)
            "memory_total_bytes": {"max": {"field": self.FIELD_MAPPINGS["memory_total_bytes"]}},
            
            # Memory used
            "memory_used_bytes_avg": {"avg": {"field": self.FIELD_MAPPINGS["memory_used_bytes"]}},
            "memory_used_bytes_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["memory_used_bytes"],
                    "percents": [95, 99]
                }
            },
            "memory_used_bytes_max": {"max": {"field": self.FIELD_MAPPINGS["memory_used_bytes"]}},
            
            # Memory free
            "memory_free_bytes_avg": {"avg": {"field": self.FIELD_MAPPINGS["memory_free_bytes"]}},
            "memory_free_bytes_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["memory_free_bytes"],
                    "percents": [95, 99]
                }
            },
            "memory_free_bytes_max": {"max": {"field": self.FIELD_MAPPINGS["memory_free_bytes"]}},
            
            # Memory actual used bytes
            "memory_actual_used_bytes_avg": {"avg": {"field": self.FIELD_MAPPINGS["memory_actual_used_bytes"]}},
            "memory_actual_used_bytes_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["memory_actual_used_bytes"],
                    "percents": [95, 99]
                }
            },
            "memory_actual_used_bytes_max": {"max": {"field": self.FIELD_MAPPINGS["memory_actual_used_bytes"]}},
            
            # Memory actual used pct
            "memory_actual_used_pct_avg": {"avg": {"field": self.FIELD_MAPPINGS["memory_actual_used_pct"]}},
            "memory_actual_used_pct_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["memory_actual_used_pct"],
                    "percents": [95, 99]
                }
            },
            "memory_actual_used_pct_max": {"max": {"field": self.FIELD_MAPPINGS["memory_actual_used_pct"]}},
            
            # Swap total (constant)
            "swap_total": {"max": {"field": self.FIELD_MAPPINGS["swap_total"]}},
            
            # Swap used bytes
            "swap_used_bytes_avg": {"avg": {"field": self.FIELD_MAPPINGS["swap_used_bytes"]}},
            "swap_used_bytes_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["swap_used_bytes"],
                    "percents": [95, 99]
                }
            },
            "swap_used_bytes_max": {"max": {"field": self.FIELD_MAPPINGS["swap_used_bytes"]}},
            
            # Swap used pct
            "swap_used_pct_avg": {"avg": {"field": self.FIELD_MAPPINGS["swap_used_pct"]}},
            "swap_used_pct_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["swap_used_pct"],
                    "percents": [95, 99]
                }
            },
            "swap_used_pct_max": {"max": {"field": self.FIELD_MAPPINGS["swap_used_pct"]}},
            
            # Swap free
            "swap_free_avg": {"avg": {"field": self.FIELD_MAPPINGS["swap_free"]}},
            "swap_free_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["swap_free"],
                    "percents": [95, 99]
                }
            },
            "swap_free_max": {"max": {"field": self.FIELD_MAPPINGS["swap_free"]}},
            
            # Disk IO (sums over period)
            "diskio_read_bytes": {"sum": {"field": self.FIELD_MAPPINGS["diskio_read_bytes"]}},
            "diskio_write_bytes": {"sum": {"field": self.FIELD_MAPPINGS["diskio_write_bytes"]}},
            "diskio_read_count": {"sum": {"field": self.FIELD_MAPPINGS["diskio_read_count"]}},
            "diskio_write_count": {"sum": {"field": self.FIELD_MAPPINGS["diskio_write_count"]}},
            "diskio_io_time_ms": {"sum": {"field": self.FIELD_MAPPINGS["diskio_io_time_ms"]}},
            
            # Filesystem (most recent values)
            "filesystem_total_bytes": {"max": {"field": self.FIELD_MAPPINGS["filesystem_total_bytes"]}},
            "filesystem_used_bytes": {"avg": {"field": self.FIELD_MAPPINGS["filesystem_used_bytes"]}},
            "filesystem_used_pct_avg": {"avg": {"field": self.FIELD_MAPPINGS["filesystem_used_pct"]}},
            "filesystem_available_bytes": {"avg": {"field": self.FIELD_MAPPINGS["filesystem_available_bytes"]}},
            "filesystem_free_bytes": {"avg": {"field": self.FIELD_MAPPINGS["filesystem_free_bytes"]}},
            
            # Network (sums over period)
            "network_in_bytes": {"sum": {"field": self.FIELD_MAPPINGS["network_in_bytes"]}},
            "network_out_bytes": {"sum": {"field": self.FIELD_MAPPINGS["network_out_bytes"]}},
            "network_in_packets": {"sum": {"field": self.FIELD_MAPPINGS["network_in_packets"]}},
            "network_out_packets": {"sum": {"field": self.FIELD_MAPPINGS["network_out_packets"]}},
            "network_in_errors": {"sum": {"field": self.FIELD_MAPPINGS["network_in_errors"]}},
            "network_out_errors": {"sum": {"field": self.FIELD_MAPPINGS["network_out_errors"]}},
            
            # Process summary (averages over period)
            "process_total": {"avg": {"field": self.FIELD_MAPPINGS["process_total"]}},
            "process_running": {"avg": {"field": self.FIELD_MAPPINGS["process_running"]}},
            "process_sleeping": {"avg": {"field": self.FIELD_MAPPINGS["process_sleeping"]}},
            "process_stopped": {"avg": {"field": self.FIELD_MAPPINGS["process_stopped"]}},
            "process_zombie": {"avg": {"field": self.FIELD_MAPPINGS["process_zombie"]}},
        }
    
    def collect(
        self,
        start_time: datetime,
        end_time: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Collect system-level metrics from Elasticsearch.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            List of metric data points (64 fields each)
        """
        query = self._build_base_query(start_time, end_time)
        system_aggs = self._build_aggregations()
        
        aggs = self._build_time_bucket_aggs(
            system_aggs,
            group_by_host=True,
            group_by_service=False
        )
        
        response = self._execute_search(query, aggs)
        
        results = []
        time_buckets = response.get("aggregations", {}).get("time_buckets", {}).get("buckets", [])
        
        for time_bucket in time_buckets:
            timestamp = time_bucket.get("key_as_string", "")
            
            for host_bucket in time_bucket.get("by_host", {}).get("buckets", []):
                host_name = host_bucket.get("key", "")
                
                # Extract percentiles
                cpu_total_perc = host_bucket.get("cpu_total_pct_percentiles", {}).get("values", {})
                cpu_user_perc = host_bucket.get("cpu_user_pct_percentiles", {}).get("values", {})
                cpu_system_perc = host_bucket.get("cpu_system_pct_percentiles", {}).get("values", {})
                
                mem_used_perc = host_bucket.get("memory_used_bytes_percentiles", {}).get("values", {})
                mem_free_perc = host_bucket.get("memory_free_bytes_percentiles", {}).get("values", {})
                mem_actual_bytes_perc = host_bucket.get("memory_actual_used_bytes_percentiles", {}).get("values", {})
                mem_actual_pct_perc = host_bucket.get("memory_actual_used_pct_percentiles", {}).get("values", {})
                
                swap_used_bytes_perc = host_bucket.get("swap_used_bytes_percentiles", {}).get("values", {})
                swap_used_pct_perc = host_bucket.get("swap_used_pct_percentiles", {}).get("values", {})
                swap_free_perc = host_bucket.get("swap_free_percentiles", {}).get("values", {})
                
                data_point = {
                    # Core
                    "timestamp": timestamp,
                    "hostname": host_name,
                    "app_id": self.app_id,
                    
                    # CPU total (multiply by 100 for percentage)
                    "cpu_total_pct_avg": self._safe_get(host_bucket, "cpu_total_pct_avg", "value", 0) * 100,
                    "cpu_total_pct_p95": cpu_total_perc.get("95.0", 0) * 100,
                    "cpu_total_pct_max": self._safe_get(host_bucket, "cpu_total_pct_max", "value", 0) * 100,
                    "cpu_total_pct_p99": cpu_total_perc.get("99.0", 0) * 100,
                    
                    # CPU user
                    "cpu_user_pct_avg": self._safe_get(host_bucket, "cpu_user_pct_avg", "value", 0) * 100,
                    "cpu_user_pct_p95": cpu_user_perc.get("95.0", 0) * 100,
                    "cpu_user_pct_max": self._safe_get(host_bucket, "cpu_user_pct_max", "value", 0) * 100,
                    "cpu_user_pct_p99": cpu_user_perc.get("99.0", 0) * 100,
                    
                    # CPU system
                    "cpu_system_pct_avg": self._safe_get(host_bucket, "cpu_system_pct_avg", "value", 0) * 100,
                    "cpu_system_pct_p95": cpu_system_perc.get("95.0", 0) * 100,
                    "cpu_system_pct_max": self._safe_get(host_bucket, "cpu_system_pct_max", "value", 0) * 100,
                    "cpu_system_pct_p99": cpu_system_perc.get("99.0", 0) * 100,
                    
                    # CPU cores
                    "cpu_cores": self._safe_get(host_bucket, "cpu_cores", "value", 0),
                    
                    # Memory total
                    "memory_total_bytes": self._safe_get(host_bucket, "memory_total_bytes", "value", 0),
                    
                    # Memory used bytes
                    "memory_used_bytes_avg": self._safe_get(host_bucket, "memory_used_bytes_avg", "value", 0),
                    "memory_used_bytes_p95": mem_used_perc.get("95.0", 0),
                    "memory_used_bytes_max": self._safe_get(host_bucket, "memory_used_bytes_max", "value", 0),
                    "memory_used_bytes_p99": mem_used_perc.get("99.0", 0),
                    
                    # Memory free bytes
                    "memory_free_bytes_avg": self._safe_get(host_bucket, "memory_free_bytes_avg", "value", 0),
                    "memory_free_bytes_p95": mem_free_perc.get("95.0", 0),
                    "memory_free_bytes_max": self._safe_get(host_bucket, "memory_free_bytes_max", "value", 0),
                    "memory_free_bytes_p99": mem_free_perc.get("99.0", 0),
                    
                    # Memory actual used bytes
                    "memory_actual_used_bytes_avg": self._safe_get(host_bucket, "memory_actual_used_bytes_avg", "value", 0),
                    "memory_actual_used_bytes_p95": mem_actual_bytes_perc.get("95.0", 0),
                    "memory_actual_used_bytes_max": self._safe_get(host_bucket, "memory_actual_used_bytes_max", "value", 0),
                    "memory_actual_used_bytes_p99": mem_actual_bytes_perc.get("99.0", 0),
                    
                    # Memory actual used pct (multiply by 100)
                    "memory_actual_used_pct_avg": self._safe_get(host_bucket, "memory_actual_used_pct_avg", "value", 0) * 100,
                    "memory_actual_used_pct_p95": mem_actual_pct_perc.get("95.0", 0) * 100,
                    "memory_actual_used_pct_max": self._safe_get(host_bucket, "memory_actual_used_pct_max", "value", 0) * 100,
                    "memory_actual_used_pct_p99": mem_actual_pct_perc.get("99.0", 0) * 100,
                    
                    # Swap total
                    "swap_total": self._safe_get(host_bucket, "swap_total", "value", 0),
                    
                    # Swap used bytes
                    "swap_used_bytes_avg": self._safe_get(host_bucket, "swap_used_bytes_avg", "value", 0),
                    "swap_used_bytes_p95": swap_used_bytes_perc.get("95.0", 0),
                    "swap_used_bytes_max": self._safe_get(host_bucket, "swap_used_bytes_max", "value", 0),
                    "swap_used_bytes_p99": swap_used_bytes_perc.get("99.0", 0),
                    
                    # Swap used pct (multiply by 100)
                    "swap_used_pct_avg": self._safe_get(host_bucket, "swap_used_pct_avg", "value", 0) * 100,
                    "swap_used_pct_p95": swap_used_pct_perc.get("95.0", 0) * 100,
                    "swap_used_pct_max": self._safe_get(host_bucket, "swap_used_pct_max", "value", 0) * 100,
                    "swap_used_pct_p99": swap_used_pct_perc.get("99.0", 0) * 100,
                    
                    # Swap free
                    "swap_free_avg": self._safe_get(host_bucket, "swap_free_avg", "value", 0),
                    "swap_free_p95": swap_free_perc.get("95.0", 0),
                    "swap_free_max": self._safe_get(host_bucket, "swap_free_max", "value", 0),
                    "swap_free_p99": swap_free_perc.get("99.0", 0),
                    
                    # Disk IO
                    "diskio_read_bytes": self._safe_get(host_bucket, "diskio_read_bytes", "value", 0),
                    "diskio_write_bytes": self._safe_get(host_bucket, "diskio_write_bytes", "value", 0),
                    "diskio_read_count": self._safe_get(host_bucket, "diskio_read_count", "value", 0),
                    "diskio_write_count": self._safe_get(host_bucket, "diskio_write_count", "value", 0),
                    "diskio_io_time_ms": self._safe_get(host_bucket, "diskio_io_time_ms", "value", 0),
                    
                    # Filesystem
                    "filesystem_total_bytes": self._safe_get(host_bucket, "filesystem_total_bytes", "value", 0),
                    "filesystem_used_bytes": self._safe_get(host_bucket, "filesystem_used_bytes", "value", 0),
                    "filesystem_used_pct_avg": self._safe_get(host_bucket, "filesystem_used_pct_avg", "value", 0) * 100,
                    "filesystem_available_bytes": self._safe_get(host_bucket, "filesystem_available_bytes", "value", 0),
                    "filesystem_free_bytes": self._safe_get(host_bucket, "filesystem_free_bytes", "value", 0),
                    
                    # Network
                    "network_in_bytes": self._safe_get(host_bucket, "network_in_bytes", "value", 0),
                    "network_out_bytes": self._safe_get(host_bucket, "network_out_bytes", "value", 0),
                    "network_in_packets": self._safe_get(host_bucket, "network_in_packets", "value", 0),
                    "network_out_packets": self._safe_get(host_bucket, "network_out_packets", "value", 0),
                    "network_in_errors": self._safe_get(host_bucket, "network_in_errors", "value", 0),
                    "network_out_errors": self._safe_get(host_bucket, "network_out_errors", "value", 0),
                    
                    # Process counts
                    "process_total": self._safe_get(host_bucket, "process_total", "value", 0),
                    "process_running": self._safe_get(host_bucket, "process_running", "value", 0),
                    "process_sleeping": self._safe_get(host_bucket, "process_sleeping", "value", 0),
                    "process_stopped": self._safe_get(host_bucket, "process_stopped", "value", 0),
                    "process_zombie": self._safe_get(host_bucket, "process_zombie", "value", 0),
                }
                results.append(data_point)
        
        self._data = results
        return results
    
    def _safe_get(self, bucket: Dict, agg_name: str, key: str, default: Any = 0) -> Any:
        """Safely get aggregation value."""
        agg = bucket.get(agg_name, {})
        value = agg.get(key, default)
        return value if value is not None else default
    
    def to_dataframe(self) -> pd.DataFrame:
        """Convert collected data to pandas DataFrame."""
        if not self._data:
            return pd.DataFrame(columns=self.OUTPUT_FIELDS + ["app_id"])
        
        df = pd.DataFrame(self._data)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        return df
    
    def collect_from_robocop_simulated(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict[str, Any]]:
        """Collect from robocop.metrics namespace in simulated data."""
        query = self._build_base_query(start_time, end_time)
        query["size"] = 1000
        
        query["query"]["bool"]["must"].append({
            "term": {"robocop.simulated": True}
        })
        
        response = self._execute_search(query, size=1000)
        
        results = []
        for hit in response.get("hits", {}).get("hits", []):
            source = hit.get("_source", {})
            robocop_metrics = source.get("robocop", {}).get("metrics", {})
            
            if robocop_metrics:
                data_point = {
                    "timestamp": source.get("@timestamp", ""),
                    "hostname": source.get("host", {}).get("name", ""),
                    "app_id": source.get("labels", {}).get("app_id", ""),
                    "is_anomaly": source.get("robocop", {}).get("is_anomaly", False),
                    "scenario": source.get("robocop", {}).get("scenario", "normal"),
                    **robocop_metrics
                }
                results.append(data_point)
        
        self._data = results
        return results
