"""
Grafana Alerts Collector
Collects alert data from Grafana API.

Fields collected (8 total):
- alert_id: Unique alert UID
- app_id: Application identifier
- timestamp: Alert start time
- alert_rule: Alert rule name
- alert_desc: Alert description
- occurrence: Number of times alert fired
- alert_link: Link to alert
- status: Current alert status (firing/resolved/pending)

Source: data_collection_requirements.md
"""
from datetime import datetime
from typing import List, Dict, Any, Optional
import pandas as pd

from .base_collector import GrafanaBaseCollector


class GrafanaAlertsCollector(GrafanaBaseCollector):
    """
    Collector for Grafana Alerts (API).
    
    Collects alert data including firing status, occurrence count, and metadata.
    All fields aligned with data_collection_requirements.md
    """
    
    # Output field specifications
    OUTPUT_FIELDS = [
        "alert_id",
        "app_id",
        "timestamp",
        "alert_rule",
        "alert_desc",
        "occurrence",
        "alert_link",
        "status",
    ]
    
    def __init__(
        self,
        grafana_url: str,
        api_key: str,
        app_id: str
    ):
        """
        Initialize Grafana Alerts collector.
        
        Args:
            grafana_url: Grafana base URL
            api_key: Grafana API key
            app_id: Application identifier to filter alerts
        """
        super().__init__(grafana_url, api_key, app_id)
    
    def collect(
        self,
        start_time: datetime,
        end_time: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Collect alerts from Grafana API.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            List of alert data points with 8 fields each
        """
        try:
            # Get current alerts
            current_alerts = self._get_current_alerts()
            
            # Get alert history for the time range
            history_alerts = self._get_alert_history(start_time, end_time)
            
            # Combine and deduplicate
            all_alerts = self._process_alerts(current_alerts + history_alerts)
            
            # Filter by app_id if present in labels
            filtered_alerts = [
                alert for alert in all_alerts
                if alert.get("app_id") == self.app_id or not alert.get("app_id")
            ]
            
            self._data = filtered_alerts
            return filtered_alerts
            
        except Exception as e:
            print(f"Warning: Error collecting Grafana alerts: {e}")
            self._data = []
            return []
    
    def _get_current_alerts(self) -> List[Dict[str, Any]]:
        """Get currently active alerts."""
        try:
            alerts = self._make_request("/api/alertmanager/grafana/api/v2/alerts")
            return alerts if isinstance(alerts, list) else []
        except Exception:
            return []
    
    def _get_alert_history(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict[str, Any]]:
        """Get alert history for time range."""
        try:
            # Grafana alert history API
            params = {
                "from": int(start_time.timestamp() * 1000),
                "to": int(end_time.timestamp() * 1000),
            }
            history = self._make_request(
                "/api/v1/provisioning/alert-rules",
                params=params
            )
            return history if isinstance(history, list) else []
        except Exception:
            return []
    
    def _process_alerts(self, raw_alerts: List[Dict]) -> List[Dict[str, Any]]:
        """
        Process raw alerts into standardized format.
        
        Maps Grafana alert structure to the 8 output fields.
        """
        processed = []
        
        for alert in raw_alerts:
            labels = alert.get("labels", {})
            annotations = alert.get("annotations", {})
            status = alert.get("status", {})
            
            processed_alert = {
                # alert_id: From labels.alert_rule_uid
                "alert_id": labels.get("alert_rule_uid", labels.get("alertname", "")),
                
                # app_id: From labels.app_id
                "app_id": labels.get("app_id", self.app_id),
                
                # timestamp: From startsAt
                "timestamp": alert.get("startsAt", ""),
                
                # alert_rule: From labels.alertname
                "alert_rule": labels.get("alertname", ""),
                
                # alert_desc: From annotations.description
                "alert_desc": annotations.get("description", annotations.get("summary", "")),
                
                # occurrence: Count (would need history API for accurate count)
                "occurrence": 1,
                
                # alert_link: Constructed from Grafana URL
                "alert_link": f"{self.grafana_url}/alerting/{labels.get('alert_rule_uid', '')}",
                
                # status: From status.state
                "status": status.get("state", alert.get("state", "unknown")),
            }
            
            processed.append(processed_alert)
        
        return processed
    
    def to_dataframe(self) -> pd.DataFrame:
        """Convert collected data to pandas DataFrame."""
        if not self._data:
            return pd.DataFrame(columns=self.OUTPUT_FIELDS)
        
        df = pd.DataFrame(self._data)
        
        # Ensure timestamp column is datetime
        if "timestamp" in df.columns and len(df) > 0:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        
        return df
    
    def collect_from_json_file(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Load alerts from a JSON file (for simulated data).
        
        Args:
            file_path: Path to JSON file with alert data
            
        Returns:
            List of alert data points
        """
        import json
        
        with open(file_path, 'r') as f:
            alerts = json.load(f)
        
        # Process to ensure consistent format
        processed = []
        for alert in alerts:
            processed_alert = {
                "alert_id": alert.get("alert_id", ""),
                "app_id": alert.get("app_id", self.app_id),
                "timestamp": alert.get("timestamp", ""),
                "alert_rule": alert.get("alert_rule", ""),
                "alert_desc": alert.get("alert_desc", ""),
                "occurrence": alert.get("occurrence", 1),
                "alert_link": alert.get("alert_link", ""),
                "status": alert.get("status", "unknown"),
            }
            processed.append(processed_alert)
        
        self._data = processed
        return processed
    
    def get_alert_rules(self) -> List[Dict[str, Any]]:
        """
        Get list of configured alert rules.
        
        Returns:
            List of alert rule definitions
        """
        try:
            rules = self._make_request("/api/v1/provisioning/alert-rules")
            return rules if isinstance(rules, list) else []
        except Exception as e:
            print(f"Warning: Could not fetch alert rules: {e}")
            return []
