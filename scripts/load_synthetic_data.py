#!/usr/bin/env python3
"""
Standalone Synthetic Data Loader for Robocop.

PURPOSE:
  This script is a STANDALONE utility to load synthetic data into Elastic
  for testing the Robocop pipeline when no production data is available.

USAGE:
  # Generate and load data for a specific scenario
  python scripts/load_synthetic_data.py --app-id 50540 --scenario cpu_saturation
  
  # Generate for a specific time (incident time)
  python scripts/load_synthetic_data.py --app-id 50540 --scenario noisy_neighbor --time "2024-11-30T14:30:00Z"
  
  # List available scenarios
  python scripts/load_synthetic_data.py --list-scenarios
  
  # Just generate files (don't load to Elastic)
  python scripts/load_synthetic_data.py --app-id 50540 --scenario db_connection_exhaustion --dry-run

SCENARIOS:
  1. db_connection_exhaustion - DB latency 8x, errors 15x
  2. downstream_timeout - External latency 10x, timeout errors
  3. memory_exhaustion - Memory 95%, swap thrashing
  4. cpu_saturation - CPU 85%+, latency degradation
  5. disk_io_saturation - Disk I/O 10x, DB slowdown
  6. noisy_neighbor - Cross-host CPU impact
  7. fd_exhaustion - File descriptor leak
  8. normal - Healthy baseline (no anomalies)

NOTE: This is completely separate from the pipeline. 
      The pipeline only reads from Elastic/Grafana using ITAM ID.
"""
import sys
import os
import json
import argparse
from datetime import datetime, timedelta, timezone
from typing import Optional

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.comprehensive_data_simulator import ComprehensiveDataSimulator


SCENARIOS = [
    "db_connection_exhaustion",
    "downstream_timeout",
    "memory_exhaustion",
    "cpu_saturation",
    "disk_io_saturation",
    "noisy_neighbor",
    "fd_exhaustion",
    "normal"
]


def load_to_elastic(
    data: dict,
    app_id: str,
    elastic_host: Optional[str] = None,
    dry_run: bool = False
) -> dict:
    """
    Load synthetic data to Elasticsearch indices.
    
    Indices:
      - traces-apm-robocop-*  (for trace data)
      - metricbeat-robocop-*  (for system/process data)
    """
    elastic_host = elastic_host or os.getenv("ELASTIC_HOST", "")
    
    stats = {
        "traces": len(data.get("traces", [])),
        "system": len(data.get("system", [])),
        "process": len(data.get("process", [])),
        "alerts": len(data.get("alerts", [])),
        "loaded": False
    }
    
    if dry_run:
        print(f"   [DRY RUN] Would load to Elastic:")
        print(f"     Traces: {stats['traces']} documents")
        print(f"     System: {stats['system']} documents")
        print(f"     Process: {stats['process']} documents")
        return stats
    
    if not elastic_host:
        print("   ⚠️ ELASTIC_HOST not set - saving to files only")
        return stats
    
    try:
        from elasticsearch import Elasticsearch, helpers
        
        # Get API key from environment
        api_key = os.getenv("ELASTIC_API_KEY", "")
        
        if api_key:
            es = Elasticsearch(elastic_host, api_key=api_key)
        else:
            es = Elasticsearch(elastic_host)
        
        # Create indices if they don't exist
        indices = {
            "traces": f"traces-apm-robocop-{app_id}",
            "system": f"metricbeat-robocop-system-{app_id}",
            "process": f"metricbeat-robocop-process-{app_id}"
        }
        
        for data_type, index_name in indices.items():
            records = data.get(data_type, [])
            if records:
                actions = [
                    {
                        "_index": index_name,
                        "_source": record
                    }
                    for record in records
                ]
                success, failed = helpers.bulk(es, actions, stats_only=True)
                print(f"   ✅ {data_type}: {success} loaded, {failed} failed")
        
        stats["loaded"] = True
        
    except ImportError:
        print("   ⚠️ elasticsearch package not installed")
        print("   Run: pip install elasticsearch")
    except Exception as e:
        print(f"   ❌ Elastic load error: {e}")
    
    return stats


