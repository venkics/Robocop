"""
Elastic Metricbeat Process-Level Collector
Collects process-level metrics from metricbeat-* indices (dataset: system.process)

Fields collected (47 total - aligned with sources_fields):
CORE: timestamp, hostname, pid, process_name, process_cmdline, process_state, user_name

CPU: cpu_pct_avg, cpu_pct_p95, cpu_pct_max, cpu_pct_p99
     cpu_norm_pct_avg, cpu_norm_pct_p95, cpu_norm_pct_max, cpu_norm_pct_p99

MEMORY: memory_size_avg, memory_size_p95, memory_size_max, memory_size_p99
        memory_rss_bytes_avg, memory_rss_bytes_p95, memory_rss_bytes_max, memory_rss_bytes_p99
        memory_rss_pct_avg, memory_rss_pct_p95, memory_rss_pct_max, memory_rss_pct_p99
        memory_share_avg, memory_share_p95, memory_share_max, memory_share_p99

IO: io_read_bytes, io_write_bytes, io_read_char, io_write_char, io_read_ops, io_write_ops

FD: fd_open_avg, fd_open_p95, fd_open_max, fd_open_p99, fd_limit_soft, fd_limit_hard

THREADS: num_threads_avg, num_threads_p95, num_threads_max, num_threads_p99

Source: draft_requirements/sources_fields
"""
from datetime import datetime
from typing import List, Dict, Any, Optional
import pandas as pd

from .base_collector import ElasticBaseCollector


