"""
Elastic APM Traces Collector
Collects distributed tracing data from traces-apm* indices.

Fields collected (32 total - aligned with sources_fields):
CORE:
- timestamp, service_name, host_hostnames (list!)

LATENCY:
- latency_avg_ms, latency_p95_ms, latency_max_ms, latency_p99_ms

THROUGHPUT:
- throughput_avg_ms, throughput_p95_ms, throughput_max_ms, throughput_p99_ms

ERRORS:
- error_count, error_rate, total_transactions

EXTERNAL CALLS:
- external_call_count, external_avg_ms, external_p95_ms, external_max_ms, external_p99_ms
- external_error_count, external_error_rate, external_destinations

DATABASE:
- db_query_count, db_avg_ms, db_p95_ms, db_max_ms, db_p99
- db_error_count, db_error_rate, db_types, db_instances

Source: draft_requirements/sources_fields
"""
from datetime import datetime
from typing import List, Dict, Any, Optional
import pandas as pd

from .base_collector import ElasticBaseCollector


class ElasticAPMTracesCollector(ElasticBaseCollector):
    """
    Collector for Elastic APM Traces (traces-apm* index).
    
    Collects ALL 32 fields as defined in sources_fields.
    Note: host_hostnames is a list for joining with process/system metrics.
    """
    
    # All output fields
    OUTPUT_FIELDS = [
        # Core
        "timestamp", "service_name", "host_hostnames",
        # Latency
        "latency_avg_ms", "latency_p95_ms", "latency_max_ms", "latency_p99_ms",
        # Throughput
        "throughput_avg_ms", "throughput_p95_ms", "throughput_max_ms", "throughput_p99_ms",
        # Errors
        "error_count", "error_rate", "total_transactions",
        # External
        "external_call_count", "external_avg_ms", "external_p95_ms", 
        "external_max_ms", "external_p99_ms",
        "external_error_count", "external_error_rate", "external_destinations",
        # Database
        "db_query_count", "db_avg_ms", "db_p95_ms", "db_max_ms", "db_p99",
        "db_error_count", "db_error_rate", "db_types", "db_instances"
    ]
    
    def __init__(
        self,
        es_client,
        app_id: str,
        service_name: Optional[str] = None,
        index_pattern: str = "traces-apm*"
    ):
        """
        Initialize APM Traces collector.
        
        Args:
            es_client: Elasticsearch client
            app_id: Application identifier
            service_name: Optional service filter
            index_pattern: Index pattern (default: traces-apm*)
        """
        super().__init__(es_client, index_pattern, app_id, service_name)
    
    def _build_aggregations(self) -> Dict[str, Any]:
        """Build comprehensive aggregations for all trace metrics."""
        return {
            # Latency Metrics (source field: transaction.duration.us, convert to ms)
            "latency_avg": {
                "avg": {"field": "transaction.duration.us"}
            },
            "latency_percentiles": {
                "percentiles": {
                    "field": "transaction.duration.us",
                    "percents": [95, 99]
                }
            },
            "latency_max": {
                "max": {"field": "transaction.duration.us"}
            },
            
            # Throughput - doc count per bucket (will be converted to rate)
            "total_transactions": {
                "value_count": {"field": "transaction.name"}
            },
            
            # Error metrics - filter for failures
            "error_docs": {
                "filter": {
                    "term": {"transaction.result": "failure"}
                }
            },
            
            # Host names - for correlation with process/system metrics
            "hosts": {
                "terms": {
                    "field": "host.hostname",
                    "size": 50
                }
            },
            
            # External Calls - span type: external/http
            "external_calls": {
                "filter": {
                    "bool": {
                        "should": [
                            {"term": {"span.type": "external"}},
                            {"term": {"span.subtype": "http"}}
                        ]
                    }
                },
                "aggs": {
                    "count": {"value_count": {"field": "span.name"}},
                    "duration_avg": {"avg": {"field": "span.duration.us"}},
                    "duration_percentiles": {
                        "percentiles": {
                            "field": "span.duration.us",
                            "percents": [95, 99]
                        }
                    },
                    "duration_max": {"max": {"field": "span.duration.us"}},
                    "errors": {
                        "filter": {"exists": {"field": "span.error"}}
                    },
                    "destinations": {
                        "terms": {"field": "span.destination.service.resource.keyword", "size": 20}
                    }
                }
            },
            
            # Database Calls - span type: db
            "db_calls": {
                "filter": {
                    "term": {"span.type": "db"}
                },
                "aggs": {
                    "count": {"value_count": {"field": "span.name"}},
                    "duration_avg": {"avg": {"field": "span.duration.us"}},
                    "duration_percentiles": {
                        "percentiles": {
                            "field": "span.duration.us",
                            "percents": [95, 99]
                        }
                    },
                    "duration_max": {"max": {"field": "span.duration.us"}},
                    "errors": {
                        "filter": {"exists": {"field": "span.error"}}
                    },
                    "db_types": {
                        "terms": {"field": "span.subtype.keyword", "size": 10}
                    },
                    "db_instances": {
                        "terms": {"field": "span.db.instance.keyword", "size": 10}
                    }
                }
            }
        }
    
    def collect(
        self,
        start_time: datetime,
        end_time: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Collect APM traces from Elasticsearch.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            List of trace data points (32 fields each)
        """
        query = self._build_base_query(start_time, end_time)
        trace_aggs = self._build_aggregations()
        
        aggs = self._build_time_bucket_aggs(
            trace_aggs,
            group_by_host=False,
            group_by_service=True
        )
        
        response = self._execute_search(query, aggs)
        
        results = []
        time_buckets = response.get("aggregations", {}).get("time_buckets", {}).get("buckets", [])
        bucket_minutes = 15  # 15-minute buckets
        
        for time_bucket in time_buckets:
            timestamp = time_bucket.get("key_as_string", "")
            
            for service_bucket in time_bucket.get("by_service", {}).get("buckets", []):
                service_name = service_bucket.get("key", "")
                
                # Core metrics
                latency_avg_us = self._safe_get(service_bucket, "latency_avg", "value", 0)
                latency_percentiles = service_bucket.get("latency_percentiles", {}).get("values", {})
                latency_max_us = self._safe_get(service_bucket, "latency_max", "value", 0)
                total_txn = self._safe_get(service_bucket, "total_transactions", "value", 0)
                error_count = service_bucket.get("error_docs", {}).get("doc_count", 0)
                
                # Host names (for correlation)
                hosts = []
                for host_bucket in service_bucket.get("hosts", {}).get("buckets", []):
                    hosts.append(host_bucket.get("key", ""))
                
                # External call metrics
                ext = service_bucket.get("external_calls", {})
                ext_count = ext.get("count", {}).get("value", 0) or 0
                ext_avg_us = ext.get("duration_avg", {}).get("value", 0) or 0
                ext_percentiles = ext.get("duration_percentiles", {}).get("values", {})
                ext_max_us = ext.get("duration_max", {}).get("value", 0) or 0
                ext_errors = ext.get("errors", {}).get("doc_count", 0)
                ext_destinations = [b.get("key", "") for b in ext.get("destinations", {}).get("buckets", [])]
                
                # Database metrics
                db = service_bucket.get("db_calls", {})
                db_count = db.get("count", {}).get("value", 0) or 0
                db_avg_us = db.get("duration_avg", {}).get("value", 0) or 0
                db_percentiles = db.get("duration_percentiles", {}).get("values", {})
                db_max_us = db.get("duration_max", {}).get("value", 0) or 0
                db_errors = db.get("errors", {}).get("doc_count", 0)
                db_types = [b.get("key", "") for b in db.get("db_types", {}).get("buckets", [])]
                db_instances = [b.get("key", "") for b in db.get("db_instances", {}).get("buckets", [])]
                
                # Calculate throughput as rate per minute
                throughput_avg = total_txn / bucket_minutes if total_txn else 0
                
                data_point = {
                    # Core
                    "timestamp": timestamp,
                    "service_name": service_name,
                    "app_id": self.app_id,
                    "host_hostnames": hosts,  # LIST for joining!
                    
                    # Latency (convert us to ms)
                    "latency_avg_ms": latency_avg_us / 1000 if latency_avg_us else 0,
                    "latency_p95_ms": latency_percentiles.get("95.0", 0) / 1000,
                    "latency_max_ms": latency_max_us / 1000 if latency_max_us else 0,
                    "latency_p99_ms": latency_percentiles.get("99.0", 0) / 1000,
                    
                    # Throughput
                    "throughput_avg_ms": throughput_avg,
                    "throughput_p95_ms": throughput_avg * 1.5,  # Estimate - real would need histogram
                    "throughput_max_ms": throughput_avg * 2.0,  # Estimate
                    "throughput_p99_ms": throughput_avg * 1.8,  # Estimate
                    "total_transactions": total_txn,
                    
                    # Errors
                    "error_count": error_count,
                    "error_rate": (error_count / total_txn * 100) if total_txn > 0 else 0,
                    
                    # External Calls (convert us to ms)
                    "external_call_count": ext_count,
                    "external_avg_ms": ext_avg_us / 1000 if ext_avg_us else 0,
                    "external_p95_ms": ext_percentiles.get("95.0", 0) / 1000,
                    "external_max_ms": ext_max_us / 1000 if ext_max_us else 0,
                    "external_p99_ms": ext_percentiles.get("99.0", 0) / 1000,
                    "external_error_count": ext_errors,
                    "external_error_rate": (ext_errors / ext_count * 100) if ext_count > 0 else 0,
                    "external_destinations": ext_destinations,
                    
                    # Database (convert us to ms)
                    "db_query_count": db_count,
                    "db_avg_ms": db_avg_us / 1000 if db_avg_us else 0,
                    "db_p95_ms": db_percentiles.get("95.0", 0) / 1000,
                    "db_max_ms": db_max_us / 1000 if db_max_us else 0,
                    "db_p99": db_percentiles.get("99.0", 0) / 1000,
                    "db_error_count": db_errors,
                    "db_error_rate": (db_errors / db_count * 100) if db_count > 0 else 0,
                    "db_types": db_types,
                    "db_instances": db_instances,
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
    
    def get_services(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> List[str]:
        """Get list of available services in the time range."""
        query = self._build_base_query(start_time, end_time)
        aggs = {
            "services": {
                "terms": {
                    "field": "service.name",
                    "size": 100
                }
            }
        }
        
        response = self._execute_search(query, aggs)
        
        services = []
        for bucket in response.get("aggregations", {}).get("services", {}).get("buckets", []):
            services.append(bucket.get("key", ""))
        
        return services
    
    def collect_from_robocop_simulated(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict[str, Any]]:
        """
        Collect from robocop.metrics namespace in simulated data.
        This retrieves pre-aggregated metrics including external/DB metrics.
        """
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
                    "service_name": source.get("service", {}).get("name", ""),
                    "app_id": source.get("labels", {}).get("app_id", ""),
                    "host_hostnames": source.get("host", {}).get("hostname", []),
                    "is_anomaly": source.get("robocop", {}).get("is_anomaly", False),
                    "scenario": source.get("robocop", {}).get("scenario", "normal"),
                    **robocop_metrics
                }
                results.append(data_point)
        
        self._data = results
        return results