def load_to_grafana(
    alerts: list,
    app_id: str,
    grafana_url: Optional[str] = None,
    dry_run: bool = False
) -> dict:
    """
    Push synthetic alerts to Grafana via Alerting API.
    
    Creates annotations/alerts that can be queried by the pipeline.
    """
    grafana_url = grafana_url or os.getenv("GRAFANA_URL", "http://localhost:3000")
    grafana_token = os.getenv("GRAFANA_API_TOKEN", "")
    
    stats = {"alerts": len(alerts), "pushed": 0}
    
    if not alerts:
        print("   No alerts to push")
        return stats
    
    if dry_run:
        print(f"   [DRY RUN] Would push {len(alerts)} alerts to Grafana")
        for alert in alerts[:3]:
            print(f"     - {alert.get('alert_rule', 'Unknown')}: {alert.get('alert_desc', '')[:50]}")
        return stats
    
    if not grafana_token:
        print("   ⚠️ GRAFANA_API_TOKEN not set - creating annotations instead")
    
    try:
        import requests
        
        headers = {
            "Content-Type": "application/json"
        }
        if grafana_token:
            headers["Authorization"] = f"Bearer {grafana_token}"
        
        # Use Grafana Annotations API to simulate alerts
        # This is the simplest way to add alert-like data
        for alert in alerts:
            # Parse timestamp
            timestamp_str = alert.get("timestamp", "")
            try:
                if "T" in timestamp_str:
                    ts = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                else:
                    ts = datetime.now(timezone.utc)
                epoch_ms = int(ts.timestamp() * 1000)
            except:
                epoch_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
            
            annotation = {
                "dashboardUID": "",  # Empty = global annotation
                "time": epoch_ms,
                "timeEnd": epoch_ms + 60000,  # 1 minute duration
                "tags": [
                    f"app_id:{app_id}",
                    f"alert_rule:{alert.get('alert_rule', 'unknown')}",
                    f"synthetic:true",
                    f"status:{alert.get('status', 'firing')}"
                ],
                "text": f"[SYNTHETIC] {alert.get('alert_desc', alert.get('alert_rule', 'Alert'))}"
            }
            
            response = requests.post(
                f"{grafana_url}/api/annotations",
                headers=headers,
                json=annotation,
                timeout=10
            )
            
            if response.status_code in [200, 201]:
                stats["pushed"] += 1
            else:
                print(f"   ⚠️ Failed to push annotation: {response.status_code}")
        
        print(f"   ✅ Grafana: {stats['pushed']}/{len(alerts)} annotations pushed")
        
    except ImportError:
        print("   ⚠️ requests package not installed")
    except requests.exceptions.ConnectionError:
        print(f"   ⚠️ Cannot connect to Grafana at {grafana_url}")
    except Exception as e:
        print(f"   ❌ Grafana push error: {e}")
    
    return stats


def save_to_files(data: dict, app_id: str, scenario: str, output_dir: str = "sample_data"):
    """Save generated data to JSON files."""
    os.makedirs(output_dir, exist_ok=True)
    
    for data_type, records in data.items():
        if records:
            filename = f"{output_dir}/{app_id}_{scenario}_{data_type}.json"
            with open(filename, "w") as f:
                json.dump(records, f, indent=2)
            print(f"   💾 {filename}: {len(records)} records")


