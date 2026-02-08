#!/usr/bin/env python3
"""
Push sample data to Elasticsearch EXACTLY as in the JSON files.

This script loads sample data and pushes with minimal transformation
to ensure detection engine gets the same data as from files.
"""
import os
import sys
import json
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
load_dotenv()


def main():
    from elasticsearch import Elasticsearch
    from elasticsearch.helpers import bulk
    
    es_host = os.getenv("ELASTIC_HOST")
    api_key = os.getenv("ELASTIC_API_KEY")
    
    if not es_host or not api_key:
        print("❌ ELASTIC_HOST and ELASTIC_API_KEY must be set")
        sys.exit(1)
    
    es = Elasticsearch(hosts=[es_host], api_key=api_key)
    
    print("=" * 60)
    print("📤 Pushing Exact Sample Data to Elasticsearch")
    print("=" * 60)
    
    sample_dir = "sample_data"
    app_id = "50540"
    scenario = "db_connection_exhaustion"
    
    now = datetime.now(timezone.utc)
    
    # Delete existing data
    print("\n🗑️ Clearing existing data...")
    try:
        es.delete_by_query(index="traces-apm.robocop*", body={"query": {"match_all": {}}}, ignore_unavailable=True)
        es.delete_by_query(index="metricbeat-robocop*", body={"query": {"match_all": {}}}, ignore_unavailable=True)
        print("   ✅ Cleared")
    except Exception as e:
        print(f"   ⚠️ Clear failed: {e}")
    
    # Push traces - EXACT DATA with just timestamp update
    trace_file = f"{sample_dir}/{app_id}_{scenario}_traces.json"
    if os.path.exists(trace_file):
        print(f"\n📂 Loading {trace_file}...")
        with open(trace_file) as f:
            samples = json.load(f)
        
        docs = []
        for i, sample in enumerate(samples):
            # Spread over last 2 hours
            ts = now - timedelta(minutes=(len(samples) - i) * 1.5)
            
            # Push EXACT sample data with minimal changes
            doc = {
                **sample,  # All original fields preserved!
                "@timestamp": ts.isoformat(),
                "labels": {"app_id": sample.get("app_id", app_id)},
                "service": {"name": sample.get("service_name", "unknown")},
                "host": {"name": sample.get("host_hostnames", ["host"])[0] if sample.get("host_hostnames") else "host"}
            }
            docs.append({"_index": "traces-apm.robocop-simulated", "_source": doc})
        
        success, _ = bulk(es, docs, raise_on_error=False)
        print(f"   ✅ Pushed {success} trace documents")
        
        # Show variance
        latencies = [s.get("latency_avg_ms", 0) for s in samples]
        print(f"   📊 latency_avg_ms range: {min(latencies):.0f} - {max(latencies):.0f} ms")
    
    # Push system metrics - EXACT DATA
    system_file = f"{sample_dir}/{app_id}_{scenario}_system.json"
    if os.path.exists(system_file):
        print(f"\n📂 Loading {system_file}...")
        with open(system_file) as f:
            samples = json.load(f)
        
        docs = []
        for i, sample in enumerate(samples):
            ts = now - timedelta(minutes=(len(samples) - i) * 0.75)
            
            doc = {
                **sample,
                "@timestamp": ts.isoformat(),
                "labels": {"app_id": sample.get("app_id", app_id)},
                "host": {"name": sample.get("host_name", "host")}
            }
            docs.append({"_index": "metricbeat-robocop-simulated", "_source": doc})
        
        success, _ = bulk(es, docs, raise_on_error=False)
        print(f"   ✅ Pushed {success} system documents")
    
    # Push process metrics - EXACT DATA
    process_file = f"{sample_dir}/{app_id}_{scenario}_process.json"
    if os.path.exists(process_file):
        print(f"\n📂 Loading {process_file}...")
        with open(process_file) as f:
            samples = json.load(f)
        
        docs = []
        for i, sample in enumerate(samples):
            ts = now - timedelta(minutes=(len(samples) - i) * 0.75)
            
            doc = {
                **sample,
                "@timestamp": ts.isoformat(),
                "labels": {"app_id": sample.get("app_id", app_id)},
                "host": {"name": sample.get("host_name", "host")}
            }
            docs.append({"_index": "metricbeat-robocop-simulated", "_source": doc})
        
        success, _ = bulk(es, docs, raise_on_error=False)
        print(f"   ✅ Pushed {success} process documents")
    
    print("\n" + "=" * 60)
    print("✅ Exact sample data pushed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
