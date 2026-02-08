"""
Simple Elastic collector for Robocop simulated data.

Returns raw Elastic documents with minimal transformation to ensure
detection engine receives same data as from sample files.
"""
from datetime import datetime
from typing import List, Dict, Any
from elasticsearch import Elasticsearch


class SimpleElasticCollector:
    """
    Simple collector that returns Elastic documents as-is.
    
    Sample data is pushed with all original fields preserved,
    so this just retrieves and returns them.
    """
    
    def __init__(self, es_client: Elasticsearch, app_id: str):
        self.es = es_client
        self.app_id = app_id
    
    def collect_traces(
        self,
        start_time: datetime,
        end_time: datetime,
        max_docs: int = 500
    ) -> List[Dict[str, Any]]:
        """Collect traces - returns raw source documents."""
        query = {
            "query": {
                "bool": {
                    "must": [
                        {"range": {"@timestamp": {"gte": start_time.isoformat(), "lte": end_time.isoformat()}}},
                        {"term": {"labels.app_id": self.app_id}}
                    ]
                }
            },
            "size": max_docs,
            "sort": [{"@timestamp": "asc"}]  # Ascending for time-series detection
        }
        
        try:
            result = self.es.search(index="traces-apm.robocop*", body=query)
            
            traces = []
            for hit in result["hits"]["hits"]:
                src = hit["_source"]
                # Return full source with timestamp compatibility
                trace = {**src, "timestamp": src.get("@timestamp", "")}
                traces.append(trace)
            
            return traces
            
        except Exception as e:
            print(f"Warning: Traces collection failed: {e}")
            return []
    
    def collect_system(
        self,
        start_time: datetime,
        end_time: datetime,
        max_docs: int = 500
    ) -> List[Dict[str, Any]]:
        """Collect system metrics - returns raw source documents."""
        query = {
            "query": {
                "bool": {
                    "must": [
                        {"range": {"@timestamp": {"gte": start_time.isoformat(), "lte": end_time.isoformat()}}},
                        {"term": {"labels.app_id": self.app_id}},
                        {"exists": {"field": "cpu_total_pct_avg"}}  # System metrics have this field
                    ]
                }
            },
            "size": max_docs,
            "sort": [{"@timestamp": "asc"}]  # Ascending for time-series detection
        }
        
        try:
            result = self.es.search(index="metricbeat-robocop*", body=query)
            
            metrics = []
            for hit in result["hits"]["hits"]:
                src = hit["_source"]
                # Return full source
                metric = {**src, "timestamp": src.get("@timestamp", "")}
                metrics.append(metric)
            
            return metrics
            
        except Exception as e:
            print(f"Warning: System metrics collection failed: {e}")
            return []
    
    def collect_process(
        self,
        start_time: datetime,
        end_time: datetime,
        max_docs: int = 500
    ) -> List[Dict[str, Any]]:
        """Collect process metrics - returns raw source documents."""
        query = {
            "query": {
                "bool": {
                    "must": [
                        {"range": {"@timestamp": {"gte": start_time.isoformat(), "lte": end_time.isoformat()}}},
                        {"term": {"labels.app_id": self.app_id}},
                        {"exists": {"field": "cpu_pct_avg"}}  # Process metrics have this field
                    ]
                }
            },
            "size": max_docs,
            "sort": [{"@timestamp": "asc"}]  # Ascending for time-series detection
        }
        
        try:
            result = self.es.search(index="metricbeat-robocop*", body=query)
            
            metrics = []
            for hit in result["hits"]["hits"]:
                src = hit["_source"]
                metric = {**src, "timestamp": src.get("@timestamp", "")}
                metrics.append(metric)
            
            return metrics
            
        except Exception as e:
            print(f"Warning: Process metrics collection failed: {e}")
            return []