def main():
    parser = argparse.ArgumentParser(
        description="Standalone Synthetic Data Loader for Robocop",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Load CPU saturation scenario for app 50540
  python scripts/load_synthetic_data.py --app-id 50540 --scenario cpu_saturation
  
  # Generate for a specific incident time
  python scripts/load_synthetic_data.py --app-id 50540 --scenario db_connection_exhaustion \\
      --time "2024-11-30T14:30:00Z"
  
  # Dry run (see what would be loaded)
  python scripts/load_synthetic_data.py --app-id 50540 --scenario noisy_neighbor --dry-run
        """
    )
    
    parser.add_argument(
        "--app-id",
        help="App ID (= ITAM ID) to generate data for"
    )
    parser.add_argument(
        "--scenario",
        choices=SCENARIOS,
        help="Scenario to simulate"
    )
    parser.add_argument(
        "--time",
        help="Incident time (ISO format, UTC). Default: now"
    )
    parser.add_argument(
        "--lookback",
        type=int,
        default=24,
        help="Hours of data to generate (default: 24)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate files only, don't load to Elastic"
    )
    parser.add_argument(
        "--list-scenarios",
        action="store_true",
        help="List all available scenarios"
    )
    parser.add_argument(
        "--output-dir",
        default="sample_data",
        help="Directory for output files (default: sample_data)"
    )
    
    args = parser.parse_args()
    
    # List scenarios
    if args.list_scenarios:
        print("\n📊 Available Scenarios:")
        print("=" * 60)
        scenarios_info = {
            "db_connection_exhaustion": "DB latency 8x, errors 15x, connection pool issues",
            "downstream_timeout": "External service latency 10x, timeout errors",
            "memory_exhaustion": "Memory 95%+, swap thrashing, GC pressure",
            "cpu_saturation": "CPU 85%+, latency degradation",
            "disk_io_saturation": "Disk I/O 10x, DB slowdown",
            "noisy_neighbor": "Cross-host CPU impact (multi-service)",
            "fd_exhaustion": "File descriptor leak, socket errors",
            "normal": "Healthy baseline (no anomalies)"
        }
        for name, desc in scenarios_info.items():
            print(f"  {name:28} → {desc}")
        print()
        return
    
    # Validate required args
    if not args.app_id or not args.scenario:
        parser.error("--app-id and --scenario are required")
    
    # Parse time
    if args.time:
        incident_time = datetime.fromisoformat(args.time.replace("Z", "+00:00"))
    else:
        incident_time = datetime.now(timezone.utc)
    
    print("\n" + "=" * 60)
    print("🧪 Synthetic Data Loader")
    print("=" * 60)
    print(f"   App ID: {args.app_id}")
    print(f"   Scenario: {args.scenario}")
    print(f"   Incident Time: {incident_time.isoformat()}")
    print(f"   Lookback: {args.lookback} hours")
    print(f"   Dry Run: {args.dry_run}")
    
    # Generate data
    print(f"\n📊 Generating synthetic data...")
    
    simulator = ComprehensiveDataSimulator(
        app_id=args.app_id,
        service_name=f"service-{args.app_id}",
        hostnames=[f"host-{args.app_id}-01", f"host-{args.app_id}-02"]
    )
    
    data = simulator.generate_all(args.scenario)
    
    print(f"   Generated:")
    print(f"     Traces: {len(data['traces'])} records ({len(data['traces'][0])} fields)")
    print(f"     System: {len(data['system'])} records ({len(data['system'][0])} fields)")
    print(f"     Process: {len(data['process'])} records ({len(data['process'][0])} fields)")
    print(f"     Alerts: {len(data['alerts'])} records")
    
    # Save to files
    print(f"\n💾 Saving to files...")
    save_to_files(data, args.app_id, args.scenario, args.output_dir)
    
    # Load to Elastic
    print(f"\n🔌 Loading to Elasticsearch...")
    elastic_stats = load_to_elastic(data, args.app_id, dry_run=args.dry_run)
    
    # Load to Grafana
    print(f"\n📊 Pushing alerts to Grafana...")
    grafana_stats = load_to_grafana(data.get("alerts", []), args.app_id, dry_run=args.dry_run)
    
    # Summary
    print(f"\n" + "=" * 60)
    print(f"✅ Synthetic Data Ready!")
    print(f"=" * 60)
    print(f"   Elastic: {elastic_stats['traces'] + elastic_stats['system'] + elastic_stats['process']} documents")
    print(f"   Grafana: {grafana_stats.get('pushed', grafana_stats['alerts'])} annotations")
    print(f"\nTo run pipeline with this data:")
    print(f"  python -m src.pipeline \\")
    print(f"    --itam-id {args.app_id} \\")
    print(f"    --time \"{incident_time.isoformat()}\" \\")
    print(f"    --description \"<incident description>\"")
    print(f"\nTo cleanup this data later:")
    print(f"  python scripts/cleanup_synthetic_data.py --app-id {args.app_id}")
    print()


if __name__ == "__main__":
    main()