class ElasticMetricbeatProcessCollector(ElasticBaseCollector):
    """
    Collector for Metricbeat Process-Level Metrics (metricbeat-* index).
    
    Collects ALL 47 fields as defined in sources_fields.
    Hostname is used for joining with trace data via host_hostnames.
    """
    
    # Elasticsearch field mappings
    FIELD_MAPPINGS = {
        # Core
        "pid": "process.pid",
        "process_name": "process.name",
        "process_cmdline": "process.command_line",
        "process_state": "system.process.state",
        "user_name": "user.name",
        
        # CPU
        "cpu_pct": "system.process.cpu.total.pct",
        "cpu_norm_pct": "system.process.cpu.total.norm.pct",
        
        # Memory
        "memory_size": "system.process.memory.size",
        "memory_rss_bytes": "system.process.memory.rss.bytes",
        "memory_rss_pct": "system.process.memory.rss.pct",
        "memory_share": "system.process.memory.share",
        
        # IO
        "io_read_bytes": "system.process.io.read_bytes",
        "io_write_bytes": "system.process.io.write_bytes",
        "io_read_char": "system.process.io.read_char",
        "io_write_char": "system.process.io.write_char",
        "io_read_ops": "system.process.io.read_ops",
        "io_write_ops": "system.process.io.write_ops",
        
        # File Descriptors
        "fd_open": "system.process.fd.open",
        "fd_limit_soft": "system.process.fd.limit.soft",
        "fd_limit_hard": "system.process.fd.limit.hard",
        
        # Threads
        "num_threads": "system.process.num_threads",
    }
    
    # All output fields
    OUTPUT_FIELDS = [
        # Core
        "timestamp", "hostname", "pid", "process_name", "process_cmdline", 
        "process_state", "user_name",
        # CPU
        "cpu_pct_avg", "cpu_pct_p95", "cpu_pct_max", "cpu_pct_p99",
        "cpu_norm_pct_avg", "cpu_norm_pct_p95", "cpu_norm_pct_max", "cpu_norm_pct_p99",
        # Memory
        "memory_size_avg", "memory_size_p95", "memory_size_max", "memory_size_p99",
        "memory_rss_bytes_avg", "memory_rss_bytes_p95", "memory_rss_bytes_max", "memory_rss_bytes_p99",
        "memory_rss_pct_avg", "memory_rss_pct_p95", "memory_rss_pct_max", "memory_rss_pct_p99",
        "memory_share_avg", "memory_share_p95", "memory_share_max", "memory_share_p99",
        # IO
        "io_read_bytes", "io_write_bytes", "io_read_char", "io_write_char",
        "io_read_ops", "io_write_ops",
        # FD
        "fd_open_avg", "fd_open_p95", "fd_open_max", "fd_open_p99",
        "fd_limit_soft", "fd_limit_hard",
        # Threads
        "num_threads_avg", "num_threads_p95", "num_threads_max", "num_threads_p99"
    ]
    
    def __init__(
        self,
        es_client,
        app_id: str,
        index_pattern: str = "metricbeat-*"
    ):
        """
        Initialize Metricbeat Process collector.
        
        Args:
            es_client: Elasticsearch client
            app_id: Application identifier
            index_pattern: Index pattern (default: metricbeat-*)
        """
        super().__init__(es_client, index_pattern, app_id)
    
    def _build_base_query(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, Any]:
        """Build query with process dataset filter."""
        query = super()._build_base_query(start_time, end_time)
        
        # Add dataset filter for process-level metrics
        query["query"]["bool"]["must"].append({
            "term": {"data_stream.dataset": "system.process"}
        })
        
        return query
    
    def _build_aggregations(self) -> Dict[str, Any]:
        """Build comprehensive aggregations for all process metrics."""
        return {
            # Process identification
            "process_name": {
                "terms": {"field": self.FIELD_MAPPINGS["process_name"], "size": 1}
            },
            "process_cmdline": {
                "terms": {"field": self.FIELD_MAPPINGS["process_cmdline"], "size": 1}
            },
            "process_state": {
                "terms": {"field": self.FIELD_MAPPINGS["process_state"], "size": 1}
            },
            "user_name": {
                "terms": {"field": self.FIELD_MAPPINGS["user_name"], "size": 1}
            },
            
            # CPU metrics with percentiles
            "cpu_pct_avg": {"avg": {"field": self.FIELD_MAPPINGS["cpu_pct"]}},
            "cpu_pct_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["cpu_pct"],
                    "percents": [95, 99]
                }
            },
            "cpu_pct_max": {"max": {"field": self.FIELD_MAPPINGS["cpu_pct"]}},
            
            "cpu_norm_pct_avg": {"avg": {"field": self.FIELD_MAPPINGS["cpu_norm_pct"]}},
            "cpu_norm_pct_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["cpu_norm_pct"],
                    "percents": [95, 99]
                }
            },
            "cpu_norm_pct_max": {"max": {"field": self.FIELD_MAPPINGS["cpu_norm_pct"]}},
            
            # Memory size metrics
            "memory_size_avg": {"avg": {"field": self.FIELD_MAPPINGS["memory_size"]}},
            "memory_size_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["memory_size"],
                    "percents": [95, 99]
                }
            },
            "memory_size_max": {"max": {"field": self.FIELD_MAPPINGS["memory_size"]}},
            
            # Memory RSS bytes
            "memory_rss_bytes_avg": {"avg": {"field": self.FIELD_MAPPINGS["memory_rss_bytes"]}},
            "memory_rss_bytes_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["memory_rss_bytes"],
                    "percents": [95, 99]
                }
            },
            "memory_rss_bytes_max": {"max": {"field": self.FIELD_MAPPINGS["memory_rss_bytes"]}},
            
            # Memory RSS percentage
            "memory_rss_pct_avg": {"avg": {"field": self.FIELD_MAPPINGS["memory_rss_pct"]}},
            "memory_rss_pct_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["memory_rss_pct"],
                    "percents": [95, 99]
                }
            },
            "memory_rss_pct_max": {"max": {"field": self.FIELD_MAPPINGS["memory_rss_pct"]}},
            
            # Memory share
            "memory_share_avg": {"avg": {"field": self.FIELD_MAPPINGS["memory_share"]}},
            "memory_share_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["memory_share"],
                    "percents": [95, 99]
                }
            },
            "memory_share_max": {"max": {"field": self.FIELD_MAPPINGS["memory_share"]}},
            
            # IO metrics (sums over period)
            "io_read_bytes": {"sum": {"field": self.FIELD_MAPPINGS["io_read_bytes"]}},
            "io_write_bytes": {"sum": {"field": self.FIELD_MAPPINGS["io_write_bytes"]}},
            "io_read_char": {"sum": {"field": self.FIELD_MAPPINGS["io_read_char"]}},
            "io_write_char": {"sum": {"field": self.FIELD_MAPPINGS["io_write_char"]}},
            "io_read_ops": {"sum": {"field": self.FIELD_MAPPINGS["io_read_ops"]}},
            "io_write_ops": {"sum": {"field": self.FIELD_MAPPINGS["io_write_ops"]}},
            
            # File descriptors
            "fd_open_avg": {"avg": {"field": self.FIELD_MAPPINGS["fd_open"]}},
            "fd_open_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["fd_open"],
                    "percents": [95, 99]
                }
            },
            "fd_open_max": {"max": {"field": self.FIELD_MAPPINGS["fd_open"]}},
            "fd_limit_soft": {"max": {"field": self.FIELD_MAPPINGS["fd_limit_soft"]}},
            "fd_limit_hard": {"max": {"field": self.FIELD_MAPPINGS["fd_limit_hard"]}},
            
            # Threads
            "num_threads_avg": {"avg": {"field": self.FIELD_MAPPINGS["num_threads"]}},
            "num_threads_percentiles": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["num_threads"],
                    "percents": [95, 99]
                }
            },
            "num_threads_max": {"max": {"field": self.FIELD_MAPPINGS["num_threads"]}},
        }
    
    def collect(
        self,
        start_time: datetime,
        end_time: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Collect process-level metrics from Elasticsearch.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            List of metric data points (47 fields each)
        """
        query = self._build_base_query(start_time, end_time)
        process_aggs = self._build_aggregations()
        
        # Nest under process PID grouping
        aggs = {
            "time_buckets": {
                "date_histogram": {
                    "field": "@timestamp",
                    "fixed_interval": "15m"
                },
                "aggs": {
                    "by_host": {
                        "terms": {"field": "host.name.keyword", "size": 50},
                        "aggs": {
                            "by_process": {
                                "terms": {"field": self.FIELD_MAPPINGS["pid"], "size": 50},
                                "aggs": process_aggs
                            }
                        }
                    }
                }
            }
        }
        
        response = self._execute_search(query, aggs)
        
        results = []
        time_buckets = response.get("aggregations", {}).get("time_buckets", {}).get("buckets", [])
        
        for time_bucket in time_buckets:
            timestamp = time_bucket.get("key_as_string", "")
            
            for host_bucket in time_bucket.get("by_host", {}).get("buckets", []):
                host_name = host_bucket.get("key", "")
                
                for process_bucket in host_bucket.get("by_process", {}).get("buckets", []):
                    pid = process_bucket.get("key", 0)
                    
                    # Extract term aggregation values
                    process_name = self._get_term_value(process_bucket, "process_name")
                    process_cmdline = self._get_term_value(process_bucket, "process_cmdline")
                    process_state = self._get_term_value(process_bucket, "process_state")
                    user_name = self._get_term_value(process_bucket, "user_name")
                    
                    # CPU percentiles
                    cpu_pct_perc = process_bucket.get("cpu_pct_percentiles", {}).get("values", {})
                    cpu_norm_pct_perc = process_bucket.get("cpu_norm_pct_percentiles", {}).get("values", {})
                    
                    # Memory percentiles
                    mem_size_perc = process_bucket.get("memory_size_percentiles", {}).get("values", {})
                    mem_rss_bytes_perc = process_bucket.get("memory_rss_bytes_percentiles", {}).get("values", {})
                    mem_rss_pct_perc = process_bucket.get("memory_rss_pct_percentiles", {}).get("values", {})
                    mem_share_perc = process_bucket.get("memory_share_percentiles", {}).get("values", {})
                    
                    # FD percentiles
                    fd_open_perc = process_bucket.get("fd_open_percentiles", {}).get("values", {})
                    
                    # Thread percentiles
                    num_threads_perc = process_bucket.get("num_threads_percentiles", {}).get("values", {})
                    
                    data_point = {
                        # Core
                        "timestamp": timestamp,
                        "hostname": host_name,
                        "app_id": self.app_id,
                        "pid": pid,
                        "process_name": process_name,
                        "process_cmdline": process_cmdline,
                        "process_state": process_state,
                        "user_name": user_name,
                        
                        # CPU (multiply by 100 for percentage)
                        "cpu_pct_avg": self._safe_get(process_bucket, "cpu_pct_avg", "value", 0) * 100,
                        "cpu_pct_p95": cpu_pct_perc.get("95.0", 0) * 100,
                        "cpu_pct_max": self._safe_get(process_bucket, "cpu_pct_max", "value", 0) * 100,
                        "cpu_pct_p99": cpu_pct_perc.get("99.0", 0) * 100,
                        
                        "cpu_norm_pct_avg": self._safe_get(process_bucket, "cpu_norm_pct_avg", "value", 0) * 100,
                        "cpu_norm_pct_p95": cpu_norm_pct_perc.get("95.0", 0) * 100,
                        "cpu_norm_pct_max": self._safe_get(process_bucket, "cpu_norm_pct_max", "value", 0) * 100,
                        "cpu_norm_pct_p99": cpu_norm_pct_perc.get("99.0", 0) * 100,
                        
                        # Memory size
                        "memory_size_avg": self._safe_get(process_bucket, "memory_size_avg", "value", 0),
                        "memory_size_p95": mem_size_perc.get("95.0", 0),
                        "memory_size_max": self._safe_get(process_bucket, "memory_size_max", "value", 0),
                        "memory_size_p99": mem_size_perc.get("99.0", 0),
                        
                        # Memory RSS bytes
                        "memory_rss_bytes_avg": self._safe_get(process_bucket, "memory_rss_bytes_avg", "value", 0),
                        "memory_rss_bytes_p95": mem_rss_bytes_perc.get("95.0", 0),
                        "memory_rss_bytes_max": self._safe_get(process_bucket, "memory_rss_bytes_max", "value", 0),
                        "memory_rss_bytes_p99": mem_rss_bytes_perc.get("99.0", 0),
                        
                        # Memory RSS percentage (multiply by 100)
                        "memory_rss_pct_avg": self._safe_get(process_bucket, "memory_rss_pct_avg", "value", 0) * 100,
                        "memory_rss_pct_p95": mem_rss_pct_perc.get("95.0", 0) * 100,
                        "memory_rss_pct_max": self._safe_get(process_bucket, "memory_rss_pct_max", "value", 0) * 100,
                        "memory_rss_pct_p99": mem_rss_pct_perc.get("99.0", 0) * 100,
                        
                        # Memory share
                        "memory_share_avg": self._safe_get(process_bucket, "memory_share_avg", "value", 0),
                        "memory_share_p95": mem_share_perc.get("95.0", 0),
                        "memory_share_max": self._safe_get(process_bucket, "memory_share_max", "value", 0),
                        "memory_share_p99": mem_share_perc.get("99.0", 0),
                        
                        # IO
                        "io_read_bytes": self._safe_get(process_bucket, "io_read_bytes", "value", 0),
                        "io_write_bytes": self._safe_get(process_bucket, "io_write_bytes", "value", 0),
                        "io_read_char": self._safe_get(process_bucket, "io_read_char", "value", 0),
                        "io_write_char": self._safe_get(process_bucket, "io_write_char", "value", 0),
                        "io_read_ops": self._safe_get(process_bucket, "io_read_ops", "value", 0),
                        "io_write_ops": self._safe_get(process_bucket, "io_write_ops", "value", 0),
                        
                        # File descriptors
                        "fd_open_avg": self._safe_get(process_bucket, "fd_open_avg", "value", 0),
                        "fd_open_p95": fd_open_perc.get("95.0", 0),
                        "fd_open_max": self._safe_get(process_bucket, "fd_open_max", "value", 0),
                        "fd_open_p99": fd_open_perc.get("99.0", 0),
                        "fd_limit_soft": self._safe_get(process_bucket, "fd_limit_soft", "value", 0),
                        "fd_limit_hard": self._safe_get(process_bucket, "fd_limit_hard", "value", 0),
                        
                        # Threads
                        "num_threads_avg": self._safe_get(process_bucket, "num_threads_avg", "value", 0),
                        "num_threads_p95": num_threads_perc.get("95.0", 0),
                        "num_threads_max": self._safe_get(process_bucket, "num_threads_max", "value", 0),
                        "num_threads_p99": num_threads_perc.get("99.0", 0),
                    }
                    results.append(data_point)
        
        self._data = results
        return results
    
    def _safe_get(self, bucket: Dict, agg_name: str, key: str, default: Any = 0) -> Any:
        """Safely get aggregation value."""
        agg = bucket.get(agg_name, {})
        value = agg.get(key, default)
        return value if value is not None else default
    
    def _get_term_value(self, bucket: Dict, agg_name: str) -> str:
        """Get value from term aggregation."""
        buckets = bucket.get(agg_name, {}).get("buckets", [])
        return buckets[0].get("key", "") if buckets else ""
    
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
