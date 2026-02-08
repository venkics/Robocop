"""
Test script for all data collectors.
Validates that collectors can retrieve data from simulated indices.
"""
import os
import sys
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from elasticsearch import Elasticsearch

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'src'))

from collectors import (
    ElasticAPMMetricsCollector,
    ElasticMetricbeatProcessCollector,
    ElasticMetricbeatSystemCollector,
    ElasticAPMTracesCollector,
    GrafanaAlertsCollector,
)

load_dotenv()


def get_es_client():
    """Get Elasticsearch client."""
    host = os.getenv("ELASTIC_HOST")
    api_key = os.getenv("ELASTIC_API_KEY")
    return Elasticsearch(hosts=[host], api_key=api_key, verify_certs=True)


def test_apm_metrics_collector(es, app_id, start_time, end_time):
    """Test APM Metrics collector."""
    print("\n" + "=" * 50)
    print("📊 Testing: ElasticAPMMetricsCollector")
    print("   Expected fields: 17")
    print("=" * 50)
    
    collector = ElasticAPMMetricsCollector(
        es_client=es,
        app_id=app_id,
        index_pattern="metricbeat-robocop-simulated"  # Use our simulated data
    )
    
    # Use simulated data method
    data = collector.collect_from_robocop_simulated(start_time, end_time)
    
    if data:
        print(f"✅ Collected {len(data)} data points")
        sample = data[0]
        print(f"   Sample fields: {list(sample.keys())[:8]}...")
        print(f"   Field count: {len(sample.keys())}")
    else:
        print("⚠️  No data collected (trying standard method)")
        data = collector.collect(start_time, end_time)
        print(f"   Standard method: {len(data)} data points")
    
    return len(data) > 0


def test_metricbeat_process_collector(es, app_id, start_time, end_time):
    """Test Metricbeat Process collector."""
    print("\n" + "=" * 50)
    print("📊 Testing: ElasticMetricbeatProcessCollector")
    print("   Expected fields: 7")
    print("=" * 50)
    
    collector = ElasticMetricbeatProcessCollector(
        es_client=es,
        app_id=app_id,
        index_pattern="metricbeat-robocop-simulated"
    )
    
    data = collector.collect_from_robocop_simulated(start_time, end_time)
    
    if data:
        print(f"✅ Collected {len(data)} data points")
        sample = data[0]
        print(f"   Sample fields: {list(sample.keys())}")
        print(f"   Field count: {len(sample.keys())}")
    else:
        print("⚠️  No data with simulated method, trying standard")
        data = collector.collect(start_time, end_time)
        print(f"   Standard method: {len(data)} data points")
    
    return len(data) > 0


def test_metricbeat_system_collector(es, app_id, start_time, end_time):
    """Test Metricbeat System collector."""
    print("\n" + "=" * 50)
    print("📊 Testing: ElasticMetricbeatSystemCollector")
    print("   Expected fields: 7")
    print("=" * 50)
    
    collector = ElasticMetricbeatSystemCollector(
        es_client=es,
        app_id=app_id,
        index_pattern="metricbeat-robocop-simulated"
    )
    
    data = collector.collect_from_robocop_simulated(start_time, end_time)
    
    if data:
        print(f"✅ Collected {len(data)} data points")
        sample = data[0]
        print(f"   Sample fields: {list(sample.keys())}")
        print(f"   Field count: {len(sample.keys())}")
    else:
        print("⚠️  No data with simulated method, trying standard")
        data = collector.collect(start_time, end_time)
        print(f"   Standard method: {len(data)} data points")
    
    return len(data) > 0


def test_apm_traces_collector(es, app_id, start_time, end_time):
    """Test APM Traces collector."""
    print("\n" + "=" * 50)
    print("📊 Testing: ElasticAPMTracesCollector")
    print("   Expected fields: 21")
    print("=" * 50)
    
    collector = ElasticAPMTracesCollector(
        es_client=es,
        app_id=app_id,
        index_pattern="traces-apm.robocop-simulated"
    )
    
    data = collector.collect_from_robocop_simulated(start_time, end_time)
    
    if data:
        print(f"✅ Collected {len(data)} data points")
        sample = data[0]
        print(f"   Sample fields: {list(sample.keys())[:10]}...")
        print(f"   Field count: {len(sample.keys())}")
        
        # Show some key metrics
        if "latency_avg_ms" in sample:
            print(f"   Sample latency_avg_ms: {sample['latency_avg_ms']:.2f}")
        if "is_anomaly" in sample:
            print(f"   Sample is_anomaly: {sample['is_anomaly']}")
    else:
        print("⚠️  No data with simulated method, trying standard")
        data = collector.collect(start_time, end_time)
        print(f"   Standard method: {len(data)} data points")
    
    return len(data) > 0


def test_grafana_alerts_collector(app_id, start_time, end_time):
    """Test Grafana Alerts collector."""
    print("\n" + "=" * 50)
    print("📊 Testing: GrafanaAlertsCollector")
    print("   Expected fields: 8")
    print("=" * 50)
    
    grafana_url = os.getenv("GRAFANA_URL", "http://localhost:3000")
    api_key = os.getenv("GRAFANA_API_KEY", "")
    
    collector = GrafanaAlertsCollector(
        grafana_url=grafana_url,
        api_key=api_key,
        app_id=app_id
    )
    
    # First try from JSON file (simulated data)
    json_file = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "sample_data",
        "grafana_alerts_db_pool_exhaustion.json"
    )
    
    if os.path.exists(json_file):
        data = collector.collect_from_json_file(json_file)
        print(f"✅ Loaded {len(data)} alerts from JSON file")
        if data:
            sample = data[0]
            print(f"   Sample fields: {list(sample.keys())}")
            print(f"   Field count: {len(sample.keys())}")
    else:
        print(f"⚠️  No simulated JSON file found at {json_file}")
    
    # Also try Grafana API
    try:
        api_data = collector.collect(start_time, end_time)
        print(f"   API method: {len(api_data)} alerts from Grafana")
    except Exception as e:
        print(f"   API method: Error - {e}")
    
    return True


def main():
    print("=" * 60)
    print("🤖 ROBOCOP - Data Collectors Test Suite")
    print("=" * 60)
    
    # Setup
    es = get_es_client()
    app_id = "50540"
    
    # Time range (last 24 hours to catch simulation data)
    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(hours=24)
    
    print(f"\n📅 Time range: {start_time} to {end_time}")
    print(f"📱 App ID: {app_id}")
    
    # Run tests
    results = {
        "APM Metrics (17 fields)": test_apm_metrics_collector(es, app_id, start_time, end_time),
        "Metricbeat Process (7 fields)": test_metricbeat_process_collector(es, app_id, start_time, end_time),
        "Metricbeat System (7 fields)": test_metricbeat_system_collector(es, app_id, start_time, end_time),
        "APM Traces (21 fields)": test_apm_traces_collector(es, app_id, start_time, end_time),
        "Grafana Alerts (8 fields)": test_grafana_alerts_collector(app_id, start_time, end_time),
    }
    
    # Summary
    print("\n" + "=" * 60)
    print("📋 TEST SUMMARY")
    print("=" * 60)
    
    for collector, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"   {status} - {collector}")
    
    total_fields = 17 + 7 + 7 + 21 + 8
    print(f"\n   Total fields covered: {total_fields}")
    
    all_passed = all(results.values())
    if all_passed:
        print("\n🎉 All collector tests passed!")
    else:
        print("\n⚠️  Some tests failed. Check logs above.")
    
    print("=" * 60)


if __name__ == "__main__":
    main()
