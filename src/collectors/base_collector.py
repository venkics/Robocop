"""
Base Collector Abstract Class
All data collectors inherit from this base class.
"""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Dict, Any, List
import pandas as pd


class BaseCollector(ABC):
    """
    Abstract base class for all data collectors.
    
    All collectors must implement:
    - collect(): Fetches data from the source
    - to_dataframe(): Converts collected data to pandas DataFrame
    
    Common functionality:
    - Time range filtering
    - App ID filtering
    - 15-minute bucket aggregation
    """
    
    BUCKET_INTERVAL = "15m"  # Standard aggregation interval
    
    def __init__(self, app_id: str, service_name: Optional[str] = None):
        """
        Initialize base collector.
        
        Args:
            app_id: Application identifier (e.g., "50540")
            service_name: Optional service name filter
        """
        self.app_id = app_id
        self.service_name = service_name
        self._data: List[Dict[str, Any]] = []
    
    @abstractmethod
    def collect(
        self,
        start_time: datetime,
        end_time: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Collect data from the source.
        
        Args:
            start_time: Start of time range (inclusive)
            end_time: End of time range (inclusive)
            **kwargs: Additional source-specific parameters
            
        Returns:
            List of dictionaries containing collected data points
        """
        pass
    
    @abstractmethod
    def to_dataframe(self) -> pd.DataFrame:
        """
        Convert collected data to pandas DataFrame.
        
        Returns:
            DataFrame with standardized column names
        """
        pass
    
    def collect_as_dataframe(
        self,
        start_time: datetime,
        end_time: datetime,
        **kwargs
    ) -> pd.DataFrame:
        """
        Convenience method to collect and return as DataFrame.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            **kwargs: Additional parameters
            
        Returns:
            DataFrame with collected data
        """
        self._data = self.collect(start_time, end_time, **kwargs)
        return self.to_dataframe()
    
    @staticmethod
    def parse_timestamp(ts: str) -> datetime:
        """Parse ISO format timestamp string to datetime."""
        if ts.endswith('Z'):
            ts = ts[:-1] + '+00:00'
        return datetime.fromisoformat(ts)
    
    @staticmethod
    def format_timestamp(dt: datetime) -> str:
        """Format datetime to ISO format string."""
        return dt.isoformat()
    
    def get_data(self) -> List[Dict[str, Any]]:
        """Get the raw collected data."""
        return self._data
    
    def clear(self):
        """Clear collected data."""
        self._data = []


class ElasticBaseCollector(BaseCollector):
    """
    Base class for Elasticsearch-based collectors.
    Provides common Elasticsearch query functionality.
    """
    
    def __init__(
        self,
        es_client,
        index_pattern: str,
        app_id: str,
        service_name: Optional[str] = None
    ):
        """
        Initialize Elasticsearch collector.
        
        Args:
            es_client: Elasticsearch client instance
            index_pattern: Index pattern to query (e.g., "metrics-apm*")
            app_id: Application identifier
            service_name: Optional service name filter
        """
        super().__init__(app_id, service_name)
        self.es = es_client
        self.index_pattern = index_pattern
    
    def _build_base_query(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, Any]:
        """
        Build base Elasticsearch query with time range and app_id filter.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            Elasticsearch query dictionary
        """
        must_clauses = [
            {
                "range": {
                    "@timestamp": {
                        "gte": self.format_timestamp(start_time),
                        "lte": self.format_timestamp(end_time)
                    }
                }
            },
            {
                "term": {
                    "labels.app_id": self.app_id
                }
            }
        ]
        
        # Add service name filter if specified
        if self.service_name:
            must_clauses.append({
                "term": {
                    "service.name": self.service_name
                }
            })
        
        return {
            "query": {
                "bool": {
                    "must": must_clauses
                }
            }
        }
    
    def _build_time_bucket_aggs(
        self,
        aggregations: Dict[str, Any],
        group_by_host: bool = True,
        group_by_service: bool = True
    ) -> Dict[str, Any]:
        """
        Build time bucket aggregations.
        
        Args:
            aggregations: Metric aggregations to include
            group_by_host: Whether to group by host.name
            group_by_service: Whether to group by service.name
            
        Returns:
            Aggregation dictionary
        """
        # Start with innermost aggregations (the metrics)
        inner_aggs = aggregations
        
        # Wrap with service grouping if needed
        if group_by_service:
            inner_aggs = {
                "by_service": {
                    "terms": {
                        "field": "service.name.keyword",
                        "size": 100
                    },
                    "aggs": aggregations
                }
            }
        
        # Wrap with host grouping if needed
        if group_by_host:
            if group_by_service:
                inner_aggs = {
                    "by_host": {
                        "terms": {
                            "field": "host.name.keyword",
                            "size": 100
                        },
                        "aggs": inner_aggs
                    }
                }
            else:
                inner_aggs = {
                    "by_host": {
                        "terms": {
                            "field": "host.name.keyword",
                            "size": 100
                        },
                        "aggs": aggregations
                    }
                }
        
        # Wrap with time buckets
        return {
            "time_buckets": {
                "date_histogram": {
                    "field": "@timestamp",
                    "fixed_interval": self.BUCKET_INTERVAL
                },
                "aggs": inner_aggs
            }
        }
    
    def _execute_search(
        self,
        query: Dict[str, Any],
        aggs: Optional[Dict[str, Any]] = None,
        size: int = 0
    ) -> Dict[str, Any]:
        """
        Execute Elasticsearch search.
        
        Args:
            query: Query dictionary
            aggs: Optional aggregations
            size: Number of hits to return (0 for aggs only)
            
        Returns:
            Elasticsearch response
        """
        body = {**query, "size": size}
        if aggs:
            body["aggs"] = aggs
        
        return self.es.search(
            index=self.index_pattern,
            body=body,
            ignore_unavailable=True
        )


class GrafanaBaseCollector(BaseCollector):
    """
    Base class for Grafana API collectors.
    """
    
    def __init__(
        self,
        grafana_url: str,
        api_key: str,
        app_id: str
    ):
        """
        Initialize Grafana collector.
        
        Args:
            grafana_url: Grafana base URL
            api_key: Grafana API key
            app_id: Application identifier
        """
        super().__init__(app_id)
        self.grafana_url = grafana_url.rstrip('/')
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
    
    def _make_request(
        self,
        endpoint: str,
        method: str = "GET",
        params: Optional[Dict] = None,
        data: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Make HTTP request to Grafana API.
        
        Args:
            endpoint: API endpoint (without base URL)
            method: HTTP method
            params: Query parameters
            data: Request body for POST/PUT
            
        Returns:
            Response JSON
        """
        import requests
        
        url = f"{self.grafana_url}{endpoint}"
        
        response = requests.request(
            method=method,
            url=url,
            headers=self.headers,
            params=params,
            json=data,
            timeout=30
        )
        
        response.raise_for_status()
        return response.json()
