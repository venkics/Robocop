"""
Elastic APM Metrics Collector
Collects application metrics from metrics-apm* indices.

Fields collected (17 total):
- CPU Metrics: cpu_avg_pct, cpu_p95_pct, cpu_max_pct
- Memory Metrics: memory_total_avg_mb, memory_total_p95_mb, memory_free_avg_mb
- JVM Heap: jvm_heap_used_avg_mb, jvm_heap_used_p95_mb, jvm_heap_max_avg_mb, jvm_heap_usage_pct
- JVM Non-Heap: jvm_non_heap_used_avg_mb, jvm_non_heap_committed_avg_mb
- GC: gc_count_avg, gc_count_p95, gc_time_avg_ms, gc_time_p95_ms

Source: data_collection_requirements.md
"""
from datetime import datetime
from typing import List, Dict, Any, Optional
import pandas as pd

from .base_collector import ElasticBaseCollector


class ElasticAPMMetricsCollector(ElasticBaseCollector):
    """
    Collector for Elastic APM Metrics (metrics-apm* index).
    
    Collects application-level metrics including CPU, Memory, JVM, and GC.
    All fields aligned with data_collection_requirements.md
    """
    
    # Field mappings: output_field -> elasticsearch_source_field
    FIELD_MAPPINGS = {
        # CPU Metrics (Source: system.process.cpu.total.pct)
        "cpu_avg_pct": "system.process.cpu.total.pct",
        "cpu_p95_pct": "system.process.cpu.total.pct",
        "cpu_max_pct": "system.process.cpu.total.pct",
        
        # Memory Metrics
        "memory_total_avg_mb": "system.memory.total",
        "memory_total_p95_mb": "system.memory.total",
        "memory_free_avg_mb": "system.memory.actual.free",
        
        # JVM Heap Metrics
        "jvm_heap_used_avg_mb": "jvm.memory.heap.used",
        "jvm_heap_used_p95_mb": "jvm.memory.heap.used",
        "jvm_heap_max_avg_mb": "jvm.memory.heap.max",
        # jvm_heap_usage_pct is calculated: (used/max)*100
        
        # JVM Non-Heap Metrics
        "jvm_non_heap_used_avg_mb": "jvm.memory.non_heap.used",
        "jvm_non_heap_committed_avg_mb": "jvm.memory.non_heap.committed",
        
        # Garbage Collection Metrics
        "gc_count_avg": "jvm.gc.count",
        "gc_count_p95": "jvm.gc.count",
        "gc_time_avg_ms": "jvm.gc.time",
        "gc_time_p95_ms": "jvm.gc.time",
    }
    
    def __init__(
        self,
        es_client,
        app_id: str,
        service_name: Optional[str] = None,
        index_pattern: str = "metrics-apm*"
    ):
        """
        Initialize APM Metrics collector.
        
        Args:
            es_client: Elasticsearch client
            app_id: Application identifier
            service_name: Optional service filter
            index_pattern: Index pattern (default: metrics-apm*)
        """
        super().__init__(es_client, index_pattern, app_id, service_name)
    
    def _build_aggregations(self) -> Dict[str, Any]:
        """Build metric aggregations for APM metrics."""
        return {
            # CPU Metrics
            "cpu_avg_pct": {
                "avg": {"field": self.FIELD_MAPPINGS["cpu_avg_pct"]}
            },
            "cpu_p95_pct": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["cpu_p95_pct"],
                    "percents": [95]
                }
            },
            "cpu_max_pct": {
                "max": {"field": self.FIELD_MAPPINGS["cpu_max_pct"]}
            },
            
            # Memory Metrics
            "memory_total_avg_mb": {
                "avg": {"field": self.FIELD_MAPPINGS["memory_total_avg_mb"]}
            },
            "memory_total_p95_mb": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["memory_total_p95_mb"],
                    "percents": [95]
                }
            },
            "memory_free_avg_mb": {
                "avg": {"field": self.FIELD_MAPPINGS["memory_free_avg_mb"]}
            },
            
            # JVM Heap Metrics
            "jvm_heap_used_avg_mb": {
                "avg": {"field": self.FIELD_MAPPINGS["jvm_heap_used_avg_mb"]}
            },
            "jvm_heap_used_p95_mb": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["jvm_heap_used_p95_mb"],
                    "percents": [95]
                }
            },
            "jvm_heap_max_avg_mb": {
                "avg": {"field": self.FIELD_MAPPINGS["jvm_heap_max_avg_mb"]}
            },
            
            # JVM Non-Heap Metrics
            "jvm_non_heap_used_avg_mb": {
                "avg": {"field": self.FIELD_MAPPINGS["jvm_non_heap_used_avg_mb"]}
            },
            "jvm_non_heap_committed_avg_mb": {
                "avg": {"field": self.FIELD_MAPPINGS["jvm_non_heap_committed_avg_mb"]}
            },
            
            # Garbage Collection Metrics
            "gc_count_avg": {
                "avg": {"field": self.FIELD_MAPPINGS["gc_count_avg"]}
            },
            "gc_count_p95": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["gc_count_p95"],
                    "percents": [95]
                }
            },
            "gc_time_avg_ms": {
                "avg": {"field": self.FIELD_MAPPINGS["gc_time_avg_ms"]}
            },
            "gc_time_p95_ms": {
                "percentiles": {
                    "field": self.FIELD_MAPPINGS["gc_time_p95_ms"],
                    "percents": [95]
                }
            },
        }
    
    def collect(
        self,
        start_time: datetime,
        end_time: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Collect APM metrics from Elasticsearch.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            List of metric data points
        """
        # Build query
        query = self._build_base_query(start_time, end_time)
        
        # Build aggregations
        metric_aggs = self._build_aggregations()
        aggs = self._build_time_bucket_aggs(
            metric_aggs,
            group_by_host=True,
            group_by_service=True
        )
        
        # Execute search
        response = self._execute_search(query, aggs)
        
        # Parse response
        results = []
        time_buckets = response.get("aggregations", {}).get("time_buckets", {}).get("buckets", [])
        
        for time_bucket in time_buckets:
            timestamp = time_bucket.get("key_as_string", "")
            
            for host_bucket in time_bucket.get("by_host", {}).get("buckets", []):
                host_name = host_bucket.get("key", "")
                
                for service_bucket in host_bucket.get("by_service", {}).get("buckets", []):
                    service_name = service_bucket.get("key", "")
                    
                    # Extract metrics with proper unit conversion
                    data_point = {
                        "timestamp": timestamp,
                        "host_name": host_name,
                        "service_name": service_name,
                        "app_id": self.app_id,
                        
                        # CPU Metrics (convert from decimal to percentage)
                        "cpu_avg_pct": self._safe_get(service_bucket, "cpu_avg_pct", "value", 0) * 100,
                        "cpu_p95_pct": self._safe_get_percentile(service_bucket, "cpu_p95_pct", 95, 0) * 100,
                        "cpu_max_pct": self._safe_get(service_bucket, "cpu_max_pct", "value", 0) * 100,
                        
                        # Memory Metrics (convert bytes to MB)
                        "memory_total_avg_mb": self._safe_get(service_bucket, "memory_total_avg_mb", "value", 0) / (1024 * 1024),
                        "memory_total_p95_mb": self._safe_get_percentile(service_bucket, "memory_total_p95_mb", 95, 0) / (1024 * 1024),
                        "memory_free_avg_mb": self._safe_get(service_bucket, "memory_free_avg_mb", "value", 0) / (1024 * 1024),
                        
                        # JVM Heap Metrics (convert bytes to MB)
                        "jvm_heap_used_avg_mb": self._safe_get(service_bucket, "jvm_heap_used_avg_mb", "value", 0) / (1024 * 1024),
                        "jvm_heap_used_p95_mb": self._safe_get_percentile(service_bucket, "jvm_heap_used_p95_mb", 95, 0) / (1024 * 1024),
                        "jvm_heap_max_avg_mb": self._safe_get(service_bucket, "jvm_heap_max_avg_mb", "value", 0) / (1024 * 1024),
                        
                        # JVM Non-Heap Metrics (convert bytes to MB)
                        "jvm_non_heap_used_avg_mb": self._safe_get(service_bucket, "jvm_non_heap_used_avg_mb", "value", 0) / (1024 * 1024),
                        "jvm_non_heap_committed_avg_mb": self._safe_get(service_bucket, "jvm_non_heap_committed_avg_mb", "value", 0) / (1024 * 1024),
                        
                        # GC Metrics
                        "gc_count_avg": self._safe_get(service_bucket, "gc_count_avg", "value", 0),
                        "gc_count_p95": self._safe_get_percentile(service_bucket, "gc_count_p95", 95, 0),
                        "gc_time_avg_ms": self._safe_get(service_bucket, "gc_time_avg_ms", "value", 0),
                        "gc_time_p95_ms": self._safe_get_percentile(service_bucket, "gc_time_p95_ms", 95, 0),
                    }
                    
                    # Calculate derived field: jvm_heap_usage_pct
                    if data_point["jvm_heap_max_avg_mb"] > 0:
                        data_point["jvm_heap_usage_pct"] = (
                            data_point["jvm_heap_used_avg_mb"] / data_point["jvm_heap_max_avg_mb"]
                        ) * 100
                    else:
                        data_point["jvm_heap_usage_pct"] = 0
                    
                    results.append(data_point)
        
        self._data = results
        return results
    
    def _safe_get(self, bucket: Dict, agg_name: str, key: str, default: Any = 0) -> Any:
        """Safely get aggregation value."""
        agg = bucket.get(agg_name, {})
        value = agg.get(key, default)
        return value if value is not None else default
    
    def _safe_get_percentile(self, bucket: Dict, agg_name: str, percentile: int, default: Any = 0) -> Any:
        """Safely get percentile value."""
        agg = bucket.get(agg_name, {})
        values = agg.get("values", {})
        value = values.get(str(float(percentile)), default)
        return value if value is not None else default
    
    def to_dataframe(self) -> pd.DataFrame:
        """Convert collected data to pandas DataFrame."""
        if not self._data:
            # Return empty DataFrame with expected columns
            return pd.DataFrame(columns=[
                "timestamp", "host_name", "service_name", "app_id",
                "cpu_avg_pct", "cpu_p95_pct", "cpu_max_pct",
                "memory_total_avg_mb", "memory_total_p95_mb", "memory_free_avg_mb",
                "jvm_heap_used_avg_mb", "jvm_heap_used_p95_mb", "jvm_heap_max_avg_mb",
                "jvm_heap_usage_pct",
                "jvm_non_heap_used_avg_mb", "jvm_non_heap_committed_avg_mb",
                "gc_count_avg", "gc_count_p95", "gc_time_avg_ms", "gc_time_p95_ms"
            ])
        
        df = pd.DataFrame(self._data)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        return df
    
    def collect_from_robocop_simulated(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict[str, Any]]:
        """
        Collect from robocop.metrics namespace in simulated data.
        This is an alternative method for simulated data that stores
        pre-aggregated metrics in robocop.metrics.* fields.
        """
        query = self._build_base_query(start_time, end_time)
        query["size"] = 1000
        
        # Add simulated data filter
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
                    "host_name": source.get("host", {}).get("name", ""),
                    "service_name": source.get("service", {}).get("name", ""),
                    "app_id": source.get("labels", {}).get("app_id", ""),
                    "is_anomaly": source.get("robocop", {}).get("is_anomaly", False),
                    "scenario": source.get("robocop", {}).get("scenario", "normal"),
                    **robocop_metrics
                }
                results.append(data_point)
        
        self._data = results
        return results
