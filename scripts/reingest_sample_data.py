#!/usr/bin/env python3
"""
Re-push sample data to Elasticsearch with current timestamps.

This script takes the existing sample_data JSON files and updates
their timestamps to the current time window, then pushes to Elastic.

Usage:
    python scripts/reingest_sample_data.py
"""
import os
import sys
import json
import glob
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()


def shift_timestamps(data: list, hours_ago: int = 2) -> list:
    """Shift all timestamps to be within the last N hours."""
    now = datetime.utcnow()
    base_time = now - timedelta(hours=hours_ago)
    
    updated = []
    for i, item in enumerate(data):
        # Clone the item
        new_item = dict(item)
        
        # Calculate new timestamp (spread across the time window)
        offset_minutes = (i * 120 / len(data)) if data else 0  # Spread over 2 hours
        new_ts = base_time + timedelta(minutes=offset_minutes)
        
        # Update timestamp field
        if "@timestamp" in new_item:
            new_item["@timestamp"] = new_ts.isoformat() + "Z"
        elif "timestamp" in new_item:
            new_item["timestamp"] = new_ts.isoformat() + "Z"
        
        updated.append(new_item)
    
    return updated


def push_to_elasticsearch(index_name: str, docs: list):
    """Push documents to Elasticsearch."""
    from elasticsearch import Elasticsearch
    from elasticsearch.helpers import bulk
    
    es = Elasticsearch(
        hosts=[os.getenv("ELASTIC_HOST")],
        api_key=os.getenv("ELASTIC_API_KEY")
    )
    
    # Prepare bulk actions
    actions = [
        {
            "_index": index_name,
            "_source": doc
        }
        for doc in docs
    ]
    
    success, failed = bulk(es, actions, raise_on_error=False)
    return success, failed


def main():
    print("=" * 60)
    print("🔄 Re-ingesting Sample Data with Current Timestamps")
    print("=" * 60)
    
    sample_dir = "sample_data"
    app_id = "50540"
    scenario = "db_connection_exhaustion"
    
    # Load and update traces
    trace_file = f"{sample_dir}/{app_id}_{scenario}_traces.json"
    if os.path.exists(trace_file):
        print(f"\n📂 Loading {trace_file}...")
        with open(trace_file) as f:
            traces = json.load(f)
        
        traces = shift_timestamps(traces, hours_ago=2)
        print(f"   Updated {len(traces)} traces with current timestamps")
        
        success, failed = push_to_elasticsearch("traces-apm.robocop-simulated", traces)
        print(f"   ✅ Pushed: {success}, Failed: {len(failed) if failed else 0}")
    
    # Load and update system metrics
    system_file = f"{sample_dir}/{app_id}_{scenario}_system.json"
    if os.path.exists(system_file):
        print(f"\n📂 Loading {system_file}...")
        with open(system_file) as f:
            system = json.load(f)
        
        system = shift_timestamps(system, hours_ago=2)
        print(f"   Updated {len(system)} system metrics with current timestamps")
        
        success, failed = push_to_elasticsearch("metricbeat-robocop-simulated", system)
        print(f"   ✅ Pushed: {success}, Failed: {len(failed) if failed else 0}")
    
    # Load and update process metrics
    process_file = f"{sample_dir}/{app_id}_{scenario}_process.json"
    if os.path.exists(process_file):
        print(f"\n📂 Loading {process_file}...")
        with open(process_file) as f:
            process = json.load(f)
        
        process = shift_timestamps(process, hours_ago=2)
        print(f"   Updated {len(process)} process metrics with current timestamps")
        
        success, failed = push_to_elasticsearch("metricbeat-robocop-simulated", process)
        print(f"   ✅ Pushed: {success}, Failed: {len(failed) if failed else 0}")
    
    print("\n" + "=" * 60)
    print("✅ Sample data re-ingested with current timestamps!")
    print("   You can now run the Streamlit UI and it will find the data.")
    print("=" * 60)


if __name__ == "__main__":
    main()
